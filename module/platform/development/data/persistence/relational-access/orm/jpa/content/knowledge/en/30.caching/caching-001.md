# Entity Retention Scope in the JPA Persistence Context

In **Jakarta Persistence (JPA)**, after an entity is loaded into a **persistence context**, JPA does not simply return a Java object and forget about it. The provider also tracks **entity identity, managed state, and changes that need to be synchronized with the database**. This mechanism is commonly called the **first-level cache (L1 cache)**.

A common point of confusion is the word *cache*: the persistence context **is not an application-wide shared cache**. It has clear boundaries depending on how the `EntityManager` and transactions are managed.

An entity may be managed in one context, detached in another, or be a completely different managed instance in another context even though both point to the same database row.

This lesson belongs to the **Caching** chapter of the **Data Persistence Relational Access ORM JPA** topic, focusing on **entity retention scope in the persistence context**: when an entity is retained, why the identity map matters, how `flush`, `clear`, `detach`, `refresh`, `close`, and `commit` affect it, the difference between transaction-scoped and extended/application-managed contexts, along with consequences for stale data, memory, lazy loading, concurrency, and testing.

**Core principle:** *the persistence context retains managed entities within the lifecycle of that context itself; transaction completion, flush, and clear are not synonymous.*

---

## 1. What is the Persistence Context?

A persistence context is an environment that manages entity instances identified by the JPA provider according to entity identity. Once an entity is managed, the provider can:

- Ensure one managed instance represents one entity identity within the same context.
- Track changes for synchronization upon flush/commit.
- Hold snapshots or metadata for dirty checking depending on the implementation.
- Manage entity state and loaded associations.
- Maintain the `@Version` value to control optimistic updates.
- Coordinate inserts, updates, and deletes according to JPA rules.

Diagram:

~~~text
                  Persistence context A
+-------------------------------------------------------+
| Entity identity            Java managed instance       |
| InventoryItem#101 -------> object A                    |
| Customer#7        -------> object B                    |
| PurchaseOrder#50  -------> object C                    |
|                                                       |
| Tracking state / collections / metadata per provider  |
+-------------------------------------------------------+
                           |
                      flush / query
                           |
                           v
                        Database
~~~

This is an **identity map**, not merely an immutable data store. Objects in the context can continue to be modified by Java code and tracked by the provider.

### 1.1. One Entity Identity in One Context

~~~java
InventoryItem first =
    em.find(InventoryItem.class, 101L);

InventoryItem second =
    em.find(InventoryItem.class, 101L);

System.out.println(first == second); // true in the same context
~~~

For a given managed entity identity, JPA maintains a single managed instance within that context. Appropriate assertion:

~~~java
assertSame(first, second);
~~~

Do not use `equals()` instead of an identity test: an entity may override `equals()`/`hashCode()` in various ways, especially when the ID is generated after `persist`.

### 1.2. A Context Can Hold Multiple Entity Types

A context can hold `InventoryItem#101`, `Customer#7`, and `PurchaseOrder#50` at the same time. Entities are not managed merely because they share a table; the provider distinguishes them by **entity identity** within the persistence unit.

Do not infer context size from the number of tables being queried. A single query can materialize tens of thousands of entity instances even if it involves only one table.

## 2. L1 Cache Scope: Per Persistence Context, Not Application-Wide

Two independent EntityManagers typically have two independent contexts:

~~~text
Request / unit of work A              Request / unit of work B
            |                                     |
            v                                     v
     EntityManager A                       EntityManager B
            |                                     |
      Context A                               Context B
            |                                     |
 InventoryItem#101                       InventoryItem#101
     Java object A                          Java object B
            |                                     |
            +---------------+---------------------+
                            |
                            v
                         Database
~~~

Example:

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    InventoryItem first =
        em1.find(InventoryItem.class, 101L);

    InventoryItem second =
        em2.find(InventoryItem.class, 101L);

    assertNotSame(first, second);
    assertTrue(em1.contains(first));
    assertTrue(em2.contains(second));

} finally {
    em2.close();
    em1.close();
}
~~~

Both instances may represent database row ID 101, but they **are not the same object on the Java heap**. Each EntityManager manages its own state, and the two contexts may see different versions of the data.

### 2.1. EntityManagerFactory vs. EntityManager

| Component | Responsibility | Typical Scope |
| --- | --- | --- |
| `EntityManagerFactory` | Factory, mapping metadata, and factory-level resources | Long-lived, shared across the application |
| `EntityManager` | API for working with a persistence context | Per unit of work/transaction depending on architecture |
| Persistence context | Manages managed entity identity/state | Follows context lifecycle |
| First-level cache | Identity map of the context | Does not arbitrarily share managed objects |
| Second-level cache | Shared cache depending on provider/configuration | Can be shared across multiple contexts |
| Query cache | Optimizes query results per provider | Not an identity map |

`EntityManagerFactory` is normally shared across threads. **`EntityManager` is not thread-safe**; do not keep a singleton EntityManager for every request to use concurrently.

## 3. Sample Entity for Lifecycle Tracking

The examples use Java 17+, `jakarta.persistence`, and a simple entity:

~~~java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException(
                "quantity cannot be negative"
            );
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Long getVersion() {
        return version;
    }

    public void changeQuantity(int next) {
        if (next < 0) {
            throw new IllegalArgumentException(
                "quantity cannot be negative"
            );
        }
        this.quantity = next;
    }
}
~~~

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(255) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_quantity_nonnegative
        CHECK (quantity >= 0)
);
~~~

The actual schema must match migrations and the provider/dialect. Do not hardcode initial version values because version strategies and types can vary.

## 4. Four Entity States in JPA

To know which objects the persistence context retains, you need to distinguish the four states.

### 4.1. NEW

~~~java
InventoryItem item =
    new InventoryItem("SKU-100", 10);
~~~

This is a new Java object. It is not yet managed by the context and is not yet a row persisted by JPA.

### 4.2. MANAGED

~~~java
em.getTransaction().begin();

em.persist(item);

assertTrue(em.contains(item));

em.getTransaction().commit();
~~~

`persist` transitions a new entity to managed. SQL INSERT may occur early or at flush depending on ID generation and the provider.

A managed entity is tracked for synchronization with the database when the transaction allows.

### 4.3. DETACHED

~~~java
em.detach(item);

assertFalse(em.contains(item));
~~~

The object still exists in Java and may retain previously loaded values, but the context no longer dirty-checks it.

Detachment can happen due to:

- `em.detach(entity)`.
- `em.clear()`.
- `em.close()`.
- A transaction-scoped persistence context ending.
- An entity object being passed outside its corresponding management scope.

### 4.4. REMOVED

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

em.remove(item);
~~~

The entity transitions to a pending deletion state. SQL DELETE may be sent upon flush. `remove` does not mean the row has been durably deleted at the moment the method returns.

### 4.5. Simplified Diagram

~~~text
   new Entity()
        |
        | persist()
        v
     MANAGED
        |
        +-- field mutation --> dirty checking --> UPDATE on flush
        |
        +-- remove() ------> REMOVED -------> DELETE on flush
        |
        +-- detach()/clear()/context end
                              |
                              v
                           DETACHED
                              |
                              | merge()
                              v
                        managed copy
~~~

Crucially: `merge(detached)` **returns a managed instance** containing the merged state. Do not assume the detached argument itself becomes the managed object.

---

## 5. How Long Does a Persistence Context Live?

The accurate answer is: **according to the context's lifecycle**. Depending on how the EntityManager is created/coordinated, a context can be bound to a single transaction or live across multiple transactions.

| Model | Typical Context Scope | When Transaction Commits |
| --- | --- | --- |
| Jakarta EE transaction-scoped `@PersistenceContext` | Per transaction | Transaction-scoped context ends |
| Jakarta EE extended `@PersistenceContext` | Lifecycle of the owning component | Can continue managing entities across multiple transactions |
| Application-managed `emf.createEntityManager()` | From EntityManager creation until close | Can continue retaining managed entities if the EntityManager remains open |
| Spring-managed transaction-scoped EntityManager | Per transaction infrastructure | Context is typically cleaned up when the transaction ends |
| Spring OSIV | Can keep EM open across the HTTP request | Context can outlive the service transaction even after the transaction ends |

**Do not apply "commit clears everything" to every model.** Commit is a transaction operation, whereas the persistence context lifecycle depends on how it is managed.

## 6. Transaction-Scoped Context in Jakarta EE

Container-managed EntityManager:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@jakarta.ejb.Stateless
public class InventoryService {

    @PersistenceContext(
        unitName = "inventoryPU",
        type = PersistenceContextType.TRANSACTION
    )
    private EntityManager em;

    public InventoryItem find(Long id) {
        return em.find(InventoryItem.class, id);
    }
}
~~~

A **TRANSACTION** context is bound to a JTA transaction. Within the same context:

~~~java
InventoryItem first = em.find(InventoryItem.class, id);
InventoryItem second = em.find(InventoryItem.class, id);
~~~

uses managed identity according to JPA.

When the transaction-scoped context ends along with the transaction, the entities are no longer managed by that context.

### 6.1. Returning an Entity from a Service Does Not Extend the Context

~~~text
JTA transaction begins
        |
        v
Transaction-scoped context
  - find InventoryItem#101
  - changeQuantity()
  - flush/commit
        |
        v
JTA transaction completes
        |
        v
Context ends
        |
        v
Returned Java object may be detached
~~~

A controller holding a reference to the object does not keep the transaction-scoped context alive on its own.

### 6.2. Same Transaction Does Not Always Mean Same Java EM Variable

Multiple container-managed proxies can point to the context bound to the same transaction/persistence unit. What matters is identifying the **actual context**, not a Java field named `em`.

Transaction propagation boundaries, persistence unit, and container configuration all matter when reasoning about identity.

## 7. Extended Persistence Context

An **extended persistence context** can retain managed state across multiple transactions. A common example in Jakarta EE is a **stateful session bean**:

~~~java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class InventoryDraftWorkflow {

    @PersistenceContext(
        unitName = "inventoryPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    private InventoryItem draft;

    public void open(Long id) {
        draft = em.find(InventoryItem.class, id);
    }

    public void editQuantity(int quantity) {
        draft.changeQuantity(quantity);
    }

    public void save() {
        // Transaction/container manages synchronization timing.
    }
}
~~~

This snippet illustrates the **lifecycle**; the `save()` method is not yet a complete use-case implementation. Transaction semantics, validation, and concurrency handling are required according to the container/project.

### 7.1. Extended Does Not Mean Global

~~~text
Stateful workflow A              Stateful workflow B
        |                                |
  Extended PC A                    Extended PC B
        |                                |
  Item#101 object A                Item#101 object B
        |                                |
        +------------ DB ----------------+
~~~

The two workflows have separate contexts and do not share a single entity Java object.

### 7.2. Trade-offs

Benefits:

- Maintains state across multi-step workflows.
- Consistent identity within the same workflow.
- Can reduce the need to merge between steps.

Risks:

- Long-lived managed state easily becomes stale.
- Retaining many entities over a long time increases memory usage.
- Optimistic conflicts surface when committing after many steps.
- Difficult to handle concurrent access from multiple requests.
- Lifecycle, rollback, passivation, and cleanup must be managed per the container.

A typical stateless HTTP API does not need an extended context just to avoid calling `find` on a subsequent request.

## 8. Application-Managed EntityManager Can Live Across Multiple Transactions

With Java SE/`RESOURCE_LOCAL`:

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    InventoryItem item =
        em.find(InventoryItem.class, itemId);

    item.changeQuantity(15);

    em.getTransaction().commit();

    // EntityManager is not closed yet.
    boolean stillManaged = em.contains(item);

    System.out.println(stillManaged);

} finally {
    em.close();
}
~~~

An application-managed EntityManager normally retains its context until `close()`, aside from detach/clear operations or other lifecycle transitions. Therefore, after transaction commit, `em.contains(item)` can still be true.

### 8.1. Commit Is Not Equivalent to Clear

Two distinct calls:

~~~java
em.getTransaction().commit();
~~~

and:

~~~java
em.clear();
~~~

`commit` ends the transaction. `clear` detaches managed entities from the context. They are not interchangeable.

### 8.2. An Open Context Does Not Mean an Active Transaction

~~~text
EntityManager created
    |
    +-- Transaction 1 begin -> commit
    |
    +-- Context still exists
    |
    +-- Transaction 2 begin -> commit
    |
    +-- Context still exists
    |
    +-- EntityManager.close()
    |
    v
Context lifecycle ends
~~~

Having managed state between two transactions does not mean write operations requiring a transaction are permitted to commit outside a transaction.

**Do not use an infinitely lived EntityManager as an application cache.** It can accumulate entity references, stale data, and become a source of concurrency bugs.

---

## 9. Spring and the Transaction-Scoped EntityManager Proxy

In Spring:

~~~java
@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public InventoryDto getItem(Long id) {
        InventoryItem item =
            em.find(InventoryItem.class, id);

        return new InventoryDto(
            item.getId(),
            item.getSku(),
            item.getQuantity(),
            item.getVersion()
        );
    }
}
~~~

In a common Spring JPA setup, the injected field may be a **shared EntityManager proxy**. The proxy routes to the current EntityManager/context according to transaction/thread binding. It does not mean all requests share one persistence context.

### 9.1. Same Field, Different Context

Two independent requests can call the same `InventoryService.getItem`, both using the `em` field, while the transaction manager actually binds them to **two separate contexts**.

Do not rely on the variable name `em` or proxy identity to infer that two operations share L1 state.

### 9.2. REQUIRES_NEW Has Its Own Context

When a transaction actually uses `REQUIRES_NEW`, the previous transaction may be suspended; the new transaction uses its corresponding resource/context. Thus, one proxy field can represent different contexts depending on the transaction.

### 9.3. Open EntityManager in View

If OSIV is enabled:

~~~text
HTTP request begins
        |
        v
EntityManager/context opens
        |
        +-- @Transactional service begins and ends
        |
        +-- JSON serializer may still see an open context
        |
        v
HTTP response completes
        |
        v
EntityManager closes
~~~

This explains why a lazy relationship can sometimes still be loaded during serialization after the service transaction has finished.

However, an open context **does not mean the transaction is still active**. OSIV can hide N+1 queries, issue SQL outside the service, and make latency hard to control. It is better to design a fetch plan and return complete DTOs from the service.

### 9.4. Do Not Share an EntityManager Across Threads

EntityManager is not thread-safe. For background jobs or async tasks, pass IDs/DTOs and open a separate unit of work when DB access is needed. Do not share a mutable managed entity graph across multiple threads.

## 10. find() and the Identity Map

Within the same context:

~~~java
InventoryItem first =
    em.find(InventoryItem.class, id);

InventoryItem second =
    em.find(InventoryItem.class, id);

assertSame(first, second);
~~~

If the entity is already in the context, the provider generally does not need to SELECT again for the second `find`.

However, this **does not mean every JPQL query is cached**.

### 10.1. A JPQL Query May Still Execute SQL

~~~java
List<InventoryItem> rows = em.createQuery(
    """
    SELECT i
    FROM InventoryItem i
    WHERE i.quantity >= :threshold
    """,
    InventoryItem.class
)
.setParameter("threshold", 5)
.getResultList();
~~~

JPQL may execute SQL to determine which rows match the filter. When results contain an entity identity that is already managed, the provider maintains the managed instance in the context.

- L1 manages **entity identity and state**.
- Query result caching is a separate mechanism.
- A JPQL query may issue SQL even when L1 already holds the entity.
- A query does not by default refresh all fields of a stale managed instance.

### 10.2. L1 Does Not Guarantee Reading the Latest Data

If another transaction modifies the DB while the current context already manages the entity, a subsequent `find(id)` may return the old object. That is identity consistency, not a forced refresh.

## 11. contains() Only Checks Managed Membership

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

assertTrue(em.contains(item));

em.detach(item);

assertFalse(em.contains(item));
~~~

`contains` answers: **Is this entity object currently managed by this EntityManager/context?**

It does not answer:

- Does the database have a row with this ID?
- Does the L2 cache contain the entity data?
- Has the entity's `lines` field been lazy-loaded yet?
- Is the entity the latest record from the database?

Do not call `contains` on a plain DTO; it is not a JPA-mapped entity.

---

## 12. flush(): Synchronizes SQL, Does Not Release the Context

~~~java
em.getTransaction().begin();

InventoryItem item =
    em.find(InventoryItem.class, id);

item.changeQuantity(15);

em.flush();

assertTrue(em.contains(item));

em.getTransaction().commit();
~~~

`flush` can send pending INSERT/UPDATE/DELETE statements to the database within the current transaction. It does not detach the entity, does not close the EntityManager, and **does not commit**.

~~~text
managed entity
     |
     | Java field change
     v
pending state
     |
     | flush
     v
SQL in current transaction
     |
     | commit
     v
durable change according to database transaction
~~~

If the transaction rolls back after a flush, uncommitted SQL can be rolled back according to database semantics.

### 12.1. Flush Is Not Memory Cleanup

When a context manages 50,000 entities, calling `flush()` does not make it forget those 50,000 managed objects. If the goal is to reduce memory, look at `clear()`, `detach()`, or shorter context scopes.

### 12.2. Flush Requires an Appropriate Transaction

Operations synchronizing changes require an active transaction/context participating appropriately. Do not call `em.flush()` arbitrarily when no transaction is open and expect JPA to auto-commit.

## 13. clear(): Detaches All Managed Entities

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

assertTrue(em.contains(item));

em.clear();

assertFalse(em.contains(item));
~~~

`clear()` stops managing the entities in the context. It **does not delete database rows**.

### 13.1. Pending Changes Can Be Discarded

Incorrect:

~~~java
em.getTransaction().begin();

InventoryItem item =
    em.find(InventoryItem.class, id);

item.changeQuantity(50);

em.clear();
em.getTransaction().commit();
~~~

If the provider has not flushed yet, the entity becomes detached before dirty changes are synchronized. The application might think commit saved the change when in fact it did not.

When you need to keep changes and free the context:

~~~java
em.getTransaction().begin();

InventoryItem item =
    em.find(InventoryItem.class, id);

item.changeQuantity(50);

em.flush();
em.clear();

em.getTransaction().commit();
~~~

**Flush still has not committed**, so rollback/exceptions must be handled properly. Do not copy this pattern into every use case; it turns references to the old entity into detached objects.

### 13.2. find After clear May Create a Different Instance

~~~java
InventoryItem before =
    em.find(InventoryItem.class, id);

em.clear();

InventoryItem after =
    em.find(InventoryItem.class, id);

assertNotSame(before, after);
assertFalse(em.contains(before));
assertTrue(em.contains(after));
~~~

`before` still exists on the Java heap, but it is no longer a managed entity of that context. `after` is a new managed instance.

## 14. detach(entity): Selective Detachment

~~~java
InventoryItem first =
    em.find(InventoryItem.class, firstId);

InventoryItem second =
    em.find(InventoryItem.class, secondId);

em.detach(first);

assertFalse(em.contains(first));
assertTrue(em.contains(second));
~~~

`detach` only requests stopping management of one entity; cascading detach to associations depends on `CascadeType.DETACH` mapping and JPA semantics. Do not assume a single detach call on a root completely detaches the entire object graph.

### 14.1. Detach Does Not Flush

If `first` has pending updates, detaching may cause those updates not to be synchronized automatically. When changes must be preserved, organize transaction/flush intentionally before detaching.

### 14.2. Merge Returns a Managed Copy

~~~java
em.detach(first);

first.changeQuantity(25);

InventoryItem managedCopy =
    em.merge(first);
~~~

Continue working on `managedCopy`; do not assume `first` reattached itself. Optimistic version and invariants must be checked when merging detached state.

## 15. close(): Ends the Application-Managed EntityManager Lifecycle

~~~java
EntityManager em = emf.createEntityManager();

try {
    InventoryItem item =
        em.find(InventoryItem.class, id);

    // Work with managed entity / map DTO.
} finally {
    em.close();
}
~~~

After `close()`, the context owned by that EntityManager ends. Java references may still exist, but they are no longer tracked by the closed context.

**Do not call close on a container-managed EntityManager to "clean up a shared cache"**; the container/framework owns its lifecycle.

### 15.1. Close Does Not Replace Commit/Rollback

A standard resource-local pattern:

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    // Operations with managed entities.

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

If a transaction has failed, do not attempt to continue using the same persistence context as if no error occurred.

## 16. refresh(): Reloads Fresh State for a Managed Entity

A context may hold stale state:

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

// Another transaction commits a change on the row.
~~~

When the application needs to re-read an entity that is currently managed:

~~~java
em.refresh(item);
~~~

`refresh` reloads the state for the managed instance according to valid JPA/context/transaction semantics. It **does not clear the entire context**.

### 16.1. Refresh Can Overwrite Pending Changes

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

item.changeQuantity(99);

em.refresh(item);
~~~

If not yet flushed, the change to 99 on the Java object can be overwritten by the database state. Do not treat refresh as a harmless command in a workflow that has unsaved edits.

### 16.2. Refresh and Clear Are Different

| Method | Primary Effect |
| --- | --- |
| `refresh(item)` | Reloads state for the same managed instance |
| `detach(item)` | Stops managing one instance |
| `clear()` | Stops managing all managed entities in the context |
| `find(id)` after clear | Loads/obtains a new managed instance |
| `close()` | Ends an application-managed context |

---

## 17. Summary Table of Operations

| Operation | Can Issue SQL? | Still Managed? | Auto-Commits? |
| --- | --- | --- | --- |
| `find` | Yes if needed | Yes | No |
| `persist` | Possibly INSERT depending on ID/flush | Yes | No |
| Mutate managed field | Usually not immediately | Yes | No |
| `flush` | Can INSERT/UPDATE/DELETE | Usually yes | No |
| `commit` | Can flush | **Depends on context scope** | Yes |
| `detach` | Not for writing | Not that entity | No |
| `clear` | Not for writing | Not for detached entities | No |
| `refresh` | Possibly SELECT | Yes if entity is valid/managed | No |
| `remove` | DELETE may be deferred | Transitions to removed state | No |
| `close` | Cleanup | Context ends | Does not replace commit |
| `merge` | Can query/flush | Returned managed copy | No |

Do not oversimplify the `commit` row into "always managed" or "always detached." That is a crucial distinction between transaction-scoped and application-managed/extended contexts.

## 18. L1 and L2 Are Two Different Caches

~~~text
EntityManager A               EntityManager B
      |                             |
      v                             v
L1 context A                  L1 context B
      |                             |
      +--------------+--------------+
                     |
                     v
             L2 shared cache
                (optional)
                     |
                     v
                  Database
~~~

### 18.1. First-Level Cache

- Part of the persistence context.
- Manages identity and managed entity state.
- Not an arbitrary shared cache across EntityManagers.
- Does not stop working simply because the shared L2 cache is disabled.
- Has detach/clear/close operations bound to the context lifecycle.

### 18.2. Second-Level Cache

- Shared cache depending on provider/configuration.
- Can reduce database reads across contexts.
- Does not mean two contexts use the same managed Java object.
- Does not replace concurrency control, transaction isolation, or versioning.
- Evicting L2 **does not automatically detach L1 entities**.

### 18.3. Query Cache

A query-result cache, if present, is typically a provider-specific capability; it is not synonymous with the first-level identity map. A JPQL query may execute SQL even when managed entities are already in L1.

### 18.4. Quick Comparison

| Criterion | L1/Persistence Context | L2 Shared Cache | Query Cache |
| --- | --- | --- | --- |
| Scope | One context | Potentially multiple contexts | Per provider |
| Managed Java identity | Yes | Not in the same sense | No |
| Dirty checking | Yes per managed state | No | No |
| `em.contains` | Directly related | No | No |
| `em.clear` | Has effect | Not directly | Not directly |
| `emf.getCache().evict` | Not directly | Yes | Depends on provider |
| Needs explicit enabling? | No in terms of JPA identity map | Possibly | Usually yes |

## 19. CacheRetrieveMode.BYPASS Does Not Bypass L1 Identity

JPA provides cache hints:

~~~java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    java.util.Map.of(
        "jakarta.persistence.cache.retrieveMode",
        jakarta.persistence.CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        jakarta.persistence.CacheStoreMode.BYPASS
    )
);
~~~

These hints target **shared-cache semantics**. If the entity ID is already managed in L1, do not assume calling `BYPASS` will make the provider discard that object and create a new one.

When fresh state is needed for a managed entity, consider `refresh` or using another appropriate context.

### 19.1. Evicting L2 Does Not Evict L1

~~~java
emf.getCache().evict(
    InventoryItem.class,
    itemId
);
~~~

This call affects the shared cache. A managed entity in `em` may still be retained:

~~~java
assertTrue(em.contains(item));
~~~

To detach that entity from the current context, use `detach` or `clear` intentionally—do not substitute L2 eviction.

---

## 20. Why Can a Managed Entity Hold Stale Data?

Scenario:

~~~text
Context A: find Item#101 -> quantity=10
Context B: find Item#101 -> quantity=10
Context B: update quantity=20, commit
Context A: find Item#101 once more
~~~

In Context A, `find` may return the already managed instance with quantity=10:

~~~java
InventoryItem before =
    emA.find(InventoryItem.class, id);

// Context B commits quantity=20.

InventoryItem again =
    emA.find(InventoryItem.class, id);

assertSame(before, again);
~~~

This is context identity consistency, not proof that the database failed to commit.

### 20.1. Three Options

- `refresh(before)` if you want to reload the managed entity's state.
- End the current unit of work and open a new context for a fresh read.
- Design short scopes from the start if state does not need to be retained across requests.

Every option must still consider **transaction isolation**. A transaction with snapshot isolation may not see new data merely by changing how the managed object is fetched.

### 20.2. L1 and Transaction Isolation Are Two Different Layers

- L1 answers which entity instance the context manages.
- Database isolation determines which row versions a transaction sees.
- `@Version` helps detect stale updates on write.

Do not attribute every stale value to a cache bug.

## 21. @Version Does Not Automatically Refresh L1

Example entity with `@Version`:

~~~text
Context A read quantity=10, version=3
Context B read quantity=10, version=3

Context B change quantity=20, commit -> version=4

Context A still holds quantity=10, version=3
Context A tries update
    -> optimistic conflict
~~~

JPA uses versions to **prevent stale writes**, not to push new state into every persistence context the moment another transaction commits.

After an optimistic failure, roll back and do not continue using the failed context as a valid unit of work. When retrying, open a new transaction/context, read the new version, and reconsider business intent.

## 22. Bulk JPQL/Native DML Can Make the Context Stale

~~~java
InventoryItem item =
    em.find(InventoryItem.class, id);

System.out.println(item.getQuantity()); // 10
~~~

Then:

~~~java
int affected = em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = :value
    WHERE i.id = :id
    """
)
.setParameter("value", 50)
.setParameter("id", id)
.executeUpdate();
~~~

The bulk UPDATE may have changed the database, yet **the managed item still holds quantity=10**. Bulk DML does not automatically adjust all managed instances via dirty checking.

### 22.1. Synchronize Before and Clean Up After When Appropriate

~~~java
em.flush();

int affected = em.createQuery(
    """
    UPDATE InventoryItem i
    SET i.quantity = :value
    WHERE i.id = :id
    """
)
.setParameter("value", 50)
.setParameter("id", id)
.executeUpdate();

em.clear();
~~~

`flush` avoids losing pending changes before the bulk operation; `clear` detaches stale managed state afterward. However, this is not an always-right formula:

- Clear affects **all** managed entities in the context.
- DML may affect `@Version`/callbacks/cache differently from entity updates.
- If other entities must stay managed, `refresh` or splitting transactions may fit better.
- When a transaction rolls back, the application must handle it according to transaction semantics.

---

## 23. Lazy Associations and Context Scope

An entity has:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

A managed entity has not necessarily loaded all associations. When the application accesses them inside a valid context, the provider may issue additional SELECTs.

If the context has closed:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

em.close();

order.getLines().size();
~~~

an uninitialized collection can trigger a lazy-loading error, such as Hibernate's `LazyInitializationException`.

Fields loaded before detachment still exist on the object; detached does not mean Java data was erased.

### 23.1. DTO Mapping Within Valid Boundaries

~~~java
@Transactional(readOnly = true)
public OrderDetailDto detail(Long id) {
    PurchaseOrder order =
        repository.findWithFetchPlan(id);

    return mapper.toDetailDto(order);
}
~~~

`findWithFetchPlan` represents a query loading required associations; complete code depends on the model/project.

DTOs should contain scalars or nested DTOs, not leak entities/proxies to the serializer. This ensures the response does not depend on an open context after leaving the service.

### 23.2. L1 Does Not Automatically Cure N+1

L1 can avoid repeated SELECTs for the same already-managed Customer ID. However, with 100 Orders and 100 distinct collections, a mapper can still issue 100 SELECTs for lines.

A fetch plan such as `JOIN FETCH`, `EntityGraph`, DTO projection, or batch fetching is needed per use case—do not rely solely on persistence context caching.

## 24. PersistenceUnitUtil.isLoaded vs. EntityManager.contains

~~~java
jakarta.persistence.PersistenceUnitUtil util =
    em.getEntityManagerFactory().getPersistenceUnitUtil();

boolean managed = em.contains(order);
boolean linesLoaded =
    util.isLoaded(order, "lines");
~~~

`managed` tells whether the entity belongs to the current context. `linesLoaded` tells whether the attribute is considered loaded by the provider.

A managed entity can still have `linesLoaded == false`.

`isLoaded` does not load the association itself and does not count SQL statements. It is a tool for observing load state, not a replacement for a fetch plan.

---

## 25. Batch Import: Retaining Many Entities Increases Memory Usage

Example importing 100,000 items in a single transaction:

~~~java
em.getTransaction().begin();

for (int i = 1; i <= 100_000; i++) {
    em.persist(
        new InventoryItem("SKU-" + i, 10)
    );
}

em.getTransaction().commit();
~~~

The JPA provider may retain many entity instances, metadata, and state in the context. Consequences:

- Memory and garbage collection increase.
- Flush/dirty checking costs more work.
- A very long transaction can be risky.
- JDBC batching depends on the ID strategy/provider.
- If the application does not need to modify all 100,000 entities again, it should not keep all of them managed until the end.

### 25.1. Batch Flush + Clear

~~~java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    int batchSize = 100;

    for (int i = 1; i <= 100_000; i++) {
        InventoryItem item =
            new InventoryItem("SKU-" + i, 10);

        em.persist(item);

        if (i % batchSize == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    em.clear();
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

Here:

- Flush synchronizes SQL for the current batch.
- Clear detaches already-synchronized entities.
- Commit completes the transaction.

**Batch flush/clear does not turn one large transaction into multiple small transactions.** If chunked commits are needed to shorten transaction duration, different unit-of-work/transaction boundaries must be designed.

### 25.2. Watch Out for Entity Graphs and Cascades

If persisting a parent with children, calling clear in the middle can make object references detached and affect cascade/relationship operations. Graph ownership must be clear before applying the batch pattern.

### 25.3. IDENTITY and JDBC Batching

`GenerationType.IDENTITY` may force the provider to INSERT early to obtain generated IDs. This affects JDBC batching effectiveness depending on the provider/database. `flush+clear` bounds context size, **it does not guarantee** batch insert performance with a fixed statement count.

## 26. Bulk Read and DTO Projection

A read query:

~~~java
List<InventoryItem> all = em.createQuery(
    "SELECT i FROM InventoryItem i",
    InventoryItem.class
).getResultList();
~~~

can materialize a vast number of managed objects if the table is large.

When only reporting is needed, use DTO/scalar projection:

~~~java
public record InventoryRow(
    Long id,
    String sku,
    int quantity
) {
}
~~~

~~~java
List<InventoryRow> rows = em.createQuery(
    """
    SELECT new com.example.inventory.dto.InventoryRow(
        i.id,
        i.sku,
        i.quantity
    )
    FROM InventoryItem i
    WHERE i.quantity < :threshold
    ORDER BY i.id
    """,
    InventoryRow.class
)
.setParameter("threshold", 10)
.setMaxResults(500)
.getResultList();
~~~

A projection consisting only of scalar fields typically does not need to build a managed entity graph per row.

Options for large datasets:

- Projection selecting only needed columns.
- Pagination/chunks by a stable key.
- Short context per batch.
- `detach`/`clear` when processing managed entities.
- Streaming with explicit connection/cursor/transaction management.
- Measure row count, memory, and SQL rather than merely counting statements.

---

## 27. Why Not Use a Singleton EntityManager as a Cache?

Anti-pattern:

~~~java
public class GlobalInventoryCache {

    private final EntityManager em =
        emf.createEntityManager();

    public InventoryItem get(Long id) {
        return em.find(InventoryItem.class, id);
    }
}
~~~

If the class lives for the lifetime of the application and is called by many requests:

- EntityManager is not thread-safe.
- The context can accumulate thousands of managed entities.
- Values can become stale for a very long time.
- Transaction ownership is difficult to coordinate.
- Cleanup is unclear.
- Concurrent entity mutations can cause severe bugs.

The first-level cache is designed for a **unit of work**, not to replace Redis, application caching, or a shared second-level cache.

If a global cache is needed, design a dedicated caching layer with explicit TTL, invalidation, security, and consistency.

## 28. Persistence Context vs. JDBC Connection Lifetime

An open context does not require holding the same JDBC connection from start to finish. The provider/transaction manager can acquire and release connections according to specific policies.

~~~text
EntityManager/context lifetime
|--------------------------------------|

Transaction 1         Transaction 2
|-------------|       |-------------|

Connection use
    |-----|               |----|
~~~

The diagram is illustrative only. Connection acquisition/release depends on the provider, pool, and transaction manager.

Do not infer the number of entities in the context solely from open JDBC connections, or assume a long-lived EntityManager continuously holds a connection.

---

## 29. Testing First-Level Identity

An integration test should use a JPA provider and a real database or appropriate fixture. Avoid mocks if the goal is to prove context identity.

### 29.1. Fixture Setup

~~~java
private Long createFixture(EntityManagerFactory emf) {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item = new InventoryItem(
            "SKU-" + java.util.UUID.randomUUID(),
            10
        );

        em.persist(item);
        em.flush();

        Long id = item.getId();

        em.getTransaction().commit();
        return id;

    } catch (RuntimeException ex) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

The fixture is committed and the context that created it is closed. Each test uses a distinct SKU to avoid collisions during parallel runs.

### 29.2. find in the Same Context

~~~java
@Test
void sameContextReturnsSameManagedInstance() {
    Long id = createFixture(emf);
    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem a =
            em.find(InventoryItem.class, id);

        InventoryItem b =
            em.find(InventoryItem.class, id);

        assertSame(a, b);
        assertTrue(em.contains(a));
        assertTrue(em.contains(b));

    } finally {
        em.close();
    }
}
~~~

The test proves the entity identity map without needing to assert an exact SELECT count.

### 29.3. Two Different Contexts

~~~java
@Test
void differentContextsHaveDifferentManagedInstances() {
    Long id = createFixture(emf);

    EntityManager em1 = emf.createEntityManager();
    EntityManager em2 = emf.createEntityManager();

    try {
        InventoryItem a =
            em1.find(InventoryItem.class, id);

        InventoryItem b =
            em2.find(InventoryItem.class, id);

        assertNotSame(a, b);
        assertTrue(em1.contains(a));
        assertTrue(em2.contains(b));
        assertFalse(em1.contains(b));
        assertFalse(em2.contains(a));

    } finally {
        em2.close();
        em1.close();
    }
}
~~~

A shared L2 cache may affect the number of SELECTs, but it does not make two contexts share a managed Java object.

## 30. Testing clear and Finding Again

~~~java
@Test
void clearDetachesAndFindLoadsManagedInstanceAgain() {
    Long id = createFixture(emf);
    EntityManager em = emf.createEntityManager();

    try {
        InventoryItem before =
            em.find(InventoryItem.class, id);

        assertTrue(em.contains(before));

        em.clear();

        assertFalse(em.contains(before));

        InventoryItem after =
            em.find(InventoryItem.class, id);

        assertNotSame(before, after);
        assertTrue(em.contains(after));

    } finally {
        em.close();
    }
}
~~~

This is an intuitive test of **L1 scope**: clear does not delete the database row, but it changes the managed identity being retained.

## 31. Testing That flush Does Not Detach

~~~java
@Test
void flushKeepsManagedEntityInContext() {
    Long id = createFixture(emf);
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item =
            em.find(InventoryItem.class, id);

        item.changeQuantity(15);
        em.flush();

        assertTrue(em.contains(item));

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
~~~

Result to prove: flush **synchronizes** without detaching the entity.

## 32. Testing Commit in an Application-Managed Context

~~~java
@Test
void applicationManagedContextSurvivesCommitUntilClose() {
    Long id = createFixture(emf);
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item =
            em.find(InventoryItem.class, id);

        item.changeQuantity(15);

        em.getTransaction().commit();

        assertTrue(em.contains(item));

    } finally {
        em.close();
    }
}
~~~

This tests an application-managed `RESOURCE_LOCAL` context. **Do not use it to infer** that a container-managed transaction-scoped context must remain managed after a JTA transaction.

## 33. Testing That detach Excludes an Entity from Dirty Checking

~~~java
@Test
void detachedChangeIsNotAutomaticallyPersisted() {
    Long id = createFixture(emf);
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item =
            em.find(InventoryItem.class, id);

        em.detach(item);
        item.changeQuantity(99);

        assertFalse(em.contains(item));

        em.getTransaction().commit();

    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        InventoryItem result =
            verify.find(InventoryItem.class, id);

        assertEquals(10, result.getQuantity());

    } finally {
        verify.close();
    }
}
~~~

After detachment, modifying the Java object is not automatically flushed by the old context. A dedicated update/merge step must be designed if that state should be persisted.

## 34. Measuring SQL Without Confusing L1 and L2

For comparison:

| Case | Context | L2 | What to Observe |
| --- | --- | --- | --- |
| A | Fresh EM | Off | First-time entity materialization |
| B | Same EM | Either | `find` with same ID returns same object |
| C | Different EM | On | Potentially fewer SQL statements due to shared cache, but different object |
| D | Same EM after clear | Either | New managed instance; SQL depends on L2 |
| E | JPQL query | Either | Query may run SQL even if entity is already managed |

If testing **scope**, use `assertSame`, `assertNotSame`, and `contains`. If testing **query performance**, measure SQL/rows/latency with explicit cache configuration.

With Hibernate 6:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Loggers are provider-specific; bind logs can expose sensitive data, so enable them only in controlled environments.

---

## 35. Choosing Context Scope by Use Case

| Use Case | Scope to Consider | Reason |
| --- | --- | --- |
| Stateless HTTP CRUD | Transaction-scoped | Clear boundary, reduces stale state |
| Read API DTO | Per service/query | Avoids exposing managed entities outward |
| Batch import | Per controlled chunk/transaction | Bounds memory and transaction duration |
| Multi-step wizard | Usually DTO/draft; extended only if truly needed | Avoids holding managed state too long |
| Stateful Jakarta EE workflow | Extended context if genuinely required | Preserves identity across multiple transactions |
| Long-running admin session | Do not leave EM open by default | Stale state/concurrency/memory |
| App-wide reference data cache | Shared/application cache | L1 is not a global cache |
| Async/background job | Separate context per job/chunk | Thread safety and cleanup |

Do not keep an EntityManager open for minutes just to avoid calling `find` again. It is usually better to store commands/DTOs and open a new transaction when the user actually saves.

## 36. Common Misconceptions

**"L1 cache lives in EntityManagerFactory."** No. EntityManagerFactory creates/manages factories/resources; managed identity belongs to the persistence context.

**"Commit always clears the context."** False for application-managed/extended contexts. You must know the scope.

**"Flush frees memory."** No. Flush synchronizes SQL; entities remain managed.

**"Clear saves all changes before detaching."** No. Unflushed pending changes may be discarded.

**"Calling find again guarantees reading the latest DB state."** No. The context can return the already-held managed instance.

**"Evicting L2 removes a managed entity from L1."** No. They are two different cache layers.

**"CacheRetrieveMode.BYPASS definitely bypasses L1."** No. Shared-cache hints do not replace entity identity semantics.

**"Having @Version means the entity auto-refreshes when another transaction commits."** No. Version helps control writes, not push state into other contexts.

**"A detached entity loses its data."** No. It retains loaded values; it is simply no longer managed.

**"A singleton EntityManager can replace an application cache."** No. It is not thread-safe and accumulates stale state/unbounded memory.

**"JPQL never runs SQL if the entity is in L1."** False. L1 is not a query-result cache.

**"OSIV means the transaction stays open until JSON is serialized."** No. The context may remain open beyond the transaction scope.

## 37. Troubleshooting Table

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `find` returns old quantity | Managed instance in L1 | Refresh or use a new context/scope |
| Same ID but different Java object | Two contexts or clear then find | Identity is per context |
| `clear` then commit does not save | Dirty state detached before flush | Flush before clear or change workflow |
| Memory stays high after `flush` | Managed entities still in context | Clear/detach/chunk |
| Lazy getter fails after close | Uninitialized association | Fetch/map DTO inside context |
| DTO still triggers SQL | DTO contains proxy/entity | Use nested DTOs/scalars |
| Modifying object does not write to DB | Object is detached | Reattach via proper merge/command |
| Modifying old object after merge | Ignored returned managed copy | Use the return value of merge |
| Bulk UPDATE leaves entity stale | Bulk DML bypasses managed state | Refresh/clear as planned |
| Evict L2 then find still returns old object | L1 still manages entity | Check L1 scope, refresh |
| BYPASS yet no SELECT issued | L1 identity map | Distinguish L1 from L2 |
| Memory grows during batch | Context holds too many entities | Flush+clear/chunk |
| Errors using EM across threads | EntityManager is not thread-safe | Separate context per thread/unit |
| Spring EM field has confusing state | Proxy and transaction binding | Check scope/OSIV |
| Optimistic conflict after long workflow | Extended context is stale | Re-read/retry in a new context |
| Test sees no SQL due to cache | Fixture still in L1/L2 | Fresh context, cache config |
| Query still runs SQL for managed entity | L1 does not cache all query results | Distinguish query from identity |
| State differs between two reads | Isolation and context state | Define consistency rules |
| EntityManager leaked | Unclosed application-managed EM | try/finally/lifecycle ownership |

---

## 38. Exercises with Solutions

### Exercise 1. Two find Calls

~~~java
InventoryItem a = em.find(InventoryItem.class, id);
InventoryItem b = em.find(InventoryItem.class, id);
~~~

**Answer:** Within the same context, `a == b` is normally true because JPA manages entity identity.

### Exercise 2. Two EntityManagers

**Answer:** Two independent managed instances despite having the same ID and factory. Shared L2 may help reads, but does not make them the same Java object.

### Exercise 3. Flush Then contains

**Answer:** Flush does not detach; the entity can still be managed.

### Exercise 4. Clear Then find

**Answer:** The object before clear is detached; the object after find is a new managed instance.

### Exercise 5. Mutate Then Clear Immediately

**Answer:** Pending updates may be lost if not flushed. Clear does not auto-commit.

### Exercise 6. Commit on an Application-Managed EM

**Answer:** The context can continue to exist if the EntityManager has not been closed.

### Exercise 7. Commit in a Transaction-Scoped Context

**Answer:** A transaction-scoped context typically ends with the transaction, unlike extended/application-managed contexts.

### Exercise 8. Does @Version Auto-Refresh?

**Answer:** No. Version helps detect stale writes, not make the context receive updates from elsewhere immediately.

### Exercise 9. Bulk JPQL UPDATE

**Answer:** Managed entities in the context may still hold stale state; consider flush/clear/refresh and versioning.

### Exercise 10. Detached Update

**Answer:** Mutating a detached object is not automatically dirty-checked. Use a managed entity or transactional merge/command.

### Exercise 11. CacheRetrieveMode.BYPASS

**Answer:** Targets the shared cache; does not guarantee bypassing a managed instance in L1.

### Exercise 12. Evict L2

**Answer:** Does not detach managed entities in an open context.

### Exercise 13. Lazy After close

**Answer:** Already-loaded values remain usable; unloaded lazy associations may fail. Map DTOs before leaving the boundary.

### Exercise 14. Many Entities in Batch

**Answer:** The context can retain many objects/snapshots causing memory growth. Use projections/chunks or flush+clear appropriately.

### Exercise 15. Flush Without Clear

**Answer:** Entities stay managed; memory does not necessarily drop.

### Exercise 16. Clear Yet Still Want to Edit the Old Entity

**Answer:** The entity is already detached; reload/merge it or redesign the scope.

### Exercise 17. OSIV

**Answer:** Can keep the EntityManager open across the HTTP request, but the service transaction is not necessarily still active in the serializer.

### Exercise 18. Spring @PersistenceContext

**Answer:** Typically injects a proxy routing by transaction/thread, not a global persistence context.

### Exercise 19. JPQL Query with Entity Already in L1

**Answer:** The query may execute SQL, while entity materialization respects the managed instance with the same identity.

### Exercise 20. Transaction Isolation

**Answer:** L1 state and database snapshot are two separate mechanisms; clear/new context does not automatically guarantee seeing the latest state under all isolation modes.

### Exercise 21. Application-Managed EM Used Across Threads

**Answer:** Unsafe because EntityManager is not thread-safe. Use a separate context per task/request.

### Exercise 22. contains vs. isLoaded

**Answer:** `contains` checks managed membership; `isLoaded` checks the load state of an entity/attribute.

### Exercise 23. Does Clear Delete DB Rows?

**Answer:** No. Clear detaches entities from the persistence context; it does not execute DELETE.

### Exercise 24. Why Is a DTO Usually Safe After the Service?

**Answer:** A fully constructed DTO containing no JPA entities/proxies can be used without keeping the context open.

## 39. Persistence Context Scope Design Checklist

Before finalizing a JPA use case, ask:

1. Is the EntityManager created by the application, container, or Spring?
2. Is the persistence context transaction-scoped, extended, or application-managed?
3. When does the context begin and end?
4. Which entities are actually managed?
5. Is an active transaction present when flushing/writing?
6. Does the context remain alive after commit?
7. Are there pending changes before clear/detach?
8. If merge is used, is the managed copy handled properly?
9. Are any lazy associations accessed after close?
10. Do DTOs contain JPA entities/proxies?
11. Is there N+1 in the mapper?
12. Do concurrent transactions make the context stale?
13. Does `@Version` satisfy concurrent update requirements?
14. Does bulk DML/native SQL make L1 stale?
15. When freshness is needed, use refresh or a fresh context?
16. Have L1 and shared L2 cache been distinguished?
17. Is CacheRetrieveMode used with wrong expectations about L1?
18. Do batch imports/reads retain too many entities?
19. Are flush+clear or chunked transactions needed?
20. Is an EntityManager shared across threads?
21. Are cleanup/rollback/close explicit?
22. Do tests use clean contexts and committed fixtures?
23. Is OSIV hiding lazy-loading outside the service?
24. Is query performance measured with explicit cache settings?
25. Is a long-lived context truly more necessary than a short unit of work?

## 40. Conclusion

**The persistence context is JPA's entity management boundary**, while also providing the first-level cache/identity map.

~~~text
                      EntityManagerFactory
                               |
                +--------------+--------------+
                |                             |
                v                             v
         EntityManager A               EntityManager B
                |                             |
                v                             v
         Persistence PC A              Persistence PC B
                |                             |
         Item#101 object A              Item#101 object B
         identity + state               identity + state
                |                             |
                +--------------+--------------+
                               |
                               v
                            Database

Within one context:
    same entity identity -> same managed instance

Between two contexts:
    independent managed instances, possibly different snapshots

When context ends/clears/detaches:
    object is no longer dirty-checked by that context
~~~

Key principles:

- **L1 is per persistence context**, not a global cache.
- **`find()` may return an already-managed instance**, without necessarily re-SELECTing.
- **`flush()` synchronizes SQL but does not detach.**
- **`clear()` and `detach()` stop management**, without auto-flushing/committing.
- **`close()` ends an application-managed context.**
- **`commit()` affects the transaction, while managed lifecycle depends on context scope.**
- **`refresh()` can reload managed state**, but can overwrite pending edits.
- **`@Version` protects against stale writes**, without automatically refreshing other contexts.
- **Bulk DML, lazy loading, large batches, and long-lived contexts** require a consistent state/memory management plan.
- **L2 cache/query cache does not replace L1 identity and dirty checking.**
- EntityManager requires explicit ownership, transaction scope, thread safety, and cleanup.

**Treat the persistence context as the entity retention and management scope of a unit of work, not an application-wide cache store. Knowing exactly how long it lives is essential for accurate data, avoiding stale state, and controlling memory in JPA applications.**
