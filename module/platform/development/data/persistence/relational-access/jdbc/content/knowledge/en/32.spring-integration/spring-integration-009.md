# Avoiding Manual Commits or Closing Connections Owned by the Spring Framework

In the **Spring Integration** chapter, Java applications still perform CRUD using JDBC: creating `PreparedStatement`s, binding SQL parameters, reading `ResultSet`s, and handling errors. The difference is that **ownership of `Connection` and transactions** may already be managed by Spring. When combining `@Transactional` with `JdbcTemplate` or `DataSourceUtils`, a misplaced `connection.commit()`, `rollback()`, `setAutoCommit(...)`, or `close()` can break a multi-step transaction, return a connection to the pool prematurely, or execute SQL outside the transaction the developer assumes is active.

For instance, a money transfer service runs two `UPDATE` statements: debiting the source balance and crediting the destination balance. The service layer opens a transaction with `@Transactional`; the repository runs SQL via `JdbcTemplate`. If the repository commits manually after the debit and the credit then throws an error, Spring can no longer roll back the whole operation as expected. Conversely, if a DAO calls `dataSource.getConnection()` directly on a standard pool, it may borrow **a different connection** from the one Spring bound to the transaction, leaving that SQL statement uncovered by `@Transactional`.

This lesson focuses on **the resource ownership contract** in Spring JDBC: who starts and ends transactions, who borrows and releases `Connection`s, when to close `PreparedStatement`/`ResultSet`, how to use `DataSourceUtils` when plain JDBC is required, and how to write tests proving real rollbacks occur.

## 1. Who Owns What in a Spring JDBC Transaction?

When a Spring method is called through a `@Transactional` proxy with an appropriate transaction manager, the typical execution flow is:

```text
Caller
  |
  v
Spring transaction proxy / interceptor
  | begins or joins transaction
  v
PlatformTransactionManager
  | acquires/binds JDBC Connection to thread transaction context
  v
@Transactional Service
  |
  +--> Repository A --> JdbcTemplate --> SQL UPDATE
  |
  +--> Repository B --> JdbcTemplate --> SQL INSERT
  |
  v
Service returns or throws exception
  |
  v
Transaction manager --> COMMIT or ROLLBACK
  |
  v
Releases/resets Connection and returns to DataSource/pool
```

This diagram represents the **local JDBC transaction** model with `DataSourceTransactionManager` or `JdbcTransactionManager` and components sharing one properly configured data source. With JTA, JPA, multiple data sources, or other proxy/lazy-connection setups, implementation details may vary; never generalize this model blindly to every transaction manager.

| Resource or Decision | Responsible Party in Spring JDBC |
| --- | --- |
| Beginning transaction, setting isolation, `autoCommit` state | Transaction manager |
| `commit()` or `rollback()` of a Spring-managed transaction | Transaction manager |
| Binding/reusing connection per transaction context | Spring via `DataSourceUtils` or integration layer |
| Closing an operation's `PreparedStatement` and `ResultSet` | `JdbcTemplate` or the code owning them |
| Releasing connection after transaction ends | Spring transaction infrastructure and pool |
| Deciding rollback based on business errors | Service layer and `@Transactional` policy |

**Core rule:** When a `Connection` belongs to a framework-managed transaction, a DAO must **never** decide `commit`, `rollback`, change `autoCommit`, or directly close that connection. Closing the DAO's own statements and result sets remains mandatory.

## 2. Why Can Direct `DataSource.getConnection()` Be Dangerous?

In plain JDBC, the following pattern is valid when **the method borrows and owns the connection itself**:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps =
             connection.prepareStatement("SELECT COUNT(*) FROM customer");
     ResultSet rs = ps.executeQuery()) {
    rs.next();
    long count = rs.getLong(1);
}
```

Yet inside a Spring transaction with a connection already bound to the thread, calling `dataSource.getConnection()` directly on `HikariDataSource` or a standard pool **does not necessarily** return the connection participating in the transaction. It may check out an independent connection running with `autoCommit=true`.

Broken example inside a repository called from `@Transactional`:

```java
// WRONG in a Spring transaction if this DataSource is a standard pool:
public void insertAuditWrong(DataSource dataSource, long customerId)
        throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(
                 "INSERT INTO customer_audit(customer_id) VALUES (?)")) {
        ps.setLong(1, customerId);
        ps.executeUpdate();  // May auto-commit outside the service transaction.
    }
}
```

If the service subsequently rolls back, changes in `customer_audit` may **not be undone** because they executed on a separate connection. `try-with-resources` cleanly closes the connection the DAO borrowed, yet the bug is that **it borrowed the wrong connection** relative to the intended transaction boundary.

Spring provides `TransactionAwareDataSourceProxy` for legacy JDBC components that must call `DataSource.getConnection()` directly. That proxy can redirect calls to the transaction-aware connection and adapt `close()` behavior; however, **never assume every `DataSource` is wrapped in that proxy**. For modern Spring code, prefer `JdbcTemplate` or `DataSourceUtils` instead of relying implicitly on a proxy.

## 3. Preferred Approach: `@Transactional` in the Service and `JdbcTemplate` in DAOs

Assume the `account` table has `id BIGINT PRIMARY KEY` and `balance DECIMAL(18,2) NOT NULL` on a transaction-capable DB. The service must transfer money from source to destination **atomically (commit together or roll back together)**.

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer request");
        }

        int debit = jdbc.update("""
                UPDATE account
                SET balance = balance - ?
                WHERE id = ? AND balance >= ?
                """, amount, fromId, amount);

        if (debit != 1) {
            throw new IllegalStateException(
                    "Source account missing or insufficient balance");
        }

        int credit = jdbc.update("""
                UPDATE account
                SET balance = balance + ?
                WHERE id = ?
                """, amount, toId);

        if (credit != 1) {
            throw new IllegalStateException("Destination account not found");
        }
    }
}
```

This is a **transaction example**, not a complete payment system. Real projects require currency rules, idempotency protection, concurrent lock ordering, deadlock handling, access control, and auditing. `jdbc.update(...)` uses `?` placeholders so values never concatenate into SQL syntax; Spring manages statements, connections, and translates `SQLException` into `DataAccessException`.

With proper transaction manager configuration:

1. The caller invokes `transfer(...)` **through the Spring proxy**, not via `this` inside the same bean.
2. Spring starts a transaction or joins an existing one.
3. Both `jdbc.update(...)` calls acquire the transaction-bound connection through Spring infrastructure.
4. If `debit` or `credit` violates an invariant, the service throws `IllegalStateException` (unchecked).
5. Under `@Transactional`'s common default rollback policy, unchecked exceptions and `Error` trigger rollback.
6. If the method completes normally, the transaction manager commits according to scope and propagation.

There are no `connection.commit()`, `rollback()`, or `close()` calls anywhere in the repository or service. **That is intentional**, not an oversight.

### Configuration Must Match the Exact Data Source

Example Spring Java configuration for an application with **a single `DataSource`**:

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
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

This assumes a `DataSource` bean connected to the target DB already exists. **Do not create a duplicate transaction manager** if Spring Boot or your setup already configures an appropriate one; inspect your active configuration. `JdbcTransactionManager` is a related Spring JDBC choice adding exception translation on commit/rollback. Whichever manager you use, it must manage **the exact same underlying connection source** that `JdbcTemplate` uses; any proxies/wrappers must be wired consistently.

If a project mixes JPA and JDBC, do not assume adding a second `DataSourceTransactionManager` is right. Determine which transaction manager owns the operations and whether JDBC participates in that transaction per JPA/provider setup, or deliberately design separate boundaries.

## 4. Never Call `commit()`, `rollback()`, or Change `autoCommit` in a DAO

In plain JDBC, developers may write:

```java
connection.setAutoCommit(false);
try {
    executeFirstUpdate(connection);
    executeSecondUpdate(connection);
    connection.commit();
} catch (SQLException failure) {
    connection.rollback();
    throw failure;
}
```

This is the **self-owned transaction** model and is valid **outside** the framework. When `connection` is managed by Spring's transaction manager, however, none of those calls belong inside a DAO:

- `commit()` can end the transaction **before** the service finishes remaining steps.
- `rollback()` can abort changes from multiple sibling DAOs in the same transaction, contradicting the service layer's policy.
- `setAutoCommit(true)` can cause an implicit commit per JDBC rules when switching modes, or corrupt connection state managed by Spring.
- `setAutoCommit(false)`/`setTransactionIsolation(...)`/`setReadOnly(...)` can overwrite settings Spring applied for the transaction.
- `close()` on a transaction-managed connection can break subsequent SQL calls or corrupt pool lifecycle handling.

With Spring transactions, **only the manager decides when a transaction ends**. To adjust isolation, timeout, or read-only mode for the entire transaction, configure them on the transaction boundary:

```java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(
        isolation = Isolation.READ_COMMITTED,
        timeout = 10,
        readOnly = true)
public void generateReport() {
    // Use JdbcTemplate to read; do not mutate Connection directly.
}
```

This is a valid method annotation inside a Spring bean backed by a transaction manager. `readOnly=true` is a hint that drivers/DBs may enforce differently; **it does not replace a DB account restricted to `SELECT` privileges**. Available isolation levels and timeouts also depend on the database, driver, and transaction manager.

## 5. Writing Plain JDBC in Spring: Using `DataSourceUtils` Properly

Occasionally you need driver-specific APIs or `PreparedStatement` control that `JdbcTemplate` does not wrap conveniently. Within a Spring-managed transaction, the standard pattern is acquiring the connection via **`DataSourceUtils.getConnection(dataSource)`** and releasing it via **`DataSourceUtils.releaseConnection(connection, dataSource)`**.

Example DAO using standard JDBC inside Spring:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.springframework.jdbc.UncategorizedSQLException;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;

@Repository
public class AuditJdbcDao {
    private final DataSource dataSource;

    public AuditJdbcDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long customerId, String action) {
        String sql = """
                INSERT INTO customer_audit (customer_id, action)
                VALUES (?, ?)
                """;

        Connection connection = DataSourceUtils.getConnection(dataSource);
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setString(2, action);

            // Optional: apply active transaction timeout
            // to the statement when writing plain JDBC.
            DataSourceUtils.applyTransactionTimeout(ps, dataSource);

            if (ps.executeUpdate() != 1) {
                throw new IllegalStateException(
                        "Audit INSERT must affect exactly one row");
            }
        } catch (SQLException failure) {
            throw new UncategorizedSQLException(
                    "Insert customer_audit", sql, failure);
        } finally {
            DataSourceUtils.releaseConnection(connection, dataSource);
        }
    }
}
```

**Two points you must never miss:**

1. `DataSourceUtils.getConnection` uses Spring rules to find and reuse the connection bound to the thread's transaction when the data source and manager are properly configured. Outside a transaction, it can acquire a fresh connection.
2. `DataSourceUtils.releaseConnection` **does not close a connection belonging to an active Spring transaction**; outside a transaction, it releases the connection appropriately. Calling `connection.close()` instead violates the contract.

DAO-created `PreparedStatement`s should be closed with `try-with-resources`. If a `ResultSet` exists, close it before the statement. `UncategorizedSQLException` here is an **unchecked** Spring exception preserving the `SQLException` cause and triggering default rollback when escaping a `@Transactional` method. In real applications, prefer Spring's `SQLExceptionTranslator` (or `JdbcTemplate`) for richer DB-specific classification rather than treating every JDBC failure as uncategorized.

**Never write `try (Connection connection = DataSourceUtils.getConnection(dataSource))`** in a DAO participating in a transaction: that block calls `close()` directly on the connection upon exit, breaking ownership. Calling `DataSourceUtils.releaseConnection(...)` inside `finally` is the matching operation.

### `JdbcTemplate.execute(ConnectionCallback)` When Customization Is Needed

Another option is a callback managed by `JdbcTemplate`:

```java
import java.sql.PreparedStatement;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;

public int updateWithCallback(JdbcTemplate jdbc, long id) {
    return jdbc.execute((ConnectionCallback<Integer>) connection -> {
        // Connection provided by JdbcTemplate; do not close/commit/rollback.
        String sql = "UPDATE job SET attempts = attempts + 1 WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, id);
            return ps.executeUpdate();
        }
    });
}
```

The callback receives a Spring-managed connection for the duration of execution. `JdbcTemplate` acquires and releases the connection properly; your code closes only the statements and result sets it creates. Never retain the `connection` reference for use after the callback finishes or pass it to another thread.

## 6. Comparing Ways to Acquire and Release Connections

| Approach | Suitable Scope | Key Rule |
| --- | --- | --- |
| `JdbcTemplate.query/update/execute` | Everyday Spring JDBC | Never manage connections manually; keep callbacks/`RowMapper` scoped to lifecycle |
| `DataSourceUtils.getConnection` + `releaseConnection` | Plain JDBC needing Spring transaction participation | Always pair get/release; never call `close()` directly |
| `DataSource.getConnection` + `close()` | Plain JDBC **owning its own connection**, outside Spring transactions or with an intentional proxy | Never assume participation in `@Transactional` |
| `TransactionAwareDataSourceProxy` | Integrating legacy code requiring `DataSource.getConnection` | Configure proxy/target cleanly and test; not a general replacement for `JdbcTemplate` |
| `Connection` passed from service | Lower-level DAO within service-owned transaction | DAO closes statements/result sets, **never** commits/rolls back/closes the connection |

A repository should not mix these approaches haphazardly. For instance, if a service uses `JdbcTemplate`, most sibling queries should use it too so every operation passes through the same data source and transaction manager.

Never store a `Connection` in a singleton `@Repository` field to reuse across requests. Singleton Spring beans are shared concurrently across threads; connections carry mutable transaction, cursor, and session state requiring **unit-of-work** lifetimes, not bean lifetimes.

## 7. `@Transactional` Rollback Rules and Caught Exceptions

Spring's common annotation-driven transaction default rolls back when an **unchecked** exception (`RuntimeException` and subclasses) or `Error` escapes the transaction boundary. **Checked** exceptions such as `SQLException` may not trigger rollback by default unless `rollbackFor` or a global policy is configured.

Example method directly throwing a checked exception:

```java
import java.sql.SQLException;
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = SQLException.class)
public void importOrders() throws SQLException {
    // Plain JDBC operations that may throw SQLException.
    // DAO must use Spring transaction-aware connections.
}
```

Note: setting `rollbackFor` **does not automatically fix** a DAO borrowing out-of-transaction connections. Both are required: proper transaction-resource access **and** rollback rules matching the exception types.

### Catching Errors and Returning a Value Can Cause Spring to Attempt Commit

```java
// WRONG if the service intends full rollback when UPDATE fails:
@Transactional
public boolean updateAndIgnoreFailure() {
    try {
        jdbc.update("UPDATE account SET balance = balance - 10 WHERE id = ?", 1L);
        return true;
    } catch (org.springframework.dao.DataAccessException failure) {
        // Error was swallowed; the transaction interceptor sees no exception.
        return false;
    }
}
```

If the exception is caught and the method finishes normally, the transaction interceptor may **attempt to commit**, unless the transaction was already marked rollback-only or the DB refuses to proceed. In PostgreSQL, for example, an SQL error puts the transaction into an aborted state requiring rollback; “swallowing the error” never guarantees subsequent statements can run.

Usually the cleanest design is **letting the exception escape** and translating to business errors **outside** the transaction boundary. When a service must return a business value instead of throwing while still rolling back, explicitly mark rollback-only inside an active Spring transaction:

```java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public boolean updateAndRollbackOnFailure() {
    try {
        jdbc.update("UPDATE account SET balance = balance - 10 WHERE id = ?", 1L);
        return true;
    } catch (org.springframework.dao.DataAccessException failure) {
        TransactionAspectSupport.currentTransactionStatus().setRollbackOnly();
        return false;
    }
}
```

Using `TransactionAspectSupport` is valid only inside an active Spring-managed transaction. In complex business code, throwing a strongly typed domain runtime exception is clearer than returning `false` and controlling rollback via hidden state.

**Nested-transaction case:** if an inner method marks a shared transaction rollback-only and an outer method catches the error and continues, the outer commit attempt can throw `UnexpectedRollbackException`. This preserves atomicity; never work around it by calling `connection.commit()` manually.

## 8. `TransactionTemplate`: Programmatic Transactions Still Managed by Spring

When annotations are unsuitable or boundaries must be chosen at runtime, Spring offers `TransactionTemplate`. This manages transactions **via Spring's API**, not by manually toggling `autoCommit`:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public class JobService {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public JobService(
            JdbcTemplate jdbc,
            PlatformTransactionManager transactionManager) {
        this.jdbc = jdbc;
        this.tx = new TransactionTemplate(transactionManager);
    }

    public boolean markProcessed(long jobId) {
        return Boolean.TRUE.equals(tx.execute(status -> {
            int updated = jdbc.update("""
                    UPDATE job
                    SET state = 'PROCESSED'
                    WHERE id = ? AND state = 'PENDING'
                    """, jobId);

            if (updated != 1) {
                status.setRollbackOnly();
                return false;
            }
            return true;
        }));
    }
}
```

`TransactionTemplate` uses `PlatformTransactionManager` to begin, commit, or roll back based on callback completion and rollback-only status. `JdbcTemplate` inside the callback joins the same transaction context when sharing the data source. No manual `Connection` acquisition or `commit()` is needed.

**Do not mix `TransactionTemplate` and `@Transactional` mindlessly.** Invoking inside an existing transaction follows configured propagation and transaction attributes; know whether the operation is **joining** or **starting a separate transaction**.

## 9. Propagation, Threads, and Proxies: Why an Expected Transaction May Not Exist

### Calling Methods Internally Within the Same Bean

In Spring's proxy transaction mode, calling `this.transfer(...)` or any internal method bypasses the proxy and can **skip `@Transactional` advice** on the target method:

```java
@Service
public class ImportService {
    public void runImport() {
        saveChunk(); // Self-invocation: bypasses transactional proxy.
    }

    @Transactional
    public void saveChunk() {
        // Transaction may not start as intended.
    }
}
```

To guarantee transaction boundaries, call a `@Transactional` method through a Spring-managed bean/proxy on another service bean, or use `TransactionTemplate` when self-invocation is truly required. Never annotate a `private` method and expect proxy interception.

### Transactions Are Typically Bound to the Executing Thread

`DataSourceTransactionManager` uses thread-bound resource synchronization. Consequently:

- `@Async`, `CompletableFuture.supplyAsync`, or a new thread **does not automatically inherit** the caller thread's JDBC transaction.
- Passing a Spring-managed `Connection` to another thread risks lifecycle corruption, race conditions, or out-of-transaction writes.
- If an asynchronous task needs a transaction, establish the boundary **inside the task** via a Spring proxy or `TransactionTemplate`.

Never assume `@Transactional` on a controller places every asynchronous task spawned from that controller into the same transaction.

### Notable Propagation Types

| Propagation | Meaning for Connections / Transactions |
| --- | --- |
| `REQUIRED` (default) | Joins the current transaction if present; otherwise creates a new one |
| `REQUIRES_NEW` | Suspends the current transaction and starts an independent transaction; typically borrows another connection from the pool |
| `NESTED` | With savepoint-capable JDBC managers and drivers, creates a savepoint-backed nested scope inside the same physical transaction |
| `SUPPORTS` | Joins if a transaction exists; runs non-transactionally otherwise |

**Warning on `REQUIRES_NEW`:** if multiple concurrent requests already hold outer connections and invoke inner new transactions, the pool must supply second connections. An undersized pool can stall or deadlock on resource starvation. Also, once an inner transaction commits, an outer rollback **does not automatically undo** the inner commit.

`NESTED` does not mean every DB supports savepoints or every transaction manager allows nested transactions. Verify configuration and test savepoint rollbacks explicitly.

## 10. Resource Management Inside Callbacks and Connection Hold Time

Even without manual `close()` calls, an application can exhaust the pool by holding transactions open too long. Example:

```java
@Transactional
public void processPaymentWrongly(long paymentId) {
    jdbc.update("UPDATE payment SET state = 'PROCESSING' WHERE id = ?",
            paymentId);

    // Non-DB HTTP call while the transaction remains open.
    callRemotePaymentGateway(paymentId);

    jdbc.update("UPDATE payment SET state = 'DONE' WHERE id = ?",
            paymentId);
}
```

In this snippet, `callRemotePaymentGateway` is a hypothetical method. If the gateway is slow, the transaction and connection are held indefinitely; if the gateway succeeds yet the transaction rolls back, the DB and external system diverge. Design stateful workflows, idempotency, or outbox/saga patterns as required, and keep transactions tightly scoped around DB operations that truly need atomicity.

### Close Only What You Should Close

When using plain JDBC inside `DataSourceUtils` or a callback:

```java
// Connection managed by Spring; snippet belongs in an appropriate callback/DAO.
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, title FROM book WHERE id = ?")) {
    ps.setLong(1, bookId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            consumeBook(rs.getLong("id"), rs.getString("title"));
        }
    } // Closes ResultSet created by code.
} // Closes PreparedStatement created by code.
// Do not call connection.close() here if Spring owns the connection.
```

`consumeBook` is an application-defined handler. If `ResultSet.getBinaryStream()`/`getCharacterStream()` returns a BLOB/CLOB stream, consume it **while the `ResultSet` remains open**; never return the stream past callback exit and close the result set.

In the pool, a connection's checkout duration can span until **the end of the `@Transactional` method** even after individual statements close. When investigating performance, measure acquisition/hold time, SQL duration, and total transaction duration—not merely query counts.

## 11. Testing to Catch Early Commits and Prematurely Closed Connections

Unit tests on DAOs cannot prove all operations share **the same physical transaction**. Use integration tests with a Spring context, the real transaction manager, data source, and target DB/driver.

### Two-Step Rollback Test

Using `TransferService` from section 3, seed source account `id=101` with an initial balance and pick a destination ID guaranteed absent from the fixture. Example JUnit 5 with Spring Boot Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class TransferServiceIT {
    @Autowired TransferService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void failedCreditRollsBackDebit() {
        // Test fixture: account 101 has funds; 999999 does not exist.
        BigDecimal before = jdbc.queryForObject(
                "SELECT balance FROM account WHERE id = ?",
                BigDecimal.class, 101L);

        assertThrows(IllegalStateException.class,
                () -> service.transfer(
                        101L, 999999L, new BigDecimal("10.00")));

        BigDecimal after = jdbc.queryForObject(
                "SELECT balance FROM account WHERE id = ?",
                BigDecimal.class, 101L);
        assertNotNull(before);
        assertNotNull(after);
        assertEquals(0, before.compareTo(after),
                "Debit must roll back when credit fails");
    }
}
```

**Do not place `@Transactional` on this test method or test class** when the goal is observing real commits and rollbacks controlled by the service. A test-wrapping transaction can mask a service that fails to open its own transaction. Use an isolated test DB/schema, seed fixtures explicitly, and clean up safely afterward. Also verify Spring actually uses the intended proxy and transaction manager.

### Test to Catch a DAO Borrowing the Wrong Connection

1. Start a service transaction via `@Transactional`.
2. Inside the service, call the DAO to insert an audit row using `JdbcTemplate` or `DataSourceUtils`.
3. Immediately after the DAO insert, intentionally throw a `RuntimeException` to force rollback.
4. Open an independent connection/transaction after the service finishes and query the audit table.
5. Assert the audit row **does not exist**. If it still exists, check whether the DAO called `dataSource.getConnection()` directly or targeted a different data source/transaction manager.

### Exception and Ownership Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Multiple `JdbcTemplate.update` calls inside one `@Transactional`, later step fails | All changes in the transaction roll back |
| DAO using `DataSourceUtils` and `releaseConnection` | Does not close transactional connection; subsequent SQL succeeds |
| DAO calling `connection.close()` in the wrong place | Test catches interaction/rollback failure; never treat as valid |
| Service catching and swallowing `DataAccessException` | Observe actual commit/rollback policy; fix error propagation |
| `@Transactional` method invoked via `this.method()` | Verify whether proxy advice actually executes |
| Method using `REQUIRES_NEW` | Test inner commit/rollback independence and pool impact |
| Call from `@Async` or new thread | Caller's transaction does not apply automatically |
| Changing `DataSource` or transaction manager at runtime | Retest transaction participation across all DAOs |

Enable Spring transaction logging at an appropriate level in test environments and correlate begin/commit/rollback timestamps with SQL statements. Never emit SQL containing PII, credentials, or raw parameter values into production logs.

## 12. Diagnosing Common Failures

| Symptom | Suspected Cause | Fix |
| --- | --- | --- |
| `@Transactional` present yet rollback does not undo an `INSERT` | DAO acquired out-of-transaction connection or used another `DataSource` | Use `JdbcTemplate`/`DataSourceUtils` and align manager/data source |
| `Connection is closed` on the second step | DAO closed a framework-owned connection | Never call `close()` directly; close statements/result sets only |
| Transaction partially rolls back | DAO called `commit()`, `autoCommit=true` on separate connection, or `REQUIRES_NEW` | Clarify ownership and propagation |
| `UnexpectedRollbackException` on outer commit | Inner call marked shared transaction rollback-only | Stop swallowing errors; redesign error branch or transaction boundary |
| SQL fails yet service returns success | Exception caught/swallowed inside `@Transactional` | Rethrow or mark rollback-only in proper scope |
| Pool checkout timeouts | Long transactions, unconsumed streams, `REQUIRES_NEW` extra connections, leaks | Measure hold duration, shrink transactions, close resources cleanly |
| `JdbcTemplate` does not share the service's connection | Misconfigured transaction manager/`DataSource` or missing proxy advice | Verify wiring, active transaction, integration tests |
| `@Transactional` on self-invoked method has no effect | Proxy bypassed | Call through bean proxy or use `TransactionTemplate` |
| Tests pass yet production writes outside transactions | Test lacked Spring context or used different manager/DB config | Run production-like integration tests |
| `setReadOnly(true)` used for authorization | Not a security boundary | Grant real `SELECT`-only DB privileges |

## 13. Checklist and Practice Exercises

### Pre-Review Checklist for Spring JDBC Repositories

1. **Identify the transaction owner:** where are `@Transactional`/`TransactionTemplate` placed? Does only one place decide commit/rollback?
2. **Verify data sources:** do `JdbcTemplate`, `DataSourceUtils`, and the transaction manager share the exact same underlying connection source?
3. **Audit dangerous calls:** confirm Spring-managed DAOs contain zero manual `connection.commit()`, `rollback()`, `setAutoCommit(...)`, or `connection.close()` calls.
4. **Check lifecycles:** `PreparedStatement`/`ResultSet` are closed cleanly, while Spring-managed connections are released by the framework.
5. **Audit exceptions:** which exception types trigger rollback? Is `DataAccessException` or a checked exception ever swallowed?
6. **Verify proxies:** are transactional methods called from another bean through the Spring proxy rather than via self-invocation?
7. **Check propagation:** are `REQUIRES_NEW`/`NESTED` intentional, with independence or savepoints verified by tests?
8. **Check hold duration:** is there network I/O, sleeping, heavy reporting, or prolonged BLOB streaming inside open transactions?
9. **Check concurrency/threads:** does code pass connections across threads or assume transactions propagate across threads?
10. **Verify regressions:** have multi-step rollback tests run against the target DB/driver with isolated fixtures?

### Practice Exercises

Build an ordering service with two DAOs: `OrderDao.insert(...)` and `InventoryDao.decreaseStock(...)`. Both DAOs follow `JdbcTemplate` or `DataSourceUtils` rules properly, and the service uses `@Transactional`.

- **Success case:** creating the order and deducting stock both succeed; verify both changes commit.
- **Out-of-stock case:** stock deduction returns 0 rows and the service throws `IllegalStateException`; verify the earlier order row is absent in the DB after rollback.
- **SQL error case:** simulate a unique constraint violation and verify the exception propagates cleanly to roll back; never swallow the error just to return `false`.
- **Broken DAO case:** temporarily swap one DAO to call `dataSource.getConnection()` directly, confirm your integration test catches the out-of-transaction commit, then restore the proper DAO.
- **Rollback-only case:** experiment with a service catching an error, observe commit/rollback behavior, then fix it to rethrow or mark rollback-only.
- **Propagation case:** test a `REQUIRES_NEW` operation to observe independent commits and extra connection usage.
- **Long-hold case:** invoke an external API inside a transaction in a test environment, measure connection hold time, then move the non-DB step outside the transaction as business rules allow.

**Self-Check Questions:**

- Why can calling `DataSource.getConnection()` directly inside `@Transactional` create a **different** transaction from the Spring-managed one?
- How does `DataSourceUtils.releaseConnection(...)` differ from `connection.close()` when a connection is bound to a transaction?
- Inside `JdbcTemplate.execute(ConnectionCallback)`, what must your code close manually and what does Spring manage?
- Why is adding `@Transactional(rollbackFor = SQLException.class)` insufficient if a DAO still commits manually?
- If a service catches `DataAccessException` and returns `false`, will Spring always roll back?
- Why can `@Transactional` on a method invoked via `this.method()` fail to activate?
- Does an outer rollback undo an inner `REQUIRES_NEW` transaction that already committed?
- Why should rollback tests run through the Spring proxy against real isolated data instead of merely mocking `JdbcTemplate`?

**Takeaway:** In Spring JDBC, when the framework owns the transaction, **never manually call `commit()`, `rollback()`, change `autoCommit`, or `close()` the connection inside a DAO**. Place transaction boundaries in the service using `@Transactional` or `TransactionTemplate`, access data with `JdbcTemplate` or the `DataSourceUtils.getConnection/releaseConnection` pair, and close only `PreparedStatement`/`ResultSet` created by your code. Verify transaction manager/`DataSource` wiring, rollback rules, proxies, and propagation with **real integration tests**, ensuring SQL statements meant to be atomic truly commit or roll back together.
