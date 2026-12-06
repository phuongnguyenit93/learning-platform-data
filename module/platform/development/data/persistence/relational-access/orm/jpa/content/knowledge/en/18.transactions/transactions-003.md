# Coordinating begin, commit, and rollback with Error Handling

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Transactions

A JPA operation is not just "calling `persist()` to save data." For create, update, or delete use cases, the application must determine **when to start a transaction**, **what conditions allow committing**, **which errors force a rollback**, and **which resources must be released whether processing succeeds or fails**.

Consider a money transfer between two accounts. If money has been debited from the source account yet cannot be credited to the destination account, the system must avoid a state where only half of the business operation is confirmed. A transaction groups database operations into an atomic unit. However, the program is only safe when `begin()`, `commit()`, and `rollback()` are properly coordinated, and errors occurring at **any step**—including during flush or the commit operation itself—are handled.

This lesson uses **Jakarta Persistence (JPA)** as the primary context and distinguishes two common transaction management approaches:

- **`RESOURCE_LOCAL`:** the application controls `EntityTransaction` via `begin()`, `commit()`, and `rollback()`.
- **JTA/container or Spring:** a transaction manager controls the transaction; business code typically uses `@Transactional` instead of operating directly on `EntityTransaction`.

The focus is on **the transaction control workflow with proper error handling**, not just the syntax of the three methods.

---

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the distinct roles of `begin()`, `flush()`, `commit()`, `rollback()`, and `EntityManager.close()`.
2. Write a proper `try/catch/finally` block for a JPA `RESOURCE_LOCAL` transaction.
3. Roll back only while the transaction is still active, never blindly calling rollback after commit.
4. Preserve the **original error** if rollback or resource closing also throws an error.
5. Distinguish exceptions occurring before `begin`, during business processing, at `flush`, at `commit`, and at `close`.
6. Understand why `commit()` can automatically trigger flush, and why emitted SQL does not mean data is committed.
7. Properly handle a transaction marked **rollback-only**.
8. Distinguish `RESOURCE_LOCAL` transactions from JTA, Spring `@Transactional`, and exception-based rollback policies.
9. Recognize risks such as swallowing exceptions, retrying in the same persistence context, ambiguous commit outcomes, optimistic locking, and effects outside the database.
10. Design hands-on exercises that prove the atomicity of multiple write operations.

## 2. Why Must These Three Commands Be Coordinated?

A database transaction can be pictured as follows:

```text
          begin()
             |
             v
     Transaction ACTIVE
             |
       read / write entities
       persist / remove
       modify managed fields
             |
             +-- success --------> commit()
             |                        |
             |                        +-- COMMITTED
             |                        |
             |                        +-- commit fails
             |                              -> handle error and TX state
             |
             +-- failure --------> rollback()
                                      |
                                      +-- ROLLED BACK
```

### 2.1. begin(): Starting a Unit of Work

With `EntityTransaction`:

```java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
```

`begin()` starts the transaction within the scope managed by `EntityTransaction`. It **does not itself save an entity**, does not emit an INSERT on its own, and does not guarantee all side effects outside the database will be rolled back.

If a transaction is already active, calling `begin()` again is not how you create a "nested transaction"; the API may throw an error. If you need nested savepoints or transaction propagation, you must use mechanisms explicitly supported by the transaction manager/database.

### 2.2. commit(): Confirming Transaction Changes

```java
tx.commit();
```

When commit succeeds, database changes belonging to the transaction are confirmed according to the DBMS's isolation/durability rules. Before commit, the provider will normally synchronize pending changes from the persistence context via flush.

**Commit does not close the EntityManager.** An application-created EntityManager can remain open after commit. Whether entities stay managed or become detached depends on the persistence context scope and subsequent management operations.

### 2.3. rollback(): Discarding Uncommitted Changes

```java
tx.rollback();
```

Rollback is intended to discard uncommitted database operations in the current transaction. It does not:

- Undo another transaction that already committed earlier.
- Delete already sent emails, already executed HTTP requests, or files already written outside the database.
- Revert all in-memory mutations of Java objects.
- Guarantee that objects/entities in the old persistence context can safely continue to be used right after an error.

A failed transaction needs **timely rollback**, followed normally by ending the unit of work and reloading data in a fresh context if continuing.

## 3. Distinguishing flush, commit, and close

These are three milestones that are often confused:

| Operation | Responsibility | Confirms Durable Data? | Automatically Closes EntityManager? |
|---|---|---|---|
| `em.flush()` | Synchronizes pending changes from the persistence context to the database inside the transaction | **No**; rollback can still undo it | No |
| `tx.commit()` | Ends the transaction by confirming; may trigger flush | **Yes**, if commit succeeds | Not by default |
| `tx.rollback()` | Ends the transaction by discarding uncommitted changes | No | Not by default |
| `em.close()` | Releases an application-managed EntityManager and ends its context per appropriate lifecycle | **Not a commit** | Yes |

A common timeline:

```text
tx.begin()
    |
    | em.persist(order)
    | order.addLine(...)
    | customer.rename(...)
    |
    | em.flush()           <- may emit INSERT/UPDATE/DELETE
    |                        yet transaction is still uncommitted
    |
    | tx.commit()          <- confirms if successful
    |
em.close()                 <- releases EM
```

SQL may execute **earlier** than flush or commit—for example, `GenerationType.IDENTITY` sometimes forces the provider to INSERT to obtain the generated ID. On the other hand, a change on a managed entity may stay only in memory until flush. Therefore, **do not treat the moment SQL becomes visible as the commit boundary**.

---

## 4. Prerequisite: Identify the Transaction Type

Before writing code, you must know who manages the transaction.

### 4.1. RESOURCE_LOCAL with EntityTransaction

In a Java SE application or `RESOURCE_LOCAL` configuration:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("shopPU");

EntityManager em = emf.createEntityManager();

EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    // Database create/update/delete operations.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

This is the model where the application controls begin/commit/rollback directly. The snippet above illustrates the basic idea; later sections show a more robust pattern handling **errors in `begin`, rollback, and close**.

### 4.2. JTA/Container-Managed Transaction

With an EntityManager participating in a container-managed JTA transaction:

```java
@PersistenceContext
private EntityManager em;
```

The application typically lets the container control transactions via transactional services/EJB/Jakarta Transactions. Do not call:

```java
em.getTransaction().begin();
```

on a JTA EntityManager expecting it to behave like `RESOURCE_LOCAL`. `EntityManager.getTransaction()` is not the API for manually controlling a JTA-managed EntityManager; misusing it usually throws an exception.

### 4.3. Spring @Transactional

With Spring:

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    // Perform business logic.
    // Transaction manager handles begin/commit/rollback.
}
```

Spring AOP/transaction manager controls the transaction when the call goes through the appropriate interceptor mechanism. Do not manually call `em.getTransaction().begin()` inside a normal Spring `@Transactional` method.

**Rule for picking the right API:** `EntityTransaction` is for resource-local transactions; JTA/Spring use their respective transaction managers. The next sections start with `RESOURCE_LOCAL` to make every step visible, then move to framework usage.

---

## 5. Minimal RESOURCE_LOCAL Transaction Pattern with Rollback on Error

This is the structure to master first:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        // Read managed entities, check invariants,
        // perform changes belonging to one business operation.
        performBusinessOperation(em);

        tx.commit();
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }

        throw failure;
    }
} finally {
    em.close();
}
```

Flow:

1. Create `EntityManager`.
2. Obtain `EntityTransaction`.
3. Call `begin()`.
4. Perform **all database operations that must be atomic**.
5. If there are no errors, call `commit()`.
6. On `RuntimeException`, roll back if the transaction is still active and rethrow the error.
7. Whether successful or failed, close the application-created EntityManager.

### 5.1. Why Must There Be a finally Block?

If code raises an error during `find`, `persist`, query, `flush`, or `commit`, a close statement placed at the end of a regular method might not execute. `finally` ensures resources are released in a clearly controlled manner.

`EntityManagerFactory` normally lives for the application's lifecycle; do not close the EMF on every business operation. `EntityManager`, by contrast, is typically shorter-lived, scoped to a unit of work.

### 5.2. Why Rethrow the Exception?

```java
catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }

    throw failure;
}
```

Rethrowing lets the caller know the business operation **failed**. If you only roll back and silently return success, an API might report an order was created even though the database saved nothing.

You can translate persistence exceptions into appropriate domain/application exceptions, but you must preserve the fact that the transaction failed and retain logging/cause for investigation.

### 5.3. Why Only Roll Back When tx.isActive()?

There are multiple failure points:

- `tx.begin()` can fail before the transaction becomes active.
- `tx.commit()` can succeed and end the transaction.
- `tx.commit()` can fail, in some cases leaving the transaction already ended/rolled back.
- `tx.rollback()` only makes sense while a transaction still needs rolling back.

Calling rollback unconditionally can throw another exception, masking the original root cause. Checking `isActive()` reduces this risk, though checking status itself can also throw an exception in certain abnormal failure situations. The stronger pattern in the next section handles that case as well.

---

## 6. Stronger Pattern: Preserving the Original Error When Rollback Also Fails

A real-world problem: `performBusinessOperation` throws exception **A**, and then `rollback` throws exception **B** because the connection failed. If you just call rollback in catch without handling B, logs may only show B and lose A.

Java supports `Throwable.addSuppressed` to retain errors thrown during cleanup.

```java
import jakarta.persistence.EntityTransaction;

private static void rollbackIfActive(
        EntityTransaction tx,
        Throwable originalFailure) {

    try {
        if (tx.isActive()) {
            tx.rollback();
        }
    } catch (RuntimeException rollbackFailure) {
        originalFailure.addSuppressed(rollbackFailure);
    }
}
```

Usage:

```java
try {
    tx.begin();

    // Business operations...
    tx.commit();
} catch (RuntimeException | Error failure) {
    rollbackIfActive(tx, failure);
    throw failure;
}
```

Characteristics:

- `RuntimeException` covers most common JPA errors.
- `Error` is rethrown after attempting rollback; it is not silently swallowed.
- If `rollback()` or `isActive()` throws a `RuntimeException`, that error is added to `failure.getSuppressed()`.
- **The original error** remains the primary exception reaching the caller.
- Do not turn a rollback error into a signal that "everything was undone": if rollback fails, transaction/resource state may be indeterminate and that unit of work must no longer be used.

In Java, extreme failures such as JVM termination or process crashes cannot be guaranteed cleanup by `try/catch/finally`. Data durability and recovery on process death remain the responsibility of the database/transaction manager and overall system architecture.

### 6.1. Put begin() Inside the try/catch Scope

Compare two placements:

```java
tx.begin();

try {
    doWork();
    tx.commit();
} catch (RuntimeException ex) {
    // ...
}
```

If `begin()` fails, the catch above **does not run**, because begin is outside that try block. A clearer approach:

```java
try {
    tx.begin();
    doWork();
    tx.commit();
} catch (RuntimeException | Error failure) {
    rollbackIfActive(tx, failure);
    throw failure;
}
```

Then failures starting the transaction also go through appropriate logging/rollback attempts. In all cases, `em.close()` still needs to be placed in `finally`.

### 6.2. What If close() Also Fails?

The pattern:

```java
try {
    // Transaction...
} finally {
    em.close();
}
```

is good enough for many programs. However, if the try block already threw error A and `close()` also throws error B, Java may let B mask A.

For infrastructure code requiring full error preservation, you can store the primary cause and attach close errors as suppressed:

```java
Throwable primaryFailure = null;

try {
    // Transaction...
} catch (RuntimeException | Error failure) {
    primaryFailure = failure;
    throw failure;
} finally {
    try {
        em.close();
    } catch (RuntimeException closeFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(closeFailure);
        } else {
            throw closeFailure;
        }
    }
}
```

**Important:** an exception during close **after a successful commit** is a cleanup error, not proof that the transaction rolled back. If an API classifies every exception as "data was not created", it might retry and accidentally create duplicates. When designing production APIs, distinguish **transaction outcome** from **cleanup outcome**.

---

## 7. Writing a Reusable TransactionRunner

For small Java SE applications, transaction boilerplate can be extracted into a helper so business functions focus solely on data changes.

```java
package demo.persistence;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

import java.util.Objects;
import java.util.function.Function;

public final class TransactionRunner {

    private TransactionRunner() {
    }

    public static <T> T execute(
            EntityManagerFactory emf,
            Function<EntityManager, T> work) {

        Objects.requireNonNull(emf, "emf");
        Objects.requireNonNull(work, "work");

        EntityManager em = emf.createEntityManager();
        Throwable primaryFailure = null;

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                T result = work.apply(em);

                tx.commit();
                return result;
            } catch (RuntimeException | Error failure) {
                rollbackIfActive(tx, failure);
                throw failure;
            }
        } catch (RuntimeException | Error failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            try {
                em.close();
            } catch (RuntimeException closeFailure) {
                if (primaryFailure != null) {
                    primaryFailure.addSuppressed(closeFailure);
                } else {
                    throw closeFailure;
                }
            }
        }
    }

    private static void rollbackIfActive(
            EntityTransaction tx,
            Throwable originalFailure) {

        try {
            if (tx.isActive()) {
                tx.rollback();
            }
        } catch (RuntimeException rollbackFailure) {
            originalFailure.addSuppressed(rollbackFailure);
        }
    }
}
```

Usage:

```java
Long savedId = TransactionRunner.execute(emf, em -> {
    Customer customer = new Customer("An Company");

    em.persist(customer);

    return customer.getId();
});
```

Meaning:

- The Function receives an `EntityManager` **that already has an active transaction**.
- TransactionRunner returns normally only when `commit()` reports no error.
- Errors inside the Function or at `commit()` go through the rollback flow if the transaction is still active.
- Rollback/close errors do not mask the original error.
- Even on error, the EntityManager created by the helper is attempted to be closed.
- Do not share an EntityManager across multiple threads.
- The helper does not auto-retry: retries must consider **business logic and error type**.

**Important limitation:** `Function<EntityManager,T>` only allows throwing unchecked exceptions directly. If business logic needs checked exceptions, design a custom functional interface with `throws` and an explicit catch/rollback strategy. Do not convert every checked exception into an unchecked one without preserving the cause.

### 7.1. Is TransactionRunner Suitable for Spring?

Do not use this `RESOURCE_LOCAL` helper in a Spring application where EntityManager is managed by `JpaTransactionManager`/JTA. Spring already provides transaction boundaries and propagation mechanisms; manually controlling an `EntityTransaction` alongside it can conflict.

In Spring, use a `@Transactional` service or `TransactionTemplate` as appropriate, rather than creating a separate "transaction runner" alongside the transaction manager unless a clear architectural requirement demands it.

### 7.2. Do Not Keep Entities Outside the Helper Assuming They Stay Managed

`TransactionRunner.execute` closes the EM before returning control to the caller. Therefore, an entity returned from the Function can become **detached** once the helper finishes.

Example:

```java
Customer returned = TransactionRunner.execute(emf, em ->
    em.find(Customer.class, customerId)
);

// returned no longer belongs to the closed EntityManager.
returned.rename("New Name"); // Only modifies a detached object.
```

When an API only needs read data, return a DTO instead of a JPA entity:

```java
record CustomerView(Long id, String name) {}

CustomerView view = TransactionRunner.execute(emf, em -> {
    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    return new CustomerView(
        customer.getId(),
        customer.getDisplayName()
    );
});
```

This illustrates a persistence boundary; for simple read-only queries, not every environment strictly requires a resource-local transaction for `find()`, though an explicit transaction can be useful when the unit of work needs consistency.

---

## 8. Complete Business Example: Transferring Money Between Two Accounts

An easy example to see atomicity is a money transfer.

**Requirements:**

- Source and destination accounts must exist and be distinct.
- Transfer amount must be positive.
- Do not allow transferring more than the balance.
- If any step fails, the transaction must not partially confirm.
- If two requests modify the same account concurrently, a mechanism is needed to detect or control conflicts.
- Both rows must be processed in an appropriate database transaction.

### 8.1. The BankAccount Entity

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "bank_accounts")
public class BankAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "balance",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal balance;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected BankAccount() {
        // JPA
    }

    public BankAccount(BigDecimal initialBalance) {
        Objects.requireNonNull(initialBalance, "initialBalance");

        if (initialBalance.signum() < 0) {
            throw new IllegalArgumentException(
                "Initial balance must not be negative");
        }
        this.balance = initialBalance;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getBalance() {
        return balance;
    }

    public Long getVersion() {
        return version;
    }

    public void debit(BigDecimal amount) {
        requirePositive(amount);

        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }

        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    private static void requirePositive(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive");
        }
    }
}
```

Why use `BigDecimal`?

- Money should not be modeled with `double`/`float` when exact decimal-scale arithmetic is required.
- `@Column(precision=19, scale=2)` specifies the monetary column metadata in the example.
- Real-world business systems also need currency management, rounding policies, ledger/audit records, and other accounting rules.
- `@Version` aids optimistic locking in certain concurrent-update situations, but **does not replace** transaction control and business constraints.

### 8.2. Illustrative Schema

```sql
CREATE TABLE bank_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT chk_bank_accounts_balance
        CHECK (balance >= 0)
);
```

IDENTITY syntax depends on the database. The `CHECK (balance >= 0)` constraint is a final safety net for the non-negative invariant, though it does not by itself solve all concurrency scenarios or multi-party ledgers.

### 8.3. RESOURCE_LOCAL Service Using TransactionRunner

```java
package demo.service;

import demo.domain.BankAccount;
import demo.persistence.TransactionRunner;

import jakarta.persistence.EntityManagerFactory;

import java.math.BigDecimal;
import java.util.Objects;

public class TransferService {

    private final EntityManagerFactory emf;

    public TransferService(EntityManagerFactory emf) {
        this.emf = Objects.requireNonNull(emf, "emf");
    }

    public void transfer(
            Long fromId,
            Long toId,
            BigDecimal amount) {

        if (Objects.equals(fromId, toId)) {
            throw new IllegalArgumentException(
                "Source and destination must differ");
        }

        TransactionRunner.execute(emf, em -> {
            BankAccount from = em.find(
                BankAccount.class, fromId);

            BankAccount to = em.find(
                BankAccount.class, toId);

            if (from == null || to == null) {
                throw new IllegalArgumentException(
                    "Bank account not found");
            }

            from.debit(amount);
            to.credit(amount);

            return null;
        });
    }
}
```

In the normal case:

1. TransactionRunner creates an EM and starts a transaction.
2. The service loads two managed `BankAccount` entities.
3. `from.debit(amount)` reduces the source balance.
4. `to.credit(amount)` increases the destination balance.
5. JPA dirty checking synchronizes the UPDATEs on flush/commit.
6. `commit()` confirms both updates belonging to the same transaction.

If `from.debit` throws `IllegalStateException` due to insufficient funds, `credit` never runs and the transaction is rolled back.

If the second UPDATE fails at flush/commit due to the database or optimistic locking, the transaction is not half-confirmed under transaction semantics. Still, **do not consider this example sufficient as a real-world money transfer system**: production requires multiple layers such as a ledger, idempotency, auditing, double-spend prevention rules, suitable isolation, commit outcome handling, and security.

### 8.4. Conceptual SQL

With data:

```text
BankAccount#1: balance = 500.00
BankAccount#2: balance = 100.00
```

Transferring `120.00`:

```sql
BEGIN;

UPDATE bank_accounts
SET balance = 380.00,
    version = version + 1
WHERE id = 1 AND version = ?;

UPDATE bank_accounts
SET balance = 220.00,
    version = version + 1
WHERE id = 2 AND version = ?;

COMMIT;
```

This is conceptual SQL illustrating the intent; the provider may alter UPDATE order, version increment expressions, and aliases/parameters. Some providers may send SQL only at the commit stage.

If the transaction rolls back, the previously committed data remains `500.00` and `100.00`. There is no valid state where the source was debited while the destination was not credited **within the rolled-back transaction**.

---

## 9. Places Where Errors Can Occur

A transaction has many failure points, not just the business code itself.

| Failure Point | Example | How to Handle |
|---|---|---|
| Before `begin()` | Missing input, negative amount | Return error early; no need to create TX if not started |
| `begin()` | Transaction already active, resource/connection failure | Catch and check active before rollback |
| `find()/query` | JDBC exception, timeout, invalid SQL | Roll back if active, do not continue broken unit of work |
| Business validation | Insufficient funds, invariant violation | Throw exception and roll back |
| `persist()/remove()` | Invalid mapping/lifecycle | Roll back if active |
| `flush()` | NOT NULL/FK/UNIQUE/optimistic lock conflict | Roll back; do not treat old context as clean |
| `commit()` | Late-detected constraint, deadlock, connection failure | Handle exception, TX state, and possible ambiguous outcome |
| `rollback()` | Broken connection, transaction manager error | Preserve original error + attach rollback error as suppressed |
| `close()` | Resource cleanup error | Do not mask primary error; distinguish cleanup error from transaction failure |

### 9.1. Errors Can Arrive Late at Commit

Example:

```java
tx.begin();

Customer customer = new Customer("A");
em.persist(customer);

tx.commit(); // UNIQUE/FK constraints might only be detected here.
```

No exception immediately at `persist` **does not mean** the data is valid. The provider may defer SQL until `flush` or `commit`, so the catch block must cover **the `commit()` call as well**.

### 9.2. Transaction Boundaries Do Not Wrap Only One Repository Method

Suppose a business operation requires:

```text
1. Create order.
2. Decrement inventory.
3. Write event to database outbox.
4. Commit.
```

If each step uses a separate transaction, step 1 may commit before step 2 fails. The result is no longer atomic.

Define the **unit of work at the service layer** and let repositories operate within the same appropriate transaction. Do not create/commit a separate transaction inside each repository method if they are part of the same atomic business operation.

---

## 10. Handling Errors at flush()

`flush()` is a useful point to force provider synchronization and detect certain errors early before executing further logic.

```java
tx.begin();

try {
    em.persist(order);
    em.flush(); // May throw PersistenceException.

    // Only proceed if flush reports no errors.
    updateOtherTables(em);

    tx.commit();
} catch (RuntimeException | Error failure) {
    rollbackIfActive(tx, failure);
    throw failure;
}
```

Why might you call flush early?

- To detect constraint violations before running an expensive computation step.
- To have database data needed to run a subsequent query inside the same transaction.
- To isolate an error to a specific group of operations.

However:

- Flush **is not** commit.
- Flush can increase round-trips and reduce batching effectiveness.
- Do not mechanically add `flush()` after every `persist()`.
- If flush throws an error, the transaction may already be marked rollback-only; do not try to "patch" a field and continue committing as if nothing happened.

### 10.1. Do Not "Fix" an Error by Removing flush

If an `INSERT` violates `NOT NULL` and you delete the `em.flush()` call, the error simply moves to another flush or to commit. The root cause is an invalid schema/invariant/mapping, not flush "causing the bug."

Fix the input, association, constraint, or business logic; after failure, roll back the unit of work and retry from a valid state in a new context.

### 10.2. FlushMode.AUTO and Queries

Under `FlushModeType.AUTO`, a JPQL query may cause the provider to synchronize relevant changes so query results remain consistent:

```java
em.setFlushMode(FlushModeType.AUTO);
```

Consequently, a write-related exception can surface **on a seemingly read-only query**, not necessarily on the `persist`/`update` line. This further reinforces why all operations must sit inside a unified transaction handling block.

---

## 11. Rollback-Only: Transaction Marked Unable to Commit

JPA `EntityTransaction` provides the API:

```java
tx.setRollbackOnly();
boolean rollbackOnly = tx.getRollbackOnly();
```

These methods are for cases where a suitable transaction is active. Once a transaction is marked **rollback-only**, the application must not expect a successful commit; attempting commit can result in rollback and an exception per JPA rules.

### 11.1. When to Mark Rollback-Only?

Suppose a processing layer detects an invariant violation yet does not want to throw an exception at that exact spot:

```java
if (!businessRuleSatisfied) {
    tx.setRollbackOnly();
}
```

Afterwards, the processing flow must stop or return an error result properly. If execution runs through to the end of the business flow and calls commit, commit cannot confirm a transaction marked rollback-only.

In most RESOURCE_LOCAL use cases, **throwing an explicit exception** upon detecting an error is simpler: the helper catches and rolls back. `setRollbackOnly` is suitable in certain infrastructure mechanisms or when forcing a transaction to abort even if a caller catches exceptions.

### 11.2. Avoid Reading rollback-only Outside a Transaction

```java
tx.getRollbackOnly();
```

can be invalid when no transaction is active. Do not call it to "ask whether the previously committed transaction was rollback-only." Transaction status must be tracked via the active lifecycle and transaction manager method outcomes.

### 11.3. Some Exceptions Mark the Transaction Rollback-Only

After an exception from the provider, the transaction may already be marked rollback-only or no longer be valid to continue. Do not assume every `PersistenceException` allows fixing data and continuing in the same context.

Once an exception occurs in a JPA write operation, a safe approach is to roll back, close or clear the EM appropriately, and start a fresh unit of work. Do not catch a constraint violation, ignore it, and still commit prior changes unless you know the exact contract of the provider and transaction manager.

---

## 12. Errors at Commit: What Is Guaranteed and What Is Not?

A scenario that is often oversimplified:

```java
try {
    tx.commit();
} catch (RuntimeException ex) {
    // "Nothing was written for sure" — this conclusion can be wrong.
}
```

If commit throws an exception because the database rejected the transaction, the application knows commit **did not report success**, and usually the transaction is rolled back accordingly.

However, if the error stems from **losing the connection at the exact moment of commit**, the client may not know whether the database already confirmed commit. Example:

```text
Application                     Database
    |                              |
    | -------- COMMIT ------------>|
    |                              | commit succeeds
    |<------ connection lost ------X
    |
    | receives network exception
    | unsure whether DB committed
```

This is an **ambiguous commit outcome**. Trying to call rollback cannot guarantee reversing a transaction that actually committed on the database.

### 12.1. Why Blind Retries Are Dangerous

For an "create order" business operation:

```text
Attempt 1:
    INSERT order
    Database COMMIT
    Connection lost before application receives ACK

Application thinks it failed, retries Attempt 2:
    INSERT order again
    Database COMMIT

Result: two orders for one request.
```

Mechanisms needed include:

- Stable **idempotency key** for a single business request.
- Database `UNIQUE` constraint on the request key / appropriate natural key.
- Checking status with an independent query after resource recovery.
- Bounded retries with policies based on error type.
- Clear transaction boundaries; do not retry using the failed JPA object graph.

### 12.2. Data-Level Idempotency Key

Example table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(80) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(19,2) NOT NULL
);
```

If an API receives the same `request_key` twice, the database constraint can prevent creating two duplicate orders for one request. The application must clearly define what happens on a duplicate key: read back the already created result, compare payloads, and return an appropriate response; never merely swallow the constraint violation and treat it as success.

**Idempotency does not mean unconditional retry.** It is a business design so multiple executions of the same request do not cause unwanted duplicate effects.

---

## 13. Rollback Errors and Error-Preservation Principles

When rollback fails, you must honestly report that the transaction cannot be confirmed cancelled by that call.

Incorrect:

```java
try {
    doWork();
    tx.commit();
} catch (RuntimeException e) {
    tx.rollback(); // If this throws, the original exception may be masked.
    throw e;
}
```

More careful approach:

```java
catch (RuntimeException | Error failure) {
    try {
        if (tx.isActive()) {
            tx.rollback();
        }
    } catch (RuntimeException rollbackError) {
        failure.addSuppressed(rollbackError);
    }

    throw failure;
}
```

When logging the exception:

```java
logger.error("Transaction failed", failure);
```

many logging frameworks print suppressed exceptions too. When observing logs, distinguish:

- Primary error: e.g., UNIQUE constraint violation.
- Rollback error: e.g., DB connection no longer active.
- Close error: resource release error.
- Final commit state: known succeeded, known rolled back, or possibly unknown.

Do not "report rollback succeeded" merely because code **attempted to call rollback**; assertions must rest on actual results and what the transaction manager can report.

---

## 14. Do Not Reuse EntityManager After Rollback as If Nothing Happened

A failed transaction can leave Java objects containing uncommitted modifications:

```java
tx.begin();

Account source = em.find(Account.class, sourceId);
source.debit(amount);

tx.rollback();

// The source object may still hold the debited balance in memory.
```

Database rollback does not mean Java setters were automatically reversed. Depending on scope/provider, entities may become detached or persistence context state may no longer be fit to continue.

### 14.1. How to Continue Safely

```text
Transaction fails
    |
    +-- roll back if still active
    |
    +-- end unit of work
    |
    +-- close/clear context appropriately
    |
    +-- open new transaction and context
    |
    +-- reload entities from database
    |
    +-- reapply valid business input
```

Do not take an old object after rollback and call `em.merge` in a new transaction without checking, as you might accidentally persist the very changes that were supposed to be discarded.

### 14.2. Generated ID After Rollback

With `GenerationType.IDENTITY` or sequences, a new entity may already have received an ID before the transaction rolled back. That ID **is not proof** that the record committed.

If retrying entity creation, usually create a **new object from the request data** after checking outcome and idempotency, rather than calling `persist` again on a rolled-back object still carrying a generated ID. The provider may treat the old object as detached or throw a state error.

### 14.3. Rollback Is Not an Undo Outside the DB

If you wrote:

```java
tx.begin();
em.persist(order);
emailSender.sendOrderConfirmation(order);
tx.rollback();
```

the email may have been sent successfully even though the order rolled back. A database transaction cannot pull an email back out of the recipient's inbox.

External side effects such as emails, message brokers, payment charges, object storage writes, or HTTP APIs require their own coordination strategy. A common approach is **transactional outbox**: write the event to an outbox table **in the same transaction** as business data, then have a worker deliver it after commit. Retry/idempotency mechanisms are needed on the worker side to handle duplicate deliveries.

---

## 15. Checking Business Conditions Before Commit

A use case typically consists of:

```text
begin()
    |
    +-- load entities
    +-- check permissions / business conditions
    +-- modify data
    +-- optional flush
    |
commit()
```

Example:

```java
tx.begin();

try {
    InventoryItem item = em.find(
        InventoryItem.class, itemId);

    if (item == null) {
        throw new IllegalArgumentException("Item not found");
    }

    if (item.getAvailableQuantity() < requested) {
        throw new IllegalStateException("Insufficient inventory");
    }

    item.reserve(requested);

    tx.commit();
} catch (RuntimeException | Error failure) {
    rollbackIfActive(tx, failure);
    throw failure;
}
```

The illustrative code assumes an `InventoryItem` entity with getters and a `reserve` domain method. Validating before updating helps return meaningful errors, yet in concurrent systems you also need:

- Optimistic locking (`@Version`).
- Pessimistic locking if appropriate.
- Database constraints to protect invariants.
- Transaction isolation and a controlled retry policy.

Using `if (quantity >= requested)` alone is **not enough** to prevent two concurrent transactions from reserving the same inventory. You must ensure checked and updated data participate in an appropriate concurrency mechanism.

---

## 16. Optimistic Locking and Transaction Rollback

With an entity having:

```java
@Version
private Long version;
```

the provider can check the version on UPDATE/DELETE.

```text
TX A reads Product#10, version=5.
TX B reads Product#10, version=5.

TX B:
  modifies, commits -> version=6.

TX A:
  modifies, flushes/commits with version=5.
  -> optimistic locking conflict.
  -> transaction cannot finish as desired.
```

JPA can throw `OptimisticLockException` at flush or commit, not necessarily at the setter.

Handling pattern:

```java
try {
    tx.begin();

    Product product = em.find(Product.class, productId);
    product.adjustStock(delta);

    tx.commit();
} catch (RuntimeException | Error failure) {
    rollbackIfActive(tx, failure);
    throw failure;
}
```

The code above is just a skeleton assuming entity `Product` has `adjustStock`. If retry on optimistic conflict is needed:

1. Determine whether the exception is genuinely a retryable conflict.
2. Roll back and release the old context.
3. Open a new transaction and read the fresh version and data.
4. Re-check business rules.
5. Reapply the **intent** of the change, do not copy the entire old state.
6. Commit, capping the maximum number of retries.

Do not retry every `PersistenceException`; syntax errors, wrong mappings, missing tables, or invalid permissions will not heal themselves on rerun.

---

## 17. Spring @Transactional: Declarative Version of begin/commit/rollback

In Spring Data JPA, services commonly use:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public Long createOrder(CreateOrderCommand command) {
        Order order = Order.createFrom(command);

        orderRepository.save(order);

        return order.getId();
    }
}
```

`OrderRepository`, `CreateOrderCommand`, and `Order` are hypothetical application domain components.

Under standard Spring proxy configuration:

1. Calls to the service go through the transaction interceptor.
2. The transaction manager starts or joins the current transaction.
3. Repositories operate with the EntityManager/context managed for the transaction.
4. If the method completes normally, the transaction manager attempts to commit.
5. If an exception requiring rollback exits the method, the transaction manager rolls back according to policy.
6. Resources are cleaned up by the framework; the service does not manually call `em.close()` on the injected EntityManager.

### 17.1. Spring Rollback by Exception Type

In Spring's common default configuration, rollback automatically applies when a method throws an **unchecked `RuntimeException` or `Error`**; for normal **checked exceptions**, the transaction may still commit unless configured otherwise.

Example checked business exception:

```java
public class PaymentRejectedException extends Exception {

    public PaymentRejectedException(String message) {
        super(message);
    }
}
```

If rollback is desired for that exception type:

```java
@Transactional(rollbackFor = PaymentRejectedException.class)
public void confirmPayment(PaymentCommand command)
        throws PaymentRejectedException {

    // Write data, check business logic...
    if (paymentRejected(command)) {
        throw new PaymentRejectedException("Payment rejected");
    }
}
```

`paymentRejected` and `PaymentCommand` represent hypothetical business logic. Spring can be configured with different default rollback policies, so check your actual version and transaction configuration instead of generalizing across all Spring apps.

### 17.2. Do Not Swallow RuntimeException Inside @Transactional

Dangerous example:

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    try {
        repository.save(createEntity(command));
    } catch (RuntimeException ex) {
        logger.error("Create order failed", ex);
        // Method returns normally: interceptor may try to commit.
    }
}
```

If an error is caught and swallowed, the interceptor may see the method succeed and attempt commit, unless the transaction/provider already marked rollback-only. The result can be partial changes or `UnexpectedRollbackException` depending on the situation.

Better approaches:

- Rethrow the exception or translate it to an appropriate exception that still triggers rollback.
- If forced to return a result without throwing, mark the transaction rollback-only using Spring's supported API.
- Never mark rollback-only and then keep processing as if commit could succeed.

Example using Spring's API:

```java
import org.springframework.transaction.interceptor
    .TransactionAspectSupport;

@Transactional
public OperationResult attemptOperation(Command command) {
    try {
        performOperation(command);
        return OperationResult.success();
    } catch (KnownBusinessException ex) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();

        return OperationResult.failed(ex.getMessage());
    }
}
```

This snippet illustrates the case where returning an error object instead of throwing is required; `OperationResult`, `KnownBusinessException`, and `Command` are application types. It relies on code actually running inside a transaction managed by the Spring interceptor. In many projects, throwing an exception and letting the API layer convert it into an error response remains simpler and clearer.

### 17.3. @Transactional Self-Invocation

Example:

```java
@Service
public class PaymentService {

    public void outer() {
        inner(); // Direct call on the same instance.
    }

    @Transactional
    public void inner() {
        // ...
    }
}
```

In common Spring proxy AOP mode, an internal call to `inner()` on the same object typically **does not pass through the proxy**, so `inner`'s `@Transactional` annotation may not apply as intended.

Common solutions are placing the transactional boundary on a public service method called through the proxy from outside, or splitting into a separate service and calling via the injected bean proxy. Do not assume "having the annotation on the method" guarantees a transaction has started.

---

## 18. Transaction Propagation and Partial Commit Risks

Spring has propagation policies. Two common ones:

- `Propagation.REQUIRED`: joins the active transaction if present, otherwise creates a new one.
- `Propagation.REQUIRES_NEW`: opens an independent transaction, suspending the outer transaction per the transaction manager mechanism.

Example:

```java
@Transactional
public void placeOrder() {
    // Transaction A.
    orderRepository.save(order);

    inventoryService.reserveInNewTransaction(...);
    // Transaction B may have already committed independently.
}
```

If `reserveInNewTransaction` actually runs with `REQUIRES_NEW` via a Spring proxy, the reservation can commit separately even if transaction A later rolls back. When both operations must be atomic together, this can be a **design bug**.

### 18.1. One Transaction per Atomic Use Case

If creating Order and decrementing Inventory must succeed together:

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = createOrder(command);
    reserveInventory(command);
    saveOrder(order);
}
```

Inner repositories/services should join the current transaction by design, not arbitrarily commit separately. This does not mean every service call must be lumped into one giant transaction; define the unit of work according to business invariants.

### 18.2. REQUIRES_NEW Sometimes Has a Specific Purpose

For example, recording an audit log of a failed business operation in an independent transaction. In that case, committing the audit even when the main transaction rolls back may be a valid requirement.

Document each transaction's outcome clearly rather than assuming everything rolls back with the outer transaction. If the audit is security/compliance-critical, audit failures and consistency must still be considered.

### 18.3. UnexpectedRollbackException

An inner transaction may mark the shared current transaction rollback-only and then throw an exception; an outer layer catches the exception and tries to continue and commit. When the outer transaction commits, Spring can throw `UnexpectedRollbackException` because the transaction was already marked uncommittable.

This is a necessary signal: the caller must not receive a "success" result when changes were rolled back. Never try to swallow the exception and claim the transaction committed.

---

## 19. JTA: Who Calls begin/commit/rollback?

In a Jakarta EE environment, the container can manage transactions via JTA and component transaction attributes. With declarative transactions, the application focuses on business logic:

```java
@Stateless
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    public void createOrder(OrderData input) {
        Order order = new Order(input);
        em.persist(order);
    }
}
```

This example assumes Jakarta Enterprise Beans with suitable default container-managed transactions; `Order` and `OrderData` are domain classes. The container starts/joins the transaction, attempts commit when the method finishes, and rolls back according to exception/transaction-attribute policies.

### 19.1. UserTransaction for Programmatic JTA

In environments allowing programmatic JTA management, `jakarta.transaction.UserTransaction` is available:

```java
@Resource
private UserTransaction userTransaction;
```

The API provides methods like `begin()`, `commit()`, `rollback()`. However:

- Use only in components/environments permitting bean-managed transactions.
- Do not control JTA using `EntityManager.getTransaction()`.
- If the EntityManager does not auto-synchronize with JTA, understand `joinTransaction()` and synchronization types.
- Handle checked exceptions from the JTA API per contract.
- Do not nest `begin()` calls on the same transaction without a proper nesting mechanism.

### 19.2. When Marking Rollback Is Needed in Container-Managed Transactions

In container-managed components, use the appropriate container/transaction manager API to mark rollback-only instead of manually calling `UserTransaction.rollback()` on a container-owned transaction.

The goal is the same: prevent the transaction from committing when business logic fails. The specific mechanism differs from `RESOURCE_LOCAL`, so do not copy `EntityTransaction` boilerplate across all environments.

### 19.3. JTA Can Span Multiple Resources

JTA is capable of coordinating transactions across multiple resources depending on transaction manager configuration and resource XA support. However, **not every connection or service is automatically enlisted** in a JTA transaction. HTTP APIs, email sending, or uncoordinated messages can still produce effects outside the transaction.

Do not use the name "JTA" to claim everything inside a method can automatically be rolled back.

---

## 20. Transaction Boundaries, Exceptions, and the API Layer

A backend API typically has layers:

```text
Controller
   |
   v
Application Service
   |    <- transaction boundary here
   +--> Repository A
   +--> Repository B
   +--> Domain validation
   +--> Outbox repository
   |
   v
Commit
   |
   v
Response
```

The controller layer must not report success before the service transaction has finished per framework semantics. Meanwhile, the controller needs to map exceptions to appropriate HTTP responses.

Examples:

| Scenario | Potentially Appropriate API Response |
|---|---|
| Invalid request validation | 400 |
| Insufficient stock / domain rule violation | 409 or agreed business error code |
| Optimistic locking conflict | 409 |
| Resource not found | 404 |
| DB unavailable | 503 or 500 depending on architecture |
| Ambiguous commit outcome | Error response with idempotency/reconciliation policy |
| Success and committed | 200/201 per API semantics |

The table merely suggests HTTP directions; it is not a fixed JPA rule. What matters is **never turning a transaction exception into a "success" response** without proof of a durable outcome.

### 20.1. Where to Log?

Not every layer needs to log the exact same stack trace as a brand-new error. A manageable approach is:

- The transaction helper/service layer handles rollback and rethrows.
- The API boundary layer logs the error with safe context and correlation ID, then returns the response.
- Logging does not expose passwords, sensitive data, or sensitive SQL parameters in public logs.
- If rollback/close failed, log suppressed exceptions alongside the primary error.

### 20.2. Do Not Catch Exceptions Too Broadly and Continue

Incorrect:

```java
catch (Exception ex) {
    logger.warn("Ignored", ex);
}
tx.commit();
```

Catching every exception to "keep the system running" can leave the transaction partially written or committing when invariants are already violated. If an error invalidates the use case, the transaction must be aborted and the caller must know the outcome.

---

## 21. Side Effects Outside the Database: Choose the Right Timing

A common mistake:

```java
tx.begin();

Order order = createOrder();
em.persist(order);

paymentGateway.charge(order.getTotal());
emailSender.sendConfirmation(order);

tx.commit();
```

If charging succeeds and the email is sent, yet DB commit fails, the database transaction cannot reverse external effects. Conversely, if DB commit succeeds yet a network timeout tricks the app into thinking it failed, retrying could double-charge without idempotency.

### 21.1. Transactional Outbox

A common solution for emitting events after commit:

```text
BEGIN DB TRANSACTION
    INSERT purchase_orders(...)
    INSERT outbox_events(..., event_id, payload, status='NEW')
COMMIT

Worker reads committed outbox_events
    |
    +-- sends message/email via external system
    +-- marks as sent
    +-- retries on error
```

Both Order and OutboxEvent are written in the same database transaction. On rollback, neither record is confirmed. The worker only sees committed outbox records per DB isolation policy.

However, outbox **does not by itself guarantee exactly-once delivery**. The worker may send and then fail before marking "sent"; the event is sent again on retry. Receivers/delivery mechanisms need proper idempotency or deduplication.

### 21.2. Do Not Solve This by Holding the Transaction Open While Waiting on the Network

Calling a slow HTTP service inside a database transaction can hold locks/connections for a long time, increasing deadlocks, timeouts, and reducing throughput. Design workflows/outbox/sagas for long-running or distributed side effects.

Short transactions do not mean giving up consistency: use outbox, state machines, and confirmation/compensation steps according to your architecture.

---

## 22. Cases Requiring Savepoints or Nested Transactions

`EntityTransaction` does not define a portable API like:

```java
tx.begin();
tx.begin(); // Not a way to open a JPA nested transaction.
```

If a use case needs to roll back one part independently while keeping the outer transaction, you may need:

- JDBC savepoints in a controlled environment.
- Transaction manager mechanisms supporting nested propagation.
- Splitting transactions and redesigning invariants.
- A compensating workflow, saga, or outbox.

Do not arbitrarily mix raw JDBC operations on the connection with a JPA EntityManager without controlling flushing, the persistence context, connection enlistment, and the transaction manager. Bulk SQL/JDBC can make managed entity state stale.

### 22.1. Bulk JPQL Also Requires a Transaction

```java
int updated = em.createQuery(
    "update InventoryItem i " +
    "set i.reserved = i.reserved + :amount " +
    "where i.id = :id"
)
.setParameter("amount", amount)
.setParameter("id", id)
.executeUpdate();
```

Bulk updates require an appropriate transaction and can bypass dirty checking on individual managed entities; the context may still hold old data. After bulk operations, handle flush/clear/refresh with an appropriate strategy.

Do not use bulk queries to "bypass" transaction failures without ensuring consistency. They are just another form of database operation within the same transaction boundary.

---

## 23. Hands-on Practice: Testing Each begin/commit/rollback Branch

You can use Java SE with a JPA provider and a relational database to observe SQL/transactions.

### 23.1. Reference persistence.xml

File `src/main/resources/META-INF/persistence.xml` for Hibernate ORM and H2:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">

    <persistence-unit name="shopPU"
                      transaction-type="RESOURCE_LOCAL">

        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.domain.BankAccount</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:transaction_demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <!-- Only for learning databases. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql"
                      value="true"/>
            <property name="hibernate.format_sql"
                      value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Compatible dependencies for Jakarta Persistence API, Hibernate ORM provider, and H2 JDBC driver are needed. `hibernate.hbm2ddl.auto=create-drop` can wipe data, so **do not use it on a production database**.

### 23.2. Part A — Successful Transaction

1. Create two accounts with balances `500.00` and `100.00`.
2. Use `TransactionRunner` to persist each account or both in one transaction.
3. Record the IDs after commit.
4. Run the service transferring `120.00` from account A to B.
5. Open a new EntityManager and read both balances.
6. Expected result: `380.00` and `220.00`.
7. Observe the timing of SQL UPDATE and commit.

This is the happy path:

```text
begin -> load -> debit -> credit -> commit -> close
```

### 23.3. Part B — Business Validation Failure

1. Continue with account A having `380.00`.
2. Attempt to transfer `999.00`.
3. `debit` throws `IllegalStateException`.
4. TransactionRunner calls rollback if the transaction is still active.
5. Open a new EM and verify both balances remain unchanged.
6. Confirm the caller receives an error, not a success response.

Path:

```text
begin -> load -> validation failure -> rollback -> close
```

### 23.4. Part C — Constraint Violation at Flush

1. Add a `CHECK (balance >= 0)` constraint or a test table with `UNIQUE`.
2. Create data violating the constraint inside a transaction.
3. Call `em.flush()` to observe where the exception appears.
4. Catch the exception, roll back, and close.
5. Read data with a new EM to prove no violating row was committed.
6. Try removing flush and see whether the error surfaces late at commit.

Never try to reuse a transaction that hit a write error and continue committing.

### 23.5. Part D — Error After Modifying a Java Object

1. Load the source account into the persistence context.
2. Call `debit` to decrease the balance in memory.
3. Intentionally throw an exception before the `credit` step.
4. Roll back.
5. Print the balance of the old Java object (it may still show decreased).
6. Use a new EM to read the committed database balance.
7. Explain the difference between **DB rollback** and **reverting Java objects**.

### 23.6. Part E — Error Detected at Commit

1. Set up a mapping/constraint whose error is detected at flush/commit.
2. Do not call flush explicitly.
3. Call commit.
4. Observe the exception and transaction state.
5. Note whether rollback is still permitted/called.
6. Do not assert commit succeeded merely because `persist()` earlier did not error.

There is no need to simulate real network failure without a chaos testing environment; ambiguous commit outcomes can be analyzed via a simulated timeline.

### 23.7. Part F — Rollback Also Throws an Exception

No need to break a real database connection. You can verify at unit-test level using a fake/mock `EntityTransaction` such that:

```text
doWork()      -> throws IllegalStateException("Business failed")
tx.isActive() -> true
tx.rollback() -> throws RuntimeException("Rollback failed")
```

Expected checks:

- The primary error remains `IllegalStateException("Business failed")`.
- The rollback error appears in `getSuppressed()` of the primary error.
- The caller knows the transaction failed and does not assume rollback definitely completed.
- EntityManager is still attempted to close.

### 23.8. Part G — Spring rollbackFor

1. Create a Spring `@Transactional` service throwing a checked exception.
2. Observe the default rollback policy of your current version/config.
3. Add `rollbackFor = CheckedException.class`.
4. Rerun and check data in a new transaction.
5. Try catching the exception inside the service and returning normally.
6. Compare with rethrowing the exception or marking rollback-only.
7. Explain why a method returning normally does not always mean the business operation was valid.

### 23.9. Part H — Idempotency and Retries

1. Create an order table with `request_key UNIQUE`.
2. Send the same request key twice.
3. Verify there are not two orders for one request.
4. Design the response when the key already exists: look up the existing result and compare payloads.
5. Simulate losing the ACK after commit.
6. Explain why retrying without idempotency can create duplicates.

### 23.10. Results Table

| Scenario | Failure Point | What Must the Transaction Do? | Expected DB State |
|---|---|---|---|
| Valid transfer | None | Commit | Both balances change together |
| Insufficient funds | Business validation | Roll back | Unchanged |
| UNIQUE/FK/NOT NULL error | Flush or commit | Roll back if active; report error | No violating data committed |
| Optimistic locking conflict | Flush/commit | Roll back; consider new-context retry | No silent overwrite |
| begin fails | `begin()` | Do not commit; roll back if active | Unit of work not confirmed |
| rollback fails | `rollback()` | Keep original error + suppressed | Outcome needs verification |
| close fails after commit | Cleanup | Report exact error type | Commit may have succeeded |
| Connection lost during commit | `commit()` | Do not retry blindly; use idempotency/reconciliation | Possibly unknown |
| SQL flushed, then rollback | After flush | Roll back | Uncommitted changes discarded |
| Checked exception in Spring | Business layer | Depends on rollback policy | May commit if rollback not configured |

---

## 24. Common Programming Mistakes

### 24.1. Forgetting begin Before Writing

```java
em.persist(order);
em.flush();
```

If an appropriate transaction is not active, operations requiring a transaction may throw `TransactionRequiredException` or show provider-specific behavior. In `RESOURCE_LOCAL`, start the transaction before write operations.

### 24.2. Committing Inside finally

Incorrect:

```java
try {
    performOperation();
} finally {
    tx.commit();
}
```

When `performOperation` throws an exception, finally still attempts to commit changes made before the error. This **must not be done** for a unit of work requiring atomicity.

Commit belongs only on the success branch, never in unconditional cleanup.

### 24.3. Rolling Back in finally Without Checking State

Incorrect:

```java
try {
    tx.begin();
    performOperation();
    tx.commit();
} finally {
    tx.rollback();
}
```

After a successful commit, the transaction is normally no longer active. An extra rollback can throw an exception. In particular, a rollback error may trick the caller into thinking the operation failed even though commit succeeded.

### 24.4. Swallowing Exceptions After Rollback

Incorrect:

```java
catch (RuntimeException ex) {
    tx.rollback();
    return OperationResult.success();
}
```

A rolled-back transaction cannot be reported as successful just because "the system caught the error." Return a failure result or rethrow the exception per the API contract.

### 24.5. Letting Rollback Errors Mask the Original Error

Incorrect:

```java
catch (RuntimeException ex) {
    tx.rollback(); // If rollback throws, ex is masked.
    throw ex;
}
```

Use suppressed exceptions or an appropriate logging mechanism.

### 24.6. Thinking em.flush() Already Committed

After flush, data can still roll back. Do not send an "order confirmed" notification just because SQL INSERT appeared in the logs.

### 24.7. Trying to Continue a Transaction After PersistenceException

If flush fails due to a constraint, the JPA provider/transaction manager may mark rollback-only. Editing a field and trying to commit again is generally not a reliable pattern. Roll back and create a new unit of work.

### 24.8. Using the Same EntityManager Across Multiple Threads

`EntityManager` is not safe to share concurrently across multiple requests/threads. `EntityManagerFactory` is reused across the application lifecycle; EntityManager is created/bound per appropriate unit of work.

### 24.9. Thinking Every RuntimeException Is Retryable

Validation errors such as insufficient funds or permission denied do not resolve themselves after a few retries. Retry only when business policy and error type allow, with a bounded retry limit.

### 24.10. Failing to Distinguish Commit Errors from Close Errors

An exception occurring after `tx.commit()` succeeded but inside `em.close()` does not prove the write operation rolled back. Logging/monitoring and retry policies should preserve the error phase.

### 24.11. Letting a Repository Commit Mid-Operation

If a business operation needs three changes to be atomic together, do not commit inside each repository and expect the outer service to roll them all back. Define the boundary at the service layer.

### 24.12. Calling em.getTransaction() on a JTA-Managed EntityManager

The resource-local API is not for controlling JTA. In Jakarta EE/Spring, use the properly configured transaction manager.

### 24.13. Using Checked Exceptions in Spring While Forgetting Rollback Policy

If a `@Transactional` method throws a checked exception, Spring may not roll back under common default policies. Use `rollbackFor` or an application-wide policy suitable for the error type.

### 24.14. Relying on Spring Internal Calls Bypassing Proxies

`@Transactional` on a method called via self-invocation may not be applied in Spring proxy mode. Verify actual boundaries rather than relying on the presence of an annotation.

### 24.15. Calling External APIs While DB Transaction Is Open and Assuming Rollback Covers Everything

DB rollback does not undo external side effects. Use outbox/saga/idempotency or a suitable coordination architecture.

---

## 25. Error-Handling Transaction Design Checklist

Before finalizing a JPA data-writing use case, answer:

| Question | Decision to Make |
|---|---|
| Who owns the transaction? | RESOURCE_LOCAL, JTA, or Spring transaction manager |
| When does it start? | Before the group of operations that must be atomic |
| Which operations must share the transaction? | Multi-table writes bound by a shared invariant |
| When does it commit? | Only after logic is valid and no error prevents confirmation |
| What if begin fails? | Do not commit; check active before rollback |
| What if business validation fails? | Roll back and return error per contract |
| What if flush fails? | Do not continue using the transaction normally |
| What if commit fails? | Distinguish failure/rollback from unknown network outcomes |
| What if rollback also fails? | Preserve original error and attach suppressed |
| What if close also fails? | Do not mask primary error; do not treat close error as rollback |
| Are entities reused after rollback? | Reload in a new context when needed |
| Are there effects outside the DB? | Outbox, idempotency, saga, or coordination mechanism |
| Are concurrent updates handled? | Version/locking/isolation/constraints |
| Are there retries? | Only for classified errors, using a new unit of work and limits |
| Is there different transaction propagation? | Ensure no accidental partial commits |
| Are error branches tested? | Test begin, business, flush, commit, rollback, cleanup |
| How is DB observed after commit/rollback? | Use a new context to avoid first-level cache confusion |

---

## 26. Mnemonic Diagram

```text
RESOURCE_LOCAL JPA

EntityManager em = emf.createEntityManager()
                 |
                 v
       EntityTransaction tx
                 |
          +------v-------+
          | try          |
          |   tx.begin() |
          |   doWork()   |
          |   tx.commit()|
          +------+-------+
                 |
          success|failure
                 |     \
                 |      \ catch
                 |       \ rollback IF ACTIVE
                 |        \ preserve original error
                 v         v
              committed   error reported
                 \         /
                  \       /
                   finally
                       |
                    em.close()


Remember 5 rules:
  1. BEGIN before the unit of work needing atomicity.
  2. COMMIT only on the success branch.
  3. ROLLBACK on error if TX is still active.
  4. Never mask the original error with rollback/close errors.
  5. Never treat flushed SQL as committed data.
```

## 27. Review Questions

1. Why must `begin()`, `commit()`, and `rollback()` be designed together around a unit of work?
2. Is `EntityTransaction` meant for RESOURCE_LOCAL or JTA-managed EntityManagers?
3. If a business method modifies two entities and then throws an exception before commit, what should happen?
4. Why must commit never be placed in `finally`?
5. Why should rollback not be called unconditionally in `finally`?
6. How does `tx.isActive()` help before rollback?
7. If `tx.isActive()` or `tx.rollback()` throws an exception while handling an original error, how do you keep both errors?
8. What role does `Throwable.addSuppressed` play in cleanup?
9. `flush()` emits SQL yet `rollback()` can still undo it — why?
10. Why can an exception surface at `commit()` instead of `persist()`?
11. Can a transaction marked rollback-only be committed successfully?
12. Should you continue using the same persistence context after flush fails?
13. Why does an entity having received an ID not guarantee the INSERT committed?
14. If close fails after a successful commit, should you automatically retry creating the entity?
15. What outcome state can losing the connection right at commit produce?
16. What risk does an idempotency key solve during retries?
17. How does `@Version` support handling concurrent conflicts?
18. How does Spring `@Transactional` differ from calling `EntityTransaction.begin()` directly?
19. With checked exceptions in Spring, when is `rollbackFor` needed?
20. Why can catching an exception and returning normally inside `@Transactional` cause the code to attempt commit?
21. How can `Propagation.REQUIRES_NEW` break use-case atomicity?
22. Why can self-invocation cause `@Transactional` not to activate in Spring proxy mode?
23. Can rolling back the database undo an email that was already sent?
24. What does transactional outbox solve, and where is idempotency still required?
25. Why should a retry after an optimistic lock conflict open a new transaction/context?
26. Why should you avoid keeping a database transaction open while waiting on a slow HTTP service?
27. When writing tests, why should you read back with a new EntityManager after rollback?
28. What is the difference between an error inside the transaction and a cleanup error after the transaction?

## 28. Summary

```text
SUCCESS
    begin
      -> valid business operations
      -> flush if needed
      -> commit succeeds
      -> close EntityManager

FAILURE
    begin or doWork or flush or commit throws error
      -> if still active: attempt rollback
      -> keep original error, attach rollback error as suppressed
      -> close EntityManager
      -> report failure / handle indeterminate outcome

NEVER
    - commit unconditionally in finally
    - swallow exceptions and report success
    - treat flush as commit
    - retry blindly after commit failure
    - reuse rolled-back graph as clean state
    - use EntityTransaction to control a JTA-managed EM
```

**Closing rule:** Treat **`begin()` — business logic — `commit()`** as a single success path; any error that can invalidate that path must go through **rollback if the transaction is still active, preservation of the original exception, and resource release**. In systems using JTA or Spring, apply the exact same principle while delegating transaction control to the transaction manager. At the same time, distinguish business errors, database errors, rollback/cleanup errors, and indeterminate commit outcomes to make accurate decisions about retries, idempotency, and responses.
