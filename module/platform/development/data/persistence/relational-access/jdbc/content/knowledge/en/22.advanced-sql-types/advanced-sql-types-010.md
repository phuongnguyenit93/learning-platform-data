# Designing a Converter Layer to Isolate Vendor Dependencies in JDBC

## 1. The Problem: One Business Value, Multiple SQL Representations

In **JDBC**, basic types such as `INTEGER`, `VARCHAR`, or `DECIMAL` have fairly direct APIs: `PreparedStatement.setInt()`, `setString()`, `setBigDecimal()`, and the corresponding getters on `ResultSet`. However, for **advanced SQL types**—JSON/JSONB, UUID, ARRAY, DBMS-defined enum types, XML, spatial data, intervals, or offset date/time types—conversion can depend on the **driver and database management system (DBMS)**.

For example, suppose an application stores event metadata as JSON:

- PostgreSQL supports `jsonb`; the pgJDBC driver can use `org.postgresql.util.PGobject` to bind parameters for this custom type.
- Another system stores JSON content in a `VARCHAR` column, where `setString()` and `getString()` generally fit.
- A third DBMS has its own JSON type and casting rules. Even with identical JSON content, you **cannot assume** the same binding approach works for every column type.

If `PGobject`, the `jsonb` type name, or `Types.OTHER` appears throughout domain models, services, and multiple DAOs, switching drivers forces widespread edits. The goal of a **converter layer (codec/adapter)** is to confine those details behind a small boundary; repositories continue using standard JDBC APIs, while business logic works strictly with Java values.

Important: isolating API dependencies **does not** mean every DBMS shares identical storage semantics. Changing vendors may still require migrations, rewriting DBMS-specific SQL, and re-benchmarking performance.

```mermaid
flowchart LR
    A[Domain: Event, String JSON] --> B[Service / Repository]
    B --> C[JdbcValueCodec String]
    C --> D[JsonTextCodec]
    C --> E[PostgresJsonbCodec]
    D --> F[SQL VARCHAR]
    E --> G[pgJDBC PGobject]
    G --> H[SQL JSONB]
```

## 2. Responsibility Boundaries Across Three Layers

| Layer | Should Know | Should Not Know |
| --- | --- | --- |
| **Domain** | Event IDs, JSON contents, and business rules. | `PGobject`, `Types.OTHER`, or how a driver creates SQL ARRAYs. |
| **JDBC Repository** | SQL statements, `?` positions, `Connection`, `PreparedStatement`, `ResultSet`. | How to construct driver-specific Java classes for a value. |
| **Infrastructure Codec** | Reading/writing one value, SQL `NULL`, corresponding SQL type, and required driver APIs. | When to accept orders, commit, or retry entire transactions. |

Examples of differences to isolate:

| Schema Type | Candidate Java/Domain Type | Dependency Concerns |
| --- | --- | --- |
| PostgreSQL `JSONB`, text-stored JSON | JSON `String` or application JSON tree | `PGobject` vs. `setString()`, JSON normalization, and validation. |
| `UUID`, `CHAR(36)`, `BINARY(16)` | `java.util.UUID` | String vs. byte encoding/decoding and byte-order conventions. |
| SQL `ARRAY` | `List<T>` | `Connection.createArrayOf()`, element type names, `java.sql.Array` lifecycle. |
| DBMS-specific enum | Java `enum` or string code | SQL type name, allowed values, and migrations. |
| `SQLXML` or XML in CLOB | `String` or XML model | Getters, parsers, streams, `free()`, and driver support levels. |
| Offset date/time | `OffsetDateTime` or `Instant` | Offset/zone semantics, JDBC 4.2 support, timestamp precision. |
| Spatial, IP, range types | Domain value object | Driver classes, coordinate systems/formats, and specialized SQL operators. |

Never build a catch-all utility that treats every `Types.OTHER` as JSONB: that JDBC type code can represent **many distinct custom types**. You need to know the specific column, schema, and active driver—not just an integer in metadata.

## 3. A Small, Typed Converter Interface

Place the following contract in code that depends only on `java.sql`:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public interface JdbcValueCodec<T> {
    void bind(PreparedStatement statement, int parameterIndex, T value)
            throws SQLException;

    T read(ResultSet result, int columnIndex) throws SQLException;
}
```

This contract is intentionally scoped to **a single value**:

1. `bind()` always assigns the requested parameter position, **even when `value` is Java `null`**; it never invokes `executeUpdate()`, `addBatch()`, or `commit()`.
2. `read()` reads one column from the current row, returns the corresponding Java value, and preserves the distinction between SQL `NULL` and a valid value.
3. When conversion fails, the codec throws `SQLException` (or an appropriate subclass). Never silently return an empty string or default object.

The interface uses 1-based column indices to keep the example concise. Another variant might accept `columnLabel` or split into `ParameterBinder<T>` and `ColumnReader<T>`. Expand only when actually needed, avoiding over-engineered frameworks.

### Two Illustrative Schemas, Not Strictly Equivalent

PostgreSQL option with JSONB:

```sql
CREATE TABLE app_events (
    event_id BIGINT PRIMARY KEY,
    metadata JSONB NULL
);
```

Alternative option **explicitly** storing JSON content as text:

```sql
CREATE TABLE app_events (
    event_id BIGINT PRIMARY KEY,
    metadata VARCHAR(8192) NULL
);
```

These are **two separate options**—do not execute both `CREATE TABLE` statements on the same schema. A text column does not automatically validate JSON syntax and imposes a length cap; PostgreSQL JSONB provides distinct storage, normalization, querying, and indexing mechanisms. A codec isolates how you talk to JDBC rather than erasing these differences.

## 4. Domain and Repository Know Nothing About `PGobject`

Keep JSON content as a `String` so the example focuses on the JDBC boundary; JSON structure validation belongs in the business layer or a dedicated component:

```java
public record Event(long id, String metadataJson) {}
```

The repository receives a `Connection` owned by the service so multiple operations can participate in one transaction. Both `INSERT` and `SELECT` rely solely on the generic interface:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class EventRepository {
    private final JdbcValueCodec<String> jsonCodec;

    public EventRepository(JdbcValueCodec<String> jsonCodec) {
        this.jsonCodec = Objects.requireNonNull(jsonCodec);
    }

    public void insert(Connection connection, Event event)
            throws SQLException {
        Objects.requireNonNull(connection, "connection");
        Objects.requireNonNull(event, "event");

        String sql =
            "INSERT INTO app_events (event_id, metadata) VALUES (?, ?)";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, event.id());
            jsonCodec.bind(ps, 2, event.metadataJson());

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to insert exactly one event");
            }
        }
    }

    public Optional<Event> findById(Connection connection, long eventId)
            throws SQLException {
        Objects.requireNonNull(connection, "connection");

        String sql =
            "SELECT event_id, metadata FROM app_events WHERE event_id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, eventId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                Event event = new Event(
                    rs.getLong(1),
                    jsonCodec.read(rs, 2)
                );
                if (rs.next()) {
                    throw new SQLException("Primary key query returned multiple rows");
                }
                return Optional.of(event);
            }
        }
    }
}
```

`EventRepository` imports no driver-specific classes. It only knows parameter/column 2 is converted by `JdbcValueCodec<String>`. Values remain **parameterized** via `PreparedStatement`, never concatenated directly into SQL.

If `addBatch()` is used, the repository must still bind **every parameter slot on each record**, including SQL `NULL`. A codec must never skip binding when a value is `null` or empty, as doing so could leave the previous record's parameter bound.

## 5. Pure JDBC Adapter for Text Columns

This option applies when the schema genuinely uses `VARCHAR`:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;

public final class JsonTextCodec implements JdbcValueCodec<String> {
    @Override
    public void bind(PreparedStatement ps, int index, String json)
            throws SQLException {
        if (json == null) {
            ps.setNull(index, Types.VARCHAR);
        } else {
            ps.setString(index, json);
        }
    }

    @Override
    public String read(ResultSet rs, int index) throws SQLException {
        return rs.getString(index); // SQL NULL -> Java null.
    }
}
```

This adapter **must not be assumed to work for every custom JSON type across every DBMS**. Some accept `setString()` with implicit conversion; others require explicit cast syntax or driver objects. If the column is `CLOB`, you may need `setCharacterStream()` and `getCharacterStream()` with explicit resource-lifecycle handling. Thus, "using standard JDBC" still depends on the concrete **column type contract**.

## 6. PostgreSQL JSONB Adapter Using `PGobject`

Place the following code in an infrastructure module that depends on **pgJDBC** (the library providing `org.postgresql.util.PGobject`). This is an intentional vendor dependency boundary:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import org.postgresql.util.PGobject;

public final class PostgresJsonbCodec implements JdbcValueCodec<String> {
    @Override
    public void bind(PreparedStatement ps, int index, String json)
            throws SQLException {
        if (json == null) {
            ps.setNull(index, Types.OTHER);
            return;
        }

        PGobject parameter = new PGobject();
        parameter.setType("jsonb");
        parameter.setValue(json);
        ps.setObject(index, parameter);
    }

    @Override
    public String read(ResultSet rs, int index) throws SQLException {
        Object raw = rs.getObject(index);
        if (raw == null) {
            return null;
        }
        if (raw instanceof PGobject value
                && "jsonb".equalsIgnoreCase(value.getType())) {
            return value.getValue();
        }
        throw new SQLException(
            "Unexpected JSONB value type: "
                + raw.getClass().getName());
    }
}
```

`bind()` allocates a **new `PGobject` for each binding** rather than reusing a mutable instance across batched rows. `setNull(index, Types.OTHER)` suits this PostgreSQL custom-type example; a codec for another vendor might require a different SQL type.

`read()` explicitly checks the class and type name returned by pgJDBC. If a driver version returns `String` or another type, the adapter raises an error to surface contract drift. You may switch to `rs.getString(index)` once you have **verified** your target pgJDBC version reads JSONB that way; do not scatter `instanceof PGobject` checks into repositories because of it.

**Semantic difference:** PostgreSQL JSONB may normalize whitespace, key order, and certain JSON representations. The string read back is not guaranteed to match the submitted string character-for-character. If business logic requires byte-for-byte preservation for digital signatures, raw checksums, or reconstructing exact original text, choose another storage model or store the raw text separately.

## 7. Select the Codec at Composition Time, Not Inside Each Repository

Two ways to wire the repository for two separate schemas:

```java
// When app_events.metadata is PostgreSQL JSONB:
EventRepository pgRepository =
    new EventRepository(new PostgresJsonbCodec());

// When another environment uses a VARCHAR column:
EventRepository textRepository =
    new EventRepository(new JsonTextCodec());
```

Select **one** adapter matching the connected schema. Services obtain connections via `DataSource`, execute work, and close them properly:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

static void saveEvent(
        DataSource source, EventRepository repository, Event event)
        throws SQLException {
    try (Connection connection = source.getConnection()) {
        repository.insert(connection, event);
    }
}
```

The snippet above executes only **one INSERT**. When a business workflow requires multiple operations to be atomic, the service must call `setAutoCommit(false)`, `commit()`, and `rollback()` on the **same connection**. A codec never acquires connections, commits, or retries partial business operations.

You can use `DatabaseMetaData` to verify the environment at startup:

```java
try (Connection connection = dataSource.getConnection()) {
    var meta = connection.getMetaData();
    System.out.println("DBMS=" + meta.getDatabaseProductName());
    System.out.println("Driver=" + meta.getDriverName());
}
```

This helps detect misconfigurations such as wiring `PostgresJsonbCodec` while connecting to a different DBMS. **Never automatically fall back to `JsonTextCodec` after an error**: silent fallback can alter data correctness. Selection must be driven explicitly by the active driver, column type, migrations, and defined business policies.

## 8. Distinguishing SQL NULL, JSON null, and Invalid Data

A codec must establish a clear contract for easily confused inputs:

| Input Value | `VARCHAR` Column with `JsonTextCodec` | `JSONB` Column with `PostgresJsonbCodec` |
| --- | --- | --- |
| Java `null` | SQL `NULL` via `setNull(..., Types.VARCHAR)`. | SQL `NULL` via `setNull(..., Types.OTHER)`. |
| Java `"null"` | Four-character string `null`. | **JSON null** value, distinct from SQL `NULL`. |
| Java `"{}"` | String containing two braces. | Empty JSON object. |
| Java `""` | Empty string, potentially valid in a text column. | Not valid JSON syntax; rejected by the DBMS. |
| Java `"{invalid}"` | May be stored unless a separate JSON validator exists. | DBMS rejects malformed JSONB syntax. |

Never substitute `"null"` or `"{}"` for Java `null` just to avoid an `if` branch: that **changes data semantics**. On read, `ResultSet.getObject() == null` means SQL `NULL`, whereas a `PGobject` whose `getValue()` is `"null"` represents JSON null.

If the domain uses a library's JSON tree, perform parsing/serialization in the application layer and pass validated JSON strings to the JDBC codec. Never let a codec swallow parse errors and return `{}`: that hides corrupted data and produces wrong business outcomes.

### Reading Metadata to Detect Type Drift

`ResultSetMetaData` helps verify what types a schema or `SELECT` query returns:

```java
try (ResultSet rows = statement.executeQuery()) {
    var columns = rows.getMetaData();
    for (int i = 1; i <= columns.getColumnCount(); i++) {
        System.out.printf("column=%s jdbcType=%d dbType=%s%n",
            columns.getColumnLabel(i),
            columns.getColumnType(i),
            columns.getColumnTypeName(i));
    }
}
```

`Types.OTHER` may be used by a driver for JSONB, enums, UUIDs, or other custom types. `getColumnTypeName()` reflects the DBMS-specific type name. Metadata is helpful for diagnostics, yet **insufficient** to safely deduce `setObject()` or `getObject()` behavior; real read/write tests remain essential.

## 9. Extending to UUID and ARRAY

### 9.1. UUID as Characters

A domain `UUID` may be stored in PostgreSQL's native `uuid` type, `CHAR(36)`, or `BINARY(16)` on other systems. For a character column with an agreed representation, a pure JDBC adapter can be written as:

```java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.Types;
import java.util.UUID;

public final class TextUuidCodec implements JdbcValueCodec<UUID> {
    @Override
    public void bind(PreparedStatement ps, int index, UUID id)
            throws SQLException {
        if (id == null) {
            ps.setNull(index, Types.CHAR);
        } else {
            ps.setString(index, id.toString());
        }
    }

    @Override
    public UUID read(ResultSet rs, int index) throws SQLException {
        String raw = rs.getString(index);
        if (raw == null) {
            return null;
        }
        try {
            return UUID.fromString(raw);
        } catch (IllegalArgumentException invalid) {
            throw new SQLDataException(
                "Invalid UUID in JDBC result", invalid);
        }
    }
}
```

This adapter targets **character columns**; do not apply it unchanged to native `uuid` or `BINARY(16)` columns without testing. For PostgreSQL, another adapter can use `setObject(index, uuid)` and `getObject(index, UUID.class)` when supported by the target driver. For `BINARY(16)`, define explicit byte-ordering rules for encoding and decoding rather than guessing from UUID strings.

### 9.2. ARRAY and Resource Lifecycles

For driver-supported array columns, JDBC defines `Connection.createArrayOf()` and `java.sql.Array`. Example with a PostgreSQL `tags TEXT[]` column:

```java
// connection, statement, and List<String> tags are already created.
java.sql.Array parameter =
    connection.createArrayOf("text", tags.toArray(String[]::new));
try {
    statement.setArray(1, parameter);
    statement.executeUpdate();
} finally {
    parameter.free();
}
```

Element type `"text"`, nested-array support, and null-element handling depend on the DBMS/driver. For ARRAY, binding often requires access to `Connection` to construct the SQL object, and may require **keeping `Array` alive until statement execution finishes**. You can introduce a specialized interface accepting a connection and execution callback rather than forcing simple codecs to carry this complex resource lifecycle.

Especially with `executeBatch()`, do not free `Array` too early if the driver reads parameter sets at execution time. Consult the documentation and test on the specific driver. If a DBMS lacks ARRAY support, moving to a relational child table `event_tags(event_id, tag)` is a **data-model change**, not just swapping one `setArray()` line.

`SQLXML`, `Blob`, and `Clob` also have their own lifecycles with `free()`; finish reading or writing before freeing them. The codec or adapter layer can handle cleanup, provided cleanup errors never mask primary read/write failures.

## 10. Isolating Value Conversion Does Not Isolate All SQL Dialects

A codec solves binding and reading **a single value**. It does not eliminate every vendor difference:

- **DDL:** PostgreSQL `JSONB`, text `VARCHAR`, UUID, and ARRAY are distinct column types; switching may require data migrations.
- **Queries:** JSON operators, array containment checks, temporal functions, or spatial filters have vendor-specific syntax.
- **Indexes and performance:** JSONB can be indexed and queried differently from text JSON; changing storage can force queries that ran inside the DB to pull data into Java.
- **Generated keys:** some DBMSs use proprietary `RETURNING` clauses; JDBC offers `getGeneratedKeys()`, though support and behavior vary.
- **Constraints:** native JSON columns can enforce syntax at the DBMS; plain text columns do not automatically provide that guarantee.

When supporting multiple DBMSs, you can extract a `SqlDialect` component in infrastructure to select appropriate SQL statements. `JdbcValueCodec` only converts values; `SqlDialect` supplies vendor SQL; the service decides transaction boundaries. Clear separation of responsibilities is far easier to maintain than a codec that chooses `JOIN`s, opens connections, commits, and binds parameters all at once.

## 11. Boundary Error Handling and Contract Testing

When data or driver behavior violates the contract, adapters should throw a clear `SQLException` instead of returning default values. `TextUuidCodec` translates parse errors into `SQLDataException` with `cause`; `PostgresJsonbCodec` rejects unexpected types to expose driver/schema drift. If a driver does not support an API such as `getObject(index, UUID.class)` or `createArrayOf()`, it may throw `SQLFeatureNotSupportedException` or another `SQLException`; avoid blindly retrying and instead review the adapter or schema.

Query timeouts, deadlocks, or lost connections must be handled at the **transaction-owning layer**. When a multi-row write fails, the service must roll back if atomicity is required; if rollback fails, preserve the original exception and attach cleanup errors via `addSuppressed()`. A codec never commits or retries a business step. Never log raw JSON containing tokens or personal data.

Unit tests can verify that a repository invokes `bind()` and `read()` at the right indices. However, mocking `PreparedStatement`/`ResultSet` **cannot prove** PostgreSQL accepts `PGobject` or that the driver reads back the expected class. Run integration tests against the actual driver, DBMS, and migrations:

| Scenario | `JsonTextCodec` / `VARCHAR` | `PostgresJsonbCodec` / `JSONB` |
| --- | --- | --- |
| Write/read `{"active":true}` | Reads text content back. | Reads JSONB back; compare by JSON semantics. |
| Java `null` | SQL `NULL`. | SQL `NULL`. |
| String `"null"` | Text `null`. | JSON null, distinct from SQL `NULL`. |
| Invalid JSON | May be stored if no external validator exists. | DBMS must reject malformed syntax. |
| Different key order/whitespace | Likely preserves original formatting. | Do not assume byte-for-byte preservation. |
| Schema drifts to wrong type | Schema test or statement surfaces mismatch. | Codec/test must fail loudly. |
| JDBC driver upgrade | Check setters/getters and column limits. | Verify binding behavior and returned `PGobject` class. |
| Multi-row batching | Verify every parameter is bound, including SQL `NULL`. | Verify new object creation and per-row values. |

With JSONB, if you have a JSON parser available, compare **parsed JSON trees** rather than raw bytes. For UUID/ARRAY, also test `NULL`, element types, ordering, invalid inputs, and `free()` lifecycles. Whenever upgrading drivers or switching DBMSs, re-run the integration test suite to catch new conversion discrepancies.

## 12. Common Pitfalls and Implementation Checklist

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Importing `PGobject` across domain and services. | Locks business logic to pgJDBC. | Confine driver dependencies to adapters. |
| Treating every `Types.OTHER` as JSONB. | Misreads UUIDs, enums, and other custom types. | Inspect the concrete schema and driver. |
| Using `setString()` for all JSON types. | Type errors or unintended implicit casts. | Use a codec tailored to each column type. |
| Skipping `bind()` when Java value is `null`. | Missing parameter binding or leaking prior batch parameters. | Always call `setNull()` with the right SQL type. |
| Conflating JSON null with SQL `NULL`. | Corrupted stored data and broken queries. | Enforce an explicit null contract. |
| Reusing mutable `PGobject` across rows. | Risk of corrupting values across batches. | Instantiate a fresh object per bind. |
| Swallowing JSON parse errors and returning `{}`. | Masks corrupted data. | Preserve errors with root causes. |
| Swapping only the codec when changing DBMSs. | Incompatible SQL, DDL, and indexes. | Coordinate SQL dialects and migrations together. |
| Letting a codec commit or retry. | Breaks business transaction boundaries. | Keep transaction ownership in services. |
| Silently falling back when driver lacks support. | Silently alters data semantics. | Fail fast or choose an explicit, tested alternative. |

Workflow when introducing an advanced SQL type:

1. Define the domain type and **`null` semantics**.
2. Inspect the SQL column, constraints, defaults, and DBMS/driver versions.
3. Define a small bind/read interface without leaking vendor-specific classes.
4. Implement storage-specific adapters and wire them **explicitly** at the composition root.
5. Keep `Connection` and transactions in the service; repositories only invoke the codec.
6. Test normal values, `NULL`, invalid inputs, batches, and schema drift.
7. Re-run integration tests and benchmark whenever changing drivers, DBMSs, or DDL.

## 13. Key Takeaways

In JDBC, a **codec/adapter** isolates how an advanced SQL type is converted between Java and the database. The domain holds business values; the repository uses `Connection`, `PreparedStatement`, and `ResultSet` through `JdbcValueCodec<T>`; only the adapter knows about `setObject()`, `setNull()`, `PGobject`, or driver-specific types. Being able to swap codecs does not make JSONB, text JSON, UUID, and ARRAY equivalent storage types. A sound solution requires **explicit schema contracts, deliberate adapter selection, independent transaction management, and integration tests against the real driver and DBMS**.
