# Handling UUID, JSON, and Custom Types via Driver Mechanisms in JDBC

In the **Advanced SQL Types** chapter, Java applications accessing relational databases through JDBC may encounter columns that do not map simply to `String`, `long`, or `BigDecimal`: UUID keys, JSON/JSONB documents, enums, spatial types, *user-defined types*, and DBMS-specific types. These are often very convenient in SQL, yet easily reduce **portability** across databases.

For example, PostgreSQL has `uuid` and `jsonb` types; another DBMS may store UUIDs as `CHAR(36)` or `BINARY(16)`, while storing JSON in a proprietary JSON type or a validated text type. The same `PreparedStatement.setObject(...)` call does not necessarily behave identically across drivers. Knowing the **actual SQL type**, **Java type**, **types accepted/returned by the driver**, and **casting mechanisms** is essential for correct CRUD behavior.

This lesson guides you through working with `java.util.UUID` and JSON, recognizing `Types.OTHER`, using `setObject`/`getObject`, applying deliberate SQL casts, using driver-specific objects when needed, and designing compatibility paths across `DataSource`, `PreparedStatement`, `ResultSet`, and transactions.

## 1. Why Do UUID, JSON, and Custom Types Need Attention?

JDBC standardizes many SQL types via `java.sql.Types` or `JDBCType`, yet cannot mandate a single Java representation for every database-added type.

| Data | Common Java Representation | Potential SQL Representation | Notes When Using JDBC |
| --- | --- | --- | --- |
| UUID | `java.util.UUID`, or canonical string | PostgreSQL `uuid`; SQL Server `uniqueidentifier`; `CHAR(36)`/`BINARY(16)` | `setObject(UUID)`/`getObject(UUID.class)` support depends on the driver |
| JSON document | JSON string, parsed object tree, DTO | PostgreSQL `json`/`jsonb`; MySQL `JSON`; text or proprietary JSON type | May need SQL `CAST` or a driver object to specify the type |
| SQL Enum | `String`/Java enum | DB enum type or `VARCHAR` with constraints | Do not assume `setObject(JavaEnum)` works |
| SQL Array | `java.sql.Array` | `ARRAY` or DB-specific array | `createArrayOf` exists, but element/type support depends on the DB |
| User-defined / spatial type | Library-specific class or standard text/binary form | UDT, geometry, hstore, etc. | Often needs driver APIs, converters, or specific SQL syntax |

`Types.OTHER` is a JDBC code that commonly appears when a driver encounters a SQL type without a standard mapping. **`Types.OTHER` does not tell you whether it is UUID, JSON, or some other type**: you must check the DB-provided type name and driver documentation.

> **Principle:** Choose Java types based on data semantics, while verifying the conversion contract between the application, driver, and actual SQL column type. Never test casting an `Object` once and assume every driver behaves the same.

## 2. UUID: Distinguishing Native UUID Types from Strings and Binary

A UUID is a 128-bit identifier, commonly formatted as 36 hyphenated characters, e.g., `550e8400-e29b-41d4-a716-446655440000`. Java represents it with `java.util.UUID`:

```java
import java.util.UUID;

UUID id = UUID.fromString("550e8400-e29b-41d4-a716-446655440000");
String canonical = id.toString();

System.out.println(canonical);
// 550e8400-e29b-41d4-a716-446655440000
```

Applications must **use a consistent storage type**:

- **Native UUID column:** the DB understands it as a UUID and can validate, compare, and index it natively. A common binding is `setObject(index, uuid)` when supported by the driver.
- **`CHAR(36)` or `VARCHAR(36)`:** bind/read as canonical strings. Easy to port across DBs, though it uses more space than binary and relies on constraints/checks for validity.
- **`BINARY(16)`:** more compact than strings, yet requires agreeing on how 128 bits map to 16 bytes, byte order, and decoding. Never assume different DBMSs share the same byte order.

The snippet below fits a **string column** chosen by design:

```java
String insertSql = "INSERT INTO external_request (id) VALUES (?)";
try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setString(1, id.toString()); // id column is an appropriate CHAR/VARCHAR.
    ps.executeUpdate();
}

String selectSql = "SELECT id FROM external_request WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(selectSql)) {
    ps.setString(1, id.toString());
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            UUID loaded = UUID.fromString(rs.getString("id"));
            System.out.println(loaded.equals(id));
        }
    }
}
```

This illustrative snippet uses an open `connection` and standard JDBC imports. **Never call `setString(...)` on a native UUID column assuming every DB/driver implicitly converts strings to UUID.** If the driver does not auto-convert, use SQL casting or a driver-supported mechanism.

### Binding UUID into a Native UUID Column

With PostgreSQL JDBC, a common usage is:

```java
UUID id = UUID.randomUUID();

try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO app_event (id, payload) VALUES (?, CAST(? AS jsonb))")) {
    ps.setObject(1, id);  // PostgreSQL JDBC accepts UUID for uuid columns.
    ps.setString(2, "{\"event\":\"created\"}");
    ps.executeUpdate();
}
```

With drivers supporting typed reads, use `resultSet.getObject("id", UUID.class)`. When a driver returns only a string, use `UUID.fromString(resultSet.getString("id"))` after verifying the format. `getObject(index, Class<T>)` is a standard JDBC API, **but converting a DB-specific type into `UUID` is implemented by the driver**.

## 3. JSON: One Data Format, Many SQL Types

JSON is a data interchange format supporting objects, arrays, strings, numbers, booleans, and `null`. Having a valid JSON string in Java **does not tell** the driver that a `?` parameter should be treated as a DB JSON type.

Common storage options:

| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Native DB JSON/JSONB type | DB can validate JSON, support operators, indexes, and path queries | SQL and JDBC mapping differ across products |
| `VARCHAR`/`TEXT`/`CLOB` | Easy binding via `setString`/`setCharacterStream` | DB may not validate JSON or fully support JSON queries |
| Normalized relational tables | Clear data constraints and joins | Requires schemas and joins for individual attributes |

PostgreSQL example:

```sql
-- Syntax and uuid/jsonb types are specific to PostgreSQL.
CREATE TABLE app_event (
    id         uuid PRIMARY KEY,
    payload    jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`jsonb` stores PostgreSQL's decomposed binary representation and does not necessarily preserve whitespace or input key ordering. `json` and `jsonb` differ in storage, duplicate-key handling, operators, and indexing. **Never rely on raw string comparison after reading JSON back as a semantic equivalence check.** If the application must preserve exact original bytes, store raw bytes in a binary column or keep a separate original column.

### Approach A: Casting in SQL at the Parameter Site

With PostgreSQL, you can keep Java independent of driver-specific classes by casting in SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public static void insertEvent(Connection connection, UUID id, String json)
        throws SQLException {
    String sql = """
            INSERT INTO app_event (id, payload)
            VALUES (CAST(? AS uuid), CAST(? AS jsonb))
            """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, id.toString());
        ps.setString(2, json);
        if (ps.executeUpdate() != 1) {
            throw new SQLException("Failed to insert exactly one event");
        }
    }
}
```

`CAST(? AS uuid)` and `CAST(? AS jsonb)` are SQL syntax understood by **PostgreSQL**; the driver binds parameters as strings and the server casts them to the target types. If `json` is invalid, the DB can throw `SQLException`. **`PreparedStatement` still parameterizes values** even with `CAST`; never concatenate JSON content into SQL strings.

The advantage is keeping Java dependencies restricted to standard JDBC. The trade-off is DB-specific SQL that must change for other DBMSs. Nor should you assume server-side casting is zero-cost.

### Approach B: PostgreSQL JDBC Driver-Specific Type Object

The PostgreSQL driver provides `org.postgresql.util.PGobject` to carry **a PostgreSQL type name and string value representation**. Example with `jsonb`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import org.postgresql.util.PGobject; // Depends on pgjdbc, not part of JDK.

public static void insertWithPgObject(
        Connection connection, UUID id, String json) throws SQLException {
    PGobject payload = new PGobject();
    payload.setType("jsonb");
    payload.setValue(json);

    String sql = "INSERT INTO app_event (id, payload) VALUES (?, ?)";
    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setObject(1, id);
        ps.setObject(2, payload);
        ps.executeUpdate();
    }
}
```

`PGobject` is a **PostgreSQL driver-specific API** requiring the `org.postgresql:postgresql` dependency. It does not exist in standard JDBC and should not appear in business code that needs multi-DB support without an adapter layer. `PGobject.setValue(json)` does not replace application-level JSON schema validation: the DB may verify JSON syntax, yet cannot automatically know whether an `event` field is mandatory.

### Avoid Mistaking Passing a String for Passing JSON

`ps.setString(index, json)` generally works for `TEXT` columns; for `jsonb` columns, the driver may send the parameter as `VARCHAR`, causing PostgreSQL to reject the assignment without an explicit conversion. That is why `CAST(? AS jsonb)` or a driver-specific type object is needed in those setups.

In MySQL and other databases, JSON types and string-to-JSON conversion rules may differ. **Do not copy `PGobject` or `CAST(? AS jsonb)` verbatim** to another DB. Verify required bindings against the target driver, SQL examples, and real column types.

## 4. Complete Repository Example with PostgreSQL `uuid` and `jsonb`

The following example encapsulates writing and reading JSON in a repository. All caller-supplied values are bound as parameters; connections come from `DataSource` and close via `try-with-resources`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;
import javax.sql.DataSource;
import org.postgresql.util.PGobject;

public final class PgEventRepository {
    private final DataSource dataSource;

    public PgEventRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record EventData(UUID id, String jsonPayload) {}

    public void insert(UUID id, String jsonPayload) throws SQLException {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(jsonPayload, "jsonPayload");

        PGobject jsonb = new PGobject();
        jsonb.setType("jsonb");
        jsonb.setValue(jsonPayload);

        String sql = "INSERT INTO app_event (id, payload) VALUES (?, ?)";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, id);
            ps.setObject(2, jsonb);

            int updated = ps.executeUpdate();
            if (updated != 1) {
                throw new SQLException(
                        "INSERT must affect one row, actual: " + updated);
            }
        }
    }

    public Optional<EventData> findById(UUID id) throws SQLException {
        Objects.requireNonNull(id, "id");
        String sql = "SELECT id, payload FROM app_event WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                UUID actualId = rs.getObject("id", UUID.class);
                String json = rs.getString("payload");
                return Optional.of(new EventData(actualId, json));
            }
        }
    }
}
```

This example uses `record` (Java 16+) and a PostgreSQL driver supporting UUID binding plus `getObject(..., UUID.class)`; on older Java versions, replace `record` with a regular class. Usage:

```java
UUID id = UUID.randomUUID();
String payload = "{\"action\":\"purchase\",\"amount\":12500}";

PgEventRepository repository = new PgEventRepository(dataSource);
repository.insert(id, payload);

PgEventRepository.EventData loaded =
        repository.findById(id).orElseThrow();
System.out.println(loaded.id().equals(id)); // true
System.out.println(loaded.jsonPayload());
```

In this example, `payload` cannot be SQL `NULL` per the schema and is syntax-validated by PostgreSQL on insert. If you must enforce the `action` field, `amount` type, size limits, or detailed structure, use a JSON/JSON Schema validator at the application layer or suitable DB constraints.

**Transaction scope:** The repository demonstrates standalone CRUD operations. When a business workflow must insert into `app_event` and update multiple tables together, the transaction-owning layer must share the **same `Connection`**, configure transaction boundaries appropriately, `commit` when all steps succeed, and `rollback` on failure. Multi-step atomicity cannot be achieved by calling multiple methods that each borrow their own connection.

## 5. Verifiably Reading JSON and UUID from `ResultSet`

### Ways to Read JSON

With PostgreSQL JDBC, JSON text can be read with `getString("payload")`. Another approach is `getObject("payload")`, which may return a `PGobject` for custom types depending on driver and settings.

```java
String jsonText = rs.getString("payload");

Object nativeValue = rs.getObject("payload");
if (nativeValue instanceof PGobject) {
    PGobject pg = (PGobject) nativeValue;
    System.out.println("SQL type: " + pg.getType());
    System.out.println("Value: " + pg.getValue());
} else if (nativeValue != null) {
    System.out.println("Driver Java class: "
            + nativeValue.getClass().getName());
}
```

This snippet assumes `rs` is positioned on a current row and `PGobject` is imported. It illustrates **reading native values**, not a guarantee that every driver returns that object type. When you need a Java structure for business validation, parse the JSON string with your chosen JSON library and validate its schema; **JDK/JDBC does not provide a universal JSON → DTO mapping via `getObject(...)`**.

Avoid comparing JSON solely via `String.equals(...)` to check semantic equivalence. The same object may differ in key order or whitespace; `jsonb` also normalizes formatting. When business logic needs JSON comparison, use a parser or the DB's JSON comparison operators with known rules.

### Distinguishing SQL `NULL` from JSON Literal `null`

These are two distinct states:

| Column Value | `getString(...)` Typically Returns | Meaning |
| --- | --- | --- |
| SQL `NULL` | Java `null` | No SQL value present |
| JSON literal `null` | String `"null"` | A JSON value exists, of type null |
| JSON string `"null"` | Quoted JSON string: `"\"null\""` | A JSON string value whose text is `null` |

`getString(...) == null` checks SQL `NULL`, whereas `"null"` must be parsed as JSON if business logic cares. With `getObject(...)`, results and classes may depend on the driver. With primitive getters, call `ResultSet.wasNull()` immediately after the getter to distinguish SQL `NULL` from default values.

### Be Careful with Numbers in JSON

Numbers in JSON do not always map safely to `double`. Very large IDs or high-precision monetary amounts can lose precision when a JSON library defaults to binary floating point. When business logic demands exactness, configure the parser to use `BigDecimal`/`BigInteger` for relevant fields and document storage, comparison, and rounding rules.

## 6. `Types.OTHER` and Custom Type Mechanisms in JDBC

When an object or column type lacks a standard SQL mapping, applications often encounter calls like:

```java
import java.sql.Types;

// May be supported on some drivers for custom types.
ps.setObject(1, value, Types.OTHER);

// For SQL NULL values, the underlying type may need to be specified explicitly:
ps.setNull(1, Types.OTHER, "jsonb");
```

These are **API patterns**, not code guaranteed to work across all DBs. `Types.OTHER` does not convey enough information that the value is `jsonb` or a specific UDT; some drivers need a proprietary object, SQL type name, or SQL `CAST`.

Related APIs for advanced types:

- `setObject(index, value)`: lets the driver infer the type from the Java object.
- `setObject(index, value, targetSqlType)`: supplies a target JDBC type code, though the driver still controls conversion.
- `setNull(index, sqlType, typeName)`: passes the underlying SQL type name to represent `NULL` for certain UDTs/custom types when supported by the driver.
- `Connection.createArrayOf(typeName, elements)`: creates a `java.sql.Array` to bind a SQL array when driver/DB support the element and array types.
- `java.sql.SQLData`, `SQLInput`, `SQLOutput`, and `Connection`'s type map: JDBC mechanisms for SQL structured types/UDTs, **distinct** from driver-specific JSON/UUID objects.

Never use `Object.toString()` as a default conversion strategy. Spatial types, intervals, enums, or arrays may lack standardized string formats; `toString()` is also not guaranteed to return syntax accepted by the SQL server.

### Example of SQL Enum and Custom Types

Suppose PostgreSQL defines:

```sql
CREATE TYPE job_status AS ENUM ('PENDING', 'RUNNING', 'DONE');

CREATE TABLE background_job (
    id     uuid PRIMARY KEY,
    status job_status NOT NULL
);
```

The application can bind a `String` and cast it **in PostgreSQL SQL**:

```java
String sql = """
        UPDATE background_job
        SET status = CAST(? AS job_status)
        WHERE id = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "RUNNING");
    ps.setObject(2, jobId);
    ps.executeUpdate();
}
```

The type name `job_status` must be controlled by application configuration or code—never concatenate arbitrary type or column names taken directly from user input. When switching databases, this SQL enum may need to become `VARCHAR` + `CHECK` or a lookup reference table.

## 7. Diagnosing Mappings via `DatabaseMetaData` and `ResultSetMetaData`

When `getObject(...)` returns an unexpected class or `setObject(...)` fails, inspect the **actual column type** instead of trying random casts.

`DatabaseMetaData.getColumns(...)` reports column types in the schema. With `ResultSetMetaData`, you can inspect the types of **columns in a `SELECT` result**:

```java
import java.sql.ResultSetMetaData;

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, payload FROM app_event WHERE id = ?")) {
    ps.setObject(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        ResultSetMetaData m = rs.getMetaData();
        for (int col = 1; col <= m.getColumnCount(); col++) {
            System.out.printf(
                    "label=%s jdbcType=%d dbType=%s class=%s%n",
                    m.getColumnLabel(col),
                    m.getColumnType(col),
                    m.getColumnTypeName(col),
                    m.getColumnClassName(col));
        }
    }
}
```

On one driver, `getColumnType(...)` may return `Types.OTHER` for `uuid` or `jsonb`; on another driver, the type code and class may differ. `getColumnTypeName(...)` helps distinguish `uuid` from `jsonb`, while `getColumnClassName(...)` describes the Java class the driver expects to return from `getObject()`. This remains **driver-reported metadata**, not a guarantee you can cast every actual value to that class without handling `NULL`.

Example using `DatabaseMetaData` to inspect column types within a known scope:

```java
var meta = connection.getMetaData();
String escape = meta.getSearchStringEscape();
if (escape == null || escape.isEmpty()) {
    throw new SQLException("Driver does not support escaping metadata wildcards");
}
String tablePattern = "app" + escape + "_event"; // Match literal _ character.
try (ResultSet columns = meta.getColumns(
        connection.getCatalog(), "public", tablePattern, "%")) {
    while (columns.next()) {
        System.out.printf("%s => JDBC %d / DB %s%n",
                columns.getString("COLUMN_NAME"),
                columns.getInt("DATA_TYPE"),
                columns.getString("TYPE_NAME"));
    }
}
```

`"public"` and `"app_event"` are PostgreSQL examples; `schemaPattern`, `tableNamePattern`, and `columnNamePattern` are search patterns where `%` and `_` act as wildcards. This example retrieves the driver-provided escape string to match the literal `_` in the table name. With drivers that do not provide an escape string, use another verified exact-name lookup and filtering strategy. DB catalog/schema names also vary; verify connection scope and privileges.

## 8. Designing an Adapter Layer to Limit Driver Coupling

If an application runs solely on PostgreSQL, using `PGobject` directly in a repository may be simple. When supporting multiple DBs, business code should work with **`UUID` and application-level JSON structures**, hiding driver-specific binding behind a dedicated interface:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public interface AdvancedTypeBinder {
    void bindUuid(PreparedStatement ps, int index, UUID id)
            throws SQLException;

    void bindJson(PreparedStatement ps, int index, String json)
            throws SQLException;

    UUID readUuid(ResultSet rs, String column)
            throws SQLException;

    String readJson(ResultSet rs, String column)
            throws SQLException;
}
```

Two implementations may differ:

| Implementation | UUID | JSON |
| --- | --- | --- |
| PostgreSQL adapter | `ps.setObject(index, uuid)`, `getObject(..., UUID.class)` | `PGobject("jsonb")` or SQL `CAST(? AS jsonb)` |
| String-schema adapter | `ps.setString(index, uuid.toString())`, `UUID.fromString(rs.getString(...))` | `setString`/`getString` if column is managed text |

**Note:** Using `CAST(? AS jsonb)` changes the SQL statement syntax itself and therefore **cannot be implemented solely by swapping `bindJson(...)`** if the SQL lacks a matching cast expression. A real adapter may also need to supply DB-specific SQL builders or place casts inside DB-specific repositories. Never disguise these differences with a promise that "just switching the driver makes it work".

Do not introduce heavy abstraction layers when a system is committed to a single DB. Even then, isolating `org.postgresql.util.PGobject` dependencies to a few classes makes driver upgrades and testing easier.

## 9. Error Handling, Invalid JSON, and Transactions

Common errors when writing/reading custom types:

| Scenario | Possible Symptom | How to Handle |
| --- | --- | --- |
| Calling `setString` on a `jsonb` column when driver binds `VARCHAR` | DB rejects implicit cast in `INSERT`/`UPDATE` | Use verified `CAST(? AS jsonb)` or `PGobject` |
| Malformed JSON syntax | `SQLException` from DB or app parser error | Parse/validate upfront; return an appropriate business error |
| Malformed UUID input | `IllegalArgumentException` from `UUID.fromString` | Validate input and use canonical format |
| `getObject(..., UUID.class)` unsupported | `SQLException` or `SQLFeatureNotSupportedException` | Read as string and parse if driver returns valid strings |
| Using `Types.OTHER` generically for all types | SQL type under-specified; driver rejects it | Identify the DB type name and binding mechanism |
| Storing JSON in text assuming DB validates schema | Invalid structures still get saved | Add application validation or DB constraints |
| Overly large or deeply nested JSON | High CPU, memory, or DB/parser limit exceeded | Enforce size, nesting-depth, and processing-time limits |
| Re-running `INSERT` right after connection drop during commit | May create duplicates if transaction already committed | Use unique request/idempotency keys and reconcile state |

Inside manual transactions, handle SQL errors using standard JDBC principles: `commit` only when all steps succeed, `rollback` on failure, noting that `rollback` itself can fail and `commit` outcome can be indeterminate if the connection drops.

Do not rely purely on DB error messages to drive business logic. `SQLException.getSQLState()` and `getErrorCode()` assist diagnostics; specific SQLState/vendor codes still depend on the DB and driver. Do not blindly retry all JSON/UUID errors, as syntax errors or invalid data will fail repeatedly.

## 10. Portability Verification Matrix

When an application may switch DBs or upgrade drivers, test these cases directly in a test environment:

| Test Case | Outcome to Confirm |
| --- | --- |
| Write/read native UUID via `setObject(UUID)` and `getObject(..., UUID.class)` | Does the driver support it? Are all 128 bits preserved round-trip? |
| Write UUID via `CHAR(36)` and `BINARY(16)` if used | Are formatting, length, byte order, and lookup queries consistent? |
| Bind JSON via `setString`, `CAST`, and driver object | Which approach works for the actual JSON column type? |
| Read JSON via `getString` and `getObject` | Which Java class is returned? Is JSON formatting modified? |
| SQL `NULL`, JSON literal `null`, JSON string `"null"` | Are all three cases distinguished properly? |
| Unicode JSON and large decimal numbers | Is there any character or precision loss across parser/DB? |
| JSON column with deep objects/arrays and large payloads | Are size, depth, bind/read latency, and memory acceptable? |
| `ResultSetMetaData.getColumnTypeName`, `getColumnClassName` | Does metadata align with what `getObject` actually returns? |
| `Types.OTHER` and `setNull(..., typeName)` | Does the driver genuinely support each custom type? |
| Batching, transactions, rollback, and driver upgrades | Do values retain types? Are errors and rollbacks stable? |

A small test might verify:

```text
Original UUID: 550e8400-e29b-41d4-a716-446655440000
Input JSON:    {"name":"Đà Nẵng","count":12345678901234567890,"active":true}

1. INSERT via PreparedStatement.
2. SELECT back via ResultSet.
3. Compare UUID as UUID.
4. Parse JSON and compare structure, value types, and numeric precision.
5. Test malformed JSON, SQL NULL, and JSON literal null.
6. Record DB/driver/version and the actual supported binding method.
```

If the DB normalizes JSON text, differences in raw bytes or key order are not necessarily bugs; what must be verified is **parsed data semantics** along with the properties business logic must preserve.

## 11. Practice Scenario: Multi-Database Event Service

A JDBC service receives HTTP requests containing `eventId` (UUID) and `payload` (JSON). The team wants to run on PostgreSQL today while preserving the ability to switch DBMSs later.

Implement step by step:

1. Define the domain contract: `eventId` is a `UUID`; `payload` must be validated for valid JSON and required fields before persistence.
2. Choose the PostgreSQL schema: `uuid` and `jsonb`. Implement a repository using `PreparedStatement`, testing both `CAST(? AS jsonb)` and `PGobject` in a test environment to pick a stable mechanism.
3. Use `getObject("id", UUID.class)` and `getString("payload")` to read back. If a driver lacks typed getters, record it and test an alternative conversion path.
4. Test JSON with Unicode, large numbers, nested arrays, JSON literal `null`, and invalid JSON. Assert parsed structures instead of raw string equality.
5. Inspect metadata of both columns and record DB/driver/version details in your test matrix.
6. Design an adapter or separate repository for another DB, backed by shared CRUD and correctness tests. Never copy PostgreSQL-specific syntax verbatim to the new DB.
7. If writing an outbox/audit record alongside the event, wrap all steps in one transaction; trigger a mid-transaction failure and verify rollback.

**Self-check:**

- Why is `Types.OTHER` insufficient to tell whether a column is `uuid` or `jsonb`?
- When is `setObject(index, UUID)` preferable to `setString(index, uuid.toString())`?
- Why can `PreparedStatement.setString(index, json)` be rejected on a `jsonb` column even with valid JSON text?
- Does `PGobject` belong to standard JDBC or the PostgreSQL driver? How does using it affect architecture?
- How does SQL `NULL` differ from JSON literal `null`?
- Why can JSON read back from `jsonb` differ from the original text while remaining semantically equivalent?
- When adding a new DB, which combinations of SQL types, Java classes, and drivers must be tested?

**Remember:** For UUID, JSON, and custom SQL types, JDBC provides the generic `setObject`/`getObject` mechanism, but **the actual Java types and conversion rules are determined by the driver and DB**. Distinguish native SQL types from compatible storage types, use `CAST` or driver objects when necessary, inspect `Types.OTHER` alongside actual type names, and verify round-trips on the real driver. Keep SQL parameterized, authorization enforced, and transactions structured properly so the application handles data accurately with a clear portability strategy.
