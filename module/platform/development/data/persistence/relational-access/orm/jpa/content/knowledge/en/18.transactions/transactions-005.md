# Distinguishing an Active Transaction from an Existing Persistence Context

In JPA, two concepts that frequently appear together yet **are not synonymous** are an **active transaction** and an **existing persistence context**. Beginners easily assume that having an `EntityManager` means a transaction already exists, or that once a transaction commits, every entity immediately becomes detached. Such assumptions only hold in **certain configurations**, not as a general rule of Jakarta Persistence.

Consider the snippet:

```java
Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("199.00"));
```

Three distinct questions must be answered:

1. **Is there a persistence context managing `product`?** This question relates to the identity map, managed state, and dirty checking.
2. **Is there an active transaction?** This question relates to atomicity boundaries, commit, rollback, and permission to execute write operations.
3. **Is the persistence context participating in that transaction?** This question determines whether pending state will be synchronized via flush/commit of the transaction.

In the usual case, the answer to all three may be "yes." However, a persistence context can also exist **when no transaction is active**, and an active transaction can exist **before any persistence context has been created or joined**.

**Lesson objective:** understand the independent yet connected lifecycles of transactions and persistence contexts; distinguish `transaction-scoped`, `extended`, `resource-local`, and `unsynchronized persistence context`; know what happens to managed entities before, during, and after a transaction; and properly use `flush`, `joinTransaction`, `contains`, and diagnostic APIs.

## 1. Three Layers of Responsibility: EntityManager, Persistence Context, and Transaction

### 1.1. `EntityManager` Is the Persistence Operation API

`EntityManager` is the interface an application uses to:

- `persist` a new entity.
- `find` or build queries to read data.
- `merge` state of a detached entity into a managed entity.
- `remove` a managed entity.
- `flush` pending changes to the database.
- `clear`, `detach`, `refresh`, and manage related operations.

An `EntityManager` does not necessarily equal a **fixed database connection**. The provider can acquire/release connections as needed based on transactions and connection pools.

### 1.2. Persistence Context Is the Entity Management Environment

A persistence context is the set of entity instances managed by the provider along with their identity and related state. It is often likened to a **first-level cache**, yet it is not merely a read cache: it also holds state awaiting synchronization.

Inside a persistence context, repeated lookups of the same entity identity usually return the **same Java object**:

```java
Product a = em.find(Product.class, 42L);
Product b = em.find(Product.class, 42L);

System.out.println(a == b); // Typically true within the same context.
```

This identity model allows JPA to ensure one entity identifier corresponds to one managed instance in the same context. If `a`'s price is changed, `b` sees the new price because both variables reference the same object; that **does not prove** a SQL `UPDATE` has run.

### 1.3. Transaction Is the Scope for Confirming or Discarding Changes

A transaction defines the atomic boundary for database operations:

```text
BEGIN
  UPDATE products SET ...
  INSERT INTO audit_logs ...
COMMIT
```

On error:

```text
BEGIN
  UPDATE products SET ...
  INSERT INTO audit_logs ...
ROLLBACK
```

A transaction provides commit/rollback rules and interacts with database isolation, locking, and constraints. However, a transaction **is not synonymous** with the storage location of managed Java objects. A transaction can be started before the application first uses `EntityManager`; conversely, an application-managed persistence context can outlive a single transaction.

### 1.4. Three Concepts in One Diagram

```mermaid
flowchart TB
    App["Application / Service"]
    EM["EntityManager API"]
    PC["Persistence context\nmanaged entities, identity, pending changes"]
    TX["Transaction\ncommit / rollback / isolation"]
    DB[("Relational database")]

    App -->|"persist / find / query / flush"| EM
    EM -->|"manages state"| PC
    PC -->|"participates and syncs when valid"| TX
    TX -->|"SQL / transaction protocol"| DB
```

The arrow between the persistence context and the transaction represents **participation** (*join/synchronization*), not an identity relationship. This distinction explains scenarios where "an entity is still managed yet there is no transaction" or "a transaction exists yet the context has not joined."

## 2. Short Answer: Can There Be a Context Without a Transaction?

**Yes.** A classic example is an application-managed `EntityManager` using resource-local transactions. We can create an `EntityManager` and read entities; `EntityTransaction.isActive()` still returns `false` if `begin()` has not been called.

```java
EntityManager em = emf.createEntityManager();
try {
    boolean txActive = em.getTransaction().isActive();
    System.out.println(txActive); // false: transaction not begun.

    Product product = em.find(Product.class, 42L);
    System.out.println(em.contains(product)); // Managed in em's context.

    // Do not interpret this read as opening a JPA write transaction.
} finally {
    em.close();
}
```

This is a **resource-local, application-managed EntityManager**. The read may use an underlying JDBC/database connection and read/auto-commit transaction mechanism, yet JPA's `EntityTransaction` has not started. Do not equate every low-level database activity with the application having opened a resource-local JPA transaction.

### Can There Be a Transaction Without a Context Yet?

**Possible.** For example, inside a JTA transaction, the application executes non-JPA work before using `EntityManager`. The transaction is active even though the provider has not yet needed to create a persistence context for any entity.

```text
JTA transaction begins
  |
  |-- Execute business logic not touching JPA
  |      (no persistence context needed yet)
  |
  |-- Call em.find(...)
  |      (provider establishes appropriate context as needed)
  |
  |-- Commit
```

Another special case: an **unsynchronized persistence context** exists and a JTA transaction is also active, yet the context **has not joined** the transaction. In that case, "context exists" and "transaction exists" are both true, while "context participates in transaction" is false.

## 3. Table of Four Foundational Scenarios

| Transaction Active? | Persistence Context Exists? | Common Example | Consequence |
|---|---|---|---|
| **No** | **No** | JPA not called yet, no retained application-managed context; or transaction-scoped context has ended | No entities are tracked by that context |
| **No** | **Yes** | Resource-local `EntityManager` still open; JTA extended context in stateful component | Entities can still be managed; no transaction to flush writes |
| **Yes** | **No / Not created yet** | JTA transaction started before using persistence | Transaction does not automatically spawn a list of managed entities |
| **Yes** | **Yes** | Typical `@Transactional` service execution | Can manage entities; must determine if context joined the transaction |

**The last row splits further into two cases:**

- **Synchronized/joined:** the provider participates in the transaction; pending changes can be flushed per JPA rules.
- **Unsynchronized/not joined:** the context still manages state yet is not synchronized with the transaction; `joinTransaction()` is needed before flushing for a JTA unsynchronized context.

This demonstrates that simply asking "is a transaction active?" is **not enough** to conclude Java state will be committed.

## 4. Managed, Detached, and How Long Does a Persistence Context Live?

Entities have common states:

| Entity State | Description | Tracked by Context? |
|---|---|---|
| **New/transient** | Newly created via `new`, not persisted | No |
| **Managed** | Inside persistence context, identity is managed | Yes |
| **Detached** | No longer managed by context | No |
| **Removed** | Marked for deletion in context | Managed by context per deletion lifecycle |

A managed entity does not mean "entity inside a transaction" by definition. **Managed** describes the relationship between a Java object and a persistence context; **active transaction** describes whether a transaction is currently running.

Example:

```java
Product product = em.find(Product.class, id);
boolean managed = em.contains(product);
```

`contains` is the API checking whether an instance belongs to the persistence context attached to `EntityManager`. It **is not** an API checking if a transaction is active.

Conversely:

```java
boolean active = em.getTransaction().isActive();
```

This is a check for a **resource-local transaction**. `true` **does not guarantee** a specific entity is managed, and `false` does not guarantee the persistence context has vanished.

## 5. Resource-Local Example: Context Living Across Multiple Transactions

This is the simplest and most important example for separating the two concepts.

Suppose a persistence unit uses `RESOURCE_LOCAL` transaction type:

```xml
<persistence-unit name="shopPU"
                  transaction-type="RESOURCE_LOCAL">
    <class>example.domain.Product</class>
    <!-- Provider, JDBC properties, and schema depend on environment. -->
</persistence-unit>
```

The configuration above only illustrates the relevant attributes of `persistence-unit`; to actually run, `persistence.xml` needs `<persistence>`, namespaces/schema, and environment-appropriate datasource/provider settings.

### 5.1. Reading First, Transaction Not Yet Started

```java
EntityManager em = emf.createEntityManager();
try {
    System.out.println(em.getTransaction().isActive()); // false

    Product product = em.find(Product.class, 42L);
    System.out.println(em.contains(product)); // true in em's context

    // No resource-local EntityTransaction is active here.
} finally {
    em.close();
}
```

`EntityManager` has a context managing `product`, while `EntityTransaction` is inactive. When `em.close()` runs, the context tied to this application-managed `EntityManager` ends, and previously managed instances are no longer tracked by that context.

### 5.2. Transaction Starts After Managed Entities Already Exist

```java
EntityManager em = emf.createEntityManager();
try {
    Product product = em.find(Product.class, 42L);

    // Entity is managed yet no resource-local transaction exists.
    System.out.println(em.contains(product));          // true
    System.out.println(em.getTransaction().isActive()); // false

    em.getTransaction().begin();
    System.out.println(em.getTransaction().isActive()); // true

    product.changePrice(new BigDecimal("120.00"));
    em.getTransaction().commit();

    System.out.println(em.getTransaction().isActive()); // false
    System.out.println(em.contains(product));          // can still be true;
                                                       // em's context remains open
} finally {
    em.close();
}
```

In the normal application-managed resource-local model, the persistence context attached to `EntityManager` continues existing once the transaction finishes successfully, as long as `EntityManager` stays open. This is precisely how it differs from **container-managed transaction-scoped contexts** covered next.

Conclusion:

> **A transaction ending does not necessarily end the persistence context.** It depends on the context type and how `EntityManager` is managed.

### 5.3. Using the Same Context for the Next Transaction

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();
    Product product = em.find(Product.class, productId);
    product.changeName("First change");
    em.getTransaction().commit();

    // em is still open; product still belongs to em's context.

    em.getTransaction().begin();
    product.changePrice(new BigDecimal("199.00"));
    em.getTransaction().commit();
} finally {
    em.close();
}
```

This example illustrates an application-managed context spanning **two transactions**. In production systems, that does not mean you should hold one `EntityManager` across multiple user requests or threads. The longer a context lives, the higher the risk of stale state and memory consumption.

## 6. Without a Transaction: Can You Read and Can You Write?

You must distinguish **reading entities**, **modifying Java objects**, and **writing transactions to the database**.

### 6.1. Reading Outside a Transaction

Certain reads such as `find` or `SELECT` queries can run outside a transaction per JPA rules. However, after the read, **whether the result is managed or detached** depends on the persistence context type:

- With an open application-managed resource-local `EntityManager`, the result can reside in that context and be managed.
- With a container-managed transaction-scoped `EntityManager` **without a JTA transaction**, each read may use a temporary context just for that call; the resulting entity usually does not remain managed afterwards.
- With an extended context, the entity can remain managed across method calls even without a transaction.

You cannot infer that "reading outside a transaction" always returns managed entities or always returns detached entities without knowing the **context scope**.

### 6.2. Modifying a Java Object Outside a Transaction

```java
Product product = em.find(Product.class, id);
product.changeName("Changed in Java");
```

Calling `changeName` by itself only modifies Java state. Without a suitable transaction, **there is no commit to confirm changes to the database**. With a long-lived context, changes may stay pending and synchronize when the context later joins a transaction. With detached objects, changes are not automatically written.

Therefore, the safe practice is to **place write operations inside clear transaction boundaries** rather than trying to "edit first, commit whenever."

### 6.3. `flush()` Outside a Transaction

```java
em.flush();
```

Without a proper transaction or when a context has not joined a required JTA transaction, `flush` is not a shortcut to write SQL. The provider may throw `TransactionRequiredException` per JPA rules.

**Do not try to use `flush()` as a substitute for `begin()/commit()` or container transactions.**

## 7. Transaction-Scoped Persistence Context in Jakarta EE

In a Jakarta EE component, an injected `EntityManager` usually has a **transaction-scoped persistence context** by default:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.ejb.Stateless;

@Stateless
public class ProductService {
    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public Product read(Long id) {
        return em.find(Product.class, id);
    }
}
```

Here, `@PersistenceContext` typically provides a **container-managed EntityManager**. The component receives an object to call the API on, while the container decides the actual context and how it binds to the current transaction. The injected `EntityManager` may act as a proxy/contextual reference; do not treat field `em` as proof that one single persistence context was created when the component initialized.

### 7.1. Lifecycle of a Transaction-Scoped Context

A typical flow:

```text
Service method enters JTA transaction T1
       |
       v
First use of EntityManager in T1
       |
       v
Transaction-scoped persistence context bound to T1
       |
       v
find / persist / modify managed entities
       |
       v
Flush and commit T1
       |
       v
Context bound to T1 ends
       |
       v
Entities are no longer managed in the ended context
```

Most service logic should fit cleanly inside a single transaction. Once outside the transaction, do not keep modifying the returned object hoping changes will automatically be saved.

### 7.2. Example with Default EJB Transactions

```java
@Stateless
public class ProductService {
    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public void rename(Long id, String name) {
        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }
        product.changeName(name);
        // Container-managed transaction; flush/commit as appropriate.
    }
}
```

In this example, the EJB method runs by default with transaction attribute `REQUIRED` in a suitable JTA environment. The entity found inside the current transaction is managed, and the provider synchronizes changes when the transaction finishes successfully.

Do not call:

```java
em.getTransaction().begin(); // Wrong coordination style for JTA EntityManager.
em.close();                  // Do not manually close container-managed EntityManager.
```

For a JTA entity manager, transactions are managed by the container; `getTransaction()` is not the API to control JTA transactions and may throw `IllegalStateException`.

### 7.3. Why Can Variable `em` Persist After the Transaction While Entities Are No Longer Managed?

The injected field:

```java
@PersistenceContext
private EntityManager em;
```

can exist for the component's entire lifecycle. However, a **transaction-scoped persistence context** is bound to each JTA transaction, not necessarily living for the lifetime of the object holding field `em`.

Therefore:

> **An `EntityManager` reference remaining usable does not prove the old context still exists.** With a container-managed transaction-scoped EntityManager, calls in different transactions can be routed by the container to different contexts.

## 8. Extended Persistence Context: Managed Entities Surviving Across Transactions

An **extended persistence context** has a longer lifetime than a single transaction, notably in conversational state models like stateful session beans. Entities can remain managed when an interaction step completes with **no active transaction**.

In Jakarta EE, an extended context is usually injected into a **stateful session bean**:

```java
import jakarta.ejb.Stateful;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class ProductEditConversation {
    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    private Product draft;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void open(Long productId) {
        draft = em.find(Product.class, productId);
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void previewName(String name) {
        if (draft == null) {
            throw new IllegalStateException("Conversation not opened");
        }
        draft.changeName(name);
        // No JTA transaction in this method.
        // draft can remain managed in the extended context.
    }

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void save() {
        if (draft == null) {
            throw new IllegalStateException("Nothing to save");
        }
        // Synchronized extended context participates in transaction
        // per JTA/container rules; pending changes are flushed.
    }
}
```

This example demonstrates a stateful conversation across multiple methods, not mandatory advice to use stateful EJBs for every editing form. An extended context requires explicit lifecycle management and conversation cancellation; if the user abandons midway, pending state must not accidentally commit when another transaction participates.

### 8.1. State Across Steps

```text
1. open(productId)
   Transaction: none
   Extended context: exists
   Product: managed in extended context

2. previewName(...)
   Transaction: none
   Extended context: still exists
   Product: managed, new state held in RAM

3. save()
   Transaction: JTA active
   Extended context: participates in transaction
   Flush: synchronizes pending state

4. After save()
   Transaction: ended
   Extended context: may still exist
   Product: can remain managed in that context
```

Highlight: **managed state outlives the transaction**. This is an intentional design capability, yet it also makes applications prone to holding stale state, consuming memory, and encountering conflicts if conversations drag on.

### 8.2. When Is an Extended Context Suitable?

- Multi-step editing flows inside a stateful conversation.
- Systems using stateful components that want to keep an identity map across interactions.
- When clear concurrency, timeout, cleanup, and change-cancellation strategies are in place.

### 8.3. When Should It Not Be Used?

- Typical stateless REST APIs.
- Independent web requests, each of which should open a short transaction.
- Systems with many concurrent requests accessing the same state.
- Very large entity sets or data frequently modified by other users.

`EntityManager` and persistence contexts **are not designed for concurrent use across multiple threads**. Never place an extended `EntityManager` inside a singleton shared among all users.

## 9. How Are Resource-Local and Extended Contexts Similar?

Both an application-managed resource-local `EntityManager` and an extended persistence context can keep managed state across multiple transactions. Yet they are created and join transactions differently.

| Property | Resource-Local Application-Managed | JTA Extended Context |
|---|---|---|
| Common creation | `emf.createEntityManager()` | `@PersistenceContext(type=EXTENDED)` in stateful component |
| Who manages transactions? | Application via `em.getTransaction()` | JTA container / transaction manager |
| Can managed state survive commit? | Yes, while `EntityManager` stays open and tx succeeds | Yes, per extended context lifecycle |
| Can it exist without a transaction? | Yes | Yes |
| Start transaction via `em.getTransaction().begin()`? | Yes | No, because it is JTA |
| Suitable for multi-threaded singleton? | No | No |
| Context lifecycle | Usually tied to application opening/closing `EntityManager` | Tied to extended context/conversational component |

You cannot rely solely on "entities remain managed after commit" to claim the application is using an extended JTA context; a resource-local context shares that trait.

## 10. A Context Not Participating in a Transaction: `SynchronizationType.UNSYNCHRONIZED`

Besides asking *does a context exist?*, JPA also asks *is the context synchronized with a JTA transaction?*

For JTA persistence contexts, you can use:

```java
SynchronizationType.SYNCHRONIZED
SynchronizationType.UNSYNCHRONIZED
```

A **synchronized context** participates in JTA transactions per JPA/container management rules. An **unsynchronized context** does not automatically join merely because a transaction starts; the application must explicitly call `joinTransaction()` when it wants synchronization.

### 10.1. Example of an Extended Unsynchronized Context

```java
import jakarta.ejb.Stateful;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;
import jakarta.persistence.SynchronizationType;

@Stateful
public class DraftEditor {

    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED,
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;

    private Product draft;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void beginEditing(Long id) {
        draft = em.find(Product.class, id);
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void renameDraft(String name) {
        if (draft == null) {
            throw new IllegalStateException("Draft not loaded");
        }
        draft.changeName(name);
    }

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void publish() {
        if (draft == null) {
            throw new IllegalStateException("Draft not loaded");
        }
        em.joinTransaction();
        em.flush();
    }
}
```

**Important:** `joinTransaction()` is called inside a method with a JTA transaction. Before that, the context can still manage `draft` and record Java changes yet **does not automatically flush into a transaction just because a transaction is active on the thread**.

### 10.2. Three States to Distinguish

| Context Exists? | JTA Transaction Active? | Context Joined? | What Can Be Concluded? |
|---|---|---|---|
| Yes | No | No | Can hold managed state; cannot flush writes without a transaction |
| Yes | Yes | No | Thread transaction exists yet pending context state does not auto-sync |
| Yes | Yes | Yes | Context participates in transaction; flush/commit handles pending state per semantics |

This is the strongest proof that **"transaction active" does not mean "persistence context is participating in the transaction."**

### 10.3. The `isJoinedToTransaction()` API

With a JTA EntityManager:

```java
boolean joined = em.isJoinedToTransaction();
```

This method checks whether the EntityManager/context is currently joined to the active transaction. It does not replace general transaction status APIs, and does not prove a specific Java object is managed.

In practice:

```java
if (!em.isJoinedToTransaction()) {
    em.joinTransaction();
}
```

This snippet is only valid when a **valid JTA transaction** exists that the application wants the context to join. Do not call `joinTransaction()` arbitrarily outside a transaction or on a non-JTA EntityManager.

### 10.4. Flushing When Unsynchronized and Not Joined

If a persistence context has not joined a transaction, `flush()` cannot be used to bypass synchronization rules. You must join per JPA rules before synchronizing. In a JTA environment, calling flush before joining can cause `TransactionRequiredException`.

## 11. When Is a Context Created and Ended?

Not every context begins at the exact moment the application obtains an `EntityManager` reference.

### 11.1. Application-Managed `EntityManager`

```java
EntityManager em = emf.createEntityManager();
```

In the application-managed model, `EntityManager` represents a context managed by the application until `close()`. The provider may initialize underlying structures/connections **lazily**; the application should not rely on the constructor having accessed the database.

### 11.2. Container-Managed Transaction-Scoped

```java
@PersistenceContext
EntityManager em;
```

This may be a reference coordinated by the container per the current transaction. The transaction's persistence context normally ends when the transaction ends. If there are multiple methods in different transactions, do not assume they share the same context.

### 11.3. Extended Context

In a stateful conversation, the context is bound to the lifecycle of a component/conversation outliving a transaction. The context ends when the corresponding lifecycle ends or is closed/released per container management.

### 11.4. Does `EntityManager.isOpen()` Tell Whether the Context Is Still Active?

```java
boolean open = em.isOpen();
```

`isOpen()` reports the open/closed status of the called EntityManager per API contract; it **is not** an API checking whether a transaction is active, a SQL connection is open, or entity X is managed. With contextual/container-managed EntityManagers, the lifetime of the proxy and the transaction-bound context do not necessarily align either.

Thus:

```text
em.isOpen() == true
    !=> transaction is active
    !=> SQL connection is being held
    !=> specific Product is managed
    !=> old context from previous request still exists
```

## 12. Diagnostic APIs Must Be Used in the Right Scope

### 12.1. `EntityTransaction.isActive()` Is Only for Resource-Local

```java
EntityTransaction tx = em.getTransaction();
boolean active = tx.isActive();
```

This is appropriate when the application **manages resource-local transactions itself**. When using a JTA container-managed EntityManager, do not call `getTransaction()` to query JTA status; that API is not for JTA.

### 12.2. `EntityManager.contains(entity)` Checks Managed Status

```java
boolean managed = em.contains(product);
```

It checks whether the entity instance belongs to the persistence context corresponding to `em`. Returning `false` does not mean no transaction is active; it simply means that object is not managed in the inspected context, or the context does not hold that object.

### 12.3. `EntityManager.isJoinedToTransaction()` Checks Participation

```java
boolean joined = em.isJoinedToTransaction();
```

Useful with JTA contexts, especially unsynchronized contexts. It is not an API returning "a database transaction is currently active" across every mechanism.

### 12.4. JTA Transaction Status

In a container with Jakarta Transactions, `TransactionSynchronizationRegistry` can be used:

```java
import jakarta.annotation.Resource;
import jakarta.transaction.Status;
import jakarta.transaction.TransactionSynchronizationRegistry;

public class TransactionDiagnostics {
    @Resource
    private TransactionSynchronizationRegistry txRegistry;

    public boolean isJtaTransactionActive() {
        return txRegistry.getTransactionStatus() == Status.STATUS_ACTIVE;
    }

    public boolean hasAssociatedTransaction() {
        return txRegistry.getTransactionKey() != null;
    }
}
```

These two checks are **not strictly equivalent**: a transaction can exist yet already be marked rollback-only or have a status other than `STATUS_ACTIVE`. If the business decision is "can valid write work continue?", handle the rollback-only case rather than merely checking for a transaction key.

### 12.5. With Spring

Spring provides its own diagnostic API:

```java
import org.springframework.transaction.support.TransactionSynchronizationManager;

boolean active =
    TransactionSynchronizationManager.isActualTransactionActive();
```

This reports information about the Spring-managed transaction context, not a Jakarta Persistence method. `isSynchronizationActive()` is also not strictly equivalent to `isActualTransactionActive()`.

**Summary table:**

| Need to Know | Appropriate API / Method | Should Not Use Instead |
|---|---|---|
| Resource-local transaction active? | `em.getTransaction().isActive()` | `em.isOpen()` |
| Is a specific entity managed? | `em.contains(entity)` | `tx.isActive()` |
| Has JTA context joined transaction? | `em.isJoinedToTransaction()` | `em.contains(entity)` |
| JTA transaction status? | `TransactionSynchronizationRegistry`/JTA manager | `em.getTransaction()` |
| Spring-managed transaction active? | `TransactionSynchronizationManager.isActualTransactionActive()` | `EntityManager.isOpen()` |
| Was SQL actually sent? | SQL logging/metrics/provider diagnostics | Inspecting Java object values alone |
| Did transaction commit? | Transaction manager/commit result | Calling `em.flush()` |

## 13. Differences Between `flush`, `commit`, and Context Lifetime

Suppose inside a resource-local context:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("500.00"));

em.flush();
// SQL may have been sent to database inside transaction.
// Transaction is still active.
// product is still managed.

em.getTransaction().commit();
// Transaction is no longer active.
// EntityManager/resource-local context can remain open.
```

Three questions at each point in time:

| Point in Time | Transaction | Context / Managed Entity | Database |
|---|---|---|---|
| After `find` in transaction | Active | Entity managed | May have executed `SELECT` |
| After modifying field, before flush | Active | Entity managed and dirty | Pending changes might not be SQL yet |
| After `flush()`, before commit | Active | Entity managed | SQL may have executed yet uncommitted |
| After resource-local commit | Inactive | Context usually still exists while `em` open | Changes committed if successful |
| After `em.close()` | No longer managed by this `em` | Entity no longer managed in old context | Previously committed data persists |

### Flush Does Not Create a Transaction

```java
em.flush();
```

Is not equivalent to:

```java
em.getTransaction().begin();
em.flush();
em.getTransaction().commit();
```

Flush means **synchronizing with an allowed active transaction**. It does not automatically open and commit a new transaction at the application's whim.

### Commit Does Not Always Close EntityManager

In resource-local:

```java
em.getTransaction().commit();
// em usually stays open; call em.close() when done using it.
```

In JTA transaction-scoped:

```text
Commit JTA transaction
  -> transaction-scoped context bound to tx ends
  -> container-injected EntityManager reference can still be used
     for new transactions
```

In extended JTA:

```text
Commit JTA transaction
  -> extended context can continue existing
  -> entities can remain managed across the conversation
```

That is why there is no single "after commit, all entities become detached" rule across every JPA environment.

## 14. Problems When Modifying Entities Between Two Transactions

### 14.1. Resource-Local Context Retains State Across Transactions

```java
EntityManager em = emf.createEntityManager();
try {
    Product product = em.find(Product.class, 10L);

    // EntityTransaction not started yet, yet product belongs to em's context.
    product.changeName("Draft name");

    em.getTransaction().begin();
    em.getTransaction().commit();
} finally {
    em.close();
}
```

With a long-lived context that joins a transaction later, state changed while no transaction existed can synchronize in the next transaction. However, this is a **source of risk** when code assumes "no transaction means all edits are definitely forgotten."

Good practice is to edit entities only inside explicitly managed transaction boundaries, or use an **independent draft DTO** to hold data until the user clicks "Save."

### 14.2. Transaction-Scoped Context Ends

```java
// Service method 1 (transaction T1)
Product product = em.find(Product.class, id);
return product;
```

When transaction T1 ends and the context bound to T1 is released, `product` returned to another layer is usually detached. Code outside the service:

```java
product.changeName("Changed later");
```

does not automatically trigger database updates. To write, call a new service method that opens a transaction, reloads the managed entity by ID, checks permissions, and applies changes.

### 14.3. Extended Context Can Retain "Draft" State

An extended context can keep pending changes across multiple conversational steps. If a later step accidentally joins a transaction, prior edits can get flushed. Explicitly design **cancel draft** behavior: detach/clear/reload or end the conversation, rather than assuming "not clicking Save automatically wipes edits on managed entities."

## 15. Why Can `em.contains(entity)` Be Misleading?

`contains` only answers a question about one specific instance **at the time of the call** and **within the current EntityManager's context**.

Example:

```java
Product productA = em.find(Product.class, id);
Product productB = new Product("Same title", new BigDecimal("10.00"));

System.out.println(em.contains(productA)); // true
System.out.println(em.contains(productB)); // false
```

Even if `productB` had the same ID as a database row (assuming such an object were constructed), it does not become managed merely due to matching identifiers. A persistence context manages **specific Java instances**, not every object with the same primary key.

### `contains() == true` Does Not Mean Writing Data

In an extended/resource-local context without a transaction:

```java
boolean managed = em.contains(product); // true
boolean active = em.getTransaction().isActive(); // false (resource-local)
```

An entity can be managed and dirty yet have no transaction to commit.

### `contains() == false` Does Not Mean No Transaction Exists

Inside an active transaction:

```java
Product detached = loadFromOlderContext();
boolean managed = em.contains(detached); // false
```

The transaction is still active. If updates are needed, load the managed entity and apply changes, or use `merge` when appropriate. Never use `contains` as a switch for "is a transaction open?"

## 16. `merge` Can Create a Managed Copy in a New Transaction

A web operation receiving data from a previous request may hold a detached entity or DTO. If using `merge`:

```java
em.getTransaction().begin();

Product managed = em.merge(detachedProduct);
managed.changePrice(new BigDecimal("180.00"));

em.getTransaction().commit();
```

**`merge` copies state from the detached instance into a managed instance.** The original `detachedProduct` object itself remains detached; do not treat it as proof that a persistence context adopted the original object.

Two points must be separated:

- **The new transaction** allows committing changes.
- **The current persistence context** manages the object returned by `merge`.

If a detached object holds stale data, merging the whole object can overwrite newer edits from others when `@Version` or suitable concurrency rules are missing. For REST APIs, the safer approach is usually **receiving a DTO, opening a transaction, finding the managed entity, and applying permitted fields**.

## 17. `@Version`: A Context Holding State Is Not Enough to Prevent Conflicts

Two independent persistence contexts can both manage two Java objects representing **the same database row**:

```text
Context A: Product #42, price=100, version=7
Context B: Product #42, price=100, version=7

A in transaction TA: changePrice(120)
B in transaction TB: changePrice(150)
```

Without suitable concurrency control, the later-committing transaction can overwrite the earlier update. `@Version` gives the provider optimistic locking capability:

```java
@Version
private long version;
```

Illustrative SQL:

```sql
UPDATE products
SET unit_price = ?, version = ?
WHERE id = ? AND version = ?;
```

If transaction B tries updating based on an old version, the provider can detect the conflict and throw `OptimisticLockException` at flush/commit.

This illustrates:

- **Persistence context** manages per-instance state.
- **Transaction** coordinates flush/commit/rollback timing.
- **Optimistic locking** detects when other contexts/transactions modified the same data.

Managed state can become **stale** if a context holds entities too long; this is especially relevant with extended contexts and Open EntityManager in View.

## 18. Rollback and Persistence Context: What Remains Usable?

Suppose:

```java
em.getTransaction().begin();
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("999.00"));
em.flush();
em.getTransaction().rollback();
```

On the database side, SQL statements in the transaction are rolled back. However, **Java objects modified in memory** do not automatically revert all fields to pre-transaction values in a portable way the application can rely on.

Example:

```text
Database after rollback: unit_price = 100
Java object still held by code: unitPrice may still = 999
```

Therefore:

1. After rollback, do not assume old managed state still matches the database.
2. With transaction-scoped contexts, the context ends with the transaction.
3. With application-managed or extended contexts, post-rollback state handling must follow lifecycle/provider rules; the safe practice is **not continuing to use a failed object graph as confirmed fresh state**.
4. When needing to proceed, create a clean transaction/context, re-read entities, and apply validated business logic.

Rollback is not equivalent to `refresh()` on every object, nor is it a general undo command for the Java heap.

### Should You Reuse EntityManager After an Exception?

After a serious persistence error or a transaction marked rollback-only, usually roll back, close or release the context per management model, and start new work with a fresh context/transaction. Do not keep trying to `flush` a failed transaction just because `EntityManager.isOpen()` still returns true.

## 19. Where Do `clear`, `detach`, `refresh`, and `close` Take Effect?

These APIs are easily confused with transaction boundaries:

| API | Meaning for Persistence Context | Automatically Commits Transaction? |
|---|---|---|
| `em.detach(entity)` | That entity is no longer managed | No |
| `em.clear()` | Detaches all managed entities | No |
| `em.refresh(entity)` | Reloads managed entity state from database | No |
| `em.close()` | Closes application-managed EntityManager | Must not be treated as commit |
| `em.flush()` | Synchronizes pending changes to DB inside transaction | No |
| `tx.commit()` | Confirms resource-local transaction | Yes, if successful |
| JTA commit | Confirms JTA-managed transaction | Yes, if successful |

### 19.1. `clear()` Does Not Close the Transaction

```java
em.getTransaction().begin();

Product product = em.find(Product.class, id);
product.changeName("Draft");

em.clear();
// product is detached. Pending changes may be discarded.
// Transaction is still active.

em.getTransaction().commit();
```

`clear()` is not like rollback. It alters entity management state. If pending changes must be kept before clearing, `flush()` appropriately first. Yet even `flush()` before clear does not mean commit.

### 19.2. `refresh()` Does Not Open a Write Transaction

```java
Product product = em.find(Product.class, id);
em.refresh(product);
```

`refresh` reloads database state into a managed entity, potentially overwriting unflushed changes. Transaction/locking requirements for `refresh` depend on context type and lock mode. Do not use refresh as a way to "save" an entity.

### 19.3. `close()` Is Not a Transaction Manager

With an application-managed `EntityManager`:

```java
em.close();
```

After closing, that EntityManager can no longer be used for persistence operations. For unfinished transactions, properly handle rollback/commit before releasing resources. Do not rely on close to automatically commit pending changes.

With a container-managed EntityManager injected via `@PersistenceContext`, the container manages its lifecycle; the application usually **must not call `close()` itself**.

## 20. Spring `@Transactional` and Open EntityManager in View

In Spring applications, transaction boundaries are usually declared as:

```java
@Service
public class ProductService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changePrice(Long id, BigDecimal newPrice) {
        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }
        product.changePrice(newPrice);
    }
}
```

With `JpaTransactionManager`/typical Spring-managed JPA transactions, the persistence context is bound to the transaction scope via Spring management. When the service method exits normally, the transaction manager handles flush/commit per configuration.

### 20.1. `@Transactional` Does Not Turn a Java Object into a Transaction

The annotation applies to **method execution scope when the interceptor/proxy actually runs**. Calling a `@Transactional` method from the same object (self-invocation) under default Spring proxying may bypass the interceptor and **fail to open a new transaction** as expected.

Example:

```java
@Service
public class ExampleService {
    public void outer() {
        inner(); // Self-invocation can bypass transaction interceptor.
    }

    @Transactional
    public void inner() {
        // Does not automatically have a transaction if called via this.inner().
    }
}
```

Therefore, when seeing "entity was not flushed even though method has `@Transactional`," check whether a transaction was actually active rather than only reading the annotation in source code.

### 20.2. Open EntityManager in View (OSIV)

Some Spring Web applications enable Open EntityManager in View, often called **OSIV** or **Open Session in View** when using Hibernate. The idea is keeping an `EntityManager`/persistence context bound to the web request **beyond the service transaction boundary** so lazy associations can be accessed during response rendering.

Diagram:

```text
HTTP request starts
  |
  |-- OSIV opens/binds EntityManager/context
  |
  |-- Controller calls @Transactional service
  |       |
  |       |-- Transaction active
  |       |-- Load/modify entities, flush and commit
  |       |
  |       '-- Transaction ends
  |
  |-- Controller/serializer can still access lazy data
  |   via open context, even with no service transaction
  |
  '-- HTTP request ends, OSIV closes EntityManager/context
```

This is a very common example of **a persistence context remaining alive after the transaction has ended**.

### 20.3. Risks of OSIV

- Controllers/serializers can unintentionally trigger database queries outside the business transaction.
- On-demand lazy loads easily cause N+1 queries.
- Data fetched at different points during the same request may not come from the same snapshot.
- Context lives longer than the transaction, extending retention of managed state.
- Code mutating entities during rendering can produce hard-to-control pending state.
- Do not rely on OSIV to update data outside service transactions.

A better alternative for REST APIs is usually **accessing the database only inside the service transaction**, returning a DTO/projection containing all data the response needs. Enabling or disabling OSIV should be decided based on framework, application type, and performance requirements; do not apply a single rigid rule to every project.

## 21. What Does Spring `@Transactional(readOnly = true)` Mean?

```java
@Transactional(readOnly = true)
public ProductDetails readProduct(Long id) {
    // Read and map entity to DTO.
}
```

`readOnly = true` is a **Spring transaction hint/configuration**. Depending on the transaction manager and JPA provider, it may affect flush mode, dirty checking, or request a read-only database transaction. However, do not assume it is an **absolute barrier** preventing any write SQL across every system.

Conversely, an existing persistence context does not prove a read-only method is inside a **write transaction**. If data modification is required, use a service method with a proper write transaction and verify execution behavior.

### Querying Transactions with the Appropriate API

```java
boolean active =
    TransactionSynchronizationManager.isActualTransactionActive();
```

This is a Spring-specific diagnostic. It can help spot self-invocation or methods running outside transactions, yet it does not tell whether a specific entity belongs to the current persistence context. For that, check `em.contains(entity)` within the appropriate context scope.

## 22. Distinguishing Transaction-Scoped from Application-Managed EntityManager in Web Apps

A REST endpoint typically executes:

```text
HTTP request
  -> Controller
  -> Service @Transactional
  -> Repository / EntityManager
  -> Commit
  -> Response DTO
```

In this model, transactions are short and entities are not returned outside for further edits. However, if an application manually creates and holds an `EntityManager` inside a long-lived object:

```java
class UnsafeRepository {
    private final EntityManager em;

    UnsafeRepository(EntityManagerFactory emf) {
        this.em = emf.createEntityManager();
    }
}
```

and reuses that instance for multiple requests, the context can persist longer than intended. It also risks multi-threaded access because `EntityManager` is not thread-safe.

**Never store an application-managed EntityManager in a singleton shared across all requests.** If managing contexts manually, open/close explicitly per unit of work with proper transaction boundaries; otherwise let the container/Spring manage per scope.

### A Safe Resource-Local Pattern

```java
public void updatePrice(EntityManagerFactory emf, long id, BigDecimal price) {
    EntityManager em = emf.createEntityManager();
    try {
        em.getTransaction().begin();

        Product product = em.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }
        product.changePrice(price);

        em.getTransaction().commit();
    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

In this example, each call has its own EntityManager and transaction, so managed instances are not held longer than needed.

## 23. Native SQL and Bulk JPQL: Transaction Writes Without Context Updating Objects

The opposite scenario is also common: **the transaction is active and SQL changed the database, yet the persistence context still holds stale state**.

Suppose:

```java
em.getTransaction().begin();

Product product = em.find(Product.class, 42L);

em.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

// product may still have active=true in RAM.

em.getTransaction().commit();
```

JPQL bulk updates/deletes **go straight to the database**, do not dirty-check individual instances, and do not automatically synchronize managed entities already loaded in the context. Therefore:

- An active transaction and successful bulk SQL do not mean managed Java objects were refreshed.
- An existing context does not mean data inside it immediately reflects every change made by native SQL/bulk queries.
- You can `flush` before bulk operations if pending state must be preserved, and `clear/refresh` or read in a new context afterwards when needed.

### An Intentional Workflow

```java
em.getTransaction().begin();

em.flush(); // Synchronize pending changes in context.

int updated = em.createQuery(
        "update Product p set p.active = false " +
        "where p.unitPrice = :zero"
    )
    .setParameter("zero", BigDecimal.ZERO)
    .executeUpdate();

em.clear(); // Detach all managed entities, avoiding stale state.

em.getTransaction().commit();
```

`clear()` has broad impact: it detaches the entire context, not just the products updated in bulk. If subsequent code needs managed entities, reload them or design a separate transaction/context. With a provider's second-level cache, you must also understand invalidation policies rather than assuming `clear` wipes every application-wide cache.

## 24. Queries and Flush Mode When Context Participates in a Transaction

JPA has `FlushModeType.AUTO` and `FlushModeType.COMMIT`.

### `AUTO`

```java
em.setFlushMode(FlushModeType.AUTO);
```

When a context participates in a transaction, the provider must ensure query results stay consistent with pending changes that could affect the query per specification semantics. The provider may flush before the query or use another suitable mechanism. This does not mean every query must generate SQL UPDATEs before SELECTs.

### `COMMIT`

```java
em.setFlushMode(FlushModeType.COMMIT);
```

The provider may defer flushing until commit; the effect of pending changes on query results prior to commit **is unspecified** by JPA. If business logic relies on SQL aggregate results reflecting recent edits, flush appropriately or reorganize the flow.

### Do Not Use Flush Mode to "Open a Transaction"

```java
em.setFlushMode(FlushModeType.AUTO);
```

This **does not** start a transaction and does not turn detached entities into managed ones. Flush mode only tunes **when synchronization happens** inside a context/transaction that can validly synchronize.

With an unsynchronized context that has not joined, never treat `AUTO` as an automatic transaction-joining command; synchronizing requires obeying `joinTransaction()`.

## 25. Lazy Loading Outside a Transaction: Context Lifetime Is Only Part of the Story

Suppose an entity has an association:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
```

If a transaction-scoped context ends and the entity detaches:

```java
PurchaseOrder order = service.findOrder(id);
int count = order.getLines().size();
```

With Hibernate, accessing an uninitialized lazy collection after the session/context closes usually causes `LazyInitializationException`. JPA does not standardize an exception with that exact name across all providers; the general principle is that a detached entity **cannot arbitrarily ask an old closed context to load data**.

Conversely, if the context **remains open** after the service transaction ends (e.g., extended context or OSIV), a lazy load may be served by the provider even though the business transaction is no longer active, depending on environment capabilities and rules.

Yet from that you cannot infer "if lazy loading works, writing data works." Lazy loading is about **reading through a context**; committing changes is about **transaction + synchronization**.

### Recommended Solution for APIs

Proactively fetch needed data inside the transaction:

```java
List<OrderLineRow> rows = em.createQuery(
        "select new example.api.OrderLineRow(" +
        "l.id, l.sku, l.quantity) " +
        "from OrderLine l where l.order.id = :orderId " +
        "order by l.id",
        OrderLineRow.class
    )
    .setParameter("orderId", orderId)
    .setMaxResults(50)
    .getResultList();
```

`OrderLineRow` in the example is an application-defined DTO type with a matching constructor. Using intentional projections or fetch plans frees responses from depending on an open persistence context during serialization.

## 26. A Long-Lived Context Can Hold Stale Data

A persistence context guarantees managed instance identity within its scope, yet **does not continuously refresh every object whenever another transaction commits**.

Example:

```text
Extended context A reads Product #42, price=100
Transaction B in another context changes price to 150 and commits
Extended context A still holds Product #42, price=100
```

When code in A calls:

```java
Product product = em.find(Product.class, 42L);
```

the provider may return the existing managed instance already in the context instead of re-fetching from the database. Do not assume `find` always issues a fresh SELECT or automatically applies commits from other transactions.

To refresh state when valid:

```java
em.refresh(product);
```

However, `refresh` can overwrite pending changes on the entity. If the context holds an unsaved draft, calling refresh indiscriminately can lose user-entered data. Consider concurrency, `@Version`, optimistic locking, and multi-step editing UX.

### Why Is "Just Keeping EntityManager Open for Speed" Dangerous?

- The identity map can retain many entities and increase memory usage.
- Stale data may fail to reflect commits from other transactions.
- Dirty state can accumulate outside transactions and flush unexpectedly later.
- Concurrent requests sharing one EntityManager are unsafe.
- Long-lived contexts make lifecycle bugs hard to reproduce.

Therefore, extended contexts should only be used when **long lifetime is a genuine business requirement**.

## 27. Multiple Threads and Different Transactions

An HTTP request, a service method, a JTA transaction, a JDBC connection, and a persistence context are **five distinct concepts**.

Example:

```text
HTTP Request A
  @Transactional service method
    JTA transaction T1
    Persistence context PC1

HTTP Request B
  @Transactional service method
    JTA transaction T2
    Persistence context PC2
```

Even when two requests call the same singleton Spring service, they must not share an application-managed `EntityManager` stored in a shared mutable field. Container/framework-injected EntityManager proxies are designed for their respective management models, while an application-managed EntityManager **is not thread-safe**.

### Transaction Propagation Does Not Always Match Context Scope Either

In Spring, propagations like `REQUIRED` and `REQUIRES_NEW` govern transactions:

- `REQUIRED` usually joins the current transaction or creates a new one.
- `REQUIRES_NEW` requests an independent transaction per Spring semantics, potentially suspending the outer transaction.

When propagation switches transactions, the bound/synchronized context can also change depending on the framework and transaction manager. Do not hold a managed entity from an outer transaction and assume you can operate on it in an inner transaction's context as the same identity map.

To cross boundaries, pass **IDs or DTOs**, then reload entities in the appropriate transaction.

## 28. Common Misconceptions

| Misconception | Why Wrong or Incomplete? | Correct Understanding |
|---|---|---|
| "Having an `EntityManager` means a transaction is active." | EntityManager/context can exist outside a transaction | Check transaction status via transaction manager API |
| "Active transaction means the entity I hold is managed." | Entity may be detached/new; context may not even exist yet | Use `contains` with the instance in the right context |
| "After commit, every entity becomes detached." | Resource-local or extended contexts can survive commit | Depends on persistence-context scope |
| "`em.isOpen()` true means previous request's context remains." | Container-managed EM reference may be a proxy | Examine how context is bound per transaction |
| "`em.contains` true means I can flush." | Managed state can exist without a transaction or before joining | Requires valid transaction and synchronization |
| "Active JTA transaction means unsynchronized context auto-flushes." | Unsynchronized context does not auto-join | Call `joinTransaction()` deliberately |
| "Without a transaction there can be no managed entities." | Extended/resource-local contexts can hold managed state | Separate context lifetime from transaction |
| "Flush commits data." | Flush sends pending SQL inside the transaction | Commit confirms; rollback can undo |
| "Rollback resets every Java field to old values." | Java heap is not a transaction snapshot | Discard failed state / reload in clean context |
| "`find` always reads the latest row." | Identity map may return old managed instance | `refresh` or new context when appropriate |
| "Seeing lazy loading work means a transaction is active." | Open context may allow reads outside a transaction | Loading and write transactions are separate concerns |
| "Calling `merge` commits." | Merge copies state; does not confirm a transaction | Needs transaction/flush/commit |
| "After bulk update, managed objects auto-update." | Bulk JPQL bypasses context | Refresh/clear or re-read |
| "Spring `@Transactional` annotation always ran." | Self-invocation and proxy/config can affect it | Verify interceptor / actual transaction status |
| "OSIV keeps the transaction open for the whole HTTP request." | OSIV may keep context open after service transaction closes | Distinguish context lifetime from transaction boundary |

## 29. Diagnostic Flowchart: "Entity Changed Yet Database Did Not Update"

```mermaid
flowchart TD
    A["Entity modified yet DB unchanged"]
    B{"Is object managed in current context?"}
    C["Load managed entity or merge intentionally"]
    D{"Is a valid write transaction active?"}
    E["Establish transaction boundary"]
    F{"Has JTA context joined?"}
    G["Call joinTransaction if unsynchronized"]
    H{"Are fields/associations persistently mapped with right owning side?"}
    I["Fix mapping / sync both sides"]
    J["Flush / commit and observe SQL"]
    K{"SQL error or rollback?"}
    L["Handle constraint, lock, rollback"]
    M["Re-read in new context/transaction"]

    A --> B
    B -- No --> C --> D
    B -- Yes --> D
    D -- No --> E --> F
    D -- Yes --> F
    F -- No --> G --> H
    F -- Yes --> H
    H -- No --> I --> J
    H -- Yes --> J
    J --> K
    K -- Yes --> L
    K -- No --> M
```

This flowchart is a mental model, not literal check code for every EntityManager type. For resource-local contexts, "joined JTA?" does not apply as in JTA; for synchronized contexts in normal transactions, the provider/container handles joining per rules.

### Practical Checklist of Questions

1. In which transaction/context was `Product` loaded?
2. Is `em.contains(product)` true in the operating context?
3. Does the method actually have an active transaction or only an annotation?
4. If JTA unsynchronized, has the context joined?
5. Is the changed field persistently mapped? Is `updatable=false` or `@Transient` set?
6. For bidirectional relationships, was the owning side updated?
7. Was SQL `UPDATE` emitted at flush/commit?
8. Did the transaction roll back or get marked rollback-only?
9. Were there optimistic locking/constraint/deadlock errors?
10. When checking the database, are you reading through the same context holding stale state?

Answering all ten prevents misguided fixes such as "sprinkling `em.flush()` everywhere" or "switching every relationship to EAGER" when the real cause is an inactive transaction or a detached entity.

## 30. Practice Exercise 1: Context Exists Yet Transaction Is Inactive

Use a `RESOURCE_LOCAL` persistence unit and `Product` entity:

```java
EntityManager em = emf.createEntityManager();
try {
    System.out.println("tx=" + em.getTransaction().isActive());

    Product product = em.find(Product.class, id);
    System.out.println("managed=" + em.contains(product));

    em.getTransaction().begin();
    product.changePrice(new BigDecimal("80.00"));
    em.getTransaction().commit();

    System.out.println("tx=" + em.getTransaction().isActive());
    System.out.println("managed=" + em.contains(product));
} finally {
    em.close();
}
```

**Questions:**

1. Why does `tx=false` not immediately make `managed=false` while EntityManager stays open?
2. After commit, why can the same `EntityManager` still manage `product`?
3. What changes after `em.close()`?

**Takeaway:** transactions and application-managed persistence contexts have distinct lifecycles.

## 31. Practice Exercise 2: Two JTA Transaction-Scoped Methods

Create a stateless service with default `@PersistenceContext` and two methods:

```java
@Stateless
public class ProductService {
    @PersistenceContext
    private EntityManager em;

    public Product load(Long id) {
        return em.find(Product.class, id);
    }

    public void rename(Long id, String newName) {
        Product product = em.find(Product.class, id);
        product.changeName(newName);
    }
}
```

Execute two independent calls from a client. Check:

- Do the two calls share the same JTA transaction?
- Which context might the container bind to each call?
- Does the entity returned from `load` remain managed when the caller modifies fields outside the transaction?
- Is the right way to save a new name editing the returned object or calling `rename` inside a transaction?

**Takeaway:** an injected EntityManager reference can outlive the transaction-scoped contexts it coordinates.

## 32. Practice Exercise 3: Unsynchronized Context

Create a stateful component with:

```java
@PersistenceContext(
    type = PersistenceContextType.EXTENDED,
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
```

Try:

1. Load an entity in a step without a transaction.
2. Modify state inside the same extended context.
3. Start a JTA transaction in another method **without calling `joinTransaction()` yet**.
4. Check `em.isJoinedToTransaction()`.
5. Call `em.joinTransaction()` inside an active transaction.
6. Flush and commit, then read back in another context.

**Takeaway:** context exists, transaction exists, and context joined are three independent states to distinguish.

## 33. Practice Exercise 4: Rollback and Java State

```java
EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Product product = em.find(Product.class, id);
    BigDecimal original = product.getUnitPrice();
    product.changePrice(original.add(new BigDecimal("50.00")));
    em.flush();

    em.getTransaction().rollback();

    // Do not use the failed product object as committed data.
} finally {
    em.close();
}

EntityManager verify = emf.createEntityManager();
try {
    Product reloaded = verify.find(Product.class, id);
    System.out.println(reloaded.getUnitPrice());
} finally {
    verify.close();
}
```

**Question:** Why can `flush` execute SQL yet `find` in a fresh context still return the old price? After rollback, why should you stop trusting the modified Java object `product`?

**Takeaway:** rollback controls the database transaction; it does not turn every Java field into an automatic reverse snapshot.

## 34. Practice Exercise 5: Spring OSIV and Lazy Associations

In a Spring Web application:

1. Create a `PurchaseOrder` entity with `@OneToMany(fetch=LAZY)`.
2. Load the order in a `@Transactional` service and return the entity.
3. In the controller/serializer, try reading the lazy collection.
4. Compare behavior with OSIV enabled/disabled in a supported configuration.
5. Replace returning the entity with a DTO built inside the transaction and observe query count.

**Question:** When a lazy collection can be read after service commit, does that prove the transaction is still active? Why do DTOs usually give better control over SQL and persistence lifecycles?

**Takeaway:** OSIV can extend a context outside a transaction, yet it is not a transaction design for writes.

## 35. Self-Check Questions

**1. Does an already created `EntityManager` mean `EntityTransaction` is active?**

No. With a resource-local EntityManager, you can create `em` and read entities while `em.getTransaction().isActive()` still returns `false`.

**2. Are persistence context and EntityManager the same concept?**

No. EntityManager is the API/access object; persistence context is the environment managing entities and state. With a container-managed EntityManager, the same reference can bind to different contexts across transactions.

**3. Must a managed entity always reside inside an active transaction?**

No. Resource-local or extended persistence contexts can continue managing entities without an active transaction.

**4. If a transaction is active, is a Java entity definitely managed?**

No. That entity might be transient or detached; a transaction does not automatically put every object into a persistence context.

**5. Does a transaction-scoped context usually survive JTA commit?**

The context bound to the transaction normally ends when the transaction ends. However, the injected container-managed EntityManager reference can still be used for new transactions.

**6. Can a resource-local `EntityManager` keep managed entities across multiple commits?**

Yes, as long as the application-managed EntityManager stays open and transactions finish successfully. That does not mean you should use the same EntityManager across multi-threaded requests.

**7. What requirement does an extended context solve?**

It allows retaining managed state across multiple interaction steps and multiple transactions within the same conversation, with a context lifetime longer than a single transaction.

**8. Does `SynchronizationType.UNSYNCHRONIZED` auto-join JTA transactions?**

No. An unsynchronized context requires `joinTransaction()` to participate in a suitable JTA transaction before synchronizing.

**9. Does `em.contains(entity)` check whether a transaction is active?**

No. It checks whether the entity instance is managed inside the inspected EntityManager's context.

**10. Does `em.isOpen()` prove a database transaction is active?**

No. Nor does it prove a connection is being held or a specific entity is managed.

**11. For a JTA EntityManager, should you use `em.getTransaction().isActive()`?**

No. `getTransaction()` is for resource-local EntityManagers; with JTA, use the transaction manager or appropriate JTA APIs to determine status.

**12. Does `em.flush()` automatically open and commit a transaction?**

No. It synchronizes pending state within a suitable transaction; it can throw an exception if there is no transaction or the context has not joined.

**13. After flush, do other transactions definitely see the changes?**

No. Visibility depends on database isolation and commit; flush has not confirmed the transaction.

**14. After rollback, do values in Java objects definitely revert to old values?**

No. Do not continue using a failed object graph as committed state; reload in a clean context.

**15. Why might `find` in an extended context not read the latest data?**

Because the identity map can return a previously loaded managed instance. `refresh`/fresh contexts and concurrency controls must be used intentionally.

**16. Why can bulk JPQL updates make managed entities stale?**

Because bulk operations update the database directly without automatically synchronizing individual Java instances in the context.

**17. Does Spring OSIV keep a transaction open throughout an HTTP request?**

Not necessarily. OSIV can keep the EntityManager/context open during rendering after the service transaction has ended.

**18. Does `@Transactional(readOnly = true)` guarantee no write statement can execute?**

Not as an absolute portable barrier; it is a Spring hint/configuration whose effects depend on the transaction manager/provider/database.

**19. If you need to know whether a context has joined a JTA transaction, which API do you use?**

`em.isJoinedToTransaction()`. If using an unsynchronized context with a suitable transaction, you may need `em.joinTransaction()`.

**20. What is a safe transaction boundary for a REST update?**

The controller receives data, the service opens a transaction, loads the managed entity by ID, verifies permissions and invariants, modifies state, lets the provider flush/commit, and returns a DTO; never stretch an application-managed EntityManager across multiple requests.

## 36. Summary

**Persistence context and transaction serve two different purposes.** The persistence context manages entity identity and Java state so JPA can dirty-check and synchronize; the transaction defines the database's write, commit, rollback, and isolation scope. The two usually cooperate inside a service method, yet **have no mandatory one-to-one lifecycle relationship**.

Principles to remember:

1. **An `EntityManager` still being usable does not mean a transaction is active.** With a container-managed EntityManager, an injected reference does not necessarily represent the same context across multiple transactions either.
2. **Managed entities can exist without a transaction**, especially with application-managed resource-local or extended persistence contexts.
3. **A transaction can already be active before a persistence context is created**, and a JTA unsynchronized context can exist without having joined a transaction.
4. **`em.contains()` checks if an entity is managed; `EntityTransaction.isActive()` checks a resource-local transaction; `isJoinedToTransaction()` checks JTA participation.** Do not substitute one for another.
5. **Transaction-scoped contexts usually end when the transaction ends**, whereas resource-local and extended contexts can span multiple transactions.
6. **`flush()` is not `commit()`.** Flushed SQL can still roll back, and an open context does not guarantee all state was synchronized.
7. **Rollbacks, bulk JPQL, and long-lived contexts can all leave Java state out of sync with the database.** Reload or manage refresh/clear/identity and versions deliberately.
8. **Place clear transaction boundaries around write operations**, limit EntityManager lifetimes, and avoid sharing an application-managed context across multiple requests or threads.

By separating the three questions — *does a context exist*, *is a transaction active*, and *is the context participating in that transaction* — learners gain a much sharper understanding of JPA behavior in Java SE, Jakarta EE, and Spring, and can resolve many common bugs involving dirty checking, lazy loading, flushing, stale state, and uncommitted data.
