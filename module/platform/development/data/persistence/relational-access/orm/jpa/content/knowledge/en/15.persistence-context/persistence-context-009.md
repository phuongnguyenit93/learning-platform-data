# Distinguishing Persistence Context Scope and Transaction Scope

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Persistence Context

In JPA applications, two concepts that are very easy to equate are **persistence context** and **transaction**. One manages **the state of entity objects in memory**, while the other determines **the boundary for confirming or canceling operations on data**.

For example, a piece of code can hold a `Customer` object in the *managed* state while **no database transaction is open**. Conversely, a transaction can end while an application-managed `EntityManager` stays open and continues retaining managed entities. In a container-managed transaction-scoped environment, the persistence context typically ends with the transaction; however, that is **one specific lifecycle configuration**, not the definition of all JPA persistence contexts.

Understanding this difference explains common phenomena:

- Why calling `em.find()` twice can return the exact **same Java object**?
- Why mutating a field on a managed entity has not changed the database yet?
- Why `flush()` emitted SQL yet `rollback()` can still cancel the changes?
- Why after closing `EntityManager`, accessing a lazy association can fail?
- Why the same entity across two requests can be two different Java objects?
- Why an `EntityManager` used across multiple transactions can retain stale data?
- Why `@Transactional` in Spring is not synonymous with `@PersistenceContext(type = EXTENDED)`?

This lesson builds a unified mental model to distinguish **persistence-context scope** from **transaction scope**, then examines EntityManager types, JTA, RESOURCE_LOCAL, Spring, and practical scenarios.

---

## 1. Learning Outcomes

After this lesson, you can:

1. Define persistence context, transaction, and EntityManager without treating them as the same thing.
2. Distinguish *first-level cache*, identity map, managed entity, and detached state.
3. Describe when an entity is managed, when it becomes detached, and what causes a change to be written to the database.
4. Distinguish **transaction-scoped persistence context** and **extended persistence context** in container-managed environments.
5. Explain why an **application-managed EntityManager** has a persistence context spanning the lifetime of the EntityManager itself, potentially across multiple transactions.
6. Understand the milestones `persist()`, `find()`, `flush()`, `commit()`, and `rollback()`.
7. Distinguish participating in a JTA transaction from persistence context lifetime; know the role of `joinTransaction()` when needed.
8. Interpret common usage of Spring `@PersistenceContext`, `@Transactional`, and Open EntityManager in View (OSIV).
9. Recognize problems of long-lived contexts: stale data, memory growth, concurrency, lazy loading, and optimistic locking.
10. Choose appropriate boundaries for a use case and observe behavior with JPA code.

## 2. Three Concepts, Three Responsibilities

| Concept | Primary Responsibility | Who Determines Scope/Lifecycle? |
|---|---|---|
| **Persistence context** | Tracks managed entities, guarantees identity within context scope, detects changes, manages state to sync | EntityManager, container, or framework depending on context type |
| **EntityManager** | API for interacting with persistence context: `persist`, `find`, `merge`, `remove`, `flush`, queries | Created/closed by application, or proxy provided and managed by container/framework |
| **Transaction** | Groups operations into an atomic commit/rollback unit; coordinates ACID boundaries with database resources | `EntityTransaction`, JTA transaction manager, Spring transaction manager, etc. |

Do not say "EntityManager is a transaction". EntityManager is the interface for managing entities; a transaction is the boundary for confirming durability. They coordinate yet have two distinct lifecycles.

### 2.1. What Is a Persistence Context?

A persistence context is the set of **entity instances currently managed** by the JPA provider, bound to an appropriate `EntityManager`/management context. Within one persistence context, one entity identity corresponds to **one managed Java entity instance** per JPA rules.

Diagram:

```text
Persistence Context A
  |
  +-- Customer(id=10) ---> Java object #A10
  +-- Customer(id=20) ---> Java object #A20
  +-- Order(id=50)    ---> Java object #A50

Persistence Context B
  |
  +-- Customer(id=10) ---> Java object #B10

Same Customer#10 row in the database
  yet two persistence contexts can hold
  two different Java instances: #A10 and #B10.
```

Many resources call the persistence context the ORM's **first-level cache**. This label is helpful yet incomplete: the context does not merely cache retrieved entities, it also tracks state changes, prepares insert/update/delete operations, manages relationships, and enforces entity lifecycle rules.

### 2.2. What Is a Transaction?

A transaction is a unit of work confirmed or canceled together according to the capabilities of the database and transaction manager. For example, a "transfer money from account A to B" request requires both changes to succeed together, or roll back otherwise.

```text
BEGIN TRANSACTION
  UPDATE accounts SET balance = ... WHERE id = A
  UPDATE accounts SET balance = ... WHERE id = B
COMMIT

Or on error:
ROLLBACK
```

A transaction does not define which Java objects belong to the first-level cache. That belongs to the persistence context. A transaction can work with managed entities, yet that does not turn the transaction itself into the identity-map store.

### 2.3. Two Independent Axes

You must answer **two separate questions**:

- **Axis A — Context:** which objects are managed? When is the context opened and closed? Are objects still tracked after the operation?
- **Axis B — Transaction:** which SQL statements belong to a transaction? Is a transaction active? Were changes committed or rolled back?

```text
Context:
  [----------- managed objects / identity map -----------]

Transaction:
       [----- TX #1 -----]     [----- TX #2 -----]

A context can span wider than multiple transactions.
A separate context can also be created for each transaction.
```

The specific scope configuration determines whether these two spans overlap.

---

## 3. First Example: A Persistence Context Preserving Identity

Suppose we have a `Customer` entity:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Customer() {
        // JPA
    }

    public Customer(String displayName) {
        rename(displayName);
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String newDisplayName) {
        Objects.requireNonNull(newDisplayName, "displayName");

        String normalized = newDisplayName.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Customer name must not be blank");
        }
        this.displayName = normalized;
    }
}
```

If entity `Customer#10` already exists and is read twice within **the same persistence context**, then:

```java
Customer first = em.find(Customer.class, 10L);
Customer second = em.find(Customer.class, 10L);

System.out.println(first == second); // true within the same context.
```

The `==` operator compares **the exact same Java instance**, not an application-defined `equals()`. This is the persistence context's identity guarantee for a given entity identity.

### 3.1. What About Opening Two Different EntityManagers?

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Customer inFirstContext = em1.find(Customer.class, 10L);
    Customer inSecondContext = em2.find(Customer.class, 10L);

    System.out.println(inFirstContext == inSecondContext);
    // Usually false: two contexts have two separate Java instances.
} finally {
    em1.close();
    em2.close();
}
```

This **does not mean** the database has two Customer#10 rows. Both instances represent one database identity yet belong to **two different contexts**.

Therefore, do not use `==` to compare entities fetched in different requests/contexts unless you genuinely want to check Java reference identity. When the domain needs equality across detached instances, the entity's `equals()/hashCode()` policy must be designed specifically, especially with generated IDs.

### 3.2. First-Level Cache Is Not a Result Cache for Every Query

A repeated `em.find(Customer.class, 10L)` may not need to hit the database a second time if the entity is managed. However, JPQL queries with other conditions **can still send SQL** to determine the result set, even if some corresponding entities are already in the context.

```java
Customer customer = em.find(Customer.class, 10L);

List<Customer> matches = em.createQuery(
    "select c from Customer c where c.displayName like :prefix",
    Customer.class
)
.setParameter("prefix", "A%")
.getResultList();
```

The provider can reuse managed instances corresponding to already-managed entity identities, yet you should not assume the query skips the database altogether. Distinguish the **entity identity map** from **query result caching** (a separate feature, usually requiring separate configuration).

---

## 4. Entity States and Relationship to the Persistence Context

A Java entity is typically described through these states:

| State | Characteristics | Managed by Persistence Context? |
|---|---|---|
| **New / transient** | Newly created object with `new`, not yet put into persistence | No |
| **Managed** | Belongs to persistence context; provider tracks appropriate changes | Yes |
| **Detached** | Previously managed yet no longer belongs to current context | No |
| **Removed** | Managed entity requested for deletion | In removed state per lifecycle rules; not treated as a normally active entity |

Diagram:

```text
new Customer(...)
       |
       | em.persist(customer)
       v
     managed <--------- em.merge(detached) returns managed copy
       |                          ^
       |                          |
       | em.detach / em.clear     |
       | or closing context       |
       v                          |
     detached --------------------+
       |
       | Not automatically tracked by dirty checking.

managed -- em.remove(...) --> removed
```

Transactions typically wrap data creation/update/deletion operations, yet **managed state is not simply defined by whether a transaction is active**. A context can live across multiple transactions depending on its type.

### 4.1. Dirty Checking Is Not Commit

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("New Name");
```

If `customer` is managed, the provider can detect that `displayName` changed. However, data is synchronized to the database only according to flush rules, and **only becomes durable after a successful commit**.

Do not conclude:

- "Calling a setter already UPDATEd the database."
- "A managed object means there is a transaction."
- "An entity receiving an ID means it committed."

All three conclusions can be false.

### 4.2. Detached Entities Still Hold Java Data

If `em.close()` runs, managed entities typically become detached. Loaded fields still reside in the object:

```java
Customer detached;

EntityManager em = emf.createEntityManager();
try {
    detached = em.find(Customer.class, customerId);
} finally {
    em.close();
}

System.out.println(detached.getDisplayName()); // Loaded field.
detached.rename("Name changed on detached object");
```

The final `rename` call only mutates the detached Java object; **it does not auto-save** to the database. To write, you need a new transaction and an appropriate reattach/merge approach, usually clearest by reloading the managed entity and applying changes.

---

## 5. Flush and Commit: Why Does Transaction Scope Matter?

JPA uses the persistence context to batch entity state changes. `flush()` requests **synchronizing** appropriate context changes with the database; `commit()` requests **confirming** the transaction.

```text
T0: tx.begin()
    |
T1: em.find(Customer#10)
    |  Entity is managed.
    |
T2: customer.rename("An Updated")
    |  Context records change.
    |  Does not automatically mean SQL UPDATE happened.
    |
T3: em.flush()
    |  May emit SQL UPDATE inside transaction.
    |  Yet transaction has not committed.
    |
T4: tx.rollback()
       Database cancels uncommitted changes.
```

If the transaction rolls back, an `UPDATE` already executed inside the transaction can still be undone. SQL having executed **is not** proof data committed.

### 5.1. Flush Modes AUTO and COMMIT

JPA provides `FlushModeType.AUTO` and `FlushModeType.COMMIT`:

- `AUTO`: the provider must ensure changes in the persistence context are appropriately reflected when queries might be affected; a common approach is flushing before relevant queries.
- `COMMIT`: prioritizes synchronizing at commit; the visibility of unflushed changes to queries within the transaction may be unspecified under the rules for this mode.

For example:

```java
em.setFlushMode(FlushModeType.AUTO);

Customer customer = em.find(Customer.class, customerId);
customer.rename("New Name");

List<Customer> result = em.createQuery(
    "select c from Customer c where c.displayName = :name",
    Customer.class
)
.setParameter("name", "New Name")
.getResultList();
```

With an active transaction, the provider may flush before the query so results match. Yet exact SQL timing/count depends on the provider and mapping; do not infer every JPQL query always immediately emits an `UPDATE`.

### 5.2. Flushing Outside a Transaction

For operations needing database writes, JPA normally requires the context to participate in a transaction. Calling `em.flush()` without an appropriate transaction can lead to `TransactionRequiredException`. With an extended persistence context, an application can temporarily hold changes in memory outside a transaction; they do not automatically commit merely because the context stays alive.

**Do not use flush instead of commit.** When business logic needs durable storage, use an explicit transaction and handle errors/rollbacks.

### 5.3. IDENTITY Can Cause INSERT to Appear Early

When IDs are database-generated via `GenerationType.IDENTITY`, the provider may have to `INSERT` early to receive the generated key. Thus even `em.persist` can generate SQL before `flush`/`commit` in common cases. This is a difference in **SQL execution timing**, without changing the fact that the transaction can still roll back.

---

## 6. Two Persistence Context Types in Container-Managed Environments

In a Jakarta EE/JTA environment using container-managed EntityManagers, JPA distinguishes two important scopes:

1. **Transaction-scoped persistence context** — the default when using `@PersistenceContext`.
2. **Extended persistence context** — explicitly declared, typically bound to stateful session beans.

What to observe is **the lifetime of managed entities**, not merely whether Java code still holds an EntityManager reference.

### 6.1. Transaction-Scoped Persistence Context

For example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

public class CustomerRepository {

    @PersistenceContext
    private EntityManager em;

    public Customer find(Long id) {
        return em.find(Customer.class, id);
    }
}
```

When the container manages an EntityManager with a transaction-scoped persistence context (default `PersistenceContextType.TRANSACTION`), a context is typically bound to the active **JTA transaction**. Within one transaction, operations participating in the same persistence unit and same transaction can share the same context via container propagation.

```text
JTA Transaction #1
  BEGIN
    Service A ---> EntityManager proxy ---+
                                          |
    Service B ---> EntityManager proxy ---+--> Persistence Context #1
                                               Customer#10 -> Java object A
  COMMIT
  Context #1 ends in the transaction-scoped model.

JTA Transaction #2
  BEGIN
    Service A ---> EntityManager proxy ------> Persistence Context #2
                                               Customer#10 -> Java object B
  COMMIT
```

An injected EntityManager reference may look long-lived on a component object, yet in reality the container can supply a **proxy** routing to the current active context. **The proxy's lifetime does not prove the persistence context is long-lived.**

### 6.2. Explicitly Declaring TRANSACTION

```java
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@PersistenceContext(type = PersistenceContextType.TRANSACTION)
private EntityManager em;
```

For a container-managed service, a transaction-scoped context fits short business operations: one request or use case starts a transaction, operates on an entity graph, commits/rolls back, and releases managed state.

**Note:** JPA/EJB/JTA specify detailed rules for calling EntityManager **outside an active transaction**, how a context attaches to a subsequent transaction, and how components share contexts. Do not turn illustrative diagrams into absolute claims like "every `find` outside a transaction fails"—reading data may be allowed, yet managed entity lifecycles and write capabilities differ from being inside an explicit transaction.

### 6.3. Example When Two Methods Share One JTA Transaction

```java
@Stateless
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    @EJB
    private CustomerAuditService auditService;

    public void renameAndAudit(Long customerId, String name) {
        Customer customer = em.find(Customer.class, customerId);
        customer.rename(name);

        auditService.recordChange(customerId, name);
    }
}
```

The example assumes methods have default container-managed transaction attributes and `CustomerAuditService` joins **the same JTA transaction**. If the other service uses the same persistence unit and the context propagates per container rules, it can share that transaction's identity map. However, if a method is configured with a new transaction, a different persistence unit, or runs outside a container, behavior must be re-evaluated.

`@Stateless` and `@EJB` belong to Jakarta Enterprise Beans; this example does not apply verbatim to Java SE RESOURCE_LOCAL or typical Spring Boot applications.

---

## 7. Extended Persistence Context: A Context Living Across Multiple Transactions

An **extended persistence context** keeps managed entities **beyond the boundary of a single transaction**. This mechanism suits multi-step interactive workflows needing a consistent server-side object graph throughout the process.

A typical configuration in Jakarta EE:

```java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class CustomerEditor {

    @PersistenceContext(type = PersistenceContextType.EXTENDED)
    private EntityManager em;

    private Customer editing;

    public void beginEditing(Long customerId) {
        editing = em.find(Customer.class, customerId);
    }

    public void changeName(String name) {
        editing.rename(name);
    }

    public String currentName() {
        return editing.getDisplayName();
    }
}
```

This snippet illustrates **scope and API**, not a complete production workflow: transaction attributes per method, when to join transactions, and when to flush/commit must be explicitly decided. In a stateful session bean, an extended context is usually bound to the bean's lifecycle and preserved across multiple method invocations/transactions.

### 7.1. Timeline of an Extended Persistence Context

```text
Extended Persistence Context #E
  |
  |-- Method 1: open editor, load Customer#10
  |           [TX #1] ... COMMIT
  |
  |-- Method 2: edit data in editing session
  |           [no write transaction?]
  |           Managed object stays in context E
  |
  |-- Method 3: confirm and save
  |           [TX #2] ... FLUSH/COMMIT
  |
  |-- Method 4: read state in same editor
  |           Context E still alive
  |
  +-- Bean/editor lifecycle ends
              -> context E is closed/released
```

Unlike transaction-scoped, the context here **is not destroyed right after TX #1**. Managed objects can retain Java identity and in-memory changes across multiple transactions.

### 7.2. Extended Does Not Mean "Long-Running Transaction"

This is the most important difference:

- **Extended persistence context:** the object graph/identity map persists.
- **Transaction:** remains individual independent transactions with separate begin/commit/rollback.

An extended context **does not** merge three HTTP requests into one continuous database transaction. Nor does it mean edits made outside a transaction are immediately saved or that database locks are held throughout the workflow.

If a business flow has "preview → edit → confirm" steps, keeping the object graph in the context is a **state management** choice, not an ACID guarantee across all steps.

### 7.3. Advantages and Risks

Advantages:

- Can keep the same managed instances across multiple methods/transactions in an appropriate session.
- Reduces the need to detach and merge object graphs at every step in certain workflows.
- Expresses stateful working sessions in a JPA-supported manner.

Risks:

- Contexts retaining many entities for long consume memory.
- Managed data can become **stale** if other transactions update the database.
- Edits from one step can remain pending and surface in a later step unexpectedly.
- Transaction rollback does not guarantee the entire Java object graph reverts to old state matching the database.
- Requires explicit session, timeout, concurrency, security, and cleanup policies.
- Extended contexts have specific lifecycles and usage limits; never turn one into an application-wide singleton shared across multiple requests/users.

### 7.4. When Not to Choose Extended?

For ordinary stateless APIs where each request performs a short use case in its own transaction, **transaction-scoped** is usually simpler, clearer, and easier to control. Extended contexts should only be considered when a workflow genuinely needs to hold a server-side entity graph across multiple transactions and the framework/container properly supports the model.

---

## 8. Application-Managed EntityManager: The Most Important Example of Two Distinct Scopes

In Java SE, code typically creates an `EntityManagerFactory`, then an `EntityManager`, and controls transactions with `EntityTransaction`. This is an **application-managed EntityManager** with transaction type `RESOURCE_LOCAL`.

Here, the persistence context lives alongside the `EntityManager` created by the application and does not vanish simply because a `commit()` succeeds.

### 8.1. Java SE Code

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("demoPU");

EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    // First transaction.
    tx.begin();

    Customer customer = em.find(Customer.class, 10L);
    customer.rename("Name after TX 1");

    tx.commit();

    // After commit, the same application-managed EntityManager
    // stays open; customer can remain managed.
    System.out.println(em.contains(customer)); // true

    // Second transaction, same EntityManager.
    tx.begin();

    customer.rename("Name after TX 2");

    tx.commit();
} finally {
    em.close();
    emf.close();
}
```

Assumes `Customer#10` exists, both transactions succeed, and the entity is not detached/cleared/removed in between.

Here:

- `EntityManager` is created **once**.
- The persistence context bound to that EntityManager **can span across TX #1 and TX #2**.
- The two `commit()` calls are two independent transaction confirmations.
- Object `customer` remains managed after the first commit because the application-managed EntityManager has not been closed or cleared.
- Closing `em` ends the context, and remaining managed entities become detached.

This is concrete proof that **persistence context scope is not necessarily equal to transaction scope**.

### 8.2. Clearer Timeline

```text
EntityManager em:           open -------------------------------- close
Persistence context PC-A:        ----------------------------------

RESOURCE_LOCAL TX #1:        [begin ---------- commit]
RESOURCE_LOCAL TX #2:                                [begin -- commit]

Customer object:            managed ------------------------------ detached
                           ^ still managed after TX #1's commit
```

### 8.3. Application-Managed Is Not Synonymous with the EXTENDED Annotation

An EntityManager created with `emf.createEntityManager()` has a context tied to its own lifetime, capable of spanning multiple transactions. Yet it is **not automatically** a container-managed injected `@PersistenceContext(type = EXTENDED)`.

Distinguish:

- `@PersistenceContext(type = EXTENDED)`: a type of **container-managed extended persistence context**, with container lifecycle/propagation rules.
- `EntityManagerFactory.createEntityManager()`: **application-managed EntityManager**, where the application is responsible for closing and proper transaction/join management.
- Both can have contexts outliving a single transaction, yet **their creation, management, and propagation mechanics differ**.

Nor should you call every long-lived EntityManager "transaction-scoped" merely because transactions occur during operations.

### 8.4. Why Not Keep an EntityManager Application-Wide?

`EntityManager` is not designed to be safely shared concurrently across threads like a system-wide singleton. If multiple requests share one `EntityManager`, persistence context state can interleave and lead to race conditions, stale data, or changes belonging to different units of work.

Common practice:

- A thread-safe `EntityManagerFactory` reused for the application's lifecycle.
- Each unit of work/request needs a properly scoped EntityManager.
- Close application-managed EntityManagers when done, even on errors.
- Never pass an EntityManager to another thread and use it concurrently.

## 9. JTA and EntityManager Joining a Transaction

In systems using JTA, transactions can be managed by a container/transaction manager. An `EntityManager` can **join** the current transaction to synchronize changes when the transaction commits.

Two concepts to separate:

1. **The persistence context still exists and manages entities**.
2. **Which JTA transaction the persistence context is currently participating in**, if any.

A context kept across multiple transactions **does not mean** it automatically joins every transaction in every configuration. Automatic joining depends on context type, synchronization type, and how the container/application manages the EntityManager.

### 9.1. Context Synchronized with Transactions (SYNCHRONIZED)

With `SynchronizationType.SYNCHRONIZED`, the persistence context synchronizes with JTA transactions per JPA rules. This is the common usage.

Explicit example:

```java
@PersistenceContext(
    type = PersistenceContextType.TRANSACTION,
    synchronization = SynchronizationType.SYNCHRONIZED
)
private EntityManager em;
```

In a container-managed environment with an active JTA transaction, the container handles participation per context lifecycle. The application does not control `EntityTransaction.begin()` on a JTA-managed EntityManager like in the RESOURCE_LOCAL example.

### 9.2. Unsynchronized Context (UNSYNCHRONIZED)

JPA also supports `SynchronizationType.UNSYNCHRONIZED` so a persistence context **does not automatically synchronize** with a JTA transaction until requested to join through the appropriate mechanism.

For example:

```java
@PersistenceContext(
    type = PersistenceContextType.EXTENDED,
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
```

A practical scenario is a workflow mutating entity state across multiple steps and wanting to synchronize only when the user clicks confirm.

When an appropriate JTA transaction is active, the application can call:

```java
em.joinTransaction();
```

to ask the EntityManager/persistence context to join that transaction. **`joinTransaction()` does not start a new transaction**; it uses an existing transaction. If no suitable JTA transaction exists, calling this method does not create one and can throw an exception depending on context/API rules.

### 9.3. Notes on Persistence Context Types

JPA defines specific rules and restrictions when combining `TRANSACTION`/`EXTENDED` with `SYNCHRONIZED`/`UNSYNCHRONIZED` depending on the container and Jakarta Persistence version. The classic pattern for studying the difference is an **extended unsynchronized context** with an explicit JTA transaction opened at commit time.

Do not simply copy annotations onto any Spring or Jakarta EE class assuming the container will provide the desired lifetime. With an application-managed EntityManager, use the appropriate `createEntityManager` overload and verify transaction type support.

### 9.4. When a Transaction Exists Without Joining Yet

An unsynchronized context can hold entity state without synchronizing into the current transaction. That is the purpose of separating "long-lived context" from "committing transaction".

```text
Extended UNSYNCHRONIZED PC
    |
    +-- load/edit entity during working session
    |
    +-- JTA Transaction A exists
    |     PC has not joined -> does not auto-flush with A
    |
    +-- JTA Transaction B exists
          em.joinTransaction()
          -> PC joins B
          -> appropriate changes can flush/commit with B
```

The application must explicitly control **when to join** and handle pending changes; do not infer that changes made "outside a transaction" are immediately discarded or automatically written when an arbitrary transaction ends.

---

## 10. Transaction-Scoped Context in Spring Data JPA

Most Spring applications using Spring Data JPA have services annotated with `@Transactional`. In typical Spring/JPA setups, an EntityManager is bound to the current transaction via the transaction manager, and `@PersistenceContext` injects an **EntityManager proxy**.

For example:

```java
@Service
public class CustomerService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameCustomer(Long id, String newName) {
        Customer customer = em.find(Customer.class, id);

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        customer.rename(newName);
    }
}
```

By default in a common Spring configuration:

1. `@Transactional` creates or joins a transaction according to propagation policy.
2. The EntityManager proxy points to the EntityManager/context managed by Spring for the transaction.
3. `em.find` returns a managed entity in that context.
4. The `rename` change is synchronized when the transaction flushes/commits.
5. When the transaction/context ends, returned entities can become detached.

In Spring, a `@Service` bean may be a singleton living for the application's duration, yet the injected `em` field is usually a proxy. **Do not infer that the context lives for the singleton service's lifetime.**

### 10.1. Two Service Calls, Two Transactions

```java
customerService.renameCustomer(10L, "A");
customerService.renameCustomer(10L, "B");
```

If each call goes through the Spring transaction interceptor without an outer transaction, they can create two independent transactions. The same entity identity `Customer#10` accessed in both calls can be **two different managed Java instances in two different persistence contexts**.

Do not store a managed entity from the first call in a field of a singleton service assuming it stays managed in the second call.

### 10.2. @Transactional Is Not Equivalent to @PersistenceContext(EXTENDED)

`@Transactional` governs **transaction scope** and propagation policy in Spring. It **does not automatically turn** the persistence context into an extended context keeping managed entities across multiple transactions.

If an application needs a multi-step workflow, easier-to-manage options usually include:

- Using DTOs/draft state between requests.
- Saving draft state in the database with short transactions.
- On confirmation, reloading the entity in a fresh transaction and applying valid changes.
- Using optimistic locking when concurrent edits must be detected.

### 10.3. readOnly Does Not Mean "No Context"

```java
@Transactional(readOnly = true)
public CustomerDetails getDetails(Long id) {
    // Read data and convert to DTO.
}
```

`readOnly = true` expresses read-only intent and can enable certain Spring/Hibernate provider-specific optimizations/settings. It does not mean the EntityManager vanishes or every entity becomes detached immediately.

**Do not rely on `readOnly=true` as a security mechanism blocking all database writes.** It does not replace permissions, API boundaries, and database constraints.

### 10.4. Propagation and Context Boundaries

`@Transactional(propagation = Propagation.REQUIRED)` normally joins an existing transaction; `REQUIRES_NEW` can create a new transaction and suspend the outer one. In common Spring JPA configurations, this also affects which EntityManager/context is bound to each transaction.

```java
@Transactional
public void outer() {
    // Transaction A.
    helper.requiresNewWork();
    // Transaction A resumes.
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void requiresNewWork() {
    // Transaction B distinct from A if invoked properly via proxy.
}
```

The two methods above only illustrate annotations/ideas; in Spring proxy mode, a direct call from one method to another **within the same instance** (*self-invocation*) normally bypasses the transaction interceptor for the called method. To genuinely verify two transactions, separate services or invoke properly through the proxy.

Do not assume a `Customer` object managed in transaction A automatically remains managed in transaction B. It depends on the EntityManager/context the framework binds to each transaction and how objects cross boundaries.

### 10.5. Do Not Use EntityManager as a Global Variable Across Other Threads

`EntityManager`/persistence contexts are unsuitable for arbitrary concurrent sharing across threads. When handling `@Async`, executors, or other threads, the transaction context bound to the current thread **does not automatically transfer over** in a way applications can rely on.

Do not pass a managed entity to another thread assuming lazy loading and dirty checking work in the same context. Pass IDs/DTOs, create a separate unit of work on the target thread, and reload entities when needed.

---

## 11. Open EntityManager in View Is Not an Extended Persistence Context

In Spring web applications, a commonly mentioned setting is **Open EntityManager in View** (OSIV). The idea is binding an EntityManager to the web request handling scope so lazy associations can be accessed during view rendering/response serialization.

```text
HTTP Request starts
   |
   +-- Open EntityManager
   |
   +-- Service @Transactional
   |     BEGIN TX
   |     load Customer / Order
   |     COMMIT TX
   |
   +-- Controller/View serialization
   |     EntityManager may remain open
   |     Lazy associations can still be loaded
   |
   +-- Close EntityManager
HTTP Request ends
```

In this setup, **the EntityManager's lifetime can exceed the service transaction**. Yet do not call it `@PersistenceContext(type=EXTENDED)`: OSIV is a web/framework integration mechanism, not a container-managed extended persistence context tied to a stateful session bean.

### 11.1. Why Does OSIV Easily Mislead?

Because code can access lazy collections **after the service transaction committed** without throwing immediately, developers may think the transaction is still open. In reality, queries emitted during view rendering can execute outside the original service transaction, depending on JDBC/provider/database behavior.

Consequences can include:

- N+1 queries hidden in the view/serialization layer.
- Data read during rendering potentially inconsistent with data read inside the service transaction.
- Connection/SQL work stretching across the request duration.
- Difficulty tracing which use case loaded which relationships.

Do not use OSIV as the default remedy for every `LazyInitializationException`.

### 11.2. A Clearer Way to Define Boundaries

Design services to return **DTOs**:

```java
public record CustomerDetails(Long id, String name) {}

@Service
public class CustomerQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public CustomerDetails getDetails(Long id) {
        Customer customer = em.find(Customer.class, id);

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        return new CustomerDetails(
            customer.getId(),
            customer.getDisplayName()
        );
    }
}
```

In the example, the service converts needed data into a DTO inside the transaction; the controller layer does not depend on managed entity lifecycles or lazy proxies. If collections are needed, intentionally fetch them inside the use case and convert to DTOs before returning.

---

## 12. Analyzing Commonly Confused Cases

### 12.1. Case A: Same Transaction, Same Context

```text
BEGIN TX
  em.find(Customer, 10) -> object A
  em.find(Customer, 10) -> object A
  em.contains(object A) -> true
COMMIT
```

Within the same persistence context, one entity identity corresponds to one managed instance. With a transaction-scoped context, when the transaction ends that context ends and objects are no longer managed in that context.

### 12.2. Case B: Two Transactions, One Context per Transaction

```text
TX #1:
  find(Customer#10) -> object A
  COMMIT -> context #1 ends

TX #2:
  find(Customer#10) -> object B
  COMMIT -> context #2 ends
```

Objects A and B correspond to the same database row yet can be two different Java references. Do not use reference A in TX #2 as a managed entity just because it used to be managed.

### 12.3. Case C: Two Transactions, Same Application-Managed EM

```text
em = emf.createEntityManager()

TX #1:
  customer = em.find(Customer#10) -> object A
  COMMIT

No transaction:
  em.contains(customer) -> true

TX #2:
  customer.rename(...)
  COMMIT

em.close() -> object A detached
```

This is a case where the context outlives a transaction. The context remaining alive **does not automatically open a transaction** in the gap between the two TXs.

### 12.4. Case D: Context Still Open While Database Changed Externally

```text
PC-A loads Customer#10, name="An"

PC-B (another transaction):
  UPDATE Customer#10 name="Bình"
  COMMIT

PC-A:
  em.find(Customer#10)
  -> may return managed object name="An" already held in PC-A
```

The first-level cache can hold an old snapshot. If business logic needs updated data, you can call `em.refresh(customer)` under valid conditions, or end the context and open a new one, combining locking/versioning as needed.

Do not assume a long-lived context automatically picks up every database change from other transactions.

### 12.5. Case E: Entity Detached Yet ID Still Present

```java
Customer customer = em.find(Customer.class, 10L);
em.detach(customer);

System.out.println(customer.getId());     // 10
System.out.println(em.contains(customer)); // false
```

Having an ID and field data **does not mean** the entity is managed. `em.contains` checks an object's management state for that specific EntityManager.

### 12.6. Case F: Rollback Does Not Mean Java Objects Revert to Old Values

Suppose:

```java
tx.begin();

Customer customer = em.find(Customer.class, 10L);
customer.rename("Unconfirmed Name");

tx.rollback();
```

The database does not save uncommitted changes. Yet the Java object `customer` may still hold `"Unconfirmed Name"` in memory, and managed/detached status after rollback depends on lifecycle rules and EntityManager/context type.

**Do not rely on rollback to "undo" every setter on Java objects.** With an application-managed context, after an error/rollback you should usually close/clear the context and reload data from the database in a new unit of work when reliable state is needed.

### 12.7. Case G: Flush Inside Transaction Without Commit

```java
tx.begin();

Customer customer = em.find(Customer.class, 10L);
customer.rename("Updated");
em.flush();

// SQL may have UPDATEd the database inside the current TX.
// Yet the transaction has not committed.

tx.rollback();
```

Do not use seeing SQL logs to confirm an operation succeeded. Only after a successful commit are there transactionally durable results.

---

## 13. Working with Detached Entities: Merge Does Not Reattach the Old Object

When contexts are short, entities often become detached after returning from a service or closing `EntityManager`. Then an object modified in another layer must be resynchronized via an explicit workflow.

### 13.1. Load Managed Entity Then Apply Changes: Clear Approach

```java
tx.begin();

Customer managed = em.find(Customer.class, detached.getId());

if (managed == null) {
    throw new IllegalArgumentException("Customer not found");
}

managed.rename(detached.getDisplayName());

tx.commit();
```

This separates incoming data from the managed object and makes checking permissions, versions, or invariants straightforward. If input data comes from a client, do not trust every field on a detached entity to be editable.

### 13.2. Merge Creates/Returns a Managed Instance

```java
tx.begin();

Customer managedCopy = em.merge(detached);

System.out.println(managedCopy == detached); // Usually false if detached.

tx.commit();
```

`merge` copies appropriate state from the detached entity onto a managed instance in the context. **It does not necessarily turn the `detached` object itself into managed**.

The following code easily causes bugs:

```java
em.merge(detached);
detached.rename("Another name");
// Further rename on detached after merge is not automatically tracked.
```

If you need to keep operating, retain **the return value** from `merge`. Associations, MERGE cascades, optimistic locking, and untrusted client data must be handled carefully.

### 13.3. Context Scope Determines When Merge Is Needed

In a transaction-scoped context, once the transaction/context ends, returned entities are usually detached. A new use case wanting to update must reload/merge.

In an application-managed EntityManager kept open across multiple transactions, entities can stay managed and do not need merging merely because a previous transaction committed. That is the exact difference of scope.

---

## 14. How Does Keeping a Context Long Cause Stale Data?

Suppose an application-managed EntityManager stays alive throughout a long process:

```java
EntityManager em = emf.createEntityManager();

Customer customer = em.find(Customer.class, customerId);

// Minutes later, another transaction changed Customer's name in the DB.
Customer again = em.find(Customer.class, customerId);

System.out.println(customer == again); // true, same context.
```

`again` may still reflect old state because JPA prioritizes consistent identity within the context. To update:

```java
em.refresh(customer);
```

`refresh` requests reloading state from the database per JPA rules, yet watch out:

- It can overwrite **unflushed** changes on the object.
- It may require an appropriate transaction/lock depending on context, provider, and call style.
- It does not guarantee everything synchronizes uniformly when associations or multi-tier caches are involved.
- It does not replace a meaningful business concurrency strategy.

### 14.1. clear() and detach()

```java
em.detach(customer); // Detaches only customer from context.

em.clear();          // Detaches all entities from context.
```

`detach`/`clear` do not commit transactions. Pending changes not yet synchronized can **fail to be saved** if you detach/clear objects before an appropriate flush.

A safe pattern once saving has been decided:

```java
tx.begin();
try {
    // Edit managed entities...
    em.flush();
    tx.commit();

    em.clear(); // Only when old managed state is no longer needed.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Explicit `flush` is unnecessary in every transaction because commit normally performs needed synchronization; the example highlights ordering when intentionally calling `clear`. On errors/rollbacks, re-evaluate the entire context before reusing it.

### 14.2. Memory Growth

A long-lived context can accumulate thousands of loaded entities. Even after code completes a transaction, entities can remain in the identity map if the context is not closed/cleared. The consequence is rising memory usage and dirty-checking overhead.

In batch processing with an application-managed EM, you can process in chunks:

```java
tx.begin();

for (int i = 0; i < records.size(); i++) {
    em.persist(mapToEntity(records.get(i)));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}

tx.commit();
```

This pattern illustrates bounding managed entity counts per chunk; it assumes an active transaction and that cleared managed references are no longer needed. Production code must handle rollback/finally. `clear` does not magically eliminate IDENTITY SQL overhead or guarantee JDBC batching; those are separate concerns.

### 14.3. Long Contexts and Concurrency

A persistence context is not a multi-user cache. Never use an extended context or a shared EntityManager as system-wide shared state storage.

If two users edit a Customer concurrently, control concurrency via transactions, domain policies, and potentially `@Version`. Long contexts do not solve lost updates; sometimes they even make data conflicts harder to spot.

---

## 15. @Version, Optimistic Locking, and Transaction Scope

An entity may have:

```java
@Version
private Long version;
```

When two transactions edit the same row, optimistic locking helps detect certain updates based on a stale version:

```text
TX A:
  Read Customer#10 version=7

TX B:
  Read Customer#10 version=7
  UPDATE ... WHERE id=10 AND version=7
  COMMIT -> version=8

TX A:
  UPDATE ... WHERE id=10 AND version=7
  -> No longer matches; optimistic lock conflict
```

`@Version` tracks entity version in the database and helps detect update conflicts. It **does not decide how long a persistence context lives**. An extended context spanning multiple transactions must still handle version conflicts when committing later.

If another transaction updates a row while a context holds stale state, merely calling `find` again on that context does not force the provider to drop stale state; versioning helps catch conflicts at write time, while the UI must still consider how stale information is displayed.

### 15.1. Transaction Isolation Does Not Equal Context Cache Freshness

Even when the database uses a specific isolation level, managed objects in the persistence context remain Java state retained by the provider. Do not treat changing the isolation level as a guarantee that every repeated `find` reloads rows from the database.

If business logic demands the latest values, design appropriate re-reading/refresh/fresh contexts/locking, then test behavior inside real transactions.

---

## 16. Can One EntityManager Be Used Concurrently Across Threads?

The practical answer is **no, and it must never be assumed thread-safe**. JPA EntityManagers and persistence contexts are designed for one unit of work / usage context, not as shared objects called concurrently by multiple threads.

Mistake:

```java
public final class GlobalEntityManagerHolder {
    public static EntityManager em;
}
```

If every HTTP request shares `em`, transactions and managed entities can interfere with one another, causing stale data, lifecycle errors, and race conditions.

Common organization pattern:

- **EntityManagerFactory:** initialized once per application/persistence unit, reused in a supported thread-safe manner.
- **EntityManager:** created/bound per unit of work and closed/released per appropriate scope.
- **Transaction:** begun/committed/rolled back for each business operation needing atomicity.
- **DTO/ID:** used to communicate across requests, threads, queues, or layers not sharing a context.

When using a framework, let the transaction manager/proxy manage EntityManagers instead of manually storing an uncontrolled shared EntityManager field.

---

## 17. Choosing Scope by Application Type

### 17.1. Stateless REST API

Example request "rename customer":

```text
HTTP PUT /customers/10
  |
  +-- Controller receives DTO
  |
  +-- Service @Transactional
  |      load Customer#10
  |      validate + rename
  |      flush/commit
  |
  +-- Return result DTO
```

Common choice: **context tied to a short transaction/unit of work**. No need to keep entities managed across requests. Fits throughput, memory control, and clear consistency boundaries.

### 17.2. Large Batch Import

Example loading 100,000 rows:

- Can use an application-managed EntityManager in Java SE.
- Split transactions into chunks per error/data-atomicity requirements.
- Use `flush`/`clear` to control managed entity counts if appropriate.
- Do not retain the entire entity graph in one context too long.
- Consider SQL/JDBC batching, generators, and bulk loaders when performance is needed.

Context and transaction boundaries can be organized differently: one EM per chunk, or one EM across chunks cleared at proper boundaries. Choose based on recovery needs and provider behavior.

### 17.3. Multi-Step Editing UI

Example multi-screen profile wizard:

- Does not necessarily need one long transaction holding database locks across the entire user interaction time.
- Can store draft state/DTOs and commit at each step or at final confirmation.
- If the container supports stateful session beans and extended persistence contexts, that is an option worth considering alongside explicit lifecycle and stale-data management.
- In distributed web applications, saving drafts to the database is usually easier to recover, scale, and maintain than long-lived stateful contexts.

### 17.4. Asynchronous Work

When processing events, jobs, or messages:

- Pass IDs and necessary immutable data in the message.
- The worker thread opens its own transaction/context.
- Reload entities by ID in that context.
- Do not transfer a managed entity or EntityManager across threads expecting the old transaction to follow along.

---

## 18. Core Comparison Tables

| Configuration/Lifecycle | How Long Does Persistence Context Last? | How Long Does Transaction Last? | Entity Managed After Commit? |
|---|---|---|---|
| **Container-managed TRANSACTION** | Usually tied to one JTA transaction | Per JTA transaction | No in the ended context; entity usually detached |
| **Container-managed EXTENDED** | Follows extended context lifecycle, typically stateful component | Can span multiple separate transactions | Can stay managed while context stays alive |
| **Application-managed RESOURCE_LOCAL EM** | From `emf.createEntityManager()` until `em.close()`/appropriate clear | Per `EntityTransaction.begin()/commit()/rollback()` | Can stay managed while EM stays open |
| **Spring @Transactional, common default** | Context managed per transaction and Spring binding mechanics | Follows service transaction and propagation | Usually detached when related context closes |
| **Spring with OSIV enabled** | EntityManager can stay open until end of web request | Service transaction usually shorter than request | Can stay managed until request EM closes, yet TX ended |
| **Detached DTO/entity** | Does not belong to active context | No automatically attached transaction | Detached; changes not auto-tracked by dirty checking |

**Note:** these rows describe common models without turning every case into an absolute. JTA joins, context synchronization, transaction propagation, OSIV, and framework proxies all have specific configurations/exceptions.

### 18.1. Operation Comparison Table

| Action | Modifies PC? | Modifies Transaction? | Immediately Durable in DB? |
|---|---|---|---|
| `em.find` | May add managed entity to context | Does not start RESOURCE_LOCAL TX | No |
| `em.persist` | Registers new entity as managed | Does not commit TX | No; SQL may run early |
| Mutate managed field | Context tracks change | Does not open TX | No |
| `em.flush` | Syncs appropriate state to DB | Does not commit | No; SQL can still roll back |
| `tx.commit` | Context may survive or end depending on scope | Ends TX | Yes if successful |
| `tx.rollback` | PC state after error requires careful handling | Cancels TX | Uncommitted changes not retained |
| `em.detach(entity)` | Specific entity no longer managed | Does not commit/roll back | No |
| `em.clear` | Detaches all entities from context | Does not commit/roll back | No |
| `em.close` | Ends application-managed context | Does not replace commit | No |
| `em.merge(detached)` | Creates/returns appropriate managed copy | Does not commit | Not until flush + commit succeed |
| `em.joinTransaction` | Requests joining current JTA TX | Does not start new TX | Not immediately |

---

## 19. Practice Lab 1: Demonstrating a Context Surviving Two Transactions

This lab uses Java SE, `RESOURCE_LOCAL`, and an application-managed EntityManager. It can run with Hibernate ORM and H2, or a compatible JPA provider/database.

### 19.1. Sample persistence.xml

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">
    <persistence-unit name="demoPU"
                      transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.domain.Customer</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:scope_demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <!-- Only for learning on a temporary database. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

Compatible Jakarta Persistence API, Hibernate ORM, and H2 JDBC driver libraries are required. `hibernate.*` are Hibernate-specific properties. `create-drop` can wipe schemas and data; never use in production.

### 19.2. Illustrative Program

```java
package demo;

import demo.domain.Customer;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class ScopeDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("demoPU");

        try {
            demonstrateTwoTransactions(emf);
        } finally {
            emf.close();
        }
    }

    private static void demonstrateTwoTransactions(
            EntityManagerFactory emf) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            // Transaction #1: create entity.
            tx.begin();

            Customer customer = new Customer("Customer A");
            em.persist(customer);

            tx.commit();

            System.out.println("After TX #1:");
            System.out.println("  id = " + customer.getId());
            System.out.println("  EM open = " + em.isOpen());
            System.out.println("  managed = " + em.contains(customer));

            // Transaction #2: same context if EM remains open.
            tx.begin();

            Customer again = em.find(
                Customer.class, customer.getId());

            System.out.println("During TX #2:");
            System.out.println("  same Java instance = "
                + (customer == again));

            again.rename("Customer B");

            tx.commit();

            System.out.println("After TX #2:");
            System.out.println("  managed = " + em.contains(customer));
        } finally {
            em.close();
        }
    }
}
```

With an application-managed EntityManager and both transactions succeeding, you typically observe:

```text
After TX #1:
  EM open = true
  managed = true

During TX #2:
  same Java instance = true

After TX #2:
  managed = true
```

Exact IDs depend on the database. The key point is that **TX #1 committed yet the persistence context stayed alive** because the EntityManager was neither closed nor cleared.

**Read results accurately:** `em.contains(customer) == true` describes status in **that EntityManager**, without guaranteeing the latest data from external transactions.

### 19.3. Try Closing the EntityManager

After `em.close()`, do not call `em.contains` anymore because the EntityManager is closed. Instead, open another EntityManager to load Customer by ID and compare references:

```java
EntityManager secondEm = emf.createEntityManager();

try {
    Customer loaded = secondEm.find(
        Customer.class, customerId);

    System.out.println(loaded == oldCustomer); // Usually false.
} finally {
    secondEm.close();
}
```

`customerId` and `oldCustomer` here are the ID and instance kept from the previous lab. When reading with a fresh context, you no longer have the old Java instance as the new context's managed instance.

---

## 20. Practice Lab 2: Difference Between Flush and Commit

1. Create Customer and commit in the first transaction.
2. Open a new EntityManager.
3. Begin a transaction.
4. Load Customer as managed.
5. Change `displayName`.
6. Call `em.flush()` and observe SQL.
7. Call `tx.rollback()` instead of commit.
8. Close EM and open another EM.
9. Find Customer by ID and verify the name is still the previously committed value.

Core code:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    Customer customer = em.find(Customer.class, customerId);
    customer.rename("Should be rolled back");

    em.flush();

    tx.rollback();
} finally {
    em.close();
}
```

Note clearly:

- `flush()` can cause SQL `UPDATE` to appear.
- `rollback()` cancels uncommitted transaction changes.
- The value remaining in the old Java object does not prove the database saved it.
- Verify database state using a **new persistence context**, avoiding confusion with the old first-level cache.

---

## 21. Practice Lab 3: Long Contexts and Stale Data

The goal is seeing that first-level cache and database freshness are not identical.

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    // Context A loads data.
    Customer a = emA.find(Customer.class, customerId);
    String firstName = a.getDisplayName();

    // Context B modifies and commits.
    EntityTransaction txB = emB.getTransaction();
    txB.begin();

    try {
        Customer b = emB.find(Customer.class, customerId);
        b.rename("Updated by B");
        txB.commit();
    } catch (RuntimeException ex) {
        if (txB.isActive()) txB.rollback();
        throw ex;
    }

    // Search again using context A still holding the managed instance.
    Customer againA = emA.find(Customer.class, customerId);

    System.out.println(a == againA); // true.

    // May still see stale data in A.
    System.out.println(againA.getDisplayName());

    // When latest state is needed per policy:
    emA.refresh(a);
    System.out.println(a.getDisplayName());
} finally {
    emA.close();
    emB.close();
}
```

When running against a real database, refresh visibility also depends on transaction/isolation and read timing. In this experiment, `emA` has no active transaction at refresh time; providers may require a transaction for specific operations/locks. If your stack requires it, execute refresh inside an appropriate read transaction.

What to observe: `emA.find` with the same ID returns **the object already managed in context A**, rather than always creating a new object reflecting the latest data.

---

## 22. Practice Lab 4: Comparing Transaction-Scoped and Extended in a Container

In a Jakarta EE environment supporting Enterprise Beans/JTA:

### Part A — TRANSACTION

1. Create a container-managed component with `@PersistenceContext(type=TRANSACTION)`.
2. In transaction #1, call `em.find(Customer.class, id)` and record the value.
3. End the transaction.
4. In transaction #2, load the same ID again.
5. Observe identity behavior in each transaction/context.
6. Do not rely on the old Java reference in transaction #2 as a managed entity.

### Part B — EXTENDED

1. Create a stateful session bean with `@PersistenceContext(type=EXTENDED)`.
2. Load Customer in one method.
3. Call another method on the same bean in a different transaction.
4. Observe that the managed object can be retained across transactions.
5. Inspect when the bean is removed/timed out and the context ends.
6. Simulate another transaction updating data to observe stale state.
7. Do not turn the entire workflow into a single database transaction.

### Part C — UNSYNCHRONIZED and joinTransaction

1. Create an extended unsynchronized context as supported by the container.
2. Create/adjust entity state during the session.
3. Open an appropriate JTA transaction.
4. Explicitly call `em.joinTransaction()`.
5. Flush/commit and inspect data.
6. Compare with not joining the transaction.
7. Explain why `joinTransaction()` does not start a new transaction.

The container lab does not apply verbatim to Java SE RESOURCE_LOCAL; it requires a Jakarta EE environment and proper JTA configuration.

---

## 23. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Persistence context and transaction are the same thing." | Context manages entity state; transaction confirms/cancels SQL and data. |
| "When a transaction ends, every EntityManager is closed." | False for still-open application-managed EMs or extended contexts. |
| "An object with an ID is managed." | Detached entities still have IDs. Check a specific context with `contains`. |
| "Calling a setter on a managed entity means committed." | Changes need flush/commit inside an appropriate transaction. |
| "Flush means commit." | Flush synchronizes SQL; rollback can still cancel. |
| "Rollback automatically restores Java fields to pre-rollback values." | Rollback does not automatically undo mutations on Java objects. |
| "Same ID always means same Java object across all requests." | Java identity is guaranteed only within the same persistence context. |
| "A Spring singleton @Service keeps the same persistence context app-wide." | Injected EntityManager is usually a managed-scope proxy. |
| "@Transactional means extended context." | @Transactional controls transactions, not extending contexts across TXs. |
| "OSIV means the transaction stays open until the end of the HTTP request." | OSIV can keep the EntityManager open longer than the service transaction. |
| "EXTENDED means a single multi-minute transaction." | Extended extends the context, not a single transaction. |
| "Editing a detached entity saves automatically." | Detached objects are not tracked by dirty checking. |
| "merge turns the passed-in object into managed." | `merge` returns a managed instance; detached input does not become managed. |
| "EntityManager should be a singleton to reduce overhead." | EntityManager must not be used concurrently arbitrarily across threads. |
| "First-level cache automatically knows DB changes from other TXs." | Long contexts can hold stale state; use refresh/reload/locking as appropriate. |
| "JTA joinTransaction starts a transaction." | It asks to join an existing JTA transaction. |
| "readOnly=true prevents all SQL writes." | It is a framework hint/policy, not an absolute write-blocking mechanism. |
| "@Version decides when a context closes." | Version serves concurrency; it does not control context lifetime. |

---

## 24. Practical Design Scenarios

### 24.1. User Opens a Form, Leaves It Open 15 Minutes, Then Clicks Save

What should a stateless REST system do?

One approach:

1. The form-opening request returns a DTO containing data and `version` if using optimistic locking.
2. The user edits in the browser without holding a long database transaction.
3. The Save request opens a new transaction.
4. The service reloads the managed entity.
5. Checks permissions, version, invariants, and applies changes.
6. Commits or returns a conflict if data was edited by someone else.

There is no need to keep a persistence context alive for 15 minutes on the server just to reuse one Java object.

### 24.2. Job Importing 500,000 Rows

One giant transaction can consume lots of memory/locks. You can split into chunks, each with its own transaction and context, or keep an application-managed EM with controlled `flush`/`clear`. Decide atomicity across chunks: chunking means already-committed chunks cannot roll back with later chunks. Context scope does not substitute for transaction recovery policy.

### 24.3. Sales System Needing to Reload Latest Price Before Confirmation

A long-lived context can retain a stale Product. If business logic needs the current price, read/calculate inside the confirmation transaction with an appropriate consistency policy. Do not rely on a second `em.find` on a long-lived context as guaranteed to return the latest price.

### 24.4. API Passing JPA Entities Directly to JSON Serializer

If the serializer accesses lazy relationships outside the transaction, errors or hidden N+1 queries can arise, especially with OSIV enabled. Consider DTOs/projections along with a fetch plan defined in the service. Do not widen transactions or contexts merely so the serializer can traverse the entire graph regardless of actual need.

### 24.5. User Operating Across Multiple Tabs in the Same Session

If an extended context is bound to a session shared by multiple tabs, concurrent operations on the same graph can occur. This model needs clear concurrency boundaries. A stateful context is not the default solution for multiple tabs/users; a stateless API with DTOs and optimistic locking is usually easier to control.

---

## 25. Mental Checklist When Facing Scope Bugs

When a JPA application yields unexpected results, answer in sequence:

1. **Where did the entity come from?** `new`, `find`, JPQL, `merge`, or deserialization?
2. **Which EntityManager currently manages it?** Is `em.contains(entity)` true?
3. **Who created the EntityManager?** Did the application call `emf.createEntityManager`, did the container inject it, or is it a Spring proxy?
4. **What scope does the persistence context have?** TRANSACTION, EXTENDED, application-managed, or web-request framework?
5. **Which transaction is active?** RESOURCE_LOCAL `EntityTransaction`, JTA, or Spring `@Transactional`?
6. **Has the context joined that transaction?** Especially when using UNSYNCHRONIZED.
7. **Has flush occurred?** SQL may have run before commit yet still roll back.
8. **Did commit succeed?** Were there constraint or optimistic lock exceptions?
9. **Was the object detached/cleared/closed?** Are edits on detached objects still tracked?
10. **Is another request or thread using the same EntityManager?** If so, that is a design hazard.
11. **Could the database have been updated by another transaction?** Does the current context hold stale state?
12. **Are OSIV or lazy proxies involved?** Are queries running during view/serialization outside the service transaction?
13. **Have you measured actual SQL and query plans?** Do not turn annotations into absolute conclusions about SQL timing.
14. **Does the use case need a single transaction or multiple transactions?** Context does not replace this decision.

These questions help separate bugs belonging to **Java/JPA lifecycle** from bugs belonging to **transactions/locking/database**.

---

## 26. Summary Diagram

```text
                  APPLICATION / SERVICE
                           |
                           v
                       EntityManager
                           |
                           v
                  Persistence Context
                  +-------------------+
                  | Identity map      |
                  | Managed entities  |
                  | Pending changes   |
                  | State tracking    |
                  +-------------------+
                           |
                    flush / queries
                           |
                           v
                       DATABASE
                           ^
                           |
                    TRANSACTION
                    begin / commit
                    rollback / locking


MODEL 1 — TRANSACTION-SCOPED

TX #1:       [ begin ---------------- commit ]
PC #1:       [        managed state         ]

TX #2:                                         [ begin ---- commit ]
PC #2:                                         [ managed state    ]


MODEL 2 — APPLICATION-MANAGED / EXTENDED

PC:          [----------------------------------------------]
TX #1:           [begin --- commit]
TX #2:                               [begin --- commit]
TX #3:                                             [begin -- commit]

The same context can span multiple transactions,
yet each transaction still has its own commit/rollback.
```

## 27. Review Questions

1. What responsibilities does a persistence context have that a transaction does not?
2. Why do two calls to `em.find` in the same context usually return the same Java object?
3. Can two different EntityManagers return two Java instances representing the same database row?
4. Why does a managed entity not necessarily prove a transaction is active?
5. How does `flush()` differ from `commit()`?
6. Why can a Java object still hold new values after `rollback()`?
7. When does a transaction-scoped persistence context normally end in container-managed JTA?
8. How does an extended persistence context differ in lifecycle from transaction-scoped?
9. Does an extended context automatically turn a multi-request workflow into a single database transaction?
10. Why can an application-managed EntityManager kept open after `tx.commit()` still hold managed entities?
11. Why are an application-managed EntityManager and `@PersistenceContext(type=EXTENDED)` not completely the same mechanism?
12. Does `joinTransaction()` start a new JTA transaction?
13. Does Spring `@Transactional` force the context to become extended?
14. Why does a Spring singleton service having an injected EntityManager not mean EntityManager is shared directly as a global context?
15. Does OSIV extend the service transaction to the end of the request?
16. When a detached entity is modified, do changes flush automatically?
17. What does `merge` return and does it turn the detached input into a managed object?
18. How can a long-lived context retain stale data from another transaction?
19. When are `refresh`, `clear`, or a fresh context needed?
20. Which part of concurrency does `@Version` solve while not deciding what about scope?
21. Why should one EntityManager not be shared for concurrent use by multiple threads?
22. For stateless REST APIs, why are short transactions/contexts usually easier to manage?
23. When importing large data, how do `flush`/`clear` relate to context overhead?
24. Can SQL `UPDATE`s have been emitted in a transaction while zero durable changes exist after rollback?

---

## 28. Lesson Cheat Sheet

| Question | Short Answer |
|---|---|
| **What is a persistence context?** | Management area for managed entity identity and state awaiting synchronization |
| **What is a transaction?** | Commit/rollback boundary for a unit of work |
| **Do both scopes always coincide?** | No |
| **TRANSACTION context?** | Context usually bound to one JTA transaction in container-managed model |
| **EXTENDED context?** | Context that can live across multiple transactions |
| **Application-managed EM?** | Context following EM lifecycle created/closed by application |
| **Managed after commit?** | Depends on scope; can stay managed if EM/context stays alive |
| **Is an entity with an ID managed?** | No; detached entities still have IDs |
| **Is flush commit?** | No |
| **Does commit close every EntityManager?** | No |
| **Does rollback undo Java fields?** | Should not assume so |
| **Reading lazy after closing context?** | Can error if collection/proxy was not loaded |
| **What does Spring @Transactional decide?** | Transaction boundaries and propagation, does not make context EXTENDED |
| **What does OSIV decide?** | Can keep EntityManager open across web request, not extending service transaction |
| **Want to avoid stale state?** | Short contexts, refresh/reload when needed, and locking/version policy |
| **Want to use entity data across requests?** | Prefer ID/DTO/draft, reload in appropriate unit of work |

**Most important principle:** *Persistence context answers "which Java objects is JPA managing and how long are they kept?", whereas transaction answers "which database changes are committed or rolled back together?".* Only in configurations like **transaction-scoped context** do these two spans typically nearly coincide. With **extended** or **application-managed** contexts, the persistence context can span multiple transactions — yet that does not extend transactions automatically, auto-commit data, or keep entities always reflecting the latest database state.
