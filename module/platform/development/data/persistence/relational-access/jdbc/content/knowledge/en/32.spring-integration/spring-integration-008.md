# Translating SQLException into Spring's Data Access Exception Hierarchy

In plain JDBC, most database access errors are reported via the checked exception **`java.sql.SQLException`**. When writing a DAO, the application must decide: propagate this exception directly to the service, inspect `SQLState`/DBMS error codes manually, or convert it into a more consistent error representation? If every DAO parses driver-specific message strings on its own, code becomes brittle and switching databases easily introduces bugs.

**Spring JDBC** addresses part of this problem with **exception translation**: converting `SQLException`s from JDBC operations into exceptions belonging to the **`org.springframework.dao.DataAccessException`** hierarchy. Callers can then handle error categories such as constraint violations, SQL syntax mistakes, lost connections, lock conflicts, or timeouts without knowing every vendor-specific code of PostgreSQL, MySQL, SQL Server, or Oracle.

This lesson belongs to the **Spring Integration** chapter of the **JDBC** module. We will explore the relationship between `SQLException` and `DataAccessException`; how `JdbcTemplate`, `NamedParameterJdbcTemplate`, and `SQLExceptionTranslator` work; how to set `@Transactional` boundaries; and how to handle and test exceptions without masking real failures.

> **Core principle:** Spring helps **classify and propagate errors** through a consistent API, yet **does not fix invalid SQL, does not roll back transactions if transaction management is unconfigured, and does not guarantee a given driver error code always maps to the exact same subclass**. Always verify behavior against your actual DBMS and driver.

## 1. The Problem with SQLException in Plain JDBC

Suppose the database has a product table:

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
```

When inserting a `sku` that already exists, the DBMS rejects the operation due to the `UNIQUE` constraint. In plain JDBC, you might receive `SQLIntegrityConstraintViolationException` or another `SQLException` carrying a `SQLState` or vendor error code, depending on the driver and scenario.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class RawProductDao {
    private final DataSource dataSource;

    public RawProductDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, String sku, String name)
            throws SQLException {
        String sql = "INSERT INTO product "
                + "(product_id, sku, display_name, unit_price, stock) "
                + "VALUES (?, ?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, sku);
            ps.setString(3, name);
            ps.setBigDecimal(4, new java.math.BigDecimal("0.00"));
            ps.setInt(5, 0);

            ps.executeUpdate();
        }
    }
}
```

Callers can inspect:

```java
try {
    rawDao.insert(101L, "BOOK-A", "JDBC Book");
} catch (SQLException ex) {
    System.out.println("SQLState: " + ex.getSQLState());
    System.out.println("Vendor code: " + ex.getErrorCode());
    throw ex;
}
```

These attributes help diagnostics, yet **are not a stable business contract** across all DBMSs. The same `UNIQUE` violation can have different vendor codes; the same `SQLState` class `23` covers several integrity violations, not exclusively duplicate keys.

**Never** infer errors by searching substrings like `"duplicate"`, `"unique"`, or index names inside `ex.getMessage()`. Messages change across drivers, versions, locales, and DBMS formatting.

## 2. What Is DataAccessException?

`DataAccessException` is the **base class** of Spring's data access exception hierarchy. It is a **runtime exception** (*unchecked exception*), not requiring `throws` declarations in Java method signatures.

Subclasses describe common error categories:

| Spring Group / Class | Example Situation | Notes |
|---|---|---|
| `DataIntegrityViolationException` | `UNIQUE`, `FOREIGN KEY`, `CHECK`, or `NOT NULL` violation | Relatively broad group; membership does not guarantee a duplicate key |
| `DuplicateKeyException` | Primary key or unique constraint collision **when recognized by translator** | A subclass of `DataIntegrityViolationException` |
| `BadSqlGrammarException` | Invalid SQL syntax or missing/invalid SQL object per Spring classification | May cover bad SQL object references, not just missing commas |
| `DataAccessResourceFailureException` | Data access resource unavailable | Root cause may be DBMS, network, auth, or configuration |
| `CannotGetJdbcConnectionException` | Failed to obtain JDBC connection in Spring code paths | Does not mean a query ran and timed out |
| `CannotAcquireLockException` | Failed to acquire a lock when recognized by driver/Spring | Check transaction state before retrying |
| `CannotSerializeTransactionException` | Transaction could not serialize per DBMS semantics | May require rerunning the entire transaction |
| `QueryTimeoutException` | Data access operation timed out when classified by translator | Not guaranteed that every driver query timeout maps here |
| `UncategorizedSQLException` | Spring could not classify an `SQLException` into known categories | Original error must still be preserved for diagnostics |

Example inheritance across part of the hierarchy:

```text
RuntimeException
  └─ org.springframework.dao.DataAccessException
       ├─ TransientDataAccessException
       │    ├─ CannotAcquireLockException (via concurrency group)
       │    └─ QueryTimeoutException
       ├─ NonTransientDataAccessException
       │    ├─ DataIntegrityViolationException
       │    │    └─ DuplicateKeyException
       │    ├─ BadSqlGrammarException (via invalid resource usage group)
       │    └─ DataAccessResourceFailureException
       ├─ RecoverableDataAccessException
       └─ UncategorizedDataAccessException
            └─ UncategorizedSQLException
```

This is a **conceptual overview**, omitting several intermediate classes and many subclasses; do not treat it as an exhaustive reference of Spring's hierarchy across all versions.

### Is “Transient” Always Safe to Retry?

No. Spring groups errors into:

- **`TransientDataAccessException`:** errors classified as potentially succeeding if retried **after a transient condition clears**, such as resource contention.
- **`NonTransientDataAccessException`:** generally requires fixing data, SQL, schema, or configuration rather than repeating the exact same operation.
- **`RecoverableDataAccessException`:** potentially recoverable if the application performs an **additional recovery step**.
- **`UncategorizedDataAccessException`:** Spring could not identify a specific category.

These are **signals for designing policies**, not guarantees of safe retries. Notably, an `INSERT` might already have taken effect before a connection drop or lost `commit()` response. Retry decisions also require idempotency, transaction state, and deadlines.

## 3. Spring JDBC's Error Translation Flow

With `JdbcTemplate`, the application delegates connection/statement management and SQL execution to Spring. Whenever a JDBC call raises `SQLException`, Spring uses a **`SQLExceptionTranslator`** to convert it into an appropriate `DataAccessException` before the exception reaches the caller.

```mermaid
flowchart TD
    A["Service calls JdbcTemplate.update / query"] --> B["JdbcTemplate borrows Connection and creates Statement"]
    B --> C["JDBC driver executes SQL"]
    C --> D{"Outcome?"}
    D -->|Success| E["Returns data or update count"]
    D -->|SQLException| F["SQLExceptionTranslator"]
    F --> G["Classifies by subclass / vendor code / SQLState"]
    G --> H["DataAccessException and subclasses"]
    H --> I["Service, @Transactional, API layer"]
    I --> J["Rollback / business error / logging / controlled retry"]
```

**What is standardized:** the service can handle Spring exception categories without parsing every driver's message strings manually.

**What is not completely standardized:** DBMS error codes, whether a specialized failure is recognized, how the DBMS treats the transaction after an error, and behavior when connectivity drops during `commit()`.

### Why Is DataAccessException Unchecked?

In plain JDBC:

```java
Product findById(long id) throws SQLException;
```

With Spring `JdbcTemplate`, a Repository can declare:

```java
Product findById(long id);
```

When data does not exist, model the absent result explicitly; when the DB fails, the method can throw `DataAccessException` without declaring `throws`.

The advantage is avoiding `throws SQLException` pollution across every service interface. Still, unchecked exceptions **never mean errors can be ignored**. When handling errors at API or transaction boundaries, you must still classify, roll back, and respond appropriately.

## 4. Spring JDBC Does Not Eliminate Standard JDBC's Role

`JdbcTemplate` builds on JDBC APIs. It still performs the core steps:

1. Acquires a `Connection` from `DataSource` via Spring's resource/transaction management.
2. Creates a `PreparedStatement` when parameters are present.
3. Binds values to `?`.
4. Calls `executeQuery()` or `executeUpdate()`.
5. Reads `ResultSet` to map rows into Java objects.
6. Closes `ResultSet`, `Statement`, and releases the connection properly by context.
7. Translates eligible `SQLException`s into `DataAccessException`.

| Plain JDBC | Spring JDBC |
|---|---|
| `Connection connection = dataSource.getConnection()` | `JdbcTemplate` acquires/releases connections through Spring infrastructure. |
| `PreparedStatement ps = connection.prepareStatement(sql)` | `jdbcTemplate.query/update(...)` creates and manages statements. |
| `ps.setString(1, sku)` | `jdbcTemplate.query(sql, rowMapper, sku)` binds parameters. |
| `ResultSet rs = ps.executeQuery()` | `RowMapper<T>` reads the current row. |
| `try-with-resources` closes cursor/connection | Template manages resources within callbacks/operations. |
| `catch (SQLException ex)` | Exceptions are typically translated to `DataAccessException`. |

Never assume `JdbcTemplate` “automatically optimizes all SQL.” Projections, indexes, placeholder order, fetch sizes, batching, transactions, and data correctness remain application design responsibilities.

## 5. Spring JDBC Example with JdbcTemplate

To run this example, the project needs Spring JDBC, a matching JDBC driver, and a configured `DataSource`. In Spring Boot, `spring-boot-starter-jdbc` provides the relevant components and auto-configuration when conditions are met. In plain Spring Framework, register beans, `DataSource`, and a transaction manager manually.

Assume the `product` table from section 1 with unique `sku` values. Java model for the example:

```java
import java.math.BigDecimal;

public final class Product {
    private final long id;
    private final String sku;
    private final String name;
    private final BigDecimal price;
    private final int stock;

    public Product(
            long id, String sku, String name,
            BigDecimal price, int stock
    ) {
        this.id = id;
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.stock = stock;
    }

    public long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public int getStock() { return stock; }
}
```

In real applications, add business validation and range checks matching the schema. `SQLException` translation does not replace checking non-negative prices or SKU lengths before writing.

### Repository Using JdbcTemplate

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

@Repository
public final class JdbcProductRepository {
    private static final String SELECT_COLUMNS =
            "product_id AS id, sku, display_name AS name, "
            + "unit_price AS price, stock";

    private static final RowMapper<Product> PRODUCT_MAPPER =
            (rs, rowNum) -> new Product(
                    rs.getLong("id"),
                    rs.getString("sku"),
                    rs.getString("name"),
                    rs.getBigDecimal("price"),
                    rs.getInt("stock")
            );

    private final JdbcTemplate jdbc;

    public JdbcProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<Product> findById(long id) {
        String sql = "SELECT " + SELECT_COLUMNS
                + " FROM product WHERE product_id = ?";

        List<Product> rows = jdbc.query(sql, PRODUCT_MAPPER, id);
        return rows.isEmpty()
                ? Optional.empty()
                : Optional.of(rows.get(0));
    }

    public void insert(Product product) {
        String sql = "INSERT INTO product "
                + "(product_id, sku, display_name, unit_price, stock) "
                + "VALUES (?, ?, ?, ?, ?)";

        int changed = jdbc.update(
                sql,
                product.getId(),
                product.getSku(),
                product.getName(),
                product.getPrice(),
                product.getStock()
        );

        if (changed != 1) {
            throw new IllegalStateException(
                    "INSERT did not affect exactly one row");
        }
    }

    public boolean changePrice(long id, BigDecimal newPrice) {
        String sql = "UPDATE product SET unit_price = ? "
                + "WHERE product_id = ?";

        int changed = jdbc.update(sql, newPrice, id);
        return changed == 1;
    }
}
```

The code uses `@Repository` to mark the data-access bean. In Spring, `RowMapper` is `org.springframework.jdbc.core.RowMapper<T>`; it receives the current row and row number to instantiate an object. `JdbcTemplate` owns calling `rs.next()`, closing resources, and translating JDBC errors.

**Note:** `findById` uses `jdbc.query(...)` so missing records return `Optional.empty()`. Using `queryForObject(...)` throws `EmptyResultDataAccessException` when no row matches—that is a **row-count expectation** error, not proof of DBMS failure. Pick the representation matching your repository contract.

### When a UNIQUE Violation Occurs

If two `Product`s share the same `sku`, `jdbc.update(...)` may throw:

- `DuplicateKeyException` when the translator recognizes duplicate-key failures.
- Or the broader `DataIntegrityViolationException` when the driver/translator identifies only a constraint violation.
- If unclassified, `UncategorizedSQLException` or another `DataAccessException`.

Since `DuplicateKeyException extends DataIntegrityViolationException`, business code can catch the broader parent if it simply needs “data constraint violated.” **Never write portable tests demanding every driver throw specifically `DuplicateKeyException`.**

### Syntax Error Queries

An SQL statement such as:

```java
jdbc.query("SELEC product_id FROM product",
        (rs, rowNum) -> rs.getLong(1));
```

may trigger `BadSqlGrammarException` because `SELEC` is invalid syntax. Spring preserves the original `SQLException` as the cause for debugging. Never return detailed DB error messages directly to end users, as they can leak table names, column names, queries, or internal data.

## 6. Configuring JdbcTemplate and NamedParameterJdbcTemplate

In plain Spring Framework configuration, a `JdbcTemplate` bean can be created from `DataSource`:

```java
import javax.sql.DataSource;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

@Configuration
public class JdbcConfig {
    @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    public NamedParameterJdbcTemplate namedParameterJdbcTemplate(
            JdbcTemplate jdbcTemplate
    ) {
        return new NamedParameterJdbcTemplate(jdbcTemplate);
    }
}
```

This snippet **assumes a `DataSource` bean already exists**. When Spring Boot already auto-creates `JdbcTemplate` and `NamedParameterJdbcTemplate`, you usually do not add duplicate beans; check your project's auto-configuration before writing manual config.

`NamedParameterJdbcTemplate` lets you name parameters instead of using positional indices:

```java
import java.math.BigDecimal;

import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public static int updatePrice(
        NamedParameterJdbcTemplate jdbc,
        long id,
        BigDecimal price
) {
    String sql = "UPDATE product SET unit_price = :price "
            + "WHERE product_id = :id";

    MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("price", price)
            .addValue("id", id);

    return jdbc.update(sql, params);
}
```

`NamedParameterJdbcTemplate` translates `:price`/`:id` into positional JDBC parameters and delegates execution to `JdbcTemplate`. Therefore, **the same `SQLException`-to-`DataAccessException` translation applies**. Named parameters still represent **values** only—they cannot substitute table names, column names, or arbitrary SQL syntax.

## 7. SQLExceptionTranslator: The Component Responsible for Classification

Spring provides the interface:

```java
org.springframework.jdbc.support.SQLExceptionTranslator
```

Core contract:

```java
DataAccessException translate(
        String task,
        String sql,
        SQLException exception
);
```

`task` describes the operation, `sql` is the related SQL string, and `exception` is the original JDBC failure. A translator **may return `null`** when it does not recognize the error and wants to defer to another translator in a chain; when invoking a translator manually, always provide a fallback.

Common strategies in Spring JDBC:

| Translator | Classification Basis | When Useful? |
|---|---|---|
| `SQLExceptionSubclassTranslator` | Classifies using standard `SQLException` subclasses with fallbacks as needed. | Driver throws accurate standard JDBC `SQLException` subclasses. |
| `SQLErrorCodeSQLExceptionTranslator` | Uses **DBMS-specific vendor error codes** and configured code mappings, with fallback. | Needs recognition of DBMS-specific codes like unique/deadlock errors. |
| `SQLStateSQLExceptionTranslator` | Inspects `SQLState` class prefixes per SQLState conventions. | Fallback when vendor codes or subclasses are insufficiently specific. |

**Do not memorize a single fixed order across every Spring version.** Spring Framework versions have evolved default translator selection; `JdbcTemplate` may use strategies based on `SQLException` subclasses, vendor error codes, or a configured translator. To know the exact outcome, verify against **your running Spring version**, driver, and DBMS.

### SQLState and Vendor Codes Are Diagnostic Data, Not a Business API Contract

Common SQLState groups:

| SQLState Prefix (General) | Issue Category |
|---|---|
| `08` | Connection exception. |
| `22` | Data value / cast exception. |
| `23` | Integrity constraint violation. |
| `40` | Transaction rollback / concurrency per SQLState convention. |
| `42` | SQL syntax error or object access rule violation. |

Drivers may supply specific SQLStates or proprietary vendor codes; errors outside the SQL phase may lack useful SQLStates. **Never write logic assuming “`SQLState` starting with `23` must be a duplicate key”**: that class covers foreign keys, `CHECK`, and `NOT NULL` constraints too.

For diagnostics, Spring retains the original exception. You can inspect `DataAccessException.getCause()` or `getMostSpecificCause()`, while application control flow should rely primarily on the translated exception classes.

## 8. When Still Using Plain JDBC: Manual SQLException Translation

An application might not yet migrate every DAO to `JdbcTemplate`, yet still want uniform Spring data-access exceptions. In that case, call `SQLExceptionTranslator` **inside the JDBC adapter**.

The example below uses `SQLExceptionSubclassTranslator` with `UncategorizedSQLException` fallback. This explicit choice illustrates the API and does not imply it is the default translator across all Spring versions.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.support.SQLExceptionSubclassTranslator;
import org.springframework.jdbc.support.SQLExceptionTranslator;
import org.springframework.jdbc.UncategorizedSQLException;

public final class TranslatingProductDao {
    private static final String INSERT_SQL =
            "INSERT INTO product "
            + "(product_id, sku, display_name, unit_price, stock) "
            + "VALUES (?, ?, ?, ?, ?)";

    private final DataSource dataSource;
    private final SQLExceptionTranslator translator =
            new SQLExceptionSubclassTranslator();

    public TranslatingProductDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, String sku, String name) {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(INSERT_SQL)) {

            ps.setLong(1, id);
            ps.setString(2, sku);
            ps.setString(3, name);
            ps.setBigDecimal(4, new BigDecimal("0.00"));
            ps.setInt(5, 0);
            ps.executeUpdate();

        } catch (SQLException ex) {
            DataAccessException translated =
                    translator.translate("insert product", INSERT_SQL, ex);

            if (translated != null) {
                throw translated;
            }

            throw new UncategorizedSQLException(
                    "insert product", INSERT_SQL, ex);
        }
    }
}
```

This code highlights **two layers of responsibility**:

- Plain JDBC still requires `try-with-resources` to close `PreparedStatement` and `Connection`.
- The translator changes **the exception shape thrown outward**; it does not replace transactions, constraints, business classification, or JDBC lifecycle management.

**Special note for `@Transactional`:** calling `dataSource.getConnection()` in plain code may acquire a connection **not enrolled in Spring's thread-bound transaction**, depending on configuration. When manual JDBC must run inside a Spring transaction, use `DataSourceUtils.getConnection(...)`/`releaseConnection(...)` or prefer `JdbcTemplate` so Spring manages the connection appropriately.

### Vendor-Code-Based Translator

When DBMS vendor error codes must be recognized:

```java
import javax.sql.DataSource;
import org.springframework.jdbc.support.SQLErrorCodeSQLExceptionTranslator;
import org.springframework.jdbc.support.SQLExceptionTranslator;

SQLExceptionTranslator translator =
        new SQLErrorCodeSQLExceptionTranslator(dataSource);
```

This illustrates instantiating the translator with a `DataSource`; **construction alone does not guarantee all vendor codes are mapped**. Test real DBMS errors, verify how Spring detects the database product name and fallback behavior, and never hardcode vendor codes from another DBMS.

## 9. Does @Repository Automatically Translate Every SQLException?

**Do not assume `@Repository` means “add the annotation and every SQLException is translated.”** `@Repository` is primarily a data-access bean stereotype used for component scanning and eligible infrastructure hooks.

Spring provides `PersistenceExceptionTranslationPostProcessor`, which can advise repository beans when a matching **`PersistenceExceptionTranslator`** is registered. However:

1. The AOP post-processor must be configured/active in your Spring environment.
2. Translation depends on which translators are registered and what exceptions are thrown.
3. Never assume a raw `SQLException` thrown by plain JDBC code is automatically converted solely by the annotation.
4. `JdbcTemplate` **translates JDBC errors in its own operations automatically**, even without `@Repository` on the caller class.

Thus, for Spring JDBC, the cleanest, most reliable path is **using `JdbcTemplate`/`NamedParameterJdbcTemplate` for SQL operations**, or **translating explicitly via `SQLExceptionTranslator`** when executing raw JDBC directly.

### Never Catch and Ignore Exceptions in a DAO

Wrong:

```java
try {
    jdbc.update(sql, args);
} catch (DataAccessException ex) {
    return false; // Fails to distinguish DB outage, timeout, or duplicate key.
}
```

“Row not found” should be detected via **update count `0`**, not by treating all DB errors as `false`. If you must handle a specific business error category, catch that specific subclass and translate it into a clear domain exception; let all remaining failures propagate and be recorded properly.

## 10. Coordinating @Transactional with DataAccessException

This is a major practical benefit of Spring using unchecked exceptions. Under Spring-managed transactions, `@Transactional` **rolls back by default when a `RuntimeException` or `Error` escapes**, whereas checked `Exception`s such as `SQLException` do not trigger rollback by default unless configured otherwise.

Because `DataAccessException extends RuntimeException`, it triggers **default rollback** whenever it propagates out of a properly managed `@Transactional` method.

### Two SQL Statements Must Succeed Together

Assume an additional table:

```sql
CREATE TABLE stock_reservation (
    reservation_id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_reservation_product
        FOREIGN KEY (product_id) REFERENCES product(product_id)
);
```

A dedicated repository:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class JdbcReservationRepository {
    private final JdbcTemplate jdbc;

    public JdbcReservationRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int insert(long reservationId, long productId, int quantity) {
        String sql = "INSERT INTO stock_reservation "
                + "(reservation_id, product_id, quantity) VALUES (?, ?, ?)";
        return jdbc.update(sql, reservationId, productId, quantity);
    }
}
```

An atomic stock deduction method:

```java
// Add to JdbcProductRepository from section 5.
public boolean decreaseStock(long productId, int quantity) {
    String sql = "UPDATE product "
            + "SET stock = stock - ? "
            + "WHERE product_id = ? AND stock >= ?";
    int updated = jdbc.update(sql, quantity, productId, quantity);
    return updated == 1;
}
```

Service managing the transaction across both operations:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationService {
    private final JdbcProductRepository products;
    private final JdbcReservationRepository reservations;

    public ReservationService(
            JdbcProductRepository products,
            JdbcReservationRepository reservations
    ) {
        this.products = products;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(long reservationId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        if (!products.decreaseStock(productId, quantity)) {
            throw new InsufficientStockException("Insufficient stock");
        }

        int inserted =
                reservations.insert(reservationId, productId, quantity);

        if (inserted != 1) {
            throw new IllegalStateException(
                    "Unable to create reservation");
        }
    }

    public static final class InsufficientStockException
            extends RuntimeException {
        public InsufficientStockException(String message) {
            super(message);
        }
    }
}
```

Here:

- Both repositories use `JdbcTemplate` and share **the same Spring-configured `DataSource`/transaction manager**.
- `@Transactional` wraps the entire service invocation.
- `JdbcTemplate` uses the Spring transaction-bound connection rather than auto-committing individual SQL calls inside that transaction.
- If `INSERT` fails due to a duplicate `reservation_id`, `DataAccessException` propagates out and **the transaction rolls back by default**.
- If stock is insufficient, the service throws `InsufficientStockException` (a runtime exception), also triggering rollback. Not every business failure needs to be a `DataAccessException`.
- If the method returns normally after modifying data, Spring may commit; never assume a rollback happened merely because the service caught an exception internally.

**Mandatory prerequisites:** Transaction management must be enabled and configured; the call must pass through **a Spring-managed proxy/transaction interceptor**; and an appropriate transaction manager like `JdbcTransactionManager` or `DataSourceTransactionManager` must be wired to the `DataSource`. Never expect `@Transactional` to work on an instance created manually with `new`.

### Self-Invocation Pitfall

In common proxy mode, a method in the same class calling:

```java
this.reserve(reservationId, productId, quantity);
```

can **bypass the transaction proxy**, since the call does not route through the Spring-managed bean proxy. Place transaction boundaries on a service bean entered from external callers, or use another explicitly configured transaction coordination mechanism.

### What If Plain JDBC Throws Checked SQLException?

If a `@Transactional` service calls code that **does not translate** `SQLException` into a runtime exception, Spring's default rollback rule for checked exceptions may not apply. Declare:

```java
@Transactional(rollbackFor = java.sql.SQLException.class)
public void runLegacyJdbcWorkflow() throws java.sql.SQLException {
    // Executes plain JDBC on a Connection joining the right transaction.
}
```

However, this annotation **does not automatically ensure a plain-JDBC `Connection` is acquired in the right transaction context**. Pair it with `DataSourceUtils` or proper infrastructure. Whenever possible, prefer `JdbcTemplate` to unify connection management and error translation.

## 11. Where to Catch Errors Without Accidentally Committing?

A common mistake is catching Spring exceptions **inside** a `@Transactional` method, logging them, and returning normally:

```java
@Transactional
public void reserveSilently(...) {
    try {
        // update stock; insert reservation
    } catch (DataAccessException ex) {
        // Only logs and ignores; does not rethrow.
    }
}
```

This is an **illustrative anti-pattern**, not a standalone compilable method. When the method returns normally, the transaction interceptor may proceed to `commit()`, unless the transaction was already marked rollback-only or the DBMS aborted the transaction. Outcomes can include **partial commits**, `UnexpectedRollbackException`, or environment-dependent failures.

Safer alternatives:

1. **Let the exception propagate** past the `@Transactional` boundary so Spring triggers rollback by default rules.
2. **Convert into a meaningful domain runtime exception** preserving the original `cause`; the transaction still rolls back.
3. When catching inside a transaction is genuinely required, **explicitly mark rollback-only** while understanding DBMS transaction state, or restructure transaction boundaries.
4. When retrying after deadlock/serialization failures, **retry an entirely new transaction**, never continuing on a transaction the DBMS may have aborted.

### Translating Technical Errors into Business Errors

For example, when an API inserts an existing SKU, you may want HTTP 409 rather than leaking `DuplicateKeyException` to the controller. A service can translate recognized failures:

```java
public final class SkuAlreadyExistsException extends RuntimeException {
    public SkuAlreadyExistsException(String sku, Throwable cause) {
        super("SKU already exists: " + sku, cause);
    }
}
```

```java
import org.springframework.dao.DuplicateKeyException;

public void createProduct(Product product) {
    try {
        productRepository.insert(product);
    } catch (DuplicateKeyException ex) {
        throw new SkuAlreadyExistsException(product.getSku(), ex);
    }
}
```

This example is **only valid when the database/translator reliably translates the unique violation to `DuplicateKeyException`** and code catches it in the exact right business context. For multi-DBMS applications, inspect constraints or catch the broader `DataIntegrityViolationException`, while **never equating every FK/CHECK/NOT NULL violation with a duplicate SKU**.

With `@Transactional`, domain exceptions should be runtime exceptions or covered by `rollbackFor`. Never return raw SQL or database error messages in user responses; keep domain messages neutral to avoid leaking unauthorized metadata.

## 12. Handling Errors at the Right Level of Specificity

Not every layer needs `catch (DataAccessException)`. Decide based on each layer's role:

| Layer | Appropriate Handling | Avoid |
|---|---|---|
| JDBC adapter / DAO | Let `JdbcTemplate` translate errors; add context if needed. | Catching and returning `null` for both network outages and empty rows. |
| Repository | Return `Optional.empty()` / update count `0` for normal absence. | Mixing DB failures with “record not found.” |
| Service | Translate recognized failures to domain exceptions; decide retries/transactions. | Retrying every runtime exception or swallowing errors mid-transaction. |
| API/controller boundary | Map domain errors to standard HTTP statuses; hide SQL details. | Returning `getMessage()` containing internal SQL/metadata. |
| Observability | Log SQLState, vendor error code, root cause, trace ID. | Logging payloads, secrets, and duplicate stack traces across layers. |

Example API mapping guidelines:

- `SkuAlreadyExistsException` → may map to **409 Conflict** per API contract.
- `InsufficientStockException` → may map to **409 Conflict** or an appropriate business code.
- `BadSqlGrammarException` → server/deployment bug, never treat as invalid user input.
- `CannotGetJdbcConnectionException` → infrastructure outage; return 503 or operational failure code.
- Remaining `DataAccessException` → avoid hardcoding a single HTTP status for all cases; follow system-wide error handling.

**Catch ordering matters:** `DuplicateKeyException` subclasses `DataIntegrityViolationException`, so if catching both, catch **the more specific subclass first**. Java rejects catching a subclass after its parent in the same `catch` chain.

## 13. Distinguishing Spring JDBC Exceptions from Raw JDBC Exceptions

| JDBC | Spring | Key Points |
|---|---|---|
| `SQLException` | `DataAccessException` and subclasses | Spring translates JDBC operation errors when using its translation infrastructure. |
| `SQLIntegrityConstraintViolationException` | Typically `DataIntegrityViolationException`, possibly `DuplicateKeyException` | Depends on driver details, translator, and vendor code. |
| `SQLSyntaxErrorException` | Typically `BadSqlGrammarException` | Can vary by DBMS and Spring translation rules. |
| `SQLTimeoutException` | Possibly `QueryTimeoutException` | Not guaranteed every timeout maps to this exact subclass. |
| SQL transaction rollback / lock error | Possibly `CannotAcquireLockException` or `CannotSerializeTransactionException` | Design full-transaction retries when appropriate. |
| Unclassified error | `UncategorizedSQLException` | Still preserves underlying `SQLException` for diagnosis. |

`DataAccessException` does not hide original details: Spring subclasses normally preserve **`cause`**, and `UncategorizedSQLException` exposes the associated `SQLException` via its API. Still, business code should **prefer translated exceptions**, inspecting SQLState/vendor codes only where DBMS specifics are genuinely required.

### Remember SQLException Can Chain via nextException

`SQLException` supports `getNextException()` for chained JDBC errors, particularly useful in batch operations. When handling `BatchUpdateException`, besides `cause`, `getUpdateCounts()` and chained exceptions may also be present.

Spring translation classifies the primary failure, yet **does not automatically recover batch partial states into business outcomes**. If a batch must be atomic, wrap it in a transaction and verify results within the execution context.

## 14. Retries: Transient Errors Do Not Mean Idempotent Operations

Retry designs must distinguish at least three scenarios:

1. **Structural or constraint errors:** invalid SQL, missing table, `NOT NULL` or `UNIQUE` violations. Retrying immediately with identical data just adds load and log noise.
2. **Transient contention errors:** deadlocks, lock-acquisition failures, serialization conflicts. May retry **the entire transaction** if business logic is safe, with bounded attempts and backoff.
3. **Uncertain connection/commit errors:** unknown whether the DBMS committed. **Never blindly retry writes**; use idempotency keys, inspect real state, or reconcile.

In Spring, if using a retry framework, ensure **the retry boundary starts a fresh transaction for each attempt**. Wrapping retries **inside** an existing `@Transactional` method holding the same transaction can cause subsequent attempts to run on an aborted, invalid transaction.

Desired flow:

```mermaid
flowchart TD
    A["Invoke business operation"] --> B["Start fresh transaction"]
    B --> C["JdbcTemplate runs SQL"]
    C --> D{"Outcome?"}
    D -->|Success| E["Commit"]
    E --> F["Done"]
    D -->|Retryable transient error| G["Roll back transaction"]
    G --> H{"Attempts and budget left?"}
    H -->|Yes| I["Bounded backoff"] --> B
    H -->|No| J["Report failure"]
    D -->|Non-transient or ambiguous commit| K["Report error / reconcile, no blind retry"]
```

This is a **conceptual flow**, not specific Spring Retry/AOP ordering configuration. When combining multiple proxies/annotations, verify interceptor ordering, transaction manager behavior, and real boundaries via integration tests.

## 15. Testing Exception Translation Against a Real Database

Use a **test database with known schemas and data**. Tests should target actual errors raised by the DBMS rather than mocking `SQLExceptionTranslator` and assuming everything works.

### Test 1 — UNIQUE and DataIntegrityViolationException

With JUnit 5/Spring test context and `JdbcProductRepository` using `JdbcTemplate`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;

class JdbcProductRepositoryTest {
    // repository and test schema supplied by fixture/test setup.
    private JdbcProductRepository repository;

    @Test
    void duplicateSkuViolatesConstraint() {
        Product first = new Product(
                101L, "BOOK-A", "Book 1",
                new BigDecimal("129.90"), 3);

        Product second = new Product(
                102L, "BOOK-A", "Book 2",
                new BigDecimal("99.90"), 4);

        repository.insert(first);

        assertThrows(
                DataIntegrityViolationException.class,
                () -> repository.insert(second)
        );
    }
}
```

This is an **illustrative test class fragment**, not a standalone runnable test file because `repository` is not injected and schemas/fixtures are not set up here. Use `@JdbcTest`, Spring test configuration, or your project's bean/DB setup.

**Why assert the parent class?** When a DBMS/translator does not isolate duplicate-key codes, `DataIntegrityViolationException` remains valid. Assert `DuplicateKeyException` specifically only inside **tests scoped to a verified DBMS/driver**.

### Test 2 — BadSqlGrammarException

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.BadSqlGrammarException;

@Test
void malformedSqlIsTranslated() {
    assertThrows(BadSqlGrammarException.class,
            () -> jdbcTemplate.query(
                    "SELEC product_id FROM product",
                    (rs, rowNum) -> rs.getLong(1)
            ));
}
```

This snippet assumes `jdbcTemplate` is available in the test class. Run it against a DBMS/driver where Spring maps the syntax error to `BadSqlGrammarException`. Never replace integration tests by throwing `BadSqlGrammarException` manually and checking that Java catches it.

### Test 3 — @Transactional Rollback When INSERT Fails

1. Seed a `product` with stock 5 and a `stock_reservation` using an existing ID to trigger a duplicate-key failure.
2. Invoke `service.reserve(reservationId, productId, quantity)` through the **Spring bean proxy**.
3. Verify the call throws a constraint-violation `DataAccessException`.
4. Open a fresh read connection/transaction after the call finishes; verify `stock` is still 5.
5. Verify no new reservation was committed.

If the test method itself carries `@Transactional` and the framework auto-rolls back, distinguish **test-transaction rollback** from **real service rollback**. To prove service commit/rollback directly, run tests without an outer test transaction or configure propagation explicitly.

### Test 4 — Custom Translator and Fallback

In a test harness, invoke `SQLExceptionTranslator.translate(...)` with a constructed `SQLException` carrying specific SQLState/error codes. Record the resulting `DataAccessException` class; if the translator returns `null`, verify fallback behavior. This is a **translator unit test**, distinct from integration tests proving a real DBMS emits that error.

### Test 5 — Non-SQLException Errors

Have a `RowMapper` intentionally throw `IllegalArgumentException` in Java code. Do not assume every runtime exception is wrapped into `DataAccessException` by `JdbcTemplate`; translation targets `SQLException`s from JDBC operations, while application exceptions usually propagate as their original types.

## 16. Common Misconceptions

| Misconception | Problem | Correct Practice |
|---|---|---|
| `@Repository` translates every raw-JDBC `SQLException` | AOP translation depends on config and translators; not guaranteed on every path. | Use `JdbcTemplate` or explicit `SQLExceptionTranslator`. |
| Spring always turns duplicate keys into `DuplicateKeyException` | Vendor codes/SQLStates and translator configs vary. | Test on real driver; catch `DataIntegrityViolationException` for portability. |
| `DataAccessException` is a checked exception | It is a runtime exception. | Understand its effect on `@Transactional` and rollback rules. |
| Return `Optional.empty()` on SQL errors | Conflates system failures with empty query results. | Return empty only when the query succeeds with zero rows. |
| `SQLState=23` definitely means duplicate key | Class `23` covers multiple integrity constraints. | Conclude duplicate key only with reliable classification. |
| Spring exception translation rolls back transactions itself | Translation only converts exceptions; transaction manager/rules control rollback. | Configure `@Transactional` properly and test rollbacks. |
| Catch `DataAccessException` in a transaction and ignore it | Method may return normally, causing unexpected commit or `rollback-only`. | Rethrow, convert to domain runtime exception, or mark rollback. |
| Immediately retry every `TransientDataAccessException` | May duplicate side effects or blow deadlines. | Bounded retry across fresh transactions, with idempotency/reconciliation. |
| Throwing checked `SQLException` under `@Transactional` rolls back by default | Checked exceptions do not trigger default rollback. | Translate errors or set `rollbackFor` with proper transaction-bound connections. |
| Simply call `setAutoCommit(false)` inside `JdbcTemplate` | Spring's transaction manager owns transactions and connections. | Let the transaction manager coordinate, or keep plain JDBC cleanly isolated. |
| `NamedParameterJdbcTemplate` has a completely different exception hierarchy | It builds on Spring JDBC infrastructure. | Still handle via `DataAccessException`. |
| Inspect `SQLException.getMessage()` to return HTTP 409 | DB messages are unstable and can leak data. | Use domain exceptions and grounded classification. |
| Test translation solely with mocked `SQLException` | Does not prove real DBMS errors translate as expected. | Add integration tests with target schema and driver. |

## 17. Practice Exercises

### Exercise 1 — Replacing Plain JDBC with JdbcTemplate

Starting from `RawProductDao`, implement `JdbcProductRepository` using `JdbcTemplate.update(...)` and `query(...)`. Keep the `product` schema and parameterized SQL intact. Attempt inserting a duplicate `sku`; compare `SQLException` in the plain DAO with `DataAccessException` in the Spring repository.

### Exercise 2 — Inspecting Three Error Categories

Trigger controlled errors in a test database:

1. `UNIQUE(sku)` violation.
2. Malformed SQL syntax.
3. Connection acquisition failure in an unavailable test setup.

For each case, record the Spring exception class, cause `SQLState`/vendor code if present, and decide which layer handles it. Never test connection outages on a production DB.

### Exercise 3 — Manual SQLExceptionTranslator

Exercise `SQLExceptionSubclassTranslator` and `SQLErrorCodeSQLExceptionTranslator` in standalone tests. Pass `SQLException` instances with known subclasses, SQLStates, or vendor codes and compare results. Explain why `getQueryTimeout()`/driver and real error reporting affect the translated class.

### Exercise 4 — Two-Step Rollback

Using `ReservationService.reserve(...)`, force a duplicate `reservation_id` so the second `INSERT` fails after deducting stock. Verify stock returns to its initial value after transaction rollback. In a separate test, catch and ignore the exception, then compare outcomes to see why `@Transactional` boundaries matter.

### Exercise 5 — Catching Parent and Subclass

Write distinct handlers for `DuplicateKeyException` and `DataIntegrityViolationException`, placing the subclass catch block first. Trigger both `FOREIGN KEY` and `UNIQUE` errors; verify you do not mistake every constraint violation for a duplicate SKU.

### Exercise 6 — Retrying a Complete Transaction

Create lock contention or a serialization conflict in a test DB. Design retries **outside** the transaction so every attempt opens a fresh transaction, with bounded attempts and backoff. Never retry when commit state is uncertain; add idempotency keys or reconciliation before replaying writes.

### Exercise 7 — SQL with Named Parameters

Use `NamedParameterJdbcTemplate` to convert `UPDATE product SET unit_price = ? WHERE product_id = ?` into `:price` and `:id`. Pass `MapSqlParameterSource`, verify affected rows, and trigger a constraint failure. Confirm the thrown exception still belongs to `DataAccessException`.

## 18. Self-Check Questions

**1. Is DataAccessException a checked or unchecked exception?**

It is an **unchecked/runtime exception**. It requires no `throws` declaration and triggers rollback by default when escaping a properly managed `@Transactional` method.

**2. Why does JdbcTemplate reduce repetitive JDBC code?**

It coordinates connections/statements/result sets, parameter binding, callback mapping, and `SQLException` translation, letting the repository focus on SQL and data-access contracts.

**3. Does @Repository automatically translate every SQLException?**

Do not assume so. AOP exception translation depends on infrastructure and registered translators; `JdbcTemplate` is the explicit JDBC error-translation path for operations it runs.

**4. How are DuplicateKeyException and DataIntegrityViolationException related?**

`DuplicateKeyException` is a **subclass** of `DataIntegrityViolationException`. When a translator does not isolate duplicate-key failures, applications may receive the broader integrity-violation class.

**5. Why is an SQLState starting with 23 insufficient to conclude a duplicate key?**

Because SQLState class `23` also covers foreign keys, `NOT NULL`, `CHECK`, and other integrity constraints.

**6. If a @Transactional method catches DataAccessException and returns normally, is Spring guaranteed to roll back?**

No. The transaction interceptor may treat the method as successful and attempt to commit, unless the transaction was marked rollback-only or the DBMS aborted it; outcomes depend on configuration and context.

**7. If a DAO throws checked SQLException, does @Transactional roll back by default?**

Normally **no** under default checked-exception rules. You can use `rollbackFor=SQLException.class`, while also ensuring the DAO participates in the right transaction.

**8. When should CannotAcquireLockException be retried?**

Only when the error is properly classified, bounded retry policies exist, the prior transaction has ended/rolled back, and the entire operation is safe to replay. Never retry blindly inside the broken transaction.

**9. Does Spring exception translation prevent SQL injection?**

No. It only classifies errors. Prevent SQL injection with `PreparedStatement`, value binding, and allowlists for dynamic SQL identifiers.

**10. Does Spring preserve the original SQLException for diagnostics?**

Yes. `DataAccessException` typically preserves `cause`; you can inspect the cause, SQLState, and vendor code in an appropriate error-handling layer without leaking SQL or DB internals through APIs.

## 19. Adoption Checklist for Spring JDBC Projects

- Do you distinguish **driver SQL exceptions** from **Spring `DataAccessException`**, avoiding conflating error conditions with empty query results?
- Are `JdbcTemplate`/`NamedParameterJdbcTemplate` built from **the right `DataSource`**, with all Repository/Service beans sharing the transaction infrastructure as needed?
- Do you recognize `@Repository` is merely a stereotype rather than relying blindly on AOP to translate raw-JDBC `SQLException`s?
- When using direct JDBC, are `Connection/PreparedStatement/ResultSet` managed cleanly with explicit `SQLExceptionTranslator`/fallbacks?
- Are specific errors like `DataIntegrityViolationException`, `DuplicateKeyException`, `BadSqlGrammarException`, locks, and timeouts handled without assuming identical translation across all DBMSs?
- Are root causes and diagnostic metadata preserved in logs without returning SQL, credentials, stack traces, or sensitive details to clients?
- Does `@Transactional` run via Spring-managed beans/proxies with the right transaction manager so runtime exceptions propagate and trigger rollback?
- When using checked `SQLException` inside Spring transactions, is `rollbackFor` declared where needed and do connections participate in the active transaction?
- Do you avoid catching and swallowing `DataAccessException` inside write transactions?
- For transient errors, do you have bounded retries over **fresh transactions**, backoff, deadlines, idempotency, and reconciliation for uncertain commits?
- Do integration tests run against **target DBMS/drivers** for unique/FK/syntax/rollback behavior rather than relying solely on mocked `SQLExceptionTranslator`?
- Are domain errors like “out of stock” or “SKU already exists” separated from infrastructure errors while preserving causes and transaction semantics?

**Takeaway:** `JdbcTemplate` and `NamedParameterJdbcTemplate` translate `SQLException`s raised during JDBC operations into the **`DataAccessException`** hierarchy so applications can handle errors more uniformly. `SQLExceptionTranslator` classifies failures using `SQLException` subclasses, DBMS vendor error codes, and `SQLState`; exact mapping depends on Spring, the driver, and the DBMS. `@Transactional`—not exception translation itself—controls transaction completion. Combining **parameterized SQL, grounded error translation, and clear transaction boundaries** makes Spring-integrated JDBC systems maintainable, testable, and resilient to data and infrastructure failures.
