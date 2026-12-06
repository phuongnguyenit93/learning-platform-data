# Cascading from the Aggregate Root by Business Ownership in Hibernate ORM

In a domain model, an object often comprises multiple related entities. For example, an order consists of order lines; an invoice consists of invoice detail lines; an article consists of content sections managed by the article. When saving or deleting the main object, the application may want persistence operations to propagate to the internal components.

Hibernate/Jakarta Persistence supports the **cascade** mechanism to propagate certain lifecycle operations from one entity to related entities. However, choosing cascades should not rely on the mindset "two entities have a relationship, so just use `CascadeType.ALL`." You must determine **which entity owns the lifecycle of which entity in the business domain**.

An `Order` can own the lifecycle of `OrderLine`: creating an order creates its lines, and deleting an order deletes its lines. However, `Order` does not own the lifecycle of `Customer` or `Product`: customers and products exist independently and are referenced by multiple orders simultaneously. If you cascade deletes from order to customer or product, deleting one order can accidentally delete shared data.

This lesson explains how to place cascades from the **aggregate root** according to business ownership, distinguish it from the ORM relationship owning side, select each cascade type, use `orphanRemoval`, and coordinate with database foreign keys on deletion.

## 1. Aggregate Root and Lifecycle Ownership

In Domain-Driven Design (DDD), an **aggregate** is a cluster of objects managed as a consistent unit. The **aggregate root** is the primary entry point for external code to modify the aggregate; the root is responsible for protecting the cluster's invariants.

Order example:

```text
PurchaseOrder (aggregate root)
    |
    +-- OrderLine
    |      |
    |      +-- product reference
    |
    +-- OrderLine
           |
           +-- product reference

PurchaseOrder references Customer
```

In this model:

- `PurchaseOrder` is the aggregate root.
- `OrderLine` is a component belonging to the order's lifecycle.
- `Customer` is an independent aggregate/entity.
- `Product` is an independent catalog entity referenced by lines.

Business rules might be:

- No `OrderLine` exists without its containing order.
- Each `OrderLine` belongs to only one order.
- Deleting an order means deleting the order's lines.
- Deleting an order does not delete the customer or product.
- Changing line quantities must go through order operations to validate status, pricing, and invariants.

That is **business ownership**. Hibernate does not automatically infer the aggregate root concept from an entity graph. Developers express it through domain APIs, repository boundaries, cascade mappings, and transaction rules.

### 1.1. An aggregate is more than a relationship diagram

An entity having an association to another entity does not mean it owns that other entity.

Example:

```java
class PurchaseOrder {
    private Customer customer;
    private List<OrderLine> lines;
}
```

Both `customer` and `lines` are associations in Java. Yet their semantics differ:

- Customer is a reference to an object with its own lifecycle.
- Lines are a set of components managed by the order.

Cascade needs to reflect this difference.

### 1.2. The aggregate root controls changes

A design approach:

```java
order.addLine(product, quantity);
order.changeLineQuantity(lineId, newQuantity);
order.removeLine(lineId);
```

Methods on the root can check:

- Is the order still in an editable status?
- Is the product valid?
- Is the quantity positive?
- Does it exceed limits or ordering policies?
- Does removing a line require recalculating totals?

If external controller or service layers modify every `OrderLine` directly while bypassing the root, invariants can be broken even when cascade mappings are completely correct.

**Cascade is the mechanism for propagating persistence operations; the aggregate root is the boundary protecting business rules.** The two concepts complement each other, but do not replace each other.

## 2. Distinguishing Aggregate Ownership from JPA Owning Side

This is the easiest point to confuse when designing cascades.

In JPA, the **owning side** of an association is the side responsible for updating the relationship in the database, typically the side holding the foreign key. In DDD, the **aggregate root** is the entity responsible for controlling the lifecycle and invariants of the cluster.

The two roles can reside on opposite sides.

Example:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
public class OrderLine {

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;
}
```

Here:

- `PurchaseOrder` is the aggregate root in business terms.
- `OrderLine.order` is the owning side of the association because the `order_id` column resides in the `order_lines` table.
- `PurchaseOrder.lines` is the inverse side because it uses `mappedBy = "order"`.
- Cascade is declared from the root down to the lines so persistence operations propagate according to ownership.

Diagram:

```text
Business domain:
PurchaseOrder (root) ----owns lifecycle----> OrderLine

JPA mapping:
PurchaseOrder.lines (inverse side)
OrderLine.order      (owning side)
                              |
                              v
                       order_lines.order_id
```

**Cascade can be declared on the association from the root, even though the root is not the owning side of the foreign key.** When adding or removing a line, code must still update the owning side so Hibernate writes the FK properly.

### 2.1. Why update both sides?

With a bidirectional mapping, if you only do:

```java
order.getLines().add(line);
```

without setting `line.order`, the object graph is inconsistent. Because `OrderLine.order` owns the foreign key, Hibernate may fail to write `order_id` as intended.

Domain helpers should update both:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.assignTo(this);
}
```

And when removing a line:

```java
public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.assignTo(null);
    }
}
```

This example assumes the line is allowed to be detached from the order in memory before orphan removal is applied; with a NOT NULL FK and orphanRemoval, line deletion must be executed per the appropriate lifecycle. You should not flush a state where the line still exists with a null `order_id` if the schema forbids null.

## 3. CascadeType Options in Jakarta Persistence

Jakarta Persistence defines the following cascade operations:

| Cascade type | Propagated operation | Meaning |
|---|---|---|
| `PERSIST` | `EntityManager.persist` | When persisting the root, persist related entities configured with cascade |
| `MERGE` | `EntityManager.merge` | When merging the root, merge related entities |
| `REMOVE` | `EntityManager.remove` | When removing the root, remove related entities |
| `REFRESH` | `EntityManager.refresh` | When refreshing the root, refresh related entities |
| `DETACH` | `EntityManager.detach` | When detaching the root, detach related entities |
| `ALL` | All of the above operations | Equivalent to declaring all cascade types |

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    }
)
private List<OrderLine> lines = new ArrayList<>();
```

`CascadeType.ALL` is the shorthand:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines = new ArrayList<>();
```

There is no separate cascade type named "SAVE." In Spring Data, `save` typically chooses persist or merge based on its new-entity detection mechanism; actual cascading still depends on the corresponding JPA operations.

### 3.1. PERSIST: creating the entire aggregate

When a new root is persisted:

```java
PurchaseOrder order = new PurchaseOrder(customer);

order.addLine(new OrderLine(productA, 2));
order.addLine(new OrderLine(productB, 1));

entityManager.persist(order);
```

If the root-to-lines association has `cascade = PERSIST`, Hibernate propagates the persist operation to the new lines.

This makes sense when lines only have meaning as components of the order. The application does not need to call `persist(line)` individually for each element.

However, if `customer` is an already-existing entity, you should not put PERSIST cascade from order to customer. Doing so can make persisting the order attempt to persist a detached customer and cause a `detached entity passed to persist` error.

### 3.2. MERGE: merging the state of an aggregate

`CascadeType.MERGE` allows the merge operation from the root to propagate to related entities.

Example:

```java
PurchaseOrder managed = entityManager.merge(detachedOrder);
```

If lines have MERGE cascade, Hibernate can merge lines belonging to the input graph. The return value is a managed instance; the passed-in detached object does not turn into a managed object itself.

MERGE is useful when the application genuinely needs to merge a detached graph. However, a graph from an incomplete request can overwrite fields or associations omitted from the payload. For partial-update APIs, it is usually safer to load the managed root and apply intentional commands.

### 3.3. REMOVE: deleting components belonging to the root's lifecycle

If an order owns its lines:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId
);

entityManager.remove(order);
```

With REMOVE cascade from order down to lines, the remove operation propagates to the lines. This is appropriate provided no line is shared or exists independently outside the order.

Do not cascade REMOVE to shared `Customer` or `Product`. If deleting an order also deletes the customer, other orders may lose references or shared data may be destroyed.

### 3.4. REFRESH: reloading state from the database

`CascadeType.REFRESH` can be appropriate when child entities belong to the same aggregate and need to be refreshed synchronously with the root.

However, refresh replaces in-memory state with current database data, so it can lose unflushed changes. Do not use REFRESH as a "lightweight sync" after editing entities.

For associations to independent/shared entities, REFRESH cascade also requires caution: refreshing an order should not necessarily refresh every related customer/product.

### 3.5. DETACH: detaching the whole graph

`CascadeType.DETACH` propagates the detach operation to related entities. It can be useful when detaching a jointly managed aggregate, though it can also detach shared-reference entities from the current persistence context.

Detach does not delete data. It simply stops managing the related entities in the persistence context.

### 3.6. ALL does not mean "everything"

`CascadeType.ALL` only means all of the **JPA cascade operations** listed above. It does not mean:

- Eagerly fetching the entire graph.
- Automatically creating foreign keys or database constraints.
- Protecting every business invariant.
- Automatically deleting according to a soft-delete policy.
- Cascading bulk JPQL/native SQL.
- Sending events, emails, or calling external services.
- Making a related entity part of the aggregate solely because of an annotation.

## 4. Model of Order, OrderLine, Customer, and Product

Determine ownership before writing annotations.

| Entity | Business role | Whose lifecycle manages it? | Cascade from Order? |
|---|---|---|---|
| `PurchaseOrder` | Aggregate root | Self-managed | Not applicable |
| `OrderLine` | Private component of order | PurchaseOrder | Can use PERSIST/MERGE/REMOVE |
| `Customer` | Independent customer | Customer aggregate/service | Usually no |
| `Product` | Independent catalog product | Product/catalog service | Usually no |
| `Payment` | Separate aggregate or dependent component, domain-dependent | Per payment policy | Not by default |
| `Shipment` | Usually has its own lifecycle and workflow | Fulfillment workflow | Not by default |

Relationship structure:

```text
Customer 1 <------ * PurchaseOrder
                         |
                         | 1
                         v
                         * OrderLine * ------> 1 Product
```

- One customer has many orders.
- One order has many lines.
- Each line references one product.
- Order owns its lines; customer and product do not belong to the order's lifecycle.

### 4.1. Why not cascade REMOVE to Customer?

Suppose:

```text
Customer 42
   |
   +-- Order 100
   +-- Order 101
   +-- Order 102
```

If the `PurchaseOrder.customer` mapping has REMOVE cascade, deleting Order 100 can cascade to delete Customer 42, affecting Orders 101 and 102. That violates ownership: an order only **references** a customer.

### 4.2. Why not cascade PERSIST to Product?

A Product can already be created in the catalog before a customer places an order. When creating a new OrderLine, the line only needs to reference a managed/reference product. PERSIST cascade can cause Hibernate to try persisting a detached product again or cause lifecycle errors.

If business logic genuinely allows creating a new Product simultaneously with creating an Order, that is usually a separate use case/aggregate; do not use cascade from OrderLine as an ad-hoc catalog creation mechanism.

## 5. Recommended Mapping for the Order Aggregate

Root entity example:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        },
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Column(nullable = false, length = 30)
    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        this.id = UUID.randomUUID();
        this.customer = Objects.requireNonNull(customer);
        this.status = "DRAFT";
    }

    public UUID getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(Product product, int quantity) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only a draft order can be edited"
            );
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        OrderLine line = new OrderLine(product, quantity);
        line.assignTo(this);
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only a draft order can be edited"
            );
        }

        if (lines.remove(line)) {
            line.assignTo(null);
        }
    }

    public void submit() {
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }

        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only a draft order can be submitted"
            );
        }

        status = "SUBMITTED";
    }
}
```

Line entity:

```java
import jakarta.persistence.*;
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

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    OrderLine(Product product, int quantity) {
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
    }

    void assignTo(PurchaseOrder order) {
        this.order = order;
    }

    public void changeQuantity(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        this.quantity = quantity;
    }
}
```

Design points:

- Cascade flows downward from `PurchaseOrder.lines` to the lines.
- `OrderLine.order` is the FK owning side.
- `OrderLine.product` does not cascade; Product is a shared entity.
- `PurchaseOrder.customer` does not cascade; Customer has an independent lifecycle.
- `orphanRemoval = true` expresses that a line removed from the order no longer exists independently.
- The API returns a read-only collection so line mutations go through the root.
- `submit` protects minimal order invariants; real business logic may need to verify price, inventory, permissions, taxes, and payment status.

The example uses a UUID assigned in the constructor to simplify root creation. If using a database generator, when IDs appear may differ; cascade does not change the ownership principle.

### 5.1. Why is cascade only on one side?

A bidirectional entity graph typically has a cyclic reference path:

```text
PurchaseOrder -> lines -> OrderLine -> order -> lines -> ...
```

Cascading from root down to children already expresses ownership. There is no need to configure reverse cascade from `OrderLine.order` back to `PurchaseOrder`, as that lets operations on a child unintentionally propagate back up to the root.

Cascade can traverse graphs; avoid creating unnecessary cascade cycles.

## 6. Creating a New Aggregate with PERSIST

With a new order and new lines:

```java
@Transactional
public UUID createDraft(Long customerId, List<LineCommand> commands) {
    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    PurchaseOrder order = new PurchaseOrder(customer);

    for (LineCommand command : commands) {
        Product product = em.find(
            Product.class,
            command.productId()
        );

        if (product == null) {
            throw new IllegalArgumentException("Product not found");
        }

        order.addLine(product, command.quantity());
    }

    em.persist(order);
    return order.getId();
}
```

`LineCommand` is an application-defined DTO/record. The example assumes the method runs through a Spring transaction proxy and `EntityManager` uses the same transaction manager.

Because `PurchaseOrder.lines` has PERSIST cascade, persisting the root can persist the new lines. Customer and Product were loaded in the current persistence context and do not need persist cascade to them.

### 6.1. What happens if PERSIST cascade is omitted?

Without PERSIST cascade, code must persist each new line explicitly or via an appropriate repository API. That is not wrong, but can leak persistence details outside the root and increase the chance of inconsistent operations.

Choose cascade when children genuinely belong to the root's lifecycle and creating children always occurs within the same use case/transaction.

### 6.2. PERSIST cascade is not a mechanism to "save every object in the graph"

Suppose an order has a detached customer obtained from a request or an old EntityManager. If PERSIST cascade is placed on customer, persisting the order can propagate to customer and cause:

```text
PersistentObjectException:
    detached entity passed to persist
```

The fix is not adding `CascadeType.ALL` to every relationship. Load a managed Customer by ID in the current transaction, or use an appropriate reference; remove PERSIST cascade on shared relationships.

## 7. MERGE: When to Use and Why Caution Is Needed

If the root and lines are detached, `merge` can copy the graph's state into managed instances when MERGE cascade is configured.

```java
PurchaseOrder managed = em.merge(detachedOrder);
```

Always use the returned object:

```java
PurchaseOrder managed = em.merge(detachedOrder);
managed.submit();
```

The original `detachedOrder` object remains detached. Subsequent changes on it are not automatically tracked by Hibernate.

### 7.1. Risk of incomplete graphs

Suppose the database has an order with three lines:

```text
Order 100:
  Line 1
  Line 2
  Line 3
```

A PATCH request sends only Line 1. If a mapper creates a new detached graph with a collection containing only Line 1 and merges it, the collection state may not reflect the client's intent. With orphan removal, missing lines may be treated as removed from the relationship and deleted per mapping semantics.

Do not interpret "absent from JSON" as "delete from aggregate" if the API is only a partial update.

### 7.2. Load the managed root and apply commands

A safer approach:

```java
@Transactional
public void changeLineQuantity(
        UUID orderId,
        Long lineId,
        int newQuantity) {

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine line = order.findLine(lineId);
    if (line == null) {
        throw new IllegalArgumentException("Line not found");
    }

    order.changeLineQuantity(line, newQuantity);
}
```

`findLine` and `changeLineQuantity` must be implemented on the root per the domain. The example simply illustrates the pattern: load the managed aggregate, identify the right child, apply a valid change; dirty checking writes the state on flush.

There is no need to merge a graph reconstructed from a request.

## 8. REMOVE: Deleting an Aggregate by Ownership

If `OrderLine` only exists inside an order, deleting the root can delete all lines:

```java
@Transactional
public void cancelAndDeleteDraft(UUID orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        return;
    }

    if (!"DRAFT".equals(order.getStatus())) {
        throw new IllegalStateException(
            "Only draft orders can be deleted"
        );
    }

    em.remove(order);
}
```

With REMOVE cascade from root down to lines, Hibernate handles deleting lines according to the mapping. `orphanRemoval` also expresses a dependent lifecycle when a child is removed from the association.

However, in real commerce systems, submitted/paid orders may **not be physically deleted**. They may transition to a cancelled/refunded status to preserve history. Deletion policy depends on domain, legal, and audit requirements; REMOVE cascade is just the persistence tool once deletion is valid.

### 8.1. Why not call remove on shared references?

```java
em.remove(order.getCustomer()); // Undesirable and often invalid if customer is detached.
```

Customer is an independent object; deleting an order does not mean deleting the customer. Deleting a customer requires a separate use case checking referencing orders/relationships.

### 8.2. Cascade REMOVE is not ON DELETE CASCADE

Cascade REMOVE is an ORM operation: when the application calls remove on a managed root, Hibernate propagates remove per the mapping.

`ON DELETE CASCADE` is a database foreign key behavior: when a parent row is deleted in the DB, the DB automatically deletes referencing child rows per the constraint.

The two mechanisms differ in execution location, lifecycle callbacks, and how the persistence context knows rows were deleted. A detailed comparison follows below.

## 9. orphanRemoval: When a Child Is Detached from the Root

`orphanRemoval = true` applies to `@OneToOne` or `@OneToMany` associations under Jakarta Persistence. When a child entity is removed from a relationship marked with orphan removal, the provider applies a remove operation to the child per lifecycle rules, typically at flush.

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

When:

```java
order.removeLine(line);
```

and the helper removes the line from the collection, Hibernate will schedule deleting the child per orphan removal.

### 9.1. Differences between REMOVE and orphanRemoval

| Mechanism | Triggered by | Meaning |
|---|---|---|
| `CascadeType.REMOVE` | Calling `remove(root)` | Propagates root deletion to related entities |
| `orphanRemoval = true` | Child removed from managed association | Child loses owning relationship and is deleted |
| `ON DELETE CASCADE` | Database deletes parent row | Database automatically deletes child rows via FK |
| Soft delete | Domain changes status/column | Row remains, marked inactive |

A mapping can use both REMOVE cascade and orphanRemoval if the child genuinely depends on the root. They address two different events: deleting the entire root and removing an individual child.

### 9.2. When not to use orphanRemoval?

Do not use if the child can:

- Move to another parent.
- Exist independently after detachment.
- Be referenced by multiple parents simultaneously.
- Need history or audit retained after association removal.
- Be reused in another workflow.

For example, a `Tag` used by many articles is not an orphan of one article. Removing a tag from an article should only delete the **link row**, not the Tag entity.

### 9.3. Do not use orphanRemoval for moving children

Suppose a line needs to move to another order. If the old association has orphanRemoval, removing the child from the old root can schedule it for deletion. Jakarta Persistence requires portable applications not to rely on reattaching an orphaned entity to cancel an already-applied remove operation.

For movable entities, design a different lifecycle: omit orphanRemoval, or model the move operation according to appropriate rules without putting the entity into a deleted orphan state.

For `OrderLine`, business logic usually forbids moving an existing line between two orders; if a line is needed on a new order, create a new line with the required data.

## 10. Cascade and Shared Relationships: Customer, Product, Tag

An important rule:

> **Only cascade lifecycle operations from the root to entities the root truly owns.** Referenced or shared entities should normally not receive REMOVE cascade.

### 10.1. Many-to-one to Customer

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Do not cascade REMOVE. An order may reference a customer; the customer is not a component owned by the order.

PERSIST cascade is also usually unnecessary because the customer already exists. When creating an order, the service loads a managed customer or uses an appropriate reference.

### 10.2. Many-to-one to Product

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

Do not cascade REMOVE or PERSIST. Product belongs to the catalog and can be referenced by many order lines.

### 10.3. Many-to-many to Tag

An article can have many tags and a tag can be used by many articles:

```java
@ManyToMany
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

When removing a tag from an article, what usually needs deletion is the row in `article_tags`, not the Tag entity. REMOVE cascade from Article to Tag can delete a tag used by many other articles.

With many-to-many, usually only modify the association/join table. If each link carries its own data (order, added-by user, timestamp), consider modeling a separate join entity rather than a plain many-to-many association.

### 10.4. Ownership check questions

Before adding cascade, ask:

- If the root is deleted, must the target entity disappear according to business rules?
- If the target entity is used by another aggregate, will this operation corrupt data?
- Can the target entity be created/updated independently?
- Is there a separate repository/use case managing its lifecycle?
- Does removing it from the association mean real deletion or merely unlinking?

If the answers indicate the entity has its own lifecycle, REMOVE cascade is usually inappropriate.

## 11. Cascade Is Directional Propagation, Not Automatic Two-Way

Suppose the mapping is:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

Cascade runs from `PurchaseOrder` to `OrderLine`. Calling `persist(order)` propagates persist down to lines.

This does not mean calling `persist(line)` automatically cascades back up to `PurchaseOrder`. Operations propagate in the direction of the association on which cascade is declared.

Do not mechanically declare PERSIST cascade on both sides. A bidirectional relationship does not mean lifecycle operations must propagate back and forth.

### 11.1. An association cycle is not necessarily a dangerous cascade cycle

Both sides can reference each other:

```text
Order -> lines -> Order
```

Hibernate manages identity and persistence graphs; however, configuring unnecessary bidirectional cascades makes operations unpredictable, especially when other associations connect to shared entities.

Choose one direction from root down to owned components and keep the reverse association mainly for navigation/mapping.

### 11.2. Cascade is not fetch

Example:

```java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

- `fetch = LAZY` determines when the collection is loaded according to provider capabilities.
- `cascade = ALL` determines which persistence operations propagate to children.

It does not mean Hibernate automatically loads all lines when loading an order. Nor does it mean that just because the collection is not loaded yet, persist/remove cascade will fail to operate under the required semantics.

## 12. Database Foreign Keys and Deletion Order

Suppose the schema is:

```sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

The FK from `order_lines.order_id` to `purchase_orders.id` prevents the database from deleting an order while lines still reference it, unless the constraint is configured for cascade delete or the lines are deleted first.

When Hibernate executes REMOVE cascade, it must delete children/root in an appropriate order to satisfy FKs. Hibernate has its own action queue and DML ordering rules; do not rely on Java method call order to infer SQL order.

### 12.1. If FK uses RESTRICT/NO ACTION

Hibernate REMOVE cascade can schedule deleting lines and the order within the same transaction. When SQL runs in a valid order, the DB accepts it.

If code does not cascade and only removes the order while lines still exist, the database may raise an FK violation. This signals that the schema is protecting an unhandled relationship, which should not be resolved by dropping the FK.

### 12.2. If FK uses ON DELETE CASCADE

The database can automatically delete `order_lines` rows when `purchase_orders` is deleted. This is a DB-level behavior that can reduce the number of DELETE statements the ORM needs to send in some models.

However, if Hibernate still manages children in the persistence context, Java state may not automatically reflect every row deleted by the DB. Understand how ORM mappings and database cascade mechanisms integrate, avoiding treating physically deleted child entities as if they still exist.

### 12.3. Hibernate-specific @OnDelete

Hibernate has its own `@OnDelete` annotation to describe database-level delete action behavior for certain association/collection mappings, for example:

```java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@OneToMany(mappedBy = "order")
@OnDelete(action = OnDeleteAction.CASCADE)
private List<OrderLine> lines;
```

This is a Hibernate-specific feature and can affect DDL/schema generation or how Hibernate coordinates deletes. It is not the same as JPA REMOVE cascade.

Check documentation for your exact Hibernate version and actual schema migrations. If the schema is managed with Flyway/Liquibase, the annotation does not necessarily alter production constraints on its own. Confirm the actual FK in the database has `ON DELETE CASCADE`.

### 12.4. Do not drop FKs just to make cascade "work"

If a constraint error occurs when deleting a root, the proper solution is to determine ownership and handle children/references appropriately. Dropping FKs removes data protection and creates hard-to-detect orphans.

## 13. Physical Delete and Soft Delete Are Two Different Business Operations

**Hard delete** removes rows from the database. **Soft delete** keeps rows but marks them inactive.

Example:

```java
@Column(name = "deleted_at")
private Instant deletedAt;

public void archive() {
    if (deletedAt == null) {
        deletedAt = Instant.now();
    }
}
```

If an order is soft-deleted, REMOVE cascade is not triggered automatically just by calling `archive()`. That is a domain method changing state; the application must decide:

- Should lines also be soft-deleted?
- Should lines be kept for audit?
- Are Product/Customer affected? Usually no.
- Which queries exclude archived orders?
- Can orders and lines be restored?

A root method can be implemented:

```java
public void archive() {
    if (isAlreadyArchived()) {
        return;
    }

    this.deletedAt = Instant.now();
    for (OrderLine line : lines) {
        line.archive();
    }
}
```

However, this is an **explicitly coded domain rule**, not automatic semantics of `CascadeType.REMOVE`. With many children, control fetch, transaction, and aggregate size.

### 13.1. Soft delete does not remove references

Because rows still exist, FKs remain valid. However, entities may no longer appear in default queries. An order line pointing to a soft-deleted product still has a valid FK, yet business rules may forbid selling that product.

Referential integrity and business availability are two distinct checks.

### 13.2. Restore requires synchronizing the whole aggregate

If an order is restored, not every line should necessarily be restored under the same rule. A product may have been discontinued or a line cancelled individually. Determine valid state rather than mechanically reversing every column.

## 14. Bulk JPQL DELETE Does Not Run Entity Cascades Like remove

An important trap:

```java
int deleted = em.createQuery("""
    delete from PurchaseOrder o
    where o.status = :status
    """)
    .setParameter("status", "DRAFT")
    .executeUpdate();
```

JPQL bulk delete executes directly against the database. It **does not load each PurchaseOrder and call EntityManager.remove()**. Therefore:

- REMOVE cascade on the entity graph is not performed as when removing entities individually.
- Orphan removal does not run like modifying a managed collection.
- Per-entity lifecycle callbacks are not invoked as in normal removal.
- The persistence context may contain old entities that become stale after bulk DML.
- FKs may block the statement or DB cascades may handle them depending on the schema.

If aggregate rules and lifecycles must apply, load the root + remove the managed entity, or design an intentional database-level bulk workflow handling children/FKs/audits separately.

### 14.1. Batch deletion via SQL is not equivalent to ORM cascade

Native SQL example:

```sql
DELETE FROM purchase_orders
WHERE status = 'DRAFT';
```

Do not assume Hibernate will locate every line, invoke callbacks, and delete them per the mapping. Without `ON DELETE CASCADE` on the FK, the database may reject it. With `ON DELETE CASCADE`, the DB deletes children, but Hibernate's persistence context may not know.

After bulk/native DML, persistence context management is usually needed (flush beforehand if pending changes exist, clear/refresh when appropriate) and it should run in a transaction with a clear policy.

### 14.2. When is bulk delete appropriate?

- Data volume is very large, making per-entity ORM deletion impractical.
- Deletion rules are modeled directly in SQL/DB.
- Per-entity callbacks or domain behaviors are unnecessary.
- There is a plan for auditing, caches, FKs, outbox, and persistence context.

Bulk DML is a separate infrastructure path, not a shorter syntax for aggregate operations.

## 15. Cascade and Lifecycle Callbacks

JPA/Hibernate provides callbacks such as `@PrePersist`, `@PostPersist`, `@PreRemove`, `@PostRemove`, and corresponding listeners.

Example:

```java
@PreRemove
void beforeRemove() {
    // Appropriate local logic before the entity is deleted.
}
```

When a remove operation is cascaded to children, corresponding lifecycle callbacks on children can be invoked per the entity removal process. However, callbacks should not be used to call external APIs or execute complex workflows:

- Callbacks run during the persistence lifecycle and may fire at corresponding flush/operation times.
- Network calls inside callbacks can hold transactions/locks for a long time.
- If the transaction rolls back, external side effects do not roll back automatically.
- Callback order across a graph should not be used as a cross-aggregate business protocol.

If audit/outbox records are needed, save the required records in the transaction or use domain/application events with clear boundaries.

## 16. REFRESH and DETACH Cascades: Rarely Used but Still Impactful

Many projects only use PERSIST, MERGE, and REMOVE, yet `ALL` also includes REFRESH and DETACH.

### 16.1. REFRESH can overwrite in-memory state

```java
entityManager.refresh(order);
```

Refresh reloads state from the database. If REFRESH cascades down to lines, unflushed changes on lines can be replaced with database data. Do not use refresh as a harmless "refresh cache" operation while a user is editing an aggregate.

### 16.2. DETACH can stop tracking both root and children

```java
entityManager.detach(order);
```

If DETACH cascade is configured, related children can also be detached. Subsequent edits to lines will no longer be recorded automatically by dirty checking in the old persistence context.

This can be useful when releasing a graph from the context or stopping further tracking, though it rarely needs to be declared just to "clean memory." `clear()` detaches the entire context and has a broader effect.

### 16.3. ALL brings these operations along

When using `CascadeType.ALL`, remember it includes both REFRESH and DETACH. If the domain only needs persist/remove for children, explicitly declaring just the required types makes intent clearer and reduces unintended side effects.

## 17. Cascade with Many-to-Many and Join Entities

A `@ManyToMany` usually represents two entities that coexist independently, linked via a join table:

```text
Article <---- article_tags ----> Tag
```

When deleting an Article, the usual goal is to delete the `article_tags` rows for that Article while keeping Tags still used by other Articles.

Therefore, do not configure `CascadeType.REMOVE` or `ALL` by default on many-to-many.

### 17.1. If the link has its own lifecycle, use a join entity

Suppose an article-tag relationship also stores:

- Timestamp when tag was attached.
- User who added the tag.
- Display order.
- Approval status.

Then the association is no longer an anonymous link row. It can be modeled as:

```text
Article (root)
   |
   +-- ArticleTag (link entity)
            |
            +-- Tag (shared reference)
```

`ArticleTag` can belong to Article's lifecycle, so PERSIST/REMOVE cascade from Article to ArticleTag makes sense; `Tag`, however, remains a shared entity with no REMOVE cascade.

Example:

```java
@OneToMany(
    mappedBy = "article",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<ArticleTag> tagLinks = new ArrayList<>();
```

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "tag_id", nullable = false)
private Tag tag;
```

When detaching a tag from an article, delete the `ArticleTag` link entity; keep `Tag`.

### 17.2. Cascade is not database ownership

Even when Article owns the lifecycle of ArticleTag, the database still needs FKs from ArticleTag to Article and Tag. ORM cascade does not replace constraints protecting data when other SQL writers exist.

## 18. Large Aggregates and Cascade Cost

An aggregate with tens of thousands of children can make REMOVE/PERSIST/merge cascades resource-intensive:

- Hibernate must manage many entities in the persistence context.
- Dirty checking can consume significant memory/CPU.
- Cascade traversal can walk a large graph.
- Per-entity deletion can generate many DML statements and callbacks.
- Locks/transactions stay open longer.
- JDBC batching can reduce round-trips, but does not eliminate graph-management overhead.

### 18.1. Aggregate boundaries are also size boundaries

If a `PurchaseOrder` has millions of lines, the aggregate boundary may be too wide or the processing workflow may require a specialized batch model.

DDD does not require every related entity to live in the same aggregate. An aggregate root should group objects that must be protected together within a short transaction per real invariants.

### 18.2. Deleting large subtrees

For very large datasets, you may need:

- Ordered bulk deletes.
- DB-level ON DELETE CASCADE.
- Stored procedures.
- Chunked batch jobs.
- Soft delete + asynchronous purge.
- Outbox/audit for deletion operations.

These options must handle lifecycles/callbacks/caches/audits separately. You cannot expect ordinary ORM cascade to suit millions of entities.

### 18.3. Splitting transactions changes semantics

If deleting an aggregate in chunks and committing each chunk, the operation is no longer atomic as a whole. If the third chunk fails, the first two chunks have already committed.

That may be acceptable for a stateful purge process with retries; it is unsuitable if invariants demand all children and the root disappear simultaneously.

## 19. Cascade and Optimistic Locking

Having `@Version` on the root does not mean every operation on a child automatically protects aggregate invariants in the same way.

Example:

```java
@Version
private long version;
```

A line changing quantity may only update the `order_lines` row. Depending on mapping and operation, the root's version does not necessarily increment if the root itself was not modified. If invariants require every child change to serialize through the root, you may need to:

- Modify root state/version via a domain operation.
- Lock the root with optimistic/pessimistic locking before modifying children.
- Design appropriate database-level versioning/constraints.
- Restrict child updates strictly through the aggregate root.

Cascade only propagates lifecycle operations; **it does not automatically create an aggregate-wide lock**.

## 20. Cascade and Events/Outbox on Deletion

If deleting an aggregate must emit an event:

```text
BEGIN
  DELETE/mark PurchaseOrder
  DELETE/mark owned OrderLines
  INSERT outbox event OrderDeleted
COMMIT
```

Writing to the outbox in the same transaction ensures the event only exists if the delete commits. A publisher sends it after commit with a retry mechanism.

Do not publish an event before database commit expecting rollback to retract the message. Nor should you use `@PostRemove` callbacks to send directly to a broker without reliability guarantees.

If deletion occurs via bulk SQL/DB cascade, the outbox record must be created through a separate path (appropriate service/procedure/trigger) because ORM callbacks do not necessarily run per child.

## 21. Common Configuration Mistakes

| Configuration/mistake | Consequence | Correct way to think |
|---|---|---|
| `CascadeType.ALL` from Order to Customer | Deleting order can delete customer; persisting can cascade to detached customer | Customer has its own lifecycle; do not cascade REMOVE/PERSIST |
| `CascadeType.REMOVE` from OrderLine to Product | Deleting line can delete shared product | Product is a shared reference |
| No PERSIST cascade from root to private child | Must persist child explicitly or encounter transient reference | Choose PERSIST if root owns new children |
| Modifying only inverse-side collection | Owning-side FK not updated properly | Synchronize both sides via helpers |
| Using orphanRemoval on an entity that can move parents | Child scheduled for deletion when detached | Do not orphan-remove entities with independent/movable lifecycles |
| Using ALL without understanding REFRESH/DETACH | Child state can be refreshed or detached unintentionally | Declare needed cascades explicitly |
| Using bulk DELETE expecting ORM cascade | Children/callbacks not processed like entity remove | Use entity remove or design separate SQL/DB lifecycle |
| Using cascade instead of FKs | SQL writers outside Hibernate create orphans | Protect schema with FK/check/unique constraints |
| Cascading across unnecessary graph cycles | Hard-to-predict lifecycle propagation, may hit shared entities | Direct cascade from aggregate root down to private parts |
| Aggregate too large | Flush/delete consumes memory, holds locks long | Re-evaluate aggregate boundaries and batch workflows |

## 22. Process for Choosing Cascade on an Association

Before adding cascade to a mapping, answer in order:

1. **Does the target entity exist independently?** If yes, do not default to REMOVE cascade.
2. **Who decides creation of the target entity?** If the root always creates new children together with itself, PERSIST may fit.
3. **Who decides deletion of the target entity?** If only the root has the right to delete private children, REMOVE/orphanRemoval may fit.
4. **Is the entity shared by other aggregates?** If yes, REMOVE cascade is usually wrong.
5. **Can the entity move out of the association?** If yes, consider not using orphanRemoval.
6. **Is merging detached graphs genuinely needed?** If not, omit MERGE and use managed aggregates + commands.
7. **Is REFRESH/DETACH cascade needed?** Only add if there is a specific use case.
8. **Is the association the owning or inverse side?** Update the FK-owning side properly.
9. **What FK/ON DELETE policy does the database have?** Ensure ORM and schema do not conflict.
10. **Are there bulk/native SQL paths or external writers?** ORM cascade does not protect those write paths.
11. **Is the aggregate too large?** Consider transaction and persistence context size.
12. **Do creation and deletion tests verify ownership properly?** Check that shared entities still remain.

### Quick decision table

| Association | Cascade commonly considered | Reason |
|---|---|---|
| Order → OrderLine (private child) | PERSIST, REMOVE; MERGE if merging detached; orphanRemoval if removing means deleting | Line belongs to order lifecycle |
| OrderLine → Product (shared) | Usually no cascade | Product lives independently |
| Order → Customer (shared) | Usually no cascade | Customer shared across many orders |
| Article → ArticleTag (private link entity) | PERSIST/REMOVE, orphanRemoval may fit | Link belongs to Article |
| ArticleTag → Tag (shared) | Usually no REMOVE cascade | Tag is shared |
| User → Profile (private one-to-one) | Can use PERSIST/REMOVE + orphanRemoval | Profile may depend on User if domain defines it so |
| Department → Employee | No default REMOVE | Employee can transfer departments or has independent lifecycle |
| Parent → movable Child | PERSIST per ownership; avoid orphanRemoval if detach only means move | Unlinking does not mean deleting the entity |

These are design hints, not rigid rules for every domain. Confirm the real lifecycle.

## 23. Example Service Creating and Deleting an Aggregate

Order creation service:

```java
@Service
public class OrderApplicationService {

    private final EntityManager em;

    public OrderApplicationService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public UUID create(CreateOrderCommand command) {
        Customer customer = em.find(
            Customer.class,
            command.customerId()
        );

        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        PurchaseOrder order = new PurchaseOrder(customer);

        for (CreateOrderLineCommand lineCommand : command.lines()) {
            Product product = em.find(
                Product.class,
                lineCommand.productId()
            );

            if (product == null) {
                throw new IllegalArgumentException("Product not found");
            }

            order.addLine(product, lineCommand.quantity());
        }

        em.persist(order); // PERSIST cascade to private lines.
        return order.getId();
    }

    @Transactional
    public void deleteDraft(UUID orderId) {
        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            orderId
        );

        if (order == null) {
            return;
        }

        if (!order.isDraft()) {
            throw new IllegalStateException(
                "Only draft orders can be deleted"
            );
        }

        em.remove(order); // REMOVE cascade to lines.
    }
}
```

The command records and `isDraft` method are application components to be defined. The example assumes Spring manages the service, transaction manager, and EntityManager properly.

The service only persists/removes the root; cascade handles private children per the mapping. Customer/Product are loaded as managed references and do not receive lifecycle cascades.

### 23.1. Deleting the root is not always valid

For example, the service only allows deleting draft orders. For submitted or paid orders, business logic may require cancellation/refund and retaining history. Do not expose a physical delete API ignoring domain status simply because the ORM supports REMOVE cascade.

### 23.2. Using a root repository

In DDD, repositories are usually exposed only for aggregate roots:

```java
interface PurchaseOrderRepository {
    Optional<PurchaseOrder> findById(UUID id);
    void add(PurchaseOrder order);
    void remove(PurchaseOrder order);
}
```

It is not necessary to create a public repository for `OrderLine` if lines are only modified through the root. This architectural convention helps avoid manipulating children outside the boundary.

## 24. Testing Cascade and Ownership

A useful test must verify **actual data after flush/commit**, not merely check that annotations exist.

### 24.1. Persisting root creates private children

- Create existing customer/product.
- Create new order and two new lines.
- Persist root.
- Flush/commit and verify order and lines exist.
- Verify customer/product remain the original rows without being recreated.

### 24.2. Removing root deletes children while keeping shared entities

- Create an order with lines.
- Remove managed order.
- Commit.
- Confirm order and lines are deleted per policy.
- Confirm customer/product still exist.

### 24.3. Orphan removal deletes child when removed from collection

- Load managed order.
- Call `root.removeLine(line)`.
- Flush/commit.
- Verify line is physically deleted per mapping.
- Verify remaining lines are intact.

### 24.4. PERSIST cascade does not enter shared entities

- Create an existing detached customer.
- Attach a managed customer reference loaded in a new transaction to the order.
- Persist order.
- Confirm no persist/remove cascade occurred on customer.

### 24.5. Merging graphs and incomplete data

If the system uses MERGE cascade:

- Test a complete graph.
- Test a request missing one line.
- Confirm delete/add semantics are clearly defined.
- Verify optimistic locking and that omitted fields are not overwritten unintentionally.

### 24.6. Bulk delete does not run entity cascades

- Create order and lines.
- Run bulk JPQL delete.
- Observe FK/DB cascade and persistence context.
- Do not expect per-entity callbacks/orphan removal to run as when removing a managed root.

### 24.7. Transaction rollback

- Create root/children.
- Intentionally trigger an error after some persist/remove operations.
- Roll back.
- Confirm no partial commit occurred.
- If outbox/audit records exist, confirm same-transaction records rolled back as well.

Use integration tests with an appropriate database/dialect, because DML ordering, FKs, and ON DELETE CASCADE depend on the actual schema.

## 25. Takeaways

- **Aggregate root** is the entry point protecting invariants and business lifecycle ownership of an entity cluster.
- **JPA owning side** determines which side updates the FK; it is not synonymous with aggregate root.
- Cascade should be configured from the root to **private children** that the root genuinely manages.
- `PERSIST` fits when creating a new aggregate along with new children owned by the root.
- `MERGE` propagates merging detached graph state; use the returned object and be cautious with incomplete graphs.
- `REMOVE` propagates root deletion to children with dependent lifecycles; do not cascade REMOVE to shared customer/product/tag.
- `orphanRemoval = true` deletes a child when detached from the association; only appropriate if detaching means deleting rather than moving to another parent.
- `CascadeType.ALL` includes PERSIST, MERGE, REMOVE, REFRESH, and DETACH; it does not mean fetch all or protect the database.
- In bidirectional associations, root helpers must update **both the collection and the owning side** for FKs to be right.
- `ON DELETE CASCADE` is database behavior, distinct from ORM REMOVE cascade; bulk DML also does not run lifecycle cascades like entity operations.
- Soft delete is a domain state change, not automatically triggered by `CascadeType.REMOVE`.
- Cascade does not replace foreign keys, unique/check constraints, transactions, locking, or concurrency control.
- Overly large aggregates can incur high cascade/flush/delete costs; revisit boundaries or use batch workflows with clear semantics.
- Tests must prove root, private children, and shared references are created/deleted properly, including rollback and bulk DML.

**Conclusion:** choose cascade based on the question **"does this entity belong to the lifecycle controlled by the aggregate root?"** For private children, PERSIST/REMOVE cascade and orphan removal can express lifecycles naturally. For referenced or shared entities, keep lifecycles independent and only establish associations. When business boundaries, JPA owning sides, and database foreign keys are designed consistently, Hibernate can execute aggregate operations without accidentally deleting or saving entities outside the root's ownership.
