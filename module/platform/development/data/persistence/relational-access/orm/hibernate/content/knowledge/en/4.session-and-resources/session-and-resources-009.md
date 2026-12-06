# Principle of Discarding a Failed `Session` and Creating a New Processing Boundary in Hibernate

In Hibernate, `Session` is the data working context (*persistence context*) and coordinator of SQL operations within a unit of work. When an ORM/JDBC operation fails, **do not assume the `Session` remains in a consistent state to keep working**. The safe handling for Hibernate/JPA errors occurring during data access is to **terminate the failed transaction, discard the active `Session`/`EntityManager` context, and start a new unit of work with a fresh context if further processing is needed**.

This rule does more than merely prevent a second SQL error. It protects consistency between entity state in memory, database rows, and actual transaction state.

## 1. Understanding What `Session` Manages

`org.hibernate.Session` normally maps to a *unit of work*, meaning a group of data operations processed within one business boundary. Inside this context, Hibernate tracks:

- Managed entities and their identities (*first-level cache / identity map*).
- Previously read state, attribute mutations, and *dirty checking*.
- Scheduled `INSERT`, `UPDATE`, and `DELETE` actions that may not yet have been sent to the database.
- Associations, collections, and snapshots needed to synchronize the object graph.
- Flushing changes and coordinating with the transaction/JDBC connection.

Example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer customer = session.get(Customer.class, 42L);
    customer.setEmail("new@example.com");

    // Hibernate may send UPDATE during flush/commit.
    tx.commit();
}
```

After `setEmail`, the in-memory object has mutated; the `UPDATE` statement may not have executed yet. Therefore, **entity state inside `Session` does not always match committed state in the database**.

When an exception happens during `flush` or SQL execution, Hibernate may have already queued changes, partially affected entity state, or received a database error midway through a batch of actions. You cannot tell solely by inspecting the exception whether the internal state of `Session` remains fit for further use.

## 2. Why Should a `Session` Not Be Reused After Failure?

Suppose there are two operations:

1. Persist an `Invoice`.
2. Query the list of `Invoice`s for a customer.

If persisting fails due to a `UNIQUE` constraint, Hibernate may have already placed the object into the persistence context, assigned an identifier, or queued an `INSERT`. The database rejects the operation, yet the Java context does not automatically revert to its exact initial state just because you caught the exception.

Reasons why continuing is dangerous:

| Issue | Consequence |
|---|---|
| **Transaction has failed or is marked rollback-only** | Subsequent statements may be rejected, or final `commit` cannot succeed. |
| **Action queue and snapshots inside persistence context** | Hibernate may retain scheduled mutations or unreliable entity state for future `flush`es. |
| **Database and in-memory state diverge** | A Java mutation visible in `Session` is not guaranteed accepted by the database. |
| **Errors can surface late** | `persist` may return without throwing, while `flush`/`commit` throws later. |
| **Connection/JDBC statements may be compromised** | Network failures, timeouts, or DBMS errors can render the connection and transaction unusable. |

Dangerous example:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        session.persist(new Account("duplicate_username"));
        session.flush(); // DB reports UNIQUE violation.
    } catch (RuntimeException error) {
        // WRONG: Merely log the error and keep using the old Session.
        System.err.println(error.getMessage());
    }

    // No basis to trust that the persistence context is still valid.
    Account account = session.get(Account.class, 10L);
    tx.commit(); // May fail or transaction may already be rollback-only.
}
```

The right mental model is: **an exception marks the failure boundary of the unit of work**, not a prompt to "try the next statement" on the current `Session`.

> This rule applies to errors stemming from Hibernate/JPA operations, especially exceptions from `Session`, `EntityManager`, SQL/JDBC, `flush`, and transactions. A business validation error thrown completely before touching Hibernate does not necessarily corrupt the `Session`; classify error sources properly.

## 3. Three Steps When a Hibernate Operation Fails

For application-managed transactions, the standard flow comprises:

1. **Halt the current unit of work.** Stop attempting further `persist`, `merge`, `get`, HQL, or `flush` calls on the failed `Session`.
2. **Roll back the transaction if still possible.** If rollback also fails, record that error without losing the original exception.
3. **Close and discard the `Session`.** If business logic needs to retry or perform follow-up work, open a **new** `Session`/transaction, reload required state, and execute.

```mermaid
flowchart TD
    A["Start Unit of Work #1"] --> B["Open Session #1 and Transaction #1"]
    B --> C{"Hibernate/JDBC operation succeeded?"}
    C -->|Yes| D["Commit transaction"]
    D --> E["Close Session #1"]
    C -->|No| F["Stop operations in Session #1"]
    F --> G["Attempt rollback of Transaction #1"]
    G --> H["Close and discard Session #1"]
    H --> I{"Need follow-up / valid retry?"}
    I -->|No| J["Return error to caller / user"]
    I -->|Yes| K["Start Unit of Work #2"]
    K --> L["Open Session #2 and Transaction #2"]
    L --> M["Reload required data"]
    M --> N["Execute operation in new boundary"]
```

Key distinction: **rolling back a transaction and closing a `Session` are two distinct steps**.

- `rollback()` attempts to restore database transaction changes to pre-transaction state. It is not a mechanism to "completely cleanse" Hibernate's persistence context.
- `close()` terminates the `Session` lifecycle, releasing resources owned by that `Session` per configuration.
- `SessionFactory` is long-lived and shared across many units of work; **never close `SessionFactory` just because one `Session` failed**.

In systems using connection pools, physical connections are returned or evicted according to pool/driver policies. Applications should not interfere by retaining a failed `Connection` for reuse.

## 4. Handling Pattern with Application-Managed Hibernate `Session` and Transaction

### 4.1. Basic Pattern

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public void createCustomer(SessionFactory sessionFactory, Customer customer) {
    try (Session session = sessionFactory.openSession()) {
        Transaction transaction = session.beginTransaction();

        try {
            session.persist(customer);
            transaction.commit();
        } catch (RuntimeException originalError) {
            try {
                if (transaction.isActive()) {
                    transaction.rollback();
                }
            } catch (RuntimeException rollbackError) {
                // Do not let rollback failure mask the original error.
                originalError.addSuppressed(rollbackError);
            }

            // Exit boundary; try-with-resources closes Session.
            throw originalError;
        }
    }
}
```

In this pattern, `try-with-resources` guarantees closing `Session` at block exit. `catch` handles both errors during `persist` and late errors at `commit`. `transaction.isActive()` simply helps decide whether to attempt rollback; do not interpret it as proof that the transaction or `Session` is completely healthy.

If `close()` also throws when exiting `try-with-resources`, Java preserves the primary error and attaches the resource-closing error to its suppressed exceptions list. This prevents losing the original root cause.

In production systems, transaction setup can follow your chosen framework. The core principle is that each call gets **a transaction and a `Session` with clear lifecycles**.

### 4.2. Errors at `flush` or `commit` Are the Real Errors

`session.persist()` does not guarantee `INSERT` succeeded. Hibernate uses *write-behind*: certain operations are deferred until `flush`. `flush` can occur:

- When the application calls `session.flush()`.
- Before or during transaction commit.
- Before certain queries depending on flush mode and execution context.
- Earlier when synchronization is needed to obtain database-generated keys or preserve semantics.

Therefore, never conclude a save succeeded simply because `persist` returned without throwing.

```java
Transaction tx = session.beginTransaction();
try {
    session.persist(invoice);

    // At this point, no INSERT may have completed yet.
    session.flush(); // May throw DB constraint violation.
    tx.commit();
} catch (RuntimeException ex) {
    // Discard the entire unit of work.
    // Roll back, close session, propagate error to caller.
    throw ex;
}
```

This snippet illustrates only **when errors can appear**; with application-managed transactions, always execute rollback and close `Session` as shown in section 4.1.

## 5. What Does "Creating a New Processing Boundary" Mean?

A new processing boundary does not mean simply calling the method again on the same `session` variable.

At the data-operation level, a new *unit of work* requires:

- A fresh `Session`, or a fresh `EntityManager` supplied by the framework for a new transaction.
- A fresh transaction, inheriting none of the rollback-only state of the failed transaction.
- Entity data reloaded or reconstructed from actual database state.
- An explicit error policy: return the error, ask the user to fix input, execute compensating logic, or retry when the cause is genuinely transient.

Example isolating a single attempt:

```java
public void submitOnce(SessionFactory sessionFactory, long orderId) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            PurchaseOrder order =
                    session.get(PurchaseOrder.class, orderId);

            if (order == null) {
                throw new IllegalArgumentException("Order does not exist");
            }

            order.markSubmitted();
            tx.commit();
        } catch (RuntimeException ex) {
            try {
                if (tx.isActive()) {
                    tx.rollback();
                }
            } catch (RuntimeException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
```

Each call to `submitOnce` creates its own `Session`/transaction. If the caller decides to retry, **invoking `submitOnce` again opens a new `Session` and reloads `PurchaseOrder` from the database**:

```java
try {
    submitOnce(sessionFactory, orderId);
} catch (RuntimeException ex) {
    // Orchestration layer classifies error and decides:
    // return error / handle conflict / retry per its own policy.
    throw ex;
}
```

Never write unbounded retries inside `catch`. Re-running a write operation also requires evaluating the cause, idempotency, and external system state.

### 5.1. Why Must Entities Be Reloaded?

After a transaction fails, Java objects still exist in memory. They may hold uncommitted changes or an identifier assigned by Hibernate. Example:

```java
PurchaseOrder order = ...;
order.setStatus("SUBMITTED");
// Transaction fails and rolls back.
```

After rollback, `order.getStatus()` can still return `SUBMITTED` because that is **in-memory** state, whereas the database may still hold the prior status.

When starting a new transaction, re-read the object from the database before making fresh decisions. Avoid treating an entire object graph from a failed unit of work as the source of truth. Merging a stale entity blindly into a new session can push unaccepted changes back toward the database.

### 5.2. A New Transaction Does Not Fix Every Error

A new transaction fixes the execution context. It **does not fix**:

- Unique key violations caused by duplicate input data.
- Missing foreign keys or `NOT NULL` values.
- Broken SQL, mappings, or schemas.
- Persistent authentication, permission, or connection configuration failures.
- Business conflicts requiring user or external-system resolution.

For such errors, the right response is fixing the input/configuration or returning meaningful error details; creating a new session to repeat identical inputs will simply fail again.

## 6. Misleading Ways to "Recover a Session"

| Operation | Actual Effect | Can it safely continue a failed `Session`? |
|---|---|---|
| `session.clear()` | Detaches entities from persistence context, clearing managed state | **No**. Does not make a failed transaction/connection valid. |
| `session.evict(entity)` | Stops managing one specific entity | **No**. Affects only part of the persistence context. |
| `session.refresh(entity)` | Reloads one entity's state from database when possible | **No**. Requires a healthy active `Session`/transaction. |
| `session.flush()` | Synchronizes pending changes to database | **No**. May simply repeat the exact failure. |
| `session.isOpen()` | Reports that `Session` has not been closed | **No**. "Not closed" does not mean "safe to continue." |
| `transaction.rollback()` | Requests transaction rollback | **No**. Does not fully restore internal `Session` state. |
| `session.close()` | Ends `Session` lifecycle | **Yes**, this releases the failed context; then open a new `Session` if needed. |

Do not rely on tricks like `clear()` after `ConstraintViolationException` to keep writing and "rescue" a transaction. Once a database marks a transaction failed, subsequent SQL statements may be rejected until rollback. Some DBMSs support savepoints, yet rolling back a JDBC savepoint **is not equivalent** to Hibernate restoring its entire action queue, entity snapshots, and ORM state after an exception. Do not treat savepoints as a default escape hatch for a failed `Session`.

## 7. How Do `Session`, `EntityManager`, and Spring Contexts Differ?

Hibernate supports both its native `Session` API and the JPA `jakarta.persistence.EntityManager` API. In terms of state management principles, when a JPA persistence operation fails and the transaction cannot continue, the failed transaction context must likewise be terminated before continuing in a new context.

In Spring Boot applications using Spring Data JPA, most services never call `sessionFactory.openSession()` themselves. Spring manages `EntityManager` and transactions via `@Transactional`.

### 7.1. Mistake: Swallowing Exceptions Inside `@Transactional`

Example:

```java
@Service
public class RegistrationService {

    private final AccountRepository accounts;

    public RegistrationService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void register(RegistrationRequest request) {
        try {
            accounts.saveAndFlush(new Account(request.username()));
        } catch (DataIntegrityViolationException ex) {
            // DANGEROUS: Catch error and keep running this transaction.
            log.warn("Duplicate username", ex);
        }

        // Cannot assume transaction or persistence context
        // remains valid after failure.
        accounts.save(new Account("another_user"));
    }
}
```

Suppose `saveAndFlush` triggers a database constraint violation. Even though service code caught `DataIntegrityViolationException`, the transaction may already be marked rollback-only. Exceptions may continue appearing on the next operation or when Spring attempts to commit; callers may also receive `UnexpectedRollbackException`.

**Catching an exception does not restore a database transaction or Hibernate persistence context to a healthy state.**

### 7.2. Better: Let the Exception Cross the Transaction Boundary

Separate the layer executing the transactional operation from the layer deciding how to handle failure:

```java
@Service
public class RegistrationAttemptService {

    private final AccountRepository accounts;

    public RegistrationAttemptService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void registerOnce(RegistrationRequest request) {
        accounts.saveAndFlush(new Account(request.username()));
    }
}
```

```java
@Service
public class RegistrationOrchestrator {

    private final RegistrationAttemptService attempts;

    public RegistrationOrchestrator(RegistrationAttemptService attempts) {
        this.attempts = attempts;
    }

    // This method does not open a transaction wrapping the call below.
    public RegistrationResult register(RegistrationRequest request) {
        try {
            attempts.registerOnce(request);
            return RegistrationResult.success();
        } catch (DataIntegrityViolationException ex) {
            return RegistrationResult.rejected(
                    "Invalid or duplicate data");
        }
    }
}
```

With this structure, the exception exits the `@Transactional` method. Spring's transaction interceptor gets to roll back and release the transaction context before `RegistrationOrchestrator` decides the response. Any follow-up handling can invoke a fresh transactional method.

This example uses project-defined types like `RegistrationRequest`, `Account`, and `RegistrationResult`. Those classes must be implemented per the application model, while the transaction boundary remains the central point.

**Conditions to note:**

- By default, Spring rolls back on `RuntimeException` and `Error` exiting a `@Transactional` method; checked exceptions require checking `rollbackFor` configuration or other rules.
- The example uses **two separate beans** so calls into `registerOnce` traverse the Spring transaction proxy. Calling `this.registerOnce()` within the same bean typically bypasses interception under default proxy mode.
- If `RegistrationOrchestrator.register` itself runs inside an active transaction, `@Transactional` methods with `REQUIRED` propagation can join that same transaction. In that situation, catching the exception in the orchestrator does not create an independent boundary. Place transaction boundaries at the right level.

### 7.3. Should You Manually Close a Spring-Injected `EntityManager`?

In `@PersistenceContext` or Spring Data JPA models, applications normally interact with a transaction-scoped persistence context proxy/manager. **Let Spring manage closing the entity manager and rolling back**; never manually call `close()` on the shared proxy or `unwrap(Session.class).close()` inside a service to recover from errors.

Similarly, if the application uses *Open Session in View* (OSIV), the persistence context lifecycle may extend through the web request. Never use a persistence context that experienced an error for subsequent queries just because the HTTP request has not yet finished. Exact management behavior depends on the project's Spring/Hibernate configuration.

## 8. Rollback-Only: When Errors Were Caught Yet Commit Still Fails

A transaction can be marked **rollback-only** when the framework or resource manager determines it cannot commit safely. This state can appear after an exception, even when outer service code caught the error.

Conceptual example:

```text
HTTP request
  -> Service A @Transactional
       -> Repository: INSERT violates UNIQUE
       -> Error is caught inside Service A
       -> Service A keeps running and returns "OK"
  -> Spring ends transaction
       -> Cannot commit rollback-only transaction
       -> Rollback / throws error at commit boundary
```

Logging "caught error" does not guarantee the transaction succeeded. In particular, PostgreSQL puts a transaction into an aborted state after an SQL error and rejects all subsequent statements until rollback, except when explicitly managed via database-level savepoints.

When encountering an error that must end the unit of work, let the transaction roll back and leave that boundary. Never return "success" when all changes were or will be rolled back.

### 8.1. Errors Arising at the Commit Boundary

Errors do not always surface inside repository methods. They can be thrown when:

- Hibernate auto-`flush`es before commit.
- The database checks deferred constraints at commit time.
- The transaction manager performs commit and receives an error.
- Network communication drops right after requesting commit.

When connectivity drops near commit time, **the final outcome may be uncertain to the application**. Do not automatically assume "the database definitely rolled back" just because the client received an exception. Design idempotency keys, business status verification queries, or reconciliation mechanisms before re-issuing operations with external effects.

## 9. Retry: Only in a New Unit of Work and for Appropriate Causes

Some errors can be transient:

- Deadlocks where the DBMS selects a transaction to roll back.
- Serialization conflicts under strict isolation levels.
- Temporary connection glitches already recovered by infrastructure.
- Lock or resource wait timeouts caused by traffic spikes.

Conversely, repeating the exact same request generally cannot fix unique constraint violations, invalid data, missing tables/columns, or bad permissions.

| Error Type | Primary Handling | Retry? |
|---|---|---|
| Duplicate key / foreign key / `NOT NULL` | Fix input, enforce business rules | Usually **no** |
| Schema or SQL syntax errors | Fix mappings, migrations, SQL | **No** until fixed |
| Optimistic locking conflict | Reload entity, apply conflict resolution strategy | Possibly, when business rules allow |
| Deadlock/serialization failure | Re-execute the **entire transaction** | Possibly, bounded attempts |
| Connection timeout from pool exhaustion | Find cause of long-held connections/overload | Controlled retry only, never replaces fixing root cause |
| Network failure near commit | Verify whether writes persisted | Only when idempotency is guaranteed |

### 9.1. Retry the Entire Transaction, Not Just the Final SQL Statement

Wrong at the unit-of-work level:

```java
try {
    session.flush();
} catch (RuntimeException ex) {
    session.clear();
    session.flush(); // Not a safe way to retry a transaction.
}
```

Right at the architectural level:

```text
Attempt 1:
  Session #1 + Transaction #1
  -> load data
  -> check business conditions
  -> mutate entity
  -> flush/commit fails
  -> roll back and close Session #1

If retryable:
Attempt 2:
  Session #2 + Transaction #2
  -> reload data
  -> re-evaluate business conditions
  -> mutate entity
  -> flush/commit
  -> close Session #2
```

If the transaction depends on read data, **both the read step and the decision step must re-run**, because data may have changed between attempts.

### 9.2. Idempotency and External Side Effects

Suppose a unit of work both writes to the database and sends an email or calls a payment gateway. If the database rolls back after the email or payment request already went out, retrying can cause duplicate side effects.

Consider:

- Using idempotency keys for retryable operations.
- Separating external side effects from DB transactions using appropriate design.
- Considering a transactional outbox when emitting events after database changes commit.
- Bounding retry counts, applying backoff where suitable, and logging/tracking metrics on repeated failures.
- Never retrying infinitely inside a request or when errors are purely business rejections.

"Discarding a failed `Session`" is a safety requirement for the persistence context; "business retry" is a higher-level decision that must be designed separately.

## 10. Handling Application Errors Without Breaking `Session`

Not every exception thrown in a service proves Hibernate/JDBC broke. For example, a business validation check might reject input **before touching the persistence context**:

```java
public void changePrice(Product product, long requestedPrice) {
    if (requestedPrice < 0) {
        throw new IllegalArgumentException(
                "Product price must be non-negative");
    }

    product.setPrice(requestedPrice);
}
```

If `IllegalArgumentException` is thrown before mutating entities or executing Hibernate operations, there is no basis to claim a `Session` was corrupted solely by this exception. However, when running inside `@Transactional`, letting the exception cross the transaction interceptor may trigger rollback per Spring rules. Therefore, separate two questions:

1. **Did a persistence context/JDBC error compromise consistency?**
2. **Was the transaction marked rollback-only by framework mechanics or application code?**

For Hibernate/JPA/JDBC errors during writes, synchronization, or queries, apply the rule of stopping, rolling back, and discarding the failed context. For business validation errors, handle them early before opening transactions whenever possible.

Do not write a broad `catch (Exception ex)` and try to keep the current transaction running, as it easily hides both persistence failures and programming bugs.

## 11. Boundaries to Distinguish

### 11.1. `Session` Differs from `SessionFactory`

`SessionFactory`:

- Built from mappings, connection configuration, and Hibernate services.
- Usually long-lived for the entire application or a persistence unit.
- Designed for concurrent use to open `Session`s.

`Session`:

- Exists for one unit of work or managed scope.
- Holds a persistence context and dedicated state.
- Not designed for concurrent sharing across threads.
- Should terminate upon completion or failure per lifecycle policy.

When a `Session` fails, **you do not restart the entire `SessionFactory` or application** under normal circumstances. Open a new `Session` from the existing factory after appropriate error handling.

### 11.2. Session Differs from JDBC Connection

Hibernate may borrow `Connection`s from a `DataSource` or connection pool. A `Session` does not necessarily hold one physical connection throughout its entire lifetime; borrow/return points depend on transaction management and connection handling mode.

However, **the pool supplying a fresh connection does not mean you can keep the old `Session` persistence context**. The pool manages network/DB connections; `Session` manages entity state and pending ORM actions.

### 11.3. Exceptions and Commit Outcomes

| Situation | Careful Interpretation |
|---|---|
| `persist` returns normally | Entity is registered in persistence context; not sufficient proof of commit |
| `flush` succeeds | Corresponding SQL was synchronized at that point; transaction can still roll back |
| `commit` succeeds | Transaction completed according to the result reported to the application |
| `flush` fails | Stop unit of work, roll back, discard `Session` |
| `commit` throws exception | Do not reuse `Session`; handle rollback/close and note final state may require verification |
| `rollback` also throws exception | Preserve original error and record rollback error; still release resources as designed |

## 12. Troubleshooting Workflow in Applications

When investigating Hibernate/JPA errors, inspect in this order:

**Step 1 — Find the first exception of the unit of work.** An exception appearing at `commit` or a later query may just be a downstream symptom. Inspect the stack trace and root *cause* of the first failure; never guess the whole incident from the third exception.

**Step 2 — Identify the transaction boundary.** Distinguish application-managed transactions from Spring/container-managed transactions. Check whether an exception was swallowed inside `@Transactional` and marked the transaction rollback-only.

**Step 3 — Verify resource cleanup.** For self-managed `Session`s, ensure rollback/close always runs; for Spring, ensure exceptions cross the necessary boundary so the transaction interceptor cleans up.

**Step 4 — Choose the next action.** Return a business error, correct inputs, report conflict, or retry a fresh transaction where appropriate. Never execute subsequent steps on the failed `Session`.

**Step 5 — If retrying, use current state.** Open a new unit of work, reload entities, check business preconditions, and execute. Do not rely on in-memory entities left over from a rolled-back transaction.

**Step 6 — Monitor resources.** Watch active/waiting connection counts, long-running transactions, rollback or resource-close exceptions, and connection leak indicators. Do not assume every `Session` issue originates from the connection pool.

Common failure signatures:

| Symptom | Likely Cause | Approach |
|---|---|---|
| `UnexpectedRollbackException` at end of service | Transaction was marked rollback-only even though original exception was caught | Find the earlier error and check `@Transactional` boundaries |
| `Transaction is not active` | Code operating on a finished or aborted transaction | Start a new unit of work; do not reuse failed session |
| PostgreSQL reports `current transaction is aborted` | An earlier SQL statement failed the transaction | Roll back transaction, locate the first SQL error |
| Repeated constraint violation on `flush` | Pending state/actions still generate invalid SQL | Discard old session, fix data, run fresh operation |
| Lazy loading error after closing session | Detached object accessing unloaded association | Design fetching and transaction boundaries; do not keep failed sessions open longer |
| Connection pool exhausted after repeated exceptions | Resources not released properly or transactions held long | Check try-with-resources, transaction manager, pool metrics |

Avoid logging SQL parameters containing passwords, tokens, or private data in production environments without proper protections.

## 13. Case Exercises

### Scenario A: Constraint Violation Followed by Continuing in the Same Transaction

A service creates a new user, and `flush` fails with a unique username error. The service catches the exception and proceeds to write an audit record using **the same** `EntityManager`/transaction.

**Question:** What is wrong and what should be done?

**Explanation:** Catching the exception does not recover the transaction or persistence context. The service must let the failed transaction boundary roll back and discard the entity manager/session tied to that unit of work. If an audit record for the failed registration is needed, design an independent operation with a new transaction after the old transaction ends, and define behavior if writing the audit record also fails.

### Scenario B: Version Conflict Updating an Order

Two requests read the same order with a `@Version` column. The second request commits first; the first request hits an optimistic locking exception at commit.

**Question:** Can we call `session.clear()` and `merge` the old object to retry immediately?

**Explanation:** No. Terminate the failed transaction, close the session, and open a new transaction/session. Reload the order at its current version and apply business rules: re-apply the update, ask the user to confirm changes, or return a conflict error. Immediately merging the old object risks overwriting the decision just committed by the other request.

### Scenario C: Re-Calling a `@Transactional` Service After Rollback

A **non-transactional** orchestration class calls another bean with a `@Transactional` method. The first attempt fails due to a deadlock and the exception passes through the interceptor. The orchestrator classifies the error as retryable and invokes that method a second time.

**Question:** How does the second boundary differ from calling `session.flush()` again?

**Explanation:** Re-calling the `@Transactional` method through the proxy obtains a fresh transaction and persistence context; it can reload data and recompute decisions. Re-flushing the same `Session` cannot do that. Still, retries must remain bounded and limited to idempotent/safe-to-repeat operations.

## 14. Principles to Remember

1. **When a Hibernate/JPA/JDBC error occurs in a unit of work, stop using the associated `Session`/`EntityManager`.**
2. **Roll back the failed transaction**, preserving the original exception and recording any rollback failure.
3. **Close/discard the failed persistence context** according to resource ownership: applications close self-managed `Session`s; Spring/containers close contexts they manage.
4. **Never treat `clear()`, `evict()`, `refresh()`, or `isOpen()` as recovery mechanisms for a failed `Session`.**
5. **Follow-up processing requires a fresh transaction and persistence context**, alongside reloading data and re-evaluating business preconditions.
6. **Retry only when the failure is transient and the operation is safe to repeat**; logic, schema, or data constraint bugs must be fixed at the root.
7. **Distinguish `SessionFactory`, `Session`, transaction, and JDBC connection** so resource cleanup responsibilities are never confused.

The most important practical rule: **a failure in a Hibernate unit of work is the endpoint of the active context; any next attempt must begin inside a new, trustworthy boundary**. Applied consistently, this principle clarifies error flows, prevents in-memory data from drifting out of sync with the database, and keeps transaction management safe.
