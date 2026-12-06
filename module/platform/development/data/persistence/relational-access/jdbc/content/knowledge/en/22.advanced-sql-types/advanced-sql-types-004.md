# Role of `SQLData`, `SQLInput`, and `SQLOutput` in JDBC

In JDBC, most applications exchange data using common SQL types such as `VARCHAR`, `BIGINT`, `DECIMAL`, `DATE`, and `TIMESTAMP`. `PreparedStatement.setXxx(...)` and `ResultSet.getXxx(...)` methods are usually sufficient for working with these types. Some databases also support **user-defined types** (UDTs), particularly **structured types** that hold multiple attributes within a single SQL value. When an application wants to represent such a structured type with a custom Java class, JDBC defines three collaborating interfaces: `SQLData`, `SQLInput`, and `SQLOutput`.

The key point is that **`SQLData` describes how to map a UDT value between SQL and Java; `SQLInput` reads attributes when the driver converts SQL to Java; `SQLOutput` writes attributes when the driver converts Java to SQL**. All three serve the driver's mapping mechanism; they do not replace `Connection`, `PreparedStatement`, `ResultSet`, or transaction management.

This lesson belongs to the **Advanced SQL Types** chapter of the **JDBC** module. It focuses on custom mapping of structured types with standard APIs, registering mappings, attribute ordering rules, resource lifecycles, driver support limits, and hands-on practice on relational databases.

After this lesson, you will be able to:

- State the exact responsibility of each interface: `SQLData`, `SQLInput`, and `SQLOutput`.
- Implement a Java class mapping a structured UDT, including a no-arg constructor and the three `SQLData` methods.
- Register a SQL type with a Java class using a *type map* and read values via `ResultSet.getObject(...)`.
- Use `PreparedStatement.setObject(...)` to write UDT values when the driver supports the corresponding mapping.
- Deliberately handle `NULL`, attribute order, nested types, and schema changes.
- Identify limitations regarding portability, performance, and JDBC driver support before using them in production.

## 1. The Problem: A Single SQL Value Containing Multiple Attributes

Suppose a system stores a shipping address as a structured type with three attributes:

```text
SQL UDT: ADDRESS_T
  street       VARCHAR(...)
  city         VARCHAR(...)
  postal_code  VARCHAR(...)

An ADDRESS_T value:
  ("12 Nguyễn Huệ", "TP. Hồ Chí Minh", "700000")
```

Some DBMSs can declare an object/structured type and use it as a column type. Example in **Oracle SQL syntax** (illustrative for a specific DB only):

```sql
CREATE TYPE address_t AS OBJECT (
    street      VARCHAR2(120),
    city        VARCHAR2(80),
    postal_code VARCHAR2(20)
);

CREATE TABLE customer_delivery (
    customer_id   NUMBER(19) PRIMARY KEY,
    address_value address_t
);
```

If the type is created in schema `APP_SCHEMA`, the qualified name may be `APP_SCHEMA.ADDRESS_T`. **Schema and type names must be replaced with the actual names** and follow the casing rules of the driver and DB. Many databases do not use this `CREATE TYPE ... AS OBJECT` syntax; some offer composite types with different JDBC mapping behavior. Specifically, SQL support for UDTs **does not mean** the driver necessarily supports `SQLData`.

For an `address_value` column, an application may receive `java.sql.Struct`, a driver-defined object, or a **developer-written Java class** if an appropriate mapping is configured. `SQLData` is the interface used for the third option.

### Mapping Flow When Reading and Writing

```text
                  READ: SQL -> Java

SELECT address_value
        |
  ResultSet.getObject(...) + type map
        |
   JDBC driver identifies UDT
        |
   Instantiates class implementing SQLData
        |
   readSQL(SQLInput, typeName)
        |
   Java object populated with read attributes

                  WRITE: Java -> SQL

new AddressSqlData(...)
        |
  PreparedStatement.setObject(...)
        |
   Driver identifies SQLData / SQL type name
        |
   writeSQL(SQLOutput)
        |
   UDT value bound to SQL statement
```

This is a **flow of responsibilities**, not a guarantee of every driver's internal algorithm. The driver decides how to create streams, convert each attribute, transmit data, and communicate with the DB.

## 2. Distinct Roles of the Three Interfaces

| JDBC Interface | Who Typically Implements It? | When Is It Used? | Responsibility |
| --- | --- | --- | --- |
| `java.sql.SQLData` | **Developer** implements it in the mapping class | When the driver reads/writes a custom-mapped SQL UDT | Declares the SQL type name, reads and writes the value's attributes |
| `java.sql.SQLInput` | **Driver** provides the stream object | Driver calls `SQLData.readSQL(...)` | Sequentially reads each UDT attribute from SQL into Java types |
| `java.sql.SQLOutput` | **Driver** provides the stream object | Driver calls `SQLData.writeSQL(...)` | Sequentially writes each attribute from Java into SQL representation |

`SQLInput` and `SQLOutput` are not streams that developers manually open from files or sockets. In custom mapping, the application primarily **implements `SQLData`**; the driver passes `SQLInput` or `SQLOutput` into the appropriate callback. Nor are they **`ResultSet` or `PreparedStatement`**: calling `readString()` on `SQLInput` advances to the next attribute of **the same UDT value**, not the next row in a query result.

### Three-Method Contract of `SQLData`

```java
public interface SQLData {
    String getSQLTypeName() throws SQLException;

    void readSQL(SQLInput stream, String typeName)
            throws SQLException;

    void writeSQL(SQLOutput stream)
            throws SQLException;
}
```

| Method | Meaning |
| --- | --- |
| `getSQLTypeName()` | Returns the SQL UDT name represented by the Java object; often requires the schema-qualified name |
| `readSQL(stream, typeName)` | Receives the UDT value read by the driver from the DB; calls `stream.readXxx()` **in the exact order of SQL UDT attributes** |
| `writeSQL(stream)` | Writes Java attributes back to the stream via `stream.writeXxx()` **in the exact SQL type order** |

The `typeName` argument in `readSQL` is the SQL type name passed by the driver. The mapping class can store this name to return from `getSQLTypeName`; when instantiating a new object for writing, the corresponding SQL type name must be known in advance.

## 3. Implementing a `SQLData` Java Class

The following example maps the three attributes of SQL type `ADDRESS_T`. The class is kept **public** with a **public no-arg constructor** so the driver can instantiate it when reading a UDT value. This is a practical requirement of JDBC's reflective mapping mechanism for `SQLData` classes.

Example file `AddressSqlData.java`:

```java
import java.sql.SQLData;
import java.sql.SQLInput;
import java.sql.SQLOutput;
import java.sql.SQLException;

public final class AddressSqlData implements SQLData {
    // Replace APP_SCHEMA with the actual schema of ADDRESS_T.
    public static final String SQL_TYPE_NAME = "APP_SCHEMA.ADDRESS_T";

    private String sqlTypeName = SQL_TYPE_NAME;
    private String street;
    private String city;
    private String postalCode;

    // Driver requires an accessible constructor when mapping SQL -> Java.
    public AddressSqlData() {
    }

    // Application constructor used when preparing a value to write to the DB.
    public AddressSqlData(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    @Override
    public String getSQLTypeName() throws SQLException {
        return sqlTypeName;
    }

    @Override
    public void readSQL(SQLInput input, String typeName)
            throws SQLException {
        this.sqlTypeName = typeName;

        // Read ORDER must match the ADDRESS_T declaration.
        this.street = input.readString();
        this.city = input.readString();
        this.postalCode = input.readString();
    }

    @Override
    public void writeSQL(SQLOutput output) throws SQLException {
        // Write ORDER must match the ADDRESS_T declaration.
        output.writeString(street);
        output.writeString(city);
        output.writeString(postalCode);
    }

    public AddressSnapshot toSnapshot() {
        return new AddressSnapshot(street, city, postalCode);
    }

    // Immutable object for business / API layers.
    public record AddressSnapshot(
            String street, String city, String postalCode) {
    }
}
```

In `readSQL`, the three `readString()` calls do not look up attributes by name; **each call consumes the next attribute** from the stream. Since the SQL type declares `street`, `city`, `postal_code`, the right order is reading `street` first, `city` second, and `postal_code` third. `writeSQL` must emit them in that exact same order.

A very dangerous bug is accidentally swapping `city` and `postalCode` when both are `VARCHAR`: the program may **throw no type-conversion error** yet persist corrupted data. Therefore, when a SQL type has multiple attributes of the same kind, round-trip read–write testing is especially important.

### Why Is `SQLData` Not Immutable Itself?

`readSQL` is called by the driver **after instantiating the object** and is responsible for assigning the read attributes. Hence, a `SQLData` class typically has mutable fields internally. A standard Java `record` has `final` components, making it unsuitable for the driver to invoke a no-arg constructor and populate fields sequentially through `readSQL` as in this pattern.

You can keep `AddressSqlData` in the JDBC layer and convert it to an immutable `AddressSnapshot` before returning data to the business layer. This separates **JDBC transfer objects** from **read-only data models**; never assume any `SQLData` class is immutable just because it maps a SQL value.

## 4. Registering the Mapping from SQL Type Name to Java Class

The driver needs to know which SQL UDT name maps to `AddressSqlData`. JDBC supports a **type map**: a `Map<String, Class<?>>` mapping **SQL type names** to **Java classes** implementing `SQLData`.

```java
import java.sql.Connection;
import java.util.HashMap;
import java.util.Map;

Map<String, Class<?>> typeMap =
        new HashMap<>(connection.getTypeMap());

typeMap.put(
        AddressSqlData.SQL_TYPE_NAME,
        AddressSqlData.class);

connection.setTypeMap(typeMap);
```

This snippet assumes `connection` is an open JDBC `Connection` and the driver supports `getTypeMap`/`setTypeMap`. Copying with `new HashMap<>(...)` avoids mutating the map returned by the driver directly. Not every driver accepts modifying the type map; some may throw `SQLFeatureNotSupportedException` or `SQLException`.

To avoid mutating `Connection` state, JDBC also offers overloads for reading objects with an **explicit type map**:

```java
Object value = resultSet.getObject("address_value", typeMap);
// Or: resultSet.getObject(columnIndex, typeMap)
```

For a SQL UDT and a driver supporting custom mapping, an appropriate mapping allows `getObject` to return an `AddressSqlData` populated via `readSQL`. Without a matching mapping, a driver might return a `Struct` or vendor-specific class; **never cast directly to `AddressSqlData` before checking the actual runtime type**.

A few registration notes:

- **Match the exact SQL type name** as published by the driver: schema, type name, casing rules, and quoted identifiers.
- A type map has **per-connection scope**; configuring connection A does not automatically apply to connection B in a pool.
- With connection pools, changing a connection's type map state must be managed like other session state; do not assume the pool automatically resets all attributes.
- `getObject(column, map)` is often preferable when only one query needs a special mapping and the driver supports that overload.
- Do not create type maps for primitive SQL types like `INTEGER`, `VARCHAR`, or `DECIMAL`; they already have standard JDBC getters and setters.

## 5. JDBC Example: Reading a UDT Value into a Java Object

Suppose the `customer_delivery` table has column `address_value` of type `ADDRESS_T` and primary key `customer_id`. The following repository retrieves a customer using parameterized SQL, asks the driver to map the UDT column, and converts the JDBC object into an immutable snapshot.

Example file `DeliveryAddressRepository.java` (Java 17 or later):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class DeliveryAddressRepository {
    public record CustomerAddress(
            long customerId,
            AddressSqlData.AddressSnapshot address) {
    }

    private final DataSource dataSource;

    public DeliveryAddressRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public Optional<CustomerAddress> findById(long customerId)
            throws SQLException {
        String sql = """
                SELECT customer_id, address_value
                FROM customer_delivery
                WHERE customer_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            Map<String, Class<?>> typeMap =
                    new HashMap<>(connection.getTypeMap());
            typeMap.put(AddressSqlData.SQL_TYPE_NAME, AddressSqlData.class);

            statement.setLong(1, customerId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty(); // No customer row exists.
                }

                Object raw = result.getObject("address_value", typeMap);

                if (raw == null) {
                    // Row exists, but the UDT value in the column is SQL NULL.
                    return Optional.of(new CustomerAddress(customerId, null));
                }

                if (!(raw instanceof AddressSqlData mapped)) {
                    throw new SQLException(
                            "Driver did not map ADDRESS_T to AddressSqlData");
                }

                return Optional.of(new CustomerAddress(
                        customerId, mapped.toSnapshot()));
            }
        }
    }
}
```

Here, `Optional.empty()` means **no row matched `customer_id`**. In contrast, `Optional.of(new CustomerAddress(id, null))` means a row exists whose `address_value` column is SQL `NULL`. These two situations differ and should be reflected in the data-access API.

When `ResultSet.getObject("address_value", typeMap)` is supported, the driver recognizes the UDT name, instantiates `AddressSqlData`, and calls `readSQL(SQLInput, typeName)` to populate the three attributes. After `toSnapshot()` is called, business code works with an immutable copy without holding `ResultSet` or `Connection` open.

**Limitations of the example:** Oracle type-name syntax and driver mapping behavior must be verified via integration tests against the target DB. If the driver only returns a `Struct`/vendor-specific value or does not support `getObject(..., Map)`, the example throws an error rather than performing an unsafe cast. In a real project, a dedicated `Struct` mapping branch can be added once the driver's contract is confirmed.

## 6. JDBC Example: Writing `SQLData` with `SQLOutput`

When an object implementing `SQLData` is bound to a SQL UDT parameter, a driver **that supports this feature** can use `getSQLTypeName()` to determine the SQL type and call `writeSQL(SQLOutput)` to sequentially convert Java attributes into SQL values.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public static int updateAddress(
        DataSource dataSource,
        long customerId,
        AddressSqlData.AddressSnapshot snapshot) throws SQLException {

    Objects.requireNonNull(snapshot, "snapshot");

    String sql = """
            UPDATE customer_delivery
            SET address_value = ?
            WHERE customer_id = ?
            """;

    AddressSqlData address = new AddressSqlData(
            snapshot.street(), snapshot.city(), snapshot.postalCode());

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setObject(1, address);
        statement.setLong(2, customerId);
        return statement.executeUpdate();
    }
}
```

This snippet is an **illustrative static method** that can be placed in a utility or repository class with the corresponding imports. `setObject(1, address)` illustrates the standard write path when the driver supports binding `SQLData` objects for the SQL type. Some drivers require a different binding approach, `Struct`, an explicit type name, or vendor-specific APIs; if unsupported, `setObject` may throw `SQLException`. Do not treat reading via a type map as proof that writing via `setObject` will succeed.

`SQLOutput` **does not update rows in a table**. It only writes the UDT attribute representation for the driver. The actual `UPDATE` is executed by `PreparedStatement.executeUpdate()`; committing or rolling back belongs to `Connection`'s transaction. If writing the address is part of a multi-table update workflow, share the **same `Connection` with `autoCommit = false`** and place `commit()`/`rollback()` at the business boundary.

### Visualizing How `writeSQL` Is Invoked

```text
AddressSqlData("12 Nguyễn Huệ", "TP. Hồ Chí Minh", "700000")
             |
       setObject(1, address)
             |
          JDBC driver
             |
      getSQLTypeName() -> APP_SCHEMA.ADDRESS_T
             |
        writeSQL(output)
             |
    writeString(street)
    writeString(city)
    writeString(postalCode)
             |
  Bind a SQL ADDRESS_T value
             |
    executeUpdate() / transaction
```

**Never call `new SQLOutput(...)` or manually `close()` streams inside `AddressSqlData`.** The driver owns the streams and orchestrates conversion. Application code only calls `setXxx`/`getXxx` methods and manages `Connection`, statements, and result sets via `try-with-resources`.

## 7. Attribute Order Is Part of the SQL–Java Contract

Compare the three layers of information that must stay aligned:

| Position | SQL Attribute in `ADDRESS_T` | `readSQL` | `writeSQL` |
| ---: | --- | --- | --- |
| 1 | `street` | `input.readString()` → `street` | `output.writeString(street)` |
| 2 | `city` | `input.readString()` → `city` | `output.writeString(city)` |
| 3 | `postal_code` | `input.readString()` → `postalCode` | `output.writeString(postalCode)` |

Suppose a migration alters the UDT definition to `street`, `postal_code`, `city`, while Java still uses the old order. Because all three attributes are strings, mapping might not throw an exception immediately; instead `city` and `postalCode` get swapped silently. This shows that **UDT schemas and `SQLData` code must be versioned, tested, and updated together**.

Rules when writing `readSQL`/`writeSQL`:

1. Read and write the **exact count, types, and order** of the actual SQL attributes.
2. Do not rely on Java field order returned by reflection; explicitly write every `readXxx`/`writeXxx` call.
3. If the SQL UDT changes structure, update the mapping and run two-way tests; never expect the driver to match Java attribute names automatically.
4. For complex or nested attributes, use the corresponding read/write methods and ensure the type map can map child UDTs as needed.
5. Never silently assign default values when attributes are missing without an explicit business rule.

### `SQLInput` Is a Sequential Stream

Typical `SQLInput` methods:

| Method | Java Type Read | Notes |
| --- | --- | --- |
| `readString()` | `String` | Suits string attributes; may return `null` |
| `readInt()`, `readLong()` | `int`, `long` | If SQL `NULL`, check `wasNull()` to distinguish from `0` |
| `readBigDecimal()` | `BigDecimal` | Suits exact `DECIMAL`/`NUMERIC` values |
| `readDate()`, `readTimestamp()` | JDBC date/time types | Convert to `java.time` per data semantics and driver behavior |
| `readObject()` | `Object` | Used when a SQL attribute is a complex mapped value; verify actual runtime type |
| `readArray()`, `readBlob()`, `readClob()` | Specialized SQL objects | May require separate SQL resource management per driver contract |
| `wasNull()` | `boolean` | Reports whether the **most recently read attribute** was SQL `NULL` |

Example of a nullable numeric attribute `apartment_no` in another UDT:

```java
int rawApartmentNo = input.readInt();
Integer apartmentNo = input.wasNull() ? null : rawApartmentNo;
```

Here `input` is the `SQLInput` passed into `readSQL`. You must call `wasNull()` **immediately after** the corresponding `readInt()`, before reading the next attribute. Do not use `0` to represent SQL `NULL`, because `0` may be valid data. For reference types like `String` or `BigDecimal`, read methods typically return `null` directly.

### `SQLOutput` Writes in the Same Sequence

Corresponding methods include `writeString`, `writeInt`, `writeLong`, `writeBigDecimal`, `writeDate`, `writeTimestamp`, `writeArray`, `writeBlob`, `writeClob`, and `writeObject(SQLData)` for nested UDT values when supported by the driver. Choosing the right `writeXxx` depends on the SQL type of the **attribute being written**, not arbitrarily on how Java displays it.

Partial `writeSQL` example for a UDT with two attributes—an integer quantity and a decimal unit price:

```java
// Inside writeSQL, matching the UDT definition order:
output.writeInt(quantity);
output.writeBigDecimal(unitPrice);
```

When writing `NULL` values, verify the appropriate method and driver support for that attribute type. In particular, primitive writers like `writeInt(int)` cannot accept `null`; do not silently convert `null` to `0` and pretend semantics are preserved. A model with many nullable primitive attributes may need a different conversion strategy, `Struct`, or vendor-specific APIs tested against the target DB.

## 8. How Does `SQLData` Differ from `Struct` and Standard JDBC Getters?

JDBC offers two primary paths for working with a SQL structured value:

| Criterion | `java.sql.Struct` | Class Implementing `SQLData` |
| --- | --- | --- |
| Java object type | Generic JDBC interface | Application-defined class |
| Attribute access | `getAttributes()` returns `Object[]` | Class with concrete Java fields and methods |
| Type map needed | Not necessarily for raw structure; nested attributes may need a map | Requires UDT name → Java class mapping or map-accepting read overload |
| Read/write ordering | Application interprets `Object[]` indices manually | `readSQL`/`writeSQL` encapsulate sequential logic |
| Strength | Structural inspection, dynamic data handling | Clear application types, reusable mapping logic |
| Limitation | Manual casting per attribute and schema handling | Depends on driver/DB UDT mapping support |

Example reading `Struct` when the driver returns the generic type:

```java
Object raw = rs.getObject("address_value");

if (raw instanceof java.sql.Struct structure) {
    System.out.println("Type: " + structure.getSQLTypeName());
    Object[] attributes = structure.getAttributes();

    // Object[] indices are 0-based.
    // Check length and types before using.
    if (attributes.length != 3) {
        throw new SQLException("Unexpected ADDRESS_T attribute count");
    }
    String street = (String) attributes[0];
    String city = (String) attributes[1];
    String postalCode = (String) attributes[2];
}
```

Here, `rs` is an open `ResultSet` and the snippet assumes the driver returns a `Struct` with three `String` attributes. `Struct.getAttributes()` cannot tell you that `attributes[1]` is `city` unless the application knows the schema. Nor is there any guarantee every UDT is converted to `java.sql.Struct` by the driver; it is **an alternative to test**, not a universal fallback.

For common SQL types like `DECIMAL(12,2)` or `VARCHAR`, continue using `rs.getBigDecimal(...)`, `rs.getString(...)`, `statement.setBigDecimal(...)`, and `statement.setString(...)`. Using `SQLData` for every column adds unnecessary complexity with no benefit.

### Do Not Confuse Structured UDTs with JSON or Vendor-Specific Types

Many DBMSs offer JSON, XML, UUID, array, geography, or enum types. A complex column **is not automatically a structured SQL UDT mapped via `SQLData`**. For instance, JSON may be returned as a string, `SQLXML`, or vendor-specific object depending on the DB; UUID might use `getObject(..., UUID.class)` on supporting drivers. Choose APIs based on the actual SQL type and driver docs rather than forcing every advanced type through `SQLInput`/`SQLOutput`.

## 9. `NULL`, Mapping Errors, and Transactions

### Distinguishing a `NULL` UDT Value from a `NULL` Internal Attribute

The `address_value` column itself can be SQL `NULL`—in which case `ResultSet.getObject(...)` may return `null`, and the driver **does not need to instantiate `SQLData`**. Conversely, the `ADDRESS_T` value may exist while an internal attribute (such as `postal_code`) is `NULL`; then `readSQL` still reads the structured value and `input.readString()` for that attribute may return `null`.

```text
SQL NULL in address_value column
    -> No ADDRESS_T value
    -> ResultSet.getObject(...) == null

ADDRESS_T("12 Nguyễn Huệ", "TP. Hồ Chí Minh", NULL)
    -> Structured value exists
    -> Java AddressSqlData, postalCode == null
```

The Java class and business rules must interpret both cases accurately. Never fabricate empty strings to replace SQL `NULL` unless explicitly required by a conversion rule.

### Misordered or Mismatched Attribute Types

`readSQL` and `writeSQL` declare `throws SQLException`. If the driver cannot convert data or attribute counts/types mismatch, a `SQLException` may be thrown. However, with two attributes of compatible types (two strings, two numbers), wrong ordering might **raise no technical error** while silently corrupting data. Thus, verify **actual output values**, not merely the absence of exceptions.

When using `PreparedStatement.setObject(...)` with `SQLData`, if a SQL write is part of a multi-step workflow, handle conversion errors just like other transaction errors. For example:

```java
connection.setAutoCommit(false);
try {
    // PreparedStatement.setObject(..., SQLData), executeUpdate(), and
    // other statements on THIS SAME connection.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

This snippet is an illustrative transaction pattern assuming the caller owns the connection. On a `Connection` managed by a transaction manager, lower layers must not unilaterally alter `autoCommit`, commit, or roll back the entire transaction. `SQLData` only handles converting **one value**; it does not control atomicity across SQL statements.

## 10. JDBC Driver Support Limits

Not all databases support structured SQL UDTs, and not all drivers supporting UDTs fully support `SQLData`/type-map mapping. Verify against the **exact product, DB version, and driver version**.

| Situation | How to Handle |
| --- | --- |
| DB has no compatible structured type | Use plain SQL columns or an appropriate child-table design |
| Driver does not support `getTypeMap`/`setTypeMap` | Consider `getObject(column, map)` if supported, or vendor-specific APIs |
| `getObject` does not return the `SQLData` class despite a map | Check SQL type name, schema, casing, and actual mapping support |
| Reading works, but `setObject` fails to write UDT | Check driver binding APIs, `Struct`, or specialized APIs instead of guessing casts |
| `SQLFeatureNotSupportedException` | The JDBC feature used is unsupported by the driver; adopt another implementation path |
| `SQLException` due to wrong type name or attributes | Verify DDL, schema, type map, attribute order/types, and SQL error details |
| Driver returns a vendor-specific type | Convert only after verifying that type's contract; avoid blind casts |
| DDL changes UDT attribute order | Update `readSQL`/`writeSQL` and run round-trip tests before deploying |

Some drivers may require configuration, privileges on the SQL type, or proprietary object factories. You can use `Connection.getMetaData()` to inspect product/version info, or `DatabaseMetaData.getUDTs(...)` to explore published UDTs. However, **metadata showing a UDT exists does not prove the driver supports two-way custom mapping**; only real read/write tests confirm that.

Example using metadata (with catalog/schema/type patterns tailored to the DB):

```java
try (Connection connection = dataSource.getConnection();
     ResultSet types = connection.getMetaData().getUDTs(
             null, "APP_SCHEMA", "ADDRESS_T", null)) {

    while (types.next()) {
        System.out.println(types.getString("TYPE_NAME"));
        System.out.println(types.getInt("DATA_TYPE"));
    }
}
```

`getUDTs(...)` returns a `ResultSet` containing driver-reported metadata. An empty result may mean the DB does not expose the UDT under the queried schema/pattern or the driver lacks full metadata support; do not conclude the UDT definitely does not exist. Check privileges, casing, schema/catalog, and driver documentation.

## 11. Performance, Maintainability, and Model Selection

Custom mapping is convenient when a structured UDT serves as a shared contract across many tables or queries. However, it shifts extra responsibilities onto the development team: type maps, constructors, driver compatibility, UDT versioning, and conversion testing.

Practical principles:

1. **Choose the data model first:** if three attributes are frequently filtered, indexed, or updated individually, three SQL columns or a normalized relational table may suit better than a structured UDT.
2. **Keep mapping classes small and focused:** `SQLData` should only convert attributes—no HTTP calls, no DB queries, and no complex business logic inside `readSQL`/`writeSQL`.
3. **Avoid creating a new type map per row:** register or prepare the map once per query/connection as appropriate; avoid redundant work inside loops over thousands of records.
4. **Separate mapping objects from business models:** convert mutable JDBC objects into immutable snapshots or DTOs before returning from repositories when needed.
5. **Keep resource lifecycles short:** use `try-with-resources` for `ResultSet`, statements, and `Connection`; the driver manages `SQLInput`/`SQLOutput`.
6. **Measure on the target DB:** mapping millions of complex objects can consume CPU and memory. Choose UDT mapping only when it meaningfully simplifies the model or reduces errors.

### When Should You Use `SQLData`?

| Scenario | Recommendation |
| --- | --- |
| DB has stable SQL structured UDTs used across many queries | Consider `SQLData` if the driver has solid custom-mapping support |
| App needs to inspect dynamic structures without known Java classes | `Struct` or vendor-specific APIs may fit better |
| Columns are plain `VARCHAR`, `DECIMAL`, `DATE` | Use standard JDBC getters and setters |
| Columns are JSON/UUID/array not mapped as structured SQL UDTs | Use the JDBC API or extension matching each specific type |
| App must run across multiple DBs lacking shared UDT support | Prefer portable column/relational designs or DB-specific conversion layers |
| UDT structure changes frequently | Weigh schema change, mapping class, and migration costs |

## 12. Testing `SQLData` Mapping on a Real Driver

A valid test must verify **correct data**, **correct SQL type**, **correct attribute order**, and **both read/write paths**. Merely compiling `AddressSqlData` does not prove the driver will use it.

| Test Case | Expected Result |
| --- | --- |
| Register `APP_SCHEMA.ADDRESS_T` → `AddressSqlData` | Driver applies the mapping cleanly or clearly reports lack of support |
| Read row with three-attribute UDT | `street`, `city`, and `postalCode` have exact values and positions |
| Write UDT via `setObject` and read back | All three attributes are preserved across a round trip on the target DB/driver |
| UDT column is SQL `NULL` | Reader distinguishes a row with `NULL` column from a missing row |
| UDT exists with a `NULL` string attribute | `SQLData` object exists; the corresponding attribute is `null` |
| Two string attributes have distinct values | Detects swapping `city` and `postalCode` |
| Type map omitted | Observe default Java type returned by driver; avoid arbitrary casts |
| Wrong schema/type name | Mapping fails or returns unexpected type; handled explicitly |
| Driver lacks `getObject(..., Map)` support | Detects lack of support and switches to a verified solution |
| UDT structure altered in test environment | Tests catch attribute count/order/type mismatches |
| Write UDT in transaction followed by error | DB rollback reverts uncommitted changes per transaction contract |

Sample data for round-trip testing:

```text
Java Input:
  street     = "12 Nguyễn Huệ"
  city       = "TP. Hồ Chí Minh"
  postalCode = "700000"

After writing to SQL ADDRESS_T and reading back to Java:
  street     must equal "12 Nguyễn Huệ"
  city       must equal "TP. Hồ Chí Minh"
  postalCode must equal "700000"
```

Tests should record the DBMS, driver version, full SQL type name, map registration style, and binding method used. If a driver requires vendor-specific APIs, isolate them in a dedicated adapter while ensuring the business layer still receives a stable model.

## 13. Common Errors and Fixes

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `getObject(...)` returns `Struct` instead of `SQLData` class | Missing type map, mismatched type name, or unsupported driver feature | Verify mapping and driver support |
| Driver fails to instantiate mapping class | Missing public no-arg constructor or inaccessible class | Provide the required constructor and visibility |
| Java fields swapped without throwing an error | `readSQL`/`writeSQL` order differs from SQL UDT | Compare against DDL and run round-trip tests with distinct values |
| `NULL` becomes `0` | Called `readInt()` without `wasNull()` | Call `wasNull()` immediately after primitive getters |
| `setObject` with `SQLData` rejected | Driver does not support binding or requires a proprietary API | Verify UDT write support; consider `Struct` or vendor APIs |
| SQL type exists, yet `getUDTs` finds nothing | Wrong schema/casing/privileges or incomplete metadata | Check metadata and actual type name |
| `getSQLTypeName()` returns wrong name | Hardcoded wrong schema or DB reports a different name | Set the full name matching the mapping and verify via integration tests |
| Returning `ResultSet`/`Connection` while reading a UDT | JDBC resources have bounded lifecycles and may close before use | Read and convert to DTO/record before leaving the repository |
| Treating stream release/close as `SQLData`'s job | `SQLInput`/`SQLOutput` are managed by the driver | Let the driver manage streams; close only application JDBC resources |
| Calling `commit()` inside `writeSQL` | Mixes single-value conversion with transaction control | Manage transactions outside the `SQLData` class |

## 14. Self-Check Exercises

**Exercise 1 — Distinguishing roles.** When the driver reads an `ADDRESS_T` column into a Java object, who creates the stream holding the attributes? Which method does the developer implement to read them?

**Answer:** The driver provides `SQLInput` and invokes `SQLData.readSQL(SQLInput, typeName)`; the developer implements `readSQL` to sequentially read the attributes.

**Exercise 2 — Wrong order.** The SQL UDT declares `(street, city, postal_code)`, yet `writeSQL` writes `(street, postalCode, city)`. Why might the program run without error while corrupting data?

**Answer:** Both `city` and `postal_code` are strings, so the driver accepts either position. Once written, the two attributes swap meaning; fix the ordering and verify with round-trip read–write tests.

**Exercise 3 — No-arg constructor.** Why might a `SQLData` class that only defines a three-string constructor fail to be instantiated by the driver when reading a UDT?

**Answer:** Custom mapping needs to instantiate the Java class and then call `readSQL` to populate attributes; drivers typically require a public no-arg constructor to create the instance.

**Exercise 4 — Distinguishing `NULL`.** For `customer_delivery`, explain the difference between `getObject("address_value", map) == null` and `AddressSqlData.toSnapshot().postalCode() == null`.

**Answer:** The first case means there is no UDT value in the column; the second means a UDT exists, but its inner `postal_code` attribute is SQL `NULL`.

**Exercise 5 — Nullable primitive types.** A UDT contains `floor_no INTEGER NULL`. In `readSQL`, why is calling only `int floor = input.readInt()` insufficient?

**Answer:** `readInt()` cannot distinguish an actual `0` from SQL `NULL`; you must immediately call `input.wasNull()` and store into a reference type such as `Integer` to preserve semantics.

**Exercise 6 — Driver support.** The database supports `CREATE TYPE`, yet `ResultSet.getObject(column, map)` throws `SQLFeatureNotSupportedException`. Should you catch the error and cast `ResultSet.getObject(column)` to `AddressSqlData`?

**Answer:** No. Inspect the actual returned type (`Struct` or a vendor-specific type), evaluate supported APIs, and implement a suitable adapter; casting without verification can trigger `ClassCastException`.

**Exercise 7 — SQLData and transactions.** In a transaction updating two tables, `statement.setObject(1, addressSqlData)` succeeds, but the second `UPDATE` fails. Does `SQLOutput.writeSQL` automatically roll back or commit the address part?

**Answer:** No. `SQLOutput` only writes attribute representations. Transactions belong to `Connection`; the caller must `rollback()` all uncommitted operations in that transaction.

**Exercise 8 — Choosing a model.** An application must run on three different DBMSs, one of which does not support structured UDTs. Should you force all business code to use `SQLData` as the central data type?

**Suggestion:** Consider storing address fields as ordinary SQL columns or abstracting per-DB adapters; return an independent DTO/record to the business layer to minimize coupling to vendor UDT mechanisms.

## Summary

`SQLData`, `SQLInput`, and `SQLOutput` collaborate to map **user-defined structured types** between SQL and Java in JDBC. The developer implements `SQLData`; the driver supplies `SQLInput` when reading and `SQLOutput` when writing. `readSQL`/`writeSQL` must follow the **exact UDT attribute order**, while type maps help the driver match SQL type names to Java classes. Building queries, binding parameters, reading rows, and managing transactions still belong to `PreparedStatement`, `ResultSet`, and `Connection`. Since structured UDT support varies widely across DBMSs and drivers, verify both read and write paths via integration tests, handle `NULL` explicitly, and keep domain models decoupled when portability is needed.
