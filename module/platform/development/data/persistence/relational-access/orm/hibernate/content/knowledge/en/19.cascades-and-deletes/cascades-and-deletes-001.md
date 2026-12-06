# Lifecycle Cascade Propagation Differs from Related Data Fetching

In JPA/Hibernate, an entity can reference many other entities. For example, an order contains order lines, and each order line references a product. When calling `persist(order)`, do we want to save the new order lines as well? When calling `remove(order)`, do we want to delete the order lines belonging to that order? When loading `order`, do we want Hibernate to immediately query all order lines and products?

These are **two different groups of decisions**:

- **Cascade** determines whether a lifecycle operation invoked on a source entity is propagated to related entities.
- **Fetch strategy** determines when and by what plan related data is loaded.

For example, a relationship can use `cascade = CascadeType.PERSIST` with `fetch = FetchType.LAZY`. That means the persist operation can propagate to related entities when JPA applies cascade rules, while reading the collection is still deferred until needed. Conversely, an association can be fetched EAGERly without any persist or remove cascade.

This lesson belongs to the **Cascades and Deletes** chapter of the *Data Persistence Relational Access ORM Hibernate* module, using Jakarta Persistence (`jakarta.persistence.*`), Hibernate ORM, and illustrative SQL. The focus is on properly understanding that **lifecycle operation cascading differs from fetching related data**, avoiding confusing cascade with eager loading, avoiding accidentally deleting shared entities, and distinguishing ORM cascade from database `ON DELETE CASCADE`.

## 1. Example Model: Orders and Order Lines

An order has many order lines. Each order line belongs to exactly one order and references a product that can be used across many different orders.

~~~text
PurchaseOrder
  id
  orderCode
     |
     | 1 - N
     v
OrderLine
  id
  quantity
  unitPrice
     |
     | N - 1
     v
Product
  id
  sku
  name
~~~

Lifecycle rules:

- An order line is a constituent part of an order. When creating a new order, new order lines are usually saved together with the order.
- When deleting an order, the order lines belonging to that specific order usually must also be deleted.
- A product is shared data. Deleting an order must not delete the product because other orders may still reference it.
- When only viewing a list of orders, loading all order lines and product details may not be necessary yet.

These rules suggest different cascade and fetch configurations on each association. You should not apply a single configuration across all relationships just because they are all object references.

## 2. Two Annotation Groups Solve Two Different Questions

| Group | API/annotation | Question answered |
| --- | --- | --- |
| Cascade | `CascadeType.PERSIST` | Does persisting the source entity propagate the persist operation to related entities? |
| Cascade | `CascadeType.MERGE` | Does merging the source entity propagate the merge operation to related entities? |
| Cascade | `CascadeType.REMOVE` | Does removing the source entity propagate the remove operation to related entities? |
| Cascade | `CascadeType.REFRESH` | Does refreshing the source entity propagate the refresh operation to related entities? |
| Cascade | `CascadeType.DETACH` | Does detaching the source entity propagate the detach operation to related entities? |
| Cascade | `CascadeType.ALL` | Should all defined cascade operations be applied? |
| Fetch | `FetchType.LAZY` | Can loading the association be deferred until needed? |
| Fetch | `FetchType.EAGER` | Must the association be loaded according to the mapping's fetch requirement? |
| Fetch plan | `JOIN FETCH`, Entity Graph | Which associations does a specific query need to load? |

**There is no `CascadeType.FIND` or `CascadeType.LOAD` in JPA's standard CascadeType enum.** Calling `find` to load an entity does not automatically propagate a "find cascade" across all associations. Whether an association is loaded via LAZY/EAGER and the fetch plan determines what related data needs to be fetched.

Nor does this mean cascade never generates queries. A cascade operation may force the provider to traverse or initialize an association in order to execute the lifecycle operation. The difference is that **cascade is not a data-fetching directive when reading an entity**.

## 3. `CascadeType` Values in Jakarta Persistence

The `jakarta.persistence.CascadeType` enum has the following values:

| Value | Propagated operation | Typical meaning |
| --- | --- | --- |
| `PERSIST` | `EntityManager.persist` | Save related new entities together with the source entity |
| `MERGE` | `EntityManager.merge` | Merge the state of related entities when merging the source |
| `REMOVE` | `EntityManager.remove` | Delete related entities when removing the source |
| `REFRESH` | `EntityManager.refresh` | Refresh the state of related entities from the database |
| `DETACH` | `EntityManager.detach` | Detach related entities from the persistence context |
| `ALL` | All five operations above | Equivalent to declaring all of those cascade types |

Example of selective declaration:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    }
)
private List<OrderLine> lines = new ArrayList<>();
~~~

`cascade` accepts a set of lifecycle operations. It **does not say** that this collection must be SELECTed immediately when loading `PurchaseOrder`.

### What does `CascadeType.ALL` include?

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines = new ArrayList<>();
~~~

This can be understood as:

~~~java
cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE,
    CascadeType.REMOVE,
    CascadeType.REFRESH,
    CascadeType.DETACH
}
~~~

`ALL` is a convenience shorthand grouping all cascade operations, not "enable all ORM features." It does not automatically include eager loading, fetch join, orphan removal, locking, or database foreign key cascade.

Only use `ALL` when the lifecycle of the related entity genuinely depends on the source entity across all of those operations. If only persist and merge are needed, declaring just those two values expresses the intent more accurately.

## 4. `FetchType.LAZY` and `FetchType.EAGER` Determine Load Timing

The fetch strategy is about **retrieving association state**, not propagating persist/remove.

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "product_id")
private Product product;
~~~

When Hibernate loads `OrderLine`, it can know `product_id` and create a reference/proxy to `Product` without reading all of the product's details yet. When the application accesses a property that requires state, the provider can initialize the reference.

For a collection:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

Hibernate can load the order first and defer querying the order lines until the collection is accessed.

Conversely:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.EAGER)
private List<OrderLine> lines = new ArrayList<>();
~~~

`EAGER` instructs the provider to load the association according to the fetch requirement. The provider may use a join or an additional query; EAGER **does not guarantee a single SQL statement**.

### Fetch Defaults for JPA Relationships

| Association | Default fetch in JPA |
| --- | --- |
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |

With `@ManyToOne` and `@OneToOne`, LAZY is a fetch hint according to the JPA specification; exact deferral capability can depend on the provider, mapping, and bytecode enhancement. With collections, LAZY is the common choice to avoid loading entire lists unnecessarily.

**Do not use CascadeType to fix a fetch problem.** If the order list page is loading too many products, look at fetch type, entity graph, or query fetch join. Changing `cascade = PERSIST` to `cascade = ALL` is not a way to optimize queries.

## 5. An Association Can Be LAZY and Still Have Cascade

This is a completely valid configuration:

~~~java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.LAZY,
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private List<OrderLine> lines = new ArrayList<>();
~~~

Meaning:

- When **reading** an order, the `lines` collection may not be loaded yet.
- When calling **persist** on the order, the persist operation can propagate to related order lines per the cascade rules.
- When calling **merge** on a detached order, the merge operation can propagate to related order lines.
- There is no requirement that the collection must be EAGER just because cascade is present.

However, a specific cascade operation may need to traverse the association state. If a collection is lazy and uninitialized, the provider may have to load it to process certain operations, especially when it needs to know which entities must be removed, refreshed, merged, or detached. The right question is not "does cascade issue SQL?" but **which entities/state does the cascaded operation need in order to complete?**

## 6. Complete Entities for the Order Example

**`Product.java`:**

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    protected Product() {
    }

    public Product(String sku, String name) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
~~~

**`PurchaseOrder.java`:**

~~~java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        fetch = FetchType.LAZY,
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        },
        orphanRemoval = true
    )
    @OrderBy("id ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        lines.add(line);
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }
}
~~~

**`OrderLine.java`:**

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 15, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public OrderLine(Product product, int quantity, BigDecimal unitPrice) {
        this.product = Objects.requireNonNull(product);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = quantity;
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    void attachTo(PurchaseOrder order) {
        this.order = Objects.requireNonNull(order);
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public Product getProduct() {
        return product;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
~~~

This is an example domain model: `PurchaseOrder.lines` is the inverse side because it has `mappedBy = "order"`, while `OrderLine.order` is the owning side holding the `order_id` FK. Cascade is configured on the order's collection so lifecycle operations can propagate from the aggregate root to the order lines. **The owning side still determines the FK value written.**

`Product` has no cascade from `OrderLine.product` because a product is a shared entity with an independent lifecycle. Deleting an order line must not delete the product.

The example uses `orphanRemoval = true` and a non-nullable FK column. The provider must handle orphans with delete semantics; when deploying with complex mappings, verify that the SQL and operation order match the schema. Do not set `order = null` on a child and save it as if the FK column definitely allows NULL.

## 7. Persist Cascade: Saving an Aggregate Together with New Entities

Without persist cascade:

~~~java
PurchaseOrder order = new PurchaseOrder("ORD-100");

OrderLine line = new OrderLine(
    product,
    2,
    new BigDecimal("150000.00")
);

order.addLine(line);

em.persist(order);
~~~

If `PurchaseOrder.lines` does not have `CascadeType.PERSIST`, persisting the root does not automatically persist the new order line. On flush, the provider may report an error because a new entity is referenced by a managed entity without being persisted, or encounter a transient association situation depending on the mapping.

With persist cascade:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
~~~

when calling:

~~~java
em.persist(order);
~~~

the persist operation is propagated to the related `OrderLine` instances according to the cascade mapping. Hibernate can schedule inserts for the order and order lines on flush, ordering SQL by dependencies and identifier generation.

Illustrative SQL:

~~~sql
INSERT INTO purchase_orders(order_code)
VALUES ('ORD-100');

INSERT INTO order_lines(order_id, product_id, quantity, unit_price)
VALUES (101, 7, 2, 150000.00);
~~~

Actual ordering depends on ID generation and mapping. If using `IDENTITY`, Hibernate may need to insert the parent early to obtain the ID; with a sequence, ID allocation can occur before the inserts. Do not rely on illustrative SQL order as a general guarantee.

### Persist cascade does not mean load cascade

Suppose the order has been saved. When loading:

~~~java
PurchaseOrder loaded =
    em.find(PurchaseOrder.class, 101L);
~~~

`cascade = PERSIST` does not cause `lines` to load automatically. The collection still follows `fetch = LAZY`. Persist cascade only describes the **persist** operation, not the **find** operation.

## 8. Must Persist Cascade on a LAZY Association Load the Collection?

Two cases must be distinguished.

**Case A — a new object graph is already in memory:**

~~~java
PurchaseOrder order = new PurchaseOrder("ORD-101");
order.addLine(new OrderLine(product, 1, new BigDecimal("90000.00")));
order.addLine(new OrderLine(otherProduct, 3, new BigDecimal("25000.00")));

em.persist(order);
~~~

Hibernate sees the child objects already attached to the collection in memory and can cascade persist them. There is no need to run a SELECT to load new children that do not yet exist in the database.

**Case B — a lazy collection of an existing entity is uninitialized:**

~~~java
PurchaseOrder existing = em.find(PurchaseOrder.class, 101L);
// existing.lines may still be uninitialized.
~~~

Simply having persist cascade on an association does not mean Hibernate must load all order lines immediately upon `find` of the root. When a specific operation requires traversing the collection or identifying related entities, the provider may need to initialize it. That depends on the operation, collection state, and provider.

**Fetch strategy remains the loading directive; cascade remains the operation propagation rule.** The two mechanisms cooperate at runtime, but do not replace each other.

## 9. Merge Cascade: Merging a Detached Object Graph

`merge` is commonly used when an application receives a detached entity or object graph from a previous context and needs to merge its state into the current context.

~~~java
PurchaseOrder detached = obtainDetachedOrder();

PurchaseOrder managed = em.merge(detached);
~~~

If the `lines` association has `CascadeType.MERGE`, the merge operation on the root is propagated to the related children according to the mapping. JPA returns the corresponding **managed instance**:

~~~java
PurchaseOrder managed = em.merge(detached);

System.out.println(managed == detached); // Do not assume true.
~~~

The passed-in object may remain detached; you must use the return value from `merge` for further operations in the current context.

### Merge cascade is not an automatic save mechanism for every child change

If `OrderLine` is already managed in the same persistence context and the application changes `quantity`, dirty checking can synchronize the child through its normal managed lifecycle. There is no need to call `merge` just to save a field change.

`CascadeType.MERGE` matters when a **merge operation on the source** needs to propagate to the state of related entities. It is not "enable change tracking" for a collection; managed entities are already dirty-checked according to the mapping.

### Be careful with incomplete detached graphs

If an API receives a `PurchaseOrder` object containing only an ID and partial fields, and calls `merge` with MERGE cascade, the state of associations/fields absent from the payload may not reflect the true state in the database. This can cause unintended overwrites or graph modifications.

A clearer approach is usually:

1. Load the managed aggregate inside a transaction.
2. Check permissions and business rules.
3. Apply the permitted changes onto the managed entity.
4. Let dirty checking synchronize.

Do not merge an incomplete object graph as if it were a full copy of the aggregate.

## 10. Remove Cascade: Deleting Child Entities Together with the Parent

If order lines only have meaning within an order, when deleting the order we may want to delete the order lines at the same time:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
~~~

The operation:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
~~~

can propagate the remove operation to the related `OrderLine` entities. Hibernate will execute appropriate delete operations to satisfy relational constraints.

Illustrative SQL:

~~~sql
DELETE FROM order_lines WHERE order_id = 101;
DELETE FROM purchase_orders WHERE id = 101;
~~~

Actual SQL may be multiple per-entity delete statements, batch deletes, or another strategy depending on Hibernate and the database. If the mapping requires entity callbacks, version checks, or multi-level cascades, the provider may need to load related state before deleting.

### Does Cascade REMOVE delete FK rows directly in the database?

Not necessarily. `CascadeType.REMOVE` is **ORM entity lifecycle semantics**. Hibernate manages removing the related entities and may emit corresponding SQL. It differs from the database `ON DELETE CASCADE` constraint, which will be explained later.

### Portable scope of REMOVE

Per Jakarta Persistence guidelines, portable applications should apply `CascadeType.REMOVE` to `@OneToOne` and `@OneToMany` relationships. Applying REMOVE cascade to `@ManyToOne` or `@ManyToMany` is non-portable and usually dangerous in terms of domain modeling because the target entity may be shared.

For example, deleting an `OrderLine` should not delete the `Product`. A product may still be used by thousands of other orders.

## 11. Why Not Cascade REMOVE to Shared Entities?

Suppose multiple orders reference the same product:

~~~text
Order 101 ── OrderLine A ──┐
                           ├── Product 7
Order 102 ── OrderLine B ──┘
~~~

If configured as:

~~~java
@ManyToOne(cascade = CascadeType.REMOVE)
private Product product;
~~~

then deleting an `OrderLine` can propagate the remove operation to `Product`. This could delete the product that `Order 102` still references, causing FK violations or loss of shared data.

Design rules:

- **Composition/lifecycle ownership:** the child exists for the parent; persist/remove cascade is usually appropriate.
- **Shared reference:** the entity has an independent lifecycle and multiple parents may reference it; usually do not cascade remove.
- **Many-to-many:** deleting one side usually only needs to delete the join rows, not the entity on the other side.

Do not evaluate cascade solely by the direction of the Java reference. Ask **can the target entity exist independently or be used by other objects?**

## 12. `CascadeType.ALL` Does Not Mean "Cascade Everything"

Example:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

This configuration may make sense if order lines truly belong to the order's lifecycle. However, `ALL` includes:

- `PERSIST`: save children with the parent.
- `MERGE`: merge children with the parent.
- `REMOVE`: delete children with the parent.
- `REFRESH`: refresh children with the parent.
- `DETACH`: detach children with the parent.

There is no `FIND` or EAGER fetch in that list.

### REFRESH cascade can discard unflushed changes

~~~java
em.refresh(order);
~~~

If REFRESH cascade is configured, the refresh operation can propagate to related entities. Unsaved Java state on those refreshed entities can be overwritten with database data. This is not a harmless "lightweight reload" if the application has pending changes.

### DETACH cascade affects the persistence context

~~~java
em.detach(order);
~~~

If DETACH cascade is configured, related entities can also be detached from the context. Without cascade, child entities may remain managed depending on state and mapping; you should not infer from detaching the parent that the entire object graph is automatically detached.

Therefore, only use `ALL` when all five behaviors match the aggregate's lifecycle. If you only need persist/merge/remove, listing those exact operations makes the code easier to understand and reduces unintended side effects.

## 13. `orphanRemoval` Differs from Cascade REMOVE

The two mechanisms both relate to deleting children, but trigger in different situations.

**Cascade REMOVE:**

~~~java
em.remove(order);
~~~

When removing the parent, the remove operation is propagated to related children if REMOVE cascade is configured.

**Orphan removal:**

~~~java
order.removeLine(line);
~~~

When a managed child entity is removed from a one-to-one or one-to-many relationship marked `orphanRemoval = true`, the provider applies remove to the orphaned child upon appropriate synchronization, typically at flush.

| Criterion | `CascadeType.REMOVE` | `orphanRemoval = true` |
| --- | --- | --- |
| Primary trigger | Calling remove on the source entity | Child is removed from the association |
| Example | Deleting an order deletes its order lines | Removing a line from an order deletes that line |
| Portable association scope | Recommended for OneToOne/OneToMany | OneToOne/OneToMany |
| Deletes child entity | Yes | Yes |
| Implies EAGER fetch? | No | No |
| Replaces FK constraint? | No | No |

Example:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    },
    orphanRemoval = true,
    fetch = FetchType.LAZY
)
private List<OrderLine> lines = new ArrayList<>();
~~~

- `cascade REMOVE` handles when the order is removed.
- `orphanRemoval` handles when a line is removed from the order.
- `fetch LAZY` still allows the collection to be loaded lazily.

Orphan removal fits child entities whose lifecycle depends on the parent. Do not use it if a line can be moved to another parent or needs to exist independently after being removed from the collection.

### Updating both sides of the relationship

In a bidirectional relationship, helper methods should keep the object graph consistent:

~~~java
public void addLine(OrderLine line) {
    lines.add(line);
    line.attachTo(this);
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.detachFromOrder();
    }
}
~~~

In the example above, the owning side `OrderLine.order` is updated in the helpers. An orphaned child will be handled by the provider per `orphanRemoval`. Ensure the operation aligns with FK nullability and the application's mapping.

## 14. Cascade and Owning Side Are Two Separate Concepts

In a bidirectional relationship:

~~~java
// Parent / inverse side
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines;

// Child / owning side
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

- **Owning side** is the side that determines FK or join table updates.
- **Cascade** determines which lifecycle operations propagate across the association.
- **Fetch** determines the loading timing/strategy of the association.

All three can be configured independently.

For example, PERSIST cascade placed on the inverse-side collection can still propagate the persist operation to children; however, for the FK to be written properly, the child must reference the parent on the owning side.

Wrong:

~~~java
order.getLines().add(line);
// But line.order is still null.
~~~

Right via helper:

~~~java
order.addLine(line);
~~~

It is not true that cascade only works on the owning side, nor does cascade automatically fix bidirectional relationships. **Cascade does not replace object graph synchronization.**

## 15. Loading Associations with Fetch Plans, Not Cascade

Suppose we only want to read an order together with its order lines:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
~~~

If `lines` is LAZY, the collection may not be loaded yet. To retrieve the data together in one query, you can use a JPQL fetch join:

~~~java
PurchaseOrder order = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

`JOIN FETCH` instructs the provider to load the association in that query. `distinct` is commonly used to avoid duplicate root results at the entity level when joining a collection, depending on provider/query semantics.

You do not need to add `CascadeType.ALL` or `CascadeType.PERSIST` for this query to load the collection. Fetch join and cascade are two different mechanisms.

### Loading products for each line as well

If the screen needs product names:

~~~java
PurchaseOrder order = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines line " +
    "left join fetch line.product " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

The query requests loading the root, collection, and product in one fetch plan. It does not change the lifecycle cascade of the entities.

### Entity Graph

JPA allows describing a fetch graph:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");

Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph",
    graph
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    hints
);
~~~

Requires importing `jakarta.persistence.EntityGraph`, `jakarta.persistence.Subgraph`, and `java.util.Map`. An entity graph describes the associations to fetch for this load; it does not enable persist/remove cascade and does not alter global lifecycle mappings.

## 16. LAZY Can Defer Queries, but Does Not Mean Never Querying

A LAZY association may be represented by a proxy or an uninitialized persistent collection:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);

// Does not necessarily issue SELECT order_lines yet.
List<OrderLine> lines = order.getLines();

// Accessing the collection can initialize it.
int size = lines.size();
~~~

If the persistence context closes before the collection is loaded:

~~~java
em.close();
order.getLines().size();
~~~

Hibernate may throw `LazyInitializationException` because there is no longer an open session to query. This is a **fetch lifecycle/context** issue, not a cascade issue.

If the API needs data after closing the context, fetch the required data inside the transaction and map it to a DTO/projection. Do not enable `CascadeType.ALL` hoping the collection will be loaded before the context closes.

### EAGER also does not mean "a single JOIN"

`FetchType.EAGER` is a requirement about association state being loaded when the entity is fetched. The provider may use a join, secondary select, or another strategy. Multi-level EAGER mappings can even generate multiple SQL queries and N+1 risks.

If you need query control for a use case, use an entity graph, fetch join, or DTO query instead of relying on global EAGER.

## 17. Cascade REMOVE Can Cause a LAZY Collection to Initialize

This is a subtle point: cascade is not a fetch instruction, but when **executing an operation that must apply to each related entity**, the provider may need to know who those entities are.

Example:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
em.remove(order);
~~~

If `lines` has `cascade = CascadeType.REMOVE` and the collection is uninitialized, Hibernate may need to load the order lines to execute remove cascade according to entity lifecycle, invoke callbacks, or handle versions/associations. SQL may include SELECTs before DELETEs depending on mapping and version.

Therefore, you cannot claim:

> "Cascade REMOVE does not affect data loading because cascade and fetch are completely independent."

A more accurate phrasing is:

- **Cascade configuration does not request eager-loading the association on every entity read.**
- **When a cascade operation is invoked**, the provider may have to traverse the association and emit SQL to perform the operation.
- Whether that operation needs to load entities or can be optimized into bulk/database cascade depends on the mapping and provider.

This is why you must inspect the actual SQL when deleting a large aggregate.

## 18. ORM Cascade Differs from Database `ON DELETE CASCADE`

The two approaches have similar names but operate at two different layers.

### ORM Cascade

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
~~~

When calling `em.remove(order)`, the ORM applies remove to related entities per the mapping. Hibernate can manage lifecycle events, callbacks, versions, and necessary SQL operations.

### Database Foreign Key Cascade

~~~sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
~~~

When a parent row is deleted by the database, the database automatically deletes child rows whose FK references it per the constraint. This mechanism operates at the database layer, even when the delete comes from an application that does not use Hibernate.

| Criterion | JPA/Hibernate REMOVE cascade | SQL `ON DELETE CASCADE` |
| --- | --- | --- |
| Where declared | Association mapping via `cascade` | Foreign key constraint in the database |
| Triggered by | ORM remove operation on source entity | SQL DELETE of parent at the database |
| Does ORM need to know child entities? | ORM cascade semantics may need to traverse/load children | Database handles FK internally |
| Entity callbacks/lifecycle | ORM can apply callbacks per entity remove | DB cascade does not invoke JPA callbacks per child |
| Writers outside Hibernate | Not applied automatically if writer bypasses ORM cascade | Still works because it is in the FK |
| Cache/persistence context | ORM can synchronize entity lifecycle in context | DB deletes rows without other contexts/caches knowing |
| Generates FK cascade DDL? | Should not be assumed just from JPA cascade | Present in constraint definition |

**`CascadeType.REMOVE` does not automatically mean the schema has `ON DELETE CASCADE`.** Check the actual DDL.

### Hibernate `@OnDelete`

Hibernate has its own annotation:

~~~java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
@OnDelete(action = OnDeleteAction.CASCADE)
private PurchaseOrder order;
~~~

`@OnDelete` is Hibernate-specific and relates to FK behavior/constraints managed by the provider. Placement syntax and exact effect must be checked against your Hibernate version. It is not a standard Jakarta Persistence annotation, and should not be treated as replacing all ORM cascade lifecycle semantics.

If using DB cascade, understand its impact on caches, managed entities, and callbacks. Another transaction or native SQL can delete children while the current persistence context still holds old objects.

## 19. Cascade and Many-to-Many Relationships

For example, an article has many tags, and a tag is used across many articles:

~~~text
Article A ──┬── Tag Java
            └── Tag ORM

Article B ──┬── Tag Java
            └── Tag Database
~~~

Deleting `Article A` should usually only delete the rows in the join table connecting A to its tags. The Java/ORM tags may still be used by other articles.

Mapping:

~~~java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
~~~

Do not rush to add `cascade = CascadeType.ALL`. In particular, REMOVE cascade on ManyToMany is non-portable per JPA recommendations and risks deleting shared `Tag` entities.

If you only want to add or remove a tag from an article, the ORM needs to synchronize the join table; there is no need to delete the Tag record. For many-to-many relationships with complex lifecycles or link-specific attributes, consider turning the join table into an intermediate entity, such as `ArticleTag`, for clearer lifecycle control.

## 20. Cascade and Many-to-One: Be Careful with Shared Entities

`ManyToOne` usually points to an entity with an independent lifecycle:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id")
private Product product;
~~~

One `Product` can be referenced by many `OrderLine`s. The following configuration is usually wrong:

~~~java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL
)
@JoinColumn(name = "product_id")
private Product product;
~~~

Why?

- Persisting an order line can propagate persist to an existing or detached Product, causing an invalid state.
- Removing an order line can propagate remove to the Product.
- The Product may be used by many other orders.
- Refresh/detach also propagate under ALL even when that is not intended.

Usually Product should be managed independently:

~~~java
Product product = em.getReference(Product.class, productId);

OrderLine line = new OrderLine(
    product,
    quantity,
    price
);

order.addLine(line);
~~~

Only consider appropriate cascade when the target entity truly belongs to the source's lifecycle.

## 21. When to Use REFRESH and DETACH Cascades?

### REFRESH

~~~java
em.refresh(order);
~~~

`refresh` re-reads entity state from the database. If an association has `CascadeType.REFRESH`, the refresh operation can propagate to related entities.

Use when you need to discard unsaved local state and reload DB data according to refresh semantics. Do not call refresh carelessly while pending changes exist, because unflushed data can be overwritten.

### DETACH

~~~java
em.detach(order);
~~~

`detach` detaches an entity from the persistence context. If DETACH cascade is declared, the operation can propagate to related entities.

This is useful in some context/memory management patterns, though `em.clear()` already detaches all managed entities in the context. Do not add DETACH via ALL thinking it makes "loading lighter"; it is not a fetch mode and does not reduce queries when reading associations.

## 22. Cascade Behavior by Related Entity State

Cascade operations interact with the JPA lifecycle. Not every state of the target entity has the same meaning.

| Related entity state | Example | What to understand |
| --- | --- | --- |
| New/transient | Child just created with `new OrderLine(...)` | PERSIST cascade can bring the child into the persistence context |
| Managed | Child already loaded in the context | Dirty checking tracks changes; corresponding cascade operations can still apply |
| Detached | Child came from an old closed context | MERGE cascade can merge state; PERSIST is not a substitute for MERGE |
| Removed | Child already marked for deletion | Should not be reused as an active entity; state and errors depend on operation |
| Proxy/uninitialized | LAZY reference to an entity with an ID | A cascade operation needing state may force initialization; do not assume entity existence solely from a proxy |

### PERSIST is not MERGE

- `persist(newEntity)` asks to manage a new entity.
- `merge(detachedEntity)` copies state into the corresponding managed instance and returns the managed instance.
- If a child is detached and needs to be merged with its parent, configuring MERGE expresses that intent.
- Do not call persist on a detached entity as a way to "re-save"; JPA may throw `EntityExistsException` or a corresponding persistence error.

### Cascade does not save entities immediately

After `persist(root)`, related entities may already be marked managed, but SQL is usually executed on flush. Do not equate "cascade operation applied" with "database committed."

## 23. Cascade Does Not Automatically Traverse Every Object Reference

Only mapped associations with the corresponding cascade operation participate in propagation.

Example:

~~~java
@Entity
public class PurchaseOrder {
    @OneToMany(cascade = CascadeType.PERSIST)
    private List<OrderLine> lines;

    @ManyToOne
    private Customer customer;
}
~~~

When calling `persist(order)`:

- `lines` has PERSIST cascade, so the operation can propagate to order lines.
- `customer` has no PERSIST cascade, so persist does not automatically propagate to Customer through that mapping.
- If `customer` is a detached/new unmanaged entity without appropriate cascade, the provider may raise an error upon synchronization.

Cascade does not follow an arbitrary Java field that is not a persistent association. A `Long customerId` attribute is just a scalar; JPA does not infer that a Customer should be persisted from that ID value.

### Cascade direction follows the association

Cascade is configured on a **specific association attribute**. If you want operations from parent to child, declare cascade on the association the parent uses to reference the child. Do not assume operations automatically propagate backward from child to parent just because two objects have bidirectional references.

In a bidirectional mapping, cascade can be placed on the owning side or inverse side depending on operation semantics; the owning side controls FK updates, while cascade metadata controls propagation. Design should place cascade on the side that clearly expresses lifecycle ownership.

## 24. Do Not Confuse Cascade with Database Triggers or FK Actions

All three mechanisms can coexist, but they are not the same:

1. **ORM cascade:** Hibernate/JPA propagates lifecycle operations across associations.
2. **Database FK action:** the database handles child rows when a parent row is deleted/updated per constraints.
3. **Trigger:** the database runs defined logic on insert/update/delete events.

For example, a trigger can write an audit row when deleting an order; FK `ON DELETE CASCADE` can delete order lines. ORM REMOVE cascade can invoke lifecycle callbacks and emit child delete SQL.

If all three participate, you must determine ordering and avoid duplicate processing. In particular, triggers or database cascades can alter the database without the persistence context knowing. You need an appropriate refresh/clear/cache invalidation strategy after bulk/native SQL or operations outside the ORM.

## 25. Cascade REMOVE Can Impact Deletion Performance

Suppose an order has 10,000 order lines. If REMOVE cascade must process each child entity:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
~~~

Hibernate may need to load the collection and emit many delete operations. This can cost:

- SELECTs to find child entities.
- Memory for entity state/collections.
- Entity lifecycle callbacks.
- Many SQL DELETEs or batched DELETEs.
- Longer lock hold times and transactions.

If the schema has FK `ON DELETE CASCADE`, the database can delete child rows directly when deleting the parent, reducing the need for the ORM to materialize each child. However, combining DB cascade with Hibernate cascade and caches must be designed per provider/version.

Do not choose DB cascade solely for fast deletes if business logic requires callbacks, audit logic, or checks on each child entity. A conditional bulk delete statement can be used if semantics fit, but bulk delete bypasses normal lifecycle tracking and requires handling caches/contexts.

### Batch processing

If deleting large amounts of data, consider:

- Splitting transactions into batches if business rules permit.
- Using JDBC batching or appropriate bulk DML mechanisms.
- Checking FKs/indexes and lock contention.
- Avoiding holding hundreds of thousands of managed entities in a single persistence context.
- Clearly defining which callbacks/audits must be preserved.

This is a decision about semantics and performance; there is no single cascade setting suited for every scale.

## 26. Bulk JPQL Deletion Differs from Cascade REMOVE

JPA has bulk delete:

~~~java
int deleted = em.createQuery(
    "delete from OrderLine l where l.order.id = :orderId"
)
.setParameter("orderId", orderId)
.executeUpdate();
~~~

This is bulk DML. It is not equivalent to calling `em.remove(line)` for each entity:

- Per-entity REMOVE cascade is not automatically applied as when calling remove on an entity root.
- Entity lifecycle callbacks for each child do not run as in normal entity removal.
- Managed objects already in the persistence context can become stale.
- Version/cascade/orphan semantics are not executed as in entity-by-entity operations.

If you continue using managed `OrderLine` instances after a bulk delete, you must handle the context—for example, flushing beforehand to synchronize pending changes and clearing/refreshing appropriately afterward. `clear()` affects all entities in the context, so use it thoughtfully.

**Bulk delete is not an equivalent shortcut for cascade remove.** Only use it when set-based DML is intended and different lifecycle semantics are acceptable.

## 27. Common Mistakes When Combining Cascade and Fetch

| Symptom | Misconception/cause | Resolution |
| --- | --- | --- |
| Added PERSIST cascade, but collection is still LAZY on read | Cascade is not fetch | Use an entity graph or fetch join if loading is needed |
| EAGER association, but child is not auto-persisted | Fetch is not cascade | Declare PERSIST if lifecycle should propagate |
| Deleting parent removes shared entity | REMOVE cascade placed on a shared relationship | Remove REMOVE; identify ownership |
| Persisting root reports transient child | Missing PERSIST cascade or explicit child persist | Choose cascade matching the aggregate |
| Merging parent, but child does not receive state | Missing MERGE cascade or wrong merge graph | Check child state and cascade mapping |
| LAZY collection issues SELECT when removing parent | REMOVE cascade needs to traverse children | Observe SQL; evaluate DB cascade/bulk strategy |
| Removing child from collection leaves row in DB | Missing orphanRemoval or unsynchronized owning side | Use orphanRemoval appropriately and two-sided helpers |
| Deleting parent fails with FK error | No cascade, no DB ON DELETE CASCADE, and children remain | Choose a deletion strategy compatible with constraints |
| Deleting article deletes shared tags | REMOVE cascade on ManyToMany | Only delete join rows/link entity |
| Adding ALL causes detached entity errors | ALL includes PERSIST/MERGE/REMOVE/REFRESH/DETACH | Declare only the operations actually needed |
| JSON serialization causes queries/lazy exceptions | Fetch state misaligned with boundary | Return DTOs, fetch needed data inside transaction |
| Old entity remains in context after bulk delete | Bulk DML does not synchronize managed state | Flush/clear/refresh deliberately |
| Database cascade deletes rows while cache remains | ORM does not know all DB-executed changes | Cache invalidation/clear and transaction boundaries |
| Changing inverse collection does not change FK | Owning side was not updated | Synchronize the FK-owning side |
| Cascade ALL loses edits when refresh is called | REFRESH is also cascaded | Do not use ALL if refresh propagation is unwanted |

## 28. Choosing Cascade Based on the Domain Model

There is no rule that "every OneToMany should be ALL." Decide based on actual lifecycle:

| Model | Cascade commonly considered | Reason |
| --- | --- | --- |
| Order → OrderLine, child belongs to one order | PERSIST, MERGE, REMOVE; often combined with orphanRemoval | Child belongs to aggregate root |
| BlogPost → Comment, comment depends on post | PERSIST, MERGE, REMOVE; orphanRemoval if removing comment means deleting | Comment lifecycle tied to post |
| Invoice → InvoiceLine | PERSIST, REMOVE, possibly MERGE | Invoice line does not exist independently |
| OrderLine → Product | Usually no REMOVE/PERSIST cascade | Product is a shared entity |
| Employee → Department | Usually no REMOVE cascade | Department has independent lifecycle and many employees |
| Article ↔ Tag ManyToMany | Usually avoid REMOVE; may consider PERSIST depending on tag creation flow | Tag is shared; deleting association does not delete tag |
| User → UserProfile exclusive OneToOne | Can be ALL or PERSIST/MERGE/REMOVE | Profile may belong to user lifecycle |
| Parent → independent AuditRecord | Depends on retention requirements; may avoid remove cascade | Audit may need to survive parent deletion |

This table is only a guide. Real rules depend on data ownership, retention, compliance, and whether the entity is referenced elsewhere.

## 29. A Design Exercise: Aggregate Root and Cascade Boundaries

In domain-driven design, an **aggregate root** is the entry point used to manage the invariants of a group of entities/value objects. Cascade is usually appropriate when operations from the root need to propagate to child entities belonging to the same aggregate.

Example:

~~~text
PurchaseOrder (aggregate root)
  ├── OrderLine
  ├── OrderLine
  └── OrderLine

Product (other/shared aggregate)
Customer (other/shared aggregate)
~~~

An order creation service:

~~~java
@Transactional
public Long createOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(command.orderCode());

    for (CreateLineCommand line : command.lines()) {
        Product product = productRepository
            .getReferenceById(line.productId());

        order.addLine(new OrderLine(
            product,
            line.quantity(),
            line.unitPrice()
        ));
    }

    PurchaseOrder managed = orderRepository.save(order);
    return managed.getId();
}
~~~

Assuming repository and command types are already defined. If `PurchaseOrder.lines` has PERSIST cascade, saving/persisting the root can propagate the persist operation to the new order lines. The Product reference is only used to attach the FK and is not persist/remove cascaded from the order line.

This expresses **lifecycle boundaries**: the order manages its order lines; the order does not own the lifecycle of products or customers.

### Cascade does not replace aggregate validation

Before persisting, the service must still verify:

- Is the user allowed to place an order for this customer?
- Is the Product eligible for sale?
- Are quantity and unit price valid?
- Is there sufficient inventory?
- Does the order satisfy its invariants?

Cascade only propagates lifecycle operations; it does not enforce business rules by itself.

## 30. Observing SQL to See How Cascade and Fetch Differ

In development, enable SQL logging appropriate for your Hibernate version. For example, Spring Boot + Hibernate 6:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Do not enable bind parameter TRACE in production if logs may contain PII or sensitive data.

### Experiment A — Load parent with LAZY collection

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
~~~

If the collection has not been requested, SQL may only query `purchase_orders`. `cascade = PERSIST` or `REMOVE` does not cause the collection-loading query to run automatically during this find operation.

### Experiment B — Access the collection

~~~int count = order.getLines().size();
~~~

The LAZY collection may be initialized via a SELECT.

### Experiment C — Persist a new aggregate

~~~PurchaseOrder order = new PurchaseOrder("ORD-200");
order.addLine(new OrderLine(productRef, 2, price));
em.persist(order);
~~~

PERSIST cascade can cause Hibernate to schedule child inserts. This is lifecycle operation propagation, not eager fetch.

### Experiment D — Remove an aggregate

~~~PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
em.remove(order);
~~~

REMOVE cascade may require the provider to traverse children; SELECT and DELETE statements may appear depending on mapping. Do not assume remove cascade never initializes a collection.

The exact SQL count depends on ID generators, caching, batching, collection state, database cascades, and provider version. Read SQL by **operation intent**, rather than inferring from a single annotation.

## 31. Scenario Exercises

**Exercise 1 — Persist cascade and lazy fetch**

`PurchaseOrder.lines` has `cascade=PERSIST` and `fetch=LAZY`. When calling `find(PurchaseOrder.class, id)`, must the order lines be loaded immediately?

**Answer:** No. PERSIST cascade is not a fetch instruction. The collection still follows its fetch strategy, usually deferred.

**Exercise 2 — EAGER without cascade**

`PurchaseOrder.customer` uses `fetch=EAGER` without PERSIST cascade. When persisting an order referencing a new unpersisted Customer, does EAGER automatically save the Customer?

**Answer:** No. EAGER concerns data loading; it does not propagate the persist operation.

**Exercise 3 — Deleting an OrderLine**

`OrderLine.product` references a shared Product. Should REMOVE cascade from line to product?

**Answer:** Usually no. The Product may be used by other order lines. Deleting a line should only delete the association/line per business logic.

**Exercise 4 — Removing a child from a collection**

An order line is removed from `PurchaseOrder.lines`. To delete the child row based on association behavior, which mechanism should be considered?

**Answer:** `orphanRemoval=true` on OneToMany/OneToOne, while updating the owning side. Cascade REMOVE mainly propagates when removing the parent.

**Exercise 5 — Does Cascade ALL include FIND?**

**Answer:** No. `ALL` includes PERSIST, MERGE, REMOVE, REFRESH, and DETACH; there is no `CascadeType.FIND`.

**Exercise 6 — Cascade REMOVE and ON DELETE CASCADE**

If a JPA mapping has `cascade=REMOVE`, does the database definitely have an `ON DELETE CASCADE` FK?

**Answer:** No. ORM cascade and database FK actions are two independent configurations.

**Exercise 7 — Does deleting an Article delete Tags?**

An Article has many Tags, and Tags are shared. Should REMOVE cascade be used on ManyToMany?

**Answer:** No. Usually only join table rows are deleted. Tags remain for other Articles to use; REMOVE cascade on ManyToMany is also non-portable per JPA recommendations.

**Exercise 8 — Merging a detached parent**

A detached graph contains an Order and modified OrderLines. To merge the whole graph, what needs attention?

**Answer:** MERGE cascade is needed on the appropriate association, and you must use the managed instance returned by `em.merge`. Ensure the detached graph is complete/valid for the business logic so existing data is not unintentionally overwritten.

**Exercise 9 — Remove cascade triggers a SELECT**

The collection is LAZY, yet deleting the parent shows a child SELECT. Is that contradictory?

**Answer:** No. LAZY fetch avoids loading on normal reads; REMOVE cascade may need to traverse children to apply the lifecycle operation.

**Exercise 10 — Modifying only the inverse side**

An OrderLine is only added to the `PurchaseOrder.lines` collection without setting `OrderLine.order`. Is the FK guaranteed to be updated?

**Answer:** No. The side holding the FK is the owning side and must be synchronized.

**Exercise 11 — Bulk delete**

Does JPQL `delete from OrderLine ...` apply per-entity callbacks and REMOVE cascade?

**Answer:** Not according to normal entity lifecycle. Bulk DML bypasses per-managed-entity removal mechanisms; context/cache and separate semantics must be handled.

**Exercise 12 — Cascade DETACH**

`CascadeType.DETACH` is on the collection. When calling `em.detach(order)`, what can happen?

**Answer:** The detach operation can propagate to child entities mapped with cascade. This is neither a load operation nor a database delete.

## 32. Quick Decision Table

| Goal | Mechanism to consider | Do not confuse with |
| --- | --- | --- |
| Persist parent and new children together | `CascadeType.PERSIST` | `FetchType.EAGER` |
| Merge a detached graph | `CascadeType.MERGE` | Dirty checking of managed entities |
| Remove children when removing parent | `CascadeType.REMOVE` | `ON DELETE CASCADE` |
| Delete child when removed from collection | `orphanRemoval=true` | Persist cascade alone |
| Load association when querying | LAZY/EAGER, entity graph, fetch join | Cascade operations |
| Delete child rows at DB layer | FK `ON DELETE CASCADE` | JPA lifecycle callbacks |
| Remove only ManyToMany link | Synchronize join table | Deleting target entity |
| Refresh graph | `CascadeType.REFRESH` | Default EAGER fetch |
| Detach graph | `CascadeType.DETACH` | Closing transaction or deleting entities |
| Avoid N+1 | Fetch plan, batch fetching, projection | Adding `CascadeType.ALL` |

## 33. Design Principles to Remember

1. **Cascade propagates lifecycle operations; fetch determines when data is loaded.** Both mechanisms can appear on the same association, but they answer different questions.
2. **There is no CascadeType.FIND or CascadeType.LOAD in JPA.** Calling find does not automatically cascade search operations across all relationships.
3. **LAZY can still be combined with PERSIST/MERGE/REMOVE cascade.** However, a cascade operation may require the provider to traverse or load the association to complete.
4. **Cascade follows lifecycle ownership boundaries.** Children belonging to a parent usually have appropriate cascade; shared entities like Product/Tag usually do not cascade REMOVE.
5. **The owning side controls the FK; cascade controls propagation.** Both sides of a bidirectional relationship must be kept synchronized in the object graph.
6. **orphanRemoval differs from cascade REMOVE.** One handles a child removed from an association; the other propagates remove from the parent.
7. **ORM cascade differs from FK ON DELETE CASCADE.** One manages entity lifecycle; the other is executed by the database.
8. **Bulk DML is not equivalent to per-entity remove/persist.** Callbacks, cascades, and the persistence context may not synchronize like normal entity operations.
9. **ALL is not a default choice.** It includes PERSIST, MERGE, REMOVE, REFRESH, and DETACH; only use it when all match the domain lifecycle.
10. **Use fetch plans for read use cases.** Entity graphs, join fetch, and DTO projections load the right data without altering cascade mappings.

When designing an association, ask in order: **which entity owns the lifecycle of which entity, which operations need to propagate, and which data needs to be loaded in the current use case?** Answering those three questions separately helps cascade, orphan removal, and fetch strategies work together properly, avoiding accidental deletion of shared data as well as unnecessary queries.
