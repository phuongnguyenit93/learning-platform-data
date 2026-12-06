# The Role of Cascade in Propagating Lifecycle Operations in JPA

When an entity has relationships with other entities, an application often needs to perform a lifecycle operation on **a root object** and have certain operations continue onto **related objects**. Jakarta Persistence (JPA) provides the `cascade` attribute on relationship mapping annotations to express that requirement.

For example, when creating a new order along with new order lines, we might want:

```java
entityManager.persist(order);
```

to save both `PurchaseOrder` and the `OrderLine` instances belonging to that order, instead of manually calling `persist` on each line. This is a typical use case for **`CascadeType.PERSIST`**.

However, from that example, **you cannot infer that every cascade type fits every relationship**. Automatically deleting `OrderLine` when deleting `PurchaseOrder` may be appropriate for component data of an order; automatically deleting `Customer` when deleting an order is usually a serious bug, because many orders can reference the same customer.

> **Core idea:** Cascade controls **the propagation of a JPA lifecycle operation from a source entity to a target entity across a declared relationship**. It does not determine which side holds the foreign key, does not automatically turn every relationship into lifecycle ownership, does not replace database foreign keys, and is not synonymous with `orphanRemoval`.

This lesson belongs to the **Cascade and orphanRemoval** chapter of the **Data Persistence Relational Access ORM JPA** module, focusing on the purpose, selection, boundaries, and practical consequences of `CascadeType.PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`, and `ALL`. Examples use Jakarta Persistence, Java, SQL, and several Spring Data JPA/Hibernate contexts.

## 1. From entity lifecycle to the concept of cascade

JPA distinguishes common entity states:

| State | Meaning |
|---|---|
| **New/transient** | An object created in Java, not yet managed in a persistence context. |
| **Managed/persistent** | An object currently managed by a persistence context; changes to persistent state can be synchronized on flush. |
| **Detached** | An object no longer managed by the current persistence context; modifying it does not automatically generate SQL. |
| **Removed** | A managed entity marked for removal, awaiting transaction processing. |

JPA operations such as `persist`, `merge`, `remove`, `refresh`, and `detach` change how an entity participates in the persistence context.

When an entity has relationships:

```text
PurchaseOrder
    |
    +--- OrderLine #1
    |
    +--- OrderLine #2
    |
    +--- OrderLine #3
```

there are two separate questions:

1. When calling `persist(order)`, do we want JPA to also `persist` the new lines?
2. When calling `remove(order)`, do we want JPA to also `remove` the lines?

A relationship can choose **PERSIST without REMOVE**, or **REMOVE without MERGE**, or other appropriate combinations. Cascade helps model the answer per **operation type**, rather than as a single global switch for "whether this relationship automatically does everything or not."

### Propagation diagram

```mermaid
flowchart TD
    A[JPA operation on source entity] --> B{Does relationship configure corresponding cascade?}
    B -->|Yes| C[Propagate operation to target entity]
    B -->|No| D[Do not propagate that operation across the relationship]
    C --> E[Provider processes target entity state]
    D --> F[Application manages target entity lifecycle manually when needed]
    E --> G[Flush / transaction / database]
    F --> G
```

The diagram describes **propagation of lifecycle operations**. It does not state that each element will produce exactly one SQL statement, because the provider may defer, batch, use caches, or need to handle referential constraints.

## 2. Syntax for declaring cascade on an association

Example on `@OneToMany`:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE}
)
private List<OrderLine> lines = new ArrayList<>();
```

Or:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Important syntax rules:

- `cascade` is an attribute of relationship mapping annotations such as `@OneToOne`, `@OneToMany`, `@ManyToOne`, and `@ManyToMany`.
- Its value is one or more members of the `jakarta.persistence.CascadeType` enum.
- **No cascade by default**: if omitted, operations are not automatically propagated in any direction.
- `CascadeType.ALL` is the set of standard cascade operations, not a separate mechanism with special business meaning.
- `orphanRemoval` is a different attribute, available only on appropriate relationships such as `@OneToOne` and `@OneToMany`; it **is not a value of CascadeType**.
- The placement on a specific field/property determines the **direction of propagation**.

### Values of `CascadeType`

| Value | Related EntityManager operation | General meaning |
|---|---|---|
| `PERSIST` | `persist(source)` | Propagates persist to related target entities. |
| `MERGE` | `merge(source)` | Propagates state merging to related target entities. |
| `REMOVE` | `remove(source)` | Propagates removal to target entities. |
| `REFRESH` | `refresh(source)` | Propagates refreshing state from the database. |
| `DETACH` | `detach(source)` | Propagates detachment from the persistence context. |
| `ALL` | Combination of the above | Includes all five types above. |

Read the table in the sense of **"when that operation occurs on the source."** For example, `CascadeType.REMOVE` on `Order.lines` does not mean deleting an individual line automatically deletes the order; that is the opposite direction.

## 3. Cascade is directional: where the annotation is placed decides source and target

Consider two entities:

```java
// On PurchaseOrder
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

```java
// On OrderLine
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

When calling:

```java
entityManager.persist(purchaseOrder);
```

`PERSIST` can propagate from `PurchaseOrder` to the `OrderLine` instances in `lines`.

But when calling:

```java
entityManager.persist(orderLine);
```

you cannot infer that persisting the line will persist a new order, because `@ManyToOne` on the line **does not have cascade PERSIST**.

Relationship direction:

```text
PurchaseOrder -- cascade PERSIST --> OrderLine
PurchaseOrder <--  @ManyToOne FK --- OrderLine
```

The cascade arrow and the database reference arrow do not necessarily point in the same direction.

### Cascade does not "automatically propagate both ways"

This is a common misconception: having both `@OneToMany` and `@ManyToOne` means cascade automatically works in both directions. That is not the case. Each annotation has its own cascade configuration.

If a bidirectional relationship has cascade on both sides, unwanted propagation paths can form; the provider has mechanisms to handle identity/graphs, but **that does not make indiscriminate bidirectional cascade configuration business-correct**.

When choosing cascade, always answer: **"From which entity, which operation, to which entity?"**

## 4. Running example: an order owning its order lines

A `PurchaseOrder` has many `OrderLine` instances. In this business domain, assume:

- An `OrderLine` has no independent meaning when it no longer belongs to an order.
- Creating a new order usually creates its lines as well.
- Deleting an order under allowed policies also deletes its lines.
- Only the order is allowed to add/remove lines.
- Every line must belong to an order.
- `Product` is a shared entity and **must not** be deleted when a line is deleted.

This kind of relationship is close to **aggregate ownership**. Cascade can help reflect the lifecycle dependency of lines on the order.

### Reference schema

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_lines_quantity
        CHECK (quantity > 0)
);
```

In this schema, the FK `order_lines.order_id` resides on the line table. Therefore, the **owning side of the association** is typically the `OrderLine.order` field on the `@ManyToOne` side.

### PurchaseOrder entity

```java
import jakarta.persistence.*;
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
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Order code required");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException(
                "Line already belongs to another order");
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        Objects.requireNonNull(line);
        if (lines.remove(line)) {
            line.attachTo(null);
        }
    }
}
```

### OrderLine entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        this.sku = sku;
        changeQuantity(quantity);
    }

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }

    void attachTo(PurchaseOrder order) {
        this.order = order;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        this.quantity = newQuantity;
    }
}
```

The design assumes that a line **cannot be moved from one order to another** once persistent and is deleted if it leaves the order. Therefore, `orphanRemoval = true` makes sense. If the business allows moving saved lines between orders, a different lifecycle design is needed rather than arbitrarily removing and re-adding them.

`CascadeType.ALL` in the example is used to illustrate an aggregate that genuinely owns the lifecycle. In another application, choosing only `PERSIST` and `MERGE` or specific types can be easier to control.

## 5. `CascadeType.PERSIST`: creating an entire aggregate in one operation

When Order is new and lines are also new:

```java
@Transactional
public void createOrder(EntityManager em) {
    PurchaseOrder order = new PurchaseOrder("PO-2026-001");

    order.addLine(new OrderLine("SKU-A", 2));
    order.addLine(new OrderLine("SKU-B", 1));

    em.persist(order);
}
```

Because `PurchaseOrder.lines` has `CascadeType.PERSIST` (included in ALL), JPA propagates persist to the new lines currently in the collection.

On flush, the provider may generate equivalent SQL:

```sql
INSERT INTO purchase_orders (order_code)
VALUES ('PO-2026-001');

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (:new_order_id, 'SKU-A', 2);

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (:new_order_id, 'SKU-B', 1);
```

This is illustrative SQL; bind syntax, ordering, and timing of INSERTs depend on the provider, batching, and ID generation strategy.

**Cascade PERSIST solves the problem of needing to call persist on new child entities.** It does not automatically fix inconsistent Java references: lines still need `line.order = order` on the owning side so the FK is correct.

### Without cascade PERSIST

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

then:

```java
em.persist(order);
```

does not instruct JPA to automatically persist all new lines. The application must persist the lines according to their state/lifecycle, for example:

```java
em.persist(order);

for (OrderLine line : order.getLines()) {
    em.persist(line);
}
```

You still must synchronize `line.order`, and the target object needs to exist validly for the FK to be written successfully.

### PERSIST does not mean "having an object in the graph saves everything automatically"

Cascade only follows **associations declared with the corresponding cascade**. If Order contains `Product` via a reference through OrderLine, but `OrderLine.product` does not configure cascade, the shared Product is not persisted just because Order is persisted.

This is the desired behavior: when selling an existing product, the system needs to save the order line, **not recreate Product**.

## 6. `CascadeType.PERSIST` when the target entity already exists

A common configuration mistake is enabling PERSIST on `@ManyToOne` pointing to a shared entity:

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Customer customer;
```

When persisting a new Order, the provider may try to propagate persist to Customer. However, Customer has usually already been created and has its own lifecycle; attempting to persist a detached Customer can cause `EntityExistsException` or a provider/flush exception.

The standard approach:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

When creating an Order:

```java
Customer customer = em.find(Customer.class, customerId);

if (customer == null) {
    throw new IllegalArgumentException("Customer not found");
}

PurchaseOrder order = new PurchaseOrder(/* ... */, customer);
em.persist(order);
```

In this example, the Order constructor is assumed to accept an appropriate Customer; the full model above only has OrderLine. This illustrates the principle for another Order variant that has a Customer field.

If you only need to assign the FK by ID, you can consider `em.getReference(Customer.class, customerId)`, keeping in mind that this API **does not verify that Customer exists**; database foreign keys are still needed for protection.

**Do not use cascade to avoid properly distinguishing which entities are new and which already exist.**

## 7. `CascadeType.MERGE`: synchronizing detached graph state

An entity may have been managed and then become **detached** after the persistence context closes or `detach`/`clear` is called. Changes on a detached entity are not automatically synchronized to the database.

JPA provides:

```java
PurchaseOrder managedOrder = em.merge(detachedOrder);
```

With `CascadeType.MERGE` on `PurchaseOrder.lines`, the merge operation can propagate to the lines participating in the relationship. The provider copies appropriate state from the detached source to the managed representation.

### Merge returns the managed instance

```java
PurchaseOrder managed = em.merge(detached);

System.out.println(em.contains(managed));  // true in an open context
System.out.println(em.contains(detached)); // Usually false if the source is truly detached
```

**Merge does not turn the detached source object itself into a managed one.** If you need to make further modifications after merging, you must use the returned instance.

For example:

```java
PurchaseOrder managed = em.merge(detachedOrder);

managed.addLine(new OrderLine("SKU-C", 3));
// Continue operating on managed, not on detachedOrder.
```

### Do not enable MERGE on every branch of the graph

When OrderLine has a relation to a shared `Product`, if `Product` also has cascade MERGE from OrderLine, a stale Product snapshot from the detached graph could be copied into a managed Product and accidentally overwrite its current name, price, or status.

Example to avoid when Product does not belong to OrderLine's lifecycle:

```java
@ManyToOne(cascade = CascadeType.MERGE)
@JoinColumn(name = "product_id")
private Product product;
```

Not every relation needs cascade MERGE. For shared entities, it is usually better to resolve the Product ID or obtain a managed reference and **only update Product in a dedicated use case**.

### Merging a collection is not a smart PATCH

If a detached order only has one line sent by an HTTP request, the provider does not know whether the application wants to "edit just one line" or "replace the entire collection leaving only one line." With `orphanRemoval`, merging an incomplete graph can cause unintended data deletion.

When an API only edits the quantity of a single line, a clearer approach is:

```java
@Transactional
public void changeQuantity(
        EntityManager em, Long lineId, int quantity) {

    OrderLine line = em.find(OrderLine.class, lineId);

    if (line == null) {
        throw new IllegalArgumentException("Line not found");
    }

    line.changeQuantity(quantity);
}
```

For multi-tenant applications or where ownership checks are needed, you must also verify that the line belongs to the authorized order/user. Do not treat merging a detached graph as an automatic way to handle authorization, partial updates, or conflicts.

## 8. `CascadeType.REMOVE`: deleting related entities when deleting the source

If Order completely owns its lines:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
```

then:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

em.remove(order);
```

can result in a remove operation on the OrderLine instances, synchronizing the appropriate DELETE statements within the transaction.

Illustrative SQL:

```sql
DELETE FROM order_lines WHERE order_id = :order_id;
DELETE FROM purchase_orders WHERE id = :order_id;
```

How the provider executes this may not be the exact two statements illustrated: it may DELETE each line individually, use batching, or use another mechanism. But in terms of referential integrity, if the FK does not allow the parent to be deleted while children remain, the children must be handled first or the database must have an appropriate delete policy.

**`CascadeType.REMOVE` only refers to deleting related entities when deleting the source.** It does not mean removing an element from the collection will automatically delete that entity while the parent still exists.

### When is REMOVE wrong?

Example:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
@JoinColumn(name = "customer_id")
private Customer customer;
```

If you delete an Order, the REMOVE operation can propagate to Customer. In reality, a Customer can own many Orders, and deleting a Customer because a single order was deleted is both wrong for the domain and likely to be blocked by FKs from other orders.

Be especially careful with:

- `@ManyToOne` pointing to Customer, Department, Category, Product, or User.
- `@ManyToMany` pointing to Tag, Course, Role, or shared objects.
- Entities with independent history/audit/legal retention.

Following portable JPA usage, cascade REMOVE should be limited to relationships expressing **lifecycle ownership**, typically appropriate `@OneToOne` or `@OneToMany` mappings. Do not use REMOVE indiscriminately on shared associations.

## 9. `orphanRemoval` is different from `CascadeType.REMOVE`

This is a very important part of the chapter.

Both can lead to deleting a child entity, but **the trigger signal is not the same**.

### Cascade REMOVE

The source is deleted:

```java
em.remove(order);
```

If `Order.lines` has cascade REMOVE, JPA propagates the remove operation down to the lines.

### Orphan removal

The owner still exists, but a child is removed from the owning relationship:

```java
order.removeLine(line);
```

With mapping:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

a line removed from the relationship can become an **orphan** and be deleted by JPA when synchronizing according to lifecycle rules.

| Scenario | `cascade = REMOVE` | `orphanRemoval = true` |
|---|---|---|
| Deleting parent via `em.remove(parent)` | Propagates deletion to child | JPA also has semantics to remove targets when source is removed; does not necessarily require declaring REMOVE separately |
| Removing a child from collection while parent remains alive | **Not sufficient** to delete child automatically | Can delete the child removed from the relationship |
| Moving child to another parent | Not automatically governed | Risks treating the child as an orphan; unsuitable if child is allowed to switch owners |
| Many-to-one reference to a shared entity | Usually inappropriate | Must not be used on `@ManyToOne` |
| Purpose | Propagates a remove operation from source | Enforces component semantics where child must not exist independently of owner |

According to JPA, on relationships with `orphanRemoval = true`, when removing the owner, eligible targets are also processed for removal according to orphan removal semantics; you do not need to declare `cascade = REMOVE` solely to delete targets in that situation.

### Do not confuse "unlinking" with "deleting an entity"

If an `OrderLine` can be transferred to another Order, setting `line.order = null` in an intermediate step should not automatically decide to permanently delete the row. In that case, `orphanRemoval = true` usually does not match the business lifecycle.

If orphan removal is enabled, add/remove helpers must be designed with a clear policy. Do not remove a managed child from one owner, assign it to another owner, and assume the provider will "cancel the scheduled orphan deletion" in a portable way.

## 10. Notes on new children, orphans, and flush timing

Some people reason:

> "Because orphanRemoval is enabled, adding a new child and then removing it before flush will certainly cause the provider to DELETE the child's row."

That is incorrect. A new unsaved entity may not yet have a database row to DELETE; orphan removal semantics for new, detached, or removed targets have limits under JPA. The provider needs to properly determine the lifecycle and what has already been persisted.

Example:

```java
OrderLine line = new OrderLine("SKU-TEMP", 1);

order.addLine(line);
order.removeLine(line);

// Do not assume there will be a corresponding INSERT followed by DELETE.
```

Do not treat SQL logs as a business contract of "every add is an INSERT, every remove is a DELETE." JPA operates based on the current state of the persistence context, cascaded operations, and flush timing.

More importantly, for a line already persisted in the database and properly managed in the owner collection, removing it from a relation with orphan removal is a real data deletion decision. Do not treat it as a harmless temporary UI manipulation.

## 11. `CascadeType.REFRESH`: propagating state refresh to related entities

`EntityManager.refresh(entity)` instructs JPA to reload state from the database for a managed entity, according to provider and mapping semantics.

If the relationship has `CascadeType.REFRESH`:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REFRESH
)
private List<OrderLine> lines = new ArrayList<>();
```

then:

```java
em.refresh(order);
```

can propagate refresh to the related lines, bringing their state back to the corresponding data from the database.

### Why must REFRESH be used cautiously?

Suppose inside a transaction:

```java
OrderLine line = em.find(OrderLine.class, lineId);
line.changeQuantity(9);

// If refresh is applied to line,
// unflushed changes may be overwritten by database state.
em.refresh(line);
```

`refresh` is not a command to "automatically figure out how to merge current state with the database." It can **overwrite unsynchronized changes**. When refresh cascades across a large graph, the reset scope can be broader than the developer anticipates.

Use cascade REFRESH only when related entities **truly need to be refreshed together with the source** and the consequences for unsaved changes are well understood.

### Refresh does not fix transaction errors

If a previous flush failed due to FK/UNIQUE, you should not use:

```java
em.refresh(order);
```

hoping to recover the transaction. A failed transaction/persistence context may have to be rolled back and discarded; refresh does not repair the aborted state of a database transaction.

## 12. `CascadeType.DETACH`: detaching a graph from the persistence context

`EntityManager.detach(entity)` removes a managed entity from the persistence context. After detaching, modifying fields on that object does not automatically cause JPA to issue an UPDATE in the old context.

If the relationship has `CascadeType.DETACH`:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.DETACH
)
private List<OrderLine> lines = new ArrayList<>();
```

then:

```java
em.detach(order);
```

can propagate detach to the related child entities according to cascade rules.

### Distinguishing detach and delete

- `detach`: stops managing the object in the persistence context; **not intended to delete database rows**.
- `remove`: marks the entity for deletion on flush/commit.
- `clear`: detaches all managed entities from the context.
- `close`: closes an application-managed EntityManager, and objects may no longer be managed in that context.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

em.detach(order);

// Once detached, changes on order do not automatically flush as a managed entity.
```

When a graph has unloaded lazy relations, detached objects may not be able to access lazy data after the context closes. Cascade DETACH is not a way to ensure "the entire graph is loaded" before leaving the context.

### Use DETACH selectively

There is no need to put `CascadeType.DETACH` on every association. If an Order references a shared Customer in the same persistence context, cascading detach to Customer could alter the management state of a Customer currently being processed in another business operation within the same unit of work.

## 13. What is `CascadeType.ALL` and when should it be used?

`CascadeType.ALL` is semantically equivalent to:

```java
cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE,
    CascadeType.REMOVE,
    CascadeType.REFRESH,
    CascadeType.DETACH
}
```

It **does not** include `orphanRemoval`, because orphan removal is an independent attribute.

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

is a common configuration when an aggregate root genuinely manages its child entities completely.

However:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

is usually a dangerous choice. When Order is removed, cascade REMOVE may try to delete Customer, even though Customer belongs to many Orders and has its own lifecycle.

### Choosing specific types or ALL?

| Relationship | Configurations to consider | Explanation |
|---|---|---|
| Order → OrderLine wholly owned by Order | `ALL` + `orphanRemoval = true` | Aggregate root controls child lifecycle |
| Project → Task where Task has independent lifecycle/movement | `PERSIST, MERGE` or no cascade | Do not auto-REMOVE if Task is transferred/kept independently |
| OrderLine → shared Product | No cascade | Saving or deleting a line must not modify/delete Product |
| Employee → shared Department | No cascade | Department is independent of individual Employees |
| User → Profile dependent on User lifecycle | Possibly `PERSIST, MERGE, REMOVE` or `ALL` | Depends on whether Profile is deleted/refreshed/detached with User |
| Student ↔ Course many-to-many | Usually no cascade REMOVE | Course exists independently and is shared by many Students |
| Order → Attachment with separate ownership | Only the operations genuinely desired | Evaluate audit, storage, retention, and owner transfer |

**The best choice is usually not the fewest annotations, but the configuration that accurately describes lifecycle ownership.**

## 14. Cascade differs from owning side and foreign key write responsibility

A bidirectional relationship:

```java
// Parent
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

```java
// Child
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

demonstrates two independent concepts:

| Question | What determines it? |
|---|---|
| Does persisting parent persist new children? | `cascade = PERSIST` on `Parent.lines` |
| Where does the `order_lines.order_id` column get its value? | Owning side `OrderLine.order` |
| Can parent access the list of children? | `Parent.lines` |
| Does removing a child from the list delete the row? | Orphan removal/lifecycle operations and owning side, not PERSIST |
| When deleting parent, are children removed? | Cascade REMOVE or orphan-removal semantics, plus database rules |

You cannot write:

```java
order.getLines().add(newLine);
em.persist(order);
```

and expect the foreign key to be right if `newLine.order` is still null and the mapping uses `mappedBy`. Cascade persist can persist the new line, but **it does not automatically fix an inconsistent object graph**.

Correct helper:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.attachTo(this);
}
```

In a real domain, add null checks, duplicate checks, previous-owner checks, and invariants.

### No cascade does not mean FK cannot be written

If a child is already managed, simply changing `child.order` to another managed Order can cause the provider to update the FK on flush, **even without cascade**. Cascade controls lifecycle operations; dirty checking and relationship mapping govern SQL UPDATEs for a managed child.

## 15. Cascade does not automatically synchronize both sides of a Java relationship

Suppose:

```java
order.getLines().add(line);
```

then `line.getOrder()` may still be null. Conversely:

```java
line.attachTo(order);
```

may make `line.order` right while `order.lines` in memory does not yet contain `line`.

Cascade PERSIST/MERGE/REMOVE is not a mechanism for automatically setting the corresponding Java references on both sides. The application should provide controlled APIs:

```java
public void addLine(OrderLine line) {
    Objects.requireNonNull(line);

    if (!lines.contains(line)) {
        lines.add(line);
    }
    line.attachTo(this);
}
```

If using a `Set`, `equals/hashCode` must be designed appropriately for JPA entities and generated IDs. If using a `List` with business ordering, ordering must be explicitly managed.

Avoid letting external code mutate the collection arbitrarily and bypass helpers:

```java
order.getLines().clear();
```

With `orphanRemoval = true`, `clear()` can express the decision to delete many children; with `mappedBy`, if the owning side is not updated, the object graph can become inconsistent.

## 16. Cascading in a multi-level graph

An aggregate can consist of:

```text
PurchaseOrder
  ├── OrderLine
  │     ├── LineAdjustment
  │     └── TaxDetail
  └── OrderAddress
```

If both the association from Order to Line and from Line to LineAdjustment have cascade PERSIST:

```java
// PurchaseOrder
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

```java
// OrderLine
@OneToMany(mappedBy = "line", cascade = CascadeType.PERSIST)
private List<LineAdjustment> adjustments;
```

then persisting Order can propagate:

```text
persist(Order)
    -> persist(Line)
         -> persist(LineAdjustment)
```

If an edge lacks the corresponding cascade, propagation does not automatically cross that edge.

A diagram:

```mermaid
flowchart LR
    A[Order] -->|PERSIST| B[OrderLine]
    B -->|PERSIST| C[LineAdjustment]
    A -.->|No cascade| D[Customer]
    B -.->|No cascade| E[Product]
```

Thus, **Customer and Product are not persisted merely because they are referenced**. This is an important aggregate boundary.

### Bidirectional reference cycles

A graph can have:

```text
Order -> lines -> Line.order -> Order
```

The JPA provider has mechanisms to recognize entity identity and handle graphs during cascade. Still, designs should avoid declaring cascade ALL in both parent→child and child→parent directions without a business reason. Bidirectional cascade expands the scope of impact and the risk of unintended deletion/state copying.

## 17. `@OneToOne`: cascade can be appropriate for a dependent component

Suppose `UserAccount` and `UserProfile` have a one-to-one relationship. Every Profile only makes sense when attached to an Account, and its lifecycle is managed alongside Account.

```java
@Entity
public class UserAccount {

    @Id
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        },
        orphanRemoval = true
    )
    private UserProfile profile;

    public void assignProfile(UserProfile profile) {
        this.profile = profile;
        if (profile != null) {
            profile.attachTo(this);
        }
    }
}
```

```java
@Entity
public class UserProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private UserAccount account;

    void attachTo(UserAccount account) {
        this.account = account;
    }
}
```

The illustrative code omits JPA constructors, imports, and the policy for replacing an old profile. If an existing profile must be replaced, the helper needs to clarify whether the old profile is orphaned/deleted or retained, synchronize both sides, and account for the unique constraint.

In this mapping:

- Cascade from Account to Profile expresses lifecycle ownership.
- The FK owning side can be `UserProfile.account` because it has `@JoinColumn`.
- Even though Account is the **inverse side**, cascade can still be declared on `Account.profile`.
- `orphanRemoval = true` causes detaching Profile from Account to delete Profile.
- `unique = true` in the schema helps enforce one-to-one cardinality on the FK side.

Distinguish "Account owns Profile's lifecycle" from "Account owns the foreign key." The two do not necessarily coincide.

## 18. `@ManyToOne`: avoid propagating deletion to a shared parent

Model:

```text
Employee 1 ---\
Employee 2 ----> Department
Employee 3 ---/
```

Each Employee has:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

Configuring:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Department department;
```

introduces potential issues:

1. Persisting an Employee may attempt to persist an already existing Department.
2. Merging an Employee may update Department state from a detached graph.
3. Removing an Employee may attempt to remove the shared Department.
4. Refreshing or detaching an Employee may propagate to Department, affecting other processing in the same context.
5. FK errors or managed/detached state issues can be hard to diagnose because the operation's scope exceeds the use case.

For relationships where **many children reference a shared parent**, defaulting to no cascade is usually the safer policy.

### An exception requiring careful thought

Occasionally a child is genuinely responsible for creating a new parent, though that is not the common shared-parent pattern. If cascade PERSIST from child to parent is needed, you must prove the parent's lifecycle depends on the child and evaluate the impact when multiple children reference it. Do not enable cascade just to write fewer `persist` calls.

## 19. `@ManyToMany`: cascade REMOVE can accidentally delete shared data

Example of students and courses:

```java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();
}
```

A Course can be enrolled in by many Students. When a Student unenrolls from a Course, the business logic needs to **delete a link row in `student_courses`**, not delete Course.

Avoid:

```java
@ManyToMany(cascade = CascadeType.REMOVE)
private Set<Course> courses;
```

because removing a Student can propagate to the shared Course. JPA does not recommend/guarantee portability for cascade REMOVE outside appropriate lifecycle-owning one-to-one/one-to-many relationships.

### Removing a many-to-many link

```java
student.getCourses().remove(course);
```

if `Student.courses` is the owning side and the transaction/mapping are right, JPA can delete the row in the join table. Cascade REMOVE is not needed to delete the Course entity, because Course must continue to exist for other students.

### Should PERSIST be cascaded on many-to-many?

Possibly in specialized models, but usually not for shared existing entities like Course, Role, or Tag. Attempting to persist detached targets via cascade PERSIST can cause lifecycle errors. When only linking to existing targets, fetching a managed entity/reference is clearer.

## 20. Cascade and `@ElementCollection`

An entity can own a collection of **values**, rather than an association to separate entities:

```java
@ElementCollection
@CollectionTable(
    name = "product_labels",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "label")
private Set<String> labels = new HashSet<>();
```

With `@ElementCollection`, individual elements such as `String` or `@Embeddable` **are not entities with independent IDs/lifecycles**. They belong to the owner.

When persisting Product, JPA manages writing the corresponding collection values. When removing Product, the value rows belonging to the collection are also handled according to collection semantics. `CascadeType.PERSIST` or `REMOVE` from Product to each `String` is not needed, because String is not an entity.

### Comparison

| Aspect | `@OneToMany<OrderLine>` | `@ElementCollection<String>` |
|---|---|---|
| Elements | Separate entities | Basic/embeddable values |
| Has own entity ID? | Yes | No |
| Can call `em.persist(line)`? | Yes if valid new entity | Not applicable to String |
| Configure lifecycle cascade? | Yes, per association | Do not use cascade enum for value elements |
| Removing an element | Depends on owning side and orphan removal | Mutating values belonging to owner |
| When owner is deleted | Needs cascade REMOVE/orphan semantics or appropriate rules | Collection values follow owner lifecycle |
| Risk of deleting shared target | Yes with misconfigured association | No shared target entity |

This distinction helps avoid blindly applying a `CascadeType.ALL` policy to every collection.

## 21. A `Map` containing entities also cascades by relationship

JPA allows mapping Map-based collections:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
@MapKey(name = "lineCode")
private Map<String, OrderLine> linesByCode = new HashMap<>();
```

The example assumes OrderLine has a stable `lineCode` property. Cascade on `@OneToMany` applies to the **entity values** of the association; it does not turn the String key into an entity.

Note the distinctions:

- `CascadeType.PERSIST` relates to persisting new OrderLine values.
- `Map.remove(key)` with orphan removal can cause the line to be deleted.
- Changing `lineCode` on an entity already inside the map does not mean the Java Map automatically updates its key.
- If the key is mapped from an entity property via `@MapKey`, keys must be kept consistent via domain methods.
- Replacing the entire Map instance on a managed entity can cause issues with ORM wrappers/snapshots, especially when orphan removal is enabled.

Cascade does not automatically fix mutable keys, does not guarantee Map ordering, and does not replace collection management API design.

## 22. Cascade is independent of `FetchType.LAZY` and `EAGER`

These are two independent settings:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    fetch = FetchType.LAZY
)
private List<OrderLine> lines = new ArrayList<>();
```

- `cascade = PERSIST`: when persisting Order, handle persist propagation across the relationship.
- `fetch = LAZY`: hints to defer loading the collection until needed, subject to provider capability.

A LAZY collection does not mean "cascade won't run" simply because it has not been loaded yet. The provider applies lifecycle rules to the association; whether data needs to be loaded to perform each operation depends on the operation, mapping, and provider.

Conversely:

```java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

**does not mean** persisting Order will automatically persist new lines: EAGER governs data loading, not cascade.

### N+1 and cascade

N+1 SELECTs occur when a fetch/query strategy causes multiple relations to be loaded repeatedly. It is not solved merely by `cascade = ALL`. Use fetch joins, entity graphs, projections, or batching appropriately when the use case needs them.

Broad cascades can also cause merge/remove operations to touch more entities; they are not a query optimization mechanism.

## 23. Cascade does not replace database constraints

The annotations:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

do not automatically guarantee the schema has:

```sql
order_lines.order_id BIGINT NOT NULL
FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
```

Keep these distinct:

| Mechanism | Role |
|---|---|
| `cascade` | Propagates entity lifecycle operations across an association |
| `optional = false` | Describes a mandatory relationship in JPA |
| `@JoinColumn(nullable = false)` | Describes join column nullability in mapping |
| `NOT NULL` | Database forbids NULL values in the column |
| `FOREIGN KEY` | Database verifies a valid reference |
| `ON DELETE CASCADE` | Database automatically deletes referencing rows when parent is deleted |
| `orphanRemoval = true` | JPA deletes target entity when removed from an appropriate owning relationship |

If `OrderLine.order` is null while column `order_id` is `NOT NULL`, cascade PERSIST may bring the line to the INSERT step, and the database will reject it due to a null FK. Cascade does not fix a broken link automatically.

If `OrderLine.order` points to a non-existent ID, `NOT NULL` still passes, but `FOREIGN KEY` can reject it when SQL executes.

## 24. JPA cascade REMOVE differs from SQL `ON DELETE CASCADE`

Both approaches can produce similar deletion results in the database, but **the execution paths differ**.

### JPA cascade REMOVE

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

After `em.remove(order)`, JPA propagates remove to the related child entities. Applicable JPA callbacks/lifecycle rules can run; the provider may need to access child state or execute multiple SQL statements.

### Database ON DELETE CASCADE

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

When the database executes `DELETE` on the parent, it automatically deletes child rows according to the FK action. JPA may not directly run lifecycle remove on each child inside the persistence context.

| Aspect | JPA cascade REMOVE | SQL `ON DELETE CASCADE` |
|---|---|---|
| Where defined | Entity mapping | Database constraint |
| Actor | JPA provider | Database |
| Effect | Entity lifecycle operations | Deletes referencing rows |
| Entity callbacks | Can apply per JPA lifecycle | Database does not run JPA entity callbacks |
| SQL | May involve multiple DELETEs/selects/batches | Database handles dependents from parent DELETE |
| Persistence context | Provider knows entities being removed via JPA | Context may not immediately reflect DB-initiated deletions |
| Writes outside JPA | Does not apply | Still applies to other SQL |

Do not choose a configuration solely by SQL statement count. Consider domain lifecycle, audit callbacks, caching, history, and all data write paths.

If using JPA cascade REMOVE and DB `ON DELETE CASCADE` simultaneously, understand that the provider may process children first, leaving nothing for the DB cascade to do. Do not expect "two equivalent deletions" to yield extra benefit. Also, bulk JPQL DELETE bypasses entity cascade/lifecycle according to its own rules.

## 25. `orphanRemoval` differs from `ON DELETE SET NULL`

If a child is allowed to leave its parent while continuing to live independently, the database may allow a nullable FK:

```sql
order_id BIGINT NULL
FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
ON DELETE SET NULL
```

When deleting the parent via SQL, the child still exists without the relationship. This is a **completely different** policy from orphan removal, which deletes a child that no longer belongs to its owner.

For an OrderLine that truly has no meaning without an Order:

- `order_id NOT NULL` is usually appropriate;
- orphan removal may be appropriate when removing a line;
- cascade REMOVE may be appropriate when deleting the order;
- `ON DELETE SET NULL` usually conflicts with the invariant.

For an Employee that can transfer Departments:

- Changing `employee.department` is assigning a new FK;
- Employee should not be deleted merely for leaving an old Department;
- `orphanRemoval` from Department to Employee is usually inappropriate;
- `ON DELETE SET NULL` is only appropriate if the schema/domain allows an Employee without a Department.

## 26. Cascade timing and SQL emission

When calling:

```java
em.persist(order);
```

the provider can propagate PERSIST to lines according to lifecycle rules; however, SQL statements may execute at various times:

- immediately on persist due to an ID generation strategy such as IDENTITY;
- on explicit `em.flush()`;
- before a query if flush mode and the query require it;
- on transaction commit;
- at other synchronization points needed by the provider.

Diagram:

```mermaid
sequenceDiagram
    participant App as Service
    participant PC as Persistence Context
    participant DB as Database
    App->>PC: em.persist(order)
    Note over PC: Cascade PERSIST to eligible OrderLines
    App->>PC: flush or transaction reaches commit
    PC->>DB: INSERT Order + OrderLine per mapping
    DB->>DB: Check NOT NULL and FOREIGN KEY
    alt Valid SQL
        DB-->>PC: Accepted in transaction
        App->>DB: commit
    else Constraint violation
        DB-->>PC: error
        App->>DB: rollback
    end
```

**Configuring cascade does not mean a separate independent transaction for each entity.** In a standard flow, cascaded operations participate in the current transaction; if one SQL statement in the graph fails, the transaction can roll back all changes.

### Do not use cascade to "rescue" FK errors after flush

If a flush fails because a relationship is invalid, do not catch the exception and try enabling/changing cascade within the same persistence context to continue. The transaction/database may already be marked as failed. The right approach is to roll back, fix the mapping/data/logic, and start a new valid unit of work.

## 27. Cascade and transactions: one business operation, one clear boundary

Suppose creating an order with three lines is an "all or nothing" operation:

```java
@Transactional
public Long createOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(command.orderCode());

    for (CreateLineCommand line : command.lines()) {
        order.addLine(
            new OrderLine(line.sku(), line.quantity())
        );
    }

    em.persist(order); // Cascade PERSIST to lines.
    return order.getId();
}
```

The DTOs `CreateOrderCommand` and `CreateLineCommand` are assumed to be defined separately; the example focuses on grouping operations.

If one line violates `CHECK(quantity > 0)` or `NOT NULL`, flush/commit can fail and the entire transaction rolls back.

A case where the application wants to save the order while skipping a few invalid lines is **a different business policy**, requiring tailored validation and transaction design. You cannot use cascade to turn an atomic transaction into "keep whichever parts succeed."

### Cascade is not a distributed transaction

If Order has an attachment stored in object storage or a payment at a payment gateway, JPA cascade **does not propagate** atomically to systems outside the database. Use outbox, idempotency, compensation, or an appropriate transaction strategy. Do not treat `CascadeType.ALL` as a safety guarantee for side effects outside the ORM.

## 28. Bidirectional relationships: should cascade be placed on both sides?

Example:

```java
// Parent
@OneToMany(mappedBy = "parent", cascade = CascadeType.ALL)
private List<Child> children;
```

```java
// Child
@ManyToOne(cascade = CascadeType.ALL)
private Parent parent;
```

Although the provider can handle cyclic graph references in many cases, this design is dangerous:

- Removing a Child can cascade up to Parent.
- Removing Parent can cascade down to all Children.
- Merging Child can propagate to the entire Parent and other branches.
- Persistence scope expands beyond the use case.
- Side effects easily hit data outside the current operation's authority.

When Parent owns the lifecycle of Children, cascade is usually declared **Parent → Children**, leaving `Child.parent` without cascade. The FK owning side remains on Child, so helpers must update that field properly.

### A visual rule of thumb

```text
Aggregate root
   |
   +-- cascade down to components belonging to root lifecycle
   |
   +-- references to shared entities: usually NO cascade
```

Do not decide cascade merely because "the relationship is bidirectional"; decide by **lifecycle ownership boundaries**.

## 29. Does cascade actually reduce the number of SQL statements?

One reason developers enable cascade is to write less code:

```java
em.persist(order);
```

instead of:

```java
em.persist(order);
for (OrderLine line : order.getLines()) {
    em.persist(line);
}
```

This reduces application calls, but **it does not reduce the SQL count to a single statement**. The database still must save the parent and each child row according to the schema.

The true nature of its effect:

- Cascade lets the provider coordinate entities participating in the lifecycle.
- It can support object graph consistency.
- It does not inherently reduce the number of rows to insert/update/delete.
- It can generate extra lookups and SQL when graphs are very large.
- It can work with batching if the provider/ID strategy supports it.
- Broad MERGE/REFRESH/REMOVE cascades can expand operation scope beyond expectations.

For real optimization, inspect query plans, batching, lazy relations, entity counts, and transactions; do not treat ALL as a "performance switch."

## 30. Cascade and managed entities: no need to merge just to update fields

For an entity that is already managed:

```java
OrderLine line = em.find(OrderLine.class, lineId);
line.changeQuantity(5);
```

JPA dirty checking can generate the UPDATE on flush. `CascadeType.MERGE` is not needed to update a managed child being modified directly.

Similarly, when the parent is managed and you add a new child:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.addLine(new OrderLine("SKU-NEW", 1));
```

if the mapping uses an appropriate PERSIST cascade, the provider can handle persisting the child during flush/lifecycle per JPA rules. However, to express intent clearly in code and avoid relying on lifecycle/provider subtleties, the application can also explicitly call `em.persist(newLine)` after setting the owning side if cascade is not chosen.

Do not assume:

> "With a managed parent, any new child is automatically persisted even without cascade."

There must be a valid persistence path for the child: appropriate cascade or explicit persist.

## 31. Merging a large graph and the risk of stale detached data

Suppose Product is referenced by many OrderLines, and Customer is referenced by many Orders. A detached Order graph might contain:

```text
Detached Order
  ├── Customer (stale snapshot)
  ├── OrderLine A
  │     └── Product (stale snapshot)
  └── OrderLine B
        └── Product (stale snapshot)
```

If cascade MERGE is configured on every edge, merging Order can affect Customer and Product, even if the use case only meant to edit a line's quantity.

The risks:

1. Newer Category/Product/Customer state in the database gets overwritten by an old snapshot.
2. Detached objects with the same ID appear multiple times carrying different states.
3. Merge traverses multiple branches, triggering unwanted SELECTs or UPDATEs.
4. Incomplete detached collections can affect orphan removal.
5. A field that is null due to incomplete deserialization can unintentionally become persistently null.

For HTTP PATCH, it is usually better to:

```java
@Transactional
public void changeLineQuantity(Long lineId, int quantity) {
    OrderLine managed = em.find(OrderLine.class, lineId);

    if (managed == null) {
        throw new IllegalArgumentException("Line not found");
    }

    managed.changeQuantity(quantity);
}
```

and check appropriate permissions/ownership/version, rather than merging the entire detached object graph from the request.

Cascade MERGE is useful when the application **genuinely wants to synchronize an entire controlled detached aggregate**. It is not an automatic partial update mechanism.

## 32. Collections: `List`, `Set`, and `Map` do not change the meaning of cascade

JPA can map:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines = new ArrayList<>();
```

or:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private Set<OrderLine> lines = new HashSet<>();
```

or:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
@MapKey(name = "lineCode")
private Map<String, OrderLine> lines = new HashMap<>();
```

In all three, cascade belongs to the **relationship**, not to the Java data structure type itself. However, the collection type affects how the provider manages elements:

- With `Set`, unstable `equals/hashCode` can cause `remove`/`contains` to behave incorrectly.
- With ordered `List`, consider `@OrderColumn`, `@OrderBy`, or sorting rules.
- With `Map`, know whether the key property is immutable or mutable.
- With managed collections, replacing the entire `List`/`Set`/`Map` object with a new instance can lose the wrapper/snapshot tracked by the provider; this is especially sensitive when `orphanRemoval = true`.

Do not expose a public setter for the entire collection indiscriminately:

```java
public void setLines(List<OrderLine> incoming) {
    this.lines = incoming; // Risky with managed collections.
}
```

Build domain APIs like `addLine`, `removeLine`, `changeQuantity`, or reconcile by ID if the business contract is genuinely replacement.

## 33. Cascades and lifecycle callbacks

JPA provides callbacks such as:

```java
@PrePersist
@PostPersist
@PreRemove
@PostRemove
@PreUpdate
@PostUpdate
```

If cascade PERSIST/REMOVE triggers a lifecycle operation on the target entity, eligible callbacks on that entity can run according to JPA/provider rules.

Example:

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @PreRemove
    void beforeRemove() {
        // Example: check/log per appropriate lifecycle rules.
    }
}
```

Be cautious:

- Callbacks are not safe places for non-rollbackable network side effects.
- Exact ordering among callbacks across multiple entities and SQL statements can depend on lifecycle/provider.
- Deleting via **bulk JPQL DELETE** does not run entity lifecycle/cascade like per-instance `em.remove()`.
- Deleting via SQL `ON DELETE CASCADE` in the database does not trigger Java entity `@PreRemove` like standard JPA REMOVE.

If the application needs critical auditing, design it so it does not implicitly rely on callbacks from a single deletion path; also consider transactions and outbox.

## 34. Do bulk JPQL DELETE/UPDATE statements trigger JPA cascade?

A statement:

```java
int affected = em.createQuery(
    "delete from PurchaseOrder o where o.status = :status"
)
.setParameter("status", OrderStatus.CANCELLED)
.executeUpdate();
```

is a **bulk JPQL delete**, distinct from:

```java
for (PurchaseOrder order : orders) {
    em.remove(order);
}
```

Under bulk JPQL operation rules, the provider does not need to load each entity and **does not apply JPA entity lifecycle/cascade like removing individual managed entities**. If the database has FKs blocking deletion, the bulk DELETE may fail unless children have been handled or the database has an appropriate ON DELETE action.

In addition, bulk updates/deletes can leave state in the current persistence context **out of sync** with the database. Plan flushing/clearing/refreshing and transactions appropriately.

Therefore, if your application relies on `CascadeType.REMOVE` and orphan removal to delete OrderLines, do not replace `em.remove(order)` with a bulk DELETE without evaluating the consequences. It can bypass the very semantics declared by the model.

## 35. `CascadeType.REFRESH` with data modified outside the application

Some systems have triggers/database processes that update child values, or another transaction modifies data. When managed state needs refreshing from the database:

```java
em.refresh(order);
```

With cascade REFRESH, refreshing can propagate to children across the association.

However, refresh does not solve all concurrent update issues:

- It can discard unflushed changes in the graph.
- It does not replace optimistic/pessimistic locking.
- It does not decide which data is "business-correct" when two sides update concurrently.
- It does not guarantee a consistent snapshot across multiple queries if isolation is inappropriate.
- It should not be called merely to "fix" a failed transaction.

Use it only when you truly need to re-read database state and accept that unsaved state changes may be discarded.

## 36. Cascade and optimistic locking

If `OrderLine` has:

```java
@Version
private Long version;
```

then line updates/removals can be governed by optimistic locking. Cascade MERGE or REMOVE does not bypass version checks by default. When a detached child is stale, merge/flush can throw an optimistic-lock exception.

One scenario:

1. Transaction A loads Order and its Lines, then detaches the graph.
2. Transaction B changes Line#5's quantity and commits, incrementing Line's version.
3. Transaction A merges the old graph containing Line#5's previous version.
4. The provider can detect stale state during merge, flush, or commit.

You must roll back and resolve the conflict, rather than blindly retrying with the old snapshot until it overwrites.

### Does the parent's version automatically increment?

Do not assume **every change in an inverse collection** increments the parent's `@Version` identically across all providers/mappings. Whether version increments when an association changes depends on relationship ownership, mapping type, and provider.

If the business requires locking the entire aggregate whenever any child changes, design the concurrency boundary explicitly: where the version lives, whether explicit locks are needed, who updates the aggregate root, and how to prevent lost updates.

## 37. Cascade, validation, and write-time constraints

Cascade brings related entities into the lifecycle operation, but does not prove their state is valid.

Example:

```java
PurchaseOrder order = new PurchaseOrder("PO-1");
order.addLine(new OrderLine("SKU-X", 0));
```

In this lesson's sample entity, the constructor already blocks `quantity <= 0` in Java. Without that guard, JPA Bean Validation can detect constraints like `@Min(1)` when validation is enabled, or the database can reject `CHECK(quantity > 0)` at flush time.

Defense layers:

| Layer | Example | Role |
|---|---|---|
| Domain method | `quantity > 0` | Enforces invariants via the entity API |
| Jakarta Validation | `@Min(1)` | Validates when validation is invoked/integrated |
| JPA metadata | `optional = false`, `nullable = false` | Describes mapping requirements |
| Database | `CHECK`, `NOT NULL`, `FOREIGN KEY` | Protects data from all write paths |
| Transaction | `@Transactional` | Defines commit/rollback unit |

If a child is cascade-PERSISTed and the database rejects an FK/UNIQUE/CHECK, the entire transaction can be rolled back. **Cascade is not a mechanism that selectively skips faulty children and commits the parent anyway.**

## 38. Cascade and SQL ordering

When persisting a multi-level aggregate, the provider needs to satisfy foreign key constraints. Thus it may need to:

1. Determine the parent's ID.
2. Persist children that have an FK to the parent.
3. Persist grandchildren using the child's key.
4. Flush SQL in an appropriate order/batch.

Developers should not assume that:

```java
em.persist(order);
```

always corresponds to a single INSERT order across providers. With `IDENTITY`, some INSERTs must run early to obtain generated IDs; with sequences, the provider may know IDs upfront and batch INSERTs.

**Cascade helps the provider manage lifecycle operations, not resolve an impossible circular FK model.**

Circular dependency example:

```text
employee.department_id NOT NULL -> department.id
department.manager_id NOT NULL  -> employee.id
```

When creating the first Department and first manager, both require the other entity to already exist. You may need an initialization workflow, temporarily nullable association, or deferrable constraints where the database supports them. Adding `CascadeType.ALL` alone will not make the FK cycle disappear.

## 39. Purpose-based cascade selection table

| Business goal | Cascade types commonly considered | Conditions |
|---|---|---|
| Create a new Order with new Lines | `PERSIST` | Lines belong to Order's lifecycle, helper sets FK properly |
| Synchronize a detached aggregate including child entities | `MERGE` | Graph is complete/controlled, reasonable version and scope |
| Delete Order and all its Lines | `REMOVE` or orphan-removal semantics | Lines should not outlive Order; deletion is permitted |
| Delete one Line from a living Order | `orphanRemoval = true` | Removing line means deleting line entity |
| Reload state of Order and its child components | `REFRESH` | Acceptable to lose corresponding unsaved changes |
| Stop managing Order and its child entities | `DETACH` | Context/lazy state effects understood |
| Manage full lifecycle of parent-dependent children | Possibly `ALL` + `orphanRemoval` | Clear aggregate boundary |
| Only assign FK to an existing Customer | **No cascade** | Customer is independent, use managed/reference |
| Remove Tag from Post without deleting Tag | **No cascade REMOVE** | Only modify link table |
| Allow Employee to transfer Department | Usually no cascade REMOVE/orphan | Employee is not deleted when changing Department |
| Create a single independent new entity | Direct `em.persist(entity)` | No cascade needed from another entity |
| Edit a managed entity currently tracked | Dirty checking, **no MERGE needed** | Proper transaction/context present |

No single configuration fits all entities. Start from ownership rules and pick the **minimal set of operations that need propagation**.

## 40. Example with Spring Data JPA

Spring Data JPA uses a repository such as:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {}
```

An order creation service:

```java
@Service
public class OrderService {

    private final PurchaseOrderRepository orders;

    public OrderService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long create(CreateOrderRequest request) {
        PurchaseOrder order =
            new PurchaseOrder(request.orderCode());

        for (CreateLineRequest line : request.lines()) {
            order.addLine(
                new OrderLine(line.sku(), line.quantity())
            );
        }

        PurchaseOrder saved = orders.save(order);
        return saved.getId();
    }
}
```

Request DTOs and Spring imports are omitted to focus on cascade. In Spring Data JPA, `save` may choose `persist` or `merge` based on how new entities are detected. Therefore:

- For a **new entity** where the repository uses persist, `CascadeType.PERSIST` is the active branch.
- For a **detached entity** where the repository uses merge, `CascadeType.MERGE` determines whether related associations are merged.
- Configuring only PERSIST does not automatically mean MERGE when the repository chooses merge.
- `save` does not guarantee SQL or commit happens immediately inside the method body.
- `saveAndFlush` requests a flush but **does not commit the transaction**.
- After merge, use the instance returned by `save` if further entity operations are needed in the transaction.

Do not enable ALL just to make every `repository.save(...)` call "work" without analyzing new/detached state and ownership.

## 41. Cascade when deleting with a Spring Data repository

Suppose:

```java
@Transactional
public void cancelAndDelete(Long orderId) {
    PurchaseOrder order = orders.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Not found"));

    orders.delete(order);
}
```

In a standard managed-entity deletion flow, Spring Data/JPA can use `EntityManager.remove` and JPA cascade REMOVE/orphan removal per the mapping.

However, distinguish this from:

- Bulk delete via JPQL `delete from PurchaseOrder ...`.
- Batch delete repository methods using bulk statements.
- Direct SQL.
- Database ON DELETE CASCADE.

Those deletion paths **do not necessarily execute entity cascade/lifecycle callbacks like per-entity remove**. If the business relies on callbacks, cascade, or orphan removal, pick the right deletion API.

Similarly, `deleteById` specifically may be implemented via lookup-then-delete depending on library/framework version; do not assume every repository delete method emits identical SQL. Check the contract and execution behavior of the version in use.

## 42. Do not use cascade as an authorization mechanism

Suppose a request can create an Order and reference a Customer ID. If the service lets the caller assign any Customer:

```java
order.assignCustomer(
    em.getReference(Customer.class, inputCustomerId)
);
```

neither cascade nor FK guarantees the caller **is authorized** to create an order for that Customer. FK only checks that the reference exists; cascade only propagates lifecycle.

Similarly, when merging a child graph sent by a client, cascade MERGE does not know whether the client has permission to edit each child. You must validate:

- Is the user authorized to act on the aggregate root?
- Do the child IDs actually belong to that root?
- Is adding/removing/transferring children allowed?
- Is changing an association to a shared entity allowed?
- Are there state restrictions (e.g., a PAID Order cannot change lines)?

These rules must be handled in domain/service/authorization logic. They cannot be fully encoded with a `CascadeType` value.

## 43. Troubleshooting: common cascade errors

| Symptom | Common cause | Remedy |
|---|---|---|
| Order is saved, but new OrderLines are not | No cascade PERSIST and lines not explicitly persisted | Add PERSIST in the right direction or persist lines explicitly |
| Cascade PERSIST present, but child FK is null | Added only to inverse collection without setting `child.order` | Synchronize owning side via helper |
| Persisting Order reports detached entity passed to persist | Cascade PERSIST reaches existing/detached target | Remove inappropriate cascade; use managed target |
| Merging Order also modifies Product/Customer | Cascade MERGE too broad across shared entities | Restrict cascade, separate update use cases |
| Deleting child attempts to delete parent | REMOVE/ALL declared on ManyToOne | Remove REMOVE from child to shared parent |
| Deleting Student attempts to delete Course | REMOVE on ManyToMany | Remove association, do not delete Course |
| Removing parent leaves child rows behind | No cascade REMOVE/orphan semantics; DB policy does not delete | Define lifecycle policy and constraints |
| Removing child from collection does not DELETE from DB | Only cascade REMOVE, no orphan removal | Use orphan removal when "remove = delete"; check owning side |
| Removing child from parent to transfer it deletes it | Orphans managed as dependent lifecycle | Do not use orphan removal if child can transfer |
| `orphanRemoval` reports wrapper no longer referenced | Assigning a new collection to a managed entity | Update elements on the existing managed collection |
| Cascade refresh overwrites newly edited values | REFRESH overwrites unsaved managed state | Limit scope, avoid refresh when pending changes exist |
| Detaching Order causes children to stop being tracked | Cascade DETACH enabled | Only detach graph when genuinely intended |
| Cascade ALL causes many SELECTs or DELETEs | Large graph / broad propagation configuration | Re-evaluate ownership, measure SQL |
| `save()` with detached graph does not save children | Missing MERGE on association needing synchronization | Understand repository persist/merge paths, pick proper cascade |
| Bulk DELETE does not invoke child `@PreRemove` | Bulk JPQL bypasses per-entity lifecycle | Remove individual managed entities if callbacks are needed |
| Deleting parent hits FK violation despite cascade | Graph/mapping/DB constraint mismatch, or reference from another table | Check actual FKs, ownership, statements, and transaction |
| `CascadeType.ALL` present, yet `@ManyToOne` still fails to save valid target | Transient/detached/wrong-graph target or missing FK | Inspect entity state; do not treat ALL as fixing every relation |
| Optimistic lock error on graph merge | Detached child/version is stale | Handle conflict; do not unconditionally retry stale state |

## 44. A reasoning workflow before enabling cascade

When looking at a relationship:

```java
@OneToMany(mappedBy = "owner")
private List<Child> children;
```

ask yourself:

1. **Which entity is the aggregate root or lifecycle owner?**
2. **Does the child have independent meaning if the parent is deleted?**
3. **Can the child be shared with another parent?**
4. **Can the child move from one parent to another?**
5. **When persisting parent, are the children new or already existing?**
6. **When merging a detached parent, do we really want to overwrite child state?**
7. **When removing parent, is deleting children from the database allowed?**
8. **When removing a child from the collection, should it be deleted or just have its FK detached?**
9. **Do children need to be refreshed/detached along with the parent?**
10. **Which side holds the FK, and do helpers update the owning side properly?**
11. **What `NOT NULL`/FK/`ON DELETE` rules exist in the database?**
12. **Is the data subject to audit/retention/compliance or concurrent access?**

Only then choose:

```java
cascade = {CascadeType.PERSIST, CascadeType.MERGE}
```

or:

```java
cascade = CascadeType.ALL,
orphanRemoval = true
```

or **declare no cascade**.

This is a lifecycle design decision, not a syntactic shortcut to make code shorter.

## 45. Practice questions

### Question 1: Persisting an Order with two new lines without cascade PERSIST — what happens?

You cannot assume JPA will persist new lines merely because they are in the collection. You must configure cascade PERSIST in the right direction or explicitly persist each OrderLine, while setting the owning `line.order`.

### Question 2: Does `@OneToMany(mappedBy = "order", cascade = ALL)` make the parent the owning side of the FK?

No. `mappedBy` still indicates the inverse side; the FK owning side is typically `OrderLine.order` on the child. Cascade and ownership are two independent mechanisms.

### Question 3: When deleting an Order and wanting to delete Lines, choose REMOVE or orphanRemoval?

If the sole goal is deleting Lines when deleting Order, cascade REMOVE can be appropriate; with `orphanRemoval = true`, JPA also has semantics to delete targets when the owner is removed. If you also want to delete individual Lines when removed from a living Order, orphan removal is the mechanism to consider. Choose based on Line's lifecycle.

### Question 4: Should deleting an Employee delete the Department?

Usually no. Department is a shared entity and exists independently. Do not declare `CascadeType.REMOVE`/`ALL` on `Employee.department`.

### Question 5: Should removing a Course from `Student.courses` delete the Course?

No, if Course is shared by multiple students. Only remove the many-to-many link on the owning side; do not use cascade REMOVE to delete Course.

### Question 6: Does cascade MERGE turn the detached child source object itself into a managed instance?

No. Merge copies state into a managed representation; use the returned result from merging the parent and the corresponding managed instances. The detached source does not become managed itself.

### Question 7: Does having cascade PERSIST guarantee no FK errors?

No. Cascade PERSIST does not ensure the owning side is properly assigned, the target has a valid ID, or database constraints are satisfied. FK and NOT NULL can still reject SQL at flush.

### Question 8: Does `fetch = LAZY` stop cascade from running?

No. Fetch mode controls data loading; cascade controls propagation of lifecycle operations. The two settings are independent.

### Question 9: If `ON DELETE CASCADE` is present, is `CascadeType.REMOVE` still needed?

There is no single universal answer. Database ON DELETE CASCADE handles rows in SQL, whereas JPA REMOVE propagates entity lifecycle which may involve callbacks and persistence context state. Choose based on required semantics, not just to "make deletion work."

### Question 10: If a managed child is already edited, is MERGE cascade from parent needed?

Not necessarily. A managed child can be dirty-checked directly inside the transaction; `MERGE` is for merging state of new/detached entities and cascading across associations when invoked.

### Question 11: Can `CascadeType.ALL` be placed on every relation for convenience?

No. It includes REMOVE, REFRESH, DETACH, and MERGE; each can affect data outside the intended scope, especially on shared many-to-one and many-to-many relations.

### Question 12: Does cascade commit each child separately?

No. Operations in a standard JPA transaction are synchronized/committed with that transaction. A constraint failure on one child can cause the entire transaction to roll back.

## 46. Summary

`cascade` is the mechanism that lets JPA **propagate entity lifecycle operations along the direction of declared associations**. Different types serve different purposes:

- **`PERSIST`:** saves new child entities when the source entity is persisted.
- **`MERGE`:** copies state of related entities when the source is merged.
- **`REMOVE`:** deletes target entities when the source is removed; use only when appropriate lifecycle ownership exists.
- **`REFRESH`:** reloads state from the database for related entities; can discard unsaved changes.
- **`DETACH`:** detaches related entities from the persistence context.
- **`ALL`:** includes all of the above operations, excluding orphanRemoval.

To use it properly, separate four axes:

1. **Cascade:** should the lifecycle operation propagate?
2. **Owning side:** which field/mapping determines the foreign key value or join-table relation?
3. **Orphan removal:** when a child entity no longer belongs to its owner, must it be deleted?
4. **Database constraints and transactions:** which SQL is permitted and when are changes committed?

With an aggregate like Order–OrderLine, cascading from Order down to Line expresses lifecycle ownership clearly. With shared Customer, Product, Department, Role, or Course entities, enabling cascade REMOVE/ALL usually violates business boundaries. **Place cascade deliberately on the right relationship and direction, pick only the operations that need propagation, and let database constraints continue protecting data integrity.**
