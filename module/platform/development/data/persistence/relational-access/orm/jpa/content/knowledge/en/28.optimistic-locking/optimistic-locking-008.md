# Handling OptimisticLockException and Transaction State in JPA

In **Jakarta Persistence (JPA)**, optimistic locking helps detect when an entity has been modified by another transaction since the application read it. The most common mechanism is marking a property with `@Version` and letting the JPA provider verify the version when synchronizing changes to the database.

When two transactions concurrently update data based on a stale version, one transaction may receive **`OptimisticLockException`**. What matters is not only recognizing the exception but also **handling the transaction state** after the error:

> **OptimisticLockException marks the associated transaction as rollback-only. Do not catch the error and try to continue writing or committing that same transaction. Roll back, close the failed persistence context, and retry the entire business operation in a new transaction only when the business logic genuinely allows it.**

The error does not necessarily appear as soon as a setter is called. The JPA provider may detect it at `merge()`, `lock()`, `flush()`, or `commit()`; at commit time, the exception may be wrapped by `RollbackException` or a framework exception.

This lesson focuses on: the meaning of `@Version`, lost-update detection, rollback-only state, `EntityManager` lifecycle, Java SE and Spring code for rollback/retry, conflicts from stale HTTP forms, interaction with bulk updates, side effects, alternative strategies, and testing two concurrent transactions.

## 1. Why Is Optimistic Locking Needed?

Suppose an inventory system has a record:

| Property | Initial Value |
| --- | ---: |
| `id` | 101 |
| `available` | 10 |
| `reserved` | 0 |
| `version` | 7 |

Two people reserve stock concurrently:

- Transaction A wants to reserve 4 units.
- Transaction B wants to reserve 3 units.

Without version checking:

```text
A: reads available=10
B: reads available=10
A: computes available=6
B: computes available=7
A: UPDATE available=6
B: UPDATE available=7
A/B: commit
```

The final result could be 7 instead of 3. One reservation risks being overwritten: a **lost update**.

When the entity has `@Version`, an illustrative SQL UPDATE is:

```sql
UPDATE inventory_items
SET available = 6,
    reserved = 4,
    version = 8
WHERE id = 101
  AND version = 7;
```

If A updates successfully, the new version is 8. B still holds a snapshot with version 7, so its corresponding UPDATE may affect zero rows:

```sql
UPDATE inventory_items
SET available = 7,
    reserved = 3,
    version = 8
WHERE id = 101
  AND version = 7;
```

The provider recognizes that the row/version no longer matches and reports an optimistic conflict. Transaction B must roll back. If business rules allow retrying, B must reload `available=6, version=8` and **re-check sufficient stock** before reserving another 3 units.

### 1.1. Timeline with Optimistic Locking

```text
Time            Transaction A                  Transaction B
-----------     -------------------------      -------------------------
t1              BEGIN
t2                                                BEGIN
t3              SELECT Item#101 v=7
t4                                                SELECT Item#101 v=7
t5              reserve(4) -> available=6
t6                                                reserve(3) -> available=7
t7              UPDATE ... WHERE version=7
t8              COMMIT -> version=8
t9                                                UPDATE ... WHERE version=7
t10                                               0 rows / stale version
t11                                               OptimisticLockException
t12                                               ROLLBACK
```

The winning/losing order can be reversed. The rule to preserve is **never allowing both to commit changes based on the same stale snapshot without detection**.

### 1.2. Optimistic Locking Differs from Pessimistic Locking

- **Optimistic locking:** primarily checks version freshness without holding a long-lived write lock in advance just waiting to edit.
- **Pessimistic locking:** asks the DBMS to acquire an appropriate lock, such as `PESSIMISTIC_WRITE`, to control contention before or during the operation.

Optimistic does not mean the DBMS acquires no locks at all: when executing SQL UPDATE, the database still uses write and locking mechanisms appropriate for its isolation level.

## 2. Mapping @Version in an Entity

A Java example using the `jakarta.persistence` namespace:

```java
package com.example.inventory;

import jakarta.persistence.*;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private int available;

    @Column(nullable = false)
    private int reserved;

    @Version
    @Column(nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public Long getId() {
        return id;
    }

    public int getAvailable() {
        return available;
    }

    public int getReserved() {
        return reserved;
    }

    public Long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        if (available < quantity) {
            throw new InsufficientStockException(
                "Not enough available stock"
            );
        }

        available -= quantity;
        reserved += quantity;
    }

    public static final class InsufficientStockException
            extends RuntimeException {

        public InsufficientStockException(String message) {
            super(message);
        }
    }
}
```

In this example:

- `id` is the entity identifier.
- `available` and `reserved` are business data.
- `version` is the version property managed by the provider.
- `reserve()` checks invariants at the moment the entity is used and mutates managed state.

**Do not manually write `item.setVersion(item.getVersion()+1)` inside a business method.** For a managed entity, checking and changing the version is the JPA provider's responsibility via `@Version`.

### 2.1. Illustrative DDL

PostgreSQL example:

```sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL,
    reserved INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_available_nonnegative
        CHECK (available >= 0),
    CONSTRAINT ck_reserved_nonnegative
        CHECK (reserved >= 0)
);
```

The `version` column is numeric; the Java type in the example is `Long`. Version initialization and exact SQL during persist/update depend on the provider and mapping.

### 2.2. Version-Checking SQL Is Not a Mandatory Template

A provider may generate SQL of the form:

```sql
UPDATE inventory_items
SET available = ?,
    reserved = ?,
    version = ?
WHERE id = ?
  AND version = ?;
```

However, column ordering, JDBC statement batching, additional SELECT statements, and error reporting may vary. What matters is the semantics of **checking the old version on write**.

### 2.3. Having @Version Is Not Enough If Other Writers Bypass Version

If JDBC code or a stored procedure executes:

```sql
UPDATE inventory_items
SET available = available - 1
WHERE id = 101;
```

without updating the version under a shared policy, another JPA transaction may fail to detect that change through the version as expected. All write paths to the same critical data must share a compatible synchronization and versioning strategy.

## 3. What Is OptimisticLockException?

`jakarta.persistence.OptimisticLockException` is a runtime exception indicating an optimistic version check or optimistic lock failure.

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    // The transaction is no longer a unit of work
    // that can continue to commit.
}
```

The exception may provide the related entity:

```java
Object conflicting = ex.getEntity();
```

However, `getEntity()` **can return null**. You should not write business logic that depends strictly on the provider always attaching a specific entity, especially when SQL is batched or the exception originates at commit.

### 3.1. Distinguishing Error Categories

| Scenario Type | Meaning | Primary Handling Approach |
| --- | --- | --- |
| `quantity <= 0` | Invalid input | Validation error |
| Insufficient stock after reading fresh state | Business rejection | Return business result |
| ID not found | Entity does not exist | Not found / domain error |
| Version changed during write | Optimistic conflict | Rollback, reload, and retry/409 depending on domain |
| Unique/FK constraint violation | DB constraint violation | Rollback and fix business logic/data |
| Connection loss, timeout | Infrastructure error | Separate retry policy considering commit outcome |
| Deadlock | DBMS contention | Rollback; may retry if safe |

Do not treat every error at commit time as an optimistic conflict.

## 4. When Can OptimisticLockException Appear?

A setter mutates the Java object; it does not necessarily send SQL immediately.

| Operation | When Can Conflict Be Detected? |
| --- | --- |
| `item.reserve(qty)` | Usually has not checked the database yet |
| `em.merge(detached)` | Possibly at merge or later |
| `em.lock(item, OPTIMISTIC)` | Possibly at lock, flush, or commit |
| `em.flush()` | May execute version-aware SQL UPDATE |
| `tx.commit()` | May trigger flush and then detect failure |
| End of `@Transactional` method | Framework commits after invocation, so conflict may surface here |

### 4.1. Conflict Surfaced at Flush

```java
InventoryItem item = em.find(
    InventoryItem.class, 101L
);

item.reserve(4);

// The error may appear here:
em.flush();
```

### 4.2. Conflict Surfaced at Commit

```java
InventoryItem item = em.find(
    InventoryItem.class, 101L
);

item.reserve(4);

// The provider may flush implicitly before commit:
tx.commit();
```

`commit()` may throw `RollbackException` containing `OptimisticLockException` in its cause chain. If you only catch `OptimisticLockException` around `em.flush()`, the application may miss errors occurring at the transaction boundary.

### 4.3. Why Is Early Flush Sometimes Useful?

In a multi-step business operation, `em.flush()` can help detect write errors before continuing expensive work. However:

- Flush **is not commit**.
- Flush can succeed while commit fails.
- Another optimistic conflict can still occur in a subsequent step.
- Do not perform external side effects based on flush success as though the transaction had completed.

## 5. Transaction State After an Optimistic Conflict

Central rule of the specification: **`OptimisticLockException` marks the associated transaction for rollback**.

Diagram:

```text
         begin()
            |
            v
     +--------------+
     | ACTIVE       |
     +--------------+
            |
            | version mismatch
            v
     +--------------+
     | ROLLBACK-ONLY|
     +--------------+
            |
         rollback()
            v
     +--------------+
     | ENDED        |
     +--------------+
```

The diagram illustrates behavior, not a literal state enum returned by `EntityTransaction`.

### 5.1. Active Does Not Mean Committable

```java
EntityTransaction tx = em.getTransaction();

if (tx.isActive()) {
    // The transaction may still already be rollback-only.
}
```

In resource-local JPA, `tx.getRollbackOnly()` checks rollback-only status when the call is valid and the transaction is still active. Yet after an optimistic failure, there is no need to probe details looking for a way to commit again: **roll back**.

### 5.2. Catching Does Not Clear Rollback-Only

Incorrect:

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    System.out.println("Ignore conflict");
}

tx.commit(); // Not a recovery mechanism.
```

If the transaction is already rollback-only, catching the error does not change its status. Commit can fail, and other writes in the same transaction must not be considered successful.

### 5.3. If the Exception Occurs During Commit

After `tx.commit()` throws an exception, the transaction may have already ended; `tx.isActive()` may be false. Therefore:

```java
catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

is safer than calling `rollback()` unconditionally regardless of state. If a connection drops right at commit time, the actual outcome may require separate reconciliation/idempotency mechanisms; do not assume all commit exceptions share identical semantics.

## 6. EntityManager and Persistence Context State After Error

The persistence context manages entity identity, snapshots, dirty state, and collections.

Suppose:

```java
InventoryItem item =
    em.find(InventoryItem.class, 101L);

item.reserve(4); // Java field changes.

em.flush(); // OptimisticLockException.
```

After the error:

- `item.getAvailable()` may still hold the newly computed value on the Java object.
- That **does not prove** the database committed the change.
- The transaction must roll back.
- The EntityManager/context bound to the failed attempt **should not continue to be used for edits and commit**.
- `em.refresh(item)` or `em.clear()` does not turn a rollback-only transaction into a healthy one.

### 6.1. Proper Recovery Workflow

With an application-managed EntityManager:

```text
OptimisticLockException
        |
        v
Rollback transaction
        |
        v
Close old EntityManager
        |
        v
If retryable:
  Create new EntityManager
  Begin new transaction
  Find latest entity
  Recompute business logic
  Flush / commit
```

With container-managed/Spring, let the transaction manager roll back and start an invocation **genuinely having a new transaction**, without reusing managed state from the failed attempt.

### 6.2. Why Is refresh() Not a Retry Strategy?

Incorrect:

```java
catch (OptimisticLockException ex) {
    em.refresh(item);
    item.reserve(4);
    em.flush();
}
```

This snippet attempts to operate inside an already failed transaction. Refresh may fail or return fresh state while the transaction remains rollback-only; it does not restore the ability to commit.

### 6.3. Why Is clear() Also Insufficient?

`em.clear()` detaches entities and may discard unflushed changes, but it does not govern transaction status. The right solution is ending the failed transaction attempt, not merely clearing persistence context contents.

## 7. Resource-Local JPA: A Transaction with Proper Rollback

Complete example:

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class InventoryReservationService {

    private final EntityManagerFactory emf;

    public InventoryReservationService(
            EntityManagerFactory emf) {
        this.emf = emf;
    }

    public int reserveOnce(long id, int quantity) {
        if (id <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid product or quantity"
            );
        }

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                InventoryItem item =
                    em.find(InventoryItem.class, id);

                if (item == null) {
                    throw new IllegalArgumentException(
                        "Inventory item not found"
                    );
                }

                item.reserve(quantity);

                // Some conflicts may surface here.
                em.flush();

                int remaining = item.getAvailable();

                // Conflicts or other errors can still surface
                // at commit.
                tx.commit();

                return remaining;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackEx) {
                        ex.addSuppressed(rollbackEx);
                    }
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

### 7.1. Structural Guarantees of the Example

- Each invocation uses its own EntityManager.
- The transaction begins before any mutating operation.
- Errors at `flush()` **and** `commit()` both enter the catch block.
- Any transaction still active is rolled back.
- The EntityManager is always closed.
- The method returns remaining stock only after `commit()` completes.

### 7.2. Why Catch RuntimeException?

Not only `OptimisticLockException` requires rollback. Transaction management should treat **any runtime failure of the unit of work** as a reason not to proceed with commit.

Classifying whether an error **is eligible for retry** is a separate step, usually performed at the calling layer outside the transaction.

### 7.3. Why Not Return Partial Completed Work?

If the transaction also updates Order, Reservation, and Audit within the same transaction, a conflict on InventoryItem causes the **entire transaction to roll back**, not solely InventoryItem's SQL. Returning a "half-succeeded" result can violate business invariants.

## 8. Detecting Wrapped Optimistic Conflicts

A cause chain may look like:

```text
RollbackException
    |
    +-- OptimisticLockException
            |
            +-- Provider-specific stale state exception
```

Detection helper:

```java
package com.example.inventory;

import jakarta.persistence.OptimisticLockException;

public final class PersistenceFailureClassifier {

    private PersistenceFailureClassifier() {
    }

    public static boolean isOptimisticConflict(
            Throwable error) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (current instanceof OptimisticLockException) {
                return true;
            }
        }

        return false;
    }
}
```

This is a useful classifier, though it does not guarantee every provider yields this exact cause chain. When using Spring, there is also Spring DAO exception translation.

### 8.1. Do Not Retry Every RollbackException

`RollbackException` can result from a constraint, timeout, a transaction marked rollback-only by a prior error, or another commit failure. Indiscriminate retrying can repeat an error that will never resolve on its own.

### 8.2. Do Not Rely Strictly on getEntity()

`OptimisticLockException.getEntity()` may return null or an entity without enough information to resolve the conflict. Store the business ID/command and reload state inside a new transaction.

## 9. Retries Must Happen in a New Transaction

When business logic allows, a proper retry has this shape:

```text
Attempt #1
  New EntityManager A
  New transaction A
  Read version 7
  Apply reserve(4)
  Conflict
  Rollback A
  Close A

Attempt #2
  New EntityManager B
  New transaction B
  Read version 8
  Re-check stock
  Apply reserve(4) only if still valid
  Flush and commit B
  Close B
```

Incorrect:

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    item.reserve(4);
    em.flush(); // Same failed transaction.
}
```

### 9.1. Retry Loop in Java SE

```java
package com.example.inventory;

import jakarta.persistence.*;
import java.util.Objects;

public final class RetryingInventoryService {

    private final EntityManagerFactory emf;
    private final int maxAttempts;

    public RetryingInventoryService(
            EntityManagerFactory emf,
            int maxAttempts) {

        this.emf = Objects.requireNonNull(emf);

        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                "maxAttempts must be at least one"
            );
        }

        this.maxAttempts = maxAttempts;
    }

    public int reserve(long itemId, int quantity) {
        if (itemId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid input"
            );
        }

        for (int attempt = 1;
                attempt <= maxAttempts;
                attempt++) {

            EntityManager em = emf.createEntityManager();
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                InventoryItem item =
                    em.find(InventoryItem.class, itemId);

                if (item == null) {
                    throw new IllegalArgumentException(
                        "Item not found"
                    );
                }

                // Always recompute against the new attempt's state.
                item.reserve(quantity);

                em.flush();

                int remaining = item.getAvailable();

                tx.commit();

                return remaining;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackEx) {
                        ex.addSuppressed(rollbackEx);
                    }
                }

                boolean retryable =
                    PersistenceFailureClassifier
                        .isOptimisticConflict(ex);

                if (!retryable || attempt == maxAttempts) {
                    throw ex;
                }
            } finally {
                em.close();
            }
        }

        throw new IllegalStateException(
            "Unreachable retry state"
        );
    }
}
```

Each attempt creates a **new** EntityManager and transaction. If the second attempt reads only 2 units remaining when 4 were requested, `reserve(4)` rejects it according to business rules—instead of continuing to retry blindly.

### 9.2. Bounded Number of Retries

Do not retry infinitely. The appropriate attempt count depends on:

- Contention level.
- Request latency budget.
- Query and transaction cost.
- Safety of re-executing domain logic.
- Actual retry success rate.

On a hot row experiencing continuous conflicts, adding retries can increase database load. You can consider backoff with jitter, but waiting must occur **after the failed transaction has ended**, without holding a connection or lock while waiting.

### 9.3. Retry the Business Command, Not the Stale Entity

Keep a simple command:

```java
record ReserveCommand(long itemId, int quantity) {}
```

Each attempt loads the latest entity and reapplies the command. Do not take an entity object modified in a failed transaction and merge it into a new context as a way to "continue".

## 10. Cases Where Automatic Retry Should Not Be Used

Some operations are suitable for recomputing against fresh data:

- Incrementing a counter with clear additive rules.
- Reserving inventory after re-checking quantity.
- Recomputing totals from currently active lines.

Some operations require prompting the user or rejecting:

- Editing a document whose content was modified mid-way by someone else.
- Setting a price to an absolute value while someone else just set another price.
- Approving an order based on conditions that have changed.
- Executing a payment, sending an email, or calling an external system without idempotency.

### 10.1. Addition Differs from Assignment

Command:

```text
counter = latestCounter + 5
```

can be safe to recompute if the domain allows.

Command:

```text
price = 100
```

should not automatically overwrite a different new value that the user has not seen.

### 10.2. A Decision Table

| Use Case | After Optimistic Conflict |
| --- | --- |
| Inventory reservation | Roll back, reload, and retry within limits if stock suffices |
| Counter increment | May retry, considering idempotency |
| User form editing | Report conflict, load fresh version, let user decide |
| Payment | Needs dedicated workflow/idempotency, not arbitrary retry |
| Conditional status update | Must re-check condition on every attempt |
| Multi-entity bulk processing | Retry the entire atomic part, avoid partial commit |

## 11. Spring @Transactional and Exception Timing

With Spring Data JPA:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(
            InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(long id, int quantity) {
        InventoryItem item = repository.findById(id)
            .orElseThrow();

        item.reserve(quantity);
    }
}
```

The Spring transaction interceptor may flush/commit **after the method body returns**. Therefore a catch solely around `item.reserve(...)` typically misses errors thrown at commit.

### 11.1. Explicit Flush

```java
@Transactional
public void reserve(long id, int quantity) {
    InventoryItem item = repository.findById(id)
        .orElseThrow();

    item.reserve(quantity);

    repository.flush();
}
```

`flush()` can expose conflicts early, but **does not guarantee commit will always succeed**.

### 11.2. Do Not Catch and Return Success Inside a Rollback-Only Transaction

Incorrect:

```java
@Transactional
public Result reserve(...) {
    try {
        updateAndFlush();
    } catch (OptimisticLockException ex) {
        return Result.SUCCESS;
    }

    return Result.SUCCESS;
}
```

Catching does not clear rollback-only. Commit can still be rejected, and reporting success is wrong.

### 11.3. Spring Exception Translation

When passing through a repository or exception translator, the error may surface as:

```java
org.springframework.orm.ObjectOptimisticLockingFailureException
```

or a subtype of:

```java
org.springframework.dao.OptimisticLockingFailureException
```

and may wrap a JPA/provider exception. The retry coordinator must know how to classify actual exceptions in the project's configuration, not just one exception class.

### 11.4. noRollbackFor Does Not Rescue a JPA Transaction Already Marked Rollback-Only

A configuration like `@Transactional(noRollbackFor = OptimisticLockException.class)` does not turn a transaction already marked rollback-only by JPA into one that can commit. Spring's rollback rules and the state imposed on the transaction by the provider are two separate layers of mechanism.

## 12. Spring Retry: Separating Coordinator from Transaction Worker

Incorrect:

```java
@Transactional
public void reserveWithRetry(long id, int qty) {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            reserveOnce(id, qty);
            return;
        } catch (OptimisticLockException ex) {
            // The for loop is still inside the same transaction.
        }
    }
}
```

A better approach is a **non-transactional coordinator wrapping the retry loop**, calling a worker bean that creates a separate transaction for each attempt.

Worker:

```java
@Service
public class InventoryTransactionalWorker {

    private final InventoryRepository repository;

    public InventoryTransactionalWorker(
            InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int reserveOnce(long id, int quantity) {
        InventoryItem item = repository.findById(id)
            .orElseThrow();

        item.reserve(quantity);

        repository.flush();

        return item.getAvailable();
    }
}
```

Coordinator:

```java
@Service
public class InventoryRetryCoordinator {

    private final InventoryTransactionalWorker worker;

    public InventoryRetryCoordinator(
            InventoryTransactionalWorker worker) {
        this.worker = worker;
    }

    public int reserve(long id, int quantity) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return worker.reserveOnce(id, quantity);
            } catch (RuntimeException ex) {
                if (!isOptimistic(ex) || attempt == 3) {
                    throw ex;
                }
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private static boolean isOptimistic(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof jakarta.persistence.OptimisticLockException
                    || t instanceof
                        org.springframework.dao.OptimisticLockingFailureException) {
                return true;
            }
        }
        return false;
    }
}
```

Assumption: the coordinator is invoked **without an enclosing outer transaction**, and the call to the worker goes through a **Spring transactional proxy**. If there is an outer transaction, default `Propagation.REQUIRED` may cause the worker to join that transaction, breaking the goal of each attempt having an independent transaction.

### 12.1. Self-Invocation

Calling `this.reserveOnce(...)` within the same bean can bypass the Spring proxy in standard proxy-based transaction configuration. Therefore separate the worker into another bean or use transaction APIs directly.

### 12.2. REQUIRES_NEW Is Not the Default Solution

`REQUIRES_NEW` can give each attempt an independent transaction even when an outer transaction exists, but it can also:

- Create an independent commit that does not roll back with the outer transaction.
- Increase connection demand.
- Cause confusion about atomicity across multiple steps.

Design transaction boundaries according to the domain rather than adding propagation arbitrarily.

## 13. TransactionTemplate for Coordinating Retries

Spring's `TransactionTemplate` can wrap a single attempt:

```java
@Service
public class InventoryTemplateService {

    private final TransactionTemplate template;

    @PersistenceContext
    private EntityManager em;

    public InventoryTemplateService(
            PlatformTransactionManager manager) {
        this.template = new TransactionTemplate(manager);
        this.template.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    public int reserve(long id, int quantity) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                Integer value = template.execute(status -> {
                    InventoryItem item =
                        em.find(InventoryItem.class, id);

                    if (item == null) {
                        throw new IllegalArgumentException(
                            "Item not found"
                        );
                    }

                    item.reserve(quantity);
                    em.flush();
                    return item.getAvailable();
                });

                return java.util.Objects.requireNonNull(value);
            } catch (RuntimeException ex) {
                if (!isOptimisticConflict(ex)
                        || attempt == 3) {
                    throw ex;
                }
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private boolean isOptimisticConflict(Throwable e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof OptimisticLockException
                    || t instanceof OptimisticLockingFailureException) {
                return true;
            }
        }
        return false;
    }
}
```

This snippet requires imports from `jakarta.persistence`, `org.springframework.transaction`, `org.springframework.transaction.support`, and `org.springframework.dao`. Transactions/callbacks must use the same JPA transaction manager associated with the injected EntityManager.

Key advantage: the catch sits **outside `template.execute(...)`**, covering errors thrown at commit after the transaction callback finishes executing.

Note: `REQUIRES_NEW` here is used to illustrate a separate boundary; in a real architecture you must evaluate outer transactions and partial-commit risk.

## 14. Container/JTA-Managed EntityManager

In Jakarta EE or JTA systems, the EntityManager is typically container-managed:

```java
@PersistenceContext
private EntityManager em;
```

Do not use:

```java
em.getTransaction().begin();
```

on a JTA-managed EntityManager. Transactions are coordinated by the container/transaction manager.

On optimistic conflict:

1. Let the transaction manager roll back the current transaction.
2. Do not continue writing inside an invocation already marked rollback-only.
3. If retry is needed, re-invoke the business operation properly in a new transaction.
4. Do not reuse the entity graph containing state from the failed attempt.

### 14.1. One Entity Failure Rolls Back the Entire Transaction

If a transaction executes:

```text
Update inventory
Insert reservation
Update purchase order
```

and inventory encounters an optimistic conflict, the other two steps must not commit as if they succeeded. A transaction is an atomic unit.

## 15. Long-Lived HTTP Forms: @Version Alone May Still Be Insufficient

This is a **different** scenario from two transactions concurrently reading a version directly in the database.

```text
10:00 User A GET Product#101, version=7, price=100
10:01 User B GET Product#101, version=7, price=100
10:02 User B PUT price=120 -> version=8
10:05 User A PUT price=110 from form version=7
```

If the server handles A with:

```java
@Transactional
public void updatePrice(long id, BigDecimal price) {
    Product p = em.find(Product.class, id); // Reads version=8
    p.changePrice(price);                   // Writes price=110
}
```

then **JPA may not raise an optimistic conflict**: A's transaction freshly read version 8 and then validly updated version 8. Yet it unintentionally overwrote B's intent from a stale form.

### 15.1. Carry expectedVersion in the Request

GET response:

```json
{
  "id": 101,
  "price": "100.00",
  "version": 7
}
```

PUT request:

```json
{
  "price": "110.00",
  "expectedVersion": 7
}
```

Service:

```java
@Transactional
public void updatePrice(UpdatePriceCommand command) {
    Product product = em.find(
        Product.class,
        command.id()
    );

    if (product == null) {
        throw new EntityNotFoundException();
    }

    if (!Objects.equals(
            product.getVersion(),
            command.expectedVersion())) {
        throw new StaleClientStateException(
            "Product was changed by another request"
        );
    }

    product.changePrice(command.price());

    // @Version still protects the window
    // between this read and flush/commit.
}
```

This example assumes `Product`, `UpdatePriceCommand`, and `StaleClientStateException` are existing domain types. It illustrates logic, not a complete compilation unit.

### 15.2. Two Protected Windows

**Client's expected version**:

```text
GET -> user edits for several minutes -> PUT
```

detects changes occurring **between HTTP requests**.

**JPA's optimistic version check**:

```text
BEGIN -> em.find version N -> UPDATE WHERE version N
```

detects changes occurring **inside the writing transaction**.

The two mechanisms complement each other.

### 15.3. 409 Conflict and 412 Precondition Failed

The API layer may:

- Return **409 Conflict** for conflicting resource state.
- Return **412 Precondition Failed** when the request uses HTTP `If-Match`/ETag and the precondition fails.

JPA does not decide HTTP status codes on its own. If using ETags, design validator generation and version checks according to your API contract.

### 15.4. When Must You Ask the User?

For forms editing documents/absolute values, the application can show both versions so the user can compare and merge. Do not automatically retry by overwriting the new version with all data from the stale form.

## 16. Detached Entities and merge()

A detached entity may hold an old version:

```java
InventoryItem detached = loadAndDetach(101L);
// In the DB another transaction has already updated to a new version.

InventoryItem managed = em.merge(detached);
```

The provider may detect a version mismatch at `merge()` or at flush/commit.

`merge()` **does not** mean forcing an overwrite of the latest state regardless of version.

Furthermore, `merge()` returns a managed instance; the original `detached` object remains detached. After an error, neither should be reused as a reliable source of fresh state for a retry.

### 16.1. DTO + find + apply changes

For web APIs, it is usually clearer to:

```text
DTO(id, expectedVersion, fields)
     |
     v
Transaction
     |
     +-- find managed entity
     +-- compare expectedVersion
     +-- validate allowed fields
     +-- apply updates
     +-- flush/commit with @Version
```

This keeps control over editable fields and avoids relying on clients sending a full JPA entity verbatim.

## 17. Optimistic Lock Modes

JPA provides:

```java
LockModeType.OPTIMISTIC
LockModeType.OPTIMISTIC_FORCE_INCREMENT
```

### 17.1. OPTIMISTIC

```java
InventoryItem item = em.find(
    InventoryItem.class,
    101L,
    LockModeType.OPTIMISTIC
);
```

or:

```java
em.lock(item, LockModeType.OPTIMISTIC);
```

This mode requests an optimistic version check under JPA semantics, even in read use cases that need to verify the version without necessarily mutating fields.

The provider may perform the check at the end of the transaction; do not assume every conflict is thrown immediately at `em.lock()`.

### 17.2. OPTIMISTIC_FORCE_INCREMENT

```java
em.lock(
    item,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
```

This mode requests incrementing the version according to the appropriate contract, useful when changes occur in part of an aggregate that should be reflected on the owning entity's version.

However, the increment may happen lazily/later; do not manually mutate the version or assume specific SQL.

### 17.3. Do Not Abuse FORCE_INCREMENT

If every read-only request also increments the version, the system can create unnecessary write contention and false conflicts. Use it only when those semantics are required.

## 18. Bulk JPQL UPDATE/DELETE Can Bypass @Version

A bulk query:

```jpql
UPDATE InventoryItem i
SET i.available = i.available - :qty
WHERE i.id = :id
```

executes directly against the database. It does not go through per-entity managed-entity dirty checking or optimistic checking like regular updates.

### 18.1. Why Is That Dangerous?

If a bulk update changes `available` without checking or incrementing `version`, other JPA transactions may continue working with a version that does not reflect this change.

### 18.2. An Intentional Conditional Bulk Update

```jpql
UPDATE InventoryItem i
SET i.available = i.available - :qty,
    i.reserved = i.reserved + :qty,
    i.version = i.version + 1
WHERE i.id = :id
  AND i.version = :expectedVersion
  AND i.available >= :qty
```

If intentionally choosing this approach, the application must:

1. Bind parameters accurately.
2. Check how many rows `executeUpdate()` returns.
3. Distinguish 0 rows caused by version mismatch, out of stock, or missing ID.
4. Manage a persistence context that has become stale after bulk DML.
5. Verify domain invariants, transactions, and version numbering.
6. Not mistake this for automatic managed-entity optimistic locking.

For ordinary CRUD, managed entities with `@Version` are easier to use and maintain.

### 18.3. Native SQL and Procedures

JDBC/native DML/stored procedures must also obey the version contract if they update the same table. An entity having `@Version` does not mean every SQL statement outside JPA automatically checks that column.

## 19. Optimistic Locking Does Not Protect Every Multi-Row Invariant

Example rule:

> There must be no more than 10 bookings for the same time slot.

Two transactions can concurrently run:

```text
SELECT COUNT(bookings) -> 9
INSERT different bookings
COMMIT
```

If they do not update a shared versioned row, `@Version` on individual `Booking` rows may not prevent the total from exceeding 10. This can be **write skew / phantom**.

Options:

- A shared aggregate root / version row.
- Unique/check constraints or an appropriate DB structure.
- Atomic conditional update.
- Pessimistic lock on the right row/resource.
- Appropriate isolation level.
- Serializing work via a queue keyed by business key.

Do not treat an optimistic version field as proof that the system is serializable for every kind of invariant.

## 20. Retries and External Side Effects Outside the Database

An incorrect workflow:

```text
Update inventory
Send email "Order placed"
Call payment gateway
Commit -> OptimisticLockException
```

The database rolls back, yet the email/payment may have already occurred. Retrying can produce duplicate side effects.

### 20.1. Transactional Outbox

One solution:

```text
Inside transaction:
    Update inventory
    Create reservation
    Insert outbox_event
    COMMIT

After commit:
    Dispatcher reads outbox_event
    Sends notification / idempotent external call
```

If an optimistic conflict leads to rollback, neither the reservation nor the outbox event is committed.

### 20.2. Outbox Alone Does Not Guarantee Exactly-Once

The dispatcher can finish sending and crash before marking the event as sent. Downstream receivers need deduplication or idempotency keys.

### 20.3. Payments Require a Dedicated Workflow

For payments, distinguish the DB transaction from the gateway transaction. You may need idempotency keys, pending/confirmed states, or a saga. Never blindly retry all non-DB actions simply because an optimistic locking exception was caught.

## 21. When to Consider Pessimistic Locking?

If an inventory row is continuously updated by very many transactions, the optimistic conflict rate can be very high.

Example:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

This requests database locking per provider/DBMS behavior. It can reduce optimistic retries while increasing wait times, timeouts, or deadlocks.

Choose strategies based on real metrics:

- Conflict rate.
- Retry attempts and wait duration.
- Hot-key update frequency.
- Throughput and p95/p99 latency.
- Deadlocks and lock duration.
- Feasibility of atomic conditional updates.

Do not switch an entire system to pessimistic locking just because a rare conflict was observed.

## 22. Testing with Two Real Transactions

A mocked `EntityManager` can verify that code calls `flush()`, but it cannot prove the DB detects stale versions. An integration test with two independent persistence contexts is needed.

### 22.1. Scenario

```text
Seed Item#101:
  available=10
  reserved=0
  version=7

Transaction A: begin, find Item#101 (v=7)
Transaction B: begin, find Item#101 (v=7)
A.reserve(4)
B.reserve(3)
A.flush / commit -> success, v=8
B.flush / commit -> optimistic conflict
B.rollback
Read new context -> available=6, reserved=4
```

### 22.2. Illustrative Test Code

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

EntityTransaction txA = emA.getTransaction();
EntityTransaction txB = emB.getTransaction();

try {
    txA.begin();
    txB.begin();

    InventoryItem a =
        emA.find(InventoryItem.class, 101L);

    InventoryItem b =
        emB.find(InventoryItem.class, 101L);

    a.reserve(4);
    b.reserve(3);

    txA.commit();

    try {
        emB.flush();
        txB.commit();

        throw new AssertionError(
            "Expected optimistic conflict"
        );
    } catch (OptimisticLockException
            | RollbackException ex) {

        if (!PersistenceFailureClassifier
                .isOptimisticConflict(ex)) {
            throw ex;
        }

        if (txB.isActive()) {
            txB.rollback();
        }
    }
} finally {
    if (txA.isActive()) {
        txA.rollback();
    }
    if (txB.isActive()) {
        txB.rollback();
    }

    emA.close();
    emB.close();
}
```

This is an illustrative scenario for resource-local JPA; test fixtures, isolation, flush/commit ordering, and a real database must be managed to prevent hung tests or catching the wrong exception. When adapting this into an automated test, ensure rollback and resource cleanup happen even on assertion failures.

### 22.3. Why Are Two EntityManagers Needed?

A single EntityManager has a first-level cache/identity map. Two `find` calls for the same ID inside one persistence context usually return the same managed instance, **not two independent snapshots**.

### 22.4. Postconditions Matter More Than Exception Names

After the conflict:

- Only A commits.
- B leaves no partial updates.
- The version has changed.
- Reading with a new EntityManager shows the right state.
- Any retry uses a fresh context and re-verifies invariants.

## 23. Testing the Stale Form Case

A separate test:

1. GET entity returns version 4.
2. Another request updates it to version 5.
3. PUT arrives with expectedVersion 4.
4. The server must detect the stale form according to its contract.

This test catches a gap that concurrent two-transaction tests miss: if the server always calls `find` on the latest version before writing, `@Version` alone may fail to block stale form overwrites.

## 24. Production Logging and Observability

Things to monitor:

- Optimistic conflict rate per operation.
- Retry attempt count and post-retry success rate.
- Entity types / hot keys per security policy.
- Latency and rollback count.
- Whether conflicts arise at flush or commit when identifiable.
- Number of requests returning conflict to users.

Do not log entire detached/managed objects because they may contain personal data and trigger lazy loading inside `toString()`.

Some conflicts are normal behavior in concurrent applications. If they spike sharply on a few rows, reconsider aggregation, versioning design, or locking strategy.

## 25. Common Mistakes

### 25.1. Catching Optimistic Conflict and Continuing to Commit

**Wrong:** catch does not clear rollback-only.

**Right:** roll back and end the failed transaction attempt.

### 25.2. Retrying in the Same EntityManager

**Wrong:** stale state remains and the transaction may be rollback-only.

**Right:** new transaction and new persistence context.

### 25.3. Catching Only Around Setters

**Wrong:** SQL version check can occur at flush/commit.

**Right:** wrap the entire transaction boundary in rollback/error handling.

### 25.4. Assuming isActive Means Committable

**Wrong:** an active transaction can still be rollback-only.

### 25.5. Catching Any RollbackException and Retrying

**Wrong:** rollback can have many other causes.

### 25.6. Mutating the Version Field Manually

**Wrong:** a managed entity's version belongs to the provider.

### 25.7. Merging a Stale Detached Entity as a Retry Mechanism

**Wrong:** stale state is carried into the new transaction.

### 25.8. Automatically Retrying User Form Edits

**Wrong:** can erase another user's changes.

### 25.9. Expecting @Version to Catch Stale Forms When Server Reads Latest State First

**Wrong:** `expectedVersion` from the request is required.

### 25.10. Wrapping the Entire Retry Loop in One @Transactional

**Wrong:** attempts may still share a single failed transaction.

### 25.11. Calling @Transactional via this.method()

**Wrong:** proxy-based Spring transaction interceptor may be bypassed.

### 25.12. Using REQUIRES_NEW Everywhere

**Wrong:** can create independent commits that break atomic workflows.

### 25.13. Failing to Guard Side Effects Before Commit

**Wrong:** notifications/payments do not roll back with the database.

### 25.14. Assuming Bulk Updates Automatically Increment @Version

**Wrong:** bulk JPQL DML is not managed like per-entity updates.

### 25.15. Assuming @Version Enforces Every Multi-Row Constraint

**Wrong:** protection is required at the right data/invariant scope.

### 25.16. Testing Optimistic Locking with Only One EntityManager

**Wrong:** does not create two independent snapshots.

### 25.17. Assuming Flush Success Means Commit Will Definitely Succeed

**Wrong:** flush is not transaction commit.

### 25.18. Treating OptimisticLockException as Safe to Retry Infinitely

**Wrong:** safety, limits, and fresh business state must be evaluated.

## 26. Practice Exercises

### Exercise 1 — Version Conflict

Two transactions read version 4. A writes version 5. B tries to UPDATE matching version 4.

**Answer:** B's version does not match; it may receive `OptimisticLockException`, and transaction B must roll back.

### Exercise 2 — Catch Then Commit

```java
try {
    em.flush();
} catch (OptimisticLockException ex) {
    logger.warn("Ignored");
}
tx.commit();
```

**Answer:** Wrong. The transaction is already rollback-only and must roll back.

### Exercise 3 — isActive Returns True

`tx.isActive()` is true immediately after an optimistic conflict.

**Answer:** You cannot conclude the transaction can commit. Active does not mean not rollback-only.

### Exercise 4 — Error Surfaces at Commit

`tx.commit()` throws `RollbackException` containing `OptimisticLockException`.

**Answer:** Classify the cause chain; do not catch errors only around `flush()`.

### Exercise 5 — Inventory After Retry

Initially 10 units remain; request asks to reserve 4. Another transaction reserves 7 first, causing the first attempt to conflict.

**Answer:** Reload shows 3 remaining, then reject reserving 4; do not force a write.

### Exercise 6 — Stale HTTP Form

A opens form at version 5, B saves version 6, then A submits PUT.

**Answer:** Use `expectedVersion` or `If-Match`, report conflict or precondition failed, and do not silently overwrite.

### Exercise 7 — @Transactional and Retry

A `@Transactional` method wraps a `for` loop of 3 attempts.

**Answer:** All attempts may remain in one transaction. Put the transaction boundary **inside each attempt** using a proxied worker or `TransactionTemplate`.

### Exercise 8 — Side Effect Before Commit

A transaction sends an email and then hits an optimistic conflict.

**Answer:** The email does not roll back. Use a transactional outbox and idempotency.

### Exercise 9 — Bulk UPDATE

A bulk query updates `available` without changing `version`.

**Answer:** This can invalidate optimistic version checks of other JPA writers; use conditional updates and a shared version contract.

### Exercise 10 — Multiple Entities

A transaction updates Order, Inventory, and inserts Reservation; Inventory hits a conflict.

**Answer:** Roll back the entire transaction, not just Inventory.

### Exercise 11 — Merging Detached Entity

Detached entity has v=3, DB has v=4, `em.merge(detached)` is called.

**Answer:** Conflict may be detected at merge/flush/commit; do not use merge as an overwrite mechanism.

### Exercise 12 — Optimistic vs Pessimistic

A hot row has frequent conflicts and repeated retries.

**Answer:** Measure latency/conflicts and consider pessimistic locking or an appropriate atomic conditional update; do not switch strategies without metrics.

### Exercise 13 — Multi-Row Invariant Violation

Two transactions both observe 9 bookings and insert the 10th/11th bookings into two separate rows.

**Answer:** `@Version` on individual Bookings does not enforce the quota by itself; a shared mechanism at the invariant level is needed.

### Exercise 14 — Testing Two Transactions

Why are two EntityManagers needed?

**Answer:** To obtain two independent persistence contexts and snapshots.

### Exercise 15 — When to Report Success?

`em.flush()` finishes and remaining stock has been read.

**Answer:** Not sufficient; the transaction must also commit successfully before confirming durable persistence.

## 27. Self-Check Questions

**1. What role does `@Version` play?**

Lets the JPA provider manage entity versions and detect stale updates.

**2. At what points can an optimistic conflict appear?**

At merge, lock, flush, or commit depending on how the provider executes.

**3. Must a setter throw OptimisticLockException immediately?**

No. A setter typically mutates only the Java field.

**4. Can a transaction experiencing an optimistic conflict continue to commit?**

No; it is marked rollback-only.

**5. Does catching the exception automatically recover the transaction?**

No.

**6. Does `tx.isActive()` prove the transaction can commit?**

No.

**7. Does `em.clear()` remove rollback-only?**

No.

**8. After rollback, what should be done when retrying?**

Create a new transaction/persistence context, reload data, and recompute business logic.

**9. Should you carry an old entity into a new transaction and merge it immediately?**

Not as a default retry strategy; old state may be stale.

**10. Why catch exceptions at the transaction boundary?**

Because a conflict may only surface at commit, after the method body completes.

**11. Does RollbackException always mean optimistic conflict?**

No.

**12. To which group can Spring translate optimistic exceptions?**

`OptimisticLockingFailureException` and its subtypes, depending on where it arises.

**13. Why can a retry loop inside `@Transactional` be wrong?**

Because all attempts may share a single rollback-only transaction.

**14. Why does self-invocation cause problems?**

In proxy-based Spring, calls within the same bean can bypass the transaction interceptor.

**15. What is a version in an HTTP request needed for?**

Detecting stale forms across requests.

**16. Does JPA `@Version` automatically block stale forms if the server always loads current version first before writing?**

Not necessarily.

**17. Should all user edits be retried automatically?**

No; that can overwrite someone else's valid changes.

**18. Does a bulk JPQL UPDATE automatically check `@Version` like an entity update?**

No.

**19. Should emails be sent before commit in a retryable workflow?**

No, unless safeguards/idempotency are in place.

**20. Does optimistic locking protect every multi-row invariant?**

No.

**21. Does one entity's optimistic conflict roll back other steps in the same transaction?**

Yes, the transaction must roll back as a unit.

**22. If a retry reloads and finds insufficient stock, how should it handle it?**

Return a business rejection, not an infinite loop.

**23. When should pessimistic locking be considered?**

When contention is high and retries are too costly, after evaluating DB lock contention.

**24. What is needed for realistic optimistic conflict testing?**

Two independent transactions and persistence contexts against a real database.

## 28. Comprehensive Scenario: Confirming an Order

An order confirmation command may carry:

```java
record ConfirmOrderCommand(
    long orderId,
    long productId,
    int quantity,
    long expectedOrderVersion
) {}
```

Requirements:

- The Order is still in `DRAFT` state.
- The client is not using a stale Order version.
- Inventory has sufficient stock.
- Reserving stock, transitioning Order status, and writing an outbox event must happen in the same transaction.
- No notification is sent if the transaction rolls back.

### 28.1. Proposed Flow

```text
HTTP command
    |
    v
Authorization / Validation
    |
    v
Transaction attempt
    |
    +-- Find current Order
    +-- Compare expectedOrderVersion
    +-- Verify Order is DRAFT
    +-- Find current Inventory
    +-- Re-check available stock
    +-- Reserve stock
    +-- Confirm Order
    +-- Insert outbox event
    |
    v
Flush / Commit
    |
    +-- Success -> respond confirmed
    |
    +-- Optimistic conflict
             |
             v
          Rollback
             |
             v
       New transaction if
       domain-safe to retry
             |
             v
       Re-evaluate rules
```

### 28.2. Order Version Conflict Differs from Inventory Stock Conflict

- If the client's `expectedOrderVersion` mismatches, the user relied on a stale order draft. Reject or resolve the conflict per the contract.
- If the Order is valid but Inventory conflicts at flush, you can retry a bounded number of times if stock reservation rules allow.
- If stock is insufficient after reload, return a business error rather than treating it as an endless optimistic conflict.

### 28.3. Postconditions to Test

On success:

- Order transitions status exactly once.
- Inventory does not go negative.
- Reservation is recorded completely.
- The outbox event commits only with the transaction.
- API returns success after commit.

On failure:

- No partial commit.
- No spurious notification sent.
- The EntityManager from the failed attempt is not reused.
- The client receives an appropriate error to decide whether to reload/retry.

## 29. Conclusion

`OptimisticLockException` signals that a transaction tried to process data that no longer matches the version it relied upon. Proper handling does not stop at `catch`: **transaction state and persistence context state must be treated as part of the failure**.

Key rules to remember:

1. **`@Version` helps detect stale updates** when writing managed entities, but does not automatically protect every writer or every multi-row invariant.
2. **Errors can appear at flush or commit**, not only at setters or merge.
3. **A transaction hitting an optimistic conflict becomes rollback-only.** Catching does not allow committing forward.
4. **Roll back and discard the failed context.** Do not use `clear`/`refresh` to try to patch the transaction.
5. **Retries must use a new transaction/context**, read fresh state, and recompute the entire business operation; always bound attempts and classify errors.
6. **Do not automatically retry edits from stale forms.** Use `expectedVersion`/ETag to preserve user intent.
7. **Bulk JPQL/native SQL must coordinate with versioning**, or it can bypass JPA protection.
8. **Side effects outside the database require outbox/idempotency**, never performed arbitrarily before commit.
9. **Test with two real transactions** to confirm rollback and accurate final state.

Mastering these principles enables a JPA application not only to detect **lost updates** but also to **recover safely from conflicts** without corrupting transaction boundaries, business data, or user experience.
