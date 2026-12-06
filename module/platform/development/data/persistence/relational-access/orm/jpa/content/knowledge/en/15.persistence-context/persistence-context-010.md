# Handling Long-Lived Contexts and Potentially Stale Data in JPA

## 1. The Problem: In-Memory Entities Can Differ from Current Database Data

In **Jakarta Persistence (JPA)**, applications work with Java objects managed by an `EntityManager`. When an entity is loaded, JPA places it into the **persistence context** and tracks its state. This keeps object representations consistent within a unit of work and enables *dirty checking*.

However, the database can be concurrently updated by another transaction, another application, a background process, a direct SQL statement, or a batch job. An entity loaded earlier **does not automatically become the latest database snapshot** simply because time passes.

For example:

```text
Time           Session A / EntityManager A        Session B / Database
-----------    -------------------------------    ----------------------------
10:00          find(Product, 42)
               -> name = "Java Book"
               -> entity is managed

10:01                                             UPDATE products
                                                  SET name = 'Jakarta Book'
                                                  WHERE id = 42;
                                                  COMMIT

10:02          find(Product, 42) again
               -> may still receive same object
               -> name = "Java Book"

10:03          displays stale data
               even though database already has "Jakarta Book"
```

This is **stale data** — data in memory that is outdated compared to a newer version committed to the database.

A more serious risk is a **lost update**: a user acts on stale data and saves changes, potentially overwriting someone else's valid update if no conflict-detection mechanism is present.

This lesson clarifies:

- Why long-lived persistence contexts can retain stale state.
- How to distinguish **transaction-scoped** and **extended persistence contexts**.
- When to use `refresh()`, `clear()`, `detach()`, or a new entity manager.
- Why `flush()`, `@Transactional`, and isolation levels do not automatically solve every scenario.
- How to use **`@Version` and optimistic locking** to prevent losing updates.
- How to structure long multi-request workflows without keeping an `EntityManager` open too long.

## 2. What Does the Persistence Context Do?

### 2.1. Identity Map and First-Level Cache

A persistence context is the set of entity instances currently managed by JPA. Within the same persistence context, for a specific entity identity, the provider maintains **one managed instance representing that identity**.

Suppose:

```java
Product first = em.find(Product.class, 42L);
Product second = em.find(Product.class, 42L);

System.out.println(first == second); // true, within the same context
```

The second `find()` may not issue a new `SELECT` because the entity is already managed. This is a manifestation of the **first-level cache**, tied to the persistence context.

This mechanism brings benefits:

1. Ensures code in the same context sees the same managed object for the same entity identity.
2. Enables the provider to detect attribute changes and generate SQL `UPDATE`s upon synchronization.
3. Avoids repeatedly loading the same entity within a unit of work.
4. Preserves relationships among managed entities in the same object graph.

Yet it is also the source of **stale data** issues: a new `find()` call **is not necessarily a fresh read request to the database**.

### 2.2. A Managed Entity Is Not a "Live" SQL Connection

A managed Java entity is **an in-memory object**, not a live cursor continuously pointing at a SQL row.

```text
Database row                         Persistence context
products.id = 42                     managed Product #42
name = "Jakarta Book"                name = "Java Book"
version = 8                          version = 7
```

When the database changes externally, the provider has no obligation to continuously monitor and auto-update managed objects. To get fresh data, the application must use appropriate reading and synchronization strategies.

### 2.3. Entity States to Distinguish

| State | Meaning | Implication for Stale Data |
|---|---|---|
| **New/transient** | New object, not yet managed/persisted. | No corresponding DB row to auto-update. |
| **Managed** | Object belongs to persistence context; provider tracks changes. | Can become stale when DB is modified outside context. |
| **Detached** | Object has an identity yet is no longer managed in current context. | Values are only an old snapshot; editing object does not auto-write DB. |
| **Removed** | Entity marked for deletion. | Should not be treated as data for normal updates. |

An entity becomes detached upon calling `detach()`, `clear()`, closing the appropriate entity manager, or after certain persistence context lifecycle transitions. A detached entity is **not automatically fresher** than a managed entity; it is simply no longer tracked in that context.

## 3. Two Concepts to Separate: Transaction Lifetime and Persistence Context Lifetime

A common misconception is thinking **when a transaction ends, every entity in memory will automatically be reloaded**. That is not true for every kind of persistence context.

### 3.1. Transaction-Scoped Persistence Context

With a **transaction-scoped persistence context**, the context is primarily bound to the transaction scope as managed by JPA/container. After the transaction ends, entities managed by that context usually become detached when the transaction-scoped context ends.

Typical example in Jakarta EE:

```java
@Stateless
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    public Product find(Long id) {
        return em.find(Product.class, id);
    }
}
```

A `@PersistenceContext` injection without specifying `type` defaults to **`PersistenceContextType.TRANSACTION`**. The container provides a context matching the running transaction; do not imagine the `em` field as a single physical entity manager held to cache every entity across all requests.

In a Spring Data JPA application, the common pattern is also processing one unit of work inside a transaction/service method, though actual lifecycle is configured by Spring and **not all behavior is identical to container-managed Jakarta EE**.

### 3.2. Extended Persistence Context

An **extended persistence context** is a context that can survive across **multiple transactions**. Previously loaded entities can remain managed in the same context after the current transaction ends, until the context's lifecycle ends or entities are detached/cleared.

Example in the Jakarta EE model using a stateful session bean:

```java
@Stateful
public class EditingConversation {

    @PersistenceContext(type = PersistenceContextType.EXTENDED)
    private EntityManager em;

    // Business methods belonging to the same conversation.
}
```

In real source code, import `jakarta.ejb.Stateful`, `jakarta.persistence.PersistenceContext`, `jakarta.persistence.PersistenceContextType`, and `jakarta.persistence.EntityManager`.

An extended context can be useful for a long **business conversation** spanning multiple data-entry steps. Yet precisely because it retains entities longer, it easily holds onto values that have become stale.

### 3.3. Application-Managed EntityManagers Can Also Be Long-Lived

In Java SE or when explicitly creating an entity manager:

```java
EntityManager em = emf.createEntityManager();
```

The context bound to this `em` exists until the entity manager is closed or state-management operations remove entities from the context. If an application retains `em` inside an overly long-lived object, entities can remain managed across multiple transactions/resource-local operations.

Thus, stale-data issues do not happen only with the `EXTENDED` annotation. **Keeping an application-managed `EntityManager` open long** creates similar risks.

### 3.4. Comparison Table

| Aspect | Transaction-Scoped Context | Extended Context / Long-Lived EntityManager |
|---|---|---|
| Typical lifetime | Bound to a single transaction unit. | Can span multiple transactions. |
| Entities after a transaction ends | Usually become detached when transaction-scoped context ends. | Can stay managed while context stays alive. |
| Re-reads DB on every request? | Depends on each request having a new context, L2 cache, and isolation. | Not necessarily; context may return old object. |
| Memory | Usually released sooner. | Can accumulate many managed entities. |
| Suitable for | Ordinary CRUD, short requests/services. | Tightly managed business conversations. |
| Risks | Detached data, update conflicts, lazy loading after context. | Stale state, unintended dirty checking, memory growth, multi-step conflicts. |

**Transaction and persistence context are not the same thing.** A transaction determines the consistency and commit/rollback scope of database changes; a persistence context manages the identity and state of Java entity instances.

## 4. Timeline: Why Does a Second `find()` Still See Stale Data?

Suppose two contexts A and B both work with `Product#42`.

```text
               Context A                    Context B / Database
                 |                                |
t0:              | find(Product, 42)              |
                 |   name = "Blue Pen"            |
                 |   version = 3                  |
                 |                                |
t1:              |                                | BEGIN
                 |                                | find(Product, 42)
                 |                                | setName("Red Pen")
                 |                                | COMMIT
                 |                                | name = "Red Pen"
                 |                                | version = 4
                 |                                |
t2:              | find(Product, 42)              |
                 | returns same managed object    |
                 | name = "Blue Pen"              |
                 | version = 3                    |
                 |                                |
t3:              | refresh(product)               |
                 | name = "Red Pen"               |
                 | version = 4                    |
                 v                                v
```

If `Context A` has `Product#42` managed, calling `find` does not necessarily re-query the database. JPA preserves object identity within the context; a JPQL query returning an entity with the same identity also typically uses the existing managed instance rather than silently overwriting all its fields.

### 4.1. Do Not Confuse `find()` with "Latest SELECT"

```java
Product p1 = em.find(Product.class, 42L);

// Another transaction committed a name change.

Product p2 = em.find(Product.class, 42L);
System.out.println(p1 == p2); // true if still in same context
```

Because `p1` and `p2` are the same object, they have the same in-memory state. This holds even when the second statement sits in a different business step using **the same extended context**.

### 4.2. Why Is Running a JPQL Query Also Insufficient?

```java
Product product = em.createQuery(
    "SELECT p FROM Product p WHERE p.id = :id",
    Product.class
)
.setParameter("id", 42L)
.getSingleResult();
```

Even if the provider executes SQL to identify the row, when returning an entity identity already managed in the context, the result still relates to the **existing managed instance**. Do not treat executing a JPQL query as a promise that the provider will overwrite all stale state on an already-managed entity.

If the application **needs to resynchronize the entity from the database**, explicitly choose `refresh()` or create a fresh context according to consistency requirements.

## 5. Stale Read and Lost Update Are Two Different Problems

### 5.1. Stale Read: Displaying Outdated Data

A user opens the product edit page at 09:00:

```text
price = 100000
version = 7
```

At 09:05, another staff member updates the price to `120000` and commits. If the first user keeps reading an entity already sitting in an extended context, they may continue seeing `100000`.

This is a **stale read**, affecting displayed information, reports, or business decisions.

### 5.2. Lost Update: Overwriting Someone Else's Change

Two users read the same initial record:

```text
Database: name="Book A", price=100000

User 1 reads: name="Book A", price=100000
User 2 reads: name="Book A", price=100000

User 2 sets price=120000, COMMIT.

User 1 edits name="Book B" on the old form,
resubmits both name="Book B" and price=100000.
```

If the service saves the entire form without conflict control, price `120000` can be overwritten back to `100000`. That is a **lost update**.

In practice, a JPA provider may update only columns detected as changed, yet **you must not rely on a provider's SQL UPDATE style to protect business integrity against every lost update**. Standard protection is **optimistic locking with `@Version`**, or an equivalent concurrency control mechanism.

### 5.3. Updates Can Still Be Lost Without a Stale Read

Even if every request creates a new entity manager, a form left open in a browser for 20 minutes still holds **stale client-side data**. If the API accepts that form and overwrites the database without checking versions, lost updates still happen.

Therefore, distinguish:

- **Freshness:** when reading, are you observing reasonably recent data?
- **Concurrency safety:** when writing, do you prevent edits based on an outdated version from overwriting others?

`refresh()` helps address certain **freshness** situations. `@Version` helps detect many **concurrent modification** situations. The two mechanisms complement each other.

## 6. Example Entity with `@Version`

To illustrate clearly, use a `Product` entity:

```java
package com.example.catalog;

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
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected Product() {
        // No-arg constructor for JPA.
    }

    public Product(String name, BigDecimal price) {
        rename(name);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = newName.trim();
    }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "newPrice");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
        this.price = newPrice;
    }
}
```

`@Version` declares the entity's **version attribute**. The JPA provider manages this value to support **optimistic locking**: on update, it can verify that the version in the database still matches the version the entity is using.

Illustrative DDL:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    price DECIMAL(15, 2) NOT NULL,
    row_version BIGINT NOT NULL
);
```

Initial value and increment behavior depend on provider/storage strategy, so do not assume every provider starts at 0 or 1 in all scenarios. **The application must not manually increment `version` in setters**; the provider is responsible for tracking and updating it.

A `Long` version is a common choice; JPA supports an appropriate set of version data types per the specification. Place **one version attribute** in a consistent mapping location within an entity hierarchy.

## 7. `EntityManager.refresh()`: Reloading State for a Managed Entity

### 7.1. What Does `refresh()` Do?

When an entity is **managed**, `refresh(entity)` asks the provider to fetch current state from the persistence store and replace the entity's state per mapping:

```java
Product product = em.find(Product.class, 42L);

// Data may have been modified by another transaction.

em.refresh(product);
System.out.println(product.getName());
```

After a successful refresh, attributes are updated to the state read by the provider, including the version value if mapped. **The `product` object remains the managed instance in the same context**; you do not need to replace the Java reference.

### 7.2. `refresh()` Can Discard Unsaved Changes

This is the single most important risk:

```java
Product product = em.find(Product.class, 42L);

product.rename("Name the user just edited");

// If unflushed/uncommitted, refreshing can overwrite
// the edited state with state fetched from the database:
em.refresh(product);
```

If database state is still `"Old Name"`, refreshing can discard the newly edited in-memory name. That is why **you do not call `refresh()` out of habit before every read**.

Before refreshing, decide:

1. Does the entity hold user edits that should not be discarded?
2. Should those edits be saved, discarded, or reconciled?
3. Does the current transaction allow seeing the newly committed version?
4. Do you want to refresh the entire entity or just read a single value?

`refresh()` is usually appropriate when the application **intentionally wants to drop current state and fetch database state again**, for instance right before displaying a fresh review screen, or after an out-of-JPA operation updated data without needing to preserve unflushed edits.

### 7.3. `refresh()` Is Not for Detached Entities

```java
Product detached = ...; // Does not belong to current context.
em.refresh(detached);   // Not valid usage.
```

JPA requires the entity being refreshed to be **managed** in an appropriate context; calling it on a detached object can throw `IllegalArgumentException`.

If a detached object is only for display, the simpler approach is usually **opening a new entity manager, calling `find` by ID, and building a fresh DTO**. Do not rush to `merge` just to read data.

### 7.4. `refresh()` Is Subject to Transaction Isolation

Even when calling refresh, **observable data still depends on transaction isolation**. For instance, a transaction at repeatable-read/snapshot isolation may continue seeing an old snapshot on re-read, depending on the database and MVCC mechanism.

Therefore:

> `refresh()` asks the provider to reload from the persistence store within the current transaction; it is **not a "bypass all isolation and read the globally latest state" button**.

If the goal is observing commits from other transactions, a useful strategy is ending the old read transaction and opening a new transaction/context at an appropriate isolation level.

### 7.5. Example Re-Reading with a Resource-Local Transaction

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        Product product = em.find(Product.class, productId);

        // Call only once you decide local state may be dropped
        // or explicit DB synchronization is needed.
        em.refresh(product);

        System.out.println(product.getName());
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

Using a transaction expresses a clear consistency boundary. Depending on entity manager type, transaction type, lock mode, and provider, some read operations may be allowed outside a transaction; do not infer from the example that every JPA app must begin a transaction just to call `find()`.

## 8. `clear()`, `detach()`, and `close()`: Removing State from the Context

`refresh()` is not always needed. Sometimes the best approach is **stopping management of old objects** and using a fresh context.

### 8.1. `clear()` — Detach All Entities in the Context

```java
Product oldProduct = em.find(Product.class, 42L);

// No longer want to retain old managed state:
em.clear();

// A subsequent lookup can create a new managed instance:
Product reloaded = em.find(Product.class, 42L);
```

`clear()` detaches **all managed entities** currently in the context and discards pending unsynchronized changes in the context. If unflushed edits exist, they can be lost.

Notes:

- `oldProduct` is not deleted from Java memory immediately; it merely stops being managed.
- `oldProduct` still retains old state if code holds a reference to it.
- `reloaded` is not necessarily the same object as `oldProduct`.
- `clear()` **does not delete SQL data** and **does not commit transactions**.
- `clear()` does not mean invalidating the provider's shared second-level cache.

### 8.2. `detach(entity)` — Detach Only One Entity

```java
Product oldProduct = em.find(Product.class, 42L);

em.detach(oldProduct);

Product reloaded = em.find(Product.class, 42L);
```

`detach` requests separating only the specified entity from the context; impact on associations with `DETACH` cascade still depends on mapping. Use when only one managed entity needs removing from the context, rather than dropping managed state of all other entities.

Like `clear()`, detaching an entity with unflushed changes can prevent those changes from being written to the database.

### 8.3. `close()` — Ending an Application-Managed EntityManager

```java
EntityManager em = emf.createEntityManager();

try {
    // A short unit of work.
} finally {
    em.close();
}
```

Closing an application-managed entity manager is explicit resource cleanup. Once closed, do not continue using the entity manager as an active context; returned entities are no longer auto-tracked by that context.

With a container-managed `EntityManager` injected via `@PersistenceContext`, the application **must not manually close the injected entity manager**; the container manages its lifecycle. Distinguish the two cases to avoid lifecycle errors.

### 8.4. Quick Selection Table

| Operation | Main Effect | When Suitable | Warning |
|---|---|---|---|
| `em.refresh(entity)` | Reloads state of **one managed entity** from persistence store. | Need to reload entity and agree to drop unsaved local state. | Can overwrite edits in progress. |
| `em.detach(entity)` | Removes one entity from context. | No longer want to manage that entity. | Unflushed changes may be lost; object remains stale. |
| `em.clear()` | Detaches all managed entities. | End of a processing block or after bulk update. | Discards unflushed pending changes; does not clear L2 cache. |
| `em.close()` | Ends application-managed EntityManager. | After unit of work; prevents keeping context too long. | Do not use on container-managed injected EntityManager. |
| Create new `EntityManager` | Creates a fresh persistence context. | New request needing fresh snapshot; reduces L1 staleness. | L2 cache and isolation still need consideration. |
| `em.flush()` | Syncs changes **from context to DB** inside transaction. | Want pending SQL executed, detect errors early. | Not a refresh operation; does not commit. |

## 9. `flush()` Is Not a Solution for Refreshing Data

`flush()` and `refresh()` move in two opposite directions:

```text
                Persistence context
                  managed Product
                      /     \
                     /       \
                flush()    refresh()
                   |           ^
                   v           |
                  Database / Persistence store
```

- **`flush()`**: synchronizes context changes down to the database, usually in an active transaction.
- **`refresh()`**: retrieves state from the persistence store to update a managed entity.

If `Product` is stale, calling `flush()` does not guarantee making it fresh. On the contrary, if the entity was modified, flush can write **stale state or values derived from stale state** down to the database. Hence versioning/locking is required.

### 9.1. `FlushModeType.AUTO` and `COMMIT`

```java
em.setFlushMode(FlushModeType.COMMIT);
```

Flush mode affects **when the provider synchronizes pending changes**:

- `AUTO`: provider guarantees execution matching query semantics and flushes at needed points.
- `COMMIT`: prioritizes synchronizing at commit; effect of unflushed changes on certain queries may be unspecified per JPA rules.

**Flush mode does not control the freshness of managed entities.** Switching to `COMMIT` is not a way to handle stale reads and does not replace optimistic locking.

### 9.2. A Committed Transaction Does Not Mean the Context Is Empty

With an extended context, after commit, managed entities can **remain inside the context**. If another transaction updates the database afterward, those entities can become stale even though the previous transaction committed successfully.

That is why you must inspect the **context's lifetime** as well, not just check whether code called `commit()`.

## 10. Example Reproducing Stale State Between Two EntityManagers

The snippet below depicts a scenario with **two application-managed EntityManagers** accessing the same record. Assume a `Product` already exists with key `productId` and `name = "Blue Pen"`.

```java
EntityManager longLived = emf.createEntityManager();
EntityManager writer = emf.createEntityManager();

try {
    // Context A loads Product#id.
    Product held = longLived.find(Product.class, productId);
    String oldName = held.getName();

    // Context B updates the record and commits.
    EntityTransaction tx = writer.getTransaction();

    try {
        tx.begin();
        Product changing = writer.find(Product.class, productId);
        changing.rename("Red Pen");
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }

    // Context A still manages the same loaded object:
    Product same = longLived.find(Product.class, productId);

    System.out.println(held == same);          // true
    System.out.println(same.getName());         // May still be "Blue Pen".

    // Actively refresh; no local changes need keeping.
    EntityTransaction readTx = longLived.getTransaction();
    try {
        readTx.begin();
        longLived.refresh(held);
        readTx.commit();
    } catch (RuntimeException ex) {
        if (readTx.isActive()) {
            readTx.rollback();
        }
        throw ex;
    }

    System.out.println(held.getName());         // "Red Pen" per example.
} finally {
    writer.close();
    longLived.close();
}
```

**Example assumptions:** only `writer` modifies the record, the first transaction commits successfully, and the refresh transaction sees that commit under database isolation. `@Version` on `Product` helps protect conflicting updates; in this example context A did not edit the entity before refreshing.

The conclusion from the example is not "call refresh after every find". The conclusion is: **context A is entitled to keep stale state until the application decides to resynchronize or end it**.

### 10.1. Why Should `longLived` Not Be Kept in a Singleton?

`EntityManager` and persistence contexts are not designed as a shared entity store for all requests/threads. `EntityManager` is **not safe for concurrent access across threads**. Keeping it in a singleton or static variable can cause:

- Mixing state across multiple requests/users.
- Contention and race conditions.
- Prolonged stale data.
- Memory leaks from retaining too many managed entities.
- Hard-to-control transaction lifecycles.
- Exceptions and broken context state leaking to other requests.

An `EntityManagerFactory` is normally shared and long-lived; **`EntityManager`s should have controlled scopes**.

## 11. Extended Persistence Context Used for a Business Conversation

### 11.1. Benefits and Trade-Offs

A long profile-entry wizard may have steps:

```text
Step 1: open customer profile
Step 2: edit name
Step 3: edit contact info
Step 4: review
Step 5: confirm save
```

If the same extended persistence context is retained across steps, entities can stay managed and changes accumulate in memory. This simplifies certain complex object graph cases yet brings additional risks:

- Someone else might edit the data between step 1 and step 5.
- Temporary changes might be flushed unintentionally if the context joins a transaction.
- Long-lived memory and lifecycles must be cleaned up if the user cancels or the session expires.
- Risk of the same conversation being accessed concurrently across multiple tabs/requests.

**An extended persistence context does not mean one SQL transaction stays open throughout the wizard.** Holding a transaction while the user thinks increases lock duration, database resource usage, and timeout risks.

### 11.2. Jakarta EE Sketch with a Stateful Session Bean

In Jakarta EE, a classic case supporting extended context is a **stateful session bean**:

```java
import jakarta.ejb.Stateful;
import jakarta.ejb.Remove;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;
import jakarta.persistence.SynchronizationType;

@Stateful
public class ProfileWizard {

    @PersistenceContext(
        type = PersistenceContextType.EXTENDED,
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;

    private CustomerProfile profile;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void open(Long id) {
        profile = em.find(CustomerProfile.class, id);
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void changeDisplayName(String newName) {
        if (profile == null) {
            throw new IllegalStateException("Profile not opened");
        }
        profile.changeDisplayName(newName);
    }

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void save() {
        if (profile == null) {
            throw new IllegalStateException("Profile not opened");
        }

        em.joinTransaction();
        em.flush();
    }

    @Remove
    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void finish() {
        // Container ends the stateful bean's lifecycle.
    }
}
```

This is an **illustration of annotations and lifecycle**, assuming `CustomerProfile` is an entity with `@Id`, `@Version`, and an appropriate `changeDisplayName` method, registered in the persistence unit.

Meaning:

- `PersistenceContextType.EXTENDED`: context lives for the stateful bean's lifecycle, instead of just one transaction.
- `SynchronizationType.UNSYNCHRONIZED`: context does not automatically join every running transaction; the application explicitly calls `joinTransaction()` when ready to synchronize.
- `NOT_SUPPORTED`: opening/editing draft steps run outside container-managed transactions.
- `REQUIRED`: the save step runs in a transaction; the provider can flush managed entity changes after joining.
- `@Remove`: ends the conversation/stateful bean when the context no longer needs retaining.

**Important note:** Once an unsynchronized context joins a transaction, there are Jakarta Persistence/container rules binding it to subsequent transactions; do not treat it as an arbitrary "write on/off switch". In real projects, lifecycle design, commit error handling, timeouts, passivation, retries, and authorization must align with the container used.

If conflicting edits occurred during the wizard, `save()` failing due to optimistic locking must be handled by **re-reading and resolving conflicts**, not silently overwriting the database's newer version.

### 11.3. When Should You Avoid Extended Context?

For most REST/stateless CRUD apps:

- Requests execute quickly.
- UI sends DTOs/commands.
- Service opens a short transaction.
- Repository finds the entity in a fresh context.
- Service updates only fields needing change.
- Commits and closes the context.

This approach is usually simpler and safer than keeping an extended context per user session.

If a form lasts several minutes, **storing draft DTOs on the client/session** (or a separate versioned draft) is a common option. There is no need to retain hundreds of managed entities simply because the user has not clicked "Save" yet.

## 12. Controlling Concurrent Updates with `@Version`

### 12.1. What Does Optimistic Locking Solve?

Optimistic locking assumes most transactions do not conflict; instead of holding long database locks, it detects whether the data version changed before updating.

With `Product`:

```text
Database: id=42, name="Blue Pen", row_version=5

Context A loads: version=5
Context B loads: version=5

B edits name="Red Pen"
B commits -> database version=6

A edits price based on state version=5
A commits -> detects version is no longer 5
          -> OptimisticLockException / rollback
```

Illustrative SQL a provider might use:

```sql
UPDATE products
SET name = ?, price = ?, row_version = 6
WHERE id = 42 AND row_version = 5;
```

If no row still has `id = 42 AND row_version = 5`, the update matches zero rows; the provider detects the conflict and reports an optimistic lock error. Actual SQL can vary in version incrementing, updated columns, and detection timing.

**Optimistic locking does not auto-merge two users' changes.** It **detects conflicts** so the application can choose a safe handling path.

### 12.2. When Can `OptimisticLockException` Surface?

Optimistic locking errors can appear when:

- Calling `em.flush()`.
- Calling `tx.commit()`.
- Calling `merge()` on a detached entity with a stale version, depending on provider/check timing.
- A lock/read operation requires version verification.

Do not wrap only `persist()` or a single setter line expecting every conflict to be caught there. At transaction boundaries, the exception may be wrapped by transaction/provider exceptions.

After a conflict, the transaction has usually rolled back or is no longer safe to continue. You should **end the current unit of work and open a fresh context/transaction** to obtain the latest state and guide the user through conflict resolution.

### 12.3. Do Not Manually Edit Version Fields

```java
// Wrong in principle:
product.setVersion(product.getVersion() + 1);
```

The JPA provider owns `@Version` management. The application should treat the version value solely as a **version-identification token**, not mutate it to "bypass" conflict checks.

For systems that cannot use `@Version`, other forms of concurrency control can be considered, though they must be designed explicitly; do not assume an `updatedAt` field automatically replicates all version semantics.

## 13. Long Web Forms: Carrying Version from Read to Save

A long wizard does not require keeping an extended context. An easier-to-operate design is a **DTO containing version**.

### 13.1. Data DTO Sent to the Client

Example Java record:

```java
public record ProductEditView(
    Long id,
    String name,
    BigDecimal price,
    Long version
) {}
```

When opening the edit screen, the service returns:

```json
{
  "id": 42,
  "name": "Blue Pen",
  "price": 100000.00,
  "version": 5
}
```

In real Java/APIs, monetary amounts should be serialized according to exact precision conventions (such as appropriate JSON numbers or decimal strings per the API contract); the JSON above illustrates payload structure only.

The client sends a command:

```json
{
  "id": 42,
  "name": "Blue Pen New Edition",
  "price": 120000.00,
  "expectedVersion": 5
}
```

The service does not merely look up by ID and overwrite every field. It verifies **the version the user read**.

### 13.2. Service Updating in a Fresh Context

```java
public void updateProduct(
        EntityManagerFactory emf,
        Long productId,
        String newName,
        BigDecimal newPrice,
        Long expectedVersion
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Product product = em.find(Product.class, productId);
        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        if (!Objects.equals(
                product.getVersion(),
                expectedVersion
        )) {
            throw new IllegalStateException(
                "Data has changed; please reload before saving"
            );
        }

        product.rename(newName);
        product.changePrice(newPrice);

        // Optimistic locking errors may be detected at flush
        // or commit depending on provider.
        em.flush();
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
```

The example requires importing `jakarta.persistence.*`, `java.math.BigDecimal`, and `java.util.Objects`.

There are **two layers of control**:

1. **Checking `expectedVersion`** catches immediately upon opening the transaction that the form was based on stale data.
2. **JPA's `@Version`** is still necessary to detect another transaction updating **after the check** yet **before this transaction commits**.

Checking only `expectedVersion` while omitting `@Version` still leaves a **race condition**. Two requests can both see the version still matches and then both update; database-level optimistic locking closes that race window.

### 13.3. Returning a Conflict to the Client

In HTTP APIs, a common design returns status **409 Conflict** when updating based on an old version. You can use **412 Precondition Failed** when the system uses HTTP `If-Match`/ETag to represent versions and the precondition fails.

Upon conflict, the application can display:

```text
The product was modified by someone else.

Version you opened:
  Name: Blue Pen
  Price: 100000

Current version:
  Name: Red Pen
  Price: 120000

Your change:
  Name: Blue Pen New Edition

Options:
  - Review latest data
  - Re-apply changes on top of new version
  - Cancel
```

Do not automatically retry by fetching the new version and **overwriting with the entire old payload**, because that behavior turns a detected conflict into a lost update.

### 13.4. Update Only Fields the User Actually Modified

If a form only edits `name`, do not always submit and overwrite the old `price` unless required by the API. Targeted updates reduce the risk of unintended changes, yet **do not replace version checks** when two people edit the same field or related invariants.

If using PATCH, clearly define semantics for absent fields, explicit `null` fields, and validation. If using PUT to replace the entire resource, versioning/ETags or appropriate concurrency control is even more critical.

## 14. `merge()` Is Not "Fetch Latest and Smart-Merge"

When an entity is **detached**, JPA provides `merge()`:

```java
Product detached = ...; // From an old context.

Product managed = em.merge(detached);
```

`merge()` copies the detached entity's state onto a corresponding managed instance (or creates/places one into the managed context per JPA semantics) and returns **the managed instance**. The `detached` object passed in **still does not become managed simply by calling merge**.

### 14.1. Why Does Merge Easily Cause Issues with Stale Data?

Suppose a detached object was created from earlier data:

```text
detached Product:
  name="Blue Pen"
  price=100000
  version=5
```

Meanwhile the database was updated to version 6. If the service calls merge, optimistic locking must be enforced using the entity's version, and the provider can report a conflict. Without versioning or if version mapping fails to work as expected, copying stale state onto the managed object can overwrite newer data.

Therefore:

- `merge()` **does not guarantee picking the newest field from two versions**.
- `merge()` is not a business conflict-resolution mechanism.
- `merge()` should not be used merely to read the latest data.
- Do not take a detached entity with many fields straight from a browser and merge it whole blindly.

For web forms, the safer approach is usually **reading the fresh entity in a short transaction, checking version, and applying the command to allowed attributes**.

### 14.2. Use the Return Value of Merge

```java
Product managed = em.merge(detached);

// Subsequent edits should act on managed:
managed.rename("New valid name");
```

Do not rely on:

```java
em.merge(detached);
detached.rename("Further edited name"); // Detached object is not auto-tracked.
```

If the context closes afterward, `managed` also becomes detached. Object and context lifecycles must always be clearly understood.

## 15. Pessimistic Locking: When Database Lock Protection Is Needed

Optimistic locking fits most web forms, where users think for a while and conflicts are relatively rare. In certain short-transaction operations with high contention, applications can use **pessimistic locking**.

For example:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(
        Product.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(new BigDecimal("125000.00"));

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

Imports require `jakarta.persistence.LockModeType` and `java.math.BigDecimal`.

Depending on provider/database, `PESSIMISTIC_WRITE` typically requests a DB lock restricting concurrent updates until the transaction ends. Related lock modes include `PESSIMISTIC_READ` and `PESSIMISTIC_FORCE_INCREMENT` under their applicable conditions.

**Do not hold a pessimistic lock while a user fills out a form for 10 minutes.** That turns user think-time into database lock hold time, easily causing:

- Lock timeouts.
- Deadlocks.
- Reduced throughput.
- Unnecessary blocking of other transactions.

Pessimistic locking belongs in **short transactions** executing a narrow business operation. For long sessions, optimistic locking + versions and conflict resolution usually fit better.

### 15.1. Optimistic Locking via API

In addition to `@Version`, JPA supports lock modes such as `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT` to request version checking/incrementing per standard semantics:

```java
Product product = em.find(Product.class, id);
em.lock(product, LockModeType.OPTIMISTIC);
```

Specific lock mode usage depends on transactions, entity type, business needs, and the database. `OPTIMISTIC_FORCE_INCREMENT` should not be used as a "refresh data" button; it relates to version control when locking entities.

## 16. JPQL Bulk UPDATE/DELETE and Native SQL Can Make the Context Stale Immediately

Sometimes no other user's transaction is needed: **the application itself** can update the database via bulk statements, bypassing managed entities held in the context.

### 16.1. Bulk JPQL Update Does Not Directly Sync Managed Instances

For example:

```java
Product product = em.find(Product.class, 42L);

int updated = em.createQuery(
    """
    UPDATE Product p
    SET p.price = :price
    WHERE p.id = :id
    """
)
.setParameter("price", new BigDecimal("155000.00"))
.setParameter("id", 42L)
.executeUpdate();

// product.getPrice() may still hold the old price.
```

JPQL bulk updates operate directly on persistence data and **do not automatically synchronize state of already-managed entities** like normal dirty checking. Per-entity version checking/incrementing is also **not automatically applied like a normal entity update** for every bulk update statement.

Therefore, be especially careful updating tables with `@Version`: default bulk updates can bypass normal entity version rules unless the update statement is explicitly designed for them.

### 16.2. Common Workflow: Flush Before, Clear After

When a bulk operation is needed inside the same transaction:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    // Synchronize managed changes confirmed to be kept.
    em.flush();

    int count = em.createQuery(
        """
        UPDATE Product p
        SET p.price = :newPrice
        WHERE p.id IN :ids
        """
    )
    .setParameter("newPrice", new BigDecimal("150000.00"))
    .setParameter("ids", productIds)
    .executeUpdate();

    // Do not retain managed instances that may now be stale.
    em.clear();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Meaning:

1. `flush()` before bulk update helps prevent pending entity changes from accidentally overwriting bulk results. Use only if pending changes **are accepted**; otherwise cancel or handle them per business rules.
2. Bulk update runs directly against the DB.
3. `clear()` detaches existing managed entities so subsequent reads do not return stale state from L1.
4. The transaction still must commit for the bulk update to become durable.

**Important:** `clear()` can discard unflushed changes; do not copy this pattern mechanically into a transaction editing other entities. Placing bulk operations in a separate entity manager is often easier to control.

### 16.3. Native SQL Has the Same Issue

```java
em.createNativeQuery(
    "UPDATE products SET price = ? WHERE id = ?"
)
.setParameter(1, new BigDecimal("150000.00"))
.setParameter(2, 42L)
.executeUpdate();
```

Managed `Product#42` in the context does not auto-update just because native SQL modified the row. Database triggers, stored procedures, and other applications can produce the same state.

If native SQL outside JPA modifies version columns or other data, unify a concurrency control mechanism so JPA transactions do not misjudge versions.

## 17. First-Level Cache, Second-Level Cache, and Query Cache Differ

### 17.1. First-Level Cache Is Bound to the Persistence Context

```text
EntityManager / Persistence Context A
  Product#42 -> object A (loaded state)

EntityManager / Persistence Context B
  Product#42 -> object B (state may differ)
```

Each context holds its own managed instances. `em.clear()` affects L1 of **the calling context**, not clearing every cache of every entity manager.

### 17.2. Second-Level Cache Is Shared at Provider/Factory Scope

Some providers offer a **second-level cache (L2)**, usually sharing read state across multiple contexts of the same persistence unit/entity manager factory, per configuration.

```text
EntityManager A -- L1 A --+
                          +--> L2 shared cache --> Database
EntityManager B -- L1 B --+
```

When using a new entity manager, the new L1 starts empty. Yet reads can still pull from L2 if caching is enabled and the provider allows it. In multi-node environments or when external apps update the DB directly, L2 coherence/invalidation must be explicitly designed.

### 17.3. `CacheRetrieveMode.BYPASS` Does Not Bypass Managed Entities Already in L1

JPA provides cache retrieve modes to control shared cache usage:

```java
EntityManager em = emf.createEntityManager();

try {
    em.setProperty(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    );

    Product product = em.find(Product.class, productId);
} finally {
    em.close();
}
```

With a fresh context, this can be useful to request **bypassing the shared cache** for reads per provider/JPA semantics. However, it **does not mean bypassing a managed instance already existing in the same persistence context**.

If an entity is already managed and stale:

```java
Product old = em.find(Product.class, productId);

// Setting shared-cache BYPASS here does not force old
// to reload from the database automatically:
em.setProperty(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product again = em.find(Product.class, productId);
```

`again` can still be the exact same `old` from L1. For true synchronization, consider `refresh` or an appropriate fresh context.

### 17.4. Evicting Shared Cache Differs from Clearing Persistence Context

With shared cache via `EntityManagerFactory`:

```java
emf.getCache().evict(Product.class, productId);
```

This operation asks to evict an entry from the shared cache per JPA API if the provider supports that cache. It **does not automatically detach or refresh** a `Product#id` currently managed in another entity manager.

| Tool | Primary Scope of Impact |
|---|---|
| `em.refresh(product)` | State of managed product in current context. |
| `em.clear()` | All managed instances of current context. |
| `em.detach(product)` | Specified entity (and related cascades if any). |
| `emf.getCache().evict(Product.class, id)` | L2/shared cache entry for specified identity. |
| `CacheRetrieveMode.BYPASS` | Policy for retrieving from shared cache, not an L1 clear command. |

Query cache is another provider-supplied mechanism: it can cache query results/ID sequences, not synonymous with a managed entity cache, and has its own invalidation rules. Do not treat "caching enabled" as a single monolithic concept.

## 18. Transaction Isolation and Stale Data

Even when the persistence context holds no old object, database isolation still affects **what data a transaction can see**.

### 18.1. Concurrency Phenomena

| Phenomenon | Example | Mechanism to Examine |
|---|---|---|
| Dirty read | One transaction sees another transaction's uncommitted change. | Database isolation, normally prevented by READ COMMITTED or higher depending on system. |
| Non-repeatable read | Same transaction reads a row twice and sees different values due to another commit. | Database isolation, snapshot/MVCC/lock behavior. |
| Phantom read | Two queries with same condition return different row sets due to another transaction's insert/delete. | Isolation and range/predicate locking, depending on DB. |
| Stale managed state | JPA retains old object in L1 despite DB change. | Persistence context lifecycle, `refresh`/`clear`/fresh context. |
| Lost update | Change based on stale data overwrites another's change. | `@Version`, locking, transactions, and conflict handling. |

### 18.2. Higher Isolation Does Not Make Managed Objects Auto-Reload

For instance, using `REPEATABLE_READ` intentionally keeps a stable snapshot inside a transaction. Meanwhile, the persistence context also maintains its own identity map.

These two layers are independent:

```text
Java layer:      JPA Persistence Context / L1 managed state
                           |
                           v
Database layer:  Transaction isolation / MVCC / locks
                           |
                           v
                 Committed database rows
```

Changing the isolation level does not automatically call `em.refresh()`. Conversely, `em.refresh()` is not permitted to bypass snapshot limits imposed by the database on the transaction.

### 18.3. Do Not Keep a Transaction Open Across User Think-Time

Holding a database transaction open from when the user opens a form until they click Save 20 minutes later increases:

- Connection or transaction resource hold time.
- Lock contention.
- MVCC snapshot retention and cleanup impact.
- Timeout/rollback risk.
- Difficulty scaling with concurrent users.

Instead, split workflows into:

```text
GET /products/42/edit
  -> short read transaction
  -> DTO {id, name, price, version}
  -> close context

User edits in browser
  -> no transaction held open

PUT /products/42
  -> short write transaction
  -> read fresh entity + check expectedVersion
  -> update, flush, commit
  -> return success or conflict
```

This solves "long conversations" **without needing long transactions or long-lived managed contexts**.

## 19. Designing with Spring: Notes on `@Transactional` and Open EntityManager in View

In Spring projects, developers easily encounter a longer-lived context than expected when **Open EntityManager in View** (OEIV, or OSIV for Hibernate Session) is active.

This mechanism can keep the entity manager attached to a request so views/serializers can access lazy associations after the service transaction ends. However:

- Keeping the entity manager through view rendering **does not mean keeping the business transaction**.
- Some lazy loads may issue SQL after the service transaction has already completed, depending on framework/provider mechanics and config.
- An object graph may retain already-loaded state while other parts are accessed later.
- API serialization can trigger unpredictable queries or N+1 issues.
- Do not treat OEIV as an extended persistence context design for multi-request wizards.

For REST APIs, a predictable organization is usually:

1. Service methods define explicit transactions.
2. Queries fetch all needed data.
3. Map entities to DTOs inside the context scope.
4. Return DTOs; do not let serializers traverse managed entity graphs outside services.
5. Never store `EntityManager`/JPA Sessions in HTTP sessions or singletons.

If the system uses `@Transactional(readOnly = true)`, remember it is metadata/a hint for the framework and transaction/provider layer; **it does not automatically mean every entity is refreshed from the DB**, nor does it solve lost updates.

## 20. Managing Memory in Long-Lived Persistence Contexts

A persistence context stores managed entities, state, and metadata for dirty checking. If an application imports hundreds of thousands of records in **one continuous context**, memory usage can rise dramatically.

### 20.1. Batch Processing and Controlled `flush()/clear()`

In a transactional batch task persisting new entities:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    int count = 0;
    for (Product product : productsToImport) {
        em.persist(product);
        count++;

        if (count % 100 == 0) {
            em.flush();
            em.clear();
        }
    }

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

Meaning:

- `flush()` synchronizes pending changes before detaching entities.
- `clear()` prevents the context from retaining entities already sent to the DB forever.
- `commit()` is the step confirming the transaction.

This is only a context-management sketch for batching; for large data volumes, also consider chunked transactions, JDBC batching, `IDENTITY` overhead, error recovery, ID generators, cascades, and memory limits.

**Do not clear before flushing** if you want to keep unwritten changes. And if entity references are held outside the loop, after `clear()` they are detached; further edits will not auto-sync into the current transaction.

### 20.2. Releasing Contexts of Business Conversations

If genuinely using an extended context, establish policies for:

- When the conversation begins and ends.
- How uncommitted state is handled if the user cancels the wizard.
- How objects and resources are released upon request/session timeouts.
- Limits on how many entities/collections are loaded in the context.
- Never sharing one context across multiple users.
- Never using the same `EntityManager` concurrently across multiple threads.

In systems with stateful session beans, the container manages corresponding resource lifecycles, yet the application must still design conversation termination and error recovery logic.

## 21. Workflow for Diagnosing a Stale-Data Bug

Suppose a user reports:

> "I updated the product price on screen A, yet screen B still displays the old price."

Diagnose in sequence:

### Step 1: Confirm Whether Data Actually Committed

Screen A might have only called `flush()` before the transaction rolled back. Check transaction boundaries and commit outcome before concluding screen B is stale.

### Step 2: Check Whether B Uses the Same Persistence Context

If B holds onto the same `EntityManager`/extended context or an earlier managed object, `find()` can return old state from L1.

### Step 3: Check Whether Data Is a Stale Detached DTO/Entity

If B stores a DTO in an HTTP session or browser state, even if the DB updated, JPA does not auto-refresh that DTO. A re-fetch strategy from the backend is needed.

### Step 4: Check L2 Cache / Query Cache

If B uses a fresh entity manager yet still sees old prices, inspect provider caching, cross-node consistency, invalidation, and cache policies when direct SQL is present.

### Step 5: Check Database Isolation / Replica

B may be reading on an old transaction snapshot or a **read replica with replication lag**. In this case, refreshing JPA L1 does not guarantee reading the latest commit.

### Step 6: Check Bulk Updates / Native SQL

A JPQL bulk update or out-of-JPA SQL can modify the database without updating existing managed instances. Locate where bulk statements run and check the service's flush/clear flow.

### Step 7: Design the Fix for the Specific Bug Type

| Cause | Resolution |
|---|---|
| Stale managed entity in long-lived context | `refresh` where appropriate; or end context and re-read in a fresh context. |
| Stale client form preparing to write | Pass version from read time; verify and use `@Version` on update. |
| Bulk update left context stale | Control flush/clear or use a separate context. |
| Stale L2 cache | Configure cache/invalidation, BYPASS, or appropriately scoped evict. |
| Snapshot isolation retaining old read | End transaction and read in a new transaction under suitable isolation. |
| Replica out of sync | Consider read-after-write policies, routing reads to writer/primary when needed. |
| EntityManager kept alive too long | Shorten lifecycle; use per-request/transaction contexts instead of singletons. |
| Two users making conflicting updates | Optimistic locking, return conflict, and resolve changes. |

## 22. Anti-Patterns to Avoid

### 22.1. Keeping `EntityManager` in a Static Variable

```java
// Do not do this:
public class EntityManagers {
    public static final EntityManager EM =
            emf.createEntityManager();
}
```

An application-wide shared entity manager is not thread-safe, retains long-lived state, and shares transactions/contexts improperly. **Share `EntityManagerFactory`; create/inject `EntityManager` per appropriate scope**.

### 22.2. Refreshing Every Entity Right Before Every Getter

```java
public String getName(Product product) {
    em.refresh(product);
    return product.getName();
}
```

This can wipe out pending changes, generate unnecessary SQL, and fail to solve concurrency issues after the read point. Refresh intentionally, rather than turning getters into hidden DB queries.

### 22.3. Calling `clear()` to Fix Every Bug

```java
em.clear();
```

Can discard unflushed state of other entities. Clear is a context-wide operation affecting all managed entities; if only one entity needs handling, consider refresh/detach or a fresh context without destroying state in progress.

### 22.4. Merging Whole Objects Sent from a Browser

```java
// Risky if DTO/client is stale or unauthorized fields were tampered with:
em.merge(productFromClient);
```

The browser must not be treated as the source of truth for full entity state. Use commands/DTOs, verify permissions and version, and apply only allowed attributes onto the managed entity.

### 22.5. Auto-Retrying Conflicts by Overwriting

If `OptimisticLockException` occurs, do not immediately do:

```text
Conflict -> reload -> overwrite with all old data -> commit
```

without a merge policy. That silently turns optimistic locking protection into **last-write-wins**. Automatic retries can make sense for idempotent operations or re-applicable transformations, yet business logic must re-evaluate against the new state and bound retries.

### 22.6. Using Java `synchronized` Instead of Database Locks

`synchronized` protects concurrency only within one JVM and corresponding object monitor. It does not cover multiple application instances, batch jobs, or external SQL clients. JPA versioning/locking and database constraints are suited to protecting data across multiple processes.

### 22.7. Treating `refresh()` as Confirmation of a Successful Update

`refresh()` only reads state per current transaction semantics. If the prior update rolled back, refresh reads the database's previous state. It **does not turn a failed transaction into a successful one**.

## 23. Choosing a Strategy by Application Type

| Situation | Recommended Strategy | Why |
|---|---|---|
| Ordinary REST CRUD | Short transactions + per-unit-of-work context + DTOs. | Easy lifecycle management and reduces L1 staleness. |
| Multi-minute editing form | DTO carrying version + `@Version` on save. | Avoids holding transactions/EntityManagers during user think-time. |
| Wizard with complex object graph in Jakarta EE | Can consider stateful bean + extended context + strict sync policy. | Preserves state across business methods, though requires managing staleness/conflicts/memory. |
| User clicks "Reload data" and agrees to drop local edits | `refresh(entity)` or read via fresh context. | Intentionally replaces snapshot. |
| One managed entity stale while others must stay | `refresh(entity)` after checking local changes. | Narrower impact than `clear()`. |
| After bulk JPQL UPDATE/DELETE | Flush appropriately, run bulk, clear context or use separate context. | Prevents managed state from diverging from DB. |
| Bulk write job | Controlled batched `flush()/clear()`. | Limits memory and dirty checking. |
| Low contention, read-heavy data | Optimistic locking via `@Version`. | Avoids holding long DB locks. |
| High update contention in short transaction | Evaluate pessimistic locking. | Can protect row operations at the DB level. |
| Multi-node app with shared cache | Appropriate L2 invalidation/BYPASS/evict and read-after-write strategy. | A fresh context may not guarantee freshness if cache/replica is stale. |

### 23.1. A Pragmatic Architecture for Stateless Services

```text
HTTP GET /products/42
        |
        v
Short read transaction
  - Fresh EntityManager context
  - find Product
  - map Product -> ProductDTO(name, price, version)
        |
        v
Return DTO, close context
        |
        v
User edits in browser, no DB transaction held
        |
        v
HTTP PUT /products/42, expectedVersion=...
        |
        v
Short write transaction
  - Fresh EntityManager context
  - find Product
  - check expectedVersion
  - apply valid changes
  - @Version checked at flush/commit
        |
        +-- commit succeeds -> return new result
        |
        +-- conflict -> rollback -> read new version -> notify user
```

This is not the only mechanism, yet it solves multiple long-lived context problems at once: contexts are not kept too long, transactions are not held during user input, and stale data is detected on write.

## 24. Self-Check Questions

**1. Why might calling `em.find(Product.class, id)` twice in the same persistence context not query the database a second time?**

Because the persistence context maintains managed instances by entity identity (first-level cache). `find` can return the already-managed object.

**2. Does an extended persistence context mean a database transaction also stays open across multiple requests?**

No. An extended context can span multiple transactions, while each database transaction has its own boundary. Do not keep transactions open during user think-time.

**3. Can two different entity managers see two different values for the same row?**

Yes, due to each context's separate state, different read timing, caching, or isolation. These differences are not automatically JPA bugs.

**4. Can `refresh()` erase unflushed changes?**

Yes. It updates the managed entity's state from data read from the persistence store, so you must decide whether local changes may be discarded.

**5. Does `flush()` freshen a stale entity?**

No. Flush synchronizes changes from the context to the DB; it does not read fresh state from the DB into the context.

**6. How does `clear()` differ from `detach(entity)`?**

`clear()` detaches all managed entities of the context; `detach(entity)` detaches a single specified entity (and applicable cascade effects).

**7. Does creating a new EntityManager guarantee reading the latest DB state?**

Not guaranteed. There may still be L2 cache, query cache, transaction snapshots, read replicas, or other data consistency factors.

**8. Why does `@Version` help prevent lost updates?**

The provider checks version on update; if another transaction edited and incremented the version, an update based on the old version can be rejected with an optimistic locking conflict.

**9. If the UI received DTO version 5, and at save time the database is at version 6, what should happen?**

Report a conflict or ask the user to review the new data; do not silently overwrite. You can display differences and allow re-applying changes under control.

**10. Does `merge()` automatically merge the newest fields of a detached object with the newest fields in the database?**

No. Merge copies detached state onto a managed instance per JPA semantics; it is not a smart business merge algorithm.

**11. After a JPQL bulk UPDATE, why can an already-managed entity remain stale?**

Bulk updates operate directly on the persistence store, bypassing normal managed-instance synchronization. Controlled flush/clear or a separate context is needed.

**12. Does `CacheRetrieveMode.BYPASS` force `find` to bypass a managed Product already sitting in L1?**

No. It controls shared cache usage; first-level context identity can still return the managed instance.

**13. When should `PESSIMISTIC_WRITE` be considered?**

When high-contention updates need protection in a short transaction and database lock/timeout costs are acceptable. Do not use it to hold locks across long forms.

**14. Should an `EntityManager` be placed in a singleton service used by all HTTP requests?**

No. EntityManager is not thread-safe, and sharing a context easily causes stale state, race conditions, and resource leaks.

**15. If `refresh()` still does not see a new commit, what might be the cause?**

The transaction may use snapshot isolation, read from a lagging replica, the data may not actually have committed, or another cache layer may hold it. Identify the data source and transaction boundary.

## 25. Summary

**Long-lived contexts** keep managed entities over extended periods or across multiple transactions. While useful for tightly controlled business conversations, they introduce risks of **stale data**, **lost updates**, unpredictable data loading, and memory consumption.

Core principles:

1. **A persistence context is an identity map / first-level cache**, not a window always mirroring the latest database state.
2. **Transaction boundaries differ from persistence-context lifetimes.** Extended contexts and application-managed EntityManagers can keep state across multiple transactions.
3. `refresh()`, `detach()`, `clear()`, and `close()` serve distinct purposes; use them properly knowing whether unsaved local changes exist.
4. **`flush()` does not freshen data**; it synchronizes pending context state down to the database.
5. **`@Version` is an essential mechanism for detecting conflicting updates.** Do not replace it with arbitrary reads/refreshes.
6. For long web forms, usually **carry DTO + version and use a short transaction on Save**, instead of holding entity managers or transactions while users edit.
7. When working with bulk updates, L2 cache, query cache, database isolation, and read replicas, consider layers outside the first-level cache as well.
8. Every EntityManager needs a **clear lifecycle, must not be shared concurrently across threads**, and must release resources when work ends.

Big picture:

```text
Correct and consistent data
   |
   +-- Freshness on read
   |     +-- short context lifecycle / fresh context
   |     +-- intentional refresh
   |     +-- appropriate caching and isolation
   |
   +-- Safety on write
   |     +-- @Version / optimistic locking
   |     +-- clear transaction boundaries
   |     +-- conflict handling, no blind overwrites
   |
   +-- Operational efficiency
         +-- avoid holding EM or DB transactions too long
         +-- controlled flush/clear for batches
         +-- fetch only as needed and release context
```

By clearly separating **data freshness**, **concurrent-write safety**, and **persistence context lifecycle**, JPA applications can maintain a consistent entity model without letting in-memory data become a silent source of bugs.

### References

- [Jakarta Persistence — Official Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Jakarta Persistence API — `@Version`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/version)
- [Jakarta Persistence API — `PersistenceContextType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistencecontexttype)
- [Jakarta Persistence API — `SynchronizationType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/synchronizationtype)
