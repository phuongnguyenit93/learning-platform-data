# Object Graphs, Managed Collections, and Proxy References in Hibernate

In Hibernate, fetching an entity is more than turning a SQL row into a Java object. That entity can reference other entities, hold relationship collections, and be substituted with **proxy** objects to defer queries. All of this happens within the **persistence context** managed by a Hibernate `Session` or JPA `EntityManager`.

Three concepts must be understood together:

1. **Object graph:** the entities and value objects reachable from a root entity through reference attributes or collections.
2. **Managed collection (persistent collection):** a collection to which Hibernate attaches lazy loading, snapshots, and change tracking to synchronize with the database.
3. **Proxy/deferred reference (lazy reference):** an intermediary object or mechanism representing a related entity whose full state may not yet be loaded.

A key nuance is that **a visible Java graph does not mean all data has been read from the database**. A `customer` attribute may be a proxy; an `orders` field may be an uninitialized wrapper; another entity may already reside in the persistence context so Hibernate does not need to query it again.

Understanding these states helps you predict SQL behavior, avoid `LazyInitializationException`, control relationship add/remove operations, and avoid accidentally loading an entire graph when only part of the data is needed.

## 1. The Persistence Context Manages Identity, Not Just Query Results

A persistence context is the scope tracking **managed** entities. Within that scope, Hibernate manages the link between entity identifier and entity instance, along with state serving dirty checking, flushing, cascading, and lazy loading.

Example:

```java
Customer first = entityManager.find(Customer.class, 42L);
Customer second = entityManager.find(Customer.class, 42L);

System.out.println(first == second); // Typically true within the same persistence context
```

In this situation, two `find` calls for the same entity type and primary key typically return the same managed instance. Hibernate does not need to build two independent `Customer`s for the same row within the same persistence context.

You can picture this:

```mermaid
flowchart TB
    subgraph PC["Persistence Context — one EntityManager/Session"]
      K["Entity key: (Customer, 42)"] --> C["Managed Customer #42"]
      O["Entity key: (PurchaseOrder, 9001)"] --> P["Managed PurchaseOrder #9001"]
      C -->|"orders (lazy collection)"| W["Persistent collection wrapper"]
      P -->|"customer (to-one)"| C
    end
    DB[(Database)] <-->|"SQL when needed"| PC
```

**Do not confuse the identity map with a global data cache.** The first-level cache/identity map is tied to each persistence context; ending or clearing the context ends that tracking scope. Hibernate's second-level cache, if configured, is a different mechanism.

### 1.1. One Row Can Appear Through Multiple Paths

If order `9001` belongs to customer `42`, the application can reach the customer from:

```java
Customer direct = entityManager.find(Customer.class, 42L);
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 9001L);

Customer fromAssociation = order.getCustomer();
```

Within the same context, Hibernate must maintain the semantics that both references relate to **the same entity identity**. However, due to proxies or bytecode enhancement, you should not assume every `==` reference comparison behaves identically across all loading paths; entity identity matters more than the runtime Java form of the reference.

## 2. Object Graph Differs from Loaded Data Graph

Suppose an e-commerce system has these relationships:

```mermaid
flowchart LR
    C["Customer"] -->|"@OneToMany"| O["PurchaseOrder"]
    O -->|"@OneToMany"| L["OrderLine"]
    L -->|"@ManyToOne"| P["Product"]
    O -->|"@ManyToOne"| C
    P -->|"@ManyToOne"| G["ProductCategory"]
```

Model-wise, `Customer` can reach every `PurchaseOrder`, and then every `OrderLine` and `Product`. Yet in a use case that only needs the customer's name:

```java
Customer customer = entityManager.find(Customer.class, 42L);
String name = customer.getName();
```

Hibernate may load only `customer`'s columns without loading `orders`. The association is declared in Java, while the target data may still be unmaterialized.

Distinction:

| Concept | Meaning |
|---|---|
| Object graph | Java relationships navigable per the domain model |
| Loaded/fetched graph | Entities/collections actually loaded during the current processing |
| Persistence context | Scope tracking managed instances, state, and associations |
| Proxy | Representation of a referenced entity not necessarily fully loaded |
| Persistent collection | Wrapper supporting lazy loading and collection tracking |
| Fetch plan | Determines which associations are loaded eagerly or later |

A query with `JOIN FETCH` or `EntityGraph` can change the **loaded graph**, but does not turn the schema, relationships, or entity identities into a different model.

## 3. Entity Lifecycle States in the Graph

An object graph can contain objects in different states:

| State | Description | Related Behavior |
|---|---|---|
| Transient/new | Entity created by the application, not attached to a persistence context | Not automatically written to DB just by being reachable through a field |
| Managed | Entity actively tracked by a persistence context | Changes can be flushed to the DB |
| Detached | Entity was previously managed but is no longer in that context | Already-loaded data can be read; unloaded lazy associations may fail |
| Removed | Entity marked for deletion in the current context | Deletion is synchronized at flush/commit per rules |

Example:

```java
Customer managed = entityManager.find(Customer.class, 42L);

entityManager.detach(managed);

// managed is detached; uninitialized collections
// can no longer be loaded freely via the just-detached context.
```

A Java object still exists after `detach`. It does not vanish, yet Hibernate stops tracking changes to that instance in the old context.

Similarly, if a new entity is assigned to an association of a managed entity, **it does not always automatically become managed**. State transitions depend on `persist`/`merge` operations and configured cascades. Reachability in an object graph and cascading are related yet distinct concepts.

## 4. Sample Model: `Customer`, `PurchaseOrder`, and `OrderLine`

Examples in this lesson use Jakarta Persistence. In older projects, the package may be `javax.persistence` instead of `jakarta.persistence`.

Illustrative DDL:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    status VARCHAR(30) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id),
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL
);
```

### 4.1. Parent Entity and Relationship Collection

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Customer(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public List<PurchaseOrder> getOrders() { return orders; }

    public void addOrder(PurchaseOrder order) {
        if (!orders.contains(order)) {
            orders.add(order);
        }
        order.assignCustomer(this);
    }

    public void removeOrder(PurchaseOrder order) {
        if (orders.remove(order)) {
            order.assignCustomer(null);
        }
    }
}
```

In the base example, `Customer.orders` does **not** enable `orphanRemoval` or `cascade`. The `removeOrder` method only clarifies how to sync both sides in memory; if the relationship is mandatory and does not allow a null customer, "removing an order" must be modeled as **reassigning to another customer** or **deleting the order**, rather than just setting the foreign key to `NULL`. Later sections cover `orphanRemoval` separately.

### 4.2. Child Entity Owning the Foreign Key

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "status", nullable = false)
    private String status;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private java.util.List<OrderLine> lines =
        new java.util.ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Long id, String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public String getStatus() { return status; }
    public java.util.List<OrderLine> getLines() { return lines; }

    public void assignCustomer(Customer customer) {
        this.customer = customer;
    }

    public void changeStatus(String status) {
        this.status = status;
    }
}
```

`OrderLine` references `PurchaseOrder`:

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public PurchaseOrder getOrder() { return order; }
}
```

These snippets illustrate relationship structure; add/remove operations need corresponding lifecycle policies. In production applications, restrict setters, standardize `equals/hashCode`, and use domain helpers to prevent inconsistent object graphs.

## 5. A Collection in an Entity Is Not Necessarily Still an `ArrayList`

In a newly created entity:

```java
private List<PurchaseOrder> orders = new ArrayList<>();
```

`orders` is initially a plain Java `ArrayList`. However, when Hibernate loads a managed entity and maps `@OneToMany`, this field is typically replaced with a **dedicated Hibernate wrapper**, such as a type from the `PersistentCollection` family.

Visualization:

```text
Customer.orders (declared type List)
       |
       v
Hibernate PersistentCollection wrapper
  ├── Knows association/owner and related context
  ├── Content may still be uninitialized
  ├── May hold snapshot to diff changes
  └── Supports add/remove detection, lazy loading, flush
```

Do not write:

```java
ArrayList<PurchaseOrder> orders =
    (ArrayList<PurchaseOrder>) customer.getOrders();
```

That cast can throw `ClassCastException` when Hibernate returns `PersistentBag` or another wrapper.

**Declare using collection interfaces**, such as `List`, `Set`, or `Collection`, per business semantics; do not depend on the concrete implementation class Hibernate chooses.

### 5.1. A Persistent Collection Is Not a Separate Entity

The collection wrapper is managed as part of the owning entity's mapping. It does not have an entity identifier like `PurchaseOrder.id`. Hibernate tracks changes to collection elements and links to generate appropriate SQL.

With `@ElementCollection`, elements can be value objects instead of entities. Yet the collection still has a lifecycle tied to the owning entity and can be managed by a persistent wrapper.

### 5.2. A Wrapper May Not Contain Elements Yet

`Customer.orders` can be a **non-null** Java object yet still be **uninitialized**. Thus:

```java
customer.getOrders() != null
```

does not prove orders have been loaded. A lazy wrapper can exist before Hibernate queries the element data.

## 6. Lazy Loading for Collections

With `@OneToMany(fetch = FetchType.LAZY)`, Hibernate tries to defer reading child rows until the application needs them.

Example:

```java
Customer customer = entityManager.find(Customer.class, 42L);

// Does not necessarily SELECT purchase_order yet.
System.out.println(customer.getName());

// May initialize collection and SELECT purchase_order.
for (PurchaseOrder order : customer.getOrders()) {
    System.out.println(order.getId());
}
```

Illustrative SQL:

```sql
-- find Customer:
SELECT id, name
FROM customer
WHERE id = 42;

-- When initializing orders:
SELECT id, customer_id, status
FROM purchase_order
WHERE customer_id = 42;
```

Actual SQL timing and shape depend on fetch plans, caches, batching, and Hibernate version.

### 6.1. Operations That Can Initialize a Collection

In standard lazy collection configurations:

- Iterating with `for` or `iterator()`.
- Calling `stream()` and processing elements.
- Calling `size()` to count.
- Calling `contains()` or certain element checks.
- Logging the collection, calling `toString()`, or a serializer invoking getters.
- Running business logic that must inspect elements in the collection.

Some specialized Hibernate configurations can execute `size`, `contains`, or queued operations without loading the full collection. Do not rely on this optimization without knowing the exact mapping and version in use.

### 6.2. `LAZY` Does Not Mean Data Is Safe from Over-Loading

This code:

```java
List<PurchaseOrder> firstTen =
    customer.getOrders().stream().limit(10).toList();
```

does not mean the database fetches only 10 orders. The entire collection may have to be initialized before the stream runs.

If you need the 10 newest orders, query directly:

```java
List<PurchaseOrder> newest = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.customer.id = :customerId " +
    "order by o.id desc",
    PurchaseOrder.class
)
.setParameter("customerId", 42L)
.setMaxResults(10)
.getResultList();
```

This is a critical distinction between **traversable Java relationships** and **querying for the exact dataset needed**.

## 7. A Proxy Representing a Referenced Entity

For to-one relationships like `@ManyToOne`, Hibernate can use a **proxy** to defer loading the target entity.

Example:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 9001L);

Customer customer = order.getCustomer();
```

If `customer` has not been loaded yet, in some configurations it can be a proxy instance carrying `Customer`'s identifier. The proxy knows which entity to reach, yet does not have all attributes yet.

```mermaid
sequenceDiagram
    participant App as Application
    participant Session as Persistence Context
    participant DB as Database
    App->>Session: find(PurchaseOrder, 9001)
    Session->>DB: SELECT purchase_order ...
    DB-->>Session: customer_id = 42
    Session-->>App: PurchaseOrder with Customer reference
    App->>Session: order.getCustomer().getName()
    Session->>DB: SELECT customer ... WHERE id = 42
    DB-->>Session: name = Lan
    Session-->>App: "Lan"
```

This is the classic proxy-based lazy loading model. With bytecode enhancement or different mappings, Hibernate may implement lazy loading using mechanisms not completely identical to proxy subclasses; **do not treat a specific runtime type as part of the domain contract**.

### 7.1. The Identifier May Already Be Known Before Initializing the Proxy

With foreign key `customer_id = 42` in the order row, Hibernate already knows the customer's ID. Calling the ID getter on the proxy in some configurations typically does not need to read the customer row again:

```java
Long customerId = order.getCustomer().getId();
```

However, this optimization depends on proxy type, access strategy, and Hibernate version. Other methods like `getName()` usually require entity state and can trigger a query.

Do not design correctness on the assumption that **every** method call on a proxy avoids loading data.

### 7.2. A Proxy Does Not Prove the Target Row Exists When Created

A proxy can represent a known ID without querying the target table yet. If foreign keys are not properly enforced or the target record was deleted, errors may only surface when Hibernate actually accesses that entity.

Therefore, a proxy is **a lazy-loading deferral mechanism**, not proof that all data constraints were checked when obtaining the reference.

## 8. How Do `getReference` and `find` Differ?

JPA provides two important access methods:

```java
Customer loaded = entityManager.find(Customer.class, 42L);

Customer reference = entityManager.getReference(
    Customer.class, 42L);
```

Semantically:

- `find` requests finding the entity by key. If the entity is not yet in an appropriate persistence context/cache, data access is normally required.
- `getReference` allows obtaining a reference to an entity by key **without necessarily loading all attributes right away**.
- `getReference` can return an already-managed entity if that entity is already in the persistence context.
- The provider can choose to check existence early or defer until state is read. Do not assume `getReference` is always a zero-SQL operation.

A use case:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 9001L);

Customer customerRef = entityManager.getReference(
    Customer.class, 42L);

order.assignCustomer(customerRef);
```

If you only need to set a relationship using a known customer key, using a reference can avoid reading the entire customer. Still, the database must enforce valid FKs and the application must verify access/tenant permissions per business rules; **`getReference` does not replace required authorization or existence checks**.

### 8.1. When Do You Need `find` Instead of `getReference`?

Use `find` when business logic needs to read customer details, verify customer conditions, or confirm existence under an explicit policy before proceeding.

`getReference` can be useful when the application already has a trusted ID, only needs to create an ORM association, and relies on DB constraints to ensure integrity on write.

For updates using untrusted client IDs, do not use a reference to skip authorization checks. If customer 42 belongs to a different tenant, a reference alone will not prevent cross-tenant assignment.

## 9. Checking Whether Entities and Collections Are Initialized

Hibernate provides:

```java
import org.hibernate.Hibernate;

Customer customer = entityManager.find(Customer.class, 42L);

boolean ordersLoaded =
    Hibernate.isInitialized(customer.getOrders());
```

`Hibernate.isInitialized(...)` indicates whether a proxy/persistent collection has been initialized within the scope supported by Hibernate's API.

For an entity reference:

```java
Customer reference = entityManager.getReference(
    Customer.class, 42L);

boolean initialized = Hibernate.isInitialized(reference);
```

Note: if the ID is already present in the context, `getReference` can return an already-loaded entity; therefore do not assert `initialized == false` on every run.

### 9.1. Explicit Initialization

```java
Hibernate.initialize(customer.getOrders());
```

This requests initializing the collection while data access is available. It **sets no limit on element count** and does not guarantee nested relationships inside each order are initialized as well.

Example:

```java
Hibernate.initialize(customer.getOrders());

for (PurchaseOrder order : customer.getOrders()) {
    // order.getLines() can still be an unloaded LAZY collection.
}
```

Therefore, `Hibernate.initialize` is not a solution to "load the whole graph" or a default fix for serialization. Call it only when the use case truly needs that collection and an appropriate transaction/Session is active.

### 9.2. Standard JPA API

JPA provides `PersistenceUnitUtil` to check load state:

```java
PersistenceUnitUtil util =
    entityManager.getEntityManagerFactory()
                 .getPersistenceUnitUtil();

boolean ordersLoaded =
    util.isLoaded(customer, "orders");
```

`PersistenceUnitUtil.isLoaded` works at the JPA level, whereas `Hibernate.isInitialized` is a Hibernate-specific utility. Both primarily aid observation/troubleshooting; do not let critical business logic depend on whether data happened to be loaded already.

## 10. Managed Collections Help Hibernate Track Changes

Inside the persistence context, Hibernate does not just read collections. It also needs to know **which associations changed** to generate SQL at flush time.

Suppose the `purchase_order` table has a `customer_id` column and `Customer.orders` is the inverse side (`mappedBy`). When adding an order:

```java
Customer customer = entityManager.find(Customer.class, 42L);

PurchaseOrder order = new PurchaseOrder(9002L, "CREATED");

customer.addOrder(order);

// Because the base example does not declare cascade PERSIST:
entityManager.persist(order);
```

The `addOrder` helper mutates both:

```java
customer.getOrders().add(order);
order.assignCustomer(customer);
```

Typically, Hibernate writes the new row with `customer_id = 42` at flush/commit:

```sql
INSERT INTO purchase_order (id, customer_id, status)
VALUES (9002, 42, 'CREATED');
```

Key points:

- The customer's collection describes the one-to-many side in the graph.
- `PurchaseOrder.customer` is the **owning side** because it maps the `customer_id` foreign key.
- `persist(order)` transitions the new entity to managed in an example without cascades.
- Collection and association changes are synchronized to the database only under appropriate transaction/persistence context conditions.

**Do not equate "an object appears in a managed collection" with "Hibernate automatically persists the new object".** Cascades must be configured or `persist` must be called per the proper lifecycle.

## 11. Dirty Checking for Scalars and Collections

For a managed entity:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 9001L);

order.changeStatus("PAID");
```

Hibernate can detect the `status` change at flush and generate an `UPDATE`.

For collections, Hibernate uses collection management/snapshots and operation tracking to know whether elements/associations changed. Exact detection can rely on dirty flags, snapshots, enhanced tracking, and collection type.

```mermaid
flowchart TD
    A["Entity and collection are managed"] --> B["Application changes scalar or add/remove"]
    B --> C["Persistence context records state"]
    C --> D["flush / commit"]
    D --> E["Dirty checking and action queue"]
    E --> F["SQL INSERT / UPDATE / DELETE if needed"]
```

**Not every `add` call immediately triggers an `INSERT`.** Hibernate usually defers synchronization until flush, unless an operation or key-generation strategy requires SQL earlier.

Moreover, SQL types depend on the association mapping:

| Mapping | Where Physical Link Lives | A Change Can Lead To |
|---|---|---|
| `@OneToMany(mappedBy = ...)` | FK on child entity | `INSERT`/`UPDATE`/`DELETE` on child table per owning side and lifecycle |
| `@ManyToMany` | Join table | Adding/removing join table rows |
| `@ElementCollection` | Collection table | Adding/removing/updating embedded value rows per mapping |
| `@OneToMany` with `@JoinTable` | Join table | Join table row changes |
| `@OneToOne` owning the FK | FK on owning entity | FK `UPDATE` or appropriate lifecycle operation |

Do not infer from a Java field being `List` vs. `Set` that Hibernate always generates the same SQL.

## 12. Owning Side and Inverse Side Determine Link Updates

In a bidirectional relationship:

```java
// Customer:
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;

// PurchaseOrder:
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

`PurchaseOrder.customer` is the owning side; `Customer.orders` is the inverse side.

If you only do:

```java
customer.getOrders().add(order);
```

without setting `order.customer`, the Java object graph becomes inconsistent. Hibernate may not write the desired foreign key based solely on changes on the inverse side.

A safer approach is a helper managing **both sides**:

```java
public void addOrder(PurchaseOrder order) {
    if (!orders.contains(order)) {
        orders.add(order);
    }
    order.assignCustomer(this);
}
```

When moving an order between two customers, remove it from the old collection, add it to the new collection, and ensure the owning side points to the new customer. Do not modify arbitrary sides inconsistently across different services.

### 12.1. A Collection Represents a Relationship, Not Necessarily the FK Source in Every Mapping

With `@OneToMany(mappedBy = "customer")`, the `customer_id` column sits on the order table. However, with `@ManyToMany`, the owning side typically manages a join table via `@JoinTable`. Always inspect specific relationship metadata before concluding what SQL a collection change produces.

A good domain modeling practice is **hiding collection modifications behind meaningful business methods**, avoiding exposing freely mutable collections to all callers.

## 13. Do Not Arbitrarily Replace a Managed Collection Reference

A common anti-pattern:

```java
Customer customer = entityManager.find(Customer.class, 42L);

// Risky: replacing the wrapper Hibernate is tracking.
customer.setOrders(new ArrayList<>(incomingOrders));
```

Once Hibernate has attached a persistent collection wrapper to the field, replacing the entire field with another collection can drop the reference to the old wrapper. With mappings using `orphanRemoval` or special cascades, Hibernate may throw an error like:

```text
A collection with cascade="all-delete-orphan"
was no longer referenced by the owning entity instance
```

Not every collection replacement throws an error, yet it easily generates unexpected SQL or breaks lifecycle policies.

### 13.1. Update Elements Inside the Managed Collection Instead

If the goal is updating the set of elements, use domain methods to apply the delta:

```java
Customer customer = entityManager.find(Customer.class, customerId);

for (PurchaseOrder orderToRemove : ordersToRemove) {
    customer.removeOrder(orderToRemove);
}

for (PurchaseOrder orderToAdd : ordersToAdd) {
    customer.addOrder(orderToAdd);
}
```

This snippet describes in-memory operations; persist/delete policies and constraints must be handled per mapping. In particular, with mandatory relationships, a plain remove cannot validly set a non-null FK to null.

If you want to replace all contents while keeping the wrapper, you can design `clear`/`addAll` logic on the collection **when cascade/orphanRemoval rules, data volume, and side effects are well understood**. Do not use `clear` on a collection of hundreds of thousands of elements just to sync a small subset.

### 13.2. Recognizing Wrappers Does Not Mean Calling Internal APIs

You can observe runtime types while debugging, yet business code should work through `List`, `Set`, and domain helpers. Do not tie services directly to `PersistentBag`/`PersistentSet`, since concrete wrapper classes can change across Hibernate versions, mappings, or fetch strategies.

## 14. `orphanRemoval` Differs from `CascadeType.REMOVE`

These two mechanisms are often confused when managing collections.

- `CascadeType.REMOVE`: when deleting the **parent entity**, the remove operation can propagate to child entities via the configured association.
- `orphanRemoval = true`: when a child entity is **removed from the parent's owning relationship**, Hibernate can treat it as an orphan needing deletion.

For example, a `PurchaseOrder` owns the lifecycle of its line items, where an `OrderLine` makes no sense existing independently:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Illustrative helpers:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.assignOrder(this);
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.assignOrder(null);
    }
}
```

`assignOrder` methods need to be added to `OrderLine` in the real mapping. Removing a line from `lines` on a managed order can cause Hibernate to issue a `DELETE` for that line at flush, per orphan removal semantics.

**Do not automatically put `orphanRemoval = true` on every collection.** Use it only when the parent truly owns the child's lifecycle. With `Customer.orders`, an order may need to be retained for accounting/history, so deleting an order merely because it was unlinked from a customer is usually inappropriate.

### 14.1. Orphan Removal and Moving a Child to Another Parent

Moving a child from parent A to parent B can be tricky if A's association uses orphan removal. Removing the child from A can cause Hibernate to schedule deleting the child rather than reassigning the FK, depending on state and operation order.

If business logic frequently transfers children between parents, reconsider whether `orphanRemoval = true` matches the lifecycle. Do not treat a child already marked as an orphan as an object freely reusable within the same transaction.

## 15. `List`, `Set`, `Map` Collections and Equality Issues

Hibernate supports multiple collection types, yet Java semantics still matter.

- `List` allows duplicates and has iteration order; persistent ordering requires appropriate mapping, such as `@OrderColumn` or `@OrderBy` per semantics.
- `Set` uses `equals/hashCode` to manage elements and prevent duplicates per Java equality.
- `Map` uses keys to access elements; keys can be attributes or dedicated mappings.
- `Collection` guarantees neither order nor uniqueness at the interface level.

### 15.1. `Set` Containing Entities with Changing Hashes

If a child entity's `hashCode` depends on an ID generated after `persist`, placing it into a `HashSet` before an ID exists can cause issues:

```java
Set<PurchaseOrder> set = new HashSet<>();
PurchaseOrder order = new PurchaseOrder(/* data */);

set.add(order);
entityManager.persist(order);

// If hashCode changes when the ID is assigned:
boolean found = set.contains(order); // May be false.
```

The fix is not simply replacing `Set` with `List`; you need a stable `equals/hashCode` policy for entities. With `@OneToMany` and `@ManyToMany` using `Set`, this directly affects collection add/remove and dirty checking behavior.

### 15.2. Do Not Include Collections in Entity `equals/hashCode/toString`

If `Customer.hashCode()` traverses `orders`, and each `PurchaseOrder.hashCode()` checks `customer`, infinite recursion or unintended lazy loading can occur.

For Hibernate entities:

- Equality should reflect **true identity**, not the entire object graph.
- Hash should not change because a child was added to a collection.
- `toString` should stay brief and avoid traversing associations.
- Auto-generated annotations such as Lombok `@Data` must be used with great caution on entities.

Object graphs can have cycles. Utility methods must not blindly traverse those cycles.

## 16. Proxies and `equals/hashCode/getClass`

A Hibernate-generated proxy can be a runtime subclass of the entity, so:

```java
customer.getClass() == reference.getClass()
```

does not always return `true` even when both represent the same entity type/ID.

Similarly, auto-generated `equals/hashCode` based on all entity fields can:

- Initialize proxies to read state.
- Touch lazy collections.
- Treat two entities as unequal just because a mutable field changed.
- Fail when comparing transient entities with `null` IDs.
- Change hash after a database-generated key is assigned.

A common policy for entities with generated IDs:

1. Same object reference is equal.
2. Two distinct transient instances with null IDs are not implicitly equal.
3. Entities that already have IDs and share the same persistent type/ID can be considered the same identity.
4. Hash must stay stable while the entity is used in hashed collections.
5. Do not inspect collections, unloaded proxy state, or mutable business data solely to compute identity.

Implementing the policy must account for Hibernate proxies, bytecode enhancement, and inheritance models. No single `getClass` or `instanceof` expression fits every inheritance model and provider configuration.

### 16.1. Do Not Assume `toString` on a Proxy Is Harmless

A statement:

```java
log.debug("Customer: {}", order.getCustomer());
```

can make the formatter invoke `toString()` on the proxy/target. If `toString` accesses properties other than ID, Hibernate may load the entity or throw `LazyInitializationException` if the context is closed.

In logs, use the ID or intentionally extracted values:

```java
log.debug("Order {}, customerId={}",
    order.getId(),
    order.getCustomer().getId());
```

Even reading the ID on a proxy requires understanding the runtime mechanics of your Hibernate version. If logging must never issue SQL under any circumstances, choose a projection or keep a plain FK value in query data instead of relying on proxies.

## 17. After the Session Closes: What Remains Accessible?

This is the most frequent point of confusion.

Inside a transaction:

```java
Customer customer = entityManager.find(Customer.class, 42L);
String name = customer.getName();
```

If the context closes immediately afterward:

- `customer.getName()` is usually still readable because the basic value was loaded.
- `customer.getOrders()` may still return the Java wrapper.
- **Traversing an uninitialized wrapper** typically throws `LazyInitializationException`.
- An uninitialized `PurchaseOrder.customer` proxy can also fail when reading attributes requiring SQL.
- Collections/associations **fully initialized** before detach can still be read from in-memory data, yet deeper uninitialized links can still fail.

Example:

```java
Customer detachedCustomer;

try (Session session = sessionFactory.openSession()) {
    detachedCustomer = session.find(Customer.class, 42L);
}

// Session is closed:
String name = detachedCustomer.getName(); // Typically accessible.

// If orders is not initialized:
detachedCustomer.getOrders().size(); // May throw LazyInitializationException.
```

Avoid the misconception "a detached entity cannot be read at all". In fact, **already-materialized data still sits in the Java object**; only additional queries through lazy proxies/collections lack a supporting context.

### 17.1. `LazyInitializationException` Is Not a Sign of a Corrupted DB

This is usually a **data-loading boundary and Session lifecycle error**. Intentional solutions:

- Fetch needed associations right inside the service/transaction.
- Use DTO projections to return exact data to the controller.
- Query collections separately with filters/pagination.
- For an object needing a naturally bounded collection, use fetch join or `Hibernate.initialize` while the context is open.
- Do not switch everything to `EAGER` en masse just to avoid the exception.

Do not rely on keeping transactions open indefinitely or letting serializers accidentally fire queries as a substitute for fetch plan design.

## 18. `detach`, `clear`, and Graph Existence in Memory

JPA provides:

```java
entityManager.detach(customer);
entityManager.clear();
```

- `detach(customer)` requests removing that entity from the context. Relationships configured with `cascade = DETACH` can propagate detach to related entities per rules.
- `clear()` removes all entities from the current persistence context, leaving unflushed changes unmanaged.
- Java objects, proxies, and collection wrappers can continue existing in the heap if the application still retains references to them.
- Detached objects are no longer dirty-checked by the old context until reattached/merged via an appropriate mechanism.

**`clear()` does not mean deleting the object graph from RAM immediately**, nor does it destroy references held by application code. It only clears the context's management state.

### 18.1. Caution with Unflushed Changes

```java
Customer customer = entityManager.find(Customer.class, 42L);
// Might modify name or a collection here.

entityManager.clear();
```

If changes were not flushed within transaction boundaries, calling `clear` can prevent those changes from synchronizing to the database. Do not use `clear` casually to "save memory" while work still needs persisting.

In batch processing, you can `flush()`/`clear()` per chunk after clearly defining transactions and lifecycles. This is a persistence-context size control technique, not an arbitrary graph-fixing call.

## 19. `merge` of a Detached Graph Is Not "Reattaching the Exact Old Object"

JPA `EntityManager.merge(detachedEntity)` copies the detached entity's state onto the corresponding **managed instance** and returns that managed instance.

Example:

```java
Customer detached = loadCustomerInAnotherUnitOfWork();

// In a new EntityManager/transaction:
Customer managed = entityManager.merge(detached);

// Do not assume managed == detached.
// Continue working on managed if needed.
```

In particular, `merge` does not automatically validate every referenced object in the graph. Cascade `MERGE` governs which parts propagate; other associations have their own referencing and checking mechanisms.

### 19.1. Detached Collections Can Contain Incomplete Data

An endpoint returning only the 10 newest orders for a user does not mean `Customer.orders` in the database has only 10 elements. If the application constructs a detached entity whose collection holds only 10 elements and `merge`s it as if it were the entire graph, mappings with orphan removal/cascades can interpret the missing elements as a request to alter or delete relationships.

Therefore, **do not use a trimmed entity graph as a partial-update DTO** and merge wholesale. Instead:

1. Load the managed entity needing edits inside the transaction.
2. Distinguish omitted fields from fields sent as `null` or empty lists.
3. Apply specific changes via domain methods.
4. Let Hibernate flush the explicitly expressed changes.

This is the difference between "a graph sufficient for display" and "a graph representing state to synchronize".

### 19.2. Detached Proxies and Collections After Merge

Do not assume an uninitialized lazy collection in a detached graph automatically becomes a loaded collection just because `merge` was called. Which data gets merged and loaded depends on state, mapping, cascades, and provider. If the application needs the collection in the new use case, use an explicit fetch plan in the new context.

## 20. The Persistence Context Is Not Thread-Safe

A Hibernate `Session` or JPA `EntityManager` is designed for one **unit of work**, not as an object shared concurrently across multiple threads.

Do not do:

```java
// Avoid sharing the same EntityManager/Session instance
// across concurrent tasks mutating the same managed graph.
executor.submit(() -> customer.getOrders().add(orderA));
executor.submit(() -> customer.getOrders().add(orderB));
```

Risks include:

- Collection wrappers and Session state are not thread-safe.
- Concurrent mutation of the same object graph.
- Unpredictable dirty checking/flush ordering.
- Lazy loading occurring on a thread without an appropriate transaction/context.

For parallel tasks, each task should have its own transaction/persistence context boundary or pass immutable data/DTOs across threads. When multiple transactions edit the same entity, you need a concurrency strategy such as `@Version` optimistic locking or business-appropriate database locking.

**The identity map only guarantees identity within context scope; it does not guarantee consistency across concurrent transactions.**

## 21. First-Level Cache, Second-Level Cache, and Proxies Are Three Different Things

Easily confused behaviors:

| Mechanism | Scope / Meaning | Should Not Be Misunderstood As |
|---|---|---|
| Persistence context / first-level cache | Managed instances and state within one `Session`/`EntityManager` | System-wide shared cache |
| Second-level cache | Configurable cache used across contexts | A shared managed graph across Sessions |
| Query cache | Caches query results/identifiers per Hibernate configuration | Automatically bringing all associations into memory |
| Proxy | Reference deferring loading of an entity | A different entity with an independent identity |
| Persistent collection | Wrapper that can defer loading and track collections | A Java `List` that always already has all elements |

If an entity resides in the second-level cache, Hibernate may skip SQL to materialize certain state. Yet the entity becomes **managed** in the current persistence context with its own lifecycle, not the exact same managed Java object from another Session.

Enabling caching does not prevent accidentally iterating an oversized collection; once a graph loads into a unit of work, memory and processing costs still apply.

## 22. Fetch Plans, `JOIN FETCH`, and `EntityGraph`

Distinguish **the domain object graph** from **a JPA `EntityGraph` used to control fetching**.

Example querying an order along with its customer:

```java
PurchaseOrder order = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", 9001L)
.getSingleResult();
```

`join fetch` requests loading the `customer` association within the query instead of waiting until `order.getCustomer().getName()` is called.

Or using JPA `EntityGraph`:

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    9001L,
    java.util.Map.of("jakarta.persistence.fetchgraph", graph)
);
```

This is a **fetch plan**: deciding which associations are requested to load in a specific operation. It does not dictate that all `Customer.orders` or `PurchaseOrder.lines` are loaded.

### 22.1. Fetching Multi-Element Collections Can Multiply Result Rows

```java
List<Customer> customers = entityManager.createQuery(
    "select distinct c from Customer c " +
    "left join fetch c.orders",
    Customer.class
).getResultList();
```

If one customer has 100 orders, the join can return many SQL rows repeating the customer. Hibernate must aggregate them into managed instances/collections.

Fetching multiple collections simultaneously, such as `orders` and `addresses`, can cause row counts to grow as the product of collection sizes. Do not use `JOIN FETCH` as a rule to "always load the entire graph in one query".

### 22.2. Pagination and Collection Fetch Joins

Paginating roots in a query with a collection `JOIN FETCH` can force Hibernate to apply limits in memory or emit errors/warnings, because SQL row limits after joining do not correspond accurately to root entity counts.

A safer approach when both roots and collections are truly needed:

1. Fetch the page of root IDs first via a query without collection fetches.
2. Fetch associations for just those root IDs if total child counts are suitably bounded.
3. If a collection itself is very large, paginate child entities via a separate query.

When the UI only needs element count, use `COUNT` instead of initializing the persistent collection.

## 23. Batch Fetching and Subselect Fetching Change How Loading Happens, Not the Graph

Hibernate has strategies to reduce query counts when many collections or to-one proxies are initialized.

Batch fetching:

```java
@org.hibernate.annotations.BatchSize(size = 16)
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders;
```

or configuration:

```properties
hibernate.default_batch_fetch_size=16
```

Hibernate can batch multiple IDs into one query instead of issuing a separate SELECT per customer. However, if the application accesses 100 large collections, batch fetch will still load all elements of those collections.

Subselect fetching:

```java
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<PurchaseOrder> orders;
```

Can help load collections for multiple roots in one subselect query depending on circumstances. This is a Hibernate-specific feature, not a way to guarantee bounded memory.

**Fetch strategies answer "with how many queries and when to load"; query filters/pagination answer "which records to load".** Do not replace the second question with the first.

## 24. Transaction Lifecycle Boundaries and API Responses

An anti-pattern in web applications:

```java
@GetMapping("/customers/{id}")
public Customer getCustomer(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

Returning an entity directly can cause a JSON serializer to:

- Walk into `customer.orders` and load the whole collection.
- Follow back to `order.customer` and hit circular references.
- Fire many SQL statements after the service thought it was done.
- Hit `LazyInitializationException` when the context closes.
- Expose data that should stay private, such as internal entity fields.

An explicit response DTO:

```java
public record CustomerSummaryResponse(
    Long id,
    String name,
    long orderCount
) {}
```

Fetching `orderCount` via an aggregate query:

```java
Long count = entityManager.createQuery(
    "select count(o) from PurchaseOrder o " +
    "where o.customer.id = :customerId",
    Long.class
)
.setParameter("customerId", 42L)
.getSingleResult();
```

This avoids initializing `customer.orders` merely to know the order count.

### 24.1. Open Session in View

In Spring, Open Session in View / Open EntityManager in View can extend the persistence context through response rendering. This keeps some lazy associations accessible, yet can hide queries fired in serializers/views.

Whether OSIV is enabled or disabled, services should control:

- The dataset returned.
- Which associations need fetching.
- Maximum element counts.
- Transaction boundaries.
- What information is permitted to be serialized.

Do not let "the Session is still open" become an excuse for unbounded object-graph loading.

## 25. Graphs Mutated Unintentionally by Loggers, Mappers, and Debuggers

Direct business code is not the only thing that triggers lazy loading.

### 25.1. Logging

```java
log.info("Customer={}", customer);
```

If `Customer.toString()` prints `orders`, the logger can trigger collection loading, call `PurchaseOrder.toString()`, loop back to customer, and cause infinite recursion.

Safer:

```java
log.info("Customer id={}, name={}",
    customer.getId(),
    customer.getName());
```

Print only selected attributes containing no sensitive data.

### 25.2. Object Mappers

A utility that automatically converts entities to DTOs via reflection or maps all properties can traverse unloaded associations. DTOs remain a good way to bound data, **yet DTOs should be built from intentionally queried data**, not by scanning every entity getter and dropping fields at the end.

### 25.3. Debuggers

An IDE can evaluate `toString()` or getters to display variables. If a getter touches a proxy/collection, inspecting variables can trigger SQL. Keep `toString` simple and avoid relying on lazy state in critical logic.

## 26. Distinguishing Persistence Context and Database State in a Transaction

Suppose:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 9001L);

order.changeStatus("PAID");
```

Before flushing, the Java object has the new status, while the database row may still hold the old status until SQL executes. If code runs a query or flushes, Hibernate can synchronize state per flush mode and query conditions.

The same applies to collections:

- The in-memory collection already contains the new child.
- The child may not be inserted yet.
- The foreign key may not be updated yet.
- A direct SQL query from another connection may not see uncommitted changes yet.

**The persistence context manages working state**, without promising every Java change immediately appears in the database.

### 26.1. `refresh` Does Not Mean Initializing Every Collection

`entityManager.refresh(entity)` reloads entity state per JPA mechanics and can be affected by cascade `REFRESH`. Do not treat it as auto-fetching the entire graph or always fixing inconsistent associations.

If the application modified a managed entity without flushing yet, refresh can overwrite existing state with database values. Do not use it casually as "update everything".

### 26.2. Do Not Use `clear`/`evict` as a Fix for Bad Mapping

If a bidirectional object graph is inconsistent, the root bug is usually a helper method mutating only the inverse side or an entity missing proper cascades/constraints. Clearing the persistence context and reloading only masks symptoms while discarding unflushed changes.

Fix the mapping and association update rules; do not use lifecycle APIs to dodge inconsistencies.

## 27. Lab Exercise: Updating Orders and Reading Collections Safely

Suppose business requirements state:

- When viewing customer `42`, display only name and the **5 newest orders**.
- When creating a new order, the order must reference customer `42`.
- When viewing details of order `9001`, show the first 20 lines without loading all lines.
- Never let the JSON serializer accidentally walk `Customer.orders`.
- When removing an order line from an order, delete the line only if the domain truly owns the line's lifecycle.

### 27.1. Analyzing the Wrong Approach

```java
Customer customer = entityManager.find(Customer.class, 42L);

// Wrong way to limit data:
List<PurchaseOrder> lastFive =
    customer.getOrders().stream()
        .limit(5)
        .toList();
```

Problem: `stream()` on a persistent collection can initialize **all** orders; `limit` only caps the Java stream, not necessarily the SQL query.

### 27.2. Reading 5 Orders with Explicit Ordering

```java
List<PurchaseOrder> latest = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.customer.id = :customerId " +
    "order by o.id desc",
    PurchaseOrder.class
)
.setParameter("customerId", 42L)
.setMaxResults(5)
.getResultList();
```

Here the limit is applied at the query level. Ordering by ID is only an example for "newest"; if business logic uses creation time, have a `createdAt` field and sort by `createdAt desc, id desc`.

### 27.3. Creating an Order Pointing to a Customer via Reference

```java
Customer customerRef =
    entityManager.getReference(Customer.class, 42L);

PurchaseOrder created =
    new PurchaseOrder(9002L, "CREATED");

created.assignCustomer(customerRef);
entityManager.persist(created);
```

Inside a valid transaction, Hibernate can use customer FK 42 to write the order. The example has no cascade from order to customer; the child is persisted explicitly. If ID 42 does not exist or access is unauthorized, the application needs a corresponding validation policy rather than assuming a reference means verified.

### 27.4. Fetching 20 Lines of an Order

```java
List<OrderLine> lines = entityManager.createQuery(
    "select l from OrderLine l " +
    "where l.order.id = :orderId " +
    "order by l.id",
    OrderLine.class
)
.setParameter("orderId", 9001L)
.setMaxResults(20)
.getResultList();
```

No need to initialize `order.getLines()` to get the first page. For API responses, map `OrderLine` to a DTO containing only required fields.

### 27.5. Deleting Lines with Clear Ownership

If each line belongs solely to one order with no independent lifecycle, you can use `orphanRemoval = true` on the collection and a bidirectional update helper. However, if lines act as immutable historical records, physical deletion may be unsuitable; decide per business rules before picking annotations.

### 27.6. Self-Check Questions

1. Does `customer.getOrders() != null` prove the collection is already loaded?
2. Is `getReference(Customer.class, 42L)` required to issue SQL immediately?
3. Why can adding an order to `customer.orders` without setting `order.customer` fail to write the right FK?
4. If a detached entity already has `orders` initialized, can elements of that collection be read?
5. Why should a detached object graph containing only 5 orders not be merged as the full state of the customer?
6. Why does `@BatchSize(16)` not guarantee only 16 orders are loaded?
7. When is `orphanRemoval = true` more appropriate than just updating a foreign key?
8. Is `@EntityGraph` another name for the domain object graph?

**Suggested Answers:**

1. No; a persistent wrapper can be non-null yet uninitialized.
2. Not necessarily; the provider can defer it, though exact behavior depends on context.
3. Because the owning side `PurchaseOrder.customer` manages the FK; the inverse collection does not replace updating the owning side.
4. Already-materialized data can be read; however, deeper lazy proxies/collections may fail.
5. Because elements absent from the trimmed graph are not necessarily meant to be deleted from the DB; especially dangerous with orphan removal/cascades.
6. Batch size groups association initializations; it does not cap how many children one collection holds.
7. When the child truly depends on the parent's lifecycle and must be deleted once removed from it.
8. No; a JPA EntityGraph is a means of expressing a fetch plan for a query, not the entire domain relationship graph itself.

## 28. Core Implementation Principles

1. **A persistence context manages entity identity and state within one unit of work.** Do not treat it as an always-fully-loaded data graph.
2. **An entity graph is navigable relationships; the loaded graph is only the fetched portion.** Proxies and persistent collections can represent unloaded data.
3. **Proxies defer loading a related entity.** `getReference` can help assign associations by ID, yet does not replace business checks.
4. **A persistent collection is not always an `ArrayList` or an already-populated collection.** Use Java interfaces and avoid casting to concrete implementation classes.
5. **Changes to managed collections must respect the owning side and lifecycle.** Use bidirectional relationship helpers, cascades, and orphan removal intentionally.
6. **Do not replace collection wrappers arbitrarily**, especially when mappings use orphan removal and Hibernate is tracking the old instance.
7. **`LAZY` only defers; it does not limit data size.** Query directly with filters/pagination when only a subset is needed.
8. **Fetch join/EntityGraph/Batch fetching address how data is loaded, not output data-size design.**
9. **Detached entities retain already-loaded state, yet do not auto-fetch new lazy state.** `merge` returns a managed instance and does not reattach the old instance intact.
10. **Do not share `Session`/`EntityManager` across threads** or keep a persistence context open too long.
11. **Do not let loggers, serializers, or mappers expand the graph unintentionally.** Use DTOs and explicitly selected attributes.
12. **Persistence context and database sync at flush/commit per transaction rules.** A change in the graph does not mean SQL already ran immediately.

Bottom line: **Hibernate manages entity identity and state; proxies and persistent collections defer loading; relationship ownership mapping governs how changes synchronize.** Knowing the boundaries between *objects existing in Java*, *data actually loaded*, *entities being managed*, and *changes flushed to the database* lets you control object graphs accurately, prevent unexpected lazy loading, and keep relationships consistent.
