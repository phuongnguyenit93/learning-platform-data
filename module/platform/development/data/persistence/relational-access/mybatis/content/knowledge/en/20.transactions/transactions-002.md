# Impact of auto-commit on consecutive statements

Two statements called consecutively in the same Java method do not necessarily belong to the same transaction. If the connection has auto-commit enabled, the first statement may already be committed before the second statement begins. When the second statement fails, a rollback cannot undo changes that were committed earlier.

With MyBatis, choose transaction boundaries based on the business unit of work, keep statements on the same appropriate session/transaction, and commit only when all work requiring atomicity is complete.

## 1. An example requiring two changes to succeed together

To place an order, the application performs:

1. Decrease the product's inventory stock.
2. Insert an order record.

Suppose initial stock is 10 and the ordered quantity is 3. The business requirement is one of two outcomes:

```text
Success:
    Stock remaining is 7 and a new order exists.

Failure:
    No new order exists and stock remains 10.
```

The state "stock is 7 but the new order was not created" is partial work that a transaction must prevent.

The example assumes `inventory` and `purchase_order` reside in the same database, use a storage engine supporting transactions, and the corresponding DML statements participate in the same transaction.

## 2. Auto-commit true splits the sequence into separate boundaries

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(true)) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    mapper.decreaseStock(productId, quantity);
    mapper.insertOrder(orderId, productId, quantity);
}
```

A possible execution schedule is:

```text
S1: Decrease stock from 10 to 7
    -> Auto-committed

S2: Insert order
    -> Error, such as duplicate order ID
```

After the error in S2, the change from S1 is already confirmed. Calling `session.rollback()` afterward does not restore stock from 7 back to 10.

Auto-commit operates per JDBC statement and at the moment a statement completes according to driver behavior. It does not understand that two mapper calls belong to one business operation requiring atomicity.

Nor is there a "combined commit" at the end to retroactively merge already-committed statements into one transaction. Calling `session.commit()` once after both calls does not change the commit timeline that already occurred.

## 3. Auto-commit false keeps uncommitted changes inside the transaction

```text
S1: Decrease stock from 10 to 7
    -> Uncommitted

S2: Insert order
    -> If successful: commit the entire transaction
    -> If failed: roll back uncommitted work
```

Comparison when S2 fails:

| Mode | State of S1 when S2 fails | Outcome after error handling |
| --- | --- | --- |
| Auto-commit true | S1 already committed | Stock decreased, no new order |
| Auto-commit false, proper rollback | S1 uncommitted | Stock restored, no new order |
| Auto-commit false but commits after swallowing error | Depends on transaction state and DBMS | Does not guarantee business requirement |

Turning off auto-commit is a prerequisite for controlling multiple statements in a manual JDBC transaction, but it is not sufficient on its own. You must also keep the right connection/session, avoid committing mid-way, and handle errors according to a clear policy.

## 4. Mapper for the order placement operation

```java
package example.persistence;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface OrderMapper {

    @Update("UPDATE inventory "
            + "SET available_quantity = available_quantity - #{quantity} "
            + "WHERE product_id = #{productId} "
            + "AND available_quantity >= #{quantity}")
    int decreaseStock(
            @Param("productId") long productId,
            @Param("quantity") int quantity);

    @Insert("INSERT INTO purchase_order "
            + "(id, product_id, quantity, status) "
            + "VALUES (#{orderId}, #{productId}, #{quantity}, 'CREATED')")
    int insertOrder(
            @Param("orderId") long orderId,
            @Param("productId") long productId,
            @Param("quantity") int quantity);
}
```

The example uses an application-provided order ID so as not to mix generated-key mechanics into the transaction topic.

The stock condition sits inside the same decrement statement. If stock is insufficient or the product does not exist, the statement does not update the expected row. There is no need to read stock into Java and write back an absolute value without concurrency control.

The atomicity of the stock-decrement statement does not replace the atomicity of the entire business operation. S1 with a valid condition can still be persisted alone if S2 runs under auto-commit mode.

## 5. Proper transaction management with direct MyBatis

The manual management examples assume `JdbcTransactionFactory` and a standard executor.

```java
package example.service;

import example.persistence.OrderMapper;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class OrderService {
    private final SqlSessionFactory factory;

    public OrderService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void placeOrder(long orderId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                OrderMapper mapper = session.getMapper(OrderMapper.class);

                int stockRows = mapper.decreaseStock(productId, quantity);
                if (stockRows != 1) {
                    throw new IllegalStateException(
                            "Product is missing or stock is insufficient");
                }

                int orderRows = mapper.insertOrder(orderId, productId, quantity);
                if (orderRows != 1) {
                    throw new IllegalStateException(
                            "Expected one inserted order, got " + orderRows);
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

The factory must be configured and `OrderMapper` registered. The session is opened once for the entire operation; the mapper from that session executes both statements; commit sits only after all results meet expectations.

`try-with-resources` closes the session whether it succeeds or fails. It does not mean auto-committing upon exiting the block. The commit/rollback decision is an explicit business logic choice.

The row-count checks in the example apply to regular execution. If switching to `ExecutorType.BATCH`, replace result inspection with the batch contract rather than keeping the assumption that every mapper call returns the final executed row count.

## 6. "Same session" and "same transaction" must be understood properly

A raw session can exist across multiple consecutive transactions:

```text
Open non-auto-commit session
    -> S1
    -> commit
    -> S2
    -> rollback
Close session
```

Rolling back after S2 does not undo S1 that already committed. Therefore, "same session" is not enough if there is a commit in the middle of a unit of work.

Conversely, two raw sessions opened separately from the same factory do not automatically participate in a shared JDBC transaction. If method A opens its own session to decrease stock and commits, while method B opens another session to create the order, an outer Java method calling A and B consecutively does not create atomicity.

In a direct MyBatis application, pass execution within the same session scope or organize a business layer that holds the session for the entire operation. In a Spring application, use managed mappers and service-level transactions according to integration configuration.

## 7. Catching an exception does not equal rollback

The following pattern loses the failure signal at the business boundary:

```java
try {
    mapper.insertOrder(orderId, productId, quantity);
} catch (RuntimeException exception) {
    logger.warn("Cannot insert order", exception);
}
session.commit();
```

If stock was decreased beforehand, merely logging and continuing to commit may persist partial work. Some DBMSs even mark a transaction in an aborted state after an SQL error and disallow continuing normally; behavior should not be assumed uniform across all systems.

Decide clearly: should this error fail the entire business operation? If yes, let the error reach the rollback boundary or roll back and report failure per contract.

A statement returning `0` rows can also be a business failure even without an SQLException. In the example, failing to decrease stock must prevent the order-creation step and lead to the appropriate transaction termination.

## 8. Do not toggle auto-commit mid-sequence to "fix" an error

Changing `Connection.setAutoCommit(...)` mid-unit-of-work is not a substitute for intentional commit/rollback. Under the JDBC contract, switching auto-commit mode during an active transaction commits the current transaction.

If MyBatis is managing the session and tracking its state, manually manipulating the connection in the middle can also cause actual settings to drift from the session-management flow's assumptions.

Choose the mode when opening the session or at the appropriate transaction-management mechanism. Do not wait until after S1 to turn off auto-commit expecting S1 to revert to an uncommitted state; at that point it is already too late.

## 9. Auto-commit does not replace isolation

Auto-commit determines transaction completion boundaries. Isolation determines which concurrent read phenomena are permitted within a transaction.

| Question | Related concept |
| --- | --- |
| Can S1 and S2 roll back together? | Transaction boundaries, auto-commit, and commit/rollback |
| Do two reads see changes committed by another transaction? | Isolation and database mechanisms |
| Is data being re-read from MyBatis memory? | Cache and query execution path |

Disabling auto-commit does not automatically guarantee that two `SELECT` calls always see the same snapshot. At a level like `READ_COMMITTED`, statements may see different commits depending on DBMS behavior.

Enabling a higher isolation level also does not merge two auto-committed statements into a single business unit. Both boundaries and consistency requirements must be addressed properly.

## 10. Batch separates execution time from mapper call time

With `ExecutorType.BATCH`, a mapper call may only enqueue the statement into the batch. An SQL error may surface at flush or commit rather than on the line calling the mapper.

```text
Call mapper multiple times
    -> Accumulate batch
    -> flushStatements(): execute batch
    -> commit(): confirm transaction when non-auto-commit
```

`flushStatements()` does not mean commit in a non-auto-commit transaction. It sends pending statements to JDBC; changes still require appropriate transaction completion.

Conversely, auto-commit true combined with batch provides no guarantee that all batch elements succeed together or roll back together. Drivers and databases have their own batch execution and error reporting behavior; do not take a single flush call as proof that the batch is atomic.

If a batch operation requires atomicity, place the entire phase of queueing statements, flushing, and committing within the error handling of an appropriate transaction. Read row counts from batch results per API rather than relying on the immediate return value of each mapper method.

## 11. When using Spring transaction management

In a MyBatis-Spring application, mappers are typically injected and the business boundary is placed at the service:

```java
@org.springframework.transaction.annotation.Transactional
public void placeOrder(long orderId, long productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    if (orderMapper.decreaseStock(productId, quantity) != 1) {
        throw new IllegalStateException("Stock is insufficient");
    }
    if (orderMapper.insertOrder(orderId, productId, quantity) != 1) {
        throw new IllegalStateException("Order was not inserted");
    }
}
```

This method assumes the mapper, transaction manager, and data source are properly integrated, and the call passes through an active transaction proxy. Do not manually open an extra `factory.openSession(true)` inside to execute part of the work, because it can detach that part from the managed transaction.

Spring's default rollback behavior distinguishes runtime exceptions from checked exceptions; if the business logic uses checked exceptions to signal failures requiring rollback, configure the appropriate rollback rules. Do not treat the presence of the annotation on the method as sufficient if errors are caught and converted into a normal return.

Standard Spring transactions are bound to thread context. Submitting mapper calls to another worker does not automatically include them in the running service's transaction.

## 12. Rollback has a limited scope

Rollback can only undo changes that are uncommitted and belong to the transaction scope managed by the database. It does not automatically undo:

- Statements already committed earlier via auto-commit or explicit commit.
- Independent transactions on another connection.
- Effects on external systems such as a completed network request.
- Operations with special DBMS transaction rules, such as certain DDL commands.

Therefore, do not rely on "having a rollback at the end" as a guarantee that all effects inside a method are reverted. For notifications or off-database effects requiring consistency, a dedicated coordination design is needed, such as persisting the intent in the same transaction and executing it through a reliable mechanism.

Tables or storage engines lacking full transaction support also do not gain atomicity merely by opening `SqlSession(false)`. The DML examples in this lesson assume proper transactional support from the data environment.

## 13. Commit-time failures and retry policies

There are cases where the connection drops right at commit time. The application may not receive confirmation, while the database side may have either committed or not committed. Not every returned error proves nothing was persisted.

For an operation like order creation, there should be an appropriate identifier or idempotency key to check and handle repeated requests. Do not automatically rerun a non-idempotent sequence without first determining the prior outcome.

Auto-commit true makes retry scenarios even harder: the previous attempt might have decreased stock without creating the order, and the next attempt decreases stock again before hitting a duplicate order ID or another error.

With an atomic transaction and a proper identification policy, the application has a solid basis to reconcile outcomes. Even so, retrying after concurrency or connection errors must be designed at the unit-of-work level, not simply rerunning an arbitrary SQL statement in the middle.

## 14. Testing the impact of auto-commit

An easily observable integration test can prepare stock of 10 and an existing order ID so that the subsequent insert violates a unique constraint.

| Scenario | Result to verify |
| --- | --- |
| Auto-commit true, decrease 3 then insert fails | Stock may already be 7; no new order created |
| Auto-commit false, same sequence and rollback | Stock stays 10; no new order |
| Auto-commit false, both statements succeed and commit | Stock is 7; exact new order exists |
| Out of stock, decrement returns 0 | No order created and business failure reported |
| Application exception after first statement | Uncommitted stock reduction is rolled back |

After the processing session ends, read the result using another session or connection to confirm persisted state. Do not inspect only Java objects or the local cache of the session that just operated.

If testing batch, trigger an error in one element and verify both the error timing and the data state after rollback. If testing Spring, go through the real service/proxy to confirm mapper calls participate together in the transaction.

## 15. Common design mistakes

| Practice | Consequence |
| --- | --- |
| Opening `openSession(true)` for a multi-step operation requiring atomicity | Steps can be persisted individually |
| Calling commit after each mapper call | Final rollback cannot undo already-committed parts |
| Each helper opens its own session and commits | Outer method has no shared transaction |
| Catching error and continuing to commit | May confirm partial work |
| Checking only SQLException, ignoring 0 rows | Misses business failures |
| Disabling auto-commit after the first statement | Does not bring an already-committed statement into a new transaction |
| Treating batch flush as commit | Confuses execution timing with confirmation boundary |
| Retrying the entire operation without an identification policy | May duplicate effects or create states hard to reconcile |

For consecutive statements, identify beforehand which parts must succeed together. Keep them in the same transaction boundary, choose the appropriate auto-commit setting, check both technical errors and business outcomes, and commit only at the completion point of that unit of work.