# The Role of Spring JDBC on Top of the JDBC API

## 1. Where Does Spring JDBC Sit in a Java Application?

In Java, **JDBC** is the standard API suite for applications to communicate with relational databases: loading the appropriate driver, obtaining a `Connection`, using `PreparedStatement` to execute parameterized SQL, reading a `ResultSet`, and coordinating `commit()`/`rollback()` when needed. These APIs are complete, yet application code must manually repeat many operations: creating statements, binding parameters, closing resources, translating `SQLException` into business errors, and associating SQL statements with the same transaction.

**Spring JDBC** is a Spring Framework support layer built **on top of JDBC**, not a different connection protocol. It still uses `DataSource`, the JDBC driver, `Connection`, `PreparedStatement`, and `ResultSet` underneath, while providing components such as `JdbcTemplate` to organize the repetitive code.

Suppose a service needs to:

- Retrieve a list of orders for a tenant.
- Insert an order and receive a database-generated primary key.
- Update status using conditional SQL to prevent overwrites.
- Update two tables within the same transaction.
- Record exceptions by category without repeating every `try/catch/finally` branch.

Everything can be done with plain JDBC. With Spring JDBC, the application **still controls the SQL statements**, while the library helps manage resource lifecycles, data mapping, parameters, and transactions.

> **Key takeaway:** Spring JDBC makes using JDBC concise, consistent, and easy to integrate into Spring; it does **not** automatically turn an application into an ORM, does not eliminate SQL, and does not replace the driver or the database's transaction capabilities.

After this lesson, you will understand the Spring JDBC architecture, be able to compare plain JDBC code with `JdbcTemplate`, use `RowMapper` and parameterization, distinguish among Spring JDBC APIs, recognize how connections and transactions are managed, handle `DataAccessException`, and know when to choose Spring JDBC over plain JDBC or an ORM tool.

## 2. Architecture: Spring JDBC Adds a Support Layer Without Replacing JDBC

```mermaid
flowchart TD
    A["Controller / Service"] --> B["Repository using Spring JDBC"]
    B --> C["JdbcTemplate / NamedParameterJdbcTemplate"]
    C --> D["DataSource and transaction integration"]
    D --> E["JDBC driver"]
    E --> F["Relational Database"]
    C --> G["RowMapper / ResultSetExtractor"]
    C --> H["SQLExceptionTranslator"]
    H --> I["DataAccessException"]
```

In the diagram:

1. **The application** chooses the SQL, `WHERE` conditions, parameter data, business outcome, and transaction boundaries.
2. **Spring JDBC** executes the workflow of opening/acquiring a connection, creating a statement, binding parameters, executing, iterating/mapping results, managing resources, and translating exceptions.
3. **`DataSource`** supplies JDBC connections; it may be a connection pool or another implementation depending on configuration.
4. **The JDBC driver** translates JDBC requests into the protocol of PostgreSQL, MySQL, SQL Server, or the corresponding database.
5. **The database** is responsible for executing SQL, enforcing constraints, locks, transaction isolation, and persisting data durably.

Spring JDBC cannot automatically fix an incorrect SQL query, automatically optimize all execution plans, or make a database support a feature that the driver/server lacks.

### How Does Spring JDBC Differ from Spring Boot?

**Spring Framework** provides APIs such as `JdbcTemplate`, `NamedParameterJdbcTemplate`, and transaction management. **Spring Boot** supports auto-configuring beans such as `DataSource`, `JdbcTemplate`, and related components when the appropriate dependencies and configuration are present.

Therefore, you can use Spring JDBC in a Spring Framework application **without Boot**; conversely, Spring Boot projects typically use Spring JDBC via a starter and dependency injection.

## 3. The Same Query: Plain JDBC vs. Spring JdbcTemplate

Suppose the database has the table:

```sql
CREATE TABLE purchase_orders (
    id           BIGINT PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    status       VARCHAR(24) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_purchase_orders_tenant_id
    ON purchase_orders (tenant_id, id);
```

This example assumes IDs are already present in the sample data. Later examples covering auto-generated keys require configuring the ID column with `IDENTITY`, `AUTO_INCREMENT`, or the equivalent mechanism of the target database.

Application read model:

```java
import java.math.BigDecimal;

public record OrderView(
        long id,
        long tenantId,
        String status,
        BigDecimal totalAmount,
        long version) {
}
```

### 3.1. Plain JDBC: The Developer Manages the Lifecycle Directly

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class PlainJdbcOrderRepository {
    private final DataSource dataSource;

    public PlainJdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<OrderView> findByTenant(long tenantId)
            throws SQLException {
        String sql = """
                SELECT id, tenant_id, status, total_amount, version
                FROM purchase_orders
                WHERE tenant_id = ?
                ORDER BY id
                """;

        List<OrderView> orders = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    orders.add(new OrderView(
                            rs.getLong("id"),
                            rs.getLong("tenant_id"),
                            rs.getString("status"),
                            rs.getBigDecimal("total_amount"),
                            rs.getLong("version")
                    ));
                }
            }
        }
        return List.copyOf(orders);
    }
}
```

This is standard JDBC—nothing is wrong with it. `try-with-resources` protects resources, `PreparedStatement` passes strongly typed parameters, and `ResultSet` provides data row by row. However, each repository method usually has to rewrite most of the same structure.

### 3.2. Spring JDBC: Keep SQL and Mapping, Reduce Boilerplate

```java
import java.util.List;
import javax.sql.DataSource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class SpringOrderRepository {
    private final JdbcTemplate jdbc;

    public SpringOrderRepository(DataSource dataSource) {
        this.jdbc = new JdbcTemplate(dataSource);
    }

    public List<OrderView> findByTenant(long tenantId) {
        String sql = """
                SELECT id, tenant_id, status, total_amount, version
                FROM purchase_orders
                WHERE tenant_id = ?
                ORDER BY id
                """;

        return jdbc.query(sql, (rs, rowNumber) -> new OrderView(
                rs.getLong("id"),
                rs.getLong("tenant_id"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount"),
                rs.getLong("version")
        ), tenantId);
    }
}
```

`JdbcTemplate` performs the work that plain JDBC code had to write:

- Acquiring and releasing the `Connection` through Spring's JDBC/transaction infrastructure.
- Creating the `PreparedStatement`, binding `tenantId` to the `?` placeholder, and executing the SQL.
- Iterating through the `ResultSet`; invoking the `RowMapper` for each row to create an `OrderView`.
- Closing the statement/result set and releasing the connection according to the context.
- Translating `SQLException` into Spring's data access exception hierarchy.

**What does not change** is the SQL statement and the nature of execution: the database still runs `SELECT`, the JDBC driver still transmits the data, and the application still decides which columns to fetch. `JdbcTemplate` does not automatically generate an ORM-style table/relationship model.

## 4. Which JDBC Operations Does JdbcTemplate Support?

`JdbcTemplate` resides in `org.springframework.jdbc.core`. Common method groups include:

| Need | Spring JDBC API | Underlying JDBC |
|---|---|---|
| Read multiple rows | `jdbc.query(sql, mapper, args...)` | `PreparedStatement.executeQuery()` + `ResultSet` |
| Read a single value | `jdbc.queryForObject(sql, Long.class, args...)` | SELECT and read one result |
| Execute INSERT/UPDATE/DELETE | `jdbc.update(sql, args...)` | `PreparedStatement.executeUpdate()` |
| DML with multiple parameter sets | `jdbc.batchUpdate(...)` | `addBatch()` / `executeBatch()` as supported |
| Retrieve generated keys | `jdbc.update(creator, keyHolder)` | `RETURN_GENERATED_KEYS` / `getGeneratedKeys()` |
| Customize parameter binding | `PreparedStatementSetter` | `ps.setXxx()` |
| Customize result processing | `RowMapper`, `RowCallbackHandler`, `ResultSetExtractor` | Iterate and read `ResultSet` |
| Customize specialized JDBC work | `ConnectionCallback`, `PreparedStatementCallback` | Use JDBC directly within the template-managed lifecycle |

Spring JDBC still uses common SQL types such as `VARCHAR`, `BIGINT`, `DECIMAL`, and `TIMESTAMP`. For monetary data, continue using `BigDecimal` instead of `double` if you want to avoid binary floating-point rounding errors.

### `queryForObject()` Means “Exactly One Result”

```java
Long numberOfOrders = jdbc.queryForObject(
        "SELECT COUNT(*) FROM purchase_orders WHERE tenant_id = ?",
        Long.class,
        tenantId
);
```

A `COUNT(*)` query normally returns a single row. If you use `queryForObject()` with a detail query that returns no rows, Spring JDBC may throw `EmptyResultDataAccessException`; if it returns too many rows, you may get `IncorrectResultSizeDataAccessException`. Therefore, do not treat `queryForObject()` as an automatic `Optional`.

When “not found” is a normal business state, a clear option is to use `query(...)` and inspect the list, or design a helper that translates specifically the “no rows” error into `Optional.empty()` without swallowing other DB errors.

## 5. RowMapper: The Boundary Between ResultSet and Java Objects

`RowMapper<T>` converts **one row** into **one object**. For a JDBC application, this is the right place to:

- Read column names and `ResultSet` types properly.
- Convert `DECIMAL` to `BigDecimal` and `DATE/TIMESTAMP` to an appropriate Java temporal type.
- Check for `NULL` when getters return primitive types, or use reference types.
- Convert SQL strings into enums, records, or domain value objects.
- Decouple column name dependencies from most of the business logic.

Example of creating a reusable mapper:

```java
import java.sql.ResultSet;
import java.sql.SQLException;
import org.springframework.jdbc.core.RowMapper;

public final class OrderViewMapper implements RowMapper<OrderView> {
    @Override
    public OrderView mapRow(ResultSet rs, int rowNumber)
            throws SQLException {
        return new OrderView(
                rs.getLong("id"),
                rs.getLong("tenant_id"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount"),
                rs.getLong("version")
        );
    }
}
```

Usage:

```java
List<OrderView> orders =
        jdbc.query(sql, new OrderViewMapper(), tenantId);
```

`RowMapper` **does not need to call `rs.next()` itself**. `JdbcTemplate` is responsible for advancing the cursor and invoking the mapper for each row. Do not close `ResultSet` or `Connection` inside `mapRow()`.

### When Should You Not Use RowMapper?

If you need to process the entire result set as a single structure, Spring provides `ResultSetExtractor<T>`. If you only need to process each row and **not store the whole list**, you can use `RowCallbackHandler`.

```java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong total = new AtomicLong();
jdbc.query(
        "SELECT id FROM purchase_orders WHERE tenant_id = ?",
        rs -> total.incrementAndGet(),
        tenantId
);
```

This snippet uses the `RowCallbackHandler` overload: the template iterates over the rows, and the callback processes the current row. It does not guarantee that the driver streams row by row in constant memory; for very large datasets, you need to evaluate fetch size, cursors, and driver buffering behavior. If the task is simply counting rows, a `SELECT COUNT(*)` query is usually simpler than incrementing a counter, though this code illustrates the callback's role.

Do not blindly default to `BeanPropertyRowMapper` for every case and overlook column-name mapping, data types, and domain invariants. For critical records, an explicit mapper is usually easier to test.

## 6. NamedParameterJdbcTemplate: Naming Parameters Instead of Memorizing Positions

In plain JDBC, bind indices start at 1:

```java
ps.setString(1, "CONFIRMED");
ps.setLong(2, orderId);
ps.setLong(3, tenantId);
ps.setLong(4, expectedVersion);
```

When SQL has many `?` placeholders, reordering parameters easily causes bugs. `NamedParameterJdbcTemplate` lets you write:

```sql
UPDATE purchase_orders
SET status = :newStatus,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
```

Java example:

```java
import javax.sql.DataSource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class OrderCommandRepository {
    private final NamedParameterJdbcTemplate namedJdbc;

    public OrderCommandRepository(DataSource dataSource) {
        this.namedJdbc = new NamedParameterJdbcTemplate(dataSource);
    }

    public boolean changeStatus(
            long id, long tenantId, long expectedVersion,
            String newStatus) {

        String sql = """
                UPDATE purchase_orders
                SET status = :newStatus, version = version + 1
                WHERE id = :id
                  AND tenant_id = :tenantId
                  AND version = :expectedVersion
                """;

        MapSqlParameterSource params = new MapSqlParameterSource()
                .addValue("newStatus", newStatus)
                .addValue("id", id)
                .addValue("tenantId", tenantId)
                .addValue("expectedVersion", expectedVersion);

        int updatedRows = namedJdbc.update(sql, params);
        if (updatedRows > 1) {
            throw new IllegalStateException("Unexpected update count");
        }
        return updatedRows == 1;
    }
}
```

`NamedParameterJdbcTemplate` translates `:newStatus`, `:tenantId`, and similar syntax into `?` placeholders and the corresponding value list before using JDBC underneath. It does **not** turn `:tableName` into a valid table-name parameter and does not protect against concatenating arbitrary column names or `ORDER BY` clauses from a client.

**Security note:** the new status and ID are passed as bound values; `tenantId` must come from a trusted authorization context—parameterization alone does not grant permission to modify rows.

### Lists of Values in IN

`NamedParameterJdbcTemplate` can expand a collection parameter for an `IN (:ids)` expression:

```java
String sql = """
        SELECT id, tenant_id, status, total_amount, version
        FROM purchase_orders
        WHERE tenant_id = :tenantId
          AND id IN (:ids)
        ORDER BY id
        """;

MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", tenantId)
        .addValue("ids", List.of(101L, 102L));

List<OrderView> result =
        namedJdbc.query(sql, params, new OrderViewMapper());
```

You must handle **empty lists** before building the SQL, because `IN ()` can be invalid. Very large lists are also constrained by driver and DB parameter/memory limits; split into batches or use a temporary structure when appropriate.

### JdbcClient: A Fluent-API Facade in Newer Spring Framework Versions

Starting in **Spring Framework 6.1**, `JdbcClient` offers a fluent-API option layered over the capabilities of `JdbcTemplate` and `NamedParameterJdbcTemplate`. It is not a new driver and does not change how the database executes SQL.

```java
import java.util.List;
import javax.sql.DataSource;
import org.springframework.jdbc.core.simple.JdbcClient;

JdbcClient client = JdbcClient.create(dataSource);

List<OrderView> rows = client.sql("""
        SELECT id, tenant_id, status, total_amount, version
        FROM purchase_orders
        WHERE tenant_id = :tenantId
        ORDER BY id
        """)
        .param("tenantId", tenantId)
        .query(new OrderViewMapper())
        .list();
```

This snippet assumes `dataSource` and `tenantId` are already declared. `JdbcClient` syntax depends on the Spring version; in projects using older Spring Framework versions, continue using `JdbcTemplate`/`NamedParameterJdbcTemplate`. Regardless of which API you choose, the application remains responsible for writing SQL, validating tenant authorization, managing transactions, and choosing appropriate mappers.

## 7. Connection and DataSource: How Does Spring Manage Resources?

Plain JDBC typically looks like this:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    // Bind parameters, executeQuery(), ResultSet...
}
```

Spring JDBC uses `DataSourceUtils` and the transaction infrastructure to acquire a connection appropriate to the context. If a Spring transaction has already bound a connection to the current thread, `JdbcTemplate` participates in that transaction rather than arbitrarily opening an unrelated one.

This solves the scenario where the service layer calls two repositories within one transaction and needs both commands to share **the same transactional resource**.

### Rules in Repositories Using JdbcTemplate

- Typically, simply inject `JdbcTemplate` or `NamedParameterJdbcTemplate` and call `query()`/`update()`.
- Do not manually call `Connection.commit()`, `rollback()`, or `setAutoCommit(false)` inside each template method.
- Do not retain `Connection`/`ResultSet` after the template callback finishes.
- Do not store `PreparedStatement` or `ResultSet` in fields of a singleton service/repository.
- A configured `JdbcTemplate` can be reused across multiple requests; **do not** assign SQL parameter values to mutable fields on the template as per-request state.

### If You Need Direct JDBC APIs Inside a Spring Transaction

Instead of checking out a raw connection unaware of transactions, you can use `DataSourceUtils`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.DataSourceUtils;

public static int updateWithJDBC(
        DataSource dataSource, long id, String status) throws SQLException {

    Connection connection = DataSourceUtils.getConnection(dataSource);
    try {
        try (PreparedStatement ps = connection.prepareStatement(
                "UPDATE purchase_orders SET status = ? WHERE id = ?")) {
            ps.setString(1, status);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    } finally {
        DataSourceUtils.releaseConnection(connection, dataSource);
    }
}
```

This is an **illustrative method**. `DataSourceUtils.releaseConnection()` knows whether the connection is currently managed by Spring in a transaction; it does not close a connection already bound to the active transaction. Do not wrap a connection obtained from `DataSourceUtils` in `try (Connection ...)` and accidentally close the connection owned by the transaction manager.

In a project using a transaction manager, stay consistent about the `DataSource`: `JdbcTemplate`, direct JDBC code, and the transaction manager must all point to **the same appropriate connection source**. If two independent databases are used, `@Transactional` with a regular `DataSourceTransactionManager` does **not** create an atomic transaction spanning both databases.

## 8. Translating SQLException to DataAccessException

With plain JDBC, methods typically declare `throws SQLException`. Calling code must inspect `SQLState`, vendor codes, or `SQLException` subtypes.

`JdbcTemplate` generally catches `SQLException` and translates it into **`DataAccessException`**, Spring's *unchecked* exception hierarchy:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DuplicateKeyException;

try {
    repository.insertNewOrder(orderDraft);
} catch (DuplicateKeyException duplicate) {
    // A unique/primary key constraint may have been violated.
    // Specific classification can vary by DB and translator.
} catch (DataAccessException databaseFailure) {
    // Other data access error: preserve context and respond appropriately.
}
```

This is an **error-handling flow example**, assuming `repository.insertNewOrder(orderDraft)` and `orderDraft` are defined by the application. Subclasses can include `DuplicateKeyException`, `DataIntegrityViolationException`, `DataAccessResourceFailureException`, `CannotAcquireLockException`, `QueryTimeoutException`, and others depending on translation capabilities.

**Portability notes:**

- The same constraint violation across different DBs may return different SQLState/vendor codes.
- `SQLExceptionTranslator` maps to Spring's exception hierarchy; it does not guarantee the exact same subclass across every driver.
- Errors outside `SQLException`, such as Java programming bugs, remain separate errors and are not “translated” into DB errors.
- `DataAccessException` is unchecked, but that does not mean you can skip transaction handling, logging, or retry logic.

Do not write `exception.getMessage()`, interpolated SQL, or sensitive parameter values into shared logs when data leakage is possible. You can log a fixed operation code, error category, controlled SQLState/vendor code, and an application-assigned correlation ID.

### A Spring Exception Does Not Guarantee Rollback Has Completed

`DataAccessException` indicates that data access failed according to the API contract. It does **not** by itself prove that the transaction has been rolled back or committed. The transaction layer must manage boundaries; if a connection error occurs during `commit()`, the actual state may be indeterminate and require reconciliation.

## 9. Spring Transactions Coordinate JdbcTemplate Calls

In a Spring application, you can place `@Transactional` at the service layer to group multiple repository calls into a single transactional unit.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class OrderWorkflowService {
    private final OrderCommandRepository orders;
    private final AuditJdbcRepository audit;

    public OrderWorkflowService(
            OrderCommandRepository orders, AuditJdbcRepository audit) {
        this.orders = orders;
        this.audit = audit;
    }

    @Transactional
    public void confirm(
            long orderId, long tenantId, long expectedVersion) {
        boolean changed = orders.changeStatus(
                orderId, tenantId, expectedVersion, "CONFIRMED");

        if (!changed) {
            throw new IllegalStateException(
                    "Order not found or version conflict");
        }

        // The audit component also uses JdbcTemplate with the same DataSource.
        audit.recordConfirmation(orderId, tenantId);
    }
}
```

`AuditJdbcRepository` is a hypothetical application repository providing `recordConfirmation(...)`. If both repositories use the exact `DataSource` managed by the transaction manager, `@Transactional` ensures that the order update and the audit insert commit or roll back together.

**What Spring handles:** acquiring the connection participating in the transaction, coordinating `setAutoCommit(false)`/`commit()`/`rollback()` at transaction boundaries as needed, and releasing the connection when the transaction finishes.

**What the developer remains responsible for:** SQL enforcing business preconditions, handling `executeUpdate() == 0`, defining rollback policies, avoiding external side effects executed before commit, and determining isolation/locking levels under concurrent updates.

### Which Transaction Manager?

For local JDBC transactions with a single `DataSource`, Spring provides `DataSourceTransactionManager`; `JdbcTransactionManager` is a variant that integrates JDBC exception translation during commit/rollback operations.

When using Spring Boot with one `DataSource` and appropriate dependencies, a transaction manager may be auto-configured. If the application has multiple datasources or transaction managers, you must explicitly specify which bean manages a method; do not assume every `@Transactional` automatically targets the exact DB used by a repository.

### Common Pitfalls with @Transactional

| Situation | Key takeaway |
|---|---|
| Public method called externally via Spring proxy | This is the standard case where the transaction interceptor runs. |
| A method in the same object calls `this.otherTransactionalMethod()` | In the default proxy model, self-invocation generally does **not** pass through the interceptor. |
| Runtime exception thrown out of the method | Triggers rollback by default. |
| Checked exception thrown | Does not always roll back by default; configure `rollbackFor` when needed. |
| Exception caught and swallowed in the service | The transaction may continue/commit if not marked rollback-only or rethrown. |
| `@Transactional(readOnly = true)` | Acts as a hint/setting depending on transaction manager/DB, not an absolute write-blocking authorization layer. |
| HTTP/email/object storage operations inside a transaction | A JDBC transaction cannot roll back side effects in external systems. |
| Spawning a new thread or `CompletableFuture` without context propagation | Other threads do not automatically inherit the current thread's synchronous transaction. |

Example of an explicit rollback policy:

```java
@Transactional(rollbackFor = BusinessCheckedException.class)
public void importOrders() throws BusinessCheckedException {
    // JDBC updates sharing the same DataSource and current transaction.
}
```

`BusinessCheckedException` is an application-defined checked exception. Unless configured otherwise, Spring's default policy typically rolls back when `RuntimeException`/`Error` exits the method, not automatically for every checked exception.

## 10. Batching and Generated Keys: Spring Reduces Code, JDBC Still Executes

### 10.1. Batch Updates Across Multiple Parameter Sets

```java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import org.springframework.jdbc.core.BatchPreparedStatementSetter;
import org.springframework.jdbc.core.JdbcTemplate;

record PriceChange(long productId, BigDecimal newPrice) {}

public static int[] applyPrices(
        JdbcTemplate jdbc, List<PriceChange> changes) {
    String sql = "UPDATE products SET price = ? WHERE id = ?";

    return jdbc.batchUpdate(sql, new BatchPreparedStatementSetter() {
        @Override
        public void setValues(PreparedStatement ps, int index)
                throws SQLException {
            PriceChange change = changes.get(index);
            ps.setBigDecimal(1, change.newPrice());
            ps.setLong(2, change.productId());
        }

        @Override
        public int getBatchSize() {
            return changes.size();
        }
    });
}
```

`JdbcTemplate.batchUpdate()` leverages JDBC batch capabilities when the driver supports them. Depending on the API/driver and configuration, Spring may fall back to another execution path if batching is unsupported. Update count values must be interpreted according to contract:

- `1`: the driver reports one row updated.
- `0`: no rows matched the condition.
- `Statement.SUCCESS_NO_INFO` (`-2`): succeeded, but exact row count is unavailable.
- `Statement.EXECUTE_FAILED` (`-3`): indicates a failed element for drivers that continue batch execution after errors.

If business rules require **every ID to update exactly one row**, `SUCCESS_NO_INFO` is insufficient to confirm that. Batching also does not create a transaction automatically: if all changes must be atomic, use `@Transactional` or an appropriate transaction manager.

### 10.2. Retrieving Auto-Generated Keys

Plain JDBC uses `Statement.RETURN_GENERATED_KEYS` and `PreparedStatement.getGeneratedKeys()`. Spring JDBC provides `GeneratedKeyHolder` to receive those results:

```java
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;

public static long insertProduct(
        JdbcTemplate jdbc, String name) {
    Objects.requireNonNull(name);
    KeyHolder holder = new GeneratedKeyHolder();

    int affected = jdbc.update(connection -> {
        PreparedStatement ps = connection.prepareStatement(
                "INSERT INTO products(name) VALUES (?)",
                new String[]{"id"});
        ps.setString(1, name);
        return ps;
    }, holder);

    if (affected != 1) {
        throw new IllegalStateException("Expected one inserted product");
    }
    Number key = holder.getKey();
    if (key == null) {
        throw new IllegalStateException("Driver returned no generated key");
    }
    return key.longValue();
}
```

This example **assumes** the `products` table has a DB-generated `id` column, the driver supports key retrieval, and the key fits in a `long`. The shape of `getGeneratedKeys()` and support for specifying key column names depend on the driver. Some databases support `INSERT ... RETURNING` or another mechanism that is more suitable. `KeyHolder` reduces boilerplate over `ResultSet`, rather than creating key-retrieval capabilities if the driver/DB does not provide them.

If no key is returned while in auto-commit mode, the `INSERT` may already have been committed even though the method throws an error. For operations that must receive a key to be considered successful, use explicit transaction boundaries and roll back when the key is missing, rather than assuming throwing an exception automatically deletes the inserted row.

## 11. Configuring DataSource and JdbcTemplate in a Spring Application

A Java configuration without Spring Boot can declare `JdbcTemplate` based on a provided `DataSource`:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

@Configuration
public class JdbcConfiguration {
    @Bean
    JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    NamedParameterJdbcTemplate namedJdbcTemplate(
            DataSource dataSource) {
        return new NamedParameterJdbcTemplate(dataSource);
    }
}
```

`DataSource` may be backed by a connection pool, and there is no need to create a new connection per bean: a template bean reuses the connection source to execute multiple queries.

### With Spring Boot

In a Spring Boot project with the `spring-boot-starter-jdbc` dependency and an appropriate database driver, Boot usually auto-configures `DataSource` and `JdbcTemplate` when auto-configuration conditions are met.

Illustrative configuration example (values should come from a secret store or secure configuration mechanism, never hardcoded):

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: <resolved-from-secret-store>
    password: <resolved-from-secret-store>
  jdbc:
    template:
      query-timeout: 10s
```

Exact configuration depends on the Spring Boot version, connection pool, and JDBC driver. If TLS is required, set server verification properties (such as the driver's hostname verification mode) in the connection source configuration; merely providing an endpoint in `spring.datasource.url` is not enough to prove the connection is fully secured.

**Never place real passwords in configuration files committed to a repository.** The deployment system should supply secrets and avoid writing raw connection properties to logs.

### Do Not Over-Engineer Spring When Unnecessary

A small Java library running a few standalone queries may only need a `DataSource` and plain JDBC. Spring JDBC pays off when the application already has a Spring container, multiple repositories, coordinated transactions, and a need to reduce boilerplate—not every JDBC program needs Spring.

## 12. Spring JDBC Is Not an ORM

This is a distinction that is easily misunderstood:

| Tool | Do you usually write SQL? | Result conversion | Automatic entity change tracking? |
|---|---|---|---|
| Plain JDBC | Yes | Manual `ResultSet` iteration | No |
| Spring JDBC (`JdbcTemplate`) | Yes | `RowMapper` / callbacks | No |
| Spring Data JDBC | Potentially less for basic repository ops; custom SQL still allowed | Aggregate-based mapping by convention | No JPA-style persistence context / dirty checking |
| JPA/Hibernate | Can use JPQL/Criteria or SQL; ORM generates much of the SQL | ORM maps entities/relationships | Has persistence context and dirty checking per JPA model |

Spring JDBC is well suited when:

- SQL is a core asset requiring direct control (filtering, joins, CTEs, stored procedures, query tuning).
- The data model does not need a persistence context to track entity state.
- The team understands SQL/JDBC and wants less boilerplate without introducing heavy ORM conventions.
- Transaction and exception handling need to integrate cleanly into an existing Spring application.

JPA/Hibernate may fit better when the application prioritizes entity/relationship management with heavy entity-lifecycle operations. Spring Data JDBC is another option centered on aggregate roots—it is neither identical to `JdbcTemplate` nor equivalent to JPA.

No tool eliminates the need to understand **indexes, isolation, locking, transactions, SQL injection, and data access authorization**.

## 13. Performance: Less Boilerplate Does Not Mean Zero Database Cost

`JdbcTemplate` does not automatically fix performance issues such as:

- `SELECT *` queries pulling large payloads even when the UI only needs a few columns.
- Queries missing indexes, causing large table scans or expensive `ORDER BY` operations.
- N+1 queries caused by a service calling a repository repeatedly in a loop over rows.
- Unbounded page sizes, missing query timeouts, and lack of retry policies.
- Transactions holding connections or locks for too long.
- Oversized batches spiking memory usage and latency.

Some allowed configurations:

```java
JdbcTemplate jdbc = new JdbcTemplate(dataSource);
jdbc.setFetchSize(200);
jdbc.setQueryTimeout(10);
```

`setFetchSize()` is a **hint** to the JDBC driver regarding batching rows per fetch; actual memory usage depends on the driver, cursor behavior, and transaction mode. `setQueryTimeout()` is measured in seconds; timeouts for opening connections, borrowing from a pool, and network timeouts must be managed at their respective layers.

If a singleton bean serves multiple requests, calling configuration setters during live requests can affect other requests. Configure template settings at application startup or use APIs with explicitly scoped callbacks.

When exporting millions of rows, both `jdbc.query(..., RowMapper)` returning a `List` and a `List` built with plain JDBC can hold huge amounts of data in RAM. Consider keyset pagination, `RowCallbackHandler`, driver-appropriate streaming, or dedicated data-export tooling.

## 14. Testing Spring JDBC and Real SQL

Spring JDBC makes testing mapping logic straightforward by isolating `RowMapper`; however, mock tests are insufficient to prove that SQL syntax is valid, the database enforces locks properly, or transactions actually roll back.

### Unit Tests and Integration Tests

| Test Type | What to Verify | Limitations |
|---|---|---|
| Service unit test | Business branches when repository returns 0/1, timeouts, conflicts | Does not prove SQL correctness |
| `RowMapper` unit test | Column conversion, `NULL`, enums, `BigDecimal` | Does not prove the query runs |
| JDBC integration test | SQL CRUD, constraints, affected row counts, generated keys, transactions | Requires a real DB or compatible test DB |
| Timeout/concurrency test | Isolation, locks, rollbacks, cancellation, pool behavior | Embedded DBs may differ from production DBs |

With Spring Boot, `@JdbcTest` can be used to create a test slice focused on JDBC. Depending on configuration, Boot may pick an embedded database; tests that rely on PostgreSQL/MySQL syntax and behavior should run against the actual target DB.

Example outline with schema and fixtures prepared for testing. The `@JdbcTest` import below matches **Spring Boot 3.x** package organization; if using another version, verify the corresponding Spring Boot Test module/package rather than copying the import verbatim.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@JdbcTest
class OrderJdbcQueryTest {
    @Autowired
    JdbcTemplate jdbc;

    @Test
    void countOrdersByTenant() {
        // Assume test fixtures created purchase_orders table and data.
        Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders WHERE tenant_id = ?",
                Long.class, 7L);

        assertEquals(Long.valueOf(2L), count);
    }
}
```

`@JdbcTest` is a **Spring Boot Test** feature, not a standard JDBC class. Use `@Sql`, test migrations, or consistent fixture setup to populate data, and clean up between test cases. In environments spanning multiple Spring Boot versions, verify the packages and auto-configuration of the test starter in use.

**Do not treat passing tests on H2 as proof that syntax, locking, or generated keys behave identically on PostgreSQL/MySQL/SQL Server.** Critical tests should run against the target database type, such as via isolated containers.

## 15. Common Mistakes When Integrating Spring with JDBC

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking Spring JDBC does not use a JDBC driver | Missing driver, connection failure | Still configure the driver and `DataSource` for the target DB |
| Thinking `JdbcTemplate` auto-generates all SQL | Missing business conditions and optimizations | Write explicit SQL and use `PreparedStatement` via the template |
| Concatenating user values into SQL instead of binding | SQL injection risk | Use `?` or `:namedParameter` |
| Putting table/column names into named parameters | JDBC cannot bind SQL identifiers | Use allowlists or fixed SQL structures |
| Returning `ResultSet` from a callback to read later | Resource may already be closed by the template | Map data before the callback finishes |
| Closing a connection managed by a Spring transaction | Causes transaction errors or wrong commit/rollback | Use the template or `DataSourceUtils` properly |
| Starting a transaction on one `DataSource`, querying another | SQL statements do not share the same local transaction | Configure the same connection source and matching transaction manager |
| Calling `@Transactional` via `this.method()` expecting proxy interception | No interception in the default proxy model | Place the transaction boundary on calls going through a bean/proxy |
| Swallowing exceptions inside `@Transactional` | Transaction may commit unexpectedly | Rethrow or explicitly mark for rollback |
| Thinking every `DataAccessException` is retryable | May retry writes and cause duplicates | Classify errors and use reconciliation/idempotency |
| Using `queryForObject()` when 0 rows is normal without handling it | `EmptyResultDataAccessException` | Choose an explicit `Optional`-returning approach |
| Thinking `batchUpdate()` is all-or-nothing by default | May leave partial updates | Wrap in a transaction and inspect update counts |
| Thinking obtaining a key via `KeyHolder` means the transaction committed | Data may still roll back or commit may fail | Verify proper transaction boundaries |
| Using `@Transactional(readOnly = true)` as an authorization layer | Does not guarantee blocking all writes | Grant least-privilege DB permissions and enforce business authorization |
| Writing only mock tests for repositories | Misses SQL/driver errors | Add integration tests against the target database |

## 16. Self-Verification Practice Exercises

**Setup:** a Spring application with `spring-jdbc`, the corresponding JDBC driver, a test `DataSource`, and the `purchase_orders` table. Insert two sample rows for tenant 7 and at least one row for another tenant.

1. **Plain JDBC and JdbcTemplate:** write two repositories reading orders by `tenant_id = ?`. Compare lines of code and verify both return identical data with accurate `BigDecimal` and `version` values.
2. **RowMapper:** extract `OrderViewMapper` into its own class. Add a nullable column to the fixture and use an appropriate getter/`wasNull()` or reference type so `NULL` information is not lost.
3. **Named parameters:** write an `UPDATE` with `:newStatus`, `:id`, `:tenantId`, and `:expectedVersion`. Test that `update() == 1` when the version matches and `0` when the record's version has already changed.
4. **Transaction integration:** create a service calling two repositories sharing the same `DataSource` inside `@Transactional`. Intentionally throw a `RuntimeException` after the first statement; verify via a fresh connection that the DB rolled back both changes.
5. **Exception translation:** trigger a unique constraint violation in the test database; inspect the actual `DataAccessException` subclass thrown. Do not hardcode an expectation that every driver returns the exact same subclass.
6. **Batching:** use `batchUpdate()` to update multiple rows; check update counts and simulate an error mid-batch inside a transaction to verify rollback.
7. **Generated keys:** switch `id` to an auto-generated ID type supported by the DB, call `GeneratedKeyHolder`, and read the row back. Test missing keys inside a transaction to decide whether to roll back.
8. **Authorization flaw:** test with a different tenant; verify out-of-scope rows cannot be read or modified even though the SQL uses a template.
9. **Performance:** compare execution plans, fetch sizes, query timeouts, and connection hold times across approaches. Never assume a framework automatically makes SQL faster.

### Self-Assessment Questions

- At which layer does Spring JDBC sit between the service, `DataSource`, driver, and database?
- Which resources does `JdbcTemplate` manage for you, and who still writes the SQL?
- Why should `RowMapper` never call `ResultSet.next()`?
- When is `NamedParameterJdbcTemplate` more helpful than positional parameter binding?
- How does `DataAccessException` differ from `SQLException`, and does it guarantee that a rollback has completed?
- Why do multiple `JdbcTemplate` calls share a transaction only when they participate in the right transaction manager/`DataSource`?
- Does Spring JDBC automatically track entity changes and flush them like an ORM/JPA?
- Why does `@Transactional` not replace a `WHERE version = ?` condition for detecting lost updates?

### Takeaways

**Spring JDBC is a support layer built on top of the standard JDBC API**, not a replacement for SQL or JDBC drivers. `JdbcTemplate` uses a `DataSource` to acquire connections, execute `PreparedStatement`, iterate `ResultSet`, map rows via `RowMapper`, clean up resources, and translate `SQLException` into `DataAccessException`. `NamedParameterJdbcTemplate` enables named parameters; batch and generated-key utilities still rely on underlying JDBC/DB capabilities. Spring's `@Transactional` and transaction manager can coordinate multiple repositories in a single transaction when configured properly. Even so, applications must still understand SQL, transactions, isolation, update counts, security, performance, and testing against the target database. Choose Spring JDBC when you want the SQL control of plain JDBC while reducing boilerplate and integrating consistently into the Spring ecosystem.
