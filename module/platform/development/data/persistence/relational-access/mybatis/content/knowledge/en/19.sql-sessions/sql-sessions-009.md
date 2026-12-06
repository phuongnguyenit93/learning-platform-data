# Committing, Rolling Back, and Closing Sessions in the Right Scope

A write operation succeeding at the statement level does not mean the data has been committed. `commit` ends the transaction by accepting changes; `rollback` cancels uncommitted changes in that transaction; `close` ends session usage and releases resources according to the integration mechanism.

With plain MyBatis, the code that opens `SqlSession` is usually responsible for deciding commit/rollback and ensuring the session is closed. With MyBatis-Spring, the transaction manager together with `SqlSessionTemplate` owns these steps. What matters is identifying who manages the transaction and which statements belong to a unit of work.

## 1. Separate the three responsibilities before writing code

| Operation | Purpose | Should not be misunderstood as |
|---|---|---|
| `commit()` | Accepts changes of the transaction managed by the session | Closing the session or ensuring all external non-database actions also finish |
| `rollback()` | Cancels uncommitted changes in the current transaction | Undoing already committed transactions or resetting all Java objects |
| `close()` | Ends session lifecycle, closes associated resources | Automatically accepting the transaction because the code block threw no error |

Basic flow of a plain MyBatis unit of work:

```text
Open non-auto-commit session
    -> Obtain Mapper
    -> Execute all statements of the operation
    -> Check results
    -> Success: commit
    -> Failure/abort: rollback
    -> Always close session
```

Using the session API for commit/rollback is appropriate when MyBatis manages the corresponding JDBC transaction. If auto-commit is enabled or the transaction is managed by an external system, decision authority may reside elsewhere. See [Java API on transaction control](https://mybatis.org/mybatis-3/java-api.html#transaction-control-methods).

## 2. Auto-commit decides whether multiple statements can be grouped

Different ways of opening a session carry different meanings:

```java
SqlSession session = sqlSessionFactory.openSession(false);
```

```java
SqlSession session = sqlSessionFactory.openSession(true);
```

With standard JDBC transactions, `false` lets the application group multiple statements before deciding to commit. `true` uses auto-commit; a later rollback cannot undo statements already completed and committed under that mode.

Parameterless `openSession()` defaults to creating a non-auto-commit session in typical MyBatis configurations, but writing `false` explicitly in business examples helps readers see the intended boundary.

Do not turn on auto-commit "so you don't forget to commit" for multi-step operations requiring atomicity. That changes the transaction contract, not merely making code shorter.

The following examples assume the database, tables, and transaction manager support transactions as expected. A Java session cannot turn a non-rollback-capable resource into a transactional one.

## 3. Example: deducting inventory and creating a reservation must succeed together

Assume two tables:

```sql
CREATE TABLE inventory (
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL
);
```

The operation consists of:

1. Deducting inventory if sufficient quantity remains.
2. Creating a reservation record.
3. Accepting changes only when both steps succeed.

Inventory mapper:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface InventoryMapper {
    @Update({
        "UPDATE inventory",
        "SET available = available - #{quantity}",
        "WHERE tenant_id = #{tenantId}",
        "  AND sku = #{sku}",
        "  AND available >= #{quantity}"
    })
    int decrease(@Param("tenantId") long tenantId,
                 @Param("sku") String sku,
                 @Param("quantity") int quantity);
}
```

Reservation mapper:

```java
package com.example.stock;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    @Insert({
        "INSERT INTO reservation (id, tenant_id, sku, quantity)",
        "VALUES (#{id}, #{tenantId}, #{sku}, #{quantity})"
    })
    int insert(@Param("id") long id,
               @Param("tenantId") long tenantId,
               @Param("sku") String sku,
               @Param("quantity") int quantity);
}
```

Both Mappers must be registered in the same configuration/factory used for the operation. The example uses an application-supplied reservation ID and requires a positive quantity input.

## 4. Plain MyBatis pattern: one session, one commit decision

```java
package com.example.stock;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class ReservationService {
    private final SqlSessionFactory sqlSessionFactory;

    public ReservationService(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public void reserve(long reservationId, long tenantId,
                        String sku, int quantity) {
        if (reservationId <= 0 || tenantId <= 0
                || sku == null || sku.trim().isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }

        try (SqlSession session =
                     sqlSessionFactory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                InventoryMapper inventory = session.getMapper(InventoryMapper.class);
                ReservationMapper reservations =
                        session.getMapper(ReservationMapper.class);

                int changed = inventory.decrease(tenantId, sku, quantity);
                if (changed != 1) {
                    throw new IllegalStateException("Insufficient inventory or SKU does not exist");
                }

                int inserted = reservations.insert(
                        reservationId, tenantId, sku, quantity);
                if (inserted != 1) {
                    throw new IllegalStateException("Could not create reservation");
                }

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
    }
}
```

This pattern clearly demonstrates:

- Both Mappers are obtained from the same session.
- `SIMPLE` is used to check row counts immediately under normal execution.
- Commit runs after all required statements and checks succeed.
- On error, rollback is attempted while preserving the original error if rollback also fails.
- `try-with-resources` guarantees the session closes on both success and failure branches.

In the example, if inserting the reservation violates the primary key after inventory was deducted, rollback must restore inventory to its pre-operation state. Do not catch the insert error and treat the inventory deduction as validly completed.

Do not catch exceptions only to turn every failure into a success value. If translating infrastructure errors into domain errors, preserve the rollback decision along with the appropriate cause.

## 5. Why does step-by-step committing break atomicity?

The following pattern splits the operation into two independently persisted parts:

```java
inventory.decrease(tenantId, sku, quantity);
session.commit();

reservations.insert(reservationId, tenantId, sku, quantity);
session.commit();
```

If the second step fails, a later rollback cannot undo the inventory deduction already committed in the first step. The session is still the same Java object, but the prior transaction has ended.

Similarly, if each repository opens its own session and commits separately, calling them consecutively inside a service does not automatically form a shared transaction:

```text
Inventory repository -> session A -> commit
Reservation repository -> session B -> error
```

The boundary should sit at the layer with full knowledge of the operation, typically the service. If processing a large import in chunks and accepting each chunk as a separate transaction, design that contract explicitly; do not describe the whole import as "all or nothing."

## 6. Close is mandatory, but does not replace commit

This pattern does not accept the transaction merely because the code block finishes:

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    session.getMapper(ReservationMapper.class)
            .insert(900L, 10L, "SKU-A", 2);
    // Missing commit for the branch considered successful.
}
```

In a MyBatis-managed JDBC model, closing a session with uncommitted changes typically leads to rollback per transaction state. Do not rely on `close` to automatically save changes.

MyBatis has a mechanism to roll back when a session ends with uncommitted work. Writing an explicit rollback when an operation is known to fail still clarifies intent and handles errors in the current scope. What must be guaranteed on every branch is that the session is closed.

With a connection pool, closing the session/connection per contract normally returns the resource to the pool, without necessarily closing the physical connection to the database. Even so, it remains the boundary ending the current code's right to use the resource.

Do not return a raw Mapper or an unconsumed `Cursor` out of a closed session block. Fully loaded data objects can live longer; proxies or data streams still depending on the session must be managed differently.

## 7. Rollback only affects the uncommitted transaction

Rollback does not automatically undo:

- Previously committed transactions.
- An HTTP call, email, or file already written outside the database.
- Java fields that already received generated keys or were modified in memory by the application.
- Changes on another datasource not participating in the same managed transaction.

For example, `@SelectKey` or generated keys assigned `row.id`, and then the operation rolls back. The record may not be committed, yet `row.id` in Java still remains. Do not use a non-null id field as proof of successful creation.

If an event must only be published after data has been accepted, design a post-commit boundary or a suitable mechanism such as an outbox per application requirements. Do not treat a database transaction as an undo tool for all side effects.

An error when calling commit—especially a connection error—does not always tell the application for certain whether the database accepted the commit or not. Do not blindly retry the whole write operation ignoring the possibility that the previous attempt completed. Establish request identification and reconciliation policies if the use case risks duplicates.

## 8. When are commit(true) and rollback(true) used?

The API has the variants:

```java
session.commit();
session.commit(true);
session.rollback();
session.rollback(true);
```

MyBatis tracks whether a session has modifications through operations such as `insert`, `update`, `delete`, or statements with matching data-modification attributes. The `force` parameter relates to requesting transaction processing even when the tracking mechanism has not detected a standard change.

For example, if code executes JDBC directly via the session's connection, MyBatis might not track the write the same way as through a Mapper. In that case, understand transaction state and the appropriate force variant. However, direct access can also bypass caches or mapping rules; prefer performing writes through the Mapper contract unless there is a special need.

`force=true` does not mean:

- Bypassing an external transaction manager.
- Rolling back auto-committed statements.
- Merging independent sessions into one shared transaction.
- Ignoring data constraint errors.

Do not add `true` everywhere "to be safer." First determine whether the session is auto-commit, who owns the transaction, and whether MyBatis properly tracks the write operations.

## 9. Batch flush does not mean commit

With `ExecutorType.BATCH`, write operations are queued before being sent for execution. You can flush explicitly:

```java
List<BatchResult> results = session.flushStatements();
```

Flushing processes queued batch statements and provides results for inspection. It is not an independent transaction acceptance boundary like commit in a non-auto-commit model.

```text
Queue write commands
    -> flush: database executes the corresponding commands
    -> inspect results
    -> commit: accept transaction
```

A batch error can surface at flush time, when a query triggers batch execution, or when commit processes remaining work. Therefore, error handling scope must cover all of these steps, not just individual Mapper calls when queuing.

After flush, if the transaction is still uncommitted and the resource supports rollback, changes remain within the scope that can be canceled. Checking batch outcomes should rely on batch results and driver behavior; do not apply immediate Mapper row counts directly as with the `SIMPLE` executor.

## 10. With Spring Boot, let the transaction manager own the transaction

When using Mappers managed by MyBatis-Spring, services do not manually call commit/rollback/close on the framework's session.

Example assuming the application has configured Mappers, datasource, and transaction manager properly:

```java
package com.example.stock;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringReservationService {
    private final InventoryMapper inventory;
    private final ReservationMapper reservations;

    public SpringReservationService(InventoryMapper inventory,
                                    ReservationMapper reservations) {
        this.inventory = inventory;
        this.reservations = reservations;
    }

    @Transactional
    public void reserve(long reservationId, long tenantId,
                        String sku, int quantity) {
        if (reservationId <= 0 || tenantId <= 0
                || sku == null || sku.trim().isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
        if (inventory.decrease(tenantId, sku, quantity) != 1) {
            throw new IllegalStateException("Could not deduct inventory");
        }
        if (reservations.insert(reservationId, tenantId, sku, quantity) != 1) {
            throw new IllegalStateException("Could not create reservation");
        }
    }
}
```

The example assumes calls go through Spring's transaction proxy and Mappers use an executor matching the row-count contract shown. The transaction manager must manage the same datasource that the factory uses.

If the method joins an outer transaction, commit may only happen when the outer transaction completes, not necessarily right when this method returns.

MyBatis-Spring forbids manually calling `commit`, `rollback`, or `close` on a Spring-managed session; those calls can throw `UnsupportedOperationException`. Outside a Spring transaction, data calls through this integration are auto-committed according to its mechanism, so two consecutive Mapper calls do not automatically guarantee atomicity. See [MyBatis-Spring transaction documentation](https://mybatis.org/spring/transactions.html).

## 11. Swallowed errors can alter the rollback decision

In Spring's declarative model, rollback rules depend on exceptions and configuration. The normal default rolls back on `RuntimeException` and `Error`; checked exceptions need appropriate rules if they must also cancel the transaction.

The following example easily defeats rollback intent:

```java
@Transactional
public void reserve(...) {
    try {
        // Write data.
    } catch (RuntimeException e) {
        // Log only and return normally.
    }
}
```

Without a rollback-marking mechanism and with the error not propagated, the transaction interceptor may consider the method completed normally. Some infrastructure errors may already have marked the transaction rollback-only, producing a different final symptom; do not rely on that coincidence.

Choose an explicit policy: propagate the appropriate exception outward, configure rollback for necessary business exceptions, or mark rollback-only via the transaction mechanism if catching is truly required. Details are described in [Spring's rollback documentation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

Do not manually open a raw session inside a `@Transactional` method and assume it shares the same transaction with injected Mappers. Resource management ownership must stay consistent from start to finish.

## 12. Keep session and transaction scope just right for the operation

A reasonable scope usually consists of statements that must succeed or be canceled together. Do not open a transaction before a long user-wait operation or keep a session in a singleton across multiple requests.

Prolonged sessions can hold resources and local cache state longer than necessary. Commit/rollback and close also affect the session's cache; however, clearing cache is not equivalent to commit or rollback.

With multiple threads, do not share a raw session to try to keep one transaction. Thread-bound transactions in Spring do not normally propagate automatically to an async task. Other tasks need their own boundaries and resources, or a coordination architecture explicitly designed for that requirement.

With multiple datasources, a single local transaction manager does not automatically provide atomicity across all data sources. Precisely define resource scope and an appropriate solution rather than merely placing multiple Mappers inside one service method.

## 13. Verify commit, rollback, and close using an independent connection

A test that only re-reads within the same writing session has not proved the data was committed. That session can see uncommitted changes or return data from its local cache.

Verify using another session/connection after the transaction boundary finishes. At the same time, avoid letting an outer test-framework transaction shift commit timing unnoticed.

| Scenario | Result to observe |
|---|---|
| Deduct inventory and create reservation succeed | After commit, another connection sees both changes |
| Reservation insert fails after inventory deduction | No committed inventory change remains from that attempt |
| Insufficient inventory | No reservation is created |
| Exit write branch successfully but forget commit in a plain fixture | Do not treat close as a save operation |
| Rollback after a generated key was assigned | Database and Java object state are understood separately |
| Batch flush succeeds but operation rolls back | Do not confuse flush with commit |
| Error during rollback or close | Original error info is preserved and resources are not leaked |
| Spring service without a shared transaction | Independent calls are exposed as non-atomic |
| Spring transaction with checked exception needing rollback | Rollback rule is configured and verified properly |

Mocking a Mapper cannot verify atomicity between two statements or that connections return to the pool. These cases must run with suitable session, transaction manager, and database configuration.

The rule to uphold is one commit decision for a clearly defined unit of work, rollback when that unit is not accepted, and always closing resources you opened. With Spring, hand decision authority to the transaction manager and use Mappers under the same management model so data operations maintain consistent behavior.