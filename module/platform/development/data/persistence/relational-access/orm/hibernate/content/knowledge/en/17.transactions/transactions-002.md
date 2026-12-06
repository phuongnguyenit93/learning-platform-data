# Starting, Committing, Rolling Back, and Handling Errors at the Right Boundary in Hibernate

A Hibernate application does not merely read and write individual records in isolation. Many operations must be executed as **a single consistent unit of work**: creating an order and its order lines; debiting one account and crediting another; booking a reservation and updating inventory; updating a transaction status while writing history. If one step fails, the remaining steps must not leave the database in a half-finished state.

A **transaction** is the boundary that binds operations that must succeed or fail together. In Hibernate/JPA, a typical flow is:

1. Identify the **unit of work** and open a transaction when data needs to be written.
2. Operate on entities and execute queries.
3. **Commit** once all business invariants are satisfied.
4. **Rollback** when an error occurs or the business logic decides to abort.
5. Release the `Session`/`EntityManager` and resources owned by the current flow.

More important than the syntax of calling `begin()` or `commit()` is **placing the transaction boundary correctly**, not swallowing errors, not continuing to use a persistence context whose state is no longer reliable after a failure, and not confusing a database transaction with network/external service transactions.

This lesson thoroughly explains the mechanics in native Hibernate, Jakarta Persistence, and Spring `@Transactional`, from transaction lifecycle, `flush`, rollback-only, exceptions, and transaction propagation to concurrency and handling side effects.

---

## 1. A Transaction Is a Unit of Work, Not a Single SQL Statement

Consider transferring 100,000 VND from account A to account B:

```text
A.balance = 500.000
B.balance = 200.000

Transfer 100.000:
    A.balance = 400.000
    B.balance = 300.000
```

If the program deducts from A successfully and then fails before crediting B, the data becomes wrong. Both updates must reside inside the same database transaction:

```sql
BEGIN;

UPDATE bank_accounts
SET balance = balance - 100000
WHERE id = 1;

UPDATE bank_accounts
SET balance = balance + 100000
WHERE id = 2;

COMMIT;
```

If a business condition or database operation fails, you must `ROLLBACK` instead of `COMMIT`.

Conceptually, a transaction supports the ACID properties:

| Property | Meaning |
| --- | --- |
| **Atomicity** | Operations belonging to the transaction are committed together or rolled back per DBMS capabilities |
| **Consistency** | Data after the transaction must satisfy constraints and invariants enforced by the application/database |
| **Isolation** | Effects of multiple concurrent transactions are coordinated according to the isolation level |
| **Durability** | After a successful commit, the database guarantees data persistence according to its mechanism |

ACID does not mean the database automatically understands every business invariant. For example, keeping the total balance across two accounts constant is a rule the application must implement properly, combined with appropriate locking, versioning, and constraints.

### What Should a Transaction Encompass?

A transaction should encompass **the reads and writes that must observe one another consistently to complete one use case**. Do not split every SQL statement into its own transaction if they jointly form a single business decision. Conversely, do not keep a transaction open while a user fills out a form, waits on an external HTTP API, or runs a multi-minute background job unless true consistency actually requires it.

Boundary example:

```mermaid
flowchart TD
    REQ["Order request"] --> TX["Begin transaction"]
    TX --> CHECK["Check inventory and order conditions"]
    CHECK --> SAVE["Save Order, OrderLine"]
    SAVE --> STOCK["Update stock per concurrency rules"]
    STOCK --> DEC{"All conditions satisfied?"}
    DEC -- Yes --> COMMIT["Commit"]
    DEC -- No or error --> ROLLBACK["Rollback"]
    COMMIT --> RESULT["Return success result"]
    ROLLBACK --> ERROR["Return business or technical error"]
```

This diagram shows only the general flow. For publishing events or calling external services, refer to the sections on **outbox and idempotency**; a database transaction cannot automatically roll back an email already sent or an HTTP call that has already succeeded.

## 2. Distinguishing EntityManager/Session, Persistence Context, and Transaction

Three related but non-synonymous concepts:

- **`SessionFactory`/`EntityManagerFactory`:** a usually long-lived component that creates `Session` or `EntityManager` instances; can be shared across threads per its API contract.
- **`Session`/`EntityManager`:** the persistence unit of work, holding the **Persistence Context (L1)** and managing entities in the managed state. It is not a thread-safe object for arbitrary sharing.
- **Transaction:** the commit/rollback boundary for database changes within a unit of work.

A Persistence Context may be bound to a transaction depending on configuration and environment. The mere fact that an entity is managed **does not prove the data has been committed**.

```text
SessionFactory / EntityManagerFactory
    ├── Session A / Persistence Context A
    │       └── Transaction A: begin -> work -> commit/rollback
    └── Session B / Persistence Context B
            └── Transaction B: begin -> work -> commit/rollback
```

### Do Not Confuse `persist` with Commit

```java
entityManager.persist(order);
```

This line asks JPA to place the new entity into the Persistence Context and schedule/perform appropriate operations; it **does not imply the transaction has committed**.

Even if Hibernate has already sent an `INSERT` to the database to obtain a `GenerationType.IDENTITY` ID, as long as the transaction has not committed, the data can still roll back. Distinguish these milestones:

| Milestone | What Happened? |
| --- | --- |
| `new Order(...)` | Created Java object, not yet managed |
| `persist(order)` | Entity becomes managed per JPA lifecycle |
| `flush()` | Synchronizes pending changes to the database via SQL |
| `commit()` | Requests transaction confirmation; Hibernate typically flushes remaining pending changes before finalizing |
| `rollback()` | Cancels the transaction via transaction manager/database mechanics |

`flush` is **not** commit. If SQL has been sent inside a transaction and then rolled back, the database discards uncommitted changes according to transaction semantics.

## 3. Basic Lifecycle: begin → work → commit or rollback

A transaction follows this model:

```mermaid
stateDiagram-v2
    [*] --> NotStarted
    NotStarted --> Active: begin
    Active --> Active: query / persist / update / flush
    Active --> Committed: commit succeeded
    Active --> RolledBack: rollback
    Active --> Failed: exception / commit failed
    Failed --> RolledBack: rollback if still possible
    Committed --> [*]
    RolledBack --> [*]
```

**Do not write code assuming that after a transaction fails you can continue operating on the same Session as if nothing happened.** Depending on the error type, the Hibernate persistence context may hold snapshots/entity state that are no longer consistent with the database. After a serious persistence failure, the safe approach is usually to roll back and end the unit of work, close the owned `Session`/`EntityManager`, and start a fresh context for the next request.

### Safe Mental Pattern

```text
Open persistence context
    Begin transaction
        Execute use case
        Commit if no error
    If error occurs:
        Roll back while transaction can still roll back
        Preserve the original root error
    Finally:
        Close the context you own
```

In Spring, the transaction manager normally handles begin/commit/rollback so service code does **not** invoke these methods manually. Distinguishing the two transaction ownership styles is the next critical step.

## 4. Resource-Local Jakarta Persistence: Complete Code Pattern

In a Java SE application using **resource-local transactions**, you can use `EntityManagerFactory`, `EntityManager`, and `EntityTransaction`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class OrderCommandService {

    private final EntityManagerFactory entityManagerFactory;

    public OrderCommandService(EntityManagerFactory emf) {
        this.entityManagerFactory = emf;
    }

    public Long createOrder(String customerCode) {
        EntityManager em = entityManagerFactory.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Order order = new Order(customerCode);
            em.persist(order);

            tx.commit();
            return order.getId();
        } catch (RuntimeException original) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    original.addSuppressed(rollbackFailure);
                }
            }
            throw original;
        } finally {
            em.close();
        }
    }
}
```

This snippet illustrates an `Order` entity with an `Order(String)` constructor, `@Id`, and an ID generation strategy matching the schema. In a real program, you must implement a valid entity and create `EntityManagerFactory` at the application level.

### Reading Line by Responsibility

1. `emf.createEntityManager()` creates an isolated context for the use case.
2. `em.getTransaction()` obtains the transaction API of a resource-local persistence unit.
3. `tx.begin()` starts the transaction; operations requiring consistency start after this step.
4. `em.persist(order)` puts the entity into the Persistence Context.
5. `tx.commit()` confirms all operations or throws an error if unable to commit.
6. `catch` handles rollback **if the transaction is still active**.
7. Rollback failures are attached as suppressed exceptions so as **not to mask the original cause**.
8. `finally` releases the `EntityManager` whether commit succeeds or fails.

Crucially: **`commit()` can also throw an exception**. Do not place it outside the `try` block assuming only business logic can fail.

### Why Use `RuntimeException`?

Persistence exceptions are typically unchecked, such as `PersistenceException` and many Hibernate errors. The example primarily handles this error class.

If an application use-case method declares **checked exceptions**, you must decide the commit/rollback policy and provide appropriate handling branches, or build a helper with a clear contract. Never add `catch (Exception)` to swallow errors or turn a failure into a "fake success" return value.

### Does `EntityManager.close()` Replace Rollback?

No. Closing the `EntityManager` releases persistence context resources; **rollback must be performed via the transaction manager when needed**. If a transaction is still active and you only close, the final behavior depends on the provider/integration and should not be relied upon to protect business invariants.

### Can `getTransaction()` Be Used in Spring/JTA?

Do not use this resource-local pattern when transactions are managed by **JTA or a Spring container transaction manager**. For a container-managed `EntityManager`, calling `em.getTransaction().begin()` may be forbidden or conflict with the management model. In Spring, use `@Transactional` at the service layer and let the transaction manager coordinate.

## 5. Hibernate Native Session: Starting and Ending Properly

When using the Hibernate API directly:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class CatalogCommandService {

    private final SessionFactory sessionFactory;

    public CatalogCommandService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void updateName(Long productId, String newName) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                Product product =
                    session.get(Product.class, productId);

                if (product == null) {
                    throw new IllegalArgumentException(
                        "Product does not exist");
                }

                product.rename(newName);
                tx.commit();
            } catch (RuntimeException original) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        original.addSuppressed(rollbackFailure);
                    }
                }
                throw original;
            }
        }
    }
}
```

With native Hibernate:

- `session.beginTransaction()` begins a transaction attached to the session per current configuration.
- `Session` manages loaded entities and performs dirty checking.
- `tx.commit()` requests synchronization and confirms the transaction.
- If an error occurs, roll back when appropriate and **do not reuse the session for another business operation after a persistence failure**.
- `try-with-resources` guarantees closing the Session because Hibernate `Session` implements `AutoCloseable`.

### How Does It Differ from JPA?

| Aspect | JPA Resource-Local | Native Hibernate |
| --- | --- | --- |
| Context | `EntityManager` | `Session` |
| Transaction | `EntityTransaction` | `Transaction` |
| Begin | `tx.begin()` | `session.beginTransaction()` or corresponding transaction API |
| Confirm | `tx.commit()` | `tx.commit()` |
| Abort | `tx.rollback()` | `tx.rollback()` |
| Release | `em.close()` | `session.close()` |
| Portability | Jakarta Persistence standard | Hibernate-specific API |

From a business perspective, both must respect the same atomicity boundary. The main difference lies in the API and how the application/framework owns the transaction.

## 6. Choosing Transaction Boundaries by Use Case

A useful rule is to place the transaction at the **application service handling a complete business command**, rather than letting every repository create an independent transaction.

### Order Placement Example

```text
placeOrder(customerId, cartItems)
    -> validate customer
    -> create Order
    -> create OrderLine
    -> confirm/adjust inventory
    -> write an outbox event if needed
    -> commit
```

If `createOrder` commits on its own and `updateStock` commits in a second transaction, failure in the second operation can leave an Order without reserved inventory. Steps that must remain consistent must be placed inside the same transaction when they target **the same database and transaction manager**.

### Repositories Should Not Commit Arbitrarily

A simple repository can look like:

```java
@Repository
public class OrderRepository {

    @PersistenceContext
    private EntityManager em;

    public void persist(Order order) {
        em.persist(order);
    }

    public Order getById(Long id) {
        return em.find(Order.class, id);
    }
}
```

The application service owns the boundary:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final InventoryService inventory;

    public OrderApplicationService(
            OrderRepository orders,
            InventoryService inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void placeOrder(CreateOrderCommand command) {
        Order order = Order.from(command);
        orders.persist(order);

        inventory.reserveFor(order); // Participates in the same transaction
                                     // if sharing manager and matching propagation.
    }
}
```

The example assumes `Order.from`, `CreateOrderCommand`, and `InventoryService` are properly defined. If inventory is actually a **separate HTTP service**, it does **not** automatically join the current database transaction: you need a distributed processing or messaging pattern, not just an annotation.

### Transactions Too Short vs. Too Long

| Boundary | Risk |
| --- | --- |
| Separate transaction per repository call | Multi-step use case may partially commit |
| Transaction containing user input / slow HTTP call | Holds locks/connections long, prone to timeout, increases contention |
| Transaction covering an entire million-row batch | Huge Persistence Context and transaction log, expensive rollback |
| Transaction scoped to a concise application use case | Usually easy to express atomicity and error handling |
| Truly independent multiple steps | Can separate transactions, but valid intermediate states must be defined |

Optimal boundaries require evaluating lock duration, isolation, SQL speed, service reliability, and rollback cost. There is no universal "one transaction per controller" rule that fits every system.

## 7. Spring `@Transactional`: Framework-Managed begin/commit/rollback

In Spring, `@Transactional` is typically applied via a transaction interceptor/proxy. When calls pass through Spring's managed mechanism, the framework starts or joins a transaction before the method and commits/rolls back after the method completes according to rules.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountService {

    private final AccountRepository accounts;

    public AccountService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void changeDisplayName(Long accountId, String displayName) {
        Account account = accounts.findRequired(accountId);
        account.rename(displayName);
        // Managed entity -> Hibernate dirty checking at flush/commit.
        // Do not call EntityTransaction.begin()/commit() here.
    }
}
```

High-level flow:

```mermaid
sequenceDiagram
    participant Caller
    participant Proxy as Spring Transaction Proxy
    participant Service
    participant DB as Database
    Caller->>Proxy: changeDisplayName(...)
    Proxy->>DB: Begin / join transaction
    Proxy->>Service: Invoke method
    Service->>DB: SQL per flush/fetch
    Service-->>Proxy: Return or throw
    alt Method succeeds
        Proxy->>DB: Flush / commit
        Proxy-->>Caller: Return result
    else Error matches rollback rule
        Proxy->>DB: Rollback
        Proxy-->>Caller: Throw exception
    end
```

Details of when SQL actually runs are decided by Hibernate, JDBC, flush mode, and the transaction manager. The diagram does not depict all JTA/distributed transaction mechanics.

### Key Points to Understand

- Placing `@Transactional` **on application service methods** usually yields a clear boundary.
- Spring Data JPA repositories have their own per-method transaction behavior; however, multi-repository use cases should still have an outer wrapping transaction.
- Inside a Spring-managed transaction, never manually call `em.getTransaction().begin()`/`commit()`.
- Exceptions can appear **when the method exits and commit/flush executes**, not only at `em.persist` or `repository.save`.
- A rollback-only flag can cause commit to fail even if the method code itself does not end up throwing an exception.

### Self-Invocation May Bypass the Proxy

```java
@Service
public class ReportService {

    public void generate() {
        persistSnapshot(); // Direct call within the same object.
    }

    @Transactional
    public void persistSnapshot() {
        // ...
    }
}
```

In typical Spring proxy mechanics, `this.persistSnapshot()` bypasses the transaction proxy, so the annotation on the target method may **not take effect**. If `generate()` also lacks an active transaction, `persistSnapshot` can run without the expected transaction.

The clean fix is to have the caller invoke a bean/method through the Spring proxy, or place the transaction boundary at the actual entry-point method. Spring supports AspectJ weaving in specialized setups, so not every environment behaves identically; know which mechanism is active.

### Method Scope and Threads

Transaction context in Spring is normally bound to the executing thread. Dispatching work to `@Async` or a new thread **does not automatically propagate the current transaction to that thread**. Open a separate transaction for the async task if it accesses the database.

## 8. Spring Rollback Rules: Unchecked vs. Checked Exceptions

By default, with standard declarative transactions, Spring rolls back when a method throws:

- `RuntimeException` or a subclass.
- `Error` or a subclass.

**Checked exceptions** (classes extending `Exception` other than `RuntimeException`) usually **do not trigger rollback by default**, unless alternative rollback rules are configured.

Example:

```java
public class PaymentPolicyException extends Exception {
    public PaymentPolicyException(String message) {
        super(message);
    }
}
```

If you want rollback when this checked exception occurs:

```java
@Transactional(rollbackFor = PaymentPolicyException.class)
public void confirmOrder(Order order)
        throws PaymentPolicyException {

    // Modify some managed entities.

    if (!order.canBeConfirmed()) {
        throw new PaymentPolicyException(
            "Order is not eligible for confirmation");
    }
}
```

Configuring `rollbackFor` makes the intent explicit right at the method boundary.

### Do Not Assume All Checked Exceptions Commit

The default is a configurable policy. Spring supports `rollbackFor`, `noRollbackFor`, and application-wide transaction rule configurations, and some versions allow adjusting the default rollback policy. When business correctness depends on the outcome, verify the actual configuration instead of relying solely on exception names.

### Use `noRollbackFor` Carefully

Sometimes an exception merely signals "target status not found to return" while earlier writes must still commit. Spring allows:

```java
@Transactional(noRollbackFor = CertainBusinessNotice.class)
```

Yet this is an **intentional transaction policy**, not a trick to make errors vanish. If the exception renders previous writes inconsistent, committing is wrong. Use it only when, after the exception is thrown, the database remains in a valid business state.

## 9. Swallowing Exceptions: The Most Common Boundary Mistake

Consider this method:

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = Order.from(command);
    orderRepository.save(order);

    try {
        inventoryRepository.reserve(command.items());
    } catch (RuntimeException ex) {
        log.warn("Reserve inventory failed", ex);
    }

    // Method finishes normally.
}
```

The `reserve` failure was caught and not rethrown. To the Spring proxy, the method appears to have **succeeded** and the transaction may commit (unless already marked rollback-only or a resource fails).

Dangerous outcome: the Order was written, yet inventory was never reserved.

### Proper Handling When Full Rollback Is Required

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    Order order = Order.from(command);
    orderRepository.save(order);

    try {
        inventoryRepository.reserve(command.items());
    } catch (RuntimeException ex) {
        log.error("Cannot reserve inventory for order", ex);
        throw ex; // Let the transaction interceptor decide rollback.
    }
}
```

If you need to translate the exception into a business error:

```java
catch (RuntimeException ex) {
    throw new OrderPlacementException(
        "Unable to complete order", ex);
}
```

`OrderPlacementException` should be a `RuntimeException` to roll back by default, or be explicitly listed in `rollbackFor`.

**Never swallow an exception and return HTTP 200 "success" when the transaction did not complete intact.**

### Catching an Exception While Still Validly Committing

Not every caught exception requires a rollback. For example, an **optional** step like generating display suggestions can fail without breaking data invariants. Even then, prefer separating it outside the transaction or explicitly modeling it as an optional component with its own outcome.

What matters is the **business rule**, not the number of `try-catch` blocks.

## 10. Rollback-Only: A Transaction Marked Uncommittable

In some situations, an inner component marks the transaction **rollback-only**. The outer caller might catch the exception and keep running, but at commit time the framework detects that the transaction must roll back.

Example with two services sharing one transaction via default `REQUIRED` propagation:

```java
@Service
public class CheckoutService {

    private final InventoryService inventory;

    public CheckoutService(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void checkout() {
        try {
            inventory.reserveRequiredItems();
        } catch (RuntimeException ex) {
            // Error caught, yet the inner transaction
            // may have marked the shared transaction rollback-only.
        }

        // Method ends; commit may fail.
    }
}
```

And:

```java
@Service
public class InventoryService {

    @Transactional
    public void reserveRequiredItems() {
        throw new IllegalStateException("Out of stock");
    }
}
```

If `InventoryService` is a separate bean and the call goes through the Spring proxy, the inner interceptor may mark the shared transaction rollback-only. When `CheckoutService.checkout()` returns normally, the outer interceptor tries to commit, sees the rollback-only marker, and may throw **`UnexpectedRollbackException`**.

This is not a bug caused by `catch` "failing to catch enough." It indicates that code tried to continue/commit a transaction that is no longer allowed to commit.

### When Should You Manually Mark Rollback-Only?

In Spring, if code catches an error and wants to return a business result instead of throwing an exception, it can intentionally mark the transaction rollback-only:

```java
import org.springframework.transaction.interceptor.TransactionAspectSupport;

@Transactional
public OperationResult performOperation() {
    try {
        updateRequiredData();
        return OperationResult.success();
    } catch (BusinessFailure ex) {
        TransactionAspectSupport.currentTransactionStatus()
            .setRollbackOnly();
        return OperationResult.failed(ex.getMessage());
    }
}
```

This is a **Spring-specific API** and works only when an active transaction aspect context exists. If the method is participating in a transaction owned by an outer caller, marking rollback-only affects the entire outer transaction.

Even though this technique exists, **throwing an exception across the transaction boundary is usually simpler and clearer**. Use return-value plus rollback-only only when the API/use case explicitly requires it and caller semantics are well understood.

## 11. What Happens If an Error Occurs at `flush()` or `commit()`?

Database errors do not always surface at the statement that modifies an entity.

Example:

```java
@Transactional
public void registerUser(String email) {
    User user = new User(email);
    em.persist(user);

    // No INSERT may have been sent here yet.

    // SQL/unique constraints may be checked
    // at flush or at commit.
}
```

If two requests create the same email simultaneously on a table with a unique constraint, one transaction may fail at `flush` or `commit`.

### Error Timing

| Timing | Errors That Can Appear |
| --- | --- |
| `persist` | Invalid entity state, some generators/cascades requiring SQL |
| `flush` | Constraints, SQL syntax, lock timeout, deadlock, optimistic conflict |
| `commit` | Pending flush, deferred constraints, transaction failure |
| `rollback` | Broken connection, transaction manager error; preserve original root cause |
| `close` | Rare resource cleanup errors, requiring appropriate logging |

Never conclude "`save()` did not throw, so the data is definitely saved" while the transaction has not ended.

### Why Can Commit Fail Outside Business `try` Blocks?

In Spring, the proxy executes commit **after the `@Transactional` method returns**. A `try-catch` wrapping the entire method body will not catch errors coming from the commit performed afterward by the interceptor.

```java
@Transactional
public void createUser(String email) {
    try {
        em.persist(new User(email));
    } catch (RuntimeException ex) {
        // Does not cover commit errors occurring after the method returns.
    }
}
```

The layer calling outside the transaction boundary (controller, message handler, job coordinator) receives exceptions from the proxy when commit fails. That is the proper place to map errors into API responses, log, and decide retries—**do not assume all persistence errors can be caught inside the method**.

### Does Proactive `flush` Help Detect Errors Early?

Yes. In a use case needing constraint detection before proceeding to another step, you can do:

```java
em.persist(user);
em.flush();
```

However:

- `flush` does not commit.
- Deferred constraints may still be checked only at commit.
- An SQL error during flush usually renders the transaction unfit to continue; rollback is required.
- Early flushing adds overhead and may extend lock duration, so do not call it everywhere out of habit.

## 12. After a Persistence Error: Roll Back and Discard the Broken Context

This is a critical safety rule with Hibernate: **after an exception causes a persistence operation to fail, do not continue using the Session/EntityManager as if the transaction were still healthy**.

Conceptually wrong example:

```java
try {
    em.persist(duplicateUser);
    em.flush(); // Violates unique constraint.
} catch (PersistenceException ex) {
    log.warn("Duplicate ignored", ex);
}

em.persist(anotherUser); // Dangerous: transaction/context may be broken.
```

Some databases, such as PostgreSQL, move the transaction into a failed state after an SQL error and require rollback before running most subsequent SQL. Even if another database permits further statements, the Hibernate Persistence Context may still contain unreliable state/action queues.

**Correct pattern on serious failure:** roll back, close/discard the broken context, and open a new transaction at the orchestration layer if retrying.

```text
DB constraint error
    -> preserve error details
    -> roll back transaction
    -> do not reuse broken Session to keep trying
    -> create a new unit of work if needed
```

### Rollback Is Not Required to Handle Every Business Branch

If before writing you check a condition such as "quantity = 0" and decide not to perform the operation, you can return a result or throw a business exception per policy without putting JDBC into an error state.

The major difference is **an error that already occurred in persistence/SQL** versus **an intentional business branch before writing**. Still, if managed entities were already modified before deciding to cancel, ensure rollback matches use-case semantics.

## 13. Closing Resources and Not Masking the Original Exception

In resource-local code, rollback itself can throw an exception. If you naively write:

```java
catch (RuntimeException ex) {
    tx.rollback(); // If this throws, the original exception is lost.
    throw ex;
}
```

then the rollback error can replace the primary error, making diagnosis harder.

Cause-preserving pattern:

```java
catch (RuntimeException original) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
    }
    throw original;
}
```

In some environments, `tx.isActive()` after a failed commit may not reliably indicate the transaction outcome. If the connection drops right at commit time, **the commit outcome may be indeterminate from the client's viewpoint**; do not confidently declare "the database definitely rolled back" or "definitely committed."

If you hit an ambiguous commit outcome, you need mechanisms to verify the result using an idempotency key/transaction identifier and reconciliation workflow rather than blind retries.

### Close Errors Can Also Mask the Primary Error

With `try-with-resources`, Java attaches close failures as suppressed exceptions when an exception was already thrown in the body. With an `EntityManager` closed manually in `finally`, if the application needs to preserve the primary error in all cases, use an explicit close helper that logs or adds suppressed exceptions per policy.

However, avoid turning every use case into deeply nested exception-handling boilerplate. When Spring manages the `EntityManager` and transaction, let the container own closing and rollback.

## 14. Money Transfer in One Transaction: Complete Domain Example

Consider the table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT chk_balance_nonnegative CHECK (balance >= 0)
);
```

Entity:

```java
import java.math.BigDecimal;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "accounts")
public class Account {

    @Id
    private Long id;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal balance;

    @Version
    private Long version;

    protected Account() {}

    public BigDecimal getBalance() {
        return balance;
    }

    public void debit(BigDecimal amount) {
        validatePositive(amount);

        if (balance.compareTo(amount) < 0) {
            throw new InsufficientFundsException(
                "Insufficient balance");
        }

        balance = balance.subtract(amount);
    }

    public void credit(BigDecimal amount) {
        validatePositive(amount);
        balance = balance.add(amount);
    }

    private static void validatePositive(BigDecimal amount) {
        Objects.requireNonNull(amount);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive");
        }
    }
}
```

Business exception:

```java
public class InsufficientFundsException
        extends RuntimeException {

    public InsufficientFundsException(String message) {
        super(message);
    }
}
```

Service:

```java
import java.math.BigDecimal;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transfer(
            Long fromAccountId,
            Long toAccountId,
            BigDecimal amount) {

        if (fromAccountId.equals(toAccountId)) {
            throw new IllegalArgumentException(
                "Cannot transfer to the same account");
        }

        Account from =
            em.find(Account.class, fromAccountId);
        Account to =
            em.find(Account.class, toAccountId);

        if (from == null || to == null) {
            throw new IllegalArgumentException(
                "Account does not exist");
        }

        from.debit(amount);
        to.credit(amount);
    }
}
```

Both managed entity modifications are flushed and committed in the same transaction. If `debit` throws `InsufficientFundsException`, the transaction rolls back by default because it is an unchecked exception.

### Why Are `@Version` or Locking Still Needed?

`@Transactional` provides atomicity for the two modifications, yet **does not automatically solve all concurrent contention**.

Two transactions can read the same balance simultaneously and compute based on stale values. `@Version` helps Hibernate detect many lost-update scenarios via optimistic locking; one transaction may have to roll back due to a version conflict.

To lock rows immediately upon reading, you can use `LockModeType.PESSIMISTIC_WRITE` per database/dialect:

```java
Account from = em.find(
    Account.class,
    fromAccountId,
    LockModeType.PESSIMISTIC_WRITE
);
```

When locking two accounts simultaneously, consider a consistent lock ordering to reduce deadlock risk. For a real payment system, additional requirements like ledger entries, idempotency, auditing, limits, and reconciliation are needed; the example solely demonstrates **transaction boundary**.

### Database Constraints Remain Important

Even though `debit` checks for a non-negative balance, `CHECK(balance >= 0)` prevents invalid data from other write paths; optimistic/pessimistic locking handles concurrency. **Transactions, validation, constraints, and locking complement one another** rather than replacing each other.

## 15. Isolation and Concurrency Anomalies Affecting Transaction Boundaries

A transaction does not execute in absolute isolation unless isolation and the database enforce it at the chosen level.

Commonly studied phenomena:

- **Dirty read:** reading uncommitted changes of another transaction.
- **Non-repeatable read:** re-reading the same row and seeing a different value because another transaction committed.
- **Phantom read:** re-running a predicate query and seeing a different set of rows because another transaction committed.
- **Lost update / Write skew:** contention that can break invariants without proper locking/versioning/constraints.

Isolation levels such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have actual behavior depending on the DBMS and its MVCC/locking mechanism. Never claim a given isolation level eliminates every anomaly on every database.

Spring example configuring isolation level:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void processCriticalOperation() {
    // ...
}
```

Higher isolation reduces anomalies but increases contention, deadlocks, or serialization failures; the system may need to **retry the entire transaction**. Do not raise isolation globally without identifying the specific anomaly being solved.

### Transaction Timeout

```java
@Transactional(timeout = 15)
public void reserveInventory() {
    // ...
}
```

Timeout is a duration limit enforced by the transaction manager/resource, and does not guarantee every API or query is aborted at exactly 15 seconds across all configurations. If an operation times out, the transaction may be marked rollback-only or throw an exception. Never try to proceed to commit after a timeout as if no error occurred.

### Read-Only Transactions

```java
@Transactional(readOnly = true)
public ProductView getProduct(Long id) {
    // ...
}
```

In Spring, `readOnly = true` is primarily a hint/optimization for the transaction manager and Hibernate flush behavior, **not an authorization mechanism or an absolute guarantee forbidding writes across all databases**. If a use case updates data, declare an appropriate read-write boundary.

## 16. Propagation: Which Transaction to Join?

Spring supports propagation modes. The default is normally `Propagation.REQUIRED`: if the caller already has a transaction, the method joins it; if not, it creates a new one.

| Propagation | Primary Meaning | Notes |
| --- | --- | --- |
| `REQUIRED` | Join existing transaction, or create one if none exists | Fits most application services |
| `REQUIRES_NEW` | Suspend current transaction and run in an independent transaction | Independent commit/rollback; needs extra connection/resource |
| `SUPPORTS` | Use transaction if present; execute non-transactionally otherwise | Unsuitable for writes needing guaranteed atomicity |
| `MANDATORY` | Require caller to already have an active transaction | Fails if none exists |
| `NOT_SUPPORTED` | Run outside a transaction, suspending any active transaction | Useful for steps not needing a transaction |
| `NEVER` | Error if a transaction is currently active | Used only for special policies |
| `NESTED` | Use a savepoint inside the existing transaction if manager supports it | Not equivalent to an independent transaction |

### `REQUIRES_NEW` Does Not Roll Back with the Parent

Suppose an outer service creates an `Order` and an inner service writes an audit record using `REQUIRES_NEW`. The audit transaction can commit successfully, and afterward the `Order` transaction rolls back. In that case, the audit record still exists because it was written independently by design.

This may be desired when logging failed attempts, yet can corrupt data consistency if you assumed all steps remained atomic. Always ask:

> Should the child step's data be allowed to persist if the parent step rolls back?

If the answer is **no**, `REQUIRES_NEW` is likely inappropriate.

### `NESTED` and Savepoints

`NESTED` propagation can use a savepoint to roll back a subsection inside the current transaction if supported by the transaction manager. It does **not** create an independent commit that survives an outer rollback.

Savepoint support depends on JDBC, the transaction manager, and JPA/Hibernate integration; do not assume every `JpaTransactionManager`/JTA setup supports nested transactions identically.

### Self-Invocation Also Affects Propagation

If a `@Transactional(REQUIRES_NEW)` method is called directly from another method in the same instance via `this.method()`, the call can bypass the proxy and **fail to create a new transaction** as expected. Place that step in a separate Spring bean or use programmatic transaction APIs explicitly when needed.

## 17. Errors to Retry vs. Errors Not to Retry

Not every database exception is suitable for retrying.

### May Be Retried Under Certain Conditions

- Deadlock victim or serialization failure.
- Lock acquisition timeout, when policy permits.
- Transient connection failure when it is **known** the previous transaction did not commit, or idempotency handles ambiguous outcomes.
- Optimistic locking conflict, if the use case can load fresh state and recompute validly per business logic.

### Normally Should Not Be Retried As-Is

- Unique constraint violation due to a user entering a duplicate code.
- Non-existent foreign key/reference.
- Data violating CHECK/NOT NULL constraints.
- Timing-independent business validation failures.
- Broken SQL syntax/mappings.
- Unresolved datasource configuration or access permission errors.

| Error | Usually Appropriate Handling |
| --- | --- |
| `OptimisticLockException` | Roll back, reload fresh state, reconcile or bounded retry |
| Deadlock / serialization failure | Roll back and retry **the entire unit of work** with backoff if safe |
| Duplicate key | Return business error or handle idempotency/lookup per rules |
| Timeout | Roll back and inspect load/locking causes; bounded retry possible |
| Data mapping bug | Fix code/migration; do not retry repeatedly |
| Ambiguous commit outcome | Verify transaction identifier/idempotency; avoid duplicate effects |

### Why Must Retries Use a New Transaction?

When a transaction rolls back due to a database error, the current Persistence Context may no longer be valid to continue. Each retry attempt must create **a clean transaction/Persistence Context** and typically re-read data before recomputing.

Do not write:

```java
@Transactional
public void retryInsideSameTransaction() {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            performDatabaseWork();
            return;
        } catch (RuntimeException ex) {
            // Wrong idea: reusing a transaction that may already be rollback-only.
        }
    }
}
```

Instead, place the retry loop **outside** the transactional method so each attempt invokes a method through the transaction proxy or `TransactionTemplate` to start a fresh transaction.

### Retry Architecture Pattern

```text
RetryCoordinator (does not hold a transaction across attempts)
    -> attempt 1: Transaction A -> rollback
    -> backoff
    -> attempt 2: Transaction B -> commit
```

Retries must not duplicate external side effects. If an email was sent or a payment gateway called in attempt 1 before DB rollback, attempt 2 could execute it twice. Use idempotency or an outbox at the appropriate step.

## 18. Idempotency When Receiving Duplicate Requests

In HTTP/message-queue systems, a request can be resent due to client timeout or at-least-once message delivery.

Example:

```text
POST /orders
Idempotency-Key: req-0088
```

If the server committed the Order but the response was lost in transit, a client retry must not create **a second Order**.

One approach is storing an idempotency key with a unique constraint inside the same database transaction:

```sql
CREATE TABLE order_requests (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    order_id BIGINT,
    status VARCHAR(30) NOT NULL
);
```

Inside the transaction, the service must coordinate checking/inserting the request record and the order using a concurrency-safe protocol. The unique constraint protects against two requests with the same key running concurrently; upon conflict, read the previous request's result or wait/reconcile per policy.

**Do not treat `SELECT then INSERT if absent` as sufficient idempotency protection** under concurrent transactions. Database constraints and conflict handling are essential.

### Failure After Commit Before Client Receives Response

This is an important scenario:

```text
Server: commit succeeded
Network: response lost
Client: assumes request failed, retries
```

Rollback can no longer help because the transaction already committed. Only an idempotency policy and checking recorded results can prevent creating duplicates.

## 19. Database Transactions Do Not Cover HTTP, Email, or Message Brokers

A common architectural mistake:

```java
@Transactional
public void payInvoice(Long invoiceId) {
    Invoice invoice = invoices.getRequired(invoiceId);

    invoice.markPaid();
    emailSender.sendPaymentConfirmation(invoice);
}
```

If the email succeeds but the database transaction commit fails, the user receives a "payment confirmed" email even though the DB status never committed. If sending the email fails and code swallows the error, the transaction may commit while the user is never notified.

**Datasource `@Transactional` does not automatically roll back emails, HTTP calls, or messages already sent to other systems**.

### Approach 1: Perform Side Effects After Commit

Spring provides transaction callbacks, such as `@TransactionalEventListener(phase = AFTER_COMMIT)`:

```java
public record InvoicePaidEvent(Long invoiceId) {}

@Service
public class InvoicePaymentService {

    private final ApplicationEventPublisher events;

    public InvoicePaymentService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void markPaid(Invoice invoice) {
        invoice.markPaid();
        events.publishEvent(new InvoicePaidEvent(invoice.getId()));
    }
}

@Component
public class InvoiceEmailListener {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onPaid(InvoicePaidEvent event) {
        // Send notification after DB transaction has committed.
    }
}
```

This is a conceptual example assuming Spring imports and valid managed entity state. It avoids sending before commit, **yet still risks losing the event** if the process crashes right after commit and before the listener finishes. If email delivery fails after commit, the DB transaction has already succeeded and cannot be rolled back by the listener.

### Approach 2: Transactional Outbox

To exchange events more reliably, write an **outbox record in the same transaction** as the business update:

```text
Transaction:
    UPDATE invoices SET status='PAID'
    INSERT INTO outbox_events (...)
    COMMIT

Independent worker:
    read committed outbox
    -> publish event / call external service
    -> mark processed
```

Because the invoice and outbox share the same database transaction, they commit or roll back together. The worker can retry publishing; consumers must handle duplicates via idempotency, since outbox normally provides **at-least-once delivery**, not automatic end-to-end exactly-once.

This does not make HTTP/email part of the database transaction; it transforms the problem into a reliable retryable workflow.

## 20. Handling Rollback for Business Errors vs. System Errors

Two categories of errors must be distinguished:

### Business Errors

For example, insufficient stock, invalid transfer limit, closed order. If an invariant is violated, the service must halt the transaction per policy and return a clear result to the caller.

```java
@Transactional
public void reserve(Long productId, int quantity) {
    Product product = productRepository.getRequired(productId);

    if (quantity <= 0) {
        throw new InvalidQuantityException(quantity);
    }

    if (!product.canReserve(quantity)) {
        throw new OutOfStockException(productId);
    }

    product.reserve(quantity);
}
```

These illustrative business exceptions must have clear rollback rules if the transaction has already made changes. Do not assume Spring rolls back a business exception by default if it is a checked exception.

### Technical Errors

For example, lost DB connection, deadlock, incorrect SQL mapping, unexpected constraint violation. These errors usually require rollback, logging/monitoring, and handling at the application boundary.

Do not return raw stack traces or SQL containing private data in HTTP responses. Map them to controlled error codes with correlation IDs for observability.

### Where Should Errors Be Logged?

An error often traverses multiple layers:

```text
Repository -> Service -> Transaction Proxy -> Controller Advice
```

If every layer logs the full stack trace, the system produces duplicate log noise. A manageable approach is:

- Repositories propagate exceptions per policy without swallowing them.
- Services add business context only when genuinely helpful.
- The transaction boundary decides rollback.
- The outermost boundary logs/records metrics and returns an appropriate external response.

Still, logging policy is an organizational choice; what matters most is **preserving the root cause and never turning failure into fake success**.

## 21. Do Read Operations Need a Transaction?

Depending on requirements and environment, JPA may allow certain reads without a resource-local transaction. However, in systems with lazy associations, multi-query consistency, and transaction-scoped persistence contexts, reading inside a transaction can provide clearer semantics.

Example:

```java
@Transactional(readOnly = true)
public OrderDetailsView getDetails(Long orderId) {
    Order order = orders.getRequired(orderId);
    return OrderDetailsView.from(order);
}
```

Benefits can include:

- A consistent boundary for reading and navigating needed associations.
- Predictable Persistence Context lifecycle.
- Enabling read-only hints/optimizations supported by Spring/Hibernate.
- Building DTOs before the transaction/session ends, avoiding unexpected lazy loading in the web layer.

However, `readOnly = true` does not guarantee a consistent snapshot across multiple SELECTs under `READ COMMITTED`; that depends on isolation/DB behavior. If multiple reads must observe the same point in time, design the transaction and isolation accordingly.

## 22. Hibernate Flush Mode and SQL Execution Timing

Hibernate has flush modes; JPA defines `FlushModeType.AUTO` and `FlushModeType.COMMIT`.

`AUTO` allows the provider to flush when needed to maintain consistent query/transaction semantics; `COMMIT` concentrates synchronization near commit, and the effect of pending changes on queries before commit is not guaranteed in the same way.

Example:

```java
Order order = em.find(Order.class, orderId);
order.changeStatus(OrderStatus.CONFIRMED);

// SQL may execute at query time or at commit,
// depending on flush mode and query type.
List<Order> confirmed = em.createQuery(
    "select o from Order o where o.status = :status",
    Order.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.getResultList();
```

Do not infer from "no SQL UPDATE appeared in logs right after the setter" that the transaction has no changes. Hibernate may hold pending dirty state in L1.

### Flush Can Write Multiple Entities Together

`em.flush()` does not necessarily flush only the entity passed to `persist`. It can synchronize **all pending changes in the Persistence Context**. If you need to detect a unique conflict on one entity while the context holds many other pending modifications, note that `flush` may trigger SQL for those other changes too.

### Clear After Error Does Not Replace Rollback

If flush throws an exception, `em.clear()` does not fix the failed transaction. Roll back and process a fresh unit of work.

## 23. Nested Workflows and Large Transactions

A use case may consist of multiple independent steps:

```text
Import:
    1. Read file
    2. Normalize data
    3. Save in batches of 500 records
    4. Generate summary report
```

Not every step belongs in one long-lived database transaction.

- Reading the file and normalizing data can run **outside any transaction**.
- Each 500-record batch can use its own transaction if the business accepts some batches committing before a later batch fails.
- If **all-or-nothing for the whole file** is required, splitting into separate committing batches does not meet that requirement; consider staging tables, pre-validation, or controlled atomic swap strategies.
- The summary report should only be marked complete once all relevant transactions are known to have committed.

Never choose boundaries for coding convenience if doing so violates business invariants.

### Single-Transaction Batch with Periodic Clear

```java
@Transactional
public void importBatch(List<Product> products) {
    for (int i = 0; i < products.size(); i++) {
        em.persist(products.get(i));

        if ((i + 1) % 100 == 0) {
            em.flush();
            em.clear();
        }
    }
    em.flush();
}
```

This remains **a single transaction** if the method runs under one transaction proxy without separate nested transactions. If an error at the end forces a rollback, earlier flushed-but-uncommitted INSERTs also roll back in the DB. `clear()` only releases managed entities; it does not confirm data.

## 24. Managing Transactions Across Multiple Data Sources

A local transaction typically controls **one datasource/connection resource** via a specific transaction manager. If a service accesses two independent databases:

```text
Database A: UPDATE orders
Database B: UPDATE balances
```

then a `@Transactional` bound to datasource A **does not automatically ensure** database B joins the same atomic transaction. Options include:

- A JTA/XA transaction manager suitable for participating resources, with its operational trade-offs.
- Saga design with explicit states and compensation.
- Outbox, asynchronous workflows, and idempotency.
- Reorganizing data so changes requiring atomicity reside in the same transactional source.

**Compensation is not the same as database rollback.** Issuing a refund after a failed downstream step does not have the same semantics as rolling back uncommitted SQL; it is a new business action that can itself fail and must be tracked.

If an application defines multiple Spring transaction managers, explicitly specify which transaction manager `@Transactional` should use; never assume every repository in the project automatically shares one coordinator.

## 25. Handling Errors at the HTTP/Controller Layer

Service transactions should focus on protecting database invariants. Controllers usually translate outcomes and exceptions into responses.

Example:

```java
@RestController
@RequestMapping("/transfers")
public class TransferController {

    private final TransferService transfers;

    public TransferController(TransferService transfers) {
        this.transfers = transfers;
    }

    @PostMapping
    public ResponseEntity<Void> transfer(
            @RequestBody TransferRequest request) {

        transfers.transfer(
            request.fromId(),
            request.toId(),
            request.amount()
        );

        return ResponseEntity.noContent().build();
    }
}
```

Request/DTO classes are assumed valid. If `transfers.transfer(...)` is called through the Spring proxy and commits successfully, only then does the controller return a success response. If commit fails or the use case throws, the exception propagates to the error handler.

Handler example:

```java
@RestControllerAdvice
public class ApiErrorHandler {

    @ExceptionHandler(InsufficientFundsException.class)
    public ResponseEntity<ErrorBody> insufficientFunds(
            InsufficientFundsException ex) {

        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ErrorBody("INSUFFICIENT_FUNDS"));
    }
}
```

This snippet is illustrative; DTO names, error structures, and HTTP status codes should match your API contract.

Pattern to avoid:

```java
@PostMapping("/transfers")
@Transactional
public ResponseEntity<?> transfer(...) {
    // Calling network APIs, parsing large payloads, sending emails, and SQL
    // all inside one controller-level transaction.
}
```

A controller transaction might work mechanically, but placing transaction boundaries at the application service makes them more reusable, testable, and shorter-lived.

## 26. Why Transactions Should Not Be Opened in the View Layer

Rendering a web page, serializing JSON, querying other APIs, or streaming responses can take seconds. Leaving a database transaction open across that process can:

- Occupy connections in the pool for too long.
- Hold locks/snapshots longer than necessary.
- Increase timeout or deadlock likelihood.
- Make error/commit boundaries hard to predict.
- Cause issues when lazy loading triggers outside the service layer that prepared the data.

A solid design performs database work inside an application service transaction, constructs complete DTOs, and closes the transaction before returning the response.

Some streaming/batch pipelines require specialized transaction boundaries; in those cases, explicitly design lifecycle and resource ownership instead of defaulting to "one transaction for the entire request."

## 27. Common Misconceptions

### "Calling `save` Means Committed"

False. `save`/`persist` is normally just one step inside a transaction. In Spring, commit occurs after the service method returns.

### "`flush` Is Equivalent to Commit"

False. Flush synchronizes pending SQL; the transaction can still roll back.

### "Rollback Restores Java Objects to Their Initial State"

Not automatically. Database rollback cancels uncommitted DB writes, but Java objects may still retain mutated fields, generated IDs, or snapshots in a Persistence Context that is no longer valid. After rollback, do not reuse broken session state as if it had been restored.

### "Catching and Logging an Exception Still Rolls Back Automatically"

Not always. In Spring, if an exception is caught and the method returns normally, the transaction can commit unless already rollback-only or another rule applies.

### "Checked Exceptions Always Roll Back"

Not under common Spring default rollback rules. You need `rollbackFor` or matching policy configuration.

### "A `@Transactional` Method Always Runs in a Transaction Even When Called Internally"

Not in Spring proxy-based mode when the call bypasses the proxy. Account for self-invocation and configuration.

### "`REQUIRES_NEW` Rolls Back with the Parent Transaction"

No. It runs in an independent transaction that can commit even if the outer transaction rolls back.

### "A DB Transaction Can Roll Back Emails or HTTP Calls"

No. Use after-commit hooks, outbox, sagas, or idempotency depending on requirements.

### "Retrying a Failed SQL Statement Inside the Same Transaction Is Enough"

No, especially after an error marks the transaction rollback-only or aborts the DB transaction. Retries must start a fresh unit of work when appropriate.

### "`@Transactional` Automatically Prevents Lost Updates"

No. Versioning, locking, isolation, and constraints must be chosen based on the invariant.

## 28. Failure Scenarios and Boundary Choices

| Scenario | Boundary / Strategy |
| --- | --- |
| Create `Order` + `OrderLine` in same database | One transaction for the entire use case |
| Debit/credit accounts in same DB | One transaction; include locking/versioning and audit as required |
| Insufficient stock before writing | Throw business error or intentional rollback result |
| Unique constraint error on flush | Roll back; fresh context; return conflict or handle idempotency |
| Commit timeout or dropped connection | Do not guess outcome; check state using key/reconciliation |
| Send confirmation email | After commit or via outbox; do not treat email as DB rollbackable |
| Deadlock while processing order | Roll back, bounded idempotent retry of the entire use case |
| Read-only report | Read-only transaction per consistency/fetch plan |
| Very large batch | Choose per-batch or whole-job atomicity; flush/clear is not commit |
| Two independent databases | JTA/XA if truly warranted, or saga/outbox |
| Child service catches error while caller wants rollback | Re-throw or intentionally mark rollback-only |
| Must log failure even when business rolls back | Consider independent transaction or out-of-DB log channel, knowing semantics |

### Identifying Boundaries Through Questions

Before adding `@Transactional`, ask:

1. **If one step fails, which other steps must be cancelled?**
2. **Do those steps belong to the same transactional resource?**
3. **Who owns the transaction: manual code, Spring, or a JTA container?**
4. **Which exceptions truly mean the use case failed?**
5. **Are there external effects requiring idempotency/outbox?**
6. **Are there slow/network-waiting operations that would hold locks too long?**
7. **If commit fails or its outcome is uncertain, what will the caller do?**

Answering these questions is usually more valuable than memorizing annotation names.

## 29. Side-by-Side Comparison: Incorrect vs. Correct Code

### Incorrect: Two Separate Transactions for an Atomic Operation

```java
public void placeOrder(...) {
    orderService.createAndCommit(...); // Transaction 1.
    inventoryService.reserveAndCommit(...); // Transaction 2.
}
```

If `reserve` fails, the `Order` has already committed. There is no simple rollback for transaction 1.

**Correct if sharing one DB and requiring atomicity:**

```java
@Transactional
public void placeOrder(...) {
    orderRepository.persist(...);
    inventoryRepository.reserve(...);
}
```

Both repositories must actually participate in the same transaction manager/transaction.

### Incorrect: Catching an Error and Returning Success

```java
@Transactional
public void placeOrder(...) {
    try {
        saveOrderAndStock();
    } catch (RuntimeException ex) {
        log.error("Failed", ex);
    }
}
```

**Correct when the use case cannot complete:**

```java
@Transactional
public void placeOrder(...) {
    try {
        saveOrderAndStock();
    } catch (RuntimeException ex) {
        log.error("Failed to place order", ex);
        throw ex;
    }
}
```

Or let the exception propagate directly without catching just to log if an outer layer already logs properly.

### Incorrect: Persistence Operations After SQL Failure

```java
@Transactional
public void importRecord(...) {
    try {
        em.persist(record);
        em.flush();
    } catch (PersistenceException ex) {
        em.clear();
        em.persist(otherRecord); // Does not fix a broken transaction.
    }
}
```

**Architecturally correct:** end the unit of work with rollback; let the caller orchestrate a fresh transaction if continuing with other records is allowed.

### Incorrect: Sending Email Before Commit Expecting Rollback to Undo It

```java
@Transactional
public void approve(...) {
    record.approve();
    email.sendApproved(...);
}
```

**Better:** emit an event after commit, or write an outbox record in the same transaction when high reliability is needed.

## 30. Self-Check Questions

**Question 1.** Why is calling `em.persist(entity)` not enough to say the record is committed?

**Answer:** Because `persist` pertains to the entity lifecycle/persistence context. SQL may not have executed yet, or may have executed while the transaction remains uncommitted; rollback can still cancel it.

**Question 2.** How do `flush` and `commit` differ?

**Answer:** Flush sends pending changes to the DB within the transaction; commit confirms the transaction. Flush does not guarantee data is durable or un-rollbackable.

**Question 3.** In resource-local JPA, where should `commit()` be placed?

**Answer:** Inside the `try` block covering the whole unit of work so errors during commit are handled, paired with `catch` rolling back while active and `finally` closing the application-owned `EntityManager`.

**Question 4.** A `@Transactional` method catches a `RuntimeException` and exits normally. Will the transaction definitely roll back?

**Answer:** No. It may commit if it was not marked rollback-only and no other rule/exception applies. To roll back, throw an appropriate exception or intentionally mark rollback-only.

**Question 5.** Why do checked exceptions require special attention?

**Answer:** Spring defaults to rolling back on unchecked exceptions and `Error`, not automatically on every checked exception. Use `rollbackFor` per business needs or configure a matching policy.

**Question 6.** What does `UnexpectedRollbackException` usually indicate?

**Answer:** An outer transaction attempted to commit, yet the transaction had already been marked rollback-only, often due to a prior error at a participating inner boundary.

**Question 7.** A unique constraint error is thrown during `flush`. Should you `clear` and continue calling `persist` in the same transaction?

**Answer:** No. The transaction or persistence context may no longer be in a valid state. Roll back and open a fresh context/transaction for the next attempt when appropriate.

**Question 8.** Does `@Transactional(propagation = REQUIRES_NEW)` commit independently of the outer transaction?

**Answer:** Yes, when applied through the proper transaction infrastructure. It can commit even if the outer transaction later rolls back.

**Question 9.** When a `@Transactional` method calls another `@Transactional` method in the same class via `this.method()`, does the inner annotation always apply?

**Answer:** Not in standard Spring proxy-based configuration because self-invocation bypasses the proxy.

**Question 10.** If the DB commits an Order but sending the email fails, can the Order be rolled back using the same transaction?

**Answer:** No, not after commit. You need an observable send/retry workflow, typically using after-commit or outbox.

**Question 11.** Why should deadlock retries open a new transaction?

**Answer:** The error may have left the current transaction rollback-only or the DB transaction failed. The retry needs fresh state and a fresh snapshot to recompute business logic rather than continuing inside a broken context.

**Question 12.** Does `@Transactional` automatically prevent lost updates?

**Answer:** No. Isolation, optimistic `@Version`, pessimistic locking, or atomic SQL and constraints must be selected per invariant.

**Question 13.** If the client misses the response after the server commits, what should be done to avoid duplicate orders?

**Answer:** Use an idempotency key and a database constraint/lookup flow to check the previous request's result; do not retry blindly.

**Question 14.** Where should errors from `commit()` be handled in Spring?

**Answer:** The transaction interceptor can throw after the service method returns. Callers/boundaries outside the Spring proxy must handle them according to API/worker policy.

**Question 15.** Does `clear()` roll back already-flushed SQL?

**Answer:** No. `clear()` detaches entities from the Persistence Context; rollback belongs to the transaction manager/database.

## 31. Key Takeaways When Implementing Hibernate Transactions

- **Scope transactions to a consistent business use case**, not per SQL statement or arbitrarily per repository method.
- **Distinguish ownership:** resource-local JPA/native Hibernate requires explicit begin/commit/rollback/close when application-owned; Spring/JTA normally manages them for you.
- **Both commit and flush can throw errors.** Place commit inside proper error handling and never equate `save` with committed.
- **Do not swallow errors that cause a use case to fail.** Spring has rollback rules; checked exceptions and self-invocation must be handled deliberately.
- **After a serious persistence exception, roll back and end the unit of work.** Never reuse a broken transaction/session to continue writing.
- **Database rollback does not restore all Java objects and does not undo external side effects.** Use transaction boundaries, outbox, idempotency, or sagas per architecture.
- **`REQUIRES_NEW` is not atomic with the parent transaction**, and `NESTED` is not an independent commit.
- **Concurrency does not disappear just by adding a transaction.** Use `@Version`, locking, isolation, constraints, and bounded retries fitted to the problem.
- **Keep transactions short, properly scoped, and observable**, avoiding network waits or user input while holding DB resources.
- **A success result should only be announced once the required transaction is known to have committed**; if the outcome is ambiguous, reconcile instead of assuming.

A sound transaction boundary is where **a business decision is completely protected by the ability to commit or roll back**. In Hibernate, calling `begin`, `commit`, and `rollback` properly is only step one; good design also defines who owns the transaction, which exceptions fail it, what state remains valid after failure, and how external effects are handled. When those decisions align, persistence code is both easier to maintain and immune to half-completed data states that are notoriously hard to repair.
