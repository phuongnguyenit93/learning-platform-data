# The Role of `DataSourceUtils` for Low-Level JDBC Access in Spring

When using JDBC in a Spring application, many development teams start with `JdbcTemplate` because it handles most repetitive tasks: acquiring connections, creating statements, closing resources, and translating `SQLException`. However, situations arise that require direct JDBC API access: driver-specific `CallableStatement`s, advanced `ResultSet` manipulation, complex batch control, or integrating a library that expects a `java.sql.Connection`.

In such cases, the question is not just **where to obtain a `Connection`**, but also **how to participate in a Spring-managed transaction**. If a service is already running inside `@Transactional` yet a DAO directly calls `dataSource.getConnection()` on a standard pool, the DAO may receive a different connection, execute SQL outside the intended transaction, and commit independently. The result is a multi-step business operation that appears atomic yet fails to roll back together.

**`org.springframework.jdbc.datasource.DataSourceUtils`** solves the critical part of this problem: acquiring and releasing a `Connection` according to Spring's resource and transaction management mechanism. This utility does not replace `JdbcTemplate`, does not start transactions on its own, and does not decide commits or rollbacks; it is **the bridge between low-level JDBC code and transaction-bound connections**.

This lesson belongs to the **Spring Integration** chapter of the JDBC module. We will cover `DataSourceUtils.getConnection()`, `releaseConnection()`, `isConnectionTransactional()`, and `applyTransactionTimeout()`; implement a DAO with `DataSource`, `PreparedStatement`, `ResultSet`, and `@Transactional`; identify common bugs; and test transactions against a real driver/database.

## 1. The Problem: Same `DataSource` Does Not Guarantee Same Transaction

A local JDBC transaction is tied to **a single `Connection`**. Two SQL statements executed on two different physical connections do not automatically belong to the same transaction merely because both came from the same connection pool.

Money transfer business example:

1. Debit the source account.
2. Credit the destination account.
3. Confirm only when both steps succeed.

If Spring opened a transaction for the service, yet each DAO manually borrows a connection from the pool, the following can happen:

```text
TransferService.transfer()  [@Transactional]
        |
        | Spring transaction manager
        +-----------------------------> Connection A
        |                               transaction A
        |
        +--> AccountDao.debit()
        |       dataSource.getConnection()
        |                |
        |                +-------------> Connection B
        |                                autoCommit=true (possibly)
        |                                UPDATE source -> commits independently
        |
        +--> AccountDao.credit()
                dataSource.getConnection()
                         |
                         +-------------> Connection C
                                         UPDATE target -> ERROR

Spring rolls back transaction A
    yet the committed change on B is not undone.
```

This scenario **can occur when `dataSource` is a standard pool/driver `DataSource` without a transaction-aware proxy layer**. With a `TransactionAwareDataSourceProxy`, `getConnection()/close()` behavior may already be adapted to join Spring transactions; avoid assuming absolutely that “every `DataSource.getConnection()` is always wrong.”

Key takeaway: whenever writing JDBC code manually in a system with Spring transactions, you must know **who owns the connection, who owns the transaction, and who closes/returns the connection**.

## 2. How Does Spring Bind a Connection to a Transaction?

When an application configures a JDBC transaction manager such as `DataSourceTransactionManager` or `JdbcTransactionManager` and an eligible method is called via Spring's `@Transactional` mechanism, the transaction manager can:

1. Acquire a `Connection` from the configured `DataSource`.
2. Configure required transaction properties, such as `autoCommit=false`.
3. Bind the corresponding JDBC resource to **the running thread** via `TransactionSynchronizationManager`.
4. Allow JDBC code within the same transaction to retrieve that bound connection.
5. When the transactional method finishes, commit or roll back per policy, restore state as needed, and return the connection to the pool.

```text
Request-handling thread
    |
    +-- @Transactional service
    |       |
    |       +-- Spring transaction manager
    |       |       |
    |       |       +-- acquires Connection X
    |       |       +-- binds ConnectionHolder keyed by DataSource
    |       |
    |       +-- DAO A: DataSourceUtils.getConnection(ds)
    |       |              |
    |       |              +--> Connection X
    |       |
    |       +-- DAO B: DataSourceUtils.getConnection(ds)
    |                      |
    |                      +--> Connection X
    |
    +-- Spring commit/rollback
    +-- unbinds and cleans up transaction-bound resource
```

A prerequisite of this diagram is that **DAOs use the exact `DataSource` bound by the transaction manager**, code runs within the matching transaction/synchronization context, and the Spring transaction has actually been activated.

Spring manages transaction resources using **the traditional thread-bound context** of the JDBC transaction manager. Do not assume that context propagates automatically into `new Thread(...)`, `CompletableFuture`, `@Async`, or other executors. If offloading work to another thread, design a separate transaction and never share an open `Connection` across threads as a shared object.

### `@Transactional` Is Not an SQL Statement

`@Transactional` is merely metadata. It takes effect only when the Spring transaction interceptor actually wraps the call and a suitable transaction manager is present. Instantiating a service with `new`, calling internal methods on `this` in default proxy mode, or wiring the wrong transaction manager can all prevent the transaction from starting as intended.

Therefore, **`DataSourceUtils` cannot rescue a method for which Spring never opened a transaction**. It only interacts with existing Spring transaction/synchronization state.

## 3. What Does `DataSourceUtils` Provide?

Core APIs from Spring JDBC:

| API | Role | What to Watch Out For |
|---|---|---|
| `DataSourceUtils.getConnection(dataSource)` | Acquires a `Connection` and participates in Spring's resource synchronization if active | May return a transaction-bound connection; acquisition failures are typically wrapped in a Spring runtime exception |
| `DataSourceUtils.doGetConnection(dataSource)` | Lower-level variant performing the connection acquisition | Can throw `SQLException` directly |
| `DataSourceUtils.releaseConnection(connection, dataSource)` | Safely releases the connection according to Spring context | **Does not close** a connection held by Spring for a transaction; outside a transaction, closes/returns to pool per `DataSource` |
| `DataSourceUtils.isConnectionTransactional(connection, dataSource)` | Checks whether the connection is bound to a transactional resource for `DataSource` | Useful for diagnostics/technical checks; does not replace rollback testing |
| `DataSourceUtils.applyTransactionTimeout(statement, dataSource)` | Applies remaining Spring transaction timeout onto a JDBC `Statement` | Does not create a hard deadline itself; actual enforcement depends on driver/DBMS |
| `DataSourceUtils.applyTimeout(statement, dataSource, timeoutSeconds)` | Handles query timeout and transaction timeout per Spring rules | Review caller timeout policies; not a hard guarantee on every driver |

`DataSourceUtils` is a **Spring Framework** utility class, not part of standard JDK JDBC. In Spring application code, import:

```java
import org.springframework.jdbc.datasource.DataSourceUtils;
```

The JDBC APIs it supports remain standard: `javax.sql.DataSource`, `java.sql.Connection`, `PreparedStatement`, `ResultSet`, and `SQLException`.

### Brief Comparison

| Connection Acquisition Method | When Appropriate? | Spring Transactions |
|---|---|---|
| `dataSource.getConnection()` from standard pool | Self-managed JDBC transaction code or apps not using Spring transactions | Does not guarantee joining a bound connection |
| `DataSourceUtils.getConnection(dataSource)` | Low-level JDBC code that is **Spring-aware** | Retrieves the transaction-bound connection when present |
| `JdbcTemplate` | Standard CRUD and SQL queries | Already integrates Spring connection acquisition/release |
| `TransactionAwareDataSourceProxy.getConnection()` | Integrating legacy code that only knows `DataSource.getConnection()/close()` | Proxy adapts behavior for code not calling `DataSourceUtils` directly |
| `DataSourceTransactionManager` / `JdbcTransactionManager` | Managing JDBC transaction boundaries | Controls commit, rollback, and resource lifecycle |

**Never use `DataSourceUtils` as a DIY replacement for a transaction manager.** Likewise, do not reimplement `JdbcTemplate` just to call `DataSourceUtils`: for straightforward SQL, `JdbcTemplate` remains the best default.

## 4. Rules for Safely Acquiring and Releasing a `Connection`

Standard pattern inside a low-level JDBC helper:

```java
Connection connection =
        DataSourceUtils.getConnection(dataSource);

try {
    // Use connection to create PreparedStatement/ResultSet
    // and execute SQL here.
} finally {
    DataSourceUtils.releaseConnection(connection, dataSource);
}
```

Both calls must pass **the exact same `DataSource` resource configuration**. In Spring especially, never instantiate a new `DataSource` with the same JDBC URL and assume it matches the bound transaction key.

What happens when `releaseConnection(...)` runs depends on context:

- **Inside a Spring-managed transaction** on the matching `DataSource`: the connection must remain open for subsequent DAOs and the transaction manager's commit/rollback. The helper must not physically close it.
- **Outside a transaction/synchronization context**: the helper needs to release the connection. With a connection pool, closing the logical handle typically means **returning it to the pool**, not necessarily tearing down the physical socket.
- **On error**: `finally` must run so connections are not held indefinitely. Transaction correctness remains governed by the transaction manager or transaction owner.

### Do Not Use `try-with-resources` on a Connection Acquired via `DataSourceUtils`

Pattern **to avoid** in low-level JDBC code participating in Spring-managed transactions:

```java
// Easily closes a Connection still owned by the transaction manager.
try (Connection c = DataSourceUtils.getConnection(dataSource)) {
    // Execute SQL statements...
}
```

Reason: `try-with-resources` calls `c.close()` directly, bypassing `DataSourceUtils`'s transaction-aware release. On a real bound connection, premature closing can prevent downstream DAOs or the transaction manager from using the connection.

Replace with:

```java
Connection c = DataSourceUtils.getConnection(dataSource);
try {
    try (PreparedStatement ps = c.prepareStatement(
            "SELECT id FROM accounts WHERE id = ?")) {

        ps.setLong(1, 100L);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id"));
            }
        }
    }
} finally {
    DataSourceUtils.releaseConnection(c, dataSource);
}
```

**Do use `try-with-resources` for `PreparedStatement` and `ResultSet`**, because the DAO owns them. For a `Connection` owned by a Spring transaction, the DAO only **borrows and releases via Spring**, never deciding when the transaction ends.

If an application does not use Spring transactions, plain JDBC `try (Connection c = ds.getConnection())` is completely fine. The issue is not that `Connection.close()` is always wrong, but **resource ownership in the given context**.

## 5. Data Example: Transferring Money Between Two Accounts

To illustrate why sharing the exact `Connection` matters, use this table:

```sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, balance)
VALUES (1, 500000.00),
       (2, 200000.00);
```

Business requirements:

1. Transfer amount must be positive.
2. Source and destination accounts must differ.
3. Debit source **only if balance is sufficient**.
4. Credit destination **only if the account exists**.
5. Both updates must belong to **one transaction**: both succeed or both roll back.

Rather than letting each DAO call `commit()`, we place the transaction boundary at the service layer and delegate SQL execution to a low-level JDBC gateway. This shows how `DataSourceUtils` pairs with `@Transactional`.

## 6. Defining a JDBC Gateway Using `DataSourceUtils`

The gateway executes two `UPDATE` statements without committing or rolling back itself. It injects Spring's `DataSource` and acquires connections transaction-awarely via `DataSourceUtils`.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.stereotype.Repository;

@Repository
public final class AccountJdbcGateway {
    private final DataSource dataSource;

    public AccountJdbcGateway(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(
                dataSource, "dataSource");
    }

    public int debit(long accountId, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts "
                + "SET balance = balance - ? "
                + "WHERE id = ? AND balance >= ?";

        return executeUpdate(sql, ps -> {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
        });
    }

    public int credit(long accountId, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts "
                + "SET balance = balance + ? "
                + "WHERE id = ?";

        return executeUpdate(sql, ps -> {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
        });
    }

    private int executeUpdate(String sql, Binder binder)
            throws SQLException {

        Connection connection =
                DataSourceUtils.getConnection(dataSource);

        try {
            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {

                binder.bind(ps);

                // If the Spring transaction has a deadline,
                // apply remaining timeout when supported by the driver.
                DataSourceUtils.applyTransactionTimeout(
                        ps, dataSource);

                return ps.executeUpdate();
            }
        } finally {
            // Do not close the transaction-bound Connection directly.
            DataSourceUtils.releaseConnection(
                    connection, dataSource);
        }
    }

    @FunctionalInterface
    private interface Binder {
        void bind(PreparedStatement ps) throws SQLException;
    }
}
```

Key highlights:

- Each gateway call **acquires `Connection` through `DataSourceUtils`**, receiving the bound connection inside a Spring transaction.
- `PreparedStatement` uses `?` and `setXxx(...)` instead of concatenating amounts or IDs into SQL.
- `balance >= ?` ensures the debit guards balance at update time; affected row counts must still be checked.
- `releaseConnection(...)` runs even if `prepareStatement`, parameter binding, or `executeUpdate()` throws.
- The gateway **never calls `setAutoCommit(false)`, `commit()`, or `rollback()`**, as transaction boundaries belong to the Spring service.
- `applyTransactionTimeout(...)` uses the Spring transaction deadline if present; it does not turn a statement into a transaction or enforce strict network-time guarantees.

`DataSourceUtils.getConnection(...)` is a convenience method that can wrap connection-acquisition failures into a Spring runtime exception (such as `CannotGetJdbcConnectionException`). `prepareStatement`/`executeUpdate` can still throw `SQLException`, declared via `throws SQLException` on the gateway. Rollback handling for this exception type belongs in the service.

### Why Not Store `Connection` in a Field?

Do not write:

```java
@Repository
public class UnsafeGateway {
    private Connection connection; // Wrong when bean is shared across requests.
}
```

A Spring `@Repository` is normally a singleton bean. Storing a borrowed connection in a field lets concurrent requests or threads stomp on each other and violate transaction boundaries. Store only **`DataSource`**, keeping `Connection` local to the unit of work.

## 7. Service Managing Transactions and Handling Checked `SQLException`

Spring rolls back by default when a `RuntimeException` or `Error` exits a transactional method; **checked exceptions like `SQLException` do not always trigger rollback by default**. Therefore, if a DAO/gateway declares `throws SQLException`, choose an explicit policy.

The example below uses `rollbackFor = SQLException.class`:

```java
import java.math.BigDecimal;
import java.sql.SQLException;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class TransferService {
    private final AccountJdbcGateway accounts;

    public TransferService(AccountJdbcGateway accounts) {
        this.accounts = Objects.requireNonNull(accounts, "accounts");
    }

    @Transactional(
            rollbackFor = SQLException.class,
            timeout = 10)
    public void transfer(
            long fromAccountId,
            long toAccountId,
            BigDecimal amount) throws SQLException {

        if (fromAccountId == toAccountId) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must differ");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Transfer amount must be positive");
        }

        int debited = accounts.debit(fromAccountId, amount);
        if (debited != 1) {
            throw new SQLException(
                    "Source account not found or insufficient funds");
        }

        int credited = accounts.credit(toAccountId, amount);
        if (credited != 1) {
            throw new SQLException(
                    "Destination account not found");
        }

        // Do not call commit() here.
        // Spring transaction interceptor commits on normal return;
        // rolls back if SQLException escapes and rollbackFor matches.
    }
}
```

Expected outcome on sample data:

```java
transferService.transfer(
        1L, 2L, new BigDecimal("100000.00"));
```

After a successful commit, account 1 holds `400000.00` and account 2 holds `300000.00`.

If the destination account does not exist:

1. The debit gateway temporarily updates the source account balance inside the transaction.
2. The credit gateway returns `0` affected rows.
3. The service throws `SQLException`.
4. Spring catches the exception and rolls back the transaction per `rollbackFor`.
5. The tentative update on the source account is undone.

**Core requirements:** `transfer(...)` must be called **through a Spring-managed bean**, the JDBC transaction manager must use the exact same `DataSource` as the gateway, and tables must reside on a transaction-capable database/storage engine.

### A Subtle Point: Checked Errors and Rollbacks

If you omit `rollbackFor = SQLException.class`:

```java
@Transactional
public void transfer(...) throws SQLException {
    // Gateway may throw checked SQLException.
}
```

then under Spring's default rollback configuration, a checked `SQLException` may cause the transaction **to commit even though the method exited with an exception**. That is an especially severe bug when the debit already ran and the credit failed.

Valid alternatives:

- Declare `@Transactional(rollbackFor = SQLException.class)` on the business boundary.
- Translate into an appropriate unchecked `DataAccessException` using Spring's exception translation; default rollback then applies if it propagates out.
- Configure a global rollback policy if your project intentionally chooses and tests one.

Never simply `catch(SQLException)` and return `false`/`Optional.empty()` inside a transactional method if doing so tricks Spring into thinking the work succeeded.

### Note the Distinction Between JDBC Control and Business Messages

This example throws `SQLException` for a missing account to demonstrate the impact on `rollbackFor`. In larger projects, “insufficient funds” is better represented by an **unchecked domain exception** or an explicit business result, reserving `SQLException` primarily for database failures. When choosing a domain exception, still ensure rollback rules cover any prior writes.

Also, if `commit` fails due to a dropped connection, the outcome may be indeterminate. Never blindly retry a transfer command: real applications need a transaction/idempotency ID and result reconciliation.

## 8. Configuring a Transaction Manager Matching the `DataSource`

For `@Transactional` to take effect, Spring needs a suitable transaction manager.

In a JDBC-only application, you can configure:

```java
import javax.sql.DataSource;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;

@Configuration
@EnableTransactionManagement
public class JdbcTransactionConfiguration {

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {

        return new DataSourceTransactionManager(dataSource);
    }
}
```

This example assumes the application already declares a matching `DataSource` bean and Spring JDBC/Transaction dependencies are on the classpath. Some Spring Boot setups **auto-create a transaction manager**, so do not add duplicate beans unconditionally in a real project. With multiple `DataSource`s/transaction managers, explicitly designate the manager via configuration or `@Transactional(transactionManager = "...")`.

`JdbcTransactionManager` is a JDBC-focused variant supporting Spring JDBC exception translation on commit/rollback; use it when fitting your Spring version and exception strategy. Both require the properly managed `DataSource`.

**Never assume that merely seeing `@Transactional` means a transaction has started.** If the app defines another manager (such as a JPA transaction manager or a manager for a different data source), JDBC participation must be verified against the actual configuration. In particular, if a DAO uses a different `DataSource` bean than the manager manages, `DataSourceUtils` may acquire an independent connection.

### Rules on `DataSource`s and Proxies

When using `TransactionAwareDataSourceProxy`, distinguish **the target `DataSource` of the transaction manager** from **the proxy `DataSource` given to legacy code**. Do not create multiple distinct wrappers/beans and assume transaction binding links them automatically just because they share a JDBC URL.

A common pattern is letting the transaction manager manage the target `DataSource` while Spring-aware code calls `DataSourceUtils` on that same logical resource. If using `LazyConnectionDataSourceProxy` or another proxy, follow Spring's configuration guidance and test a real transaction—never rely on bean names or URLs as sufficient proof of resource-key equivalence.

## 9. `JdbcTemplate` vs. `DataSourceUtils`: Which Should You Choose?

`JdbcTemplate` was built to perform repetitive JDBC operations safely. It already integrates Spring's transaction resource synchronization, closes statements/result sets, and translates `SQLException` into the unchecked `DataAccessException` hierarchy.

Example reading a balance with `JdbcTemplate`:

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;

public BigDecimal findBalance(
        JdbcTemplate jdbc, long accountId) {

    String sql = "SELECT balance FROM accounts WHERE id = ?";
    return jdbc.queryForObject(
            sql, BigDecimal.class, accountId);
}
```

This assumes `JdbcTemplate jdbc` comes from Spring and a matching row actually exists. `queryForObject` enforces strict exception rules for 0 or >1 rows; it does not automatically return `Optional.empty()`.

For more complex queries following common patterns, `JdbcTemplate.query(...)` with `RowMapper` or `ResultSetExtractor` is usually the right fit:

```java
List<Long> accountIds = jdbc.query(
        "SELECT id FROM accounts WHERE balance >= ? ORDER BY id",
        (rs, rowNum) -> rs.getLong("id"),
        new BigDecimal("100000.00"));
```

So **when do you need `DataSourceUtils` directly?**

- Integrating driver/vendor APIs requiring direct `Connection` access.
- Using `CallableStatement` or specialized cursors that do not fit standard abstractions.
- Maintaining a low-level JDBC helper inside an internal library or framework adapter.
- Controlling a specialized `PreparedStatement`/`ResultSet` flow that still needs to join `@Transactional`.
- Applying transaction timeouts to manually created statements.

Even so, `JdbcTemplate` also supports `ConnectionCallback`, `PreparedStatementCallback`, and `CallableStatementCallback` for lower-level needs. **Try callbacks before writing a custom connection-managing layer** if they meet your requirements.

### Selection Table

| Need | Recommended Approach |
|---|---|
| Simple CRUD with `SELECT/INSERT/UPDATE/DELETE` | `JdbcTemplate` or `NamedParameterJdbcTemplate` |
| Multi-row mapping with parameterized SQL | `JdbcTemplate.query(...)` + `RowMapper` |
| A callback needing lower-level JDBC APIs | `JdbcTemplate.execute(...)` / matching callback |
| Custom adapter creating `PreparedStatement`s needing Spring transactions | `DataSourceUtils.getConnection/releaseConnection` |
| Legacy library expecting only `DataSource.getConnection/close` | Consider `TransactionAwareDataSourceProxy`, with verification |
| Standalone code without Spring transactions | Plain JDBC + `try-with-resources` on `Connection` |

Do not mix `JdbcTemplate` and `DataSourceUtils` inside the same operation just to “make sure there's a transaction”: `JdbcTemplate` already handles Spring's resource management.

## 10. How Does `TransactionAwareDataSourceProxy` Differ?

`TransactionAwareDataSourceProxy` is a `DataSource` wrapper intended for **JDBC code unaware of Spring** that simply calls:

```java
Connection c = dataSource.getConnection();
try {
    // SQL
} finally {
    c.close();
}
```

When the proxy is properly applied, acquiring and closing connections are adapted to align with Spring resources and transactions. This allows legacy code to participate in Spring-managed transactions without directly calling `DataSourceUtils`.

However:

- The proxy only works when the code actually receives **that exact proxy**.
- Transaction manager wiring, target `DataSource`, and proxy ordering must follow Spring's contract.
- The proxy does not make `@Transactional` work if the Spring interceptor does not wrap the call.
- Never mix handles acquired from one `DataSource` with `releaseConnection(..., otherDataSource)` by guesswork.
- Once writing **Spring-aware code**, `DataSourceUtils` or `JdbcTemplate` is usually clearer.

**Never layer proxies and utilities together as overlapping band-aids without a clear design.** Establish a single connection-acquisition path and release responsibility.

## 11. Transaction Synchronization and Active Transactions Are Not Identical

`DataSourceUtils.getConnection(...)` participates in **transaction synchronization** whenever Spring enables resource synchronization on the thread. That mechanism can be active in certain contexts that are not identical to “a real JDBC transaction has already started.”

Things to distinguish:

- **Bound connection:** Spring is managing the lifecycle of a resource keyed by `DataSource`.
- **Actual active transaction:** Spring is executing a transaction with semantics appropriate for data operations.
- **Effective DB transaction:** SQL changes actually run inside the transaction on the connection controlled by the manager.

You can inspect these states for **diagnostics**:

```java
import java.sql.Connection;

import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.transaction.support.TransactionSynchronizationManager;

Connection connection =
        DataSourceUtils.getConnection(dataSource);

try {
    System.out.println("Spring actual transaction active: "
            + TransactionSynchronizationManager
                    .isActualTransactionActive());

    System.out.println("Spring synchronization active: "
            + TransactionSynchronizationManager
                    .isSynchronizationActive());

    System.out.println("Connection is transaction-bound: "
            + DataSourceUtils.isConnectionTransactional(
                    connection, dataSource));
} finally {
    DataSourceUtils.releaseConnection(connection, dataSource);
}
```

This snippet belongs inside a method where `DataSource dataSource` and Spring dependencies are available. These three flags are for observation—they **do not replace real-database rollback tests** and should not be used as business validation logic.

Having a connection synchronized by Spring **does not guarantee** any given method will commit as intended. Always test the real transaction manager execution path.

## 12. Timeouts: Applying Transaction Deadlines to Manual `Statement`s

One advantage of `DataSourceUtils` in low-level code is helping manually created statements honor Spring transaction timeouts. Example:

```java
@Transactional(
        timeout = 5,
        rollbackFor = SQLException.class)
public void runImportantOperation() throws SQLException {
    // Gateway creates PreparedStatement as shown earlier,
    // calling DataSourceUtils.applyTransactionTimeout(ps, dataSource).
}
```

Logical flow:

1. The transaction manager begins the transaction with a timeout/deadline per policy.
2. The gateway acquires the bound connection via `DataSourceUtils`.
3. Before `executeQuery()`/`executeUpdate()`, the gateway calls `applyTransactionTimeout(...)`.
4. Spring computes the remaining registered transaction time and sets it as the JDBC statement query timeout as supported by the driver.
5. The driver/DBMS handles timeout enforcement according to its capabilities.

**Do not interpret `setQueryTimeout(...)` or `applyTransactionTimeout(...)` as “hard-aborting every query in exactly 5 seconds.”** Actual timeouts depend on the driver, network latency, DBMS, and protocol state. After a timeout, the transaction may need rollback and the connection itself may no longer be trustworthy.

When using `JdbcTemplate`, Spring already applies transaction timeouts to statements as appropriate, so manual calls to this utility are unnecessary.

### Timeouts at Different Layers Do Not Replace One Another

| Timeout Type | Scope |
|---|---|
| Pool checkout timeout | Wait time to borrow a connection from the pool |
| `@Transactional` transaction timeout | Time limit enforced by Spring's transaction manager via its mechanism |
| `Statement.setQueryTimeout(seconds)` | Query execution timeout per JDBC driver support |
| `Connection.setNetworkTimeout(...)` | Network operation timeout on the connection per driver support |
| DB statement/lock timeout | Server-side query/lock wait limits in the DBMS |
| HTTP request deadline | Overall response deadline for an external request |

Do not try to fix a locked query merely by changing fetch size, or assume an HTTP timeout automatically rolled back the DB transaction.

## 13. Spring Transactions Do Not Automatically Propagate Across Threads

With a local JDBC transaction manager, the association between resource and thread is critical.

Dangerous example:

```java
@Transactional
public void process() {
    CompletableFuture.runAsync(() -> {
        // Does not run inside process()'s Spring transaction by default.
        accountGateway.credit(2L, new BigDecimal("100.00"));
    });
}
```

The async task may borrow a different connection and commit independently before the outer transaction ends. If the outer service rolls back, side effects on the other thread **do not automatically roll back with it**.

Design guidance:

- When operations must be atomic, keep them in **the same transaction flow and same connection**.
- When asynchronous processing is needed, use an independent transaction for the async task, events/outbox, or workflows with idempotency/compensation.
- Never pass a borrowed `Connection` across threads just to “keep the same transaction”; JDBC objects are not thread-safe by default.
- If using reactive models (R2DBC), use reactive transaction management; JDBC's `DataSourceUtils` does not become a reactive transaction manager.

Similarly, in default proxy mode, calling `this.transfer(...)` from another method in the same bean bypasses the transaction interceptor. Verify call paths and your active Spring configuration rather than relying on the mere presence of an annotation.

## 14. Mistakes to Avoid When Using `DataSourceUtils`

| Mistake | Why Is It Dangerous? | Replace With |
|---|---|---|
| Calling `dataSource.getConnection()` on a standard pool inside `@Transactional` | May open an independent connection and commit separately | `DataSourceUtils` or `JdbcTemplate` |
| Calling `close()` directly on a connection acquired via `DataSourceUtils` | Bypasses transaction-aware release | `DataSourceUtils.releaseConnection(...)` in `finally` |
| Using try-with-resources for a transaction-bound connection | May close a handle Spring still needs | Use try-with-resources only for statements and result sets |
| DAO calling `commit()` right after each `executeUpdate()` | Breaks service transaction boundaries | Let the transaction manager decide |
| DAO calling `setAutoCommit(false)` inside a Spring transaction | Alters state managed by Spring | Let the transaction manager configure it |
| Catching `SQLException` and returning empty | May let Spring commit earlier steps | Propagate/translate exceptions and roll back per policy |
| Forgetting `rollbackFor` for checked `SQLException` | Spring may commit by default despite method failure | `rollbackFor=SQLException.class` or unchecked `DataAccessException` |
| Acquiring connection from one `DataSource`, releasing with another | Spring cannot match the resource properly | Use the exact same configured `DataSource` |
| Using another database's transaction manager | DAOs are not in the same transaction | Select the manager matching the `DataSource` and test |
| Storing `Connection` in a singleton field | Mixes state across requests/threads | Local variable released per scope |
| Thinking `DataSourceUtils` starts transactions itself | Provides no automatic commit/rollback boundary | `@Transactional` or `TransactionTemplate` |
| Assuming async threads join the caller thread's transaction | Other threads lack the bound resource | Independent/synchronous transaction design |
| Using `isConnectionTransactional` instead of data verification | Checks resource binding only, not atomicity | Test real commit/rollback with the DBMS |
| Omitting `applyTransactionTimeout` on manual statements when Spring deadline is expected | Query may miss the expected transaction timeout | Apply the utility and verify driver behavior |
| Using `DataSourceUtils` for every simple CRUD operation | Increases boilerplate, manual exception/resource handling | Prefer `JdbcTemplate` |

### When Release or Rollback Also Fails

`DataSourceUtils.releaseConnection(...)` is a Spring context-aware release utility, **not a recovery routine for a transaction in an unknown state**. If the driver reports connection loss or rollback/commit failure, follow your transaction manager and pool policies: mark the resource untrustworthy, evict/reconnect when possible, and avoid retrying business writes while the commit outcome is unknown.

Do not keep executing SQL on a connection with a broken protocol state just because `releaseConnection(...)` was called. For financial operations or critical writes, maintain idempotency and reconciliation outside the DAO layer.

## 15. Integration Testing to Prove Shared Transactions

Mocking `Connection` verifies that code calls `DataSourceUtils.releaseConnection(...)`, yet does not prove two `UPDATE` statements committed or rolled back together on a real DB. Test with **the Spring transaction manager + pool/DataSource + JDBC driver + DBMS** your application actually runs.

### 15.1. Success Scenario

Seed two accounts:

```sql
INSERT INTO accounts(id, balance)
VALUES (10, 1000.00), (20, 500.00);
```

Invoke:

```java
transferService.transfer(
        10L, 20L, new BigDecimal("200.00"));
```

After the method returns successfully and the transaction commits, querying **from an independent connection** must show account 10 at `800.00` and account 20 at `700.00`.

### 15.2. Second-Step Failure Scenario: First Step Must Roll Back

Create only source account ID 30, without destination account ID 999. Invoke:

```java
assertThrows(SQLException.class, () ->
        transferService.transfer(
                30L, 999L, new BigDecimal("200.00")));
```

Then use `JdbcTemplate` or a fresh connection to read account 30's balance. Expect the balance to be **unchanged**.

If the source balance was deducted despite the destination credit failing, the execution path likely has a bug in **transaction boundaries, `DataSource` wiring, or rollback policy**. This test catches far more real bugs than mocking `PreparedStatement.executeUpdate()`.

### 15.3. Probing Bound Connection Recognition

You can use `TransactionTemplate` to create a transaction scope for a structural test:

```java
import java.sql.Connection;

import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public static boolean probeBoundConnection(
        DataSource dataSource,
        PlatformTransactionManager transactionManager) {

    TransactionTemplate template =
            new TransactionTemplate(transactionManager);

    Boolean bound = template.execute(status -> {
        Connection connection =
                DataSourceUtils.getConnection(dataSource);

        try {
            return DataSourceUtils.isConnectionTransactional(
                    connection, dataSource);
        } finally {
            DataSourceUtils.releaseConnection(
                    connection, dataSource);
        }
    });

    return Boolean.TRUE.equals(bound);
}
```

This illustrative method sits in a Java class importing `javax.sql.DataSource` and the listed classes. It tells you Spring bound the resource keyed by `DataSource` inside the transaction created by `TransactionTemplate`. **You still need the rollback test above** to verify final data changes; asserting `true` alone is insufficient.

### 15.4. Tests Can Mislead if the Test Framework Auto-Rolls Back

Some Spring tests place `@Transactional` on the test method itself and roll back at the end of the test. This can make a production method **that was not actually invoked through the intended transaction proxy** look like it “rolled back properly.”

To accurately verify `TransferService.transfer(...)` boundaries:

- Seed fixtures in an independent transaction.
- Call the service through the real Spring bean under a test-controlled transaction context.
- After the service finishes, inspect data from **a fresh connection/transaction**.
- Never rely solely on the test framework's automatic rollback to conclude the service manages transactions properly.
- Ensure tests do not share IDs or schemas modified concurrently by parallel tests.

### 15.5. Additional Test Branches

| Scenario | What to Prove |
|---|---|
| Sufficient balance, destination exists | Both debit and credit commit |
| Insufficient balance | No updates are confirmed |
| Destination missing | Already-executed debit rolls back |
| `SQLException` from driver on credit | Checked exception rolls back the transaction |
| Timeout/query error | Connection and transaction clean up cleanly |
| No Spring transaction | Gateway outside transaction still releases connection; do not assume atomicity across calls |
| Bean instantiated via `new` instead of Spring | Default proxy `@Transactional` has no effect |
| Multiple `DataSource`s | DAO and manager use the exact same resource |
| `@Async` call | Does not implicitly inherit caller thread's JDBC transaction |
| Service interleaving `JdbcTemplate` and gateway | Both join the same transaction when configured properly |

Record the Spring version, JDBC driver, pool type, DBMS, isolation level, auto-commit mode, and result state observed on a fresh connection. For vendor-specific features, mock unit tests never substitute for driver integration tests.

## 16. Diagnostic Guide When Rollback Fails to Take Effect

When a transaction should have rolled back yet data still changed, ask these questions in order:

1. **Did Spring actually apply the transaction interceptor?** Is the method public and called via a Spring bean/proxy in your active configuration?
2. **Which transaction manager handled `@Transactional`?** Are multiple managers or data sources present?
3. **Which `DataSource` is the gateway using?** Is it the exact resource bound by the transaction manager?
4. **Was the connection acquired through `DataSourceUtils` or a transaction-aware abstraction?**
5. **Did a DAO call `commit()` or modify `autoCommit` directly?**
6. **Is checked `SQLException` covered by the rollback policy?** Was the error caught and swallowed?
7. **Did SQL run on another thread or inside an async task?**
8. **Were there DDL statements, out-of-transaction side effects, or a non-transactional storage engine?**
9. **Did the test read data on an independent connection after the transaction finished?**
10. **Was there a commit/connection failure with an indeterminate outcome?** If so, reconcile rather than assuming rollback succeeded.

A diagnostic technique in lab environments is logging `TransactionSynchronizationManager.isActualTransactionActive()` and `DataSourceUtils.isConnectionTransactional(...)`. Never dump sensitive connection/session details into production logs or treat a `true` flag as final proof of data state.

## 17. Checklist for Applying `DataSourceUtils` in Low-Level JDBC Code

1. Is low-level JDBC truly needed, or do `JdbcTemplate`/callbacks already suffice?
2. Are the **transaction manager**, `DataSource`, and `@Transactional` boundary clearly defined?
3. Do all DAOs in the same workflow acquire connections consistently via **`DataSourceUtils.getConnection(dataSource)`** or a Spring transaction-aware abstraction?
4. Is **`releaseConnection(connection, dataSource)` always called in `finally`** with the exact same `DataSource`?
5. Are `PreparedStatement` and `ResultSet` closed via `try-with-resources` without accidentally closing the transaction-bound connection?
6. Are manual `setAutoCommit`, `commit()`, and `rollback()` avoided inside the gateway when Spring owns the transaction?
7. If the DAO throws checked `SQLException`, is `rollbackFor` or an appropriate exception translation mechanism configured?
8. Is `@Transactional` verified to run via the Spring proxy without losing context to self-invocation or thread hopping?
9. When a transaction has a timeout, do manually created statements honor the deadline via `applyTransactionTimeout` and driver support?
10. Are integration tests running on the real driver/DBMS to verify **two operations commit together or roll back together**?
11. With multiple `DataSource`s or proxies, is the mapping between transaction manager and connection verified?
12. When commit outcomes are unknown, are idempotency and reconciliation policies in place instead of blind retries?

## Takeaways

- **`DataSourceUtils` bridges low-level JDBC to Spring's resource/transaction synchronization**; it is neither a JDBC driver nor a transaction manager.
- **`getConnection(dataSource)`** acquires a connection aware of active transactions; **`releaseConnection(connection, dataSource)`** releases it properly by context, avoiding closing a connection Spring still needs.
- **In `DataSourceUtils`-based code, hold `Connection` in a local variable and release it in `finally`; use `try-with-resources` for `PreparedStatement` and `ResultSet`**.
- **`@Transactional` works only when the appropriate transaction interceptor and manager actually run**. DAOs must use the exact `DataSource` managed by that manager.
- **Spring does not always roll back checked `SQLException` by default**; use `rollbackFor=SQLException.class` or properly translated runtime exceptions when business rules demand rollback.
- **`DataSourceUtils.applyTransactionTimeout(...)`** propagates Spring transaction deadlines to manually created statements when appropriate; it does not replace setting and testing deadlines.
- **`JdbcTemplate` already integrates this mechanism** for everyday CRUD; use `DataSourceUtils` directly only when low-level JDBC control is genuinely required.
- **Test against a real database** to prove two operations share a transaction, rather than merely checking that a helper method was called.

When JDBC connections flow through Spring's transaction manager properly, an application combines the convenience of `@Transactional` with the full power of low-level `Connection`, `PreparedStatement`, and `ResultSet` APIs. `DataSourceUtils` preserves **the same connection and transaction boundary** across DAO layers, provided code strictly respects resource ownership, rollback rules, and `DataSource` configuration.
