# Coordinating @Transactional with Mapper Calls

In a MyBatis application integrated with Spring, mappers execute SQL, while `@Transactional` defines the unit of work that must commit or roll back together. This boundary usually lives at the service layer: a business operation may invoke multiple mappers, yet it is considered successful only when all required steps finish.

To coordinate properly, merely adding an annotation to a method is not enough. Mappers must use MyBatis-Spring infrastructure, the transaction manager must govern the right data source, and the service call must pass through Spring's transaction interception mechanism.

## 1. From Service Call to JDBC Transaction

Common flow in a Spring application using declarative transactions:

```text
Caller
  |
  v
Spring Transaction Proxy
  | begins or joins transaction
  v
Service with @Transactional
  |
  +--> Mapper A --> SqlSessionTemplate
  |
  +--> Mapper B --> SqlSessionTemplate
  |
  v
Transaction Proxy
  | commits on success
  | rolls back on rollback condition
  v
Caller receives result or exception
```

Within a transaction, mappers sharing the same `SqlSessionFactory` and managed by MyBatis-Spring use a session bound to that transaction. `SqlSessionTemplate` coordinates acquiring the session, connection, and releasing resources with Spring.

The transaction manager governs the JDBC transaction. For a typical single data source, `DataSourceTransactionManager` can be used. The data source it manages must match the data source used to create the mappers' factory.

`@Transactional` does not seek out and gather every connection opened manually by arbitrary code. If one branch creates a different data source or uses sessions outside the integration mechanism, that branch may fall outside the intended transaction.

## 2. Minimal Infrastructure Configuration

The example below assumes Spring already has a `DataSource` bean:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.mybatis.spring.SqlSessionFactoryBean;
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
        basePackages = "example.persistence.mapper",
        sqlSessionFactoryRef = "sqlSessionFactory")
public class PersistenceConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/**/*.xml"));
        return factoryBean;
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Scanned mapper proxies will use MyBatis-Spring session integration. Each mapper does not need to open and close a `SqlSession` in business code.

If the application already has equivalent infrastructure created by Spring Boot or another configuration, reuse that infrastructure. Avoid creating extra factories or transaction managers unnecessarily just to add `@Transactional`.

## 3. Business Example: Reserving Stock and Recording a Request

A stock reservation operation needs to perform two steps:

1. Decrease the available quantity.
2. Insert a reservation record.

If the second step fails, the stock reduction must be rolled back. This defines a business transaction boundary, even though the two SQL statements belong to two different mappers.

### 3.1. Illustrative Schema

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL
);

CREATE TABLE stock_reservation (
    reservation_id VARCHAR(64) PRIMARY KEY,
    sku_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (sku_id) REFERENCES inventory(sku_id)
);
```

The application must prepare the schema via migrations or an appropriate test setup. The example does not cover every production inventory concern, yet clearly illustrates multiple SQL statements in one transaction.

### 3.2. Two Mappers

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseAvailable(@Param("skuId") long skuId,
                          @Param("quantity") int quantity);
}
```

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    int insert(@Param("reservationId") String reservationId,
               @Param("skuId") long skuId,
               @Param("quantity") int quantity);
}
```

`InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.InventoryMapper">
    <update id="decreaseAvailable">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`ReservationMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.ReservationMapper">
    <insert id="insert">
        INSERT INTO stock_reservation(reservation_id, sku_id, quantity)
        VALUES (#{reservationId}, #{skuId}, #{quantity})
    </insert>
</mapper>
```

The quantity check is placed directly inside the `UPDATE` statement to avoid a `SELECT`-then-update pattern acting on stale values. `@Transactional` does not automatically make every read-then-write algorithm safe under concurrent updates.

### 3.3. Service Defining the Transaction Boundary

```java
package example.application;

import example.persistence.mapper.InventoryMapper;
import example.persistence.mapper.ReservationMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationService {
    private final InventoryMapper inventoryMapper;
    private final ReservationMapper reservationMapper;

    public ReservationService(InventoryMapper inventoryMapper,
                              ReservationMapper reservationMapper) {
        this.inventoryMapper = inventoryMapper;
        this.reservationMapper = reservationMapper;
    }

    @Transactional
    public void reserve(String reservationId, long skuId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException("Missing reservation ID");
        }

        int changedRows = inventoryMapper.decreaseAvailable(skuId, quantity);
        if (changedRows != 1) {
            throw new InsufficientStockException("Insufficient stock or SKU does not exist");
        }

        int insertedRows = reservationMapper.insert(
                reservationId, skuId, quantity);
        if (insertedRows != 1) {
            throw new IllegalStateException("Failed to insert reservation record");
        }
    }
}
```

```java
package example.application;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String message) {
        super(message);
    }
}
```

The example uses a normal executor, such as the default `SIMPLE`, to inspect affected row counts immediately after each call. If switching to `BATCH`, immediate return values and actual SQL execution timing change; result checking and flushing must be designed for batch mode rather than reusing these checks verbatim.

When the service is called through the Spring proxy:

- Both steps succeed: the transaction commits after the method completes normally.
- Insert fails due to a primary key violation: the data access exception propagates out, the transaction rolls back, and inventory is restored in the database.
- Insufficient stock: the runtime exception triggers rollback under default rules.

Commit errors can also occur after the service body has finished executing. Consequently, only when the proxy call itself completes normally does the caller receive normal completion of the transaction.

## 4. What Happens Without @Transactional?

When a mapper runs through MyBatis-Spring without an active Spring transaction, operations are handled individually by the infrastructure and may commit independently. Do not assume two consecutive mapper calls in the same Java method automatically form a shared transaction.

In the stock reservation example, the following can happen:

```text
decreaseAvailable -> confirmed independently
insert reservation -> fails

Available stock has decreased, yet no reservation record exists.
```

The purpose of `@Transactional` on the service is to combine both steps into a single unit of success or failure per business requirements.

Placing separate transactions on individual mapper methods also does not replace a service boundary if the two calls are not enclosed by an outer transaction. Start from the business operation, not merely from where SQL resides.

## 5. Exception Rollback Rules

Under Spring's typical default rules:

| Method Outcome | Typical Transaction Behavior |
|---|---|
| Normal return | Commits unless the transaction is marked rollback-only |
| Throws `RuntimeException` | Rolls back |
| Throws `Error` | Rolls back |
| Throws checked exception | Does not roll back merely due to that exception type unless configured |

Actual behavior also depends on configured rules and transaction state, such as whether the database has already marked the transaction failed.

For business checked exceptions:

```java
@Transactional(rollbackFor = ReservationRejectedException.class)
public void reserveWithApproval(...) throws ReservationRejectedException {
    // Mapper operations and business checks.
}
```

The `...` here is only shorthand illustrating the signature and body, not compilable code as-is. Apply rollback rules to exception types that carry business meaning in the project.

Do not use `noRollbackFor` to try to commit a transaction that is already in an unrecoverable state due to a database error. Annotation rules do not guarantee restoring commit capability on a broken resource.

## 6. Catching Exceptions Can Alter Transaction Outcomes

Error-prone example:

```java
@Transactional
public boolean reserveQuietly(...) {
    inventoryMapper.decreaseAvailable(...);
    try {
        reservationMapper.insert(...);
        return true;
    } catch (RuntimeException exception) {
        return false;
    }
}
```

If the exception is swallowed and no other component marked the transaction rollback-only, the proxy may see the method return normally and proceed to commit. Some databases or callback paths leave the transaction unable to commit, so catching an exception cannot be relied upon to produce a uniform outcome either.

A controllable approach is to let an appropriate exception propagate past the transactional boundary, or translate and throw an exception that still triggers rollback. If you must return a result instead of throwing, explicitly design how rollback is marked and what the return value means; do not merely add a `catch` block to hide SQL errors.

In particular, avoid logging an error and continuing as if everything succeeded when a mandatory step in the transaction has failed.

## 7. Propagation Across Services Calling Mappers

### 7.1. REQUIRED: Same Transaction

`Propagation.REQUIRED` is the default choice. If an appropriate outer transaction already exists, the called method joins that transaction; if none exists, Spring creates a new transaction.

```text
ReservationWorkflow.reserveAll()  @Transactional
       |
       +--> InventoryService.change()  @Transactional(REQUIRED)
       |
       +--> ReservationService.save()  @Transactional(REQUIRED)

All steps participate in the active transaction.
```

With proper data source and mapper configuration, splitting logic across multiple services does not break atomicity.

### 7.2. Rollback-Only and UnexpectedRollbackException

If an inner service joins the same transaction and fails under a rollback rule, the transaction can be marked rollback-only. Catching the exception in an outer service does not necessarily clear that flag.

```text
Outer begins transaction
  -> Inner REQUIRED via proxy throws runtime exception
  -> Shared transaction is marked rollback-only
  -> Outer catches error and returns normally
  -> At completion, cannot commit as succeeded
```

In this case, the caller may receive `UnexpectedRollbackException`. That signals that the outer error-handling path conflicts with the inner transaction state.

Revisit the boundaries and business error handling rather than merely catching another exception at the end to conceal the rollback.

### 7.3. REQUIRES_NEW: Independent Transaction

`Propagation.REQUIRES_NEW` creates a new transaction, suspending the outer transaction as supported by the transaction manager. The inner transaction can commit even if the outer transaction later rolls back.

This suits certain independent requirements, but do not use it merely to make stock reservation "definitely save." If deducting stock and recording the reservation must be atomic, separating them into two independent transactions breaks that requirement.

A new transaction may also require an additional connection while the outer transaction holds onto its connection. If using nested `REQUIRES_NEW` under high load, evaluate pool sizing and resource-wait risks.

### 7.4. NESTED: Not Equivalent to an Independent Transaction by Default

When supported by the transaction manager and JDBC driver, nested transactions can use savepoints. Rolling back to a savepoint differs from `REQUIRES_NEW`'s independent commit.

Verify actual driver support and how MyBatis sessions, batching, and Java object state interact with savepoints. A partial JDBC rollback does not automatically revert every in-memory object or local cache entry. Unless there is an explicit partial-rollback requirement, do not add `NESTED` simply because multiple mappers are invoked.

## 8. Proxies and Internal Calls

In Spring's standard proxy-based transaction model, calls must go through the proxy for the annotation to apply.

Example:

```java
@Service
public class ReservationFacade {
    public void submit(...) {
        reserve(...); // Internal call within the same object.
    }

    @Transactional
    public void reserve(...) {
        // Calls mapper.
    }
}
```

Ordinary internal calls bypass the proxy. Therefore, if `submit` is called without an appropriate outer transaction, the annotation on `reserve` does not establish the boundary the author may expect.

Two common ways to organize this:

- Place `@Transactional` on the public method that is the actual business entry point invoked by callers through the Spring bean.
- Extract the transactional portion into a separate bean, then inject that bean so the call passes through its proxy.

Do not manually instantiate `new ReservationService(...)` in code and expect annotations to behave like a Spring-managed bean. Also be mindful of the limits of the active proxy type on classes and methods, rather than placing annotations anywhere assuming they will always be intercepted.

## 9. readOnly, Isolation, and Timeout

### 9.1. readOnly

```java
@Transactional(readOnly = true)
public String loadName(long id) {
    return customerMapper.findDisplayNameById(id);
}
```

`readOnly=true` expresses intent for a read-only transaction and may be used by infrastructure as an optimization hint or applied to the connection per configuration. It does not turn JavaBeans returned from mappers into immutable objects.

Do not rely on this flag as the sole mechanism prohibiting `UPDATE` statements. Enforcement and behavior depend on the transaction manager, driver, and database.

### 9.2. Isolation

`@Transactional` does not automatically raise isolation to the strictest level. The default usually follows the system or database default when creating a transaction.

If an algorithm needs protection against lost updates, choose appropriate SQL and concurrency mechanisms such as conditional updates, locking, or version checks. Higher isolation levels also carry overhead and may require conflict handling or retries.

When a method joins an existing transaction, do not assume declaring a different isolation level creates an independent transaction with the new isolation. Understand propagation and the application's transaction configuration checks.

### 9.3. Timeout

```java
@Transactional(timeout = 10)
public void reserve(...) {
    // ...
}
```

The timeout value on the transaction annotation is measured in seconds. Whether it propagates to JDBC operations depends on infrastructure and driver support. It is not a guarantee that arbitrary Java processing or network calls inside the method will terminate at exactly 10 seconds.

Keep transactions short and avoid waiting on slow external services while holding database locks or connections. When coordinating with external systems, design an appropriate business workflow instead of simply raising timeouts.

## 10. Caching and Java Objects Inside a Transaction

Multiple mapper calls within the same transaction can share a session and its local cache. Consequently:

- Repeated queries with the same key might not run SQL a second time.
- Mutating a returned result bean can cause subsequent reads to observe the in-memory value.
- Writes through the executor can clear the local cache.

Rollback undoes uncommitted SQL changes in the database, but it does not reverse setters already invoked on Java objects. An ID populated into an object via generated keys should also not be treated as proof that the record definitely committed.

Second-level caches have publish/invalidation lifecycles tied to transactions, yet proper namespaces and write paths still matter. `@Transactional` does not automatically invalidate caches associated with the same table on other mappers or other application instances.

When checking database state after rollback, read back in an appropriate independent context rather than inspecting Java objects still held in local variables.

## 11. Batching and Failure Timing

With the `BATCH` executor, a mapper call may merely queue an operation into the batch. SQL errors or constraint violations may surface during flush or at transaction completion.

Consequences:

- Do not treat "the mapper returned" as proof that all SQL was accepted by the database.
- Do not rely on immediate return row counts as with regular executors if they are not real update counts.
- When flush or commit fails, handle the transaction failure properly.
- Do not mix incompatible executor types within the same transaction/session expecting the template to switch seamlessly.

Service boundaries can still use `@Transactional`, but result checking and batch handling code must be written according to batch characteristics.

## 12. Multiple Data Sources and Asynchronous Work

### 12.1. Selecting the Right Transaction Manager

If multiple transaction managers exist:

```java
@Transactional(transactionManager = "inventoryTransactionManager")
public void reserve(...) {
    // Mapper bound to inventory data source.
}
```

Mappers must also be wired to the corresponding data source's factory/template. Selecting a transaction manager by name alone does not switch mappers to that data source.

A local JDBC transaction does not guarantee atomicity across two independent data sources. If one business operation writes to multiple sources, use a multi-resource transaction mechanism or a clearly designed consistency workflow.

### 12.2. New Threads Do Not Inherit the Active JDBC Transaction

In the standard thread-bound JDBC transaction model, spawning a `CompletableFuture`, executor task, or another thread does not bring that thread's mapper calls into the parent thread's active transaction.

An `@Async` task may need its own transaction boundary in its own context. That separate transaction does not automatically participate in the launching service's commit or rollback.

Likewise, a database rollback does not retract an email already sent or an HTTP request already processed by an external system. For events that must be emitted after data is saved, consider post-commit hooks or an outbox pattern based on reliability needs.

## 13. Testing True Atomicity

Meaningful rollback tests must cause a later step to fail after an earlier step has already executed SQL. Throwing an error at the very beginning of a method does not prove multiple mappers joined the same transaction.

For the reservation example, set up:

- SKU 10 has available quantity 10.
- A reservation record with ID `existing-reservation` already exists.
- The service and mappers are created by Spring.
- Use the normal executor as configured in this article.

Then invoke:

```java
assertThrows(DataAccessException.class, () ->
        reservationService.reserve("existing-reservation", 10L, 3));
```

The stock decrease runs first, then the insert violates the primary key. After the call finishes and the transaction has rolled back, read independently via `JdbcTemplate` or a fresh transaction:

```java
Integer quantity = jdbcTemplate.queryForObject(
        "SELECT available_quantity FROM inventory WHERE sku_id = ?",
        Integer.class,
        10L);

assertEquals(10, quantity.intValue());
```

Assertions come from JUnit Jupiter; `DataAccessException` belongs to Spring and `JdbcTemplate` belongs to Spring JDBC. The test must have fixture data prepared and fixture transactions closed properly.

Do not wrap this entire test in a test transaction and assume you have tested the service's commit boundary. With `REQUIRED` propagation, the service may simply join the existing test transaction, which Spring Test usually rolls back at the end. To verify that the service itself opens and finishes transactions, run from a test without an outer transaction or manage test transactions explicitly.

A useful test matrix:

| Scenario | What to Verify |
|---|---|
| Both mappers succeed | Both stock reduction and reservation record are committed |
| Insert fails after stock reduction | Stock has not decreased after rollback |
| Business checked exception | `rollbackFor` rule behaves as intended |
| Service self-invokes annotated method | Do not rely mistakenly on annotations bypassed without a proxy |
| Inner REQUIRED fails, outer catches | Rollback-only behavior is handled explicitly |
| REQUIRES_NEW | Inner and outer transactions have independent outcomes as designed |
| Multiple data sources | Mappers and transaction managers use matching resources |
| Batch | Errors at flush/commit still fail the entire unit of work |

## 14. Signs of Misconfiguration

| Symptom | What to Check |
|---|---|
| First SQL persists despite later failure | No shared transaction, call bypassed proxy, or exception swallowed |
| Adding annotation produces no change | Is the bean created by Spring; is transaction management enabled? |
| `@Transactional` works on one method but not another | Proxy call path, self-invocation, and proxy type limitations |
| `UnexpectedRollbackException` at the end | Shared transaction was marked rollback-only earlier |
| Rolled back, yet bean still holds new values | Java state does not automatically revert on JDBC rollback |
| Only one data source rolls back | Transaction is local to that resource only |
| SQL error appears only when service finishes | Check batching, flushing, and commit errors |
| Transaction holds connection for a long time | Slow processing, waiting on external calls, or overly broad boundary |

When diagnosing, inspect real transaction boundaries, data sources, sessions, and exceptions. Do not merely count annotations or see SQL in logs and assume those SQL statements shared one transaction.

## 15. Coordination Principles in Services

Place `@Transactional` around a clear business unit so every mapper required to succeed together joins that transaction. Use consistent data source and session infrastructure, let exceptions express failures properly, and verify rollback with independent data reads.

When independent transactions, batching, separate data sources, or asynchronous work are needed, reflect those differences explicitly in the design. An annotation declares the boundary, while SQL, call flows, and resource management determine whether that boundary truly satisfies business requirements.
