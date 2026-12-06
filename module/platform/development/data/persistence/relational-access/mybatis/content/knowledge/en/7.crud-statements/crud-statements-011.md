# Distinguishing Statement Execution Success from Transaction Commit

## 1. Objectives and Scope

In the **CRUD Statements** chapter of the **MYBATIS** module, an `INSERT` or `UPDATE` returning the expected row count confirms only one part of the data-writing process. It does not by itself prove the entire transaction has been committed or the business operation is complete.

MyBatis lets developers write SQL explicitly and map parameters and results. Actually persisting changes also depends on `SqlSession`, execution mode, auto-commit, the transaction manager, and the database. This boundary must be understood clearly before using batching, caching, or Spring Boot integration.

After this lesson, you can:

- Distinguish calling a Mapper, executing SQL, and committing a transaction.
- Explain why affected row counts or newly generated keys are not yet proof of commit.
- Write a multi-statement unit of work with clear commit/rollback.
- Distinguish `SIMPLE`, `BATCH`, and auto-commit.
- Verify changes using an appropriate read context.
- Recognize scenarios where commit outcome is uncertain due to connection loss.

The main examples use standalone MyBatis 3, JDBC transactions, and transactional tables. Do not apply manual session-management patterns directly to sessions managed by MyBatis-Spring.

## 2. There Are Multiple Distinct "Success" Checkpoints

| Checkpoint | What Has Happened | What Is Not Proven Yet |
| --- | --- | --- |
| Mapper receives input | Java invoked the method and began processing | SQL has reached the database |
| Parameters are bound | Values are prepared on the JDBC statement | Database has executed the statement |
| SQL executes cleanly | In normal mode, driver received execution outcome | Changes in the transaction are committed |
| Business steps finish in transaction | Required statements ran and conditions were verified | Commit can no longer fail |
| Commit returns success | Transaction mechanism confirmed commit per config | All external systems received events or read replicas synced |
| Application returns result to caller | Response crossed an application boundary | External side effects are atomic with the database |

In this lesson, "statement success" mainly refers to a write statement in `SIMPLE` mode executing and returning a result without error. That is stronger than merely sending bytes over the wire, yet still distinct from commit.

With `BATCH`, even a Mapper method returning may only mean queueing the command into a batch, not final database execution results.

## 3. What Does an UPDATE Returning 1 Mean?

Example:

```java
int rows = mapper.updateDisplayName(101L, "An Nguyễn");
```

In normal write mode, `rows == 1` indicates the driver reported one row affected per the semantics of the statement and database engine.

It does not mean:

- The session committed automatically.
- Subsequent statements are guaranteed to succeed.
- An outer transaction can no longer roll back.
- The data already appears on every replica or in every application cache.

The statement may have modified data inside the current transaction, acquired corresponding locks, and made the new state visible to that same transaction. If rollback occurs before commit, the changes are undone per database mechanics.

Conversely, an `UPDATE` returning 0 does not always mean a connection or transaction failed. No row may have matched `WHERE`, the version may have changed, or business preconditions may no longer hold.

## 4. SqlSession and Auto-Commit

### 4.1. Session Without Auto-Commit

In typical standalone usage:

```java
try (SqlSession session = factory.openSession()) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    mapper.updateDisplayName(101L, "An Nguyễn");
    session.commit();
}
```

`openSession()` normally disables auto-commit by default. The application calls `commit` after all required operations succeed.

The example assumes Mapper and statements are configured. Try-with-resources closes resources, whereas `commit()` expresses the decision to finalize the transaction.

If `commit` is omitted, the fact that `UPDATE` ran is not enough to persist changes as intended by the application.

### 4.2. Session with Auto-Commit Enabled

```java
try (SqlSession session = factory.openSession(true)) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    mapper.updateDisplayName(101L, "An Nguyễn");
}
```

In the corresponding JDBC mode, auto-commit finalizes operations automatically at each statement boundary instead of waiting for an explicit commit at the end of a unit of work.

That may fit an intentionally standalone operation. It does not fit when two write statements must succeed or fail together yet execute as two separate auto-committed transactions.

Closing the session after a later statement fails does not undo an earlier statement that already auto-committed.

### 4.3. Transaction Configuration Must Match

The examples above assume an appropriate JDBC transaction mechanism. If transactions are managed by an external container or framework, commit/rollback ownership may belong to another component.

Do not infer who owns the transaction merely because a Java variable has type `SqlSession`. You must know how the factory and transaction manager are actually configured.

## 5. Example: Creating an Order and Reserving Stock Together

Suppose business rules require:

1. Creating an order.
2. Decreasing available inventory by the ordered quantity.
3. If inventory is insufficient, not keeping the newly created order.

Two participating tables:

```text
purchase_order
    id, tenant_id, product_id, quantity, status

inventory
    tenant_id, product_id, available_qty
```

Assume order IDs are unique and `inventory` has an appropriate unique constraint on `(tenant_id, product_id)`. Both tables live in the same data source and support transactions as required.

### 5.1. Input Object

```java
package example.persistence;

public final class PlaceOrderCommand {
    private final Long orderId;
    private final Long tenantId;
    private final Long productId;
    private final Integer quantity;

    public PlaceOrderCommand(
            Long orderId,
            Long tenantId,
            Long productId,
            Integer quantity) {
        this.orderId = orderId;
        this.tenantId = tenantId;
        this.productId = productId;
        this.quantity = quantity;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public Long getProductId() {
        return productId;
    }

    public Integer getQuantity() {
        return quantity;
    }
}
```

The ID is pre-supplied so the example stays focused on transactions without key-generation setup. Tenant values and action permissions must be verified by the application from an authorized context.

### 5.2. Mapper Interface

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface CheckoutMapper {
    int createOrder(@Param("cmd") PlaceOrderCommand command);

    int reserveStock(
        @Param("tenantId") Long tenantId,
        @Param("productId") Long productId,
        @Param("quantity") Integer quantity
    );

    long countOrder(
        @Param("tenantId") Long tenantId,
        @Param("orderId") Long orderId
    );
}
```

### 5.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.CheckoutMapper">
    <insert id="createOrder">
        INSERT INTO purchase_order (
            id, tenant_id, product_id, quantity, status
        )
        VALUES (
            #{cmd.orderId, jdbcType=BIGINT},
            #{cmd.tenantId, jdbcType=BIGINT},
            #{cmd.productId, jdbcType=BIGINT},
            #{cmd.quantity, jdbcType=INTEGER},
            'CREATED'
        )
    </insert>

    <update id="reserveStock">
        UPDATE inventory
        SET available_qty = available_qty - #{quantity, jdbcType=INTEGER}
        WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
          AND product_id = #{productId, jdbcType=BIGINT}
          AND available_qty &gt;= #{quantity, jdbcType=INTEGER}
    </update>

    <select id="countOrder" resultType="long">
        SELECT COUNT(*)
        FROM purchase_order
        WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
          AND id = #{orderId, jdbcType=BIGINT}
    </select>
</mapper>
```

The inventory condition is placed directly in `UPDATE`. This avoids running a `SELECT` on stock and assuming the quantity stays unchanged until a subsequent write.

MyBatis does not automatically know `createOrder` and `reserveStock` must belong together. The transactional unit of work must be coordinated at the service layer.

## 6. Service Commits Only After Both Operations Meet Requirements

```java
package example.service;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

import example.persistence.CheckoutMapper;
import example.persistence.PlaceOrderCommand;

public final class CheckoutService {
    private final SqlSessionFactory factory;

    public CheckoutService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void placeOrder(PlaceOrderCommand command) {
        validate(command);

        try (SqlSession session = factory.openSession(
                ExecutorType.SIMPLE, false)) {
            try {
                CheckoutMapper mapper = session.getMapper(CheckoutMapper.class);

                int inserted = mapper.createOrder(command);
                if (inserted != 1) {
                    throw new IllegalStateException("Không tạo đúng một đơn hàng");
                }

                int reserved = mapper.reserveStock(
                    command.getTenantId(),
                    command.getProductId(),
                    command.getQuantity()
                );
                if (reserved != 1) {
                    throw new IllegalStateException("Không giữ được tồn kho");
                }

                session.commit();
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void validate(PlaceOrderCommand command) {
        if (command == null
                || command.getOrderId() == null
                || command.getOrderId() <= 0L
                || command.getTenantId() == null
                || command.getTenantId() <= 0L
                || command.getProductId() == null
                || command.getProductId() <= 0L
                || command.getQuantity() == null
                || command.getQuantity() <= 0) {
            throw new IllegalArgumentException("Thông tin đặt hàng không hợp lệ");
        }
    }
}
```

The example requires the factory to have registered the Mapper, schema, and appropriate data source. `SIMPLE` is chosen explicitly so returned row counts carry standard immediate write semantics; auto-commit is disabled.

### 6.1. When Stock Is Sufficient

```text
INSERT order returns 1
    -> UPDATE stock returns 1
    -> Commit succeeds
    -> Close session
```

Both changes are finalized in the same transaction.

### 6.2. When Stock Is Insufficient

```text
INSERT order returns 1
    -> UPDATE stock returns 0
    -> Application throws error
    -> Rollback
    -> Close session
```

The `INSERT` succeeded in the first step, yet the order is not retained after a successful rollback. This is the core distinction between a single statement's outcome and the entire transaction's outcome.

The rollback block runs while the session is still open. If rollback also fails, the original exception is preserved and the rollback error is attached as suppressed. Never swallow the error and return success to the caller.

## 7. Re-Reading in the Same Session Does Not Prove Commit

After `createOrder` returns 1 but before commit, the same transaction can read the newly created order:

```java
long count = mapper.countOrder(tenantId, orderId);
```

`count == 1` in this context does not prove other transactions see the order or that the data is committed.

Two factors to keep in mind:

- A transaction can see its own uncommitted changes.
- MyBatis caches according to configuration; an observed result might not come from a fresh JDBC read.

To verify after commit, open a new session on the same database and execute the appropriate read. If testing the database path, control relevant caches, especially second-level cache if enabled.

Regarding observing changes before commit from another connection, behavior depends on isolation level and database mechanics. Under standard `READ COMMITTED`, do not expect to see uncommitted data; another query may see no row or block depending on locks. Do not write tests assuming every database engine exhibits identical immediate behavior.

Additionally, if reading from a replica or an older transaction snapshot, a "new session" or "successful `SELECT`" does not guarantee seeing freshly committed state on the expected schedule. Identify the exact read source and context.

## 8. Auto-Generated Keys Are Not Commit Confirmation

In an `INSERT` using key retrieval, MyBatis may assign the generated ID onto the input object before the whole transaction finishes.

If rollback happens afterward:

- The record may no longer exist.
- The Java object may still hold the assigned ID value.
- Sequence or identity values may have been consumed and will not be reissued in the way readers might expect.

Do not use `id != null` as proof that an order was durably saved.

Similarly, do not treat a gap in an ID sequence as a bug requiring fixing by rolling back the number generator. ID semantics and sequence allocation must be understood per database and system design.

## 9. Batch Flush Does Not Replace Commit

With `ExecutorType.BATCH`, another checkpoint enters the model:

```text
Call write Mapper
    -> Bind parameters / add statement to batch
    -> Flush: execute batch per JDBC mechanism
    -> Commit: finalize transaction
```

Conceptual example:

```java
try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
    BatchMapper mapper = session.getMapper(BatchMapper.class);

    // Call configured write methods.

    session.flushStatements();
    session.commit();
}
```

`BatchMapper` here is an illustrative project interface, not defined in the `SIMPLE`-based checkout example.

After a successful flush, the transaction can still roll back if not committed yet. If flush fails, items already processed by the driver in the batch must be examined within the transaction and batch result context; do not infer batch-wide atomicity purely from the Java calls.

Immediate return values from individual write calls in `BATCH` mode must not be used as final database-confirmed row counts as in the `SIMPLE` service pattern.

Commit may also trigger any pending flush. If you need to separate inspecting batch results from deciding transaction outcome, understand the exact API and behavior of your project's configuration.

## 10. `close` Releases Resources, Not Default Commit

Writing:

```java
try (SqlSession session = factory.openSession()) {
    // Perform write operations.
}
```

does not express an intent to commit when exiting the block.

In standalone MyBatis with JDBC transactions and writes tracked by the session, closing a session with uncommitted changes passes through the corresponding rollback mechanism. This is a resource safety net, not a way to signify "work succeeded."

If the DataSource uses a pool, closing the session usually returns the connection to the pool per resource management rules. Do not hold sessions open waiting for user confirmation or to avoid reopening connections.

If commit succeeded and `close` subsequently fails, the application must not infer that data rolled back automatically. Distinguish pre-commit transaction errors from post-commit resource-cleanup errors.

Try-with-resources can also attach close errors as suppressed exceptions when the block body threw a primary error. Reading the full exception chain reveals which step actually failed.

## 11. Commit Can Fail After Statements Have Executed

A transaction is not done merely because all write statements returned results. Commit can still encounter:

- Connection drops or network failures.
- Deferred constraint checks per database configuration.
- Serialization/concurrency conflicts validated only at transaction end.
- Infrastructure resource or transaction-manager failures.

Exact classification depends on the database and transaction mechanism. Do not write business flows assuming `commit()` can no longer fail after the last `UPDATE`.

### 11.1. When It Is Unknown Whether Commit Was Accepted

A critical scenario:

```text
Application sends commit request
    -> Database may have committed
    -> Connection drops before application receives response
```

The application receives an exception, yet the true state may be indeterminate from its viewpoint. Calling rollback on a broken connection neither clarifies every such case nor undoes a commit that already succeeded.

Do not blindly retry a creation operation based solely on catching an exception. If the first attempt committed, retrying can produce duplicate effects.

Handling strategies must be designed for the business domain, such as:

- A unique operation key and unique constraint to detect retries.
- A reconciliation flow over a healthy connection against the proper data source.
- Processing states allowing indeterminate outcomes to be resolved.

A unique order ID in the example helps identification, though an ID constraint alone is not a complete idempotency design. Verify that the same ID genuinely represents the same request and determine what response should be returned.

### 11.2. Successful Commit Has Infrastructure-Bound Guarantees

Commit returning success confirms the transaction per the database engine and configuration in use. Durability guarantees, replica synchronization, and visibility from other read sources still depend on database/infrastructure setup.

Do not assume every integrated system or cache outside the database changed state at the exact same instant.

## 12. Spring Boot Integration: Who Performs the Commit?

With MyBatis-Spring, injected Mappers normally share sessions via the integration layer. Services can declare transactions using Spring mechanisms:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    int inserted = mapper.createOrder(command);
    if (inserted != 1) {
        throw new IllegalStateException("Không tạo được đơn");
    }

    int reserved = mapper.reserveStock(
        command.getTenantId(),
        command.getProductId(),
        command.getQuantity()
    );
    if (reserved != 1) {
        throw new IllegalStateException("Không giữ được tồn kho");
    }
}
```

This snippet is a service option in a Spring app configured with Mappers, a DataSource, a transaction manager, and proper proxy invocation. Validate inputs as in the standalone example; do not open extra sessions or call commit/rollback on templates inside the method body.

Reaching the end of the method body is not necessarily the moment commit succeeds. Commit is managed by the interceptor at the appropriate transaction boundary, which may run after the method returns. If the method participates in an outer transaction, final commit ownership resides at that outer boundary.

Points to verify:

- The Mapper uses the exact DataSource managed by the transaction manager.
- Transaction interception actually applies rather than being bypassed by self-invocation or configuration.
- Rollback policy fits the exception types; Spring's common default does not roll back all checked exceptions the way it does `RuntimeException`s.
- Errors are not caught and swallowed in a way that misleads the transaction flow.

Do not treat a log line saying "order saved" inside the service method as proof the Spring transaction committed.

## 13. Side Effects Outside the Database Do Not Roll Back with the Transaction

If you send an email or call an external service after `INSERT` returns 1 but before commit, the external side effect may occur even if the transaction later rolls back.

Conversely, if you commit first and then send a notification whose delivery fails, the database still holds the committed data. A regular JDBC transaction does not make both sides a single atomic unit.

For flows requiring reliable event emission, an after-commit hook or a pattern like transactional outbox may be needed depending on requirements. Those mechanisms require proper retry and deduplication policies; merely moving a call to post-commit does not solve every event-publishing failure.

What to keep clear within CRUD scope is separating:

```text
SQL statement result
Database transaction result
External side-effect results
```

These three outcomes are related, not automatically identical.

## 14. Conditions That Lead to Wrong Rollback Inferences

| Assumption | Why It Can Be Wrong |
| --- | --- |
| Try-with-resources undoes the first statement when the second fails | Auto-commit or another transaction may have already finalized the first |
| Two Mappers always share one transaction | They may use different sessions, factories, or data sources |
| One JDBC transaction wraps every database operation | Certain DDL or table/engine types behave differently |
| Catching an exception proves the DB definitely did not commit | Response may have been lost after commit was accepted |
| Reading changes in the session proves commit | A transaction can see its own uncommitted changes |
| Successful flush means the transaction is done | Flush executes statements; commit finalizes the transaction |
| Having an auto-generated key means the record still exists | The ID may have been assigned before a rollback |

Caching does not replace commit. `TypeHandler` converts values; it does not decide atomicity. `ResultMap` maps read results; it does not confirm transaction success.

## 15. Verifying via Data Behavior

With the checkout example, prepare deterministic inventory data and order IDs to test:

| Scenario | Expected Behavior |
| --- | --- |
| Sufficient stock, commit succeeds | Order exists and inventory decreased by exact quantity |
| Insufficient stock | No new order after rollback; inventory unchanged |
| `INSERT` fails constraint | Whole business operation fails cleanly |
| App error after two writes before commit | Both changes roll back per designed transaction |
| Read in same session before commit | Can see uncommitted state; do not use as proof of commit |
| Appropriate read after commit | Confirmed results visible on target data source |
| `BATCH` flush then rollback | Uncommitted changes are not retained per transaction mechanism |
| Two operations accidentally using auto-commit | Test exposes leftover order when inventory reservation fails |

To verify real commits, avoid test frameworks wrapping the entire test in a transaction that rolls back at the end while the author thinks the service committed independently. Know who owns the transaction and when it ends.

Testing connection drops at commit time requires suitable tooling/environment; you cannot derive those insights from a mock Mapper returning 1.

These scenarios are verification guidelines for your project, not confirmation that the lesson's snippets were executed in the current environment.

## 16. Self-Check

1. Does `INSERT` returning 1 prove the record has committed?
2. Why might a successful order creation still have to roll back when inventory reservation returns 0?
3. Does try-with-resources automatically call `commit` when the block body finishes cleanly?
4. How do batch flush and commit differ?
5. Is an ID assigned onto an object still proof of existence after rollback?
6. When commit throws an exception due to connection loss, is it always safe to retry the creation operation?
7. In Spring, does reaching the end of a `@Transactional` method body always mean the final transaction commit occurred?

**Answer Hints:**

1. No. It reflects the statement's outcome in the corresponding execution context; commit is a separate checkpoint.
2. Business rules require both changes to be atomic in the same transaction, so the order must not remain if stock is insufficient.
3. No. It closes resources; commit decisions must be managed explicitly.
4. Flush drives queued statements to the execution stage; commit finalizes the transaction.
5. No. The Java object can retain the ID even though the record was rolled back.
6. No. It may have committed before the response was lost; identify operations and handle indeterminate outcomes.
7. No. Commit depends on interceptors and actual boundaries, especially when participating in an outer transaction.

A write operation is evaluated properly only when you can point to **which statement executed, which statements share a transaction, who confirmed commit, and where the outcome was verified**. Making this distinction prevents premature success reporting and keeps CRUD behavior consistent when errors strike.