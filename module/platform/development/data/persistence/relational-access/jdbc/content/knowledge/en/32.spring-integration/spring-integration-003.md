# Execution and Mapping with JdbcTemplate

## 1. The Problem `JdbcTemplate` Solves

With **plain JDBC**, reading a single product from a database requires acquiring a `Connection`, creating a `PreparedStatement`, binding parameters, running SQL, iterating over a `ResultSet`, mapping each column, and closing resources. If every DAO repeats those steps, infrastructure management code can grow longer than the actual query logic.

**`JdbcTemplate`** belongs to the **Spring JDBC** (`spring-jdbc`) module, reducing boilerplate while **still using real JDBC and SQL**. It takes a `DataSource`, executes statements on the appropriate connection, manages `Statement`/`ResultSet` lifecycles, and translates most JDBC errors into Spring's `DataAccessException` hierarchy.

```mermaid
flowchart TD
    A["Controller or Application Service"] --> B["ProductJdbcRepository"]
    B --> C["JdbcTemplate"]
    C --> D["DataSource / connection pool"]
    D --> E["JDBC driver"]
    E --> F["Relational Database"]
    C --> G["RowMapper / ResultSetExtractor"]
    G --> B
```

The developer remains responsible for **SQL, parameters, the data model, transaction strategy, performance, and authorization**. `JdbcTemplate` does not turn SQL into an ORM, does not auto-generate schemas, does not eliminate N+1 queries, and does not let you ignore resource limits.

Lesson goal: understand the core execution and mapping APIs of `JdbcTemplate`, build a usable JDBC repository in Spring, choose the right callback for each result shape, and coordinate safely with `@Transactional`.

## 2. Comparing Plain JDBC with `JdbcTemplate`

### Plain JDBC

```java
String sql = "SELECT name FROM catalog_products WHERE product_id = ?";

try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setLong(1, productId);

    try (ResultSet rs = ps.executeQuery()) {
        return rs.next() ? rs.getString("name") : null;
    }
}
```

This snippet sits inside a method declaring `throws SQLException` with `dataSource` and `productId` variables in scope. Plain JDBC is completely valid, yet every method must manage resources and checked exceptions.

### Using Spring JDBC

```java
String sql = "SELECT name FROM catalog_products WHERE product_id = ?";

List<String> names = jdbcTemplate.query(
        sql,
        (rs, rowNum) -> rs.getString("name"),
        productId);

return names.isEmpty() ? null : names.get(0);
```

In this example, `JdbcTemplate` handles creating, executing, and closing the required resources. The `RowMapper` callback focuses solely on turning **a single `ResultSet` row** into a Java value.

| Aspect | Plain JDBC | `JdbcTemplate` |
| --- | --- | --- |
| Acquiring connection | `dataSource.getConnection()` | Template uses `DataSource` and Spring mechanisms to acquire a connection |
| Preparing statement | Manual `prepareStatement` and `setXxx` | Parameter-binding overloads and `PreparedStatementSetter` callbacks |
| Iterating results | `while (rs.next())` | `RowMapper`, `ResultSetExtractor`, or `RowCallbackHandler` |
| Closing statement/result set | DAO-written `try-with-resources` | Template manages resources it creates |
| Error reporting | Checked `SQLException` | Unchecked `DataAccessException` translated from JDBC errors |
| Transactions | `setAutoCommit/commit/rollback` or external library | Coordinates with Spring's transaction manager |
| SQL authoring | By the developer | **Still by the developer** |

**Do not close `Connection` manually inside callbacks** provided by `JdbcTemplate`; doing so can break a Spring-managed transaction.

## 3. Setting Up the Spring JDBC Environment

Examples in this lesson assume **Java 17+**, Spring Framework 6 / Spring Boot 3.x, PostgreSQL, and a valid `DataSource`. The `JdbcTemplate` APIs used are standard Spring JDBC APIs; when using another version, verify compatible dependencies and drivers.

With Maven and Spring Boot dependency management, declare these dependencies in `pom.xml` (excerpt, not the full file):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-jdbc` provides base configuration for Spring JDBC and typically integrates a connection pool. `spring-boot-starter-data-jdbc` is a different module providing Spring Data JDBC repository/aggregate mapping; it is **not required** to use `JdbcTemplate`.

Example `application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 8
      connection-timeout: 3000
```

The application supplies the corresponding environment variables, such as a URL like `jdbc:postgresql://db-host:5432/demo`; never place real passwords in source code or documentation.

When auto-configuration is active and no overriding bean exists, Spring Boot can supply `DataSource`, `JdbcTemplate`, and an appropriate transaction manager. When using Spring Framework without Boot, register `JdbcTemplate` manually:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class JdbcConfiguration {
    @Bean
    JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }
}
```

`JdbcTemplate` is normally configured once and reused via dependency injection. Once configured, it is designed to be thread-safe for concurrent calls across threads; **individual `ResultSet`, `Statement`, and `Connection` instances must still not be shared arbitrarily across threads**.

## 4. Sample Data: Products and Stock Reservation History

To provide a self-contained example, we use two PostgreSQL tables. The products table has an auto-generated primary key; `stock_reservations` tracks reserved quantities for a product:

```sql
CREATE TABLE catalog_products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(18, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE stock_reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES catalog_products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX idx_reservations_product_id
    ON stock_reservations(product_id, reservation_id);

INSERT INTO catalog_products (sku, name, price, stock)
VALUES
    ('KB-001', 'Mechanical Keyboard', 650.00, 15),
    ('MS-002', 'Wireless Mouse', 240.00, 40);
```

This schema serves the lesson; in real applications, manage schemas via migrations rather than creating tables on every incoming request. `price` is declared as `NUMERIC(18, 2)`, so the Java side uses `BigDecimal` rather than `double`.

Define the data object as a Java record:

```java
import java.math.BigDecimal;

public record Product(
        long id,
        String sku,
        String name,
        BigDecimal price,
        int stock) {}
```

Here `Product` is a simple immutable projection/DTO, not an ORM entity automatically tracked for changes. Calling `new Product(...)` does not automatically insert or update rows in the database.

## 5. `RowMapper`: Mapping Each Row to a Java Object

`RowMapper<T>` is a callback that receives a `ResultSet` **already positioned at the row to map** and the row index `rowNum`; it returns a value of type `T`. `JdbcTemplate` handles calling `rs.next()` when using `query(..., RowMapper)` methods.

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import org.springframework.jdbc.core.RowMapper;

public final class ProductRowMapper implements RowMapper<Product> {
    @Override
    public Product mapRow(ResultSet rs, int rowNum)
            throws SQLException {
        return new Product(
                rs.getLong("product_id"),
                rs.getString("sku"),
                rs.getString("name"),
                rs.getBigDecimal("price"),
                rs.getInt("stock"));
    }
}
```

Because the schema guarantees `price` and `stock` are non-`NULL`, calling `getBigDecimal`/`getInt` directly is appropriate. If a numeric column **can be NULL**, `getInt` returns `0` for SQL `NULL`; you must call `rs.wasNull()` immediately after the getter or use an appropriate object getter.

You can also write the mapper as a lambda:

```java
RowMapper<Product> mapper = (rs, rowNum) -> new Product(
        rs.getLong("product_id"),
        rs.getString("sku"),
        rs.getString("name"),
        rs.getBigDecimal("price"),
        rs.getInt("stock"));
```

Both styles are valid. Extract a reusable class or constant when multiple SQL statements select the same set of columns; for a single-use projection, a concise lambda can be clearer.

**Never call `rs.next()` inside `mapRow`.** If the mapper advances the cursor itself, it can skip rows or break the loop controlled by `JdbcTemplate`. Likewise, do not open extra sub-queries inside `mapRow` to fetch related data per record; that creates **N+1 queries**.

## 6. Executing `SELECT`: `query` and `queryForObject`

Common overloads:

| API | When to Use | Behavior |
| --- | --- | --- |
| `query(sql, rowMapper, args...)` | 0 to many rows | Returns `List<T>`, possibly empty |
| `queryForObject(sql, rowMapper, args...)` | Expecting **exactly one row** | No rows: throws result-size error; more than one: also throws |
| `queryForObject(sql, requiredType, args...)` | One column / one row like `COUNT(*)` | Returns simple typed value if conversion is compatible |
| `queryForList(sql, requiredType, args...)` | Single-column list | Returns `List<T>` across rows |
| `queryForList(sql, args...)` | Multiple dynamic columns | Returns `List<Map<String,Object>>` |

### 6.1. A Single Object That Might Be Absent

`queryForObject` does **not** return `Optional.empty()` automatically when SQL yields no rows. Example:

```java
import java.util.Optional;
import org.springframework.dao.EmptyResultDataAccessException;

public Optional<Product> findById(long id) {
    String sql = """
            SELECT product_id, sku, name, price, stock
            FROM catalog_products
            WHERE product_id = ?
            """;

    try {
        return Optional.ofNullable(
                jdbcTemplate.queryForObject(
                        sql, PRODUCT_MAPPER, id));
    } catch (EmptyResultDataAccessException notFound) {
        return Optional.empty();
    }
}
```

In this snippet, `jdbcTemplate` and `PRODUCT_MAPPER` are fields from the repository in section 7. `Optional.ofNullable` handles cases where the mapper returns `null`, though with the `Product` mapper here a valid row always returns a non-`null` object.

If the query returns **more than one row**, `queryForObject` throws `IncorrectResultSizeDataAccessException`; **do not** catch broadly and turn everything into “not found”. Querying by the primary key `product_id` guarantees at most one row per schema.

Another option is calling `query(..., mapper, id)` and taking the first element if the list is non-empty; this works when you want a list, though consider whether you want to detect unexpectedly multiple rows.

### 6.2. Paginated Lists

```java
public List<Product> findNextPage(long lastSeenId, int pageSize) {
    if (lastSeenId < 0 || pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page parameters");
    }

    String sql = """
            SELECT product_id, sku, name, price, stock
            FROM catalog_products
            WHERE product_id > ?
            ORDER BY product_id
            LIMIT ?
            """;

    return jdbcTemplate.query(
            sql, PRODUCT_MAPPER, lastSeenId, pageSize);
}
```

`query` returns a `List<Product>`; for an empty page, the result is an empty list, **not** an `EmptyResultDataAccessException`. Using an ordered key avoids deep `OFFSET` pagination, though remember concurrent changes do not automatically create an immutable snapshot across separate requests.

### 6.3. Scalar Values

```java
Long count = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM catalog_products", Long.class);

BigDecimal maxPrice = jdbcTemplate.queryForObject(
        "SELECT MAX(price) FROM catalog_products",
        BigDecimal.class);
```

`COUNT(*)` returns one row and typically `0` when the table is empty. `MAX(price)` also returns one row, yet **the column value may be SQL `NULL`** when no products exist; in that case `maxPrice` may be `null`. This differs from the entire query returning zero rows.

## 7. A Complete Repository Using `JdbcTemplate`

The following repository combines single-row reads, list reads, conditional updates, record insertion, and retrieving DBMS-generated keys. It depends solely on `JdbcTemplate` rather than managing `Connection` directly.

```java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.util.List;
import java.util.Optional;

import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

@Repository
public class ProductJdbcRepository {
    private static final RowMapper<Product> PRODUCT_MAPPER =
            (rs, rowNum) -> new Product(
                    rs.getLong("product_id"),
                    rs.getString("sku"),
                    rs.getString("name"),
                    rs.getBigDecimal("price"),
                    rs.getInt("stock"));

    private final JdbcTemplate jdbc;

    public ProductJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<Product> findById(long id) {
        String sql = """
                SELECT product_id, sku, name, price, stock
                FROM catalog_products
                WHERE product_id = ?
                """;

        try {
            return Optional.ofNullable(
                    jdbc.queryForObject(sql, PRODUCT_MAPPER, id));
        } catch (EmptyResultDataAccessException ignored) {
            return Optional.empty();
        }
    }

    public List<Product> findNextPage(long lastSeenId, int pageSize) {
        if (lastSeenId < 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "Invalid page parameters");
        }

        String sql = """
                SELECT product_id, sku, name, price, stock
                FROM catalog_products
                WHERE product_id > ?
                ORDER BY product_id
                LIMIT ?
                """;

        return jdbc.query(sql, PRODUCT_MAPPER, lastSeenId, pageSize);
    }

    public long insert(
            String sku, String name, BigDecimal price, int stock) {
        if (sku == null || sku.isBlank()
                || name == null || name.isBlank()
                || price == null || price.signum() < 0
                || stock < 0) {
            throw new IllegalArgumentException(
                    "Invalid product details");
        }

        String sql = """
                INSERT INTO catalog_products
                    (sku, name, price, stock)
                VALUES (?, ?, ?, ?)
                """;

        KeyHolder keys = new GeneratedKeyHolder();
        int changed = jdbc.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(
                    sql, new String[] {"product_id"});
            ps.setString(1, sku);
            ps.setString(2, name);
            ps.setBigDecimal(3, price);
            ps.setInt(4, stock);
            return ps;
        }, keys);

        if (changed != 1) {
            throw new IllegalStateException(
                    "INSERT did not create exactly one product");
        }
        Number key = keys.getKey();
        if (key == null) {
            throw new IllegalStateException(
                    "Driver did not return product_id key");
        }
        return key.longValue();
    }

    public boolean reserveStock(long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        String sql = """
                UPDATE catalog_products
                SET stock = stock - ?
                WHERE product_id = ?
                  AND stock >= ?
                """;

        return jdbc.update(
                sql, quantity, productId, quantity) == 1;
    }

    public void recordReservation(long productId, int quantity) {
        String sql = """
                INSERT INTO stock_reservations
                    (product_id, quantity)
                VALUES (?, ?)
                """;
        int changed = jdbc.update(sql, productId, quantity);
        if (changed != 1) {
            throw new IllegalStateException(
                    "Failed to record a reservation row");
        }
    }
}
```

Example using the repository via Spring dependency injection:

```java
long id = products.insert(
        "HP-003", "Headphones", new BigDecimal("399.00"), 20);

Optional<Product> product = products.findById(id);
List<Product> page = products.findNextPage(0L, 20);
```

Here `products` is a `ProductJdbcRepository` bean injected into a proper service/controller, not a global variable. Code snippets in this lesson should be placed inside appropriate class/method structures when integrated into an application.

### What Happens Underneath `insert(...)`?

`jdbc.update(PreparedStatementCreator, KeyHolder)` receives a callback that creates a `PreparedStatement`; the callback may use the `Connection` allocated by the template or bound to the active transaction. Parameters are still set via `setString`, `setBigDecimal`, and `setInt`—**never concatenated into SQL**.

With PostgreSQL and a compatible driver, `prepareStatement(sql, new String[] {"product_id"})` requests returning **the generated key column**. `GeneratedKeyHolder.getKey()` works when expecting **one row and one key column**. Drivers and DBMSs vary in generated-key support; if keys are not returned properly, verify the dialect, driver, column name, and SQL contract rather than guessing the key with `MAX(id)`.

### What Does `update(...)` Return?

`jdbc.update(sql, args...)` returns the **affected row count** per the JDBC contract:

- `1` for an `UPDATE` by primary key typically indicates one row was updated.
- `0` may mean no row was found or the `stock >= ?` condition was not satisfied.
- Exceptions are the channel for SQL failures, distinct from a valid zero-row result.

In `reserveStock`, the `stock >= quantity` condition sits **directly inside the SQL statement** to avoid check-in-Java-then-update race conditions under concurrency. The business service still decides what to do when `false` is returned.

## 8. Choosing the Right Result-Mapping Callback

`JdbcTemplate` offers several `ResultSet` processing mechanisms; they are not interchangeable:

| Callback | Input Object | Output | When to Choose |
| --- | --- | --- | --- |
| `RowMapper<T>` | Current row of `ResultSet` | One object `T` | Product lists, single-row DTOs/records |
| `ResultSetExtractor<T>` | Entire `ResultSet` not yet iterated by application | Any single result `T` | Aggregating multiple rows into an aggregate or hierarchy |
| `RowCallbackHandler` | Current row | No direct return value | Per-row processing, statistics, callback streaming |
| `PreparedStatementSetter` | `PreparedStatement` | No mapped value | Binding many parameters, customizing statement |
| `PreparedStatementCreator` | `Connection` | `PreparedStatement` | Creating specialized statements, e.g., requesting generated keys |

### 8.1. `ResultSetExtractor`: One Product with Multiple Reservations

If you use a `LEFT JOIN` to read a product along with its reservation records, a product with multiple reservations appears across **multiple SQL rows**. A standalone `RowMapper<Product>` per row would instantiate duplicate `Product` objects.

Define the aggregated result:

```java
import java.util.List;

public record Reservation(long id, int quantity) {}

public record ProductWithReservations(
        Product product, List<Reservation> reservations) {}
```

You can add the following method to `ProductJdbcRepository` (adding `import java.util.ArrayList;` and `import org.springframework.jdbc.core.ResultSetExtractor;`):

```java
public Optional<ProductWithReservations> findWithReservations(long id) {
    String sql = """
            SELECT
                p.product_id, p.sku, p.name, p.price, p.stock,
                r.reservation_id, r.quantity
            FROM catalog_products p
            LEFT JOIN stock_reservations r
                ON r.product_id = p.product_id
            WHERE p.product_id = ?
            ORDER BY r.reservation_id
            """;

    ResultSetExtractor<ProductWithReservations> extractor = rs -> {
        Product product = null;
        List<Reservation> reservations = new ArrayList<>();

        while (rs.next()) {
            if (product == null) {
                product = PRODUCT_MAPPER.mapRow(rs, 0);
            }

            long reservationId = rs.getLong("reservation_id");
            if (!rs.wasNull()) {
                reservations.add(new Reservation(
                        reservationId, rs.getInt("quantity")));
            }
        }

        return product == null
                ? null
                : new ProductWithReservations(
                        product, List.copyOf(reservations));
    };

    return Optional.ofNullable(jdbc.query(sql, extractor, id));
}
```

Key points:

1. With `ResultSetExtractor`, **the callback itself calls `rs.next()`** and iterates through the entire result set. This differs from `RowMapper`.
2. `LEFT JOIN` still returns the product row when there are no reservations; `reservation_id` will be SQL `NULL`. Since `getLong` returns `0` for SQL `NULL`, you must call `wasNull()` **immediately after** that getter.
3. If the product does not exist, there are zero rows; the extractor returns `null`, which the repository turns into `Optional.empty()`.
4. `List.copyOf(...)` creates an immutable list for callers, preventing accidental mutation of mapped data.
5. For a product with very many reservations, the `List` can still consume significant memory. Cap sizes or paginate child records as needed.

### 8.2. `RowCallbackHandler`: Processing Row by Row

`RowCallbackHandler` fits when you only need to compute statistics or process each row without **building a `List<Product>`**:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.jdbc.core.RowCallbackHandler;

AtomicLong count = new AtomicLong();

RowCallbackHandler handler = rs -> {
    // The template has positioned ResultSet at the current row.
    count.incrementAndGet();
    // Can read rs.getLong("product_id") if needed.
};

jdbcTemplate.query(
        "SELECT product_id FROM catalog_products",
        handler);

System.out.println("Rows processed: " + count.get());
```

Do not call `rs.next()` inside `processRow` of `RowCallbackHandler` because `JdbcTemplate` controls cursor iteration. `AtomicLong` here merely holds a mutable counter for the lambda/callback; **it does not mean you should share this callback across concurrent requests**.

A row-by-row callback does not guarantee the driver streams from the server in constant memory: the driver may buffer the entire result set depending on `fetchSize`, transaction mode, and configuration. If scanning millions of rows, limit total rows/duration, measure memory, close resources, and avoid slow non-DB work inside the callback.

## 9. `queryForList` and Automatic Mappers: Use in the Right Situations

`queryForList` is handy for few columns or dynamic shapes:

```java
List<String> skus = jdbcTemplate.queryForList(
        "SELECT sku FROM catalog_products ORDER BY sku",
        String.class);

List<java.util.Map<String, Object>> rows =
        jdbcTemplate.queryForList(
                "SELECT sku, stock FROM catalog_products WHERE stock < ?",
                10);
```

In the second example, `Map` keys usually follow the column names/labels returned by the driver. This is convenient for small reports or prototypes, but carries downsides: runtime casting, typo-prone keys, and lack of an explicit type contract.

Spring offers `BeanPropertyRowMapper` to map columns into JavaBean setters/fields, as well as mappers for classes/records with appropriate constructors in supported Spring versions. However:

- Automatic mappers depend on column/property naming conventions and class instantiation rules.
- `snake_case` can map to `camelCase` in some cases, yet should not be treated as a universal auto-inference contract for every name.
- Schemas with nullable columns, complex SQL aliases, value objects, or specialized date/time types may require explicit mapping.
- For domain objects with invariants or multi-table joins, a hand-written `RowMapper` is usually clearer and easier to test.

**`JdbcTemplate` does not track objects like JPA.** After mapping into a `Product`, mutating a field on the Java object does not automatically generate an `UPDATE`; you must explicitly call a write method.

## 10. Batch DML with `batchUpdate`

When updating prices for many products, calling `jdbc.update(...)` individually per row can cause many SQL round-trips. `batchUpdate` groups multiple bindings of the same SQL into a JDBC batch:

```java
import java.math.BigDecimal;
import java.util.List;

public record PriceChange(long productId, BigDecimal newPrice) {}

// Place inside an appropriate repository/service with jdbcTemplate available.
List<PriceChange> changes = List.of(
        new PriceChange(1L, new BigDecimal("699.00")),
        new PriceChange(2L, new BigDecimal("259.00")));

int[][] updateCounts = jdbcTemplate.batchUpdate(
        "UPDATE catalog_products SET price = ? WHERE product_id = ?",
        changes,
        100,
        (ps, change) -> {
            ps.setBigDecimal(1, change.newPrice());
            ps.setLong(2, change.productId());
        });
```

This overload returns `int[][]`: each inner array contains update counts for one batch chunk. Depending on the driver, an element may be `Statement.SUCCESS_NO_INFO` if the DBMS/driver does not report exact row counts; you cannot always assume **every element must equal 1**.

**Batching does not guarantee business-level atomicity.** If one statement in a batch fails, earlier statements may already have succeeded depending on auto-commit settings and DBMS behavior. If “all or nothing” is required, place the batch inside an explicit Spring transaction, check errors, and enforce a rollback policy.

Do not confuse `batchUpdate` with combining multiple `SELECT`s into one query. When loading multiple related records, design a `JOIN`, `WHERE id IN (...)`, or SQL aggregation to avoid N+1 queries.

## 11. Transactions: `@Transactional` with `JdbcTemplate`

`JdbcTemplate` integrates with Spring's transaction manager. When a service method is properly annotated with `@Transactional`, repository calls sharing **the same `DataSource`** inside the transaction participate in the Spring-managed JDBC connection. You do not manually call `setAutoCommit(false)`, `commit()`, or `rollback()` inside every repository.

Example: you need to **both deduct stock and record a reservation**. If either step fails, both must roll back:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final ProductJdbcRepository products;

    public InventoryService(ProductJdbcRepository products) {
        this.products = products;
    }

    @Transactional
    public void reserve(long productId, int quantity) {
        if (productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid product or quantity");
        }

        if (!products.reserveStock(productId, quantity)) {
            throw new IllegalStateException(
                    "Product not found or insufficient stock");
        }

        products.recordReservation(productId, quantity);
        // Spring transaction manager commits when method succeeds.
    }
}
```

When `recordReservation(...)` throws `DataAccessException` (unchecked), the transaction is marked for rollback under default configuration. If `reserveStock` affects zero rows, `IllegalStateException` also triggers a rollback under the default rule for runtime exceptions.

| Scenario | Expected Outcome |
| --- | --- |
| Sufficient stock and reservation insert succeeds | Both SQL statements commit |
| Insufficient stock, `UPDATE` returns 0 | Service throws error, no reservation written |
| `UPDATE` deducted stock but reservation `INSERT` fails | Entire transaction rolls back, stock deduction is not kept |
| Two concurrent requests reserve simultaneously | `stock >= ?` condition guards atomic update in DBMS |

### Conditions for `@Transactional` to Work Properly

1. The application must have an **appropriate transaction manager**, such as `JdbcTransactionManager` or `DataSourceTransactionManager` for a JDBC `DataSource`.
2. When Spring manages transactions via proxies, the call must **pass through the Spring proxy**; a method inside the same bean calling `this.reserve(...)` will not trigger the transaction interceptor in standard proxy mode. If Spring uses subclass-based proxies, `final` classes or `final` methods also cannot be overridden like ordinary methods; therefore, the service class in the example is not declared `final`.
3. Repositories must use **the same data source and transaction manager** for the use case; calling `DriverManager.getConnection()` elsewhere will generally leave that connection outside the Spring transaction.
4. By default, Spring rolls back on `RuntimeException` and `Error`. For checked exceptions, configure `rollbackFor` when business logic requires it; do not assume every exception triggers rollback.
5. Never swallow `DataAccessException` and return normally if the transaction must roll back. When catching an exception to handle it, explicitly decide whether to mark rollback-only or rethrow.
6. `@Transactional(readOnly = true)` is generally an **optimization hint** for read operations, not a security barrier replacing DB permissions.

**Ambiguous commit situation:** if connectivity drops right at commit time, the application may not know whether the DBMS committed or not. `@Transactional` does not automatically make a write operation idempotent. For retryable operations (orders, payments), maintain an idempotency key and reconcile state against the primary DB before repeating side effects.

## 12. Error Handling: The `DataAccessException` Hierarchy

In plain JDBC, application code typically catches `SQLException` and inspects `SQLState`/vendor codes. `JdbcTemplate` performs **exception translation** into subclasses of `org.springframework.dao.DataAccessException`, freeing the service layer from direct coupling to every driver variation.

| Common Spring Exception | Typical Meaning |
| --- | --- |
| `EmptyResultDataAccessException` | Query expected one row but returned none |
| `IncorrectResultSizeDataAccessException` | Row count did not match expectation |
| `DuplicateKeyException` | Duplicate key constraint (when recognized by translator) |
| `DataIntegrityViolationException` | Data constraint violation such as FK/CHECK/NOT NULL |
| `BadSqlGrammarException` | SQL syntax error or invalid query structure |
| `QueryTimeoutException` | Query timed out when recognized by translator |
| `CannotGetJdbcConnectionException` | Unable to acquire a JDBC connection |
| `DataAccessResourceFailureException` | Data access resource failure |

Not every driver translates to **the exact same subclass** for a specific failure. Depending on the DBMS, `SQLState`, and translator, a more general `DataAccessException` subclass may be thrown.

Example of controlled business handling:

```java
import org.springframework.dao.DuplicateKeyException;

try {
    long productId = products.insert(
            sku, name, price, initialStock);
    return productId;
} catch (DuplicateKeyException conflict) {
    // Service example: SKU already exists.
    throw new IllegalArgumentException(
            "SKU is already in use", conflict);
}
```

This snippet assumes it sits inside a method returning `long` with valid input variables. Only convert `DuplicateKeyException` into a duplicate-SKU error when **you know the relevant constraint** or the query contract guarantees it; an SQL statement touching multiple unique constraints might fail on a different constraint.

In production, log the operation name and `SQLState`/vendor code from the cause when needed, but **never log passwords, tokens, or sensitive parameter values directly**. Do not catch every `DataAccessException` and retry blindly—syntax errors and permanent constraint violations are not fixed by retries.

## 13. Controlling Performance and Security When Using the Template

`JdbcTemplate` reduces boilerplate, yet does not automatically optimize SQL:

| Risk | Mitigation |
| --- | --- |
| SQL injection via input | Use `?` and parameter binding; dynamic table/column names must be allowlisted |
| Unbounded list queries | Use `WHERE`/`LIMIT` and keyset pagination; reject oversized `pageSize` |
| `RowMapper` running sub-queries per row | Avoid N+1 via `JOIN`, batch fetching, or SQL aggregation |
| Large datasets in one `List` | Consider `RowCallbackHandler`, streaming, pagination, or total row limits |
| Unnecessary CLOB/BLOB columns | Select only columns needed for the feature; stream LOBs when appropriate |
| Slow queries/locks | Set query timeouts, inspect indexes and query plans, monitor lock waits |
| Connection abuse | Configure bounded pools, keep transactions short, avoid slow HTTP calls inside transactions |
| Cross-tenant access | Obtain tenant ID from authenticated context, filter in SQL, and consider DBMS RLS |

You can configure `JdbcTemplate` to set defaults on created statements:

```java
// Set during bean configuration, not mutated continuously per request.
jdbcTemplate.setQueryTimeout(5);  // Seconds.
jdbcTemplate.setFetchSize(100);    // Hint for rows per fetch round-trip.
jdbcTemplate.setMaxRows(1000);     // Limit results via JDBC.
```

These properties can be useful for a reporting-oriented template, but do not apply a global `maxRows=1000` to every DAO if some queries legitimately need more rows. Configure separate templates or use appropriate callbacks/statements per use case.

`fetchSize` is **not a maximum row limit**; drivers may ignore streaming hints. `setQueryTimeout` is also neither an absolute deadline for an entire HTTP request nor a guarantee of transaction rollback. Monitor timeouts and test on the deployed driver/DBMS.

### `NamedParameterJdbcTemplate` for Many Parameters or ID Lists

`JdbcTemplate` uses positional `?` placeholders. If a query has many parameters or a dynamic `IN` clause, `NamedParameterJdbcTemplate` can improve readability:

```java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

NamedParameterJdbcTemplate named =
        new NamedParameterJdbcTemplate(jdbcTemplate);

List<Long> ids = List.of(1L, 2L, 3L);
List<Product> found = named.query(
        """
        SELECT product_id, sku, name, price, stock
        FROM catalog_products
        WHERE product_id IN (:ids)
        ORDER BY product_id
        """,
        Map.of("ids", ids),
        PRODUCT_MAPPER);
```

`PRODUCT_MAPPER` above refers to the repository mapper from section 7; this illustrative snippet should sit inside a class with access to that constant. `NamedParameterJdbcTemplate` **expands value lists** into appropriate placeholders as supported by the API—it does not turn `:ids` into arbitrary column names or raw SQL.

For empty lists, handle them upfront rather than generating `IN ()`. For huge lists, cap bind parameter counts and consider chunking, temporary tables, or DBMS-specific SQL. `NamedParameterJdbcTemplate` is a **complementary** tool, not mandatory for lessons using `JdbcTemplate`.

## 14. Testing Repositories and Services

### 14.1. Unit Testing `RowMapper`

An explicit mapper can be tested with a fake `ResultSet`, though real-DBMS integration tests should be preferred for `NUMERIC` conversions, timestamps, `NULL`s, and column names. For DAOs, mocking the entire `ResultSet`/`PreparedStatement` chain creates brittle boilerplate; repository tests against a test DB are more valuable.

### 14.2. Integration Testing with Spring JDBC

You can use `@JdbcTest` in Spring Boot to spin up a test slice providing `DataSource`, `JdbcTemplate`, and related components; to test your own repository class, you typically add `@Import(ProductJdbcRepository.class)` or register the bean in the test context.

An outline:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;

@JdbcTest
@Import(ProductJdbcRepository.class)
class ProductJdbcRepositoryTest {
    @Autowired ProductJdbcRepository repository;

    @Test
    void insertThenFind() {
        long id = repository.insert(
                "TEST-001", "Test Product",
                new java.math.BigDecimal("12.50"), 3);

        Product found = repository.findById(id).orElseThrow();
        assertThat(found.sku()).isEqualTo("TEST-001");
        assertThat(found.price())
                .isEqualByComparingTo("12.50");
    }
}
```

This test assumes **the schema has already been created** in the test database via migrations or SQL test setup, with AssertJ and matching test dependencies on the classpath. When using PostgreSQL instead of an embedded database, configure a suitable test `DataSource`, such as with Testcontainers; `@JdbcTest` may auto-configure an embedded database if available on the classpath.

`@JdbcTest` normally runs each test inside a transaction and rolls back afterward, but this **does not replace testing real commits**, connection errors during `commit()`, or isolation/concurrency behavior. Key test cases for this example:

| Case | Expectation |
| --- | --- |
| `findById` missing | Returns `Optional.empty()` |
| `queryForObject` single row | Returns `Product` with exact `BigDecimal` |
| `queryForObject` on empty query | `EmptyResultDataAccessException` unless wrapped as `Optional` by repository |
| `insert` | Generates `product_id` key and can be read back |
| Duplicate SKU | SQL constraint rejects it; translator surfaces appropriate error |
| Reserve sufficient stock | Updates one row, reservation recorded |
| Reserve exceeding stock | Stock never goes negative, service throws error |
| Reservation INSERT fails after UPDATE | `@Transactional` rolls back stock deduction |
| Two concurrent reservation requests | Stock never drops below 0 or exceeds actual inventory |
| Product with zero reservations | `ResultSetExtractor` returns `reservations=[]` |
| Batch updating multiple prices | Appropriate counts, mid-batch failure handled |
| Large dataset | Page size, SQL statement count, and memory stay within expectations |

## 15. Common Design Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| `RowMapper` calls `rs.next()` itself | Skips or misreads rows | Template drives cursor; mapper reads current row only |
| Using `queryForObject` where 0 or N rows are possible and ignoring errors | Exceptions or masked corrupt data | Choose `query` or handle `EmptyResultDataAccessException` semantically |
| Using `getInt` on nullable columns without `wasNull` | Confuses SQL NULL with 0 | Use object getters or check `wasNull` |
| Concatenating user input into SQL | SQL injection and syntax errors | Use `?`, named parameters, and identifier allowlists |
| Each DAO creates `new JdbcTemplate(new DataSource...)` | Duplicate pools/connections, hard transaction management | Inject a single Spring-owned `DataSource`/template |
| Calling `commit()` manually on connection inside callback | Breaks Spring transaction | Let the transaction manager own commit/rollback |
| `@Transactional` on self-invoked method in same bean | Bypasses proxy in default configuration | Call through a proper Spring bean or redesign service |
| Catching `DataAccessException` and returning success | Transaction may commit incomplete data | Throw error or mark rollback-only as needed |
| `RowMapper` running extra query per row | N+1 queries and excess round-trips | `JOIN`, batch fetch, or `ResultSetExtractor` |
| Using `queryForList` Map for core domain models | Runtime casting, loses strict type contract | Dedicated `RowMapper<Product>` / DTO |
| Assuming `batchUpdate` is automatically a transaction | May commit partial batches | `@Transactional` at the service layer |
| Calling `getKey()` when driver returns multiple key columns | Fails to resolve a single `Number` | Specify key column explicitly or read key list per contract |

## 16. `JdbcTemplate` Adoption Checklist

Before shipping a Spring JDBC DAO/Repository:

1. **Configure `DataSource` and driver properly**, use a bounded connection pool, and avoid embedding secrets in code.
2. **Inject Spring-managed `JdbcTemplate`**; do not repeat open/close connection code per query.
3. **Pick the API matching result cardinality:** `query` for lists, `queryForObject` for strictly one row, `update` for DML.
4. **Use `RowMapper` properly** and check SQL `NULL`, `BigDecimal`, temporal values, and data types.
5. **Use `ResultSetExtractor`** when one business result spans multiple SQL rows; consider `RowCallbackHandler` for row-by-row processing.
6. **Parameterize all SQL values**, and never use user input as dynamic identifiers without allowlisting.
7. **Bound returned rows and columns**, paginate, index appropriately, and avoid N+1 queries.
8. **Check `update()` affected row counts**, retrieve generated keys according to driver support, and wrap batch DML in transactions when required.
9. **Place transactions at the service layer** with `@Transactional` and the right transaction manager; understand proxy and rollback rules.
10. **Separate infrastructure errors from business errors**, and never blindly retry when commit outcomes are unknown.
11. **Test mapping, SQL, and transactions on the real DBMS**, especially numeric types, empty data, concurrency, and batch failures.

**Takeaway:** `JdbcTemplate` is a SQL execution support layer **built on JDBC**, not an ORM. `query` pairs with `RowMapper` to turn each row into a DTO/record, `ResultSetExtractor` aggregates multiple rows, `RowCallbackHandler` processes rows sequentially, and `update` and `batchUpdate` handle writes. It manages JDBC resources and translates `SQLException`, while **the service layer remains responsible for transaction boundaries and business rules**. Using the right APIs, parameterizing SQL, and testing with real drivers keeps Spring code concise while preserving correctness, performance, and access security.
