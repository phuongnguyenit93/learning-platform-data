# Checking Rollback-Only State After Exceptions in JPA

When working with JPA, an exception does not merely mean "the statement just invoked failed." It can also mean **the current transaction is no longer permitted to commit**, even if code catches the exception in a `catch` block and tries to continue processing.

That state is commonly called **rollback-only**: the transaction still exists, yet has been **marked to roll back when it finishes**. If the application still attempts to commit, the outcome can be a rollback and an exception at the transaction boundary, such as `RollbackException` or `UnexpectedRollbackException` depending on the JPA/JTA/Spring stack.

Scenario:

```java
@Transactional
public void confirmOrder(Long id) {
    try {
        orderRepository.save(...);
        paymentRepository.save(...); // May fail at flush.
    } catch (RuntimeException ex) {
        log.warn("Caught error, continuing processing", ex);
    }

    // Subsequent code running does not mean the transaction will commit.
}
```

If the provider, database, or transaction manager already marked rollback-only, catching the error **does not clear that mark**.

This article **"Checking Rollback-Only State After Exceptions"** belongs to the **Errors and Recovery** chapter, **Data Persistence Relational Access ORM JPA** module. It explains:

- The meaning and lifecycle of rollback-only.
- How to check it via JPA `EntityTransaction` in `RESOURCE_LOCAL` environments.
- How to check it in JTA/container-managed transactions.
- How to check and explicitly mark rollback-only in Spring `@Transactional` and `TransactionTemplate`.
- Why `UnexpectedRollbackException` surfaces after already catching an error.
- Which exception types do or do not mark rollback by default.
- Effects of `flush()`, constraint violations, optimistic/pessimistic locking, and database error states.
- Safe recovery workflows using **rollback, a new transaction, re-checking data, and controlled retries**.
- Testing real transactions rather than only mocks or service code.

> **Principle:** After a serious persistence error, never assume the transaction remains safe to use. Check state with the proper API, end the broken transaction, and retry only in a **new transaction** when business rules permit.

---

## 1. What Is Rollback-Only?

A transaction can be in one of these stages:

1. **Not started**.
2. **Active**.
3. **Active yet marked rollback-only**.
4. **Committing/rolling back**.
5. **Completed** via commit or rollback.

Rollback-only is not an exception class. It is a **state/marker** at the transaction layer.

```mermaid
stateDiagram-v2
    [*] --> Active: begin
    Active --> MarkedRollback: setRollbackOnly / error
    Active --> Committed: commit succeeds
    Active --> RolledBack: rollback
    MarkedRollback --> RolledBack: commit attempt / rollback
    Committed --> [*]
    RolledBack --> [*]
```

When a transaction is marked rollback-only, code may still run Java instructions or even some statements. Yet **never assume a subsequent commit will succeed**.

## 2. Distinguish Three Easily Confused Questions

| Question | Meaning | Example API |
|---|---|---|
| "Is the transaction active?" | Is there an active transaction? | `EntityTransaction.isActive()` |
| "Is the transaction rollback-only?" | Is it marked uncommittable per the transaction manager? | `EntityTransaction.getRollbackOnly()`, `TransactionStatus.isRollbackOnly()` |
| "Did the commit succeed?" | Was the transaction actually confirmed? | Commit result / transaction completion |

**Active does not mean committable.** A rollback-only transaction can still report active before completion.

**Not rollback-only does not guarantee commit will succeed.** Commit can still fail later due to constraints, concurrency, network, or database errors.

## 3. Catching Exceptions Does Not Heal a Transaction

An incorrect pattern:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    log.warn("Ignoring flush error", ex);
}

// Unsafe to assume persistence context/transaction is healthy.
createMoreOrders();
commit();
```

After a persistence failure:

- The JPA provider may have marked the transaction rollback-only.
- The database transaction may be in an aborted state.
- The persistence context may hold in-memory state out of sync with the database.
- Another flush may throw a different error.
- Commit may roll back instead of committing.

A `catch` only directs **Java control flow**; it does not revert JPA or DB transaction state.

## 4. "Error Was Caught" Differs from "Error Was Handled"

An error is properly handled only when the application knows:

- What failed?
- Were any changes committed?
- Is the transaction still valid or must it roll back?
- May the persistence context still be used?
- Is retrying safe?
- Have external side effects already happened?
- Should the user receive HTTP conflict, validation error, or service unavailable?

Merely writing:

```java
catch (Exception ex) {
    return "OK";
}
```

can make the application report success even as the transaction rolls back at the boundary afterward.

## 5. Three Common Transaction Environments

The same JPA entity can run in three models:

| Environment | Transaction owner | Common way to check rollback-only |
|---|---|---|
| JPA `RESOURCE_LOCAL` | `EntityManager.getTransaction()` / `EntityTransaction` | `getRollbackOnly()` |
| JTA/container-managed | Container transaction manager | `TransactionSynchronizationRegistry.getRollbackOnly()` or JTA status |
| Spring `@Transactional` | `PlatformTransactionManager` / interceptor | `TransactionAspectSupport.currentTransactionStatus().isRollbackOnly()` |

Do not use the exact same check snippet across all three. For example, `em.getTransaction()` is **invalid on a JTA EntityManager** in standard usage.

---

## 6. What Is JPA RESOURCE_LOCAL?

A persistence unit configured with `RESOURCE_LOCAL` transactions is managed by the application via `EntityTransaction`.

Conceptual setup example:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("ordersPU");

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
```

Then:

```java
tx.begin();
// JPA operations...
tx.commit();
```

Key methods of `EntityTransaction`:

```java
begin()
commit()
rollback()
setRollbackOnly()
getRollbackOnly()
isActive()
```

Use this pattern only when the application genuinely manages **RESOURCE_LOCAL transactions**. When using Spring-managed JPA or JTA, query the framework/container transaction manager rather than driving `EntityTransaction` directly.

## 7. Checking Directly with `EntityTransaction.getRollbackOnly()`

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    // Work with entities.
    createOrder(em);

    if (tx.getRollbackOnly()) {
        // Do not try to commit as a successful transaction.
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

This is an illustrative structure; in real programs extract cleanup into `finally` and ensure the EntityManager is closed.

Key points:

- Call `getRollbackOnly()` only when an appropriate transaction **is active**.
- A `true` value signals the transaction has been marked rollback-only.
- There is no `setRollbackOnly(false)` API to "unmark" it.
- A `false` value is only a point-in-time snapshot, not a guarantee that commit will succeed.

## 8. Check `isActive()` Before `getRollbackOnly()`

Helper example:

```java
static boolean rollbackOnlyIfActive(EntityTransaction tx) {
    if (!tx.isActive()) {
        throw new IllegalStateException(
            "No active RESOURCE_LOCAL transaction"
        );
    }
    return tx.getRollbackOnly();
}
```

Under `EntityTransaction` semantics, calling `getRollbackOnly()` when no transaction is active can throw `IllegalStateException`.

Hence avoid:

```java
boolean rollbackOnly = em.getTransaction().getRollbackOnly();
```

in a method unsure whether a transaction has begun or already finished.

**No transaction** and **a rollback-only transaction** are two different states; never collapse them into a default boolean return value.

## 9. Complete RESOURCE_LOCAL Example with Cleanup

```java
public Long createOrder(EntityManagerFactory emf) {
    EntityManager em = emf.createEntityManager();

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        try {
            PurchaseOrder order =
                PurchaseOrder.newOrder("Demo");

            em.persist(order);
            em.flush();

            if (tx.getRollbackOnly()) {
                throw new IllegalStateException(
                    "Transaction cannot commit"
                );
            }

            tx.commit();
            return order.getId();

        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        }

    } finally {
        em.close();
    }
}
```

The example assumes the entity has a `newOrder()` factory and proper generated ID mapping; import corresponding JPA types.

Notes:

- Use `flush()` to surface SQL/constraint errors early if the use case requires it, yet **flush is not commit**.
- Exceptions at `commit()` are still handled in the catch block; roll back if the transaction remains active.
- Rollback itself can fail; preserve the original exception and attach the rollback failure.
- If the error is a connection loss right at commit, the outcome may be **uncertain**; do not blindly retry non-idempotent side effects.
- After a failed transaction, the EntityManager should normally be closed and a fresh one created for another attempt.

## 10. Why Not Call Commit When Rollback-Only?

Once you know:

```java
tx.getRollbackOnly() == true
```

the goal of a "successful commit" is no longer achievable in that transaction.

Even if an implementation accepts a `commit()` call, rolls back, and throws the corresponding exception, business code should not treat that as a recovery path.

Better:

1. Record the cause/diagnostics.
2. Proactively roll back while active.
3. Close/discard the failed EntityManager/unit of work.
4. Decide whether to return an error or retry in a fresh transaction.

## 11. Explicitly Calling `setRollbackOnly()`

Business logic may detect an unrecoverable condition after performing several DML statements:

```java
if (!paymentPolicy.allows(order)) {
    tx.setRollbackOnly();
}
```

Once marked, writes in that transaction **will not commit**.

Still, if business validation can run **before mutating data**, check beforehand to avoid unnecessary DB work.

Never use `setRollbackOnly()` as a "log a warning" mechanism while still expecting a success response.

## 12. There Is No `setRollbackOnly(false)`

Transaction APIs allow marking rollback-only, yet **provide no portable operation to clear that mark after a serious failure**.

A conceptually broken sequence:

```text
Exception occurs
Transaction becomes rollback-only
Application catches error
Application wants to "clear rollback-only"
Application proceeds to commit
```

There is no "clear rollback-only" command analogous to `em.clear()`. `EntityManager.clear()` only detaches managed entities; **it does not reset transaction state**.

To obtain a committable unit of work again, **end the old transaction and open a new one**.

---

## 13. What Is JTA?

JTA (Jakarta Transactions) is typically used when transactions are managed by a container or application transaction manager.

Common names:

```java
jakarta.transaction.UserTransaction
jakarta.transaction.TransactionManager
jakarta.transaction.TransactionSynchronizationRegistry
jakarta.transaction.Status
```

Legacy projects use the `javax.transaction.*` namespace.

In a JTA context, a JPA EntityManager normally joins the active transaction, yet application code **should not call `em.getTransaction()`** like in `RESOURCE_LOCAL`.

## 14. JTA: Checking via `TransactionSynchronizationRegistry`

When container injection is available:

```java
import jakarta.annotation.Resource;
import jakarta.transaction.TransactionSynchronizationRegistry;

public class OrderCoordinator {

    @Resource
    private TransactionSynchronizationRegistry registry;

    public boolean isRollbackOnly() {
        return registry.getRollbackOnly();
    }
}
```

`TransactionSynchronizationRegistry.getRollbackOnly()` returns the rollback-only status of the **JTA transaction bound to the current thread/context**, when a valid transaction exists.

Requirements:

- Call within a context holding a JTA transaction.
- Do not assume another thread shares the same transaction context.
- Handle the no-active-transaction case per API/container rules.
- Do not use a `false` return to guarantee the final commit will succeed.

This is a much clearer JTA-centric option than `EntityManager.getTransaction()`.

## 15. JTA: Checking via `UserTransaction.getStatus()`

In environments allowing applications to manage transactions via `UserTransaction`:

```java
import jakarta.transaction.Status;
import jakarta.transaction.UserTransaction;

int state = userTransaction.getStatus();

if (state == Status.STATUS_MARKED_ROLLBACK) {
    // Transaction has been marked rollback-only.
}
```

JTA status codes include:

| JTA Status | General meaning |
|---|---|
| `STATUS_ACTIVE` | Transaction active |
| `STATUS_MARKED_ROLLBACK` | Marked rollback-only |
| `STATUS_PREPARING` | Preparing to commit, if applicable |
| `STATUS_PREPARED` | Prepared per protocol |
| `STATUS_COMMITTING` | Committing |
| `STATUS_COMMITTED` | Committed |
| `STATUS_ROLLING_BACK` | Rolling back |
| `STATUS_ROLLEDBACK` | Rolled back |
| `STATUS_NO_TRANSACTION` | No transaction |
| `STATUS_UNKNOWN` | Status cannot be determined |

**Do not equate `STATUS_MARKED_ROLLBACK` with `STATUS_ROLLEDBACK`**: one is a pre-completion mark, the other is a completed rollback outcome.

In container-managed transactions, the application may **not be allowed to call `begin()/commit()` on `UserTransaction`**. Use the interface/status mechanism aligned with container transaction ownership.

## 16. JTA: Difference Between `STATUS_MARKED_ROLLBACK` and the Exception

A JTA transaction can be marked rollback-only:

- By application code calling `setRollbackOnly()`.
- By component/container rules.
- By a resource manager failure.
- By a persistence exception.
- By a timeout or failure in one participant.

Checking `STATUS_MARKED_ROLLBACK` tells you the transaction cannot commit normally, yet **does not necessarily tell you which exception caused it first**.

Keep the root-cause exception in logs/traces; status is solely a recovery coordination signal.

## 17. JTA: Failures Can Happen at the Coordinator or Resource Manager

In multi-resource transactions, commit can involve prepare/commit phases or resource-manager failures.

Observing `getRollbackOnly() == false` mid-transaction does not rule out:

- A later resource failure.
- A timeout right before commit.
- A database constraint at the final flush.
- A network failure during commit.
- Heuristic/in-doubt outcomes in distributed transaction scenarios.

**Status is a point-in-time observation, not a promise about the future outcome.**

---

## 18. Spring `@Transactional` Is Another Abstraction Layer

When using Spring:

```java
@Service
public class OrderService {

    @Transactional
    public void confirmOrder(Long id) {
        // JPA managed operations.
    }
}
```

The Spring transaction interceptor/transaction manager normally starts or joins a transaction around the method.

In typical `JpaTransactionManager` or `JtaTransactionManager` setups, application code does not manually begin/commit JPA `EntityTransaction`.

A frequent question is:

> "I am inside a `@Transactional` method; how do I check rollback-only?"

## 19. Spring: `TransactionAspectSupport.currentTransactionStatus()`

One way inside code executing **within a Spring transaction interceptor invocation**:

```java
import org.springframework.transaction.TransactionStatus;
import org.springframework.transaction.interceptor.TransactionAspectSupport;

TransactionStatus status =
    TransactionAspectSupport.currentTransactionStatus();

boolean rollbackOnly = status.isRollbackOnly();
```

Important notes:

- Must execute within an active Spring AOP transaction invocation context.
- If no transaction aspect status is bound to the thread, this can throw an exception such as `NoTransactionException`.
- With reactive transactions, context propagation differs from thread-bound imperative flows; do not copy this pattern verbatim into reactive streams.
- `status.isRollbackOnly()` reflects the status tracked by Spring's transaction status; if the provider/database just hit an error not yet synced onto that status, `false` **does not guarantee subsequent SQL/commit will succeed**.

## 20. Spring: Explicitly Marking Rollback-Only

```java
@Transactional
public void processOrder(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    if (!policyAllows(order)) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();
        return;
    }

    order.confirm();
}
```

This snippet is a technical API illustration, not an ideal way to structure a business contract.

When a policy rejects processing, it is usually better to **throw a cleanly mapped domain exception** or return an intentional business result before any writes occur.

Once `setRollbackOnly()` is called, outer code **must not treat a normal method return as a committed transaction**.

## 21. Spring `TransactionStatus.isRollbackOnly()` Differs from `isCompleted()`

```java
TransactionStatus status =
    TransactionAspectSupport.currentTransactionStatus();

boolean rollbackOnly = status.isRollbackOnly();
boolean completed = status.isCompleted();
```

The two flags answer:

- `rollbackOnly`: is the current transaction status requesting / marked for rollback?
- `completed`: has the Spring-managed transaction status finished?

Inside the `@Transactional` body before returning, `completed` is typically `false`.

Once the interceptor finishes the transaction, `currentTransactionStatus()` may no longer be available. Do not use it from an external controller to inspect the outcome of an already-finished transaction.

## 22. Spring `TransactionSynchronizationManager` Does Not Report Rollback-Only

A common confusion:

```java
TransactionSynchronizationManager
    .isActualTransactionActive();
```

checks Spring's signal for an active transaction synchronization; it **does not** report rollback-only.

APIs like `isSynchronizationActive()` also do not replace `TransactionStatus.isRollbackOnly()`.

Never interpret "transaction active" as "transaction guaranteed committable."

## 23. `@Transactional` Does Not Run If the Proxy Is Bypassed

Example:

```java
@Service
public class OrderService {

    public void entry() {
        this.updateWithTransaction();
    }

    @Transactional
    public void updateWithTransaction() {
        // ...
    }
}
```

In Spring's default proxy mode, **self-invocation** via `this` bypasses the transaction interceptor, so the annotation may not start a transaction as expected.

Calling `currentTransactionStatus()` in that case may not see the expected status.

Test real transaction boundaries and route entrypoints through Spring-managed bean proxies or appropriate programmatic transactions.

---

## 24. Why Does `UnexpectedRollbackException` Appear?

Typical sequence:

- Outer method uses `@Transactional`.
- Inner method also uses `@Transactional` with default `REQUIRED` propagation.
- Inner method throws a runtime exception across the transaction interceptor.
- Spring marks the **shared transaction** rollback-only.
- Outer method catches the exception and does not rethrow.
- Outer method returns as if successful.
- Spring attempts to commit at the outer transaction boundary.
- Spring sees the transaction is already rollback-only and throws `UnexpectedRollbackException`.

This is not Spring "suddenly changing its mind"—it prevents the caller from mistakenly believing the transaction committed when it actually rolled back.

## 25. Illustration with Two Spring Services

Inner service:

```java
@Service
public class PaymentService {

    @Transactional(
        propagation = Propagation.REQUIRED
    )
    public void chargeInDatabase(Long orderId) {
        paymentRepository.save(
            Payment.forOrder(orderId)
        );

        // Example unhandled error.
        throw new IllegalStateException(
            "Payment step failed"
        );
    }
}
```

Outer service:

```java
@Service
public class CheckoutService {

    private final PaymentService payments;
    private final OrderRepository orders;

    public CheckoutService(
            PaymentService payments,
            OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }

    @Transactional
    public void checkout(Long orderId) {
        orders.markProcessing(orderId);

        try {
            payments.chargeInDatabase(orderId);
        } catch (IllegalStateException ex) {
            log.warn("Caught payment failure", ex);
        }

        orders.markChecked(orderId);
    }
}
```

Assume `Payment.forOrder`, repositories, and logger are illustrative components to define.

**Expected result under standard `REQUIRED`/proxy setup:** the error from inner crossing transactional advice marks the shared transaction rollback-only. Catching it in outer does not make it committable; when outer returns, the caller can receive `UnexpectedRollbackException`.

## 26. Diagram of `REQUIRED` with a Swallowed Exception

```mermaid
sequenceDiagram
    participant Client as Caller
    participant O as Outer @Transactional
    participant I as Inner @Transactional REQUIRED
    participant TM as Transaction Manager
    Client->>O: checkout()
    O->>TM: Begin transaction T
    O->>I: charge()
    I-->>O: RuntimeException
    I->>TM: Mark T rollback-only
    Note over O: Catch exception, continue running
    O-->>TM: Outer method returns
    TM->>TM: Attempt commit T
    TM-->>Client: Rollback + UnexpectedRollbackException
```

If the runtime failure came from the provider/DB, the transaction could already be marked rollback-only **even before the exception crossed advice**, so do not assume Spring's interceptor is the sole source of marking.

## 27. Why Does an Outer Catch Not Help?

An outer `catch` merely receives the exception object. It has no authority to revert a JTA/JPA transaction from rollback-only back to active/committable.

```java
try {
    innerService.doWork();
} catch (RuntimeException ex) {
    // Error was caught at the Java layer.
}
// Transaction manager may still hold rollback-only.
```

Proper handling:

- If the error invalidates the whole business command: **propagate the error and roll back the entire transaction**.
- If the sub-step is genuinely optional: design a **separate transaction boundary** upfront or ensure the use case does not depend on its outcome.
- If using savepoints: consider `NESTED` only when actually supported, without confusing it with JPA entity state.
- Never try to "clear rollback-only" in outer code.

## 28. What About Catching Inside the Same `@Transactional` Method?

A **different** case:

```java
@Transactional
public void doWork() {
    try {
        throw new IllegalArgumentException(
            "Business warning"
        );
    } catch (IllegalArgumentException ex) {
        // Same method catches exception before it crosses advice.
    }
}
```

If this is purely a Java exception and no provider/DB/transaction manager marked rollback-only, the Spring interceptor sees a normal return and can commit.

However, if the exception came from `em.flush()`/SQL/constraints, the provider or DB may **already** have marked rollback-only even though it was caught inside.

Hence distinguish:

1. A pure Java exception handled inside the transactional boundary without harming DB state.
2. An exception that crossed transactional advice participating in the shared transaction.
3. A persistence/DB exception that altered transaction state.

There is no blanket rule that "every caught exception commits" or "every thrown exception rolls back."

## 29. Where to Place Rollback-Only Checks?

If using Spring imperative transaction checks, you can record diagnostics in the outer block after catching:

```java
@Transactional
public void checkout(Long id) {
    try {
        payments.process(id);
    } catch (RuntimeException failure) {
        boolean rollbackOnly =
            TransactionAspectSupport
                .currentTransactionStatus()
                .isRollbackOnly();

        log.error(
            "Payment failed; rollbackOnly={}",
            rollbackOnly,
            failure
        );

        // Do not continue creating side effects or returning success.
        throw failure;
    }
}
```

Here status is inspected for **diagnostics**, not to invert state.

Even if Spring's status still reports `false` while the DB/session is invalid, roll back/abort rather than treating `false` as permission to continue.

## 30. `UnexpectedRollbackException` Is Not "an Exception from the Previous Query"

`UnexpectedRollbackException` normally surfaces **when the outer transaction finishes**, not at the exact line of the original constraint/validation failure.

When debugging:

- Find the **first** exception in the request/correlation trace.
- Inspect logs from inner transactional methods.
- Check `@Transactional` propagation on each bean.
- Check whether any exception was caught and suppressed.
- Check provider/DB exceptions at `flush()`.
- Check rollback-only state near the original failure.

Do not patch only the end of the stack trace containing `UnexpectedRollbackException` without tracing back to what marked rollback-only.

---

## 31. Spring Default Rollback Rules

In common Spring transaction setups:

- `RuntimeException` and `Error` crossing transactional advice trigger rollback by default.
- Checked exceptions may **not** trigger automatic Spring rollback unless configured.
- Can be customized via `rollbackFor`, `noRollbackFor`, or global rollback configuration depending on Spring version.

Example:

```java
@Transactional(
    rollbackFor = PaymentRejectedException.class
)
public void capturePayment() throws PaymentRejectedException {
    // ...
}
```

If `PaymentRejectedException` is a checked exception and you want the entire transaction to roll back, define an explicit policy.

**Remember:** Spring interceptor rules are only one layer. If the JPA provider or DB already marked rollback-only due to an SQL error, `noRollbackFor` will not "save" the transaction.

## 32. Checked Exceptions Can Commit Unintentionally

Example:

```java
@Transactional
public void processOrder() throws BusinessCheckedException {
    repository.save(...);

    throw new BusinessCheckedException(
        "Cannot finish"
    );
}
```

If this checked exception is absent from rollback rules, Spring may try to commit when the method throws it.

In the domain, that can be a bug when the entire operation must be atomic.

Solution:

```java
@Transactional(
    rollbackFor = BusinessCheckedException.class
)
```

or a unified application-level rollback policy.

Do not assume all checked exceptions must commit or all must roll back: decide from command semantics and specific transaction configuration.

## 33. `noRollbackFor` Does Not Heal a Broken Transaction

```java
@Transactional(
    noRollbackFor = DataIntegrityViolationException.class
)
```

does not guarantee that after a database integrity violation, the transaction can still commit.

Some DBMSs such as PostgreSQL put the entire transaction into an aborted state after a statement error until rollback (or rollback to a valid savepoint). The provider may also mark rollback-only.

**Spring rollback rules and database transaction validity are two separate layers.**

## 34. Spring `rollbackOnly` Flag Can Be Local or Global

In some implementations, transaction status combines:

- Local rollback-only marked by application code/service/request.
- Global rollback-only marked by transaction manager/resource/provider.

`TransactionStatus.isRollbackOnly()` is the application API to query it; local/global detection details reside in the transaction manager.

This explains why status marked by your code, status marked by an inner `REQUIRED` method, and status marked by JPA/DB occur at different points.

Never rely on private internals of one transaction manager as a portable application-wide contract.

---

## 35. `TransactionTemplate`: Explicit Status Control

When you want a unit of work with an explicit rollback outcome:

```java
TransactionTemplate template =
    new TransactionTemplate(transactionManager);

CommandResult result = template.execute(status -> {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();

    if (!order.canBeConfirmed()) {
        status.setRollbackOnly();

        return CommandResult.rejected(
            "Invalid order state"
        );
    }

    order.confirm();
    repository.save(order);

    return CommandResult.accepted();
});
```

Example uses hypothetical `CommandResult` class and domain methods.

Significance:

- `TransactionStatus` is passed directly without looking up `TransactionAspectSupport`.
- When set rollback-only, the template completes the transaction by rolling back.
- The returned business value can express `rejected` instead of claiming "commit succeeded."
- If a database exception occurs, cleanup/rollback and error classification are still required.

Do not treat the return value of a rolled-back transaction as proof that data was saved.

## 36. Do Not Handle "Secondary Failures" by Swallowing Exceptions

Example requirement: "the order must still be created even if sending email fails."

Do not write:

```java
@Transactional
public void createOrder() {
    saveOrder();
    try {
        sendEmailInsideTransaction();
    } catch (Exception ignored) {
        // Hope Order still commits.
    }
}
```

Problems:

- Email has an external side effect outside the DB and does not participate in the transaction.
- If the email service calls a transactional DB component in the same transaction and throws a runtime exception across its proxy, it can mark rollback-only.
- The transaction holds locks during network calls.
- There is no durable retry.

Better: **commit Order together with an `EmailRequested` outbox row**, then have a worker send the email with retries.

## 37. `REQUIRES_NEW`: Independent Transaction

Spring offers propagation:

```java
@Transactional(
    propagation = Propagation.REQUIRES_NEW
)
public void writeIndependentAudit(AuditRecord record) {
    auditRepository.save(record);
}
```

When invoked via a Spring proxy, it can suspend the current transaction and start a new one.

Consequences:

- The inner transaction can roll back while the outer transaction can still commit, **provided the outer was not already marked rollback-only by another error**.
- The inner transaction can **commit even if the outer later rolls back**, so use it only for truly independent work.
- Typically requires extra connection/resource capacity; if many threads each hold an outer connection while waiting for an inner connection, pool exhaustion or deadlocks can result.
- Never use `REQUIRES_NEW` merely to "make a broken transaction healthy again."

## 38. Example of `REQUIRES_NEW` for Independent Failure Recording

A policy may require writing a technical failure record even if the business transaction rolls back:

```java
@Service
public class FailureAuditService {

    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void recordFailure(FailureRecord record) {
        failureRepository.save(record);
    }
}
```

Caller in another bean:

```java
try {
    businessService.performCommand();
} catch (RuntimeException ex) {
    failureAuditService.recordFailure(
        FailureRecord.from(ex)
    );
    throw ex;
}
```

If an audit must persist **outside the failed transaction**, a separate transaction can fit.

However:

- Do not arbitrarily store sensitive data from exceptions.
- Audit commit does not mean business commit.
- For an outbox protecting atomic state/events, it must write **inside the same transaction**, not `REQUIRES_NEW`.
- Separate beans via real proxies, avoiding self-invocation.

## 39. `REQUIRES_NEW` Does Not Replace `NESTED`

`REQUIRES_NEW` uses an independent transaction; its commit **does not roll back when the outer rolls back**.

`NESTED` typically uses a **savepoint inside the same physical transaction**, if supported by the transaction manager and underlying resource.

```java
@Transactional(
    propagation = Propagation.NESTED
)
public void doOptionalPart() {
    // ...
}
```

Note:

- `JpaTransactionManager` does not enable nested transactions for JPA persistence state by default; JDBC-layer savepoints do not automatically revert Java-managed entity state.
- `DataSourceTransactionManager` commonly supports JDBC savepoints when the driver permits.
- Nested behavior is constrained by transaction manager/config.
- A provider/database error can make the transaction rollback-only or invalid despite a savepoint.
- Never use `NESTED` as a cure for a transaction already marked rollback-only.

## 40. Savepoints Are Not Magic

A savepoint lets you roll back **part of the database work** in a supporting transaction:

```sql
SAVEPOINT before_optional_step;
-- Execute optional operation.
ROLLBACK TO SAVEPOINT before_optional_step;
```

However:

- The JPA persistence context may still hold the corresponding entity changes made so far.
- The provider may already have marked the entire transaction rollback-only.
- Certain DB errors mandate rolling back the whole transaction.
- Do not use a savepoint after a transaction is marked rollback-only assuming the rollback marker will clear.

When the requirement is "this step failing should not pull down that step," decide transaction boundaries **before** running the operation.

---

## 41. Which Exceptions Usually Make JPA Rollback-Only?

Typical cases:

| Exception/scenario | Practical assessment |
|---|---|
| `OptimisticLockException` | Transaction is normally marked rollback-only per JPA semantics |
| `PessimisticLockException` | Transaction-level lock error; can force full transaction rollback |
| `LockTimeoutException` | JPA defines a statement-only rollback case not requiring transaction-only marking |
| `QueryTimeoutException` | JPA defines a statement-level timeout case not forcing transaction rollback |
| `NoResultException` | Does not mark transaction rollback-only under JPA exception semantics |
| `NonUniqueResultException` | Does not mark transaction rollback-only under JPA exception semantics |
| Other `PersistenceException` | Many cases mark current transaction rollback-only |
| Database constraint/SQL failure | Must verify provider/DB state and normally abort unit of work |
| Java domain exception | Depends on transaction manager/rollback rules and where caught |

**Do not treat this table as the sole decision table for every provider/framework.** Spring exception translation, DB SQLSTATEs, and transaction managers can alter or add to actual outcomes.

## 42. `OptimisticLockException` and Rollback-Only

Entity:

```java
@Version
private Long version;
```

If two transactions edit stale state concurrently:

```text
A: UPDATE WHERE version=7 → success, version=8
B: UPDATE WHERE version=7 → 0 rows
```

The provider may throw:

```java
jakarta.persistence.OptimisticLockException
```

The transaction where the optimistic lock failure occurred is considered failed/rolled back under JPA semantics.

Avoid:

```java
catch (OptimisticLockException ex) {
    em.refresh(order);
    em.flush(); // Trying to salvage a broken transaction.
}
```

Better: roll back, close/reset the persistence context, reload in a **new transaction**, and decide how to reapply/merge per domain policy.

## 43. `PessimisticLockException` Differs from `LockTimeoutException`

JPA distinguishes two cases:

**`PessimisticLockException`:** failure acquiring a pessimistic lock with transaction-level semantics; the transaction may be marked for rollback.

**`LockTimeoutException`:** lock acquisition failure with statement-level semantics; JPA states the transaction is not necessarily marked rollback-only solely due to this exception.

Yet remember:

- Database deadlocks can abort the entire transaction.
- Providers can wrap or translate exceptions.
- Some DBs do not strictly honor lock timeout hints.
- Spring transactional advice may mark rollback because an unchecked exception **escaped the method**, even when JPA describes a statement-only case.
- Session/connection state may no longer be safe to continue.

Hence after any lock-related exception: **check transaction status and actual DB/provider state, then favor rolling back and retrying in a new transaction** when unsure.

## 44. `NoResultException` Does Not Mandate Rollback Under JPA

```java
try {
    PurchaseOrder order = em.createQuery(
        """
        select o from PurchaseOrder o
        where o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", id)
    .getSingleResult();
} catch (NoResultException notFound) {
    // Missing result is a predictable query outcome.
}
```

Under JPA, `NoResultException` itself does not mark the transaction rollback-only.

However, if this exception **escapes a Spring `@Transactional` method**, Spring's default rollback rule for unchecked exceptions may mark rollback.

A more API-friendly style is often:

```java
Optional<PurchaseOrder> result =
    em.createQuery(
        "select o from PurchaseOrder o where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", id)
    .getResultStream()
    .findFirst();
```

Do not use exceptions as the sole control flow for every "not found" case when the domain has clearer alternatives.

## 45. `NonUniqueResultException` Is a Data/Query Error

If `getSingleResult()` returns multiple rows:

```java
NonUniqueResultException
```

JPA does not mark the transaction rollback-only by default solely for this exception.

Yet the business operation may be unable to proceed because a uniqueness expectation was violated.

Actions needed:

- Inspect query predicates.
- Add a DB UNIQUE constraint if logic demands it.
- Avoid picking the first row randomly to "patch" the error.
- Decide whether the application command should roll back or return an error.

**The transaction might still be JPA-committable, yet the business operation remains invalid.**

## 46. `QueryTimeoutException` Can Still Roll Back at Another Layer

JPA describes `QueryTimeoutException` for cases where a query timeout rolls back only the statement, without forcing the whole transaction.

However, a provider may report a different exception if the database forces transaction rollback.

Spring rollback rules, JTA resource state, and DB driver error classes can also trigger rollback.

Therefore never write:

```java
catch (QueryTimeoutException ex) {
    // Definitely safe to keep writing!
}
```

Instead consider ending the unit of work, measuring the timeout, and retrying **from a new transaction** when appropriate.

## 47. `PersistenceException` at Flush

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    // May already be marked rollback-only.
}
```

Flush can emit a batch of INSERT/UPDATE/DELETE statements, not just one row.

A flush exception can stem from:

- FK violation.
- UNIQUE/NOT NULL/CHECK violation.
- Optimistic version mismatch.
- Deadlock.
- Lock timeout.
- Serialization failure.
- Connection failure.
- Database trigger failure.
- Invalid generated key.

You do not necessarily know **which statements ran before the failure**. If the transaction rolls back, none commit; however, earlier external side effects do not auto-rollback.

**After a flush failure, the safe direction is rolling back the transaction and discarding the failed persistence context.**

## 48. PostgreSQL: Transaction Aborted After Statement Error

In PostgreSQL, an SQL error inside a transaction puts the transaction into an aborted state.

Subsequent commands usually fail with:

```text
current transaction is aborted,
commands ignored until end of transaction block
```

Typical SQLSTATE:

```text
25P02
```

In raw SQL with proper savepoint mechanisms, you can roll back to a savepoint to recover from certain statement errors, yet a JPA provider may still consider the persistence context invalid and mark the transaction rollback-only.

**Never keep using a Hibernate/JPA session as if nothing happened simply because you caught `DataIntegrityViolationException`.**

## 49. Some Database Errors Are Not Immediately Reflected in the Status Flag

Cases exist where:

```java
status.isRollbackOnly() == false
```

yet the database connection/session can no longer execute the next command or commit will fail.

Reasons include:

- Transaction manager has not updated the global marker yet.
- SQL/driver error altered connection state.
- Resource manager failure detected at commit time.
- Timeout/deadlock arriving after the check.

**A `false` flag only means "not marked by this source at check time"**; it does not mean "transaction is guaranteed healthy."

## 50. Hibernate Session After an Exception

When using Hibernate as the JPA provider, serious SQL/flush errors normally leave the Hibernate Session / persistence context unsafe for continued use.

Managed entities may already have:

- Assigned IDs.
- Incremented in-memory versions.
- Dirty/removed flags.
- Incomplete cascade actions.
- Queued actions for unexecuted SQL.

A rollback does not reset every Java object back to exact committed DB state.

**Do not reuse a failed persistence context for a new business attempt.** Finish the unit of work and create a fresh context/transaction.

---

## 51. Spring Exception Translation

An `SQLException` can be translated by Spring Data/JPA into:

- `DataIntegrityViolationException`.
- `OptimisticLockingFailureException`.
- `CannotAcquireLockException`.
- `PessimisticLockingFailureException`.
- `TransactionSystemException`.
- `UnexpectedRollbackException`.
- Other subclasses / vendor-specific exceptions.

These classes belong to Spring's abstraction and do not always match exact JPA exceptions one-to-one.

When logging or classifying:

- Preserve the exception chain / root cause.
- Check SQLSTATE / error code at the JDBC layer when needed.
- Inspect transaction status.
- Note when the exception occurred: query, flush, commit, or connection.
- Do not build recovery policies from a single message string.

## 52. `TransactionSystemException` and Commit Failures

An error can surface only at transaction commit—for example, when the database rejects commit or the provider detects a failure on flush-on-commit.

Spring may wrap it in:

```java
org.springframework.transaction.TransactionSystemException
```

or another appropriate exception.

Do not treat this as "mostly committed, ignore the rest." Database transaction atomicity normally guarantees committed-or-rolled-back within one resource, yet **a network failure at commit can leave the client unsure of the true outcome**.

For payments, bookings, or event publishing, use idempotency/reconciliation rather than blindly retrying when outcomes are uncertain.

---

## 53. Six-Step Post-Exception Handling Workflow

When hitting a persistence exception mid-transaction:

1. **Preserve the original exception** — retain cause, SQLSTATE, command/context, and correlation ID.
2. **Identify the transaction owner** — `RESOURCE_LOCAL`, JTA, or Spring-managed.
3. **Check rollback-only when active** using the proper API, if checking genuinely aids diagnostics.
4. **Stop further business writes** into a potentially broken persistence context.
5. **Roll back/end the transaction** and close/discard that attempt's context.
6. **From a new unit of work**, decide whether to return an error, reload and retry, or perform compensation/idempotency handling.

Do not force every block of code to read the flag before rolling back. When an exception proves the transaction is unusable, **rolling back immediately** is usually clearest.

## 54. When to Check the Flag Instead of Rolling Back Immediately?

Checking rollback-only is valuable when:

- Diagnosing an `UnexpectedRollbackException` caused by an inner method.
- A framework records status telemetry.
- Coordinating business results in `TransactionTemplate`.
- Clarifying why an outer method failed to commit.
- Testing transaction propagation.
- A JTA component selects a processing branch.

Yet you do not need to ask the flag for "permission" to roll back after a serious failure. Rollback is usually the right action for a failed unit of work.

## 55. Do Not Use Rollback-Only as an In-Place Retry Mechanism

Wrong:

```java
if (status.isRollbackOnly()) {
    // Retry immediately in the old method and transaction.
    repository.save(entity);
}
```

No portable marker reset exists; the persistence context may still be invalid.

Right:

```text
Attempt 1:
    begin T1
    execute
    failure
    rollback T1
    close / clear failed persistence context

Attempt 2:
    begin T2
    reload authoritative state
    revalidate business rules
    execute
    commit T2
```

`T2` must be a new transaction, not more SQL executed inside `T1`.

## 56. Retrying Conflicts Differs from Retrying Business Rejections

| Error | Retry immediately? | What to do |
|---|---|---|
| Optimistic version conflict | Possible, if operation is idempotent/re-evaluable | Reload, revalidate, bounded retry |
| Deadlock/serialization failure | Often retriable in a new transaction | Backoff/jitter, capped attempts |
| Temporary connection outage | Possible after recovery | Verify commit outcome, idempotency |
| Unique constraint from duplicate request | Depends on domain | Read existing record by idempotency key |
| FK violation from bad input | Do not retry blindly | Return validation/conflict |
| Insufficient stock | Do not just retry | Business rejection |
| Authentication/authorization failure | Do not retry | Return 401/403 per policy |
| Data migration schema mismatch | Do not retry continuously | Fix deployment/data contract |

**A new transaction is a necessary condition for many retries, yet insufficient on its own.** Domain rules and external side effects govern safety.

## 57. Idempotency When a Request Is Retried

Suppose creating a payment:

```text
POST /payments
  idempotencyKey = "req-123"
```

If a timeout occurs right at commit, the caller may not know whether the payment record committed.

Never resend a "charge card" command without an idempotency key.

Design:

- Unique key per tenant/operation.
- Persist command/result state.
- On retry, look up prior state by key.
- Pass a corresponding idempotency key to the external provider.
- Do not duplicate outbox events.
- Distinguish unknown commit from known rollback.

## 58. External Side Effects Do Not Auto-Rollback

Inside a transaction:

```java
repository.save(order);
emailClient.send(...);
em.flush(); // May throw an exception.
```

The email went out; the database rolled back.

Do not place external side effects inside JPA callbacks or mid-transaction expecting rollback to undo them.

Use a **transactional outbox** for reliable events, or bounded best-effort after-commit execution.

## 59. Transactional Outbox and Rollback-Only

Pattern:

```text
T1:
    UPDATE Order
    INSERT OutboxEvent
    COMMIT

If T1 is rollback-only:
    ROLLBACK Order + OutboxEvent

Publisher:
    read committed OutboxEvent
    publish to broker
```

When the transaction fails, the outbox row rolls back too.

If the process crashes after commit, the outbox event remains for retry publishing. Consumers still need idempotency because duplicate deliveries can occur.

A service must not write outbox events **in a separate `REQUIRES_NEW` transaction** if the requirement is that the event exists only when the Order update committed.

## 60. Transaction Synchronization for Observability

Spring offers transaction synchronization callbacks to observe completion, such as `TransactionSynchronization.afterCompletion(status)`.

Concept:

```java
TransactionSynchronizationManager
    .registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCompletion(int completionStatus) {
                // Record metric/log technical outcome.
            }
        }
    );
```

Register only when transaction synchronization is active; do not call blindly outside context.

After completion, outcomes may be:

- `COMMITTED`.
- `ROLLED_BACK`.
- `UNKNOWN`.

Never interpret "`@PostUpdate` ran" as committed; use transaction completion mechanisms to record true outcomes.

## 61. `@TransactionalEventListener` `AFTER_ROLLBACK`

Spring allows:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_ROLLBACK
)
public void whenRolledBack(CommandFailedEvent event) {
    // Local follow-up/observability.
}
```

This is a Spring transaction event, not a JPA lifecycle callback.

Useful for best-effort observation, yet:

- Does not guarantee durable delivery across process crashes.
- Should not write data mutations into the finished transaction.
- If DB writes are needed after rollback, open a proper new transaction.
- Do not rely on an in-memory event emitted before rollback as a durable audit trail.

---

## 62. Spring `@Transactional` Tests Can Mask Bugs

Tests annotated with:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {
    // ...
}
```

are normally rolled back by Spring's test infrastructure at test end instead of committing.

A bug that surfaces only at outer commit (such as `UnexpectedRollbackException`) can be hidden if the test lacks a **real transaction boundary** or holds an enclosing outer transaction.

To verify commit behavior:

- Omit `@Transactional` on that test method.
- Call the real proxied service method.
- Use `TransactionTemplate` or explicit transactions.
- Assert the exception thrown **after the service method exits**.
- Query the database again in a fresh context.

## 63. Testing `UnexpectedRollbackException` Across Two Services

Setup:

```java
@Service
public class InnerService {

    @Transactional
    public void fail() {
        throw new IllegalStateException("boom");
    }
}
```

```java
@Service
public class OuterService {

    private final InnerService inner;

    public OuterService(InnerService inner) {
        this.inner = inner;
    }

    @Transactional
    public void catchAndReturnNormally() {
        try {
            inner.fail();
        } catch (IllegalStateException ignored) {
            // Intentionally swallow error.
        }
    }
}
```

An integration test (without an outer test transaction) can assert:

```java
assertThrows(
    UnexpectedRollbackException.class,
    () -> outerService.catchAndReturnNormally()
);
```

Preconditions: both calls pass through Spring proxies, share the `REQUIRED` transaction, and the transaction manager exhibits unexpected rollback per setup.

If the test uses same-bean self-invocation or the inner service does not join the same transaction, the outcome will differ.

## 64. Testing Rollback-Only Right Inside the Outer Method

You can capture a diagnostic flag, though avoid making tests depend purely on logs.

```java
@Transactional
public boolean didInnerMarkRollbackOnly() {
    try {
        inner.fail();
    } catch (IllegalStateException ignored) {
        return TransactionAspectSupport
            .currentTransactionStatus()
            .isRollbackOnly();
    }

    return false;
}
```

**Warning:** returning a boolean from the method does not guarantee the caller receives that boolean. The transaction interceptor still completes the transaction; on an unexpected rollback, the caller can receive `UnexpectedRollbackException` before seeing the return value.

To test the flag in isolation, use `TransactionTemplate` or test-specific capture hooks—never treat a failed transaction's return value as a successful API response.

## 65. Testing RESOURCE_LOCAL `getRollbackOnly()`

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    tx.setRollbackOnly();

    assertTrue(tx.isActive());
    assertTrue(tx.getRollbackOnly());

    tx.rollback();

    assertFalse(tx.isActive());

} finally {
    em.close();
}
```

This tests basic API status behavior, not database exceptions.

After rollback, **do not call `getRollbackOnly()`** expecting `false`; an inactive transaction can cause the method to throw `IllegalStateException`.

## 66. Testing Constraint Failures Requires a Real Database

An integration test:

1. Seed a row with a unique key.
2. Start a new transaction.
3. Persist an entity with a duplicate key.
4. Call `flush()`.
5. Catch the exception outside the transaction-deciding scope.
6. Observe status/rollback behavior.
7. Roll back.
8. Read the DB using a new EntityManager and verify no duplicate row committed.

Do not substitute H2 completely for PostgreSQL/MySQL when transaction-aborted, deadlock, or constraint behavior differs.

## 67. Testing Optimistic / Lock Timeouts

Prepare two independent EntityManagers/transactions:

```text
A loads Order version=7
B loads Order version=7
B updates + commits
A updates + flushes
```

Expect an optimistic conflict per `@Version` and transaction A rolling back.

For lock timeouts:

- A holds `PESSIMISTIC_WRITE`.
- B requests an incompatible lock.
- B hits timeout/failure per provider.
- Verify exact exception type / transaction state.
- Clean up and roll back both transactions as needed.

Use latches/barriers and timeouts rather than relying solely on `Thread.sleep()`.

## 68. Recovery Tests Must Use a New Transaction

A proper retry test:

1. Transaction T1 hits an optimistic conflict.
2. T1 finishes rolling back.
3. Create a fresh EntityManager/transaction T2.
4. Reload Order from the DB.
5. Revalidate business state.
6. Retry the command if valid.
7. Commit T2.
8. Verify no duplicate events or payments occurred.

Broken tests often call `em.clear()` inside the failed T1 and retry `em.persist()`, forgetting that `clear` does not reset rollback-only.

---

## 69. API Responses on Rollback-Only

A REST API must not return 200 OK simply because the service method body returned normally.

Transaction commit normally runs in the interceptor before returning control to the caller, and failures can surface at that boundary.

Suggested mappings by error:

| Error | Commonly considered HTTP response |
|---|---|
| Optimistic concurrency conflict | 409 Conflict or 412 Precondition Failed with `If-Match` |
| Domain invalid transition | 409 Conflict or 422 Unprocessable Content |
| Request validation error | 400 Bad Request |
| Idempotency constraint duplicate | Return stored result or conflict per contract |
| Temporary lock timeout / deadlock | 503 Service Unavailable or 409/429 per API policy |
| Unclassified internal persistence failure | 500 |
| Unauthorized/forbidden | 401/403, without leaking other tenants |

Do not force every `UnexpectedRollbackException` into a 409—the root cause could be an infrastructure failure or bug.

## 70. Do Not Return Success Before Commit

Observation mistake:

```java
@Transactional
public Result process() {
    repository.save(...);
    return Result.success();
}
```

Because commit runs after the method body returns, `Result.success()` was **constructed**, yet the caller may never receive it if the interceptor throws at commit.

Never log "committed success" right before return when the transaction has not completed.

To record committed outcomes accurately, use transaction completion hooks, an outbox, or metrics at a wrapper layer after commit.

## 71. What Should Logging After an Exception Contain?

A structured log:

```json
{
  "operation": "ConfirmOrder",
  "orderId": 100,
  "transactionManager": "JpaTransactionManager",
  "rollbackOnlyObserved": true,
  "exceptionClass": "OptimisticLockException",
  "retryable": false,
  "transactionOutcome": "ROLLED_BACK"
}
```

This output is illustrative; in practice `retryable` must be determined by the error classifier and could be unknown rather than defaulting to false.

Do not conflate `rollbackOnlyObserved` and `transactionOutcome`:

- One is the flag observed **before completion**.
- `ROLLED_BACK` is the **result** after transaction completion.
- Not every log will have both fields available at the exact same moment.

Never log raw passwords, tokens, card data, or sensitive SQL bind parameters.

## 72. Tracing Back to the Initial Cause

If you only see:

```text
UnexpectedRollbackException: Transaction rolled back
```

investigate in order:

1. Did an inner `REQUIRED` method throw an exception?
2. Was that exception caught/suppressed in the outer method?
3. What are Spring's rollback rules?
4. Did code call `setRollbackOnly()` directly?
5. Was there an earlier JPA/DB exception at `flush()`?
6. Was there a JTA timeout / global transaction mark?
7. Are savepoints / `NESTED` / `REQUIRES_NEW` involved?
8. Is there an SQLSTATE indicating an aborted transaction?
9. Were external side effects sent before rollback requiring compensation/idempotency?
10. Do tests use transaction boundaries matching production?

**Locate the earliest exception**, not just the final stack trace.

---

## 73. Common Errors Table

| Symptom | Common cause | Handling direction |
|---|---|---|
| Outer catches error yet commit still fails | Inner `REQUIRED` marked rollback-only | Propagate/roll back or design separate boundary |
| `UnexpectedRollbackException` at request end | Shared transaction marked rollback-only | Find the earlier root cause |
| `isActive() == true` yet cannot commit | Active + rollback-only | Check `getRollbackOnly()`/status |
| `getRollbackOnly()` throws `IllegalStateException` | Transaction inactive | Guard with `isActive()` |
| `em.getTransaction()` fails in JTA | JTA-managed EM does not use `EntityTransaction` | JTA/Spring status API |
| `currentTransactionStatus()` unavailable | Did not pass through Spring transaction advice | Check proxy/transaction boundary |
| `@Transactional` has no effect | Self-invocation or proxy configuration | Call via managed bean/proxy |
| Catch inside same method still commits | Plain Java exception caught before advice | Distinguish Java exceptions from DB failures |
| Caught SQL error yet next statement fails | DB transaction aborted | Roll back and open new transaction |
| `noRollbackFor` yet still rolls back | Provider/DB already marked rollback-only | Do not try to save broken transaction |
| Checked exception fails to roll back | Default/configured Spring rollback rules | `rollbackFor` or explicit policy |
| `LockTimeoutException` behaves unexpectedly | DB/provider/Spring rules differ | Inspect actual status, roll back safely |
| `OptimisticLockException` then `refresh` still fails | Transaction is broken | Roll back, new EM, reload/retry |
| Flush fails yet commit runs at end | Did not stop unit of work | Abort and roll back early |
| `em.clear()` fails to rescue transaction | Clear only detaches entities | End transaction |
| `REQUIRES_NEW` audit commits while outer rolls back | Independent transaction semantics | Use only for truly independent data |
| `NESTED` does not act like a savepoint | JPA/manager lacks proper support | Verify capability and JDBC state |
| Test hides `UnexpectedRollbackException` | Test has outer `@Transactional` | Test real commit boundary |
| `rollbackOnly` is false yet commit fails | Error surfaced after check or in DB state | Do not treat `false` as a guarantee |
| Error appears after method returns | Flush/commit in interceptor | Log/handle at transaction boundary |
| Retrying in the old transaction | Rollback-only cannot reset | New transaction/EM |
| Retrying causes double payment | Missing idempotency | Unique key/outbox/provider key |
| Event sent before commit | Non-transactional side effect | Outbox/after-commit policy |
| Rollback failure hides original exception | Cleanup exception masked root cause | Add suppressed, preserve cause |
| JTA `getStatus()` returns `NO_TRANSACTION` | Wrong context / already finished | Do not treat status as active |
| `DataIntegrityViolationException` treated as warning | Constraint failure is a unit-of-work error | Roll back and classify |
| Writing audit after error in same tx | Audit also rolls back | Separate tx if failure audit is truly required |
| Duplicate command after timeout | Commit outcome uncertain | Idempotency + query authoritative state |

## 74. Exercise 1: rollbackOnly and Active

A transaction is active yet `getRollbackOnly() == true`.

**Question:** Should you try to commit?

**Answer:** Do not treat it as a valid success path. Roll back and end the unit of work; find what marked it.

## 75. Exercise 2: `getRollbackOnly` When Inactive

```java
EntityTransaction tx = em.getTransaction();
boolean value = tx.getRollbackOnly(); // Before tx.begin().
```

**Answer:** Invalid under semantics when no transaction is active; may throw `IllegalStateException`. Guard with `isActive()` and handle "no transaction" separately.

## 76. Exercise 3: JTA EntityManager

An app uses a JTA EntityManager yet calls `em.getTransaction().getRollbackOnly()`.

**Answer:** Do not use `EntityTransaction` to drive a JTA-managed EM. Use `TransactionSynchronizationRegistry.getRollbackOnly()` or the appropriate JTA/Spring transaction status API.

## 77. Exercise 4: Spring Inner `REQUIRED`

Outer `@Transactional` calls inner `@Transactional(REQUIRED)`. Inner throws `RuntimeException`; outer catches it and returns success.

**Answer:** Inner advice can mark the shared transaction rollback-only, causing outer commit to throw `UnexpectedRollbackException`. Do not swallow errors expecting commit.

## 78. Exercise 5: Checked Exception

A Spring `@Transactional` method throws a checked `BusinessException` with no `rollbackFor`.

**Answer:** Under common default rollback rules, Spring may attempt to commit if the provider/DB did not mark rollback-only. Configure a rollback policy matching business semantics.

## 79. Exercise 6: `NoResultException`

JPA `getSingleResult()` throws `NoResultException` and it is caught within the same transaction.

**Answer:** This exception by itself does not require JPA to mark rollback-only. However, if it escapes Spring transactional advice under default rollback rules, Spring can mark the transaction; distinguish the JPA layer from the Spring layer.

## 80. Exercise 7: Constraint Violation

Hibernate flushes an SQL INSERT and hits a unique constraint violation. Code catches it and continues calling `em.persist` for another entity.

**Answer:** Unsafe. Provider/DB transaction may be invalid or marked rollback-only. Roll back, discard the broken persistence context, and start a fresh transaction.

## 81. Exercise 8: `REQUIRES_NEW`

Inner `REQUIRES_NEW` writes an audit record and commits; the outer business transaction later rolls back.

**Answer:** The audit record can still exist due to the independent transaction. Accept this only when the requirement is recording failure audits independently; never use it for events that must be atomic with business rows.

## 82. Exercise 9: `em.clear()`

The transaction is already rollback-only. A developer calls `em.clear()` and tries to commit.

**Answer:** `clear()` only detaches entities; it does not reset transaction rollback-only state. Roll back and open a new transaction.

## 83. Exercise 10: rollback-only False

Spring `TransactionStatus.isRollbackOnly()` returns `false` right before commit, yet commit throws an exception.

**Answer:** No contradiction. The flag is an observation at that instant; errors can surface only at flush/commit or DB/resource state may not yet be reflected in the flag.

## 84. Exercise 11: Payment Retry

A timeout happens right at payment commit with unknown outcome. The caller wants to retry the charge immediately.

**Answer:** Do not retry blindly. Use an idempotency key, query authoritative payment state and the external provider, classify known rollback vs. unknown commit, and then decide.

## 85. Exercise 12: `TransactionTemplate`

Inside a template, code calls `status.setRollbackOnly()` and returns `Result.rejected()`.

**Answer:** The transaction rolls back when the template finishes. `Result.rejected` is an intentional command outcome; writes inside that transaction must not be treated as committed.

---

## 86. Post-Exception Debugging Checklist

**Identify the transaction:**

- Using `RESOURCE_LOCAL`, JTA, or Spring?
- Is the transaction active?
- Executing outside or inside a transactional proxy?
- Is `REQUIRED`/`REQUIRES_NEW`/`NESTED` propagation involved?
- Does the EntityManager share the same thread/transaction?

**Identify the exception:**

- Pure Java domain exception or JPA/DB failure?
- Error timing: API call, query, flush, or commit?
- Was an original exception swallowed?
- Is there an SQLSTATE, error code, lock timeout, or deadlock?
- What are the Spring rollback rules and provider semantics?

**Check state:**

- `RESOURCE_LOCAL`: `tx.isActive()` then `tx.getRollbackOnly()`.
- JTA: `TransactionSynchronizationRegistry.getRollbackOnly()` or JTA status.
- Spring: `TransactionAspectSupport.currentTransactionStatus().isRollbackOnly()` in the proper context.
- Never treat a `false` flag as a guarantee of commit.
- Never attempt to clear rollback-only.

**Recover:**

- Stop adding business writes to the broken unit of work.
- Roll back / finish the transaction.
- Close/discard the broken persistence context.
- Open a new transaction when needed.
- Reload state and revalidate domain rules.
- Use bounded retries/backoff for transient errors.
- Enforce idempotency on payments, events, and external calls.
- Record audits/metrics accurately without logging success before commit.

**Test:**

- Are there integration tests for outer-inner `REQUIRED`?
- Do tests run real transaction commits?
- Are exceptions tested at flush/constraint/optimistic conflict?
- Are transaction status APIs tested per setup?
- Are rollback and database state verified using a fresh context?
- Do tests verify retries never double-charge or double-publish?
- Are post-commit failures / unknown outcomes tested?

## 87. Decision Flowchart

```mermaid
flowchart TD
    A[Exception in JPA unit of work] --> B[Preserve root cause and identify transaction owner]
    B --> C{Serious persistence/DB failure?}
    C -->|Yes| D[Abort + roll back transaction]
    C -->|No| E[Check rollback-only and business policy]
    E --> F{Marked rollback-only?}
    F -->|Yes| D
    F -->|No| G{Exception safely handled and continuing valid?}
    G -->|No| D
    G -->|Yes| H[Proceed cautiously, commit may still fail]
    D --> I[Dispose failed persistence context]
    I --> J{Operation retriable + idempotent?}
    J -->|Yes| K[New transaction + reload + revalidate]
    J -->|No| L[Return appropriate error/business outcome]
    H --> M[Observe actual transaction completion]
    K --> M
    L --> M
```

## 88. Summary

A transaction marked **rollback-only** is one the system has determined **must not commit as a successful operation**. Catching an exception does not clear that mark.

APIs to remember:

**JPA RESOURCE_LOCAL:**

```java
EntityTransaction tx = em.getTransaction();

if (tx.isActive() && tx.getRollbackOnly()) {
    tx.rollback();
}
```

**JTA:**

```java
boolean rollbackOnly =
    transactionSynchronizationRegistry.getRollbackOnly();
```

Or, when permitted to use `UserTransaction`:

```java
int status = userTransaction.getStatus();
boolean rollbackOnly =
    status == Status.STATUS_MARKED_ROLLBACK;
```

**Spring imperative `@Transactional`:**

```java
boolean rollbackOnly =
    TransactionAspectSupport
        .currentTransactionStatus()
        .isRollbackOnly();
```

**Most important rules:**

1. **Active does not mean committable**; rollback-only is a distinct state.
2. **Call `EntityTransaction.getRollbackOnly()` only when a `RESOURCE_LOCAL` transaction is active**; JTA uses different interfaces.
3. **Spring status must be queried inside the proper transaction advice context**; self-invocation may fail to establish the expected boundary.
4. **Inner `@Transactional(REQUIRED)` can mark the shared transaction rollback-only**; outer catches do not restore it, producing `UnexpectedRollbackException` on outer commit.
5. **Spring rollback rules for checked/unchecked exceptions differ from JPA exception semantics and DB failure behavior**; `noRollbackFor` does not fix a broken transaction.
6. **`OptimisticLockException` and many persistence/flush failures require rollback**; `LockTimeoutException`/`NoResultException` have different semantics yet still require checking Spring/provider/DB behavior.
7. **A `false` rollback-only flag does not guarantee commit succeeds**; constraints, timeouts, network, or DB errors can occur later.
8. **No portable operation clears a rollback-only marker**; `em.clear()` only resets managed references, not transactions.
9. **`REQUIRES_NEW` creates an independent transaction**, not a way to refresh a failed transaction; `NESTED`/savepoints have limitations alongside JPA.
10. **After a serious persistence failure, roll back and discard the broken persistence context**; retries must run in a new transaction with fresh state.
11. **Never blindly retry external side effects**, especially payments and message publishing; use idempotency, outboxes, and handling for uncertain commit outcomes.
12. **Test real transaction boundaries**, because failures often surface only at flush/commit after the method body returns.
13. **Log the root cause, when rollback-only was observed, and the transaction completion outcome**; never treat `PostPersist`/`PostUpdate` as committed success.

The essence of recovery is **never trying to salvage a transaction that has lost the ability to commit**. Recognize the rollback-only signal accurately, end the failed unit of work, and restart work in a fresh transaction only when business rules, data state, and idempotency permit.
