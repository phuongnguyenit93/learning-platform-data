# Separating Thread Safety from Transaction Correctness

A data access component can be thread-safe for concurrent calls while business logic still breaks when two transactions update the same data. Conversely, an SQL statement with proper conflict protection does not make a `SqlSession` shared across threads safe.

In MyBatis, two questions must be addressed separately: how Java objects are shared, and how the database protects business conditions across transactions. Simply adding `@Transactional`, switching a collection to a concurrent implementation, or using a shared mapper proxy is not enough to answer both.

## 1. Two distinct scopes of correctness

| Scope | Question | Example failure |
|---|---|---|
| Thread safety of Java objects | Can multiple threads corrupt or mix the state of the same object? | Sharing `DefaultSqlSession`, overwriting temporary fields in a singleton service |
| Correctness across transactions | Do concurrent operations preserve data invariants? | Two transactions jointly reserving more stock than is available |

You can visualize this as:

```text
Multiple threads
    |
    v
Java infrastructure safe for concurrent calls
    |
    v
Multiple independent sessions/transactions
    |
    v
Reading and updating the same data concurrently
    |
    v
Still requires appropriate SQL, locks, versions, and isolation levels
```

Safety at the upper layer does not automatically serialize transactions at the lower layer according to business logic.

## 2. How can MyBatis objects be shared?

| Component | Standard usage |
|---|---|
| `SqlSessionFactory` | Built at startup and reused to create sessions; do not arbitrarily alter configuration while multiple threads are using it |
| `DefaultSqlSession`/plain MyBatis session | Do not share across multiple threads; keep within an appropriate unit-of-work scope |
| Mapper obtained from a plain MyBatis session | Bound to that session; cannot be separated from the session's lifecycle/thread-safety rules |
| MyBatis-Spring `SqlSessionTemplate` | Designed for sharing, coordinating sessions per Spring context |
| Mapper proxy via Spring integration | Can be injected into shared services normally; actual sessions are coordinated by the infrastructure |
| Returned Beans/DTOs | Not automatically immutable or safe for concurrent mutation by multiple threads |

Importantly, the `SqlSession` interface type alone does not convey all characteristics. `DefaultSqlSession` and `SqlSessionTemplate` share the session API but have different usage models.

Do not open a session at startup, obtain a mapper from it, and place that mapper in a singleton for all requests. That mapper remains bound to the plain session being shared.

## 3. Thread-safety bugs in Java

### 3.1. Sharing a plain session

Incorrect scope usage example:

```java
SqlSession sharedSession = sqlSessionFactory.openSession();
InventoryMapper sharedMapper = sharedSession.getMapper(InventoryMapper.class);

// Multiple tasks use sharedMapper/sharedSession concurrently.
```

Concurrent calls can interfere with the single session's executor, local cache, statements, and transaction. Do not treat a session as a thread-safe coordinator merely because it connects to a database that has locks.

With plain MyBatis, each thread/task needs its own session and is responsible for commit, rollback, and close. With Spring, inject mappers managed via `SqlSessionTemplate` to use the right infrastructure instead of holding onto a shared session manually.

### 3.2. Temporary fields in a singleton service

Even when the mapper uses the template properly, a service can still introduce a race in Java:

```java
@Service
public class UnsafeInventoryService {
    private int nextAvailableQuantity;

    public void change(...) {
        nextAvailableQuantity = calculate(...);
        // Another thread can overwrite this field.
        mapper.writeQuantity(..., nextAvailableQuantity);
    }
}
```

Moving per-call data into a local variable removes an unnecessary source of sharing:

```java
int nextAvailableQuantity = calculate(...);
mapper.writeQuantity(..., nextAvailableQuantity);
```

However, this change only fixes Java state. If `calculate` relies on a quantity read from the database and written back afterward, a race across transactions can still remain.

## 4. A stateless service can still lose updates

Suppose initial stock is 10. Two transactions both want to reserve 6 items.

Unsafe processing flow:

```java
int available = inventoryMapper.findAvailable(skuId);
if (available < quantity) {
    throw new InsufficientStockException();
}
int remaining = available - quantity;
inventoryMapper.writeQuantity(skuId, remaining);
reservationMapper.insert(...);
```

The write SQL uses a value computed in Java:

```sql
UPDATE inventory
SET available_quantity = #{remaining}
WHERE sku_id = #{skuId};
```

The timeline can unfold as:

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Reads available = 10 | |
| 2 | | Reads available = 10 |
| 3 | Computes remaining = 4 | Computes remaining = 4 |
| 4 | Writes 4 and reservation record for 6, commits | |
| 5 | | Writes 4 and reservation record for 6, commits |

In the end, two records reserved a total of 12, yet available stock is 4. Both `UPDATE` statements may have affected exactly one row.

Database write locks may serialize when the two update statements execute, but the second statement still writes the number 4 computed from stale data. Waiting for a lock does not automatically rerun the entire Java logic.

This is a cross-transaction business bug, even though each thread has its own session and the service has no mutable fields.

## 5. @Transactional solves atomicity for a group of operations

Placing both mappers in the same transaction ensures:

```text
Stock reduction succeeds + reservation insert succeeds -> commit together
Reservation insert fails                             -> roll back stock reduction
```

But it does not by default turn every `SELECT -> check -> UPDATE` sequence into a serialized algorithm. Isolation level and SQL still determine what two transactions can concurrently observe or change.

There are three distinct questions:

1. Do the steps of a business operation commit/roll back together?
2. Do two concurrent operations preserve invariants?
3. Are Java objects used within their proper thread scope?

A transaction annotation primarily declares the boundary for the first question; it must work together with other mechanisms to answer the remaining ones.

## 6. Conditional update for single-row invariants

For inventory, you can put both the subtraction and the sufficiency check into the same statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId}
  AND available_quantity >= #{quantity};
```

When the statement affects one row, the condition was satisfied under the database's update/concurrency mechanism. Another transaction cannot directly overwrite it with a quantity read earlier.

Illustrative schema:

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CHECK (available_quantity >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id VARCHAR(64) PRIMARY KEY,
    sku_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CHECK (quantity > 0),
    FOREIGN KEY (sku_id) REFERENCES inventory(sku_id)
);
```

Mapper:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseIfEnough(@Param("skuId") long skuId,
                         @Param("quantity") int quantity);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.InventoryMapper">
    <update id="decreaseIfEnough">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`ReservationMapper.insert` needs a mapped statement that inserts the reservation record with the corresponding parameters.

Service:

```java
@Service
public class InventoryReservationService {
    private final InventoryMapper inventoryMapper;
    private final ReservationMapper reservationMapper;

    public InventoryReservationService(
            InventoryMapper inventoryMapper,
            ReservationMapper reservationMapper) {
        this.inventoryMapper = inventoryMapper;
        this.reservationMapper = reservationMapper;
    }

    @Transactional
    public void reserve(String reservationId, long skuId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        int affectedRows = inventoryMapper.decreaseIfEnough(skuId, quantity);
        if (affectedRows != 1) {
            throw new InsufficientStockException();
        }

        int insertedRows = reservationMapper.insert(
                reservationId, skuId, quantity);
        if (insertedRows != 1) {
            throw new IllegalStateException("Failed to record stock reservation");
        }
    }
}
```

`InsufficientStockException` in the example is a runtime exception. The 0-row case can happen because the SKU does not exist or stock is insufficient; the API can distinguish these further if business rules require it, but it must never ignore a failed update.

The example assumes the mapper uses a standard executor such as `SIMPLE`, the database has proper transactions, and both mappers share the same datasource/transaction. With `BATCH`, results and flush timing must be handled separately rather than mechanically checking immediate row counts.

A single-row condition does not automatically protect multi-row invariants, such as an aggregate limit across multiple SKUs. The invariant's scope must match the chosen mechanism.

## 7. Optimistic locking for version-based updates

If business logic needs to read data and then compute complex changes, a version column can be used:

```sql
UPDATE inventory
SET available_quantity = #{newQuantity},
    version = version + 1
WHERE sku_id = #{skuId}
  AND version = #{expectedVersion};
```

If another transaction has already changed the version, the statement affects 0 rows. Code must treat that as a conflict rather than reporting a successful update.

MyBatis does not automatically append a version condition to every statement merely because the model has a `version` field. The SQL, version parameter, and row-count handling must be declared explicitly or implemented by a verified custom component.

When retrying, you must re-read the state, re-check conditions, and recompute changes in an appropriate attempt. Resubmitting the exact same values computed from the old version does not resolve conflicts on its own.

Optimistic locking can fit well when contention is infrequent and the business accepts rejection or retries. It does not replace atomicity between the stock update and the reservation record if both must commit together.

## 8. Pessimistic locking when locking is needed before deciding

Another option is a locking read within the same transaction:

```sql
SELECT available_quantity
FROM inventory
WHERE sku_id = #{skuId}
FOR UPDATE;
```

Then check and write while the lock is held per the DBMS mechanism. For this approach to be meaningful:

- The locking read must actually hit the database.
- Both the read and write statements must be in an appropriate transaction using the same datasource/session.
- The lock must remain held until the protected work completes.
- Acquisition order for multiple locks must be consistent to reduce deadlocks.

A result served from a cache does not acquire a database lock. Locking queries must be configured so they are not replaced by second-level cache; you must also evaluate the local cache and call path to ensure the locking SQL executes when needed. `useCache=false` only controls the second-level cache and is not a command to disable all caches.

Do not hold locks while waiting on users or slow external services. Pessimistic locking turns contention into waiting and deadlock risk, and requires an appropriate time budget.

## 9. Database constraints remain necessary

Another race condition is:

```text
A: checks that request ID does not exist yet
B: checks that request ID does not exist yet
A: inserts ID
B: inserts the same ID
```

A pre-check in Java does not replace a unique constraint in the database. Primary keys or unique constraints are what enforce uniqueness across concurrent writers.

Similarly, `CHECK`, foreign keys, and appropriate constraints help protect data domains. However, a `CHECK (available_quantity >= 0)` constraint would not have caught the earlier overwrite-with-4 bug: 4 is still non-negative even though total reservations are wrong.

Use constraints as the right kind of safeguard, combined with SQL and transactions to protect broader business relationships.

## 10. synchronized and ConcurrentHashMap do not replace transaction locks

`synchronized` can coordinate threads accessing the same object within a single JVM. It does not cover another application instance or a task writing directly to the database.

It also does not bind a Java lock's scope to the actual commit time. With transaction proxies, you need to understand which code runs before or after the Java lock is released; merely adding the keyword to a method does not keep the lock held until the transaction finishes.

`ConcurrentHashMap` protects operations according to the map's contract. It does not make a sequence of database reads and multi-table updates atomic.

Java synchronization mechanisms can be used for internal application state, but invariants of data shared across processes generally must be protected where all writers are bound to comply.

## 11. Transactions do not automatically carry over to new threads

In Spring's standard JDBC model, the current transaction is bound to the thread's execution context. Spawning tasks via an executor or `CompletableFuture` does not automatically enroll those tasks in the caller's transaction.

```text
Thread A: @Transactional
    |
    +-- dispatches task to Thread B
            |
            +-- calls mapper

Do not assume A and B share the same JDBC transaction.
```

If a task needs its own transaction, call a transactional bean from the thread executing the task. It then gets its own transaction and does not automatically commit or roll back together with the submitting thread.

Do not pass a session or a mapper obtained from a plain session to another task to try to share a transaction. That misuses both the threading and resource models.

`SqlSessionTemplate` allows multiple threads to call the infrastructure properly; it does not merge separate threads' transactions into a single transaction.

## 12. Mutable results and caches are another sharing boundary

A bean with setters returned by MyBatis is not automatically safe if placed into shared memory and modified by multiple threads. A concurrent cache or list only protects certain operations on the container structure, not every field of its elements.

Within the same session, the local cache can return the same object instance for matching queries. With a second-level cache configured with `readOnly=true`, usage also requires treating the object as immutable to avoid propagating reference mutations.

Even when a cache is structurally thread-safe, cached data can still be stale relative to the database. Disabling the cache can eliminate a source of stale reads, but it does not serialize two concurrent transactions running `SELECT -> UPDATE`.

When using optimistic locking, a stale version read from a cache must result in a 0-row update and be handled as a conflict rather than dropping the version condition to let the update "go through."

## 13. Concurrency errors and retries

Deadlocks, lock-wait timeouts, or serialization failures can result from competing transactions. The system needs handling rules appropriate to the error type and retryability.

A proper retry usually requires:

- Ending the failed transaction and starting the next attempt with a valid context.
- Re-reading the necessary data.
- Enforcing an appropriate attempt limit and backoff policy.
- Keeping external side effects and repeated requests compliant with an idempotency contract.

Do not retry indefinitely inside a transaction already marked rollback-only. Also do not automatically replay an entire business flow if each attempt could send another email or call an API with unguarded side effects.

## 14. Tests must create real concurrent transactions

A sequential test does not detect races. A multi-threaded test that shares a single plain session is testing a different misconfiguration, not valid multi-transaction behavior.

For the inventory example:

1. Prepare a SKU with an available quantity of 10.
2. Have two tasks call the service to reserve 6, each with its own transaction.
3. Use a test synchronization mechanism to create controlled contention.
4. Wait for both tasks to finish, including commit/rollback.
5. Read the state using an independent context.

With the conditional update algorithm, the expectation is one success and one rejection/failure handled per contract, leaving 4 in stock and a total successful reserved quantity of 6.

Do not check only for "no exceptions" or `available_quantity >= 0`. You must verify the invariant between stock data and business records.

### 14.1. Place barriers in the right spots

To reproduce a read-then-write bug, a test can coordinate both transactions to read the initial value before allowing writes. Do not rely on a random `sleep`.

With locking or atomic update algorithms, do not place a barrier forcing both to complete the lock-holding operation before continuing: the second task may be waiting on the first task's lock, causing a deadlock created by the test itself.

Bound wait times and ensure executors/resources are cleaned up afterward so a failing test does not hang indefinitely.

### 14.2. Mind Spring Test transactions

A test transaction on the main thread does not automatically propagate to workers. Uncommitted fixture data on the main thread may not be visible to workers.

Prepare data and transaction boundaries explicitly, invoke the service via the Spring proxy in each worker, and read to verify after worker transactions have completed. Do not conclude concurrency is correct just because an overarching test always rolls back at the end.

## 15. Verification matrix for both kinds of safety

| Check | Which scope does it belong to? | What to observe |
|---|---|---|
| Multiple threads calling a Spring mapper | Infrastructure usage safety | No unintended sharing of plain sessions |
| Service keeps no request data in fields | Java safety | No values mixed across calls |
| Two transactions decrement the same stock | Database invariant | Does not exceed available stock and handles row counts properly |
| Two transactions update the same version | Business conflict | One side receives a conflict and handles it explicitly |
| Later write step fails | Transaction atomicity | Earlier write step is rolled back |
| Two application instances | System-wide protection scope | Does not rely on a local Java lock |
| Contention on unique constraint | Data constraint | Only one unique value is stored; errors are handled |
| Retry after concurrency failure | Lifecycle and business logic | New attempt is valid without unintended duplicate side effects |

Load and performance measurements also need to be separated from correctness. A mechanism may preserve data integrity while waiting too long on locks; in that case, optimize queries, operation ordering, or contention granularity rather than removing safeguards to make benchmarks faster.

## 16. How to think when designing a concurrent operation

First, state clearly the invariant to preserve, such as "total successfully reserved quantity never exceeds available supply." Then identify all write paths, involved rows, and commit/rollback boundaries.

At the Java layer, keep sessions and mutable data within their proper scopes; use Spring templates/mappers according to their contract. At the data layer, choose appropriate conditional updates, versions, locks, and constraints, then verify using genuinely concurrent transactions.

Both layers complement each other. Thread-safe infrastructure prevents calls from corrupting Java state; sound SQL and transaction design ensure valid calls preserve data correctness when executed concurrently.
