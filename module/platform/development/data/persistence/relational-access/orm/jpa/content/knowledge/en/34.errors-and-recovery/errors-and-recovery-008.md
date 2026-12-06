# Do Not Continue Using a Failed Context Without Confirming Safe State in JPA

In **Jakarta Persistence (JPA)**, calling `EntityManager.persist()`, `flush()`, `createQuery()`, or transaction `commit()` can throw an exception. When that happens, the question is not only **"what went wrong?"**, but also:

> **"Are the persistence context, transaction, and held entity objects still in a sufficiently reliable state to continue?"**

This is a common source of cascading bugs. An application may catch `PersistenceException`, log it, and continue calling `em.find()` or `repository.save()` inside the **same transaction**. Yet the transaction may already be marked **rollback-only**, the JDBC connection may be in an error state, the provider may have partially updated the persistence context, or Java entities may hold IDs, versions, or field values that no longer match the database after rollback.

Example:

```java
try {
    entityManager.flush();
} catch (PersistenceException ex) {
    log.warn("Save failed", ex);
}

// Risk: transaction/context may no longer be safe.
entityManager.persist(anotherEntity);
```

Merely because `entityManager` is non-null or `entityManager.isOpen()` still returns `true` **does not mean the failing unit of work can continue writing as if nothing happened**.

This article belongs to the **Errors and Recovery** chapter, **Data Persistence Relational Access ORM JPA** topic, directly addressing **"Do Not Continue Using a Failed Context Without Confirming Safe State"**.

This article analyzes:

- The layers to assess after an error: transaction, persistence context, entity instances, and JDBC resources.
- When an exception merely represents a query outcome vs. when the transaction must roll back.
- The differences among `isOpen()`, `isActive()`, `contains()`, and **safe state**.
- Why `clear()`, `detach()`, `refresh()`, and `merge()` do not "heal" a broken transaction.
- How to terminate a unit of work in resource-local JPA, Jakarta Transactions/JTA, and Spring.
- How to retry **using a fresh transaction/context**, with idempotency and explicit limits.
- Scenarios involving `UNIQUE`, foreign keys, optimistic/pessimistic locks, flush failures, and unknown commit outcomes.
- Code examples, integration tests, a decision diagram, and exercises with answers.

**Core principle:** *When a persistence error occurs that may affect the transaction, stop mutating, determine the outcome, roll back if needed, discard the failed attempt's context/managed state, and only then decide whether to open a new unit of work for recovery.*

---

## 1. A Persistence Context Is Not Just a Raw SQL Connection

A JPA operation involves at least four layers:

```text
Application code
      |
      v
EntityManager API
      |
      v
Persistence context
  - identity map
  - managed entities
  - pending changes
  - snapshots / versions
      |
      v
Transaction coordination
  - active / rollback-only
  - flush / commit / rollback
      |
      v
JDBC provider / connection / database
  - SQL statements
  - constraints and locks
  - committed or uncommitted rows
```

When a failure happens, **you cannot inspect only one layer**.

For example:

1. Entity `PurchaseOrder` transitions from `DRAFT` to `CONFIRMED` in Java.
2. `flush()` sends an SQL `UPDATE` and may adjust version/snapshots depending on the provider.
3. Another SQL statement fails due to a foreign key.
4. The transaction rolls back.
5. The Java object may still display `CONFIRMED` or generated values differing from the database.
6. Reusing that object for a subsequent business step can cause wrong decisions.

### 1.1. Four Mandatory Questions

| Layer | Question after error |
| --- | --- |
| Transaction | Is it still active? Is it rollback-only? Did commit definitely succeed? |
| Persistence context | Is it still usable? Are pending changes/snapshots trustworthy? |
| Entity object | Do IDs/versions/field values still match the database? |
| Database/JDBC | Did only the statement roll back or the whole transaction? Is the connection usable? |

A single call returning `true`, such as `isOpen()`, answers **only a tiny fraction** of these questions.

### 1.2. What Is a "Failed Context"?

In this article, a *failed context* refers to a **persistence context or unit of work affected by a failure where the transaction and state have not been confirmed safe**.

There is no single portable JPA API named `isPersistenceContextSafe()` that checks all these conditions. Therefore, on serious persistence errors, the clear design pattern is normally:

```text
Failure
   |
   v
Stop current unit of work
   |
   v
Roll back if required/possible
   |
   v
Release/discard affected persistence context
   |
   v
Start a NEW transaction and NEW persistence context
   |
   v
Reload current database state
   |
   v
Re-evaluate business operation
```

---

## 2. `EntityManager.isOpen()` Does Not Prove a Healthy Transaction

An application-managed EntityManager can remain open after a transaction fails:

```java
boolean open = em.isOpen();
```

Returning `true` only means the EntityManager has not been closed via `close()` per its lifecycle API. It **does not mean**:

- The transaction is still valid to commit.
- The JDBC connection is still usable.
- The database reverted everything in the Java heap.
- Managed entities have been refreshed.
- Pending changes are gone.
- The persistence context can be safely reused for the same workflow.
- The next `flush()` will succeed.

### 2.1. EntityManager Open Yet Transaction Rollback-Only

```text
EntityManager.isOpen() -> true
Transaction marked rollback-only
EntityManager.flush() -> may continue throwing errors
Transaction.commit() -> will not commit successfully
```

Never treat an open EntityManager as a green light to **try again inside the same transaction**.

### 2.2. `isActive()` Is Insufficient

In `RESOURCE_LOCAL`:

```java
boolean active =
    em.getTransaction().isActive();
```

A transaction can still appear active at the API level while already **rollback-only**.

JPA `EntityTransaction` provides:

```java
em.getTransaction().getRollbackOnly();
```

Once marked rollback-only, do not continue business writes expecting `commit()` to succeed.

### 2.3. `contains()` Is Also Insufficient

```java
boolean managed = em.contains(order);
```

This checks whether the instance is currently managed by that context. It **does not prove its state matches the database** or that the transaction can commit.

### 2.4. A Meaningful Verification Table

| API / observation | What it answers | What it does NOT answer |
| --- | --- | --- |
| `em.isOpen()` | EM has not been closed by lifecycle | Whether transaction/persistence state is safe |
| `tx.isActive()` | Resource-local transaction is active | Whether rollback-only is set |
| `tx.getRollbackOnly()` | Transaction is marked rollback-only | Whether managed objects match the DB |
| `em.contains(entity)` | Membership in context | Whether fields/versions are still accurate after failure |
| `em.find(...)` returns object | An object exists for that identity | Whether the object holds fresh committed data |
| `flush()` succeeds | Pending SQL synchronized at that checkpoint | Whether the transaction committed durably |
| `commit()` returns normally | Transaction completed per contract | Whether external side effects succeeded too |

Never combine these checks to invent a universal "guaranteed safe context" rule across all providers after an SQL failure.

---

## 3. Classify the Exception Before Deciding Whether to Continue

Not **every** JPA exception automatically destroys the entire transaction. Classify in context.

### 3.1. Query Exceptions Normally Signifying Results

```java
jakarta.persistence.NoResultException
jakarta.persistence.NonUniqueResultException
```

Under JPA semantics, these exceptions normally **do not mark the transaction for rollback solely by themselves**.

Example:

```java
try {
    PurchaseOrder order = em.createQuery(
        """
        SELECT o FROM PurchaseOrder o
        WHERE o.orderCode = :code
        """,
        PurchaseOrder.class
    )
    .setParameter("code", "UNKNOWN")
    .getSingleResult();

} catch (NoResultException ex) {
    // No matching record: may be a normal business condition.
}
```

When "not found" is expected, consider `getResultList()`, `Optional`, or `getSingleResultOrNull()` where supported by your Jakarta Persistence version.

**Distinguish the JPA contract from Spring rollback rules:** an unchecked exception escaping a `@Transactional` method can cause Spring to mark the transaction for rollback under default rules, even though the standalone JPA exception does not require it.

### 3.2. `QueryTimeoutException` and `LockTimeoutException`

```java
jakarta.persistence.QueryTimeoutException
jakarta.persistence.LockTimeoutException
```

Under JPA semantics, these exceptions represent **statement-level rollback** scenarios where the transaction is not marked for rollback solely due to that single statement failure.

However:

- Frameworks may apply their own rollback policies.
- Providers/DBs may wrap another exception if the full transaction must roll back.
- A database may become unable to run subsequent statements if the SQL error aborted the transaction.
- Never make continuation decisions purely from the class name while ignoring status and cause chains.

### 3.3. Errors Requiring You to Treat the Transaction as Broken or End It

Examples:

- `OptimisticLockException`.
- `PessimisticLockException` with transaction-level failure semantics.
- SQL constraint violations causing statement/transaction failure.
- Deadlocks or serialization failures.
- `RollbackException`.
- Persistence errors at flush/commit.
- DB connection failures.
- Transactions already marked rollback-only.
- Indeterminate commit outcomes.

For these errors, the safe default is **never continuing to use the failing unit of work**.

### 3.4. Initial Decision Table

| Error | Always discard context? | Practical action |
| --- | --- | --- |
| `NoResultException` | Not per JPA solely due to this exception | Handle not-found, check framework transaction policy |
| `NonUniqueResultException` | Not per JPA solely due to this exception | Fix query/cardinality/invariant |
| `IllegalArgumentException` from query parameter | Depends on call; usually a programming bug | Fix code, do not retry blindly |
| `QueryTimeoutException` | Must verify statement/tx status | Stop/roll back if policy requires |
| `LockTimeoutException` | Must verify statement/tx status | Inspect lock, conditional rollback/retry |
| `OptimisticLockException` | **Never reuse failing transaction** | Roll back, fresh transaction/context |
| `PessimisticLockException` | **Never reuse failing transaction** | Roll back, analyze locking |
| DB `ConstraintViolationException` | Usually unsafe to continue | Roll back, classify constraint |
| Deadlock/serialization failure | **Transaction attempt failed** | Roll back, retry new unit of work if safe |
| `RollbackException` at commit | **Never assume attempt committed** | Verify outcome, do not reuse state |
| Connection lost during commit | Commit outcome may be indeterminate | Idempotency + reconciliation |

**An exception not marking rollback** does not imply every subsequent write in every runtime is safe. Decisions must still account for the transaction manager and DB driver.

---

## 4. Transaction-Scoped vs. Application-Managed Persistence Contexts

Persistence context scope dictates cleanup after failure.

### 4.1. Transaction-Scoped Context

In Jakarta EE:

```java
@PersistenceContext(
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
```

The context is normally bound to the transaction. Once the transaction finishes, that transaction-scoped context ends.

In Spring JPA, an injected EntityManager is normally a **proxy** delegating to the transaction-bound EntityManager/context, not a single application-wide persistence context singleton.

When a transaction fails and Spring/JTA rolls back, the framework releases transaction-bound resources according to its lifecycle.

### 4.2. Application-Managed Context

Java SE / `RESOURCE_LOCAL`:

```java
EntityManager em = emf.createEntityManager();
```

The application creates and must close the EntityManager. An application-managed EntityManager can span multiple transactions in normal workflows, **yet that is never a reason to reuse it after a serious failure**.

### 4.3. Extended Persistence Context

An extended context can preserve managed state across multiple transactions, such as in a stateful Jakarta EE component.

This demands an even clearer error-handling strategy: after rollback, entity objects and state held across steps may no longer align with the database. Understand container/provider rollback semantics rather than continuing a long wizard simply because the bean is still alive.

### 4.4. Do Not Use the Same Close Logic for Every EntityManager

| Context ownership | Who manages lifecycle? | On error |
| --- | --- | --- |
| Application-managed `emf.createEntityManager()` | Application | Roll back as needed, `close()` in `finally`, create new EM to retry |
| Spring-injected `@PersistenceContext` proxy | Spring | Let transaction infrastructure roll back/clean up; never `close()` proxy |
| Container-managed JTA EM | Container | Transaction manager owns it; never close container-managed EM manually |
| Extended PC | Container/component lifecycle | Needs explicit recovery strategy or ending conversation per container semantics |

---

## 5. Java Entity Objects Can Diverge from the Database After Rollback

Suppose the database currently contains:

```text
Order#101: status=DRAFT, version=3
```

Java code:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

order.confirm();
em.flush();
```

After flush:

```text
Java object:
  status=CONFIRMED
  version may have been adjusted by the provider

Database transaction (uncommitted):
  UPDATE status=CONFIRMED

Database committed state seen by other transactions:
  still DRAFT
```

Then a constraint failure happens on another operation and the transaction rolls back.

```text
Database committed state:
  status=DRAFT, version=3

Java reference "order":
  may still display CONFIRMED
  and version/generated state differing from the DB
```

### 5.1. Rollback Does Not Rewind the Java Heap

Database rollback reverts transactional changes in the DB; **it does not run a Java "undo all setters" pass** to restore every object to its starting fields.

Therefore never write:

```java
catch (RuntimeException ex) {
    tx.rollback();

    // Wrong if trusting this object reverted to DB state.
    if (order.getStatus() == OrderStatus.CONFIRMED) {
        sendConfirmation(order);
    }
}
```

### 5.2. IDs Generated Before Rollback

With `GenerationType.IDENTITY`, the provider may INSERT early to get the ID. After rollback, the Java object can still hold a generated ID while no corresponding row exists in the database.

```java
em.persist(newOrder);
em.flush();

Long generatedId = newOrder.getId();

em.getTransaction().rollback();

// generatedId may not point to any committed row.
```

Never treat an object holding an ID after rollback as proof the insert succeeded.

### 5.3. Version/Snapshot After Failure Is No Longer Authoritative

If an update fails due to an optimistic conflict, the object holds the stale version. If an UPDATE ran and then rolled back due to another error, the object may carry an altered in-memory version. Both cases require **re-reading from the DB in a new unit of work** before continuing.

### 5.4. Keep Input DTOs Instead of Failed Managed Instances

To retry, preserve the **business intent**:

```java
public record ConfirmOrderCommand(
    Long orderId,
    String requestId
) {
}
```

Never keep a managed `PurchaseOrder` from a failed transaction as the parameter for a new attempt.

---

## 6. `clear()` Does Not Cure a Rollback-Only Transaction

A common reflex:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    em.clear();
    em.persist(anotherEntity);
}
```

`em.clear()` detaches managed entities from the persistence context. It **does not**:

- Cancel rollback-only status.
- Clear a database aborted transaction state.
- Roll back SQL already sent within the transaction.
- Repair a broken JDBC connection.
- Guarantee the EntityManager is in a consistent state after every provider exception.
- Make commit succeed.

### 6.1. `clear()` Before Rollback Can Even Drop Pending Changes

In a normal transaction:

```java
order.confirm();
em.clear();
em.getTransaction().commit();
```

If not yet flushed, edits can be lost because the entity became detached. Once a transaction has failed, calling `clear()` is even less of a state-synchronization fix.

### 6.2. `clear()` Is Useful Elsewhere

`clear()` fits intentionally designed batch processing:

```java
em.flush();
em.clear();
```

to release managed references per batch **while the transaction and context are healthy**. Never mistake this batch pattern for a "remedy" for SQL failures.

---

## 7. `refresh()` Is Not a Post-Error Reset Button

`em.refresh(entity)` reloads the state of a **managed entity** from the database under JPA semantics.

```java
em.refresh(order);
```

Yet if the transaction is aborted or rollback-only:

- Refresh may emit SQL and fail again.
- The entity may already be detached.
- The DB transaction snapshot may not expose the latest version.
- Pending changes may be overwritten.
- The provider/context after a failed flush may be unsafe to continue.

### 7.1. When Is Refresh Appropriate?

When the persistence context **is valid**, the entity is managed, and the application intentionally discards unflushed edits to re-read DB state.

It is a **data-synchronization operation inside a healthy context**, not a fix for an aborted transaction.

### 7.2. Refresh After Rollback Does Not Solve Everything

Safer after serious failures:

```text
rollback -> discard context -> create new context
         -> find entity again -> re-evaluate
```

Never establish a rule that "after any exception, just call refresh."

---

## 8. `detach()` and `merge()` Do Not Restore Transactions

`em.detach(entity)` merely removes one object from management in that context. It fixes neither transaction nor DB state.

`em.merge(detached)` copies state from a detached object onto a managed instance in a suitable context. If an object was detached after rollback holding stale or questionable ID/version/field values, **merging can attempt to persist bad state**.

Wrong:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    em.getTransaction().rollback();

    // Never treat the failed object as data to write back.
    EntityManager next = emf.createEntityManager();
    next.merge(order);
}
```

This snippet also lacks a transaction and can overwrite changes from another transaction.

### 8.1. Merge Is Not Retrying Domain Logic

A safe retry should:

1. Receive a command holding identifiers and business intent.
2. Open a fresh transaction and context.
3. Load current entity state.
4. Revalidate business invariants.
5. Apply the command to the fresh managed entity.
6. Commit.
7. Retry only when the failure class and operation permit.

**Never equate "copying old Java fields back via merge" with "re-executing business logic against current data."**

---

## 9. `close()` and Factory Lifecycle

With an application-managed EntityManager:

```java
EntityManager em = emf.createEntityManager();

try {
    // Operations.
} finally {
    em.close();
}
```

After a failed unit of work, roll back if active and close the EntityManager.

`EntityManagerFactory` has a broader scope and usually remains healthy after an SQL failure in a single transaction. **You do not need to close the entire factory after every constraint violation.**

Conversely, if failure stems from bootstrap/config, a broad database outage, or a dead factory, handle it at the infrastructure level per application lifecycle.

### 9.1. Do Not Close Spring-Managed Proxies

In Spring:

```java
@PersistenceContext
private EntityManager em;
```

Never call `em.close()` to "reset" a request. The framework/transaction manager manages the lifecycle of the real EntityManager behind the proxy.

### 9.2. Do Not Manually Close Container-Managed JTA EMs

In Jakarta EE, the container owns the lifecycle of container-managed EntityManagers. On transaction failure, let JTA manage rollback and resource cleanup.

---

# Part I — Error Scenarios Requiring Stopping the Unit of Work

## 10. UNIQUE Violation: Transaction May No Longer Be Usable

Suppose the DB has:

```sql
CONSTRAINT uk_orders_tenant_code
    UNIQUE (tenant_id, order_code)
```

Application:

```java
em.persist(new PurchaseOrder(
    tenantId,
    "PO-100",
    customer
));

em.flush();
```

If `(tenantId, "PO-100")` already exists, the database rejects it per constraint semantics.

### 10.1. Mistake: Catching and Changing `orderCode` in the Old Transaction

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    order.setOrderCode("PO-101");
    em.flush();
}
```

This is risky because:

- The transaction may be rollback-only.
- PostgreSQL after an SQL error enters an aborted transaction state.
- The provider may retain pending insert/flush actions improperly.
- Errors can occur at commit rather than flush.
- Silently altering the code may violate user intent.

### 10.2. Proper Handling

- Roll back the failed attempt.
- Classify UNIQUE by constraint name/SQLSTATE.
- Return a business conflict if the code was user-chosen.
- If the code is server-generated and policy allows retries, generate a **new code in a new transaction/context**.
- Bound retry counts and ensure idempotency.

### 10.3. Pre-Checks Do Not Replace UNIQUE

Two transactions can both call `existsByCode()` and see `false`. DB UNIQUE remains the final safeguard. Never run a fresh pre-check inside an aborted transaction to "diagnose the cause."

---

## 11. Foreign Key Failure: Do Not Keep Attaching Old Entities

If the database rejects `customer_id` because the parent row does not exist:

```text
SQLSTATE 23503 (PostgreSQL): foreign_key_violation
```

Do not continue with:

```java
catch (PersistenceException ex) {
    customer = em.find(Customer.class, anotherId);
    order.setCustomer(customer);
    em.flush();
}
```

inside the same broken transaction.

Roll back, investigate reference data, tenant scope, and transaction ordering in a fresh unit of work, and make the right business decision.

### 11.1. Foreign Key Errors Can Be Logic Bugs, Not Bad Input

Examples:

- Parent entity not yet persisted due to missing cascade.
- `@JoinColumn` pointing to the wrong key.
- Concurrent bulk delete of the parent.
- User supplied a non-existent customer ID.
- Customer belongs to another tenant without proper application checks.
- Wrong migration schema/constraint.

Classify the root cause before returning HTTP 400, 404, 409, or 500.

---

## 12. NOT NULL/CHECK/Bean Validation: Fix Input in a New Attempt

If the DB rejects:

```text
23502 not_null_violation
23514 check_violation
```

or Bean Validation rejects:

```java
jakarta.validation.ConstraintViolationException
```

determine:

- Was the bad value submitted by the client?
- Was domain validation missed?
- Do mapping and schema align?
- Did a native/bulk SQL path bypass validation?
- Was a field set wrongly in Java code?

If validation failed purely **before joining a persistence transaction** without affecting any context, return the client error immediately. If it surfaced **during flush** and broke the transaction, roll back per policy.

### 12.1. Do Not Return the Same Error Code for Every Constraint

`org.springframework.dao.DataIntegrityViolationException` can wrap UNIQUE, FK, NOT NULL, or CHECK. One broad exception class is not enough to classify.

---

## 13. `OptimisticLockException`: Must Re-Read Fresh State

Entity:

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    @Version
    private Long version;

    private int quantity;

    // ...
}
```

Scenario:

```text
T1 reads Item#101 version=4, quantity=10
T2 reads Item#101 version=4, quantity=10

T1 updates quantity=9, COMMIT -> version=5

T2 updates from version=4
  -> UPDATE ... WHERE id=101 AND version=4
  -> 0 rows affected
  -> OptimisticLockException
```

### 13.1. Do Not "Fix Version" Manually

Wrong:

```java
catch (OptimisticLockException ex) {
    item.setVersion(item.getVersion() + 1);
    em.flush();
}
```

Versions are managed by the provider and the transaction is already impacted. Manually bumping the version breaks optimistic locking and silently overwrites another transaction's work.

### 13.2. Semantically Sound Retry

For a command "decrement quantity by 1":

```text
Attempt 1:
  read quantity=10, version=4
  attempt update -> optimistic conflict
  rollback/close

Attempt 2:
  new transaction/context
  read quantity=9, version=5
  check quantity >= 1
  apply decrement -> quantity=8
  commit
```

That means **recomputing against current state**, rather than merging an old object with `quantity=9` and pretending it was "one more decrement."

### 13.3. Sometimes Retrying Is Wrong

If a user is editing a document and another concurrent edit landed, auto-retrying could overwrite the other user's work. A better contract is reporting a conflict and letting the user reconcile.

---

## 14. Deadlock and Serialization Failure

PostgreSQL examples:

```text
40P01 = deadlock_detected
40001 = serialization_failure
```

The database may abort a transaction to break a deadlock or preserve isolation.

### 14.1. Retrying a Single Statement in the Old Transaction Is Wrong

```text
BEGIN
  UPDATE A
  UPDATE B -> deadlock
  catch
  UPDATE B again in same transaction  // Unsafe
```

The transaction already failed or was marked aborted. It must roll back.

### 14.2. Retry the Entire Unit of Work

```text
Attempt 1
  BEGIN
  read -> business logic -> write
  deadlock
  ROLLBACK / close

Bounded backoff + jitter

Attempt 2
  NEW BEGIN
  read fresh state -> rerun business logic -> write
  COMMIT
```

### 14.3. Why Must You Re-Read?

Between attempts, another transaction may have changed the state. Re-running an UPDATE from a stale snapshot can be wrong even if no deadlock recurs.

### 14.4. Lock Ordering

To reduce deadlocks:

- Lock entities in a deterministic order (e.g., ascending ID).
- Keep transactions short.
- Avoid HTTP calls inside transactions.
- Load and lock only necessary rows.
- Index update predicates properly.
- Measure lock waits and deadlock rates.

Retries are a bounded recovery mechanism, not a substitute for sound locking design.

---

## 15. Pessimistic Lock Failure and Lock Timeout

A transaction can request:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

JPA defines:

```java
jakarta.persistence.PessimisticLockException
jakarta.persistence.LockTimeoutException
```

### 15.1. Distinguish Outcomes

Under the JPA contract:

- `PessimisticLockException` signifies a lock failure causing the transaction to roll back.
- `LockTimeoutException` applies when the statement rolls back yet the transaction is not marked for rollback solely by that exception.

Even so, check provider, DB, transaction manager, and Spring rollback rules. Never rely on the exception name to skip checking transaction state.

### 15.2. Lock Wait Time Is Part of the Contract

If a user's order request requires fast responses, lock timeouts can be surfaced as temporary failures with retry guidance. Once a request passes its deadline, do not retry only to pile load onto the database.

### 15.3. Retry with a New Context When Rollback-Only

If the error triggered rollback-only, do not reuse the same `EntityManager` or managed entities. Open a new unit of work and re-check business conditions.

---

## 16. Query Timeout Does Not Guarantee the Transaction Remains Usable

Example:

```java
query.setHint(
    "jakarta.persistence.query.timeout",
    2_000
);
```

Providers may support hints depending on version. On query timeout, inspect:

- JPA exception type.
- DB SQLSTATE/error code.
- Transaction status.
- Spring rollback rules.
- Lock/query contention.
- Whether the statement was DML or read-only.
- Request deadline.

`QueryTimeoutException` carries statement-level semantics in JPA, yet **is no promise that every DB or framework allows safe subsequent writes after any real timeout**.

### 16.1. Do Not Repeatedly Retry a Slow Query

If SQL lacks an index or fetches too wide a graph, the same query will keep timing out. Fix query plans, pagination, indexes, query shape, and SLAs.

---

## 17. `TransactionRequiredException`: Transaction Boundary Error

In `RESOURCE_LOCAL`:

```java
EntityManager em = emf.createEntityManager();

PurchaseOrder order =
    em.find(PurchaseOrder.class, id);

order.confirm();

em.flush(); // No active appropriate transaction.
```

May throw:

```java
jakarta.persistence.TransactionRequiredException
```

This is normally a **transaction boundary error**, not a transient glitch to retry with the same code.

### 17.1. How to Fix

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    order.confirm();

    em.getTransaction().commit();

} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

With Spring/JTA, the framework/container owns transactions. Never call `getTransaction()` on a container-managed EntityManager.

### 17.2. Do Not Use `@Transactional` Without Verifying Proxy Execution

In Spring proxy-based mode, self-invocation:

```java
this.confirmOrder(id);
```

may bypass `@Transactional` on the called method. Structure services to route through proxies or use programmatic transaction APIs.

---

# Part II — Designing Safe Recovery

## 18. Resource-Local: One EntityManager per Attempt

A clean pattern:

```java
public final class OrderCommandExecutor {

    private final EntityManagerFactory emf;

    public OrderCommandExecutor(
            EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void confirm(Long orderId) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            PurchaseOrder order =
                em.find(PurchaseOrder.class, orderId);

            if (order == null) {
                throw new OrderNotFoundException(orderId);
            }

            order.confirm();

            // May catch SQL/optimistic lock failures at flush.
            em.flush();

            // May also fail at commit.
            em.getTransaction().commit();

        } catch (RuntimeException ex) {
            try {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
            } catch (RuntimeException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }

            throw ex;

        } finally {
            em.close();
        }
    }
}
```

Illustrative domain exception:

```java
public class OrderNotFoundException
        extends RuntimeException {

    public OrderNotFoundException(Long id) {
        super("Order not found: " + id);
    }
}
```

### 18.1. Why Use a Separate EM per Attempt?

- Isolates pending changes/snapshots of the old attempt.
- Avoids stale entity objects from rollbacks.
- Gives clear rollback/close ownership.
- Prevents sharing EntityManagers across threads.
- Allows retries to re-read fresh business state.

### 18.2. Rollback Can Fail Too

When a connection drops, `rollback()` can throw an additional exception. Never let a rollback failure accidentally mask the primary cause. Use `addSuppressed` or controlled detailed logging.

### 18.3. Closing Must Also Be Managed

With application-managed EMs, always `close()` in `finally`. If `close` can fail and preserving the root cause matters, use cleanup helpers recording suppressed exceptions or proper logging. The brief snippet above does not handle every combination of cleanup failures.

### 18.4. Never Roll Back an Already Committed Transaction

Roll back only while the transaction is active per the API. After commit succeeds, handle failures in non-database notifications separately rather than trying to "roll back" the DB.

---

## 19. Upgrading the Pattern to Preserve the Primary Exception

Helpers can perform controlled cleanup:

```java
private static void rollbackIfActive(
        EntityManager em,
        RuntimeException primary) {

    try {
        if (em.isOpen() &&
                em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
    } catch (RuntimeException rollbackError) {
        primary.addSuppressed(rollbackError);
    }
}
```

And:

```java
private static void closeSafely(
        EntityManager em,
        RuntimeException primary) {

    try {
        if (em.isOpen()) {
            em.close();
        }
    } catch (RuntimeException closeError) {
        primary.addSuppressed(closeError);
    }
}
```

These helpers are for **application-managed `RESOURCE_LOCAL`**; they never imply applications should close Spring/JTA-managed EMs.

### 19.1. Do Not Catch Only `PersistenceException`

Application code can throw `IllegalStateException`, `IllegalArgumentException`, validation runtime exceptions, or domain exceptions inside a transaction. To roll back the entire attempt reliably, `catch (RuntimeException)` at the unit-of-work boundary covers standard Java runtime failures.

Error-level failures (`OutOfMemoryError`, etc.) require dedicated lifecycle handling and should never be "swallowed to retry."

### 19.2. Never Turn Every `RuntimeException` into Retriable

`RuntimeException` is right for ensuring rollback/cleanup, **not as a blanket retry condition**. Retry eligibility must be much narrower.

---

## 20. JTA: Use the Transaction Manager, Not `em.getTransaction()`

In Jakarta EE:

```java
@Stateless
public class OrderJtaService {

    @PersistenceContext
    private EntityManager em;

    public void confirm(Long orderId) {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new OrderNotFoundException(orderId);
        }

        order.confirm();
    }
}
```

Transactions are coordinated by the container per component configuration. On persistence failure, let the container/JTA handle rollback.

### 20.1. Mark Rollback-Only When Needed

In a JTA component with access to transaction facilities, the application can request rollback:

```java
@Resource
private jakarta.transaction.TransactionSynchronizationRegistry registry;

public void failTransaction() {
    registry.setRollbackOnly();
}
```

An appropriate transaction must be active; this only illustrates the API. `setRollbackOnly()` does not recover the transaction—it forbids it from committing.

### 20.2. Do Not Call `em.close()`

A container-managed `@PersistenceContext` EntityManager is not under manual application close ownership.

### 20.3. Extended Persistence Contexts Need Special Design

With an extended PC, long workflows hold entity objects across multiple transactions. After rollback or state inconsistency, you cannot simply proceed to the next step as if nothing failed. You may need to discard the conversation/stateful component, reload all state, or start a fresh workflow per container semantics.

---

## 21. Spring `@Transactional`: Let the Framework End Failed Attempts

Spring Data JPA example:

```java
@Service
public class OrderCommandService {

    private final PurchaseOrderRepository orders;

    public OrderCommandService(
            PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirm(Long orderId) {
        PurchaseOrder order =
            orders.findById(orderId)
                .orElseThrow(
                    () -> new OrderNotFoundException(orderId)
                );

        order.confirm();
    }
}
```

When an exception matching Spring's rollback policy escapes, the transaction interceptor rolls back when the method exits and owns the transaction.

### 21.1. Never Hold an EntityManager Across Requests

Injecting an EntityManager proxy into a singleton service does not mean all requests share one persistence context. The proxy routes to the context bound to the active transaction/thread.

Never store an application-managed EntityManager reference inside a singleton accessed by multiple requests/threads; `EntityManager` is not thread-safe.

### 21.2. Never Catch SQL Exceptions and Keep Looping Inside `@Transactional`

Wrong:

```java
@Transactional
public void importBatch(List<ItemInput> items) {
    for (ItemInput input : items) {
        try {
            repository.saveAndFlush(
                toEntity(input)
            );
        } catch (DataIntegrityViolationException ex) {
            // Dangerous: transaction may be rollback-only/aborted.
            continue;
        }
    }
}
```

### 21.3. Change Batch Strategy If Failing Items Must Be Skipped

Options depending on use case:

- A separate transaction per item or chunk.
- Stage data and validate/merge inside the database.
- Database-native `ON CONFLICT` if business semantics allow.
- Savepoints/nested transactions **only when supported by the transaction manager, driver, and provider and verified by tests**.
- Record per-item errors into an independent result structure.
- Never reuse a failed context across items.

---

## 22. `UnexpectedRollbackException`: Outer Transactions Cannot "Rescue" Inner Failures

Example:

```java
@Transactional
public void process() {
    try {
        innerService.updateSomething();
    } catch (RuntimeException ex) {
        log.warn("Inner failed", ex);
    }

    // Caller thinks processing continues normally.
    repository.save(otherEntity);
}
```

If `innerService` caused the shared transaction to be marked rollback-only, outer `process()` cannot commit even though it caught the exception.

When Spring attempts commit:

```text
UnexpectedRollbackException
```

### 22.1. Distinguish Two Cases

- **Exception did not impact the transaction:** handling the branch in the same transaction may work if JPA/DB/framework semantics allow.
- **Transaction is already rollback-only:** never continue as if it can commit.

### 22.2. Do Not Rely on Unconditional `noRollbackFor`

You can configure rollback rules for **domain exceptions that do not corrupt the transaction**, yet once the database is rollback-only or aborted, `noRollbackFor` will not restore health.

### 22.3. Do Not Call `REQUIRES_NEW` via `this.method()`

In Spring proxy-based mode, self-invocation bypasses transaction advice. To isolate transactions, use another bean/proxy or `TransactionTemplate` and test the real boundary.

---

## 23. Spring `TransactionTemplate` for Retrying in a Fresh Transaction

When retrying verified transient failures, `TransactionTemplate` can orchestrate each attempt:

```java
@Service
public class InventoryAdjustService {

    private final TransactionTemplate transactions;
    private final InventoryRepository items;

    public InventoryAdjustService(
            PlatformTransactionManager manager,
            InventoryRepository items) {

        this.transactions = new TransactionTemplate(manager);
        this.items = items;
    }

    public void decrement(Long itemId) {
        RuntimeException last = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                transactions.executeWithoutResult(status -> {
                    InventoryItem item = items.findById(itemId)
                        .orElseThrow();

                    item.decrementOne();
                });

                return;

            } catch (RuntimeException ex) {
                if (!RetryClassifier.isRetryable(ex)) {
                    throw ex;
                }

                last = ex;

                if (attempt == 3) {
                    throw ex;
                }

                backoff(attempt);
            }
        }

        throw last;
    }

    private static void backoff(int attempt) {
        // Placeholder: real code needs bounded exponential backoff
        // with jitter, deadlines, and interruption handling.
    }
}
```

This is an **illustrative skeleton**: `InventoryRepository`, `InventoryItem.decrementOne()`, and `RetryClassifier` must be implemented in your project.

### 23.1. Preconditions Before Using This Skeleton

- The caller **must not hold an accidental outer transaction** that pulls every `execute` into the same shared transaction. If isolation is required, configure appropriate propagation (e.g., `REQUIRES_NEW`) with its trade-offs.
- `RetryClassifier` must permit only a **verified** set of transient errors.
- Never send emails or payments mid-attempt.
- Each transaction gets its own fresh persistence context and managed state.
- Deadlines and resource limits are enforced.
- Never turn "retry 3 times" into a blanket rule for every endpoint.

### 23.2. Why Should the Retry Wrapper Sit Outside the Transaction?

So each attempt follows:

```text
start tx -> work -> fail -> rollback/cleanup
           |
           v
       backoff outside tx
           |
           v
start new tx -> reload -> work -> commit
```

Backing off **inside a transaction** holds connections, locks, and resources longer without fixing the broken state.

---

## 24. Retries Must Enforce Idempotency Checks

A business flow may perform several steps:

```text
1. Decrement stock
2. Create order
3. Call payment gateway
4. Commit database
```

If step 4 fails and the entire flow retries, the payment gateway can be invoked a second time.

### 24.1. Common Solutions

- Store `requestId` or an idempotency key with a UNIQUE constraint.
- Persist request state in the database.
- Isolate external effects into a dedicated workflow.
- Use a transactional outbox to store event intent in the same transaction.
- Deduplicate consumers by event ID.
- Reconcile outcomes when connections drop around commit.

### 24.2. UNIQUE Conflicts Are Not Necessarily Retriable

If two requests share an idempotency key—one succeeded and the second hits a conflict inserting—look up request state per the idempotency contract rather than retrying INSERT infinitely.

### 24.3. Transactional Outbox Differs from After-Commit Callbacks

`@TransactionalEventListener(AFTER_COMMIT)` or JTA `afterCompletion(COMMITTED)` avoids firing events on rollback, yet a process crash right after DB commit can lose in-memory notifications.

An outbox stores event intent **in the same transaction** as business state, letting a worker deliver events with retries/idempotency.

---

# Part III — Difficult Post-Error Scenarios

## 25. Flush Ran Yet Commit Later Rolled Back

Example:

```java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.confirm();

em.flush(); // UPDATE already sent within transaction.

// Another operation causes a CHECK/FOREIGN KEY violation.
em.persist(invalidEntity);
em.flush(); // Exception.

em.getTransaction().rollback();
```

After rollback:

- The DB does not keep `order.confirm()`.
- Java's `order` may still hold `status=CONFIRMED`.
- Version/generated values must not be treated as proof the DB committed.
- A new attempt must re-read the entity.

### 25.1. Do Not Emit Business Events Based on In-Memory Object State

Never do:

```java
if (order.getStatus() == OrderStatus.CONFIRMED) {
    publisher.publishEvent(new OrderConfirmed(orderId));
}
```

after a failed attempt. Java state does not reflect commit outcomes.

### 25.2. Lifecycle Callbacks Do Not Prove Commit

`@PostPersist`, `@PostUpdate`, and `@PostRemove` can run at flush before commit. If the transaction rolls back, the callback already executed while the data never committed.

Side effects need transaction-aware mechanisms/outboxes; never send critical emails inside JPA callbacks.

---

## 26. Failed Bulk JPQL / Native DML

Example:

```java
em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = i.quantity - :amount
    WHERE i.id = :id
    """
)
.setParameter("amount", amount)
.setParameter("id", id)
.executeUpdate();
```

Bulk DML normally bypasses managed-entity dirty checking, leaving L1 entities stale even when SQL succeeds. If the DML **fails**, the transaction can also become rollback-only/aborted.

### 26.1. Do Not Fix Stale L1 with `refresh` After a Failed Transaction

After a bulk failure:

```text
rollback -> discard context -> new transaction/context
         -> reload state
```

### 26.2. Successful Bulk Updates Still Need a Sync Plan

If DML succeeds while the context still holds an entity with that ID, `em.find(id)` may return stale state. While the transaction is healthy, use `refresh`, `clear`, or a fresh context intentionally.

Distinguish **stale state after a successful bulk update** from **a failed context after an SQL error**; recovery strategies differ.

---

## 27. Query Failed Yet Transaction Need Not Be Discarded

Some query errors do not break the transaction:

```java
try {
    em.createQuery(
        """
        SELECT o FROM PurchaseOrder o
        WHERE o.orderCode = :code
        """,
        PurchaseOrder.class
    )
    .setParameter("code", "UNKNOWN")
    .getSingleResult();

} catch (NoResultException ex) {
    // Can be handled as not found.
}
```

In pure JPA code, a not-found exception does not mean the transaction is broken.

### 27.1. Still Check the Spring Layer

If the exception propagates out of a Spring `@Transactional` method, default rollback rules for unchecked exceptions can alter transaction outcome. When modeling absence as a normal result rather than an error, return an appropriate `Optional` or DTO.

### 27.2. Do Not Compare with SQL Errors

`NoResultException` differs from an `SQLException` coming from the database. After an SQL error—especially in PostgreSQL—the transaction can be aborted. Never use "a query threw an exception and I caught it" to justify ignoring flush failures.

---

## 28. L1 Cache Can Mask Data After Rollback

Suppose before transaction failure:

```java
InventoryItem item =
    em.find(InventoryItem.class, id);

item.changeQuantity(0);
```

After rollback, an object reference may still hold `quantity=0`. If the application reads it from a self-managed cache or long-lived state holder, the UI can show uncommitted data.

### 28.1. EntityManager Is Not an Application Cache

Never keep a global singleton EntityManager or share managed entities across threads. Persistence contexts have defined scopes, and `EntityManager` is not thread-safe.

### 28.2. DTOs Can Also Be Stale, Though Less Dangerous

A DTO built from failed managed state can hold wrong values like any Java object, though it will not dirty-check or write back to the DB. Still, never return that DTO as a "success response" if the transaction rolled back.

### 28.3. Evicting L2 Does Not Reset Failed L1 State

```java
emf.getCache().evict(InventoryItem.class, id);
```

affects the shared cache, **not Java managed instances in L1**. Nor does it heal an aborted transaction.

---

## 29. Unknown Commit Outcome: Do Not Assume Rollback

Scenario:

```text
Application sends COMMIT
          |
          v
Database may commit
          |
          X  connection lost
          |
          v
Application did not receive success response
```

When connection drops at the commit boundary, you may not know whether the DB committed.

### 29.1. Distinguish Three States

1. **Confirmed committed**: execute only post-success logic.
2. **Confirmed rolled back**: may plan a fresh attempt per policy.
3. **Outcome unknown**: requires reconciliation/idempotency; never blindly retry creates or payments.

### 29.2. Idempotency Key Example

```sql
CREATE TABLE command_requests (
    request_id VARCHAR(64) PRIMARY KEY,
    operation VARCHAR(100) NOT NULL,
    outcome VARCHAR(32) NOT NULL
);
```

Persist the idempotency record and business update in one transaction when appropriate. If the commit response is lost, the caller can query `request_id` to reconcile.

### 29.3. Do Not Think "`rollback()` After Connection Loss Definitely Undoes Work"

If the database already committed, calling rollback on a new or broken connection **cannot revert the committed transaction**. This is why commands with external effects require idempotency and reconciliation mechanisms.

---

# Part IV — Observability and Testing

## 30. Read Root Causes Before Deciding

An exception chain may look like:

```text
TransactionSystemException
    -> RollbackException
        -> PersistenceException
            -> Hibernate ConstraintViolationException
                -> SQLException SQLSTATE=23505
```

Looking only at the outermost layer makes it easy to misclassify as "transaction failed, retry." Yet the root cause is a UNIQUE duplicate, where retrying the same key normally won't help.

### 30.1. Cause-Chain Traversal Helper

```java
public final class Causes {

    private Causes() {
    }

    public static <T extends Throwable> T findCause(
            Throwable error,
            Class<T> type) {

        for (Throwable current = error;
                current != null;
                current = current.getCause()) {

            if (type.isInstance(current)) {
                return type.cast(current);
            }
        }

        return null;
    }
}
```

Example:

```java
SQLException sql = Causes.findCause(
    error, SQLException.class
);

if (sql != null) {
    String sqlState = sql.getSQLState();
    int vendorCode = sql.getErrorCode();
}
```

### 30.2. `SQLException.nextException` Can Be Crucial

A JDBC batch failure can link extra exceptions via `SQLException.getNextException()`, not just `Throwable.getCause()`. Production classifiers may need to safely walk both chains.

### 30.3. PostgreSQL Reference SQLSTATEs

| SQLSTATE | Type | Handling direction |
| --- | --- | --- |
| `23505` | UNIQUE violation | Business conflict, roll back |
| `23503` | FOREIGN KEY violation | Check references |
| `23502` | NOT NULL violation | Input/mapping |
| `23514` | CHECK violation | Invariant/validation |
| `40001` | Serialization failure | Retry new transaction if safe |
| `40P01` | Deadlock detected | Bounded retry in new transaction |
| `42P01` | Undefined table | Fix migration/schema |
| `42703` | Undefined column | Fix mapping/migration |
| Class `08` | Connection exception | Determine phase/commit outcome |

These codes are **PostgreSQL-specific**; never apply the exact table to MySQL, Oracle, or SQL Server.

---

## 31. Logging to Investigate Failed Contexts

A helpful log entry might contain:

```text
operation=confirmOrder
requestId=...
attempt=1
transactionPhase=flush
exceptionClass=...
rootCauseClass=...
sqlState=23505
constraint=uk_orders_tenant_code
rollbackAttempted=true
retryAllowed=false
```

Record:

- Correlation/request ID.
- Operation name.
- Transaction phase: query, flush, commit, rollback.
- Exception class / cause chain.
- SQLSTATE / vendor code when present.
- Constraint name when present.
- Retry attempt count.
- Whether commit/rollback was confirmed or outcome is unknown.
- Entity type and business ID when policy permits.

Never log raw SQL or bind values containing emails, tokens, or payment data by default.

### 31.1. `isOpen=true` Is Not a Health Metric

Seeing after an exception:

```text
EntityManager.isOpen=true
```

must never serve as telemetry indicating a safe context. Log transaction status and cause/outcome instead.

### 31.2. Do Not Log "Saved Successfully" Before Commit

`persist()` or `flush()` does not guarantee commit. Business success logs belong after a confirmed committed outcome, or via in-transaction outbox/auditing depending on requirements.

---

## 32. Integration Test: Rollback Does Not Revert Java Objects

`RESOURCE_LOCAL` test with a real database:

```java
@Test
void rollbackDoesNotUndoJavaFieldMutations() {
    Long id = createDraftOrderFixture();

    EntityManager em = emf.createEntityManager();
    PurchaseOrder order;

    try {
        em.getTransaction().begin();

        order = em.find(PurchaseOrder.class, id);
        order.confirm();

        // Start operation, then decide to roll back.
        em.getTransaction().rollback();

        // Inspects Java state only; never use to infer
        // the database committed.
        assertEquals(
            OrderStatus.CONFIRMED,
            order.getStatus()
        );

    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        PurchaseOrder persisted =
            verify.find(PurchaseOrder.class, id);

        assertEquals(
            OrderStatus.DRAFT,
            persisted.getStatus()
        );

    } finally {
        verify.close();
    }
}
```

`createDraftOrderFixture()` is a test helper that creates a `DRAFT` order, commits in a separate transaction, and returns the ID. The fixture's EntityManager must be closed before the test.

**Key point proven:** Java object mutations do not disappear on DB rollback; committed state must be verified in a fresh context.

---

## 33. Integration Test: SQL UNIQUE Failure Followed by Rollback

Suppose entity `Customer` has unique key `(tenant_id, normalized_email)`.

### 33.1. Fixture

```java
private static Long createCustomerFixture(
        EntityManagerFactory emf,
        Long tenantId,
        String normalizedEmail) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Customer customer = new Customer(
            tenantId,
            normalizedEmail,
            "Example User"
        );

        em.persist(customer);
        em.flush();

        Long id = customer.getId();

        em.getTransaction().commit();
        return id;

    } catch (RuntimeException ex) {
        rollbackIfActive(em);
        throw ex;

    } finally {
        em.close();
    }
}

private static void rollbackIfActive(EntityManager em) {
    if (em.isOpen() &&
            em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
}
```

### 33.2. Test Behavior

```java
@Test
void failedUniqueInsertDoesNotBecomeSecondCommittedRow() {
    Long tenantId = 20L;
    String email =
        "duplicate-" + UUID.randomUUID() + "@example.test";

    createCustomerFixture(emf, tenantId, email);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        RuntimeException error = assertThrows(
            RuntimeException.class,
            () -> {
                em.persist(new Customer(
                    tenantId, email, "Duplicate"
                ));

                em.flush();
                em.getTransaction().commit();
            }
        );

        assertTrue(isPostgresUniqueViolation(error));

    } finally {
        rollbackIfActive(em);
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        Long count = verify.createQuery(
            """
            SELECT COUNT(c)
            FROM Customer c
            WHERE c.tenantId = :tenant
              AND c.normalizedEmail = :email
            """,
            Long.class
        )
        .setParameter("tenant", tenantId)
        .setParameter("email", email)
        .getSingleResult();

        assertEquals(1L, count);

    } finally {
        verify.close();
    }
}
```

### 33.3. PostgreSQL Classifier

```java
private static boolean isPostgresUniqueViolation(
        Throwable error) {

    SQLException sql = Causes.findCause(
        error, SQLException.class
    );

    return sql != null &&
        "23505".equals(sql.getSQLState());
}
```

This test depends on PostgreSQL SQLSTATE. Exception timing can vary across ID generation/flush/commit, so `assertThrows` wraps all three steps.

### 33.4. What the Test Must Not Do

Never try calling `em.persist()` again **inside the failed transaction** to "save" it. Roll back/close and verify the database with a fresh EntityManager.

---

## 34. Integration Test: Optimistic Conflict and Fresh Context

Scenario:

```text
EM A reads Order#101 version=1
EM B reads Order#101 version=1
EM A confirms, commits -> version=2
EM B confirms, flushes -> optimistic conflict
EM B rolls back/closes
EM C reads -> A's committed state
```

Test skeleton:

```java
@Test
void optimisticFailureMustNotReuseStaleInstance() {
    Long orderId = createDraftOrderFixture();

    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    PurchaseOrder stale;

    try {
        emA.getTransaction().begin();
        emB.getTransaction().begin();

        PurchaseOrder winner =
            emA.find(PurchaseOrder.class, orderId);

        stale = emB.find(PurchaseOrder.class, orderId);

        winner.confirm();
        emA.getTransaction().commit();

        stale.confirm();

        RuntimeException conflict = assertThrows(
            RuntimeException.class,
            () -> {
                emB.flush();
                emB.getTransaction().commit();
            }
        );

        assertTrue(isOptimisticFailure(conflict));

    } finally {
        rollbackIfActive(emB);
        rollbackIfActive(emA);
        emB.close();
        emA.close();
    }

    EntityManager fresh = emf.createEntityManager();

    try {
        PurchaseOrder current =
            fresh.find(PurchaseOrder.class, orderId);

        assertEquals(
            OrderStatus.CONFIRMED,
            current.getStatus()
        );

    } finally {
        fresh.close();
    }
}
```

Where:

- `createDraftOrderFixture()` creates a valid order and commits before the test.
- `isOptimisticFailure()` is a test classifier based on `OptimisticLockException` / provider-specific cause chains.
- Run on the target JPA provider/DB; certain isolation/locking configurations can alter outcomes between two transactions.
- Never auto-retry using `merge(stale)`. New commands must re-read and re-evaluate.

---

## 35. Integration Test: Spring Rollback-Only After Inner Error

A Spring integration test can verify:

```text
Outer transaction starts
    |
    v
Inner @Transactional REQUIRED joins
    |
    v
Inner throws RuntimeException
    |
    v
Spring marks rollback-only
    |
    v
Outer catches exception and returns normally
    |
    v
Outer commit -> UnexpectedRollbackException
```

### 35.1. Test Conditions

- Outer/inner pass through real Spring proxies.
- Inner uses `REQUIRED` propagation.
- The exception triggers Spring's rollback policy.
- The test method has no outer `@Transactional` altering transaction boundaries.
- Inspect DB state using a fresh transaction/context.

### 35.2. Do Not Mistake This for a Plain JDBC Connection Error

The error surfaces at commit, yet its cause is a component marking the transaction rollback-only. Trace back to the **first exception** and propagation flow.

---

## 36. Testing That Query Exceptions Do Not Always Break the Transaction

In a healthy JPA `RESOURCE_LOCAL` transaction, `NoResultException` can be handled as not found:

```java
@Test
void noResultDoesNotAutomaticallyMeanBrokenTransaction() {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        assertThrows(
            NoResultException.class,
            () -> em.createQuery(
                """
                SELECT o
                FROM PurchaseOrder o
                WHERE o.orderCode = :code
                """,
                PurchaseOrder.class
            )
            .setParameter("code", "UNKNOWN-" + UUID.randomUUID())
            .getSingleResult()
        );

        // Under the JPA contract, NoResultException alone
        // does not mark the transaction for rollback.
        assertFalse(
            em.getTransaction().getRollbackOnly()
        );

        em.getTransaction().rollback();

    } finally {
        em.close();
    }
}
```

This test proves **you should not apply a blanket rule that "every JPA exception breaks the transaction."**

### 36.1. Why Does the Test Still Roll Back?

That is test/fixture cleanup choice, not because `NoResultException` forced aborting the transaction. Distinguish exception semantics from test policy.

### 36.2. Spring Has a Different Rollback Policy

When an unchecked exception escapes a `@Transactional` method, Spring may roll back even though the JPA exception itself does not mandate it. Integration tests must target the real transaction framework.

---

## 37. Testing Errors and Recovery with SQLSTATE

When the DB reports a deadlock or serialization failure:

```text
Attempt 1:
  SQLSTATE 40P01 / 40001
  rollback/close

Attempt 2:
  new EntityManager
  new transaction
  reload current state
  business operation
  commit
```

Tests can coordinate locks/threads/latches to trigger a specific deadlock, though deadlock tests are sensitive to DB/transaction scheduling. Never rely on `Thread.sleep()` expecting the scheduler to produce identical interleaving every run.

To test retry mechanics cleanly, you can mock the **retry classifier** and transaction executor to assert attempt counts, while testing real transaction boundaries in separate integration tests.

### 37.1. Verify Bounded Retries

Tests should verify:

- Only allowlisted errors are retried.
- UNIQUE/mapping/validation failures are never retried.
- Each attempt uses a fresh context/transaction.
- No duplicate side effects occur.
- Retries stop once the deadline or attempt budget runs out.
- The final exception propagates on failure.

---

# Part V — Production Design Rules

## 38. Distinguishing Application Failures from Infrastructure Failures

| Error | Recoverable inside same tx? | Strategy |
| --- | --- | --- |
| Not-found handled as a branch | Possible, per JPA/tx policy | Return Optional/404 |
| Query parameter typo | Do not "recover"; fix code | Fail fast |
| Invalid mapping/bootstrap | No | Fix metadata/configuration |
| DB UNIQUE violation | Never continue failed tx | Roll back, conflict |
| FK/CHECK/NOT NULL violation | Never continue failed tx | Roll back, fix input/model |
| Optimistic lock conflict | No | Roll back, re-read/reconcile |
| Deadlock/serialization failure | No | Roll back, bounded retry in new tx |
| Query timeout | Verify status | Query plan / timeout policy |
| Lock timeout | Verify status | Reduce contention / retry |
| Connection loss during commit | Outcome unknown | Idempotency / reconcile |
| Rollback-only transaction | Attempt cannot commit | End with rollback |
| Spring inner `REQUIRED` failure | Cannot "swallow" rollback-only | Fix propagation / control flow |

### 38.1. Never Guess Safe State

If you do not know how a failure impacted the persistence context, **never continue mutating or flushing with that context**.

### 38.2. Never Use "Catch Exception and Continue" as a Retry Policy

This pattern ignores rollback, DB state, and business invariants. Use unit-of-work boundaries with clear ownership.

### 38.3. Separate Exception Classification from Transaction Orchestration

A classifier can report:

```text
class = DUPLICATE_KEY
retryable = false
http = 409
```

while the transaction executor enforces rollback and cleanup. Never mix exception-chain walking with new `em.persist()` calls inside the same catch block.

---

## 39. Checklist Before Deciding to Reuse or Retry

1. Did the exception come from JPA API, provider, JDBC, or a Spring wrapper?
2. Is there a clear root cause?
3. What are the SQLSTATE and vendor code?
4. Did the failure occur at query, flush, or commit?
5. Is the transaction marked rollback-only?
6. Did the database confirm rollback or commit?
7. If connection dropped at commit, is the outcome unknown?
8. Did an SQL error put the transaction in an aborted state?
9. What does `EntityManager.isOpen()` actually guarantee in this scenario?
10. Were managed objects' fields/IDs/versions modified prior to rollback?
11. Are there unflushed pending changes?
12. Is `clear` being misused to mask an SQL error?
13. Is someone calling `refresh` on an unrecovered transaction?
14. Is someone calling `merge` on a detached entity from a failed attempt?
15. Can the application-managed EM be rolled back and closed?
16. In Spring/JTA, who owns the EntityManager lifecycle?
17. Is this an extended persistence context needing conversation reset?
18. Does the exception belong to `NoResultException`/cardinality?
19. Did framework `@Transactional` mark rollback independently?
20. Is there an optimistic version conflict?
21. Is there a pessimistic lock/deadlock/serialization failure?
22. Does the retry classifier use an explicit allowlist?
23. Are attempt limits, deadlines, and backoff configured?
24. Does retrying use a new transaction/context?
25. Does retrying reload current state?
26. Can the business operation be made idempotent?
27. Were external emails/payments/messages sent in the old attempt?
28. Are outbox/inbox/idempotency keys needed?
29. Are operation, correlation, phase, and outcome logged?
30. Do tests verify rollback and committed state using a fresh context?
31. Are failures tested at both flush and commit?
32. Are raw SQL and bind values kept out of public APIs?
33. Are tests run against the real provider and database?
34. Can you explain clearly **why** continuing is safe—or should you stop?

---

## 40. Common Misconceptions

### "`EntityManager.isOpen()` returns true, so I can continue"

False. `isOpen` confirms neither transaction health, JDBC state, nor pending managed state.

### "`isActive()` means the transaction can commit"

False. An active transaction can still be rollback-only.

### "Rollback automatically undoes all Java setters"

False. Database rollback does not rewind the Java heap.

### "`clear()` fixes every persistence context error"

False. `clear()` detaches entities; it does not reset rollback-only or SQL aborted transactions.

### "`refresh()` solves all stale-state cases after rollback"

False. Refresh can issue SQL, requires a managed instance and valid context, and does not repair failed transactions.

### "`merge()` is a safe retry for detached entities"

False. Merge can copy stale state into a fresh managed entity and overwrite changes from another transaction.

### "Close `EntityManagerFactory` after any SQL exception"

False. Factories are long-lived; a constraint violation in one transaction does not break the entire factory.

### "Spring `@PersistenceContext` proxy must be closed manually"

False. Spring manages lifecycle; never close the proxy as if it were an application-managed EM.

### "`NoResultException` always rolls back the entire transaction"

Not under the standalone JPA exception contract. However, Spring rollback rules can differ when an unchecked exception escapes a transactional method.

### "`QueryTimeoutException` is always safe to continue"

False unless DB, driver, and framework transaction statuses have been verified.

### "`OptimisticLockException` can be fixed by incrementing `@Version` manually"

False. Versions are managed by the provider and require business reconciliation.

### "After deadlock, retry the same statement in the same transaction"

False. The failed transaction must roll back; new attempts need a fresh context and transaction.

### "Connection lost at commit means rollback"

Uncertain. Commit outcome may be unknown.

### "If the transaction committed and the post-commit email failed, roll back the DB"

False. The DB commit is done; side-effect failure is a separate workflow needing retry/outbox.

### "Every `PersistenceException` is retriable"

False. Permanent mapping, schema, SQL, and validation bugs cannot be fixed by retrying.

---

## 41. Scenario Exercises with Solutions

### Exercise 1. EM Still Open After UNIQUE Violation

**Scenario:** `em.flush()` throws a UNIQUE violation; `em.isOpen()` remains `true`.

**Answer:** Do not conclude the context is safe. Roll back/close the application-managed EM and classify the business conflict. Do not try inserting again in the same failed transaction.

### Exercise 2. Entity Has an ID Yet Transaction Rolled Back

**Answer:** An ID generated before commit does not prove the row committed. Verify the database using a fresh context; never treat that object as a guaranteed persisted entity.

### Exercise 3. `em.clear()` After `SQLException`

**Answer:** Clear does not reset DB aborted state or transaction rollback-only. Roll back and clean up.

### Exercise 4. `em.refresh(order)` After Failed Flush

**Answer:** Not a universal fix. The transaction may be unable to execute SQL; use a fresh context after rollback.

### Exercise 5. `em.merge(detached)` After Optimistic Conflict

**Answer:** Can overwrite with stale state. Open a new transaction, load current state, and re-evaluate the command.

### Exercise 6. `NoResultException` in JPA `RESOURCE_LOCAL`

**Answer:** Normally this exception alone does not mark rollback. Handle not-found per contract, while separating framework transaction policies.

### Exercise 7. Spring `@Transactional` Method Throws `NoResultException` Outward

**Answer:** Spring's default rollback rules for unchecked exceptions may mark rollback. The JPA contract does not override Spring's behavior.

### Exercise 8. Lock Timeout in Spring

**Answer:** Do not assume from the JPA class name that the transaction is definitely healthy. Check transaction manager/DB state; roll back/retry per policy if needed.

### Exercise 9. Optimistic Conflict

**Answer:** Roll back, fresh context, re-read version/state, and reconcile. Never edit version manually.

### Exercise 10. Deadlock SQLSTATE 40P01

**Answer:** Bounded retry of the entire transaction using a fresh context after rollback.

### Exercise 11. Serialization Failure 40001

**Answer:** Retry the entire transaction, including reads and business decisions. Never retry only the final statement.

### Exercise 12. Outer `@Transactional` Catches Inner `RuntimeException`

**Answer:** The transaction may be rollback-only. Catching does not make it committable; trace the first failure and fix propagation/control flow.

### Exercise 13. Spring Self-Invocation `REQUIRES_NEW`

**Answer:** May bypass the proxy. Use another bean/proxy or `TransactionTemplate`.

### Exercise 14. Unknown DB Commit Outcome

**Answer:** Do not blindly retry creates/payments. Use idempotency keys and reconciliation.

### Exercise 15. `@PostUpdate` Ran Yet Rolled Back

**Answer:** Callbacks do not prove transaction commit; never emit success notifications directly from them.

### Exercise 16. L1 Object Holds `CONFIRMED` After Rollback

**Answer:** Java state can differ from the DB. Only a fresh context provides reliable committed state for decisions.

### Exercise 17. `emf.getCache().evict()` After Failed Transaction

**Answer:** Evicting L2 resets neither L1 nor broken transactions. It does not replace rollback/close.

### Exercise 18. Spring-Injected EntityManager Encounters Error

**Answer:** Never close the proxy manually. Let Spring's transaction infrastructure roll back/clean up and start a fresh transaction on the next request.

### Exercise 19. Batch Import Catches `DataIntegrityViolationException` and Continues

**Answer:** Risks continuing inside an aborted/rollback-only transaction. Design per-item/chunk transactions or appropriate upsert/staging.

### Exercise 20. Transaction Is Rollback-Only While `isActive()` Is True

**Answer:** Active does not mean committable; check rollback-only and end the transaction by rolling back.

### Exercise 21. Query Timeout Due to Missing Index

**Answer:** Retrying repeatedly does not fix performance. Optimize the query/indexes and deadlines.

### Exercise 22. FK Violation at Flush

**Answer:** Roll back the failed context and classify reference/mapping/tenant/flush ordering. Never keep attaching entities in the same failed transaction.

### Exercise 23. SQLSTATE 23505

**Answer:** PostgreSQL unique violation; check the constraint name to pinpoint the specific business field.

### Exercise 24. Connection Lost Before Query

**Answer:** Can retry after confirming the transaction has not committed and the operation is idempotent. Never confuse with connection loss at the commit boundary.

### Exercise 25. Retries Send Email Twice

**Answer:** External effects need idempotency or an outbox/worker. Transaction rollback never un-sends an email.

### Exercise 26. Test Only Asserts Exception Was Thrown

**Answer:** Insufficient. Verify transaction rollback, final DB state, and resource cleanup/fresh context.

### Exercise 27. `RESOURCE_LOCAL` Rollback Then Reusing Old EM

**Answer:** Even though lifecycle APIs allow an application-managed EM to span normal transactions, after a serious failure discard the context and create a fresh EM to avoid stale/undefined state.

### Exercise 28. Extended Context After Error

**Answer:** Understand container lifecycle/rollback semantics; you may have to discard the workflow/stateful component and reload state instead of blindly continuing the conversation.

### Exercise 29. SQL Exception Inside a JDBC Batch

**Answer:** Traverse both the cause chain and `SQLException.getNextException()`; roll back and stop using the failed context.

### Exercise 30. `commit()` Succeeds Yet Notification Fails

**Answer:** Do not auto-retry the DB creation solely to send the notification. Decouple delivery and use an outbox/idempotency for durability.

---

## 42. Recovery Decision Diagram

```text
                    JPA exception occurred
                               |
                               v
                   Identify error category
                               |
             +-----------------+-------------------+
             |                 |                   |
             v                 v                   v
        No-result /       Persistence SQL       Commit outcome
       benign result      / lock / flush         uncertain
             |                 |                   |
             v                 v                   v
      Check JPA and       Stop current work      Do NOT assume
      Spring policy       Rollback if needed     transaction failed
             |                 |                   |
             v                 v                   v
      Continue only       Discard affected       Reconcile via
      if tx/context       context/entities       idempotency key
      demonstrably safe         |                or durable state
                               v
                     Classify retryability
                               |
                     +---------+---------+
                     |                   |
                     v                   v
                 Not retryable       Retry allowed
                     |                   |
                     v                   v
                 Return/fix          Backoff bounded
                 root cause               |
                                          v
                                  NEW transaction
                                  NEW context
                                  reload fresh state
                                  re-evaluate business
```

The decisive factor is never an `isOpen` flag, but **the exception contract, transaction status, persistence context state, commit outcome, and business safety of re-executing**.

## 43. Conclusion

Refusing to continue using a failed context until safe state is confirmed is a **damage-control and correctness principle** in JPA, not merely a trick to avoid a follow-up exception.

Summary:

- **`EntityManager.isOpen()` does not prove the context is safe**, and `EntityTransaction.isActive()` does not prove the transaction can commit.
- **Rollback does not revert field edits, IDs, and version values inside Java objects**.
- **`clear()`, `refresh()`, `detach()`, and `merge()` are not tools to recover aborted or rollback-only transactions**.
- On SQL/flush/optimistic/commit failures, **stop the current unit of work, roll back if needed, discard the affected context, and use a new context/transaction** if retrying is warranted.
- **Do not apply one rigid rule to every exception**: `NoResultException` and some statement-level exceptions differ in semantics from transaction-fatal errors; Spring rollback rules also apply.
- **Never retry the same operation infinitely**: classify transient errors, use bounded backoff, and reload business state.
- **Commit outcomes can be indeterminate on connection drops**; idempotency and reconciliation matter far more than blind retries.
- **External side effects do not roll back alongside the DB**; use outboxes or idempotent workflows when required.
- **Resource ownership differs across `RESOURCE_LOCAL`, JTA, Spring, and extended persistence contexts**; only application-managed EMs should be closed by application code per their lifecycle.
- **Integration tests must verify rollback/commit from a fresh context**, rather than merely asserting an exception or inspecting stale objects.

**When a persistence operation fails, the first question is never "how do I keep running?", but rather "how did the transaction end and what state remains trustworthy?" Only after answering that should you begin a new unit of work or continue down a path proven safe.**
