# Custom Type Mapping via Connection's Type Map

## 1. When a SQL Column Is Not an Ordinary Scalar Type

In **JDBC**, reading `INTEGER`, `VARCHAR`, or `DECIMAL` columns is fairly direct: `ResultSet.getInt`, `getString`, or `getBigDecimal` returns the corresponding Java data type. However, some database management systems allow defining **named user-defined types** (UDTs), such as `ADDRESS_T` consisting of street and postal code attributes.

Suppose the `address` column holds a SQL value of type `APP.ADDRESS_T`:

```text
SQL: APP.ADDRESS_T
    ├── STREET       VARCHAR2(200 CHAR)
    └── POSTAL_CODE  VARCHAR2(32 CHAR)

Java: AddressData
    ├── street       String
    └── postalCode   String
```

A practical question arises: when calling `rs.getObject("address")`, should JDBC return a generic `java.sql.Struct` or an application-defined `AddressData` object?

**`Connection`'s type map** is the standard JDBC mechanism for associating a **named SQL type** with a **custom Java class**, typically a class implementing `java.sql.SQLData`. This mechanism does not automatically apply to every special type such as JSON, UUID, enum, or DBMS-specific types.

```mermaid
flowchart LR
    A["SQL UDT: APP.ADDRESS_T"] --> B["Connection type map"]
    B --> C["APP.ADDRESS_T → AddressData.class"]
    C --> D["ResultSet.getObject"]
    D --> E["AddressData implements SQLData"]
    E --> F["readSQL / SQLInput"]
```

This lesson focuses on **custom type mapping** using the standard APIs `Connection.getTypeMap()`, `setTypeMap(...)`, `SQLData`, `SQLInput`, and `SQLOutput`, while highlighting compatibility limits across drivers and DBMSs.

## 2. Named SQL Types and Java Objects Are Not the Same Thing

Distinguish three conceptual layers:

| Layer | Component | Role |
| --- | --- | --- |
| **Database** | `CREATE TYPE ... AS OBJECT` (Oracle), SQL `STRUCTURED TYPE`, or `DISTINCT TYPE` per DBMS | Defines the named type and its set of attributes/data rules |
| **Standard JDBC** | `Struct`, `SQLData`, `SQLInput`, `SQLOutput`, and type map | Bridges between SQL values and Java objects |
| **Application** | `AddressData`, `CustomerProfile`, repository, service | Brings data into the business Java model |

Two common ways to handle structured SQL values:

1. **Without custom mapping:** the driver returns a `Struct` object; the application reads the type name with `getSQLTypeName()` and the attribute array with `getAttributes()`.
2. **With custom mapping:** a map links the SQL name to a `SQLData` class; when supported by the driver, JDBC instantiates that class and calls `readSQL(...)` to populate fields.

Thus, `Struct` is the **generic representation** of a SQL structured-type value, whereas `SQLData` is the contract for **mapping it to an application-defined Java class**.

A type map **does not** alter column definitions, does not generate tables or types in the DBMS, and is not an ORM entity-management mechanism. It only governs data conversion at the JDBC boundary when the driver supports that mapping.

## 3. Core Type Map APIs

`Connection` defines:

```java
Map<String, Class<?>> getTypeMap() throws SQLException;
void setTypeMap(Map<String, Class<?>> map) throws SQLException;
```

Semantics:

- **Key** is the **named SQL type name**, typically formatted as determined by the DBMS/driver, such as `APP.ADDRESS_T`.
- **Value** is a Java class, such as `AddressData.class`, capable of receiving values of that SQL type per the driver contract; under standard mapping, the class implements `SQLData`.
- `getTypeMap()` retrieves the current connection's type map; `setTypeMap(...)` installs the map used for subsequent mappings on that same connection.
- Each `Connection` holds its own type map state. Configuring a map on connection A **does not** automatically configure connection B in a connection pool.

Example:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;

// Assumes an existing Connection connection.
Map<String, Class<?>> original =
        new HashMap<>(connection.getTypeMap());

Map<String, Class<?>> updated = new HashMap<>(original);
updated.put("APP.ADDRESS_T", AddressData.class);

connection.setTypeMap(updated);

// Compatible getObject calls on this Connection can use the new map.
// Must restore the configuration before returning the connection to the pool.
try {
    // Read data and process within a short scope ...
} finally {
    connection.setTypeMap(original);
}
```

The snippet above demonstrates the API; the complete example later also uses a pattern that **does not mutate connection state**, via the `ResultSet.getObject(column, map)` overload.

**Do not mutate the map returned by `getTypeMap()` directly and assume the change takes effect.** Always create a copy and call `setTypeMap` per the JDBC contract. Also avoid replacing the entire previous map with a single-entry map, which could inadvertently drop other configured mappings.

## 4. `SQLData`: Declaring How to Read and Write a Custom Type

The `java.sql.SQLData` interface provides three methods:

| Method | Purpose |
| --- | --- |
| `getSQLTypeName()` | Tells JDBC which SQL type name the Java class corresponds to |
| `readSQL(SQLInput stream, String typeName)` | Reads the SQL value's attributes in definition order |
| `writeSQL(SQLOutput stream)` | Writes Java attributes in SQL order when the driver needs to send the value back to the DBMS |

`SQLInput` has methods such as `readString`, `readInt`, `readBigDecimal`, and `readObject`. `SQLOutput` has the corresponding `writeString`, `writeInt`, `writeBigDecimal`, `writeObject`, etc.

**Attribute order is a mandatory contract.** If the SQL type defines `(street, postal_code)` yet `readSQL` reads `postal_code` before `street`, two `String` fields can silently swap without JDBC raising an error.

A standard mapping class typically needs a **public no-argument constructor** so the driver can instantiate it via reflection. Immutable types like a Java `record` with final components are not convenient for JDBC to invoke `readSQL` and populate fields sequentially. You can read into a mutable `SQLData` class and convert it to an immutable record in the application layer.

## 5. End-to-End Example on Oracle Database

This section uses **Oracle Database** to illustrate named SQL object types. It requires an Oracle JDBC driver supporting SQL object type mapping via `SQLData`; **do not** assume the same SQL and mapping run verbatim on PostgreSQL, MySQL, or SQL Server.

### 5.1. Declaring the SQL Object Type and Table

Assuming a connection under schema `APP`, run these two DDL statements separately:

```sql
CREATE TYPE address_t AS OBJECT (
    street       VARCHAR2(200 CHAR),
    postal_code  VARCHAR2(32 CHAR)
);

CREATE TABLE customer_profiles (
    customer_id NUMBER(19) PRIMARY KEY,
    address     address_t
);

INSERT INTO customer_profiles (customer_id, address)
VALUES (
    101,
    address_t('Đường Nguyễn Huệ, TP.HCM', '700000')
);

INSERT INTO customer_profiles (customer_id, address)
VALUES (102, NULL);
```

When residing in schema `APP`, the full SQL type name is `APP.ADDRESS_T` (for standard unquoted Oracle identifiers). In JDBC, verify the actual name using metadata or `Struct.getSQLTypeName()` rather than guessing casing or schema names.

**Do not execute DDL as part of a regular update transaction:** many DBMSs, including Oracle, implicitly commit when running DDL. Prepare this sample schema via migrations/setup scripts before running Java code.

### 5.2. Java Class Implementing `SQLData`

Complete example for `AddressData.java`:

```java
import java.sql.SQLData;
import java.sql.SQLInput;
import java.sql.SQLOutput;
import java.sql.SQLException;

public final class AddressData implements SQLData {
    public static final String SQL_TYPE_NAME = "APP.ADDRESS_T";

    private String street;
    private String postalCode;

    // The driver may require a public no-arg constructor.
    public AddressData() {}

    public AddressData(String street, String postalCode) {
        this.street = street;
        this.postalCode = postalCode;
    }

    @Override
    public String getSQLTypeName() {
        return SQL_TYPE_NAME;
    }

    @Override
    public void readSQL(SQLInput input, String typeName)
            throws SQLException {
        // Must match declaration order: street, postal_code.
        street = input.readString();
        postalCode = input.readString();
    }

    @Override
    public void writeSQL(SQLOutput output)
            throws SQLException {
        // Same order as CREATE TYPE in the DBMS.
        output.writeString(street);
        output.writeString(postalCode);
    }

    public String street() {
        return street;
    }

    public String postalCode() {
        return postalCode;
    }
}
```

`readSQL` is called by the driver after finding a type-name match. The `typeName` parameter is the SQL name supplied by the driver, useful for validation or diagnostics; this example maps one class to one type so no branching is needed. `writeSQL` prepares data when the application converts a `SQLData` object back into a SQL UDT, **if the driver supports** that write path.

Both `street` and `postalCode` use `String` because both are declared `VARCHAR2`. If SQL uses `NUMBER(p,s)`, use `readBigDecimal`/`writeBigDecimal` rather than casting to `double`, which loses precision.

### 5.3. Reading with `getObject(column, map)` Without Mutating the Connection

`ResultSet.getObject(String columnLabel, Map<String,Class<?>> map)` lets you supply a **type map for that single read**. This is often easier to manage when a repository borrows connections from a `DataSource` or pool and wants to avoid altering shared connection settings.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerAddressRepository {
    private final DataSource dataSource;

    public CustomerAddressRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<AddressData> findAddress(long customerId)
            throws SQLException {
        String sql = """
                SELECT address
                FROM customer_profiles
                WHERE customer_id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            Map<String, Class<?>> map =
                    new HashMap<>(connection.getTypeMap());
            map.put(AddressData.SQL_TYPE_NAME, AddressData.class);

            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Object value = rs.getObject("address", map);

                if (value == null) {
                    return Optional.empty();
                }
                if (!(value instanceof AddressData address)) {
                    throw new SQLException(
                            "Driver did not return AddressData for APP.ADDRESS_T");
                }
                return Optional.of(address);
            }
        }
    }
}
```

Example call:

```java
CustomerAddressRepository repository =
        new CustomerAddressRepository(dataSource);

Optional<AddressData> address = repository.findAddress(101L);
address.ifPresent(a ->
        System.out.println(a.street() + " / " + a.postalCode()));
```

Design notes:

1. `setLong` passes `customerId` as a parameter; never concatenate user input into SQL.
2. `map` is a **copy** of the connection's existing configuration, preserving existing mappings and adding `APP.ADDRESS_T`.
3. `getObject("address", map)` requests mapping for that specific read; if the driver supports the standard mechanism, the value is read as `AddressData`.
4. SQL `NULL` returns `null`, and a missing row also yields `Optional.empty()` in this simplified example. If business logic needs to distinguish "customer not found" from "customer has a NULL address", design a result type that represents those two states separately.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection`. With a connection pool, closing `Connection` typically returns it to the pool.

This snippet requires Java 17 or later for text blocks and pattern matching `instanceof`. **The existence of `getObject(..., map)` does not guarantee the driver supports `SQLData` mapping**; `SQLFeatureNotSupportedException` or returning a `Struct` instead of `AddressData` must be handled according to the actual driver.

## 6. Default Mapping via `Connection.setTypeMap(...)`

When multiple statements on one connection read the same SQL UDT, you can configure the type map directly on the connection:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;

// Assumes connection is open and AddressData is defined.
Map<String, Class<?>> previous =
        new HashMap<>(connection.getTypeMap());
Map<String, Class<?>> selected = new HashMap<>(previous);
selected.put(AddressData.SQL_TYPE_NAME, AddressData.class);

connection.setTypeMap(selected);
try {
    try (PreparedStatement ps = connection.prepareStatement(
            "SELECT address FROM customer_profiles WHERE customer_id = ?")) {
        ps.setLong(1, 101L);

        try (ResultSet rs = ps.executeQuery()) {
            if (rs.next()) {
                Object value = rs.getObject(1); // Uses Connection's type map.
                if (value instanceof AddressData address) {
                    System.out.println(address.street());
                }
            }
        }
    }
} finally {
    connection.setTypeMap(previous);
}
```

**Differences between the two approaches:**

| Approach | Scope of Effect | When Appropriate |
| --- | --- | --- |
| `getObject(column, map)` | Only that getter call | Repository needs local mapping without altering connection state |
| `Connection.setTypeMap(map)` then `getObject(column)` | Subsequent conversions on that connection, per driver support | Multiple reads of the same UDT within a controlled connection scope |

**Note on connection pools:** The `type map` setting is part of a `Connection`'s JDBC state. If a pooled connection has its map modified and is returned without restoring it, a subsequent request may receive an unexpected configuration. Prefer the per-call overload, or always restore the map in `finally` with proper error handling.

In the minimal example above, if `setTypeMap(previous)` in `finally` throws an error, it could mask the original read error. Production code should preserve the primary error using `addSuppressed` or a scoped connection-state manager; connections whose state cannot be restored should be evicted according to pool policy. Avoid arbitrarily mutating the type map if a `Connection` is shared across threads.

## 7. Writing a UDT Object: `SQLData` or `Struct`?

**Reading** a custom type and **writing** a custom type are two separate conversion directions. `SQLData.writeSQL(...)` describes how to write Java attributes, yet passing a `SQLData` object directly to the driver still depends on driver/DBMS support.

### 7.1. Passing a `SQLData` Class When Supported by the Driver

```java
AddressData address =
        new AddressData("Lê Lợi, Quận 1", "700000");

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE customer_profiles SET address = ? WHERE customer_id = ?")) {
    ps.setObject(1, address, java.sql.Types.STRUCT);
    ps.setLong(2, 101L);
    int updated = ps.executeUpdate();
}
```

This is an **API pattern to test against your specific driver**, not a guarantee that `setObject(..., Types.STRUCT)` accepts every `SQLData` class. Some drivers require a proprietary object type or a `Struct` created by the connection.

### 7.2. Creating a `Struct` with JDBC

JDBC provides `Connection.createStruct(sqlTypeName, attributes)`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Struct;
import java.sql.Types;

public final class AddressStructWriter {
    private AddressStructWriter() {}

    public static int updateAddress(
            Connection connection,
            long customerId,
            String street,
            String postalCode) throws SQLException {
        // Attributes must match SQL type order: street, postal_code.
        Struct address = connection.createStruct(
                "APP.ADDRESS_T",
                new Object[] {street, postalCode});

        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE customer_profiles SET address = ? WHERE customer_id = ?")) {
            ps.setObject(1, address, Types.STRUCT);
            ps.setLong(2, customerId);
            return ps.executeUpdate();
        }
    }
}
```

`Struct` offers a generic way to express structured values without `SQLData`, though `createStruct` and the `Struct` write path may also be unsupported by some drivers; with Oracle, verify the driver version and corresponding SQL object type.

In multi-table updates, share the **same `Connection` and transaction** to guarantee atomicity. A type map only handles type conversion; it **does not** open, commit, or roll back transactions.

## 8. When the Driver Does Not Support Type Maps: Reading `Struct` Manually

Another option is retrieving the SQL value as a `Struct`:

```java
import java.sql.Struct;
import java.sql.SQLException;

// Assumes rs points to a row with address and the driver returns Struct.
Object value = rs.getObject("address");
if (value instanceof Struct struct) {
    String sqlType = struct.getSQLTypeName();
    Object[] attrs = struct.getAttributes();

    if (attrs.length != 2) {
        throw new SQLException(
                "ADDRESS_T attribute count does not match contract");
    }

    String street = (String) attrs[0];
    String postalCode = (String) attrs[1];

    AddressData address = new AddressData(street, postalCode);
    System.out.println(sqlType + ": " + address.street());
}
```

**Advantages:** Manual mapping gives full control over every attribute without relying on automatic `SQLData` instantiation.

**Limitations:** You must validate attribute order, count, and types yourself. Drivers might return a proprietary object type instead of `Struct`; some drivers do not fully implement `getAttributes`. Nested SQL types, `ARRAY`, numeric/temporal types, or `NULL` complicate conversion code. Using casts like `(String)` in the example requires matching metadata reliably; if the schema changes, raise a clear error rather than casting blindly.

Additionally, `Struct.getAttributes(Map<String,Class<?>>)` allows providing a map when an inner attribute is another named UDT. This is useful for **nested structured types** when supported by the driver, not just for simple two-`String` attributes.

## 9. DBMS-Specific Types Are Not Always Supported via Type Maps

The phrase "custom SQL type" in a project can span very different categories:

| Case | Should You Default to `Connection.setTypeMap`? | Notes |
| --- | --- | --- |
| Named SQL structured/object type with `SQLData` mapping | **Possible**, if supported by driver | Primary focus of this lesson |
| Named SQL distinct type | **Possible**, depending on driver and DBMS spec | Verify mapping and actual type conversion |
| PostgreSQL composite type | **Not by default** | pgJDBC typically uses `PGobject`/custom conversion; do not assume Oracle-like `SQLData` support |
| PostgreSQL `jsonb`, `uuid`, enum | **Not by default** | Usually needs `Types.OTHER`, appropriate getters/setters, or driver-specific APIs |
| MySQL `JSON` | **Not by default** | Not equivalent to a SQL object UDT for standard type maps |
| SQL Server table-valued parameter | **Not by default** | Uses driver-specific parameter APIs and structures |
| SQL `ARRAY` / array values | **Not by default** | See `java.sql.Array` and `createArrayOf`; driver support varies |
| Application-side Java enum or JSON DTO | **No** | Purely Java types; require choosing SQL types and explicit serialization |

A type map **is not a universal registry for arbitrary serializers/deserializers**. For example, adding `map.put("JSONB", MyJsonData.class)` does not mean `ResultSet.getObject` on a PostgreSQL `jsonb` column will automatically return `MyJsonData`.

For proprietary types:

1. Check the **actual column type** and the JDBC type reported by the driver.
2. Test standard `getObject`, `getObject(...,map)`, `Struct`, or `SQLData` APIs where appropriate.
3. When standards fall short, use driver APIs/documentation or explicit conversion in the repository.
4. Avoid leaking driver dependencies implicitly across the domain layer; isolate conversion logic inside repositories or adapters.

## 10. Type Names, Schemas, and Deployment Lifecycle

A common cause of type-map failures is **keys not matching the SQL type name used by the driver**. In Oracle, `APP.ADDRESS_T` can differ from `ADDRESS_T` when mapping expects the qualified name. In DBMSs with quoted identifiers, uppercase/lowercase becomes significant.

You can check the real SQL type name with `Struct.getSQLTypeName()` or query DBMS/driver metadata. Key points to keep in mind:

- Never let arbitrary type or schema names from user input reach SQL statements or map configurations. Use an **allowlist** or controlled configuration.
- Key names like `APP.ADDRESS_T` should be constants or consistent configuration values, not guessed by prepending the current schema everywhere.
- When **reordering attributes** of a SQL UDT, `SQLData.readSQL`/`writeSQL` must be updated in lockstep. This is a data-contract change, not merely renaming Java fields.
- When **adding attributes**, consider compatibility across database schema, driver, Java class, and concurrently running application versions.
- If metadata reports a different SQL type than expected, raise a clear conversion error to catch schema drift; never silently read positions belonging to another type.

### Inspecting SQL UDT Metadata

JDBC `DatabaseMetaData` provides APIs to inspect UDTs and attributes:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

public final class SqlTypeInspector {
    private SqlTypeInspector() {}

    public static void inspect(Connection connection)
            throws SQLException {
        DatabaseMetaData meta = connection.getMetaData();

        try (ResultSet udts = meta.getUDTs(
                null, "APP", "ADDRESS_T",
                new int[] {Types.STRUCT})) {
            while (udts.next()) {
                System.out.println(
                        "UDT: " + udts.getString("TYPE_NAME")
                        + ", JDBC type: " + udts.getInt("DATA_TYPE"));
            }
        }

        try (ResultSet attrs = meta.getAttributes(
                null, "APP", "ADDRESS_T", "%")) {
            while (attrs.next()) {
                System.out.printf(
                        "%d: %s (%s)%n",
                        attrs.getInt("ORDINAL_POSITION"),
                        attrs.getString("ATTR_NAME"),
                        attrs.getString("TYPE_NAME"));
            }
        }
    }
}
```

Not every driver fully populates `getUDTs`/`getAttributes`. Empty results can occur due to catalog/schema arguments, metadata privileges, SQL types not classified by the driver as `Types.STRUCT`, or implementation limits. **Actual DDL/migrations and driver documentation remain the primary sources of truth.**

## 11. Transactions, Pools, and Error Handling

Type-map mapping does not replace core JDBC principles:

| Scenario | Principle |
| --- | --- |
| Reading a UDT | Close `ResultSet`, `PreparedStatement`, and `Connection` promptly |
| Modifying `setTypeMap` on a pooled connection | Restore map state or use a per-call map; never let subsequent requests inherit it |
| Writing a UDT and updating related tables | Share one `Connection`, `autoCommit=false` when atomic transactions are needed |
| SQL `NULL` in a UDT column | `getObject` may return `null`; never cast before checking |
| Attribute inside a UDT is `NULL` | `readString`/`readBigDecimal` typically return `null`; primitive numeric getters require `SQLInput.wasNull()` |
| Driver unsupported-feature error | Catch `SQLFeatureNotSupportedException` where appropriate and evaluate alternative APIs |
| Failure at commit time | Transaction outcome may be unknown; reconcile using business keys before retrying |

A `SQLData` class must never open a new connection inside `readSQL` to query additional attributes: that causes performance side effects, breaks transaction boundaries, and risks recursive calls. Keep `readSQL`/`writeSQL` focused on **sequential attribute conversion**, and place business logic in services or repositories.

If an address must be saved alongside an order and audit history, let the **service own the transaction**, with repositories accepting the same `Connection` or going through the appropriate transaction manager. A failed `setObject` does not prove other SQL statements in the transaction rolled back; manage `commit/rollback` per the DBMS contract.

## 12. Testing Mappings Against a Real Driver

To verify the type map works as intended, integration tests on the target DBMS and driver should cover:

| Test Case | Expectation |
| --- | --- |
| Read row `101` with `APP.ADDRESS_T` | `getObject(column,map)` returns `AddressData` with both attributes accurate |
| Read row `102` with SQL `NULL` address | No `ClassCastException`; returns `null`/`Optional.empty()` per contract |
| Read `Struct` without custom map | `getSQLTypeName` and `getAttributes` return accurate data or reveal lack of support |
| Write UDT via `createStruct` | Both attributes stored in right order, without swapping `street` and `postal_code` |
| Write `SQLData` object directly | Succeeds only if driver supports the write path; otherwise has a clear fallback |
| Unicode and Vietnamese diacritics | Values suffer no encoding corruption through `VARCHAR2` / JDBC |
| Two connections with different maps | No cross-contamination in the connection pool |
| Failure while restoring `setTypeMap` | Error recorded; polluted connection is not silently returned to pool |
| Reordering SQL UDT attributes | Tests detect mapping mismatch before release |
| Nested UDT and `NULL` attributes | `SQLInput.readObject`, `Struct.getAttributes(map)`, and nulls work properly if used |
| Driver lacks `getObject(..., map)` support | Repository throws contextual error or switches to supported adapter |

**Mocking `ResultSet` in unit tests is not enough** to prove the real driver invokes `SQLData.readSQL`, instantiates a class via a no-arg constructor, or supports `Connection.createStruct`. UDT features heavily depend on the driver, SQL type, and DBMS version.

For `BigDecimal`, date/time, Unicode values, or nested attributes, verify **both the SQL value and Java object after a round-trip**. Never check only that `getObject` throws no error: two swapped strings remain valid `String`s while holding wrong data.

## 13. Adoption Checklist

Before using `Connection`'s type map in a JDBC project:

1. **Identify the real SQL type:** Is it a named UDT or merely a proprietary type/JSON/enum? Which DBMS supports it?
2. **Verify the attribute contract:** schema name, attribute order, types, and nullability of each attribute.
3. **Implement `SQLData`:** public no-arg constructor, `getSQLTypeName`, `readSQL`, and `writeSQL` in exact order.
4. **Configure the map explicitly:** copy `getTypeMap`, add the exact SQL type name and corresponding Java class.
5. **Choose the right scope:** use `getObject(column, map)` when possible; if using `setTypeMap`, restore state afterward.
6. **Validate return values:** handle SQL `NULL`, check `instanceof`, and raise clear errors if the driver returns `Struct` instead of `SQLData`.
7. **Pick a supported write path:** `setObject` with `SQLData` or `Connection.createStruct`, tested on the real driver.
8. **Manage transactions, connection pools, errors, and metadata:** never let type conversion dictate business boundaries.
9. **Test round-trips and schema evolution:** swapped attributes, Unicode, nulls, nested types, and driver versions.

**Remember:** `Connection`'s type map is the JDBC mechanism for linking **custom SQL type names** to **Java classes implementing `SQLData`** when supported by the driver. Use `SQLInput`/`SQLOutput` to convert attributes in exact order; use `ResultSet.getObject(column, map)` for local mapping or `setTypeMap` when tightly managing connection state. Do not treat the type map as a universal converter for all advanced SQL types: always verify the UDT contract, how the driver handles `Struct`, and actual results on the target DBMS.
