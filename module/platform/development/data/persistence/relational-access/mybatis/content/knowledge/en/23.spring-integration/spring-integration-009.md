# Ownership of commit, rollback, and close in a Spring Environment

When using MyBatis-Spring via mapper beans or `SqlSessionTemplate`, application code does not call `commit()`, `rollback()`, or `close()` on the session directly. The service defines the unit of work via Spring's transaction mechanisms; the transaction manager governs the connection's transaction; MyBatis-Spring manages session lifecycle according to that boundary.

This rule holds even when the current method has no `@Transactional`: `SqlSessionTemplate` remains managed by the integration layer, and does not become a manual session merely because there is no enclosing transaction.

If you want programmatic transaction control in Spring, use Spring's transaction API such as `TransactionTemplate` instead of dropping down to the connection or session to commit directly.

## 1. Determining Who Owns Each Resource

| Component | Primary Responsibility |
|---|---|
| Service / application use case | Defines which operations must succeed or fail together |
| `@Transactional` proxy or `TransactionTemplate` | Establishes, joins, and completes the transaction boundary per policy |
| Transaction manager | Manages commit/rollback of the transaction resource, such as a JDBC connection |
| MyBatis-Spring | Binds sessions to transactions, synchronizes executors, and releases sessions |
| `SqlSessionTemplate` | Coordinates mapper calls and obtains the appropriate session |
| Mapper | Executes the SQL, parameter, and result mapping contract |
| Connection pool | Manages lending and reclaiming physical connections per configuration |

A simple rule to apply is: **the component that owns a resource's lifecycle decides how it ends**. A service using mapper beans does not own the session used by the mapper, so it never closes or commits that session directly.

## 2. Comparing Plain MyBatis and MyBatis-Spring

In plain MyBatis, code that opens a session manually can own completing it:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.insert(101L, "Keyboard");
    session.commit();
}
```

In this style, application code explicitly chose manual session management. It must handle rollback, errors, and resource release appropriately.

In MyBatis-Spring, typical usage looks like:

```java
@org.springframework.stereotype.Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void create(long id, String name) {
        productMapper.insert(id, name);
    }
}
```

There are no commit or close calls in the service. The annotation and transaction manager determine completion; MyBatis-Spring manages the session used by the mapper.

Do not mix the two models arbitrarily within the same use case. Manually opening a session from a Spring-integrated factory can still pick up a connection tied to the transaction depending on configuration, yet that does not mean application code gets the full session management provided to mappers via the template. That is why the model should stay unified rather than guessing that a manually opened session is completely independent or automatically equivalent to a template-managed session.

## 3. Operations Rejected on SqlSessionTemplate

Do not write:

```java
sqlSessionTemplate.commit();
sqlSessionTemplate.commit(true);

sqlSessionTemplate.rollback();
sqlSessionTemplate.rollback(true);

sqlSessionTemplate.close();
```

These transaction-management and session-closing methods on `SqlSessionTemplate` are not meant for application code. The template rejects them with `UnsupportedOperationException`.

Do not wrap the template in `try-with-resources` to close it after each request:

```java
// Do not use this pattern for a SqlSessionTemplate bean.
try (org.mybatis.spring.SqlSessionTemplate session = sqlSessionTemplate) {
    session.insert("someStatement", parameter);
}
```

The template is normally a shared bean. It coordinates underlying sessions per context rather than being a per-request session for callers to close.

In particular, passing `force=true` does not grant manual commit or rollback authority. That parameter does not override Spring's transaction ownership.

## 4. The Framework Still Synchronizes SqlSession Before Transaction Completion

Logs or stack traces may show MyBatis-Spring invoking completion operations on the underlying `SqlSession`. That does not contradict forbidding application code from calling the corresponding APIs on the template.

Distinguish two layers:

1. **Completing MyBatis work:** flushing batches if needed, handling executor/cache state, and synchronizing the session.
2. **Completing the JDBC transaction:** committing or rolling back the connection governed by the transaction manager.

In standard integrated configuration, sessions use `SpringManagedTransaction`. When a connection belongs to a Spring transaction, MyBatis does not physically commit the connection on behalf of the transaction manager.

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as Transaction Proxy
    participant Service as Service
    participant MyBatis as Spring-Managed Mapper and Session
    participant Manager as Transaction Manager
    participant DB as Database
    Caller->>Proxy: invoke business method
    Proxy->>Manager: begin or join transaction
    Proxy->>Service: execute
    Service->>MyBatis: data operation
    MyBatis->>DB: SQL or queued batch work
    Service-->>Proxy: normal completion
    Proxy->>MyBatis: synchronize session with transaction lifecycle
    Note over MyBatis: may flush pending work
    Proxy->>Manager: complete transaction if owning outer boundary
    Manager->>DB: commit connection
    Proxy-->>Caller: return result
```

If a method only joins an outer transaction via `REQUIRED`, it does not physically commit immediately when returning. Commit belongs to the outermost boundary that owns the transaction.

## 5. A Business Transaction Should Not Commit Per Mapper

Example creating a product and an audit record atomically:

```java
@org.springframework.stereotype.Service
public class ProductRegistrationService {
    private final ProductMapper products;
    private final ProductAuditMapper audits;

    public ProductRegistrationService(ProductMapper products,
                                      ProductAuditMapper audits) {
        this.products = products;
        this.audits = audits;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void register(long productId, String name) {
        products.insert(productId, name);
        audits.insert(productId, "CREATED");
    }
}
```

Assume the mappers are scanned through a template/factory using the right transactional data source and the tables support transactions.

If inserting the audit fails with a runtime exception propagating outward, Spring rolls back the product insert as well under default rules. If a repository committed immediately after inserting the product, the intended atomicity would already be broken.

The right boundary sits at the service because the service knows both operations belong to the same business unit. A mapper does not need to know who will call it next and should not finalize part of the caller's work on its own.

## 6. Configuration Conditions for Spring to Actually Manage Transactions

The wiring must be consistent:

```text
Mapper -> SqlSessionTemplate -> SqlSessionFactory -> DataSource
@Transactional -> Transaction manager -> same DataSource resource
```

A concise Java configuration for the template and transaction manager:

```java
@org.springframework.context.annotation.Configuration
@org.springframework.transaction.annotation.EnableTransactionManagement
@org.mybatis.spring.annotation.MapperScan(
    basePackages = "com.example.persistence",
    sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class TransactionConfig {

    @org.springframework.context.annotation.Bean("appSqlSessionTemplate")
    public org.mybatis.spring.SqlSessionTemplate appSqlSessionTemplate(
            org.apache.ibatis.session.SqlSessionFactory factory) {
        return new org.mybatis.spring.SqlSessionTemplate(factory);
    }

    @org.springframework.context.annotation.Bean("appTransactionManager")
    public org.springframework.transaction.PlatformTransactionManager
            appTransactionManager(javax.sql.DataSource dataSource) {
        return new org.springframework.jdbc.datasource
            .DataSourceTransactionManager(dataSource);
    }
}
```

The example assumes `SqlSessionFactory` has already been created via the appropriate MyBatis-Spring mechanism using the same `DataSource`, and that mapper XML or annotations are loaded. If the application already has matching auto-configured beans, reuse them rather than registering duplicates.

With multiple data sources or factories, add explicit bean names and qualifiers. Two pools sharing the same JDBC URL do not prove they belong to the same transaction. Nor does a single local JDBC transaction manager automatically create an atomic transaction spanning two independent data sources.

## 7. Outside Spring Transactions, Who Commits and Closes?

Consider a method running without a Spring transaction:

```java
public void registerWithoutTransaction(long id, String name) {
    products.insert(id, name);
    audits.insert(id, "CREATED");
}
```

Each call through the template typically uses its own short-lived session. The template executes the operation, completes the session appropriately, and releases it. When the connection uses auto-commit or no Spring transaction is active, MyBatis-Spring handles completing the operation according to the connection's mode.

The application neither needs nor is allowed to call `sqlSessionTemplate.commit()` afterward. Still, the two operations do not automatically become an atomic unit: the product insert may already be persisted when the audit insert fails.

| Call Style | Completion Authority | Atomicity Across Multiple Mapper Calls |
|---|---|---|
| Mapper inside a Spring transaction | Transaction manager and MyBatis-Spring synchronization | Yes, per configured transaction boundary |
| Mapper outside a Spring transaction | Template manages per-operation lifecycle | Does not automatically group multiple calls |
| Manual session outside template model | Code owning the session must manage it properly | Determined by manual management |

Do not use the presence or absence of an annotation on a single method as sole proof. It may join a caller's transaction, or its annotation may not take effect because the call bypassed the proxy.

## 8. Rollback Is Requested via Error Contracts, Not session.rollback()

### 8.1. Propagate Exceptions That Require Rollback

```java
@Transactional(transactionManager = "appTransactionManager")
public void register(long id, String name) {
    products.insert(id, name);
    audits.insert(id, "CREATED");
    // Unswallowed runtime exceptions are handled by Spring defaults.
}
```

Spring rolls back by default on `RuntimeException` and `Error`. Data access exceptions translated by MyBatis-Spring into the `DataAccessException` hierarchy also belong to the runtime group.

### 8.2. Checked Exceptions Need Appropriate Rules

```java
@Transactional(
    transactionManager = "appTransactionManager",
    rollbackFor = ImportRejectedException.class
)
public void importProducts() throws ImportRejectedException {
    products.insert(101L, "Keyboard");

    if (violatesImportPolicy()) {
        throw new ImportRejectedException("Data violates import policy");
    }
}
```

The example assumes `ImportRejectedException` is a checked exception and the illustrative components are already defined. `rollbackFor` declares that this failure must undo data changes.

Do not convert a runtime error into a checked exception and forget to adjust rollback rules; doing so can change commit behavior under the transaction policy.

### 8.3. Swallowing Exceptions Is Not Equivalent to Successful Rollback

```java
@Transactional(transactionManager = "appTransactionManager")
public void incorrectRegister(long id, String name) {
    products.insert(id, name);
    try {
        audits.insert(id, "CREATED");
    } catch (RuntimeException ex) {
        log.warn("Failed to write audit", ex);
        // Method still returns normally.
    }
}
```

This snippet lacks a clear failure contract. Depending on the error source and transaction state, it can result in committing the remaining work, failing at completion, or a rollback-only state already set by another component.

If business logic requires undoing everything, usually rethrow the exception or throw a business runtime exception preserving the original cause. Do not assume logging alone tells Spring to cancel the transaction.

## 9. TransactionTemplate for Programmatic Control

When an explicit programmatic transaction boundary is needed, use Spring's API:

```java
@org.springframework.stereotype.Service
public class ProgrammaticRegistrationService {
    private final org.springframework.transaction.support.TransactionTemplate tx;
    private final ProductMapper products;
    private final ProductAuditMapper audits;

    public ProgrammaticRegistrationService(
            @org.springframework.beans.factory.annotation.Qualifier(
                "appTransactionManager"
            )
            org.springframework.transaction.PlatformTransactionManager manager,
            ProductMapper products,
            ProductAuditMapper audits) {
        this.tx = new org.springframework.transaction.support.TransactionTemplate(
            manager
        );
        this.products = products;
        this.audits = audits;
    }

    public void register(long id, String name) {
        tx.executeWithoutResult(status -> {
            products.insert(id, name);
            audits.insert(id, "CREATED");
        });
    }
}
```

When the callback returns normally, Spring completes according to policy; runtime exceptions propagating out trigger rollback via the transaction template mechanism. Mappers still use templates and sessions managed by MyBatis-Spring.

`TransactionTemplate` by default can join an existing transaction, so not every callback triggers a fresh physical commit. When the callback merely joins an outer transaction, final authority still belongs to the outer boundary.

When you genuinely need to mark rollback without throwing an exception, you can call `status.setRollbackOnly()` inside the callback. Design the return value so callers understand the operation was not committed; returning a normal success value after rollback makes the API contract confusing.

Within a shared transaction, rollback-only does not mean "undo only the last statement." It marks the entire associated transaction so it cannot commit under the active policy.

## 10. Do Not Drop Down to the Connection to Commit or Close

The following practices can break resource ownership:

```java
// Do not manually control a connection belonging to a Spring transaction.
sqlSessionTemplate.getConnection().commit();
sqlSessionTemplate.getConnection().rollback();
sqlSessionTemplate.getConnection().close();
```

Obtaining a connection from the template to retain across calls is also not a sound JDBC lifecycle design: the underlying session may be released by the template based on the call's context.

Do not call `setAutoCommit(true)` to force part of the work to complete early. That can leave Spring's transaction out of sync with the connection state the framework expects.

If you need to combine MyBatis with JDBC, prefer `JdbcTemplate` on the same transactional data source. When lower-level APIs are required, use Spring's resource management contract, such as `DataSourceUtils`, and never manually commit or roll back a Spring-managed resource.

With a pool, `Connection.close()` usually returns the connection to the pool rather than closing the physical socket. Even so, application code has no authority to return a connection early while the transaction manager is still using it.

## 11. Flushing a Batch Differs from Committing

With the `BATCH` executor:

```java
batchSqlSessionTemplate.flushStatements();
```

sends queued statements to be executed. It establishes an error-detection checkpoint and helps manage pending data at the executor/driver level, but it does not end the Spring transaction.

Example:

```text
BEGIN
  Insert 500 rows -> flush succeeds
  Insert 500 rows -> flush succeeds
  Insert next group -> fails
ROLLBACK
```

Transactional DML from both previously flushed groups is still rolled back together if no separate commit occurred.

If completed groups must remain persisted when a later group fails, each group must be designed as its own transaction. You cannot achieve that behavior merely by flushing repeatedly or trying to call commit on the template.

Errors can also appear while the proxy is completing the transaction after the service method body returns. Callers should announce success only after the transactional call they depend on has completed.

## 12. Propagation Defines Ownership Boundaries

| Propagation or Situation | Effect on Commit/Rollback |
|---|---|
| `REQUIRED`, no active transaction | Creates a new transaction under the selected manager |
| `REQUIRED`, matching transaction active | Joins it; inner method does not commit independently |
| `REQUIRES_NEW` | Independent inner transaction; its commit is not undone by outer rollback |
| `NESTED` when supported by manager | Usually based on JDBC savepoints; not equivalent to an independent session |
| No active transaction | Template operations complete under their own per-call lifecycle |

Do not use `REQUIRES_NEW` merely to "have somewhere to call commit." It is a decision that alters atomicity, when data becomes durable, and connection demand.

With `NESTED`, rolling back to a savepoint does not mean every Java object state, local cache entry, or pending batch automatically reverts cleanly like a separate session. When integrating with MyBatis, verify exact behavior and avoid treating savepoints as full session snapshots.

A standard JDBC transaction is bound to the current thread. Moving a mapper call to `@Async`, `CompletableFuture`, or another thread does not transfer transaction ownership from the parent thread.

## 13. `readOnly=true` Is Not a Dry-Run-Then-Rollback Mode

```java
@Transactional(readOnly = true)
public void previewImport() {
    // Do not use the readOnly attribute as a substitute for a rollback strategy.
}
```

The read-only attribute can act as a hint or be enforced more strictly depending on the manager, driver, and database. It does not by default require a rollback when the method returns.

If you need to run a transaction and deliberately cancel it for a dry-run contract, use an explicit rollback mechanism or design a truly read-only preview workflow. Do not rely on the name "read-only" to guarantee test writes will disappear.

Similarly, `readOnly` in MyBatis cache configuration is a different concept: it governs sharing versus copying cached objects, not connection commit or rollback ownership.

## 14. Verifying Ownership Properly with Tests

A meaningful integration test should verify:

1. Two mappers write successfully in one service and data exists after the call completes.
2. When the second mapper fails, data from the first mapper is gone after rollback.
3. Checked exceptions configured for rollback behave according to contract.
4. Methods outside a transaction do not automatically gain atomicity across multiple mapper calls.
5. A `REQUIRED` service joining an outer transaction does not commit independently upon returning.
6. When using `REQUIRES_NEW`, inner transaction data persists according to the chosen independent policy.

Read data back from a fresh transaction/connection after the tested call finishes. If the test itself carries `@Transactional`, the service may join the test transaction and never perform a real commit. Actively control that boundary rather than letting test auto-rollback hide service behavior.

Mocking mappers can check call sequences or business rules, but does not prove the transaction manager actually commits or rolls back the right connection.

## 15. Diagnosing by Symptom

| Symptom | What to Check |
|---|---|
| `UnsupportedOperationException` on commit/close | Application code is calling forbidden APIs on `SqlSessionTemplate` |
| Product exists without audit after error | Missing real transaction, wrong manager, or call path outside managed resource |
| No rollback on internal method call | Self-invocation bypasses proxy in standard Spring model |
| Error appears only after service body finishes | Flush/commit failure during transaction completion |
| Rollback-only or completion error despite caught exception | Part of the transaction was marked non-committable; catching does not clear it |
| Connection closed or returned to pool too early | Code manually closed a connection/session still owned by Spring |
| Connection exhaustion with nested independent transactions | Outer transaction holds a connection while `REQUIRES_NEW` needs another |
| Flush succeeded, yet data vanishes after error | Flush is not commit; shared rollback still applies |

When a connection error occurs around commit time, the application must also distinguish "definitely rolled back" from "commit outcome unknown." Do not blindly replay a business operation that might already have been saved; retry design should rely on correlation keys, idempotency, and proper state reconciliation.

In a Spring environment, the service owns the business decision about transaction boundaries, while the framework owns completing resources. Keeping this boundary consistent allows multiple mappers to coordinate cleanly, makes rollback predictable, and ensures sessions are released per lifecycle rules.
