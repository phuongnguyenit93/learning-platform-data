# Checking Transaction Status and the Rollback-Only Flag in JPA

## 1. Why Check Transaction Status?

When working with a database via **Jakarta Persistence (JPA)**, calling `persist()`, modifying a managed entity, or calling `flush()` does not mean the data is guaranteed to be committed. Write operations must reside inside a **transaction**, and that transaction must complete successfully.

A transaction may be:

- Not yet started.
- Active and still capable of committing.
- Active, yet **marked rollback-only**.
- In the middle of committing or rolling back.
- Already finished by commit or rollback.

Suppose a transfer use case has two steps:

```text
BEGIN TRANSACTION
   |
   +-- Debit 500,000 from account A
   |
   +-- Credit 500,000 to account B
   |
   +-- Detect an unmet business condition
   |
   +-- Must not commit only the executed step
   |
   v
ROLLBACK
```

If a business rule detects an error yet code still calls `commit()`, pending partial changes could be written to the database. The **rollback-only flag** signals to the transaction manager that **the current transaction must not end with a successful commit**.

In JPA, two questions are very important yet distinct:

1. **Is the transaction active?** — For example, with resource-local: `EntityTransaction.isActive()`.
2. **Has the transaction been marked rollback-only?** — For example: `EntityTransaction.getRollbackOnly()`.

Understanding both is necessary to properly design the success path, error path, and cleanup handling.

## 2. Distinguishing Transaction, Persistence Context, and Entity State

In JPA there are three conceptual layers:

| Concept | Function | Typical APIs / Symptoms |
|---|---|---|
| **Transaction** | Unit of work that is committed or rolled back. | `EntityTransaction` or transaction manager/JTA. |
| **Persistence context** | Manages identity and state of Java entities. | `EntityManager`, `find`, `persist`, `flush`, `clear`. |
| **Entity lifecycle** | Entity is new, managed, detached, or removed. | `em.contains(entity)` checks if an entity belongs to the current context. |

An entity being **managed** does not prove a transaction is active. For instance, an application-managed `EntityManager` can live across multiple transactions; entities remain in the context even after the previous transaction ended.

Conversely, an active transaction does not mean every Java object with an ID is managed.

**The rollback-only flag belongs to the transaction**, not to an entity field and not to a `@Version` property.

### 2.1. `flush()` Is Not `commit()`

```java
tx.begin();

Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("250000.00"));

em.flush();  // May send SQL UPDATE, not committed yet.
tx.rollback();
```

If the transaction rolls back successfully, uncommitted changes within the transaction are discarded according to database semantics. `flush()` succeeding without error **does not guarantee** the transaction will later commit.

In particular, rollback does not automatically restore modified Java variables:

```text
Java object: product.price = 250000
Database after rollback: product.price remains the previously committed value
```

After rollback, do not continue using the old persistence context's state for decisions as if it had been resynchronized. Closing the failed unit of work's context and reloading in a fresh context is usually the safe approach.

## 3. Resource-Local Transactions and JTA Are Different Models

JPA supports different transaction coordination models. Before checking rollback-only, determine which environment you are running in.

### 3.1. Resource-Local Transactions

In Java SE or applications explicitly managing transactions under `RESOURCE_LOCAL`:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
// JPA operations.
tx.commit();
```

The API to use is **`jakarta.persistence.EntityTransaction`**. It provides:

- `begin()`
- `commit()`
- `rollback()`
- `setRollbackOnly()`
- `getRollbackOnly()`
- `isActive()`

This is the technical focus for the Java SE examples in this lesson.

### 3.2. JTA / Container-Managed Transactions

In Jakarta EE or framework-managed transaction environments, application code usually **does not call `em.getTransaction().begin()`**.

Container-managed JPA example:

```java
@PersistenceContext
private EntityManager em;
```

Transactions may be managed by an EJB container or Jakarta Transactions `@Transactional`. To observe or mark rollback-only, use the environment's API, such as:

- `jakarta.transaction.TransactionSynchronizationRegistry`.
- `jakarta.transaction.UserTransaction` for appropriate transaction management types.
- `jakarta.ejb.SessionContext` in EJB container-managed transactions.
- Spring's `TransactionStatus` when the application uses a Spring transaction manager.

**Do not mix** resource-local `EntityTransaction` with JTA transactions in the same piece of code just because both have a rollback concept.

## 4. Key Methods of `EntityTransaction`

### 4.1. `isActive()`

```java
boolean active = tx.isActive();
```

Returns `true` when the resource-local transaction is active, and `false` when there is no active transaction per API semantics.

Example:

```java
EntityTransaction tx = em.getTransaction();

System.out.println(tx.isActive()); // false, if not begun yet.

tx.begin();
System.out.println(tx.isActive()); // true.

tx.rollback();
System.out.println(tx.isActive()); // false.
```

Common pitfall: `isActive() == true` **does not mean** the transaction can still definitely commit. A transaction marked rollback-only usually **remains active** until rollback or completion of the transaction lifecycle.

### 4.2. `setRollbackOnly()`

```java
tx.setRollbackOnly();
```

Marks that the current transaction must roll back and must not finish with a successful commit. Marking **does not mean rollback happened immediately**.

```text
ACTIVE
  |
  | tx.setRollbackOnly()
  v
ACTIVE + ROLLBACK-ONLY
  |
  | tx.rollback()
  v
ROLLED BACK
```

The transaction can still be within the code's processing scope after setting the flag; unnecessary write steps should stop and flow should transition to cleanup/rollback.

### 4.3. `getRollbackOnly()`

```java
boolean marked = tx.getRollbackOnly();
```

Inside an **active resource-local transaction**, this method returns the rollback-only flag reflecting current status.

Example:

```java
tx.begin();

System.out.println(tx.getRollbackOnly()); // Usually false initially.

tx.setRollbackOnly();

System.out.println(tx.getRollbackOnly()); // true.

tx.rollback();
```

**Important:** `getRollbackOnly()` requires an active transaction; if called without an active transaction, the API may throw `IllegalStateException` per the `EntityTransaction` contract. Therefore, always check `isActive()` first.

### 4.4. `commit()`

```java
tx.commit();
```

Requests the transaction to commit. If the transaction was marked rollback-only, the provider must process a rollback instead of committing successfully and may throw **`RollbackException`** per the JPA contract. Other errors during flush/commit can also prevent the transaction from committing.

Do not write business logic that treats `commit()` as a simple assignment "`committed = true`"; it is an operation that can fail.

### 4.5. `rollback()`

```java
tx.rollback();
```

Requests rolling back an active transaction. This operation ends the transaction rather than merely setting a flag.

The difference is critical:

| Method | Meaning |
|---|---|
| `setRollbackOnly()` | Marks the transaction so it **must roll back** when finishing. |
| `getRollbackOnly()` | Checks whether the transaction **has already been marked** rollback-only. |
| `rollback()` | **Executes the rollback** of the transaction. |
| `commit()` | Requests commit; cannot succeed if rollback-only. |
| `isActive()` | Checks whether the transaction **is currently active**. |

## 5. Resource-Local Transaction State Diagram

Visualizing the cycle:

```text
                    +------------------+
                    |    INACTIVE      |
                    +------------------+
                             |
                             | begin()
                             v
                    +------------------+
                    |      ACTIVE      |
                    | rollbackOnly=no  |
                    +------------------+
                       |            |
             commit()  |            | setRollbackOnly()
             succeeds  |            v
                       |      +----------------------+
                       |      | ACTIVE               |
                       |      | rollbackOnly=yes     |
                       |      +----------------------+
                       |            |
                       |            | rollback()
                       |            | or rejected commit()
                       |            v
                       |        ROLLED BACK
                       v
                    COMMITTED

ACTIVE -- rollback() --> ROLLED BACK
ACTIVE -- write/commit error --> may roll back / fail
```

This is a conceptual diagram. Connection failures, database errors, or provider implementations can create more complex intermediate states. **`EntityTransaction` has no standard API to expose all detailed JTA states such as `STATUS_PREPARING`.**

A simple decision table:

| `isActive()` | `getRollbackOnly()` | Typical Action |
|---|---|---|
| `false` | **Do not call** | Transaction is inactive; verify whether the use case already finished. |
| `true` | `false` | Can proceed with workflow, though commit can still fail for other reasons. |
| `true` | `true` | Stop making new writes and roll back per processing flow. |

**Having `getRollbackOnly() == false` does not guarantee commit will succeed.** Between the check and commit, constraint errors, deadlocks, timeouts, optimistic lock conflicts, or system failures can occur.

## 6. Checking the Flag at the Right Time: Guard Before `getRollbackOnly()`

Incorrect:

```java
EntityTransaction tx = em.getTransaction();

// Not begun yet:
if (tx.getRollbackOnly()) {
    // May throw IllegalStateException.
}
```

Correct when observing:

```java
EntityTransaction tx = em.getTransaction();

if (!tx.isActive()) {
    System.out.println("No active transaction");
} else if (tx.getRollbackOnly()) {
    System.out.println("Transaction is marked rollback-only");
} else {
    System.out.println("Transaction is active, not rollback-only");
}
```

You can wrap a diagnostic helper intended only for resource-local transactions:

```java
public static String describe(EntityTransaction tx) {
    if (!tx.isActive()) {
        return "NO_ACTIVE_TRANSACTION";
    }
    return tx.getRollbackOnly()
            ? "ACTIVE_ROLLBACK_ONLY"
            : "ACTIVE_NOT_MARKED_ROLLBACK_ONLY";
}
```

The helper does not prove the transaction committed successfully. It only reads a **status snapshot at the time of the call**. If the transaction is managed by another framework, this helper does not replace that framework's transaction management API.

### 6.1. Do Not Call `getRollbackOnly()` in `finally` After `commit()`

Dangerous example:

```java
try {
    tx.begin();
    // ...
    tx.commit();
} finally {
    // Wrong once the transaction has ended:
    System.out.println(tx.getRollbackOnly());
}
```

After commit, the transaction is no longer active. If you want to log status, record the success/failure outcome of the operation and inspect the flag **while the transaction is still active**.

## 7. Safe Transaction Pattern in Java SE

Given an initialized `EntityManagerFactory`, a service modifying an entity:

```java
public void renameCustomer(
        EntityManagerFactory emf,
        Long customerId,
        String newName
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer =
                em.find(Customer.class, customerId);

        if (customer == null) {
            throw new IllegalArgumentException(
                "Customer not found"
            );
        }

        customer.rename(newName);

        // Managed entity undergoes dirty checking.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Assumes `Customer` is a mapped entity with `@Id` and `rename` validates input; imports include `jakarta.persistence.EntityManager`, `EntityManagerFactory`, and `EntityTransaction`.

Key points:

1. `tx.begin()` creates a clear transaction boundary.
2. `em.find()` loads the entity in the context.
3. The business method only mutates state; the provider writes on flush/commit.
4. On exception, check `tx.isActive()` before attempting rollback.
5. If rollback also fails, retain the original exception and attach the rollback error via `addSuppressed`.
6. `em.close()` releases the application-managed EntityManager regardless of success or failure.

In production code, if `em.close()` can also throw an exception, a suitable error-logging/preservation policy is needed. The goal of this example is to show the primary transaction flow.

**Note:** Catching an exception and rolling back is the usual way to handle errors. `setRollbackOnly()` is especially useful when you cannot or do not want to roll back right at the site where the failure condition is detected, yet still need to force the outer scope not to commit.

## 8. When to Use Rollback-Only Instead of Immediate Rollback?

Consider a situation: a service has performed multiple operations in a transaction, and an extra validation step finds the request invalid, yet the internal API returns a **rejection result** instead of throwing an exception right away.

Example:

```text
BEGIN
  |
  +-- update temporary state of a managed aggregate
  |
  +-- check related policy
  |     |
  |     +-- If disallowed:
  |            mark rollback-only
  |
  +-- outer service checks flag
  |     |
  |     +-- rollback-only -> ROLLBACK
  |     +-- otherwise     -> COMMIT
  v
End request
```

### 8.1. Illustrative Entity: Inventory Management

```java
package com.example.stock;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    protected InventoryItem() {}

    public InventoryItem(String sku, int availableQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Negative inventory");
        }
        this.sku = sku;
        this.availableQuantity = availableQuantity;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0"
            );
        }
        if (quantity > availableQuantity) {
            throw new IllegalStateException(
                "Insufficient stock"
            );
        }
        availableQuantity -= quantity;
    }
}
```

Here, `reserve()` checks a local invariant; `@Version` helps detect concurrent updates to the same item. It does not itself decide whether the transaction should commit or roll back because use-case steps may have additional conditions outside the entity.

### 8.2. Service Marking Rollback-Only When Policy Rejects

Suppose besides checking inventory there is an internal policy: requests exceeding `maximumUnitsPerRequest` must be rejected. The example places the policy check after the reserve call solely to demonstrate rolling back pending changes:

```java
public boolean tryReserve(
        EntityManagerFactory emf,
        Long itemId,
        int quantity,
        int maximumUnitsPerRequest
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        InventoryItem item = em.find(
            InventoryItem.class,
            itemId
        );

        if (item == null) {
            throw new IllegalArgumentException(
                "Inventory item not found"
            );
        }

        item.reserve(quantity);

        // Another use-case policy is checked
        // after managed state was modified.
        if (quantity > maximumUnitsPerRequest) {
            tx.setRollbackOnly();
        }

        if (tx.getRollbackOnly()) {
            tx.rollback();
            return false;
        }

        tx.commit();
        return true;
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

This example proves the difference between:

- **Modifying a managed object:** `item.reserve(quantity)` decreases `availableQuantity` in memory.
- **Marking the transaction uncommittable:** `tx.setRollbackOnly()`.
- **Checking the flag before finishing:** `tx.getRollbackOnly()`.
- **Executing the rollback:** `tx.rollback()`.

After rollback, the modified Java object `item` must not be treated as current database state. Close `em` and re-read in a fresh context when needed.

In production code, **check policies that can be evaluated early before mutating state** to avoid wasted work. The example places the policy after the mutation only to illustrate that rollback-only protects the whole transaction even after managed state was edited.

### 8.3. Why Not Call `commit()` After Marking?

The following code is flawed in intent:

```java
tx.begin();
// ...
tx.setRollbackOnly();
tx.commit();  // Cannot intentionally succeed at commit.
```

Once rollback-only, the transaction cannot commit. The provider may roll back and throw `jakarta.persistence.RollbackException`. When business logic already knows it must abort, **calling `rollback()` explicitly** is much clearer than intentionally calling commit and waiting for an exception.

## 9. The Rollback-Only Flag Cannot Be "Cleared" by Standard APIs

Common transaction APIs allow **marking** rollback-only, yet provide no symmetric method like:

```java
tx.setRollbackOnly(false); // Does not exist in EntityTransaction.
```

Once a transaction has been marked rollback-only, code cannot turn it back into a normally committable transaction via an `unsetRollbackOnly()` command.

If the application needs to retry, the right approach is:

1. Roll back the current transaction.
2. End/release the broken context according to provider semantics.
3. Open a new transaction.
4. Re-read fresh state.
5. Re-execute the operation if business rules permit and the failure cause is recoverable.

Do not hold onto entity references modified inside a rolled-back transaction and continue writing as if they reflect the latest database state.

### 9.1. Why Is Clearing the Flag Disallowed?

One component inside a transaction may detect an invariant violation or constraint error making commit unsafe. If another component could arbitrarily clear the flag, the transaction could commit invalid changes.

Rollback-only lets deeper layers of a use case enforce a **minimum safety requirement**: the transaction must end in rollback.

However, setting the flag does not automatically undo side effects outside the database like HTTP calls, sent emails, or file writes.

## 10. Distinguishing Application-Set vs Persistence-Error Rollback-Only

The flag can be set explicitly by the application:

```java
if (!businessRuleSatisfied) {
    tx.setRollbackOnly();
}
```

Or the transaction can be marked rollback-only after an execution error, depending on the error type and API/provider contract:

- Database constraint violations.
- `OptimisticLockException` on version mismatch.
- Lock/timeout errors.
- SQL errors or flush errors impacting the transaction.
- Runtime exceptions in a transactional method governed by framework/container rollback rules.

Crucially, **not every exception has the same transaction consequence**. Certain query/timeout or API errors may have distinct semantics, and whether the provider/container marks rollback-only depends on the exception type and applicable specification.

Do not write:

```java
catch (Exception ex) {
    // Assume every exception automatically set rollback-only.
}
```

Instead, identify the transaction manager in use, understand rollback rules for specific exception types, and let the outer scope handle rollback or propagate exceptions properly.

### 10.1. Catching an Exception and Continuing

Example:

```java
tx.begin();

try {
    operationThatCanFail(em);
} catch (RuntimeException ex) {
    log.warn("Secondary step failed", ex);
}

// If the transaction was marked rollback-only,
// the commit step still cannot succeed.
tx.commit();
```

Catching an exception **does not clear the rollback-only flag**. Logging and continuing does not mean the transaction returned to a clean state.

If a failure may be ignored from a business perspective, design that step in a separate transaction or use an explicit exception structure from the start. For serious persistence errors, generally roll back the current unit of work instead of issuing further SQL statements on a broken transaction.

## 11. What Happens When `commit()` Encounters Rollback-Only?

A common flow:

```text
tx.begin()
  |
  +-- update entity A
  |
  +-- step B detects error
  |
  +-- tx.setRollbackOnly()
  |
  +-- outer code still calls tx.commit()
                  |
                  v
       Provider must not commit transaction
                  |
                  v
           Rollback / RollbackException
```

In resource-local JPA, `commit()` can throw **`RollbackException`** when commit cannot succeed and the transaction is rolled back.

A defensive snippet:

```java
try {
    tx.begin();

    doWork(em);

    if (tx.getRollbackOnly()) {
        tx.rollback();
        throw new IllegalStateException(
            "Transaction aborted due to business condition"
        );
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

If `doWork` marks rollback-only without throwing an exception, the outer scope can proactively roll back and return an appropriate business error.

**Do not use `getRollbackOnly() == false` as the sole criterion for safety:** state can still change and commit can uncover new errors.

### 11.1. After Commit Fails, Do Not Automatically Call `commit()` Again

If commit fails, do not immediately retry on **the same EntityTransaction/EntityManager**. The transaction may already be rolled back or in an unsafe state, and entity state in the context may no longer be valid.

To retry a transient error, start a **new** unit of work, re-read required data, and re-execute the action following business idempotency/concurrency policies.

## 12. JTA: Transaction Status Is Managed at Another Layer

In a **JTA** environment, do not use `em.getTransaction()` on a JTA EntityManager to control transactions:

```java
@PersistenceContext
private EntityManager em;

// Not how JTA transactions are coordinated:
EntityTransaction tx = em.getTransaction();
```

Calling `getTransaction()` on a JTA entity manager can throw `IllegalStateException` per the JPA API. At that point the transaction is coordinated by the container/transaction manager.

### 12.1. `UserTransaction`

With **bean-managed transactions** or where using `UserTransaction` is permitted:

```java
import jakarta.annotation.Resource;
import jakarta.transaction.UserTransaction;

@Resource
private UserTransaction userTransaction;
```

Main operations:

```java
userTransaction.begin();
userTransaction.setRollbackOnly();
int status = userTransaction.getStatus();
userTransaction.rollback();
```

**`UserTransaction` does not provide `getRollbackOnly()` like `EntityTransaction`.** To check status, use `getStatus()` and compare against constants in `jakarta.transaction.Status`.

Example:

```java
int status = userTransaction.getStatus();

if (status == Status.STATUS_MARKED_ROLLBACK) {
    // Transaction has been marked rollback-only.
}
```

In real source code, import `jakarta.transaction.Status` and handle the relevant JTA checked exceptions. Do not use `UserTransaction` to manually begin/commit in places already coordinated by container-managed transactions where the specification/container forbids it.

### 12.2. Typical JTA Status Codes

JTA provides status constants:

| Constant in `jakarta.transaction.Status` | Interpretation |
|---|---|
| `STATUS_ACTIVE` | Transaction is active. |
| `STATUS_MARKED_ROLLBACK` | Transaction is marked for rollback. |
| `STATUS_PREPARING` | Preparing for commit per transaction manager workflow. |
| `STATUS_PREPARED` | Prepared in the corresponding workflow. |
| `STATUS_COMMITTING` | Committing. |
| `STATUS_COMMITTED` | Committed. |
| `STATUS_ROLLING_BACK` | Rolling back. |
| `STATUS_ROLLEDBACK` | Rolled back. |
| `STATUS_NO_TRANSACTION` | No transaction associated with the queried context. |
| `STATUS_UNKNOWN` | Status cannot be determined. |

Intermediate statuses rarely appear in business code because the transaction manager coordinates them. Do not build your own JTA state machine in the application; use the manager API and let it handle commit/rollback.

### 12.3. Bean-Managed Transaction Example

Illustration with `UserTransaction` and JTA `EntityManager`:

```java
public void updateWithinUserTransaction(
        UserTransaction utx,
        EntityManager em,
        Long customerId
) throws Exception {

    utx.begin();

    try {
        Customer customer = em.find(
            Customer.class,
            customerId
        );

        if (customer == null) {
            utx.setRollbackOnly();
        } else {
            customer.rename("New Name");
        }

        int status = utx.getStatus();

        if (status == Status.STATUS_MARKED_ROLLBACK) {
            utx.rollback();
            return;
        }

        utx.commit();
    } catch (Exception ex) {
        try {
            int status = utx.getStatus();
            if (status != Status.STATUS_NO_TRANSACTION
                    && status != Status.STATUS_COMMITTED
                    && status != Status.STATUS_ROLLEDBACK) {
                utx.rollback();
            }
        } catch (Exception rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }

        throw ex;
    }
}
```

This is a structural example; it must run in an environment allowing **bean-managed UserTransaction**, with an appropriate JTA persistence context, matching imports, and specific handling for `NotSupportedException`, `SystemException`, `RollbackException`, `HeuristicMixedException`, etc., when building production code.

For a JTA transaction that has already finished or failed, rollback may be rejected; code should avoid assuming every status allows rollback and must have container-appropriate logging/cleanup policies.

## 13. `TransactionSynchronizationRegistry`: Checking Rollback-Only in JTA

In Jakarta EE, `TransactionSynchronizationRegistry` provides access to current transaction info in a JTA-compliant way without holding an `EntityTransaction`.

```java
import jakarta.annotation.Resource;
import jakarta.transaction.TransactionSynchronizationRegistry;

@Resource
private TransactionSynchronizationRegistry registry;
```

Related methods:

```java
int status = registry.getTransactionStatus();

boolean rollbackOnly = registry.getRollbackOnly();

registry.setRollbackOnly();
```

`getTransactionStatus()` returns the JTA status as an integer from `Status`. `getRollbackOnly()` indicates whether the current transaction is marked rollback-only; it must be used within a context having a corresponding transaction. If there is no suitable transaction, accessing rollback-only can throw an exception per the API contract.

Example in a container-managed service:

```java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class BillingService {

    @Resource
    private TransactionSynchronizationRegistry registry;

    @Transactional
    public void charge() {
        // JPA operations inside current transaction.

        if (!businessConditionSatisfied()) {
            registry.setRollbackOnly();
            return;
        }

        // Remaining steps...
    }

    private boolean businessConditionSatisfied() {
        // Illustration: an internal rule.
        return false;
    }
}
```

When executed in a container supporting Jakarta Transactions `@Transactional` with JTA transactions, a transaction marked rollback-only cannot commit successfully at the boundary. **Do not use `registry.setRollbackOnly()` as a silent business error return** when the caller needs to know the operation was rejected; return an explicit result or throw a clear domain exception per contract.

### 13.1. Be Careful in Contexts Without a Transaction

An intentionally safe helper:

```java
int status = registry.getTransactionStatus();

if (status == Status.STATUS_NO_TRANSACTION) {
    throw new IllegalStateException(
        "Operation requires a JTA transaction"
    );
}

if (status == Status.STATUS_MARKED_ROLLBACK) {
    throw new IllegalStateException(
        "Transaction cannot commit"
    );
}
```

`STATUS_UNKNOWN` or terminating statuses should also be treated as unsuitable for starting a new write operation. Avoid writing checks that merely test `status != STATUS_NO_TRANSACTION` and conclude the transaction can always commit.

## 14. EJB Container-Managed Transactions and `SessionContext`

In EJB using **container-managed transactions (CMT)**, `SessionContext` provides:

- `setRollbackOnly()`
- `getRollbackOnly()`

Example:

```java
import jakarta.annotation.Resource;
import jakarta.ejb.SessionContext;
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class OrderBean {

    @Resource
    private SessionContext sessionContext;

    @PersistenceContext
    private EntityManager em;

    public void process(Long orderId) {
        Order order = em.find(Order.class, orderId);

        if (order == null) {
            sessionContext.setRollbackOnly();
            return;
        }

        order.process();

        if (sessionContext.getRollbackOnly()) {
            // Caller must know processing did not succeed.
        }
    }
}
```

Assumes `Order` is a valid entity and `process()` is a domain method. The snippet runs in an EJB container-managed transaction environment supporting these APIs.

With **bean-managed transactions (BMT)**, do not use `SessionContext.setRollbackOnly()` under the same assumptions; use `UserTransaction` and the appropriate BMT lifecycle.

**When transactions are managed by the container, do not manually call `em.getTransaction().rollback()`** to handle CMT operations. Marking rollback or throwing an exception per container rules is the properly scoped approach.

## 15. Spring `@Transactional`: Rollback-Only and `UnexpectedRollbackException`

If a project uses **Spring Framework/Spring Data JPA**, transactions are usually managed by a Spring `PlatformTransactionManager`. The API to inspect rollback-only is **Spring `TransactionStatus`**, not JPA's `EntityTransaction` in a standard `@Transactional` service.

### 15.1. Checking/Marking Rollback-Only in Spring

Inside a method genuinely managed by Spring transactional advice:

```java
import org.springframework.transaction.interceptor.TransactionAspectSupport;
import org.springframework.transaction.TransactionStatus;

@Transactional
public void executeBusinessCommand() {
    TransactionStatus status =
        TransactionAspectSupport.currentTransactionStatus();

    if (someConditionIsInvalid()) {
        status.setRollbackOnly();
        return;
    }

    // Continue processing when valid.
}
```

`status.isRollbackOnly()` can be used to observe the flag per Spring semantics.

Notes:

- This is a **Spring** API, not standard Jakarta Persistence.
- `currentTransactionStatus()` requires the method to be running properly inside a transaction interceptor; calling it without an active transaction status can fail.
- `setRollbackOnly()` marks the transaction for rollback; callers need a clear contract on the outcome.
- How rollback-only propagates across scopes depends on propagation settings and the transaction manager type.

### 15.2. Exception Caught Yet Transaction Remains Rollback-Only

A situation easily misunderstood:

```java
@Service
public class OuterService {

    private final InnerService inner;

    public OuterService(InnerService inner) {
        this.inner = inner;
    }

    @Transactional
    public void outer() {
        saveFirstRecord();

        try {
            inner.doWorkThatFails();
        } catch (RuntimeException ex) {
            // Only log, still want outer to commit.
            log.warn("Secondary step failed but continuing", ex);
        }

        saveSecondRecord();
        // When outer commits, it may receive UnexpectedRollbackException.
    }
}

@Service
public class InnerService {

    @Transactional  // Default propagation REQUIRED.
    public void doWorkThatFails() {
        throw new IllegalStateException("Secondary step error");
    }
}
```

Code only illustrates the services; `saveFirstRecord`, `saveSecondRecord`, and logger are hypothetical application components.

Flow:

```text
OuterService.outer() opens transaction T
           |
           +-- saveFirstRecord()
           |
           +-- InnerService.doWorkThatFails()
           |      shares T (REQUIRED)
           |      RuntimeException exits inner advice
           |      Spring marks T rollback-only
           |
           +-- outer catches exception
           |      yet rollback-only flag remains
           |
           +-- saveSecondRecord()
           |
           +-- outer finishes, attempts to commit T
                  |
                  +-- T rolls back
                  +-- may throw UnexpectedRollbackException
```

Spring uses `UnexpectedRollbackException` to report that the caller expected the transaction to commit yet the transaction actually had to roll back. It is not a message saying "the database already committed"; it indicates the commit expectation could not be met.

**Important:** the example assumes `InnerService` is called through a Spring proxy/transaction advice, not via self-invocation inside the same bean. If a `@Transactional` method calls another method via `this.method()` under typical proxy configuration, the advice may not execute as the author expects.

### 15.3. Do Not Use Rollback-Only Hacks to Force an Outer Transaction to Commit

There is no safe standard API like "clear rollback-only" to repair a transaction once marked. If a step is genuinely allowed to fail without spoiling the main transaction, design proper **transaction boundaries** from the start:

- If failure is a normal business status, represent it as a return value without throwing an unchecked exception across the transactional boundary.
- If the secondary step is independent, consider `Propagation.REQUIRES_NEW` for a separate transaction, understanding its distinct semantics and outcome.
- If savepoints are needed, consider `Propagation.NESTED` only when the transaction manager/resources actually support it; a JPA persistence context does not automatically split into independent transactions.
- Or execute the secondary step post-commit via an appropriate outbox/event mechanism.

Do not arbitrarily change propagation just to "block exceptions", because doing so alters the atomicity of the use case.

## 16. Rollback Rules When Exceptions Escape the Boundary

Depending on the framework and annotation, **the exception type determines whether the transaction automatically marks rollback**.

### 16.1. Spring `@Transactional`

In common Spring configurations, by default:

- `RuntimeException` and `Error` → rollback.
- Checked exceptions (`Exception` that is not runtime) → no automatic rollback unless another rule is configured.

Example:

```java
@Transactional(rollbackFor = BusinessRuleException.class)
public void process() throws BusinessRuleException {
    // If checked BusinessRuleException is thrown,
    // Spring applies the configured rollback rule.
}
```

This is the `org.springframework.transaction.annotation.Transactional` annotation.

### 16.2. Jakarta Transactions `@Transactional`

The **`jakarta.transaction.Transactional`** annotation has `rollbackOn` and `dontRollbackOn` attributes to declare exception rules:

```java
@Transactional(rollbackOn = BusinessRuleException.class)
public void process() throws BusinessRuleException {
    // ...
}
```

Checked/unchecked exception configuration must match Jakarta Transactions `@Transactional`; do not confuse it with Spring's `rollbackFor` attribute.

### 16.3. Business Rule Fails Without Throwing an Exception

If a method returns `false` or a result object instead of throwing, the transaction framework **cannot automatically tell** that the business operation was rejected merely from normal method return. When pending database changes must be discarded, code must:

- Explicitly mark rollback-only via the transaction manager API, **or**
- Throw an appropriate exception so the boundary applies rollback, **or**
- Be designed so conditions are checked before any side effects occur, then end the transaction with clear logic.

Choose based on the service contract and caller expectations; do not rely on an assumption that "returning `false` makes the framework automatically roll back."

## 17. Rollback-Only and Propagation: `REQUIRED`, `REQUIRES_NEW`, `NESTED`

### 17.1. `REQUIRED`: Typically Joins Existing Transaction

With Spring:

```java
@Transactional(propagation = Propagation.REQUIRED)
public void serviceA() {
    serviceB.doSomething();
}
```

If `serviceB` also uses `REQUIRED` and is called through the appropriate advice, it normally shares the same transaction. If B marks rollback-only, A cannot assume the shared transaction will still commit successfully.

### 17.2. `REQUIRES_NEW`: Independent Transaction

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeIndependentAudit() {
    // New transaction, independent of the suspended one.
}
```

This can be appropriate when an audit task needs to commit independently. However, it changes atomicity:

- Outer transaction rollback **does not automatically roll back** an already committed `REQUIRES_NEW` transaction.
- Writing data successfully in the new transaction does not prove the outer transaction succeeded.
- If multiple resources participate, evaluate connection pool usage and lock contention.

Do not put `REQUIRES_NEW` on every repository method just to avoid rollback-only; doing so easily makes the use case non-atomic.

### 17.3. `NESTED` and Savepoints

`Propagation.NESTED` can use **savepoints** when the Spring transaction manager and resources support them. However, standard JPA **has no `EntityTransaction.beginNested()` API**. Rolling the database back to a savepoint also does not automatically re-align all managed entity state inside the JPA persistence context.

Therefore, confirm exact support from the transaction manager, JDBC driver, JPA provider, and persistence context handling before using nested transactions with JPA entities.

## 18. Checking Transaction Status Does Not Replace Concurrency Control

Suppose two transactions both read inventory:

```text
Database: availableQuantity = 10

T1 reads 10
T2 reads 10

T1 reserves 7
T2 reserves 7
```

Both transactions can simultaneously be **active, rollbackOnly=false** when calling the method. That **does not mean both have enough stock to commit**.

You need mechanisms protecting concurrent updates, such as:

- `@Version` for optimistic locking checks.
- `PESSIMISTIC_WRITE` inside a short transaction when needed.
- Conditional atomic database updates with row-count verification when appropriate for the use case.
- Unique/foreign key/check constraints.
- Isolation matching the invariant.

### 18.1. `@Version` and Rollback-Only

An entity:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

When transaction A commits a change incrementing the version, transaction B still holding the old version can hit `OptimisticLockException` at flush/commit. Per the JPA contract, the exception may cause the transaction to be marked rollback-only.

Example:

```text
T1: version 3 -> UPDATE -> version 4 -> COMMIT
T2: still holds version 3
    -> tries UPDATE
    -> conflict
    -> rolls back transaction
```

**Rollback-only is a signal that the transaction must abort, not a mechanism for detecting lost updates.** `@Version` and locking mechanisms are responsible for detecting conflicts; rollback-only helps coordinate the aftermath when commit cannot proceed.

## 19. Transaction Timeouts, SQL Errors, and Unreliable State

When a transaction times out or the database returns an error:

- The transaction manager may mark rollback-only or initiate rollback.
- Subsequent SQL statements may fail.
- `isActive()` or JTA status may change depending on when queried.
- Rollback itself may fail if the connection is broken or the context is no longer valid.

Do not write logic like:

```java
if (tx.isActive() && !tx.getRollbackOnly()) {
    // Conclude commit will definitely succeed.
    tx.commit();
}
```

That conditional only states that **at the exact moment queried**, the transaction is active and not yet flagged rollback-only. It is not a guarantee that commit will succeed.

If commit or rollback returns an error during unstable connectivity, record that **the transaction outcome may not be fully determined at the application layer** until reconciled with the database/system. Especially for external transactions such as payments, never resend non-idempotent operations just because a connection timed out.

## 20. Logging and Observing Transaction Status

When debugging a use case, log:

- Request ID or correlation ID.
- Use-case/business identifier.
- Transaction start and end points.
- Rollback-only flag **while the transaction is still active**.
- Original exception and any commit/rollback exception.
- Business outcome: committed, rolled back due to rule, rolled back due to error, or unknown.

Do not log passwords, tokens, or full sensitive entity contents.

Utility example for resource-local:

```java
private static String transactionSnapshot(EntityTransaction tx) {
    if (!tx.isActive()) {
        return "inactive";
    }

    return tx.getRollbackOnly()
            ? "active/rollback-only"
            : "active/not-marked";
}
```

Usage:

```java
log.debug("Before commit, tx={}", transactionSnapshot(tx));
```

If status cannot be retrieved because the transaction manager/provider has already failed, log the inspection error instead of aggressively trying further operations to "force a check."

### 20.1. Transaction Status vs Business Status

An order may have:

```java
order.getStatus() == OrderStatus.PAID
```

while the transaction is `rollback-only`. In that case, the `PAID` status in the Java object **is not guaranteed to be committed to the database**.

Conversely, a transaction can commit successfully while the order remains `PENDING` in business terms. Do not use transaction status to conclude a business payment succeeded without checking domain status and required durability.

## 21. Rollback Does Not Undo Side Effects Outside the Database

A database transaction can roll back SQL changes within managed resources, yet **does not automatically cancel** already sent emails, executed HTTP requests, published Kafka messages, or files written outside the transaction.

Anti-pattern:

```java
tx.begin();

order.markPaid();
emailClient.sendReceipt(order); // Side effect outside DB.

tx.setRollbackOnly();
tx.rollback();
```

After rollback, the sent email can still exist even though the database does not record the order as paid.

Real-world designs should use reliable side-effect synchronization mechanisms, such as:

- Transactional outbox: store the event in the same DB transaction, worker delivers after commit.
- Idempotency keys when calling external APIs.
- Splitting compensable actions (*compensation*) for distributed workflows.
- Sending emails/notifications from a system after confirming DB commit succeeded, with appropriate retry handling.

Do not infer from `tx.getRollbackOnly() == false` that sending notifications immediately will always be right; commit can still fail after the check.

## 22. JPQL Bulk Updates and the Rollback-Only Flag

JPQL bulk updates/deletes usually operate directly on the database and do not resynchronize every managed entity sitting in the persistence context.

Example:

```java
tx.begin();

int rows = em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.availableQuantity = 0
    WHERE i.availableQuantity < 0
    """
).executeUpdate();

if (rows > unexpectedLimit) {
    tx.setRollbackOnly();
}

if (tx.getRollbackOnly()) {
    tx.rollback();
} else {
    tx.commit();
}
```

In this example, `unexpectedLimit` is an application-supplied business threshold. If affected rows exceed the expected limit, rollback cancels the entire bulk update inside the transaction.

Important points:

1. Bulk updates can bypass normal lifecycle callbacks/dirty checking.
2. Managed entities may hold stale state after a bulk statement.
3. If ultimately **committing**, manage the context—for example using a separate context or `clear()` after handling pending changes.
4. On rollback, do not keep using managed state as a fresh DB snapshot.
5. `@Version` on individual managed entities is not automatically handled like normal entity updates in JPQL bulk updates; a dedicated concurrency policy is required.

`setRollbackOnly()` resolves **whether to commit or not**, rather than solving every persistence context synchronization issue after bulk operations.

## 23. Integration Test: Verifying Rollback-Only Actually Prevents Commit

A helpful hands-on exercise is creating a simple entity:

```java
@Entity
@Table(name = "audit_records")
public class AuditRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String message;

    protected AuditRecord() {}

    public AuditRecord(String message) {
        this.message = message;
    }
}
```

Assume `emf` is an `EntityManagerFactory` for a `RESOURCE_LOCAL` persistence unit containing this entity.

### 23.1. Test Marking and Explicit Rollback

```java
@Test
void rollbackOnlyPreventsPersistedRow() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    Long newId = null;

    try {
        assertFalse(tx.isActive());

        tx.begin();
        assertTrue(tx.isActive());
        assertFalse(tx.getRollbackOnly());

        AuditRecord record = new AuditRecord("should rollback");
        em.persist(record);
        em.flush();
        newId = record.getId();

        tx.setRollbackOnly();
        assertTrue(tx.isActive());
        assertTrue(tx.getRollbackOnly());

        tx.rollback();
        assertFalse(tx.isActive());
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    // Use a new context to avoid in-memory managed state.
    EntityManager verification = emf.createEntityManager();
    try {
        assertNull(verification.find(AuditRecord.class, newId));
    } finally {
        verification.close();
    }
}
```

Imports include `jakarta.persistence.*` and JUnit 5 (`@Test` along with `assertTrue`, `assertFalse`, `assertNull`). Entity `AuditRecord` must reside in a valid Java package/file and be registered with the persistence unit.

What is verified:

- Before `begin()`, the transaction is inactive.
- After `begin()`, the transaction is active.
- After `setRollbackOnly()`, the transaction can remain active yet carries the flag.
- `rollback()` ends the transaction.
- A row that was `flush()`ed yet rolled back does not exist in the database after the transaction.

With IDENTITY/sequence-generated keys, an allocated ID number may be skipped after rollback; do not assume the database will reuse that ID.

### 23.2. Test Calling `getRollbackOnly()` Before begin

```java
@Test
void getRollbackOnlyRequiresActiveTransaction() {
    EntityManager em = emf.createEntityManager();

    try {
        EntityTransaction tx = em.getTransaction();

        assertFalse(tx.isActive());

        assertThrows(
            IllegalStateException.class,
            tx::getRollbackOnly
        );
    } finally {
        em.close();
    }
}
```

The test illustrates the resource-local API contract: never call `getRollbackOnly()` as a way to "initialize flag status" before a transaction.

### 23.3. Test Commit on a Rollback-Only Transaction

```java
@Test
void commitDoesNotSucceedWhenMarkedRollbackOnly() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        em.persist(new AuditRecord("not committed"));

        tx.setRollbackOnly();

        assertThrows(
            RollbackException.class,
            tx::commit
        );
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
```

The example follows the JPA contract for `RollbackException` when a transaction is rolled back during commit. A framework may wrap errors at another layer; if writing integration tests through Spring/JTA, assert the exact exception of the **actual transaction boundary**, rather than imposing resource-local exceptions on every environment.

### 23.4. Additional Tests Worth Writing

- Domain exception before commit → all changes must roll back.
- Optimistic locking conflict of two transactions → no lost updates.
- Spring outer service catching exception from inner REQUIRED → verify full rollback and `UnexpectedRollbackException` per actual configuration.
- BMT/JTA `getStatus()` before/after `setRollbackOnly()` → matching status.
- Timeout/fault injection → verify cleanup and outcome logging.
- Repeated HTTP command → verify idempotency instead of assuming rollback undoes side effects outside the DB.

These tests require a database/transaction manager matching the deployment environment, because rollback behavior, isolation, and exception wrapping can differ from an H2/in-memory demo.

## 24. Common Mistakes

| Symptom or Anti-Pattern | Cause | Remedy |
|---|---|---|
| `getRollbackOnly()` throws `IllegalStateException` before `begin()` | No active resource-local transaction. | Check `isActive()` first. |
| `isActive() == true` yet commit still rolls back | Transaction already has rollback-only flag or failed at commit. | Inspect flag, exceptions, and transaction outcome. |
| Calling `setRollbackOnly()` then continuing writes and calling `commit()` | Confusing "marking" with a recoverable transaction. | Stop processing, roll back explicitly, return error result. |
| Calling `getRollbackOnly()` after commit | Transaction has already ended. | Read status inside the transaction; log outcome separately. |
| Using `EntityTransaction` with a JTA EntityManager | Confusing transaction types. | Use JTA/container transaction APIs. |
| Calling `UserTransaction.getRollbackOnly()` | `UserTransaction` has no such method. | Use `getStatus()`/`Status` or `TransactionSynchronizationRegistry`. |
| Using `SessionContext.setRollbackOnly()` in BMT as in CMT | Confusing EJB coordination ownership. | Use `UserTransaction` for BMT. |
| Spring outer catches exception yet still hits `UnexpectedRollbackException` | Inner REQUIRED marked the shared transaction rollback-only. | Design exception/propagation boundaries; never "clear the flag." |
| `@Transactional` method self-invoked via `this` lacks expected transaction | Self-invocation bypasses proxy advice in common Spring setups. | Call through a proxied bean or use an appropriate transaction mechanism. |
| Checked exception in Spring yet transaction still commits | Default rollback rules typically apply to unchecked exceptions. | Configure `rollbackFor` or manage transactions per contract. |
| Jakarta Transactions using `rollbackFor` attribute | Confusing Spring with Jakarta `@Transactional`. | Use `rollbackOn`/`dontRollbackOn` per Jakarta API. |
| Returning `false` yet transaction still commits | Framework does not automatically infer business error. | Mark rollback-only or throw an appropriate exception. |
| `flush()` succeeds then transaction rolls back | Flush is not commit. | Confirm success only after commit; inspect outcome. |
| After rollback, Java entity still displays edited values | Rollback does not automatically restore in-memory object state. | End the failed context and reload state when needed. |
| Wanting to "clear flag" after marking rollback-only | API does not support reviving a marked transaction. | Roll back and start a new transaction when appropriate. |
| `getRollbackOnly()==false` yet duplicate key still happens | Flag does not predict all future DB errors. | Keep PK/UNIQUE/FK, catch commit/flush errors. |
| Two concurrent row updates still lose data | Rollback-only does not automatically detect lost updates. | `@Version`, locks, and transaction isolation matching invariants. |
| Rollback occurs yet email was sent | Side effects outside DB do not automatically roll back. | Outbox, idempotency, compensating workflows. |
| Putting `REQUIRES_NEW` everywhere to dodge shared rollback | Breaks use-case atomicity. | Split transactions only when business rules allow independent results. |
| Using `NESTED` by default with JPA entities | Savepoints and persistence context state do not auto-sync. | Verify specific support or design a different transaction boundary. |
| Calling `em.clear()` while pending changes exist | Clear detaches state and can drop unflushed changes. | Flush/clear purposefully; better yet, use separate contexts. |
| Keeping EntityManager from a failed transaction into a new request | Context may contain stale/inconsistent state. | Close and create a fresh context/transaction. |

## 25. Diagnostic Workflow When a Transaction Unexpectedly Rolls Back

Suppose a service logs:

```text
Business logic finished,
yet the database shows no data.
```

Check in order:

**Step 1 — Identify the transaction manager.** Is this resource-local `EntityTransaction`, JTA/container, or Spring `PlatformTransactionManager`? You cannot arbitrarily use a single unified API for all three.

**Step 2 — Identify the transaction boundary.** Where does the transaction start, where is commit called, and does an interceptor wrap the method automatically?

**Step 3 — Check rollback-only before finishing if possible.** For resource-local, use `isActive()` then `getRollbackOnly()`; for JTA, use `getStatus()` or registry; for Spring, observe `TransactionStatus` at an appropriate place.

**Step 4 — Find the first exception.** An inner service error may have been caught and merely logged; that very error may have already marked the transaction rollback-only.

**Step 5 — Check propagation.** Does the inner service use REQUIRED, REQUIRES_NEW, or NESTED? Was it actually invoked through transactional advice?

**Step 6 — Check errors at flush/commit.** SQL constraints, deadlocks, version conflicts, and timeouts may surface only at flush/commit, not at setters/domain methods.

**Step 7 — Inspect post-rollback data in a fresh context.** Do not use managed/detached objects from the failed transaction to conclude the database changed.

**Step 8 — Check side effects.** If emails, messages, or external payment calls happened before rollback, reconcile them using their own mechanisms.

**Step 9 — Design the fix per business semantics.** If a secondary step is allowed to fail independently, assign a separate transaction or outbox; if all steps must be atomic, propagate exceptions and roll back everything.

### 25.1. Quick Decision Tree for Resource-Local

```text
Is a transaction active? -- No --> Do not call getRollbackOnly()
          |
         Yes
          |
          v
getRollbackOnly() == true? -- Yes --> rollback(), report error / return rejected
          |
          No
          |
          v
Any exception or violated invariant? -- Yes --> rollback()
          |
          No
          |
          v
Request commit()
          |
          +-- Success --> report success
          |
          +-- Failure --> handle error, cleanup,
                           do not treat data as committed
```

Even though you can check the flag, design flows to be **exception-safe** and let `commit()` determine the final outcome of the database transaction.

## 26. Designing Business APIs When a Transaction Must Roll Back

Never let transaction status be the only thing explaining the result to the caller.

For example, if inventory reservation is rejected by policy:

```java
public record ReservationResult(
    boolean accepted,
    String reason
) {}
```

The application service can return:

```java
return new ReservationResult(
    false,
    "Exceeded per-request quantity limit"
);
```

while ensuring the transaction rolled back or no changes needing rollback were performed. **The result object expresses the business decision; rollback-only expresses the requirement to abort the transaction.**

In an HTTP application, do not return `200 OK` with "success" data just because no exception occurred in the domain method while the transaction manager is going to roll back at the end of the request.

With Spring, a transaction can roll back in the **interceptor after the method returns**. Callers must receive accurate semantics via exceptions or results designed alongside the transaction boundary, rather than deciding outcomes from a `success=true` variable set before commit.

### 26.1. Do Not Automatically Retry Unconditionally

Rollback can be caused by:

- **Business rejection**: retrying with the same input usually does nothing.
- **Optimistic locking conflict**: can reload and ask the user or retry conditionally.
- **Transient deadlock/timeout**: can retry with limits if the operation is idempotent.
- **Schema/configuration error**: infinite retries waste load and hide bugs.

Never treat every rollback-only as a transient error. To retry, classify the cause, create a **new transaction**, and ensure external side effects are not duplicated.

## 27. Self-Check Questions

**1. How do `isActive()` and `getRollbackOnly()` differ?**

`isActive()` reports whether a resource-local transaction is currently active; `getRollbackOnly()` reports whether the active transaction has been marked for mandatory rollback.

**2. Does `isActive() == true` guarantee commit will succeed?**

No. The transaction may be rollback-only or encounter an error at flush/commit.

**3. Before calling `begin()`, should you call `getRollbackOnly()`?**

No. `EntityTransaction.getRollbackOnly()` requires an active transaction; check `isActive()` first.

**4. Does `setRollbackOnly()` immediately roll back the data?**

No. It marks the transaction so it cannot commit; `rollback()` or the transaction manager's termination step performs the rollback.

**5. Can you "unset rollback-only" to commit the transaction after all?**

There is no standard API to clear the flag once marked. You must roll back and start a new transaction if business rules allow.

**6. If `commit()` is called on a rollback-only transaction, what happens?**

It cannot commit successfully; resource-local JPA may roll back and throw `RollbackException`.

**7. Does a successful `flush()` mean the transaction has committed?**

Not yet. Flush sends pending SQL per context; commit can still fail, and rollback can still cancel uncommitted SQL.

**8. In JTA, does `UserTransaction` have `getRollbackOnly()`?**

No. Use `getStatus()` with `Status` constants, or `TransactionSynchronizationRegistry` when appropriate.

**9. What does `STATUS_MARKED_ROLLBACK` in JTA mean?**

The transaction is marked for rollback, though it does not mean rollback has already completed.

**10. In Spring, why does an outer service catching an exception still hit `UnexpectedRollbackException`?**

Because an inner transactional method sharing the same transaction may have marked it rollback-only; catching does not clear the flag, so outer commit fails.

**11. Do checked exceptions always make Spring `@Transactional` roll back?**

Not under the common default configuration; declare rules like `rollbackFor` when business logic requires it.

**12. Do `@Version` and rollback-only have the same job?**

No. `@Version` helps detect concurrent updates; rollback-only indicates the transaction must not commit.

**13. Does rolling back a transaction undo an already sent email?**

No. Email is a side effect outside the DB transaction. An outbox/idempotency/compensation mechanism is needed.

**14. Is `EntityTransaction` used to coordinate transactions of a JTA EntityManager?**

No. Use the appropriate transaction manager/JTA/container APIs; `getTransaction()` on a JTA EM is invalid.

**15. After rollback, should you re-read data using the same old managed entity?**

Do not rely on old state. Open a fresh context and reload when needed, because rollback does not automatically undo all mutations on Java objects.

**16. When a child step is allowed to fail independently, should you always use `REQUIRES_NEW`?**

No. Only use it when business logic allows independent commits; otherwise, it can break use-case atomicity.

**17. Why shouldn't the rollback-only flag be used as the return result to the UI?**

Because the flag is a technical transaction state; the UI needs a business outcome, and commit can still fail afterwards.

## 28. Key Takeaways

In JPA transactions, **checking transaction status** and the **rollback-only flag** help applications avoid a dangerous assumption: "running inside a transaction means commit is guaranteed."

For **resource-local transactions**, the most important pattern is:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();

try {
    // Business operations...

    if (mustAbort) {
        tx.setRollbackOnly();
    }

    if (tx.getRollbackOnly()) {
        tx.rollback();
    } else {
        tx.commit();
    }
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This pattern assumes `mustAbort` was determined by business logic and is not meant to replace production application cleanup.

For **JTA**, properly use `UserTransaction.getStatus()`, `TransactionSynchronizationRegistry`, or `SessionContext` depending on the transaction management model. For **Spring**, use `TransactionStatus` and understand `@Transactional`, propagation, and the causes of `UnexpectedRollbackException`.

Four rules to remember:

1. **`isActive()` only says the transaction is still active**; it does not prove it can commit.
2. **`setRollbackOnly()` only marks that rollback is required**; it does not immediately revert data.
3. **`getRollbackOnly()` is queried while the transaction is active**; never call it after the transaction ends.
4. **Commit/rollback outcomes are decided by the transaction manager**, while business invariants, concurrency, caches, and side effects must be handled at their respective layers.

By clearly separating **transaction status**, **entity state**, and **business status**, JPA code becomes easier to diagnose, avoids unintended commits, and ensures failure paths are handled safely.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `EntityTransaction`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitytransaction)
- [Jakarta Transactions — Official Specification](https://jakarta.ee/specifications/transactions/)
- [Jakarta Transactions API — `UserTransaction`](https://jakarta.ee/specifications/transactions/2.0/apidocs/jakarta.transaction/jakarta/transaction/usertransaction)
- [Jakarta Transactions API — `TransactionSynchronizationRegistry`](https://jakarta.ee/specifications/transactions/2.0/apidocs/jakarta.transaction/jakarta/transaction/transactionsynchronizationregistry)
- [Spring — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
