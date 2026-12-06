# Distinguishing `LockTimeoutException` and `PessimisticLockException` in JPA

## 1. Problem: a pessimistic lock request can fail in two ways

In an application using a relational database, two transactions may need to modify the same record at the same time. If the first transaction is holding a lock, the second transaction may have to wait. With JPA (Jakarta Persistence), the application requests a pessimistic lock using `LockModeType.PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, or `PESSIMISTIC_FORCE_INCREMENT`, typically within an active transaction.

For example: two withdrawal requests both want to update the same account. Request A locks the account and has not finished its transaction yet; Request B calls `EntityManager.find(...)` with `PESSIMISTIC_WRITE` on that account. B may wait, acquire the lock when A finishes, or fail due to the database's wait limit or locking conditions.

When a pessimistic lock acquisition fails, JPA distinguishes two situations:

- **`LockTimeoutException`:** the statement-level operation failed, but under the JPA contract, the provider **does not mark the entire transaction as rollback-only** solely because of this lock failure.
- **`PessimisticLockException`:** a lock failure that causes **the entire transaction to roll back**; the provider must mark the transaction for rollback.

This is the primary distinction. The name `LockTimeoutException` suggests "timed out waiting", but **you cannot classify the two exceptions solely by the number of seconds waited**. The scope of the error's impact on the transaction is the criterion defined by the JPA specification.

## 2. Direct comparison

| Criterion | `LockTimeoutException` | `PessimisticLockException` |
|---|---|---|
| Meaning according to JPA | Failed to acquire pessimistic lock; the failure is handled at the **statement level** | Failed to acquire pessimistic lock; the failure causes the **transaction to roll back** |
| Transaction state per specification | The provider does not mark rollback-only solely due to this exception | The provider marks the transaction rollback-only |
| Can the same transaction continue? | **Possible under the JPA contract**, if the actual environment still allows it and the business logic is safe | **No** — should not continue work and try to commit that transaction |
| Typical handling | Report resource busy, retry later, or proactively roll back to retry the entire business operation | Abort the current transaction; if retrying, re-run in a **new transaction** |
| Does it always occur strictly when wait time expires? | Do not infer from the name; depends on how the provider/database reports errors and rollback scope | No; deadlocks or other lock contention errors can also lead to this case |
| Jakarta Persistence package | `jakarta.persistence.LockTimeoutException` | `jakarta.persistence.PessimisticLockException` |
| Exception type | Runtime exception, extends `PersistenceException` | Runtime exception, extends `PersistenceException` |

Both are JPA-layer exceptions. Specific SQL errors, deadlock conditions, configured timeouts, or exception translation can vary across PostgreSQL, MySQL, Oracle, SQL Server, and across JPA providers. Therefore, **there is no universal rule** that "a lock wait timeout in database X always produces exception A" or "a deadlock always produces exception B".

## 3. Properly understanding statement-level and transaction-level rollback

Suppose two transactions run concurrently:

~~~text
Transaction A                       Transaction B
BEGIN                               BEGIN
Read + hold lock on record #42      Request PESSIMISTIC_WRITE #42
Continue processing                 Wait for lock...
(not yet COMMIT/ROLLBACK)           Failed to acquire lock
~~~

From the point where B fails to acquire the lock, there are two possibilities according to JPA exception semantics.

### 3.1. Statement-only failure: `LockTimeoutException`

~~~text
B: BEGIN
B: UPDATE/SELECT ... requesting lock
B:   ↳ lock request fails
B:   ↳ provider throws LockTimeoutException
B:   ↳ provider does not automatically mark transaction rollback-only
B: application decides to continue valid work or roll back itself
~~~

This means **a lock acquisition failure does not automatically cancel all prior operations in the transaction under the JPA contract**. For example, the application might decide to skip an optional task when the lock cannot be acquired, if the transaction and persistence context state are actually still usable.

However, this is **not a guarantee that every database allows executing further SQL** after a statement error. Some databases put the transaction into an aborted/error state until rollback. Additionally, a transaction management framework may actively decide to roll back when an exception escapes a method. You must check the actual state rather than assuming catching the exception always lets you proceed.

### 3.2. Failure that aborts the entire transaction: `PessimisticLockException`

~~~text
B: BEGIN
B: perform several valid operations
B: attempt to acquire lock #42
B:   ↳ database/provider determines a transaction-level failure
B:   ↳ provider throws PessimisticLockException
B:   ↳ transaction is marked rollback-only
B: all changes in the current transaction must be rolled back
B: to retry → start another transaction
~~~

Suppose B has already written an order status before locking the account. If the exception is `PessimisticLockException`, the order update must not be treated as a result that can be committed independently in the same transaction. You must roll back and re-execute the business operation in a new transaction if you want to retry.

**Key takeaway:** "The statement was aborted" and "the transaction was aborted" are two different scopes. They do not necessarily map one-to-one to "timeout" and "deadlock" in SQL-layer descriptions.

## 4. How to request a pessimistic lock in JPA

The example below uses Jakarta Persistence (`jakarta.persistence.*` names). For legacy JPA 2.x projects still using `javax.persistence.*`, the corresponding package names and hint keys differ.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import java.util.Map;

Account account = entityManager.find(
    Account.class,
    accountId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 1_500)
);
~~~

In this example:

- `PESSIMISTIC_WRITE` requests a lock suitable for an update operation; the actual SQL may resemble `SELECT ... FOR UPDATE`, depending on the database and provider.
- The `jakarta.persistence.lock.timeout` hint has a value of **1,500 milliseconds**: the application requests limiting the lock wait time.
- A hint is a request sent to the provider/database. Do not assume every combination of JPA provider and database supports it, enforces it down to the exact millisecond, or throws the exact same exception type.
- The call must run within an appropriate transaction; pessimistic locking on an entity typically requires an active transaction.

You can request a lock on an already-managed entity via `entityManager.lock(account, LockModeType.PESSIMISTIC_WRITE, hints)`; or lock query results via `query.setLockMode(LockModeType.PESSIMISTIC_WRITE)`.

### Distinguishing lock timeout hints and query timeout hints

| Hint | Target scope |
|---|---|
| `jakarta.persistence.lock.timeout` | Suggests the maximum time to wait to **acquire a lock** |
| `jakarta.persistence.query.timeout` | Suggests the maximum time to execute a **query** |

A query-level timeout may be associated with `QueryTimeoutException`, so you should not lump all "timeout" errors together as `LockTimeoutException`. Inspect the exact failing operation and the exception chain.

## 5. Transaction example and handling the two exceptions

Suppose `Account` is an entity with `getBalance()` / `setBalance(...)`, and the application uses JPA with `RESOURCE_LOCAL` transactions. The following illustrates handling a withdrawal; the balance check is only there to provide context for the lock.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.LockModeType;
import jakarta.persistence.LockTimeoutException;
import jakarta.persistence.PessimisticLockException;

import java.math.BigDecimal;
import java.util.Map;

public void withdraw(EntityManagerFactory emf, Long accountId, BigDecimal amount) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Account account = em.find(
            Account.class,
            accountId,
            LockModeType.PESSIMISTIC_WRITE,
            Map.of("jakarta.persistence.lock.timeout", 1_500)
        );

        if (account == null) {
            throw new IllegalArgumentException("Account not found");
        }
        if (account.getBalance().compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }

        account.setBalance(account.getBalance().subtract(amount));
        tx.commit();

    } catch (LockTimeoutException ex) {
        // JPA: statement-level lock error, provider does not automatically mark rollback-only.
        // Withdrawal business policy: proactively abort this attempt.
        rollbackIfActive(tx);
        throw ex;

    } catch (PessimisticLockException ex) {
        // JPA: current transaction must roll back.
        rollbackIfActive(tx);
        throw ex;

    } catch (RuntimeException ex) {
        rollbackIfActive(tx);
        throw ex;

    } finally {
        em.close();
    }
}

private void rollbackIfActive(EntityTransaction tx) {
    if (tx.isActive()) {
        tx.rollback();
    }
}
~~~

**Why do both catch branches call rollback in the example?** Because this is a **business decision**: a withdrawal only succeeds when all checks and updates complete. Proactively rolling back on `LockTimeoutException` **does not erase the specification difference**: the exception itself does not require the provider to mark the transaction rollback-only, whereas `PessimisticLockException` does.

If you are using JTA or Spring-managed transactions, do not obtain `EntityTransaction` as in the `RESOURCE_LOCAL` example. Let the transaction manager handle rollback and place retry logic outside the transaction boundary. Do not copy manual transaction management into a method already using `@Transactional`.

### When you want to retry

A retry should be executed as an **independent transaction attempt**. Reference flow:

~~~text
Receive business request
  └─ Start new transaction
       ├─ Acquire pessimistic lock
       ├─ Check business conditions
       ├─ Update data
       └─ Commit
  └─ If a lock contention error occurs:
       ├─ Roll back current attempt
       ├─ If operation is safe to retry and within retry limits:
       │    wait briefly and re-run the entire business logic in a new transaction
       └─ Otherwise:
            return a clear error to the caller
~~~

In practice, cap the number of retries, add exponential backoff with jitter under high load, and design the operation to be **idempotent** if the same request can be resent. Specifically for `PessimisticLockException`, never continue using a transaction that is already rollback-only. For `LockTimeoutException`, rolling back the whole attempt is the cautious choice when the business outcome requires atomicity.

## 6. Notes when using Spring

In a Spring application using `@Transactional`, there are **two layers of rollback decisions** to distinguish:

1. **The JPA provider** decides whether the transaction is marked rollback-only based on the JPA exception semantics.
2. **The Spring transaction interceptor** has its own rollback rules. By default, a `RuntimeException` escaping a `@Transactional` method causes Spring to roll back, **including `LockTimeoutException`** unless configured otherwise.

Therefore, saying "`LockTimeoutException` does not mark rollback-only" **does not mean** "Spring will definitely commit the transaction after the method throws this exception." Conversely, if the provider has already marked rollback-only due to `PessimisticLockException`, catching the exception inside the method will not make that transaction committable again.

If the application enables Spring Data/JPA exception translation, the exception received by the service layer may be a class in the `DataAccessException` hierarchy, such as a variant of `PessimisticLockingFailureException` or `CannotAcquireLockException` depending on the case. **Do not assume every provider always translates to one fixed Spring class.** When diagnosing, inspect both the original exception and the `cause` chain.

Place retry mechanisms in a caller **outside** the `@Transactional` method so each invocation creates a new transaction; calling another method on the same bean via `this` may not go through the transaction proxy as intended.

## 7. Two scenarios to know to avoid confusion

### Scenario A: Waiting too long for a lock

Transaction A is updating row `account_id = 42`. Transaction B calls `find(..., PESSIMISTIC_WRITE, timeoutHint)` and fails to acquire the lock within the wait limit.

- If the provider determines only the lock-requesting statement failed, the appropriate result is **`LockTimeoutException`**.
- If the database error forces all of transaction B to roll back, the appropriate result is **`PessimisticLockException`**.

You cannot look solely at "waited 1,500 ms" to conclude which exception is guaranteed to occur.

### Scenario B: Deadlock between two transactions

Transaction A holds a lock on row X and wants to lock Y; transaction B holds a lock on Y and wants to lock X. The database detects the wait cycle and typically aborts one transaction to break the deadlock.

If the transaction is aborted at the transaction level, that corresponds to **`PessimisticLockException`** in the context of pessimistic locking. However, the exact class the application sees can depend on the SQL dialect, JPA provider, and exception translation layer. Do not write logic assuming "every deadlock definitely throws this exact class."

Useful preventive measures include maintaining a **consistent lock acquisition order** (for example, always locking the account with the smaller ID first), keeping transactions short, avoiding non-database I/O waits while holding locks, and using appropriately indexed queries to reduce lock scope.

## 8. How to diagnose in production

When production reports pessimistic lock errors, answer these questions in order:

1. **Which operation is acquiring the lock?** `find`, `lock`, `refresh`, or a query with `setLockMode`? What are the exact lock mode and hints?
2. **Which layer is the exact exception at?** Check the JPA class, the Spring-translated exception, and the inner `cause` chain. Collect SQLState/vendor error codes if provided by the driver.
3. **Is the transaction still valid?** Was it marked rollback-only, did the database abort the transaction, or did only the statement fail? Do not infer solely from the exception name when multiple error-translation layers exist.
4. **Who is holding the lock and for how long?** Inspect long-running transactions, lock-acquiring queries, multi-table/multi-record access order, deadlock logs, and database lock-wait metrics.
5. **What is the business policy?** Return "resource is busy", retry with bounds in a new transaction, or switch to asynchronous processing? For payments/transfers, enforce idempotency before retrying.

In logs, record the business/correlation ID, operation and transaction start time, exception type, and root cause. Avoid logging sensitive account data or sensitive SQL parameters just to investigate locks.

## 9. Common true and false statements

| Statement | Assessment | Explanation |
|---|---|---|
| "`LockTimeoutException` always means the whole transaction is rolled back." | **False** | JPA defines this case as a statement-level error that does not automatically mark the transaction rollback-only. |
| "`PessimisticLockException` allows catching and then continuing to commit as usual." | **False** | The transaction has been or must be marked rollback-only. |
| "The two exceptions differ only in wait duration." | **False** | The distinction lies in **rollback scope**. |
| "The same lock contention can yield different results across databases/providers." | **True** | Rollback behavior, locking features, and error translation differ. |
| "With `@Transactional`, throwing `LockTimeoutException` out of the method is still guaranteed to commit." | **False** | Spring rolls back by default when a `RuntimeException` escapes the method. |
| "Retries should start a new transaction and re-run the entire atomic operation." | **True** | Avoids reusing an invalid transaction or leaving partial results. |

## 10. Self-check questions

**Question 1.** A transaction has not been marked rollback-only by the provider after a lock request fails. Between the two exceptions, which name represents this semantics?

**Answer:** `LockTimeoutException`. However, the application must still verify whether the transaction manager and database actually allow continuing.

**Question 2.** A transaction was aborted because it failed to acquire a pessimistic lock. Can you catch `PessimisticLockException` and immediately try `commit()` on that same transaction?

**Answer:** No. Roll back the old transaction; if policy permits retrying, start a new transaction.

**Question 3.** Why do both catch branches in the withdrawal example call rollback, even though the definitions of the two exceptions differ?

**Answer:** Because a withdrawal must be an atomic operation. `LockTimeoutException` leaves open the possibility of continuing at the JPA level, but the business logic chooses to abort a failed attempt to guarantee consistency.

**Question 4.** Does configuring `jakarta.persistence.lock.timeout = 1500` guarantee every database waits exactly 1,500 ms and always throws `LockTimeoutException`?

**Answer:** No. Hint support, timeout precision, and error reporting depend on the provider/database; results must be verified on the stack in use.

**Core rule:** When distinguishing JPA's two pessimistic locking exceptions, first ask **"did this failure only abort the statement, or did it force the entire transaction to roll back?"** The answer determines safe handling at the business layer.
