# Distinguishing Manual Connection Management from Spring Transaction-Bound Connections

A Java application using **JDBC** typically starts by calling `DataSource.getConnection()`, creating a `PreparedStatement`, reading a `ResultSet`, and closing resources with `try-with-resources`. When multiple SQL statements must succeed or fail together, the application must also manage `autoCommit`, `commit()`, and `rollback()`. That is **manual connection and transaction management**.

When integrating **Spring**, transaction boundaries can be declared using `@Transactional` or `TransactionTemplate`. With an appropriate `DataSourceTransactionManager`, Spring acquires a JDBC `Connection`, binds it to **the current transaction context**, and ensures compatible JDBC operations such as `JdbcTemplate` use **the same connection**. Once the transaction completes, the framework commits/rolls back and releases resources per contract.

These two models differ in far more than lines of code. The crucial distinction is **who owns the connection, who defines the transaction boundary, and who has the right to close or return the connection to the pool**. This difference becomes especially dangerous when a service uses `@Transactional` yet a repository calls `dataSource.getConnection()` directly: the repository's SQL may execute on **a different physical connection** outside the Spring transaction the developer believes is protecting it.

This lesson belongs to the **Spring Integration** chapter of the **JDBC** module. The goal is to understand how to coordinate `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` with `@Transactional`, `JdbcTemplate`, `DataSourceUtils`, pool management, propagation, exception handling, and testing. This remains a lesson on JDBC: Spring helps manage lifecycles and transactions, while SQL statements, data constraints, and database semantics must still be thoroughly understood.

## 1. Two Connection Models Viewed from the Service Layer

**Manual JDBC:** the application layer explicitly decides when to borrow a connection, when to start a transaction, and when to end it.

```text
Service.transfer(...)
    │
    ├─ DataSource.getConnection()
    ├─ Connection.setAutoCommit(false)
    │      ├─ PreparedStatement: debit
    │      └─ PreparedStatement: credit
    ├─ commit() or rollback()
    ├─ restore Connection state
    └─ Connection.close() → usually returns to pool
```

**Spring-managed JDBC:** Spring defines the transaction boundary, while repositories execute SQL through a path capable of obtaining **the transaction-bound connection**.

```text
Client → Spring transactional proxy
              │
              ▼
     @Transactional service.transfer(...)
              │
     PlatformTransactionManager
              │ opens/binds transaction and Connection
              ▼
     TransactionSynchronizationManager
              │ holds transaction resources in current context
              ├───────────┐
              ▼           ▼
        JdbcTemplate  JdbcTemplate
          debit()      credit()
              │           │
              └─────┬─────┘
                    ▼
       Same transaction Connection
                    │
              Service completes
                    │
        TransactionManager commit/rollback
                    │
            returns Connection to pool
```

Comparison table:

| Concern | Manual JDBC | Spring-Managed Transaction |
| --- | --- | --- |
| Opening/acquiring connection | Call `DataSource.getConnection()` directly | Transaction manager acquires connection; compatible JDBC code joins via `DataSourceUtils` or `JdbcTemplate` |
| Toggling `autoCommit` | Application manages manually | Transaction manager handles as needed |
| Multi-DAO transactions | Pass **the same `Connection`** across DAOs | DAOs share the same `DataSource`/transaction manager and transaction-aware access |
| Commit/rollback | Application calls manually | Spring decides based on transaction scope outcome |
| Closing connection | Connection owner closes when finished | DAO code never closes a Spring transaction-bound connection |
| JDBC exceptions | Handle `SQLException`; decide rollback manually | `JdbcTemplate` translates to unchecked `DataAccessException` and Spring rolls back per rules |
| Timeout/isolation | Application configures and restores manually | Can be declared on `@Transactional`, subject to driver/transaction manager |
| Testing transactions | Manually verify rollback/cleanup | Test through Spring proxy and real DB; watch out for test `@Transactional` masking bugs |

**Spring does not invent a new kind of SQL transaction.** With a standard `DataSourceTransactionManager` using JDBC, the database still executes transactions on a single `Connection`. Spring simply coordinates connection usage and application transaction boundaries.

## 2. Manual Management: Controlling Both Connection and State

Consider transferring money between two accounts. A successful debit followed by a failed credit must **roll back completely**. If each DAO borrows its own connection and runs SQL with `autoCommit=true`, the two changes could commit independently.

The example below uses **one connection** for both `UPDATE` statements:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class ManualTransferService {
    private final DataSource dataSource;

    public ManualTransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {

        if (fromId == toId || amount == null
                || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Expected a connection outside an existing transaction");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                String debitSql =
                        "UPDATE accounts SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?";

                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);

                    if (debit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source account missing or insufficient funds");
                    }
                }

                String creditSql =
                        "UPDATE accounts SET balance = balance + ? " +
                        "WHERE id = ?";

                try (PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);

                    if (credit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Destination account missing");
                    }
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                if (!transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;

            } finally {
                // Do not reset autoCommit if rollback did not succeed.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Why manual code is relatively verbose:

1. Must verify **this method owns the transaction**, avoiding accidental interference with another owner's transaction.
2. Calls `setAutoCommit(false)` before operations needing atomicity.
3. Shares **the same `Connection`** for `debit` and `credit`; never acquires fresh connections between DAOs.
4. Calls `commit()` on success and attempts `rollback()` on failure.
5. If rollback fails, transaction state may be indeterminate. Never mechanically reset `autoCommit=true` because toggling `false` to `true` can commit an open transaction.
6. With a connection pool, `close()` normally returns the logical handle to the pool; when a connection is suspect, the application needs a way to **evict the unreliable physical connection** per pool mechanics.
7. If `commit()` loses connectivity to the server, a subsequent rollback call **does not prove** the transaction failed to commit. Reconciliation and idempotency are needed for critical workflows.

This demonstrates active transaction management rather than optimal business-error modeling: “insufficient funds” should have its own domain type or result. Even so, it highlights the repetitive plumbing a transaction manager can coordinate consistently.

### When Is Manual Management Still Reasonable?

- Plain Java applications without Spring or a transaction framework.
- Short tools, tests, or standalone tasks using one `Connection` with a narrow transaction scope.
- Specialized JDBC handling not supported by the current transaction manager.

When choosing manual management, **each transaction must have one clear owner**. Low-level DAOs normally receive a `Connection` from the service and never call `commit()`, `rollback()`, or `close()` on a connection they do not own.

## 3. How Does Spring Bind a Connection to a Transaction?

In synchronous JDBC applications using Spring, `DataSourceTransactionManager` is a `PlatformTransactionManager` implementation for local transactions against **a single `DataSource`**.

Typical flow when calling a `@Transactional` method through a Spring proxy:

1. The proxy intercepts the call and looks up the transaction definition.
2. The transaction manager acquires a `Connection` from `DataSource` and prepares the transaction (e.g., `autoCommit=false` when needed).
3. Spring binds the connection resource to **the current execution context** via `TransactionSynchronizationManager`.
4. `JdbcTemplate` or `DataSourceUtils.getConnection(dataSource)` calls targeting the same `DataSource` retrieve **the bound connection** instead of starting separate transactions.
5. When the method finishes, the transaction manager commits or rolls back according to outcome and exception rules.
6. Spring clears transaction state, releases the connection, and returns it to the pool when appropriate.

In the standard imperative JDBC model, transaction context is bound to **the current thread**. This is a pivotal design fact: invoking JDBC code on another thread without framework-supported context propagation does not automatically participate in the original thread's transaction.

**Never treat `TransactionSynchronizationManager` as an API for repositories to mutate resources directly.** It is an internal mechanism to understand so you avoid misusing connections; repositories should use `JdbcTemplate` or `DataSourceUtils` instead of manipulating thread-local resources directly.

### One DataSource, One Transaction Boundary

For DAOs to share a transaction, they must use **the same datasource managed by the transaction manager** (or a Spring-supported wrapper relationship). If one DAO uses `ordersDataSource` and another uses `auditDataSource`, a standard `DataSourceTransactionManager` **does not automatically create an atomic transaction across two databases**.

Distinguish among:

- **Local JDBC transaction:** one JDBC `Connection` to one resource.
- **Distributed transaction:** multiple resources requiring a dedicated coordinator (e.g., XA/JTA where supported)—not created merely by adding `@Transactional`.
- **Non-database side effects:** emails, HTTP calls, queues, or payments do not roll back with a JDBC transaction; outbox/saga/idempotency patterns may be needed.

## 4. Basic Configuration of Spring JDBC and Transaction Manager

Simple Java configuration when the application already has a declared or configured `DataSource`:

```java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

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
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Requirements:

- `DataSource` must be properly configured (typically a pooled datasource) within the Spring container.
- In Spring Boot, many beans are already **auto-configured** depending on starters/dependencies and existing transaction managers; do not add duplicate beans without checking the active configuration.
- With multiple `DataSource`s or transaction managers, choose the right bean via bean name/qualifier, `@Transactional(transactionManager = "...")`, or equivalent configuration.
- `@EnableTransactionManagement` enables annotation-driven transaction management in plain Spring configuration; Boot applications normally enable this automatically when conditions are met.
- You can use `JdbcTransactionManager` in supported Spring versions for improved JDBC exception translation on commit/rollback; verify your framework version. Connection-binding semantics remain similar.

Using `JdbcTemplate` and transaction management requires the Spring JDBC and Spring Transaction modules matching your project's Spring version. These imports and proxy mechanisms belong to Spring, **not the standard JDBC API**.

## 5. `JdbcTemplate`: Running SQL on Transaction-Bound Connections

`JdbcTemplate` removes boilerplate around `Connection`, `PreparedStatement`, and `ResultSet`. More importantly in this context, it acquires and releases connections in a Spring transaction-aware manner, enabling participation in **the active transaction**.

Assume these tables:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE order_audit (
    order_id BIGINT NOT NULL,
    action VARCHAR(40) NOT NULL
);
```

Example Spring repository using `JdbcTemplate`:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class JdbcOrderRepository {
    private final JdbcTemplate jdbc;

    public JdbcOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public boolean reserveStock(long productId, int quantity) {
        int changed = jdbc.update(
                "UPDATE inventory SET available = available - ? " +
                "WHERE product_id = ? AND available >= ?",
                quantity, productId, quantity);
        return changed == 1;
    }

    public void insertOrder(long orderId, long productId, int quantity) {
        int changed = jdbc.update(
                "INSERT INTO orders (id, product_id, quantity) " +
                "VALUES (?, ?, ?)",
                orderId, productId, quantity);

        if (changed != 1) {
            throw new IllegalStateException(
                    "Expected exactly one inserted order");
        }
    }

    public void insertAudit(long orderId) {
        jdbc.update(
                "INSERT INTO order_audit (order_id, action) " +
                "VALUES (?, ?)",
                orderId, "CREATED");
    }
}
```

`JdbcTemplate.update(...)` runs parameterized SQL; values are bound via JDBC `PreparedStatement`. By default it opens and closes statements and result sets; Spring still requires a properly configured `DataSource`.

The service layer defines **the business boundary**:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcOrderRepository repository;

    public OrderService(JdbcOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void placeOrder(
            long orderId, long productId, int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }

        boolean reserved =
                repository.reserveStock(productId, quantity);

        if (!reserved) {
            throw new IllegalStateException(
                    "Product is missing or stock is insufficient");
        }

        repository.insertOrder(orderId, productId, quantity);
        repository.insertAudit(orderId);

        // Do not call connection.commit() here:
        // the transaction manager finishes the transaction after the method.
    }
}
```

When `placeOrder(...)` is invoked **through the Spring transaction proxy** and the repository uses the matching `JdbcTemplate/DataSource`, all three SQL statements belong to the same transaction. If `insertOrder(...)` violates a primary key or `insertAudit(...)` throws an unchecked exception, Spring marks the transaction for rollback by default.

**Distinctions to keep clear:**

- `@Transactional` does not replace the `WHERE` predicate guarding inventory. Code must still validate `quantity > 0` and verify `executeUpdate()` returns `1`.
- Code does not open a new connection per repository method even though they are called sequentially.
- `JdbcTemplate` translates standard `SQLException` into Spring's unchecked `DataAccessException` hierarchy; the application may add a business-error mapping layer if needed.
- If no transaction is active, `JdbcTemplate.update(...)` calls still execute individually under datasource defaults (typically auto-commit). Tests must therefore verify `@Transactional` **is actually active**, not just present in source code.
- Using `@Transactional` with one `DataSource` does not roll back non-JDBC actions like sending emails or calling REST endpoints.

## 6. Major Trap: `@Transactional` Paired with Raw `dataSource.getConnection()`

A service may already carry `@Transactional`:

```java
@Transactional
public void placeOrder(...) {
    stockDao.reserve(...); // JdbcTemplate: participates in transaction.
    auditDao.write(...);   // Calls raw DataSource.getConnection().
}
```

Suppose `auditDao` manually runs:

```java
// WARNING: not guaranteed to join the active Spring transaction
// when dataSource is a standard pool or target DataSource.
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "INSERT INTO order_audit (order_id, action) VALUES (?, ?)")) {

    statement.setLong(1, orderId);
    statement.setString(2, "CREATED");
    statement.executeUpdate();
}
```

**What can happen:** `DataSourceTransactionManager` acquired and bound connection A for the transaction. Calling `dataSource.getConnection()` directly on the pool can borrow connection B; connection B may have `autoCommit=true`, committing the audit row independently. If the service fails and Spring rolls back connection A, the audit on B remains persisted.

Therefore, **never assume an annotation covers every JDBC call inside the same method**. How the connection is acquired and which `DataSource` identity is used determine whether SQL runs on the transaction-bound connection.

Important exception: if code receives a properly configured **`TransactionAwareDataSourceProxy`**, `getConnection()` and `close()` through that proxy can be routed into the active transaction. However, that is a **feature of the Spring proxy**, not of a raw pooled `DataSource`, and must be explicitly configured and tested.

### Three Safe Paths

1. **Preferred:** use `JdbcTemplate`/`NamedParameterJdbcTemplate` with the `DataSource` managed by the transaction manager.
2. **When low-level JDBC APIs are needed:** acquire connections via `DataSourceUtils.getConnection(dataSource)` and release with `DataSourceUtils.releaseConnection(...)`.
3. **For legacy libraries expecting only `DataSource.getConnection()`:** consider passing a `TransactionAwareDataSourceProxy` wrapping **the target DataSource** rather than rewriting the whole library; verify compatibility and avoid mis-wiring proxies on the transaction manager side.

Do not mix these paths arbitrarily. In multi-datasource projects, confirm the exact same target pool and transaction manager before expecting shared transactions.

## 7. `DataSourceUtils`: Manual JDBC That Respects Spring Transactions

When low-level control over `PreparedStatement`/`ResultSet` is required, Spring provides `DataSourceUtils`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.springframework.jdbc.datasource.DataSourceUtils;

public final class LowLevelProductDao {
    private final DataSource dataSource;

    public LowLevelProductDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int readStock(long productId) throws SQLException {
        Connection connection =
                DataSourceUtils.getConnection(dataSource);

        try {
            String sql =
                    "SELECT available FROM inventory WHERE product_id = ?";

            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {

                statement.setLong(1, productId);

                try (ResultSet rs = statement.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Product not found");
                    }
                    return rs.getInt(1);
                }
            }
        } finally {
            DataSourceUtils.releaseConnection(
                    connection, dataSource);
        }
    }
}
```

Key notes:

- `DataSourceUtils.getConnection(dataSource)` participates in Spring's resource-binding mechanism. When an appropriate transaction is active, it returns **the connection bound to that transaction**.
- `DataSourceUtils.releaseConnection(connection, dataSource)` **does not close a physical/logical connection belonging to an active transaction** the way direct `close()` does. It releases the resource only when Spring determines it should be released.
- **Do not put a `Connection` obtained from `DataSourceUtils` inside `try (Connection c = ...)`** and auto-call `c.close()`. Calling close can terminate access to the connection while the transaction still needs it.
- `PreparedStatement` and `ResultSet` **still belong to the DAO**, so close them with `try-with-resources` in scope.
- If `readStock()` declares `throws SQLException` and the outer service uses `@Transactional`, **a checked `SQLException` does not trigger rollback by default**. Define explicit exception rules at the transaction layer (see section 10).
- Outside a Spring transaction, `DataSourceUtils` still acquires and releases connections via Spring's management rules; calling it does not automatically open a long-lived business transaction.

**Prefer `JdbcTemplate`** for everyday CRUD, since the template already handles transaction participation and exception translation, reducing risks of missed releases or wrong timeouts. Reserve `DataSourceUtils` for genuinely low-level JDBC work that `JdbcTemplate` does not cover cleanly.

## 8. `TransactionAwareDataSourceProxy` for Legacy Libraries

Legacy libraries often accept only `javax.sql.DataSource` and run:

```java
try (Connection c = suppliedDataSource.getConnection()) {
    // Execute SQL using c.
}
```

Such libraries have no awareness of `JdbcTemplate` or `DataSourceUtils`. Spring provides `TransactionAwareDataSourceProxy` to wrap a target datasource so this style of code **sees transaction-aware connections**.

Conceptual configuration example:

```java
import javax.sql.DataSource;
import org.springframework.jdbc.datasource.TransactionAwareDataSourceProxy;

// targetDataSource is the pool managed by the transaction manager.
DataSource legacyFacingDataSource =
        new TransactionAwareDataSourceProxy(targetDataSource);

// Pass legacyFacingDataSource to the legacy library.
// The transaction manager continues managing targetDataSource.
```

Notes:

- The proxy intercepts `getConnection()` and `close()` to align with Spring transactions; it does not create distributed transactions.
- **The transaction manager must reference the appropriate target DataSource**, without creating arbitrary circular proxy chains. Standard usage passes the wrapper to legacy code expecting the standard `DataSource` API.
- Any manual `commit()`, `rollback()`, or session-state changes performed by the library still need evaluation. A proxy cannot render an aggressively transaction-owning library harmless.
- Test with **real database rollbacks** to prove library operations participate in the transaction; relying on the `DataSource` interface alone is insufficient.
- Do not use the proxy as an excuse to mix raw `getConnection()` and `DataSourceUtils` without understanding the actual dependency wiring.

## 9. Proxy Pitfalls That Prevent `@Transactional` from Running

Under Spring's common proxy-based transaction mechanism, annotations apply only when calls **pass through the Spring proxy**—merely writing the annotation in source code is not enough.

### Self-Invocation Within the Same Bean

```java
@Service
public class CheckoutService {

    public void checkout() {
        this.persistOrder(); // Self-invocation: bypasses transaction proxy.
    }

    @Transactional
    public void persistOrder() {
        // JDBC operations...
    }
}
```

In standard proxy mode, calling `this.persistOrder()` bypasses the transaction interceptor. If no outer transaction is active, the SQL statements may execute individually. Fix this by placing transaction boundaries on **public entry-point methods invoked externally through the proxy**, or moving the work into another properly injected Spring bean.

### Instantiating Objects Manually with `new`

```java
CheckoutService service = new CheckoutService();
service.persistOrder(); // Not a Spring-managed bean/proxy.
```

This snippet also lacks injected dependencies. Spring never manages transactions for objects instantiated manually outside the container like this.

### Method Visibility, `final` Classes/Methods, and Proxy Types

Interception capabilities can vary by **proxy type** (JDK interface proxy vs. class-based proxy), Spring version, and configuration. Do not rely on transaction annotations on `private` methods or self-invocation; `final` methods and `final` classes also face restrictions with class-based proxies. The safe, clear convention is placing `@Transactional` on **public service methods** invoked through a Spring-managed bean, verified by integration tests.

### Switching Threads or Running Asynchronous Tasks

An imperative JDBC transaction is thread-bound. When a `@Transactional` service spawns:

```java
new Thread(() -> repository.insertAudit(...)).start();
```

the original thread's transaction context **does not automatically propagate** to the new thread. Likewise, with `@Async`, `CompletableFuture`, or thread pools, design dedicated transactions for work running on target threads when needed. Never share an active transactional `Connection` across threads assuming it is safe.

Spring provides different transaction models for reactive stacks, yet this lesson covers **synchronous JDBC**—never mechanically apply these thread-bound assumptions to R2DBC/reactive contexts.

## 10. Exceptions Control Rollback: Checked vs. Unchecked Differ

Standard Spring `@Transactional` defaults:

- Throwing a **`RuntimeException`** or **`Error`** out of a transactional method → transaction is marked for rollback.
- Throwing a **checked exception** such as `SQLException` → **does not automatically roll back by default** unless configured otherwise.

This distinction is critical when mixing raw JDBC with Spring.

### `JdbcTemplate` and `DataAccessException`

`JdbcTemplate` typically catches `SQLException`, runs Spring's `SQLExceptionTranslator`, and throws `DataAccessException`, an **unchecked exception**. For instance, when an `INSERT` violates a constraint, the repository may throw `DataIntegrityViolationException`; it propagates out of `@Transactional` and Spring rolls back by default.

Do not assume every translated error produces the exact same subclass across drivers. Spring's classification and SQLState/vendor codes can vary by driver and version, requiring integration tests.

### Raw JDBC with `throws SQLException`

If a service receives a checked `SQLException` from a DAO using `DataSourceUtils` and needs rollback when that exception escapes, declare:

```java
import java.sql.SQLException;
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = SQLException.class)
public void runJdbcSteps() throws SQLException {
    lowLevelDao.stepOne();
    lowLevelDao.stepTwo();
}
```

This illustrates a method inside a Spring-managed service. `rollbackFor` applies rollback rules when that exception type exits the method. Never catch `SQLException` only to swallow the error and return a fake success.

Another option is translating it into an unchecked data-access exception **preserving the cause**, so the service and transaction manager handle errors uniformly.

### Swallowing Exceptions Makes Spring Think Everything Succeeded

```java
@Transactional
public void saveSomething() {
    try {
        repository.insert();
    } catch (RuntimeException failure) {
        logger.warn("Insert failed", failure);
        // If merely logged and returned, the proxy sees normal completion.
    }
}
```

If nothing else marked the transaction rollback-only, Spring may **commit** changes made prior to the error. When an error should abort the entire business flow, **rethrow the exception** or explicitly mark rollback-only when handling intentionally.

Example within code owned by the transaction manager:

```java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

TransactionAspectSupport.currentTransactionStatus()
        .setRollbackOnly();
```

This mechanism is tightly coupled to the active Spring transaction context; avoid using it casually in place of clean exception/result design. If no transaction aspect is active, accessing the status can fail.

**Never convert valid business outcomes into DB errors arbitrarily.** “Insufficient stock” may be a domain outcome; if prior steps already deducted funds or wrote rows in the same transaction and must be undone, the service must explicitly trigger rollback.

## 11. Propagation: Not Every `@Transactional` Shares One Transaction

A `@Transactional` method can invoke another method carrying the same annotation. Behavior depends on **propagation** and whether the call passes through an appropriate proxy.

| Propagation | Common Meaning in Spring | Important Caveat |
| --- | --- | --- |
| `REQUIRED` (default) | Joins current transaction; creates one if none exists | Multiple DAOs/services share one transaction when called via proxy |
| `REQUIRES_NEW` | Suspends current transaction and starts an **independent transaction** | May require an extra connection; inner commit is not rolled back by outer failure |
| `NESTED` | Uses a savepoint inside one physical transaction if supported by manager/driver | Not the same as `REQUIRES_NEW`; must verify savepoint support |
| `SUPPORTS` | Joins transaction if present; otherwise runs non-transactionally | Write code may auto-commit when no transaction exists |
| `MANDATORY` | Requires an existing active transaction | Useful to forbid calling critical write APIs outside a transaction |
| `NOT_SUPPORTED` | Suspends existing transaction, runs without transaction | Inner reads/writes sit outside the outer transaction |
| `NEVER` | Must run without an active transaction | Throws error if called inside a transaction |

Example:

```java
@Transactional
public void placeOrder(...) {
    repository.reserve(...);
    auditService.saveAuditIndependently(...);
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void saveAuditIndependently(...) {
    auditRepository.write(...);
}
```

This assumes `auditService` is **a separate bean** called through the Spring proxy. With `REQUIRES_NEW`, writing the audit uses its own transaction. If the outer transaction rolls back after the audit commits, the audit row **still persists**. That may suit technical diagnostic logs, yet is usually **wrong** if the audit should reflect only successfully placed orders.

### `REQUIRES_NEW` Impacts the Connection Pool

In the local JDBC transaction model, the outer transaction already holds a connection; opening an independent inner transaction can require **a second connection**. If all threads hold outer connections while waiting for inner connections under `REQUIRES_NEW`, the pool risks exhaustion or resource-starvation deadlock.

Therefore, do not add `REQUIRES_NEW` just to “make sure a child method has a transaction”. `REQUIRED` is already the default for joining the active transaction. When genuinely needing an independent transaction, budget for concurrent connections and recovery from pool checkout timeouts.

### `NESTED` and Savepoints

With `DataSourceTransactionManager` and a savepoint-capable driver, `NESTED` can create a savepoint within the same physical transaction. Rolling back the nested block reverts to the savepoint, while the outer transaction still determines the final commit.

Never assume `NESTED` works everywhere, especially with other transaction managers or mixed ORM/resource stacks. Verify the driver, platform transaction manager, and test real behavior.

## 12. Isolation, Read-Only, and Timeout Belong to Transaction Scope

Spring allows declaring:

```java
@Transactional(
        isolation = Isolation.READ_COMMITTED,
        readOnly = true,
        timeout = 5)
public List<Product> listProducts() {
    return productDao.findVisibleProducts();
}
```

This uses `org.springframework.transaction.annotation.Isolation`. Semantics:

- `isolation` requests a transaction isolation level, yet the driver/database must support it; identical isolation names do not guarantee identical locking/snapshot behavior across all DBMSs.
- `readOnly=true` is normally a **hint/configuration cue** for the transaction and data-access layer. It **does not replace database permissions** and does not guarantee `INSERT` statements cannot run.
- `timeout=5` declares a transaction time limit enforced by Spring's transaction manager mechanics. For JDBC, applying the limit to statements depends on the access tool and driver; it is **not a strict end-to-end deadline** covering pool borrowing, fetching, commit, rollback, and external APIs.

`JdbcTemplate` and Spring transaction-aware tools normally propagate transaction timeouts onto `Statement`s. When writing lower-level JDBC with `DataSourceUtils`, apply the active transaction timeout to statements using the Spring helper when needed:

```java
import org.springframework.jdbc.datasource.DataSourceUtils;

PreparedStatement statement = connection.prepareStatement(sql);

DataSourceUtils.applyTransactionTimeout(
        statement, dataSource);
```

This merely illustrates operating on a statement created from a connection targeting the exact `DataSource`. Ensure statements are closed in scope with proper exception handling. Without Spring's helper, raw JDBC code calling `setQueryTimeout(...)` directly may ignore framework-managed transaction deadlines.

**Propagation note:** when a `@Transactional(REQUIRED)` method joins an existing transaction, isolation/timeout/read-only attributes on the inner method do not necessarily start a new physical transaction or override outer transaction properties. Verify actual transaction boundaries and test your configuration.

## 13. `TransactionTemplate`: Explicitly Scoping Transactions Under Spring Management

Not every project suits method-level annotations. When you want a transaction wrapping **only a specific code block**, Spring offers `TransactionTemplate`.

```java
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public final class ProgrammaticOrderService {
    private final TransactionTemplate transactions;
    private final JdbcOrderRepository repository;

    public ProgrammaticOrderService(
            PlatformTransactionManager manager,
            JdbcOrderRepository repository) {
        this.transactions = new TransactionTemplate(manager);
        this.repository = repository;
    }

    public void placeOrder(
            long orderId, long productId, int quantity) {

        transactions.executeWithoutResult(status -> {
            if (quantity <= 0) {
                throw new IllegalArgumentException("Invalid quantity");
            }

            if (!repository.reserveStock(productId, quantity)) {
                throw new IllegalStateException(
                        "Insufficient stock or unknown product");
            }

            repository.insertOrder(orderId, productId, quantity);
            repository.insertAudit(orderId);
        });
    }
}
```

`TransactionTemplate` still uses `PlatformTransactionManager`, so `JdbcTemplate` calls on the same datasource participate just as they do with `@Transactional`. It makes boundaries visible at the call site and reduces proxy-related **self-invocation** risks because the transaction opens directly via template invocation.

Notes:

- `TransactionTemplate` is not a standard JDBC API.
- The template applies configured rollback and propagation rules; isolation and timeout can be customized on the template instance if needed.
- Inside the callback, **never manually call `Connection.commit()`** once Spring manages transaction completion.
- By default, throwing unchecked exceptions signals failure; checked exceptions inside callbacks must follow the chosen callback API.
- Keeping a callback overly broad holds the connection across pure Java work or non-DB network calls; keep transaction scopes tight.

## 14. Why `JdbcTemplate` Alone Does Not Guarantee Correct Transactions

Several failures remain possible even when using Spring:

1. **Service is not called through a proxy:** the annotation exists, yet no transaction is active.
2. **Repository and transaction manager use different DataSources:** SQL runs on a pool/connection outside that transaction.
3. **Child method uses `REQUIRES_NEW` or `NOT_SUPPORTED` unintentionally:** work detaches from the outer transaction.
4. **DAO catches and swallows exceptions:** the transaction manager never receives failure signals.
5. **Writes run on another thread:** they do not automatically share the original thread's bound connection.
6. **Using `@Transactional(readOnly=true)` as access control:** the database role may still permit writes.
7. **Relying on Spring to prevent lost updates:** the transaction manager does not generate `WHERE version=?` predicates or enforce multi-row invariants.
8. **Starting multiple independent transactions for one business workflow:** service returns success after partial commits.
9. **Calling HTTP, email, or queues inside a transaction:** DB rollback does not undo external system side effects.
10. **Holding `ResultSet`/`Connection` past scope:** resources may be invalid after Spring completes the transaction.

Thus, annotations and templates are **orchestration mechanisms**—they never replace conditional SQL, data constraints, idempotency, concurrency testing, and observability.

## 15. Testing Both Models Against a Real Database

Unit tests mocking `JdbcTemplate` or `Connection` verify method calls, yet **never prove** SQL steps actually shared a transaction. Use **integration tests** with a real datasource, transaction manager, and target database or equivalent test environment.

### Scenario Testing Rollback Through Spring

Using `OrderService.placeOrder(...)` from section 5. Setup:

```text
inventory: product_id=101, available=10
orders: id=900 already exists
order_audit: no audit row yet for this test
```

Call:

```java
orderService.placeOrder(900L, 101L, 2);
```

Sequence:

1. `reserveStock(...)` updates `available` from `10` to `8`.
2. `insertOrder(900, ...)` violates the primary key since `id=900` already exists; `JdbcTemplate` throws an unchecked data-access error.
3. The service's transaction proxy rolls back all changes executed within the transaction.
4. The test uses **a fresh connection** or reads outside the test transaction to verify `inventory.available` is still `10`, not `8`.

If a repository checked out raw `dataSource.getConnection()` and committed independently, this test exposes that inventory remained deducted after the outer transaction rolled back.

Illustrative JUnit 5 Spring Boot integration test with datasource, schema, and fixtures already configured:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.dao.DataIntegrityViolationException;

@SpringBootTest
class OrderServiceTransactionIT {
    @Autowired
    private OrderService orderService;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void rollsBackReservationWhenOrderInsertFails() {
        // Fixtures seeded by pre-test setup/migration:
        // product 101 has available=10, order 900 already exists.
        assertThrows(DataIntegrityViolationException.class,
                () -> orderService.placeOrder(900L, 101L, 2));

        Integer available = jdbc.queryForObject(
                "SELECT available FROM inventory WHERE product_id = ?",
                Integer.class,
                101L);

        assertEquals(10, available);
    }
}
```

Ensure prerequisites hold: `@SpringBootTest` loads real beans, the test database supports transactions and unique constraints, fixtures are seeded beforehand, and each test is isolated. If a DBMS/driver maps duplicate keys to a different `DataAccessException` subclass, adjust the assertion to **the verified classification contract** without swallowing errors or skipping rollback verification.

**Crucial point:** Do not casually place `@Transactional` on the test method or test class itself. In many Spring Test setups, a transactional test **rolls back at the end of the test**. That can hide the fact that the service failed to open its own transaction, or obscure post-commit observation. To verify service transaction boundaries, manage fixture setup/cleanup explicitly and invoke the service **through its bean proxy** just like production.

### Additional Integration Test Cases

| Test Case | What to Verify |
| --- | --- |
| Spring `JdbcTemplate` inside `@Transactional` | Multiple repositories share one transaction; failure in later step reverts earlier step |
| Raw `DataSource.getConnection()` in DAO | Exposes out-of-transaction writes if target datasource is not transaction-aware |
| `DataSourceUtils.getConnection/releaseConnection` | Low-level operations join transaction and do not prematurely close connection |
| Checked `SQLException` from DAO | Default vs. `rollbackFor=SQLException.class` behave as expected |
| Service self-invoking `@Transactional` method | Detects self-invocation bypassing proxy under current configuration |
| `REQUIRES_NEW` | Inner transaction commits independently; outer rollback does not revert inner |
| `NESTED` | Savepoints work when supported by driver/transaction manager |
| Method running on a new thread | Does not accidentally use caller thread's bound transaction |
| Transaction timeout | Query/statement actually receives proper timeout rather than assuming from annotation |
| Pool reuse | After rollback, connection carries no stale session state into next request |
| Deadlock/serialization failure | Rolls back and retries entire transaction under bounded policy |
| Multiple DataSources | Confirms exactly which resource belongs to the local transaction manager |

## 16. Connection Pools, Performance, and Connection Hold Time

When `@Transactional` begins, the Spring transaction manager typically acquires a connection and may **hold it until the end of the transactional method**, even if SQL execution takes only a tiny fraction of that duration. Example:

```java
@Transactional
public void checkout(Order order) {
    repository.reserveStock(...); // SQL: a few ms

    paymentClient.charge(...);    // External HTTP: potentially several seconds

    repository.insertOrder(...);  // SQL: a few ms
}
```

Holding a transaction open across HTTP calls creates multiple risks:

- Holds the `Connection` far longer than necessary, exhausting the pool under load.
- Holds locks or snapshots longer, increasing lock waits/deadlocks and lowering throughput.
- If the external payment succeeds yet the DB rolls back, external state becomes inconsistent and hard to reconcile.
- Reaching a database timeout does not automatically undo the external payment.

Remediation depends on business requirements: keep DB transaction boundaries short, move external calls out of transactions, and use outbox/saga/idempotency patterns for cross-system consistency. Never simply “put `@Transactional` on the controller” to wrap an entire HTTP request.

### Metrics to Monitor

- Connection pool `active/idle/pending`, checkout wait time, connection hold duration.
- Transaction duration, SQL statements per transaction, p95/p99 query latency.
- Rollback rate, serialization failures, deadlocks, lock waits.
- Nested `REQUIRES_NEW` transactions relative to pool capacity.
- Post-commit/rollback errors, timeouts, connection leaks, or connections failing state reset.
- Partially committed data caused by raw connections running outside transactions.

If a pool is exhausted because transactions hold connections too long, increasing `maximumPoolSize` can overload the database even faster. Investigate transaction scope, SQL, and non-DB work first.

## 17. Choosing an Approach and Responsibility Rules

| Situation | Typically Suitable Choice | Safety Conditions |
| --- | --- | --- |
| Plain Java application | Manual JDBC transactions | Single connection owner; complete commit/rollback/reset/close |
| Spring service using multiple JDBC DAOs | `@Transactional` + `JdbcTemplate` | DAOs share target DataSource and transaction manager; proxy is active |
| Spring needing transaction control over a code block | `TransactionTemplate` | Short callbacks; never manually commit/close bound connection |
| Low-level JDBC code in Spring | `DataSourceUtils` | Properly paired `getConnection/releaseConnection`; manage statements/result sets |
| Legacy library accepting only `DataSource` | `TransactionAwareDataSourceProxy` | Wrap right target, test rollback, prevent unauthorized transaction ownership |
| Multi-threaded background tasks | Dedicated transaction scope per task | Never assume thread-bound context or shared connections |
| Multiple DBs or external services | Appropriate distributed consistency design | Never assume local `@Transactional` covers every resource |

### Pre-Coding Checklist

1. **Who owns the transaction?** Service, transaction manager, or standalone DAO? Exactly one place decides commit/rollback.
2. **Who owns the `Connection`?** Direct borrower or Spring binding it to a transaction? Never close resources you do not own.
3. **Do all DAOs share the same target `DataSource`?** If not, map which transaction applies to each resource.
4. **Do all `@Transactional` calls pass through a proxy?** Watch out for self-invocation, private/final methods, and different threads.
5. **Which exceptions trigger rollback?** Unchecked `DataAccessException` differs from checked `SQLException`; check `rollbackFor` and catch blocks.
6. **Is special propagation used?** `REQUIRES_NEW`, `NESTED`, or `NOT_SUPPORTED` alters atomicity boundaries.
7. **Are conditional SQL and constraints present?** `@Transactional` alone does not prevent lost updates or overselling.
8. **Are external non-DB APIs called inside the transaction?** If yes, review connection hold time and reconciliation strategy.
9. **Are real DB rollbacks tested?** Commit/rollback outcomes must be read back outside the test transaction scope.
10. **Is ambiguous connection/commit handling addressed?** When rollback fails or connectivity drops, avoid returning suspect connections to the pool normally if eviction is supported.

## 18. Practice Exercises

### Exercise 1 — Same Workflow in Two Models

Implement two versions of order placement:

- **Plain JDBC:** a service acquires a `Connection`, sets `autoCommit=false`, executes `UPDATE inventory` and `INSERT orders` on the same connection, and rolls back on error.
- **Spring:** place `@Transactional` on a Spring-managed service, call matching `JdbcTemplate` DAOs, and never manually commit.

Use the same schema, inputs, and constraints; verify behavior when both steps succeed, when stock runs out, and when `INSERT` hits a unique violation. Compare transaction boilerplate lines without **sacrificing error control**.

### Exercise 2 — Intentionally Triggering a Bug with Raw DataSource

Inside a `@Transactional` service, use `JdbcTemplate` for step 1 and raw `dataSource.getConnection()` directly on the pool for step 2. Trigger an error after step 2 and check whether any row committed independently. Then fix it using `JdbcTemplate` or `DataSourceUtils`, and verify both steps roll back.

Run only on a test database. Never conclude transactions work just because “no error appeared”; always read data back after failure.

### Exercise 3 — Checked Exceptions and Propagation

Create a DAO using `DataSourceUtils` that can throw `SQLException`. Compare default `@Transactional` versus `@Transactional(rollbackFor = SQLException.class)`. Add an inner bean with `REQUIRES_NEW`, force the outer transaction to roll back, and verify the inner transaction committed independently as designed.

### Exercise 4 — Proxies and Threads

Invoke a `@Transactional` method via `this.method()`, then invoke the same method from a separate Spring bean. Compare transaction status and DB postconditions. Run a DAO on a new thread and observe why the original thread's transaction does not follow.

### Exercise 5 — Connection Hold Time and Timeouts

Measure connection hold time in a transactional service containing fast queries plus a slow HTTP call. Move the HTTP call outside the DB transaction using an appropriate design; compare active/idle/pending pool metrics, p95/p99 latency, and error handling. Never draw broad conclusions from a single-threaded benchmark.

### Self-Check Questions

- Why does `@Transactional` not guarantee `dataSource.getConnection()` on a raw pool returns the Spring-managed connection?
- How does `DataSourceUtils.releaseConnection(...)` differ from `Connection.close()` when a connection is bound to an active transaction?
- When `JdbcTemplate` throws `DataAccessException`, why does Spring usually roll back by default? What about checked `SQLException`?
- Why can self-invocation prevent `@Transactional` from applying in proxy mode?
- How do `REQUIRES_NEW` and `NESTED` differ in commit scope and connection usage?
- When a transactional service calls an external payment API, does a DB rollback revert the payment?
- Why can putting `@Transactional` on a test method itself hide service transaction-boundary bugs?
- What must be verified before claiming two `JdbcTemplate` instances participate in the same transaction?
- Is `readOnly=true` a DB write-permission enforcement mechanism?
- Why can `TransactionTemplate` avoid the self-invocation pitfall of transaction annotations?

## 19. Summary

1. **Manual JDBC** provides direct transaction control while forcing the application to own all `commit()`, `rollback()`, connection-state restoration, and cleanup logic.
2. **Spring's transaction manager** coordinates a single JDBC connection across compatible operations within the transaction scope; `JdbcTemplate` is the solid default for Spring JDBC CRUD.
3. **`@Transactional` does not automatically make every `getConnection()` call transaction-aware.** Use `JdbcTemplate`, `DataSourceUtils`, or proxies for legacy code; avoid raw pool checkouts escaping the transaction.
4. **Understand proxies, threads, and propagation.** Self-invocation, `REQUIRES_NEW`, `NESTED`, and cross-thread tasks alter actual transaction boundaries.
5. **Rollback depends on exception type and configured rules.** Unchecked `DataAccessException` normally triggers default rollback; checked `SQLException` needs explicit rules or proper translation.
6. **Spring does not replace data rules.** Conditional SQL, constraints, concurrency control, and idempotency policies must still be engineered.
7. **Test against a real database and measure connection hold times.** Success paths, rollbacks, error handling, and pool behavior must be verified rather than assumed from annotations.

**Conclusion:** the difference between self-managed connections and Spring transaction-bound connections lies in **ownership and sharing the same JDBC `Connection` within the proper transaction scope**. When the service layer owns transaction boundaries, DAOs use Spring transaction-aware tools, and tests verify real rollbacks, you reduce boilerplate while preserving atomicity and maintainability in JDBC systems.
