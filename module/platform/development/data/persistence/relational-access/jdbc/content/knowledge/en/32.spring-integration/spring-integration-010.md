# Evaluating When Plain JDBC or Spring Support Helpers Are More Appropriate

## 1. Architectural Question: Should You Use JDBC Directly or Spring?

**JDBC** is the standard API for Java applications to access relational databases via drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. It provides parameterized SQL, CRUD, transactions, batching, and low-level performance controls. **Spring JDBC** does not replace JDBC with a different access protocol: it **uses JDBC underneath**, while offering helpers such as `JdbcTemplate`, `NamedParameterJdbcTemplate`, `RowMapper`, and transaction management.

The question is therefore not “which is better, JDBC or Spring?”, but rather: **what level of control and abstraction does the application need?** A small CLI tool running a few SQL statements can use plain JDBC cleanly. A Spring Boot application with dozens of repositories, multi-table transactions, and uniform error handling benefits substantially from Spring JDBC.

Consider one use case: reserving stock in inventory and recording a reservation row. If the stock deduction succeeds yet inserting the reservation fails, both changes must roll back. Plain JDBC requires writing explicit `Connection`, `PreparedStatement`, and `commit/rollback` lifecycles; Spring JDBC cuts boilerplate and delegates transaction handling to Spring, **provided** the code uses the right `DataSource` and passes through a Spring-managed transaction boundary.

| Question | Plain JDBC | Spring JDBC |
| --- | --- | --- |
| Who calls the driver and sends SQL? | Application code directly. | Still the JDBC driver; Spring invokes it via the template. |
| Who creates and closes `PreparedStatement`/`ResultSet`? | Developer via `try-with-resources`. | `JdbcTemplate` manages local resources inside callbacks. |
| Does the framework auto-generate SQL? | No, the application writes SQL. | No; with `JdbcTemplate`, the application still writes SQL. |
| Binding `?` values | `PreparedStatement.setXxx()`. | `JdbcTemplate` and passed arguments; named parameters also supported. |
| Mapping rows to domain/DTO | Hand-written `while (rs.next())` loop. | `RowMapper<T>` or `ResultSetExtractor<T>`. |
| Handling `SQLException` | Propagate or wrap intentionally. | Typically translated into unchecked `DataAccessException` subclasses. |
| Transaction boundaries | Manual `setAutoCommit(false)`, `commit()`, `rollback()`. | `@Transactional` or `TransactionTemplate` with a transaction manager. |
| Controlling driver, LOBs, batching, fetch size | Directly on JDBC APIs. | Helper APIs provided; direct JDBC/callbacks remain available when needed. |
| Dependencies beyond JDK/driver | No Spring required. | Requires corresponding Spring modules and configuration. |

**Opening takeaway:** Spring JDBC mainly **reduces boilerplate**; it does not automatically turn a slow SQL query into a fast one, create indexes, or enforce row-level access permissions. SQL, schemas, security, pagination, and transaction design remain application responsibilities.

## 2. Distinguishing Four Options Often Lumped Together as “Spring JDBC”

| Technology | Abstraction Level | What the Application Must Still Decide |
|---|---|---|
| **Plain JDBC** (`java.sql`, `javax.sql.DataSource`) | Low-level DB access protocol/API. | All SQL, binding, mapping, connections, exceptions, transactions. |
| **Spring JDBC** (`JdbcTemplate`, `NamedParameterJdbcTemplate`) | Templates/callbacks over JDBC APIs; developer writes SQL. | SQL, mapping, schema, transaction scope, safe data access patterns. |
| **Spring Data JDBC** | Domain-driven aggregate mapping and repositories built on Spring JDBC infrastructure. | Aggregate design, persistence relationships, transactions, custom queries, mapping limits. |
| **Spring Data JPA** | Repositories over JPA/Hibernate ORM or another JPA provider; **not equivalent** to Spring Data JDBC. | Persistence context, entity lifecycles, lazy/eager loading, N+1, flushing, transactions, schema. |

These sit at different levels of abstraction. Never switch from `JdbcTemplate` to JPA just because “we use Spring,” and never describe `Spring Data JDBC` as a stripped-down version carrying all of JPA's ORM behaviors. Spring Data JDBC focuses on **aggregates** without JPA's persistence context or classic lazy loading.

### Boundary Diagram

```mermaid
flowchart TD
    A[Use Case / Application Service] --> B{Data Access Layer}
    B --> C[Plain JDBC]
    B --> D[Spring JdbcTemplate]
    B --> E[Spring Data JDBC Repository]
    D --> F[Spring DataSourceUtils / transaction context]
    E --> F
    C --> G[Connection / PreparedStatement / ResultSet]
    F --> G
    G --> H[JDBC driver]
    H --> I[DBMS]
```

Spring does not remove the `Connection` or `PreparedStatement` layer: it **manages how they are used**. Consequently, JDBC knowledge of SQL, SQL injection, isolation, transaction errors, and connection pools remains essential even if you only write `jdbcTemplate.update(...)`.

## 3. Choose Technology by Context, Not by Line Count

| Context | Typical Preference | Rationale and Limits |
| --- | --- | --- |
| Small standalone tool with a few queries | **Plain JDBC** | Keeps dependencies tiny, lifecycles explicit, easy to learn and control standard APIs. |
| Java library meant for use outside Spring | **Plain JDBC** in core, or APIs taking `DataSource`/`Connection` | Avoids forcing Spring onto every caller. A separate Spring adapter can be offered. |
| Spring application with many SQL-centric DAOs | **Spring JDBC** | Eliminates repetitive resource cleanup, provides consistent transactions and exception translation. |
| Complex reporting SQL, CTEs, window functions, vendor SQL | **JdbcTemplate/NamedParameterJdbcTemplate** or plain JDBC | Preserves SQL control without forcing queries through an ORM. |
| Aggregate CRUD with moderate relationships | **Spring Data JDBC** | Provides repositories and aggregate mapping; requires understanding aggregate graphs and boundaries. |
| Complex entity graphs needing JPA ORM features | **Spring Data JPA** if warranted | Requires managing lazy loading, persistence context, flushing, and ORM overhead. |
| Highly driver-specific JDBC APIs, BLOB streaming, or custom handles | **Plain JDBC**, or `JdbcTemplate` callbacks | Needs vendor-specific APIs and strict connection/LOB lifecycles. |
| High-load services fearing framework overhead | **Measure before choosing** | Network/DB/query costs normally dwarf thin wrappers; never guess whether Spring is fast or slow. |

**No single choice fits every scenario.** Both approaches can coexist: most DAOs use `JdbcTemplate`, while one specialized repository uses `ConnectionCallback` to call driver APIs. The condition is **participating in the exact same transaction**, without creating conflicting connection lifecycles.

## 4. Shared Practice Problem for Both Approaches

This example uses PostgreSQL with reservable inventory. Two changes must belong to **a single transaction**:

1. Deduct `available_qty` for a SKU only if enough stock remains.
2. Insert a row into `inventory_reservations` with a unique `request_key`.

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE inventory_reservations (
    request_key VARCHAR(80) PRIMARY KEY,
    sku VARCHAR(64) NOT NULL REFERENCES inventory_stock(sku),
    reserved_qty INTEGER NOT NULL CHECK (reserved_qty > 0),
    reserved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO inventory_stock (sku, available_qty)
VALUES ('LAPTOP-01', 20);
```

A conditional deduction statement is safer than the “`SELECT available_qty`, check in Java, then `UPDATE`” pattern:

```sql
UPDATE inventory_stock
SET available_qty = available_qty - ?
WHERE sku = ? AND available_qty >= ?;
```

If the update affects `0` rows, the SKU either does not exist or lacks sufficient stock: **never proceed to insert a reservation as if it succeeded**. Keeping the quantity guard inside the `UPDATE` reduces lost-update races under concurrent transactions, while the application must still account for deadlocks, isolation, and use-case idempotency.

`request_key` lets the DBMS reject two reservations sharing the same key, yet **does not make retries fully idempotent by itself**: if a prior call committed and the response dropped, callers must read back and verify the saved reservation before responding to a retry.

## 5. Plain JDBC: Explicit Connection and Transaction Lifecycles

The following example uses **Java 17+** and a configured `DataSource`. It requires no `JdbcTemplate`, managing the connection, two statements, commit, and rollback explicitly:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class PlainInventoryService {
    private final DataSource dataSource;

    public PlainInventoryService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(String key, String sku, int quantity)
            throws SQLException {
        checkInput(key, sku, quantity);

        try (Connection connection = dataSource.getConnection()) {
            // Example contract: starts a fresh transaction;
            // pool must provide connection with autoCommit=true.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                    "Expected autoCommit=true connection at start");
            }
            connection.setAutoCommit(false);

            try {
                String decrease = """
                    UPDATE inventory_stock
                    SET available_qty = available_qty - ?
                    WHERE sku = ? AND available_qty >= ?
                    """;
                try (PreparedStatement ps =
                        connection.prepareStatement(decrease)) {
                    ps.setInt(1, quantity);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new IllegalStateException(
                            "SKU missing or insufficient stock");
                    }
                }

                String insert = """
                    INSERT INTO inventory_reservations
                        (request_key, sku, reserved_qty)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement ps =
                        connection.prepareStatement(insert)) {
                    ps.setString(1, key);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Failed to write reservation");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // close() returns handle to pool or closes physical connection.
        }
    }

    private static void checkInput(
            String key, String sku, int quantity) {
        if (key == null || key.isBlank() || key.length() > 80
                || sku == null || sku.isBlank() || sku.length() > 64
                || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation details");
        }
    }
}
```

**What plain JDBC forces the author to manage:**

- `try-with-resources` must close `PreparedStatement` and `Connection`, never holding `ResultSet`/statements past connection scope.
- Both statements share one `Connection`, placing them in the same transaction after `setAutoCommit(false)`.
- Both `SQLException` and unchecked business errors trigger a **rollback attempt**, preserving the original exception.
- If `rollback()` also fails, `addSuppressed()` keeps cleanup errors without hiding the primary failure.
- `commit()` is called only after both commands succeed; if `commit()` throws due to a dropped connection, **never assume the DBMS definitely rolled back**, because the commit might have succeeded.
- Never blindly call `setAutoCommit(true)` inside `finally` when a transaction might not have rolled back yet, because toggling that flag can trigger an implicit commit per JDBC rules. Return connections to the pool according to verified pool/driver contracts.

When a service grows to many use cases, `try/commit/rollback` blocks repeat across methods; you could write your own transaction runner, yet you still must handle connection state and exceptions cleanly. Spring provides pre-built infrastructure for these concerns, yielding substantial value in larger systems.

## 6. Spring JDBC: Same SQL, Less Resource-Management Boilerplate

When an application already uses Spring with a properly configured `DataSource` and transaction manager, you can separate **repositories owning SQL** from **services owning transaction boundaries**.

### Repository Using `JdbcTemplate`

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class SpringInventoryRepository {
    private final JdbcTemplate jdbc;

    public SpringInventoryRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void decreaseStock(String sku, int quantity) {
        int updated = jdbc.update("""
            UPDATE inventory_stock
            SET available_qty = available_qty - ?
            WHERE sku = ? AND available_qty >= ?
            """, quantity, sku, quantity);

        if (updated != 1) {
            throw new IllegalStateException(
                "SKU missing or insufficient stock");
        }
    }

    public void insertReservation(
            String key, String sku, int quantity) {
        int updated = jdbc.update("""
            INSERT INTO inventory_reservations
                (request_key, sku, reserved_qty)
            VALUES (?, ?, ?)
            """, key, sku, quantity);

        if (updated != 1) {
            throw new IllegalStateException(
                "Failed to write reservation");
        }
    }
}
```

`JdbcTemplate.update(...)` creates, binds, executes, and closes statements, and participates in Spring-managed connection handling. JDBC `SQLException`s pass through **Spring's exception translation** into appropriate `DataAccessException` types; hence the repository does not declare `throws SQLException` here.

### Service Using `@Transactional`

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringInventoryService {
    private final SpringInventoryRepository repository;

    public SpringInventoryService(SpringInventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(String key, String sku, int quantity) {
        if (key == null || key.isBlank() || key.length() > 80
                || sku == null || sku.isBlank() || sku.length() > 64
                || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation details");
        }

        repository.decreaseStock(sku, quantity);
        repository.insertReservation(key, sku, quantity);
    }
}
```

In a standard Spring transaction setup, calling public `reserve()` **through the Spring proxy** starts or joins a transaction per configuration, both `JdbcTemplate` calls share the transaction-bound connection, and Spring commits on success or rolls back when an unchecked exception is thrown.

**Prerequisites:** a `PlatformTransactionManager` matching the exact `DataSource` used by `JdbcTemplate`; annotation processing enabled; and calls routed through the proxy/transaction interceptor. Merely placing `@Transactional` on an object instantiated manually with `new` **does not start a transaction**. Never assume the Spring example above works without verifying bean wiring.

With PostgreSQL and this schema, both implementations express identical transactional intent. The difference is that **Spring handles most resource lifecycles and transaction plumbing**; the application still chooses the SQL, operation ordering, retry policy, and write permissions.

## 7. DataSource and Transaction Manager Must Match

`@Transactional` is **a contract with Spring infrastructure**, not a built-in JVM or JDBC driver feature. When not relying on auto-configuration, wire the components as follows:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;

@Configuration
@EnableTransactionManagement
public class JdbcConfiguration {
    @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }
}
```

This example **assumes a `DataSource` bean already exists** for Spring to inject. It is intended for manual configuration—do not copy it verbatim into a Spring Boot app that **already auto-creates `JdbcTemplate`/transaction manager** without checking for bean conflicts. `JdbcTransactionManager` is Spring JDBC's choice for local transactions on one `DataSource` with commit/rollback exception translation; `DataSourceTransactionManager` is another class in the same family. Verify APIs and configuration conventions for your Spring version.

**Runtime verification points:**

1. `JdbcTemplate` and the transaction manager reference **the exact same `DataSource`** (or the same underlying target `DataSource` through a supported proxy).
2. Repositories are Spring-managed and services are called via **proxies carrying transaction advice**, never via `new SpringInventoryService(...)` outside the container.
3. `DataSource` has a pool sized appropriately for request concurrency, transactions, timeouts, and DBMS limits.
4. Services finish work promptly before returning; never hold connections across external HTTP requests or out-of-transaction async callbacks.

`DataSourceTransactionManager`/`JdbcTransactionManager` manages **local JDBC transactions** on connections of one `DataSource`. If a use case touches **two `DataSource`s** or calls external systems over HTTP, adding `@Transactional` alone **does not** guarantee cross-resource atomicity. When needed, evaluate JTA/XA where supported or outbox/saga patterns with idempotency.

## 8. Differences in Handling `ResultSet` and Row Mapping

Plain JDBC typically writes explicit loops:

```java
List<StockView> found = new ArrayList<>();
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT sku, available_qty FROM inventory_stock " +
        "WHERE sku LIKE ? ORDER BY sku LIMIT ?")) {
    ps.setString(1, pattern);
    ps.setInt(2, maxRows);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            found.add(new StockView(
                rs.getString("sku"),
                rs.getInt("available_qty")));
        }
    }
}
```

`StockView` is an application-defined DTO. `maxRows` must be validated against bounds, and `pattern` must follow the `LIKE` contract (literal match vs. wildcards). With Spring JDBC, extract mapping into a `RowMapper<T>`:

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

record StockView(String sku, int availableQty) {}

@Repository
public class StockReadRepository {
    private final JdbcTemplate jdbc;

    public StockReadRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<StockView> search(String pattern, int limit) {
        if (pattern == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid search criteria");
        }

        return jdbc.query("""
            SELECT sku, available_qty
            FROM inventory_stock
            WHERE sku LIKE ?
            ORDER BY sku
            LIMIT ?
            """,
            (rs, rowNumber) -> new StockView(
                rs.getString("sku"),
                rs.getInt("available_qty")),
            pattern, limit);
    }
}
```

`JdbcTemplate.query(...)` manages `PreparedStatement` and `ResultSet`, invoking `RowMapper` for each row. The mapper reads only the **current** row, never calls `rs.next()`, and **never closes** `ResultSet`/`Connection`. Results materialize into `List<StockView>`, suitable for bounded row counts. For massive datasets, avoid unbounded `List`s; use pagination or streaming/callbacks with clear resource lifecycles.

### When Results Can Be Empty

In plain JDBC:

```java
try (ResultSet rs = ps.executeQuery()) {
    if (!rs.next()) {
        return Optional.empty();
    }
    return Optional.of(new StockView(
        rs.getString("sku"),
        rs.getInt("available_qty")));
}
```

This snippet belongs inside a method returning `Optional<StockView>`. With `JdbcTemplate.queryForObject(...)`, Spring throws `EmptyResultDataAccessException` on **zero rows** and `IncorrectResultSizeDataAccessException` on **more than one row**:

```java
StockView item = jdbc.queryForObject(
    "SELECT sku, available_qty FROM inventory_stock WHERE sku = ?",
    (rs, rowNum) -> new StockView(
        rs.getString("sku"),
        rs.getInt("available_qty")),
    sku);
```

When “no record” is normal, use `query(...)` and map 0/1 rows to `Optional`, or catch `EmptyResultDataAccessException` specifically per your repository contract. **Never catch `DataAccessException` broadly and return empty**, because that hides timeouts, connection drops, and SQL bugs.

## 9. When Is `NamedParameterJdbcTemplate` Truly Helpful?

For SQL with many placeholders, positional indices 1, 2, 3 make editing filters error-prone. `NamedParameterJdbcTemplate` lets you write `:sku`, `:quantity`, and `:requestKey` instead of `?` inside SQL strings and translates them into JDBC parameters underneath:

```java
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public class NamedStockRepository {
    private final NamedParameterJdbcTemplate named;

    public NamedStockRepository(NamedParameterJdbcTemplate named) {
        this.named = named;
    }

    public int decrease(String sku, int quantity) {
        String sql = """
            UPDATE inventory_stock
            SET available_qty = available_qty - :quantity
            WHERE sku = :sku AND available_qty >= :quantity
            """;

        var parameters = new MapSqlParameterSource()
            .addValue("quantity", quantity)
            .addValue("sku", sku);

        return named.update(sql, parameters);
    }
}
```

Here `:quantity` appears **twice** yet is supplied once by name. Spring still uses value binding; it **never** interpolates user strings directly into SQL. Named parameters are especially readable when multiple optional filters coexist.

However, `:columnName` cannot bind a **dynamic column name**, just as `ORDER BY ?` in JDBC cannot bind identifiers. For user-selected table names, column names, `ASC/DESC` directions, or SQL fragments, still enforce a **server-side allowlist** rather than concatenating arbitrary strings.

`NamedParameterJdbcTemplate` also supports collection expansion for `IN (:ids)`. While handy, you must guard empty sets, cap list lengths, respect DBMS parameter limits, and watch query size. For thousands of IDs, consider temporary tables, joins, or chunked loads instead of giant `IN` clauses.

## 10. Exception Translation: `SQLException` vs. `DataAccessException`

Plain JDBC declares or catches `SQLException`, classifying via `SQLState`, `getErrorCode()`, and subclasses like `SQLTimeoutException`. Spring JDBC adds an **exception translation** layer converting JDBC failures into unchecked subclasses of `org.springframework.dao.DataAccessException`, such as:

| Scenario | Plain JDBC | Spring JDBC (Example Exception Types) |
| --- | --- | --- |
| Unique key violation | `SQLException` with SQLState/vendor code. | `DuplicateKeyException` or another `DataIntegrityViolationException` subclass when recognized by translator. |
| FK/check violation | Driver-specific `SQLException`. | `DataIntegrityViolationException` when recognized. |
| No rows in `queryForObject` | Handle `rs.next()==false` manually. | `EmptyResultDataAccessException`, not `SQLException`. |
| Bad SQL or missing table | `SQLException`. | `BadSqlGrammarException` when recognized. |
| Cannot connect to DB | `SQLException` or connection subclass. | Possibly `CannotGetJdbcConnectionException`. |
| Statement timeout | `SQLTimeoutException` or driver error. | Possibly `QueryTimeoutException`. |

**Never hardcode assumptions that a given error code always maps to one exact Spring subclass.** Translation depends on the translator, driver, SQLState, and vendor error code. This matters greatly when migrating DBMSs or upgrading drivers.

### Why Are Unchecked Exceptions Helpful for Transactions?

Spring's traditional transaction default rolls back when a `@Transactional` method throws `RuntimeException` or `Error`, whereas **checked** exceptions do not trigger rollback automatically without additional rules. Because `DataAccessException` is unchecked, SQL failures from `JdbcTemplate` trigger rollback naturally:

```java
@Transactional
public void reserve(String key, String sku, int quantity) {
    repository.decreaseStock(sku, quantity);
    repository.insertReservation(key, sku, quantity);
    // If insert throws DataAccessException, transaction rolls back by default.
}
```

If your service throws a checked exception indicating rollback is needed, configure an explicit rule such as `@Transactional(rollbackFor = SomeCheckedException.class)` or a global rollback policy per your Spring version. Never assume every checked exception rolls back under every configuration.

**Dangerous mistake:** catching `DataAccessException` inside the service and **not rethrowing**, which causes the interceptor to see a normal return and potentially commit earlier changes. If an error may genuinely be ignored, use an explicit transaction mechanism such as a savepoint or rollback-only state, never just logging and continuing.

## 11. `@Transactional` Does Not Automatically Apply to Every Call

One of the largest differences between plain JDBC and Spring JDBC is that **transaction boundaries can be controlled via proxies/interceptors** rather than visible `commit/rollback` calls in every method. This removes boilerplate, yet requires understanding activation rules.

### Cases Where Transactions Easily Fail to Run as Expected

| Situation | Problem | Fix |
| --- | --- | --- |
| Calling method on `new SpringInventoryService(...)` | Object is not Spring-managed; bypasses transaction proxy. | Obtain the Spring bean from the container and call through it. |
| Calling `this.reserve(...)` inside the same object | **Self-invocation** usually skips the proxy in default AOP proxy mode. | Move entry point to another bean or use programmatic transactions where needed. |
| Putting `@Transactional` on a `private` method called internally | Does not pass through the proxy. | Place boundary on service methods invoked through the proxy. |
| Annotating methods of a `final` class when class-based proxies are used | Spring cannot subclass a `final` class. | Avoid `final` with class-based proxies, or pick compatible architecture/proxy settings. |
| Service uses transaction manager for DataSource A; repository uses DataSource B | Two connections do not share a local transaction. | Wire the exact same target `DataSource` and verify transaction manager. |
| Calling `DataSource.getConnection()` directly inside a transaction bypassing Spring | May borrow **another connection** not bound to the current transaction. | Use `JdbcTemplate`, `DataSourceUtils`, or supported integration. |
| Catching, swallowing exception, and returning normally | Interceptor may commit despite a failed step. | Rethrow or mark rollback-only per explicit business decision. |
| Assuming all checked exceptions roll back automatically | Default rollback rules generally exclude checked exceptions. | Declare `rollbackFor` or configure transaction policy accurately. |
| Running JDBC on a new async thread | Thread-bound transaction context does not propagate automatically. | Give each async task its own transaction boundary. |

Illustrative proxy sequence:

```mermaid
sequenceDiagram
    participant Client as API / Job
    participant Proxy as Spring transaction proxy
    participant Service as InventoryService
    participant Repo as JdbcTemplate repository
    participant DB as DBMS
    Client->>Proxy: reserve(key, sku, qty)
    Proxy->>DB: Begin/join transaction
    Proxy->>Service: reserve(...)
    Service->>Repo: decreaseStock(...)
    Repo->>DB: UPDATE inventory_stock
    Service->>Repo: insertReservation(...)
    Repo->>DB: INSERT reservation
    alt No error
        Service-->>Proxy: return
        Proxy->>DB: commit
    else RuntimeException / DataAccessException
        Service--xProxy: exception
        Proxy->>DB: rollback
    end
```

**A common propagation pitfall:** when two Spring services carry default `@Transactional(REQUIRED)` and calls go through proxies, service B normally **joins A's transaction**. If B sets `REQUIRES_NEW`, it starts an **independent** transaction (possibly on another connection); B's commit is not automatically rolled back if A fails. It is not a tool for creating “shared atomic steps” between A and B.

When an inner component marks a transaction **rollback-only** yet the outer component still tries to commit, Spring throws `UnexpectedRollbackException` to prevent falsely assuming success. With `NESTED` or savepoints, support depends on the transaction manager and driver. Never apply propagation modes mechanically without matching business requirements.

## 12. `TransactionTemplate`: Explicit Alternative to AOP

When proxies are awkward to reason about—such as in callbacks, CLI jobs, or multi-branch workflows—Spring provides `TransactionTemplate` to declare transaction boundaries **in code** while still leveraging `PlatformTransactionManager`:

```java
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public class ProgrammaticInventoryService {
    private final TransactionTemplate transactions;
    private final SpringInventoryRepository repository;

    public ProgrammaticInventoryService(
            PlatformTransactionManager manager,
            SpringInventoryRepository repository) {
        this.transactions = new TransactionTemplate(manager);
        this.repository = repository;
    }

    public void reserve(String key, String sku, int quantity) {
        // In real apps, validate all inputs before writing to DB.
        if (quantity <= 0 || key == null || key.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid input");
        }

        transactions.executeWithoutResult(status -> {
            repository.decreaseStock(sku, quantity);
            repository.insertReservation(key, sku, quantity);
        });
    }
}
```

`TransactionTemplate` makes transaction start/end points explicit and avoids proxy pitfalls in non-proxied call paths. That **does not mean the application can use just any transaction manager**: repositories must still hit the `DataSource` bound to that manager. `TransactionTemplate` also does not solve two-DBMS atomicity, uncertain commit outcomes, or business retries. In the example above, add `request_key` and `sku` length checks matching section 6 before deploying.

### Never Mix Manual Transactions with the Transaction Manager

If a Spring method already runs under `@Transactional`, **never** casually invoke:

```java
// WRONG when Spring's transaction manager owns the connection:
connection.setAutoCommit(false);
// ... and manually committing/rolling back in the repository ...
connection.commit();
```

Those calls corrupt transaction state Spring believes it owns. To customize isolation, read-only status, or propagation, configure them at **the transaction boundary** via annotations or `TransactionDefinition`—never let a DAO mutate them mid-flight.

## 13. Needing Specialized JDBC APIs: Paths Still Exist Inside Spring

`JdbcTemplate` does not force every SQL call through simple `update()` or `query()` overloads. When deeper `Connection` access is needed, use its callback:

```java
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class DriverAwareRepository {
    private final JdbcTemplate jdbc;

    public DriverAwareRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int decrementWithJdbc(
            String sku, int quantity) {
        Integer affected = jdbc.execute(
            (ConnectionCallback<Integer>) connection -> {
                try (PreparedStatement ps = connection.prepareStatement(
                        "UPDATE inventory_stock " +
                        "SET available_qty = available_qty - ? " +
                        "WHERE sku = ? AND available_qty >= ?")) {
                    ps.setInt(1, quantity);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);
                    return ps.executeUpdate();
                }
            });
        return affected == null ? 0 : affected;
    }
}
```

This runs plain JDBC APIs **inside a callback** managed by `JdbcTemplate`. The connection is supplied by Spring infrastructure and may participate in an active Spring transaction. **Never call `connection.close()`, `commit()`, or `rollback()` inside the callback** when the caller/transaction manager owns the connection.

Alternatively, when integrating legacy JDBC code that needs to borrow connections inside Spring-managed methods:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import org.springframework.jdbc.UncategorizedSQLException;
import org.springframework.jdbc.datasource.DataSourceUtils;

static int countRows(DataSource dataSource) {
    Connection connection = DataSourceUtils.getConnection(dataSource);
    String sql = "SELECT COUNT(*) FROM inventory_stock";
    try {
        try (PreparedStatement ps = connection.prepareStatement(sql);
             var rows = ps.executeQuery()) {
            if (!rows.next()) {
                throw new IllegalStateException(
                    "COUNT(*) returned no rows");
            }
            return rows.getInt(1);
        }
    } catch (SQLException failure) {
        throw new UncategorizedSQLException("countRows", sql, failure);
    } finally {
        DataSourceUtils.releaseConnection(connection, dataSource);
    }
}
```

`DataSourceUtils.getConnection()`/`releaseConnection()` understand connections bound by Spring to the current transaction thread. They are therefore much safer than raw `dataSource.getConnection()`/`connection.close()` in legacy code joining Spring transactions. This snippet uses `UncategorizedSQLException` to avoid hiding errors; real applications should use an appropriate **`SQLExceptionTranslator`** for richer classification, or simply prefer `JdbcTemplate`.

**Rule:** never borrow a connection with `DataSourceUtils` and then close it with plain-JDBC `try (Connection c = ...)` while Spring owns the transaction. Stick to the matching acquire/release pair, and never pass connections or thread-bound transactions across threads arbitrarily.

## 14. Batching, Generated Keys, and Streaming: Does Spring Help?

Spring JDBC wraps many standard JDBC features, yet developers must still understand the **outputs, limits, and lifecycles** of each API.

### 14.1. Batch DML

In plain JDBC, `PreparedStatement.addBatch()` and `executeBatch()` submit multiple parameter sets together. Spring JDBC provides `JdbcTemplate.batchUpdate(...)`:

```java
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import org.springframework.jdbc.core.BatchPreparedStatementSetter;
import org.springframework.jdbc.core.JdbcTemplate;

record ReservationLine(
    String requestKey, String sku, int quantity
) {}

public class ReservationBatchWriter {
    private final JdbcTemplate jdbc;

    public ReservationBatchWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int[] insertMany(List<ReservationLine> input) {
        List<ReservationLine> lines = List.copyOf(input);
        return jdbc.batchUpdate("""
            INSERT INTO inventory_reservations
                (request_key, sku, reserved_qty)
            VALUES (?, ?, ?)
            """,
            new BatchPreparedStatementSetter() {
                @Override
                public int getBatchSize() {
                    return lines.size();
                }

                @Override
                public void setValues(PreparedStatement ps, int i)
                        throws SQLException {
                    ReservationLine line = lines.get(i);
                    ps.setString(1, line.requestKey());
                    ps.setString(2, line.sku());
                    ps.setInt(3, line.quantity());
                }
            });
    }
}
```

This only illustrates **inserting reservations**; it does not perform stock deduction. If business rules require both steps atomically, they must run inside **a single transaction** with affected-row checks. `batchUpdate` does not turn disparate commands into a shared transaction without a proper boundary.

`int[]` values may contain updated row counts or special constants such as `Statement.SUCCESS_NO_INFO`. When a batch fails, drivers may throw `BatchUpdateException`, which Spring translates into a matching `DataAccessException`; **never assume the entire batch rolls back under auto-commit or if the DBMS/driver lacks expected transaction support**.

### 14.2. Auto-Generated Keys

Plain JDBC offers `PreparedStatement.RETURN_GENERATED_KEYS` and `getGeneratedKeys()`; Spring JDBC provides `KeyHolder`, `GeneratedKeyHolder`, and `SimpleJdbcInsert` for suitable scenarios. Still, DBMSs differ in key-returning capabilities and conventions; never assume one Spring API always generates identical SQL or retrieves complex keys without configuration.

For example, our `inventory_reservations` table uses an **application-generated `request_key`** as primary key, needing no `getGeneratedKeys()`. If another schema uses `BIGINT GENERATED ... AS IDENTITY`, pick a key-retrieval API confirmed to work with your driver. **Designing business/idempotency keys** remains independent of auto-generated key retrieval.

### 14.3. Reading in Bulk Does Not Mean Loading Everything into RAM

`JdbcTemplate.query(..., RowMapper)` normally returns a `List`. For queries yielding millions of rows, that structure consumes heavy memory. You can use `RowCallbackHandler` to process row by row while the template manages resources:

```java
import java.util.function.Consumer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowCallbackHandler;

public class StockFeedReader {
    private final JdbcTemplate jdbc;

    public StockFeedReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void forEachStock(Consumer<StockView> consumer) {
        jdbc.query(
            "SELECT sku, available_qty FROM inventory_stock ORDER BY sku",
            (RowCallbackHandler) rs -> consumer.accept(
                new StockView(
                    rs.getString("sku"),
                    rs.getInt("available_qty"))));
    }
}
```

`RowCallbackHandler.processRow` **never** calls `rs.next()`, never retains `ResultSet` for later, and never closes the connection. The code above processes each row during callback execution, yet **does not guarantee the server streams row by row instead of buffering all rows in the driver**. True streaming on a specific DBMS/driver often requires configuring `fetchSize`, ResultSet type, and transaction/auto-commit scope—for example, PostgreSQL requires specific conditions for server-side cursors. Always measure real memory and latency.

**Never issue HTTP calls or very slow work per row inside a callback while holding a connection/transaction**, as that prolongs pool checkouts and holds snapshots/locks. When exporting large datasets externally, apply rate limiting, retries, and pagination/chunking.

## 15. How Does Spring Data JDBC Differ from `JdbcTemplate` and Spring Data JPA?

This is the next abstraction step—**not a requirement** when using Spring JDBC. If application code consists mainly of CRUD on stable **aggregates**, Spring Data JDBC offers repository interfaces and object-to-table mapping.

Illustrative example for **another standalone table**:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.repository.CrudRepository;

@Table("catalog_products")
record CatalogProduct(@Id Long id, String name) {}

public interface CatalogProductRepository
        extends CrudRepository<CatalogProduct, Long> {}
```

This snippet requires **Spring Data JDBC** dependencies/configuration and a matching `catalog_products` table. `id=null` signals a new entity under standard mapping conventions; when supplying application-assigned IDs, review the new-entity detection strategy. Do not drop this interface into a project containing only `spring-jdbc` expecting it to run automatically.

| Need | `JdbcTemplate` / Spring JDBC | Spring Data JDBC | Spring Data JPA |
| --- | --- | --- | --- |
| Writing arbitrary SQL with joins/CTEs | Very direct. | Custom queries allowed, though not necessarily simplest for every report. | Offers JPQL/native SQL; watch ORM mapping and performance. |
| Simple aggregate CRUD | Write SQL and `RowMapper` manually. | Built-in aggregate mapping and repositories. | Entity/repository support per JPA semantics. |
| Automatic dirty tracking in persistence context | No. | Unlike JPA's persistence context model. | Yes, per JPA provider mechanics. |
| JPA-style lazy loading of associations | Not built-in. | No default JPA-equivalent lazy loading. | Supported, with N+1/session-lifetime risks. |
| DBMS-specific query tuning | Direct SQL control. | Must check query/mapping support and escape hatches. | Native SQL possible, though watch entity-mapping interactions. |
| Learning/controlling JDBC resources | Transparent via templates/callbacks or raw JDBC. | Adds mapping/repository layer. | Introduces broader ORM concepts. |

In Spring Data JDBC, **aggregate boundaries** are crucial: saving an aggregate root can affect child entities per Spring Data JDBC mapping rules. Never assume mutating one child collection emits only a minimal `UPDATE` like hand-written JDBC; inspect executed SQL and migrations.

**Rule of thumb:** if you frequently want direct control over SQL and query plans, `JdbcTemplate` is a strong fit. If you only need straightforward aggregate CRUD and accept the mapping model, Spring Data JDBC reduces code further. JPA fits a different class of problems—never pick it merely because it “has more features.”

## 16. Performance: Fewer Lines of Java Do Not Mean Fewer SQL Round-Trips

When both implementations send **identical SQL through the same driver and `DataSource`**, major costs typically live in DBMS execution, I/O, locking, result payload size, and pool contention. `JdbcTemplate` still prepares, binds, and executes statements; it does not eliminate SQL round-trips, add indexes, or choose better execution plans.

| Cost Component | What to Measure or Check | Plain JDBC vs. Spring |
| --- | --- | --- |
| Borrowing connection | Pool wait time, active/idle/pending connections. | Both can share the same pool; misconfiguration slows both. |
| Parse/prepare statement | Driver statement cache, server prepare, SQL text. | Template does not force plan caching; SQL/driver still govern. |
| DBMS execution | `EXPLAIN`/query plan, indexes, locks, buffer reads, row counts. | SQL and indexes matter far more than JDBC caller class names. |
| Network | SQL round-trips, rows and columns returned. | Two `update()` calls remain two logical round-trips; template never auto-merges them. |
| Mapping | DTO allocations, type conversions, GC. | `RowMapper` adds minor Java overhead; measure on real workloads if suspect. |
| Batching | `addBatch`/`executeBatch`, `batchUpdate`, driver rewrite. | Spring wraps API; throughput and limits remain JDBC/DBMS-driven. |
| Streaming | `fetchSize`, transactions, cursors, `ResultSet` lifetime. | Both require driver knowledge; callbacks do not fix buffering alone. |

A fair experiment runs both implementations on **identical JDK version, JDBC driver, database, schema, indexes, pool, payloads, and transaction semantics**, then measures:

- Use-case p50/p95/p99 latency, throughput, and queries per request.
- Connection checkouts, pool wait time, active connections.
- SQL execution time, actual row counts, query plans, buffer reads, lock waits.
- CPU, heap, allocations, GC, and large-result mapping time.
- Timeout, deadlock, retry, and rollback rates.

**Never benchmark just one pass on a dev laptop.** JIT warm-up, DBMS data caches, pooling, network variance, and data skew can make one option look artificially faster in short runs. To claim “Spring JDBC is slower than plain JDBC,” isolate wrapper overhead from differences in SQL, schemas, and configuration.

### Distinguishing Performance from Maintenance Cost

Spring JDBC's major advantage often lies in **cutting boilerplate and standardizing transaction/error mapping**. Across 40 DAOs, eliminating manual `try-with-resources` blocks reduces cleanup leaks, missed rollbacks, and inconsistent mapping. That is an engineering benefit measured in **development velocity, defect rates, and testability**, not merely milliseconds.

Conversely, for a tiny pure-Java library, pulling in a Spring container, proxies, and heavy dependencies just to run two SQL queries adds **deployment complexity** without commensurate value.

## 17. Security and Correctness Do Not Change When Adding Spring

Spring JDBC makes parameter binding convenient, yet never replaces JDBC security rules:

1. **User inputs are data, never SQL.** Use `?` or `:namedParameter`. Never concatenate emails, SKUs, or arbitrary filters into SQL.
2. **Table/column names and sort directions cannot bind as values.** For dynamic SQL, map client choices against a server-controlled **allowlist** of identifiers and `ASC`/`DESC`.
3. **Record-level authorization remains mandatory.** A parameterized query taking an unchecked `tenant_id` from the client still leaks another tenant's data.
4. **DB roles must follow least privilege.** `@Transactional` never restricts permissions of the pool's DB account; control `GRANT`/schemas and row-level security where needed.
5. **Keep sensitive information out of logs.** Both `SQLException` and `DataAccessException` can reveal table/column names, SQL, or driver details; never return raw exceptions to HTTP clients.
6. **Never share connections across threads.** Spring transactions are bound to execution contexts/threads, and `Connection` holds mutable session/transaction state.
7. **Never assume every retry is safe.** If a response drops during `commit()`, clients do not know whether the transaction committed; use `request_key`/idempotency and reconcile state in a fresh transaction.

Furthermore, `@Transactional(readOnly = true)` is primarily **a transaction hint/setting** whose enforcement depends on the transaction manager and DBMS—**not an authorization control**. Never use it in place of `GRANT SELECT` or data access checks.

**Spring Security and Spring JDBC have distinct responsibilities:** Spring Security handles authentication/authorization in the app; Spring JDBC executes SQL. A repository filtering by `tenant_id` is safe only when that tenant was bound from an authenticated user/role or enforced by DBMS policies. Being part of Spring does not enforce that binding automatically.

## 18. Comparative Testing Across Both Implementations

Mocking JDBC verifies parameter positions or mappers, yet never proves transactions actually roll back. Run **integration tests** on the exact deployed DBMS/driver (e.g., PostgreSQL in a test container) and invoke through the real Spring bean/proxy.

| Scenario | Plain JDBC Must Verify | Spring JDBC Must Verify |
| --- | --- | --- |
| Successful reservation | Stock decreases by `quantity`, reservation inserted, commits cleanly. | Two `JdbcTemplate.update` calls share one transaction with equivalent result. |
| Missing SKU or insufficient stock | No reservation added; `IllegalStateException` triggers rollback. | Repository runtime exception makes `@Transactional` roll back. |
| Duplicate `request_key` | Stock deduction rolls back; no double deduction. | `DataAccessException` propagates; first step does not commit. |
| Driver connection loss in `executeUpdate()` | Broken handle not reused; preserves `SQLException` and rollback failure if any. | `DataAccessException` not swallowed; pool/transaction manager handles cleanly. |
| Lost response during `commit()` | Do not assume rollback; reconcile via business key. | Same—do not infer outcome solely from Spring exception type. |
| Non-existent SKU lookup | `rs.next()==false` handled cleanly. | `query` returns empty or `queryForObject` throws `EmptyResultDataAccessException`. |
| Multiple rows matching filter | Each row mapped properly; `ResultSet` closed. | `RowMapper` never calls `next()`; data returned accurately. |
| Batching many reservations | `executeBatch` counts checked; proper transaction wrapping. | `batchUpdate` and update counts checked similarly. |
| Internal `this.reserve()` call | No proxy involved; manual transaction still controlled by code. | Test exposes `@Transactional` being skipped by self-invocation. |
| Service using wrong `DataSource` | Two connections do not share a local transaction. | Spring transaction manager does not cover another `DataSource`. |
| Concurrent requests | No shared mutable `Connection` or `PreparedStatement`. | No `ResultSet` held past callback; clean pool and transaction contexts. |
| Large row payloads | Appropriate pagination or cursor/fetch size. | Callbacks/`RowMapper` still require row limits and driver-buffering checks. |

### Watch Out for Test-Wrapping Transactions

In the Spring ecosystem, an integration test marked `@Transactional` is often rolled back automatically by the test framework after each test. While helpful for **data isolation**, it can conceal whether the service actually **commits** or how transactions behave in production.

To verify service commit/rollback boundaries directly, structure tests intentionally: invoke the service from **outside a test-managed transaction**, wait for the method to finish, and inspect state using **a fresh connection/transaction**, or use framework test-transaction controls explicitly. Never rely solely on asserting how many times a mocked `jdbc.update(...)` was called.

### Minimum Measurements to Keep

Run the same use case on both implementations and compare:

- DB state before and after the transaction.
- Failure on **step two**, proving step one rolled back.
- Connection/transaction context observed in the repository (using safe test diagnostics; never log credentials).
- SQL statement count and total latency.
- Pool state after errors, ensuring zero leaked connections or unclosed transactions.

When testing against a different DB than production (e.g., H2 instead of PostgreSQL), remember SQL dialects, locking, isolation, generated keys, and exception translation can differ. For transaction- or SQL-sensitive logic, **integration tests on the exact DBMS type** are far more reliable than lightweight substitutes.

## 19. Incremental Migration from Plain JDBC to Spring JDBC

You do not have to rewrite every DAO at once. A safe migration typically proceeds in steps:

1. **Scope use cases and transactions.** Map which SQL statements must share a single connection/transaction; check whether DAOs currently commit manually or open extra connections.
2. **Keep SQL and schemas unchanged first.** Avoid simultaneously swapping frameworks, queries, DDL, and mapping logic unnecessarily—it obscures root causes of bugs.
3. **Configure a single `DataSource` and transaction manager properly.** Back it with a stable pool; in Spring Boot, inspect existing auto-configured beans before adding manual config.
4. **Migrate one small DAO to `JdbcTemplate`.** Verify parameter binding, mapping, `NULL`s, update counts, and empty-result behavior.
5. **Place transaction boundaries in services.** Choose `@Transactional` or `TransactionTemplate`; remove manual `commit/rollback` from repositories.
6. **Integrate remaining legacy JDBC.** When raw connections are needed inside Spring transactions, prefer `JdbcTemplate` callbacks or properly paired `DataSourceUtils`.
7. **Standardize error handling.** Transition from catching `SQLException` to an explicit `DataAccessException` policy; never swallow errors and let transactions commit.
8. **Verify on a real DBMS.** Test happy paths, second-step failures, duplicate keys, timeouts, and rollbacks.
9. **Measure before/after performance.** Compare SQL counts, query plans, pool wait times, latency, memory, and mapping overhead.
10. **Delete legacy code once equivalence is proven.** Never leave two parallel transaction styles writing the same tables under conflicting rules without an intentional design.

### Final Decision Checklist

| If the answer is... | Preferred Direction |
| --- | --- |
| “I need a tiny library with zero Spring dependencies and simple lifecycles.” | Plain JDBC. |
| “My app already uses Spring; I want to keep SQL control while cutting boilerplate.” | `JdbcTemplate`. |
| “My SQL has many placeholders and filters and needs better readability.” | `NamedParameterJdbcTemplate`. |
| “I want Spring transactions, but prefer boundaries expressed directly in code.” | `TransactionTemplate`. |
| “I need vendor-specific JDBC APIs inside a Spring transaction.” | `JdbcTemplate.execute(ConnectionCallback)` or `DataSourceUtils`. |
| “I have a stable aggregate CRUD model and want repository mapping.” | Evaluate Spring Data JDBC. |
| “I want JPA persistence contexts, entity lifecycles, and lazy loading.” | Evaluate Spring Data JPA along with ORM trade-offs. |
| “I need non-blocking reactive DB I/O.” | Evaluate R2DBC separately; **JDBC remains a blocking API**, and Spring JDBC does not make it non-blocking reactive. |

## 20. Takeaways

**Plain JDBC** excels when you need minimal dependencies, completely explicit connection lifecycles, or deep driver-API control. **Spring JDBC** excels when an application already uses Spring and has many SQL-centric repositories: `JdbcTemplate`, `NamedParameterJdbcTemplate`, and `RowMapper` eliminate boilerplate, while `PlatformTransactionManager`, `@Transactional`, or `TransactionTemplate` centralize transaction management. Spring Data JDBC is a **distinct** mapping/repository layer—neither mandatory for Spring JDBC nor equivalent to JPA.

Both approaches rest on **the same JDBC fundamentals**: SQL must be parameterized, `Connection`s must have clear owners, transactions need explicit boundaries, resources must close on time, and errors must reach layers equipped to handle them. Spring reduces **ceremony-related mistakes**, yet will never fix unoptimized SQL, enforce missing access controls, or make blind retries after commit errors safe. Choose based on **architecture, query needs, transaction complexity, testability, and performance measurements**, rather than shorter code or framework popularity alone.
