# Parameterized Queries with NamedParameterJdbcTemplate

> **Chapter:** Spring Integration  
> **Scope:** Java 17+ applications using **JDBC** to access relational databases via drivers, `DataSource`, `PreparedStatement`, and `ResultSet`. This lesson introduces **Spring JDBC**'s `NamedParameterJdbcTemplate` for writing readable parameterized SQL combined with CRUD, batching, and transactions. Examples use Spring Framework 6.x / Spring Boot 3.x with PostgreSQL; JDBC binding is the shared foundation, while SQL syntax and driver specifics must be tested against the target DBMS.

A sales system needs to search products by tenant, SKU, status, and price range. With standard `JdbcTemplate`, SQL with many `?` placeholders can be hard to maintain: if you reorder conditions and forget to reorder the Java arguments, the query still runs yet filters the wrong data. Spring provides `NamedParameterJdbcTemplate` to express parameters with **meaningful names**, such as `:tenantId`, `:sku`, and `:minPrice`.

`NamedParameterJdbcTemplate` **does not replace the JDBC driver or database**. It parses named parameters, maps their corresponding values, and uses a JDBC `PreparedStatement` underneath (via Spring JDBC's infrastructure). As a result, the application retains explicit SQL and transaction control while reducing positional-parameter ordering bugs.

After this lesson, learners can:

- Distinguish positional `?` parameters in JDBC/`JdbcTemplate` from named `:name` parameters.
- Configure `NamedParameterJdbcTemplate` from a `DataSource` and query using `Map`, `MapSqlParameterSource`, or `BeanPropertySqlParameterSource`.
- Use `query()`, `queryForObject()`, `update()`, `batchUpdate()`, `RowMapper`, and `KeyHolder` with the right semantics.
- Handle repeated parameters, value sets in `IN (:ids)`, empty lists, `NULL`, and SQL types.
- Combine repositories with `@Transactional` without manually opening or committing a second connection.
- Prevent SQL injection when users choose columns/sorting and run integration tests against a real database.

## 1. From `?` to `:name`: The Core Difference

The same query can be written in two ways.

**`JdbcTemplate` with positional parameters:**

```java
String sql = """
    SELECT id, sku, name, price
    FROM catalog_product
    WHERE tenant_id = ?
      AND sku = ?
      AND active = ?
    """;

List<ProductRow> products = jdbcTemplate.query(
    sql,
    productRowMapper,
    tenantId,
    sku,
    true
);
```

The argument order in Java must match the `?` placeholders exactly. If someone edits the SQL and moves `WHERE sku = ?` ahead of `WHERE tenant_id = ?` without updating the argument list, results may be wrong or trigger a type error.

**`NamedParameterJdbcTemplate` with named parameters:**

```java
String sql = """
    SELECT id, sku, name, price
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND sku = :sku
      AND active = :active
    """;

Map<String, Object> params = Map.of(
    "tenantId", tenantId,
    "sku", sku,
    "active", true
);

List<ProductRow> products =
    namedJdbc.query(sql, params, productRowMapper);
```

`productRowMapper` and the input variables here are application-declared objects; a complete repository example appears in section 6.

Parameter names tie semantics directly to values. Adding a condition or swapping two conditions is far less error-prone because `:sku` still resolves from the `"sku"` key.

| Characteristic | `JdbcTemplate` with `?` | `NamedParameterJdbcTemplate` with `:name` |
|---|---|---|
| Parameter identification | By position `1, 2, 3, ...` | By name `tenantId`, `sku`, `active` |
| Must preserve order in Java | Yes | No, provided names match |
| Reusing the same parameter multiple times | Must pass the value for each position | One named value can be reused |
| Binding value sets for `IN` | Usually must build the exact number of `?` | Built-in collection/list expansion |
| JDBC result mapping | `RowMapper` and Spring JDBC mechanisms | `RowMapper` and Spring JDBC mechanisms |
| Connections and transactions | Backed by `DataSource` and transaction manager | Same Spring JDBC mechanism |
| SQL injection protection for **values** | Yes, when bound properly | Yes, when bound properly |
| Binding arbitrary table names, column names, or `ORDER BY` | No | **No** |

**Bottom line:** named parameters make SQL easier to read; they do not make queries “smarter” regarding authorization, indexes, transactions, or cross-dialect portability.

## 2. What Actually Happens When Spring Runs Named SQL?

Databases and JDBC drivers typically accept a `PreparedStatement` with positional bind markers. `NamedParameterJdbcTemplate` performs a translation step before sending the SQL to the driver:

```text
SQL in the application:
SELECT * FROM catalog_product
WHERE tenant_id = :tenantId AND (sku = :term OR name = :term)

                         |
                         v
Spring parses SQL and maps parameters
                         |
                         v
Equivalent SQL for JDBC:
SELECT * FROM catalog_product
WHERE tenant_id = ? AND (sku = ? OR name = ?)

Bound values:
  1 = tenantId
  2 = term
  3 = term
                         |
                         v
PreparedStatement + JDBC driver + DBMS
```

`:term` appears twice, yet you only need to **provide one `term` value** in the parameter source. Spring binds it at both positions. This is **value parameterization**, not arbitrary string substitution into SQL.

When SQL uses DBMS-specific constructs (such as PostgreSQL operators, cast syntax, or JSON literals), test named-parameter parsing on your exact Spring and driver versions. For ordinary SQL, never write your own `.replace(":id", "...")` string replacer: manual string concatenation forfeits prepared-statement protection and mishandles quotes and comments.

### Why Are There Two API Layers?

- **JDBC (`java.sql`, `javax.sql`):** `Connection`, `PreparedStatement`, `ResultSet`, `SQLException`, `DataSource`.
- **Spring JDBC (`org.springframework.jdbc`):** `JdbcTemplate`, `NamedParameterJdbcTemplate`, `RowMapper`, parameter-source classes, and exception translation.

Spring manages repetitive JDBC patterns such as acquiring/closing connections and statements, binding values, iterating result sets, and translating errors. The database still executes the SQL and enforces constraints, isolation, and transactions.

## 3. Configuration in Spring Boot or Plain Spring

In a **Spring Boot project with appropriate dependency management**, common dependencies are:

```xml
<!-- Use in a project with a Spring Boot parent/BOM managing versions. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

`spring-boot-starter-jdbc` brings in most of the Spring JDBC infrastructure and integrates with transactions and pooling per Boot configuration. The PostgreSQL driver is a separate dependency; swap drivers when targeting another DBMS.

Spring Boot can configure `DataSource` from properties or environment variables:

```text
SPRING_DATASOURCE_URL=jdbc:postgresql://localhost:5432/shop
SPRING_DATASOURCE_USERNAME=app_user
SPRING_DATASOURCE_PASSWORD=<secret-from-environment>
```

These values are **configuration examples**, not credentials to use verbatim in production; manage passwords via environment variables or a secret manager, never committed to source control. When a suitable `DataSource`/`JdbcTemplate` is present, modern Spring Boot JDBC configurations typically provide `NamedParameterJdbcTemplate` as an injectable bean.

In **plain Spring Framework** or when explicit configuration is desired, you can declare the bean:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

@Configuration
public class JdbcConfig {
    @Bean
    NamedParameterJdbcTemplate namedParameterJdbcTemplate(
            DataSource dataSource
    ) {
        return new NamedParameterJdbcTemplate(dataSource);
    }
}
```

If Spring Boot already creates an equivalent bean, **do not create a duplicate**. When a project has multiple `DataSource`s, explicitly specify which source bean is injected using `@Qualifier` and matching transaction manager configuration rather than relying on ambiguous selection.

A repository receives the bean via its constructor:

```java
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class CatalogRepository {
    private final NamedParameterJdbcTemplate namedJdbc;

    public CatalogRepository(NamedParameterJdbcTemplate namedJdbc) {
        this.namedJdbc = namedJdbc;
    }
}
```

**Architectural benefit:** the repository does not call `DriverManager.getConnection()`, does not hold a shared `Connection` across requests, and does not manage connection-pool lifecycles. Spring JDBC acquires and releases connections according to the `DataSource` and active transaction contract.

## 4. Preparing a PostgreSQL Schema for the Examples

We use a multi-tenant product table to illustrate multi-condition queries and authorization requirements. The following DDL runs during **schema setup/migration**, never at the start of every API request.

```sql
CREATE TABLE catalog_product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id UUID NOT NULL,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(180) NOT NULL,
    category_id BIGINT,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_catalog_tenant_sku UNIQUE (tenant_id, sku),
    CONSTRAINT uq_catalog_tenant_id UNIQUE (tenant_id, id)
);

CREATE INDEX idx_catalog_tenant_active_id
    ON catalog_product (tenant_id, active, id);

CREATE TABLE stock_reservation (
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),

    PRIMARY KEY (tenant_id, request_id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES catalog_product (tenant_id, id)
);
```

Key points:

- `tenant_id` accompanies most SQL queries. **It must come from an authorized context**, not merely a client-supplied query string.
- `(tenant_id, sku)` is unique to prevent duplicate SKUs within the same tenant.
- `price NUMERIC` maps to Java `BigDecimal`; never convert money to `double`.
- `stock >= 0` is guarded by both an SQL condition on deduction and a `CHECK` constraint.
- The `stock_reservation` table enables testing multi-step transactions and composite foreign keys.
- `BIGINT GENERATED ... AS IDENTITY`, `UUID`, and `TIMESTAMPTZ` syntax/types must be adapted if using MySQL, SQL Server, or Oracle.

Seeding data in a test environment:

```sql
INSERT INTO catalog_product (
    tenant_id, sku, name, category_id, price, stock, active
) VALUES
    ('11111111-1111-1111-1111-111111111111',
     'JDBC-101', 'Intro to JDBC', 10, 129000.00, 20, TRUE),
    ('11111111-1111-1111-1111-111111111111',
     'JDBC-201', 'Advanced JDBC', 10, 259000.00, 8, TRUE),
    ('22222222-2222-2222-2222-222222222222',
     'JDBC-101', 'Tenant B JDBC', 20, 199000.00, 5, TRUE);
```

The same `sku=JDBC-101` can appear across two tenants. Every DAO example must preserve the authorized scope; querying by SKU while forgetting `tenant_id` is a serious bug.

## 5. Three Ways to Supply Named Parameters

`NamedParameterJdbcTemplate` accepts different parameter structures. Choose the one fitting your complexity, `NULL`/SQL-type requirements, and data source.

### 5.1. `Map<String, ?>`: Concise When Few Parameters and No NULLs

```java
Map<String, Object> params = Map.of(
    "tenantId", tenantId,
    "active", true
);

String sql = """
    SELECT COUNT(*)
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND active = :active
    """;

Integer count = namedJdbc.queryForObject(
    sql, params, Integer.class
);
```

`Map.of()` creates an immutable Map and **disallows `null` keys or values**. For optional values, use `MapSqlParameterSource` or a null-tolerant Map, declaring SQL types when the driver needs them.

Never create a single shared mutable Map across all requests and overwrite `tenantId` per thread. Parameters must belong strictly to the current invocation scope; a repository may be a singleton, while parameter Maps must be created fresh per query.

### 5.2. `MapSqlParameterSource`: Explicit and Controls SQL Types

```java
import java.sql.Types;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("sku", sku)
    .addValue("categoryId", optionalCategoryId, Types.BIGINT)
    .addValue("minPrice", new BigDecimal("100000.00"), Types.NUMERIC);
```

This implements `SqlParameterSource`, allowing you to declare name, value, SQL type, and optionally a driver-specific type name. `Types.BIGINT` and `Types.NUMERIC` are constants from `java.sql.Types`.

When `optionalCategoryId == null`, type metadata helps the driver bind the `NULL` parameter in the proper context. With PostgreSQL, casting/binding nulls in certain expressions may depend on how SQL is written; explicit type declarations reduce ambiguity, yet **do not replace properly typed SQL**.

Note on `NULL` in SQL:

```sql
-- DO NOT use this condition to find NULL values:
WHERE category_id = :categoryId

-- If the goal is rows where category_id IS NULL:
WHERE category_id IS NULL
```

Binding a `null` value does not turn `=` into `IS NULL`. When optional filters are needed, build separate fixed SQL variants or write an appropriate predicate and test it on a real DBMS.

### 5.3. `BeanPropertySqlParameterSource`: Binding from a JavaBean with Getters

Spring can extract parameter names from JavaBean properties:

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.namedparam.BeanPropertySqlParameterSource;

public final class PriceChange {
    private final long productId;
    private final BigDecimal newPrice;

    public PriceChange(long productId, BigDecimal newPrice) {
        this.productId = productId;
        this.newPrice = newPrice;
    }

    public long getProductId() {
        return productId;
    }

    public BigDecimal getNewPrice() {
        return newPrice;
    }
}

// At the caller:
PriceChange change =
    new PriceChange(10L, new BigDecimal("149000.00"));

BeanPropertySqlParameterSource params =
    new BeanPropertySqlParameterSource(change);
```

SQL can reference `:productId` and `:newPrice`. Parameter names must match JavaBean property names (via getters `getProductId()`, `getNewPrice()`), **not arbitrary field names lacking proper accessors**.

`BeanPropertySqlParameterSource` is convenient when many DTO properties share exact parameter names. However, for complex objects, nested properties, or Java records, verify how Spring resolves properties in your exact version; to keep this documentation verifiable, this example uses a **standard JavaBean with getters**. When SQL needs custom types or names differing from properties, `MapSqlParameterSource` is usually more transparent.

### Quick Selection Table

| Parameter Source | Best For | Caveats |
|---|---|---|
| `Map.of(...)` | Few non-null values | Disallows null; preserve exact key names |
| `MapSqlParameterSource` | Complex SQL, NULLs, explicit SQL types | Requires listing each parameter explicitly |
| `BeanPropertySqlParameterSource` | DTOs/JavaBeans with matching getters | Property names must match parameters; check null/type behavior |
| `SqlParameterSource[]` | Multiple parameter sets for one SQL query | Use with `batchUpdate()` and inspect update counts |

## 6. Practical Repository: `RowMapper`, Queries, and Updates

The code below illustrates a JDBC repository using `NamedParameterJdbcTemplate`; it **does not manipulate connections directly**. Spring handles JDBC resource lifecycles and exception translation.

### 6.1. Defining the Result Record and `RowMapper`

```java
package edu.jdbc.catalog;

import java.math.BigDecimal;

public record ProductRow(
    long id,
    String sku,
    String name,
    BigDecimal price,
    int stock,
    boolean active
) {}
```

`RowMapper<T>` converts each `ResultSet` row into a Java object:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import org.springframework.jdbc.core.RowMapper;

private static final RowMapper<ProductRow> PRODUCT_MAPPER =
    (ResultSet rs, int rowNum) -> new ProductRow(
        rs.getLong("id"),
        rs.getString("sku"),
        rs.getString("name"),
        rs.getBigDecimal("price"),
        rs.getInt("stock"),
        rs.getBoolean("active")
    );
```

`rowNum` is 0-based per Spring's `RowMapper` contract, whereas **column indices in JDBC are 1-based** if calling `rs.getXxx(int columnIndex)`. This example accesses columns by **column label** to avoid coupling to `SELECT` order.

`price` is `NUMERIC NOT NULL`, making `BigDecimal` appropriate. For nullable numeric columns, `rs.getInt()` returns `0` for NULL and requires `rs.wasNull()` or an object getter. Never lose the distinction between a valid `0` and SQL `NULL`.

### 6.2. Repository with Tenant-Scoped Queries and Pagination

```java
package edu.jdbc.catalog;

import java.math.BigDecimal;
import java.sql.Types;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class CatalogRepository {
    private final NamedParameterJdbcTemplate namedJdbc;

    private static final RowMapper<ProductRow> PRODUCT_MAPPER =
        (rs, rowNum) -> new ProductRow(
            rs.getLong("id"),
            rs.getString("sku"),
            rs.getString("name"),
            rs.getBigDecimal("price"),
            rs.getInt("stock"),
            rs.getBoolean("active")
        );

    public CatalogRepository(NamedParameterJdbcTemplate namedJdbc) {
        this.namedJdbc = namedJdbc;
    }

    public List<ProductRow> listActive(
            UUID authorizedTenantId,
            long afterId,
            int pageSize
    ) {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "pageSize must be between 1 and 100"
            );
        }

        String sql = """
            SELECT id, sku, name, price, stock, active
            FROM catalog_product
            WHERE tenant_id = :tenantId
              AND active = TRUE
              AND id > :afterId
            ORDER BY id
            LIMIT :pageSize
            """;

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("tenantId", authorizedTenantId)
            .addValue("afterId", afterId, Types.BIGINT)
            .addValue("pageSize", pageSize, Types.INTEGER);

        return namedJdbc.query(sql, params, PRODUCT_MAPPER);
    }

    public Optional<ProductRow> findBySku(
            UUID authorizedTenantId,
            String sku
    ) {
        String sql = """
            SELECT id, sku, name, price, stock, active
            FROM catalog_product
            WHERE tenant_id = :tenantId
              AND sku = :sku
            """;

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("tenantId", authorizedTenantId)
            .addValue("sku", sku);

        List<ProductRow> rows =
            namedJdbc.query(sql, params, PRODUCT_MAPPER);

        // UNIQUE(tenant_id, sku) guarantees at most one row.
        return rows.isEmpty()
            ? Optional.empty()
            : Optional.of(rows.get(0));
    }

    public int rename(
            UUID authorizedTenantId,
            long productId,
            String newName
    ) {
        String sql = """
            UPDATE catalog_product
            SET name = :newName
            WHERE tenant_id = :tenantId AND id = :productId
            """;

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("newName", newName)
            .addValue("tenantId", authorizedTenantId)
            .addValue("productId", productId);

        return namedJdbc.update(sql, params);
    }
}
```

Line-by-line breakdown:

- `namedJdbc.query(sql, params, PRODUCT_MAPPER)` executes SQL and returns `List<ProductRow>`, reading all returned rows via the mapper. For very large result sets, bound `pageSize` or use streaming/callback handling.
- `findBySku()` uses `Optional` to represent an absent record. It avoids treating missing rows as errors, while **requiring a unique constraint** to guarantee at most one row.
- `update()` returns the **affected row count**. A value of `0` may mean no record matched the tenant/ID, not necessarily an SQL error; the service decides the business handling.
- `tenant_id` is bound via `:tenantId` in every SQL query. Even so, **the repository does not authenticate permissions itself**; callers must pass an already authorized tenant.
- Closing `ResultSet`, `PreparedStatement`, and returning the `Connection` are handled by Spring JDBC; the repository never stores those resources in long-lived fields.

### Why Does `NamedParameterJdbcTemplate` Still Call Real JDBC?

Spring keeps the SQL as a database-executed statement, translates named parameters into positional bind markers, and executes via the underlying `JdbcTemplate`. Database `SQLException`s are translated by Spring into `DataAccessException`; active transactions are managed via the associated Spring transaction manager/`DataSource`.

Not every error should become “no data”. Missing tables, invalid columns, dropped connections, or constraint violations must follow proper error paths rather than catching every `DataAccessException` and returning an empty list.

## 7. `queryForObject()` and 0, 1, or Many Rows

`queryForObject()` fits when a query's contract **demands strictly one row**.

Example counting products:

```java
String sql = """
    SELECT COUNT(*)
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND active = TRUE
    """;

Long activeCount = namedJdbc.queryForObject(
    sql,
    new MapSqlParameterSource()
        .addValue("tenantId", authorizedTenantId),
    Long.class
);
```

`COUNT(*)` normally returns one row with the count, making it a suitable fit. Choosing `Long.class` avoids `int` overflow on large row counts.

With a lookup by key:

```java
String sql = """
    SELECT id
    FROM catalog_product
    WHERE tenant_id = :tenantId AND sku = :sku
    """;

Long id = namedJdbc.queryForObject(
    sql,
    new MapSqlParameterSource()
        .addValue("tenantId", authorizedTenantId)
        .addValue("sku", sku),
    Long.class
);
```

If no product exists, Spring can throw `EmptyResultDataAccessException`. If multiple rows exist where one is required, it typically throws `IncorrectResultSizeDataAccessException`. When a DAO wants to model **zero rows as normal**, use `query()` + `Optional` or catch `EmptyResultDataAccessException` specifically and return `Optional.empty()`.

**Never catch `DataAccessException` broadly to return `Optional.empty()`.** Doing so turns network failures, permission errors, or SQL syntax bugs into “product not found”, masking production incidents.

### `queryForList()` for One or Multiple Columns

```java
List<String> skus = namedJdbc.queryForList(
    """
    SELECT sku
    FROM catalog_product
    WHERE tenant_id = :tenantId AND active = TRUE
    ORDER BY sku
    """,
    Map.of("tenantId", authorizedTenantId),
    String.class
);
```

This overload returns a list of **a single column converted to `String`**. When multiple strongly typed columns are needed, prefer `query(..., RowMapper<T>)`. Another overload returns `List<Map<String,Object>>` for multiple columns, yet map value types are harder to control than DTOs and can leak unintended fields up to APIs.

## 8. Repeated Parameter Names and Search Expressions

One parameter name used multiple times in SQL:

```java
String sql = """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND (sku = :term OR name = :term)
    ORDER BY id
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", authorizedTenantId)
    .addValue("term", term);

List<ProductRow> matches =
    namedJdbc.query(sql, params, PRODUCT_MAPPER);
```

`:term` appears twice, requiring `addValue("term", term)` only once. This reduces the risk of passing inconsistent values to the same business filter.

For approximate search using `LIKE`, bind the pattern:

```java
String sql = """
    SELECT id, name
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND name ILIKE :pattern
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", authorizedTenantId)
    .addValue("pattern", "%" + searchText + "%");
```

`ILIKE` is a PostgreSQL operator. Binding `:pattern` prevents SQL injection from raw string concatenation, but `%` and `_` characters inside `searchText` still retain **`LIKE` wildcard semantics**. If the business rule requires matching literal `%` or `_`, escape wildcards per the DBMS and specify an appropriate `ESCAPE` clause; SQL parameterization **does not auto-escape wildcards**.

Also cap `searchText` length, maximum results, and search latency. An `ILIKE '%term%'` on a large table can trigger costly scans without a suitable indexing strategy, even when the SQL is safely parameterized.

## 9. Value Sets in `IN (:ids)`

This is a practical advantage of `NamedParameterJdbcTemplate`: binding a list of IDs for an `IN` clause without manually building `?` placeholders.

```java
List<Long> ids = List.of(10L, 12L, 15L);

String sql = """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = :tenantId
      AND id IN (:ids)
    ORDER BY id
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", authorizedTenantId)
    .addValue("ids", ids);

List<ProductRow> rows =
    namedJdbc.query(sql, params, PRODUCT_MAPPER);
```

Spring expands this collection into the matching number of bind positions, conceptually:

```sql
-- JDBC form after expanding three IDs (illustrative):
WHERE tenant_id = ? AND id IN (?, ?, ?)
```

Each ID value is still bound through `PreparedStatement`; **never concatenate `ids.toString()` into SQL**.

### 9.1. Empty Lists Must Have an Explicit Contract

Do not assume `IN (:ids)` with `ids = List.of()` produces valid SQL across all DBMSs/drivers. An empty list can yield `IN ()` or incompatible behavior.

If the business meaning is “selecting from an empty ID set yields no results”, return early:

```java
public List<ProductRow> findByIds(
        UUID authorizedTenantId,
        List<Long> ids
) {
    if (ids.isEmpty()) {
        return List.of();
    }
    if (ids.size() > 500) {
        throw new IllegalArgumentException(
            "Too many IDs in a single request"
        );
    }

    String sql = """
        SELECT id, sku, name, price, stock, active
        FROM catalog_product
        WHERE tenant_id = :tenantId
          AND id IN (:ids)
        ORDER BY id
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", authorizedTenantId)
        .addValue("ids", ids);

    return namedJdbc.query(sql, params, PRODUCT_MAPPER);
}
```

This method can be added to `CatalogRepository` in section 6. Points to keep in mind:

- The `500` limit is merely an application example; maximum parameter limits and performance depend on the driver/DBMS.
- Huge ID lists produce very long expanded SQL and pressure execution plans. Consider chunking, temporary/staging tables, or PostgreSQL-specific array/`ANY` mechanisms after measuring.
- SQL `ORDER BY id` **does not guarantee** output order matches the client's `ids` order; if an API must preserve input ordering, sort in Java or use dedicated SQL.
- If `ids` contains duplicates, `IN` does not return a row multiple times just because an ID appears twice.

### 9.2. Do Not “Stuff” a List into a Single String Parameter

```java
// WRONG: id IN ('10,12,15') is not equivalent to three numeric IDs.
params.addValue("ids", "10,12,15");
```

A comma-separated string is **a single value**, not a three-element collection. Bind a `Collection` or object array as supported by Spring, or use a DBMS-specific SQL technique when handling large sets.

## 10. `INSERT` and Retrieving Database-Generated Keys

`NamedParameterJdbcTemplate.update()` returns the affected row count, not the generated ID automatically. When a table generates keys via identity, pass a `KeyHolder` to `update(...)` if the driver/DBMS supports generated keys.

PostgreSQL example:

```java
import java.math.BigDecimal;
import java.sql.Types;
import java.util.UUID;

import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

public long insertProduct(
        UUID authorizedTenantId,
        String sku,
        String name,
        Long categoryId,
        BigDecimal price,
        int stock
) {
    if (price.signum() < 0 || stock < 0) {
        throw new IllegalArgumentException(
            "Price and stock must not be negative"
        );
    }

    String sql = """
        INSERT INTO catalog_product (
            tenant_id, sku, name, category_id, price, stock, active
        ) VALUES (
            :tenantId, :sku, :name, :categoryId, :price, :stock, TRUE
        )
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", authorizedTenantId)
        .addValue("sku", sku)
        .addValue("name", name)
        .addValue("categoryId", categoryId, Types.BIGINT)
        .addValue("price", price, Types.NUMERIC)
        .addValue("stock", stock, Types.INTEGER);

    KeyHolder keys = new GeneratedKeyHolder();

    int inserted = namedJdbc.update(
        sql, params, keys, new String[] {"id"}
    );

    if (inserted != 1) {
        throw new IllegalStateException(
            "Expected exactly one inserted product"
        );
    }

    Number id = keys.getKey();
    if (id == null) {
        throw new IllegalStateException(
            "Database did not return generated ID"
        );
    }
    return id.longValue();
}
```

This method sits inside `CatalogRepository`. Fields and types match the table in section 4; `new String[]{"id"}` asks the driver to return the generated key for **the `id` column**.

**Do not infer from `inserted == 1` that the ID is 1.** The `update count` represents the affected row count; `KeyHolder` holds the generated key returned by the database. If the driver does not support it or returns multiple key columns/rows, follow the driver contract rather than assuming `getKey()` always holds a single value.

With PostgreSQL, an alternative is `INSERT ... RETURNING id` mapped according to dialect. However, `RETURNING` is not universal SQL across all DBMSs; `KeyHolder` works when you want to use standard driver-supported generated keys.

**Regarding retries:** if a network error occurs during commit, the database may already have inserted the row even though Java never received confirmation. Never blindly retry `INSERT` with a new SKU/ID; design a unique key/idempotency key and reconcile state before retrying.

## 11. `UPDATE`, `DELETE`, and Update Counts

`namedJdbc.update(sql, params)` returns an `int`: the row count reported by JDBC/driver as affected. Example:

```java
String sql = """
    UPDATE catalog_product
    SET price = :price
    WHERE tenant_id = :tenantId
      AND id = :productId
    """;

int updated = namedJdbc.update(
    sql,
    new MapSqlParameterSource()
        .addValue("price", new BigDecimal("179000.00"))
        .addValue("tenantId", authorizedTenantId)
        .addValue("productId", productId)
);
```

- `updated == 1`: DB/driver reports one row updated.
- `updated == 0`: no matching row or DBMS-specific affected-row behavior; **not necessarily an SQL error**.
- `updated > 1`: with `WHERE id = ...` on a primary key, this signals a broken contract if the query no longer uniquely identifies a row.
- `DataAccessException`: an SQL/driver error translated by Spring, such as a constraint violation or connection loss.

**Never remove the tenant predicate on `UPDATE`/`DELETE`**, as an unscoped query risks cross-tenant modification. `NamedParameterJdbcTemplate` only binds values; it never injects `tenant_id` automatically.

To distinguish business outcomes, the service should state clear rules: “strictly one product must be updated” vs. “update if present”. Never catch SQL errors and return `0`, as that hides database failures.

## 12. Batching Multiple Named Parameter Sets

When applying the same SQL across many products, use `batchUpdate()` with an array of `SqlParameterSource`. Example updating prices for several products:

```java
import java.math.BigDecimal;
import java.sql.Statement;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.SqlParameterSource;

record PriceUpdate(long productId, BigDecimal newPrice) {}

public int[] updatePrices(
        UUID authorizedTenantId,
        List<PriceUpdate> changes
) {
    if (changes.isEmpty()) {
        return new int[0];
    }

    SqlParameterSource[] batch =
        new SqlParameterSource[changes.size()];

    for (int i = 0; i < changes.size(); i++) {
        PriceUpdate change = changes.get(i);

        if (change.newPrice().signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        batch[i] = new MapSqlParameterSource()
            .addValue("tenantId", authorizedTenantId)
            .addValue("productId", change.productId())
            .addValue("newPrice", change.newPrice());
    }

    String sql = """
        UPDATE catalog_product
        SET price = :newPrice
        WHERE tenant_id = :tenantId
          AND id = :productId
        """;

    return namedJdbc.batchUpdate(sql, batch);
}
```

This method sits inside the repository. Spring runs a JDBC batch using the parameter sets in order. The `int[]` result must be interpreted per **JDBC update count** semantics:

| Value of `counts[i]` | Meaning |
|---|---|
| `0` | Statement ran, driver reports zero affected rows |
| `1` or positive integer | Number of affected rows reported by driver |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Succeeded, exact row count unknown |
| `Statement.EXECUTE_FAILED` (`-3`) | Driver reports failure for an entry in some batch execution modes |

Do not sum `-2` or `-3` as negative row counts; if business logic requires each ID to update strictly one row, `SUCCESS_NO_INFO` is not sufficient proof. When a batch fails, Spring may throw a `DataAccessException` wrapping or related to the driver's `SQLException`/`BatchUpdateException`. Whether the driver **stops or continues after an error**, partial counts, and transaction state must be tested on your DBMS/driver.

**Batching does not create an atomic business transaction automatically.** If you need “all prices updated or none”, invoke the repository from a `@Transactional` service and check results before committing. If partial success is desired, design per-chunk transactions and explicit checkpoints.

### Using `BeanPropertySqlParameterSource` for Batching

For JavaBeans with standard getters, you can build parameter arrays using Spring's helper:

```java
import org.springframework.jdbc.core.namedparam.SqlParameterSource;
import org.springframework.jdbc.core.namedparam.SqlParameterSourceUtils;

List<PriceChange> changes = List.of(
    new PriceChange(10L, new BigDecimal("110000.00")),
    new PriceChange(20L, new BigDecimal("220000.00"))
);

SqlParameterSource[] sources =
    SqlParameterSourceUtils.createBatch(changes);

int[] counts = namedJdbc.batchUpdate(
    """
    UPDATE catalog_product
    SET price = :newPrice
    WHERE id = :productId
    """,
    sources
);
```

**API example only for a single-tenant test environment.** This SQL intentionally illustrates `:newPrice` and `:productId` from `PriceChange` in section 5, yet **lacks a tenant predicate**. In a real multi-tenant system, add `tenant_id = :tenantId` and guarantee every parameter source carries an authorized tenant, or use `MapSqlParameterSource` as in `updatePrices()` above.

Keeping an example short must never weaken access boundaries in production code. Never rely on a property from an unverified client DTO to determine each item's tenant.

## 13. Transactions with Spring: Never Call `commit()` Manually in Repositories

A key benefit of using Spring JDBC properly is that repositories participate in Spring-managed transactions via **`DataSource` and the corresponding transaction manager**.

Business example: deducting stock and inserting a reservation **must succeed together**.

### 13.1. Two Repositories Sharing `NamedParameterJdbcTemplate`

Add a method to `CatalogRepository`:

```java
public int decreaseStock(
        UUID authorizedTenantId,
        long productId,
        int quantity
) {
    String sql = """
        UPDATE catalog_product
        SET stock = stock - :quantity
        WHERE tenant_id = :tenantId
          AND id = :productId
          AND stock >= :quantity
        """;

    return namedJdbc.update(
        sql,
        new MapSqlParameterSource()
            .addValue("tenantId", authorizedTenantId)
            .addValue("productId", productId)
            .addValue("quantity", quantity)
    );
}
```

Reservation repository:

```java
package edu.jdbc.catalog;

import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class ReservationRepository {
    private final NamedParameterJdbcTemplate namedJdbc;

    public ReservationRepository(
            NamedParameterJdbcTemplate namedJdbc
    ) {
        this.namedJdbc = namedJdbc;
    }

    public void insert(
            UUID authorizedTenantId,
            UUID requestId,
            long productId,
            int quantity
    ) {
        int rows = namedJdbc.update(
            """
            INSERT INTO stock_reservation (
                tenant_id, request_id, product_id, quantity
            ) VALUES (
                :tenantId, :requestId, :productId, :quantity
            )
            """,
            new MapSqlParameterSource()
                .addValue("tenantId", authorizedTenantId)
                .addValue("requestId", requestId)
                .addValue("productId", productId)
                .addValue("quantity", quantity)
        );

        if (rows != 1) {
            throw new IllegalStateException(
                "Reservation insert must affect one row"
            );
        }
    }
}
```

### 13.2. The Service Owns the Transaction Boundary

```java
package edu.jdbc.catalog;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ReservationService {
    private final CatalogRepository products;
    private final ReservationRepository reservations;

    public ReservationService(
            CatalogRepository products,
            ReservationRepository reservations
    ) {
        this.products = products;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(
            UUID authorizedTenantId,
            UUID requestId,
            long productId,
            int quantity
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        int affected =
            products.decreaseStock(
                authorizedTenantId, productId, quantity
            );

        if (affected != 1) {
            throw new IllegalStateException(
                "Product not found or insufficient stock"
            );
        }

        reservations.insert(
            authorizedTenantId, requestId, productId, quantity
        );
    }
}
```

With **a Spring transaction manager configured on the same `DataSource`**, calling the `@Transactional` method through the Spring proxy starts/joins a transaction, repository calls using `NamedParameterJdbcTemplate` share the transaction-bound connection, and Spring commits or rolls back per contract.

When inserting the reservation fails due to a duplicate `PRIMARY KEY (tenant_id, request_id)`:

1. The stock deduction may have already executed inside the transaction.
2. PostgreSQL throws a duplicate-key error.
3. Spring translates the `SQLException` into a `DataAccessException` such as `DuplicateKeyException` depending on driver recognition.
4. The unswallowed exception propagates out of the transaction interceptor.
5. Spring rolls back **both the stock deduction and the reservation insert**.

This is a **local JDBC transaction**, not two independent commits. `@Transactional` does not mean “automatically idempotent”: if a commit succeeds yet the network response drops, the client still needs a stable request ID and reconciliation before retrying.

### `@Transactional` Pitfalls

- **An appropriate transaction manager must exist**, and calls must pass through the configured proxy or aspect. Calling `this.reserve(...)` from another method in the same bean generally **bypasses the proxy** in default proxy mode.
- **By default**, Spring rolls back when a method exits with `RuntimeException` or `Error`; **checked exceptions** typically do not roll back by default unless `rollbackFor` or equivalent rules are configured. `DataAccessException` is unchecked, fitting this standard path.
- Never catch `DataAccessException` and return success or swallow it when the transaction should roll back. If catching to translate into a business error, rethrow an appropriate exception or explicitly mark rollback using Spring's mechanism.
- Do not construct `new JdbcTemplate(otherDataSource)` or call `dataSource.getConnection()` separately to `commit()` mid-transaction. Doing so breaks atomicity.
- `@Transactional(readOnly = true)` can convey optimization/read-only intent, yet **is not an authorization mechanism** and does not guarantee the DB blocks all writes across every driver.
- With multiple `DataSource`s/transaction managers, specify the transaction manager and routing explicitly so one repository does not join transaction A while another uses connection B.
- Never hold transactions open across slow HTTP calls, large uploads, or user-interactive waits.

### Connection Handling During an Active Transaction

`NamedParameterJdbcTemplate` builds on `JdbcTemplate`, which acquires connections in a Spring transaction-aware manner (through `DataSourceUtils` under the hood). Therefore, repositories **do not need** to accept `Connection` objects manually when running inside a Spring-managed transaction.

If writing plain JDBC inside the same service, acquire connections in a way that **joins Spring's transaction** (or use `JdbcTemplate.execute(ConnectionCallback)`/equivalent), rather than calling raw `getConnection()` independently and expecting automatic enrollment.

## 14. Exception Translation: `DataAccessException` Does Not Mean “Data Not Found”

Spring JDBC translates many `SQLException`s into subclasses of `org.springframework.dao.DataAccessException`. This decouples the service layer from vendor-specific error codes.

| Situation | Common Spring Exception | Action |
|---|---|---|
| `queryForObject()` finds no rows | `EmptyResultDataAccessException` | Optionally convert to `Optional.empty()` if business rules allow |
| Query expects one row but finds many | `IncorrectResultSizeDataAccessException` | Investigate data/query; do not arbitrarily take the first row |
| Unique/PK collision | `DuplicateKeyException` | Handle conflict/idempotency intentionally |
| Other constraint violation | `DataIntegrityViolationException` | Fix payload or map to business error |
| SQL syntax error | `BadSqlGrammarException` | Fix SQL/schema; do not retry immediately |
| Connection/resource failure | Other `DataAccessException` depending on translation | Monitor DB/pool/network; do not blindly retry writes |

**There is no guarantee every DBMS/driver translates a given SQLState to the exact same subclass.** Test on the target DBMS; when diagnosing, inspect `cause` or the underlying `SQLException` for SQLState/vendor codes, and avoid coupling to version-dependent error message strings.

Example of intentional error handling:

```java
try {
    reservations.insert(
        authorizedTenantId, requestId, productId, quantity
    );
} catch (DuplicateKeyException duplicate) {
    // Duplicate request ID: apply idempotency/reconciliation workflow.
    // If inside @Transactional and rollback is desired,
    // rethrow or mark rollback appropriately.
    throw duplicate;
}
```

Do not do this:

```java
try {
    repository.rename(tenantId, productId, newName);
} catch (DataAccessException ignored) {
    return 0; // WRONG: database failures are disguised as "record not found".
}
```

If business logic permits updating 0 rows, handle **the return value of `update()`**; if JDBC/Spring throws an error, keep the error path distinct.

### The Original SQLException Details Still Matter

When investigating failures:

- `SQLException.getSQLState()`: SQL classification code if provided by the driver.
- `getErrorCode()`: vendor code.
- `getNextException()`: chained SQL errors.
- `getCause()` and `getSuppressed()`: root cause and cleanup errors.

Spring generally preserves the `SQLException` as the root cause inside `DataAccessException`. Use structured, bounded logging and keep passwords or sensitive parameter values out of logs. Logging only top-level messages is insufficient for diagnosing rollback/connection issues.

## 15. Security: Only **Values** Can Be Bound by Name

Suppose an API allows sorting by price or name. This snippet **does not** work as intended:

```java
String sql = """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = :tenantId
    ORDER BY :column
    """;

params.addValue("column", requestedColumn);
```

`:column` is bound as **a literal value**, not an SQL column identifier. Depending on the DBMS, the query may fail or sort by a constant value with no effect. **`PreparedStatement` and `NamedParameterJdbcTemplate` cannot bind table names, column names, operators, or arbitrary `ORDER BY` fragments.**

### 15.1. Allowlist for Sorting

```java
String orderBy = switch (requestedSort) {
    case "nameAsc" -> "name ASC, id ASC";
    case "priceAsc" -> "price ASC, id ASC";
    case "priceDesc" -> "price DESC, id ASC";
    default -> "id ASC";
};

String sql = """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = :tenantId AND active = TRUE
    ORDER BY
    """ + orderBy + " LIMIT :pageSize";

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", authorizedTenantId)
    .addValue("pageSize", pageSize);
```

`requestedSort` only maps to **fixed developer-controlled SQL strings**; client input is never concatenated directly. The trailing `id ASC` ensures deterministic ordering when products tie on name or price, though keyset pagination sorted by price or name requires an appropriate cursor and tuple comparison—you cannot simply reuse `WHERE id > :afterId` for every sort order.

### 15.2. Verify Tenant Scope Before Querying

Naming `:tenantId` makes the parameter readable; **it does not prove the tenant is authorized**. Enforce authentication/authorization first and pass the verified tenant. In multi-tenant systems, add PostgreSQL RLS, composite foreign keys, and database privileges to reduce blast radius if a new query omits the tenant predicate.

Similarly, an update repository filtering `WHERE id = :productId` without a tenant predicate is a security flaw even when the SQL is fully parameterized.

### 15.3. Never Pass Raw User SQL Into a Repository

Never accept a client-supplied `WHERE` clause or table name and concatenate it into SQL. When UI offers optional filters, compose queries from **fixed SQL branches/allowlists**, binding each filter's value via `MapSqlParameterSource`.

`NamedParameterJdbcTemplate` mitigates injection **at bound value positions**; it does not automatically sanitize arbitrary dynamic SQL concatenation.

## 16. Performance and Limitations of Named Parameters

Translating `:name` to JDBC placeholders adds minor overhead in Spring, though in most applications database and network time dominate. Still, **never claim every workload performs identically** without measuring in a representative environment.

More impactful optimization questions:

1. **Query count:** are there N+1 queries from issuing one query per item? Can `IN (:ids)` or batching help?
2. **Row count:** are results bounded via `WHERE`, keyset/`LIMIT`, or pagination?
3. **Column count:** is `SELECT *` fetching unused columns or large LOBs?
4. **Indexes:** does `WHERE tenant_id = :tenantId AND id > :afterId` have a supporting index?
5. **Transactions:** is a Spring-managed transaction holding a connection across external network calls?
6. **Pooling:** is `DataSource` configured with an appropriate pool without timeouts or leaks?
7. **Batching:** are chunk sizes reasonable? Are `SUCCESS_NO_INFO` and error rollbacks handled?
8. **Dynamic collections:** does `IN (:ids)` with thousands of IDs exceed parameter limits or degrade query plans?
9. **Memory:** `query()` materializes an entire `List`; when reading millions of rows, do you need streaming/callbacks instead of loading everything onto the heap?
10. **Metrics:** have you measured p50/p95 latency, SQL duration, GC, connection occupancy, and network bytes?

### Compare with Integration Benchmarks Instead of Guessing

You can run the exact same query/driver/data via `JdbcTemplate` and `NamedParameterJdbcTemplate` with identical row counts and mappers:

```java
// Positional parameters:
List<ProductRow> a = jdbcTemplate.query(
    """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = ? AND active = ?
    ORDER BY id LIMIT ?
    """,
    PRODUCT_MAPPER,
    tenantId, true, 50
);

// Named parameters:
List<ProductRow> b = namedJdbc.query(
    """
    SELECT id, sku, name, price, stock, active
    FROM catalog_product
    WHERE tenant_id = :tenantId AND active = :active
    ORDER BY id LIMIT :limit
    """,
    Map.of(
        "tenantId", tenantId,
        "active", true,
        "limit", 50
    ),
    PRODUCT_MAPPER
);
```

This snippet is an illustrative comparison assuming `jdbcTemplate`, `namedJdbc`, `PRODUCT_MAPPER`, and `tenantId` exist in the test scope. If benchmarking with it, warm up the JVM, run multiple iterations, alternate measurement order, assert identical outputs, and avoid unintended cache bias.

**Never benchmark while simultaneously changing SQL, driver, pool, and dataset size.** Isolate application-side parsing/binding cost from database execution time.

## 17. Integration Testing `NamedParameterJdbcTemplate` on a Real Database

Mocking `NamedParameterJdbcTemplate` verifies service orchestration logic, yet **does not verify** that translated SQL runs cleanly on PostgreSQL, binds `UUID`/`NUMERIC` properly, enforces PK/FK constraints, or rolls back transactions.

An integration test can use real PostgreSQL in Testcontainers to verify:

- Named parameters map correctly, including repeated parameters and `IN (:ids)`.
- `NULL` values carry proper SQL types and `RowMapper` maps accurately.
- `update()` returns expected counts.
- Generated keys via `KeyHolder` match driver behavior.
- `@Transactional` rolls back the entire use case when inserting a reservation hits a duplicate key.
- Tenant A cannot read or modify Tenant B's records through predicate-enforced DAOs.
- Non-allowlisted sort names never enter SQL.

### 17.1. JUnit + PostgreSQLContainer + Spring JDBC (Standalone Example)

The following test uses **JUnit Jupiter and Testcontainers 1.x**, constructing `PGSimpleDataSource` and `NamedParameterJdbcTemplate` directly. Running in a real project requires compatible `spring-jdbc`, `postgresql`, `testcontainers-postgresql`, and JUnit dependencies plus a container runtime.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.testcontainers.containers.PostgreSQLContainer;

class NamedParametersPostgresTest {

    @Test
    void bindsNamedParametersAndEnforcesConstraints() {
        try (PostgreSQLContainer<?> postgres =
                 new PostgreSQLContainer<>("postgres:16-alpine")
                     .withDatabaseName("jdbc_it")
                     .withUsername("it_user")
                     .withPassword("it_password")) {

            postgres.start();

            PGSimpleDataSource source = new PGSimpleDataSource();
            source.setServerNames(
                new String[] { postgres.getHost() }
            );
            source.setPortNumbers(
                new int[] { postgres.getMappedPort(5432) }
            );
            source.setDatabaseName(postgres.getDatabaseName());
            source.setUser(postgres.getUsername());
            source.setPassword(postgres.getPassword());

            DataSource dataSource = source;
            NamedParameterJdbcTemplate named =
                new NamedParameterJdbcTemplate(dataSource);

            named.getJdbcTemplate().execute("""
                CREATE TABLE test_items (
                    tenant_id UUID NOT NULL,
                    item_id BIGINT NOT NULL,
                    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
                    PRIMARY KEY (tenant_id, item_id)
                )
                """);

            UUID tenant = UUID.randomUUID();
            MapSqlParameterSource first = new MapSqlParameterSource()
                .addValue("tenantId", tenant)
                .addValue("itemId", 1L)
                .addValue("price", new BigDecimal("19.50"));

            int inserted = named.update(
                """
                INSERT INTO test_items (tenant_id, item_id, price)
                VALUES (:tenantId, :itemId, :price)
                """,
                first
            );

            assertEquals(1, inserted);

            Long count = named.queryForObject(
                """
                SELECT COUNT(*)
                FROM test_items
                WHERE tenant_id = :tenantId
                  AND item_id IN (:ids)
                """,
                new MapSqlParameterSource()
                    .addValue("tenantId", tenant)
                    .addValue("ids", List.of(1L, 2L)),
                Long.class
            );

            assertEquals(1L, count.longValue());

            assertThrows(
                DuplicateKeyException.class,
                () -> named.update(
                    """
                    INSERT INTO test_items (
                        tenant_id, item_id, price
                    ) VALUES (
                        :tenantId, :itemId, :price
                    )
                    """,
                    first
                )
            );

            Long otherTenantCount = named.queryForObject(
                """
                SELECT COUNT(*)
                FROM test_items
                WHERE tenant_id = :tenantId
                """,
                Map.of("tenantId", UUID.randomUUID()),
                Long.class
            );

            assertEquals(0L, otherTenantCount.longValue());
        }
    }
}
```

**Limitations of this test:** it verifies named binding, collection expansion, PK conflict handling, and the tenant predicate on real PostgreSQL. It does **not yet** test `@Transactional` mechanics because no Spring application context or transaction manager is configured; the next section outlines testing transactions separately. Never treat a single passing test as proof that every SQL query or driver edge case is verified.

Production projects may use another Testcontainers version; **Testcontainers 2.x may change package/module names**, so pin versions and match imports to your actual dependency set rather than mixing 1.x and 2.x.

### 17.2. Testing Spring Transaction Manager Rollback

You can use `TransactionTemplate` to test transactions without booting an entire HTTP application. Using the same configured `DataSource`, instantiate `DataSourceTransactionManager` and `TransactionTemplate`, then execute two intentional SQL statements:

```java
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

TransactionTemplate tx = new TransactionTemplate(
    new DataSourceTransactionManager(dataSource)
);

// Fixture condition: row test_items(tenant_id, item_id=1, price=19.50) exists.
assertThrows(DuplicateKeyException.class, () ->
    tx.executeWithoutResult(status -> {
        named.update(
            """
            UPDATE test_items
            SET price = :newPrice
            WHERE tenant_id = :tenantId AND item_id = :itemId
            """,
            new MapSqlParameterSource()
                .addValue("tenantId", tenant)
                .addValue("itemId", 1L)
                .addValue("newPrice", new BigDecimal("99.00"))
        );

        // Duplicate-PK INSERT to force rollback of the UPDATE above.
        named.update(
            """
            INSERT INTO test_items (tenant_id, item_id, price)
            VALUES (:tenantId, :itemId, :newPrice)
            """,
            new MapSqlParameterSource()
                .addValue("tenantId", tenant)
                .addValue("itemId", 1L)
                .addValue("newPrice", new BigDecimal("99.00"))
        );
    })
);
```

After the exception, run `named.queryForObject(...)` **outside the failed transaction** and verify the price remains `19.50`. The snippet above is an addition inside an existing test method with `named`, `dataSource`, and `tenant` already defined, not a standalone compilable Java file.

For `@Transactional`, the test must initialize a Spring context and **invoke the service through the Spring proxy**. Never instantiate `new ReservationService(...)` manually expecting the annotation to trigger a transaction. Putting `@Transactional` on the integration test method itself can mask a service committing in the wrong scope; actively verify **data after the real transaction finishes**.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `:tenantId` in SQL while Map key is `tenantID` | Parameter name lookup fails | Standardize names and integration-test branches |
| `Map.of("x", null)` | Throws before SQL runs | Use `MapSqlParameterSource` and SQL types when needed |
| Writing `WHERE category_id = :nullValue` to match `NULL` | SQL `= NULL` is never true like `IS NULL` | Use SQL `IS NULL` or explicit optional conditions |
| Writing `ORDER BY :column` | Binds as value rather than identifier | Allowlist fixed SQL strings |
| Concatenating `:ids` into string `"1,2,3"` | Not a three-element collection | Bind a real `List<Long>`/collection |
| Not handling empty lists in `IN (:ids)` | SQL may be invalid | Return empty result or pick alternate SQL |
| Using `queryForObject()` for optional records | Missing row throws exception | Use `query()` + `Optional` or catch specific exception |
| Sharing one mutable `Map` across all requests | Tenant/parameter data leaks across calls | Allocate parameter sources per invocation |
| Omitting tenant predicate on `UPDATE`/`DELETE` | Risk modifying another tenant's data | Bind authorized tenant, add RLS/constraints as needed |
| Catching any `DataAccessException` and returning `null` | DB errors masked as “not found” | Separate error handling from empty results |
| Using `@Transactional` with self-invocation in same bean | Proxy may skip interceptor | Invoke via Spring-managed bean / proper transaction mechanism |
| Repository calling `commit()` inside `@Transactional` service | Breaks shared transaction | Let transaction manager own commit/rollback |
| Assuming `batchUpdate()` is automatically all-or-nothing | May commit partially without a transaction | Wrap in transaction and inspect update counts |
| Calling `KeyHolder.getKey()` without checking driver behavior | Missing or multiple keys | Test generated keys on real DBMS |
| Using `SELECT *` on card mappers | Transfers extra columns/LOBs and couples to schema | Project only needed columns |
| Relying on H2 to prove PostgreSQL syntax | SQLState/dialect/behavior may differ | Run integration tests on real PostgreSQL |

## 19. Practice Exercises

1. **Positional to named parameters:** rewrite a `JdbcTemplate.query()` with five `?` placeholders using `NamedParameterJdbcTemplate.query()` and `MapSqlParameterSource`. Reorder predicates and verify parameter binding remains unaffected.
2. **Project setup:** add the Spring JDBC starter and appropriate driver, configure `DataSource` via environment variables, and inject `NamedParameterJdbcTemplate` into a repository. Explain why it still uses real JDBC.
3. **Tenant-scoped CRUD:** create the `catalog_product` table and implement `listActive()`, `findBySku()`, and `rename()`. Verify Tenant A cannot read Tenant B's SKU when IDs or SKUs match.
4. **`NULL` and SQL types:** pass a null `category_id` using `MapSqlParameterSource.addValue(..., Types.BIGINT)`; compare matching `IS NULL` rows versus `= :categoryId`.
5. **`queryForObject()`:** query `COUNT(*)`, an existing ID, and a missing ID; record the exceptions or `Optional` results from each approach.
6. **Repeated names:** write `WHERE sku = :term OR name = :term`; bind `term` once and confirm both branches use the same value.
7. **Collections:** test `id IN (:ids)` with 3 IDs, a missing ID, and an empty list. Enforce a per-request ID cap and explain why it is needed.
8. **Generated keys:** use `KeyHolder` to insert a product; verify the ID returned by PostgreSQL without confusing it with the update count.
9. **Batching:** use `batchUpdate()` to update prices for 3 products where one ID is missing; interpret `0`, `1`, and `SUCCESS_NO_INFO`. Trigger unique/`CHECK` failures and verify transaction rollback.
10. **JavaBean binding:** use `BeanPropertySqlParameterSource` with `PriceChange` getters; intentionally change `:newPrice` to `:price` to observe missing-property behavior.
11. **Multi-repository transaction:** call `ReservationService.reserve()` inside a Spring context, cause a duplicate request ID on reservation insert, and confirm stock rolls back. Repeat by instantiating `new ReservationService(...)` manually to explain the proxy's role.
12. **SQL injection:** build a sort parameter with an allowlist (`nameAsc`/`priceAsc`); verify arbitrary input never concatenates into SQL. Pass a string containing single quotes in `:name` and verify parameter binding still works.
13. **Integration testing:** run real PostgreSQL in a container, test SQLState/constraints, collection expansion, generated keys, and transaction rollbacks. Never rely solely on mocks to conclude driver support.

### Pre-Production Checklist

- [ ] Correct `DataSource`/driver and transaction manager verified for `NamedParameterJdbcTemplate`.
- [ ] Repositories receive `NamedParameterJdbcTemplate` via DI rather than opening uncontrolled standalone connections.
- [ ] All input values are bound by name; no raw string concatenation of user data into SQL.
- [ ] Dynamic column/table/sort names come strictly from trusted allowlists/registries.
- [ ] `:parameter` names match keys/properties with no typos or shared mutable parameter sources.
- [ ] `NULL`, SQL types, UUIDs, `BigDecimal`, and empty results are tested.
- [ ] `IN (:ids)` handles empty lists and enforces element count limits.
- [ ] Queries project only needed columns/rows with pagination and deterministic ordering.
- [ ] `queryForObject()` is used only when the contract strictly requires one row.
- [ ] `update()` and `batchUpdate()` results are interpreted properly, without confusing update counts with generated keys.
- [ ] Multi-repository operations run inside properly scoped/proxied Spring transactions.
- [ ] `DataAccessException` is never swallowed; DB failures remain distinct from “record not found”.
- [ ] Tenant/authorization checks happen before querying; `:tenantId` never replaces authorization.
- [ ] Integration tests run on production-like DBMS/drivers, covering errors, rollbacks, and key concurrent access paths.
- [ ] SQL/exception logging is bounded and never leaks passwords or sensitive data.

**Completion criteria:** learners understand `NamedParameterJdbcTemplate` as a Spring JDBC utility translating named parameters into positional binds for `PreparedStatement`; can use `Map`, `MapSqlParameterSource`, and `BeanPropertySqlParameterSource`, read data with `RowMapper`, handle `queryForObject()`, `IN (:ids)`, CRUD, `KeyHolder`, and batching; coordinate repositories inside `@Transactional` properly, distinguish `DataAccessException` from absent data, apply allowlists for dynamic SQL, and verify behaviors via integration tests on a real database.
