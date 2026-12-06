# Distinguishing JDBC API Portability from SQL Portability

> **Chapter:** Multi-Database Support  
> **Context:** Java applications use **JDBC** through drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` to execute parameterized SQL, CRUD operations, transactions, batching, error handling, and performance tuning across multiple relational database management systems.

An application initially uses PostgreSQL. The Java repository already follows good JDBC practices: obtaining a `Connection` from a `DataSource`, using `PreparedStatement`, binding values with `setString()`/`setBigDecimal()`, and reading `ResultSet` inside `try-with-resources`. When migrating to MySQL or SQL Server, is changing only the JDBC URL and driver enough for the entire system to run?

**Not necessarily.** There are two distinct questions:

1. **JDBC API portability:** Can Java code calling standard JDBC interfaces and methods work with multiple drivers/DBMSs?
2. **SQL portability:** Do SQL statements, data types, DDL, transactions, and result interpretation run with **the same semantics** on each DBMS?

JDBC provides a **common access interface**, but it does not turn PostgreSQL, MySQL, SQL Server, and Oracle into a single unified SQL dialect. Conversely, an SQL statement that looks standard may still require changes because of differences in data type implementations, identity columns, pagination, UPSERT, locking, isolation, and error reporting.

This lesson establishes how to separate these two layers of responsibility, identifying what can remain unchanged in Java and what must be verified or customized per database. The goal is not to build an abstraction that hides every difference, but to **know which differences belong to the standard contract and which ones must be explicitly designed and tested**.

## 1. What layers make up a "standard JDBC" application?

```mermaid
flowchart TD
    A["Java Service / Repository"] --> B["Standard JDBC API"]
    B --> C["DataSource / Connection / PreparedStatement / ResultSet"]
    C --> D{"JDBC driver"}
    D --> E["PostgreSQL"]
    D --> F["MySQL"]
    D --> G["SQL Server"]
    D --> H["Oracle"]
    A --> I["SQL text + schema/migration"]
    I --> E
    I --> F
    I --> G
    I --> H
```

The layers have distinct responsibilities:

| Layer | What is standardized or provided | What may differ |
|---|---|---|
| **JDBC API** | Signatures of `Connection.prepareStatement()`, `PreparedStatement.setXxx()`, `ResultSet.getXxx()`, `commit()`/`rollback()`, `SQLException` | Drivers may not support every optional feature, or may handle performance hints differently |
| **JDBC driver** | Bridge from the Java API to the DBMS protocol | URL, driver class name, type binding behavior, cursor/fetch, timeout, generated keys, SQLState |
| **SQL** | A common subset of statements such as `SELECT`, `WHERE`, `INSERT`, `UPDATE` | `LIMIT`/`TOP`/`FETCH`, UPSERT, identity, JSON/arrays, functions, procedures, quoting |
| **Schema and migration** | Business-level meaning of tables, columns, keys, constraints | Data types, DDL, indexes, partitions, triggers, privileges, auto-increment |
| **Transaction / consistency** | JDBC provides `setAutoCommit()`, `commit()`, `rollback()`, and isolation APIs | Supported isolation levels, locking, implicit DDL commits, deadlocks, visibility |
| **Operations** | Measurable via timing/metrics and pool usage | Connection capacity, query plans, optimizer behavior, replication, timeouts, failover |

**A Java snippet that compiles cleanly against `java.sql` does not prove that the SQL inside it will run on every DBMS.** And an SQL statement accepted by two databases does not prove they return the same result in all situations.

### Portability has three levels

- **Compile-time portability:** Java code uses standard interfaces without importing vendor classes in repositories.
- **Execution-time portability:** the driver and DBMS support the required operations; queries do not fail with errors.
- **Business-semantic portability:** data, transactions, results, ordering, locking, and error handling **behave according to the same contract** across all DBMSs.

The third level is the most important. For example, the same `SELECT` can return rows in a different order if `ORDER BY` is omitted; the same search expression can compare uppercase/lowercase differently depending on collation.

## 2. Most code working with JDBC can stay unchanged

Common standard components:

| JDBC API | Purpose | Portability notes |
|---|---|---|
| `javax.sql.DataSource` | Provides `Connection` instances to the application | An implementation may be pooled or unpooled |
| `java.sql.Connection` | Session, transaction, and metadata | Do not assume all drivers support the same isolation/savepoint/holdability |
| `PreparedStatement` | Parameterized SQL using `?` placeholders | `?` binds **values**, not table or column names |
| `ResultSet` | Iterating over and reading row/column values | Type mapping and scroll/cursor capabilities depend on the driver |
| `ResultSetMetaData` | Metadata about result columns | Type names/precision and driver mappings may differ |
| `DatabaseMetaData` | Identifying driver/DBMS and querying supported capabilities | Driver-reported information must be verified with tests |
| `SQLException` | SQL errors, SQLState, vendor code, linked exceptions | Vendor error codes and error classification differ |
| `Statement.addBatch()` / `executeBatch()` | Sending multiple commands | Counts, rewriting, partial failures, and performance depend on the driver |
| `Savepoint` | Creating rollback points within a transaction | Not supported by every DBMS, driver, or transaction state |
| `Statement.setQueryTimeout()` | Requesting a statement execution time limit | Does not guarantee identical precision or cancellation semantics |
| `Statement.getGeneratedKeys()` | Reading database-generated keys from a qualifying statement | Support, key types, and result ordering depend on the driver/DBMS |

For generated keys, you can request keys when creating a statement using `Connection.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)`, then read them via `ps.getGeneratedKeys()`. The portability of this standard method still needs to be verified per driver/DBMS.

**Using standard interfaces is a helpful prerequisite, not proof of full portability.** For example, `ResultSet.TYPE_SCROLL_SENSITIVE` is a standard constant, yet a driver may not support that exact cursor type. If a feature is unsupported, you may receive `SQLFeatureNotSupportedException` or another response variant depending on the API/driver.

## 3. A shared JDBC example across multiple DBMSs

Let us start from a small data contract that does not rely on auto-increment keys or vendor-specific SQL functions.

### 3.1. A conceptually shared schema

```sql
CREATE TABLE products (
    tenant_id VARCHAR(36) NOT NULL,
    product_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    status VARCHAR(16) NOT NULL,
    PRIMARY KEY (tenant_id, product_id),
    CONSTRAINT uq_products_tenant_sku UNIQUE (tenant_id, sku)
);
```

This is a **baseline schema to illustrate the idea**. The `VARCHAR`, `BIGINT`, `DECIMAL`, `PRIMARY KEY`, and `UNIQUE` constructs are fairly common, but that does not mean the exact DDL is verified across every version of PostgreSQL, MySQL, Oracle, and SQL Server. A production schema also requires migrations, collation, string length semantics, encoding, indexes, `CHECK` constraints, privileges, and schema/catalog organization per DBMS.

The table uses a 36-character string `tenant_id` so it does not assume every DBMS has a native `UUID` type; this is purely a demo choice. Real applications must decide the appropriate format, normalization, and indexes. **The tenant ID must still be verified by authorization checks before being passed to the repository.**

Why does the application supply `product_id` in this first example? Because identity/key generation is one of the differences worth examining separately; separating it from basic CRUD helps distinguish API portability from SQL portability.

### 3.2. A repository using only standard JDBC

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

record Product(
    long id, String sku, String name,
    BigDecimal price, String status
) {}

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Product> findById(
            String authorizedTenantId, long productId
    ) throws SQLException {

        String sql = """
            SELECT product_id, sku, name, price, status
            FROM products
            WHERE tenant_id = ? AND product_id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, authorizedTenantId);
            ps.setLong(2, productId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new Product(
                    rs.getLong("product_id"),
                    rs.getString("sku"),
                    rs.getString("name"),
                    rs.getBigDecimal("price"),
                    rs.getString("status")
                ));
            }
        }
    }

    public int changePrice(
            String authorizedTenantId,
            long productId,
            BigDecimal newPrice
    ) throws SQLException {

        Objects.requireNonNull(newPrice, "newPrice");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be nonnegative"
            );
        }

        String sql = """
            UPDATE products
            SET price = ?
            WHERE tenant_id = ? AND product_id = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setBigDecimal(1, newPrice);
            ps.setString(2, authorizedTenantId);
            ps.setLong(3, productId);

            return ps.executeUpdate();
        }
    }
}
```

**High-portability aspects here:**

1. The repository accepts a `DataSource` and has no direct knowledge of the JDBC URL or driver class.
2. `Connection`, `PreparedStatement`, and `ResultSet` are standard APIs, and resources are closed via `try-with-resources`.
3. The SQL uses only `SELECT`, `UPDATE`, `WHERE`, `=` comparisons, and `?` in standard value parameter positions.
4. `BigDecimal` fits a `DECIMAL` column better than `double` when storing money.
5. `tenant_id` and `product_id` are bound explicitly; the statement never concatenates user input directly into SQL.

**What this example does not yet guarantee:**

- SQL and DDL still need testing on each real DBMS (especially precision, collation, and `DECIMAL` types).
- `findById()` opens a new connection on every call. When a service needs **multiple DAOs to share a transaction**, the service must own one connection and pass it to the DAOs rather than calling two methods that each open their own connection and assuming they will roll back together.
- `changePrice()` returns an update count and does not verify the new balance/price after commit. A rule requiring "exactly one row must be updated" is the service's responsibility.
- Identical SQL does not mean identical speed; indexes, the query planner, session settings, and actual data determine performance.

### 3.3. Java types are also part of the contract

| Java / JDBC Type | Typical Corresponding SQL Type | Points to Test |
|---|---|---|
| `long` / `setLong()` | `BIGINT` | Storage capacity, range, generated IDs |
| `String` / `setString()` | `VARCHAR`, `CHAR`, `TEXT` | Encoding, collation, trailing spaces in `CHAR` |
| `BigDecimal` / `setBigDecimal()` | `DECIMAL`, `NUMERIC` | Precision, scale, rounding, overflow |
| `boolean` / `setBoolean()` | `BOOLEAN` or alternative representation | Some DBMSs use `BIT`/numeric types or lack an identical SQL boolean |
| `LocalDate` / `setObject()` | `DATE` | JDBC 4.2 and driver mapping |
| `LocalDateTime` / `setObject()` | `TIMESTAMP` (without time zone) | Fractional precision, session time zone, DST values |
| `OffsetDateTime` / `setObject()` | Type with time zone/offset depending on DBMS | May not preserve the **original offset** even if it preserves the instant |
| `byte[]` / `setBytes()` | `BYTEA`, `BLOB`, `VARBINARY` | Large BLOBs, buffering, packet size limits |
| `UUID` / `setObject()` | PostgreSQL `UUID` or `CHAR/BINARY` | Mapping varies by driver; do not assume all DBMSs support native UUIDs |
| `null` / `setNull(index, Types.X)` | SQL `NULL` | Correct `Types` constant, `IS NULL` predicate instead of `= NULL` |

Specifically for `DECIMAL(12,2)`, use `new BigDecimal("199.90")` to avoid constructing values from imprecise floating-point numbers. For nullable primitives, `ResultSet.getInt()` may return `0` for SQL NULL; you must call `rs.wasNull()` or use an appropriate object getter.

## 4. Changing the JDBC driver does not mean changing SQL semantics

Example URL configurations:

| DBMS | Common JDBC URL | Commonly Used Driver |
|---|---|---|
| PostgreSQL | `jdbc:postgresql://localhost:5432/shop` | PostgreSQL JDBC (pgJDBC) |
| MySQL | `jdbc:mysql://localhost:3306/shop` | MySQL Connector/J |
| SQL Server | `jdbc:sqlserver://localhost:1433;databaseName=shop` | Microsoft JDBC Driver for SQL Server |
| Oracle | `jdbc:oracle:thin:@//localhost:1521/XEPDB1` | Oracle JDBC thin driver |

These URLs are **local development examples only**. Real deployments need SSL/TLS, timeouts, credential rotation, naming, connection pooling, and driver-specific configuration. Do not put passwords into source code or treat these URLs as sufficient for every environment.

You can create a different `DataSource` and pass it into the **same `ProductRepository`**. That is **architectural/API portability**: the DAO does not import driver-specific classes. However, the schema, queries beyond simple CRUD, and tests may still differ.

### `DataSource` does not create a pool by itself

`javax.sql.DataSource` is an interface for obtaining connections. An implementation might open a new physical connection every time, or be backed by a pool such as HikariCP. Repository portability improves when depending only on the interface; the presence of a `DataSource` **does not automatically guarantee pooling**, nor does it automatically coordinate transactions across multiple connections.

When switching DBMSs, replacing the driver/URL is not enough: the pool may need validation settings, max lifetime, timeouts, connection initialization, and a connection count tailored to the new DBMS.

## 5. SQL statements that look equivalent but are not portable as-is

### 5.1. Pagination

Business requirement: fetch up to 20 products after `product_id = 100`, ordered by ascending ID.

**PostgreSQL/MySQL (common versions):**

```sql
SELECT product_id, sku, name, price
FROM products
WHERE tenant_id = ?
  AND product_id > ?
ORDER BY product_id
LIMIT ?;
```

**SQL Server (versions supporting `OFFSET/FETCH`):**

```sql
SELECT product_id, sku, name, price
FROM products
WHERE tenant_id = ?
  AND product_id > ?
ORDER BY product_id
OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY;
```

**An SQL-standard form supported by some DBMSs:**

```sql
SELECT product_id, sku, name, price
FROM products
WHERE tenant_id = ?
  AND product_id > ?
ORDER BY product_id
FETCH FIRST 20 ROWS ONLY;
```

The `FETCH FIRST` form does not prove every driver, DBMS, or version allows binding the limit parameter in the same way. Oracle, PostgreSQL, DB2, and SQL Server have varying support depending on version and syntax; using `LIMIT` or `OFFSET/FETCH` must be verified against specific targets.

**Why does `ORDER BY` matter?** `LIMIT`/`TOP`/`FETCH` do not create a stable ordering on their own. Without `ORDER BY`, "the first 20 rows" has no consistent business meaning; with keyset pagination, order by a unique key with a matching predicate.

### 5.2. Auto-generated keys

An auto-generated ID column can be declared differently:

```sql
-- PostgreSQL:
id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY

-- MySQL:
id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY

-- SQL Server:
id BIGINT IDENTITY(1,1) PRIMARY KEY

-- Oracle 12c+ (depends on version/configuration):
id NUMBER(19) GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
```

A `CREATE TABLE` statement containing these definitions should not be sent verbatim to every DBMS. Database engines also differ in identity seed/increment behavior, sequence resetting, manual inserts, and how generated IDs are retrieved.

### 5.3. UPSERT: insert if missing, update on duplicate

**PostgreSQL:**

```sql
INSERT INTO products (
    tenant_id, product_id, sku, name, price, status
) VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (tenant_id, sku)
DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price,
    status = EXCLUDED.status;
```

**MySQL:**

```sql
INSERT INTO products (
    tenant_id, product_id, sku, name, price, status
) VALUES (?, ?, ?, ?, ?, ?)
ON DUPLICATE KEY UPDATE
    name = ?,
    price = ?,
    status = ?;
```

These two statements are **syntax examples only**, not fully equivalent by default. PostgreSQL `ON CONFLICT (tenant_id, sku)` specifies the conflict target explicitly; MySQL `ON DUPLICATE KEY UPDATE` can be triggered by **any relevant unique/primary key**. For a table with both PK `(tenant_id, product_id)` and UNIQUE `(tenant_id, sku)`, behavior across different conflicts must be designed and tested rather than using UPSERT blindly.

Beyond syntax, they also differ in update counts, triggers, locks, and generated-key retrieval. Under high concurrency, a `SELECT` followed by `INSERT` does not safely replace an atomic UPSERT: two requests can both see "not present" and both attempt to insert.

### 5.4. String concatenation, NULL handling, and collation

```sql
-- The || operator is supported by PostgreSQL and several DBMSs:
SELECT sku || ' - ' || name FROM products;

-- MySQL commonly uses the CONCAT function to concatenate strings:
SELECT CONCAT(sku, ' - ', name) FROM products;
```

Across environments, operators, functions, and behavior when an argument is `NULL` can differ. Likewise, `LIKE`, collation, case-sensitive vs. case-insensitive comparison, and Unicode normalization are not completely identical. If the business requires SKU codes to be compared **case-insensitively**, you must define an explicit policy (data normalization, collation/index, or an appropriate SQL expression) and test it on each DBMS.

### 5.5. Table names, column names, and identifier quoting

| DBMS | Commonly Used Identifier Quoting |
|---|---|
| PostgreSQL | `"column_name"` |
| MySQL | Backticks wrapping the identifier, e.g., column name `` `column_name` `` |
| SQL Server | `[column_name]`; also `"..."` under the appropriate configuration mode |
| Oracle | `"COLUMN_NAME"` |

Avoid naming columns after reserved keywords such as `user`, `order`, or `group` unless necessary. Unquoted names are often folded differently in case by each DBMS; quoted names can be strictly case-sensitive according to how they were created. `DatabaseMetaData.getIdentifierQuoteString()` is useful for **inspecting** the quote character reported by the driver, but it does not turn arbitrary client-supplied identifier strings into safe SQL.

**`PreparedStatement` binds values only**, not column or schema names:

```java
// Misuse: ? does not substitute for a column name.
String badSql = "SELECT ? FROM products WHERE product_id = ?";
```

When a column name is chosen dynamically, map the input against a **developer-controlled allowlist of SQL constants**, then bind the **values** with `?`.

## 6. Separating SQL dialects from the repository instead of scattering `if (dbVendor)`

A repository supporting multiple DBMSs does not have to contain a chain of `if/else` SQL builders in every method. You can isolate the parts that genuinely differ behind a **dialect interface**.

### 6.1. Defining a database-specific SQL contract

```java
public interface ProductSqlDialect {
    String nextPageSql();
}
```

An enum illustrating two pagination styles:

```java
public enum ProductDialect implements ProductSqlDialect {
    POSTGRESQL_MYSQL("""
        SELECT product_id, sku, name, price
        FROM products
        WHERE tenant_id = ?
          AND product_id > ?
        ORDER BY product_id
        LIMIT ?
        """),

    SQLSERVER("""
        SELECT product_id, sku, name, price
        FROM products
        WHERE tenant_id = ?
          AND product_id > ?
        ORDER BY product_id
        OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
        """);

    private final String pageSql;

    ProductDialect(String pageSql) {
        this.pageSql = pageSql;
    }

    @Override
    public String nextPageSql() {
        return pageSql;
    }
}
```

Both SQL queries have **three bound parameters in the same order**: tenant, afterId, and limit. Only the pagination syntax differs. The SQL Server example requires a version supporting `OFFSET/FETCH`; integration testing is mandatory before claiming it as a supported target.

If you later add Oracle or SQLite, check the syntax and target limitations before adding an implementation—do not assume an existing SQL string automatically works there. This is a way to *isolate differences*, not proof that every DBMS needs only a minor tweak.

### 6.2. A repository using standard JDBC APIs and an injected dialect

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

record ProductPageRow(
    long id, String sku, String name, BigDecimal price
) {}

public final class PagedProductRepository {
    private final DataSource dataSource;
    private final ProductSqlDialect dialect;

    public PagedProductRepository(
            DataSource dataSource,
            ProductSqlDialect dialect
    ) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.dialect = Objects.requireNonNull(dialect);
    }

    public List<ProductPageRow> nextPage(
            String authorizedTenantId,
            long afterId,
            int pageSize
    ) throws SQLException {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "pageSize must be between 1 and 100"
            );
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(dialect.nextPageSql())) {

            statement.setString(1, authorizedTenantId);
            statement.setLong(2, afterId);
            statement.setInt(3, pageSize);

            try (ResultSet rs = statement.executeQuery()) {
                List<ProductPageRow> page =
                    new ArrayList<>(pageSize);

                while (rs.next()) {
                    page.add(new ProductPageRow(
                        rs.getLong("product_id"),
                        rs.getString("sku"),
                        rs.getString("name"),
                        rs.getBigDecimal("price")
                    ));
                }
                return page;
            }
        }
    }
}
```

Usage:

```java
PagedProductRepository repository =
    new PagedProductRepository(
        dataSource,
        ProductDialect.POSTGRESQL_MYSQL
    );

List<ProductPageRow> firstPage =
    repository.nextPage(authorizedTenantId, 0L, 20);
```

In production code, **the dialect must come from validated configuration**, consistent with the `DataSource`. Never accept a dialect name from a user request and let the client switch which SQL executes. Also, `afterId = 0` assumes positive IDs; if the application allows negative IDs, use an appropriate cursor/token.

**Advantages of separation:**

- The DAO continues to depend on standard `DataSource`, `PreparedStatement`, and `ResultSet`.
- Vendor-specific SQL is encapsulated in named, individually testable implementations.
- Vendor logic is not scattered across services or mappers.
- Contract tests can run the same repository against multiple `DataSource` instances.

**Limitations:** When differences run deeper—around data types, upserts, JSON, stored procedures, or transaction behavior—an interface returning only SQL strings is not enough. Design an explicit adapter for that use case instead of trying to "hide" every difference behind one giant generic layer.

## 7. Detecting the DBMS with `DatabaseMetaData` — without guessing capabilities

JDBC provides `DatabaseMetaData` to inspect the driver and database:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

static void describeDatabase(Connection connection)
        throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("DBMS: "
        + meta.getDatabaseProductName() + " "
        + meta.getDatabaseProductVersion());

    System.out.println("Driver: "
        + meta.getDriverName() + " "
        + meta.getDriverVersion());

    System.out.println(
        "Batch updates: " + meta.supportsBatchUpdates()
    );
    System.out.println(
        "Transactions: " + meta.supportsTransactions()
    );
    System.out.println(
        "Savepoints: " + meta.supportsSavepoints()
    );
    System.out.println(
        "Generated keys: " + meta.supportsGetGeneratedKeys()
    );
    System.out.println(
        "Stored procedures: " + meta.supportsStoredProcedures()
    );
    System.out.println(
        "Scrollable ResultSet: " +
        meta.supportsResultSetType(
            ResultSet.TYPE_SCROLL_INSENSITIVE
        )
    );
    System.out.println(
        "Identifier quote: [" +
        meta.getIdentifierQuoteString() + "]"
    );
}
```

These return values reflect capabilities **reported by the driver**. They are very helpful for preflight checks, debugging, and logging test environments, but they do not replace integration tests:

- A driver may report generated-key support, yet key retrieval for a specific SQL statement can still differ.
- Supporting scrollable `ResultSet` says nothing about memory overhead or sensitivity to concurrent changes.
- `supportsBatchUpdates()` does not guarantee identical update counts or all-or-nothing semantics.
- `supportsSavepoints()` does not guarantee you can use savepoints across every statement or DDL command.
- A database may support certain syntax only in newer versions while the application connects to an older version.

### Should you auto-detect the dialect from the product name?

You can use `getDatabaseProductName()` to assist with **configuration verification**, provided you follow clear rules:

1. Application configuration explicitly selects the target dialect and `DataSource`.
2. At bootstrap or in tests, read `DatabaseMetaData` to verify that the DBMS/version matches expectations.
3. If the environment is unrecognized, **fail clearly** rather than picking a dialect at random.
4. For different versions, run the corresponding integration test suite.
5. Never rely on a `contains("sql")` branch on the product name to decide security-sensitive SQL or migrations.

Some PostgreSQL wire-compatible databases report product names similar to PostgreSQL while differing in transaction details, functions, or query planner behavior. A product name **is not enough to prove full compatibility**.

## 8. DDL and migrations are database-specific and must be managed deliberately

A real schema is much more than one `CREATE TABLE` statement. Differences can include:

- Identity/sequence/auto-increment columns and generated keys.
- `BOOLEAN`/`BIT`, `UUID`, `JSONB`/`JSON`, `BYTEA`/`BLOB`/`VARBINARY`.
- `TIMESTAMP WITH TIME ZONE`/`TIMESTAMPTZ`/`DATETIMEOFFSET`, precision, and time zones.
- `CHECK` constraints, partial/filtered indexes, expression indexes, and included columns.
- Collation, character set, string comparison, and string/index length limits.
- Partitions, materialized views, triggers, and stored procedures/functions.
- Default expressions such as UUID generators and current timestamps.
- Syntax such as `CREATE INDEX IF NOT EXISTS`, `DROP ... IF EXISTS`, and DDL portability.
- Database privileges, roles, schemas/search paths, and row-level security.

### Migrations should have per-DBMS variants when needed

One build/deployment layout:

```text
db/
  common/
    contract.md        (business specification, not shared SQL)
  postgresql/
    V001__create_products.sql
    V002__add_indexes.sql
  mysql/
    V001__create_products.sql
    V002__add_indexes.sql
  sqlserver/
    V001__create_products.sql
    V002__add_indexes.sql
```

This is an **illustrative layout**, not a specific requirement of Flyway or Liquibase. Migration tools have different naming and path conventions. The key is running the right migrations for each target, with upgrade tests and schema version tracking.

**Do not hide DDL inside repositories** by running `CREATE TABLE` at every startup and ignoring errors. DDL can trigger implicit commits in some DBMSs, hold heavy locks, or fail to roll back as expected. Migrations belong to their own lifecycle with a clear rollback or forward-fix strategy.

### Constraints may share syntax while differing in enforcement

`CHECK (price >= 0)` is standard syntax, yet **MySQL versions prior to 8.0.16** did not enforce `CHECK` constraints the way modern versions do. When expanding database support, verify the **minimum version** and test inserting negative values against the real database—do not merely verify that `CREATE TABLE` runs without error.

DBMSs can also behave differently when `DECIMAL(12,2)` receives extra decimal digits: rounding, rejecting, warning, or depending on SQL mode. Monetary business contracts must be validated in both Java and the database.

## 9. Generated keys: standard API, varying support

JDBC supports requesting generated keys:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static long insertAndReadId(Connection connection)
        throws SQLException {

    String sql = """
        INSERT INTO products_auto (
            sku, name
        ) VALUES (?, ?)
        """;

    try (PreparedStatement ps = connection.prepareStatement(
             sql, Statement.RETURN_GENERATED_KEYS
         )) {

        ps.setString(1, "JDBC-101");
        ps.setString(2, "JDBC Guide");

        if (ps.executeUpdate() != 1) {
            throw new SQLException("Insert count != 1");
        }

        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (!keys.next()) {
                throw new SQLException("No generated key returned");
            }
            return keys.getLong(1);
        }
    }
}
```

**Note:** `products_auto` is a **separate hypothetical table** with an identity column `id` and two columns `sku`/`name`, **not** the `products` table from Section 3. Each DBMS must have the proper identity schema created before running this example.

Behavior can differ across drivers:

- Some drivers return generated keys as `BIGINT`/`NUMERIC`/`DECIMAL` or other Java types.
- Some SQL statements or drivers require specifying key column names: `prepareStatement(sql, new String[]{"id"})`.
- `getGeneratedKeys()` may be unsupported in certain cases or may not return the column order assumed by the code.
- DBMSs also have native syntax such as PostgreSQL `INSERT ... RETURNING id` or SQL Server `OUTPUT INSERTED.id`.
- Receiving a generated key **does not mean the transaction has committed**. If the response to `commit()` is lost, the ID may have been generated/persisted while the caller remains uncertain of the final state.

When portability is needed, pick a clear strategy: prefer JDBC generated keys where supported and tested, or provide dedicated adapters using `RETURNING`/`OUTPUT`. Never use `SELECT MAX(id)` to fetch a newly created key, as that is unsafe under concurrent inserts.

## 10. Date/time types and time zones: shared API, different storage semantics

Suppose an application wants to record when an order was created. Separate these concepts:

- **`LocalDate`:** a calendar date with no time zone.
- **`LocalDateTime`:** a local date and time **without** a time zone or offset.
- **`Instant`:** a UTC point on the timeline.
- **`OffsetDateTime`:** a date and time with an offset; **not automatically equivalent to a geographic time zone**.
- **`TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and vendor-specific types:** storage and display behavior depend on the DBMS.

JDBC 4.2 supports `setObject()`/`getObject()` for several `java.time` types:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

LocalDate businessDate = LocalDate.of(2026, 11, 17);
LocalDateTime localTime = LocalDateTime.of(
    2026, 11, 17, 9, 30
);
OffsetDateTime timestamp =
    OffsetDateTime.parse("2026-11-17T09:30:00+07:00");

// Example when the table/column is created with compatible SQL types:
ps.setObject(1, businessDate);
ps.setObject(2, localTime);
ps.setObject(3, timestamp);

// When reading:
LocalDate day = rs.getObject("business_date", LocalDate.class);
OffsetDateTime eventAt =
    rs.getObject("event_time", OffsetDateTime.class);
```

`ps` and `rs` here are `PreparedStatement`/`ResultSet` objects created in an outer scope; this is an **API mapping illustration**, not a standalone program.

Do not assume a `TIMESTAMP` column stores values identically across PostgreSQL, MySQL, and SQL Server. Clarify:

1. Do you want to store an **instant**, a local wall-clock time, or a specific offset?
2. Does the DBMS have a time-zone-aware type? Does it **preserve the original offset** or normalize to an instant?
3. Does the driver use the JVM or session time zone when binding/reading?
4. Does the precision preserve enough microseconds/nanoseconds?
5. Do values across DST transitions, session time zone changes, and round-trips uphold the contract?

At minimum, tests should write values around day boundaries, offset day rollovers, and fractional seconds, then compare round-trips on **each DBMS**. If you need to store a zone name like `Asia/Ho_Chi_Minh`, store the zone ID separately when required; `OffsetDateTime` does not fully represent historical DST rules.

## 11. Standard transaction APIs vs. differing lock and isolation behavior

JDBC provides clear APIs:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // DAO 1 and DAO 2 must share THIS SAME connection.
        runFirstUpdate(connection);
        runSecondUpdate(connection);

        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

`runFirstUpdate`/`runSecondUpdate` are illustrative methods accepting the allocated connection; this example assumes the caller owns the transaction and that the connection is not managed by a JTA or Spring transaction manager.

**`setAutoCommit(false)`, `commit()`, and `rollback()` share the same API**, but the following cases need separate investigation:

| Aspect | Potential Difference |
|---|---|
| Default isolation | PostgreSQL typically uses `READ COMMITTED`; MySQL/InnoDB typically uses `REPEATABLE READ`, and configuration can change |
| `TRANSACTION_REPEATABLE_READ` and `SERIALIZABLE` | Snapshot enforcement, predicate locks, gap locks, and conflicts differ |
| `SELECT ... FOR UPDATE` | Row-locking SQL/behavior, lock timeouts, `SKIP LOCKED`/`NOWAIT` differ |
| Deadlock/serialization failure | SQLState, detection timing, and transactions requiring retry |
| Savepoints | Availability/restrictions per DBMS, SQL statement type, and transaction state |
| DDL inside a transaction | Some DBMSs support transactional DDL; some DDL statements trigger implicit commits |
| Nested transactions | Calling `setAutoCommit(false)` multiple times does not create them; requires savepoints or an explicit transaction manager |
| Read-only mode | `Connection.setReadOnly(true)` is typically an **implementation-dependent hint/policy**, not a replacement for DB privileges |
| State after a failed statement | A DBMS may require rolling back the entire transaction before executing another command |

### Isolation is configured via JDBC, but results require testing

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

DatabaseMetaData meta = connection.getMetaData();

if (meta.supportsTransactionIsolationLevel(
        Connection.TRANSACTION_SERIALIZABLE)) {
    connection.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE
    );
}

// Even if the driver reports support, you must still test business anomalies
// with two concurrent connections.
```

This snippet assumes `connection` is in a state that permits changing isolation under the current driver/transaction contract; **do not arbitrarily change isolation mid-transaction**. Changing isolation can throw an error or end a transaction depending on the DBMS/driver, so configure it at transaction boundaries according to supported policy.

**The same name `READ COMMITTED` does not mean identical locking, snapshot, and retry details.** Concurrency tests using two connections are essential whenever business logic relies on isolation.

### A failed `commit()` does not prove "nothing was written"

If the driver throws an `SQLException` during `commit()`, the server may **have committed while the response was lost**. Retrying the write with a new ID can create a duplicate record. Use a stable request ID / idempotency key and reconcile on a fresh connection before retrying. This issue arises across all DBMSs, even though the `Connection.commit()` call is identical.

## 12. JDBC batching: shared methods, different results and optimizations

A `PreparedStatement` can execute batches:

```java
String sql = """
    UPDATE products
    SET status = ?
    WHERE tenant_id = ? AND product_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (long id : productIds) {
        ps.setString(1, "ACTIVE");
        ps.setString(2, authorizedTenantId);
        ps.setLong(3, id);
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();

    for (int value : counts) {
        if (value == Statement.SUCCESS_NO_INFO) {
            // Succeeded, but exact affected row count is unknown.
        } else if (value == Statement.EXECUTE_FAILED) {
            // Batch item reported as failed if provided by the driver.
        } else {
            // value >= 0: reported number of affected rows.
        }
    }
}
```

`connection` in this example is owned by the caller; if the business operation requires an atomic batch, wrap it in a transaction with explicit `commit()/rollback()`.

Differences across drivers/DBMSs:

- Drivers may group batches into multiple packets, rewrite SQL, or execute statements iteratively.
- `BatchUpdateException.getUpdateCounts()` may be shorter than the number of items or contain `SUCCESS_NO_INFO`/`EXECUTE_FAILED` depending on error handling.
- A batch failure **does not automatically mean** earlier commands were rolled back.
- Retrieving generated keys from a batch requires verifying order and count.
- Optimal batch size, bind/packet limits, and memory usage vary widely.
- Some drivers have proprietary batch-rewrite settings; those are not part of the common JDBC API.

Never apply a universal "batch size = 1,000 is always optimal" rule across DBMSs. Measure throughput, latency, redo/WAL, locks, memory, and network traffic with representative data.

## 13. `SQLException` is a common API; SQLState and vendor codes need a specific strategy

JDBC defines `SQLException` with standard properties:

```java
try {
    runDatabaseOperation();
} catch (SQLException failure) {
    System.err.println("SQLState=" + failure.getSQLState());
    System.err.println("VendorCode=" + failure.getErrorCode());

    for (SQLException next = failure.getNextException();
         next != null;
         next = next.getNextException()) {
        System.err.println("Linked SQL error: " + next);
    }

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Cleanup error: " + suppressed);
    }

    throw failure;
}
```

`runDatabaseOperation()` is an example method declared with `throws SQLException`. In production logs, avoid printing sensitive data and bound exception string length.

**Do not match `SQLException.getMessage()` to detect constraint violations**: error messages vary by locale, driver, and DB version.

Illustrative codes:

| Context | PostgreSQL | MySQL/MariaDB | Keep in Mind |
|---|---|---|---|
| Unique/PK duplicate | SQLState `23505` | Often SQLState `23000`, MySQL vendor code `1062` | Do not write `if ("23505".equals(state))` and claim MySQL support |
| FK violation | PostgreSQL `23503` | Often SQLState `23000` with its own vendor code | Constraints must be tested per DBMS |
| Connection failure | SQLState class `08` is commonly used | May use specific SQLState/vendor codes | Not every driver populates full codes |
| Transaction/serialization | SQLState class `40` in many situations | Has specific rollback/deadlock codes | Retries must consider transaction scope and avoid infinite loops |

These codes are **illustrative examples**, not an exhaustive list. A single SQLState may cover a broader category than one business error, and a driver may return `null` or unexpected codes.

### Designing a dialect-aware error classifier

One approach:

```java
public enum DbFailureKind {
    DUPLICATE_KEY,
    FOREIGN_KEY,
    RETRYABLE_TRANSACTION,
    CONNECTION_BROKEN,
    OTHER
}

public interface SqlErrorClassifier {
    DbFailureKind classify(SQLException failure);
}
```

PostgreSQL and MySQL implementations can inspect **tested** SQLState + vendor codes rather than message substrings. In an error mapper:

- **Duplicate key:** usually translates to a conflict or idempotency check, not retried like a network failure.
- **Foreign key:** usually indicates a data or constraint violation.
- **Retryable transaction:** can retry **the entire use case** with idempotency and bounded backoff.
- **Broken connection:** close/discard the handle and acquire a new connection; do not try to continue the old transaction.
- **Unknown:** preserve the real error and log it for investigation.

An **SQL exception classifier** does not solve all portability issues; it simply isolates one DBMS-dependent concern where it can be tested.

## 14. Advanced operations: standard JDBC APIs with vendor-specific semantics

| Feature | JDBC API | DBMS/Driver Dependency |
|---|---|---|
| Stored procedures | `CallableStatement` | Syntax, IN/OUT parameter types, result sets, transactions, and function/procedure model |
| Generated keys | `Statement.getGeneratedKeys()` | Key columns/order/types, batch support |
| Large objects | `setBinaryStream()`, `getBinaryStream()`, `Blob`/`Clob` | Streaming/buffering mechanism, packet/LOB limits, and lifetime |
| Scrollable cursors | `TYPE_SCROLL_INSENSITIVE`/`SENSITIVE` | Actual support, memory, sensitivity, holdability |
| Query timeout | `Statement.setQueryTimeout()` | Query cancellation, SQLState, transaction state after timeout |
| Savepoints | `Connection.setSavepoint()`/`rollback(savepoint)` | Support, DDL impact, rollback interaction |
| Arrays / structured types | `Connection.createArrayOf()`, `createStruct()` | SQL type names and driver support |
| SQLXML | `SQLXML` | How the DBMS stores and parses XML |
| JSON | No **single universal JDBC JSON API** with full semantics across vendors | `JSONB`, `JSON`, `NVARCHAR`, mapping, operators/indexes |
| Fetch size | `Statement.setFetchSize()` | A **hint**, does not guarantee server-side streaming |
| Connection validation | `Connection.isValid(timeout)` | Driver check differs; does not rule out failures immediately afterward |

**Never treat a Java class or constant as a guarantee that every driver supports the feature.** Check `DatabaseMetaData`, handle `SQLFeatureNotSupportedException` where appropriate, and run integration tests with real drivers.

In particular, if using native SQL features such as PostgreSQL `JSONB` or SQL Server `FOR JSON`, adopting dedicated code or dialect adapters is acceptable when the business benefits. Good portability does not mean "banning every vendor optimization."

## 15. Designing a test matrix across claimed DBMSs

A system only deserves to claim multi-DBMS support when it has a **defined target list and a contract test suite**.

| Test Area | PostgreSQL | MySQL | SQL Server | What It Verifies |
|---|---|---|---|---|
| Schema/migration | Run PG migrations | Run MySQL migrations | Run SQL Server migrations | Tables, unique, FK, check, indexes |
| CRUD with common JDBC APIs | Execute | Execute | Execute | Binding `String/long/BigDecimal`, `ResultSet` mapping |
| Keyset pagination | `LIMIT ?` | `LIMIT ?` | `OFFSET/FETCH` | Ordering, row limit, parameter binding |
| UPSERT/idempotency | `ON CONFLICT` | `ON DUPLICATE KEY` | Verified dedicated approach | Conflicts, atomicity, concurrency |
| Generated keys | JDBC/`RETURNING` | JDBC generated keys | JDBC/`OUTPUT` | Key values, multi-insert, rollback |
| Transactions | Commit/rollback | Commit/rollback | Commit/rollback | Two DAOs sharing a connection, no partial commits |
| Unique/FK/Check | Insert invalid data | Insert invalid data | Insert invalid data | Constraints are actually enforced |
| SQLState mapping | PG codes | MySQL codes | SQL Server codes | Conflict/connection/retry classification |
| Date/time round-trip | Timezone/precision | Timezone/precision | Timezone/precision | Preserving temporal contract |
| Batching | Counts/rollback | Counts/rollback | Counts/rollback | Consistent handling of failed items |
| Locking/isolation | Two connections | Two connections | Two connections | No lost updates; deadlocks/timeouts |
| LOB/fetch | Memory/streaming | Memory/streaming | Memory/streaming | Bounded memory, resource cleanup |
| Pool resilience | DB restart/timeout | DB restart/timeout | DB restart/timeout | Broken connections evicted, bounded request wait |

**Green tests on H2 alone do not prove PostgreSQL or SQL Server SQL works properly.** H2 is useful for unit tests or partial integration tests, but it differs in dialect, constraints, isolation, and errors; it does not replace real DBMSs when claiming support.

### Running against real databases

You can use Docker/Testcontainers to run test databases in authorized CI environments. Each target has its own image, license, and lifecycle. Configure:

1. Exact driver version and `DataSource`/JDBC URL pointing to the running container.
2. Dialect-specific migrations.
3. Fixtures equivalent in **semantics**, not necessarily character-for-character identical DDL.
4. Repositories/services sharing the same contract, swapping the corresponding `ProductSqlDialect`.
5. Identical assertions on data, row counts, transactions, and authorization.
6. Vendor-specific tests separated from shared contract tests.
7. CI reporting clearly which target failed or was skipped; never silently skip a DBMS.

**Never run tests that execute `DROP`, `TRUNCATE`, trigger deadlocks, or simulate connection failures against a production DB.** Tests require dedicated databases, dedicated credentials, and deterministic cleanup.

### Contract tests for a shared operation

Suppose we have an interface:

```java
public interface ProductOperations {
    void insert(
        String tenantId,
        long productId,
        String sku,
        String name,
        BigDecimal price
    ) throws SQLException;

    Optional<Product> findById(
        String tenantId, long productId
    ) throws SQLException;
}
```

A contract test runs identical assertions across each implementation/dialect:

```java
// JUnit pseudocode illustrating a test reused across multiple targets.
// fixture is created from each database container and its own migrations.
@Test
void insertedProductCanBeReadBack() throws SQLException {
    ProductOperations repository = fixture.repository();

    repository.insert(
        "tenant-A", 42L, "SKU-42", "JDBC", new BigDecimal("199.90")
    );

    Product found = repository
        .findById("tenant-A", 42L)
        .orElseThrow();

    assertEquals("SKU-42", found.sku());
    assertEquals(new BigDecimal("199.90"), found.price());
}
```

This is **JUnit-context pseudocode**, not a complete Java file: it requires importing `org.junit.jupiter.api.Test`, `Assertions.assertEquals`, implementing `fixture`, and providing `insert()`. The test is meaningful when each fixture connects to a real DBMS and enforces the same business contract.

Add a test verifying **tenant A cannot read tenant B's products**. Proper SQL parameterization does not replace authorization, so tenant context must be validated at the service layer rather than taken directly from untrusted input.

## 16. Checking metadata and runtime behavior

A test suite can log metadata from a live connection to record environment details:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    System.out.printf(
        "product=%s %s, driver=%s %s%n",
        meta.getDatabaseProductName(),
        meta.getDatabaseProductVersion(),
        meta.getDriverName(),
        meta.getDriverVersion()
    );

    boolean generatedKeys = meta.supportsGetGeneratedKeys();
    boolean savepoints = meta.supportsSavepoints();

    // Use these flags to report driver-claimed capabilities.
    // Do not replace tests that actually read generated keys or rollback(savepoint).
}
```

Beyond metadata, check:

- Actual SQLState values when violating unique/FK constraints.
- `ResultSetMetaData.getColumnType()` and `getColumnTypeName()` for numeric and date/time columns.
- Results of `getObject(..., targetClass)` for optional types.
- `Connection.getTransactionIsolation()` and actual behavior under concurrent updates.
- `PreparedStatement.executeBatch()` and `BatchUpdateException.getUpdateCounts()`.
- Transaction state after a failed statement; if the DBMS puts the transaction into an aborted state, roll back properly.
- Correctness of `Connection.close()` with a pooled `DataSource` (returns the logical connection rather than shutting down the pool).

An application layer should not inspect metadata before **every query** just to construct SQL. Dialect configuration and capabilities should be validated at bootstrap or in tests, then retained for the appropriate lifecycle.

## 17. Performance can differ despite identical APIs and SQL

Two DBMSs can both support the exact same query:

```sql
SELECT product_id, sku, name, price
FROM products
WHERE tenant_id = ?
ORDER BY product_id;
```

Yet execution costs differ because of:

- Index structures, statistics, and query optimizers.
- Row/page storage, caching, memory grants, and parallelism.
- Default fetch sizes, server cursors, and JDBC driver protocols.
- Pooling/validation mechanisms, statement caches, and network latency.
- Isolation/locking strategies, MVCC, and concurrent writes.
- Transaction logs/WAL/redo, batch rewriting, or bind/packet limits.

**`Statement.setFetchSize(200)` is a JDBC hint**, not proof that both PostgreSQL and MySQL will fetch 200 rows at a time in the same manner. For instance, PostgreSQL cursor-based fetching typically requires `autoCommit=false`, `TYPE_FORWARD_ONLY`, and a positive fetch size; MySQL Connector/J has different configuration rules. Never copy driver tuning settings wholesale and expect identical effects.

### Establish a baseline before vendor-specific tuning

1. Write explicit SQL, avoiding `SELECT *` when only a few columns are needed.
2. Select only necessary rows via `WHERE`/paging and stable ordering.
3. Ensure indexes match actual queries.
4. Keep `Connection` lifetimes short; never wrap HTTP calls inside transactions.
5. Measure p50/p95 latency, throughput, query plans, heap, GC, network, and pool occupancy.
6. Apply DBMS-specific optimizations afterward, keeping them behind tested dialects or configuration.

No single pool size, batch size, fetch size, or timeout fits every driver and DBMS. API portability does not guarantee **tuning** portability.

## 18. When should you accept vendor lock-in?

Not every project needs to run on four DBMSs. Portability goals should be defined as a **product contract**:

| Scenario | Reasonable Decision |
|---|---|
| Internal application deployed solely on PostgreSQL | Using `ON CONFLICT`, `RETURNING`, `JSONB` is reasonable when it simplifies and fits business needs |
| Commercial product committed to PostgreSQL + SQL Server | Build dialect adapters, separate migrations, and a CI matrix from the start |
| Customers occasionally want to export data to another DB | Migration/export tooling may suffice without requiring multi-DBMS runtime support |
| Switching drivers only for a test environment | Does not imply production SQL is portable; testing the real dialect remains critical |
| Advanced feature available on only one DBMS | Provide an alternative path or scope the feature to documented targets |
| Different performance optimizations | Allow vendor-specific indexes, query plans, and configuration while keeping result contracts consistent |

Do not build a complex "universal SQL generator" just to support a DBMS that is not in your requirements. Nor should you claim an application is "portable" merely because repositories import `java.sql.*`. The right level of abstraction covers **differences that actually exist or are clearly planned across your target DBMS list**.

## 19. Common design mistakes

| Mistake | Why Is It Wrong? | Better Approach |
|---|---|---|
| "Standard JDBC means standard SQL" | JDBC does not standardize entire SQL dialects | Separate API/SQL, run a DBMS matrix |
| Changing only JDBC URL and driver to switch DBs | DDL, functions, pagination, and identity differ | Target-specific migrations, dialects, and feature tests |
| Using `LIMIT ?` and claiming SQL Server support | SQL Server uses different pagination syntax | Tested `OFFSET/FETCH` adapter |
| Assuming `getGeneratedKeys()` returns identical results across drivers | Support, types, and order can differ | Key integration tests; vendor-specific fallbacks |
| Using native `UUID` across all databases | Not every DBMS shares PostgreSQL's type/mapping | Define storage contract and converter |
| Using `setFetchSize(100)` as a row limit | It is only a fetch hint | Use paging/`WHERE` and measure memory |
| Matching `SQLException.getMessage()` to catch duplicates | Messages are unstable across locales and versions | Tested SQLState/vendor classifier |
| Assuming `SERIALIZABLE` uses the same locking algorithm everywhere | Implementation semantics differ | Concurrency tests and retry policy |
| Assuming `SELECT` without `ORDER BY` has a default order | The DBMS may return rows in any order | `ORDER BY` with a tie-breaker |
| Calling `setAutoCommit(true)` in `finally` after a failed rollback | May commit an open transaction | Reset only after the transaction has ended |
| Ignoring implicit DDL commit differences | Migrations leave partial state | Separate DDL/migrations and rollback plan |
| Inferring full feature support from one metadata flag | Driver claim does not equal full behavior | Metadata + runtime contract tests |
| Letting clients choose column names or dialects and concatenating SQL | SQL injection risk and wrong routing | Allowlists/trusted config, bind all values |
| Using H2 to prove compatibility across all targets | H2 differs from PostgreSQL/MySQL/SQL Server | Test real DBMSs in containers |
| Copying timeouts, pool settings, and driver tuning verbatim | Mechanisms differ and performance may degrade | Benchmark per target |

## 20. Practice exercises

1. **Classification:** Given a DAO snippet containing `PreparedStatement`, `LIMIT ?`, `RETURNING id`, `setQueryTimeout(5)`, and `BigDecimal`, identify which parts are standard JDBC APIs, which are SQL dialect syntax, and which are driver behaviors requiring verification.
2. **Shared repository:** Create the `products` table on PostgreSQL and MySQL using appropriate migrations. Run `ProductRepository.findById()` and `changePrice()` without modifying the Java methods, swapping only the `DataSource`.
3. **Pagination:** Implement and test `ProductDialect.POSTGRESQL_MYSQL` and `ProductDialect.SQLSERVER` using the same `PagedProductRepository` and assertions across two distinct SQL queries.
4. **Generated keys:** Create `products_auto` with the appropriate identity definition; test `RETURN_GENERATED_KEYS`, `getGeneratedKeys()`, and the column-name overload. Record the returned driver/Java types.
5. **UPSERT:** Test the same dataset with conflicts on `sku` and conflicts on `product_id`; compare PostgreSQL `ON CONFLICT` and MySQL `ON DUPLICATE KEY UPDATE`, explaining why they are not strictly equivalent.
6. **Type mapping:** Test `DECIMAL(12,2)`, `NULL`, `UUID`, and `LocalDate`/`OffsetDateTime` on at least two DBMSs. Measure precision, scale, and timezone round-trips.
7. **Constraints:** Insert a negative price under a migration containing `CHECK`. Verify that the DBMS/version actually rejects it rather than merely reading the DDL.
8. **Exception classifier:** Trigger duplicate key and FK violations, capture SQLState and vendor codes from each DBMS, and write a `SqlErrorClassifier` without relying on error messages.
9. **Multi-DAO transaction:** Update a product and intentionally trigger a failure in a related insert on the same connection; verify rollback on DBMS A and B. Then deliberately use two separate connections and explain why they do not share a transaction.
10. **Batching:** Execute `addBatch()`/`executeBatch()`, cause one item to fail, inspect `BatchUpdateException`, handle `SUCCESS_NO_INFO`/`EXECUTE_FAILED`, and verify state after rollback.
11. **Metadata:** Print product/driver/version, `supportsSavepoints()`, `supportsGetGeneratedKeys()`, `supportsBatchUpdates()`, and `supportsResultSetType()`. Identify what still requires actual execution tests.
12. **Concurrent consistency:** Use two connections updating the same data, test the isolation levels supported by the target, observe locking/serialization errors, and design a bounded retry.
13. **Performance:** Compare p95 latency, rows/bytes transferred, CPU, and heap when running the same query on PostgreSQL and MySQL; avoid claiming one driver is faster if data or indexes differ.
14. **CI matrix:** Build a pipeline testing PostgreSQL/MySQL/SQL Server for committed product targets. Use controlled images/versions, matching migrations/fixtures, and report test results per target.
15. **Architecture design:** Propose a dialect interface containing only necessary differences (pagination, generated keys, or UPSERT), and explain why you should not build an abstraction covering every SQL feature upfront.

### Checklist before claiming "multi-DBMS support"

- [ ] Maintain an explicit list of supported **DBMSs, server versions, and JDBC drivers**.
- [ ] Repositories favor standard `DataSource`/`Connection`/`PreparedStatement`/`ResultSet`.
- [ ] SQL dialects, schemas, and migrations are verified per target.
- [ ] Pagination, UPSERT, identity, JSON, and time zones are not assumed to share syntax or semantics.
- [ ] Queries include `ORDER BY` and proper tenant/authorization predicates.
- [ ] Numeric, NULL, date/time, UUID, and LOB types are round-trip tested.
- [ ] Generated keys and batch update counts are tested with real drivers.
- [ ] Multi-DAO transactions share a connection or use the proper transaction manager.
- [ ] DDL behavior, savepoints, isolation, deadlocks, and unknown-commit outcomes are evaluated.
- [ ] Error classification relies on verified SQLState/vendor codes, not message parsing.
- [ ] Metadata is used to inspect capabilities, not to replace integration tests.
- [ ] Parameterization binds values only; dynamic identifiers come from allowlists or trusted configuration.
- [ ] Pool settings, fetch sizes, timeouts, and performance are tuned and measured per driver.
- [ ] CI integration tests run against real databases for all committed targets.
- [ ] Test assertions verify **business-semantic correctness**, not just "SQL ran without error."

**Completion criteria:** learners can clearly distinguish **JDBC API** portability from **SQL dialect, schema, and DBMS behavior** portability; keep DAOs on standard `DataSource`/`PreparedStatement`/`ResultSet` while isolating dialect-specific syntax such as pagination, UPSERT, and generated keys behind adapters when needed; use `DatabaseMetaData` to inspect capabilities without over-extrapolating; and design a multi-DBMS integration test suite covering CRUD, data types, transactions, batching, errors, security, and performance before claiming multi-database support.
