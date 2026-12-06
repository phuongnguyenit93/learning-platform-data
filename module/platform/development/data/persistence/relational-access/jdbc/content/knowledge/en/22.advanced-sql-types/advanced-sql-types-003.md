# Working with Struct and Structured Data Types in JDBC

Normally, a Java application using **JDBC** reads and writes individual simple SQL columns such as `BIGINT`, `VARCHAR`, `DECIMAL`, or `TIMESTAMP` via `PreparedStatement` and `ResultSet`. Some database management systems also allow defining **structured data types** (*SQL structured types*): a single value holding multiple attributes organized according to a declared SQL type, such as `ADDRESS_T` containing street, city, and postal code.

JDBC provides the `java.sql.Struct` interface to represent a structured SQL value, along with APIs such as `Connection.createStruct()`, `Struct.getAttributes()`, `PreparedStatement.setObject()`, and `ResultSet.getObject()`. This belongs to the **Advanced SQL Types** chapter of the **JDBC** module, focusing on bridging structured data with Java, handling SQL `NULL`, mapping user-defined types, verifying driver support, managing transactions, and designing maintainable data access code.

**Keep in mind before starting:** `Struct` is part of the standard JDBC API, but **a DBMS is not required to have a matching SQL type or provide full driver support**. Examples using Oracle's `OBJECT` type simply illustrate a system that supports structured types; when deploying on PostgreSQL, SQL Server, or MySQL, check the actual SQL types and mapping behavior.

## 1. How Does a Structured Type Differ from a Row in a `ResultSet`?

Suppose a customer table stores a shipping address consisting of three components:

```text
Customer
  ├─ id: 101
  └─ address
       ├─ street: "12 Nguyễn Huệ"
       ├─ city: "TP. Hồ Chí Minh"
       └─ postal_code: "700000"
```

There are at least two storage models:

**Plain column model:**

```sql
CREATE TABLE customer_contacts (
    customer_id BIGINT PRIMARY KEY,
    street VARCHAR(120),
    city VARCHAR(80),
    postal_code VARCHAR(20)
);
```

**Structured value model:** the database defines a **SQL type** such as `ADDRESS_T` and then uses a column of that type. Exact syntax depends on the DBMS; `CREATE TYPE` differs across products.

```text
customer_contacts
  customer_id | postal_address
  ------------+------------------------------------
  101         | ADDRESS_T("12 Nguyễn Huệ",
              |           "TP. Hồ Chí Minh", "700000")
```

In the second model, `postal_address` is **a single SQL value** composed of multiple attributes. When the driver maps that type according to standard JDBC, `ResultSet.getObject("postal_address")` may return an object implementing `java.sql.Struct`.

Distinguish three concepts:

| Element | Meaning | Uses `java.sql.Struct`? |
| --- | --- | --- |
| Regular SQL row | Set of multiple columns from a `SELECT` record | Usually read via `ResultSet` and mapped to a Java POJO/record |
| Structured SQL value | A column or parameter of a **user-defined type** containing multiple attributes | Can use `java.sql.Struct` if supported by the database/driver |
| Java `Address` object | Application-defined domain model | A separate POJO/record; becomes a SQL structured value only through a mapping step |

`Struct` **is not** a replacement for every `ResultSet`, nor is it a Java `record`. Treat it as a **data-exchange buffer at the JDBC boundary** between a SQL structured value and a Java object.

## 2. Foundational APIs: `Struct`, `Types.STRUCT`, and Value Lifecycle

The `java.sql.Struct` interface has two core operations:

```java
import java.sql.Struct;

String sqlTypeName = sqlStruct.getSQLTypeName();
Object[] attributes = sqlStruct.getAttributes();
```

- `getSQLTypeName()` returns the SQL type name of the structured value as identified by the driver, potentially including schema qualification or case rules.
- `getAttributes()` returns **an `Object[]` array in the order the attributes are declared in the SQL type**. The Java type of each element depends on its SQL type and the driver's conversion rules.
- `getAttributes(Map<String, Class<?>> map)` can use a **type map** to map nested structured attributes if supported by the driver.
- `java.sql.Types.STRUCT` is the JDBC type code for SQL structured types. It is a **type-descriptor constant**, not a value container.

Related APIs:

| API | Purpose | What to Verify |
| --- | --- | --- |
| `Connection.createStruct(sqlTypeName, attributes)` | Creates a `Struct` value from a SQL type name and attribute array | Does the driver support it? Are the type/schema name and attribute order right? |
| `PreparedStatement.setObject(index, value)` | Passes a `Struct` as a SQL statement parameter | Do the driver and target column accept the corresponding structured type? |
| `PreparedStatement.setObject(index, value, Types.STRUCT)` | Passes an object with an explicit JDBC type code | Are the overload and conversion supported by the driver? |
| `ResultSet.getObject(index/label)` | Retrieves a SQL value, possibly a `Struct` | Does the driver actually return `Struct` or a proprietary class? Could the SQL value be `NULL`? |
| `Struct.getAttributes()` | Reads each component of a retrieved value | Attributes are returned **positionally** and may contain `NULL` or nested UDTs |
| `Connection.getTypeMap()` / `setTypeMap()` | Manages mappings from SQL type names to Java classes implementing `SQLData` | Modifying the type map mutates connection state; consider connection pooling |

Creating a `Struct` via `createStruct()` **does not mean a record has been written to a table**. Only when an `INSERT`, `UPDATE`, or routine call executes successfully does the data participate in the connection's transaction.

## 3. Schema Example: Oracle Database `OBJECT` Type

To illustrate a real structured type, let us use an Oracle Database `OBJECT` type:

```sql
CREATE TYPE address_t AS OBJECT (
    street      VARCHAR2(120),
    city        VARCHAR2(80),
    postal_code VARCHAR2(20)
);
```

Create a table referencing the newly defined type:

```sql
CREATE TABLE customer_contacts (
    customer_id    NUMBER(19) PRIMARY KEY,
    postal_address address_t NOT NULL
);
```

This is **Oracle-specific DDL**, not cross-DBMS SQL DDL. Before applying it, ensure you have privileges to create types/tables and know which schema owns `ADDRESS_T`. Oracle uses specific rules for unquoted identifiers; type names in metadata may be reported in uppercase. If the type resides in another schema, consider schema-qualified names such as `APP.ADDRESS_T` depending on how the driver resolves names.

The `address_t` type here has **three ordered attributes**:

1. `street` — street string.
2. `city` — city string.
3. `postal_code` — postal code string.

Ordering is part of the `Struct` mapping contract. The three-element array passed from Java must follow this exact order. Reordering SQL definitions without updating Java can cause values to be placed in the wrong attributes, especially when multiple attributes share similar string types.

**Portability limits:** PostgreSQL has *composite types*, yet common JDBC drivers may represent them via `PGobject` or proprietary APIs rather than `java.sql.Struct` in all cases. MySQL does not provide an equivalent general structured object type to directly replace `ADDRESS_T`; SQL Server offers features such as user-defined types or table-valued parameters with distinct APIs. Using `Struct` in Java therefore must be verified directly against the **target DBMS, version, and driver**.

## 4. Writing a Structured Type: `Connection.createStruct()` and `PreparedStatement`

In real applications, use a Java domain object such as `Address` so the business layer does not manipulate `Object[]` directly:

```java
public final class Address {
    private final String street;
    private final String city;
    private final String postalCode;

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }
}
```

The DAO is responsible for **converting between the Java model and SQL**. In the next example, Java already has a `DataSource` configured for the database and table from Section 3.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Struct;

public final class AddressRepository {
    private static final String ADDRESS_SQL_TYPE = "ADDRESS_T";

    private final DataSource dataSource;

    public AddressRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long customerId, Address address)
            throws SQLException {
        if (address == null) {
            throw new IllegalArgumentException("address is required");
        }

        String sql =
                "INSERT INTO customer_contacts " +
                "(customer_id, postal_address) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            Object[] attributes = {
                    address.getStreet(),
                    address.getCity(),
                    address.getPostalCode()
            };

            Struct value = connection.createStruct(
                    ADDRESS_SQL_TYPE, attributes);

            statement.setLong(1, customerId);
            statement.setObject(2, value);

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new SQLException(
                        "Expected one inserted contact, got "
                        + affectedRows);
            }
        }
    }
}
```

Execution flow:

```text
Java Address
   │ street, city, postalCode
   ▼
Object[] matching ADDRESS_T declaration order
   │
   ▼
Connection.createStruct("ADDRESS_T", attributes)
   │
   ▼
Struct carrying SQL type + attributes
   │
   ▼
PreparedStatement.setObject(2, value)
   │
   ▼
INSERT into postal_address column
```

**Things to verify before using this code in production:**

- `Connection.createStruct()` is part of the standard API, but a driver may reject it with `SQLFeatureNotSupportedException`. If a driver requires a proprietary API to construct object types, isolate that dependency inside an adapter.
- `ADDRESS_SQL_TYPE` must match the type name recognized by the driver; a schema-qualified name or specific casing/formatting may be required.
- `Object[]` must have the exact **count, order, and compatible types** of the SQL attributes. `street`, `city`, and `postalCode` in the example are all strings, but if replaced with `DATE`, `NUMBER`, arrays, or nested objects, appropriate conversions are needed.
- `setObject(2, value)` binds the JDBC value's type; some drivers require `setObject(2, value, Types.STRUCT)` or another API. Do not assume every variant works everywhere.
- The example method runs a single `INSERT` on a self-borrowed connection. If a business operation writes across multiple tables in one transaction, **all operations must share the same `Connection`** owned by the transaction layer.
- Vietnamese strings passing through drivers also depend on character types, connection encoding, and database settings. Using `Struct` does not automatically solve Unicode issues.

## 5. Reading `Struct` from `ResultSet` and Converting to a Domain Object

When querying the `postal_address` column, a driver supporting JDBC structured types may return a `Struct`. Mapping should stay inside the DAO so the service receives only `Address`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Struct;
import java.util.Optional;

public final class AddressReader {
    private final DataSource dataSource;

    public AddressReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<Address> find(long customerId) throws SQLException {
        String sql =
                "SELECT postal_address " +
                "FROM customer_contacts WHERE customer_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Object raw = rs.getObject("postal_address");
                if (!(raw instanceof Struct)) {
                    // Column in this example is NOT NULL.
                    // If the driver returns a proprietary type, a different adapter is needed.
                    throw new SQLException(
                            "Expected JDBC Struct for postal_address");
                }

                Struct addressStruct = (Struct) raw;
                Object[] attributes = addressStruct.getAttributes();

                if (attributes.length != 3) {
                    throw new SQLException(
                            "ADDRESS_T must have three attributes");
                }

                Address address = new Address(
                        (String) attributes[0],
                        (String) attributes[1],
                        (String) attributes[2]);

                return Optional.of(address);
            }
        }
    }
}
```

How to call it:

```java
Address original =
        new Address("12 Nguyễn Huệ", "TP. Hồ Chí Minh", "700000");

AddressRepository writer = new AddressRepository(dataSource);
AddressReader reader = new AddressReader(dataSource);

writer.insert(101L, original);
Address loaded = reader.find(101L).orElseThrow(
        () -> new IllegalStateException("Address was not found"));

System.out.println(loaded.getCity()); // TP. Hồ Chí Minh
```

This snippet assumes no row exists yet for `customer_id = 101`. It also assumes the driver supports `Struct` and the `ADDRESS_T` SQL type has been created properly.

**Distinguishing a `NULL` value from `NULL` attributes:**

- If **the entire `postal_address` column** is SQL `NULL`, `ResultSet.getObject(...)` returns `null`, not a `Struct` containing three nulls. The example schema specifies `NOT NULL`, so this case would be unexpected there.
- If **the object value exists** but `city` is SQL `NULL`, `getAttributes()[1]` may be `null` while `getAttributes()` still has three elements.
- `getAttributes()` returns an `Object[]`. Casting to `String` fits only the example's `VARCHAR2` columns; for other SQL types, Java may receive `BigDecimal`, `Date`, `Timestamp`, `Struct`, or driver-specific classes.
- `Optional.empty()` in `find` represents **no matching row**, and should not automatically represent "row with a null object". If the column is nullable and the application needs to distinguish them, design a suitable result type.

Avoid returning `ResultSet` or connection-bound `Struct` instances to business layers when they can be converted into an independent DTO/POJO inside the DAO.

## 6. `SQLData`: Option for Directly Mapping a SQL Type to a Java Class

Using `Struct` and `getAttributes()` is **manual** positional mapping. JDBC also defines the `java.sql.SQLData` interface, working with `SQLInput` and `SQLOutput` to map a user-defined SQL type to a concrete Java class.

A simple implementation:

```java
import java.sql.SQLData;
import java.sql.SQLInput;
import java.sql.SQLOutput;
import java.sql.SQLException;

public final class AddressSqlData implements SQLData {
    private String sqlTypeName = "ADDRESS_T";
    private String street;
    private String city;
    private String postalCode;

    // No-arg constructor so the JDBC driver can instantiate it when reading.
    public AddressSqlData() {
    }

    public AddressSqlData(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    @Override
    public String getSQLTypeName() {
        return sqlTypeName;
    }

    @Override
    public void readSQL(SQLInput input, String typeName)
            throws SQLException {
        sqlTypeName = typeName;

        // Matches the declaration order in ADDRESS_T.
        street = input.readString();
        city = input.readString();
        postalCode = input.readString();
    }

    @Override
    public void writeSQL(SQLOutput output) throws SQLException {
        output.writeString(street);
        output.writeString(city);
        output.writeString(postalCode);
    }
}
```

`readSQL(...)` receives the attribute stream and reads **in exact order**; `writeSQL(...)` writes back in that same order. You cannot reorder fields in Java and expect the driver to match by variable name.

You can provide a custom type mapping when reading a `ResultSet`:

```java
import java.sql.ResultSet;
import java.util.HashMap;
import java.util.Map;

// Assumes ResultSet rs is positioned on a valid row and driver supports UDT maps.
Map<String, Class<?>> typeMap = new HashMap<>();
typeMap.put("APP.ADDRESS_T", AddressSqlData.class);

Object value = rs.getObject("postal_address", typeMap);

if (value instanceof AddressSqlData) {
    AddressSqlData address = (AddressSqlData) value;
    // Convert to domain object if needed.
}
```

You must use the **exact SQL type name** reported by the driver (including schema if required); `APP.ADDRESS_T` is an example name and is not guaranteed to match your actual environment.

Some drivers may not support `SQLData` mapping or `getObject(..., Map)` for specific UDTs. `Connection.getTypeMap()` / `setTypeMap()` are also standard APIs to configure mapping, but **modifying the map on a connection mutates connection state**: with connection pools, restore it afterward or prefer passing a per-call map when the driver supports it. Do not configure a global type map without checking its impact on other requests.

**Practical choice:** for a simple type with few attributes, `Struct.getAttributes()` plus an explicit mapper is usually easier to control. `SQLData` fits better when the driver has strong support and many UDTs must be mapped consistently, though it introduces coupling to SQL type names and attribute ordering.

## 7. Nested Structured Types and Collection Types

A SQL structured type may contain an attribute of **another structured type**, or attributes of advanced types such as arrays and LOBs depending on the DBMS.

Conceptual model example:

```text
ORDER_INFO_T
  ├─ order_id        NUMBER
  ├─ ship_to         ADDRESS_T
  │    ├─ street     VARCHAR
  │    ├─ city       VARCHAR
  │    └─ postal     VARCHAR
  └─ tags            ARRAY / collection type
```

One way to inspect attributes already converted by the driver:

```java
Object[] orderFields = orderStruct.getAttributes();

Object shipTo = orderFields[1];
if (shipTo instanceof Struct) {
    Struct nested = (Struct) shipTo;
    Object[] addressFields = nested.getAttributes();
    // Use each attribute per the ADDRESS_T type contract.
}

Object tags = orderFields[2];
if (tags instanceof java.sql.Array) {
    java.sql.Array sqlArray = (java.sql.Array) tags;
    try {
        Object arrayValue = sqlArray.getArray();
        // Inspect the actual Java type of arrayValue.
    } finally {
        sqlArray.free();
    }
}
```

This snippet assumes `orderStruct` holds an already-read `Struct`, the field order is `(order_id, ship_to, tags)`, and the driver supports these conversions. `java.sql.Array` is **a separate JDBC object from `Struct`** with a `free()` method to release resources, which is especially important for large data. If `Blob`/`Clob`/`SQLXML` are used, manage their lifecycles per each type's API.

When writing a nested `Struct`, you may need to create the child attribute's `Struct` first and place it into the parent attribute array. However, a driver might not fully support nested structures via `createStruct()` or may require vendor-specific APIs. For SQL collections, never assume `Object[]` automatically converts to an `ARRAY`; verify `Connection.createArrayOf()` and driver capabilities.

Deeply nested structures increase testing, conversion, and schema-evolution costs. If a structure contains multiple one-to-many collections or requires searching/indexing individual components, **relational tables with foreign keys** may be easier to manage.

## 8. Metadata Helps Discover Types, but Does Not Replace Testing

`DatabaseMetaData` provides APIs such as `getUDTs(...)` and `getAttributes(...)` to inspect user-defined types if supported by the driver:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

public static void inspectAddressType(Connection connection)
        throws SQLException {
    DatabaseMetaData metadata = connection.getMetaData();

    try (ResultSet types = metadata.getUDTs(
            null, "APP", "ADDRESS_T",
            new int[] { Types.STRUCT })) {

        while (types.next()) {
            System.out.println(
                    "UDT=" + types.getString("TYPE_NAME")
                    + ", SQL type=" + types.getInt("DATA_TYPE"));
        }
    }

    try (ResultSet attributes = metadata.getAttributes(
            null, "APP", "ADDRESS_T", "%")) {

        while (attributes.next()) {
            System.out.println(
                    "attribute=" + attributes.getString("ATTR_NAME")
                    + ", position=" + attributes.getInt("ORDINAL_POSITION")
                    + ", SQL type=" + attributes.getInt("DATA_TYPE"));
        }
    }
}
```

`"APP"` in the example is an assumed schema. Replace it with your actual schema and verify how the driver handles uppercase, lowercase, quoted identifiers, or UDTs across catalogs/schemas. Metadata may be restricted by catalog privileges or lack full support for proprietary types.

When receiving a `Struct`, you can check `getSQLTypeName()` and `getAttributes().length` before mapping. Still, checking attribute count alone **is not enough**: if two attributes of the same type swap positions, the mapper may still run without errors yet produce wrong data. **Round-trip tests** and explicit schema contracts are essential.

## 9. SQL `NULL`, Casting, and Mapping Errors

Situations that commonly cause errors when handling structured types:

| Situation | Risk | How to Handle |
| --- | --- | --- |
| Structured column is SQL `NULL` | `getObject(...)` returns `null`; casting to `Struct` or calling methods fails | Check `raw == null` before use; distinguish from missing row |
| An inner attribute is `NULL` | `getAttributes()[i]` may be `null` | Design DTO/validation to reflect nullability of each attribute |
| SQL attribute order changes | Values swapped silently across similarly typed fields | Schema versioning, metadata checks, and round-trip tests |
| Wrong schema or spelling in type name | `createStruct()` throws `SQLException` | Verify actual SQL type name, privileges, schema, and driver |
| Numeric/temporal type mismatch | `ClassCastException` or conversion error | Verify SQL type and actual Java class; convert explicitly |
| Driver does not support `Struct` | `SQLFeatureNotSupportedException` or driver-specific object | Use an appropriate adapter or alternative SQL model |
| Concurrent updates on structured column | Risk of overwriting sibling attributes | Transactions, version predicates, or appropriate locking |

Example when a column allows SQL `NULL` and needs clear differentiation:

```java
if (!rs.next()) {
    // No row found.
    return;
}

Object raw = rs.getObject("postal_address");
if (raw == null) {
    // Row exists, but the entire address value is SQL NULL.
} else if (raw instanceof Struct) {
    Struct value = (Struct) raw;
    Object[] attributes = value.getAttributes();

    // attributes[1] == null indicates a SQL NULL component.
} else {
    throw new SQLException(
            "Driver returned an unexpected structured value type");
}
```

Do not treat driver-internal Java class names as a universal contract across all DBMSs. Also avoid guessing Java types from SQL names like `NUMBER` or `DATE`: conversions vary by driver and configuration, especially for date/time, numeric precision, and time zones.

## 10. Updating One Attribute: Rewrite the Entire Structure or Operate in SQL?

If the `postal_address` column holds multiple attributes, changing just `city` typically has two approaches:

1. **Read `Struct` → rebuild attribute array → create new `Struct` → `UPDATE` the whole column**.
2. Use **DBMS-specific SQL syntax** to update or reconstruct the structured value on the database side.

Approach 1 is simple to express in JDBC, but carries a concurrency risk when two transactions read the old value, change different components, and write back the entire object: the later write may **overwrite** the earlier transaction's change. If using this approach, consider row locking, optimistic locking with a version column, or an appropriate transaction isolation level.

Approach 2 avoids pulling the full object into Java in certain scenarios, but syntax for manipulating structured-type attributes varies across databases. For instance, many systems allow object-field access expressions, yet updating a single component directly often must be rewritten per product. This is a trade-off between performance, correctness, and portability.

Do not assume storing an address as a `Struct` gives better searching, indexing, or partial updates than a **plain three-column SQL** model. Inspect execution plans, indexable options, and frequent business queries.

## 11. Transactions, Batching, and Resource Lifecycle

A `Struct` is merely an **input/output value** of a JDBC command. It does not create its own transaction. When business logic must save customer and address atomically:

- Obtain **one `Connection`** from `DataSource` and define clear transaction ownership.
- Start a transaction as needed and run all statements on the same connection.
- Call `commit()` once all statements succeed; call `rollback()` on failure and manage connection state before returning to the pool.
- Only restore `autoCommit` after the transaction ends; do not mechanically re-enable `autoCommit=true` if `rollback()` fails.
- Close `ResultSet` and `PreparedStatement` with `try-with-resources`, and do not retain connection-dependent resources after closing.

`PreparedStatement.addBatch()`/`executeBatch()` can be combined with `Struct` parameters if supported by the driver, but **do not infer from general batch support that UDT batching always works or returns identical update counts**. Test it specifically:

```java
String sql =
        "INSERT INTO customer_contacts " +
        "(customer_id, postal_address) VALUES (?, ?)";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (Contact contact : contacts) {
        Struct address = connection.createStruct(
                "ADDRESS_T", new Object[] {
                    contact.street(), contact.city(), contact.postalCode()
                });

        statement.setLong(1, contact.customerId());
        statement.setObject(2, address);
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
    // Inspect counts, errors, and transaction behavior on the actual driver.
}
```

This is **JDBC-focused Java pseudocode**, where `Contact` is a hypothetical model type exposing `customerId()`, `street()`, `city()`, and `postalCode()`. With Java records, these can be record accessors; with POJOs, substitute getters. Do not treat this snippet as a standalone program without defining `Contact` and managing `connection`.

When a batch fails, `BatchUpdateException` may provide `getUpdateCounts()` and `getNextException()`; results may be partial. If SQL writes have already executed on the server, never retry the entire batch without knowing per-item status, commit outcome, and business idempotency.

## 12. Portability and Maintenance Cost

A structured value model can be very convenient when:

- The database already has standardized object types shared across multiple routines and tables.
- Multiple attributes always travel together as one logical value.
- Business workflows live primarily in the database and the driver supports reliable mapping.
- Integration tests exist and SQL type versions are managed alongside application releases.

However, it also creates dependencies:

| Aspect | Questions to Ask |
| --- | --- |
| DDL and portability | Do other databases have an equivalent SQL type? If not, what is the alternative design? |
| JDBC driver | Are `createStruct()`, `getObject()`, `SQLData`, and nested type mapping supported in the target version? |
| Schema evolution | How many DAOs, procedures, views, and stored records are affected by adding or reordering attributes? |
| Performance | Are queries, filters, and sorting on attributes efficient and indexable? |
| Transactions | Could whole-object updates overwrite concurrent changes? |
| Privileges and migrations | Who holds privileges to create/alter types, deploy, and roll back migrations? |
| Testing | Are there round-trip, null, nested-type, and edge-case tests against a real DB? |

Comparing the options:

| Storage Model | Advantages | Trade-offs |
| --- | --- | --- |
| Multiple scalar columns in one table | Simple SQL, easy indexing/filtering, clear JDBC mappers | Attributes are not bundled as a single SQL value |
| Separate table linked by foreign key | Supports relationships and one-to-many collections, clear constraints | Requires JOINs and object-mapping logic |
| SQL structured type + `Struct` | Represents a multi-attribute value, integrates with routines/UDTs | Coupled to SQL type/driver, schema migrations, and positional mapping |
| JSON or DB-specific document type | Flexible when structure changes frequently | Query syntax, validation, indexing, and JDBC APIs are product-specific |

No single model fits every case. If you expect frequent database switches or heavy attribute-level querying, scalar columns or relational tables may fit better. If the database already uses SQL object types consistently with clear tooling and migrations, `Struct` can be a sound choice.

## 13. Round-Trip Testing on Real Drivers and Schemas

A **round-trip** test writes Java data into SQL and reads it back, comparing the retrieved value against expectations. For `Struct`, verify both structure and data semantics, not just that statements execute without throwing exceptions.

Minimum test cases:

| Test Case | What to Confirm |
| --- | --- |
| Address with all three fields populated | `getAttributes()` returns all three elements in the right order and values |
| Unicode string such as `"Đà Nẵng"` | No character/diacritic corruption through driver and SQL type |
| One null attribute | Preserves `NULL` at the right attribute if permitted by schema |
| Entire `postal_address` column null | Distinguishes an existing row with null column from no matching row |
| `CREATE TYPE` in another schema | Name `APP.ADDRESS_T`/schema resolves properly |
| Driver lacks `createStruct()` support | DAO reports feature error cleanly and has a clear alternative design |
| Swapped order of two same-type fields | Test detects mapping mismatch rather than merely checking array length |
| Concurrent updates | No lost updates under chosen invariants and isolation level |
| Multi-operation transaction | Mid-flight failure properly rolls back uncommitted operations |
| Batch with `Struct` | Success/failure handling and update counts match actual driver behavior |
| Nested types / arrays | Attributes and JDBC resources follow proper lifecycles |

**Hands-on exercises:**

1. Create `ADDRESS_T` and `customer_contacts` using your DBMS's syntax; if the DB does not support JDBC structured types, document that limitation and compare against scalar columns.
2. Using `DataSource`, `Connection.createStruct()`, and `PreparedStatement`, implement `AddressRepository.insert(...)`. Check what exception type is thrown if the driver rejects `createStruct()`.
3. Use `ResultSet.getObject()`, `Struct.getSQLTypeName()`, and `getAttributes()` to read data back. Compare the three attributes with the inputs.
4. Try `getUDTs()` and `getAttributes()` to cross-check SQL type name, attribute order, and types; note if metadata is incomplete.
5. Implement `AddressSqlData` and test `ResultSet.getObject(column, typeMap)` if supported by the driver. Compare clarity between manual `Struct` mapping and `SQLData` mapping.
6. Open two connections reading the same address, then update different components; examine the lost-update risk when rewriting the entire value.
7. Summarize in a table: **supported APIs**, **required type/schema names**, **round-trip results**, **transaction/batch behavior**, and **schema-change cost**.

## 14. Principles to Remember

1. **`Struct` represents a SQL structured value**, not a `ResultSet` or Java domain object.
2. **`Connection.createStruct()` and `getAttributes()` depend on the SQL type and driver**; do not assume all DBMSs share equivalent structured types.
3. **Attribute order is a critical contract.** Enforce it via schemas, mappers, and round-trip tests.
4. **Distinguish a `NULL` SQL object from `NULL` internal attributes**; design DAO return types accordingly.
5. **`SQLData` and type maps are advanced mapping options** that drivers may not support; manage connection state when calling `setTypeMap()`.
6. **Verify both transactions and batching** when passing structured values; never blindly retry writes when state is uncertain.
7. **Evaluate portability and maintenance cost** before choosing SQL structured types over standard relational tables and columns.

**Conclusion:** JDBC provides `java.sql.Struct` as a standard bridge for certain SQL structured data types. Using it effectively requires understanding the database's SQL type, mapping each attribute in matching order and compatible types, controlling transactions and resources, and **verifying on the actual driver** before relying on structured-data persistence.
