# Detached Entity Passed to an Inappropriate Operation in Hibernate ORM

When working with Hibernate, a Java entity does not merely carry data—it also has a **state with respect to a persistence context**. The same object can be managed by Hibernate, detached from a Session, or never saved at all. Confusing these states can lead to a very familiar error:

```text
org.hibernate.PersistentObjectException:
    detached entity passed to persist: com.example.Customer
```

This error commonly occurs when a developer wants to create a new record referencing an existing entity, yet Hibernate receives a request to **`persist` that existing entity itself**—either directly or through `CascadeType.PERSIST`. In some cases, the error does not surface at the `persist()` call, instead appearing at `flush()` or transaction commit, making root-cause tracing harder.

This lesson explains the **transient, managed, detached, and removed** states; the contracts of `persist`, `merge`, and other operations; how cascades funnel detached entities down invalid paths; and safe solutions in Hibernate/Jakarta Persistence and Spring architectures.

## 1. Starting from the Entity Lifecycle

An entity object can go through the following states:

| State | Meaning | Does Hibernate Track Changes for Automatic Writing? |
|---|---|---|
| **Transient / new** | Newly created object, not yet in a persistence context and not established as a saved entity | No |
| **Managed / persistent** | Object currently attached to an active persistence context | Yes, via dirty checking and flush |
| **Detached** | Object that previously represented a managed/saved entity, but is not currently in the active persistence context | No, with respect to the current context |
| **Removed** | Managed entity marked for deletion inside the persistence context | Hibernate processes deletion on flush per lifecycle |

Conceptual diagram:

```text
new Customer(...)
      |
      | em.persist(customer)
      v
  MANAGED ------------------+
      |                     |
      | em.detach(...)      | em.remove(...)
      | em.clear()          v
      | em.close()        REMOVED
      | context ends         |
      v                      | flush/commit
  DETACHED                  v
      |               DELETE from database
      |
      | em.merge(detached)
      v
  Managed copy (may be a different object)
```

Diagram is simplified to highlight primary operations. Hibernate also has specific state transitions, flushes, and rollbacks depending on initial state, cascades, and persistence context rules.

### 1.1. Transient: Unmanaged Object

Example:

```java
Customer customer = new Customer("An");
```

The newly created object **is not automatically saved by Hibernate**. Even if the entity's fields resemble a database row, Hibernate does not track it until it joins a persistence context via an appropriate operation.

### 1.2. Managed: Entity Inside a Persistence Context

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeName("An Nguyễn");
```

When `customer` is found via `find` and `em` still manages it, the name change can be detected and synchronized as an `UPDATE` on flush within a valid transaction. Calling `persist(customer)` again is unnecessary just to save changes on a managed entity.

### 1.3. Detached: Holds Entity Data Yet Is No Longer Managed by Context

```java
Customer detached;

EntityManager first = emf.createEntityManager();
try {
    detached = first.find(Customer.class, customerId);
} finally {
    first.close();
}

// EntityManager first is closed; detached is no longer managed here.
detached.changeName("New name");
```

The object is still a Java `Customer` instance holding its ID and loaded values. Because the original persistence context closed, however, Hibernate **does not automatically write changes** when code modifies `detached` outside the context.

A new `EntityManager` does not automatically take over management of that object merely because it has a valid ID.

### 1.4. Removed: Marked for Deletion

```java
Customer customer = em.find(Customer.class, customerId);
em.remove(customer);
```

Within an appropriate transaction, the entity is marked for deletion; SQL `DELETE` is typically synchronized on flush. This differs from passing an arbitrary detached object to `remove`.

## 2. Detached Does Not Mean "Has No ID"

Many code snippets check:

```java
if (customer.getId() == null) {
    em.persist(customer);
} else {
    em.persist(customer); // Wrong: not every object with an ID is new, nor is persist right here.
}
```

A detached entity typically **has an ID**, because it was previously read or saved. Yet the rule "non-null ID definitely means detached" is also not absolute:

- A new entity using an **assigned ID** can be given an ID before `persist`.
- An entity using a generated ID usually starts with `id == null`, then receives an ID when the generator runs.
- An object constructed from a request/DTO and assigned an ID may be treated by Hibernate as detached or behave differently depending on generator, version, and unsaved-value strategy.
- An entity rolled back after receiving a generated ID will not necessarily reset its ID to null.
- An object with an ID may be **managed** in another context yet unmanaged in the current context.

Therefore, **entity state is defined relative to the persistence context and generator contract**, and cannot be deduced completely from a single numeric field.

### Checking `contains()`

`EntityManager.contains(entity)` indicates whether an object is currently managed **by the EntityManager under consideration**:

```java
boolean managedHere = em.contains(customer);
```

A `false` result could mean transient, detached, or an object belonging to a different context. `contains()` **is not a classifier for all entity states**. It answers only one question: "Is this object currently managed by this context?"

If an instance is managed inside `EntityManager A`, it is **not automatically managed** inside `EntityManager B`. Each persistence context has its own identity map and lifecycle.

## 3. What Is the Contract of `persist`?

`EntityManager.persist(entity)` is used to **bring a new entity into the managed state** so Hibernate can insert it. For a valid transient object:

```java
Customer customer = new Customer("An");

em.persist(customer);
// customer is managed; INSERT happens per generator/flush.
```

However, for a detached object:

```java
Customer detachedCustomer = loadCustomerInOldEntityManager();

em.persist(detachedCustomer); // Not the appropriate operation.
```

Per the Jakarta Persistence contract, passing a detached entity to `persist` can lead to `EntityExistsException`, or another `PersistenceException` at call time, flush, or commit. In native Hibernate, the commonly seen error is:

```text
org.hibernate.PersistentObjectException:
    detached entity passed to persist: com.example.Customer
```

What matters is **the root cause**, rather than assuming the exact same exception class across all environments. Spring may wrap or translate exceptions; Hibernate/JPA version and flush timing also influence the outer exception type.

### Why Does Hibernate Reject It?

`persist` expresses the intent "this is a new entity to be saved", whereas a detached object represents **an identity that already exists or was previously managed**. Hibernate must not guess that a persist request actually means "update the row with the same ID" or "recreate an existing record".

Doing so would blur the boundary between insert and update and could cause:

- Unintentional row overwrites.
- Primary key collisions.
- Data loss when a detached graph holds unupdated fields.
- Bypassing optimistic locking and concurrency rules.
- Ambiguity over whether a record should be created or updated.

Failing fast helps the application catch **wrong lifecycle intent** instead of silently performing a different data operation.

## 4. Direct Example Causing the Error: Persisting a Detached Entity

Suppose we have an entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public void changeName(String name) {
        this.name = name;
    }
}
```

An initial transaction creates the customer:

```java
Long customerId;

EntityManager first = emf.createEntityManager();
EntityTransaction firstTx = first.getTransaction();

try {
    firstTx.begin();

    Customer customer = new Customer("An");
    first.persist(customer);

    firstTx.commit();
    customerId = customer.getId();
} finally {
    first.close();
}
```

Later, a new context loads the customer, then closes:

```java
Customer detached;

EntityManager reader = emf.createEntityManager();
try {
    detached = reader.find(Customer.class, customerId);
} finally {
    reader.close();
}
```

Now:

```java
EntityManager writer = emf.createEntityManager();
EntityTransaction tx = writer.getTransaction();

try {
    tx.begin();

    writer.persist(detached); // Wrong usage: detached is not new.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    writer.close();
}
```

Hibernate may report `detached entity passed to persist`. If the intent is merely to **rename** an existing customer, the proper approach is loading the managed customer in the current transaction and modifying it:

```java
Customer managed = writer.find(Customer.class, customerId);
managed.changeName("An Nguyễn");
```

There is no reason to call `persist` on an existing customer.

**In particular:** never "fix the bug" by setting `detached.id = null`. With generated IDs, clearing the ID can cause Hibernate to create **a brand-new separate row** instead of updating the intended row, creating duplicate business data or breaking links.

## 5. Most Common Cause: Cascade PERSIST Through an Association

In many cases, code **does not directly** call `persist(detachedCustomer)`. It merely persists a new entity, yet cascade on an association causes Hibernate to propagate the operation to an existing entity.

Order model example:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(
        fetch = FetchType.LAZY,
        cascade = CascadeType.PERSIST // Error-prone for an existing customer.
    )
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        this.customer = customer;
    }
}
```

Business code:

```java
// customer was returned from a closed EntityManager.
Customer detachedCustomer = loadExistingCustomer();

PurchaseOrder order = new PurchaseOrder(detachedCustomer);

em.persist(order);
```

The direct call is only `persist(order)`, yet Hibernate interprets the cascade:

```text
em.persist(order)
    |
    v
PurchaseOrder is a new entity
    |
    +-- CascadeType.PERSIST on order.customer
           |
           v
       persist(customer)
           |
           v
       Customer is already detached
           |
           v
    "detached entity passed to persist"
```

This is why the stack trace may name **`Customer`**, even though the developer was trying to save `PurchaseOrder`.

### Why Is `CascadeType.ALL` Even More Misleading?

`CascadeType.ALL` includes multiple cascade operations such as `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. Therefore:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

can also funnel a detached `Customer` into the cascade persist path.

Moreover, `REMOVE` from an order to a customer is dangerous: deleting one order **must not delete the customer** when a customer can own many orders.

**Principle:** cascade expresses **lifecycle ownership**, not "automatically save everything related". For associations referencing existing entities, using cascades selectively—or no cascade at all—is usually much safer.

## 6. Fixing the Example: Keep Customer as a Managed Reference

If a **new** order references an **existing** customer, ensure the customer is managed inside the current transaction and persist **the order**.

Appropriate mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

No `CascadeType.PERSIST` from order to customer.

Service using `find`:

```java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final EntityManager em;

    public OrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void createOrder(Long customerId) {
        Customer customer = em.find(Customer.class, customerId);

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        PurchaseOrder order = new PurchaseOrder(customer);
        em.persist(order);
    }
}
```

This example assumes Spring has properly configured the transaction manager and entity mappings. Once `em.find` succeeds, `customer` is managed in the current persistence context. Hibernate can use the customer's ID as the foreign key when inserting the order.

### When the ID Is Known, Use `getReference()`

If the use case only needs to link by ID without loading customer details:

```java
Customer customerRef = em.getReference(
    Customer.class,
    customerId
);

PurchaseOrder order = new PurchaseOrder(customerRef);
em.persist(order);
```

With Hibernate, `getReference` can typically return a proxy/reference without first SELECTing the entire customer. However:

- It does not guarantee the customer ID actually exists at call time.
- If the customer does not exist, an error may appear when accessing the proxy or when the database checks the foreign key.
- It does not replace access-permission or business-state validation.
- `getReference` operates in **the current persistence context**; it is not a way to "reattach" the original detached Java instance.

If business rules require the customer to be active or the user to be authorized to place orders, use an appropriate query/validation rather than only grabbing a reference.

## 7. A Similar Error: A New Object Masquerading as an Existing Entity

In REST APIs, clients often send payloads like:

```json
{
  "customerId": 42,
  "items": [
    {"productId": 100, "quantity": 2}
  ]
}
```

An anti-pattern:

```java
Customer customer = new Customer();
customer.setId(request.customerId()); // Manually setting a generated ID.

PurchaseOrder order = new PurchaseOrder(customer);
em.persist(order);
```

The `customer` object was just created, yet carries an ID resembling an existing record. With generated identifiers, Hibernate may recognize it as detached, or hit another error during cascade/flush. Even if it happens not to fail, this is still not the right way to establish the link.

The proper pattern is usually **receiving IDs at the API boundary**, then calling `find` or `getReference` inside a transactional service:

```java
Customer managed = em.find(Customer.class, request.customerId());

if (managed == null) {
    throw new IllegalArgumentException("Unknown customer");
}

PurchaseOrder order = new PurchaseOrder(managed);
em.persist(order);
```

Do not turn the request body into an entity graph carrying IDs so Hibernate has to guess which objects are new and which are existing.

### Why Should ID Constructors/Setters Be Controlled?

With a generated ID:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

The ID should be treated as **the output of key generation**, not a business attribute for clients to set arbitrarily. A new entity with a fabricated ID can make Hibernate's behavior unpredictable, especially when cascades and merges are configured together.

## 8. `merge` Is Not Just Another Spelling of `persist`

When you need to **bring changes from a detached entity into a new persistence context**, Jakarta Persistence provides `EntityManager.merge`.

Example:

```java
Customer detached = loadCustomerInOldEntityManager();
detached.changeName("New name");

Customer managed = em.merge(detached);
```

Contract to remember:

> `merge(detached)` **copies the state** of the detached object into a corresponding managed instance and **returns that managed instance**. The passed-in object does not itself become managed just because `merge` was called.

Diagram:

```text
Detached Customer D
   id = 42
   name = "New name"
          |
          | em.merge(D)
          v
Hibernate finds/creates matching managed instance M
          |
          | copy state from D to M
          v
Managed Customer M
   id = 42
   name = "New name"
          |
          v
em.merge(...) returns M

D remains detached; M belongs to the current persistence context.
```

You can observe:

```java
Customer managed = em.merge(detached);

System.out.println(managed == detached); // Typically false.
System.out.println(em.contains(detached)); // false.
System.out.println(em.contains(managed));  // true.
```

In some situations where the input was already managed, `merge` may return the same instance, yet never design code assuming `merge` always returns a different instance or always returns the same instance. Always **use the returned result**.

### Trap: Continuing to Edit the Detached Object After merge

```java
Customer managed = em.merge(detached);

detached.changeName("Second edit"); // Still on the detached object.
```

The second change **is not automatically synchronized by Hibernate** just because merge was called earlier. To keep editing within the transaction, modify `managed`:

```java
Customer managed = em.merge(detached);
managed.changeName("Second edit");
```

### `merge` May Read from the Database

Hibernate may need to find the managed entity by ID, load current state, or create a corresponding instance to merge data; thus `merge` can emit an additional `SELECT` and later an `UPDATE` on flush. Do not view `merge` as a "direct SQL UPDATE" or "zero-query attach".

`merge` can also be used for a new entity per JPA rules, yet using it **blindly** for both create and update obscures intent and can produce unexpected SQL. If a workflow is clearly **creating new records**, `persist` is usually much clearer.

## 9. When Should You Choose `persist`, `find`, `getReference`, or `merge`?

| Practical Need | Typically Appropriate Operation | Key Point to Remember |
|---|---|---|
| Create a new unsaved entity | `em.persist(newEntity)` | Set cascades properly for truly new children |
| Update an existing entity | `em.find(...); managed.change...` | Dirty checking writes changes on flush |
| Create a new entity referencing an existing parent | `em.find` or `em.getReference` for parent, then `persist(child)` | Do not cascade persist to existing parent |
| Apply state from a detached entity | `em.merge(detached)` and use returned result | Risk of overwriting data if detached graph is stale/incomplete |
| Delete an existing entity | Appropriate `em.find/getReference` then `em.remove(managed)` | `remove` requires a managed reference per JPA contract |
| Refresh a managed entity's state from DB | `em.refresh(managed)` | Not an operation for arbitrary detached objects |
| Only check membership in current context | `em.contains(entity)` | `false` does not distinguish transient from detached |

There is no single operation where "you just call it and Hibernate automatically figures out whether to insert or update as intended" for every object. First, establish **whether the business intent is creating, referencing, or updating**.

### Comparing Operations on a Detached Object

```java
Customer detached = /* entity from an old context */;
```

- `em.persist(detached)`: invalid for creation intent; can throw `detached entity passed to persist`.
- `em.merge(detached)`: merges state into a managed instance; returns managed instance, requires handling concurrency and graphs.
- `em.remove(detached)`: not the proper way to delete a detached object under JPA; obtain an appropriate managed entity.
- `em.refresh(detached)`: not a refresh operation for detached objects under normal contract.
- `em.detach(detached)`: does not "attach" the object; detach is used when evicting a managed entity.

Read method names by their **semantics** rather than guessing from whether the object has an ID.

## 10. `merge` and the Risk of Unintended Field Overwrites

Although `merge` is supported for detached entities, it **is not an automatic cure for every persist error**.

Suppose an edit form contains only the name:

```json
{
  "id": 42,
  "name": "New name"
}
```

Yet the real entity also has fields:

```java
private String name;
private String email;
private String phone;
private boolean active;
```

If you construct a fake entity from the payload:

```java
Customer detached = new Customer();
detached.setId(request.id());
detached.setName(request.name());
// email, phone remain null; active defaults to false.

em.merge(detached);
```

Hibernate can copy even the state omitted by the client—`null` fields or default values—onto the managed instance. The result can accidentally **wipe out email/phone or toggle active**, depending on mapping structure and payload.

A less ambiguous approach is loading the managed entity and applying **only fields permitted to change**:

```java
@Transactional
public void renameCustomer(Long id, String newName) {
    Customer customer = em.find(Customer.class, id);

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    customer.changeName(newName);
}
```

Here, Hibernate tracks changes on the managed entity; other attributes are not overwritten merely because they were absent from the request.

### `merge` Is Not PATCH

A `PATCH` API usually means **update only the requested fields**. `merge` has object-graph state-copying semantics, not detecting which fields the client intentionally omitted.

If you must use merge for a detached graph, you need to:

- Confirm the detached graph holds complete and valid state.
- Enforce rules controlling which fields are modifiable.
- Use versions/optimistic locking for concurrent updates.
- Understand cascade merge on associations.
- Never trust an object built directly from a request as a complete entity model.

## 11. Cascade PERSIST and Cascade MERGE Are Two Distinct Operations

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE}
)
private List<OrderLine> lines = new ArrayList<>();
```

- `CascadeType.PERSIST`: when persisting order, the persist operation can propagate to related lines.
- `CascadeType.MERGE`: when merging order, the merge operation can propagate to lines per mapping.
- `CascadeType.ALL` includes both along with the other cascade operations.
- **Cascade does not magically make child objects new or detached**; Hibernate still evaluates each entity and propagated operation.

### 11.1. Cascade PERSIST Fits New Children Belonging to an Aggregate

Example creating an order and new lines:

```java
PurchaseOrder order = new PurchaseOrder(customerManaged);

order.addLine(new OrderLine("SKU-1", 2));
order.addLine(new OrderLine("SKU-2", 1));

em.persist(order);
```

If `OrderLine` has a lifecycle owned by `PurchaseOrder` and `cascade = PERSIST` is mapped from order to lines, Hibernate can save the new lines together with the order.

This differs completely from `Customer`, which is an **independently existing** entity. Cascade PERSIST from order to customer is usually inappropriate.

### 11.2. When a Child Collection Mixes New and Detached Items

Consider an aggregate:

```text
New Order:
  - Line A: new, id = null
  - Line B: detached, id = 500
```

If the mapping sets `cascade = PERSIST` down to lines, Hibernate may attempt to persist both Line A **and** Line B. Line B is already detached and risks causing the same error.

Before persisting an object graph, know whether each node is a **genuinely new** entity or an **already-existing** entity. Do not throw old and new objects into one graph expecting cascade to "figure out which ones to merge".

In some domains, creating a new order containing an `OrderLine` from an old order is also a modeling bug: a line item usually **cannot belong to two orders**. When copying, create a **new OrderLine with copied data**, rather than reusing the old child entity.

## 12. Another Cause: Passing Entities Across Multiple Transactions

In applications with services/repositories, detachment often occurs when an entity crosses transaction boundaries.

Example with two Spring methods:

```java
@Service
public class CustomerLookupService {

    private final CustomerRepository repository;

    public CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Customer load(Long id) {
        return repository.findById(id).orElseThrow();
    }
}
```

Next service:

```java
@Service
public class OrderWriteService {

    private final CustomerLookupService lookup;
    private final OrderRepository orders;

    @Transactional
    public void create(Long customerId) {
        Customer customer = lookup.load(customerId);
        PurchaseOrder order = new PurchaseOrder(customer);
        orders.save(order);
    }
}
```

**You cannot conclude `customer` is detached just because it passed through two methods** in this example: while the outer transaction is active and Spring shares the same transaction-bound persistence context, the lookup may join the same context, keeping customer managed.

However, if lookup is called in an **already-ended** transaction, through an independent EntityManager, or data crosses into another thread/task, the returned object can be detached relative to the subsequent write operation.

Common scenarios producing detached entities:

- A controller holds an entity after the service transaction has ended.
- An entity is serialized/deserialized between requests.
- An object is placed into an application cache and reused in another transaction.
- An entity is sent through a message queue, async job, or another thread.
- Code explicitly calls `EntityManager.close()`, `clear()`, or `detach()`.
- An entity is loaded by `EntityManager A` and passed to `EntityManager B`.

### Better Design Boundary: Pass IDs or DTOs

Instead of passing full entities across long boundaries:

```java
public void createOrder(Long customerId) {
    // Inside write transaction:
    Customer customer = em.find(Customer.class, customerId);
    em.persist(new PurchaseOrder(customer));
}
```

Passing `customerId` or an immutable DTO lets the new unit of work deliberately decide **which objects need managing, what data needs reading, and what operations need writing**.

An entity is not a DTO that "can be carried anywhere and auto-update itself".

## 13. When Spring Data JPA `save(...)` Enters the Picture

Spring Data JPA commonly provides:

```java
repository.save(entity);
```

Depending on its new-entity detection mechanism, the repository may choose `EntityManager.persist` or `EntityManager.merge`. This choice can rely on ID, `@Version` field, `Persistable.isNew()`, and other configuration mechanisms.

Therefore, do not view `save` as a SQL `INSERT ... ON CONFLICT DO UPDATE` statement, nor assume every `save` call equals `persist`.

### 13.1. `save(newOrder)` Can Still Cascade into a Detached Customer

If `Order` is considered new by Spring Data, `save` can call `persist(order)`. With a mapping like:

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Customer customer;
```

cascading can still trigger `detached entity passed to persist` for `Customer`.

Calling `save` instead of `persist` **does not eliminate cascade ownership issues**.

### 13.2. `saveAndFlush` Does Not Fix Wrong State

`saveAndFlush` requests earlier change synchronization per the Spring Data contract, yet if a graph contains a detached entity improperly persisted, flushing may simply make the error surface sooner.

Do not treat "adding flush" as a fix for detached state errors.

### 13.3. Assigned IDs and `isNew` Detection

If an entity uses manually assigned keys, having a non-null ID does not guarantee it exists in the DB. Some projects implement `Persistable` or use a nullable version field so Spring Data recognizes new entities.

Misconfiguring `isNew` detection can make a new entity get merged when it should have been persisted, or vice versa. Therefore, keep these distinct:

1. **Spring Data's newness detection policy.**
2. **Entity state relative to the persistence context.**
3. **Hibernate's identifier strategy.**
4. **Business intent to create or update.**

These are four related aspects that cannot substitute for one another.

## 14. `@Version` and Safer Detached Updates

A detached entity can hold **stale** data compared to the database. Suppose two users edit a customer concurrently:

```text
T1 reads Customer(version=3, name="An")
T2 reads Customer(version=3, name="An")

T2 updates name="An B", version -> 4, commits
T1 merges stale state name="An C", version=3
```

If the entity lacks an appropriate optimistic locking strategy, T1 can overwrite T2's changes.

Add `@Version`:

```java
@Entity
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    private String name;

    protected Customer() {
    }

    public void changeName(String name) {
        this.name = name;
    }
}
```

Hibernate uses the version to assist conflict detection on corresponding updates/deletes. When a detached object with an old version is merged and written, the application can receive `OptimisticLockException` or an equivalent exception wrapped by Hibernate/Spring, depending on check timing.

Key points:

- `@Version` is a **mechanism to prevent lost updates**, not something that "turns detached into managed".
- Never manually edit or spoof version from client input.
- When a conflict happens, apply a policy to retry, reload, display conflict info, or let the user decide.
- Never try to bypass conflicts by clearing version or forcing `persist`.

### Be Careful with Objects Having an ID Yet Null Version

In some Hibernate mechanisms distinguishing new vs. detached entities, a nullable version value can affect unsaved-state inference. An object constructed from a request with only an ID and a missing version may be classified unexpectedly, especially in newer Hibernate versions.

Do not fabricate a detached entity via `new Customer(); setId(...); setVersion(null)` relying on `merge` for Hibernate to "figure it out". Use DTOs and load the managed entity, or use an update method with an explicit contract.

## 15. Cascade MERGE Across a Graph Can Cause Data Loss

Suppose `Order` has a `lines` collection, and a client sends only part of it:

```text
Database:
  Order 10 has Line 1, Line 2, Line 3

Request:
  Order 10 contains only Line 1
```

If code builds a new detached graph with a collection containing only Line 1 and calls `merge(order)`, Hibernate can synchronize the collection per mapping and cascade behavior, altering or deleting items absent from the request—especially when `orphanRemoval = true` is enabled.

Not every relationship synchronizes identically; results depend on the owning side and how collections are initialized. Still, the risk of **an incomplete detached graph** is real.

### Pattern for Collection PATCH

Load the managed aggregate:

```java
Order managed = em.find(Order.class, request.orderId());

if (managed == null) {
    throw new IllegalArgumentException("Order not found");
}

// Apply only the specifically requested changes:
managed.changeShippingAddress(request.shippingAddress());

for (LineChange change : request.lineChanges()) {
    managed.applyLineChange(change);
}
```

Domain methods `changeShippingAddress` and `applyLineChange` are illustrative and must enforce aggregate invariants. The main point is **not treating missing data in a request as a signal to delete all related entities**, unless the API explicitly intends to replace the entire collection.

## 16. Can You Call `persist` on a Managed Entity?

A managed entity already belongs to the current persistence context. Under the JPA contract, calling `persist` on a managed entity is typically **ignored for that entity itself**, though cascade `PERSIST` can still propagate to configured associations.

Example:

```java
Customer customer = em.find(Customer.class, customerId);
em.persist(customer);
```

This is unnecessary for "saving changes". If `customer` has associations configured with cascade PERSIST to other entities, the call can trigger cascades across the graph and produce unexpected behavior.

All you need is:

```java
Customer customer = em.find(Customer.class, customerId);
customer.changeName("New name");
// Dirty checking and transaction will handle the update.
```

That is the crucial distinction between **registering object state in the persistence context** and **requesting flush/commit**.

## 17. `remove` Also Requires the Proper State

A variant of the same problem appears during deletion:

```java
Customer detached = loadCustomerInClosedContext();
em.remove(detached); // Not the right deletion path per JPA.
```

`EntityManager.remove` is defined for an appropriate managed entity. For a detached object, JPA can raise `IllegalArgumentException` or a corresponding error.

Clear approach:

```java
Customer managed = em.find(Customer.class, detached.getId());
if (managed != null) {
    em.remove(managed);
}
```

Or use a managed reference if the use case's semantics and existence checking permit:

```java
Customer ref = em.getReference(Customer.class, customerId);
em.remove(ref);
```

Account for FKs, authorization, and business rules before deleting. Obtaining a reference does not verify deletion permission or remaining links on its own.

### `remove` on Detached vs. `merge` Then Remove

You may encounter code like:

```java
Customer managed = em.merge(detached);
em.remove(managed);
```

Technically it can work in certain cases, yet if the goal **is merely deleting by ID**, merging the entire detached state can add unnecessary queries or unwanted cascade merges. Loading the managed entity by ID and then deleting is usually easier to understand.

## 18. Native Hibernate `Session` and Legacy Update APIs

Besides Jakarta Persistence `EntityManager`, Hibernate has native `Session`. Across Hibernate versions/history, methods such as `update`, `saveOrUpdate`, `replicate`, or ways to "reattach" an entity have different semantics from `merge`.

A key distinction:

- `merge` typically **copies state into a managed instance** and returns the managed object.
- Certain historical native reattachment APIs aimed to **reattach the detached instance itself**, typically requiring the persistence context not to already hold another managed instance with the same entity identity.

If the context already holds a managed `Customer(id=42)`, and code tries to reattach a different instance also carrying `id=42`, Hibernate can report an error like:

```text
A different object with the same identifier value
was already associated with the session
```

or an exception of the same nature such as `NonUniqueObjectException`, depending on API/version.

Native APIs evolve across Hibernate releases; some have been recommended to be replaced by `merge` or `persist`, or are no longer favored. For new code, prefer explicit JPA APIs unless a Hibernate-specific requirement applies and you have checked your version's documentation.

**Do not mechanically replace `persist` with `update`**. It changes semantics and can trigger identity conflicts inside the persistence context.

## 19. Distinguishing Detached Errors from Similar Errors

Not every exception while writing a graph has the same root cause.

| Common Message/Error Group | Possible Cause | What to Check |
|---|---|---|
| `detached entity passed to persist` | Direct/cascaded persist onto an entity identified as detached | Entity state, cascade PERSIST, traversed graph |
| `object references an unsaved transient instance` or `TransientObjectException` | Entity references a **newly created unsaved** object while the operation path does not handle that link | Persist the new target per proper lifecycle or configure appropriate cascade |
| `NonUniqueObjectException` | One Session holds two distinct Java instances with the same entity type + ID when attempting to attach another instance | Identity map, reattachment approach, merge, multiple contexts |
| `EntityExistsException` | Persisting an object conflicting with an existing entity or provider detecting detached | ID, generator, row existence, flush |
| `ConstraintViolationException` (Hibernate SQL) | Database rejects FK/unique/NOT NULL/check constraint | DDL, written data, insert order |
| `OptimisticLockException` / stale state | Version or row no longer matches on update/delete | `@Version`, concurrent update/delete, merging stale detached |
| `LazyInitializationException` | Accessing lazy data after entity detached/Session closed | Transaction boundaries, fetch plan |
| `PropertyValueException` | Required attribute/association is null or invalid per mapping | Nullability, owning side, graph state |

### A Contrasting Pair of Causes

**Unsaved transient target:**

```java
Customer newCustomer = new Customer("An");
PurchaseOrder order = new PurchaseOrder(newCustomer);

// Without persisting customer or an appropriate cascade,
// flush may fail due to referencing a transient entity.
em.persist(order);
```

**Already-existing detached target:**

```java
Customer oldCustomer = loadCustomerFromClosedContext();
PurchaseOrder order = new PurchaseOrder(oldCustomer);

// If cascading PERSIST to oldCustomer,
// it may fail because oldCustomer is detached.
em.persist(order);
```

The two scenarios have different fixes. For a new target: **persist the new target** when the business requires creating it. For an existing target: **use a managed reference** and avoid wrong cascade PERSIST.

## 20. Why Can Errors Surface Only at Flush or Commit?

Hibernate uses a **write-behind** mechanism and Action Queue: many SQL operations are scheduled and executed at flush. Cascade activities can occur at multiple stages depending on operation, generator, and version.

Example:

```java
em.persist(order); // No exception seen yet.

em.flush();         // Error may appear here.
```

Or:

```java
@Transactional
public void createOrder(...) {
    em.persist(order);
    // Method returns; transaction manager flushes/commits later and reports error.
}
```

This does not change the root cause: an object graph fed an entity into **an operation incompatible with its state**.

To trace it:

1. Identify the entity class named in the exception (e.g., `Customer`).
2. Trace paths from the directly persisted entity to that class via cascaded associations.
3. Identify the original transaction/context where that object was loaded.
4. Locate when the object became detached or was reused in another context.
5. Verify business intent: create new, update, or establish reference.
6. Check ID mapping and `@Version` if Hibernate classifies the entity unexpectedly.

**Do not scatter `flush` everywhere to mask errors.** Flushing early sometimes helps pinpoint timing, yet is not a fix for entity state.

## 21. Step-by-Step Diagnosis of a Real Stack Trace

Suppose the stack trace says:

```text
jakarta.persistence.PersistenceException: ...
Caused by: org.hibernate.PersistentObjectException:
    detached entity passed to persist: com.example.Customer
```

Yet the business code only has:

```java
orderRepository.save(order);
```

Follow the chain:

### Step 1: Identify the Reported Entity

The name `Customer` shows Hibernate tried to **persist Customer** somewhere, even though the primary operation was saving Order.

### Step 2: Inspect Related Mappings

Look in `PurchaseOrder`:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

`ALL` includes `PERSIST` — here is the clue.

### Step 3: Trace the Origin of the Customer Object

Where did `customer` come from?

- A repository in an already-finished transaction?
- An entity fetched from an application cache?
- An object constructed with an ID by a JSON mapper?
- An entity shared across requests?
- A different EntityManager?

If `customer` represents an existing row yet is not managed in the writing transaction, it is a detached candidate.

### Step 4: Revisit Business Intent

- Need to **create a new customer**?
- Or **create a new order for an existing customer**?
- Or **update customer details**?

These three operations should have three distinct flows, not be handled via one ambiguous `save` call.

### Step 5: Fix at the Right Boundary

If the goal is creating an order for an existing customer:

```java
Customer managed = em.find(Customer.class, customerId);
PurchaseOrder order = new PurchaseOrder(managed);
em.persist(order);
```

And remove unnecessary cascade PERSIST/ALL from order to customer.

### Step 6: Check Other Write Paths

A mapping change can affect multiple business flows. Distinguish places genuinely wanting to **create both a new customer and a new order** from places only referencing an existing customer. In workflows creating both new entities, persist explicitly per lifecycle or cascade from an appropriate aggregate owner.

This lesson focuses on design and root causes; verifying the full system belongs to the project's test/QA process.

## 22. Aggregate Design Patterns to Prevent Wrong Cascades

A helpful principle in domain design is **choosing aggregate boundaries**.

Example:

```text
Customer (separate aggregate)
    |
    | one customer can have many orders
    |
PurchaseOrder (separate aggregate)
    |
    +-- OrderLine (component whose lifecycle follows Order)
    +-- OrderLine
```

From a creation perspective:

- When creating `PurchaseOrder`, `Customer` is an **independently existing** object → reference it via a managed entity/reference; generally **do not cascade PERSIST or REMOVE**.
- `OrderLine` generally has no independent meaning outside `PurchaseOrder` → can configure `cascade = PERSIST` and, if matching the domain, `orphanRemoval`.
- When changing an order's customer, that is changing a reference/foreign key, not creating a new customer.
- When deleting an order, deleting lines may make sense; deleting the customer alongside the order usually does not.

Mapping example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        this.customer = Objects.requireNonNull(customer);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        lines.add(line);
        line.assignTo(this);
    }
}
```

In this example, `CascadeType.ALL` is placed **intentionally** on `OrderLine` because lines have an Order-dependent lifecycle per domain assumptions. It is **not** placed on `Customer`.

Required imports (`Objects`, `List`, `ArrayList`, and corresponding annotations) must be present in a complete class. `OrderLine.assignTo(...)` is an assumed domain helper updating the line's owning `@ManyToOne` side.

Do not copy `CascadeType.ALL` onto every association just to "save calling save multiple times".

## 23. Entities from DTOs and the "Do Not Reconstruct Graphs by ID" Principle

A pattern causing many detached errors is mapping requests directly into entities:

```text
HTTP JSON
  |
  v
Order DTO
  |
  | ObjectMapper / BeanUtils / mapping framework
  v
PurchaseOrder {
    id = null,
    customer = Customer { id = 42 },
    lines = [...]
}
  |
  v
save(order)
```

With generated IDs and cascade ALL, Hibernate may treat `Customer{id=42}` as detached and attempt to persist it, or hit other managed-identity problems.

### Separate DTOs from Entities

Request example:

```java
public record CreateOrderRequest(
    Long customerId,
    List<CreateLineRequest> lines
) {}

public record CreateLineRequest(
    Long productId,
    int quantity
) {}
```

Inside a transaction:

```java
@Transactional
public void create(CreateOrderRequest request) {
    Customer customer = em.find(
        Customer.class,
        request.customerId()
    );

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    PurchaseOrder order = new PurchaseOrder(customer);

    for (CreateLineRequest dto : request.lines()) {
        Product product = em.find(Product.class, dto.productId());

        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        OrderLine line = new OrderLine(
            product,
            dto.quantity()
        );

        order.addLine(line);
    }

    em.persist(order);
}
```

Example assumes `OrderLine` has an appropriate constructor and `Product` is an independent entity referenced via a managed entity. Pricing, inventory, access rules, duplicate-line handling, etc., belong to the specific domain.

This makes clear:

- `Order` and `OrderLine` are **new** objects.
- `Customer` and `Product` are **existing** objects.
- Creating a new order is handled by `persist`.
- IDs from requests are not arbitrarily turned into fake detached entities.

## 24. When Should You Use `merge` in Real Applications?

Using `merge` makes sense when the application genuinely has a **complete detached entity** needing resynchronization, such as:

- A workflow that processes an entity outside the persistence context and returns to save it.
- A business task with a clear contract to accept the full state of an existing entity.
- A legacy system managing entities across contexts with defined merge, version, and cascade policies.

Example in a transaction:

```java
@Transactional
public Customer applyDetachedChange(Customer detached) {
    Customer managed = em.merge(detached);
    return managed;
}
```

Still, you must ensure inputs do not come straight from unvetted requests, and handle version conflicts. When callers receive the result, they must understand the managed instance lives only **within the transaction's persistence context**; once the transaction ends, the returned object can also become detached.

### Remember the Three Risks of Merge

1. **Wider state copy than intended:** fields omitted from a request may be overwritten.
2. **Graph-wide cascades:** may merge many associations, emitting unexpected SELECT/UPDATEs.
3. **Stale data:** a long-detached entity can overwrite newer state without concurrency control.

For most DTO-driven CRUD APIs, loading the managed entity and applying intentional changes is easier to understand and authorize.

## 25. Common Misconceptions

**"Once it has an ID, calling `persist` will update it."**  
No. `persist` is for new entities; detached entities are not treated as arbitrary updates. Behavior with assigned IDs also depends on unsaved-value strategies.

**"Adding `CascadeType.ALL` removes the worry of forgetting to save entities."**  
No. It also cascades `PERSIST` to existing entities and `REMOVE` to entities that must not be deleted.

**"`merge` turns the passed-in object itself into managed."**  
No. Use the instance returned by `merge`.

**"Spring Data's `save` is always SQL insert or upsert."**  
No. It typically picks persist/merge via new-entity detection, and Hibernate decides SQL on flush.

**"An error appearing at commit means a transaction manager bug."**  
Not necessarily. Hibernate can perform cascades/flushes at the end of a transaction; the root cause remains an invalid object graph and entity state.

**"Just calling `em.flush()` before or after `persist` eliminates errors."**  
No. Flush merely synchronizes pending operations, which can simply surface the error earlier.

**"If I manually assign an ID on a new entity, Hibernate treats it as a valid reference."**  
No guarantee. Generated IDs and unsaved-state detection have specific semantics; assigning an ID from a DTO does not replace `find`/`getReference`.

**"Calling `merge` always preserves other users' updates."**  
No. Version/optimistic locking and explicit state contracts are required.

**"Two objects with the same ID can both be managed in one persistence context."**  
Hibernate has an identity map; trying to attach two distinct instances carrying the same entity identity via certain APIs can fail. `merge` handles this by returning the matching managed instance rather than simply reattaching every object.

**"Detached means a broken or unusable object."**  
No. Detached objects can still be used to read loaded properties, build DTOs, or exchange state. Errors occur when using them **like a managed/new entity without following the operation contract**.

## 26. Procedure for Troubleshooting an Error in a Project

A practical workflow to apply:

1. **Read the exact entity class in the root cause of the exception.** If the error names `Customer`, do not look only at `save(Order)`.
2. **Identify the root operation:** `persist`, `merge`, repository `save`, cascade PERSIST, or native operations.
3. **Trace the cascade path:** inspect `CascadeType.ALL`, `PERSIST`, and associations leading from the root graph to the reported entity.
4. **Determine whether the entity is genuinely new:** was it created in the current transaction, loaded in an old transaction, or reconstructed from a DTO?
5. **Re-verify business intent:** create new root, reference existing entity, or update existing entity?
6. **Use managed references for existing entities:** `find` when state validation is needed, `getReference` when only an FK is needed and validity is controlled.
7. **Persist only new entities and lifecycle-owned children.** Do not carelessly cascade PERSIST to parents/shared entities.
8. **When detached state must be applied, use merge selectively with its return value**, or better yet, load managed and apply exact changes from a DTO.
9. **Keep transaction and persistence context boundaries clear.** Never reuse an EntityManager or Session beyond its proper lifecycle, and never share a Session across threads.
10. **Handle concurrency and stale data:** use `@Version` or appropriate business rules; never treat an ID as proof the row still exists.

## 27. Root-Cause Identification Exercises

### Scenario A: Creating an Order for an Existing Customer

```java
Customer customer = findCustomerFromOldSession(42L);
Order order = new Order(customer);
em.persist(order);
```

Mapping:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

**Assessment:** cascade PERSIST can pull the detached customer into `persist`. The fix is removing the wrong lifecycle cascade and fetching a managed customer inside the write transaction.

### Scenario B: Creating an Order with a Brand-New Customer

```java
Customer customer = new Customer("An");
Order order = new Order(customer);
em.persist(order);
```

No cascade is present and customer has not been persisted.

**Assessment:** risks an **unsaved transient reference** error, distinct from detached. If business logic wants to create both, persist the new customer (or cascade PERSIST if ownership genuinely makes sense), then persist order.

### Scenario C: Updating a Detached Entity

```java
Customer detached = loadAndClose(42L);
detached.changeName("New name");

em.persist(detached);
```

**Assessment:** `persist` is inappropriate. Load managed by ID and rename, or `merge` when intending a controlled full-state copy.

### Scenario D: Using `merge` Yet Keeping the Old Object

```java
Customer managed = em.merge(detached);
detached.changeName("Follow-up edit");
```

**Assessment:** editing `detached` after merge does not auto-update `managed`. Use `managed` for the remainder of the transaction.

### Scenario E: Receiving a Request Containing Only Customer ID

```java
Customer customer = new Customer();
customer.setId(request.customerId());
em.persist(new Order(customer));
```

**Assessment:** a fake object with an ID assigned is not a managed reference. Use `em.find` or `em.getReference` for customer inside the current transaction.

## 28. Takeaways

- A **detached entity** is an object that previously represented an entity but is **no longer managed by the current persistence context**; edits to it are not tracked automatically.
- **`persist` is for new entities.** Calling `persist` directly or cascading into a detached entity can raise `detached entity passed to persist`.
- **`CascadeType.PERSIST` and `CascadeType.ALL`** are common sources of this error when a new entity references an existing parent/shared entity.
- With **new child + existing parent**, obtain the managed parent via `find`/`getReference` and persist the child. Never manually assign a generated ID onto a new object to impersonate an existing parent.
- For **updating an existing entity**, usually load the managed entity and modify it via domain methods; Hibernate dirty checking handles flush.
- **`merge(detached)` returns a managed instance** and does not turn the input object into managed. Merge can query the DB, cascade across graphs, and overwrite stale state without safeguards.
- **`EntityManager.contains`** confirms managed state in the current context, yet does not distinguish all states when returning `false`.
- **`@Version`** helps detect update conflicts; it does not replace picking the right `persist`/`merge` call.
- **`remove`, `refresh`**, and other APIs also carry state preconditions; do not apply them speculatively to detached entities.
- **A non-null ID does not prove an entity is managed, committed, or still exists in the DB.**
- Clear aggregate design, transaction boundaries, and DTOs drastically reduce accidentally pushing detached entities into persist paths.

**Conclusion:** the "detached entity passed to persist" error is more than a technical exception. It signals the application confused **entity identity and lifecycle**: asking Hibernate to create anew an object understood to already exist. The lasting fix is not adding another `save` or `flush` call, but explicitly defining **which entities are new, which already exist, which are managed in this transaction, and which cascades genuinely reflect lifecycle ownership**.
