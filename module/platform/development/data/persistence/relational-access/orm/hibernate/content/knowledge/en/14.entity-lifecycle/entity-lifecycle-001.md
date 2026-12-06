# Transient, Managed, Detached, and Removed States

## 1. Why Understanding the Entity Lifecycle Matters

In a Java application using Jakarta Persistence (JPA) with Hibernate ORM, a Java object annotated with `@Entity` is not automatically written to the database. Whether Hibernate tracks that object, generates SQL for it, or ignores its changes depends on its **entity lifecycle state** and the **persistence context** to which the object may belong.

Consider the same class:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }

    public void rename(String name) {
        this.name = name;
    }

    public void reprice(BigDecimal price) {
        this.price = price;
    }
}
~~~

The imports for this example include the corresponding annotations from `jakarta.persistence` (`Entity`, `Table`, `Id`, `GeneratedValue`, `GenerationType`, `Column`, `Version`) and `java.math.BigDecimal`. This class is used only as a running example; the actual `products` table must have a matching schema.

We can create a `Product` with `new`, query it from the database, remove it from the persistence context, and then request its deletion. Those four moments have different ORM behaviors even though it is the exact same class.

### The Four Core States

| State | Common Name | Managed by the Current Persistence Context? | Data Semantics |
|---|---|---|---|
| **Transient** | New, new/transient | No | A new object not yet placed under persistence management; no save request from the ORM yet |
| **Managed** | Persistent | Yes | The ORM tracks its state and can synchronize changes on flush |
| **Detached** | Detached | No | Previously had a persistence identity, but is not currently managed by this context |
| **Removed** | Removed | Marked for deletion in the context; no longer a normal managed entity for standard operations | The ORM has received a deletion request; the SQL DELETE may not have executed yet |

> **Key point:** The state of an entity and the state of the **database row** are not the same thing. Calling `persist()`, `remove()`, or modifying a managed entity does not guarantee that SQL has already been executed immediately. `flush` and the transaction determine when work is synchronized to the database; `commit` determines the durability of changes in a successful transaction.

## 2. Persistence Context: The Foundation of Entity States

A **persistence context** is the scope within which Hibernate/JPA manages a set of entity instances, typically accessed via `EntityManager`. In the native Hibernate API, `Session` is the corresponding concept. The persistence context is often referred to as the **first-level cache**.

You can visualize it as:

~~~text
Application (Java objects)
          |
          v
   EntityManager / Session
   +-----------------------------+
   | Persistence Context         |
   |                             |
   | Identity map                |
   | Entity snapshots            |
   | Managed entity instances    |
   | Pending inserts/updates/... |
   +-----------------------------+
          |
          | flush SQL within transaction
          v
    JDBC -> Relational Database
~~~

This is a conceptual diagram; details of snapshots and action queues depend on Hibernate. What matters is that **an EntityManager is not just a SQL-calling tool**. It maintains managed objects and knows whether an object has changed compared to its initial state.

### 2.1. Uniqueness of an Entity Instance Within a Context

Within a single persistence context, for a given entity identity, the provider maintains **one representative managed instance**. For example:

~~~java
Product first = em.find(Product.class, productId);
Product second = em.find(Product.class, productId);

System.out.println(first == second); // Typically: true within the same context
~~~

If the entity is already in the context, Hibernate can return the existing instance without issuing another SELECT. When using two different contexts, two Java instances can represent the same DB row without being the same object reference.

This explains why **a detached object cannot be treated as the same managed instance in a new EntityManager**, even if both share the same `id`.

### 2.2. Do Not Confuse the First-Level Cache with the Second-Level Cache

The first-level cache belongs to the persistence context and is tied to entity lifecycle management. The second-level cache is an optional Hibernate mechanism that can share data across sessions. A detached entity does not become managed merely because its data resides in the second-level cache. For dirty checking to work, the entity instance must still belong to an appropriate persistence context.

### 2.3. Persistence Context and Transaction Are Not Completely Identical

In Java SE, applications typically create an `EntityManager` and manage resource-local transactions themselves. In Spring/Jakarta EE environments, the `EntityManager` may be managed per transaction. Keeping an `EntityManager` open for a long time does not mean it belongs to the same transaction; conversely, one transaction can encompass multiple entity operations within a context.

There are context types with different scopes (such as transaction-scoped and extended persistence contexts in supported environments). This lesson uses the common model: **one data-manipulation use case within one transaction and one explicitly managed persistence context**.

`EntityManager` is not thread-safe. Do not share a single `EntityManager` across independent requests or threads to save context creation cost.

## 3. State Transition Diagram

~~~text
                         new Product(...)
                                |
                                v
                        TRANSIENT (new)
                                |
                          persist() or
                          cascade PERSIST
                                |
                                v
                      MANAGED (persistent)
                        /       |         \
                       /        |          \
              remove()       detach()     clear()/close()
                  |          (or context ends)
                  v             |              |
               REMOVED          +--------------+
                  |                            |
          flush / commit                       v
          -> DB DELETE                      DETACHED
                  |                            |
                  |                         merge()
                  |                            |
                  |                            v
                  |                    MANAGED COPY
                  |
             transaction commit
             entity is no longer
             managed as before

   find()/query/getReference() on an existing entity
                -> returns a managed instance/reference

   rollback -> transaction does not commit changes;
               context must be handled/discarded per usage model
~~~

The diagram focuses on typical flows, not every case defined in the specification. For instance, `merge()` with a transient object can also create a new managed instance, and `persist()` on a removed entity has its own rules. Hibernate has native extensions such as `Session.update()` in specific APIs/versions, but you should learn the Jakarta Persistence contract first.

### Table of Key Calls

| Operation | Typical Input | Primary Result / Meaning |
|---|---|---|
| `new Product(...)` | None | Creates a transient object |
| `em.persist(entity)` | Transient | Places that exact instance into the managed state; schedules an insert |
| `em.find(Product.class, id)` | ID key | Returns a managed entity or `null` if not found |
| `em.getReference(Product.class, id)` | ID key | Returns a managed reference, which may not have loaded all data yet |
| `em.merge(entity)` | Detached (or transient) | Returns a **managed instance containing the copied state**; the input does not itself become managed |
| `em.remove(entity)` | Managed | Transitions the entity to removed; schedules deletion |
| `em.detach(entity)` | Managed | Evicts the instance from the context, making it detached |
| `em.clear()` | Context | Evicts all entities from the context, discarding unsynchronized changes per context mechanics |
| `em.close()` | Application-managed EntityManager | Closes the context; previously managed entities become detached |
| `em.refresh(entity)` | Managed | Reloads state from the DB, overwriting in-memory changes on the instance |
| `em.flush()` | Valid context/transaction | Synchronizes pending changes to the DB without **committing yet** |
| `em.contains(entity)` | Object | Checks whether the entity is currently managed in this context per the JPA contract |

You cannot use `em.contains()` to conclude "whether a row exists in the database"; a transient object does not yet have a DB row, a detached object may still have a DB row, and a removed entity may still have a row not yet deleted before flush.

## 4. Transient: New Java Object Not Yet Managed by the ORM

### 4.1. Creating a Transient Object

~~~java
Product product = new Product(
    "JAVA-001",
    "Java Persistence Guide",
    new BigDecimal("299.00")
);
~~~

This is a new Java object. Hibernate does **not** track its changes merely because the class is annotated with `@Entity`.

~~~java
product.rename("Hibernate Basics");
// No INSERT/UPDATE is automatically generated just by calling a setter.
~~~

With `@GeneratedValue`, the ID is usually not assigned yet on a newly instantiated object with `new`; however, **do not use `id == null` as an absolute lifecycle test**. With manually assigned IDs, a transient entity can have a non-null ID. Conversely, a detached instance still has an ID, and a new managed entity may be assigned an ID before or after the SQL INSERT depending on the generator.

### 4.2. Transitioning from Transient to Managed with persist()

~~~java
em.getTransaction().begin();

Product p = new Product(
    "JAVA-001",
    "Java Persistence Guide",
    new BigDecimal("299.00")
);

em.persist(p);      // p becomes managed.
p.reprice(new BigDecimal("319.00"));

em.getTransaction().commit();
~~~

`persist(p)` does not return an entity. The instance `p` itself is placed under the context's management. While still inside the transaction, subsequent changes can be tracked by Hibernate and written out with the appropriate final data.

**Do not equate `persist` with an immediate INSERT at the call line.** Hibernate can defer SQL until flush/commit, though with certain ID strategies like `IDENTITY`, the provider may need to execute the INSERT early to obtain the database-generated key. Therefore, when the ID appears and when SQL runs depend on the ID generator, flush mode, provider, and transaction context.

### 4.3. Persist Is Not an Upsert Operation

The following snippet is not the way to update an existing entity:

~~~java
Product old = ...; // Detached entity previously saved
em.persist(old);   // Not a standard JPA update operation.
~~~

The JPA contract reserves `persist` primarily for new entities. Passing a detached entity may throw `EntityExistsException` at call time or another `PersistenceException` at flush/commit, depending on when it is detected.

If you want to modify data of an existing entity, you must understand managed vs. detached and choose to either look up the managed entity and modify it, or use `merge` appropriately.

### 4.4. Cascading PERSIST

A transient entity can be brought into the managed state via cascade from another entity:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
~~~

When persisting `Order`, the associated `OrderLine` instances can be persisted through cascade if the object graph and owning references are properly set up. Cascade does not change the fundamental semantics of `persist` and does not automatically fix a bidirectional relationship that is missing its owning side.

Do not blindly apply `CascadeType.ALL` to every association: cascading remove to a shared entity like `Customer` or `Category` can cause unintended data loss.

## 5. Managed: Hibernate Tracks the Object in the Context

### 5.1. Becoming Managed via find()

~~~java
em.getTransaction().begin();

Product p = em.find(Product.class, productId);
if (p == null) {
    throw new IllegalArgumentException("Product not found");
}

p.rename("Updated product name");
p.reprice(new BigDecimal("349.00"));

em.getTransaction().commit();
~~~

Here, `em.update(p)` is not called. Hibernate tracks the state of the managed entity, detects changes, and can generate a SQL `UPDATE` on flush.

This is **dirty checking**.

### 5.2. Dirty Checking and Flush

~~~text
find() or persist()
      |
      v
Managed entity in context
      |
      +-- p.rename(...)
      +-- p.reprice(...)
      |
      v
flush()
      |
      +-- check for changes
      +-- generate necessary INSERT/UPDATE/DELETE
      v
Database transaction (not necessarily committed yet)
~~~

Hibernate can use snapshots or corresponding enhancement mechanisms to detect changes. There is no need to call a separate save method after every setter on a managed entity, provided the entity remains managed and the transaction/flush permits writes.

Illustrative SQL example:

~~~sql
UPDATE products
SET name = ?, price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

The exact SQL depends on the mapping, Hibernate version, `@DynamicUpdate` configuration, optimistic locking, and dialect. With `@Version`, Hibernate typically adds a version condition to detect concurrent modifications.

### 5.3. Managed Does Not Mean Every Change Is Written Under All Circumstances

Several conditions apply:

- The entity might be read in a read-only transaction or a persistence context configured as read-only in Hibernate; dirty checking/flush behavior may be restricted.
- Attributes marked `@Transient` are not persistent state.
- `@Column(updatable = false)` does not participate in UPDATE statements for that mapping.
- Unflushed changes do not necessarily appear in the DB.
- If the transaction rolls back, changes are not committed.
- If the entity is detached before flush, post-detach changes are no longer tracked by the old context.
- Calling `refresh` can overwrite unsynchronized changes.

Therefore, saying "managed auto-saves" is shorthand: more accurately, **the provider can detect and synchronize changes of a context-managed entity when flush/transaction conditions permit**.

### 5.4. Managed Reference and Lazy Loading

~~~java
Product reference = em.getReference(Product.class, productId);
~~~

`getReference` can return a proxy/reference that has not yet issued a full SELECT. It participates in persistence context management and can be used to set a foreign key by ID in some scenarios. However, `getReference` **does not immediately verify that the row actually exists**. Errors such as `EntityNotFoundException` or an FK violation can surface later on access or flush.

When an uninitialized lazy proxy is detached and code tries to read an attribute that requires loading from the DB, Hibernate may throw `LazyInitializationException`. This is a consequence of context/lazy state, not because the Java object suddenly lost fields that had already been read.

## 6. Detached: Entity Has Left the Persistence Context

### 6.1. What Is Detached?

A detached entity is an object that previously represented a managed entity, but is **no longer tracked by the persistence context currently in use**. Its values remain in Java memory. It typically retains its `id` and loaded properties, yet subsequent changes do not automatically generate UPDATE statements in the old context.

Typical causes:

- Calling `em.detach(entity)`.
- Calling `em.clear()`, which causes all managed entities in the context to leave it.
- Closing an application-managed `EntityManager` via `em.close()`.
- Ending a framework/container-managed persistence context scope; code still holds a reference to the object, but the context is gone.
- Passing data across different layers or requests: an entity from a previous request still exists in Java, but the context that created it no longer exists.

An entity **does not automatically become detached just because execution leaves a Java method**; its state depends on whether the persistence context still manages it. An extended persistence context can outlive a single transaction, so ending a transaction does not always equate to detaching. The common model in transaction-scoped applications is that entities are no longer managed once the context ends.

### 6.2. Detached After Closing the EntityManager

~~~java
Product detached;

EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    Product managed = em.find(Product.class, productId);
    if (managed == null) {
        throw new IllegalArgumentException("Missing product");
    }

    detached = managed;
    em.getTransaction().commit();
} finally {
    em.close();
}

detached.rename("Renamed outside context");
// This only modifies the Java object.
// No automatic UPDATE from the closed EntityManager.
~~~

The `detached` object can still be used to display properties that were already loaded. However, reading an uninitialized lazy association can fail because there is no longer a session to load the data.

### 6.3. Calling detach() on a Specific Entity

~~~java
em.getTransaction().begin();

Product product = em.find(Product.class, productId);
em.detach(product);

product.reprice(new BigDecimal("399.00"));

em.getTransaction().commit();
// Modifications on product after detach are not dirty-checked by this context.
~~~

Calling `detach` removes the object from management; by itself it **does not create a request to delete the DB row**. The `detach` operation does not mean the entity is "unloaded from RAM"; the Java object is still retained by application references.

If the entity has associations configured with `cascade = CascadeType.DETACH` or `ALL`, the detach operation can propagate across configured relationships. Consider cascades carefully to avoid surprises when detaching a large graph.

### 6.4. clear() Detaches All Entities and Can Lose Unflushed Changes

~~~java
em.getTransaction().begin();

Product p = em.find(Product.class, productId);
p.rename("Unflushed change");

em.clear(); // Clear persistence context.

em.getTransaction().commit();
~~~

Because `clear()` evicts all managed objects and can discard unsynchronized changes, the new name in this example **should not be expected to be saved**. Note that SQL statements already flushed prior to `clear` still belong to the transaction and may be committed or rolled back depending on the transaction; `clear` is not a SQL `ROLLBACK` command.

If the goal is to persist changes and then reduce context memory usage, you usually must call `flush()` **before** `clear()`:

~~~java
em.flush(); // Send pending SQL changes.
em.clear(); // Detach entities and release management.
~~~

This pair of calls often appears in batch processing. However, flushing does not commit; if the transaction rolls back afterward, the flushed SQL statements are also rolled back.

### 6.5. Detached Does Not Mean the Database Always Still Has the Record

Suppose service A reads `Product(id=10)` and closes its context. Service B deletes the product in another transaction. The old object in service A still exists in RAM with `id=10`, but the DB row may already be gone.

Therefore, you cannot infer "has ID + detached" means the data still exists. When you need to verify current existence, use an appropriate transaction and query; when you need to prevent overwriting stale data, consider optimistic locking.

## 7. merge(): Working with Detached Objects

### 7.1. The Most Important Point: merge Returns a Different Managed Instance

This is a common misconception when working with JPA:

~~~java
Product detached = ...; // An entity that has left the context.

em.getTransaction().begin();

Product managed = em.merge(detached);

System.out.println(managed == detached); // Typically: false

em.getTransaction().commit();
~~~

`merge(detached)` **does not turn the `detached` reference itself into a managed entity**. It copies the persistent state of the input into a corresponding managed instance in the context and **returns that managed instance**.

If the context already holds an entity with the same identity, the provider uses that existing managed instance to merge the state. If not, the provider may need to load the entity from the DB or create an appropriate managed instance. The details of SELECT/INSERT/UPDATE depend on the input state, version, ID, and provider.

Diagram:

~~~text
      Detached Product (D)
      id = 42, price = 399
                |
                | em.merge(D): copy persistent state
                v
      Managed Product (M)
      id = 42, price = 399
                |
           flush/commit
                |
                v
           DB row id=42

      D remains DETACHED.
      M is the managed instance in the current context.
~~~

### 7.2. Mistake: Continuing to Modify the Detached Object After merge

~~~java
em.getTransaction().begin();

Product managed = em.merge(detached);
detached.rename("New title after merge"); // Modifies the original detached object.

em.getTransaction().commit();
~~~

The modification on `detached` after merging **does not automatically synchronize** to `managed`. If you want changes to be saved, operate on the returned instance:

~~~java
em.getTransaction().begin();

Product managed = em.merge(detached);
managed.rename("New title after merge");

em.getTransaction().commit();
~~~

Also remember that not every Java property is copied: only persistent state per valid mappings and appropriate merge cascades. `@Transient` fields do not become DB properties just because of a merge.

### 7.3. merge() Does Not Mean UPDATE Only

With a transient object that has never been saved:

~~~java
Product p = new Product(
    "JAVA-NEW",
    "New product",
    new BigDecimal("129.00")
);

em.getTransaction().begin();

Product managed = em.merge(p); // Can create a new managed copy.
em.getTransaction().commit();
~~~

The `merge` contract accepts copying the state of a transient object to create a new managed instance, which can lead to an INSERT. However, if the intent is clearly to create a new entity, `persist` is usually more direct and easier to understand: it does not create a separate managed copy of the new entity.

`merge()` is not a "safe upsert regardless of input data". With entities that already have keys/`@Version`, the provider may distinguish detached vs. transient differently, and can throw an optimistic locking error or fail when the row no longer exists. You should not rely on merge to automatically resurrect a deleted record or recreate a row with an old ID without control.

### 7.4. Another Way to Update: Load the Managed Entity and Edit Selectively

In many services, a more controllable option is:

~~~java
@Transactional
public void changeProductPrice(long id, BigDecimal requestedPrice) {
    Product managed = em.find(Product.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Product not found");
    }

    managed.reprice(requestedPrice);
}
~~~

This code assumes framework-managed transactions. Only one property is permitted to be modified, so the service does not accidentally copy stale fields from a detached object onto a managed entity that already has newer data.

If an application receives data over HTTP, distinguish between a **request DTO** and an **entity**. Do not accept a full detached entity directly from the client and merge it unchecked, as that can lead to unauthorized field modifications or overwriting values the request did not intend to update.

### 7.5. When merge Risks Overwriting Newer Data

Suppose:

1. Request A reads a product priced at 100 and returns a detached entity.
2. Request B changes the price in the DB to 120 and commits.
3. Request A sends back the old object with only a new name, while the price in the detached object is still 100.
4. The service calls `merge(detached)`.

Without concurrency control, copying the old state can bring the price 100 back. `@Version` helps detect optimistic locking conflicts; when the detached entity's version is older than the DB version, the provider can report an error at merge, flush, or commit.

Do not view `@Version` as merely a technical column. It helps transactions detect that data has changed since the previous read. However, if other systems modify the DB directly without updating the version properly, that protection is weakened.

### 7.6. Cascading MERGE Across a Graph

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.MERGE)
private List<OrderLine> lines;
~~~

When merging `Order`, the merge action can propagate to `OrderLine` per the mapping. `CascadeType.MERGE` does not imply `CascadeType.PERSIST`, nor does cascading on a collection replace the obligation to synchronize the owning side of a bidirectional relationship.

With large graphs, merge can touch many entities and trigger unexpected queries/updates if the detached payload contains unvetted data.

### 7.7. Native Hibernate Operations Are Not Identical to JPA merge

Hibernate has APIs like `Session` and certain reattachment operations in specific versions. Older examples may use `Session.update(detached)` or `saveOrUpdate`. Signatures and recommended usage may differ across Hibernate 5, 6, and newer releases.

What to remember about **JPA `EntityManager.merge`** is: **copy state and return a managed instance**. Do not mix this model with reattaching the same instance in some native APIs without clearly understanding the contract and version.

## 8. Removed: Entity Marked for Deletion from Persistence

### 8.1. remove() on a Managed Entity

~~~java
em.getTransaction().begin();

Product p = em.find(Product.class, productId);
if (p != null) {
    em.remove(p);
}

em.getTransaction().commit();
~~~

`em.remove(p)` marks the entity for deletion. The SQL `DELETE` may not execute immediately at the call, but is synchronized on flush/commit depending on the provider, constraints, cascades, and transaction.

~~~text
Managed Product
     |
     | em.remove(product)
     v
Removed Product
     |
     | flush
     v
DELETE FROM products WHERE id = ?
     |
     | commit
     v
Row is deleted if transaction succeeds
~~~

Removed is a **lifecycle state within the persistence context**, not a state meaning "the Java object has been freed". The object can still exist in RAM after calling `remove()`, but you should not continue using it like a normal managed entity to modify business data.

### 8.2. remove() Does Not Accept a Detached Entity Like a Managed Entity

Common mistake:

~~~java
Product detached = ...; // Has already left the context

em.getTransaction().begin();
em.remove(detached); // May throw IllegalArgumentException per JPA.
em.getTransaction().commit();
~~~

In JPA, `remove()` requires an appropriate managed entity in the context; passing a detached entity is not a standard valid deletion path.

The common approach is to retrieve the managed entity within the transaction:

~~~java
em.getTransaction().begin();

Product managed = em.find(Product.class, productId);
if (managed != null) {
    em.remove(managed);
}

em.getTransaction().commit();
~~~

Alternatively, if you already have a detached entity, you might consider calling `merge` first and then `remove` on **the returned managed instance**, though you must pay attention to stale state, version, and graph-copying cost. For deleting by ID, `find` then `remove` usually expresses the intent more clearly.

### 8.3. "Removed" Does Not Mean "Permanently Deleted from the Database"

If the transaction rolls back, a previously flushed DELETE is also rolled back per DB transaction semantics. If deletion fails due to an FK constraint, the transaction may be marked rollback-only or throw an exception. If the session does not flush, the DELETE statement may not have been sent yet.

After a transaction failure, you should not continue relying on the object graph and context as if all changes were cleanly restored. The safe approach in application-managed persistence is typically to roll back, close/discard the untrusted context, and create a new context for the next use case.

### 8.4. Physical Deletion vs. Soft Deletion

`EntityManager.remove` by default leads to deleting the data as an entity row, but Hibernate and applications can configure **soft delete** (marking status instead of executing a physical DELETE). Some Hibernate versions provide `@SoftDelete` or other extension mechanisms.

Therefore, when saying `remove` "deletes", distinguish between:

- **JPA semantics:** the entity transitions to removed and is no longer treated as an existing persistent entity per the mapping.
- **Actual SQL/DB:** physical DELETE or a separately configured soft-delete mechanism.
- **Business logic:** cancellation, archiving, restoration, history retention, and dependent relationships must be designed separately.

### 8.5. Cascade REMOVE and orphanRemoval

~~~java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

`CascadeType.REMOVE` can propagate the remove operation from parent to child when the parent is removed. `orphanRemoval = true` handles a child detached from its owning association per the applicable JPA rules.

These two mechanisms are not identical. In particular, **never casually cascade remove to shared entities**, such as `Order.customer` or `Employee.department`. Deleting an order must not delete the customer if the customer has an independent lifecycle.

DB FK constraints can still block deletion if related records have not been handled. Hibernate does not automatically turn every business constraint into a valid cascade.

### 8.6. Re-persisting a Removed Entity?

Under the JPA contract, there are specific rules for calling `persist()` on an entity already marked removed within the same persistence context, but you should not use "remove then persist to undo deletion" as a normal CRUD flow. It is prone to state, cascade, flush, and version subtleties. In business logic, if an operation means restoring a product, design an explicit restore behavior (especially with soft delete) rather than guessing about pending SQL.

## 9. Flush, Commit, Rollback: Not Synonymous with State Transitions

**Flush** synchronizes changes in the persistence context to the database via the required SQL statements. **Commit** confirms the transaction successfully. These are two distinct events.

~~~java
em.getTransaction().begin();

Product p = new Product(
    "JAVA-004", "Transactions", new BigDecimal("189.00")
);
em.persist(p);

em.flush(); // INSERT may have executed, but NOT YET committed.

em.getTransaction().rollback();
// Flushed SQL belongs to the rolled-back transaction and is not committed.
~~~

Do not infer that calling `flush()` makes an entity detached. A normal managed entity remains managed by the context after flush; it can still be modified and dirty-checked further. Conversely, `em.clear()` or `em.detach()` alters the relationship between an entity and the context without being a commit action.

### 9.1. When Does Hibernate Auto-Flush?

With `FlushModeType.AUTO`, the provider guarantees appropriate synchronization rules, such as before commit and when needed for queries to reflect pending changes per the specification. Hibernate may decide to flush before a query depending on the query and involved tables; not every SELECT necessarily triggers a flush.

~~~java
em.setFlushMode(FlushModeType.AUTO);
em.getTransaction().begin();

Product p = new Product(
    "JAVA-005", "Flush Example", new BigDecimal("99.00")
);
em.persist(p);

List<Product> result = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class)
    .setParameter("sku", "JAVA-005")
    .getResultList();

em.getTransaction().commit();
~~~

This example uses `jakarta.persistence.FlushModeType`. With `FlushModeType.COMMIT`, the provider may defer synchronization until commit; how queries observe unflushed changes depends on specification rules and implementation. Hibernate provides additional flush modes in its native API.

There is no need to call `flush()` after every setter. Use explicit flush when there is a clear business or technical reason, such as catching a constraint violation before a subsequent processing step or reducing batch size before calling clear.

### 9.2. Rollback Does Not Revert Java Objects to Their Original State

~~~java
em.getTransaction().begin();
Product managed = em.find(Product.class, productId);
managed.rename("Uncommitted name");

em.getTransaction().rollback();
~~~

The database does not commit the change. However, `managed` in RAM may still retain the new name. **A transaction rollback is not an undo operation for every Java assignment.** After a transaction failure, you should not continue using the old persistence context or entity state as if it had been accurately reloaded from the DB. In typical resource-local flows, rolling back, closing the untrusted context, and starting the next use case with a fresh context is a safe management pattern.

### 9.3. You Might Not See Exactly One SQL Statement per Change

~~~java
em.getTransaction().begin();

Product p = new Product(
    "JAVA-006", "Before", new BigDecimal("120.00")
);
em.persist(p);
p.rename("After");

em.getTransaction().commit();
~~~

If the SQL INSERT is deferred, Hibernate can put the final name directly into the INSERT. With an `IDENTITY` generator, the INSERT may run early to obtain the key; in that case, another SQL statement may be required. **The managed state does not dictate the exact number of SQL statements.**

## 10. Related APIs: contains, find, getReference, refresh, lock

### 10.1. contains() Answers a Question About the Context

~~~java
Product p = new Product(
    "JAVA-007", "Demo", new BigDecimal("50.00")
);

boolean before = em.contains(p);  // false: transient.

em.getTransaction().begin();
em.persist(p);

boolean during = em.contains(p);  // true: managed.

em.detach(p);
boolean after = em.contains(p);   // false: detached.

em.getTransaction().commit();
~~~

`em.contains()` is not a query asking "does this row exist in the DB?". A detached entity may still have a row in the DB, a new managed entity may not have flushed its INSERT yet, and a removed entity may not have been physically deleted yet. `contains` should only be understood under the persistence context's current instance-management contract.

### 10.2. find and getReference

~~~java
Product found = em.find(Product.class, productId);
Product ref = em.getReference(Product.class, productId);
~~~

`find` returns a managed instance if present or `null` if it does not exist according to the corresponding lookup result. `getReference` can return a managed reference without loading data immediately; accessing the proxy or using a non-existent ID can lead to a deferred error. `getReference` is not an existence check.

### 10.3. refresh() Overwrites In-Memory Changes

~~~java
em.getTransaction().begin();

Product managed = em.find(Product.class, productId);
managed.rename("Not yet saved");

em.refresh(managed);
// Data from DB is reloaded; unflushed name change may be lost.

em.getTransaction().commit();
~~~

`refresh` is for managed entities; passing a regular detached object is invalid per JPA. If an association configures cascade REFRESH, refresh can propagate per the mapping. Do not use refresh as a default step after every update.

### 10.4. lock() Is Not Equivalent to merge

`em.lock(managed, lockMode)` applies locking per the JPA contract and corresponding transaction/database behavior. It is not a way to bring a detached object back to managed like `merge`. If you need to lock an entity not yet in the context, obtain a managed instance via `find`/query first and then perform locking.

## 11. Transaction-Scoped Context and Service Boundaries

A Spring application typically has services using a transaction-scoped persistence context:

~~~java
@Service
public class ProductService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void rename(long id, String newName) {
        Product managed = em.find(Product.class, id);
        if (managed == null) {
            throw new IllegalArgumentException("Not found");
        }
        managed.rename(newName);
    }
}
~~~

This example is in a Spring environment and requires the corresponding `@Service`, `@Transactional`, and `@PersistenceContext` imports/configuration. In Java SE with `RESOURCE_LOCAL`, use `EntityTransaction.begin/commit/rollback` rather than expecting Spring annotations to take effect automatically.

In the typical transaction-scoped model, entities usually become detached when the transaction's persistence context ends. However, **merely exiting a Java method does not automatically detach an entity**: if an outer transaction is still active and the context still manages it, the entity can remain managed. Jakarta Persistence also provides an extended persistence context in supported environments, where managed entities can live across multiple transactions.

`EntityManager` is not thread-safe. Do not share a single `EntityManager` across multiple independent requests or threads to "keep" managed entities; doing so complicates concurrency, memory, and stale data.

### DTO Example Instead of Passing Entities Across Requests

An HTTP request can carry data:

~~~java
public record RenameProductRequest(String newName) {}
~~~

The service processes it using a managed entity within a transaction:

~~~java
@Transactional
public void rename(long id, RenameProductRequest request) {
    Product managed = em.find(Product.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Product not found");
    }
    managed.rename(request.newName());
}
~~~

The advantage is that only the allowed property is updated. This avoids taking a detached entity of uncertain origin and merging all of its stale state into the context, which could overwrite unrelated fields or create authorization issues.

## 12. Cascades and States Within an Entity Graph

A managed entity can reference multiple objects in different states:

~~~text
PurchaseOrder  (managed)
  |
  +-- Customer    (managed or detached)
  |
  +-- OrderLine A (managed)
  |
  +-- OrderLine B (newly created transient)
~~~

**Not every object referenced from a managed entity automatically becomes managed.** Cascade determines which JPA operations propagate to which associations.

| CascadeType | Primary Meaning |
|---|---|
| `PERSIST` | Propagates `persist` calls to related entities |
| `MERGE` | Propagates `merge`/state copying to the appropriate graph |
| `REMOVE` | Propagates `remove` to related entities |
| `REFRESH` | Propagates `refresh` |
| `DETACH` | Propagates `detach` |
| `ALL` | Includes all standard cascade types listed above |

Example:

~~~java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = { CascadeType.PERSIST, CascadeType.MERGE },
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

When persisting an order containing transient lines, cascade PERSIST can bring those lines into the managed state. Still, you must **synchronize the owning side of the bidirectional relationship**:

~~~java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setPurchaseOrder(this);
}
~~~

This snippet assumes `OrderLine` has an appropriate setter/method and a `@ManyToOne` mapping to `PurchaseOrder`. Cascade does not replace the foreign key consistency requirement.

Be careful with:

~~~java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
~~~

A customer is typically shared across multiple orders. Cascading REMOVE from order to customer can accidentally delete shared data or hit FK constraints. Choose cascades based on business lifecycle, not simply on whether the relationship is unidirectional or bidirectional.

### OrphanRemoval Is Not the Same as Remove

`orphanRemoval = true` applies to `@OneToOne` and `@OneToMany` in appropriate situations, to handle a child that is no longer attached to its owning association. Deletion can occur when detaching a child from the collection without calling `em.remove(child)` directly. However, detachment and synchronization between sides must match the mapping; do not enable orphan removal for entities with a shared lifecycle.

## 13. An End-to-End Flow Illustrating the Four States

~~~java
// 1) Create: TRANSIENT.
Product product = new Product(
    "JAVA-101", "Intro to Hibernate",
    new BigDecimal("200.00")
);

// 2) Save: this instance becomes MANAGED in em1.
EntityManager em1 = emf.createEntityManager();
try {
    em1.getTransaction().begin();
    em1.persist(product);
    em1.getTransaction().commit();
} finally {
    em1.close();
}

// 3) em1 context closed: product becomes DETACHED.
product.rename("Hibernate ORM Fundamentals");

// 4) Using a new context, merge returns a MANAGED COPY.
EntityManager em2 = emf.createEntityManager();
try {
    em2.getTransaction().begin();
    Product managedCopy = em2.merge(product);
    managedCopy.reprice(new BigDecimal("220.00"));
    em2.getTransaction().commit();
} finally {
    em2.close();
}

// 5) Delete in a new context: MANAGED -> REMOVED.
EntityManager em3 = emf.createEntityManager();
try {
    em3.getTransaction().begin();
    Product managed = em3.find(Product.class, product.getId());
    if (managed != null) {
        em3.remove(managed);
    }
    em3.getTransaction().commit();
} finally {
    em3.close();
}
~~~

Key takeaways from this example:

1. `new Product` creates a transient object, not a database row.
2. `persist` puts that exact object into the managed state.
3. `close` turns the context's managed references into detached objects.
4. `merge` does not reattach the original object; it returns a managed copy.
5. `remove` operates on a managed entity and transitions it to removed.
6. All SQL depends on flush/transaction/ID strategy. If commit or merge fails, the happy-path flow above does not hold; production code needs complete error handling and rollback.

When an object has lazy associations, any part not loaded at detach time may be inaccessible outside the context, even though scalar attributes that were already loaded can still be read.

## 14. Lifecycle Callbacks: Events in the Entity Lifecycle

JPA provides callback annotations such as `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove`, and `@PostLoad`. These callbacks **are not the four states**, but hooks tied to specific provider events during entity management.

Example:

~~~java
@Entity
@Table(name = "audit_notes")
public class AuditNote {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String text;

    private Instant createdAt;
    private Instant updatedAt;

    protected AuditNote() {}

    public AuditNote(String text) {
        this.text = text;
    }

    @PrePersist
    void beforeInsert() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
~~~

The corresponding imports come from `jakarta.persistence` and `java.time.Instant`. When `persist` brings a transient entity into the context and the provider performs the persist operation, the `@PrePersist` callback can set timestamps. When a managed entity is modified and Hibernate prepares an UPDATE, `@PreUpdate` can be invoked according to the persistence provider's conditions.

### Is a Callback a Notification That the Transaction Has Committed?

**No.** `@PostPersist`/`@PostUpdate`/`@PostRemove` are tied to the persistence provider's lifecycle operations; they do not mean the transaction has committed successfully or that the event is visible to other systems. The transaction can still roll back after the callback runs.

If you want to emit business events only after a successful DB commit, you need an appropriate transaction synchronization mechanism or outbox/event publication, rather than emitting directly from a callback and assuming rollback will never happen.

### Does a Callback Turn a Detached Object into Managed?

No. `@PostLoad` runs when the provider loads an entity under the corresponding rules; it does not make an arbitrary detached object managed again. `@PreUpdate` is also not invoked just because you modify a detached object outside the context.

Callbacks do not replace the lifecycle APIs `persist`, `merge`, `remove` and should not contain complex database logic that breaks persistence context expectations.

## 15. Optimistic Locking and Stale Detached Entities

Working with detached entities often carries the risk of *stale state*. `@Version` is an important tool to help detect conflicts when multiple transactions update the same entity.

~~~java
@Version
@Column(name = "version", nullable = false)
private long version;
~~~

Suppose two requests both read a product at version 3:

~~~text
Request A                        Request B
---------                        ---------
Read Product v3                  Read Product v3
Rename                           Reprice
                                 Commit -> Product v4
Merge Product v3
Flush/commit -> detects
version mismatch
~~~

If the provider detects an optimistic locking conflict, it may throw `OptimisticLockException` or a related exception depending on the API and whether it occurs at merge, flush, or commit. Do not assume the error always appears right at `merge()`; it can also surface at flush or commit.

### Version Is Not a Solution for Every Conflict

The version mechanism is effective only if the relevant update paths follow the version and transaction conventions. Direct SQL outside the ORM that does not update the version can weaken conflict detection. Bulk JPQL updates and native SQL must also be evaluated separately regarding version and entity state in the context.

Furthermore, transactions with logic checking multiple rows or cross-entity invariants may still require unique constraints, transaction isolation, or other locking.

### Do Not Arbitrarily Set Version from Client Values

Clients should not be allowed to arbitrarily dictate version/ID values as a way to bypass optimistic locking. If an API uses a version in the request to detect concurrent edits, the service must compare it under an explicit contract and respond with an appropriate conflict error. A detached entity deserialized from a request is not automatically safe to merge.

## 16. Entity States and Native/Bulk Operations

### 16.1. Bulk JPQL UPDATE/DELETE Can Bypass Object-Level Dirty Checking

Example:

~~~java
em.getTransaction().begin();

int updated = em.createQuery(
    "update Product p set p.price = :price where p.sku like :prefix")
    .setParameter("price", new BigDecimal("199.00"))
    .setParameter("prefix", "JAVA-%")
    .executeUpdate();

em.getTransaction().commit();
~~~

Bulk updates run at the database level and do not go through individual managed entity setters and dirty checking in the same way as modifying entities one by one. Therefore, `Product` entities already managed in the context **may retain stale values in RAM** after the bulk SQL statement. `@Version`, lifecycle callbacks, and cascades must also be evaluated separately for bulk operations.

A common strategy after a bulk operation is to finish the current context/use case or consider an appropriate `clear`/refresh, while watching out for other unflushed changes before clearing. Do not call `clear` unconditionally when unsynchronized work remains.

### 16.2. Native SQL Outside the Context Can Leave Managed Objects Stale

Suppose a stored procedure or another application directly updates `products.price`. Hibernate does not automatically know about every external SQL change. An already-managed `Product` can keep the old price, because the first-level cache represents previously loaded state.

When refreshing values is mandatory, consider `refresh(managed)` or using a new context. However, `refresh` can overwrite unflushed changes, so you must deliberately choose the order of operations.

### 16.3. Batch Import: flush and clear Have Different Purposes

In a job creating thousands of entities:

~~~java
em.getTransaction().begin();

for (int i = 0; i < inputs.size(); i++) {
    InputRow row = inputs.get(i);

    Product p = new Product(
        row.sku(), row.name(), row.price()
    );
    em.persist(p);

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}

em.getTransaction().commit();
~~~

`flush()` synchronizes pending SQL; `clear()` evicts managed entities from the context to keep the context from growing too large. This is a conceptual pattern, not a guarantee that every 100 objects produce exactly one SQL batch. JDBC batching also depends on the generator, `hibernate.jdbc.batch_size` setting, dialect, and driver capabilities; `IDENTITY` typically limits batch insert opportunities.

After `clear()`, references to the created entities are detached. If the batch needs to continue operating on them, you must have a clear strategy (keep IDs, reload, or merge in an appropriate context).

## 17. Common Mistakes When Confusing States

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Calling a setter but database does not change | Entity is detached or context is read-only/unflushed | Verify context/transaction; load managed entity then modify |
| `persist` reports entity already exists | Passed a detached entity into persist | Do not use persist for updates; see find/merge |
| `remove` throws `IllegalArgumentException` | Object is not managed / is detached | Find managed entity by ID then remove |
| Calling `merge` but edits to original object still not saved | Input to merge remains detached | Use the managed object returned by merge |
| Recent edits lost after `clear` | Unflushed changes discarded with the context | Flush properly before clear if saving is intended |
| Calling `flush` then rollback leaves no row in DB | Flush is not commit | Understand transaction boundaries |
| Transaction ended yet object still holds new data | Rollback does not revert Java fields | Discard faulty context, reload in a new context |
| `LazyInitializationException` in controller | Unloaded proxy/collection became detached | Fetch for the use case or build DTO inside transaction |
| `OptimisticLockException` on merge | Stale detached entity, version already changed | Handle conflict, reload, ask user to decide |
| Adding new child to managed collection does not insert | Missing cascade PERSIST or child not persisted | Set owning side, persist, or cascade appropriately |
| Deleting parent causes FK error | Child still references it or cascade is wrong | Define lifecycle and foreign keys properly |
| Deleting an order affects the customer | Cascade REMOVE to a shared entity | Redesign cascade configuration |
| Reading managed object after bulk update shows old price | Bulk SQL does not auto-refresh first-level state | Controlled refresh/clear/new context |
| `getReference` creates proxy but ID does not exist | Reference does not always check DB immediately | Use find/query to verify when needed |
| Assuming entity is managed because it has an ID | Identity alone does not determine state | Check context, avoid guessing from null ID |
| `@PostPersist` ran but transaction later rolled back | Callback is not an after-commit event | Use outbox/transaction synchronization if needed |

### 17.1. "Not Saved" Is Not Always Because of a Missing save()

In JPA/Hibernate, a managed entity can be written on flush without calling `save`. When data does not change, separate these questions:

- Is the object actually managed by the current context?
- Did the transaction run and commit successfully?
- Was any rollback/exception swallowed?
- Is the field a persistent attribute?
- Is there `@Column(updatable = false)` or a read-only mapping?
- Was the change overwritten by `refresh` or another merge state?
- Did a bulk/native SQL statement make the old context stale?

These causes relate directly to lifecycle and transactions and cannot be fixed by sprinkling `persist` everywhere.

### 17.2. "Removed" Does Not Mean DELETE Has Committed

When an entity is in the removed state, the SQL DELETE may not have flushed yet, the transaction can still roll back, an FK constraint can block deletion, or the project may have configured soft delete. Distinguish between the time of the deletion request, the time the database executes SQL, and the time the transaction succeeds.

### 17.3. Do Not Pass Entities Across Boundaries Without Consideration

Entity objects often carry lazy associations, context state, and many fields that should not be exposed in an API. Returning entities directly as JSON or accepting entities back from clients and merging them can cause serialization loops, N+1 queries, lazy exceptions, mass assignment, or stale state overwrites.

Input/output DTOs with services operating on managed entities inside transactions is a more controllable approach in many applications.

## 18. Practice Exercises

### Exercise 1 — Identify the State

~~~java
Product p = new Product(
    "JAVA-501", "Example", new BigDecimal("90.00")
);
~~~

**Question:** What is the state of `p`, if `persist` has not been called and it has not been cascaded?

**Answer:** `transient`. Having `@Entity` on a class does not automatically make an object managed by a persistence context.

### Exercise 2 — Modifying a Managed Entity

~~~java
em.getTransaction().begin();
Product p = em.find(Product.class, id);
p.reprice(new BigDecimal("110.00"));
em.getTransaction().commit();
~~~

**Question:** Is it strictly necessary to also call `em.persist(p)` or `em.merge(p)`?

**Answer:** No. `p` is managed; Hibernate can detect changes and synchronize them on flush. If `find` returns `null`, the non-existent case must be handled before calling methods on it.

### Exercise 3 — Detached After Closing the Context

~~~java
Product p = em.find(Product.class, id);
em.close();
p.rename("Outside transaction");
~~~

**Question:** Will the new name be written automatically?

**Answer:** No, because `p` became detached from the closed context. You must use a new transaction/context and operate on an appropriate managed entity.

### Exercise 4 — The merge Trap

~~~java
Product managed = em.merge(detached);
detached.reprice(new BigDecimal("150.00"));
~~~

**Question:** Which object is tracked?

**Answer:** `managed`. Changes on the detached object after merge do not automatically propagate to the managed instance. You must modify `managed` or re-merge the state according to an appropriate workflow.

### Exercise 5 — Proper remove

~~~java
Product detached = loadInPreviousRequest();
em.remove(detached);
~~~

**Question:** Is this valid?

**Answer:** This is not standard JPA usage; `remove` requires a managed entity. Fetch the entity via `em.find` in the current transaction and then remove it, while defining a policy for a non-existent ID.

### Exercise 6 — Flush Before clear

~~~java
em.getTransaction().begin();
Product p = em.find(Product.class, id);
p.rename("Name A");
em.clear();
em.getTransaction().commit();
~~~

**Question:** Why might Name A not be saved?

**Answer:** `clear` detaches all managed entities, discarding unsynchronized changes. If you want to preserve changes when clearing, ensure `flush` is called beforehand in an appropriate transaction.

### Exercise 7 — Rollback and Memory

~~~java
em.getTransaction().begin();
Product p = em.find(Product.class, id);
p.rename("Temporary");
em.getTransaction().rollback();
System.out.println(p.getName());
~~~

**Question:** Is it guaranteed to print the old name from the DB?

**Answer:** No. A DB rollback does not make Java run setters in reverse. You must discard the untrusted context and reload data when needed.

### Exercise 8 — Detached and Stale State

Two requests both read version 5. Request A commits an update to version 6. Request B merges the detached entity with version 5.

**Question:** What is the role of `@Version`?

**Guidance:** Supports detecting optimistic lock conflicts and can throw an exception at merge, flush, or commit. The service needs a conflict-handling strategy instead of silently overwriting.

### Exercise 9 — Cascade PERSIST

A managed order contains a transient order line, but the association does not cascade persist and the line has not been persisted directly.

**Question:** Does merely adding it to the collection guarantee the line will be inserted?

**Answer:** No. You need an appropriate cascade mapping or to persist the line directly, while also updating the owning reference of the relationship.

### Exercise 10 — Removed State

~~~java
em.getTransaction().begin();
Product p = em.find(Product.class, id);
em.remove(p);
// Not yet committed.
~~~

**Question:** Can we conclude the DB row has been permanently deleted?

**Answer:** No. The entity has been marked removed; SQL may not have flushed yet and the transaction could roll back or fail.

## 19. Summary

The four entity lifecycle states answer the question: **Is Hibernate currently managing this Java instance, and what will it do with its changes?**

- **Transient:** a new object not yet managed by a context. `persist` or cascade PERSIST can transition it to managed.
- **Managed:** an object inside a persistence context; Hibernate tracks persistent state, performs dirty checking, and synchronizes on flush.
- **Detached:** an object that has left the context; it still has Java ID/values, but subsequent changes are not automatically written. `merge` copies state and **returns a managed instance**; it does not turn the input object into managed.
- **Removed:** an entity marked for deletion in the context; DELETE may be synchronized later and becomes durable only when the transaction commits successfully.

At the same time, always distinguish between **state transition**, **flush**, **commit/rollback**, **cascade**, **lazy loading**, and **database constraints**. They interact with one another, but they are not the same mechanism.

A useful rule in multi-transaction applications is: **read a managed entity within the use case's transaction, update only permitted fields, let Hibernate dirty-check, and return a DTO out of the service**. When handling detached objects, use `merge` deliberately, handle optimistic locking, and avoid blindly copying stale state.

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity states, persistence context, EntityManager, cascade, flush, and transactions.
- [Jakarta Persistence API — EntityManager](https://jakarta.ee/specifications/persistence/) — API documentation for `persist`, `find`, `merge`, `remove`, `detach`, `clear`, and `refresh` by version.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — persistence context, entity states, flushing, dirty checking, and cascades.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — examples of entity state transitions and flush.
- [Hibernate ORM — Session](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html) — native API corresponding to many JPA concepts.

> The examples describe modern Hibernate/Jakarta Persistence. Exception details, exact SQL execution timing, ID generators, callbacks, and persistence context scope may vary by Hibernate version, configuration, and integration framework. In production, define the transaction boundaries and lifecycle contracts of your own application.
