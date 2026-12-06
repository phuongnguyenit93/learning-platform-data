# Joining a JTA Transaction with joinTransaction When Appropriate in JPA

In Jakarta Persistence (JPA), an existing `EntityManager` **does not imply** it has already joined the current JTA transaction. This is especially important when a persistence context is created **before a transaction starts**, or is configured as **unsynchronized with transactions** (*unsynchronized persistence context*).

The `EntityManager.joinTransaction()` method lets an application request that a **JTA entity manager** associate its persistence context with the **currently active JTA transaction**. From then on, managed changes can be synchronized to the database as part of that transaction.

This lesson explains **when to call, when not to need, and when not to call `joinTransaction()`**, along with rules regarding `SynchronizationType.SYNCHRONIZED`, `UNSYNCHRONIZED`, `isJoinedToTransaction()`, `flush()`, and `commit`. The focus is **joining a JTA transaction**, not creating a new transaction or replacing the transaction manager.

## 1. Three States That Must Not Be Equated

When writing persistence code, distinguish three questions:

1. **Is there an active JTA transaction yet?** Transactions are usually created and ended by the container or transaction manager.
2. **Does `EntityManager` have a persistence context managing entities?** The persistence context holds managed entities and pending change info.
3. **Has that persistence context joined the current JTA transaction?** This is what `joinTransaction()` and `isJoinedToTransaction()` address.

~~~text
                  JTA transaction manager
                  begin / commit / rollback
                            |
                 Current JTA transaction
                            |
              (can exist independently)
                            |
           EntityManager / persistence context
                /                      \
      Not yet joined tx             Joined tx
      -----------------             ---------
      Can hold managed data         Can flush changes
      Does not auto-sync            belonging to this tx
      with that transaction         on appropriate flush/commit
                \                      /
                 \-- joinTransaction()/
~~~

**`joinTransaction()` does not create a JTA transaction.** It only makes sense when a **transaction already exists to join**.

Misconception to avoid:

~~~java
em.joinTransaction(); // Not equivalent to begin().
em.persist(order);
em.flush();           // Not equivalent to commit().
~~~

A transaction manager must still be responsible for coordinating begin/commit/rollback of the JTA transaction.

## 2. How Does JTA Differ from RESOURCE_LOCAL?

In JPA there are two common transaction management models.

| Feature | `RESOURCE_LOCAL` | `JTA` |
| --- | --- | --- |
| Who manages the transaction? | Application via `EntityTransaction` | JTA transaction manager / container / framework |
| Typical way to start | `em.getTransaction().begin()` | `@Transactional`, EJB transaction attribute, or `UserTransaction.begin()` |
| How to commit | `em.getTransaction().commit()` | Transaction manager or `UserTransaction.commit()` |
| `joinTransaction()` | Not how resource-local is managed | Used when needing to join an active JTA transaction |
| Checking participation status? | Rely on `EntityTransaction` appropriately | `em.isJoinedToTransaction()` |
| Multi-resource coordination capability | Limited to local transaction scope | JTA can coordinate resources per system capability |

Resource-local example:

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();
    em.persist(new PurchaseOrder("PO-1001"));
    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

This is a `RESOURCE_LOCAL` flow, **not an example of using `joinTransaction()`**.

With a JTA entity manager, do not use `em.getTransaction().begin()` or `em.getTransaction().commit()` to control transactions. On a JTA entity manager, `getTransaction()` is not the appropriate transaction coordination API; using it for this purpose can cause `IllegalStateException`.

### 2.1. A JTA Entity Manager Does Not Always Need Manual Joining

When using a default **synchronized** container-managed `EntityManager` inside a container-created transaction, the provider/container normally associates the persistence context with the JTA transaction automatically. In that case, calling `joinTransaction()` manually is usually **unnecessary**.

Conversely, when using an **unsynchronized persistence context** or a **JTA application-managed entity manager created before a transaction exists**, explicit joining can be a required step.

Therefore, decide based on **persistence context type, synchronization configuration, and transaction creation/entry timing**, rather than following a habit of "JTA means always calling joinTransaction before persist."

## 3. Standard APIs: joinTransaction and isJoinedToTransaction

`EntityManager` provides:

~~~java
void joinTransaction();

boolean isJoinedToTransaction();
~~~

Example:

~~~java
if (!em.isJoinedToTransaction()) {
    em.joinTransaction();
}
~~~

This condition is meaningful only when a **JTA transaction is already active** and `em` is a suitable JTA entity manager. `isJoinedToTransaction() == false` does not mean calling `joinTransaction()` is guaranteed to succeed, because **no active transaction may exist yet**.

### 3.1. What Does joinTransaction Actually Do?

For a JTA entity manager whose persistence context has not yet joined a transaction, the call:

~~~java
em.joinTransaction();
~~~

requests that the context join the **current JTA transaction**. After joining, managed entity changes can be synchronized via `flush()` and during transaction completion, per the JPA contract and corresponding fetch/flush configuration.

Points to remember:

- Does not create a new transaction.
- Does not commit or roll back the transaction.
- Does not automatically load all lazy collections.
- Does not automatically generate `INSERT`s for objects not yet `persist`ed.
- Does not convert a detached entity into managed.
- Does not automatically fix misconfigured JPA relationships.
- May be called on an entity manager already joined to the transaction, though repeating calls is usually unnecessary.

### 3.2. What Is isJoinedToTransaction Used For?

~~~java
boolean joined = em.isJoinedToTransaction();
~~~

It answers whether the entity manager **is currently participating in the active JTA transaction**. It is not:

- A check that a transaction committed.
- A check of how many rows exist in the DB.
- A check of whether an entity is managed.
- A check of whether SQL `INSERT` has executed.
- A check that all changes have been flushed.
- A replacement for `EntityManager.contains(entity)`.

Comparison table:

| Question | Appropriate API / Mechanism |
| --- | --- |
| Has entity manager joined current JTA transaction? | `em.isJoinedToTransaction()` |
| Request JTA EM to join current transaction? | `em.joinTransaction()` |
| Is entity managed in this EM? | `em.contains(entity)` |
| Synchronize pending changes as SQL in transaction? | `em.flush()` |
| Commit or roll back JTA transaction? | JTA transaction manager / container / `UserTransaction` |
| Is a JTA transaction active? | Transaction manager / JTA context, not inferred from having an EM |
| Is a LAZY entity attribute loaded? | `PersistenceUnitUtil.isLoaded(...)` |

### 3.3. What If There Is No JTA Transaction?

If `joinTransaction()` is called when **there is no JTA transaction to join**, JPA may throw `TransactionRequiredException` per the method's contract.

~~~java
// No transaction created beforehand.
em.joinTransaction(); // Do not use this call as "begin transaction".
~~~

The proper fix is to **open a transaction via the transaction manager**, or move the call into a method/service already running inside an appropriate transaction. Do not handle it by calling `em.joinTransaction()` repeatedly until it succeeds.

## 4. SYNCHRONIZED and UNSYNCHRONIZED: The Deciding Choice

Since JPA 2.1, `SynchronizationType` distinguishes two modes of persistence context synchronization with JTA transactions.

~~~java
import jakarta.persistence.SynchronizationType;
~~~

### 4.1. SYNCHRONIZED: The Normal Case

~~~java
@PersistenceContext(
    unitName = "shopPU",
    synchronization = SynchronizationType.SYNCHRONIZED
)
private EntityManager em;
~~~

`SYNCHRONIZED` is the standard/default setting. When the persistence context attaches to an appropriate transaction, the provider/container synchronizes it with the transaction per JPA rules.

In a Jakarta EE application using container-managed transactions:

~~~java
import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class OrderService {

    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void createOrder(String code) {
        // Container provides an appropriate transaction.
        em.persist(new PurchaseOrder(code));

        // Usually unnecessary:
        // em.joinTransaction();
    }
}
~~~

Here:

- A `REQUIRED` transaction is normally opened by the container or reuses an existing one.
- The context synchronizes with the transaction under default container-managed mechanisms.
- `em.persist(...)` manages the new entity.
- When the method completes cleanly per EJB rules, the container coordinates commit.
- No `EntityTransaction.commit()` is needed inside the method.

What needs evaluating is not "have I called joinTransaction yet?", but "are the entity manager and transaction manager properly configured, and which transaction wraps the persistence operation?"

### 4.2. UNSYNCHRONIZED: Does Not Automatically Join Transactions

~~~java
@PersistenceContext(
    unitName = "shopPU",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

With `UNSYNCHRONIZED`, the persistence context does not automatically synchronize with the current JTA transaction the way a synchronized context does. The application must **explicitly request joining** the transaction when it wants the context's changes written as part of that transaction.

~~~java
em.joinTransaction();
~~~

After joining, you can call `flush` while the transaction remains valid or let the transaction lifecycle synchronize appropriately.

| Configuration | Joins JTA Transaction | When Commonly Used |
| --- | --- | --- |
| `SYNCHRONIZED` | Automatic per JPA/container rules in proper context | Standard CRUD services |
| `UNSYNCHRONIZED` | Not automatic; requires explicit `joinTransaction()` when ready to write | Multi-step state-holding flows or actively choosing sync timing |

**UNSYNCHRONIZED does not mean "the database auto-syncs on commit."** If a context has not joined the transaction, do not expect its pending changes to flush just because an external transaction commits.

## 5. Main Example: JTA UNSYNCHRONIZED and Explicit joinTransaction

Suppose a `PurchaseOrder` entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Column(name = "status", nullable = false)
    private String status = "DRAFT";

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public void confirm() {
        this.status = "CONFIRMED";
    }
}
~~~

In a Jakarta EE EJB, inject `EntityManager` in unsynchronized mode:

~~~java
package com.example.shop.application;

import com.example.shop.domain.PurchaseOrder;
import jakarta.ejb.Stateless;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.SynchronizationType;

@Stateless
public class ExplicitJoinOrderService {

    @PersistenceContext(
        unitName = "shopPU",
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public Long createOrder(String code) {
        // EJB container has started or joined a JTA transaction.
        // UNSYNCHRONIZED requires an explicit join request.
        em.joinTransaction();

        PurchaseOrder order = new PurchaseOrder(code);
        em.persist(order);

        // Optional flush: only needed if there is a reason to check SQL early.
        em.flush();

        return order.getId();
        // Container commits after method completes validly.
    }
}
~~~

Execution milestones:

1. Container starts or joins a transaction for `createOrder`.
2. The entity manager has not auto-joined due to `SynchronizationType.UNSYNCHRONIZED`.
3. `em.joinTransaction()` associates the persistence context with the active transaction.
4. `persist` puts the new entity into managed state.
5. `flush` (if called) synchronizes changes into SQL **within the transaction**, without committing.
6. When the method finishes, the container decides commit/rollback per transaction rules.

The `em.joinTransaction()` call sits **inside** a method with an active transaction. If called inside a method without a transaction, joining has no target and can throw `TransactionRequiredException`.

### 5.1. Is the Order of Join and Persist Always Fixed?

In the main example, we **join before persisting** to illustrate an easy-to-follow write flow. However, the purpose of an unsynchronized persistence context is to allow holding certain state changes **outside transaction participation** until the right moment to synchronize.

A conceptual flow could be:

~~~text
Create / manipulate managed entities in unsynchronized context
                    |
                    | Not yet auto-synced to DB
                    v
       Suitable JTA transaction active
                    |
                    | em.joinTransaction()
                    v
        Context joins the transaction
                    |
                    | em.flush() or flush at commit
                    v
           SQL inside JTA transaction
                    |
                    v
              Commit / rollback
~~~

Do not extrapolate that any write operation outside a transaction fits every kind of persistence context. Allowed operations, entity lifetimes, and context retention depend on **transaction-scoped vs extended**, synchronization type, and JPA rules. The example in the next section clarifies the extended context case.

## 6. Extended Persistence Context: Holding State Across Multiple Steps

A classic use case for explicit join is an **extended persistence context** inside a stateful session bean. An extended context can live across multiple business method calls instead of ending with one short transaction.

Suppose a user builds an order configuration draft across multiple screens and does not want to write to the database until clicking "Confirm."

~~~text
Step 1: create draft         No JTA transaction
             |
Step 2: edit details         No JTA transaction
             |
Step 3: confirm              JTA transaction starts
             |
             +-- joinTransaction()
             +-- flush
             +-- commit executed by container
~~~

### 6.1. Bean with Extended UNSYNCHRONIZED Context

~~~java
package com.example.shop.application;

import com.example.shop.domain.PurchaseOrder;
import jakarta.ejb.Stateful;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;
import jakarta.persistence.SynchronizationType;

@Stateful
public class OrderDraftConversation {

    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED,
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;

    private PurchaseOrder draft;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void startDraft(String code) {
        draft = new PurchaseOrder(code);
        em.persist(draft);
        // Keep entity in extended context; not joined to JTA tx yet.
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void confirmDraftInMemory() {
        if (draft == null) {
            throw new IllegalStateException("Draft not started");
        }
        draft.confirm();
        // Edit managed entity inside extended context.
    }

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public Long publishDraft() {
        if (draft == null) {
            throw new IllegalStateException("Draft not started");
        }

        em.joinTransaction();
        em.flush();

        return draft.getId();
        // Container commits transaction upon completion.
    }
}
~~~

This example illustrates the idea of **creating and updating state inside an extended unsynchronized context before joining**. Performing these outside a transaction fits the unsynchronized extended persistence context model, yet you must understand the limits:

- **Do not call `flush()` before the context has joined a suitable transaction.**
- Unjoined/unflushed changes **are not committed data**.
- `@GeneratedValue` and ID allocation strategies may cause ID assignment to happen at different milestones depending on generator/provider.
- Stateful beans have their own lifecycle, concurrency, and destruction rules; do not keep them alive indefinitely or share them across users.
- If the user discards the draft, you need a policy to terminate the conversation and release the context, rather than merely dropping the `draft` reference.

**Especially important:** once an extended context has joined a transaction and that transaction commits, do not assume it reverts to being unsynchronized as when freshly created. When designing multiple sequential transactions, follow context synchronization and lifecycle rules; you may need a fresh context for a new work cycle. Never treat this example as a mechanism to "freely toggle on/off" a context living across transactions.

### 6.2. When Is an Extended Context Not a Good Choice?

Having multiple UI steps does not automatically mean you must hold an `EntityManager` across requests. Drawbacks:

- A context holding many managed entities can increase memory consumption.
- Data held for a long time can become stale relative to the database.
- Users may abandon operations, leaving drafts unreleased.
- Update contention still requires optimistic locking or version checks.
- Stateless REST services and scale-out environments are usually easier to control with separate DTOs/drafts.

Many systems choose **draft DTOs + a short transaction at the final step**, or store drafts explicitly as a business status. Extended unsynchronized context is a specialized tool, not the default for every workflow.

## 7. JTA Application-Managed EntityManager Created Outside a Transaction

Container-managed entity managers are not the only ones that may need `joinTransaction()`. An `EntityManager` created via `EntityManagerFactory` for a **JTA persistence unit** can be created **when no JTA transaction exists yet**.

Example scenario:

~~~text
T0: emf.createEntityManager()      (no JTA transaction yet)
    |
T1: a service starts a JTA transaction
    |
T2: use the EntityManager created at T0
    |
    +-- joinTransaction() if context has not joined
    |
T3: persist/flush inside transaction
    |
T4: transaction manager commits
~~~

These steps are safe only when the entity manager is used in the proper scope, **not shared across threads**, and a JTA transaction is actually active at join time.

### 7.1. Creating a JTA EntityManager with SynchronizationType

In JPA 2.1+ (Jakarta Persistence 3.x), there is an overload for creating an application-managed entity manager:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.SynchronizationType;

EntityManager em = emf.createEntityManager(
    SynchronizationType.UNSYNCHRONIZED
);
~~~

This explicitly states the context does not auto-sync with JTA transactions. When a transaction is opened by the JTA manager:

~~~java
// Pseudocode for code already inside an active JTA transaction:
if (!em.isJoinedToTransaction()) {
    em.joinTransaction();
}

em.persist(new PurchaseOrder("PO-1002"));
em.flush();
~~~

This snippet does not open a transaction itself; JTA coordination code is omitted. Do not call it inside a non-transactional service thinking `joinTransaction` will start a transaction.

For an application-managed entity manager, the application is also responsible for calling `em.close()` when its lifecycle completes. Do not create one application-managed entity manager and keep it in a singleton across requests/threads to save initialization cost: `EntityManager` is not designed for concurrent use across threads.

### 7.2. Synchronized EntityManager Created Outside a Transaction

A default synchronized JTA application-managed `EntityManager` created outside a transaction is not yet bound to **a JTA transaction that did not exist yet**. Later when a transaction becomes active, `joinTransaction()` can be used to request that entity manager to join the current transaction.

What differs from a container-managed synchronized context created/used inside a transaction is **enlistment timing and mechanism**. Never rely blindly on annotations or the word "synchronized" to skip checking transaction participation for an application-managed entity manager surviving across boundaries.

## 8. Spring and Jakarta EE `@Transactional`: When Is Manual Joining Unnecessary?

### 8.1. Standard Spring Data JPA CRUD

In a Spring Boot application using JPA and a properly configured transaction manager:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final PurchaseOrderRepository repository;

    public OrderApplicationService(
            PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void create(String code) {
        repository.save(new PurchaseOrder(code));
    }
}
~~~

In everyday code like above, the transaction manager and repository/entity manager integration already handle proper transaction participation. **There is no need to add `joinTransaction()`** just because it is JPA.

Notes:

- Spring's `@Transactional` is a framework API and can work with `JpaTransactionManager` (resource-local per appropriate model) or `JtaTransactionManager` (JTA).
- You cannot infer that a `@Transactional` method uses JTA; check the actual transaction manager/persistence unit.
- `repository.save(...)` does not mean the transaction committed immediately on that line; commit usually happens when the transaction interceptor finishes the method cleanly.
- If using Spring alongside a custom JTA application-managed/unsynchronized entity manager outside normal integration, explicit joining may still be needed — decide from the real context, not habit.

### 8.2. Jakarta EE/CDI @Transactional

In Jakarta EE:

~~~java
import jakarta.inject.Inject;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

@Transactional
public class OrderFacade {

    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public void create(String code) {
        em.persist(new PurchaseOrder(code));
    }
}
~~~

Here, `@Transactional` belongs to `jakarta.transaction`, providing transaction boundaries through container mechanisms. With an injected synchronized entity manager in the standard model, the provider/container handles transaction participation.

If using:

~~~java
@PersistenceContext(
    unitName = "shopPU",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

you must actively evaluate explicit `joinTransaction()` **inside a transaction** before wanting changes synchronized. That does not mean every read-only method also needs to join, or that injecting unsynchronized requires joining right in the constructor.

### 8.3. @Transactional Does Not Guarantee a Transaction If Called the Wrong Way

With Spring using standard proxy interception, a `@Transactional` method called via `this.someMethod()` on the same instance may bypass the proxy, preventing a transaction from starting as expected.

When encountering `TransactionRequiredException` at `joinTransaction()`, check **whether a transaction is truly active**, rather than just seeing a `@Transactional` annotation in source code.

## 9. JTA Persistence Unit Configuration

A JTA persistence unit typically declares its transaction type and an appropriate JTA datasource:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopPU" transaction-type="JTA">
        <jta-data-source>
            java:comp/env/jdbc/ShopDS
        </jta-data-source>

        <class>com.example.shop.domain.PurchaseOrder</class>
    </persistence-unit>
</persistence>
~~~

This is an illustrative configuration for Jakarta Persistence 3.1 in an environment with a container-provided JTA datasource. Actual JNDI names and resource setups depend on the server.

Distinguish:

- `transaction-type="JTA"`: the persistence unit participates in JTA transaction management.
- `jta-data-source`: the connection resource capable of participating in JTA transactions per configuration.
- `@PersistenceContext` or `emf.createEntityManager(...)`: determines how entity managers/persistence contexts are created and managed.
- `SynchronizationType`: determines automatic synchronization vs requiring explicit join.
- `joinTransaction()`: operation joining the **current active transaction**; does not replace the configurations above.

If data is set up in a `RESOURCE_LOCAL` persistence unit yet code assumes it can call `joinTransaction()` instead of `EntityTransaction.begin()`, that indicates confusion between the two models. Do not fix it by sprinkling `joinTransaction()` into every repository; pick the right transaction strategy.

## 10. How Do joinTransaction, persist, flush, and commit Differ?

Here is the core diagram:

~~~text
JTA transaction manager:
    BEGIN JTA TRANSACTION
        |
        v
Persistence context (UNSYNCHRONIZED):
    [not yet joined]
        |
        | EntityManager.joinTransaction()
        v
    [joined current JTA transaction]
        |
        | EntityManager.persist(newEntity)
        v
    [entity managed, pending changes]
        |
        | EntityManager.flush()
        v
    [INSERT / UPDATE / DELETE in JTA transaction]
        |
        | JTA transaction manager COMMIT
        v
    [changes committed if successful]
~~~

Comparison table:

| Operation | Effect | Opens Transaction? | Commits? |
| --- | --- | --- | --- |
| `joinTransaction()` | Links context to active JTA transaction | No | No |
| `persist(entity)` | Puts new entity into managed state | No | No |
| `flush()` | Synchronizes pending changes to SQL | No | No |
| JTA `commit` | Completes transaction via manager/container | Transaction already opened earlier | **Yes** |
| JTA `rollback` | Discards uncommitted changes in transaction | No | No; ends with rollback |

One transaction can contain multiple JPA operations and multiple resources; `joinTransaction` only handles **the link between the persistence context and the current transaction**.

### 10.1. Once Joined, Can You Call flush?

When a JTA transaction is active and the context has joined, `em.flush()` can synchronize pending changes appropriately, e.g., to detect constraint errors early:

~~~java
em.joinTransaction();
em.persist(new PurchaseOrder("PO-1003"));
em.flush();
~~~

`flush()` does not guarantee commit will succeed: deferred constraints or later transaction errors may still exist. Nor does it create a transaction if none exists.

### 10.2. If Not Yet Joined, Can You Flush?

With an unjoined unsynchronized context, **never use `flush()` as a way to auto-join a transaction**. JPA may throw `TransactionRequiredException` if the context is not participating in a valid transaction.

~~~java
// Inside an UNSYNCHRONIZED context not yet joined:
em.flush(); // Not a substitute for em.joinTransaction().
~~~

You must have an active JTA transaction and then call explicit join before requesting a flush.

### 10.3. Does JTA Commit Auto-Flush an Unjoined Unsynchronized Context?

Do not expect it to. If a context has not joined the JTA transaction, pending changes inside it **are not automatically synchronized as part of the transaction** just because the transaction manager commits.

This is why `UNSYNCHRONIZED` matters: the application controls when the context participates in the transaction. Yet that control comes with the responsibility of calling `joinTransaction()` when business logic needs changes saved.

## 11. Notes on Querying Before Joining a Transaction

An unsynchronized persistence context can hold managed entities whose changes have not yet been sent to the DB. If executing JPQL before `joinTransaction()`, do not assume database query results reflect all pending context changes.

Example:

~~~java
// Context: extended unsynchronized context holding a draft.
em.persist(new PurchaseOrder("DRAFT-001"));

// A COUNT query at this point is not proof
// the draft has been flushed/committed.
Long count = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    Long.class
)
.setParameter("code", "DRAFT-001")
.getSingleResult();
~~~

An entity managed in the context may be retrieved by identity lookup from the context, while a `COUNT` query executes against the DB where the pending INSERT does not yet exist. If business logic requires queries to see pending changes as part of a transaction, have a proper JTA transaction, join the context, and apply consistent flush/fetch mechanisms. Never use a pre-join COUNT result as proof an order was saved.

Conversely, calling `joinTransaction()` does not automatically load all LAZY relationships or refresh every entity. Managed state and per-attribute loading state remain separate concerns.

## 12. EntityManager Joined the Transaction, Yet the Entity Is Detached

A common mistake:

~~~java
// Entity is detached because it came from another EM or old context.
PurchaseOrder detached = previouslyLoadedOrder;

em.joinTransaction();

// Does not mean detached immediately becomes managed:
boolean managed = em.contains(detached);
~~~

`joinTransaction` adjusts the **persistence context and JTA transaction**, not the lifecycle of an arbitrary detached object.

To update detached state properly:

~~~java
PurchaseOrder managed = em.merge(detached);
managed.confirm();
~~~

`merge` returns a managed instance; do not assume the old `detached` variable itself became managed. Merging may emit SQL depending on provider semantics, and version conflicts must be handled via the transaction.

### 12.1. The Persistence Context Is Not the Transaction Itself

An extended persistence context can live **across multiple transactions**. Conversely, a transaction-scoped context is usually tied to a specific transaction.

| Concept | Scope |
| --- | --- |
| Entity instance | Java object |
| Persistence context | Set of managed entities and ORM state per scope |
| EntityManager | API accessing/managing the persistence context |
| JTA transaction | Atomicity boundary of resource operations |
| `joinTransaction()` | Connects persistence context to active transaction |
| `commit` | Completes transaction in transaction manager |

Do not call `joinTransaction()` merely because a managed entity has `id != null`. An entity having an ID does not mean the database committed, much less prove the context is joined.

## 13. Join Timing and ID Allocation Timing

Key generation strategies affect whether SQL runs before or after joining a JTA transaction.

### 13.1. Sequence

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

The provider may fetch sequence values while preparing to persist the entity. An appearing ID value does not prove `INSERT` was flushed or the transaction committed.

### 13.2. Identity

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

With `IDENTITY`, the database usually assigns the ID at `INSERT`. When the entity manager is unjoined and has no transaction to write in, ID assignment may have to wait until SQL execution conditions are met. Never design unsynchronized workflows around `id` definitely existing right after `persist` for every generator.

### 13.3. Assigned ID / UUID

If the application generates a UUID upfront:

~~~java
UUID id = UUID.randomUUID();
PurchaseOrder order = new PurchaseOrder(id, "DRAFT-002");
~~~

then the entity has an identifier before joining a transaction. However, a pre-assigned ID **does not mean the record exists in the DB**. This can be a useful option for draft workflows, yet still requires proper persist/merge strategies and key collision handling.

**Rule:** `joinTransaction()` is neither "fetch ID" nor "confirm ID exists in database."

## 14. Relationship Between joinTransaction and Rollback

Suppose an unsynchronized context joins and flushes inside a JTA transaction:

~~~java
em.joinTransaction();
em.persist(new PurchaseOrder("PO-1004"));
em.flush();

// Later the transaction manager decides to ROLLBACK.
~~~

SQL that ran yet remained uncommitted can be rolled back by the database with the transaction. This shows:

- `joinTransaction` does not guarantee data is committed.
- `flush` also does not guarantee data is committed.
- `rollback` discards uncommitted transactional changes.
- Allocated sequence values may not be reclaimed.
- External side effects (emails, HTTP requests) outside the transaction do not auto-rollback.

After an error causes a transaction to become rollback-only, do not keep arbitrarily flushing on the same transaction. Let the transaction manager roll back and handle persistence context state according to the application model.

### 14.1. Extended Context After Rollback

An extended context may remain alive after a transaction rolls back, yet the state of managed entities and suitability for further use cannot be treated as though the transaction never happened. Depending on the environment, retained edits may no longer match the DB after rollback.

If the workflow must continue, define rules for refreshing/discarding drafts, handling versions, and context lifecycles. Do not assume "rollback cancelled SQL so every object in the extended context automatically reverted to pre-edit values."

## 15. Multi-Resource Transactions and JTA

One benefit of JTA is that a transaction manager can coordinate multiple participating resources according to environment capabilities. Example:

~~~text
             JTA Transaction
                  /     \
                 /       \
        Database A       Database B
          (JPA PU1)        (JPA PU2)
                 \       /
                  \     /
              Transaction manager
             commit / rollback
~~~

If you have two JTA entity managers belonging to two persistence units, they must be properly integrated with the JTA transaction manager and supported resources. `joinTransaction()` can be a required step for an entity manager that has not joined the transaction yet, **but it does not turn ordinary connections into XA resources automatically**.

JTA is also subject to conditions:

- Datasource/driver supports appropriate enlistment.
- Transaction manager and resource configurations are correct.
- Provider connects entity managers to transactions properly.
- Prepare/commit failures or heuristic outcomes are properly handled if using distributed coordination.

Therefore, do not think merely calling `joinTransaction()` on two entity managers yields an unconditionally atomic distributed transaction. It handles **persistence context transaction participation**, not replacing JTA infrastructure capabilities.

## 16. EntityManager Is Not Thread-Safe; Avoid Arbitrary Reuse

An entity manager must not be used concurrently across multiple threads. In web applications, never hold an application-managed `EntityManager` in a singleton field and call `joinTransaction()` across different requests.

Incorrect idea example:

~~~java
@ApplicationScoped
public class WrongSharedManager {

    private EntityManager sharedEm; // Never share EM across requests/threads.

    public void handleRequest() {
        sharedEm.joinTransaction();
        // ...
    }
}
~~~

Instead:

- Use container-managed `@PersistenceContext` as supported by the container, or
- Create an application-managed `EntityManager` scoped to a single operation/transaction and close it when done, or
- Use an extended context following the exact lifecycle of one conversation/session when there is a clear business reason.

Holding a reference to `EntityManagerFactory` to create multiple EMs is different: the factory is designed for reuse, whereas each `EntityManager` must be used within proper boundaries and threads.

## 17. Common Errors and Causes

| Symptom | Common Cause | Remedy |
| --- | --- | --- |
| `joinTransaction()` throws `TransactionRequiredException` | No active JTA transaction when called | Start transaction via container/transaction manager first; do not use join as begin |
| `flush()` reports no transaction | Context unjoined or no transaction exists | Check JTA active and `isJoinedToTransaction()` |
| Committed yet unsynchronized context data not written | Context did not join transaction | Explicit join at write time before flush/commit |
| Calling `getTransaction().begin()` on JTA EM | Confusing JTA with RESOURCE_LOCAL | Let JTA manager/container coordinate transaction |
| Calling join in every repository method | Misunderstanding that synchronized contexts auto-join | Call only when truly needed, especially unsynchronized/pre-tx contexts |
| `isJoinedToTransaction() == false` then join still fails | No active transaction or unsuitable context | Check transaction manager and method boundary |
| `@Transactional` present yet no transaction at runtime | Config/proxy/transaction manager not actually active | Check interception mechanism, datasource, and context |
| Detached entity still not updated after join | Join does not turn detached entity into managed | Use `find`/`merge` or redesign lifecycle |
| `persist` has ID yet row missing in DB | ID generated prior to INSERT/flush/commit | Do not treat ID as proof of commit |
| `flush` ran yet data missing afterwards | Transaction rolled back | Inspect commit outcome and rollback-only |
| Extended context holds stale data | Context lived across many transactions | Design refresh/concurrency and context lifecycle |
| SQL before join misses pending changes | Context not synchronized with transaction | Join/flush in transaction or use appropriate fetch plan |
| Using `joinTransaction` to solve N+1 | Confusing transaction enlistment with lazy loading | Design fetch joins, entity graphs, batch fetching |
| Using same EM across threads | EntityManager is not thread-safe | Scope contexts properly or use container-managed |
| Multi-DB JTA not atomic as expected | Resource/tx manager infrastructure lacks proper support | Verify XA/enlistment and distributed configuration |

## 18. Diagnosing with Ordered Questions

When hitting errors with `joinTransaction` or flush, answer these questions before tweaking annotations:

1. Is the persistence unit using `transaction-type="JTA"` or `RESOURCE_LOCAL`?
2. Is `EntityManager` container-injected or created via `EntityManagerFactory`?
3. Is the persistence context `TRANSACTION` or `EXTENDED`?
4. Is the synchronization mode `SYNCHRONIZED` or `UNSYNCHRONIZED`?
5. At the moment `joinTransaction()` is called, is a **JTA transaction truly active**?
6. What does `em.isJoinedToTransaction()` return inside that exact method/context?
7. Is the needed action **persist**, **flush**, **query**, or **commit**? Are responsibilities mixed up?
8. Did the transaction manager mark the transaction rollback-only after an earlier error?
9. Is the entity managed or detached?
10. Do SQL logs show when changes synchronize and how the transaction ends?

Decision diagram:

~~~text
                Need to write changes via JPA?
                            |
                            v
                What type is the persistence unit?
                     /              \
             RESOURCE_LOCAL          JTA
                 |                    |
                 v                    v
      EntityTransaction        JTA transaction active?
      begin / commit              /          \
                                 No          Yes
                                  |            |
                                  v            v
                         Start transaction   EM already joined?
                         via manager          /      \
                                           Yes        No
                                            |          |
                                            v          v
                                        persist/   Does context need
                                        flush      explicit join?
                                                    /          \
                                                  No          Yes
                                                   |            |
                                                   v            v
                                             Auto-join per   joinTransaction()
                                             config          |
                                                   \        /
                                                    \      /
                                                     v    v
                                                    persist/
                                                     flush
                                                       |
                                                       v
                                              JTA manager commit
~~~

Never use this diagram to "join just in case" when no transaction exists. **The transaction must exist first; joining is only the participation step when needed.**

## 19. Practice: Choosing the Right Approach

### Exercise 1. Default @PersistenceContext in EJB

~~~java
@Stateless
public class PaymentService {
    @PersistenceContext
    EntityManager em;

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void pay(Payment payment) {
        em.persist(payment);
    }
}
~~~

**Question:** Is calling `em.joinTransaction()` mandatory?

**Answer:** No, in a typical container-managed synchronized configuration. The context joins the transaction via container/JPA mechanisms. Add explicit join only with a specific reason, not as mandatory boilerplate in every service.

### Exercise 2. UNSYNCHRONIZED Inside a JTA Transaction

~~~java
@PersistenceContext(
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
EntityManager em;

@TransactionAttribute(TransactionAttributeType.REQUIRED)
public void save(String code) {
    em.persist(new PurchaseOrder(code));
    em.flush();
}
~~~

**Question:** Which operation is missing?

**Answer:** If the context has not joined yet, `em.joinTransaction()` is needed once the transaction is active, before flushing. Join can be placed before `persist` to make the write flow explicit.

### Exercise 3. Calling join Without a Transaction

~~~java
@TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
public void preview() {
    em.joinTransaction();
}
~~~

**Question:** Why can this fail?

**Answer:** `NOT_SUPPORTED` runs the method outside any JTA transaction; `joinTransaction` has no transaction to join. Do not call join here; open a transaction in the step that actually needs to write.

### Exercise 4. Checking Status

~~~java
if (!em.isJoinedToTransaction()) {
    em.joinTransaction();
}
~~~

**Question:** Is this logic always safe?

**Answer:** Not enough. `isJoinedToTransaction() == false` can happen because **no transaction is active**. You must know the transaction manager actually opened a suitable transaction before joining.

### Exercise 5. Calling flush Before Joining

An unsynchronized context holds a draft order; a service enters a transaction and calls `em.flush()` without joining.

**Answer:** Flush does not replace join. Explicitly call `joinTransaction()` while a transaction is active before flushing if you want pending changes synchronized.

### Exercise 6. A Detached Entity Before Joining

An entity was loaded in an old closed EM. A service creates a new EM, calls `joinTransaction()`, and then modifies the detached object directly.

**Answer:** Join only affects the new context. For edits to be tracked, reload the managed entity or `merge` per JPA semantics; never assume detached objects auto-attach.

### Exercise 7. Data After Rollback

After `joinTransaction` and `flush` succeed, the business method throws an exception causing JTA rollback.

**Answer:** Uncommitted SQL changes are rolled back. `joinTransaction` and `flush` do not commit, so a successful flush cannot be treated as durable persistence confirmation.

### Exercise 8. App-Managed EM Created Before Transaction

An `EntityManager` is created from `EntityManagerFactory` before a transaction starts. Later, the service enters an active JTA transaction and wants to write using this EM.

**Answer:** Check whether the EM has joined the transaction yet. If not, `joinTransaction()` is the JPA API to request joining; use the EM within its proper scope, do not share across threads, and close the application-managed EM when done.

### Exercise 9. Does Spring @Transactional Mean JTA?

**Answer:** No. Spring can use different transaction managers. `joinTransaction()` is a concern of **JTA entity managers**, not a mandatory call just because a method has `@Transactional`.

### Exercise 10. Two Persistence Units

A service uses two EMs from two JTA persistence units, calls `joinTransaction()` on both, and assumes multi-DB transactions will always be atomic.

**Answer:** Insufficient. Multi-resource coordination depends on the transaction manager, drivers, datasources, and JTA/XA configuration. `joinTransaction()` only requests joining an existing transaction.

## 20. Design Recommendations

### 20.1. When to Let the Container/Framework Manage Automatically

Most CRUD services can use:

~~~java
@Transactional
public void create(String code) {
    em.persist(new PurchaseOrder(code));
}
~~~

with an appropriate transaction manager and injected entity manager. When the context is synchronized and properly integrated, avoid adding `joinTransaction()` just to "make sure it saves."

### 20.2. When to Consider Explicit Join

- `@PersistenceContext(synchronization = UNSYNCHRONIZED)`: wanting the context to join a transaction at a specific step.
- Extended unsynchronized persistence context: holding state across steps and joining only when deciding to save.
- JTA application-managed `EntityManager`: created before a transaction and later used inside an active JTA transaction.
- Specialized workflows with multiple persistence contexts and explicit transaction boundaries requiring controlled participation per provider/JPA contracts.

### 20.3. When Not to Use joinTransaction as a Solution

- Need to open a new transaction: use the transaction manager, not join.
- Need to commit: use the JTA manager/container, not join.
- Need to synchronize SQL: use flush **after already joining a valid transaction**.
- Need to attach a detached entity: use find/merge appropriately.
- Need to load lazy associations: use fetch joins, entity graphs, or suitable queries.
- Need to fix foreign key errors: fix the object graph/mappings or business sequence.
- Using RESOURCE_LOCAL: use `EntityTransaction`, never `joinTransaction` as a substitute.

## 21. Conclusion

`joinTransaction()` can be summarized accurately in one sentence:

> **`EntityManager.joinTransaction()` requests that a JTA persistence context join an active JTA transaction; it neither starts a transaction nor commits data.**

When using a **synchronized container-managed context** in ordinary transactional services, the container/provider typically handles joining automatically. When using an **unsynchronized context** or an **application-managed JTA entity manager created outside a transaction**, explicit joining can be essential so pending changes synchronize into the right transaction.

Always keep the three responsibilities clear: **the transaction manager opens and ends the JTA transaction; the entity manager maintains the persistence context; `joinTransaction` links them when needed**. Only then should you use `persist`, dirty checking, and `flush` to synchronize data—and only consider persistence complete once the transaction commits successfully.
