# Checking Support Before Using Nested Structures or Special Types

## Learning Objectives

In **JDBC**, typical CRUD operations pass and read basic types such as numbers, strings, and date/times through `PreparedStatement` and `ResultSet`. However, when a database stores **arrays**, **multi-attribute structured types**, **user-defined types**, **XML**, **JSON**, **UUID**, or other specialized types, mapping is no longer as simple as calling `getString()` and `setString()`. Even when a DBMS provides the data type, **the JDBC driver may not fully support standard APIs for creating, binding parameters, reading, or mapping nested data**.

This lesson in the **Advanced SQL Types** chapter focuses on a foundational skill: **checking support before designing applications around specialized SQL types**. We will combine schema details, `DatabaseMetaData`, `ResultSetMetaData`, `Array`/`Struct`/`SQLXML` APIs, real integration tests, and fallback strategies. This aligns with using standard JDBC through drivers, `DataSource`, parameterized queries, and error handling without coupling the application to false assumptions about a DBMS.

After this lesson, you will be able to:

- Distinguish **DBMS SQL type support**, **driver type mapping**, and **actually functional JDBC APIs**.
- Use `DatabaseMetaData.getTypeInfo()`, `getColumns()`, and related metadata APIs to explore support.
- Use `ResultSetMetaData` and isolated database tests to verify **what types are actually returned**.
- Test `Connection.createArrayOf()`, `createStruct()`, `ResultSet.getArray()`, `getObject()`, and resource cleanup.
- Decide when to use standard JDBC mechanisms, driver-specific APIs, or alternative data models.
- Build a compatibility matrix and round-trip tests covering nested data, `NULL`, large sizes, and unsupported scenarios.

## 1. "The Database Has the Type" Does Not Mean "JDBC Supports It"

Suppose the `customer_profiles` table has a string-array `tags` column and a structured `address` column containing street, city, and postal code. On a DBMS supporting these types, SQL can read and write them normally. Yet from the Java application, you still have to answer:

1. Does the driver report the column as `Types.ARRAY`/`Types.STRUCT` or `Types.OTHER`?
2. Does `ResultSet.getArray("tags")` work?
3. Does `Connection.createArrayOf("VARCHAR", ...)` produce an array accepted by `PreparedStatement.setArray(...)`?
4. Is the structured `address` type returned as `java.sql.Struct` or a driver-specific class?
5. Are arrays of structs or structs with nested attributes supported for both reading and writing?
6. When an API is unsupported, does the driver throw `SQLFeatureNotSupportedException`, another `SQLException`, or provide a proprietary alternative?
7. With connection pools and transactions, how long do returned SQL objects remain valid?

No single flag answers all of these. **Support is a matrix across each data type, operation, DBMS, driver version, and configuration.**

```mermaid
flowchart TD
    A["Need to use an advanced SQL type"] --> B["Does DBMS/schema have a matching type?"]
    B -->|"No"| F["Choose an alternative model"]
    B -->|"Yes"| C["Which types/APIs does the JDBC driver advertise?"]
    C --> D["Test read, write, NULL, and nesting"]
    D --> E{"Does behavior meet requirements?"}
    E -->|"Yes"| G["Record verified version combination"]
    E -->|"No"| H["Evaluate driver-specific API or fallback"]
    H --> F
```

### Three Verification Layers

| Layer | What to Check | Appropriate Evidence |
| --- | --- | --- |
| **DBMS and schema** | Does the data type, UDT, array, or extension exist? What syntax creates/stores values? | Version-specific DBMS docs, schema definitions, metadata queries |
| **Driver and JDBC API** | Which `Types` code does the driver report? Does it implement `Array`/`Struct`/`SQLXML` and factory methods? | Driver docs, `DatabaseMetaData`, API exceptions |
| **Real execution path** | Do read/write round-trips preserve values, `NULL`, and nested structures? | Integration tests matching production DBMS/driver/configuration |

A good result at an earlier layer **does not guarantee** the next layer. For instance, a driver may list a type in `getTypeInfo()` while `createArrayOf()` still refuses to construct values of that type.

## 2. Common Advanced Types and Portability Levels

| Type Category | JDBC APIs to Inspect | Compatibility Questions |
| --- | --- | --- |
| SQL Array (*ARRAY*) | `java.sql.Array`, `getArray()`, `setArray()`, `createArrayOf()` | Does the DBMS have arrays? What is the element type name? Are nested arrays supported? |
| Structured type (*STRUCT*) | `java.sql.Struct`, `getAttributes()`, `createStruct()` | Is the UDT truly a SQL STRUCT? Can the driver construct and decode it? |
| User-defined type (*UDT*) | `getUDTs()`, `getAttributes()`, `SQLData`, `getTypeMap()` | Automatic mapping or DBMS/driver-dependent custom mapping? |
| XML | `java.sql.SQLXML`, `getSQLXML()`, `setSQLXML()`, `free()` | Does the DBMS/driver support XML types and corresponding APIs? |
| JSON / JSONB | Typically `getObject()`, `setObject()`, or proprietary APIs | No single uniform JSON binding across all drivers/DBMSs |
| UUID, enum, range, spatial, extension types | `getObject()`, `setObject()`; sometimes `Types.OTHER` or proprietary classes | Which Java type is returned? Are SQL casts or adapters needed? |
| SQL Reference type | `java.sql.Ref` and related APIs | Does the DBMS/driver support SQL REF, or only standard FK relationships? |
| Large binary/character | `Blob`, `Clob`, `NClob` | How do locators, streaming, and connection/transaction lifecycles behave? |

**Note carefully:** a JSON column is not automatically equivalent to `Struct`; a JSON array is not automatically equivalent to SQL `ARRAY`; and a one-to-many child table is not a SQL `ARRAY` in the type system. These models differ in syntax, searchability, constraints, and mapping.

## 3. Exploring the Type Catalog with DatabaseMetaData

`Connection.getMetaData()` exposes `DatabaseMetaData`, where JDBC publishes database and driver capability information. An investigation usually begins with:

- `getDatabaseProductName()` and `getDatabaseProductVersion()` to identify the DBMS/version.
- `getDriverName()` and `getDriverVersion()` to record the compatibility target.
- `getTypeInfo()` to list SQL types advertised by the database/driver.
- `getColumns(...)` to inspect **actual column types** in tables.
- `getUDTs(...)` and `getAttributes(...)` when discovering user-defined types and driver-reported attributes.

### 3.1. Java Example Inspecting Type Metadata

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

public final class SqlTypeDiscovery {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println(
                "DBMS: " + meta.getDatabaseProductName()
                + " / " + meta.getDatabaseProductVersion()
            );
            System.out.println(
                "Driver: " + meta.getDriverName()
                + " / " + meta.getDriverVersion()
            );

            try (ResultSet types = meta.getTypeInfo()) {
                while (types.next()) {
                    int jdbcType = types.getInt("DATA_TYPE");
                    if (jdbcType == Types.ARRAY
                            || jdbcType == Types.STRUCT
                            || jdbcType == Types.DISTINCT
                            || jdbcType == Types.JAVA_OBJECT
                            || jdbcType == Types.SQLXML
                            || jdbcType == Types.OTHER) {
                        System.out.printf(
                            "type=%s, jdbcCode=%d, createParams=%s%n",
                            types.getString("TYPE_NAME"),
                            jdbcType,
                            types.getString("CREATE_PARAMS")
                        );
                    }
                }
            }
        }
    }
}
```

**Key takeaway:** `DATA_TYPE` is the JDBC type code from `java.sql.Types`, whereas `TYPE_NAME` is the type name advertised by the DBMS/driver. Type names matter when SQL requires specific syntax or casting; `Types.OTHER` is usually a cue to investigate further rather than **meaning the type is unusable**.

This is metadata inspection and **does not prove** every corresponding API will succeed. For example, `getTypeInfo()` may list an `ARRAY` type even when the driver does not implement `Connection.createArrayOf()` for your intended element type.

### 3.2. Inspecting Exact Schema Columns

To see how the driver recognizes the `tags` column of `customer_profiles`:

```java
try (Connection c = dataSource.getConnection()) {
    DatabaseMetaData meta = c.getMetaData();

    try (ResultSet cols = meta.getColumns(
            c.getCatalog(),
            null,                    // schemaPattern: adjust per environment
            "customer_profiles",     // tableNamePattern
            "tags"                   // columnNamePattern
    )) {
        while (cols.next()) {
            System.out.printf(
                "column=%s, jdbcCode=%d, dbType=%s, nullable=%d%n",
                cols.getString("COLUMN_NAME"),
                cols.getInt("DATA_TYPE"),
                cols.getString("TYPE_NAME"),
                cols.getInt("NULLABLE")
            );
        }
    }
}
```

Table and column name arguments are **patterns**, subject to DBMS casing rules and namespaces. If nothing is returned, do not assume the driver lacks support for the type: first check catalog, schema, metadata permissions, identifier quoting, and whether the DBMS folds casing when creating tables.

`getColumns()` reflects how the driver reports a specific column; a column with a type name like `jsonb` and code `Types.OTHER` may still be readable/writable via dedicated APIs. Conversely, a column reported as `Types.ARRAY` does not guarantee all element types or nested structures map properly.

### 3.3. Discovering UDTs and STRUCT Attributes

If the DBMS defines a structured type named `ADDRESS_TYPE`, you can try:

```java
try (Connection c = dataSource.getConnection()) {
    DatabaseMetaData meta = c.getMetaData();

    try (ResultSet udts = meta.getUDTs(
            c.getCatalog(),
            null,
            "ADDRESS_TYPE",
            new int[] { Types.STRUCT, Types.DISTINCT, Types.JAVA_OBJECT }
    )) {
        while (udts.next()) {
            System.out.printf(
                "UDT=%s, typeCode=%d%n",
                udts.getString("TYPE_NAME"),
                udts.getInt("DATA_TYPE")
            );
        }
    }

    try (ResultSet attrs = meta.getAttributes(
            c.getCatalog(), null, "ADDRESS_TYPE", "%"
    )) {
        while (attrs.next()) {
            System.out.printf(
                "attribute=%s, jdbcCode=%d, typeName=%s%n",
                attrs.getString("ATTR_NAME"),
                attrs.getInt("DATA_TYPE"),
                attrs.getString("ATTR_TYPE_NAME")
            );
        }
    }
}
```

Some drivers do not fully support UDT metadata or return partial results; cross-check against schema definitions and driver docs. **Empty metadata results alone do not prove a UDT does not exist.** For nested structures, also inspect each attribute's type and verify Java can read and write those attributes.

## 4. Inspecting Types on the Actual ResultSet Used by the Application

Catalog-level metadata tells you **what the schema defines**; `ResultSetMetaData` tells you how the driver recognizes **columns in a specific query result**. This is crucial when queries involve `CAST`, computed expressions, functions returning special types, or views.

```java
String sql = "SELECT tags, address FROM customer_profiles WHERE id = ?";

try (Connection c = dataSource.getConnection();
     java.sql.PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setLong(1, 101L);

    try (ResultSet rs = ps.executeQuery()) {
        java.sql.ResultSetMetaData columns = rs.getMetaData();

        for (int i = 1; i <= columns.getColumnCount(); i++) {
            System.out.printf(
                "label=%s, jdbcCode=%d, typeName=%s, javaClass=%s%n",
                columns.getColumnLabel(i),
                columns.getColumnType(i),
                columns.getColumnTypeName(i),
                columns.getColumnClassName(i)
            );
        }
    }
}
```

Keep in mind:

- JDBC column indices are **1-based**, not 0-based.
- `getColumnTypeName()` is often useful when `getColumnType()` returns `Types.OTHER`.
- `getColumnClassName()` is what the driver advertises for default `ResultSet.getObject()`; do not interpret it as a promise that every `getObject(index, SomeClass.class)` call is supported.
- To observe the actual runtime object, read a **test row** and check `getObject(...).getClass().getName()` only after confirming the value is not `null`.
- `PreparedStatement.getParameterMetaData()` can be helpful, though its accuracy for complex parameter types depends on the driver. Never substitute it for real binding tests.

With special types, the result may be `java.sql.Array`, `java.sql.Struct`, `String`, `byte[]`, a driver-specific class, or another Java type. Never hard-cast before verifying.

## 5. SQL ARRAY: Verify Both Reading and Writing

### 5.1. Write Path: createArrayOf and setArray

Suppose **the test DBMS actually supports** a table `profile_tags(profile_id, tags)` whose `tags` column is a SQL array of strings. After confirming the **SQL element type name** is `VARCHAR` for that environment, a standard JDBC example is:

```java
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class SqlArrayWriter {
    public static int insertTags(DataSource dataSource, long profileId,
                                 String[] tags) throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            // "VARCHAR" is the ELEMENT type name in the assumed DBMS.
            // A specific driver may require a different type name.
            Array array = c.createArrayOf("VARCHAR", tags);
            try {
                try (PreparedStatement ps = c.prepareStatement(
                        "INSERT INTO profile_tags(profile_id, tags) "
                      + "VALUES (?, ?)")) {
                    ps.setLong(1, profileId);
                    ps.setArray(2, array);
                    return ps.executeUpdate();
                }
            } finally {
                array.free();
            }
        }
    }
}
```

Limits and conditions:

- The first argument to `createArrayOf(baseTypeName, elements)` is the **element type name** accepted by the driver/DBMS, not necessarily the array column type or `"VARCHAR[]"`.
- `elements` is a Java array; the driver governs which element types, type conversions, `null`s, and multidimensional arrays are supported.
- `PreparedStatement.setArray(...)` binds SQL `ARRAY` per the JDBC API, yet whether the driver executes it successfully still requires testing.
- `java.sql.Array` **does not implement `AutoCloseable`**: once created, call `free()` to release any associated resources.
- The example runs a standalone `INSERT` under the supplied connection's auto-commit mode. If this operation participates in a multi-statement workflow, the orchestrating layer must share the same connection and transaction; never close a caller-owned connection inside a repository.

The example uses `finally` so `array.free()` runs even if `executeUpdate()` fails. If cleanup also fails, it could mask the earlier exception; production systems can use an `AutoCloseable` wrapper or record cleanup errors as suppressed exceptions to preserve diagnostics.

### 5.2. Read Path: getArray and getArray()

For the same verified schema, reading code may look like:

```java
import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class SqlArrayReader {
    public static List<String> readTags(DataSource ds, long profileId)
            throws SQLException {
        String sql =
            "SELECT tags FROM profile_tags WHERE profile_id = ?";

        try (Connection c = ds.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, profileId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return List.of(); // Example policy: no matching row.
                }

                Array array = rs.getArray("tags");
                if (array == null) {
                    return List.of(); // Example policy: SQL NULL.
                }

                try {
                    Object value = array.getArray();
                    if (!(value instanceof Object[] elements)) {
                        throw new SQLException(
                            "Driver did not return expected object array"
                        );
                    }

                    List<String> result = new ArrayList<>();
                    for (Object element : elements) {
                        if (element != null && !(element instanceof String)) {
                            throw new SQLException(
                                "ARRAY element type is not String"
                            );
                        }
                        result.add((String) element);
                    }
                    // Return a copied list; do not retain the Array locator.
                    return java.util.Collections.unmodifiableList(result);
                } finally {
                    array.free();
                }
            }
        }
    }
}
```

The example uses **Java 17+** for pattern matching `instanceof`. Here `Object[]` is expected because elements are strings, though a driver may return a different representation for integer arrays or custom types. Verify the element type before reusing this pattern. `unmodifiableList` preserves `null` elements; `List.copyOf(...)` would throw if the list contains `null`.

**Important:** "no row found", "SQL `NULL` column", and "empty array" are three distinct states. The example deliberately returns an empty list for the first two to keep the API simple. When business logic must distinguish them, return an explicit state result such as `Optional<List<String>>` for row presence or a DTO with a presence flag.

`Array.getArray()` may materialize all elements in memory. For large arrays, `Array.getResultSet()` is a JDBC option to iterate elements as rows if supported by the driver, yet **never assume** it streams without buffering. Close the `ResultSet` returned by `getResultSet()` before calling `array.free()`.

### 5.3. NULLs and Nested Structures

Cases to test separately:

| SQL Value or Element | What to Check |
| --- | --- |
| Entire column `tags IS NULL` | Does `getArray()` return `null`? Do you need to distinguish it from an empty array? |
| Empty SQL array | Does length 0 survive round-trip cleanly? |
| Element inside array is SQL `NULL` | Does the driver preserve `null` at the exact position? |
| Very large array | Does it exceed memory or protocol limits? |
| Nested / multidimensional arrays | Do both DBMS and driver support creating, binding, and reading them? |
| Array of SQL STRUCT | Are elements mapped accurately as `Struct`? |
| Driver returns a proprietary Java class | Is an adapter or proprietary API required? |

Supporting **one-dimensional string arrays** does not guarantee **nested arrays of STRUCTs** are supported as well.

## 6. SQL STRUCT and User-Defined Types

`java.sql.Struct` represents a SQL structured type consisting of one or more attributes. Basic APIs:

- `Struct.getSQLTypeName()`: type name.
- `Struct.getAttributes()`: returns attribute values in definition order.
- `Connection.createStruct(typeName, attributes)`: requests creating a SQL structured value.
- `PreparedStatement.setObject(...)`: can be used to bind `Struct` on supporting drivers.

Suppose a DBMS **already supports a UDT named `ADDRESS_TYPE`** with attributes `street`, `city`, and `postal_code` in order. This illustrates the concept—**there is no universal `CREATE TYPE` syntax** across all DBMSs.

```java
// Example within a valid connection/statement scope.
java.sql.Struct address = connection.createStruct(
    "ADDRESS_TYPE",
    new Object[] { "12 Main St", "Hà Nội", "100000" }
);

try (java.sql.PreparedStatement ps = connection.prepareStatement(
        "UPDATE customer_profiles SET address = ? WHERE id = ?")) {
    ps.setObject(1, address);
    ps.setLong(2, 101L);
    ps.executeUpdate();
}
```

**This code is not guaranteed to run on every driver.** Some drivers lack `createStruct()` support or require different type declarations/casts; even after creating a SQL value, binding behavior must be tested. Never swap attribute order based on Java field names without verifying the UDT definition.

Read path:

```java
Object raw = rs.getObject("address");
if (raw instanceof java.sql.Struct address) {
    System.out.println("SQL type: " + address.getSQLTypeName());
    Object[] values = address.getAttributes();
    // Read values in verified UDT order.
} else if (raw == null) {
    // SQL NULL column.
} else {
    // Driver returns a different Java type; check docs/adapter.
}
```

`Struct.getAttributes()` can return nested attributes: an attribute may be an `Array`, another `Struct`, or a driver-provided Java type. When traversing deeper, decode **according to the schema** and enforce depth/size bounds instead of forcing every attribute to `String`. If a nested `java.sql.Array` is received, release it with `free()` at the right time; `Struct` has no `free()` method in standard JDBC.

### 6.1. Mapping UDTs to SQLData

JDBC offers the `SQLData` interface and `Connection` type maps (`getTypeMap()`/`setTypeMap()`) to map certain SQL UDTs into custom Java classes. However, not every DBMS/driver fully supports this mechanism, especially for proprietary UDTs.

If using `SQLData`, verify:

1. `getSQLTypeName()` on the Java class matches the proper SQL UDT name.
2. `readSQL(...)` and `writeSQL(...)` handle attributes in the exact order and types.
3. The type map is configured on the right `Connection` without leaking state to future pool borrows.
4. Read paths, write paths, `NULL`s, and nested structures are all tested on the real driver.

**Do not pick `SQLData` merely because the interface exists.** When a driver offers a simpler adapter or the application only needs a DTO, converting from `Struct.getAttributes()` within the valid JDBC scope may be easier to control.

## 7. JSON, UUID, XML, and DBMS-Specific Types

### 7.1. JSON/JSONB Has No Single Universal Binding Across DBMSs

A DBMS may provide SQL `JSON` or `JSONB`, while JDBC reports the column as `Types.OTHER` or another code. Some drivers read it as `String`, others use custom wrappers. Calling `ps.setString(...)` may succeed or be rejected when a column demands typed JSON values, depending on the DBMS and cast syntax.

You may need one of these approaches:

- Bind values via `setObject(...)` using the Java type or SQL type documented by the driver.
- Use a controlled SQL cast, such as `CAST(? AS <valid DBMS JSON type>)`, with a **hardcoded type name never sourced from user input**.
- Use a per-DBMS adapter class or explicitly declare driver capabilities.
- Store JSON in a string column when system design permits, accepting differences in constraints and querying.

Simply serializing JSON to a string is **not enough** to ensure the DBMS accepts the payload or uses typed JSON indexes and operators properly. Also test validation, Unicode, numbers, dates/times, and JSON `null` versus SQL `NULL`.

### 7.2. UUID, Enum, Range, and Spatial

Other specialized types may be returned by `getObject()` as `java.util.UUID`, `String`, `byte[]`, vendor wrappers, or dedicated geometry objects. JDBC does not guarantee that every extension type maps to the same Java class across all drivers.

One strategy is **isolating the converter** in the persistence layer:

```java
Object raw = rs.getObject("external_id");

if (raw == null) {
    // SQL NULL per contract.
} else if (raw instanceof java.util.UUID id) {
    // Use UUID returned by the driver.
} else if (raw instanceof String text) {
    java.util.UUID id = java.util.UUID.fromString(text);
    // Convert only after format validation.
} else {
    throw new java.sql.SQLException(
        "external_id type is not supported by adapter: "
        + raw.getClass().getName()
    );
}
```

This snippet illustrates only the type-dispatch branches; in real code, the adapter method must **return the result** to the caller and handle malformed formats per contract. Never call `toString()` on arbitrary wrappers to silently substitute for canonical UUID/range/spatial formats.

### 7.3. SQLXML Is a Case with a Dedicated Interface

JDBC includes `SQLXML`, provided the DBMS/driver supports it. When supported, read via `ResultSet.getSQLXML(...)` and release with `SQLXML.free()`:

```java
java.sql.SQLXML xml = rs.getSQLXML("xml_payload");
if (xml != null) {
    try {
        // getCharacterStream() if supported by the driver.
        try (java.io.Reader reader = xml.getCharacterStream()) {
            // Read/parse content while ResultSet/Connection remain valid.
        }
    } finally {
        xml.free();
    }
}
```

When parsing XML into Java objects, configure parsers securely to prevent risks like XXE and enforce size and depth limits. `SQLXML.getString()` is simpler for small payloads but materializes the entire XML on the heap.

### 7.4. SQL NULL and setNull for Complex Types

Not every null value can be bound portably with `ps.setObject(index, null)`. In many cases, specify the type code and SQL type name:

```java
// Example; apply only when verified on the active driver/DBMS.
ps.setNull(2, java.sql.Types.ARRAY);

// For specific UDTs, some drivers require the SQL type name.
ps.setNull(3, java.sql.Types.STRUCT, "ADDRESS_TYPE");
```

`PreparedStatement.setNull(int, int, String)` and `setObject(...)` overloads carry type metadata, yet which JDBC codes and SQL type names a driver accepts must be tested. Never take type/identifier names from requests and concatenate them into SQL statements.

## 8. Distinguishing Unsupported APIs from Data or Permission Errors

When testing an advanced type, errors can stem from several causes:

| Signal | Interpretation to Consider | How to Handle |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` | Driver does not support the called method or feature | Select another API or fallback |
| `SQLException` with class `0A` SQLState (if present) | Likely feature not supported | Check driver docs and vendor error codes |
| SQL syntax error | Type/cast/syntax invalid for the DBMS | Fix SQL or adjust model; do not blame driver prematurely |
| Type-not-found error | Wrong type name, schema, privilege, or missing extension | Check type name and namespace |
| Type conversion error | Incompatible Java object or SQL value | Check element types, attributes, and `NULL` |
| Permission error | Database user lacks privileges on the type/table | Review grants and roles; avoid over-granting |
| Resource/limit error | Array too large, excessive LOB buffering, or message limits | Reduce payload size or pick another model |
| `getObject()` returns vendor-specific class | Driver uses a proprietary representation | Tested adapter with explicit dependency |

Do not write:

```java
try {
    // Execute operation with SQL ARRAY/STRUCT.
} catch (SQLException ignored) {
    // Wrong: treats every error as "unsupported" and swallows exceptions.
}
```

A `SQLException` may reflect a constraint violation, dropped connection, or failed transaction rather than a feature limitation. For **write** operations, never immediately retry with another storage model when commit state is uncertain; keep transactions consistent and know whether data may already have been persisted.

## 9. Verifying Capabilities via Round-Trip Testing

Metadata is the **discovery** step. Before adopting complex types in production, run controlled integration tests on the target DBMS/driver.

### 9.1. Recommended Verification Sequence

1. **Define the business need:** what problem do arrays, nested structures, JSON, UUID, or XML actually solve? Do you need to query internal attributes?
2. **Record versions:** DBMS, JDBC driver, Java runtime, schema/type definitions, and key configuration flags.
3. **Inspect metadata:** `getTypeInfo()`, `getColumns()`, `getUDTs()`, `ResultSetMetaData` where supported.
4. **Prepare test data:** an isolated schema containing valid rows, `NULL`, empty values, Unicode values, and large payloads.
5. **Test reading:** inspect what `getArray()`/`getObject()`/`getSQLXML()` return and whether nested content/types are complete.
6. **Test writing:** `createArrayOf()`/`createStruct()`/`setObject()` or proprietary APIs; read back on an independent connection and compare values.
7. **Test failures:** wrong element types, wrong UDT names, missing privileges, size limits exceeded, `NULL`, and post-`free()` usage.
8. **Test transactions and pools:** verify rollback of writes, successful commit, JDBC object cleanup, and connection state reset.
9. **Publish an evidence-backed support matrix:** document supported types/APIs and fallbacks per driver/DBMS version.

```mermaid
flowchart TD
    A["Inspect metadata"] --> B["Isolated test schema"]
    B --> C["Write with intended JDBC API"]
    C --> D["Read back on a fresh connection"]
    D --> E{"Preserves types, NULL, and nesting?"}
    E -->|"No"| F["Classify error; adjust adapter/fallback"]
    E -->|"Yes"| G["Test size limits and transactions"]
    G --> H["Record verified compatibility matrix"]
```

**Never experiment with risky DDL on a production database.** When testing SQL UDTs, array columns, or extensions, use an isolated database/schema with proper permissions and cleanup. On live applications, schema changes must go through proper migration pipelines.

### 9.2. Minimum Verification Matrix

| Case | Read | Write | Round-Trip | What to Record |
| --- | --- | --- | --- | --- |
| Short string SQL ARRAY | `getArray()` | `createArrayOf()` / `setArray()` | Compare order and elements | Element type name |
| Empty array | Verify length 0 | Construct empty array | Must not turn into SQL `NULL` | Driver behavior |
| Array containing `NULL` | Preserves null slot | Bind array with null | No missing elements | DBMS constraints |
| Simple SQL STRUCT | `getObject()`/`Struct` | `createStruct()`/`setObject()` | Compare attributes | SQL UDT name, order |
| Array of STRUCT | Nested read | Nested write | Compare multiple levels | Depth/type limits |
| JSON/JSONB | Actual Java type | Verified bind/cast | Compare JSON semantics | SQL NULL vs. JSON null |
| UUID | Actual class | Adapter/driver bind | Exact value preserved | Vendor class/encoding |
| XML | `SQLXML`/Reader | `setSQLXML()` | Unicode, secure parsing | `free()` and size bounds |
| Very large values | Streaming/memory | Message limits | Complete data intact | Heap/GC/timeouts |

A "Yes" cell in the matrix is meaningful only alongside **exact versions and methods used**. For instance, `getObject()` reading JSON does not prove `setObject()` with a `String` will write JSON back.

## 10. Designing Fallbacks When Special Types Fall Short

When a nested SQL type lacks full support, you do not have to force every environment onto a single JDBC call.

### Option A — Normalize into Relational Tables

For example, replace a SQL array `tags` with a child table:

```sql
CREATE TABLE profile_tags_relational (
    profile_id BIGINT NOT NULL,
    position_in_list INTEGER NOT NULL,
    tag VARCHAR(255) NOT NULL,
    PRIMARY KEY (profile_id, position_in_list)
);
```

When reading, use standard SQL with `PreparedStatement` and `ResultSet`, grouping rows by parent key. This avoids `Connection.createArrayOf()` compatibility issues and enables indexing/constraints on child rows, at the cost of a JOIN or extra query.

### Option B — JSON Column with a Dedicated Adapter

Suitable when the schema already uses JSON and needs flexible structure. Isolate DBMS/driver differences into a dedicated adapter and test:

- Serialization/deserialization and input validation.
- SQL NULL vs. JSON `null`.
- Parameter binding matching column types, casts, and extensions.
- Key-based querying/indexing if required by business logic.

Never call JSON "completely portable" merely because Java has JSON libraries; **SQL JSON operators, casting, and driver mappings still differ**.

### Option C — Flattened Business Fields in the Persistence Layer

Expand a SQL `STRUCT` into ordinary columns such as `street`, `city`, and `postal_code`, then assemble a Java record/DTO in code. This uses basic JDBC cleanly while forfeiting database-level UDT semantics; evaluate constraints, migrations, and query plans.

### Option D — Driver-Specific Adapter

If a specialized type is irreplaceable (spatial, range, enum, custom UDT), isolate vendor dependencies in a small class behind a shared Java interface. For example, behind a single `saveValue(...)` contract, each adapter handles appropriate bind/cast/getObject details while the rest of the application stays free of vendor classes.

**Base the choice on business requirements and total cost**, rather than assuming complex types are inherently better or worse than normalized relational tables.

## 11. Common Mistakes

| False Assumption | Consequence | Fix |
| --- | --- | --- |
| "The DB has SQL ARRAY, so `createArrayOf()` definitely works." | Runtime failure or unsupported driver error | Test the exact method on the real driver |
| "`getTypeInfo()` lists the type, so full read/write works." | Metadata does not reflect every execution path | Test round-trip, nested values, and nulls |
| "`Types.OTHER` means unreadable." | Overlooks supported driver features | Check `TYPE_NAME`, `getObject()`, and docs |
| "A JSON array is a `java.sql.Array`." | Casting errors | Distinguish JSON from SQL ARRAY |
| "`getObject()` returns the same Java class on every driver." | `ClassCastException` | Use adapters and check actual types |
| "Empty array, SQL NULL, and missing row are the same." | Loss of business state | Model the differences explicitly |
| "All `Struct.getAttributes()` elements are strings." | Type mismatches and lost nested values | Rely on schema/metadata and test |
| "Using `getArray().getArray()` is always heap-efficient." | Materializes large arrays in RAM | Evaluate size, `getResultSet()`, and real streaming |
| "Any `SQLException` means feature unsupported." | Swallows data/permission/transaction errors | Classify exceptions, SQLState, and vendor codes |
| "SQL type names from requests can go straight into SQL casts." | SQL injection risk via identifiers | Use fixed type lists or allowlists |
| "No need for `free()` because GC handles it." | Retains JDBC/driver resources | Release `Array`/`SQLXML` per lifecycle |
| "It ran in dev, so production behaves identically." | Version/config/driver mismatches | Maintain a matrix and run integration tests |

## 12. Practice Exercises

**Exercise 1 — Metadata or proof?** `DatabaseMetaData.getTypeInfo()` returns a `Types.ARRAY` row. What valid conclusion can you draw about `Connection.createArrayOf()`?

*Answer:* Only that the database/driver advertises an array type; you cannot conclude `createArrayOf()` supports the element type, values, and settings you need. You must test it directly.

**Exercise 2 — SQL NULL.** In `profile_tags`, one row has `tags IS NULL` and another has an empty array. Why might returning `List.of()` for both be inadequate?

*Answer:* Both states can carry different business meanings. The API must separate "no value present" from "array exists but is empty" when required.

**Exercise 3 — Nested UDT.** The driver returns a `Struct` for an address where one attribute is an `Array`. After reading it, what must you remember?

*Answer:* Decode per schema without forcing everything to strings; release any obtained `Array` objects via `free()` once finished while the connection remains valid.

**Exercise 4 — Proprietary JSON.** A legacy app reads JSON from the database as `String`. Can you assume `PreparedStatement.setString()` will write to a typed JSON column on every DBMS?

*Answer:* No. A SQL cast or dedicated adapter may be required, along with testing syntax, parameter types, and the specific DBMS/driver.

**Exercise 5 — Driver upgrade.** With the same schema, `getObject()` for a UUID column changes from `String` to `java.util.UUID` after a driver update. How do you reduce risk?

*Answer:* Use an adapter layer, inspect returned runtime types, and run round-trip tests per driver/DBMS combination; never hard-cast upfront.

**Exercise 6 — When to fall back?** A DBMS supports `ARRAY<STRUCT>`, yet the active driver cannot reliably bind or read the nested type. Name two alternatives.

*Suggestion:* Normalize into a keyed, ordered child table, or use a driver-specific adapter if reliably supported; typed JSON can also be considered when it meets business needs and is thoroughly tested.

## Conclusion

**Checking advanced SQL type support in JDBC is a process, not a yes/no question.** Start from the DBMS and schema, inspect `DatabaseMetaData` and `ResultSetMetaData`, and then verify **both reading and writing** with round-trip tests covering `NULL`, empty values, nesting, and realistic payload sizes. Standard interfaces such as `Array`, `Struct`, and `SQLXML` are useful, yet no guarantee every driver implements them completely. When support falls short, choose relational fallbacks, adapted JSON, or driver-specific integration layers while preserving transaction boundaries, access controls, and resource lifecycles. This approach lets Java applications leverage rich data types where beneficial while maintaining reliability and portability across environments.
