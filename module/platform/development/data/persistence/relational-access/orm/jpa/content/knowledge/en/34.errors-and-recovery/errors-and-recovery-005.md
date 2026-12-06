# Identifying Missing Active Transaction Errors in JPA

When working with **Jakarta Persistence (JPA)**, some operations on `EntityManager` only read data or describe queries, whereas others **must execute within an active transaction**. If the application invokes an operation in the second group when transaction prerequisites are not met, JPA can throw:

~~~text
jakarta.persistence.TransactionRequiredException:
    no transaction is in progress
~~~

Or another message depending on the provider:

~~~text
TransactionRequiredException:
    Executing an update/delete query
~~~

Easily reproducible example:

~~~java
EntityManager em = emf.createEntityManager();
try {
    em.createQuery(
        "UPDATE Product p " +
        "SET p.active = false WHERE p.id = :id")
      .setParameter("id", 10L)
      .executeUpdate(); // Missing transaction.
} finally {
    em.close();
}
~~~

If the persistence unit uses **RESOURCE_LOCAL**, the fix is to wrap the operation in a transaction with `begin()` and `commit()`/`rollback()`. If the application uses **Spring/JTA**, the transaction must be created and managed by the transaction manager or container; never insert `em.getTransaction().begin()` on a JTA-managed `EntityManager`. Additionally, in JTA, a transaction can be active while an **unsynchronized persistence context has not yet joined** that transaction.

**Goal of this article:** accurately identify operations requiring a transaction, read the exception and cause chain, distinguish transactions from persistence contexts, determine who opens/commits/rolls back the transaction, and fix transaction boundary errors at the root rather than catching and blindly retrying.

## 1. Three Questions to Answer When This Error Occurs

Investigate in order:

1. **Which JPA operation threw the error?** `flush()`, `executeUpdate()`, `lock()`, `find()` with a lock mode, or a lifecycle method?
2. **Is there an appropriate active transaction?** Is the running transaction owned by `EntityTransaction`, JTA, or a Spring transaction manager?
3. **Is the EntityManager actually participating in that transaction?** Especially when there are multiple EntityManagerFactories, multiple transaction managers, or `SynchronizationType.UNSYNCHRONIZED`.

~~~text
Operation requires transaction
              |
              v
       Transaction exists?
         /        \
       No         Yes
        |           |
        v           v
  Fix boundary  EntityManager joined?
                   /         \
                 No          Yes
                  |           |
                  v           v
             Fix wiring/   Read cause chain,
             join/manager  inspect other errors
~~~

Do not merely spot a `@Transactional` annotation and assume a transaction exists. What matters is whether the interceptor/manager **actually executed along that exact call path**.

## 2. What Is TransactionRequiredException?

JPA defines the exception:

~~~java
import jakarta.persistence.TransactionRequiredException;
~~~

This is an unchecked exception used when a method **requires a transaction** yet no suitable transaction exists to execute the operation. Provider messages may vary:

~~~text
no transaction is in progress
transaction is required
Executing an update/delete query
Unable to flush without an active transaction
EntityManager is not joined to a transaction
~~~

Do not match exact exception message strings to decide whether to retry or begin a transaction. Examine the **exception class**, **cause chain**, and **operation being executed**.

### Why Does the Same Error Have Multiple Messages?

Implementations such as Hibernate ORM and EclipseLink phrase messages and stack traces differently. Spring may also translate the exception into a class under `org.springframework.dao.DataAccessException` and place the JPA exception as `cause`. Class names and contracts are more stable than log wording.

### When Must You Find the Root Cause?

If you encounter:

~~~text
org.springframework.dao.InvalidDataAccessApiUsageException
  caused by jakarta.persistence.TransactionRequiredException
~~~

then the root cause can be a missing JPA transaction even though the top-level exception carries a Spring name.

If you encounter `RollbackException` whose cause is a unique constraint violation, that is **not a missing transaction error** simply because it happened at commit.

## 3. How Does a Transaction Differ from EntityManager?

`EntityManager` is the object managing the persistence context and data access APIs:

~~~java
EntityManager em = emf.createEntityManager();
~~~

Creating an EntityManager **does not prove** a transaction is active.

~~~text
EntityManager:
  Identity map / first-level cache
  Managed entities
  Dirty checking
  Query APIs
  Flush / lifecycle operations

Transaction:
  BEGIN
  Unit of work
  COMMIT or ROLLBACK
~~~

A persistence context can have a shorter, equal, or longer lifespan than a transaction depending on transaction-scoped/extended context and framework rules. An open EntityManager does not mean a database transaction is still open either.

### A Transaction Is Not the Same as a JDBC Connection

Connecting to the database successfully does not mean JPA statements are enlisted in an appropriate transaction. JDBC auto-commit, JTA enlistment, and JPA flush synchronization are distinct mechanisms.

## 4. Table of Operations Commonly Requiring a Transaction

| JPA Operation | Requirement | Notes |
| --- | --- | --- |
| `em.flush()` | Suitable active transaction | Synchronizes pending context changes to DB |
| `Query.executeUpdate()` for JPQL UPDATE/DELETE | Yes | Bulk DML requires a transaction |
| Native SQL UPDATE/DELETE via `executeUpdate()` | Yes | Native queries do not bypass the requirement |
| `em.lock(entity, mode)` with mode other than NONE | Yes | Locking belongs to a transaction |
| `em.find(..., PESSIMISTIC_WRITE)` | Yes | Pessimistic locks require a transaction |
| `em.find(..., OPTIMISTIC)` | Yes per lock-mode contract | Lock modes other than NONE require a transaction |
| `em.refresh(entity, lockMode)` | Yes with locking; context scope also matters | Does not replace a transaction |
| `em.getLockMode(entity)` | Requires a transaction per JPA API contract | Not a plain Java getter |
| `persist()/merge()/remove()/refresh()` | Requires transaction context in transaction-scoped persistence contexts | Extended contexts have separate deferral rules |
| `em.find(Entity.class, id)` without lock | Not necessarily | Reading does not prove an active transaction |
| JPQL SELECT with `getResultList()` | Not necessarily | Read consistency must still be designed |
| `em.createQuery()` | Not solely to create the query object | DML requirement surfaces at execution |
| `emf.getMetamodel()` | No transaction needed to inspect metadata | Does not query business rows |

**Never infer from a successful SELECT that subsequent UPDATE/DELETE operations already have a transaction.**

## 5. createQuery Is Not the Same as executeUpdate

A call:

~~~java
Query query = em.createQuery(
    "UPDATE Product p SET p.active = false");
~~~

merely constructs a query object.

The call:

~~~java
int affected = query.executeUpdate();
~~~

is what requests executing an SQL mutation and requires a transaction. Hence:

~~~text
createQuery() succeeds
executeUpdate() throws TransactionRequiredException
~~~

is completely consistent.

### Read Scenario

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p WHERE p.active = true",
        Product.class)
    .getResultList();
~~~

Ordinary SELECTs can operate outside a transaction under suitable JPA/provider conditions. However, if the query carries a **lock mode other than NONE**, the transaction requirement becomes critical.

## 6. Why Does flush Need a Transaction?

JPA tracks changes on managed entities:

~~~java
Product p = em.find(Product.class, productId);
p.changePrice(new BigDecimal("120000.00"));
~~~

Mutating a Java object does not commit anything. When:

~~~java
em.flush();
~~~

is called, the provider may emit SQL:

~~~sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

Flush pushes pending persistent state to the database under transaction synchronization. If no active transaction exists or the context has not joined as required, the operation can throw `TransactionRequiredException`.

### Flush Differs from Commit

~~~text
tx.begin()
  em.flush()  -> SQL is sent within the transaction
  tx.commit() -> Changes are confirmed
~~~

A successful flush does not mean committed. If rollback happens after flush, changes belonging to the transaction roll back per database semantics.

### Do Not Use flush as a Pure Validator

If you only need to validate a Java object against Bean Validation constraints, use `jakarta.validation.Validator` or appropriate domain rules. `flush()` is a persistence synchronization operation, not a harmless out-of-transaction object check.

## 7. executeUpdate with JPQL UPDATE

Example missing a transaction:

~~~java
int updated = em.createQuery(
        "UPDATE Product p SET p.active = false " +
        "WHERE p.id = :id")
    .setParameter("id", productId)
    .executeUpdate();
~~~

On a resource-local EntityManager where `begin()` was not called, this is a classic transaction-required failure.

### Correct Resource-Local Usage

~~~java
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    int updated = em.createQuery(
            "UPDATE Product p SET p.active = false " +
            "WHERE p.id = :id")
        .setParameter("id", productId)
        .executeUpdate();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

### Another Issue: Bulk UPDATE

JPQL bulk UPDATEs can bypass per-entity dirty checking, callbacks, and optimistic version handling, leaving existing managed entities stale. An active transaction only satisfies the **execution precondition**; it does not automatically ensure caching/concurrency correctness.

## 8. executeUpdate with DELETE and Native SQL

JPQL DELETE:

~~~java
em.createQuery(
    "DELETE FROM ExpiredToken t WHERE t.expiresAt < :now")
  .setParameter("now", Instant.now())
  .executeUpdate();
~~~

Native DML:

~~~java
em.createNativeQuery(
    "DELETE FROM expired_tokens WHERE expires_at < ?")
  .setParameter(1, Timestamp.from(Instant.now()))
  .executeUpdate();
~~~

Both mutate data via the JPA Query API and **require an appropriate transaction**.

### Why Doesn't Switching to Native SQL Fix the Error?

Because the transaction requirement here is tied to **executing a DML operation through JPA**, not merely JPQL syntax.

### Is JDBC Auto-Commit the Same?

No. JDBC connection auto-commit has separate semantics; invoking JDBC directly outside the transaction manager can produce independent commits, breaking atomicity for use cases combining JPA and JDBC.

## 9. Locking and Transactions

Pessimistic locks require a transaction to hold the lock long enough for check-then-act:

~~~java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Never assume the provider will implicitly start a transaction to hold `PESSIMISTIC_WRITE`.

### Common Lock Modes

~~~java
LockModeType.NONE
LockModeType.OPTIMISTIC
LockModeType.OPTIMISTIC_FORCE_INCREMENT
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
LockModeType.PESSIMISTIC_FORCE_INCREMENT
~~~

Lock modes other than `NONE` carry transaction requirements on locking methods.

### Correct Execution

~~~java
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    Product product = em.find(
        Product.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (product == null) {
        throw new IllegalArgumentException(
            "Product does not exist");
    }

    product.changePrice(nextPrice);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

**Having a transaction does not guarantee lock acquisition succeeds.** Deadlocks, timeouts, or database failures can still throw other exceptions.

## 10. Distinguishing Lock Errors from Missing Transaction Errors

| Error | Primary meaning |
| --- | --- |
| `TransactionRequiredException` | Missing transaction/context suitable for the operation |
| `LockTimeoutException` | Failed to acquire lock within limit, per operation semantics |
| `PessimisticLockException` | Pessimistic locking error with corresponding transaction consequences |
| `OptimisticLockException` | Stale version or optimistic concurrency conflict |

If a transaction is already open and `OptimisticLockException` still occurs, adding another `@Transactional` will not cure it. Roll back, reload state, and revalidate invariants when retrying safely.

If `LockTimeoutException` occurs, inspect lock contention, timeouts, lock ordering, and DB isolation. It does not mean a transaction is missing.

## 11. `find()` Without a Lock Can Run Outside a Transaction

~~~java
Product p = em.find(Product.class, 10L);
~~~

JPA permits certain read-only operations without an active transaction depending on persistence context type and environment. However:

- The entity may be detached once the context ends.
- Lazy associations may remain uninitialized.
- Multiple SELECTs are not automatically grouped into a consistent snapshot.
- Success does not mean a write transaction has started.

### Mistake

~~~java
Product p = em.find(Product.class, id);
// find worked, so em.flush() must work too.
em.flush();
~~~

The two operations have **different transaction prerequisites**. For a read-then-write business flow, wrap the entire use case in the right boundary.

## 12. Persist, Merge, Remove, and Refresh: Consider Context Scope

Lifecycle operations:

~~~java
em.persist(newEntity);
em.merge(detachedEntity);
em.remove(managedEntity);
em.refresh(managedEntity);
~~~

In a **transaction-scoped persistence context**, JPA requires an appropriate transaction context for these lifecycle operations. Still, do not claim that every environment throws an exception immediately at that exact method call.

### Extended Persistence Context

With an **extended context**, certain lifecycle changes such as persist/merge/remove can be accepted and **queued in the context** until it joins an appropriate transaction.

This does not mean:

~~~text
persist() outside transaction -> row committed
~~~

or:

~~~text
remove() outside transaction -> SQL DELETE completed
~~~

### Reasoning Rule

Always ask **what type of context it is**, **whether a transaction is active/joined**, and **when SQL/commit actually runs**. Never treat a method returning without error as proof that data was written.

## 13. Transaction-Scoped vs. Extended Persistence Contexts

Diagram:

~~~text
Transaction-scoped:
  TX_A -> persistence context bound to TX_A
  Commit/rollback -> context follows container lifecycle

Extended:
  Persistence context spans multiple TX boundaries
      |
      +-- TX_A join -> synchronizes
      +-- outside TX -> some changes may wait
      +-- TX_B join -> synchronizes next
~~~

In a suitable Jakarta EE/JTA environment supporting extended contexts:

~~~java
@PersistenceContext(
    type = PersistenceContextType.EXTENDED
)
private EntityManager em;
~~~

### Should You Switch to EXTENDED to Avoid TransactionRequiredException?

No. `flush()`, bulk DML, and locking still carry transaction requirements. Extended contexts introduce more complex memory, concurrency, and lifecycle semantics; use them only when a conversational workflow genuinely requires them.

## 14. RESOURCE_LOCAL: Who Owns the Transaction?

In Java SE / resource-local:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
~~~

The application starts and finishes the transaction:

~~~java
tx.begin();
// work
tx.commit();
~~~

On error:

~~~java
if (tx.isActive()) {
    tx.rollback();
}
~~~

### Complete Template

~~~java
public Long saveProduct(
        EntityManagerFactory emf,
        Product product) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();
        em.persist(product);
        em.flush();

        Long id = product.getId();
        tx.commit();
        return id;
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
~~~

`Product.getId()` and Product mappings must be defined on the entity. An ID can be assigned before commit depending on the generation strategy; having an ID **does not** prove data committed.

## 15. Checking Whether a Resource-Local Transaction Is Active

~~~java
EntityTransaction tx = em.getTransaction();

if (!tx.isActive()) {
    throw new IllegalStateException(
        "This operation requires an active transaction");
}
~~~

`EntityTransaction.isActive()` is the proper check for the **resource-local transaction** model.

### Do Not Auto-Begin in Every Repository Method

Design flaw:

~~~java
if (!tx.isActive()) {
    tx.begin();
}
// execute DML
tx.commit();
~~~

If multiple repository methods belonging to one use case must commit together, this helper produces separate commits and breaks atomicity.

### Better Approach

~~~text
Application service:
    begin()
      repository A
      repository B
      domain validation
      flush
    commit()/rollback()
~~~

One owner controls the transaction boundary; helpers do not try to "rescue" transactions with piecemeal begin/commit calls.

## 16. JTA: Do Not Call `em.getTransaction().begin()`

In a JTA-managed persistence unit, the **JTA transaction manager/container** owns the transaction:

~~~java
@PersistenceContext
private EntityManager em;
~~~

Calling:

~~~java
em.getTransaction().begin();
~~~

is not a valid way to drive a JTA EntityManager as if it were resource-local. It can throw `IllegalStateException` or another API error.

### Jakarta Transactions Service

~~~java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class ProductApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameProduct(
            long productId,
            String name) {

        Product p = em.find(
            Product.class, productId);

        if (p == null) {
            throw new IllegalArgumentException(
                "Product does not exist");
        }
        p.rename(name);
    }
}
~~~

This illustrates a component managed by Jakarta EE/CDI/container with an appropriate transaction interceptor; `rename` is a domain method required on a real `Product`.

### Annotations Do Not Run When Manually Instantiating with `new`

If you call `new ProductApplicationService()` outside the container, there is no reason to expect dependency injection or transaction interceptors to apply.

## 17. JTA UserTransaction: Bean-Managed Case

In an environment allowing BMT:

~~~java
@Resource
private UserTransaction userTransaction;

public void runWork() throws Exception {
    userTransaction.begin();
    try {
        // JTA-managed operations
        userTransaction.commit();
    } catch (Exception ex) {
        try {
            userTransaction.rollback();
        } catch (Exception rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
        throw ex;
    }
}
~~~

Do not insert `UserTransaction.begin()` into a CMT/Spring-managed transactional method without understanding container transaction ownership. Doing so can corrupt transaction ownership or trigger other exceptions.

### RESOURCE_LOCAL or JTA?

| Aspect | RESOURCE_LOCAL | JTA |
| --- | --- | --- |
| Typical control API | `EntityTransaction` | Container/JTA manager |
| `em.getTransaction().begin()` | Appropriate | Inappropriate |
| Resource enlistment | Resource-local | JTA-coordinated |
| Container integration | Can run standalone | Container/framework required |
| Common mistake | Forgetting begin | Broken interceptor/wiring/join |

## 18. An Active Transaction Does Not Mean the Persistence Context Joined

In JTA, you can have:

~~~text
JTA transaction: ACTIVE
       |
       +-- EM-A SYNCHRONIZED -> joined
       |
       +-- EM-B UNSYNCHRONIZED -> not yet joined
~~~

A transaction existing in the transaction manager does not mean every EntityManager on the thread automatically participates.

### Checking Joined State

~~~java
boolean joined = em.isJoinedToTransaction();
~~~

`isJoinedToTransaction()` is helpful when diagnosing JTA synchronization. It is not an arbitrary replacement for resource-local `EntityTransaction.isActive()` across every architecture.

### Principle

If a transaction is active yet `flush()` still fails, check **the right EM instance**, **the right EMF**, **synchronization mode**, and **join state**.

## 19. SynchronizationType.UNSYNCHRONIZED

JPA provides:

~~~java
SynchronizationType.SYNCHRONIZED
SynchronizationType.UNSYNCHRONIZED
~~~

In a suitable JTA-managed environment:

~~~java
@PersistenceContext(
    synchronization =
        SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

An unsynchronized context does not automatically join a JTA transaction the way a synchronized context normally does. To synchronize within an active JTA transaction:

~~~java
em.joinTransaction();
~~~

### `joinTransaction()` Does Not Create a Transaction

If no active JTA transaction exists, `joinTransaction()` does not start a new one; the operation can throw an error.

### When to Use UNSYNCHRONIZED?

When a workflow needs to maintain entity state while **explicitly choosing when to join a transaction**. This is an advanced technique, unnecessary for most standard CRUD operations.

## 20. Spring: Transaction Boundaries at the Service Layer

In Spring, the common pattern:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changePrice(
            long id,
            BigDecimal nextPrice) {

        Product p = em.find(Product.class, id);
        if (p == null) {
            throw new IllegalArgumentException(
                "Product does not exist");
        }

        p.changePrice(nextPrice);
    }

    @Transactional
    public int deactivateAll() {
        return em.createQuery(
            "UPDATE Product p SET p.active = false")
          .executeUpdate();
    }
}
~~~

This example assumes `Product` has `active` and the corresponding getters/domain methods.

### Why Not Call `em.getTransaction()` Yourself?

Spring's transaction manager owns begin/commit/rollback, and the EntityManager is bound to the transaction. Calling `em.getTransaction().begin()` on a transaction-managed EntityManager can be invalid.

### When Does Commit Happen?

If the Spring proxy starts a new transaction for the method, the interceptor normally commits after the method body finishes. If the method joins a caller's transaction, the **caller/outer boundary** is where commit occurs.

## 21. @Transactional Can Have Wrong Import or Wrong Runtime Setup

Two annotations:

~~~java
org.springframework.transaction.annotation.Transactional
~~~

and:

~~~java
jakarta.transaction.Transactional
~~~

belong to two different APIs. Frameworks may support handling both in some configurations, yet **never assume every container/Spring version handles the non-native annotation automatically**.

### What to Check

- Is the method inside a container-managed bean?
- Is there a transaction interceptor/proxy?
- Is the annotation supported/enabled by the framework?
- Is the transaction manager bound to the right persistence unit?
- Does the call path pass through the interceptor?

An annotation is purely metadata if no runtime mechanism processes it.

## 22. Spring Self-Invocation Bug

Example:

~~~java
@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    public void handleRequest(long id) {
        deactivate(id); // Same-bean call via this.
    }

    @Transactional
    public void deactivate(long id) {
        em.createQuery(
            "UPDATE Product p SET p.active = false " +
            "WHERE p.id = :id")
          .setParameter("id", id)
          .executeUpdate();
    }
}
~~~

With **Spring proxy-based transactions**, calling `this.deactivate(id)` bypasses the proxy for the inner method. If `handleRequest()` has no transaction, DML can trigger `TransactionRequiredException`.

~~~text
HTTP -> Spring proxy -> handleRequest()
                             |
                             v
                        this.deactivate()
                             |
                             v
                     Bypasses tx advice
                             |
                             v
                         executeUpdate()
~~~

### Fix 1: Put the Transaction at the Entrypoint

~~~java
@Transactional
public void handleRequest(long id) {
    deactivate(id);
}
~~~

Provided `handleRequest()` is invoked by an external caller through the proxy.

### Fix 2: Extract a Separate Bean

Place `deactivate()` in another Spring-managed service and inject that service so the call passes through a transactional proxy.

### Do Not Generalize to AspectJ Weaving

Spring offers transaction advice modes other than proxy-based; self-invocation semantics can differ when weaving is used. Verify your project's actual mechanism.

## 23. Private Methods, Final Methods, and `new Service()`

A private helper:

~~~java
@Transactional
private void updateDatabase() {
    // ...
}
~~~

is not a reliable transaction entrypoint in Spring proxy-based AOP. Visibility/`final` limitations also depend on proxy type and version.

Similarly:

~~~java
ProductService service = new ProductService();
service.deactivate(10L);
~~~

bypasses the Spring container, receiving no transaction interceptor or dependency injection as a managed bean.

### Recommended Design

Place transactions on framework-managed service methods invoked from outside the bean through a proxy. Internal private helpers simply execute logic inside the already-open transaction.

## 24. Propagation.REQUIRED

In Spring:

~~~java
@Transactional(
    propagation = Propagation.REQUIRED
)
public void update(...) {
    // ...
}
~~~

`REQUIRED` joins an existing transaction if appropriate, or creates a new one when none exists.

This is usually the right propagation for application services that write to the database.

### Does Not Fix Everything Automatically

If the method bypasses the Spring proxy or selects the wrong transaction manager, the `REQUIRED` annotation may not take effect as intended.

## 25. Propagation.MANDATORY

~~~java
@Transactional(
    propagation = Propagation.MANDATORY
)
public void reserveInventory(...) {
    // ...
}
~~~

`MANDATORY` requires the caller to already have a transaction. When none exists, Spring's transaction infrastructure may throw a propagation-requirement exception, **not necessarily JPA's `TransactionRequiredException` class**.

### When Is It Useful?

A helper that must participate in `OrderService`'s unit of work:

~~~text
OrderService @Transactional
    |
    +-- InventoryService MANDATORY
    +-- LedgerService MANDATORY
    |
    +-- shared commit/rollback
~~~

With `MANDATORY`, a caller that forgot a transaction fails fast instead of the helper committing independently.

## 26. SUPPORTS, NOT_SUPPORTED, and NEVER

### SUPPORTS

`SUPPORTS` joins a transaction if one exists, yet **can run non-transactionally** if the caller opened none.

Thus, a method that always calls `executeUpdate()` must not use `SUPPORTS` simply because the name sounds like "supports transactions."

### NOT_SUPPORTED

`NOT_SUPPORTED` executes without a transaction and can suspend an active one. It is unsuitable for methods required to run JPA bulk DML or `flush()`.

### NEVER

`NEVER` rejects invocations when a transaction is active. It is unsuitable for operations requiring a transaction.

### Conclusion

Choose propagation based on **actual contract**:

- Needs a transaction and creates one if absent: `REQUIRED`.
- Requires caller to have already created one: `MANDATORY`.
- Does not require a transaction for certain read operations: consider `SUPPORTS`.

## 27. REQUIRES_NEW Can Hide the Error While Breaking Atomicity

~~~java
@Transactional(
    propagation = Propagation.REQUIRES_NEW
)
public void decrementStock(...) {
    // ...
}
~~~

`REQUIRES_NEW` creates an independent transaction. It should not be a knee-jerk reflex to eliminate `TransactionRequiredException`.

Dangerous example:

~~~text
Order transaction:
   INSERT Order (uncommitted)
   |
   +-- Inventory REQUIRES_NEW
         UPDATE Stock
         COMMIT
   |
   Order transaction ROLLBACK
~~~

Stock was decremented while the Order does not exist, breaking atomicity when both writes belong together.

### When Is It Reasonable?

When business logic **deliberately** needs an independent transaction, such as an audit record with its own policy. That decision must account for side effects, consistency, and retries.

### NESTED

`Propagation.NESTED` relies on savepoint/transaction-manager support; it is not portable JPA nested transactions across every provider or JTA environment. Do not use it casually as a quick fix.

## 28. `readOnly=true` Does Not Mean Missing Transaction

~~~java
@Transactional(readOnly = true)
public ProductView getProduct(long id) {
    Product p = em.find(Product.class, id);
    return ProductView.from(p);
}
~~~

A read-only transaction can still be active. The `readOnly` attribute is a hint/semantic handled by Spring/DB/provider according to configuration; **it is not a security mechanism** and does not guarantee all writes are blocked identically.

### When DML Fails Inside a `readOnly` Method

Inspect the exact exception:

- Missing transaction due to broken proxy/boundary?
- Database rejecting writes inside a read-only transaction?
- Flush mode preventing change synchronization?
- EntityManager not joined?

Do not conclude all such failures are `TransactionRequiredException`.

## 29. `@Async` and `CompletableFuture`: Lost Transaction Context

Example:

~~~java
@Transactional
public void startBatch() {
    CompletableFuture.runAsync(
        () -> repository.bulkDeactivate()
    );
}
~~~

Spring's thread-bound transaction context normally **does not automatically propagate to worker threads**.

~~~text
Request thread: transaction ACTIVE
       |
       +-- submit async task
                |
                v
        Worker thread:
        Does not auto-inherit request transaction
                |
                v
          executeUpdate() -> failure
~~~

### Right Approach

Have the worker invoke a **Spring-managed transactional service** on the worker thread itself:

~~~java
@Service
public class BatchWriter {

    @Transactional
    public void bulkDeactivate() {
        // JPA DML in a transaction owned by the worker.
    }
}
~~~

Do not pass an EntityManager instance from the request thread to a worker because EntityManager is not thread-safe as a shared mutable singleton.

## 30. `@Scheduled` Jobs

Example:

~~~java
@Scheduled(cron = "0 0 2 * * *")
public void cleanupJob() {
    tokenRepository.deleteExpiredTokens();
}
~~~

If the call path lacks a transaction, `DELETE ... executeUpdate()` can throw an error.

### Clear Design

~~~java
@Scheduled(cron = "0 0 2 * * *")
public void cleanupJob() {
    cleanupService.deleteExpired();
}
~~~

And in a Spring-managed service:

~~~java
@Transactional
public int deleteExpired() {
    return em.createQuery(
        "DELETE FROM ExpiredToken t " +
        "WHERE t.expiresAt < :now")
      .setParameter("now", Instant.now())
      .executeUpdate();
}
~~~

Scheduled callbacks do not implicitly carry a transaction just because they run inside a Spring application.

## 31. Event Listeners and Transaction Phases

An event listener may be invoked:

- Inside the caller's transaction synchronously.
- Asynchronously on another thread.
- After commit.
- Without any transaction.

In Spring:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void onCreated(OrderCreated event) {
    // ...
}
~~~

**AFTER_COMMIT is not a new transaction.** After the main transaction commits, resources may still exist during cleanup, yet there is no fresh commit for arbitrary writes.

If the handler genuinely needs to write to the DB after commit, design a new boundary through a managed service using `REQUIRES_NEW` where appropriate, or use a transactional outbox/consumer.

### Do Not Trigger Business Side Effects from JPA Lifecycle Callbacks

A JPA `@PostPersist` or `@PostLoad` is not a guaranteed after-commit event. Sending emails, payments, or network requests there can cause external side effects even when the transaction rolls back.

## 32. Open EntityManager in View Does Not Keep a Write Transaction Open

In some Spring web applications, OSIV keeps the persistence context open through view/JSON serialization.

~~~text
Service @Transactional
    |
    +-- commit finished
    |
Controller/View:
    EntityManager still open via OSIV
    Yet write transaction has ended
~~~

A subsequent `em.flush()` from the view/serializer does not become valid merely because the EntityManager is still open.

### Proper Layer Responsibilities

Keep writes inside transactional services before building responses. Use DTOs and explicit fetch plans rather than letting serializers trigger writes or pull lazy associations across use-case boundaries.

## 33. Wrong Transaction Manager with Multiple Datasources

Application has:

~~~text
EntityManagerFactory A -> Database A
EntityManagerFactory B -> Database B
TransactionManager A
TransactionManager B
~~~

Method:

~~~java
@Transactional("transactionManagerA")
public void updateDatabaseB() {
    entityManagerB.createQuery(
        "UPDATE Product ...")
      .executeUpdate();
}
~~~

Spring can report **a** transaction is active, yet EntityManager B is not enlisted in B's proper transaction.

### Symptoms

- One repository works while another reports no transaction.
- Project has multiple `PlatformTransactionManager` beans.
- `@PersistenceContext(unitName=...)` or repository config points to the wrong EMF.
- Transaction logs show resource binding for the other datasource.

### Fix

Select the matching manager/EMF/datasource; if multiple resources must coordinate atomically, use JTA/XA or an appropriate distributed workflow design. Do not scatter unqualified `@Transactional` annotations hoping the framework guesses right.

## 34. Manually Creating an EntityManager Inside a Spring-Managed Service

Risky example:

~~~java
@Transactional
public void update() {
    EntityManager local =
        emf.createEntityManager();
    try {
        local.createQuery(
            "UPDATE Product p SET p.active = false")
          .executeUpdate();
    } finally {
        local.close();
    }
}
~~~

In a Spring application using transaction-bound EntityManagers, a manually created instance may **not automatically join the context/transaction** the way an injected EntityManager does.

### Preferred Approach

~~~java
@PersistenceContext
private EntityManager em;
~~~

used inside a transactional service. If deliberately managing an EntityManager manually, verify transaction type, context synchronization, and lifecycle properly—do not assume `@Transactional` on the method auto-joins every manually created EntityManager.

## 35. Spring Data `@Modifying` Does Not Guarantee a Transaction on Its Own

A repository:

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Modifying
    @Query(
        "UPDATE Product p SET p.active = false " +
        "WHERE p.id = :id")
    int deactivate(@Param("id") Long id);
}
~~~

`@Modifying` marks a data-mutating query; **it does not guarantee every call path has an appropriate transaction**.

### Common Usage

~~~java
@Transactional
public void deactivate(long productId) {
    repository.deactivate(productId);
}
~~~

The service places a transaction around the use case. If you annotate repository methods instead, understand Spring Data's transactional defaults and the need for multiple repository calls to commit together.

### Modifying Queries Can Make the Context Stale

After a bulk UPDATE, managed `Product` instances already in the persistence context may not reflect DB state. `@Modifying` offers flush/clear options, yet those do not replace a transaction and must account for pending changes.

## 36. `@Lock` on a Spring Data SELECT

Example:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("SELECT p FROM Product p WHERE p.id = :id")
Optional<Product> lockById(@Param("id") Long id);
~~~

Although the JPQL is a SELECT, the operation requests a **pessimistic lock**, so transaction requirements apply.

### Correct:

~~~java
@Transactional
public void reserve(long id) {
    Product product =
        repository.lockById(id).orElseThrow();

    // Check and modify within the same transaction.
}
~~~

Do not acquire the lock in transaction A and run the check/UPDATE in transaction B if the goal is holding the lock across the unit of work.

## 37. Spring Diagnostics: `isActualTransactionActive()`

Spring provides:

~~~java
boolean active =
    TransactionSynchronizationManager
        .isActualTransactionActive();
~~~

This is a useful diagnostic in Spring-managed code:

~~~java
log.debug("transaction active={}", active);
~~~

### Do Not Confuse with `isSynchronizationActive()`

`isSynchronizationActive()` indicates transaction synchronization management is active; it does not guarantee a physical transaction exists. When troubleshooting DML errors, check `isActualTransactionActive()` along with transaction manager/resource binding.

### Do Not Roll Your Own Flag

A Java boolean `inTransaction=true` or ad-hoc thread-local cannot substitute for the transaction manager; never use one to decide whether JPA flush is safe.

## 38. Transaction Active Yet EntityManager Not Joined

If:

~~~text
Spring/JTA transaction active = true
JPA EntityManager.isJoinedToTransaction() = false
~~~

check:

1. Is the EntityManager an unsynchronized JTA context?
2. Was `joinTransaction()` called within an active JTA transaction?
3. Was the EntityManager created by the right EMF?
4. Does the transaction manager correspond to the right persistence resource?
5. Is a custom EntityManager being managed outside the framework?
6. Did the operation run before or after suspension/completion?

### Do Not Fix by Arbitrarily Closing the EM

If the persistence context holds pending changes, closing or clearing can discard state and still won't fix a transaction manager mismatch. Fix the wiring/boundary first.

## 39. Rollback-Only Differs from No Active Transaction

A transaction can still be active while already marked **rollback-only**.

Resource-local:

~~~java
EntityTransaction tx = em.getTransaction();
if (tx.isActive() && tx.getRollbackOnly()) {
    // Cannot commit successfully as expected.
}
~~~

### Three Distinct States

~~~text
No active transaction
Active transaction, committable
Active transaction, rollback-only
~~~

If an earlier exception already marked the transaction rollback-only, `commit()` can throw `RollbackException` or Spring `UnexpectedRollbackException`. That is not an invitation to add another transaction annotation.

### How to Handle

Identify the root cause, roll back with the proper owner, and start a new transaction only when use-case or retry policy demands it.

## 40. Exceptions at Commit Have Multiple Causes

A method:

~~~java
@Transactional
public void changePrice(long id, BigDecimal price) {
    Product p = em.find(Product.class, id);
    p.changePrice(price);
}
~~~

can fail when the interceptor flushes/commits after the body returns:

- `OptimisticLockException`.
- Bean Validation violation.
- UNIQUE/FK/CHECK constraint violation.
- Deadlock/serialization failure.
- Connection/network failure.
- Rollback-only transaction.

### Distinguish

If a valid transaction is already open and the DB rejects an invalid value, slapping `@Transactional` onto the repository will not fix it.

If the error is `TransactionRequiredException` at `executeUpdate()`, check transaction activation and interception.

Where an exception is thrown **is not the sole diagnostic criterion**; inspect the cause chain and context.

## 41. Classifying Related Exceptions

| Exception | Topic to investigate |
| --- | --- |
| `jakarta.persistence.TransactionRequiredException` | Missing required transaction/join |
| `jakarta.persistence.RollbackException` | Commit failed/rollback-only |
| `jakarta.persistence.OptimisticLockException` | Version conflict |
| `jakarta.persistence.PessimisticLockException` | Pessimistic locking failure |
| `jakarta.persistence.LockTimeoutException` | Lock wait timeout |
| `jakarta.persistence.EntityNotFoundException` | Unresolvable reference |
| `jakarta.validation.ConstraintViolationException` | Bean Validation constraints |
| `jakarta.persistence.PersistenceException` | Broader provider persistence failure |
| Spring `UnexpectedRollbackException` | Tx marked rollback-only |
| Spring `DataIntegrityViolationException` | Database integrity-related failure |
| Spring `InvalidDataAccessApiUsageException` | Data access usage; may wrap a JPA cause |

### Note on Colliding Simple Names

`jakarta.validation.ConstraintViolationException` differs from Hibernate ORM's `org.hibernate.exception.ConstraintViolationException` for SQL constraints.

Do not catch by simple name and turn every error into the same HTTP 400.

## 42. Do Not Blindly Retry Missing-Transaction Errors

Wrong:

~~~text
executeUpdate() missing transaction
retry 1
retry 2
retry 3
=> still missing transaction
~~~

This is normally a **programming/configuration bug**. Retrying does not create a transaction and does not fix proxies or wiring.

### When Does Retrying Help?

Some transient failures such as deadlock victims or serialization errors can be retried, provided you have:

- A **new** transaction.
- Reloaded state and revalidated conditions.
- Idempotency for repeated requests.
- Bounded attempt counts and backoff.
- No unintended duplicate external side effects.

### Avoid Retrying Inside a Rollback-Only Context

If a transaction has already failed, do not keep calling `flush()` or `commit()` on the same context without proper rollback/lifecycle cleanup.

## 43. Anti-Pattern: Catching TransactionRequiredException and Calling Begin In-Place

~~~java
try {
    em.flush();
} catch (TransactionRequiredException ex) {
    em.getTransaction().begin();
    em.flush();
}
~~~

Why is this dangerous?

- The EM may be JTA-managed, making `getTransaction()` invalid.
- It omits prior steps executed earlier in the same use case.
- It can create a small isolated commit.
- The persistence context/operation may need clean rollback/recovery.
- It lacks revalidation and locking for the full workflow.

**Fix the boundary upfront** rather than catching the error and reconstructing a transaction at the failing line.

## 44. Overly Long Transactions Are Also a Design Flaw

If a service does:

~~~text
BEGIN
  Lock Inventory
  Call payment HTTP for 30 seconds
  Update Order
COMMIT
~~~

an active transaction is guaranteed, yet locks and database connections are held far too long.

### Architectural Direction

Separate state transitions:

~~~text
TX1:
  Create PaymentAttempt PENDING
  Commit

External API with idempotency key

TX2:
  Confirm/Reject Attempt
  Commit
~~~

Combine with transactional outbox/saga when synchronizing multiple systems. Concurrency and compensation must be designed explicitly; never split transactions arbitrarily in a way that loses consistency.

### Takeaway

Transactions must be **wide enough for atomicity**, yet should exclude user think time or long network calls whenever safer state modeling is possible.

## 45. RESOURCE_LOCAL Test: `flush` Without a Transaction

JUnit integration test:

~~~java
@Test
void flushNeedsTransaction() {
    EntityManager em = emf.createEntityManager();
    try {
        assertThrows(
            TransactionRequiredException.class,
            em::flush
        );
    } finally {
        em.close();
    }
}
~~~

Precondition: the test uses a resource-local EntityManager with no active transaction. With Spring/provider wrappers, the outermost exception may differ; assert the appropriate cause chain in that case.

### Why Not Use Mockito?

A mocked EntityManager does not execute JPA provider transaction checks, so a Mockito unit test proves nothing about real transaction integration.

## 46. Testing `executeUpdate` Outside a Transaction

~~~java
@Test
void bulkUpdateNeedsTransaction() {
    EntityManager em = emf.createEntityManager();
    try {
        assertThrows(
            TransactionRequiredException.class,
            () -> em.createQuery(
                    "UPDATE Product p SET p.active = false")
                .executeUpdate()
        );
    } finally {
        em.close();
    }
}
~~~

Assumes `Product` has a persistent `active` field and a real persistence unit has bootstrapped.

### Why Are No Matching Rows Needed?

The transaction requirement is a condition of DML execution; SQL can affect 0 rows and still be an UPDATE.

## 47. Testing the Proper Fix: DML Inside a Transaction

~~~java
@Test
void updateInsideTransaction() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();

        int changed = em.createQuery(
                "UPDATE Product p SET p.active = false")
            .executeUpdate();

        assertTrue(changed >= 0);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

A complete business test should also:

1. Persist a fixture and commit in a separate transaction.
2. Run the UPDATE in a new transaction.
3. Use a fresh EntityManager to read back database state after commit.
4. Verify the data is accurate and not masked by stale L1 cache.

## 48. Testing Pessimistic Lock Without a Transaction

~~~java
@Test
void pessimisticLockNeedsTransaction() {
    EntityManager em = emf.createEntityManager();
    try {
        assertThrows(
            TransactionRequiredException.class,
            () -> em.find(
                Product.class,
                existingProductId,
                LockModeType.PESSIMISTIC_WRITE
            )
        );
    } finally {
        em.close();
    }
}
~~~

Seed a committed Product fixture to isolate missing-transaction failure from non-existent-entity cases.

### Lock Tests Differ from Concurrency Tests

To test lock wait or deadlock, use **two independent transactions/EntityManagers** and a suitable real DBMS. This test only verifies the operation requires a transaction.

## 49. Testing Spring Proxy / Self-Invocation

Two cases:

~~~text
Case A:
  External caller -> Spring proxy -> @Transactional method

Case B:
  External caller -> non-transactional method
                  -> this.@Transactional method
~~~

With Spring proxy-based transaction management:

- Case A creates a transaction.
- Case B does not intercept the internal call automatically.

### Proper Testing

- Use a real Spring context and inject the bean from the container.
- Observe `TransactionSynchronizationManager.isActualTransactionActive()` when needed.
- Execute DML against an independent test fixture.
- Verify committed database state and exception causes.

Do not use `new Service()` or pure Mockito and claim transaction interception works.

## 50. Testing Async Thread Boundaries

Design:

~~~text
Main thread:
  @Transactional
  Submit work to executor

Worker thread:
  Check actualTransactionActive
  Execute JPA DML
~~~

The worker does not auto-inherit the main thread's transaction. Fix by running a transaction owner inside the worker thread and verifying database state after commit.

### Do Not Share EntityManagers

Each worker needs a persistence context aligned with the transaction manager lifecycle; never pass a managed EntityManager arbitrarily across thread boundaries.

## 51. Testing a JTA Unsynchronized Context

In a JTA integration environment supporting `UNSYNCHRONIZED`:

1. Create an unsynchronized persistence context.
2. Start a JTA transaction.
3. Observe `isJoinedToTransaction()`.
4. Attempt an operation requiring synchronization and record provider behavior.
5. Call `joinTransaction()`.
6. Verify joined state.
7. Flush/commit in the appropriate transaction.

The goal is proving:

~~~text
Active JTA transaction != every EM is automatically joined
~~~

Do not use a resource-local mock to stand in for full JTA synchronization semantics.

## 52. Troubleshooting by Symptom

| Symptom | Common cause | Handling direction |
| --- | --- | --- |
| `flush()` reports no transaction | Missing begin or transaction interceptor didn't run | Open tx with proper owner |
| `executeUpdate()` reports transaction required | DML outside tx | Service tx / begin |
| `createQuery()` works, `executeUpdate()` fails | Executing DML has stricter requirement | Check tx at execution time |
| `find()` works, `flush()` fails | Successful read does not prove active tx | Set tx boundary |
| `find(... PESSIMISTIC_WRITE)` fails | Lock requires tx | Open tx before find |
| `@Transactional` still fails | Self-invocation or unmanaged bean | Proxy / DI |
| Private `@Transactional` has no effect | Not a proxy-intercepted entrypoint | Public service boundary |
| `@Async` DML fails | Thread does not inherit tx | Tx inside worker |
| `@Scheduled` cleanup fails | Job lacks tx | Managed cleanup service |
| `AFTER_COMMIT` listener write fails | Main tx already finished | Separate tx / outbox |
| OSIV EntityManager open yet flush fails | Open EM != active tx | Write inside service |
| Spring reports tx active, JPA still fails | Wrong EMF/manager/unjoined context | Wiring / JTA join |
| `UNSYNCHRONIZED` flush fails | Not joined yet | `joinTransaction()` in active JTA |
| `@Modifying` UPDATE fails | `@Modifying` does not guarantee tx | `@Transactional` on service |
| Native SQL UPDATE fails | JPA `executeUpdate` still requires tx | Correct tx owner |
| Transaction rollback-only | Prior error | Rollback / root cause |
| Commit gets unique/FK exception | DB constraint, not missing tx | Fix data / business logic |
| Version conflict | Optimistic locking | Policy-based retry |
| Lock timeout | Contention | Lock strategy / timeout |
| `REQUIRES_NEW` causes data skew | Independent transaction commits | Redesign atomicity |
| `@Transactional` managerA with EMF B | Wrong resource transaction | Select matching manager |

## 53. Actionable Diagnostic Workflow

1. **Record the exception class** and cause chain.
2. **Pinpoint the exact JPA call** that failed.
3. **Verify the contract**—does the operation require a transaction?
4. **Identify the persistence unit and EntityManagerFactory**.
5. **Identify the transaction owner**: resource-local, JTA, or Spring.
6. **Check active status** via the appropriate API.
7. **Inspect Spring call paths**: self-invocation, `new` bean, private method, async, scheduled job.
8. **Inspect propagation**: `REQUIRED`, `MANDATORY`, `SUPPORTS`, `NOT_SUPPORTED`, `REQUIRES_NEW`.
9. **Check EMF/transaction manager mapping** when multiple datasources exist.
10. **Check JTA joined/synchronization state** where applicable.
11. **Check rollback-only** if the exception surfaced at commit.
12. **Fix boundaries at the use-case layer**, never patching `begin()` at the failing line.
13. **Write integration tests** for both the missing-tx path and the valid-tx path.
14. **Verify business correctness** after fixing the error: optimistic locks, FKs, uniqueness, atomicity, and side effects.

### Quick Decision Checklist

~~~text
Is it TransactionRequiredException?
    |
    +-- No: classify optimistic/lock/DB/rollback error separately.
    |
    +-- Yes:
         Is the operation flush, DML, or lock?
          |
          +-- Yes -> is a transaction active?
                       |
                       +-- No -> fix tx owner/proxy/thread/propagation
                       |
                       +-- Yes -> right EMF/manager/join state?
                                     |
                                     +-- No -> fix binding/synchronization
                                     |
                                     +-- Yes -> inspect exact provider cause
~~~

Do not ignore the root cause just because the error surfaces in a service far from the repository.

## 54. Anti-Patterns to Avoid

- **Auto begin/commit in every repository helper:** destroys atomicity of larger services.
- **Catching `TransactionRequiredException` and retrying on the same context:** structural configuration bugs do not vanish on retry.
- **Switching to native SQL/JDBC to bypass JPA transactions:** produces independent commits.
- **Putting `@Transactional` on private methods or calling internally via `this`:** proxy fails to intercept as expected.
- **Using `SUPPORTS` on a method requiring bulk DML:** can execute without a transaction.
- **Overusing `REQUIRES_NEW`:** parts of one unit of work commit independently.
- **Passing an EntityManager to an `@Async` worker:** violates lifecycle and thread safety.
- **Treating an OSIV-open EntityManager as an active write transaction:** wrong boundary assumption.
- **Treating `flush` as `commit`:** incorrect.
- **Continuing inside a rollback-only transaction:** later commit will still fail.
- **Treating every commit-time exception as a missing transaction:** misses constraint/lock/version failures.
- **Using `@Transactional(readOnly=true)` as a write security barrier:** does not replace service authorization or DB constraints.
- **Holding transactions open across long HTTP calls unnecessarily:** increases lock contention and connection usage.
- **Assuming fixing missing-transaction errors fixes concurrency:** `@Version`, locks, conditional updates, and DB invariants are still needed.

## 55. Practice Exercises

### Exercise 1 — Identification

Which standard JPA exception typically appears when a method requires a transaction yet no suitable transaction exists?

**Hint:** `TransactionRequiredException`.

### Exercise 2 — Flush

Why is `flush()` not like a pure object-validation call?

**Hint:** It synchronizes pending persistent state to the database within a transaction.

### Exercise 3 — Query

`createQuery("UPDATE ...")` succeeds while `executeUpdate()` fails. Why?

**Hint:** Constructing a query object differs from executing DML.

### Exercise 4 — Native SQL

Does a native UPDATE via `createNativeQuery(...).executeUpdate()` still require a transaction?

**Hint:** Yes.

### Exercise 5 — Read

Does a successful ordinary `em.find()` prove a transaction is active?

**Hint:** No.

### Exercise 6 — Lock

Why does `PESSIMISTIC_WRITE` require a transaction?

**Hint:** The lock must be held within a transaction while checking/updating state.

### Exercise 7 — Lock Timeout

A transaction is active, yet the DB refuses to grant the lock due to timeout. Is this a missing transaction?

**Hint:** No; distinguish `LockTimeoutException`/`PessimisticLockException`.

### Exercise 8 — RESOURCE_LOCAL

What are the three basic transaction control methods?

**Hint:** `begin()`, `commit()`, `rollback()`.

### Exercise 9 — JTA

Should you call `em.getTransaction().begin()` on a JTA-managed EntityManager?

**Hint:** No.

### Exercise 10 — Transaction Owner

A use case calls three repositories that must roll back together. Where should the transaction be placed?

**Hint:** At the application service boundary.

### Exercise 11 — Persist

An extended persistence context accepts `persist` without an active transaction. Does that mean the INSERT committed?

**Hint:** No.

### Exercise 12 — Join

A JTA transaction is active, and an `UNSYNCHRONIZED` context is not joined yet. Which method joins it?

**Hint:** `em.joinTransaction()`.

### Exercise 13 — Join vs. Begin

Does `joinTransaction()` start a new transaction?

**Hint:** No.

### Exercise 14 — Active Transaction

In resource-local mode, which API checks whether a transaction is active?

**Hint:** `em.getTransaction().isActive()`.

### Exercise 15 — Spring Diagnostics

Which Spring API checks whether an actual transaction is active?

**Hint:** `TransactionSynchronizationManager.isActualTransactionActive()`.

### Exercise 16 — Proxy

A `@Transactional` method is called via `this.method()` in the same bean. Why might no transaction start?

**Hint:** Spring proxy-based self-invocation.

### Exercise 17 — Private

Is a private method annotated with `@Transactional` in Spring proxy mode a reliable entrypoint?

**Hint:** No.

### Exercise 18 — Container

Why does instantiating a service with `new` disable `@Transactional`?

**Hint:** It bypasses the managed bean/proxy.

### Exercise 19 — REQUIRED

What does `Propagation.REQUIRED` do when no transaction exists?

**Hint:** Creates a new transaction.

### Exercise 20 — MANDATORY

Does `Propagation.MANDATORY` create a transaction when the caller lacks one?

**Hint:** No; it rejects the invocation.

### Exercise 21 — SUPPORTS

A method always performs an UPDATE yet uses `SUPPORTS`. When will it fail?

**Hint:** Whenever the caller has no active transaction.

### Exercise 22 — REQUIRES_NEW

An Inventory `REQUIRES_NEW` transaction commits, then the Order transaction rolls back. What is the problem?

**Hint:** Loss of atomicity for the overall use case.

### Exercise 23 — readOnly

Does `readOnly=true` mean "no active transaction"?

**Hint:** No.

### Exercise 24 — Async

Does a worker thread automatically inherit the request thread's transaction?

**Hint:** Never assume so; start a transaction inside the worker.

### Exercise 25 — EntityManager Thread Safety

Should one EntityManager be shared between a request thread and an async worker?

**Hint:** No.

### Exercise 26 — `@Scheduled`

A scheduled cleanup job invokes a bulk DELETE and receives `TransactionRequiredException`. What is the structural fix?

**Hint:** Delegate to a managed transactional cleanup service.

### Exercise 27 — OSIV

Does an open EntityManager during JSON serialization mean a write transaction is still active?

**Hint:** No.

### Exercise 28 — Multiple EMFs

Transaction manager A is active yet the EntityManager for DB B fails. What should you inspect?

**Hint:** EMF/manager/resource bindings.

### Exercise 29 — `@Modifying`

Does Spring Data `@Modifying` automatically guarantee a transaction?

**Hint:** No.

### Exercise 30 — Rollback-Only

Is a rollback-only transaction the same as "no active transaction"?

**Hint:** No; the transaction exists, yet it cannot commit successfully as intended.

### Exercise 31 — Optimistic Locking

Can version conflicts be cured by adding `@Transactional` to every method?

**Hint:** No.

### Exercise 32 — Retry

A missing transaction is a configuration error; does retrying 10 times help?

**Hint:** No; fix boundaries, proxies, or managers.

### Exercise 33 — Test

Does a mocked EntityManager returning success for `flush` prove real transaction integration works?

**Hint:** No; an integration test with a real JPA provider is required.

### Exercise 34 — Flush vs. Commit

`em.flush()` succeeds, then the transaction rolls back. Have the rows been committed?

**Hint:** Not committed.

### Exercise 35 — Synthesis

An `@Async` worker using a custom EntityManager calls `executeUpdate()` and gets `TransactionRequiredException`. List at least five steps to isolate the cause.

**Hint:** Operation, exact exception/cause, thread boundary, tx owner, manager/EMF, active/joined state, and integration test.

## 56. Quick Reference Table

| Topic | Key takeaway |
| --- | --- |
| Standard JPA exception when tx missing | `TransactionRequiredException` |
| Having an EntityManager means having a tx? | No |
| `find()` without lock | May read outside a tx depending on context |
| JPQL SELECT | Does not always mandate a tx |
| `flush()` | Requires an appropriate tx |
| DML `executeUpdate()` | Requires a tx |
| Native DML through JPA | Still requires a tx |
| Lock other than NONE | Requires a tx on the locking operation |
| Does flush mean committed? | No |
| RESOURCE_LOCAL | `EntityTransaction.begin/commit/rollback` |
| JTA | Container/JTA manager owns the transaction |
| `em.getTransaction().begin()` on JTA | Invalid |
| Spring | `@Transactional` at the service entrypoint |
| Self-invocation | Bypasses proxy-based interception |
| `new` service | No managed proxy |
| REQUIRED | Creates a tx if absent |
| MANDATORY | Requires caller to already have a tx |
| SUPPORTS | Can run without a tx |
| NOT_SUPPORTED | Runs non-transactionally |
| REQUIRES_NEW | Independent tx; watch atomicity |
| `readOnly` | Does not mean missing tx |
| Async | Does not auto-inherit old thread's tx |
| OSIV | Open EntityManager does not prove active tx |
| Multiple EMFs | Must select matching transaction manager |
| JTA UNSYNCHRONIZED | May need `joinTransaction()` |
| `isJoinedToTransaction` | Checks EM participation |
| Rollback-only | Tx exists yet cannot commit cleanly |
| Retry missing-tx errors | No; fix structure |
| `@Modifying` | Does not guarantee a tx on its own |
| Optimistic/lock conflicts | Different error class from missing tx |
| DB constraints | Not fixed by adding `@Transactional` |
| Integration tests | Real JPA provider + transaction manager |
| Main advice | Right owner, boundary, manager, thread, and context |

## Conclusion

**`TransactionRequiredException` signals that a JPA operation requires a transaction whose prerequisites have not been met.** Typical failure points are `flush()`, `executeUpdate()` for UPDATE/DELETE, and locking operations. A successful `find()` or SELECT does not prove an active transaction, nor does an open EntityManager mean a write transaction remains active.

To fix it properly, identify the **transaction owner**: in RESOURCE_LOCAL, the application uses `EntityTransaction`; in JTA/Spring, the container or transaction manager owns begin/commit/rollback. When `@Transactional` is present yet fails anyway, inspect **Spring proxies/self-invocation, private methods, async/scheduled threads, propagation, multiple EntityManagerFactories, and synchronization/join state**. In JTA, a transaction can be active while an `UNSYNCHRONIZED` persistence context has not joined; `joinTransaction()` does not start a new transaction.

**Never confuse missing-transaction errors with optimistic conflicts, lock timeouts, rollback-only state, or database constraint violations.** Those require different remedies. Do not insert `begin()` inside a catch block, retry infinitely, drop down to non-transactional JDBC, or apply `REQUIRES_NEW` indiscriminately in ways that shatter atomicity.

The durable structure is to **start transactions at the application service boundary**, ensure repositories and EntityManagers enlist with the right resource/transaction, roll back cleanly on failure, and verify both missing-transaction and valid-transaction paths with integration tests. Once `TransactionRequiredException` is resolved, continue checking concurrency, authorization, optimistic locking, and database constraints to guarantee **business correctness**, not merely **executable SQL**.
