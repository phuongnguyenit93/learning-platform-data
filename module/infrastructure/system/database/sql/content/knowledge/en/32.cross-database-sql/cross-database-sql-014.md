# Building a Shared SQL Layer and Per-Dialect Testing

## 1. Goals and Scope

An application may support PostgreSQL, MySQL, SQL Server, Oracle, or SQLite. All DBMSs understand SQL, yet they differ in syntax for pagination, upsert, generated keys, data types, JSON, UUID, Boolean, identifiers, transactions, and error codes.

A shared SQL layer must preserve the **same business contract** across all supported engines. It does not force every engine to execute an identical SQL string. Portable queries can be written once; engine-specific syntax is rendered by the corresponding dialect.

For example, fetching a page of the newest orders carries the same meaning everywhere, even though pagination SQL differs. The repository exposes a single common API, and the dialect renders the appropriate SQL fragment.

~~~text
Application / Service
        |
        v
Repository contract
        |
        +--------------------------+
        |                          |
        v                          v
Shared SQL core               Dialect capabilities
- bind values                 - pagination
- map rows                    - upsert
- transaction                 - generated keys
- resource lifecycle          - UUID / JSON / Boolean
        |                          |
        +-------------+------------+
                      |
                      v
                 JDBC / Driver
                      |
        PostgreSQL / MySQL / SQL Server
                Oracle / SQLite
~~~

This lesson uses Java and JDBC for illustration, yet the architectural and testing principles apply equally to other languages, ORMs, and frameworks.

## 2. Define the Contract Before Writing Dialects

Do not start with a massive interface. First describe the behavior the application actually needs.

Example:

~~~text
OrderRepository
  findById(id)
    - returns one order if it exists
    - returns empty if absent
    - never returns more than one order

  findPage(customerId, cursor, pageSize)
    - filters by customer
    - sorts by ordered_at DESC, order_id DESC
    - returns at most pageSize rows
    - cursor never duplicates or skips rows

  markPaid(orderId)
    - transitions only PENDING to PAID
    - returns the updated row count
    - does not alter any other status
~~~

The contract must clarify:

1. Cardinality: zero rows, one row, or many rows?
2. Nullability: which columns can be NULL?
3. Ordering: is there a stable sort order with a unique tie-breaker?
4. Pagination: offset or keyset? Is snapshot consistency required?
5. Concurrency: when two requests update concurrently, what outcome is expected?
6. Atomicity: which operations must commit or roll back together?
7. Error semantics: how are duplicate keys, deadlocks, and timeouts mapped?
8. Type mapping: what contracts govern UUID, Boolean, decimal, timestamp, and JSON?
9. Compatibility: which DBMS and driver versions are supported?
10. Performance: what are target data volumes, latencies, and concurrency levels?

An API that leaves these points undefined merely hides differences instead of solving them.

## 3. Separating Portable SQL from Dialect SQL

| Group | Examples | Organization |
| --- | --- | --- |
| Portable SQL | SELECT, INSERT, UPDATE, DELETE, JOIN, EXISTS, bind parameters | Write once if schemas are compatible |
| Dialect SQL | LIMIT/OFFSET, upsert, generated key, lock clause | One implementation per DBMS |
| Vendor-specific | JSONB, SQL Server OUTPUT, Oracle hints | Dedicated adapter/repository with contracts and tests |

Prefer standard SQL whenever it is clear enough:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE customer_id = ?
ORDER BY order_id
~~~

Do not force every DBMS into a single “one-size-fits-all” SQL query full of conditional branches, implicit casts, or emulated functions. That approach is hard to optimize and hard to understand.

Avoid scattering DBMS name checks throughout repositories:

~~~java
if (databaseName.contains("PostgreSQL")) {
    // Engine-specific SQL
} else if (databaseName.contains("MySQL")) {
    // Engine-specific SQL
}
~~~

Select a single dialect at the composition root and inject it into the persistence layer.

## 4. Separation of Responsibilities

Reference layout:

~~~text
domain/
  Order.java
  OrderStatus.java
repository/
  OrderRepository.java
  JdbcOrderRepository.java
persistence/
  DataSourceFactory.java
  JdbcExecutor.java
  RowMapper.java
  SqlParameter.java
  TransactionRunner.java
  dialect/
    SqlDialect.java
    PostgreSqlDialect.java
    MySqlDialect.java
    SqlServerDialect.java
    OracleDialect.java
    SqliteDialect.java
test/
  dialect/
  repository-contract/
  integration/
  migration/
~~~

- **Domain:** business models and rules, free of SQL.
- **Repository interface:** expresses data operations in domain terms.
- **Repository implementation:** coordinates queries and row mapping.
- **JdbcExecutor:** binds parameters, executes statements, maps rows, and closes Statement/ResultSet resources.
- **SqlDialect:** generates DBMS-dependent syntax.
- **TransactionRunner:** manages transactions when not using a framework transaction manager.
- **Integration tests:** verify the contract against real databases and drivers.

Never couple the domain layer to UUID formats, JSONB representations, or error codes specific to one DBMS.

## 5. Designing SqlDialect and Capabilities

### 5.1. Start with a small interface

~~~java
public interface SqlDialect {
    String name();
    String paginationClause();
    GeneratedKeyMode generatedKeyMode();
}
~~~

As real use cases arise, capabilities can be split out:

~~~java
public interface PaginationDialect {
    String renderPage(PageRequest page);
}

public interface UuidDialect {
    void bindUuid(PreparedStatement statement,
                  int index,
                  UUID value) throws SQLException;

    UUID readUuid(ResultSet resultSet,
                  String column) throws SQLException;
}
~~~

Do not force every dialect to implement every capability. If a DBMS lacks a requested feature, report unsupported explicitly rather than rendering broken SQL.

### 5.2. Describe capabilities at the right granularity

~~~java
public enum GeneratedKeyMode {
    JDBC_GENERATED_KEYS,
    RETURNING_CLAUSE,
    OUTPUT_CLAUSE,
    OUT_PARAMETER,
    APPLICATION_GENERATED
}
~~~

A capability record can be helpful:

~~~java
public record DialectCapabilities(
    boolean supportsNativeBoolean,
    boolean supportsNativeUuid,
    boolean supportsSavepoints,
    boolean supportsReturning
) {}
~~~

Avoid overly broad flags such as `supportsJson` representing every JSON feature. JSON storage types, JSON aggregation, JSON path queries, and JSON indexing are distinct capabilities.

Capabilities must tie to **DBMS version, driver version, and configuration**, not product name alone.

### 5.3. Selecting the dialect at the composition root

~~~java
public final class PersistenceConfiguration {
    public static SqlDialect createDialect(String name) {
        return switch (name.toLowerCase(Locale.ROOT)) {
            case "postgresql" -> new PostgreSqlDialect();
            case "mysql" -> new MySqlDialect();
            case "sqlserver" -> new SqlServerDialect();
            case "oracle" -> new OracleDialect();
            case "sqlite" -> new SqliteDialect();
            default -> throw new IllegalArgumentException(
                "Unsupported SQL dialect: " + name
            );
        };
    }
}
~~~

Configuration can be verified using JDBC `DatabaseMetaData`:

~~~java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();
    String product = metadata.getDatabaseProductName();
    String version = metadata.getDatabaseProductVersion();

    // Match against configuration; refuse startup if incompatible.
}
~~~

Configuration drives dialect selection; metadata detects misconfiguration or mismatched drivers early.

## 6. Shared JDBC Execution Layer

### 6.1. RowMapper and SqlParameter

~~~java
@FunctionalInterface
public interface RowMapper<T> {
    T map(ResultSet resultSet) throws SQLException;
}

public record SqlParameter(Object value, int jdbcType) {}
~~~

Parameter binding:

~~~java
private void bind(
        PreparedStatement statement,
        List<SqlParameter> parameters) throws SQLException {

    for (int i = 0; i < parameters.size(); i++) {
        SqlParameter parameter = parameters.get(i);
        int index = i + 1;

        if (parameter.value() == null) {
            statement.setNull(index, parameter.jdbcType());
        } else {
            statement.setObject(
                index,
                parameter.value(),
                parameter.jdbcType()
            );
        }
    }
}
~~~

For UUID, JSON, arrays, timestamps, or vendor-specific types, `setObject` may require driver-specific handling. A dialect-provided `ParameterBinder` can handle this cleanly. Never assume every driver maps a given Java type identically.

### 6.2. Querying and mapping

~~~java
public <T> List<T> query(
        Connection connection,
        String sql,
        List<SqlParameter> parameters,
        RowMapper<T> mapper) throws SQLException {

    List<T> rows = new ArrayList<>();

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        bind(statement, parameters);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                rows.add(mapper.map(resultSet));
            }
        }
    }

    return rows;
}
~~~

In this pattern, the caller owns the Connection and transaction; the executor owns the PreparedStatement and ResultSet. The mapper only reads the current row and never retains the ResultSet after returning.

If an executor acquires a connection from a DataSource on its own, that method must close the connection itself. Never mix the two ownership models.

### 6.3. Executing updates

~~~java
public int update(
        Connection connection,
        String sql,
        List<SqlParameter> parameters) throws SQLException {

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        bind(statement, parameters);
        return statement.executeUpdate();
    }
}
~~~

The repository interprets the update count per contract: `0` may mean not found or an invalid state; `1` means success; greater than `1` may violate a uniqueness assumption.

### 6.4. Never leak a ResultSet outward

A `ResultSet` is tied to its `Statement` and `Connection`. Map results into DTOs/Lists for reasonably sized sets, or use a callback/stream with explicit lifecycle management. Never hold a connection open while waiting on HTTP responses or external service calls.

## 7. Binding Values and Allowlisting Identifiers

Question marks in `PreparedStatement` represent **values** only, never table or column names.

Never write:

~~~sql
SELECT ? FROM orders
ORDER BY ?
~~~

to bind column names. When dynamic sorting is required, select SQL fragments from an enum/allowlist:

~~~java
public enum OrderSort {
    NEWEST("ordered_at DESC, order_id DESC"),
    OLDEST("ordered_at ASC, order_id ASC"),
    STATUS("order_status ASC, order_id ASC");

    private final String sql;

    OrderSort(String sql) {
        this.sql = sql;
    }

    public String sql() {
        return sql;
    }
}
~~~

Only fragments defined in code may be appended to SQL. Filter values must still be bound through `PreparedStatement`.

### 7.1. IN lists

A single placeholder does not represent an entire list:

~~~sql
WHERE order_id IN (?)
~~~

Binding `"1,2,3"` still passes a single scalar string. Generate the exact number of placeholders and bind each ID individually:

~~~java
String placeholders = ids.stream()
    .map(id -> "?")
    .collect(Collectors.joining(", "));

String sql = "SELECT order_id FROM orders WHERE order_id IN ("
    + placeholders + ")";
~~~

Handle empty lists before constructing SQL; never emit an empty `IN ()`. The contract can typically define an empty input list to return an empty result immediately without querying the DB.

For very large lists, consider temporary tables, SQL Server table-valued parameters, array parameters, or bulk loading per dialect.

### 7.2. LIKE

Binding `LIKE` parameters prevents SQL injection, yet `%` and `_` still act as wildcards. When literal substring matching is needed, escape wildcards according to DBMS rules and specify `ESCAPE` appropriately.

## 8. Dialect-Specific Pagination

### 8.1. Contract

~~~java
public record PageRequest(int pageSize, long offset) {
    public PageRequest {
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("Invalid page size");
        }
        if (offset < 0) {
            throw new IllegalArgumentException("Invalid offset");
        }
    }
}
~~~

A pagination contract requires stable ordering, bounded page size, and bound values. The dialect changes syntax, not semantics.

### 8.2. PostgreSQL, MySQL, and SQLite

~~~sql
SELECT order_id, order_status
FROM orders
WHERE customer_id = ?
ORDER BY ordered_at DESC, order_id DESC
LIMIT ? OFFSET ?
~~~

Verify parameter binding for `LIMIT`/`OFFSET` and parameter types against each driver/version. If rendering integers directly, render only validated, code-controlled values.

### 8.3. SQL Server

~~~sql
SELECT order_id, order_status
FROM dbo.orders
WHERE customer_id = ?
ORDER BY ordered_at DESC, order_id DESC
OFFSET ? ROWS
FETCH NEXT ? ROWS ONLY
~~~

`OFFSET`/`FETCH` requires `ORDER BY`. Older versions may require `ROW_NUMBER()` or `TOP`.

### 8.4. Oracle

Oracle 12c and later support:

~~~sql
SELECT order_id, order_status
FROM orders
WHERE customer_id = ?
ORDER BY ordered_at DESC, order_id DESC
OFFSET ? ROWS
FETCH NEXT ? ROWS ONLY
~~~

Older Oracle versions use `ROWNUM` or `ROW_NUMBER()`. Always verify the minimum supported version.

### 8.5. Keyset pagination

Large offsets force the database to skip over many rows. Keyset pagination uses the last key from the previous page:

~~~sql
SELECT order_id, ordered_at, order_status
FROM orders
WHERE customer_id = ?
  AND (
      ordered_at < ?
      OR (ordered_at = ? AND order_id < ?)
  )
ORDER BY ordered_at DESC, order_id DESC
LIMIT ?
~~~

The cursor predicate must match `ORDER BY` and include a unique tie-breaker. If a sort column is nullable, specify NULL positioning and write the matching cursor predicate.

Test on every DBMS: page size 1, final page, empty sets, duplicate timestamps, NULL ordering, and concurrent inserts/deletes between requests.

## 9. Dialect-Specific Upsert

### 9.1. Define the contract

Before writing an upsert, define:

- Unique/business key;
- Columns permitted to update;
- Columns that must stay untouched;
- Insert/update return contract;
- Concurrent key creation behavior;
- Duplicate, deadlock, and retry handling.

Never build one generic upsert helper for every table without an explicit specification.

### 9.2. PostgreSQL

~~~sql
INSERT INTO feature_flags (flag_key, is_enabled)
VALUES (?, ?)
ON CONFLICT (flag_key)
DO UPDATE SET is_enabled = EXCLUDED.is_enabled
~~~

Requires a matching unique constraint/index. `EXCLUDED` represents the proposed row.

### 9.3. MySQL

~~~sql
INSERT INTO feature_flags (flag_key, is_enabled)
VALUES (?, ?)
ON DUPLICATE KEY UPDATE
    is_enabled = VALUES(is_enabled)
~~~

`VALUES(column)` is deprecated in newer MySQL releases; row aliases are recommended where supported. The dialect must align with the application's minimum version.

### 9.4. SQLite

~~~sql
INSERT INTO feature_flags (flag_key, is_enabled)
VALUES (?, ?)
ON CONFLICT(flag_key)
DO UPDATE SET is_enabled = excluded.is_enabled
~~~

Verify the minimum SQLite version supporting `UPSERT`.

### 9.5. SQL Server

`MERGE` has dedicated syntax requiring version and workload testing. An alternative is UPDATE followed by INSERT inside a transaction:

~~~sql
UPDATE dbo.feature_flags
SET is_enabled = ?
WHERE flag_key = ?;

-- If no row matched:
INSERT INTO dbo.feature_flags(flag_key, is_enabled)
VALUES (?, ?);
~~~

This approach requires handling race conditions and unique violations. The unique constraint remains the final line of defense. Never assume an update count of 0 always means the row is absent, since drivers/DBMSs can report different counts when the new value equals the existing value.

### 9.6. Oracle

~~~sql
MERGE INTO feature_flags target
USING (
    SELECT ? AS flag_key, ? AS is_enabled
    FROM dual
) source
ON (target.flag_key = source.flag_key)
WHEN MATCHED THEN
    UPDATE SET target.is_enabled = source.is_enabled
WHEN NOT MATCHED THEN
    INSERT (flag_key, is_enabled)
    VALUES (source.flag_key, source.is_enabled)
~~~

This is Oracle syntax; test concurrency, unique constraints, and outputs against the target version.

### 9.7. Concurrent upsert tests

Use two concurrent connections/transactions upserting the same new key. Check final row count, unique constraints, winning/losing transactions, mapped errors, and whether retries create duplicates. SQL-rendering unit tests cannot verify this.

## 10. Generated Keys

The same ID-returning contract can be implemented in different ways:

- JDBC `getGeneratedKeys()`;
- PostgreSQL `RETURNING`;
- SQL Server `OUTPUT INSERTED`;
- Oracle sequences and `RETURNING INTO`;
- MySQL auto-increment;
- SQLite `RETURNING` on supported versions or driver equivalents.

JDBC generated keys:

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(
             "INSERT INTO orders(customer_id, order_status) VALUES (?, ?)",
             Statement.RETURN_GENERATED_KEYS
         )) {

    statement.setLong(1, customerId);
    statement.setString(2, "NEW");
    statement.executeUpdate();

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Generated key was not returned");
        }
        long id = keys.getLong(1);
    }
}
~~~

PostgreSQL:

~~~sql
INSERT INTO orders(customer_id, order_status)
VALUES (?, ?)
RETURNING order_id, order_status
~~~

SQL Server:

~~~sql
INSERT INTO dbo.orders(customer_id, order_status)
OUTPUT INSERTED.order_id, INSERTED.order_status
VALUES (?, ?)
~~~

Oracle can use sequence `NEXTVAL` and `RETURNING INTO`/`OUT` parameters per driver. Never run `SELECT MAX(id)` after `INSERT`: another transaction may generate a newer ID between the two statements.

Batch generated keys and the number of returned keys depend on the driver; integration tests are essential.

## 11. Data Types and Functions Requiring Per-Dialect Mapping

| Concept | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Boolean | BOOLEAN | TINYINT alias | BIT | NUMBER(1)/CHAR(1); BOOLEAN in newer releases | INTEGER 0/1 |
| UUID | UUID | CHAR(36)/BINARY(16) | UNIQUEIDENTIFIER | RAW(16)/CHAR(36) | TEXT/BLOB |
| JSON | JSON/JSONB | JSON | FOR JSON, JSON functions | SQL/JSON | JSON functions per build/version |
| Empty string | Distinct from NULL | Distinct from NULL | Distinct from NULL | Empty character string treated as NULL | Distinct from NULL |

When storing binary UUIDs, define byte order and test round-trips. When using nullable Booleans, distinguish `false` from `NULL`. If empty strings must stay distinct from `NULL`, Oracle `VARCHAR2` cannot preserve both states natively.

Dates and times also need crisp contracts: `DATE` is a calendar date; timestamps without timezone may represent local date-times; timestamps with offset represent instants. Pick `LocalDate`, `LocalDateTime`, or `OffsetDateTime` by domain semantics, not just column name.

Differences among `||`, `+`, `CONCAT`, `CONCAT_WS`, and `NULL` can alter outputs. Encapsulate sensitive expressions inside dialects and test with `NULL`, empty strings, whitespace, and Unicode.

## 12. Identifiers, Schemas, and Naming

Table and column names are not values and cannot be bound with `?`. Quoting syntax differs:

- PostgreSQL uses double quotes;
- MySQL uses backticks, or `ANSI_QUOTES` depending on configuration;
- SQL Server uses square brackets or double quotes depending on `QUOTED_IDENTIFIER`;
- Oracle and SQLite use double quotes under their respective rules.

Avoid keyword column names. Adopt a consistent naming convention and never mix quoted and unquoted identifiers haphazardly.

`schema`, `catalog`, and `database` do not share identical meanings across all DBMSs. If a schema or tenant name is dynamic, resolve it from configuration or an allowlist rather than concatenating request input into SQL.

## 13. Transactions, Isolation, and Errors

JDBC provides a common transaction API:

~~~java
connection.setAutoCommit(false);
try {
    // Execute SQL statements within the same business operation.
    connection.commit();
} catch (SQLException | RuntimeException e) {
    connection.rollback();
    throw e;
}
~~~

However, DBMSs differ in default isolation levels, lock behavior, deadlocks, DDL transactionality, and retryable errors.

For deadlocks and serialization failures:

- Identify `SQLSTATE` or vendor codes per driver;
- Roll back the entire transaction;
- Retry up to a limit with backoff and jitter;
- Keep transactions short;
- Use idempotency keys or idempotent operations;
- Never retry syntax errors, constraint errors, or business errors as transient failures.

DDL rollback behavior varies across DBMSs. Test migrations against the exact target engine/version on both empty databases and populated databases.

`FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, and lock acquisition differ. If using queue workers or pessimistic locking, treat locking as a distinct capability rather than swapping SQL keywords mechanically.

## 14. Migrations and Version Compatibility

Reference migration structure:

~~~text
db/migration/
  common/
    V001__create_core_tables.sql
  postgresql/
    V002__postgresql_indexes.sql
  mysql/
    V002__mysql_indexes.sql
  sqlserver/
    V002__sqlserver_objects.sql
  oracle/
    V002__oracle_sequences.sql
  sqlite/
    V002__sqlite_constraints.sql
~~~

Tools such as Flyway and Liquibase have their own migration resolution rules; this illustrates the conceptual split. Never let two migrations with the same version accidentally apply to one database.

Pin both minimum DBMS version and driver version per engine. Never rely on `latest` as a long-term compatibility contract. CI should run both minimum supported versions and planned production versions.

When evolving schemas, consider expand-and-contract:

1. Expand: add structures compatible with existing code.
2. Backfill: migrate existing data.
3. Switch: deploy code reading and writing the new structure.
4. Validate: verify data and metrics.
5. Contract: drop legacy structures in a subsequent release.

Online DDL, locking, and rollback depend on the DBMS. Measure on production-like datasets.

## 15. Per-Dialect Testing Strategy

### 15.1. Test layers

| Layer | Goal | Tools / target |
| --- | --- | --- |
| Domain unit tests | Business rules independent of SQL | JUnit, plain objects |
| Dialect unit tests | SQL fragments, bind order, capabilities | JUnit |
| Repository contract tests | Identical repository behavior across each DBMS | Real integration tests |
| Migration tests | DDL, migrations, and schema drift | Exact-version databases |
| Performance/concurrency | Query plans, locks, races, and latencies | Real DBMSs, representative data |

Mocked connections help verify control flow, yet they never reproduce a DBMS's parser, optimizer, type conversions, constraints, or concurrency behavior.

### 15.2. Unit testing SQL renderers

~~~java
@Test
void postgresPaginationUsesLimitOffset() {
    SqlDialect dialect = new PostgreSqlDialect();
    assertEquals("LIMIT ? OFFSET ?", dialect.paginationClause());
}

@Test
void sqlServerPaginationUsesOffsetFetch() {
    SqlDialect dialect = new SqlServerDialect();
    assertEquals(
        "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
        dialect.paginationClause()
    );
}
~~~

Assert SQL fragments, placeholder count and ordering, bind types, identifier allowlists, and unsupported capability handling. Avoid relying solely on brittle full-string snapshots when individual components can be verified cleanly.

### 15.3. Repository contract tests

Define a behavioral test suite executed against each `DataSource`:

~~~java
abstract class OrderRepositoryContractTest {
    protected abstract DataSource dataSource();
    protected OrderRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        resetSchema(dataSource());
        repository = createRepository(dataSource());
    }

    @Test
    void returnsEmptyWhenOrderDoesNotExist() throws Exception {
        assertTrue(repository.findById(999999L).isEmpty());
    }

    @Test
    void findsOrderById() throws Exception {
        insertOrder(dataSource(), 1001L, 1L, "PENDING");
        Order order = repository.findById(1001L).orElseThrow();

        assertEquals(1001L, order.id());
        assertEquals(OrderStatus.PENDING, order.status());
    }
}
~~~

Each DBMS provides its own DataSource and migration setup class. The sample shows the structural pattern; each test must isolate its schema/database or safely reset fixtures when running in parallel.

### 15.4. Real databases in CI

Testcontainers can start DBMS containers locally and in CI; CI can also point to managed database instances. Be sure to:

- Pin container images and versions;
- Wait for database readiness before migrating;
- Use matching driver versions;
- Clean up test state;
- Never use the `latest` tag for compatibility gates;
- Test the actual target engine rather than substituting H2.

H2 is useful for fast unit feedback, yet it does not prove compatibility with PostgreSQL, SQL Server, Oracle, or MySQL.

### 15.5. CI matrix

~~~text
               Unit   PostgreSQL   MySQL   SQL Server   Oracle   SQLite
Domain           X
Dialect          X
Repository               X           X         X          X        X
Migration                X           X         X          X        X
Concurrency              X           X         X          X
~~~

You can run a subset of the matrix on pull requests and the full matrix nightly or on release candidates. Every claimed supported dialect must be verified periodically; any change to a dialect must run that dialect's contract suite.

## 16. Datasets and Edge Cases

Fixtures should include:

- Zero rows, one row, and many rows;
- NULL, empty strings, whitespace, and Unicode;
- Valid/invalid UUIDs and round-trips;
- Boolean TRUE/FALSE/NULL when nullable;
- Decimals at precision/scale boundaries;
- Duplicate timestamps and mixed offsets;
- Duplicate keys, missing FKs, and CHECK failures;
- Duplicate sort values and nullable sort columns.

Transaction tests should verify commits, rollbacks, savepoints, deadlocks, timeouts, concurrent updates, and upsert races.

Pagination tests should verify page size 1, final pages, rows mutated between requests, tie-breakers, and absence of duplicates or skips per contract.

Generated key and type tests should verify single inserts, batch inserts, UUID mapping, nullable Booleans, `BigDecimal`, dates/times, and JSON serialization.

## 17. Avoiding Environment-Dependent Tests

- **Timezone:** pin session/JVM timezones or assert against UTC/offset contracts.
- **Locale/collation:** test casing, accents, and Unicode on the real DBMS.
- **Identifier casing:** use explicit aliases rather than relying on driver case conversion.
- **Clock:** inject a `Clock` and supply fixed instants.
- **UUID:** inject a generator or supply fixed UUIDs in tests.
- **Concurrency:** use barriers/latches to enforce interleaving rather than fixed sleeps.

Never depend on row order when `SELECT` omits `ORDER BY`.

## 18. Migrations and Schema Drift

Test migrations both from an empty database and from older schema versions. Verify:

- Primary, unique, and foreign keys;
- Nullability, CHECK constraints, and DEFAULT values;
- Precision/scale;
- Cascade behaviors;
- Indexes and generated columns;
- Legacy data and edge cases.

DDL text across DBMSs does not need to match literally. Compare **contracts and behavior**, not verbatim DDL text.

Certain physical differences are acceptable: PostgreSQL `UUID` vs. MySQL `BINARY(16)`, SQL Server `BIT` vs. PostgreSQL `BOOLEAN`, Oracle sequences vs. identities. What matters is upholding the exact application semantics.

## 19. Per-Engine Performance Testing

Valid SQL generation does not prove fast execution. Inspect per DBMS:

- Execution plans and index usage;
- Estimated vs. actual rows;
- Logical/physical reads;
- Lock waits and deadlocks;
- CPU and I/O;
- Latency p50/p95/p99;
- Connection pool wait times.

Test data should mirror real distributions: tenant skew, NULL ratios, foreign-key cardinality, text/JSON payload sizes, and write rates.

Indexes are not universally portable: partial/filtered indexes, expression indexes, included columns, clustered indexes, GIN/GiST, and online builds differ. Place them in engine-specific migrations and inspect query plans on each target engine.

## 20. Buying a Library or Building Custom Dialects?

| Option | Best fit when | Tradeoffs |
| --- | --- | --- |
| Plain JDBC + small dialects | Small apps, few DBMSs, tightly controlled SQL | Manual mapping and resource management |
| jOOQ | Complex SQL needing a type-safe DSL | Extra dependency, codegen/licensing by edition |
| Spring JDBC | Spring apps wanting templates and transaction integration | Coupling to Spring abstractions |
| MyBatis | Explicit SQL with flexible mapping | Mappers and dialects still require structure |
| Hibernate/JPA | Domain/entity-centric CRUD | Generated SQL and specialized queries still need testing |
| Other query DSLs | Structured query building | Must verify exact dialect coverage |

No library eliminates DBMS differences. Evaluate minimum version support, dialect coverage, generated SQL quality, transaction/resource lifecycle, migration integration, licensing, and debuggability.

## 21. Common Architectural Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Forcing one SQL string for all DBMSs | Hard to optimize and hard to read | Portable core + dialect fragments |
| Scattering `if databaseName` checks | Fragmented logic prone to drift | Select dialect at composition root |
| Giant unused dialect interfaces | Over-engineered abstractions | Add capabilities only for real use cases |
| Overly broad `supportsJson` flag | Misrepresents engine capabilities | Granular use-case capabilities |
| Binding column names with `?` | Placeholders bind values only | Allowlist identifiers |
| Concatenating user input into SQL | SQL injection | PreparedStatement parameters |
| `IN (?)` with CSV strings | Binds a single string value | Generate placeholders or table parameters |
| Unhandled empty lists | Broken SQL or ambiguous semantics | Explicit empty-list contract |
| Upsert without a unique key | Duplicates under concurrency | Unique constraint + transaction |
| Using `MERGE` without testing races | Unexpected concurrent behavior | Test per engine/version |
| `SELECT MAX(id)` | Can capture another transaction's ID | Generated keys / RETURNING / OUTPUT |
| Assuming identical UUID byte mappings | Corrupted byte order | Per-dialect binder/mapper |
| Testing only with H2 | Misses real engine differences | Real DBMS integration tests |
| Testing only `latest` versions | Breaks minimum-version compatibility | Pin and run minimum supported versions |
| Missing `ORDER BY` | Flaky tests | Deterministic sort with tie-breaker |
| Retrying every `SQLException` | Duplicates or retrying permanent failures | Error translation + idempotency |
| Asserting SQL text alone | Misses semantics and performance bugs | Contract + integration + query plans |
| Domain layer knowing vendor details | Domain coupled to one DBMS | Keep vendor specifics in persistence |

## 22. Implementation Roadmap

1. List all supported DBMSs, server versions, and driver versions.
2. Define repository contracts: cardinality, ordering, nullability, transactions, and errors.
3. Write portable SQL first with bound parameters and explicit column aliases.
4. Extract pagination, upsert, generated keys, UUID/Boolean/JSON, and locking clauses into dialects.
5. Choose DataSource, transaction manager, and resource ownership rules.
6. Write unit tests for SQL renderers, parameter order, and allowlists.
7. Run repository contract suites against real databases.
8. Test migrations from both empty schemas and legacy schemas.
9. Test concurrency, deadlocks, timeouts, rollbacks, and retries.
10. Measure query plans and latencies on representative datasets.
11. Maintain the compatibility matrix and CI runs.
12. Roll out schema changes using expand-and-contract.

## 23. Practice Exercises with Answers

### Exercise 1 — Portable SQL

Does `SELECT` filtered by `customer_id` with `ORDER BY order_id` require a separate dialect?

**Answer:** Usually no if schemas match. Pagination typically requires a dialect.

### Exercise 2 — Pagination

Why can't `LIMIT`/`OFFSET` be copied verbatim to SQL Server?

**Answer:** SQL Server uses `ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY` on supported releases; older versions require other strategies.

### Exercise 3 — Dialect selection

Should repositories inspect the DBMS name individually, or should a startup-selected dialect be injected?

**Answer:** Select and inject at the composition root; verify configuration using metadata.

### Exercise 4 — Placeholders

Can column names be bound with `ORDER BY ?`?

**Answer:** No. Placeholders represent values. Identifiers must come from an allowlist.

### Exercise 5 — SQL injection

Does trimming input make SQL string concatenation safe?

**Answer:** No. Use `PreparedStatement` value binding.

### Exercise 6 — IN lists

Why doesn't `IN (?)` with `"1,2,3"` behave like three placeholders?

**Answer:** The driver binds one string value. Generate individual placeholders and bind each ID, or use array/table-valued parameters.

### Exercise 7 — Empty lists

What should a repository do when passed an empty list of IDs?

**Answer:** Follow an explicit contract; typically return an empty list immediately without running SQL.

### Exercise 8 — Upsert contract

What must be specified before implementing upsert?

**Answer:** Business key, updatable columns, preserved columns, race behavior, insert/update output contract, and error handling.

### Exercise 9 — PostgreSQL upsert

Which clause handles conflicts in PostgreSQL `INSERT`?

**Answer:** `ON CONFLICT (...) DO UPDATE` or `DO NOTHING`.

### Exercise 10 — MySQL upsert

What is MySQL's duplicate-key syntax?

**Answer:** `ON DUPLICATE KEY UPDATE`. Mind row aliases per version; `VALUES(column)` is deprecated in newer releases.

### Exercise 11 — SQL Server

Is `MERGE` portable syntax?

**Answer:** No. It is vendor-specific and requires concurrency/version testing. An UPDATE + INSERT inside a transaction with a unique constraint and race handling is an alternative.

### Exercise 12 — Generated keys

Why is `SELECT MAX(id)` after `INSERT` unsafe?

**Answer:** Another transaction can insert before `SELECT MAX` runs. Use generated keys, `RETURNING`, `OUTPUT`, or sequences.

### Exercise 13 — Binary UUIDs

Can MySQL `BINARY(16)` and PostgreSQL `UUID` be shared without checking byte order?

**Answer:** No. Test with known vectors and round-trips per driver.

### Exercise 14 — Boolean mapping

Why is a per-dialect Boolean binder/mapper needed?

**Answer:** Column types, SQL literals, JDBC getters/setters, and NULL semantics can differ.

### Exercise 15 — Oracle empty strings

Does Oracle `VARCHAR2` store empty strings separately from `NULL`?

**Answer:** No. Empty character strings are treated as `NULL`; adjust the contract or store an explicit indicator if both must stay distinct.

### Exercise 16 — Contract tests

Do SQL string unit tests prove a repository works on SQL Server?

**Answer:** No. Integration tests against SQL Server and its driver are required.

### Exercise 17 — H2

Why can't H2 replace PostgreSQL or MySQL testing?

**Answer:** H2 differs from target engines in parser rules, data types, functions, transactions, and optimizer behavior.

### Exercise 18 — Minimum version

Why must CI test the minimum supported DBMS version?

**Answer:** Newer features may not exist on older versions; testing only `latest` misses backward-compatibility failures.

### Exercise 19 — Ordering

Does a `SELECT` without `ORDER BY` guarantee returning the first inserted row?

**Answer:** No. SQL makes no ordering guarantee without `ORDER BY`.

### Exercise 20 — Pagination ties

Two orders share the same `ordered_at`. Is a cursor containing only `ordered_at` sufficient?

**Answer:** No. Add a unique key such as `order_id` to both `ORDER BY` and the cursor predicate.

### Exercise 21 — Transaction boundaries

If two repositories participate in one business action yet each opens its own connection, do they share a transaction?

**Answer:** No. They need the same connection or a transaction context coordinated by a transaction manager.

### Exercise 22 — Retries

An `INSERT` may have committed while the response was lost. Should you retry blindly?

**Answer:** No. Use idempotency keys/unique constraints and verify the outcome before retrying.

### Exercise 23 — Migrations

Should PostgreSQL DDL run verbatim on every DBMS?

**Answer:** No when dialect-specific types or syntax appear. Separate portable migrations from dialect-specific migrations.

### Exercise 24 — Unsupported capabilities

What if a dialect lacks JSON aggregation required by a repository?

**Answer:** Report unsupported explicitly or choose an alternative implementation with clearly defined semantics. Never emit invalid SQL silently.

### Exercise 25 — Upsert concurrency

How do you test two concurrent requests upserting the same business key?

**Answer:** Two independent connections/transactions synchronized with a barrier running against a real DBMS; verify unique constraints, final row counts, and mapped errors.

### Exercise 26 — UUID round-trips

Which test proves binary UUID mapping is correct?

**Answer:** Write a fixed UUID, read it back, convert to canonical text, and compare; assert 16-byte binary storage if required by contract.

### Exercise 27 — Performance

Does a passing SQL renderer unit test prove a query uses indexes effectively?

**Answer:** No. Inspect query execution plans and benchmark on representative data.

### Exercise 28 — Vendor extensions

Should all vendor-specific SQL be banned?

**Answer:** Not necessarily. Leverage engine-specific features where benefits are clear, encapsulate them in dialects/repositories, and test them separately.

## 24. Checklist Before Declaring DBMS Support

1. Are minimum DBMS versions and driver versions explicitly documented?
2. Is the dialect selected centrally and verified with metadata?
3. Does portable SQL avoid vendor-specific syntax?
4. Do all capabilities implement behavior or throw a clear unsupported error?
5. Are all values bound and all dynamic identifiers allowlisted?
6. Do Boolean, UUID, decimal, date/time, JSON, and NULL have explicit contracts?
7. Does pagination use stable sorting, tie-breakers, and accurate cursors?
8. Do upserts have unique keys and concurrency race tests?
9. Are generated keys retrieved safely per driver?
10. Have transactions, isolation, rollbacks, and DDL semantics been tested?
11. Are `SQLSTATE` and vendor codes translated cleanly?
12. Are retries bounded and backed by idempotency?
13. Do `Connection`, `Statement`, and `ResultSet` have clear ownership and closing guarantees?
14. Do migrations run cleanly on both empty and legacy databases?
15. Do unit tests cover SQL rendering and parameter ordering?
16. Do repository contract tests run against real target DBMSs?
17. Does CI run both minimum and production versions?
18. Are edge cases covered for NULL, empty strings, Unicode, and cardinality?
19. Have concurrency, deadlocks, and upsert races been tested?
20. Have execution plans and latencies been measured on representative datasets?
21. Do logs provide diagnostic context without exposing secrets?
22. Have backup, recovery, and migration operations been tested?
23. Are unsupported features explicitly documented?
24. Is support announced only after mandatory tests pass?

## 25. Summary

A strong shared SQL layer maintains **one shared business contract** while isolating engine differences by DBMS:

- Write portable SQL for common queries;
- Encapsulate pagination, upserts, generated keys, JSON, UUID, Boolean, and locking syntax in dialects/capabilities;
- Select the dialect at the composition root and verify it via metadata;
- Bind every value with `PreparedStatement` and allowlist dynamic identifiers;
- Manage `Connection`, `Statement`, `ResultSet`, and transaction ownership explicitly;
- Write unit tests for SQL generation while validating runtime behavior with integration tests against real DBMSs and drivers;
- Pin minimum supported versions and run a CI compatibility matrix;
- Test NULL, empty strings, ordering, concurrency, migrations, and performance on each engine.

**Core principle:** identical business behavior must preserve the same contract across every supported DBMS; divergent SQL belongs in the appropriate dialect and must be verified on that exact engine and version. An abstraction only earns its keep when it clarifies differences, keeps SQL readable, and catches dialect incompatibilities early.
