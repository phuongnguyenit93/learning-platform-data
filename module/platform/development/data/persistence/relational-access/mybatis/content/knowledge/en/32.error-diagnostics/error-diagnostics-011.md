# Missing Commit or Misconfigured Transaction Manager

An `INSERT` statement running without errors is not enough to conclude data has been committed. The affected row count only indicates the statement's outcome within the current transaction; durable persistence also depends on who owns the transaction, commit boundaries, and the final outcome of that entire transaction.

In plain MyBatis, applications normally call `SqlSession.commit()` explicitly when using non-auto-commit sessions. When integrating MyBatis with Spring, Spring's transaction manager typically owns commit and rollback; adding manual commit calls is not the right fix. If the transaction manager manages the wrong datasource, a method can look transactional while the Mapper operations needing protection run outside that transaction.

This lesson guides distinguishing missing commits, unexpected rollbacks, and miswired transaction managers in Java applications using MyBatis.

## 1. First determine who owns the transaction

There are three models to distinguish:

| Model | Component owning transaction boundaries | Typical completion |
| --- | --- | --- |
| Plain MyBatis, non-auto-commit session | Application code using `SqlSession` | `commit()` on success, `rollback()` on failure |
| Plain MyBatis, auto-commit session | JDBC connection in auto-commit mode | Statements complete per JDBC mode; does not form a multi-step transaction like a manual session |
| MyBatis Spring via Mapper/`SqlSessionTemplate` | Spring transaction when within a matching transaction boundary | Transaction manager commits or rolls back at boundary end |

Additionally, container or JTA environments may own transactions. In those cases, follow the environment's management model; do not assume all `SqlSession` instances manage commits identically.

A useful investigation rule is to trace explicitly:

```text
Business call
    -> Which Mapper / SqlSession?
    -> Which SqlSessionFactory?
    -> Which DataSource?
    -> Which Transaction manager owns that connection?
    -> Commit or rollback at what point?
```

Without answering this chain, toggling `autoCommit`, scattering `@Transactional`, or calling commit in extra places usually only obscures behavior.

## 2. Symptoms easily mistaken for a missing commit

| Symptom | What to inspect |
| --- | --- |
| Plain MyBatis reports 1 row updated, another session does not see it | Not committed, rolled back on close, or reading wrong database/schema |
| Spring method returns normally yet an earlier step rolled back | Transaction marked rollback-only, exception caught, or outer boundary rolled back |
| Step one remains saved when step two fails | No shared transaction, separate transactions, or wrong transaction manager |
| Data visible inside test, missing after test | Test transaction may auto-rollback per framework config |
| Immediately reading on same session sees data, other clients do not | Uncommitted, or other clients read another snapshot/replica |
| `@Transactional` present yet logs show session not bound to transaction | Annotation not applied, proxy bypassed, different thread, or wrong managed resource |
| Data unchanged with no exception | `UPDATE` may have affected `0` rows; not necessarily commit-related |
| Committed yet UI still shows old data | Read replica lag, cache, stale read transaction, or app pointing to another environment |

Do not use a single `SELECT` on the same connection as proof of commit. A transaction normally sees its own uncommitted changes prior to commit.

## 3. Plain MyBatis: completing transactions with proper session lifecycle

### 3.1. `openSession()` does not auto-commit by default

In normal plain MyBatis usage managing JDBC transactions, `openSession()` creates a non-auto-commit session. A clean usage pattern:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    try {
        OrderMapper orders = session.getMapper(OrderMapper.class);
        OrderAuditMapper audit =
            session.getMapper(OrderAuditMapper.class);

        int affected = orders.insert(orderId, orderCode);
        if (affected != 1) {
            throw new IllegalStateException(
                "Expected one inserted order"
            );
        }

        audit.insertCreated(orderId);
        session.commit();
    } catch (RuntimeException | Error failure) {
        try {
            session.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This example assumes both Mappers and their tables use the same session and database. If business code uses checked exceptions, design rollback paths and throws declarations for them as well.

Points to preserve:

- Commit only after the entire unit of work succeeds.
- When any step fails, roll back the unit of work before exiting.
- Close the session to release resources regardless of success or failure.
- Do not share a normal `SqlSession` across threads.

Closing a session does not substitute for committing. With uncommitted changes on a session, MyBatis's standard lifecycle does not treat closing as a request to persist changes; changes may be rolled back when releasing the session.

### 3.2. `openSession(true)` has a different contract

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    session.getMapper(OrderMapper.class)
        .insert(orderId, orderCode);
}
```

This mode enables auto-commit on the session under the corresponding JDBC model. It may fit an independent single operation, yet it does not provide atomicity across two consecutive business statements like a manual transaction.

If the first statement auto-commits and the second fails, calling rollback afterward cannot undo the first statement as if both shared one transaction.

Do not enable auto-commit as a blanket cure for unsaved data. Decide first which operations belong to a single unit of work.

### 3.3. Checking transaction type in plain MyBatis configuration

Example of direct JDBC management:

```xml
<environment id="local">
  <transactionManager type="JDBC"/>
  <dataSource type="POOLED">
    <!-- Environment connection properties. -->
  </dataSource>
</environment>
```

`JDBC` and `MANAGED` do not share the same responsibilities. `MANAGED` is used when an external environment manages transactions; MyBatis's commit/rollback calls do not drive transaction completion the way direct JDBC management does.

If a standalone Java application has no external coordinator yet is configured as managed, adding `session.commit()` may have no effect. Fix the management model rather than merely adding API calls.

When using externally supplied connections, also establish clearly who owns the connection, auto-commit mode, and transaction lifecycle. Avoid two layers independently committing the same connection.

## 4. MyBatis Spring: placing transactions at business boundaries

For Mappers managed by MyBatis Spring, use Spring transactions around a multi-operation unit of work:

```java
package com.example.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderMapper orderMapper;
    private final OrderAuditMapper auditMapper;

    public OrderService(
            OrderMapper orderMapper,
            OrderAuditMapper auditMapper) {
        this.orderMapper = orderMapper;
        this.auditMapper = auditMapper;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public void create(long orderId, String orderCode) {
        int affected = orderMapper.insert(orderId, orderCode);
        if (affected != 1) {
            throw new IllegalStateException(
                "Expected one inserted order"
            );
        }
        auditMapper.insertCreated(orderId);
    }
}
```

Here both Mappers must be bound to the factory using the datasource managed by `ordersTransactionManager`. Calls to `create` must pass through the Spring bean with transaction interception enabled.

If the audit write throws and rolls back the transaction, the order record must also roll back under this shared transaction model. That is what tests must verify, not merely that both calls succeed on the happy path.

### Do not manually commit through `SqlSessionTemplate`

`SqlSessionTemplate` manages sessions per Spring context. Calling commit, rollback, or close manually on it is not supported as in manual session usage; those calls can be rejected.

Do not inject a raw `SqlSession` or open a separate session just to call commit after a Spring Mapper ran. Doing so creates a separate session lifecycle and does not complete the unit of work under investigation.

### What does calling a Mapper outside a Spring transaction mean?

In standard integration through `SqlSessionTemplate`, a Mapper call outside a Spring transaction uses a session for that single call; changes are committed when that call completes successfully. Thus, missing `@Transactional` in this model typically manifests as multiple calls failing to roll back together, rather than every write vanishing.

This differs from opening a manual non-auto-commit `SqlSession` and forgetting to commit. Identify the exact model before applying conclusions from the other model.

## 5. Transaction manager and factory must manage the same resource

For a local JDBC database, configuration typically uses `DataSourceTransactionManager` or `JdbcTransactionManager` matching the project's Spring version.

Key principle:

```text
OrderMapper
    -> ordersSqlSessionFactory
        -> ordersDataSource

ordersTransactionManager
    -> ordersDataSource
```

Use the exact same datasource bean for both the factory and the transaction manager. Two distinct pools pointing at the same database URL are still two separate connection sources; sharing a URL does not put their connections into the same local transaction.

### Example configuration for a Mapper group

The example below assumes bean `ordersDataSource` is configured and Spring transaction infrastructure is enabled:

```java
package com.example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.order",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
public class OrdersPersistenceConfig {
    @Bean("ordersSqlSessionFactory")
    public SqlSessionFactory ordersSqlSessionFactory(
            @Qualifier("ordersDataSource") DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:/mappers/orders/**/*.xml"
            )
        );
        return factory.getObject();
    }

    @Bean("ordersTransactionManager")
    public PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

`SqlSessionFactoryBean` in MyBatis Spring uses a transaction factory compatible with Spring transactions by default. If the project customized the transaction factory, verify that customization still integrates with Spring transactions.

Do not copy a full manual configuration into an application already auto-configured by the Starter just to try fixing a bug. First inspect which beans are active, then adjust the right bean or existing setup.

### If JPA or JTA exists in the same application

Do not conclude a transaction manager is wrong solely because its class name is not `DataSourceTransactionManager`. Certain JPA setups can coordinate JDBC access on the same datasource; JTA serves a different management model.

What must be proved is whether the active transaction manager actually manages the resource and connection MyBatis uses. For local JDBC access with MyBatis, an explicit JDBC transaction manager configuration makes this relationship straightforward to verify.

## 6. Why is `@Transactional` present yet not creating the expected transaction?

### 6.1. Object is not Spring-managed

```java
OrderService service = new OrderService(orderMapper, auditMapper);
service.create(orderId, orderCode);
```

Instantiating with `new` does not route the object through Spring's transaction proxy. The annotation is metadata requiring infrastructure to read and apply it, not a commit call injected directly into the method body.

Obtain Spring-managed beans via application dependency injection.

### 6.2. Self-invocation within the same object

In standard proxy-based transaction management:

```java
public void importOne(long id, String code) {
    create(id, code);
}

@Transactional(transactionManager = "ordersTransactionManager")
public void create(long id, String code) {
    // Multiple Mapper operations.
}
```

If `importOne` has no active outer transaction and is called on the bean, the internal call to `create` does not pass back through the proxy. Thus, the annotation on `create` does not start a transaction the way an external bean call would.

If an outer method already has a transaction, the internal call still runs inside that outer transaction; the problem is that custom attributes on the inner method are not applied via a fresh proxy interception.

Typical fixes place the transaction boundary on the externally called business method or extract the separately bounded operation into another bean. There is no need to add manual commits to the Mapper.

### 6.3. Method not intercepted by the current proxy mechanism

Annotation application also depends on proxy mode, visibility, and class structure. An easily verifiable convention is placing `@Transactional` on a public service method and invoking it through the bean from another component.

If the project uses AspectJ or another weaving mechanism, inspect according to that model rather than blindly applying conclusions about standard proxy self-invocation.

### 6.4. Work dispatched onto another thread

```java
@Transactional
public void createAsync() {
    executor.execute(() -> orderMapper.insert(orderId, orderCode));
}
```

The transaction bound to the calling thread does not automatically follow work submitted to a new thread. By the time the outer method exits, the background task may not even have finished.

Design a dedicated transaction boundary for the async task via an appropriately managed component, and handle its outcome/failures explicitly. Do not treat an annotation on the originating thread as a shared transaction across threads.

### 6.5. Picking the wrong transaction manager

In a multi-manager application:

```java
@Transactional(transactionManager = "reportingTransactionManager")
public void createOrder() {
    orderMapper.insert(orderId, orderCode);
}
```

If the Mapper uses `ordersDataSource` while the manager only manages `reportingDataSource`, having an active transaction on the method does not mean the order insert belongs to that transaction.

Specify the right manager explicitly and verify the Mapper → factory → datasource chain. Do not randomly add `@Primary` to silence bean-selection errors without confirming the underlying business resource.

## 7. Commit does not happen because the transaction rolled back

### 7.1. Exceptions and rollback rules

Under standard Spring declarative transaction defaults, `RuntimeException` and `Error` trigger rollback, whereas checked exceptions do not automatically behave the same way. Projects may customize these rules.

If a checked exception signals a failure that must undo the entire unit of work:

```java
@Transactional(
    transactionManager = "ordersTransactionManager",
    rollbackFor = OrderImportException.class
)
public void importOrder(OrderImportRequest request)
        throws OrderImportException {
    // ...
}
```

Pick rules according to the business contract; do not add broad `rollbackFor` clauses just to make a test pass without knowing which exceptions must roll back.

### 7.2. Catching exceptions and returning normally

If an exception is caught completely inside the transactional method and nothing marked the transaction rollback-only, the outer interceptor may see normal return and commit.

Conversely, if an inner transactional call marked the shared transaction rollback-only, catching the exception outside does not clear that mark. The outer method may return as if successful yet hit rollback or `UnexpectedRollbackException` at completion.

In that case, investigate the first exception and where rollback-only was set. Do not try to force-commit a transaction already marked failed.

### 7.3. Outer transaction decides the final outcome

With `REQUIRED` propagation, an inner method typically joins the existing transaction. Finishing the inner method does not mean changes are physically committed to the database; the outer transaction can still roll back afterward.

With `REQUIRES_NEW`, a separate transaction is created as supported by the transaction manager. The inner transaction can commit first while the outer one rolls back later, leaving partial data per propagation design.

Do not switch to `REQUIRES_NEW` just so data is "always saved". That alters business atomicity and connection pool usage.

### 7.4. `readOnly` is not a commit switch

`readOnly=true` is a hint whose enforcement varies across transaction managers, drivers, and databases. It is neither a universal rule blocking all writes nor the default cause of every missing-data symptom.

Check the active transaction configuration and database errors. If a method writes data, declare a boundary matching that purpose rather than relying on inconsistent cross-environment behavior.

## 8. Batch: flush is not commit

With `ExecutorType.BATCH`, statements can be queued for batch execution. When diagnosing, separate:

```text
Mapper call
    -> queue batch operations
    -> flush sends commands and receives JDBC results
    -> commit transaction
```

`flushStatements()` does not mean commit. After a successful flush, the transaction can still roll back. A constraint error may also surface only at flush or commit time rather than on the first Mapper call.

In plain MyBatis, manage flush and commit according to the session and designed unit of work. In Spring, let the transaction manager complete the transaction; do not add manual commits on the template to handle batching.

When inspecting batch affected row counts, do not interpret early Mapper return values as durably committed row counts. Inspect batch results and real errors at execution time.

## 9. Observing transactions without altering business logic

### 9.1. Enable targeted logging in a diagnostic environment

Spring Boot example:

```yaml
logging:
  level:
    org.springframework.transaction.interceptor: TRACE
    org.springframework.jdbc.datasource.DataSourceTransactionManager: DEBUG
    org.mybatis.spring.SqlSessionUtils: DEBUG
```

Pick matching loggers if using a different transaction manager. Exact log wording varies by version, yet look for events showing:

- Which method started or joined a transaction.
- Whether the session registered synchronization with the Spring transaction.
- When commit or rollback was requested.
- Which exception or rollback-only mark appeared before completion.

Transaction logs do not need full SQL parameters or personal data. Keep verbose logging scoped to diagnostic needs.

### 9.2. Inspect bound thread and resource state

In a temporary diagnostic checkpoint inside a service:

```java
boolean transactionActive =
    TransactionSynchronizationManager.isActualTransactionActive();

boolean synchronizationActive =
    TransactionSynchronizationManager.isSynchronizationActive();

boolean ordersResourceBound =
    TransactionSynchronizationManager.hasResource(ordersDataSource);
```

This type belongs to `org.springframework.transaction.support`. `ordersDataSource` must be the bean/resource matching the configuration under inspection.

These flags are directional clues, yet `transactionActive=true` does not prove every datasource joined. Resources may also be bound at different moments depending on when connections are acquired. Combine them with logs and the bean graph rather than treating a single flag as final proof.

### 9.3. Confirm read and write targets match

Compare datasource, database, schema, and primary/replica roles on both observation sides. Avoid logging passwords or URLs containing secrets.

After commit, a reading client holding an old snapshot or a lagging read replica may still miss changes. To verify, open a new read transaction directly on the primary after the write transaction finishes.

If the same database confirms data is present while the application still shows old data, investigate caches or downstream read paths. Do not keep adding commits to a transaction already proved complete.

## 10. Tests proving transactions work properly

A good test covers both the success path and an intentional rollback path.

| Case | Expected outcome |
| --- | --- |
| Two writes succeed | Both exist after transaction completes |
| Second step throws a rollback-triggering error | Neither exists after rollback |
| `UPDATE` affects `0` rows | Business logic handles that case properly, not blamed on commit |
| Checked exception requiring rollback | Behavior matches `rollbackFor` or configured rules |
| Multiple datasources | Test each resource protected by its respective manager separately |
| Batch fails on flush | No partial data committed unintentionally within the same transaction |

Minimal scenario for an order-creation service:

1. Prepare schema and fixtures on the test database.
2. Call the service through the Spring bean so order and audit writes succeed.
3. After the service returns and the transaction completes, open a new read transaction to check both records.
4. Trigger a controlled failure in the audit step.
5. Verify via a new read transaction that the order was not persisted either.
6. Clean up test data according to the test suite's isolation strategy.

Do not assert only that an exception was thrown. A miswired manager can still throw on step two while already having committed step one outside the expected transaction.

### Caution with `@Transactional` tests

Many Spring integration tests wrap tests in a transaction that rolls back by default when the test ends. Seeing data inside the test and missing it afterward during manual checks can be expected behavior.

To verify real commits, design tests with an explicit completion boundary and a post-commit read on an isolated test database. Do not switch the whole test suite to commit mode just to inspect data; that easily introduces cross-test data coupling.

## 11. Multiple datasources do not form a shared atomic transaction automatically

Two datasources with two local transaction managers do not automatically form a distributed transaction. Specifying one manager on an annotation does not atomically protect writes to other databases.

If business logic must coordinate multiple resources, choose an appropriate architecture: transaction coordination such as JTA/XA where supported, or an eventual-consistency pattern capable of handling failures—for instance, a transactional outbox storing business data and pending events in the same database/transaction and dispatching afterward.

This is an architectural decision. Do not work around it by calling commit sequentially on two sessions and assuming step one can be rolled back if step two fails after step one committed.

## 12. Ordered diagnostic workflow

```text
Data not saved or partially saved
                |
                v
Identify transaction management model
       | Plain MyBatis        | MyBatis Spring
       v                      v
Is session auto-commit?   Did method cross Spring boundary?
Explicit commit/rollback? Right thread, proxy, and manager?
       |                      |
       +-----------+----------+
                   v
Mapper -> factory -> datasource match target resource?
                   |
                   v
Exception, rollback-only, propagation, or test rollback?
                   |
                   v
Batch flushed? How many rows did statement affect?
                   |
                   v
Observe after completion via new read transaction on primary
```

Every change must be backed by matching evidence. If fixing a missing commit in plain MyBatis, verify data through a fresh session post-commit. If fixing a transaction manager, test that failing step two rolls back step one. If fixing a replica read path, prove the primary has the data before altering write layers.

Configuration is sound when a single clear owner controls the transaction, all operations needing atomicity share that transaction's resource, and both commit and rollback are verified across an independent observation boundary.