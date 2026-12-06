# Coordinating JDBC DAOs with Spring-Managed Transactions

In plain JDBC, a business operation spanning multiple SQL statements typically has to manage `Connection.setAutoCommit(false)`, `commit()`, and `rollback()` manually. When an application uses the **Spring Framework**, transaction boundary management can be delegated to **Spring transaction management**. The Service layer then declares `@Transactional`, while DAOs focus on parameterized SQL, `ResultSet` mapping, and verifying update counts.

The critical requirement goes beyond adding an annotation. For operations across `InventoryDao`, `OrderDao`, and `OrderItemDao` to truly belong to **the same transaction**, the DAOs must **acquire and use the JDBC connection that Spring bound to the current transaction**. `JdbcTemplate` does this automatically via Spring's infrastructure; manually written JDBC DAOs must use `DataSourceUtils` or a compatible abstraction. If a DAO calls `dataSource.getConnection()` directly and commits on a separate connection, `@Transactional` on the Service may **fail to cover** that operation.

This lesson belongs to the **Spring Integration** chapter of the **JDBC** module, focusing on coordinating JDBC DAOs using standard `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` APIs alongside Spring JDBC/transaction components. Examples use **Java 17+**, Spring JDBC with a local JDBC transaction manager, and relational SQL. Spring is an external library/framework, not part of Java SE or the JDBC specification.

After this lesson, you will be able to:

- Explain the relationship among `@Transactional`, `PlatformTransactionManager`, `JdbcTransactionManager`/`DataSourceTransactionManager`, and `DataSource`.
- Coordinate multiple `JdbcTemplate`-based DAOs inside **the same Service transaction**.
- Write a plain-JDBC DAO participating in Spring transactions via `DataSourceUtils.getConnection(...)` and `releaseConnection(...)`.
- Distinguish default rollback for **unchecked exceptions** from configured rollback for **checked `SQLException`**.
- Identify scenarios where proxies, self-invocation, multiple DataSources, `REQUIRES_NEW`, and asynchronous work break intended transaction boundaries.
- Test success paths, rollbacks, update counts, generated keys, and concurrent operations on a real database.

## 1. The Problem: Multiple DAOs, One Order Placement Operation

Placing an order requires three steps:

1. Check and deduct stock for each SKU.
2. Insert the parent order record and obtain the DB-generated `order_id`.
3. Insert order line items with a foreign key referencing the order.

These steps must form **a single unit of business work**: either all changes commit, or all uncommitted changes roll back on failure.

```text
                      HTTP / Controller
                              |
                              v
                    CheckoutService.placeOrder
                       @Transactional
                              |
             +----------------+----------------+
             |                |                |
             v                v                v
        StockDao          OrderDao          OrderLineDao
       JdbcTemplate      JdbcTemplate        Plain JDBC
             |                |                |
             +----------------+----------------+
                              |
                 Same Connection bound by Spring
                 to the active transaction
                              |
                     commit or rollback
                  (Spring transaction manager)
```

In this lesson, `StockDao` and `OrderDao` use `JdbcTemplate`, while `OrderLineDao` intentionally uses `PreparedStatement`/`Connection` directly to demonstrate how **plain JDBC participates in a Spring-managed transaction**. Both styles can interoperate seamlessly as long as they share the exact same `DataSource` and transaction boundary.

### What If Each DAO Commits Independently?

Suppose `StockDao` already deducted three items, yet `OrderLineDao` fails due to a foreign-key constraint. If each DAO created and committed its own transaction, the order would be left half-written. Conversely, if all operations share `CheckoutService.placeOrder`'s transaction, Spring rolls back both the stock deduction and the parent order when the final DAO throws an exception matching the rollback policy.

**`@Transactional` does not automatically turn operations outside the same DataSource into a single transaction**, nor does it coordinate JDBC transactions with HTTP calls, message brokers, or two independent databases.

## 2. Spring Components Participating in a JDBC Transaction

| Component | Role |
| --- | --- |
| `DataSource` | Source of JDBC connections; typically backed by a connection pool |
| `PlatformTransactionManager` | Spring contract for starting, committing, or rolling back transactions |
| `DataSourceTransactionManager` | Transaction manager for **one JDBC DataSource**; binds the connection to the transaction-handling thread |
| `JdbcTransactionManager` | JDBC transaction manager subclass of `DataSourceTransactionManager` integrating Spring `SQLException` translation |
| `@Transactional` | Metadata declaring boundaries, propagation, isolation, rollback rules, read-only status, etc. |
| Spring AOP proxy | Intercepts eligible bean calls, wrapping method execution with transaction logic |
| `JdbcTemplate` | Creates statements, binds parameters, handles `ResultSet`/`SQLException`, and uses Spring transaction-bound connections |
| `DataSourceUtils` | Acquires/releases connections via Spring context so plain JDBC joins the active transaction |

With **imperative** Spring transaction management over JDBC, the transaction context is typically bound to **the current thread** via `TransactionSynchronizationManager`. When a Service calls DAOs synchronously on that thread, DAOs using the shared connection-acquisition mechanism participate in the transaction.

```text
Spring proxy receives CheckoutService.placeOrder(...)
      |
      +-- TransactionManager: starts transaction
      |       |
      |       +-- Borrows Connection from DataSource
      |       +-- Configures autoCommit appropriately, binds to thread
      |
      +-- Method body:
      |       |
      |       +-- JdbcTemplate -> DataSourceUtils -> bound connection
      |       +-- JdbcTemplate -> DataSourceUtils -> same connection
      |       +-- Raw JDBC -> DataSourceUtils -> same connection
      |
      +-- Method returns normally -> commit
      |
      +-- Method throws exception matching rollback rule -> rollback
      |
      +-- Clears transaction context, returns Connection to pool
```

**The DAO layer never manually calls `setAutoCommit(false)`, `commit()`, or `rollback()`.** It simply executes SQL. Transaction control belongs to Spring and the Service declaring the boundary.

### Scope of Support

`JdbcTransactionManager` and `DataSourceTransactionManager` manage local JDBC transactions over **a single DataSource**. If a workflow updates two independent databases or publishes to a message broker, a single JDBC transaction manager cannot guarantee atomicity across all resources. We revisit this limitation at the end of the lesson.

## 3. Configuring DataSource and Transaction Manager

If an application uses **Spring Boot** with `spring-boot-starter-jdbc` and a single matching `DataSource`, Boot typically auto-configures `JdbcTemplate` and a transaction manager when auto-configuration conditions are satisfied. Do not register extra beans solely because an illustrative snippet shows `@Bean`; inspect the active configuration and avoid creating competing transaction managers.

For plain Spring configuration or when explicit control is desired, declare:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class JdbcConfig {
    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new JdbcTransactionManager(dataSource);
    }

    @Bean
    public JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }
}
```

Here `DataSource` is a **separately configured** bean backed by a driver/connection pool and secure connection parameters. `JdbcConfig` does not instantiate a `DataSource` or supply URLs/credentials. In a Spring Boot application that already provides equivalent beans, **do not copy this configuration verbatim**.

Essential requirements:

1. `JdbcTemplate`, `DataSourceUtils`, and the transaction manager must operate on **the same matching `DataSource`**, or a Spring-supported proxy wrapper.
2. Spring must manage `CheckoutService` as a **bean** and apply transaction advice to method calls.
3. The DB/driver and target tables must support transactions; `@Transactional` cannot fix an engine that lacks rollback support.
4. DAOs must not alter `autoCommit`, isolation, or call commit inside the Service's transaction.
5. The connection pool must have adequate capacity, timeouts, and state-reset hygiene.

### `JdbcTransactionManager` or `DataSourceTransactionManager`?

Both suit a single JDBC `DataSource`. `JdbcTransactionManager` offers enhanced `SQLException` translation during commit/rollback steps in modern Spring JDBC; `DataSourceTransactionManager` is the classic foundation and remains widely used. There is no reason to register both managers for the same `DataSource` without a specific architectural need.

In applications with multiple data sources, specify the transaction manager bean name or qualifier explicitly, such as `@Transactional(transactionManager = "ordersTxManager")`. **An annotation alone does not automatically tell every DAO which database to target.**

## 4. DDL and Fixtures for the Order Placement Example

Illustrative tables:

```sql
-- Nearly standard SQL DDL; IDENTITY, CHECK, TIMESTAMP syntax
-- may require adjustment per DBMS.
CREATE TABLE product_stock (
    sku           VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_order (
    order_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_ref  VARCHAR(64) NOT NULL,
    order_status  VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order_item (
    order_id BIGINT NOT NULL,
    line_no  INTEGER NOT NULL,
    sku      VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no),
    UNIQUE (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id),
    FOREIGN KEY (sku) REFERENCES product_stock(sku)
);
```

Seed in **a dedicated test database**:

```sql
INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-A', 8);

INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-B', 5);

INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-Z', 0);
```

For an order with `SKU-A × 2` and `SKU-B × 3`, the post-commit stock counts should be `6` and `2`, with one parent order and two child lines. If ordering `SKU-A × 2` followed by `SKU-Z × 1`, the whole operation must fail: `SKU-A`'s stock must still read `8` from a separate connection after rollback.

**Note:** `GENERATED ALWAYS AS IDENTITY` syntax varies across PostgreSQL, SQL Server, MySQL, Oracle, and other databases. Later Java examples use standard JDBC APIs to retrieve generated keys; run migrations and integration tests on your actual deployment DB/driver. Do not recreate tables with this DDL on every test and assume rollback undoes all DDL.

## 5. `StockDao`: Using `JdbcTemplate` and an Atomic `UPDATE`

The first DAO deducts inventory using a conditional SQL statement:

```sql
UPDATE product_stock
SET available_qty = available_qty - ?
WHERE sku = ? AND available_qty >= ?;
```

The `available_qty >= ?` predicate ensures the DB deducts stock only when enough units remain. This is far safer than running a `SELECT` in Java and overwriting with an old number, since two concurrent transactions could read the same value before updating.

**File `InsufficientStockException.java`:**

```java
public final class InsufficientStockException
        extends RuntimeException {

    public InsufficientStockException(String sku) {
        super("Unknown product or insufficient stock: " + sku);
    }
}
```

**File `StockDao.java`:**

```java
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class StockDao {
    private static final String RESERVE = """
            UPDATE product_stock
            SET available_qty = available_qty - ?
            WHERE sku = ? AND available_qty >= ?
            """;

    private final JdbcTemplate jdbc;

    public StockDao(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    public void reserve(String sku, int quantity) {
        int updated = jdbc.update(RESERVE, quantity, sku, quantity);
        if (updated == 0) {
            throw new InsufficientStockException(sku);
        }
        if (updated != 1) {
            throw new IllegalStateException(
                    "Expected one stock row, got " + updated);
        }
    }
}
```

`JdbcTemplate.update(...)` returns the number of affected rows. Since `sku` is the primary key, this example's contract is:

| Update count | Interpretation |
| ---: | --- |
| `1` | Stock deducted **within the current transaction**; not yet committed |
| `0` | SKU missing or insufficient stock |
| Other than `0`/`1` | Anomalous for a primary key; throw error |

`InsufficientStockException` is an **unchecked exception**, so Spring marks the transaction for rollback by default when it escapes `@Transactional`. SQL errors inside `JdbcTemplate` are also normally translated into unchecked `DataAccessException` types; the DAO needs no statement/connection closing or manual rollback code.

Never catch `InsufficientStockException` in the Service and silently continue creating the order. If the API needs a structured error response, catch it in the Controller layer **after** the transactional method has exited and rolled back.

## 6. `OrderDao`: Inserting the Order and Retrieving the Generated Key with Spring JDBC

`JdbcTemplate` supports `GeneratedKeyHolder` to capture DB-generated keys. In this DAO, a `PreparedStatementCreator` lambda is passed; Spring supplies the transaction-bound connection and invokes the lambda to prepare the statement.

**File `OrderDao.java`:**

```java
import java.sql.PreparedStatement;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

@Repository
public class OrderDao {
    private static final String INSERT = """
            INSERT INTO purchase_order(customer_ref, order_status)
            VALUES (?, ?)
            """;

    private final JdbcTemplate jdbc;

    public OrderDao(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    public long insert(String customerRef) {
        KeyHolder keyHolder = new GeneratedKeyHolder();

        int updated = jdbc.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(
                    INSERT, new String[] { "order_id" });
            ps.setString(1, customerRef);
            ps.setString(2, "PLACED");
            return ps;
        }, keyHolder);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Expected one inserted order, got " + updated);
        }

        Number key = keyHolder.getKey();
        if (key == null || key.longValue() <= 0) {
            throw new IllegalStateException(
                    "Database did not return generated order_id");
        }
        return key.longValue();
    }
}
```

The `KeyHolder.getKey()` contract works when the driver returns **a single numeric key**. For multi-column keys, complex triggers, or DBMSs with specialized key-returning syntax, use `getKeys()`/`getKeyList()` or a driver-appropriate API. The `prepareStatement(sql, columnNames)` overload is not uniformly supported across all drivers; `Statement.RETURN_GENERATED_KEYS` may be substituted when appropriate.

The inserted order is **not yet committed**, yet `order_id` is immediately usable to insert child lines through another DAO participating in **the same transaction**. Never use `SELECT MAX(order_id)` to guess the generated key: the maximum value could belong to a concurrent request.

## 7. `OrderLineDao`: Plain JDBC Participating in a Spring Transaction

This is the most error-prone area. The following DAO still uses JDBC's `Connection` and `PreparedStatement`, yet **does not call `dataSource.getConnection()` directly**. Instead, it uses `DataSourceUtils.getConnection(dataSource)` to obtain the transaction-bound connection, and `DataSourceUtils.releaseConnection(...)` in `finally` to release it per Spring's lifecycle rules.

**File `OrderLineDao.java`:**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;

@Repository
public class OrderLineDao {
    private static final String INSERT = """
            INSERT INTO purchase_order_item
                (order_id, line_no, sku, quantity)
            VALUES (?, ?, ?, ?)
            """;

    private final DataSource dataSource;

    public OrderLineDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(
                dataSource, "dataSource");
    }

    // Intentionally keeps SQLException as a plain-JDBC checked exception.
    public void insert(
            long orderId, int lineNo, String sku, int quantity)
            throws SQLException {

        Connection connection = DataSourceUtils.getConnection(dataSource);
        try {
            try (PreparedStatement ps =
                         connection.prepareStatement(INSERT)) {
                ps.setLong(1, orderId);
                ps.setInt(2, lineNo);
                ps.setString(3, sku);
                ps.setInt(4, quantity);

                int updated = ps.executeUpdate();
                if (updated != 1) {
                    throw new SQLException(
                            "Expected one inserted order line");
                }
            }
        } finally {
            DataSourceUtils.releaseConnection(connection, dataSource);
        }
    }
}
```

**Three critical rules:**

1. `DataSourceUtils.getConnection(dataSource)` retrieves **the connection bound** to the active transaction thread. Outside a Spring transaction, it may acquire a fresh connection for the operation.
2. The DAO-created `PreparedStatement` is still closed via `try-with-resources`. **Do not put `Connection` in `try-with-resources` here**, because closing the connection directly violates the lifecycle owned by Spring.
3. `DataSourceUtils.releaseConnection(connection, dataSource)` runs even if `prepareStatement` or `executeUpdate` throws. While the connection belongs to an active Spring transaction, it **does not close the underlying connection before the transaction finishes**.

`DataSourceUtils` belongs to Spring JDBC. It is not part of pure JDBC, but serves as the proper bridge when writing manual `PreparedStatement` code inside a Spring-managed transaction.

### Wrong: Borrowing a Connection Manually Assuming `@Transactional` Covers It

```java
// DO NOT use in a DAO that must join a Service transaction:
try (Connection connection = dataSource.getConnection()) {
    // This fresh connection may lie outside the active Spring transaction.
    try (PreparedStatement ps = connection.prepareStatement(SQL)) {
        // ... executeUpdate ...
    }
}
```

This is especially hazardous when `Connection` defaults to `autoCommit = true`: a DAO can write and commit outside the Service's transaction. Note that wrappers like `TransactionAwareDataSourceProxy` exist in Spring so plain-JDBC `getConnection()/close()` calls can join transactions; **never assume every `DataSource` in use is wrapped by that proxy**. When you own the DAO code, use `JdbcTemplate` or `DataSourceUtils` as an explicit contract.

### Can `JdbcTemplate.execute` Replace Manual JDBC?

Yes. A DAO needing low-level JDBC connection access can call `JdbcTemplate.execute(ConnectionCallback<T>)`. Spring manages connection acquisition, transaction participation, and release for the callback, while the lambda operates on the supplied connection:

```java
Integer result = jdbcTemplate.execute(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE product_stock SET available_qty = ? WHERE sku = ?")) {
        ps.setInt(1, newQty);
        ps.setString(2, sku);
        return ps.executeUpdate();
    }
});
```

This illustrates using a callback when lower-level JDBC APIs are needed beyond `JdbcTemplate.update`. **Do not close `connection` inside the callback**, because Spring owns it. Whenever `jdbcTemplate.update(sql, params...)` suffices directly, prefer the simpler form.

## 8. The Service Layer: `@Transactional` Spanning All DAOs

First, model an order line with a `record`:

**File `PurchaseLine.java`:**

```java
import java.util.Objects;

public record PurchaseLine(String sku, int quantity) {
    public PurchaseLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || sku.length() > 64 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid purchase line");
        }
    }
}
```

**File `CheckoutService.java`:**

```java
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {
    private final StockDao stockDao;
    private final OrderDao orderDao;
    private final OrderLineDao orderLineDao;

    public CheckoutService(
            StockDao stockDao,
            OrderDao orderDao,
            OrderLineDao orderLineDao) {
        this.stockDao = Objects.requireNonNull(stockDao, "stockDao");
        this.orderDao = Objects.requireNonNull(orderDao, "orderDao");
        this.orderLineDao = Objects.requireNonNull(
                orderLineDao, "orderLineDao");
    }

    // Checked SQLException from the plain-JDBC DAO also triggers rollback.
    @Transactional(rollbackFor = SQLException.class)
    public long placeOrder(
            String customerRef, List<PurchaseLine> requestedLines)
            throws SQLException {

        Objects.requireNonNull(customerRef, "customerRef");
        if (customerRef.isBlank() || customerRef.length() > 64) {
            throw new IllegalArgumentException("Invalid customerRef");
        }

        List<PurchaseLine> lines = List.copyOf(
                Objects.requireNonNull(requestedLines, "requestedLines"));
        if (lines.isEmpty() || lines.size() > 200) {
            throw new IllegalArgumentException(
                    "Order must have 1..200 lines");
        }

        Set<String> uniqueSkus = new HashSet<>();
        for (PurchaseLine line : lines) {
            if (!uniqueSkus.add(line.sku())) {
                throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku());
            }
        }

        // Acquire stock locks in deterministic order to reduce deadlocks.
        List<PurchaseLine> stockOrder = new ArrayList<>(lines);
        stockOrder.sort(Comparator.comparing(PurchaseLine::sku));

        for (PurchaseLine line : stockOrder) {
            stockDao.reserve(line.sku(), line.quantity());
        }

        long orderId = orderDao.insert(customerRef);
        for (int index = 0; index < lines.size(); index++) {
            PurchaseLine line = lines.get(index);
            orderLineDao.insert(
                    orderId, index + 1, line.sku(), line.quantity());
        }

        // No connection.commit() here:
        // Spring transaction interceptor commits when the method returns.
        return orderId;
    }
}
```

The caller obtains the Service from Spring, for instance via constructor injection in a Controller or test:

```java
long orderId = checkoutService.placeOrder(
        "CUSTOMER-42",
        List.of(
                new PurchaseLine("SKU-A", 2),
                new PurchaseLine("SKU-B", 3)));
```

`CheckoutService` does not need to know how `JdbcTemplate` creates statements or how `DataSourceUtils` retrieves connections. It simply coordinates business rules. **The Spring transaction interceptor**—not the DAOs and not the `return` statement itself—performs the commit once the method finishes cleanly.

### Notes on Sequencing and Failures

| Step | Component | Transaction State |
| --- | --- | --- |
| Calling `placeOrder` via Spring proxy | Transaction manager | Opens or joins transaction per propagation |
| `stockDao.reserve` calls | `JdbcTemplate` | Uncommitted stock deductions |
| `orderDao.insert` | `JdbcTemplate` + `KeyHolder` | Parent order created; key available within the same transaction |
| `orderLineDao.insert` | `DataSourceUtils` + plain JDBC | Child lines inserted in the same transaction |
| Method returns normally | Spring interceptor | Attempts to commit entire transaction |
| Method throws `InsufficientStockException` | Spring interceptor | Rolls back by default as an unchecked exception |
| Method throws `SQLException` | Spring interceptor | Rolls back due to `rollbackFor = SQLException.class` |

Do not mark every DAO method `@Transactional`. Place annotations at **use-case boundaries** so a group of operations executes atomically. Annotating DAOs with `@Repository` helps with bean scanning and exception translation (depending on Spring configuration), yet **`@Repository` does not open a transaction on its own**.

## 9. Default Rollback and Rules for Checked Exceptions

Under Spring's default `@Transactional` rules, **`RuntimeException` and `Error`** mark the transaction for rollback. **Checked exceptions** like `SQLException` **do not automatically** trigger rollback under traditional defaults.

| Situation | With Plain `@Transactional` Default | Handling in This Example |
| --- | --- | --- |
| `InsufficientStockException extends RuntimeException` | Rolls back | No extra rule needed |
| `DataAccessException` from `JdbcTemplate` | Rolls back as unchecked | No extra rule needed |
| `SQLException` from plain-JDBC DAO | May **not roll back** simply because a checked exception was thrown | `@Transactional(rollbackFor = SQLException.class)` |
| Method catches exception and returns normally | Spring may treat the use case as successful and commit | Rethrow or mark rollback-only intentionally |
| Custom `noRollbackFor`/rules configured | Behavior changes accordingly | Inspect actual configuration |

Risky example:

```java
@Transactional
public void saveSomething() throws SQLException {
    stockDao.reserve("SKU-A", 1);
    orderLineDao.insert(999L, 1, "SKU-A", 1);
    // If DAO throws checked SQLException,
    // default rollback rules do not automatically request rollback.
}
```

This snippet is an anti-pattern example, not a valid use case: `orderId = 999` might not exist and trigger a foreign-key error. If this layer relies only on default `@Transactional` and a checked exception escapes, Spring may still attempt to commit earlier changes (depending on transaction state left by the DB/driver). Use proper rollback rules or translate infrastructure failures into `DataAccessException` for consistency with Spring JDBC.

### Do Not Swallow Errors Inside Transactional Methods

Another anti-pattern:

```java
@Transactional
public boolean placeOrderQuietly() {
    try {
        // stockDao.reserve(...);
        // orderDao.insert(...);
        // orderLineDao.insert(...);
        return true;
    } catch (RuntimeException error) {
        return false; // Spring interceptor sees a normal return.
    }
}
```

If the exception is caught and nothing else marks the transaction rollback-only, the transaction **may commit**. Some transactional components may already have marked `rollback-only`, causing the final commit attempt to throw `UnexpectedRollbackException`; therefore, never assume returning `false` cleanly commits or rolls back.

Prefer letting business or JDBC errors **escape the `@Transactional` method** and catching them in an outer layer. If you truly must handle an exception internally while still rolling back, call `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` within the Spring-advised transaction; this couples code to Spring, so use it cautiously and document the contract clearly.

## 10. Why Does `@Transactional` Sometimes Fail to Activate?

Proxy-based `@Transactional` in Spring applies only when calls **pass through a Spring-managed proxy**, subject to the constraints of your proxy mode and Spring configuration.

### Self-Invocation: Internal Calls Bypass the Proxy

```java
@Service
public class CheckoutFacade {
    public void handleRequest() throws SQLException {
        // Direct call on this: bypasses the transaction proxy
        // on placeOrderInternal in standard proxy mode.
        placeOrderInternal();
    }

    @Transactional(rollbackFor = SQLException.class)
    public void placeOrderInternal() throws SQLException {
        // ... calls DAOs ...
    }
}
```

If `handleRequest` has no active transaction and calls `placeOrderInternal()` directly on the same instance, the internal method's annotation **is ignored by standard proxies**. Clean fixes include extracting the transactional method into **a separate Spring bean**, injecting it into the caller, and invoking it through the proxy; or moving the transaction boundary to the public entry point called from another bean.

In addition:

- Never instantiate `new CheckoutService(...)` manually if you expect Spring proxy interception.
- Depending on interface vs. class-based proxies, `private` methods, `final` methods/classes, and visibility have differing restrictions; use **non-final `public` methods** in common setups to avoid ambiguity.
- `@Transactional` can sit on a class or method, though method-level rules and where annotations are read should be verified when using interfaces/proxies.
- Verify `@EnableTransactionManagement`/auto-configuration and the real transaction manager bean; having the annotation in source code does not prove transaction advice is enabled.
- Switch from proxies to AspectJ weaving only when your project explicitly configures and understands it; never assume internal calls are intercepted by default.

### Thread Hops, Async Tasks, and Reactive Code

With imperative JDBC transaction managers, transaction context is thread-bound. If inside `placeOrder` you spawn a new thread, use `CompletableFuture.supplyAsync(...)`, or invoke an `@Async` method on another thread, DAOs running on the new thread **do not automatically join the caller thread's active JDBC transaction**.

```text
Thread A:
  @Transactional -> Connection A bound to Thread A

Thread B:
  @Async / Executor -> does not inherit Connection A
  calls JDBC DAO -> may open a different transaction/connection
```

Never pass a stateful `Connection` across multiple threads to write concurrently and “share a transaction.” For multi-step asynchronous workflows, use events/outbox patterns, persistent workflow states, and separate transactions per processing unit. Spring reactive transaction management uses a completely different context model and **must not be conflated** with the imperative JDBC transaction manager covered here.

## 11. Propagation: `REQUIRED`, `REQUIRES_NEW`, and `NESTED`

`@Transactional` accepts a `propagation` attribute deciding whether a method joins an active transaction or creates its own.

| Propagation | Simple Meaning | Effect When Coordinating Multiple DAOs |
| --- | --- | --- |
| `REQUIRED` (default) | Joins current transaction; creates one if none exists | Usually right for a Service coordinating multiple DAOs |
| `MANDATORY` | Requires an existing transaction; throws if absent | Useful for internal APIs that must only run inside a transaction |
| `REQUIRES_NEW` | Suspends current transaction and starts an independent transaction | Inner work may commit even if outer transaction rolls back |
| `NESTED` | Creates a JDBC savepoint inside the current physical transaction when supported | Allows rolling back inner work while keeping outer transaction; not an independent transaction |
| `SUPPORTS` | Joins if a transaction exists; runs non-transactionally otherwise | Unsuitable when a method must perform atomic writes |

### `REQUIRES_NEW` Breaks Atomicity When Misused

Suppose `OrderLineService.insertLine` sets `@Transactional(propagation = REQUIRES_NEW)` and is called by the checkout Service through a proxy. It opens a **separate transaction**, borrows an extra connection, and commits before the outer transaction finishes. If the outer transaction subsequently fails, the independently committed lines **do not roll back**.

That is usually **wrong** for stock deduction, order creation, and line insertion, which must be atomic. Furthermore, if the pool is small and outer transactions already hold connections, `REQUIRES_NEW` borrowing a second connection can exhaust the pool or trigger timeouts.

`NESTED` works differently: on savepoint-capable JDBC transaction managers, it creates a `Savepoint` to roll back a subsection inside **the same physical transaction**. It does not allow the inner block to commit independently ahead of the outer transaction. Savepoint support depends on the JDBC driver, DB, and transaction manager configuration; never assume every DB supports it uniformly.

### A Propagation Example to Avoid

```java
@Transactional(propagation =
        org.springframework.transaction.annotation.Propagation.REQUIRES_NEW)
public void insertOrderLineIndependently(...) {
    // Should not be used as part of an atomic checkout step.
}
```

This is an **illustrative signature** (`...` is not valid Java syntax). Its purpose is to warn about propagation rather than provide compilable code. In the complete example, DAOs do not declare independent transactions; every DAO participates in `CheckoutService`'s `@Transactional(REQUIRED)`.

## 12. Transaction Isolation, Row Locks, and Deadlock Handling

`@Transactional` does not replace sound SQL design. To prevent overselling inventory, `StockDao.reserve` still uses:

```sql
UPDATE product_stock
SET available_qty = available_qty - ?
WHERE sku = ? AND available_qty >= ?;
```

This is a conditional update evaluated against current DB state. When two transactions deduct the same SKU concurrently, the DBMS locks or serializes the conflict according to its engine rules. With proper constraints and transactions, negative stock is prevented—yet **real concurrency must still be tested against the target DB and driver**.

Spring allows declaring:

```java
@Transactional(
        isolation = org.springframework.transaction.annotation.Isolation.READ_COMMITTED,
        rollbackFor = SQLException.class)
public long placeOrder(...) throws SQLException {
    // ...
}
```

This is likewise an **illustrative signature**, not a replacement for the full `placeOrder` method. Isolation applies only when supported by the transaction manager and DB; when a method joins an already-open transaction, inner isolation attributes generally do not override the outer transaction's isolation level by default.

Higher isolation is not automatically faster or safer for every workload. Under `SERIALIZABLE`, the DB may raise more serialization failures; under `READ_COMMITTED`, an atomic conditional `UPDATE` can remain a sensible choice depending on DB semantics.

### Reducing Deadlocks with Consistent Lock Ordering

`CheckoutService` sorts SKUs before deducting inventory:

```java
List<PurchaseLine> stockOrder = new ArrayList<>(lines);
stockOrder.sort(Comparator.comparing(PurchaseLine::sku));
```

If all Services update SKUs in the same canonical order, circular lock-wait cycles decrease. Still, triggers, indexes, FKs, other workflows, and execution plans can produce deadlocks. When the DB reports a deadlock or serialization failure, roll back the failed transaction and **retry the entire use case** with bounded attempts and proper idempotency.

## 13. When Spring Signals Rollback, What Does the Caller See?

### Exceptions from `JdbcTemplate` vs. Plain DAOs Differ in Type

`JdbcTemplate` translates `SQLException` into `DataAccessException` (unchecked), whereas `OrderLineDao` in our example preserves `SQLException` (checked). That is why the Service declares:

```java
@Transactional(rollbackFor = SQLException.class)
public long placeOrder(...) throws SQLException {
    // ...
}
```

An alternative design is **translating all plain-DAO exceptions** into `DataAccessException` via Spring's exception translator so the Service never exposes `SQLException`. If choosing that route, preserve error classification and context rather than wrapping everything in a generic meaningless `RuntimeException`.

### `UnexpectedRollbackException` Does Not Mean Everything Committed

If an inner method participating in a shared transaction marks it `rollback-only` yet the outer method catches the error and returns normally, Spring can throw `UnexpectedRollbackException` at outer commit time. This informs the caller that the transaction **did not commit as expected**. Never handle failures by swallowing exceptions and assuming the transaction will “figure out” success.

### Failures at Commit Time Can Leave Ambiguous Results

If the DB received `commit` yet the network drops before Java receives the response, transaction state may be **indeterminate to the caller**. Spring throwing an exception does not prove the DB definitely failed to commit. Operations that risk duplicate records upon retry (orders, payments, balance credits) need **unique request IDs**, unique constraints, and reconciliation workflows.

Never automatically retry every `DataAccessException` or `SQLException`. Insufficient stock, schema mismatches, or foreign-key violations are not transient errors. Deadlocks or serialization failures may be candidates for **full-transaction** retries, only when confirmed safe, bounded, and idempotent.

## 14. Integration Testing: Must Invoke Through the Spring Proxy Against a Real DB

Unit tests mocking three DAOs verify call ordering, yet **never prove** `JdbcTemplate` and `DataSourceUtils` actually share the same JDBC transaction. You need integration tests booting a Spring application context, connecting to a test database, and querying data **after the Service call finishes**.

Specifically, if the test method itself carries `@Transactional`, many Spring Test configurations **automatically roll back the test transaction**. While convenient for repository isolation, it can hide `CheckoutService`'s real commit/rollback behavior: a `REQUIRED` Service may simply join the test transaction instead of opening and committing its own.

To verify **the Service's real commit**, the example below intentionally **does not annotate test methods with `@Transactional`**. Fixtures are seeded on a dedicated test database/schema and cleaned up by unique per-test tokens.

### Using Unique Fixture Keys per Test

With JUnit Jupiter 5 and `@SpringBootTest` (from Spring Boot Test), you can build an integration test class:

**Illustrative file `CheckoutServiceIT.java`:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.SQLException;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class CheckoutServiceIT {
    @Autowired
    private CheckoutService service;

    @Autowired
    private JdbcTemplate jdbc;

    private String skuA;
    private String skuZ;
    private String customerRef;

    @BeforeEach
    void seed() {
        String token = UUID.randomUUID().toString();
        skuA = "IT-" + token + "-A";
        skuZ = "IT-" + token + "-Z";
        customerRef = "IT-" + token;

        jdbc.update(
                "INSERT INTO product_stock(sku, available_qty) VALUES (?, ?)",
                skuA, 8);
        jdbc.update(
                "INSERT INTO product_stock(sku, available_qty) VALUES (?, ?)",
                skuZ, 0);
    }

    @AfterEach
    void cleanup() {
        // Dedicated test database; delete child rows before parent rows.
        jdbc.update("""
                DELETE FROM purchase_order_item
                WHERE order_id IN (
                    SELECT order_id FROM purchase_order WHERE customer_ref = ?
                )
                """, customerRef);
        jdbc.update(
                "DELETE FROM purchase_order WHERE customer_ref = ?",
                customerRef);
        jdbc.update(
                "DELETE FROM product_stock WHERE sku IN (?, ?)",
                skuA, skuZ);
    }

    @Test
    void insufficientSecondSkuRollsBackFirstReservation() {
        assertThrows(InsufficientStockException.class,
                () -> service.placeOrder(
                        customerRef,
                        List.of(
                                new PurchaseLine(skuA, 2),
                                new PurchaseLine(skuZ, 1))));

        Integer remaining = jdbc.queryForObject(
                "SELECT available_qty FROM product_stock WHERE sku = ?",
                Integer.class, skuA);
        assertEquals(8, remaining.intValue());

        Integer orders = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_order WHERE customer_ref = ?",
                Integer.class, customerRef);
        assertEquals(0, orders.intValue());
    }

    @Test
    void successfulCheckoutCommitsAllSteps() throws SQLException {
        // Add stock for the remaining SKU in this isolated fixture.
        jdbc.update(
                "UPDATE product_stock SET available_qty = 5 WHERE sku = ?",
                skuZ);

        long id = service.placeOrder(
                customerRef,
                List.of(
                        new PurchaseLine(skuA, 2),
                        new PurchaseLine(skuZ, 3)));
        assertTrue(id > 0);

        Integer remainingA = jdbc.queryForObject(
                "SELECT available_qty FROM product_stock WHERE sku = ?",
                Integer.class, skuA);
        Integer remainingZ = jdbc.queryForObject(
                "SELECT available_qty FROM product_stock WHERE sku = ?",
                Integer.class, skuZ);
        assertEquals(6, remainingA.intValue());
        assertEquals(2, remainingZ.intValue());

        Integer lines = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_order_item WHERE order_id = ?",
                Integer.class, id);
        assertEquals(2, lines.intValue());
    }
}
```

Here the test's `jdbc.queryForObject(...)` calls execute **after the Service method finishes**, interacting with the `DataSource` outside the Service's transaction. Because no test transaction wraps the method, the `SELECT` queries observe the Service's committed data or rolled-back state per DB isolation.

This test class assumes:

- CI already ran migrations creating the three tables.
- Spring Boot Test provides `@SpringBootTest` and Spring manages the `JdbcTemplate`, transaction manager, DAO, and Service beans.
- The test database is **isolated**; never run against production.
- JUnit 5 and Spring Boot Test dependencies are present.
- No concurrent task modifies the test's token-scoped SKUs.

If test cleanup fails, fail the test suite rather than ignoring it. If CI is aborted abruptly, `@AfterEach` might not run; disposable per-job databases/schemas prevent lingering fixture data. Code spawning multiple connections or async workers requires additional tests; these two tests do not cover every concurrency scenario.

### What Else Is Worth Testing?

| Scenario | Expected Result |
| --- | --- |
| First SKU does not exist | No stock deducted, no order created |
| Last SKU has insufficient stock | Earlier stock deductions roll back, no order created |
| Plain-JDBC DAO throws `SQLException` | `rollbackFor` rolls back stock and parent order |
| `DataAccessException` from `JdbcTemplate` | Spring rolls back the transaction |
| Service invoked via `new CheckoutService(...)` instead of proxy | Test reveals missing transaction advice |
| Transaction manager wired to wrong `DataSource` | Test catches partial commits or transaction errors |
| Two concurrent checkouts competing for one SKU | No negative stock; behavior matches locking and DB isolation |
| Service self-invokes `@Transactional` method in same class | Test exposes self-invocation bypass |
| Inner method uses `REQUIRES_NEW` | Observe independent commit rather than assuming atomicity |
| DB/driver upgrade | SQL, generated keys, rollback, and locking still hold |

## 15. Common Integration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding `@Transactional` without a transaction manager or proxy | No transaction runs as expected | Verify beans/config and call through Spring-managed bean |
| DAO calls `dataSource.getConnection()` and `close()` directly | May acquire connection outside bound transaction | Use `JdbcTemplate` or `DataSourceUtils`; use a `DataSource` proxy only intentionally |
| Plain-JDBC DAO calls `commit()` manually | Commits before other DAOs finish | Let Spring transaction manager own the transaction |
| Using `try-with-resources` for a connection from `DataSourceUtils` | May close a connection belonging to the active transaction | Close statements/result sets only; call `releaseConnection` in `finally` |
| Spring manager and DAO use incompatible `DataSource`s | Operations do not share a transaction | Wire the exact same source and transaction manager |
| Default `@Transactional` only with checked `SQLException` | Exception may not trigger rollback | Set `rollbackFor = SQLException.class` or translate errors |
| Catching all exceptions in Service and returning `false` | Spring may commit partial data | Rethrow or mark rollback-only properly |
| Calling transactional method in same bean via `this` | Bypasses proxy, skipping method advice | Extract bean or put boundary on entry point |
| Instantiating Service with `new` outside Spring | Annotations are ignored by Spring | Use dependency injection |
| `@Async` running DAO on another thread | Does not join caller thread's JDBC transaction | Design separate transactions, outbox, or explicit async workflows |
| Overusing `REQUIRES_NEW` per DAO | Partial commits and pool exhaustion | Use `REQUIRED` for atomic use cases |
| Assuming `readOnly=true` blocks every `UPDATE` | It is only a hint; DB/driver handling varies | Configure read-only properly and enforce SQL/DB permissions |
| Auto-rolling-back `@Transactional` test claiming Service committed | Never measures real Service commit | Test outside test transactions with isolated fixture cleanup |
| Confusing `DataAccessException` with checked `SQLException` | Inconsistent rollback rules and error handling | Know the exception type thrown by each DAO |
| Calling HTTP/broker mid-DB-transaction assuming rollback undoes it | External side effects persist | Outbox, idempotency, and compensation |
| Retrying every exception after a `commit` error | May create duplicate orders if commit succeeded | Use request IDs and state reconciliation |

## 16. Outbox, Multiple DataSources, and Local Transaction Limits

Spring handles **one JDBC transaction on one data source** cleanly, yet cannot automatically bring external resources into that transaction.

### Avoid Publishing Events Before Commit

```text
@Transactional CheckoutService
  stockDao.reserve(...)
  orderDao.insert(...)
  messageBroker.publish("OrderPlaced")  <-- sent before DB commit
  orderLineDao.insert(...)              <-- may fail
  DB ROLLBACK                           <-- cannot recall published message
```

One pattern is the **transactional outbox**:

```text
Same Spring/JDBC transaction:
  StockDao.reserve
  OrderDao.insert
  OrderLineDao.insert
  OutboxDao.insert(event)
             |
         DB commit
             |
   Separate worker reads outbox
             |
    Publishes event to broker
             |
   Retry + deduplication/idempotency
```

`OutboxDao` must run in **the same transaction**; it can use `JdbcTemplate` just like the other DAOs. The post-commit relay worker still needs to handle duplicate deliveries, since broker acknowledgment and outbox status updates are not naturally a single atomic step.

### Two Databases Do Not Automatically Form One Transaction

If a Service accesses `ordersDataSource` and `billingDataSource`, annotating `@Transactional` for the orders transaction manager **does not enlist** writes to the billing database. Achieving atomicity across multiple resources requires JTA/XA where infrastructure supports it and overhead is acceptable, or a saga/outbox design with idempotency and compensation. Never treat `@Transactional` over two JDBC `DataSource`s as a distributed transaction guarantee.

### `@Transactional(readOnly = true)`

`readOnly = true` is a helpful hint for read-only transactions that managers/DBs may use to optimize or reject writes under certain conditions. **It is not a security enforcement mechanism** replacing SQL privileges or business authorization. Never set `readOnly = true` on checkout flows needing `UPDATE`/`INSERT`.

## 17. Questions and Practice Exercises

**Exercise 1 — Who owns the transaction?** A Service calls three JDBC DAOs to deduct stock, create an order, and insert lines. Which classes should call `commit()`?

**Answer:** Under Spring transaction management, **the Spring transaction manager** commits after the `@Transactional`-advised Service call succeeds. Neither DAOs nor the Service call `Connection.commit()`.

**Exercise 2 — Is sharing the same `DataSource` enough?** `OrderLineDao` receives the same `DataSource` as `JdbcTemplate`, yet calls `dataSource.getConnection()` directly. Is it guaranteed to share Spring's bound connection?

**Answer:** No. Use `DataSourceUtils.getConnection(...)`/`releaseConnection(...)` or a supported Spring abstraction. `TransactionAwareDataSourceProxy` exists, yet you cannot assume every `DataSource` is wrapped in that proxy.

**Exercise 3 — Checked `SQLException`.** A `@Transactional` method calls a plain-JDBC DAO that throws `SQLException` after deducting stock. Does Spring's default rule always roll back?

**Answer:** No. Under traditional defaults, checked exceptions do not trigger rollback automatically. Configure `@Transactional(rollbackFor = SQLException.class)` or adopt a suitable exception-translation strategy.

**Exercise 4 — Self-invocation.** A Spring bean has `handle()` calling `this.save()`, where `save()` has `@Transactional`. If `handle()` has no transaction, is `save()` guaranteed to start a transaction in proxy mode?

**Answer:** No. Internal calls bypass the transaction proxy. Move the method to another bean or place the transaction boundary on the externally invoked method.

**Exercise 5 — `REQUIRES_NEW`.** `OrderLineDao` starts an independent transaction with `REQUIRES_NEW` and commits, then the outer Service rolls back. Are the order lines rolled back with the Service?

**Answer:** No. The independent transaction already committed; it also risks not seeing the uncommitted parent order or hitting a foreign-key violation. For atomic checkout, DAOs should join the Service's transaction.

**Exercise 6 — Testing real Service commits.** Why does an auto-rolling-back `@Transactional` test fail to prove `CheckoutService.placeOrder` commits properly in production?

**Answer:** A `REQUIRED` Service may simply join the test's transaction, so the real commit/rollback behavior belongs to the test rather than the Service. Test commits outside test transactions using an isolated test database and explicit cleanup.

**Exercise 7 — Connections and threads.** A `@Transactional` Service launches a `CompletableFuture` running a DAO on another executor. Does that DAO automatically inherit the Service thread's bound JDBC transaction?

**Answer:** No. With imperative Spring JDBC transactions, context is thread-bound. Design async jobs with their own transactions or outbox patterns, never passing mutable connections across threads.

**Exercise 8 — Error handling and rollback.** Why is catching `InsufficientStockException` inside `placeOrder` and returning `-1` dangerous?

**Answer:** The proxy sees a normal return and may attempt to commit earlier steps. Let the exception escape the transactional method, or explicitly mark rollback-only if the contract truly requires it.

**Exercise 9 — Indeterminate commit result.** An order request throws an exception due to connection loss during commit. Can the exact request be resent unconditionally?

**Answer:** No. The server may already have committed; use an idempotency key, unique constraint, and state reconciliation to avoid double orders or double stock deductions.

**Exercise 10 — Refactoring exercise.** Migrate `OrderLineDao` from `DataSourceUtils` to `JdbcTemplate.update(...)`. Which conditions must remain intact so it stays in the checkout transaction?

**Hint:** `JdbcTemplate` must use the same `DataSource` matching the transaction manager; code must run synchronously inside the `@Transactional` call via the Spring proxy; and the DAO must never open an independent transaction or commit manually. Write integration tests for both commit and rollback.

## Summary

**Coordinating JDBC DAOs with Spring-managed transactions** rests on one principle: **transaction boundaries belong to the Service/use case; DAOs must join the Spring-managed connection**. With `@Transactional` and `JdbcTransactionManager`/`DataSourceTransactionManager`, `JdbcTemplate` uses the bound connection automatically, while plain JDBC must use `DataSourceUtils.getConnection`/`releaseConnection` rather than borrowing or closing connections arbitrarily. When checked `SQLException`s exist, configure `rollbackFor` or translate errors properly; avoid swallowing exceptions, self-invocation, misplaced `REQUIRES_NEW`, and async context loss. Finally, verify with integration tests **calling the Service through the Spring proxy**, inspecting commits and rollbacks against a real test database, and using idempotency or outbox patterns whenever business flows extend beyond a single JDBC transaction.
