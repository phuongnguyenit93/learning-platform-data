# Isolating DBMS-Specific SQL

In **JDBC**, Java applications use standard APIs such as `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to access relational databases. However, **JDBC standardizes how Java talks to a DBMS, not every SQL dialect variation across database systems**. A query that runs on PostgreSQL may fail verbatim on SQL Server, MySQL, or Oracle; even when syntax looks identical, update counts, data types, or generated-key behavior can still differ.

Within the **DAO and Repository** chapter, this lesson shows how to **isolate SQL dialect differences behind a small, replaceable, testable boundary**. The business layer works in terms of operations such as "fetch next page of products," "find product," "update price," or "insert or update product," instead of knowing `LIMIT`, `FETCH NEXT`, `ON CONFLICT`, or `ON DUPLICATE KEY UPDATE`. Examples use **parameterized SQL**, explicit connection and transaction management, and clarify when keeping standard shared SQL beats over-abstraction.

> **Principle:** Place **what varies by DBMS** into a concrete *SQL dialect* or adapter; keep **business contracts, data mapping, transaction control, and behavioral tests** at the shared boundary. Never try to paper over semantic differences merely by swapping a SQL string.

## 1. Why does a DAO still depend on the DBMS despite using JDBC?

For example, an app needs up to 50 products with `id` greater than `lastId`, ordered ascending:

```sql
-- PostgreSQL, MySQL: keyset pagination with LIMIT.
SELECT id, name, unit_price
FROM products
WHERE id > ?
ORDER BY id
LIMIT ?;
```

```sql
-- SQL Server: OFFSET/FETCH form (requires ORDER BY).
SELECT id, name, unit_price
FROM products
WHERE id > ?
ORDER BY id
OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY;
```

Both queries use `PreparedStatement` `?` placeholders in **the exact same parameter order**: `1` is `lastId`, `2` is `pageSize`. Yet `LIMIT` is not syntax that works verbatim across all DBMSs. If SQL strings live inside the service layer, changing DBMSs forces edits to business code.

Differences can run deeper than syntax:

| Difference Area | Common Examples | What to Isolate or Verify |
| --- | --- | --- |
| **Pagination** | `LIMIT ?`, `OFFSET ... FETCH NEXT ?`, `TOP`, other row-limiting forms. | Syntax, parameter positions, `ORDER BY` requirements, order stability. |
| **Upsert** | PostgreSQL `ON CONFLICT`; MySQL `ON DUPLICATE KEY UPDATE`; SQL Server/Oracle alternatives. | Conflict targets, statement form, affected counts, triggers, concurrency. |
| **Generated keys** | Identity, sequence, `RETURNING`, `OUTPUT INSERTED`. | How new keys are retrieved; driver support for `getGeneratedKeys()` varies. |
| **Data types** | `BOOLEAN`, `JSONB`, `DATETIMEOFFSET`, `UUID`, binary/LOB types. | Getters/setters, Java mapping, and `NULL` handling. |
| **SQL functions** | String concatenation, date math, JSON extraction, case sensitivity. | Expressions preserving business semantics and timezones. |
| **Locks and isolation** | `FOR UPDATE` or vendor lock hints; differing MVCC/locking behavior. | Transaction semantics, deadlocks, retries, concurrency guarantees. |
| **Identifiers** | Quoting with `"..."`, backticks, or `[...]`; case-folding rules. | Schema/table/column names, reserved keywords, allowlists. |
| **SQL errors** | SQLState and vendor error codes for duplicate keys, deadlocks, timeouts. | Driver/DBMS-specific error classification; never parse message text. |

Not every DAO needs a dialect. Standard statements like `SELECT ... WHERE id = ?` or `UPDATE ... SET ... WHERE id = ?` can usually be shared. **Isolate only what genuinely differs.**

## 2. Separating responsibilities across service, repository, dialect, and JDBC

A clean architecture:

```mermaid
flowchart TD
    A[Service / Use case] --> B[ProductRepository / DAO]
    B --> C[Shared SQL + Row mapper]
    B --> D[ProductSqlDialect]
    D --> E[PostgreSQL dialect]
    D --> F[SQL Server dialect]
    D --> G[MySQL dialect if needed]
    C --> H[PreparedStatement / ResultSet]
    E --> H
    F --> H
    G --> H
    H --> I[(DBMS)]
```

| Layer | Responsibilities to Include | Should Not Do |
| --- | --- | --- |
| **Service** | Business rules, operation order, transaction boundaries, conflict handling. | Concatenate `LIMIT`/`ON CONFLICT` into SQL or catch vendor names across use cases. |
| **Repository/DAO** | Typed CRUD operations, parameter binding, JDBC calls, `ResultSet` mapping, row-count checks. | Guess the DBMS inside every method or silently commit mid-workflow. |
| **SQL dialect** | Supply SQL parts that **truly vary** across DBMSs; specify differing bind/read rules if needed. | Hold business policies, request state, or build SQL from untrusted user strings. |
| **Connection/transaction owner** | Borrow/return connections, set isolation when needed, `commit`/`rollback` per unit of work. | Fragment transactions across uncoordinated DAOs or let dialects self-commit. |
| **Integration tests** | Run actual SQL on target drivers/DBMSs, verify identical outputs and side effects. | Compare SQL strings alone and assume all dialects behave identically. |

In small projects, a DAO can be constructed with a `DataSource` and borrow a connection per standalone read/write. However, for use cases **spanning multiple DAOs in one transaction**, **the caller/transaction manager should own the `Connection`**, passing it into DAOs for execution. Both patterns work when connection lifecycles and commit ownership are explicit.

## 3. Sample schema and shared business contract

We use a minimal table (illustrative DDL; real migrations must be tested per DBMS):

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL
);
```

Suppose business operations require three actions:

1. Fetch the **next page of products** by ascending `id`, without large `OFFSET`s.
2. Find a product by primary key.
3. Update a product's price, rejecting negative values; return whether a matching row existed.

Operations (2) and (3) share standard SQL, while (1) uses row-limiting syntax that differs across several DBMSs. This is a great fit for starting with a **single-method dialect**, without building a generic SQL framework.

**Pagination contract:** `id` is a unique primary key, `afterId` is the last processed ID, and `pageSize` is bounded. Results ordered by `ORDER BY id` are stable within a single query. Still, consecutive reads across separate transactions **do not automatically form a consistent snapshot** under concurrent modifications; add explicit snapshots or upper bounds if needed.

## 4. Creating a small, explicit `SqlDialect` boundary

In the Java examples below, each `public` class belongs in its own `.java` file in the same package. The interface simply supplies the SQL for one defined operation:

```java
// ProductSqlDialect.java
public interface ProductSqlDialect {
    // Has exactly two ? placeholders:
    // 1 = last seen id, 2 = max rows to fetch.
    String pageAfterIdSql();
}
```

```java
// PostgresProductDialect.java
public final class PostgresProductDialect implements ProductSqlDialect {
    @Override
    public String pageAfterIdSql() {
        return "SELECT id, name, unit_price "
             + "FROM products WHERE id > ? ORDER BY id LIMIT ?";
    }
}
```

```java
// SqlServerProductDialect.java
public final class SqlServerProductDialect implements ProductSqlDialect {
    @Override
    public String pageAfterIdSql() {
        return "SELECT id, name, unit_price "
             + "FROM products WHERE id > ? ORDER BY id "
             + "OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY";
    }
}
```

Both implementations preserve **the same parameter count and order**, so the DAO needs only one binding block. If another dialect requires different parameter ordering or multi-step commands, never shoehorn it into a simple string interface via fragile concatenation: give the adapter **its own bind/execute method** or a query-plan object explicitly describing parameters.

For MySQL, the query uses `LIMIT ?` just like PostgreSQL; you may still define a separate `MySqlProductDialect` because other operations like upsert and error mapping differ. SQL Server requires `ORDER BY` for `OFFSET/FETCH`. Always verify against your actual DBMS version and JDBC driver instead of treating examples as universal guarantees.

### Never choose a dialect from request inputs

Select the dialect when initializing the `DataSource` or configuring the repository, for example:

```java
ProductSqlDialect dialect = new PostgresProductDialect();
JdbcProductDao dao = new JdbcProductDao(dialect);
```

When an application connects to multiple databases, pair each `DataSource` with the dialect matching its DBMS. `Connection.getMetaData().getDatabaseProductName()` can help **validate configuration at startup**, yet never branch on product-name substrings on every request or infer every version/variant from that string. On mismatch, **fail fast** with a clear configuration error.

## 5. Complete DAO example: shared CRUD, isolated pagination SQL

`JdbcProductDao` below has no `if (postgres) ... else if (sqlServer)` and **never manages transactions**. Callers pass an open `Connection`; the DAO creates `PreparedStatement`/`ResultSet` and closes them via `try-with-resources`.

```java
// JdbcProductDao.java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class JdbcProductDao {
    private final ProductSqlDialect dialect;

    public JdbcProductDao(ProductSqlDialect dialect) {
        this.dialect = Objects.requireNonNull(dialect);
    }

    public List<Product> findAfterId(
            Connection connection, long afterId, int pageSize)
            throws SQLException {
        Objects.requireNonNull(connection);
        if (afterId < 0 || pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("Invalid page arguments");
        }

        List<Product> page = new ArrayList<>(pageSize);
        try (PreparedStatement ps = connection.prepareStatement(
                dialect.pageAfterIdSql())) {
            ps.setLong(1, afterId);
            ps.setInt(2, pageSize);
            ps.setQueryTimeout(15); // Seconds; driver support varies.

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(mapProduct(rs));
                }
            }
        }
        return page;
    }

    public Optional<Product> findById(
            Connection connection, long id) throws SQLException {
        Objects.requireNonNull(connection);
        String sql = "SELECT id, name, unit_price "
                   + "FROM products WHERE id = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(mapProduct(rs));
            }
        }
    }

    public boolean updatePrice(
            Connection connection, long id, BigDecimal newPrice)
            throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(newPrice);
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        String sql = "UPDATE products SET unit_price = ? WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, newPrice);
            ps.setLong(2, id);
            int count = ps.executeUpdate();
            if (count > 1) {
                throw new SQLException("UPDATE affected more than one primary key");
            }
            return count == 1;
        }
    }

    private static Product mapProduct(ResultSet rs) throws SQLException {
        return new Product(
                rs.getLong("id"),
                rs.getString("name"),
                rs.getBigDecimal("unit_price"));
    }

    public static final class Product {
        public final long id;
        public final String name;
        public final BigDecimal unitPrice;

        public Product(long id, String name, BigDecimal unitPrice) {
            this.id = id;
            this.name = Objects.requireNonNull(name);
            this.unitPrice = Objects.requireNonNull(unitPrice);
        }
    }
}
```

Example invocation from a service holding a pooled `DataSource`:

```java
// dataSource points to the DBMS matching the dialect.
JdbcProductDao dao = new JdbcProductDao(
        new PostgresProductDialect());

try (Connection connection = dataSource.getConnection()) {
    List<JdbcProductDao.Product> page =
            dao.findAfterId(connection, 100L, 50);
    for (JdbcProductDao.Product product : page) {
        System.out.println(product.id + ": " + product.name);
    }
}
```

**Observations:**

- **Shared SQL** (`findById` and `updatePrice`) stays inside the DAO; **genuinely differing SQL** (`findAfterId`) is supplied by the dialect.
- `PreparedStatement` still parameterizes `afterId`, `pageSize`, `id`, and price; the dialect returns only **developer-controlled static SQL strings**.
- `mapProduct` reads shared column names and uses `getBigDecimal` to preserve monetary precision. If DBMSs return differing types or aliases, handle them in an appropriate mapping layer and test.
- The DAO never calls `commit`, `rollback`, or `Connection.close()`. **The caller** closes or returns the connection to the pool and manages transactions as needed.
- `setQueryTimeout(15)` does not guarantee identical deadlines across every driver and does not replace request or transaction timeouts.
- Production systems should enforce price `CHECK`s, precision, and scale matching the table; this example checks non-negativity merely to stay focused on the dialect boundary.

If a particular DBMS version does not support parameterizing `FETCH NEXT ?` as expected, **adapt and test that specific adapter**. Never concatenate an unvalidated `pageSize` into SQL.

## 6. When an operation requires completely different syntax: upsert

**Upsert** inserts a record if the key is absent or updates it if the key collides. The need is universal, while DBMS syntax differs sharply.

PostgreSQL:

```sql
INSERT INTO products (id, name, unit_price)
VALUES (?, ?, ?)
ON CONFLICT (id) DO UPDATE
SET name = EXCLUDED.name,
    unit_price = EXCLUDED.unit_price;
```

MySQL, traditional syntax:

```sql
INSERT INTO products (id, name, unit_price)
VALUES (?, ?, ?)
ON DUPLICATE KEY UPDATE
    name = VALUES(name),
    unit_price = VALUES(unit_price);
```

In newer MySQL versions, `VALUES(col)` inside `ON DUPLICATE KEY UPDATE` has been **deprecated**; using a row alias after `VALUES` is the replacement on supported versions. Do not copy the MySQL snippet above straight into production without checking your server version. SQL Server uses different syntax and upsert strategies; never assume a `MERGE` statement automatically prevents every race condition without concurrency testing and proper lock/transaction safeguards.

Even when SQL compiles, **conflict semantics differ**: `ON CONFLICT (id)` targets a specific conflict index, whereas MySQL `ON DUPLICATE KEY UPDATE` can trigger on **any unique index collision**. When a table has multiple unique indexes, verify which behavior matches your business rules.

### Isolating upsert SQL while sharing binding

```java
// ProductUpsertDialect.java
public interface ProductUpsertDialect {
    // ? placeholder order: id, name, unit_price.
    String upsertSql();
}
```

```java
// PostgresUpsertDialect.java
public final class PostgresUpsertDialect
        implements ProductUpsertDialect {
    @Override
    public String upsertSql() {
        return "INSERT INTO products (id, name, unit_price) "
             + "VALUES (?, ?, ?) "
             + "ON CONFLICT (id) DO UPDATE SET "
             + "name = EXCLUDED.name, "
             + "unit_price = EXCLUDED.unit_price";
    }
}
```

```java
// MySqlUpsertDialect.java — illustrative version using VALUES().
public final class MySqlUpsertDialect
        implements ProductUpsertDialect {
    @Override
    public String upsertSql() {
        return "INSERT INTO products (id, name, unit_price) "
             + "VALUES (?, ?, ?) "
             + "ON DUPLICATE KEY UPDATE "
             + "name = VALUES(name), "
             + "unit_price = VALUES(unit_price)";
    }
}
```

```java
// Helper method for a write DAO/adapter class.
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

static void upsert(
        Connection connection,
        ProductUpsertDialect dialect,
        JdbcProductDao.Product product) throws SQLException {
    Objects.requireNonNull(connection);
    Objects.requireNonNull(dialect);
    Objects.requireNonNull(product);
    try (PreparedStatement ps = connection.prepareStatement(
            dialect.upsertSql())) {
        ps.setLong(1, product.id);
        ps.setString(2, product.name);
        ps.setBigDecimal(3, product.unitPrice);
        ps.executeUpdate();
    }
}
```

This is an **illustrative method snippet inside a Java class**, with `import`s placed at the top of the file in real code. It shares parameter binding because both SQL forms use the same three parameters. **Not** asserting `executeUpdate() == 1` is intentional: upsert affected-row counts vary by DBMS depending on insert vs. update, driver configuration, and whether column values actually changed. If an API needs outcomes like `CREATED`, `UPDATED`, or `UNCHANGED`, the adapter must define and test **a deterministic way to distinguish them**, never inferring it from a supposedly portable row count.

When upserts involve multiple steps or trigger side effects, verify transactions, unique constraints, idempotency, and retry paths; moving SQL strings into a dialect solves **syntax differences**, not concurrency correctness.

## 7. Generated keys and RETURNING: do not make repositories guess how to read IDs

Suppose the products table uses DBMS-generated keys instead of application-supplied `id`s:

| DBMS / Technique | One Way to Retrieve the New Key | Notes |
| --- | --- | --- |
| **Standard JDBC** | `prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)` then `getGeneratedKeys()`. | Depends on driver support and column mapping; convenient when supported. |
| **PostgreSQL** | `INSERT ... RETURNING id`. | Returns a result set per PostgreSQL syntax; handle as suited to driver. |
| **SQL Server** | `INSERT ... OUTPUT INSERTED.id ...`. | SQL Server syntax; check restrictions when triggers exist. |
| **MySQL** | Generated-keys JDBC API; identity-specific options. | Do not assume PostgreSQL-style `RETURNING` everywhere. |

With standard JDBC:

```java
String sql = "INSERT INTO products (name, unit_price) VALUES (?, ?)";
try (PreparedStatement ps = connection.prepareStatement(
        sql, java.sql.Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Study Desk");
    ps.setBigDecimal(2, new java.math.BigDecimal("450.00"));
    if (ps.executeUpdate() != 1) {
        throw new SQLException("Failed to create product");
    }
    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Driver did not return generated key");
        }
        long id = keys.getLong(1);
    }
}
```

**Schema assumption change from earlier section:** this snippet runs only if `products.id` is configured as auto-generated by the DBMS and remaining columns allow it. The earlier `id BIGINT PRIMARY KEY` table **does not automatically** provide identity generation across DBMSs; adjust migrations for key generation.

If a DBMS or driver does not support `getGeneratedKeys()` per contract, encapsulate key retrieval behind its own adapter port, for instance:

```java
public interface ProductInsertPort {
    // Returns id of persisted row; caller manages transaction.
    long insert(Connection connection, String name,
                java.math.BigDecimal unitPrice)
            throws java.sql.SQLException;
}
```

One implementation can use `RETURNING`, while another uses generated keys or another mechanism. **Never retrieve generated keys with `SELECT MAX(id)`**: concurrent inserts across connections break it even if single-threaded tests appear to pass.

## 8. Isolate DBMS errors, while preserving the SQL root cause

When a DAO raises `SQLException`, do not match message substrings like `"duplicate key"` or `"deadlock"` across every driver. Messages may be localized, change across versions, or expose sensitive constraint names. Classify instead via:

- `SQLException.getSQLState()`: helpful when DBMSs use standard SQLState classes, though specific codes still require vendor verification.
- `SQLException.getErrorCode()`: driver/DBMS-specific vendor code, non-portable.
- `SQLIntegrityConstraintViolationException`, `SQLTransactionRollbackException`, or `SQLException` subclasses where the driver uses the hierarchy consistently.
- `getNextException()` and `getCause()`: chained errors/root causes, especially for batching or nested SQL failures.

Example port design:

```java
public interface SqlErrorClassifier {
    boolean isUniqueViolation(java.sql.SQLException error);
    boolean isRetryableTransactionConflict(
            java.sql.SQLException error);
}
```

PostgreSQL typically uses SQLState `23505` for unique violations and `40001` for serialization failures; deadlocks are usually `40P01`. **This lookup table does not apply across all DBMSs.** MySQL and SQL Server emit different codes and states, sometimes requiring vendor error codes or chained exceptions.

The repository layer can translate recognized constraint failures into meaningful application exceptions, yet must **preserve the original `SQLException` as the cause** so logs/tracing retain SQLState and stack traces. Never collapse connection drops, timeouts, and deadlocks into a generic `CONFLICT` error; service retry logic needs to separate **business conflicts**, **permanent data violations**, and **transient failures**.

For timeouts or lost responses during `commit()`, you may **not know whether the transaction committed**. Being classified as "retryable" does not permit re-sending non-idempotent operations without an idempotency key. Write outcomes, transactions, and retry policies belong to the service contract, never hidden by a dialect.

## 9. Transactions must span DAOs, never hide inside a dialect

Suppose a service updates a product price and writes an audit history entry. If each DAO opens and commits its own connection:

```text
ProductDao.updatePrice() -> COMMIT
AuditDao.insertAudit()   -> fails

Result: price changed without an audit record.
```

To ensure atomicity, the caller should pass **the same `Connection` and transaction**, as shown below assuming an `AuditDao` with `insertPriceChange(Connection, id, oldPrice, newPrice)`:

```java
try (Connection c = dataSource.getConnection()) {
    if (!c.getAutoCommit()) {
        throw new SQLException(
                "Example requires initial Connection autoCommit=true");
    }
    c.setAutoCommit(false);

    boolean commitAttempted = false;
    boolean transactionEnded = false;
    Throwable originalError = null;
    try {
        JdbcProductDao.Product current =
                dao.findById(c, productId)
                   .orElseThrow(() ->
                           new IllegalArgumentException("Product not found"));

        if (!dao.updatePrice(c, productId, requestedPrice)) {
            throw new SQLException("Price not updated: product missing");
        }
        auditDao.insertPriceChange(
                c, productId, current.unitPrice, requestedPrice);

        commitAttempted = true;
        c.commit();
        transactionEnded = true;
    } catch (SQLException | RuntimeException failure) {
        originalError = failure;
        if (!commitAttempted) {
            try {
                c.rollback();
                transactionEnded = true;
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
        }
        // If commit() was called and failed, outcome may be unknown.
        throw failure;
    } finally {
        if (transactionEnded) {
            try {
                c.setAutoCommit(true);
            } catch (SQLException resetError) {
                if (originalError != null) {
                    originalError.addSuppressed(resetError);
                } else {
                    throw resetError;
                }
            }
        }
        // When commit/rollback is uncertain, pool must reset or evict connection.
    }
}
```

This is **service-level code** receiving `dataSource`, `dao`, `auditDao`, `productId`, and `requestedPrice` from the application. Frameworks with transaction managers handle this boundary instead of manual code; in that case DAOs **must not alter `autoCommit`/isolation** on framework-owned connections.

Main takeaway: whether `ProductDao` uses `LIMIT` or `FETCH NEXT` in its dialect, **the caller controls the transaction**. Never let a dialect quietly call `commit()`, change isolation, or borrow a separate connection that splits DAOs across transactions.

## 10. Never use uncontrolled dynamic SQL in place of a dialect

Sometimes developers try to "generalize" by letting requests pass table or column names:

```java
// Unsafe if tableName comes straight from external input:
String sql = "SELECT * FROM " + tableName + " WHERE id = ?";
```

`PreparedStatement` binds **values** at `?` placeholders; it **never** binds table names, column names, keywords, or SQL clauses. A proper dialect is not an arbitrary string-concatenation engine. If the app supports user-selectable sort orders, use an **allowlist mapping business keys to fixed SQL fragments**:

```java
static String orderByFor(String sortKey) {
    switch (sortKey) {
        case "name":
            return "name ASC, id ASC";
        case "price":
            return "unit_price ASC, id ASC";
        default:
            throw new IllegalArgumentException("Invalid sort field");
    }
}
```

All returned strings are **code-controlled**, never copied verbatim from user input. When sorting by `name` or `unit_price` with keyset pagination, you must also update the **pagination cursor condition** to match the composite key—for example `(name, id)`—rather than changing `ORDER BY` while leaving `WHERE id > ?`. This snippet demonstrates **allowlist safety**, not universal keyset equivalence across sort keys.

For per-tenant schemas or tables, enforce tenant scope at authorization and validate configured identifiers; prefer dedicated `DataSource`s or vetted schemas over interpolating tenant IDs straight into identifiers. Quoting identifiers with `DatabaseMetaData.getIdentifierQuoteString()` helps SQL generators, yet **never makes untrusted strings safe** and still faces casing, escaping, and reserved-word differences.

## 11. Testing each dialect: same contract, real DBMSs

Unit tests can verify `PostgresProductDialect.pageAfterIdSql()` contains `LIMIT` and `SqlServerProductDialect.pageAfterIdSql()` contains `FETCH NEXT`. Yet **comparing SQL strings does not prove** the query compiles on the DB, binds parameters properly, or returns matching rows.

An integration test matrix:

| Contract Under Test | PostgreSQL | SQL Server | MySQL (if supported) |
| --- | --- | --- | --- |
| `findById` with existing/missing ID. | Correct data and `Optional`. | Same contract. | Same contract. |
| `findAfterId` after `id=100`, `pageSize=2`. | Exact order, at most 2 rows. | Exact order, at most 2 rows. | Exact order, at most 2 rows. |
| `findAfterId` with no remaining rows. | Empty `List`. | Empty `List`. | Empty `List`. |
| `updatePrice` with present/missing key. | Correct `true`/`false` and updated value. | Same contract. | Same contract; check driver row-count behavior. |
| Upsert with new/existing ID. | Inserts/updates properly with no duplicates. | Dedicated adapter may use different mechanism; test concurrency. | Check multi-unique-key behavior and row counts. |
| Generated keys if supported. | Returned key matches newly created row. | Same contract. | Same contract. |
| Rollback when mid-workflow step fails. | No partial commits. | Same invariant. | Same invariant on transactional engines. |
| Two concurrent requests on same business key. | Verify unique constraints and races. | Same invariant. | Same invariant. |

### Fixture data to catch broken pagination

```sql
INSERT INTO products (id, name, unit_price)
VALUES (10, 'Book', 25.00);

INSERT INTO products (id, name, unit_price)
VALUES (20, 'Pen', 5.00);

INSERT INTO products (id, name, unit_price)
VALUES (30, 'Notebook', 12.50);
```

Calling `findAfterId(connection, 10, 2)` must return IDs `20` and `30` in order. Calling `findAfterId(connection, 30, 2)` must return an empty list. Give each test its **own database/schema** or reset fixtures cleanly; never let parallel tests mutate each other's state.

Illustrative JUnit 5 test sharing one contract, assuming `testDataSource` and `dialect` are wired per target DBMS in the fixture:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.sql.Connection;
import java.util.List;

class ProductDaoIT {
    private javax.sql.DataSource testDataSource; // Supplied by test fixture.
    private ProductSqlDialect dialect;            // Configured per DB.

    @Test
    void pageAfterIdUsesSameContract() throws Exception {
        JdbcProductDao dao = new JdbcProductDao(dialect);
        try (Connection c = testDataSource.getConnection()) {
            List<JdbcProductDao.Product> page =
                    dao.findAfterId(c, 10L, 2);
            assertEquals(2, page.size());
            assertEquals(20L, page.get(0).id);
            assertEquals(30L, page.get(1).id);
            assertEquals(0, dao.findAfterId(c, 30L, 2).size());
        }
    }
}
```

This is an **illustrative test skeleton**, not immediately runnable without `testDataSource`, `dialect`, JUnit 5 dependencies, and fixture seeding. You can run the shared contract suite against real DBMSs using test containers while explicitly controlling DDL, type, driver-version, timezone, isolation, and configuration differences.

### Concurrency and execution-plan checks

Especially for upserts and conditional updates, run **two independent `Connection`s** to test conflicting writes on the same key. Single-connection tests miss race conditions between concurrent transactions. For `ORDER BY`/`LIMIT` or `OFFSET/FETCH` queries, run the DBMS's `EXPLAIN`/execution plan tool to inspect index usage and scanned row counts; identical functional contracts **do not automatically yield identical performance**.

Do not stop at syntax checks: an adapter can return the right rows while holding excessive locks, full-scanning tables, or requiring unintended DB privileges on the target DBMS. Maintain two verification tiers: **shared functional contracts** and **DBMS-specific operational behavior**.

## 12. When shouldn't you build your own dialect?

| Situation | Recommendation |
| --- | --- |
| Single DBMS, a handful of simple SQL queries. | Keep SQL directly in the DAO with `PreparedStatement`; skip decorative dialect interfaces. |
| One or two clear differences such as pagination or upsert. | Small interface where each dialect returns static SQL, backed by integration tests. |
| Dozens of queries across multiple DBMSs with dynamic filters and joins. | Consider a vetted SQL builder/query DSL or ORM with dialect support; audit generated SQL and test thoroughly. |
| Target DBMS relies heavily on JSONB, bulk loaders, hints, or stored procedures. | Allow specialized adapters to leverage DBMS strengths while isolating dependencies and providing fallbacks if needed. |
| Goal of switching DBMSs with zero application code changes. | Separate contracts and tests early, while accepting that **data migrations, DDL, transactions, types, and operations** still differ. |

Never write a "universal SQL translator" via `replace("LIMIT", "TOP")`; SQL dialects differ in grammar, clause ordering, subqueries, and bind rules. An overly generic `executeAnySql(String sql)` interface also blurs DAO contracts, weakens security, and hinders testing.

## 13. Common mistakes when isolating vendor-specific SQL

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Scattering `if (isPostgres)` across service methods. | Business logic becomes vendor-coupled and hard to maintain. | Keep dialects/adapters in the data access layer. |
| Forcing every DAO to use a dialect even for identical standard SQL. | Needless classes and indirection. | Isolate only what actually differs. |
| Swapping `LIMIT` for `FETCH NEXT` and forgetting bind order. | Wrong pages or SQL errors. | Clear placeholder contracts and per-dialect tests. |
| Assuming all upserts target the same unique constraint. | Updates wrong row when multiple unique indexes exist. | Verify conflict targets and actual constraints. |
| Relying on `executeUpdate` row count to distinguish CREATE/UPDATE across all DBMSs. | Misclassification due to driver/vendor rules. | Define explicit outcome contracts and test. |
| Assuming `getGeneratedKeys` works identically with any DDL. | Missing or wrong IDs on some DBMSs. | Test driver and key generation setup; use adapters when needed. |
| Treating one DBMS's SQLState or vendor code as universal. | Bad retries or masked data errors. | Per-DBMS classifiers preserving `SQLException` cause. |
| Putting connection/`commit` inside the dialect. | Breaks atomicity across multiple DAOs. | Caller/transaction manager owns transactions. |
| Concatenating table, column, or `ORDER BY` input into SQL. | SQL injection and unpredictable results. | Allowlist static fragments; bind all values. |
| Testing dialects only with mocked unit tests. | Misses syntax, transaction, and driver differences. | Integration-test against each target DBMS. |
| Assuming separating dialects lets you swap DBMSs with no migration. | Breaks on schemas, sequences, timezones, isolation, and ops. | Manage all DBMS-dependent layers explicitly. |

## 14. Practice exercises

A JDBC inventory service has these requirements:

- Runs on both **PostgreSQL** and **SQL Server**.
- Keyset-paginates by ascending `product_id`, up to 100 products per page.
- Updates price by `id` and inserts an audit entry in the same transaction.
- Inserts new products or updates existing ones without creating duplicates under concurrent requests.
- Lets an HTTP request specify `sortKey` as `name` or `price`.

Answer:

1. Which methods should keep shared SQL in the DAO, and which should use `ProductSqlDialect`? Why?
2. Write the keyset pagination SQL (`id > ?`, `ORDER BY id`) for PostgreSQL and SQL Server; which positions should bind the two parameters?
3. Why can't you just change `ORDER BY id` to `ORDER BY unit_price` while keeping `WHERE id > ?` and call it valid keyset pagination?
4. If PostgreSQL upsert uses `ON CONFLICT (id)` while another DBMS uses a different conflict mechanism, what invariants must you test?
5. If the DAO calls `commit()` after changing the price and then the audit DAO fails, what state is the data left in? Which layer should own the transaction?
6. Can `PreparedStatement` use `?` to bind an arbitrary `ORDER BY ?` column name? How do you safely accept `name`/`price`?
7. Why doesn't a unit test asserting the SQL string contains `FETCH NEXT` prove the repository works on SQL Server?

**Reference answers:**

1. `findById` and `updatePrice` use standard SQL and stay shared; pagination syntax differs and belongs in the dialect. Upserts, generated keys, and error classifiers may need dedicated adapters.
2. PostgreSQL: `... WHERE id > ? ORDER BY id LIMIT ?`; SQL Server: `... WHERE id > ? ORDER BY id OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY`; binder sets `1` = `afterId` and `2` = `pageSize`.
3. Keyset cursors must follow **the exact sort order**; sorting by `unit_price` requires a composite cursor predicate on `(unit_price, id)` handling tied prices.
4. Verify identical payloads yield one row, updated payloads modify the right row, unique constraints block duplicates, concurrent connections do not overwrite improperly, and row counts/triggers/retries behave consistently.
5. Price changed without an audit entry; the service/transaction manager must give both DAOs **the same connection and transaction** so they commit or roll back together.
6. No. Placeholders bind **values**, never identifiers or keywords; map `sortKey` via an allowlist to fixed fragments.
7. You must execute against SQL Server with a real driver, seeded fixtures, parameter binding, verified ordering/row counts, transactions, and version checks; a matching string does not prove execution correctness.

**Remember:** **JDBC standardizes the Java API, not SQL dialect differences.** Isolate DBMS-specific SQL in a small adapter, keep `PreparedStatement` with safe parameter binding, let DAOs map data and callers manage transactions, and **test the shared contract on every real target DBMS**. Never force portability by ignoring differences in upserts, generated keys, concurrency, or data types; abstract only what genuinely varies.
