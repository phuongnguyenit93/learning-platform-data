# Never Reuse a Failed Session to Continue Processing Uncontrolled

One of the safest rules when working with Hibernate transactions is: **when a Hibernate/JDBC operation inside a unit of work fails in a way that leaves persistence or transaction state unreliable, roll back the transaction and discard the current `Session`**. If you need to redo the work, start a new unit of work with a fresh `Session`/`EntityManager` and a new transaction.

This rule stems directly from Hibernate's architecture: `Session` holds the persistence context, entity snapshots, action queue, collection states, and JDBC resources. Consequently, a failed `INSERT`/`UPDATE`/`DELETE` is not merely a failed Java method call. Some edits may already reside in ORM memory, some SQL statements may already have reached the DB, and the database transaction may already be marked rollback-only or reject all subsequent commands.

This lesson explains how to recognize, handle, and redesign post-failure work in **Hibernate ORM 6.x** and Jakarta Persistence, covering native Hibernate API, JPA `EntityManager`, Spring `@Transactional`, controlled retries, and edge cases at flush/commit. Not **every** Java exception corrupts a `Session`: you must distinguish business/validation exceptions raised prior to ORM work from exceptions thrown while Hibernate synchronizes state or executes SQL.

## 1. Session, Persistence Context, and Transaction Are Three Related Yet Distinct Concepts

| Component | Purpose | What to Know After Failure |
| --- | --- | --- |
| `SessionFactory` | Holds metadata, service config, and creates `Session`s; thread-safe to share | One broken `Session` **does not mean closing the whole `SessionFactory`** |
| `Session` | ORM operational API; owns a persistence context in standard models | After a serious ORM/JDBC failure, close/discard the current session |
| Persistence context | Holds managed entities, snapshots, collection states, identity map | Does not automatically revert to pre-operation state when a transaction rolls back |
| Transaction | Defines commit/rollback scope for data writes | Once failed or rollback-only, never proceed as if a valid transaction remains |
| JDBC connection | Connection managed by Hibernate/pool to run SQL | Errors can render the transaction on that connection unusable; pool/driver handles reclamation and health checks |
| Java entity object | Application object still potentially referenced after session closes | Mutated Java fields do not "rewind" automatically on DB rollback |

Opening a `Session` does not automatically start a transaction. In apps using a transaction manager, the session binds to the transaction and closes per framework scope; in native Hibernate, code normally opens, commits/rolls back, and closes explicitly.

~~~mermaid
flowchart TD
    A[Shared SessionFactory] --> B[Open Session for unit of work]
    B --> C[Begin transaction]
    C --> D[Load/persist/update entities]
    D --> E[Flush or commit]
    E --> F{ORM/JDBC error?}
    F -- No --> G[Commit succeeded]
    G --> H[Close Session]
    F -- Yes --> I[Roll back if still possible]
    I --> J[Close/discard Session and persistence context]
    J --> K{Retryable?}
    K -- Yes --> L[New unit of work: fresh Session + new transaction]
    K -- No --> M[Return appropriate error / enter business error handling]
~~~

**The safety boundary is the unit of work**: every business operation must terminate its transaction cleanly. Continuing to use a broken session to "try a few more SQL statements" causes in-memory state and database data to drift further apart.

## 2. Why Rollback Alone Does Not Reset `Session` to Its Initial State

### 2.1. Hibernate Has Already Done Work Before the Database Errors

Suppose a transaction must:

1. Load `Order#42`.
2. Change order status to `CONFIRMED`.
3. Create a new `Shipment`.
4. Record an `AuditEvent`.
5. Commit all or roll back all.

Before commit, Hibernate may already have:

- Marked `Order` dirty.
- Created an entity entry for `Shipment`, tracking its ID and transient/managed state.
- Recorded collection changes and cascades.
- Queued entity insert/update/delete actions per metadata.
- Executed partial SQL on flush, for `IDENTITY`-generated IDs, or prior to certain queries.

If `INSERT Shipment` violates a constraint, the DB may already have received `UPDATE Order` or earlier statements inside **the same transaction**. DB rollback undoes the transaction's database modifications, yet **Java objects still retain assigned values**:

~~~text
                         Before operation
DB: Order#42 = NEW        Java Order.status = NEW

                         During transaction
Java Order.status = CONFIRMED
Hibernate prepares UPDATE/INSERT
DB raises FK error writing Shipment

                         After DB rollback
DB: Order#42 = NEW        Java Order.status still = CONFIRMED
                         Persistence Context is not an auto-reverted copy of DB
~~~

Hibernate does not guarantee that rollback restores every Java field, collection wrapper, generated identifier, or action queue to pre-transaction state. Hence **never reuse a persistence context that hit an error** as a clean context.

### 2.2. Inconsistency Can Exist Even Before Final SQL Runs

A mapping error, transient association, listener, flush callback, or optimistic lock can fail **before the final SQL runs**. It still makes the unit of work unsafe to continue: Hibernate already computed state transitions, pending actions, and entity associations based on failed assumptions.

Therefore, never apply the rule "since the DB hasn't committed yet, just fix the Java value and flush again." To retry the business operation, **start a new transaction, a new context, load fresh state**, and reapply the request.

### 2.3. The DBMS Can Force the Transaction Aborted After One Failed SQL Statement

In PostgreSQL, for example, most SQL errors move the current transaction into an aborted state; subsequent statements fail saying commands are ignored until transaction end. Other DBMSs have their own rules per error type and config. Hibernate can also mark the transaction rollback-only per exception semantics.

Even if the underlying physical JDBC connection remains healthy, that **never proves the Hibernate `Session`/persistence context is safe to reuse** after an ORM error.

## 3. Illustrative Scenario: Foreign Key Failure Surfacing Only at Flush

Suppose tables have a constraint:

~~~sql
create table customers (
    id bigint primary key,
    display_name varchar(100) not null
);

create table purchase_orders (
    id bigint generated by default as identity primary key,
    customer_id bigint not null,
    total_amount numeric(19, 2) not null,
    constraint fk_order_customer
      foreign key (customer_id) references customers(id)
);
~~~

JPA mappings:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer, BigDecimal totalAmount) {
        this.customer = customer;
        this.totalAmount = totalAmount;
    }
}

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;
    private String displayName;
    protected Customer() {}
}
~~~

Suppose `Customer#999` does not exist:

~~~java
Customer ref = entityManager.getReference(Customer.class, 999L);
PurchaseOrder order =
        new PurchaseOrder(ref, new BigDecimal("250.00"));

entityManager.persist(order);

// SQL may execute at persist, flush, or commit,
// depending on identifier generation and Hibernate state.
entityManager.flush();
~~~

`getReference` can return a proxy **without immediately checking row existence**, so early Java lines appear valid. When the DB enforces the FK, `INSERT` with `customer_id=999` is rejected.

With `GenerationType.IDENTITY`, Hibernate may need to issue `INSERT` early to obtain the ID; therefore, **never guarantee the error occurs exclusively at the `flush()` line**. The point of this example is that **errors can surface later than `persist()`**.

Hibernate may wrap the JDBC error in `org.hibernate.exception.ConstraintViolationException` or JPA/framework exceptions. That is a transaction integrity failure, never an invitation to keep using the same `EntityManager`.

## 4. Anti-Pattern: Catching an Error and Continuing with the Same `Session`

Incorrect example:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        session.persist(badOrder);
        session.flush();
    } catch (RuntimeException ex) {
        log.warn("Cannot save first order; skip it", ex);
        // WRONG: neither rolled back nor discarded session.
    }

    session.persist(goodOrder);
    tx.commit(); // May fail again or synchronize corrupted state.
}
~~~

The issue is not logging a warning. The bug is **continuing to use the old session/transaction to process other work after flush already failed**.

Risks include:

- The transaction may already be rollback-only or aborted.
- The persistence context still retains `badOrder` and prior edits.
- The action queue may contain or have partially executed earlier work.
- `goodOrder` becomes entangled with a failed unit of work.
- Commit may fail late; the "skip it" log creates the false impression the failed item was cleanly skipped.
- If error handling returns early as success, callers assume data was persisted.

Especially dangerous in batch jobs: "skipping a bad row" **does not mean** keeping the failed transaction/session alive and inserting subsequent rows. The right design is **rolling back and starting a fresh scope per batch policy**.

## 5. Correct Handling with the Native Hibernate API

### 5.1. Session per Unit of Work

Explicit resource management example:

~~~java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class OrderWriter {
    private final SessionFactory sessionFactory;

    public OrderWriter(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void createOrder(PurchaseOrder order) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                session.persist(order);
                tx.commit();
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
        } // Session always closes when scope exits.
    }
}
~~~

Here:

1. `SessionFactory` is shared and long-lived.
2. Each call opens a new `Session` with an isolated persistence context.
3. The transaction starts for one unit of work.
4. If persist/flush/commit fails, code attempts rollback while the transaction is active.
5. `try-with-resources` closes the `Session` whether rollback succeeds or fails.
6. The original exception propagates to the layer deciding error responses or retries.

If `rollback()` also throws, keeping the primary exception and attaching the rollback failure via `addSuppressed` aids investigating both. This illustrates the pattern; production apps can use helpers/frameworks to avoid repeating boilerplate.

**Never attempt to "reset" with `session.clear()` and reuse the session inside a catch block after a serious flush/SQL error.** `clear()` only detaches managed entities; it does not heal transaction/JDBC state or action queues into a valid unit of work.

### 5.2. Transactions Can Fail Right at Commit

~~~java
session.persist(order);
// Some statements are sent only when flushing inside commit.
tx.commit(); // ConstraintViolationException may surface right here.
~~~

Therefore, wrap **commit as well** inside the error-handling block. Wrapping only `persist()` in try/catch misses the exact place where the real failure happens.

After commit fails, the transaction may already have ended or been marked rollback-only; `tx.isActive()` is not permission to keep using the session. Regardless of what `isActive()` returns, **close the session and report the failure**.

### 5.3. Never Blindly Reuse Failed Entity Objects

Suppose `PurchaseOrder` had `persist` called and received a generated ID, yet commit failed. The object may still carry a DB/Hibernate-assigned ID and modified fields even though the DB row never committed.

Passing that same object to `persist()` in another transaction can confuse transient/detached detection or collide on identifiers. Prefer **constructing a fresh entity from the business command/DTO**, or loading current state in the new session when updating existing entities.

## 6. JPA `EntityManager`: Ending Transactions and Contexts Properly

In resource-local JPA transactions:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public void createOrder(
        EntityManagerFactory emf,
        PurchaseOrder order
) {
    EntityManager em = emf.createEntityManager();

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        try {
            em.persist(order);
            tx.commit();
        } catch (RuntimeException failure) {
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
~~~

`EntityManagerFactory` parallels `SessionFactory` as a shareable factory; `EntityManager` is bound to a persistence context and **is not thread-safe**.

This applies to **resource-local `EntityManager`s**. In JTA/container-managed setups, applications normally must not call `em.getTransaction().begin()` or `commit()`; the container manages transactions and rollback follows the transaction manager contract.

### 6.1. `EntityManager` and Transactions After Rollback

JPA defines lifecycle rules for entities after transaction rollback. Previously managed entities may be detached or hold Java state not matching the database. With an application-managed `EntityManager` still open, **never treat it as restored to a clean slate** after a Hibernate/JDBC error.

The simplest, safest, most maintainable policy for ORM failures is to **close the affected `EntityManager` and obtain a fresh one from `EntityManagerFactory` for subsequent work**, rather than keeping it around to retry. This rule is especially important when Hibernate is the JPA provider.

## 7. Spring `@Transactional`: Note Where the Framework Commits

In Spring Data JPA, applications normally let Spring manage transactions and inject a scoped `EntityManager`.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void placeOrder(PlaceOrderCommand command) {
        Customer customer = entityManager.find(
                Customer.class, command.customerId()
        );

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        PurchaseOrder order = new PurchaseOrder(
                customer,
                command.totalAmount()
        );
        entityManager.persist(order);
    }
}
~~~

`PlaceOrderCommand` is an illustrative business DTO/record with `customerId()` and `totalAmount()`. When the bean is called **through the Spring transaction proxy**, Spring opens/joins a transaction, binds the `EntityManager`, and commits/rolls back at the interceptor boundary.

**Easy-to-miss detail:** `placeOrder()` can finish its method body cleanly and then fail `INSERT` during the framework-triggered flush/commit. Placing try/catch inside the method body will not catch commit-time failures; let errors propagate to the transaction interceptor and handle outcomes at the caller/API layer.

### 7.1. Wrong: Catching a Repository Exception and Continuing in the Same Transaction

~~~java
@Transactional
public void processBatch(List<PlaceOrderCommand> commands) {
    for (PlaceOrderCommand command : commands) {
        try {
            saveOne(command); // ORM/flush operation may fail.
        } catch (RuntimeException ex) {
            log.warn("Skip invalid record", ex);
            // WRONG if this exception came from ORM/DB:
            // transaction and EntityManager are already compromised.
        }
    }
}
~~~

Consequences include:

- The exception marks the transaction rollback-only while code keeps looping.
- Later iterations keep using the compromised persistence context.
- The method returns normally, then Spring commit throws `UnexpectedRollbackException`, `TransactionSystemException`, or another error.
- The caller has no idea which rows actually committed.

**Never swallow an ORM exception and keep processing inside the same transaction.** Let the exception exit the transaction boundary and decide skip/retry in a fresh scope.

### 7.2. When Intentionally Converting an Error into a Business Result

Sometimes a service wants to return a `Result` instead of throwing. When an ORM/DB failure happens in a transaction, **end the unit of work via rollback**, never keeping the session to write further. In Spring, one option is explicitly marking rollback-only within a Spring-managed transaction:

~~~java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public Result process(PlaceOrderCommand command) {
    try {
        // ORM work; flush early if detection is needed here.
        doPersistenceWork(command);
        entityManager.flush();
        return Result.success();
    } catch (RuntimeException failure) {
        TransactionAspectSupport.currentTransactionStatus()
                .setRollbackOnly();

        log.warn("Order persistence failed", failure);
        return Result.failure();
    }
}
~~~

`Result` and `doPersistenceWork` are illustrative. Notice this example **never touches the entity manager after the error**. Upon returning, the transaction interceptor must finish per the rollback-only state. Returning a generic failure does not tell callers the error category; production code should classify errors and avoid hiding integrity bugs. In many cases, **letting an exception propagate so the framework rolls back** is simpler and clearer.

How `setRollbackOnly()` interacts with nested transactions, existing rollback-only flags, or propagation depends on the transaction manager. Without understanding the active scope, avoid using a catch-all block to swallow errors.

### 7.3. Spring Default Rollback Behavior

Normally, `@Transactional` rolls back by default on **unchecked exceptions (`RuntimeException`)** and `Error`; **checked exceptions** do not trigger rollback by default across all setups. If your application uses checked business exceptions that must roll back, declare `rollbackFor` or configure a matching transaction policy:

~~~java
@Transactional(rollbackFor = OrderProcessingException.class)
public void placeOrder(...) throws OrderProcessingException {
    // ...
}
~~~

`OrderProcessingException` is an application-defined checked exception. Business rollback choices must be deliberate; **Hibernate/JDBC exceptions breaking a transaction** must never be swallowed merely to let a loop finish.

### 7.4. Self-Invocation and Propagation Cannot Rescue a Broken `Session`

If a Spring `@Transactional` method calls another `@Transactional(propagation = REQUIRES_NEW)` method **on the same object**, internal self-invocation bypasses the transaction proxy, so no new transaction opens.

Even when `REQUIRES_NEW` actually executes, it must operate with **its own integration-managed persistence context/transaction**; never pass a broken `Session` into the new method to continue. To split a batch into separate transactions, put the per-item/chunk transactional entry point on a separate service bean.

## 8. Distinguishing Errors That Break ORM Work from Ordinary Validation Errors

Do not turn "discard the session after an ORM exception" into "every `IllegalArgumentException` in Java forces discarding the session":

| Error Category | Example | Appropriate Handling |
| --- | --- | --- |
| Business validation **before** ORM touches data | Blank product code, negative quantity from DTO validation | Validate input before starting a transaction; if already inside a transaction, roll back or continue per business contract and context state |
| Startup config/mapping error | Entity missing `@Id`, invalid association mapping | Fix config/code; do not retry with another session hoping it resolves |
| ORM error during persist/flush | Invalid transient reference, nullability, broken dirty state/mapping | Roll back and discard failed session; fix data/logic |
| DB constraint violation | FK, `UNIQUE`, `NOT NULL`, `CHECK` | Roll back and discard session; inspect constraint and root cause |
| Optimistic locking | Stale entity version on update/delete | Roll back, open new transaction/context; handle conflict or bounded retry |
| Pessimistic locking / deadlock | Lock wait timeout / deadlock per DBMS | Failed transaction: roll back; may retry from scratch if safe |
| Connection loss / JDBC exception | Closed connection, network timeout | Roll back if possible, discard session; inspect system and bounded retry |
| Data conversion failure | JSON converter, type descriptor, unreadable DB value | Discard broken context; fix data/schema/converter rather than blind retries |
| Non-DB failure after DB committed | Sending email fails after `commit` | This is **a separate unit of work**; `Session.rollback()` cannot undo an already-committed DB transaction |

**Look at where the error originated and the transaction state**, not just the exception class name. A custom validation `IllegalArgumentException` thrown before touching the DB differs completely from an `IllegalArgumentException` thrown by Hibernate over broken entity/mapping state.

### 8.1. Two Different `ConstraintViolationException`s

- `org.hibernate.exception.ConstraintViolationException`: Hibernate reporting a database/JDBC constraint error.
- `jakarta.validation.ConstraintViolationException`: Bean Validation reporting annotation violations like `@NotNull`, `@Size`, `@Min`.

Same short class name, different origins. Spring may also translate DB errors into `DataIntegrityViolationException`. Validation errors do not mean the DB rejected SQL, yet if thrown **during a unit of work's persist/flush**, do not keep using that session to write further uncontrollably.

### 8.2. Marking Rollback-Only Alone Does Not Confirm Data Rolled Back

A transaction may be marked rollback-only yet **still need the transaction manager to execute completion/rollback**. Never send a success response merely because application code called `setRollbackOnly()`. Callers need the final transaction outcome; with framework integration, let the transaction boundary finish before returning a response.

## 9. Designing Safe Retries: New Unit of Work, Fresh Data

### 9.1. Never Reuse the Old `Session` and Transaction

**Wrong:**

~~~java
try {
    tx.commit();
} catch (RuntimeException ex) {
    // WRONG: Session and transaction have already failed.
    order.setStatus("PENDING");
    session.flush();
    tx.commit();
}
~~~

**Structurally right:** close the broken scope, check if the error is retryable, and start **a fresh scope**. Retry from **the business command/ID**, reload or reconstruct entities for the request, and re-evaluate invariants.

### 9.2. An Isolated Transaction Execution Helper

~~~java
import java.util.function.Function;
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class HibernateUnits {
    public static <T> T execute(
            SessionFactory factory,
            Function<Session, T> operation
    ) {
        try (Session session = factory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                T result = operation.apply(session);
                tx.commit();
                return result;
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
        }
    }
}
~~~

Using the helper:

~~~java
OrderResult result = HibernateUnits.execute(
        sessionFactory,
        session -> {
            PurchaseOrder managed =
                    session.get(PurchaseOrder.class, orderId);

            if (managed == null) {
                throw new IllegalArgumentException("Order not found");
            }

            managed.markPaid();
            return new OrderResult(managed.getId());
        }
);
~~~

`OrderResult` and `orderId` are illustrative. Each `execute` invocation creates an isolated session and transaction. **Never pass a managed entity from a failed attempt into the next attempt**; pass IDs, DTOs, or commands and reload fresh data.

### 9.3. When Is Retrying Appropriate?

Not every failure benefits from a retry:

| Cause | Retry Whole Operation? | Reason |
| --- | --- | --- |
| Transaction deadlock (reported transient by DB) | **Possibly**, per policy and retry cap | A fresh transaction may avoid the collision |
| Transient lock timeout | **Possibly**, if operation is idempotent/controlled | Avoid amplifying contention |
| Optimistic lock conflict | **Depends on business rules** | Reload fresh data and decide whether to merge/recompute or surface conflict |
| Unique constraint because key already exists | **Do not retry as-is** | Underlying data condition hasn't changed |
| Foreign key pointing to missing ID | **Do not retry blindly** | Parent or reference must be fixed/created first |
| Column/type mapping bug | **No** | Code and schema need fixing |
| Connection drop | **Possibly**, after evaluating whether commit could have succeeded | Must handle uncertain commit outcomes and idempotency |
| Business invariant violated | **No** unless business conditions changed | Retrying does not substitute for validation |

A transaction helper **should not decide** which exceptions are transient on its own. Retry policy belongs outside, driven by exception/cause, `SQLState`/vendor code, and business contract, with explicit attempt limits, backoff, and metrics.

### 9.4. Spring Retries Must Actually Create a New Transaction

With Spring `@Transactional`, a common pattern invokes a **separate service** with a transaction-scoped method from a non-transactional coordinator/retry layer:

~~~java
@Service
public class PaymentAttemptService {
    @Transactional
    public void apply(PaymentCommand command) {
        // Load current entity, validate, update, and finish
        // transaction at the Spring proxy boundary.
    }
}

@Service
public class PaymentCoordinator {
    private final PaymentAttemptService attemptService;

    public PaymentCoordinator(PaymentAttemptService attemptService) {
        this.attemptService = attemptService;
    }

    public void run(PaymentCommand command) {
        // Real coordinator applies retry policy and error classification.
        attemptService.apply(command);
    }
}
~~~

`PaymentCommand` is an illustrative DTO/record. On retries, the coordinator lets the failed call **exit the transaction interceptor** (rolling back) before calling the method again to open a fresh transaction. Never catch exceptions inside `@Transactional` and loop repository calls inside the broken transaction.

## 10. Idempotency and Ambiguous Commit Outcomes

A harder failure occurs when **connectivity drops right at commit**. The client gets a timeout even though the DB may have committed—or may not have committed. Immediately opening a new transaction to "retry" order creation risks creating duplicate orders.

Therefore, transaction retries must pair with **idempotency**:

- Every creation request carries a stable, application-assigned **idempotency key**.
- The database enforces a unique constraint ensuring one key produces at most one valid outcome.
- Before or after retrying, the app checks existing outcomes by key.
- If the operation succeeded yet the response was lost, the retry returns the stored outcome per API contract.
- When external systems are involved (payment gateway, message queue), use outbox/saga/reconciliation; local rollback does not revert external calls.

~~~sql
create table payment_requests (
    id bigint primary key,
    idempotency_key varchar(100) not null unique,
    status varchar(30) not null
);
~~~

A unique constraint is only part of the design. Code must still handle concurrent requests carrying the same key, in-flight states, and external system outcomes.

**Never equate "the Session failed" with "everything was definitely cancelled."** When the network drops at commit, client state is **indeterminate** until reconciled against the database or external system. Even then, discard the broken session and perform reconciliation in a fresh scope.

## 11. Batch Processing: To Skip Bad Rows, Split Transactions

Suppose a job imports 10,000 records, and one row has an invalid foreign key. Running the whole job in one session/transaction lets a single flush failure ruin the entire unit of work. Catching and calling `persist` again on the same session will not fix it.

### 11.1. One Transaction per Record

~~~java
for (ImportRow row : inputRows) {
    try {
        HibernateUnits.execute(sessionFactory, session -> {
            session.persist(mapToEntity(row));
            return null;
        });
        reportSuccess(row);
    } catch (RuntimeException ex) {
        reportFailure(row, ex);
    }
}
~~~

`ImportRow`, `inputRows`, `mapToEntity`, `reportSuccess`, and `reportFailure` are illustrative. Each row runs in **an independent session and transaction**. If one row fails, its scope rolls back and closes, and subsequent rows start clean.

Trade-off: per-row transactions add overhead. For large volumes, split into **chunks of N rows**, giving each chunk its own transaction.

### 11.2. A Chunk Must Roll Back Completely When One Row Fails

~~~text
Chunk A: rows 1–50   → commits cleanly
Chunk B: rows 51–100 → row 78 fails, entire chunk B rolls back
Chunk C: rows 101–150→ new transaction, does not reuse Session B
~~~

If valid rows inside chunk B must still be saved, split into smaller scopes **after rolling back B**—for instance retrying rows individually in fresh scopes—or pre-validate input data before writing. Never keep Session B, delete item 78 from a collection, and call `flush()` again.

### 11.3. `flush()/clear()` Does Not Create a Commit Checkpoint

In typical Hibernate batching:

~~~java
if (++count % 50 == 0) {
    session.flush();
    session.clear();
}
~~~

`flush()` sends DML inside the transaction and `clear()` evicts managed entities from the context. Neither **commits**. If an error happens after multiple flushes in one transaction, rollback undoes **the entire transaction**. Likewise, once a flush fails, **never use `clear()` as a fix to keep using that Session**.

### 11.4. Can Transaction Savepoints Solve This?

Some DBMSs/JDBC drivers support savepoints, and Spring can support nested transactions given a compatible transaction manager/driver. However, **rolling back to a savepoint does not automatically restore Hibernate's persistence context, snapshots, and action queue to pre-savepoint state**.

Therefore, never rely on JDBC savepoints as a general way to keep using the same Hibernate `Session` after an ORM flush exception. For per-item error isolation, prefer **separate units of work** with clean transaction contracts, or a dedicated JDBC/bulk interface explicitly designed around savepoints instead of mixing them with complex managed entity graphs.

## 12. Do Not Try to "Recover" via `clear`, `evict`, `refresh`, or a Second `flush`

| Misused Operation | What It Actually Does | Why It Cannot Replace Discarding a Broken `Session` |
| --- | --- | --- |
| `session.clear()` | Detaches all managed entities from persistence context | Does not heal an aborted/rollback-only transaction; cannot guarantee JDBC/ORM state is valid |
| `session.evict(entity)` or JPA `detach(entity)` | Stops managing a single entity | The error may already have affected action queues/transaction state beyond that entity |
| Second `session.flush()` | Re-attempts synchronizing pending changes | Repeats the error or runs inside an invalid transaction |
| `session.refresh(entity)` | Re-reads DB state for a managed entity | Does not repair transaction/JDBC state, and fails in an aborted transaction |
| `session.cancelQuery()` | Cancels a running query per Hibernate API | Not a transaction rollback or Session reset; cancellation has separate semantics |
| `tx.rollback()` | Ends the transaction with rollback | Necessary after failure, yet Java objects and persistence context are not guaranteed fully restored |
| `session.close()` | Ends the session and frees scoped resources | **This is the proper step after rollback**, followed by a new session for any new unit of work |

When facing a serious Hibernate exception, never search for a "Session healing API." Keep the lifecycle simple: **commit on success; roll back and close on failure; start a fresh context for every retry**.

## 13. `Session` Is a Unit-of-Work Boundary, Not a Singleton or Shared Thread State

A `SessionFactory` can live inside a singleton service. An actual `Session` must never be stored as a singleton field shared across HTTP requests or workers:

~~~java
// WRONG: singleton service holding one long-lived Session.
public class BadOrderService {
    private final Session session;

    public BadOrderService(SessionFactory factory) {
        session = factory.openSession();
    }

    public void save(PurchaseOrder order) {
        session.persist(order);
    }
}
~~~

After one failure, every subsequent request inherits the exact same broken session. Even without errors, `Session` **is not thread-safe** and accumulates managed entities and stale data.

Instead, hold `SessionFactory` and open a session per transaction/service call, or rely on framework-integrated transaction management. Spring injects a **shared `EntityManager` proxy** via `@PersistenceContext`; that proxy routes calls to the `EntityManager` bound to the active transaction, rather than sharing one real `EntityManager` across requests.

`CompletableFuture` tasks and background consumers likewise require their own transactions and persistence contexts. Never pass a potentially rolling-back `Session` across threads, and never assume transaction contexts auto-propagate when spawning new threads.

## 14. Transactions with Non-Database Operations: No Automatic Global Rollback

An application might execute:

~~~text
1. INSERT order inside transaction
2. Call external payment API
3. UPDATE order = PAID
4. COMMIT database transaction
~~~

If the payment API collected funds and then the database commit fails, Hibernate's `rollback()` **cannot refund money at the payment provider**. Conversely, if the database commits and sending email fails, opening a new session to "roll back" the committed order is impossible.

Design cross-system consistency explicitly:

- **Transactional outbox:** write business state and an outbox event in the same DB transaction; a worker delivers externally post-commit with retries/idempotency.
- **Saga / compensating actions:** run explicit business reversal steps on external systems (e.g., refund if already charged).
- **Reconciliation:** verify ambiguous outcomes using external references/idempotency keys.
- **Timeouts and retry policies:** avoid holding DB transactions open while waiting on networks unless business rules strictly require it.

The rule **never reuse a failed Session** is part of sound transaction design; it **does not replace** handling distributed side effects.

## 15. Logging and Monitoring at the Right Places

When an operation fails, log enough context to diagnose without exposing sensitive data:

- Business operation/correlation ID, plus entity type/ID if safe for internal logs.
- Failure phase: query, flush, or commit; whether transaction is rolling back, rolled back, or outcome indeterminate.
- Exception class and cause chain, plus constraint name for integrity violations.
- `SQLState`/vendor code when helpful and safe to log.
- Retry attempt count, per-attempt outcome, and stop/retry decision.
- Idempotency key or external reference to reconcile uncertain commits.
- Transaction duration and affected record count for operational observability.

Never dump full JDBC bind parameters or JSON payloads containing PII/secrets into production logs just for debugging.

### 15.1. SQL Logging Pinpoints Failure Timing Without Replacing Rollback

In Hibernate 6, `org.hibernate.SQL` at `DEBUG` reveals generated SQL; `org.hibernate.orm.jdbc.bind` at `TRACE` helps inspect parameters where safe. Exact logger names and setup depend on your logging framework. Remember that SQL appearing in logs **does not prove the transaction committed**: a statement that ran can still roll back afterward.

### 15.2. An Outer Exception Often Wraps the Root Cause

A constraint violation can pass through several layers:

~~~text
HTTP/API handler
  └── Spring DataIntegrityViolationException or transaction exception
        └── JPA PersistenceException / Hibernate exception
              └── SQLException from JDBC driver
~~~

This cause chain is **illustrative**. Exact wrapper classes and nesting order vary. Classify errors by inspecting the cause chain, constraint name/`SQLState`, and transaction outcome—never rely on exception message strings as a stable contract across DBMSs.

## 16. Decision Guide at the Point of Failure

~~~mermaid
flowchart TD
    A[Exception occurred] --> B{Already entered ORM/JDBC or flush/commit?}
    B -- No --> C[Classify business/validation exception]
    C --> D[End or adjust workflow per business contract]
    B -- Yes --> E{ORM/transaction broken?}
    E -- Yes --> F[Stop using current persistence context]
    F --> G[Roll back if still possible]
    G --> H[Close Session / end transaction scope]
    H --> I[Classify error to stop, fix data, or retry]
    I --> J{Retryable and safe?}
    J -- Yes --> K[Fresh Session + new transaction; reload/rebuild state]
    J -- No --> L[Report failure or enqueue reconciliation]
    E -- No --> D
~~~

This diagram guides decision-making. In framework setups, the transaction manager owns commit/rollback/close; never manually close a framework-managed transaction-bound `EntityManager`. What matters is **not continuing the workflow on a failed persistence context and letting the transaction boundary terminate cleanly**.

### 16.1. Validation Exception Before ORM Work

~~~java
public void placeOrder(PlaceOrderCommand command) {
    if (command.quantity() <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    // Only after input passes validation open transaction and touch DB.
}
~~~

Here failure happens before creating a session or mutating the persistence context. There is no "broken Session" to discard. If validation occurs inside an already-modified transaction, still decide full unit-of-work rollback per business rules, even though the cause isn't a JDBC failure.

### 16.2. ORM/JDBC Exception Case

~~~java
try {
    session.persist(order);
    session.flush();
} catch (RuntimeException ex) {
    // Error occurred while Hibernate synchronized/wrote data.
    // End transaction via rollback and discard session.
    throw ex;
}
~~~

Not every spot should invoke rollback directly: when Spring manages transactions, let the exception propagate across the proxy to trigger rollback. With native APIs, ensure the transaction owner's catch/try-with-resources handles rollback and close.

### 16.3. Post-Commit Failure Case

~~~java
createOrderInDatabase(command); // Transaction already committed.
sendConfirmationEmail(command); // May fail here.
~~~

If sending email fails after the database committed, the prior transaction's `Session` has already ended. Retrying the email is a separate task with its own idempotency; never open a new session trying to "roll back" a committed order as if both shared one database transaction.

## 17. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Just `catch` the exception and keep going." | Catching neither rolls back the transaction, cleans action queues, nor restores entity state. |
| "SQL failed, yet I'll call `commit()` anyway just in case." | The transaction may be aborted/rollback-only; end cleanly with rollback instead of blind commits. |
| "`rollback()` reverts Java fields to initial values." | Database rollback does not automatically undo in-memory mutations on managed/detached objects. |
| "`clear()` after an SQL error makes the session clean again." | `clear` only detaches entities; it does not reset transaction/JDBC failures. |
| "I can retry the exact same managed entity after failure." | The entity may retain IDs/state from the failed attempt; use a fresh context and reload/rebuild data. |
| "Every Java exception corrupts the `Session`." | Distinguish pre-ORM business errors from actual persistence/transaction failures. |
| "`persist()` didn't throw, so it's saved." | SQL may wait until flush/commit; with `IDENTITY`, it may run early instead. |
| "`@Transactional` auto-rolls back even if I catch and swallow exceptions." | Frameworks normally require the exception to cross the boundary or explicit rollback-only marking. |
| "I can call `REQUIRES_NEW` internally to get a fresh transaction." | Self-invocation bypasses Spring proxies, and you still must avoid passing a broken context. |
| "Just retry an FK violation three times." | Data errors will not disappear unless parent records/constraints change. |
| "Connection drop at commit guarantees nothing saved." | Outcome may be indeterminate; use idempotency and reconciliation. |
| "Flushing every 50 records creates a commit checkpoint." | Flush does not commit; rollback can still undo the whole transaction. |
| "`SessionFactory` must also be discarded when a `Session` fails." | Shared factories stay healthy; discard only the broken `Session` and fix infrastructure if broken. |
| "Closing `Session` auto-commits changes." | Close does not replace commit; transaction control is a separate responsibility. |

## 18. Practical Scenarios and Proper Strategies

### Scenario A — An Order Violates an FK

`Order.customer_id` points to a nonexistent customer. The database throws `ConstraintViolationException`. **Roll back and close the session**; return an appropriate business error or report internal data inconsistency. Never retry identical input in another session while the ID does not exist.

### Scenario B — Two Transactions Edit One `@Version` Order

Transaction A commits first; B flushes with a stale version and hits an optimistic-lock conflict. **Roll back B and discard B's persistence context**. If business rules allow retrying, reload the order in a fresh transaction and reapply the command against current state; never blindly copy an old detached entity over it.

### Scenario C — A Batch Contains a Bad Row

Importing 5,000 records, row 231 hits `UNIQUE`. To skip the bad row and process 232 onward, end the failed transaction/chunk and continue with **a fresh session and transaction**. Use smaller chunks, single-row fallbacks, or per-record error reporting backed by DB idempotency.

### Scenario D — Timeout Before Knowing Whether Commit Finished

A customer submits a payment request and the client times out right as the DB commits. Never immediately create a second payment under a new ID. Use the idempotency key to look up state on a fresh connection/transaction, and reconcile with the payment provider if external side effects exist.

### Scenario E — Spring Transaction Catches Exception and Returns HTTP 200

A `@Transactional` method loops, catches `DataIntegrityViolationException`, and continues. The method returns normally, yet the transaction became rollback-only; at commit, the interceptor throws `UnexpectedRollbackException`. Redesign: let the exception propagate and handle at the API boundary, or mark rollback-only and return failure **only after the transaction closes**, per policy.

### Scenario F — Domain Validation Error Before Transaction

A DTO missing required products is caught before calling repositories. No session was broken. Return an input error for the client to fix. **Avoid opening transactions for pure-Java validations possible prior to DB access** unless needed for other reasons.

## 19. Self-Check Exercises

**1.** Inside one transaction, Hibernate flushes an `UPDATE` on entity A and then an `INSERT` on entity B violates an FK. After rollback, are A's Java fields guaranteed to revert to prior values? Why shouldn't you continue using the old session?

**2.** A `@Transactional` method catches a repository exception and does not rethrow it. What outcomes can happen at the transaction boundary? How do you prevent callers from falsely thinking it succeeded?

**3.** `persist()` throws no exception, yet `commit()` throws a constraint violation. Why is wrapping only `persist()` in try/catch insufficient?

**4.** When a batch fails at record 50, is calling `session.clear()` and `persist()` on record 51 a safe strategy? If you want to skip bad records, how should units of work be structured?

**5.** `OptimisticLockException` occurs due to a stale version. Should you retry by calling `merge(detachedObject)` right inside the old `EntityManager`? Why or why not?

**6.** When the network drops right at order commit, how do you prevent retries from creating duplicate data?

**7.** Why can `SessionFactory` still be used after a `Session` hits a Hibernate/JDBC error?

**8.** Distinguish `jakarta.validation.ConstraintViolationException` from `org.hibernate.exception.ConstraintViolationException`. When does each occur?

**9.** Why can't JDBC savepoints automatically guarantee restoring Hibernate's persistence context after a flush failure?

**10.** Sending an email fails after the database already committed. Why can't rolling back a new Hibernate `Session` undo the email or committed order?

**Hints:** (1) no, DB rollback differs from undoing in-memory object state; (2) transaction may be rollback-only or fail commit, let boundary handle it and return failure; (3) SQL can execute at flush/commit; (4) no, split transactions/sessions; (5) no, open fresh context and reload; (6) idempotency key, unique constraint, reconciliation; (7) factory and session have different lifecycles/resources; (8) Bean Validation vs. DB constraints; (9) ORM snapshots/action queue do not automatically sync with savepoints; (10) external side effects and committed transactions require compensation/outbox.

## 20. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): `Session` scope, transaction handling, flushing, exception handling, and optimistic locking.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): select the user guide/migration guide matching your ORM version, especially for JTA and transaction manager integrations.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `EntityManager`, transaction semantics, exceptions, and rollback-only behavior.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction interception, rollback rules, propagation, and `@Transactional` scope.

**Principle to uphold:** a serious ORM/JDBC error is not just an exception to `catch`; it demands **terminating the entire unit of work in a controlled way**. **Roll back the transaction, close/discard the affected `Session` and persistence context, report the failure accurately, and retry in a fresh transaction only once the cause is verified safe and retryable**. This prevents half-mutated in-memory ORM state from emitting unintended SQL and keeps data consistency cleanly under control.
