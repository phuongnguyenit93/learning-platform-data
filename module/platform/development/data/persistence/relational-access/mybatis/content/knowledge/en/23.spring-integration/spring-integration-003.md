# SqlSessionTemplate and Session Lifecycle Under Spring Transactions

`SqlSessionTemplate` is the bridge for using MyBatis with Spring's resource and transaction management. Instead of application code opening a `SqlSession`, committing, and closing it manually, the template obtains the appropriate session for each call, coordinates with the current transaction, and releases resources according to the lifecycle.

A single `SqlSessionTemplate` bean can be shared across multiple services and multiple threads. That does not mean every call shares one `SqlSession`. The template is a coordinator; the actual session is selected based on the call's context and Spring transaction.

Understanding this distinction helps establish proper `@Transactional` boundaries, predict session caching, handle errors, and avoid holding connections longer than intended.

## 1. Why Not Inject a Manually Opened SqlSession into a Service?

In plain MyBatis, an application can write:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.insert(101L, "Keyboard");
    session.commit();
}
```

This pattern fits when application code itself owns the entire lifecycle of the session and transaction. In a Spring application, however, a service often needs multiple MyBatis operations—and possibly JDBC operations as well—to participate in a single Spring-managed transaction.

If sessions are opened manually in individual repositories, stored in a singleton, or committed midway through a `@Transactional` service, the application can easily end up with inconsistent resource boundaries. One operation may complete independently before Spring decides to roll back the business unit.

`SqlSessionTemplate` provides a unified usage path: mappers invoke through the template; the template coordinates with MyBatis-Spring to obtain a session; and the transaction manager controls the connection's transaction.

## 2. Distinguishing Objects in the System

| Object | Typical Lifecycle | Role |
|---|---|---|
| `DataSource` | Shared bean | Supplies connections, usually via a connection pool |
| `SqlSessionFactory` | Shared bean | Holds MyBatis configuration and creates sessions |
| `SqlSessionTemplate` | Shared bean | Coordinates MyBatis calls within Spring's context |
| Spring-managed Mapper proxy | Shared bean | Routes Java method calls to mapped statements through the template |
| Actual `SqlSession` | Per transaction or per non-transactional call | Holds executor, local cache, and working state |
| Transaction manager | Shared bean | Begins, commits, rolls back, and releases transaction resources |

`SqlSessionTemplate` implements the `SqlSession` API, yet it is not a long-lived business session that application code should close manually. The template can be shared because it does not maintain a single local cache shared across all requests.

By contrast, a manually opened `DefaultSqlSession` does not carry the same thread-safety guarantees. Do not store such a session in a singleton field or share it across concurrent tasks.

## 3. A Clear Java Configuration

Example of direct integration configuration with MyBatis-Spring; the `DataSource` is already provided by the application as a bean:

```java
package com.example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.persistence",
    sqlSessionTemplateRef = "appSqlSessionTemplate"
)
public class MyBatisConfig {

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean bean = new SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:mybatis/mapper/**/*.xml"
            )
        );
        return bean.getObject();
    }

    @Bean("appSqlSessionTemplate")
    public SqlSessionTemplate appSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean("appTransactionManager")
    public PlatformTransactionManager appTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Key relationships:

- The factory uses the exact `DataSource` managed by the transaction manager.
- Mapper scan references the right template.
- The factory uses MyBatis-Spring's integrated transaction mechanism, typically `SpringManagedTransactionFactory` configured by default by `SqlSessionFactoryBean`.
- When multiple beans of the same type exist, explicit qualifiers and reference names must be added.

Two connection pools sharing the same JDBC URL do not constitute a single transactional resource. Transaction participation depends on actual wiring with the `DataSource`, not just the database address.

If using the Spring Boot Starter and the beans are already auto-configured correctly, you do not need to redeclare the entire example. The goal is to understand bean relationships and add configuration when the application has multiple data sources, templates, or special requirements.

## 4. How Does a Mapper Proxy Call the Template?

Mapper interface:

```java
package com.example.persistence;

public interface ProductMapper {
    int insert(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("name") String name);
}
```

XML:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <insert id="insert">
        INSERT INTO product (id, name)
        VALUES (#{id}, #{name})
    </insert>
</mapper>
```

Service injects the mapper instead of opening a session manually:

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

Because the mapper is scanned through `appSqlSessionTemplate`, every call to `insert` passes through the template's coordination mechanism. The fact that the service does not mention the template directly does not mean the template is not involved.

This is the common usage pattern. Injecting the template directly is still useful when APIs such as `clearCache()` or `flushStatements()` are needed, though those operations must target the exact template managing the relevant mapper.

## 5. Lifecycle Inside a Spring Transaction

Assume a call to `ProductService.create(...)` passes through Spring's transaction proxy:

1. The proxy asks the transaction manager to begin or join a transaction.
2. On the first mapper call, the template looks up a session bound to the factory in the transaction context.
3. If no suitable session exists yet, MyBatis-Spring creates a session and registers lifecycle synchronization with Spring.
4. Subsequent mapper calls using the same factory can reuse this session.
5. As each mapper call finishes, the template returns control of the session to the management layer; a transactional session is not closed immediately like a non-transactional session.
6. When the transaction finishes, MyBatis-Spring synchronizes the session, handles pending work, and releases the session; the transaction manager commits or rolls back the connection per Spring's workflow.

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as Spring Transaction Proxy
    participant S as Service
    participant M as Mapper via SqlSessionTemplate
    participant SS as Transactional SqlSession
    participant DB as Database
    C->>T: create(...)
    T->>S: execute within transaction
    S->>M: operation 1
    M->>SS: get or create session bound to factory
    SS->>DB: execute SQL
    M-->>S: result
    S->>M: operation 2 same factory
    M->>SS: reuse session
    SS->>DB: execute SQL
    S-->>T: normal completion
    T->>SS: synchronize MyBatis lifecycle
    T->>DB: commit JDBC transaction
    T-->>C: return after completion
```

The diagram shows a typical success flow. With a BATCH executor, write SQL may be queued until flush. On errors or rollback-only state, completion may throw an exception rather than returning normally.

Saying "one session per transaction" describes the normal model when the same factory is used within a compatible Spring transaction. Do not generalize this to mean one single session across all factories or all threads in the entire application.

## 6. Outside a Transaction: Sessions Typically Live Per Call

Consider a service without an active transaction boundary:

```java
public void createWithoutTransaction(long id, String name) {
    productMapper.insert(id, name);
    auditMapper.insert(id, "CREATED");
}
```

Two consecutive mapper calls do not automatically become an atomic unit.

In typical usage outside a Spring transaction, the template obtains or creates a session for the call, executes it, completes the session appropriately, and closes it after the call. MyBatis-Spring ensures that non-transactional operations are completed independently; depending on connection state, the physical commit may be handled by auto-commit or the appropriate commit path.

If inserting the product succeeds while inserting the audit record fails, the previously inserted product may already be persisted. There is no enclosing service transaction to roll back both operations.

| Characteristic | Inside a Spring Transaction | Typical Non-Transactional Execution |
|---|---|---|
| Multiple calls to the same factory | Can share the transaction's session | Typically use separate short-lived sessions |
| Atomicity boundary | Determined by the transaction manager | Does not automatically group multiple mapper calls |
| Local cache across calls | Can be reused within the session | Not retained by default across independent calls |
| Session release timing | Follows transaction lifecycle | After the call |
| Batching across multiple mapper calls | Possible if executor and transaction align | Should not assume a long-lived shared batch |

Therefore, `SqlSessionTemplate` ensures safe resource lifecycles, but it does not decide which business boundaries require a shared transaction. That remains the responsibility of the service and transaction configuration.

## 7. Two Mappers Participating in One Transaction

Audit mapper:

```java
public interface AuditMapper {
    int insert(@org.apache.ibatis.annotations.Param("productId") long productId,
               @org.apache.ibatis.annotations.Param("action") String action);
}
```

```xml
<mapper namespace="com.example.persistence.AuditMapper">
    <insert id="insert">
        INSERT INTO product_audit (product_id, action)
        VALUES (#{productId}, #{action})
    </insert>
</mapper>
```

Service:

```java
@org.springframework.stereotype.Service
public class ProductRegistrationService {
    private final ProductMapper productMapper;
    private final AuditMapper auditMapper;

    public ProductRegistrationService(ProductMapper productMapper,
                                      AuditMapper auditMapper) {
        this.productMapper = productMapper;
        this.auditMapper = auditMapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void register(long id, String name) {
        productMapper.insert(id, name);
        auditMapper.insert(id, "CREATED");
    }
}
```

If both mappers are bound to compatible factories/templates and the same transactional data source, they participate in the same transaction. An unswallowed runtime exception during the audit step causes Spring to roll back under default rules, including the earlier product insert.

Do not call `commit()` after each mapper. Doing so would defeat the service's ownership of a single shared unit of work.

An HTTP call, file write, or email send inside the service does not automatically join the JDBC transaction just because it happens between two mapper calls. The MyBatis session lifecycle does not roll back every side effect in a method.

## 8. APIs You Must Not Control Directly on the Template

Do not use `SqlSessionTemplate` like a manually opened session:

```java
sqlSessionTemplate.commit();   // Do not use.
sqlSessionTemplate.rollback(); // Do not use.
sqlSessionTemplate.close();    // Do not use.
```

The template does not allow application code to perform these transaction/lifecycle management operations manually; calling them throws an exception.

Also do not place the template in a `try-with-resources` block intending to close it after a request. The template is a shared bean, while the underlying sessions are managed automatically.

The following APIs serve different purposes and can be used when needed:

```java
sqlSessionTemplate.clearCache();
sqlSessionTemplate.flushStatements();
```

- `clearCache()` clears the local cache of the session currently used by the call; it does not commit.
- `flushStatements()` executes pending batched statements; it does not commit the Spring transaction.

Inside a transaction, they must go through the matching factory and executor. Outside a transaction, an isolated `clearCache()` call may affect only that call's short-lived session, not the session of an earlier finished mapper call.

## 9. Where Are Commit and Rollback Observed?

The body of a `@Transactional` method runs inside the proxy. Commit usually happens after the method body returns to the proxy, before the proxy returns to the caller.

```java
try {
    registrationService.register(id, name);
    // Runs only after the transactional call has completed successfully.
} catch (RuntimeException ex) {
    // May catch SQL errors inside the method body or errors during transaction completion.
}
```

This matters for batching or deferred constraints. A success log emitted inside the method body can appear before the commit actually succeeds.

MyBatis-Spring coordinates session synchronization callbacks and the transaction manager. Do not treat closing/clearing caches, flushing the executor, and committing the connection as a single indivisible operation, especially when second-level caching or external systems are involved.

For errors:

- Runtime exceptions and `Error` trigger Spring rollback by default.
- Checked exceptions require an appropriate `rollbackFor` rule if business logic demands rollback.
- If a method catches an error and returns normally, Spring does not automatically infer that every business failure requires rollback.
- If a component has marked the transaction rollback-only, the completion step can fail even if the outer method body caught an earlier exception.

Do not swallow MyBatis exceptions merely to let a method keep running. If extra context is needed, preserve the root cause and propagate the failure outside the transaction boundary or use deliberate rollback mechanisms.

## 10. Translating Exceptions into Spring's Hierarchy

`SqlSessionTemplate` includes exception translation compatible with Spring integration. A persistence/JDBC error is typically translated into `DataAccessException` or an appropriate subtype when possible.

The benefit is that the service layer can handle data access errors using Spring's unified exception hierarchy rather than catching every internal MyBatis exception type.

However, the outermost exception class does not carry all diagnostic details. On constraint, batch, or connection errors, inspect the cause chain and relevant SQL details to understand the real issue.

Do not write business logic based solely on a single driver's error message string. When converting data errors into business exceptions, establish clear rules and preserve the intended rollback behavior.

## 11. Proxies, Self-Invocation, and Propagation

### 11.1. Internal Calls Do Not Automatically Pass Through the Transaction Proxy

```java
@org.springframework.stereotype.Service
public class ImportService {
    public void start() {
        this.write();
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void write() {
        // The annotation does not take effect automatically via this.write()
        // in the standard Spring proxy model.
    }
}
```

If there is no outer transaction, mapper calls inside `write()` can run under the non-transactional lifecycle. The template still manages resources, but it does not establish the transactional unit the author expected.

You can move the transactional method to another injected bean, or use `TransactionTemplate` when an explicit programmatic boundary is needed.

### 11.2. `REQUIRED` Does Not Create a New Transaction Per Method

When multiple services all use `REQUIRED` and are invoked within one outer transaction, they can all participate in the same physical transaction. Sessions for the same factory are also reused within that context.

Different class names or a long chain of repository calls do not automatically create multiple independent sessions.

### 11.3. `REQUIRES_NEW` Changes the Unit of Work

`REQUIRES_NEW` suspends the outer transaction and starts a new one. MyBatis-Spring also manages session resources appropriately for both the suspended context and the new context.

This may require an additional connection while the outer connection is still held. Once the inner transaction commits, it is not rolled back simply because the outer transaction later fails.

Choose propagation based on business atomicity, not simply to work around a session error or switch executors.

## 12. ExecutorType Belongs to Session Usage Configuration

You can create a BATCH template:

```java
org.mybatis.spring.SqlSessionTemplate batchTemplate =
    new org.mybatis.spring.SqlSessionTemplate(
        sqlSessionFactory,
        org.apache.ibatis.session.ExecutorType.BATCH
    );
```

However, a session already bound to a transaction has a fixed executor type. If the same factory already has a SIMPLE session in the transaction, requesting BATCH through another template cannot change that session's executor type.

MyBatis-Spring typically rejects this with a message along the lines of `Cannot change the ExecutorType when there is an existing transaction`.

The fix is to design a consistent mapper path for the use case, or create a separate transaction boundary if business rules allow it. Do not mutate the global `defaultExecutorType` at runtime to try to alter an existing session.

Outside a transaction, each mapper call generally uses a short-lived session, so a BATCH template will not automatically group an entire service loop into one shared batch. An appropriate transaction boundary is needed to benefit from session reuse and chunked flushing.

## 13. Multiple Factories and Multiple DataSources

In a transaction context, session lookup is keyed by `SqlSessionFactory`. Consequently, two factories can have two separate sessions and local caches.

If two factories are properly configured on the same Spring-managed data source, they can share the same JDBC transaction connection resource. Do not deduce this merely from bean names or URLs; inspect the actual configuration.

If they use two independent data sources, a single local JDBC transaction manager does not automatically create an atomic transaction spanning both databases. Selecting the wrong transaction manager can leave only part of the work managed as intended.

With multi-resource configurations, map the wiring explicitly:

```text
mapper package -> SqlSessionTemplate -> SqlSessionFactory -> DataSource
@Transactional -> transaction manager -> managed DataSource
```

These arrows must align with the desired business boundaries. Having an annotation on the service does not fix an incorrect wiring diagram.

## 14. Execution Threads and Local Cache

In the standard JDBC model, Spring transaction resources are bound to the current thread. A shared template does not automatically propagate transactions across:

- `CompletableFuture`.
- `parallelStream()`.
- Threads created with `new Thread`.
- Methods executed via `@Async`.

A task running on another thread needs its own transaction boundary if it is meant to operate transactionally. Never pass the actual session from the parent thread to that task.

The local cache also belongs to the session, not the template bean. Within the same transaction and same session, repeated SELECTs may hit the local cache; DML statements, explicit clears, or completion boundaries can clear the cache. Outside a transaction, two independent mapper calls do not automatically share local results.

This explains why the same code can produce a different number of SQL statements when `@Transactional` is added or removed, even though the mapper statements remain unchanged.

## 15. Testing Lifecycle Behavior Properly

An integration test suite should verify the key behaviors:

| Scenario | What to Verify |
|---|---|
| Two mappers in one transactional service | Both participate in the expected commit/rollback unit |
| Error in the second mapper | The first operation is also rolled back when rules require it |
| Same two operations outside a transaction | No automatic shared atomicity |
| Proxy call vs. self-invocation | Are transaction boundaries applied as designed? |
| Business checked exception | Does `rollbackFor` fulfill the contract? |
| SIMPLE and BATCH on the same factory | Executors are not accidentally mixed in one transactional session |
| Asynchronous tasks | Have their own appropriate transaction/session |

To test service rollback, call the service from a test path without an enclosing transaction or explicitly control the test transaction. A `@Transactional` test can cause a `REQUIRED` service to join the test transaction and automatically roll back at the end, obscuring when the service actually commits.

Verify database state from a fresh transaction/connection after the service call completes. Do not merely assert in a mock test that the mapper was called.

You can also inspect transaction and MyBatis-Spring logs to trace session creation, synchronization registration, reuse, and resource release. Avoid relying on object identity strings as a business criterion; what matters are transaction boundaries and persisted data outcomes.

## 16. A Usage Model to Keep Consistent

In a Spring application, the service defines the unit of work, the transaction manager governs the transaction, mappers execute SQL via `SqlSessionTemplate`, and MyBatis-Spring manages sessions in that context.

Create factories and templates as shared beans, inject mappers into services, and let the framework complete sessions. Whenever you need to predict a call's behavior, identify which transaction it is in, which factory it goes through, and which thread it runs on. Those three facts explain most behavior around session reuse, local caching, batching, and commit/rollback timing.
