# Coordinating `orphanRemoval` with the Owning Side and Foreign Key Constraints in JPA

In JPA, a parent entity often holds a collection of child entities. For example, a `PurchaseOrder` has many `OrderLine` instances, or a `CustomerAccount` has an `AccountSettings`. If a child entity **no longer has business meaning when it leaves the parent**, the application can use `orphanRemoval = true` to instruct JPA to delete the child record when the containing relationship is removed.

However, merely adding `orphanRemoval = true` to an annotation is not enough to create a sound data model. With a relational database, the application must coordinate simultaneously:

1. **Business lifecycle ownership:** which entity is considered a dependent component?
2. **Owning side of the JPA association:** which attribute actually controls the foreign key or join table?
3. **Physical database constraints:** `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, and deletion policies.
4. **State in the persistence context:** managed entities, tracked collections, dirty checking, and flush timing.
5. **Transaction boundaries:** `DELETE` may execute before commit yet can still roll back.

This lesson uses the order–order line model to explain bidirectional `@OneToMany`, continues with one-to-one relationships and shared primary keys, and then examines error-prone cases: updating only the inverse side, detaching a child entity and moving it to another parent, replacing an extension inside the same transaction, deleting via bulk JPQL, and using `ON DELETE CASCADE` alongside orphan removal.

> **Core idea:** `orphanRemoval` expresses **deleting a dependent entity when it loses its containing relationship**; the owning side expresses **who writes the link to the DB**; FK constraints express **which data states the DB accepts**. The three mechanisms complement each other; they do not replace each other.

## 1. Analyzing business rules before enabling orphanRemoval

Suppose there are three requirements:

- An order consists of multiple order lines; an order line exists only within one order.
- Each order line points to a product in the catalog.
- The product catalog remains intact even if an order line or the entire order is deleted.

This yields two different kinds of relationships:

~~~text
PurchaseOrder (1) ---- (N) OrderLine (N) ---- (1) Product
      |                       |                       |
      |                       |                       |
   Aggregate              Dependent                 Shared
      root                component                 entity
~~~

For `PurchaseOrder → OrderLine`:

- Removing a line from an order can mean **deleting that line from the database**.
- Deleting an order can entail deleting lines belonging to the order, if business rules allow hard deletion.
- An order line must not be retained as an independent entity after losing its parent order.
- `orphanRemoval = true` is a sensible choice.

For `OrderLine → Product`:

- Deleting an order line **must not delete Product**.
- A Product may be referenced by thousands of other lines.
- This is a reference link to an independent entity; **do not use cascade REMOVE** on Product.
- `orphanRemoval` does not apply to `@ManyToOne`.

### 1.1. What is an orphan?

An *orphan* in this context is a child entity detached from the dependent relationship the application intends to maintain with a parent entity.

Example:

~~~text
Before:
Order #10
   +-- Line #101
   +-- Line #102

After removing Line #102:
Order #10
   +-- Line #101

Line #102 is no longer allowed to exist independently
=> JPA must delete Line #102 per orphanRemoval.
~~~

Orphan removal **does not** mean JPA periodically searches for and deletes every entity lacking a foreign key. It is a lifecycle operation triggered by a relationship change tracked by JPA inside a persistence context, under an appropriate mapping.

### 1.2. Does every One-to-Many need orphanRemoval?

No. Compare:

| Relationship | What happens when child leaves parent? | Is `orphanRemoval` usually suitable? |
|---|---|---|
| Order → OrderLine | Line loses meaning, must be deleted | Yes |
| ShoppingCart → CartItem | Item removed from cart must be deleted | Yes, per policy |
| Invoice → InvoiceLine | History of issued invoices usually must not be deleted | Only per policy; edits/deletes are usually restricted |
| Department → Employee | Employee may switch departments or temporarily lack one | Usually no |
| Customer → AddressBookEntry | Entry can be deleted when customer removes it from address book | Possibly |
| Project → Task | Task may move projects or require audit retention | Needs analysis |
| OrderLine → Product | Product exists independently | Never use orphanRemoval on Many-to-One |

The deciding phrase is **lifecycle ownership**, not whether Java has a `List`, `Set`, or `@OneToMany` annotation.

## 2. Two different meanings of "owning"

This is the root of many JPA bugs.

### 2.1. Business ownership: who controls lifecycle?

`PurchaseOrder` is treated as the aggregate root. `OrderLine` depends on the order and does not exist independently. This is **business ownership** or *lifecycle ownership*.

It answers: "If an order line is removed from an order, should we keep it, move it to another order, or delete it?"

### 2.2. JPA owning side: who controls the FK?

In a bidirectional relationship:

~~~java
// PurchaseOrder
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;

// OrderLine
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
~~~

`OrderLine.order` is the **owning side** of the link in JPA, because the FK column `order_line.order_id` resides on the child table and is mapped by that field.

`PurchaseOrder.lines` is the **inverse side**, because it uses `mappedBy = "order"`.

### 2.3. There is no contradiction

~~~text
BUSINESS LIFECYCLE                    DATABASE ASSOCIATION

PurchaseOrder                       OrderLine.order
  owns OrderLines                     is the JPA owning side
         |                                   |
         v                                   v
orphanRemoval=true                 order_line.order_id
on Order.lines                     FK pointing to purchase_order.id
~~~

**The parent entity owning the lifecycle does not mean the parent's collection must be the owning side of the JPA association.**

In a standard bidirectional relationship, the parent-side collection can declare `orphanRemoval = true` and `mappedBy`, while the child-side attribute remains the owning side governing the FK.

### 2.4. Three questions to keep separate

1. Is the child entity allowed to exist after losing its parent? → Determines `orphanRemoval`.
2. Which table holds the FK column and which field maps it? → Determines `@JoinColumn` / `mappedBy`.
3. Is the DB allowed to store a null FK or point to a non-existent record? → Determines `NOT NULL`, `FOREIGN KEY`, and deletion policy.

## 3. Designing the Order–OrderLine schema before writing JPA

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE order_line (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(14, 2) NOT NULL,

    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(id),

    CONSTRAINT fk_line_product
        FOREIGN KEY (product_id)
        REFERENCES product(id),

    CONSTRAINT ck_line_quantity
        CHECK (quantity > 0),

    CONSTRAINT ck_line_unit_price
        CHECK (unit_price >= 0)
);

CREATE INDEX idx_order_line_order_id
    ON order_line(order_id);
~~~

Here:

- `order_line.order_id` is a mandatory, non-null FK.
- `order_line.product_id` is a mandatory FK to Product.
- There is no `UNIQUE(order_id)` requirement, because an Order can have multiple lines.
- `PRIMARY KEY(id)` uniquely identifies each OrderLine.
- An index on the FK helps load lines by order or process deletions; indexing is not required by annotations yet matters at scale.
- `ON DELETE CASCADE` is omitted in the base example so JPA-driven deletion policy is illustrated clearly. It can be added in another design, provided interactions are understood.

### 3.1. Where do `nullable = false` and `optional = false` belong?

On the child entity:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
~~~

- `optional = false` describes a mandatory association in JPA metadata.
- `nullable = false` describes a non-nullable join column in JPA-generated schemas.
- `FOREIGN KEY (order_id)` in the database prevents a child from pointing to a non-existent parent.
- `NOT NULL` in the database prevents a child record from living without a parent.

Two Java annotations **do not replace inspecting actual migrations/DDL**. If the DB already exists, editing annotations alone does not guarantee migrations added the constraint.

### 3.2. Why doesn't a non-null FK forbid orphanRemoval?

When a line is removed from an order and `orphanRemoval = true`, the end goal is **deleting the entire OrderLine row**, not leaving the row with `order_id = NULL`.

Expected result:

~~~sql
DELETE FROM order_line WHERE id = 102;
~~~

rather than the final state:

~~~sql
UPDATE order_line SET order_id = NULL WHERE id = 102;
~~~

because that UPDATE statement would violate `NOT NULL`.

JPA providers normally implement orphan removal by deleting the child entity at flush. However, **exact SQL ordering and shape are not a portable contract across all providers/mappings**; test on your actual setup, especially with tight constraints or consecutive replacements.

## 4. Product entity mapping: an independent reference

Minimal example:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    protected Product() {
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
~~~

`Product` exists independently of orders. OrderLines simply reference Product via FK. Never put `CascadeType.REMOVE` on `OrderLine.product` just because you want OrderLine deleted with Order.

## 5. Full mapping: PurchaseOrder as lifecycle owner

~~~java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    @Column(
        name = "order_number",
        nullable = false,
        unique = true,
        length = 40
    )
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status = OrderStatus.DRAFT;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("Order number is required");
        }
        this.orderNumber = orderNumber;
    }

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public OrderLine addLine(
            Product product,
            int quantity,
            BigDecimal unitPrice) {

        requireDraft();

        OrderLine line =
            new OrderLine(this, product, quantity, unitPrice);

        lines.add(line);
        return line;
    }

    public void removeLine(OrderLine line) {
        requireDraft();

        if (line == null || !lines.contains(line)) {
            throw new IllegalArgumentException(
                "Line does not belong to this order"
            );
        }

        lines.remove(line);
        line.detachFromOrder();
    }

    public void confirm() {
        requireDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot confirm an empty order"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only DRAFT orders can be modified"
            );
        }
    }
}
~~~

Illustrative enum:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

Key decisions in `PurchaseOrder`:

1. `@OneToMany(mappedBy = "order")` declares the inverse side and points to the **Java field name** `OrderLine.order`.
2. `cascade = ALL` allows persistence operations from parent to propagate to child components in the dependent lifecycle model.
3. `orphanRemoval = true` instructs deleting order lines detached from the containing relationship rather than retaining orphaned lines.
4. `lines` initializes empty; in DRAFT phase, an order may have no lines yet. The "at least one line" rule is enforced in `confirm()`.
5. `addLine` and `removeLine` are business APIs, preventing callers from arbitrarily mutating the list.
6. `@Version` on PurchaseOrder supports optimistic locking when the Order entity itself is updated; if additional conflict protection on the collection across multiple transactions is needed, verify the actual locking strategy.
7. No cascade is configured from PurchaseOrder to Product: Product is only referenced indirectly via OrderLine.

### 5.1. Do not expose a setter for the entire collection

This API style is error-prone:

~~~java
public void setLines(List<OrderLine> newLines) {
    this.lines = newLines;
}
~~~

When an entity is managed, the collection may be wrapped by the provider to track changes. Replacing the reference wholesale can break orphanRemoval or collection tracking, especially in providers like Hibernate.

Instead of replacing the collection, provide operations mutating **the managed collection instance** through helpers:

~~~java
order.addLine(product, 2, price);
order.removeLine(existingLine);
~~~

If synchronizing a list from a request DTO, compute which lines to add, update, and remove; never assign a raw `new ArrayList<>(dtoLines)` onto the persistence field.

## 6. OrderLine entity mapping: the foreign-key owning side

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
@Table(name = "order_line")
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

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    OrderLine(
            PurchaseOrder order,
            Product product,
            int quantity,
            BigDecimal unitPrice) {

        this.order = Objects.requireNonNull(order, "order");
        this.product = Objects.requireNonNull(product, "product");

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid unit price"
            );
        }

        this.quantity = quantity;
        this.unitPrice = unitPrice;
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

    void detachFromOrder() {
        // Only call via PurchaseOrder.removeLine().
        // Detached entity is expected to be deleted by orphanRemoval.
        this.order = null;
    }
}
~~~

`OrderLine.order` configuration controlling the FK:

~~~text
PurchaseOrder.lines
  @OneToMany(mappedBy="order", orphanRemoval=true)
          |
          | inverse side
          v
OrderLine.order
  @ManyToOne(optional=false)
  @JoinColumn(name="order_id", nullable=false)
          |
          | owning side
          v
order_line.order_id
  NOT NULL + FOREIGN KEY
~~~

Both `OrderLine.order` and `OrderLine.product` are `@ManyToOne`, yet they carry **different lifecycle meanings**. `order` links to the containing parent; `product` references a shared entity.

### 6.1. Does setting the order field to null on detach conflict with optional=false?

Inside `removeLine`, after removing from the collection, `line.detachFromOrder()` sets the `order` field to null to represent in memory that the line no longer belongs to any order.

This is an **intermediate state of an entity about to be deleted**, not a final state the application wants persisted as a row with a null FK. When handling orphans, the provider is expected to delete the child entity at flush per mapping.

Nevertheless:

- Do not call `detachFromOrder()` directly on an OrderLine still inside `order.lines`.
- Do not keep a detached entity as a managed object to continue saving or transfer to another parent.
- Do not attempt to flush a null-FK change first and decide on deletion later if the mapping does not handle orphans as expected.
- Verify the provider's SQL against a schema with `NOT NULL`; exact SQL ordering is not something the application should blindly depend on.

If a specific mapping/provider has trouble with deletion ordering, choose an explicit deletion operation, sync the relationship in memory, and call `entityManager.remove(managedLine)` per design; never drop FK constraints to hide errors.

## 7. Bidirectional helpers: adding and removing must stay synchronized

An important JPA principle: for bidirectional relationships, **the application is responsible for keeping both sides consistent in memory**.

### 7.1. Adding properly

~~~java
public OrderLine addLine(
        Product product, int quantity, BigDecimal price) {

    OrderLine line = new OrderLine(this, product, quantity, price);
    lines.add(line);
    return line;
}
~~~

Result:

~~~text
order.lines.contains(line) == true
line.getOrder() == order
~~~

The provider uses `line.order` to determine the `order_id` FK.

### 7.2. Wrong add: updating only the inverse collection

~~~java
OrderLine line = ...;

order.getMutableLines().add(line);
// line.order stays null or points to another order.
~~~

If the owning side is not updated, JPA may fail to write the right FK, causing a NOT NULL violation or a link mismatched from expectations.

Merely appearing in a Java collection does not tell the DB which order the entity belongs to.

### 7.3. Removing properly

~~~java
public void removeLine(OrderLine line) {
    if (!lines.remove(line)) {
        throw new IllegalArgumentException("Line not found");
    }

    line.detachFromOrder();
}
~~~

Expected final outcome:

~~~text
order.lines no longer contains line
line.order == null (in memory, pending deletion)
corresponding order_line row is DELETEd on flush
~~~

### 7.4. Wrong remove: modifying only the owning side

~~~java
line.detachFromOrder();
// order.lines still contains line.
~~~

This is an inconsistent object graph state. With a `NOT NULL` FK, trying to sync the association to null can cause an error, and the provider is under no obligation to infer intent to remove from the parent's collection while the collection still holds the element.

To declare `@OneToMany` orphan status, mutate the containing relationship in a way JPA tracks, while simultaneously syncing the owning side.

### 7.5. A good domain method does not need a public mutable collection

Example exposing a read-only view:

~~~java
public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}
~~~

External code can iterate lines yet cannot arbitrarily call `clear()`, `remove()`, or `add()` to break invariants. Modifying OrderLine contents should go through methods enforcing DRAFT/CONFIRMED state rules.

If the UI sends a new list, the service should **reconcile IDs and operate element by element**, rather than using a setter to replace the entire collection.

## 8. `orphanRemoval` and `CascadeType.REMOVE` are not the same

These two mechanisms often appear together yet trigger under different circumstances.

### 8.1. `CascadeType.REMOVE` when deleting parent

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
~~~

If the application calls:

~~~java
entityManager.remove(order);
~~~

`CascadeType.REMOVE` requests propagating the remove operation to OrderLines in the association per cascade rules.

However, if you only remove one line from the collection **without removing Order**, `CascadeType.REMOVE` alone does not express deleting the detached child entity.

### 8.2. `orphanRemoval = true` when detaching child

~~~java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

If an existing OrderLine is removed from the containing relationship, JPA applies remove to the orphaned entity at flush under `orphanRemoval` semantics.

With `@OneToOne` or `@OneToMany` having `orphanRemoval`, a remove operation on the source also removes targets per specification rules; declaring `CascadeType.REMOVE` separately just to delete targets when deleting the parent is not strictly required. Still, other cascades like PERSIST/MERGE remain separate decisions.

### 8.3. Comparison table

| Action | Only `cascade=REMOVE` | Only `orphanRemoval=true` |
|---|---|---|
| `entityManager.remove(parent)` | Propagates remove to children | Children removed per orphan removal semantics |
| Remove child from collection while parent lives | Does not automatically mean deleting child | **Orphaned child is removed** |
| Set `parent.profile=null` in one-to-one | Not sufficient to delete via cascade REMOVE alone | Can delete the detached profile |
| Persist parent along with new children | No, unless PERSIST cascade is present | Orphan removal itself does not replace cascade PERSIST |
| Transfer child to another parent | Does not resolve lifecycle | Must not be assumed a safe orphan move |
| Delete shared Product | Can be dangerous if cascade REMOVE is misplaced | OrphanRemoval does not apply on Many-to-One |

### 8.4. Why is `cascade = ALL` often paired with orphanRemoval?

In a model where OrderLine depends wholly on PurchaseOrder, we usually want to:

- Persist Order together with new lines.
- Merge appropriately if working with detached graphs.
- Remove lines when removing Order.
- Remove individual lines when removed from Order.

Hence:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

is a common choice. Yet `ALL` is not a magic incantation; decide whether every cascade operation truly fits the real lifecycle. If you only want a subset, choose `PERSIST` and `MERGE` or suitable options instead of `ALL`.

## 9. Coordinating orphanRemoval with NOT NULL FKs

### 9.1. Do not leave orphans in a final state

With schema:

~~~sql
order_id BIGINT NOT NULL REFERENCES purchase_order(id)
~~~

a surviving order line with a null `order_id` is invalid.

There are two different business use cases:

**Use case A: delete an order line from the order.**

~~~text
Before: OrderLine #102, order_id=10
After:  No OrderLine #102
~~~

This goal aligns with `orphanRemoval`.

**Use case B: detach an order line from the order while keeping it as an independent draft.**

~~~text
Before: OrderLine #102, order_id=10
After:  OrderLine #102, order_id=NULL
~~~

Use case B is **incompatible** with a NOT NULL FK; if genuinely needed, change the domain model and schema. Do not enable orphanRemoval for B because it will delete rather than keep the child.

### 9.2. Is FK `ON DELETE CASCADE` required?

Not mandatory. You can keep the DB's default `NO ACTION`/`RESTRICT` FK and let the ORM delete children before parent.

Expected SQL example:

~~~sql
BEGIN;

DELETE FROM order_line WHERE id = 101;
DELETE FROM order_line WHERE id = 102;
DELETE FROM purchase_order WHERE id = 10;

COMMIT;
~~~

The provider may use batching, different SQL, or an equivalent ordering. When the schema rejects deleting a parent before children are deleted, the ORM needs valid mappings/operations to satisfy constraints.

### 9.3. FK constraints as the last line of defense

When other JDBC code directly deletes an Order:

~~~sql
DELETE FROM purchase_order WHERE id = 10;
~~~

if the FK lacks `ON DELETE CASCADE` and child lines remain, the database normally rejects the command. Java-side `orphanRemoval` **does not run** for direct write paths bypassing EntityManager.

That may be the desired behavior: permitting deletions only through designed business workflows. If multiple systems are allowed to hard-delete via SQL, unify the DB-level deletion policy.

## 10. How does `ON DELETE CASCADE` differ from orphanRemoval?

The database can declare:

~~~sql
CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES purchase_order(id)
        ON DELETE CASCADE
);
~~~

When directly deleting a parent row, the DB deletes referencing child rows per FK behavior.

However:

- **`orphanRemoval`:** JPA detects a child entity leaving a tracked association and applies remove.
- **`CascadeType.REMOVE`:** JPA propagates remove from source entity to target entities.
- **`ON DELETE CASCADE`:** Database deletes child rows when the FK parent is deleted, even if the delete statement originates outside JPA.

### 10.1. DB cascade does not auto-trigger orphan removal when only mutating a collection

If the parent remains alive while a line is removed from `order.lines`, `ON DELETE CASCADE` on the FK has no trigger condition; the parent row still exists.

You must delete the child via JPA `orphanRemoval` or an explicit remove command.

### 10.2. JPA callbacks and persistence context

When the DB automatically deletes rows via `ON DELETE CASCADE`, the JPA provider does not necessarily know individual child entities were deleted if rows vanished outside ORM-coordinated removal. Lifecycle callbacks, caches, and managed states may not stay synchronized as when calling `entityManager.remove(child)`.

Therefore, never enable both mechanisms without a clear policy covering:

- Who is responsible for deletion on the normal path?
- Are there critical entity listeners/callbacks?
- Does the second-level cache need invalidation?
- Do other systems read/delete directly in the DB?
- Do schema migrations accurately describe the behavior?

If the provider offers extensions integrating DB cascades, consult documentation for that exact provider/version rather than treating it as a portable `orphanRemoval` feature.

## 11. When orphans are deleted: Flush, not immediately upon `remove`

Suppose:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

order.removeLine(line);
~~~

Right after calling `removeLine`:

- The Java collection no longer contains `line`.
- The provider may record the relationship change.
- SQL `DELETE` **may not have executed yet**.
- The transaction has not necessarily committed.

At:

~~~java
em.flush();
~~~

JPA synchronizes pending changes in the transaction, including orphan deletion per mapping.

After:

~~~java
tx.commit();
~~~

if commit succeeds, deletion is confirmed. On rollback, the database can preserve the OrderLine row as before the transaction.

### 11.1. State diagram

~~~text
Persistent OrderLine
          |
          v
Removed from Order.lines
          |
          v
In memory: detached from collection
In DB: row may still exist
          |
          v
FLUSH
          |
          v
DELETE order_line ...
          |
      +---+---+
      |       |
   COMMIT   ROLLBACK
      |       |
      v       v
  Row gone  Row may
  for good  still exist
            as before
~~~

SQL sent at flush is not yet committed data visible to other transactions.

### 11.2. `FlushModeType.AUTO` and `COMMIT`

When in `AUTO`, a JPQL query may be affected by orphan deletions; JPA must uphold query semantics per flush-mode rules, potentially flushing before the query.

When in `COMMIT` without flushing, the specification **does not guarantee** pending changes affect query results before commit. If a query relies on deletion results, flush explicitly within the appropriate transaction.

Do not use `FlushModeType.COMMIT` to infer that an orphan "has not been deleted yet" or "was definitely deleted."

## 12. Caution when moving an orphan to another parent

Suppose Line #102 belongs to Order #10. The user wants to move the line to Order #20.

One idea:

~~~java
order10.removeLine(line);
order20.addExistingLine(line);
~~~

Yet `order10.lines` has `orphanRemoval = true`. Once the line is removed, it may be scheduled for removal. **The JPA specification does not permit applications to rely on reassigning an orphaned entity to another association and expecting it to be "rescued" portably.**

With orphanRemoval, applications **must not reassociate an orphaned entity** or try to re-persist it as part of changing parents.

### 12.1. When should orphanRemoval not be used?

If business rules require that:

- An OrderLine can move to another order keeping the same identity.
- An Employee can transfer Departments.
- A Task can move Projects.
- An Address can be shared and change owners.

then **that relationship is no longer an exclusive lifecycle-owning relationship** in the way `orphanRemoval` is meant to be used. Consider:

- Not enabling `orphanRemoval`.
- Having a parent-transfer operation updating the owning FK and both collections in the same transaction.
- Defining nullable vs. mandatory FKs per business rules.
- Protecting consistency and concurrency in the DB.

### 12.2. If business rules allow "moving" information without keeping identity

For OrderLine, you can design "copy line to another order":

1. Create a **new** OrderLine on Order #20 with the corresponding Product, quantity, and unitPrice.
2. Remove the old OrderLine from Order #10 so orphanRemoval deletes the old record.
3. Treat this as **a new line with a new ID**, not reparenting the same entity.
4. If history/auditing is needed, record source–target links using appropriate business metadata.

This is a different business operation from updating the FK on the same row; confirm requirements before choosing.

## 13. Unidirectional one-to-many and join tables: do not guess where the FK lives

Not every `@OneToMany` stores FKs the same way.

### 13.1. Unidirectional with a join table

A unidirectional `@OneToMany` without `mappedBy` can use a join table by default mapping or explicit configuration.

Example:

~~~java
@Entity
public class Team {

    @Id
    private Long id;

    @OneToMany(orphanRemoval = true)
    @JoinTable(
        name = "team_member",
        joinColumns = @JoinColumn(name = "team_id"),
        inverseJoinColumns = @JoinColumn(name = "member_id")
    )
    private List<TeamMember> members = new ArrayList<>();
}
~~~

Diagram:

~~~text
team
   id
    |
    v
team_member
   team_id (FK)
   member_id (FK)
    |
    v
team_member_entity
   id
~~~

In this design, links are stored via a **join table**. Removing from the collection affects join-table rows; if orphanRemoval is enabled and TeamMember is genuinely a dependent entity, there is also a requirement to delete the orphaned TeamMember entity.

Appropriate unique constraints are needed to enforce that each TeamMember belongs to at most one Team if it is truly one-to-many rather than many-to-many in disguise.

### 13.2. Unidirectional using an FK on the child table

A unidirectional `@OneToMany` can also be configured with `@JoinColumn` on the collection:

~~~java
@OneToMany(orphanRemoval = true)
@JoinColumn(name = "team_id", nullable = false)
private List<TeamMember> members;
~~~

In this case, JPA can manage the FK on the child table through the collection mapping, instead of a `TeamMember.team` field on the child (since there is no reverse direction).

Differences from the bidirectional Order–OrderLine example:

- No `mappedBy`.
- No `@ManyToOne Team` on the child entity in this mapping style.
- The collection side controls the link per mapping structure.
- SQL for persist/remove may differ; test with NOT NULL and appropriate ID generators.

### 13.3. When the child needs to know its parent, bidirectional is usually clearer

If business logic needs `line.getOrder()` and the DB has column `order_line.order_id`, configuring:

~~~java
// Parent
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;

// Child
@ManyToOne(optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
~~~

clearly expresses the owning FK, bidirectional navigation, and lifecycle.

Never add `mappedBy` together with `@JoinColumn` on the inverse side as if both sides owned the FK; pick **one consistent ownership mechanism**.

## 14. One-to-one relationships: orphan removal and UNIQUE foreign keys

Another requirement:

> An account has at most one advanced security settings record. The settings record exists only with the account and must be deleted when the account removes it.

The schema has a separate FK and UNIQUE constraint:

~~~sql
CREATE TABLE customer_account (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE
);

CREATE TABLE account_settings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE,
    two_factor_enabled BOOLEAN NOT NULL,

    CONSTRAINT fk_settings_account
        FOREIGN KEY (account_id)
        REFERENCES customer_account(id)
);
~~~

`account_id` is both an FK and UNIQUE, ensuring each Account has **at most one** Settings.

### 14.1. Parent side

~~~java
@Entity
@Table(name = "customer_account")
public class CustomerAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountSettings settings;

    protected CustomerAccount() {
    }

    public void addSettings() {
        if (settings != null) {
            throw new IllegalStateException(
                "Settings already exist"
            );
        }
        settings = new AccountSettings(this);
    }

    public void removeSettings() {
        if (settings != null) {
            settings.detachFromAccount();
            settings = null;
        }
    }
}
~~~

### 14.2. Child owning side

~~~java
@Entity
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true
    )
    private CustomerAccount account;

    @Column(name = "two_factor_enabled", nullable = false)
    private boolean twoFactorEnabled;

    protected AccountSettings() {
    }

    AccountSettings(CustomerAccount account) {
        this.account = Objects.requireNonNull(account);
    }

    void detachFromAccount() {
        this.account = null;
    }
}
~~~

Here:

- `CustomerAccount.settings` is the inverse side yet has `orphanRemoval=true`.
- `AccountSettings.account` holds the FK and is the owning side.
- When Settings is removed from Account, the Settings entity is expected to be deleted.
- `UNIQUE(account_id)` enforces 1:1 cardinality in the DB.
- `NOT NULL` prevents Settings from existing independently.
- Both sides must be synced and operations kept inside a transaction.

### 14.3. Replacing Settings with a new instance in the same transaction

An error-prone scenario:

~~~java
account.removeSettings();
account.addSettings();

em.flush();
~~~

Within one transaction, the provider may need to delete the old Settings and insert the new Settings with **the exact same `account_id` value**. If SQL INSERT runs before DELETE or entity identity/constraints collide, `UNIQUE(account_id)` can fail.

Do not assume every provider orders replacement operations the way the application expects.

**If only changing configuration values**, the best approach is usually **updating the existing Settings entity**, rather than deleting and recreating to keep the same one-to-one link.

If the business genuinely needs to replace the instance:

1. Design a dedicated replacement method.
2. Account for DELETE and INSERT ordering on the unique FK.
3. A flush after deletion before adding the new one may be needed, if model and provider support it.
4. Never reuse an object marked for removal as a new entity.
5. Test persistence context handling, unique constraints, and transactions.

## 15. One-to-One sharing a primary key with `@MapsId`

Another variant without a separate ID column on Settings:

~~~sql
CREATE TABLE account_settings (
    account_id BIGINT PRIMARY KEY
        REFERENCES customer_account(id),
    two_factor_enabled BOOLEAN NOT NULL
);
~~~

Here `account_settings.account_id` is both PK and FK.

Child mapping:

~~~java
@Entity
@Table(name = "account_settings")
public class AccountSettings {

    @Id
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private CustomerAccount account;

    protected AccountSettings() {
    }

    AccountSettings(CustomerAccount account) {
        this.account = account;
    }
}
~~~

Parent mapping:

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountSettings settings;
~~~

`@MapsId` lets Settings derive its identity from Account. `orphanRemoval` still describes deleting the component removed from the relationship.

### 15.1. Why does replacement require even greater caution?

If old Settings had `id = 20` and Account has ID 20, a new Settings created for that Account must also carry ID 20. Deleting the old entity and persisting a new entity with the same identity in **the same persistence context** can cause entity state or SQL ordering conflicts.

Therefore, when using a shared PK:

- Prefer updating the existing Settings.
- Delete Settings outright only when business rules genuinely demand it.
- If deleting and recreating with the same identity is needed, explicitly design transaction/persistence context boundaries and test on your provider.
- Do not mistake `@MapsId` for a mechanism that automatically "swaps old entity for new entity."

## 16. `@ManyToMany` case: do not use orphanRemoval

`orphanRemoval` is an attribute of `@OneToOne` and `@OneToMany`, **not an option on `@ManyToMany`**.

Example:

~~~java
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
~~~

When a Student drops a Course, the goal is usually deleting the **link row** in `student_course`, not deleting the Course entity still used by many other Students.

Using cascade REMOVE from Student to Course in `@ManyToMany` is usually dangerous, as it may ask to delete shared Courses.

### 16.1. If the link has its own lifecycle, use an intermediate entity

For example, student course enrollment with enrollment time and grade:

~~~text
Student (1) --- (N) Enrollment (N) --- (1) Course
                        |
                        +-- enrolledAt
                        +-- status
                        +-- finalGrade
~~~

`Enrollment` may be a Student-dependent entity or have an independent lifecycle per rules. If "unenroll" means deleting the Enrollment completely, `@OneToMany(orphanRemoval=true)` from Student to Enrollment can fit, **provided Enrollment is not transferred/shared independently**.

Course remains a shared referenced entity and must not be deleted along with Enrollment.

### 16.2. Do not turn N:N relationships into deleting shared entities

Even if both collections use Sets and remove helpers on both sides, that only represents **unlinking** two independent entities. It does not make either entity an orphan to delete.

## 17. OrphanRemoval does not apply arbitrarily to new, detached, or removed entities

The JPA specification defines `orphanRemoval` semantics in the context of properly managed entities. For target entities in **new**, **detached**, or **removed** states, do not rely on orphanRemoval as a portable deletion mechanism identical to an existing managed child.

### 17.1. New unpersisted entity

~~~java
PurchaseOrder order = new PurchaseOrder("ORD-001");

OrderLine newLine = order.addLine(
    product, 2, new BigDecimal("100000.00")
);

order.removeLine(newLine);

// Order is persisted only afterward.
em.persist(order);
~~~

If the line was never persisted and was removed before Order was persisted, do not expect a SQL DELETE for a line that never had a DB row. `orphanRemoval` is not a generic "undo persisted insert" across all transient states.

### 17.2. Detached entity

~~~java
PurchaseOrder order = ...; // Already detached.
order.removeLine(existingDetachedLine);
~~~

Mutating a detached graph does not automatically change the DB immediately. Subsequently calling `merge(order)` involves complex cascade, identity, and collection-reconciliation rules; never assume a trimmed detached graph always deletes orphans identically across every provider and state.

For APIs editing child lists, a more controllable approach is:

1. Open a transaction.
2. Load managed Order by ID.
3. Locate managed OrderLines belonging to Order.
4. Use the DTO to add/edit/remove through helpers.
5. Commit transaction.

Never accept a client-sent entity graph and `merge()` the whole thing without checking ownership and edit permissions.

### 17.3. Already removed entity

If a child has had `em.remove(child)` called or been marked removed, stop treating it as an entity "changing parents" or arbitrarily re-persisting it. That is a different lifecycle, and `orphanRemoval` does not restore an entity to managed/persistent state like a fresh object.

## 18. When to delete explicitly with EntityManager.remove?

OrphanRemoval is not always the sole choice.

Example of a delete-OrderLine-by-ID use case:

~~~java
@Transactional
public void deleteLine(Long orderId, Long lineId) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    OrderLine line = order.getLines()
        .stream()
        .filter(candidate -> lineId.equals(candidate.getId()))
        .findFirst()
        .orElseThrow(() ->
            new IllegalArgumentException("Line not in order")
        );

    order.removeLine(line);
}
~~~

With an orphanRemoval association, simply removing via the helper expresses the intent to delete the child entity per the model.

In a model **not using orphanRemoval**, deleting a child may require the service to do:

~~~java
order.detachLineWithoutOrphanRemoval(line);
em.remove(line);
~~~

Yet ensure:

- Child is managed.
- Both sides of the relationship are synchronized per design.
- Entity is no longer held in the parent's collection.
- Transaction is valid.
- Provider executes DELETE compatibly with FKs/constraints.

There is no need to call `em.remove(line)` **a second time** after orphanRemoval already handled it "just to be sure," unless there is a verified technical reason. Mixing both mechanisms unnecessarily makes logic harder to follow.

## 19. Bulk line deletions and performance

If an Order has 10,000 lines and the entire order is deleted, cascade/orphanRemoval may require the provider to manage many child entities. SQL may consist of many DELETE statements or batches depending on provider/configuration.

### 19.1. Avoid loading the entire collection just to delete one line unnecessarily

If a user only wants to delete `lineId`, loading all of `order.lines` can consume excessive memory. You can use a conditional query for the child entity:

~~~java
OrderLine line = em.createQuery(
        "SELECT l FROM OrderLine l " +
        "WHERE l.id = :lineId " +
        "AND l.order.id = :orderId",
        OrderLine.class
    )
    .setParameter("lineId", lineId)
    .setParameter("orderId", orderId)
    .getResultStream()
    .findFirst()
    .orElseThrow(() ->
        new IllegalArgumentException("Line not found")
    );
~~~

Then choose a deletion strategy **preserving object graph consistency**:

- If Order is already managed and its collection loaded, use Order's helper to remove from the collection.
- If using `em.remove(line)` directly, ensure managed collections do not hold stale references if reused in the same context.
- If the Order collection is not loaded, structure the service to work with the managed child/owner and define how context sync is handled before reuse.
- For large counts, consider batching/chunking while preserving transaction atomicity requirements.

### 19.2. Bulk JPQL DELETE does not trigger standard lifecycle

Example:

~~~java
int deleted = em.createQuery(
    "DELETE FROM OrderLine l WHERE l.order.id = :orderId"
)
.setParameter("orderId", orderId)
.executeUpdate();
~~~

Bulk delete executes directly against the database and **does not run per-managed-entity removal like standard orphanRemoval/entity cascades**. Nor does it auto-update an already loaded `order.lines` in the persistence context.

Therefore, if choosing bulk delete, understand clearly:

- Entity callbacks and entity-level cascades can be skipped.
- The persistence context may hold OrderLines already deleted in the DB.
- FKs from other tables to OrderLine still apply and can fail bulk delete.
- `flush()` before bulk DML and `clear()`/refresh/reload afterward may be needed.
- `clear()` detaches entities; unflushed pending changes can be lost.

Never treat bulk DELETE as an unconditional optimization for models with complex lifecycles/auditing.

## 20. OrphanRemoval and updating collections from DTOs

An API receives a payload:

~~~json
{
  "orderId": 10,
  "lines": [
    {"id": 101, "quantity": 3},
    {"productId": 202, "quantity": 1}
  ]
}
~~~

Suppose the DB currently has Line #101 and #102. The payload intends to:

- Keep Line #101, updating quantity.
- Delete Line #102 from the order.
- Add a new line referencing Product #202.

An implementation should NOT do:

~~~java
order.setLines(mapDtoToNewEntities(request.lines()));
~~~

because it can:

- Lose Line #101's identity.
- Replace the persistent collection wrapper.
- Cause duplicate PKs or detached entities.
- Trigger unnecessary deletes and re-inserts.
- Bypass ownership/order-state validation.

A better workflow:

~~~text
Transaction begins
        |
        v
Load managed PurchaseOrder
        |
        v
Verify order belongs to user and is in DRAFT state
        |
        v
Read existing managed OrderLines
        |
        +-- ID present in DTO: edit allowed fields
        |
        +-- ID absent from DTO: order.removeLine(line)
        |
        +-- New item: order.addLine(product, qty, price)
        |
        v
Flush/commit per transaction boundary
~~~

### 20.1. Distinguish "list omitted" from "empty list sent"

In a PATCH API:

- Absent `lines` field can mean "do not modify lines."
- `lines: []` can mean "delete all lines."
- `lines: null` must be explicitly defined as valid or invalid.

Do not let a DTO mapping framework turn all three states into an empty collection and accidentally orphan-delete all data.

### 20.2. Do not trust client-sent child IDs

When the request supplies `lineId`, the service must confirm that the line genuinely belongs to the Order being edited. Never just call:

~~~java
OrderLine line = em.find(OrderLine.class, lineId);
em.remove(line);
~~~

while skipping checks for `line.order.id == orderId` and caller permissions. Otherwise, the API could delete lines belonging to another order.

## 21. OrphanRemoval in composite-key relationships

An OrderLine may use a composite key, such as:

~~~text
(order_id, line_number)
~~~

In this case, `order_id` is part of the child's primary key, not merely a regular FK.

An advanced mapping might use `@EmbeddedId` and `@MapsId("orderId")`. Then:

- Line's identity embeds Order's ID.
- Moving a line to another Order means changing its **primary key**.
- Reparenting a managed entity is even less appropriate.
- Orphan removal expresses deleting a line that no longer belongs to the order, not transferring a PK.
- If "moving a line" is needed, it usually must be treated as creating a new record with a new identity and deleting the old record.

Do not default to composite keys simply because lines have sequence numbers. If line numbers are frequently reordered, putting them in the PK adds identity-update overhead. You can use a separate technical PK and a `UNIQUE(order_id, line_number)` constraint if business rules allow.

## 22. Concurrency: OrphanRemoval does not replace locking

Suppose two requests concurrently modify the same DRAFT order:

~~~text
Transaction A                        Transaction B
----------------------------------   ----------------------------------
Load Order #10 with Lines #101,#102  Load Order #10 with Lines #101,#102
A removes Line #102                  B edits quantity of Line #102
A flushes DELETE                     B flushes UPDATE
A commits                            B may hit lock/stale row error
~~~

The result depends on isolation, versioning, and commit timing. `orphanRemoval` by itself **does not resolve concurrent conflicts** between delete and edit operations.

### 22.1. Optimistic locking

`@Version` can be declared on OrderLine:

~~~java
@Version
@Column(name = "version", nullable = false)
private long version;
~~~

When the provider executes UPDATE/DELETE with optimistic locking, conflicts can be detected via version or affected row counts. If Order is the aggregate root and all collection edits must be serialized under a shared version, explicitly design optimistic locking at the Order level and verify how the provider versions collection changes.

Do not assume removing a child on an inverse collection always increments the parent's version in every mapping/provider. Under strict contention requirements, intentionally lock the parent with `LockModeType.OPTIMISTIC_FORCE_INCREMENT` or a suitable mode, and test.

### 22.2. Deleting and adding with the same business key

Suppose an order has a constraint:

~~~sql
UNIQUE (order_id, product_id)
~~~

meaning a Product can appear at most once per Order.

Within the same transaction:

~~~java
order.removeLine(oldLineForProduct);
order.addLine(product, 1, price);
~~~

If the provider executes the new INSERT before DELETING `oldLine`, `UNIQUE(order_id, product_id)` can fail.

Remedies depend on business rules:

- If only changing quantity/price, **update the existing line**.
- If replacing the instance is needed, explicitly control delete-then-add ordering; an intermediate flush may be needed.
- Never drop the unique constraint just to dodge ordering errors and sacrifice the invariant.
- Never reuse an already orphaned managed entity as if it were a new entity.

### 22.3. Soft delete and unique constraints

If a system retains history via soft delete, active-record UNIQUE constraints may need special design (e.g., partial unique indexes on supporting DBs). Physical orphanRemoval does not automatically become soft delete; pick a different business model or a clearly supported extension.

## 23. OrphanRemoval does not automatically support soft delete

Some systems must never physically delete OrderLines due to audit, accounting, or legal requirements.

Instead of:

~~~java
@OneToMany(orphanRemoval = true)
private List<OrderLine> lines;
~~~

you may need to keep the row and mark it:

~~~java
public void cancelLine() {
    this.status = LineStatus.CANCELLED;
}
~~~

An application may store adjustment events or versioned order lines instead of deleting records.

If using Hibernate-specific soft-delete mappings or SQL interceptors, understand their impact on:

- Orphan removal.
- Entity callbacks.
- Unique constraints.
- Queries filtering active records.
- FK relationships.
- Auditing/versioning.
- Recoverability.

**Portable JPA orphanRemoval expresses entity removal**, not "set `deleted=true`" by default. When business rules require history retention, do not enable orphanRemoval expecting Hibernate/JPA to automatically preserve all data.

## 24. Do not use orphanRemoval for immutable historical data

An issued invoice usually must be preserved completely:

~~~text
Invoice #2026-001
  +-- InvoiceLine #1
  +-- InvoiceLine #2
~~~

If a user "edits an invoice" by removing a line and orphanRemoval automatically deletes the historical row, the application can violate accounting rules.

Alternative models:

- Disallow editing issued Invoices.
- Issue credit notes or adjustment records.
- Version invoices.
- Soft-cancel a line while keeping audit records as required.
- Allow edits in DRAFT status, while blocking remove operations in the domain once transitioned to ISSUED.

Key takeaway: **orphanRemoval is a deletion policy**, not just a collection-cleanup helper. It must reflect what is allowed to vanish from history.

## 25. Tracking SQL and transactions when debugging orphanRemoval

If `order.removeLine(line)` is called yet the row is not deleted, inspect each layer:

### 25.1. Is the entity managed?

If Order is detached or created outside a transaction and never merged/persisted properly, editing the collection is purely a Java mutation, unsynchronized by JPA.

### 25.2. Is a transaction active?

Calling flush with changes requiring a DB transaction without an active transaction can throw `TransactionRequiredException`. With Spring, confirm the `@Transactional` method is invoked through the configured proxy/interceptor.

### 25.3. Is the mapping pointing to the right association?

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
~~~

requires the child to have:

~~~java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

`mappedBy = "order"` is the **Java property name**, not the `order_id` column name.

### 25.4. Is code mutating the managed collection?

If assigning a new list or mutating only the child's field without mutating the parent's collection, the provider may not receive the expected orphan signal.

### 25.5. Did flush or commit actually happen?

Seeing no SQL DELETE before flush is not a bug. If flush/commit ran yet the row remains, check transaction/rollback logs and SQL.

### 25.6. Is a DB constraint blocking deletion?

For example, a `shipment_line` table still has an FK pointing to `order_line.id` with a restrict rule. Deleting OrderLine can be rejected by the DB until deeper dependent data is handled appropriately.

Orphan removal at one level does not automatically delete every entity referencing the child from elsewhere.

### 25.7. Is bulk SQL or native SQL interfering?

A bulk DELETE may delete a row while the persistence context keeps the stale entity. Conversely, a cache or query inside an older transaction snapshot can make an observer think the row was not deleted.

Check in a fresh transaction/persistence context when verifying committed data.

## 26. Integration test: verifying orphan deletion in the DB

To verify mappings against a real database, structure tests with two separate transactions or two independent persistence contexts.

### 26.1. Test adding then removing a line

Test structure:

~~~java
@Test
void removingLineDeletesRowAfterCommit() {
    Long orderId;
    Long lineId;

    // Transaction 1: create data and commit.
    {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Product product =
                em.find(Product.class, existingProductId);

            PurchaseOrder order =
                new PurchaseOrder("ORD-TEST-001");

            OrderLine line = order.addLine(
                product, 2, new BigDecimal("99000.00")
            );

            em.persist(order);
            em.flush();

            orderId = order.getId();
            lineId = line.getId();

            tx.commit();
        } finally {
            em.close();
        }
    }

    // Transaction 2: remove line via helper then commit.
    {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            PurchaseOrder order =
                em.find(PurchaseOrder.class, orderId);

            OrderLine line =
                order.getLines().stream()
                    .filter(l -> lineId.equals(l.getId()))
                    .findFirst()
                    .orElseThrow();

            order.removeLine(line);
            tx.commit();
        } finally {
            em.close();
        }
    }

    // Fresh context to verify committed state.
    {
        EntityManager em = emf.createEntityManager();
        try {
            assertNull(em.find(OrderLine.class, lineId));
            assertNotNull(em.find(PurchaseOrder.class, orderId));
        } finally {
            em.close();
        }
    }
}
~~~

This illustrates integration test structure, assuming `existingProductId` belongs to a pre-existing fixture and JUnit dependencies/assertions are configured. Production patterns should handle rollback in catch blocks before closing; the test focuses on two commit points and an independent re-read.

### 26.2. Testing NOT NULL FK

Creating an OrderLine that attempts to exist without an Order must be rejected by entity policies and DB constraints. Beyond checking constructor exceptions, verify the DB actually has `order_id NOT NULL` and the FK.

### 26.3. Testing parent deletion

Create an Order with two OrderLines, commit, then call `em.remove(order)` in a new transaction. Verify:

- Order is deleted if business rules allow.
- Dependent lines are deleted per cascade/orphanRemoval mapping.
- Product continues to exist.
- No FK violations occur.
- No orphaned rows remain.

### 26.4. Testing rollback after flush

~~~java
tx.begin();

order.removeLine(line);
em.flush();     // May have executed DELETE.

tx.rollback();  // Cancels DELETE in transaction.

EntityManager verify = emf.createEntityManager();
// Read in fresh context, appropriate transaction:
// Row remains if deletion happened only in rolled-back transaction.
~~~

Never verify rollback using `em.find()` directly inside a context that endured remove operations and rollback; open a fresh context to avoid misreading managed state.

### 26.5. Testing one-to-one constraints

For AccountSettings:

- Never allow two Settings for the same Account.
- Removing Settings must delete the dependent entity.
- Deleting Account must follow the Settings deletion policy.
- Replacing Settings in the same transaction must handle UNIQUE conflicts if any.
- With `@MapsId`, Settings' ID must equal Account's ID when persisted properly.

### 26.6. Testing with real provider and DB

A simple H2 test may not surface all differences in SQL ordering, deferred constraints, FK actions, and isolation of PostgreSQL/MySQL/Oracle. If logic depends on delete behavior and UNIQUE constraints, run integration tests against the production-equivalent DB/dialect.

## 27. Summary table of common errors

| Symptom | Possible cause | Remedy |
|---|---|---|
| Removed from collection yet FK unchanged | Bidirectional relationship failed to sync owning side; or entity unmanaged | Use helper syncing both sides inside transaction |
| Setting `mappedBy = "order_id"` fails | Used SQL column name instead of Java field name | Change to `mappedBy = "order"` |
| DB reports `NOT NULL violation` when detaching child | Provider trying to save null FK, child not handled as orphan, or wrong mapping | Check association and detach flow; never drop constraints arbitrarily |
| Child remains after removing from collection | Missing orphanRemoval, not flushed/committed, or mutated detached object | Check lifecycle and transactions |
| Deleting Order deletes Product too | Misplaced cascade REMOVE on `OrderLine.product` | Keep Product independent; no cascade delete |
| Using `CascadeType.REMOVE`, yet removing child leaves row | Cascade REMOVE triggers on parent removal, does not replace orphanRemoval | Add orphanRemoval when domain-appropriate |
| Wanted to move Employee to another Department, yet row deleted | Used orphanRemoval on non-exclusive lifecycle relationship | Remove orphanRemoval; update FK to transfer |
| Inserting new Settings fails UNIQUE when replacing old Settings | INSERT before DELETE or colliding entity identity | Update existing instance or design explicit replacement |
| Deleting Order hits FK violation from another table | Another child still references OrderLine/Order | Design related FK policies and deletion order |
| After bulk DELETE, Java collection still has items | Bulk DML bypasses managed entity sync | Flush before/clear or reload controllably |
| `ON DELETE CASCADE` configured, yet collection removal leaves child | DB cascade only triggers when parent row is deleted | Use orphan removal / explicit JPA child removal |
| SQL DELETE appears, yet data remains after test | Test transaction rolled back or never committed | Verify in fresh context/transaction |
| New entity added then removed emits no DELETE | New entity was never saved as a row | Do not expect DELETE for non-existent row |
| Replacing collection with new list causes ORM error | Lost persistent collection wrapper/tracking | Keep collection instance and mutate via helpers |
| Deleting a line then adding same Product hits UNIQUE violation | `(order_id, product_id)` constraint hit by SQL ordering | Update existing line or separate delete/add sequence |
| Same child attached to two parents | Model violates lifecycle ownership; collection and FK inconsistent | Forbid reparenting, or change model if moves are needed |
| Removed child entity gets persisted again | Violates entity lifecycle | Create new entity; never reuse removed orphan |
| Deletion loses historical data | OrphanRemoval enabled against audit/soft-delete rules | Design status/versioning/adjustment events |
| Concurrent update and delete fail | Missing or unaligned locking/concurrency | `@Version`, lock parent, constraints, and proper retries |
| Lazy collection fails to load outside transaction | EntityManager/session already closed | Query or construct DTO inside proper transaction |

## 28. Decision workflow for a new parent–child relationship

### Step 1: Determine child's lifecycle

Ask: "If the child no longer belongs to the parent, is the child allowed to exist?"

- If **no**: consider `orphanRemoval = true`.
- If **yes**: usually avoid orphanRemoval; design unlinking, parent transfer, or keeping independent entities.
- If **cannot delete due to history**: use status/version rules instead of physical deletion.

### Step 2: Determine cardinality

- One parent has many children, each child belongs to one parent → One-to-Many / Many-to-One.
- One parent has at most one dependent child → One-to-One.
- Many sides share one entity → re-evaluate, as orphanRemoval rarely fits shared objects.

### Step 3: Sketch physical foreign keys

Identify:

- Which table holds the FK?
- Can the FK be null?
- Is UNIQUE needed for One-to-One?
- Does the FK link to shared data?
- Does the DB need `ON DELETE CASCADE` or `RESTRICT`?
- Do other tables reference the child?

### Step 4: Choose JPA owning side

With the FK on the child table and a bidirectional relationship:

~~~java
// Child owning side:
@ManyToOne
@JoinColumn(name = "parent_id")
private Parent parent;

// Parent inverse side:
@OneToMany(mappedBy = "parent")
private List<Child> children;
~~~

Never confuse the association owning side with lifecycle ownership.

### Step 5: Choose cascade and orphanRemoval separately

Decide:

- Should persisting parent persist new children?
- Should removing parent remove children?
- Does detaching child from parent mean DELETING child?
- Must children merge/refresh/detach with parent?
- Are there shared entities that must not be collaterally deleted?

Never enable `cascade = ALL` just to bypass a transient entity error without understanding the lifecycle.

### Step 6: Write bidirectional sync helpers

Forbid callers from mutating collections directly. Add helpers must assign the owning-side FK; remove helpers must reflect removal from the collection and must not leave a surviving child violating orphanRemoval.

### Step 7: Pick transaction boundaries

All Order and Line edits should occur inside application transactions. Never confuse `flush()` with `commit()`.

### Step 8: Account for concurrency

When deleting/adding entities with duplicate business keys, inspect constraints and SQL ordering. When multiple requests edit the same aggregate, evaluate `@Version`, locks, and retry policies.

### Step 9: Check non-JPA write paths

If bulk JPQL, native SQL, JDBC, migrations, or other microservices write to the DB, recognize orphanRemoval does not auto-run for all those paths. Choose appropriate DB constraints and deletion policies.

### Step 10: Integration test in a fresh context

Test persist, remove, flush, commit, and rollback; verify removed children vanish while independent referenced entities survive. For One-to-One, test UNIQUE; for One-to-Many, test NOT NULL FKs; with DB cascade, test interactions matching the real system.

## 29. Practice exercises

### Exercise 1: Reading the right owning side

Given:

~~~java
// Order
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;

// OrderLine
@ManyToOne(optional = false)
@JoinColumn(name = "order_id", nullable = false)
private Order order;
~~~

**Questions:** Who is the JPA owning side? Who owns business lifecycle? Does `mappedBy` reference a SQL column name?

**Answer:** `OrderLine.order` is the JPA owning side because it maps the FK. `Order` can own OrderLines' lifecycle via business rules/orphanRemoval. `mappedBy = "order"` is the Java field name, not `order_id`.

### Exercise 2: NOT NULL FK and orphan removal

Table `order_line` has `order_id NOT NULL`. When removing an OrderLine from a collection with `orphanRemoval=true`, what is the final persistence goal?

**Answer:** Delete the orphaned OrderLine row, not keep a row with `order_id=NULL`. SQL ordering must satisfy the FK; use helpers and test your provider, never drop NOT NULL just to legitimize broken mappings.

### Exercise 3: Is cascade REMOVE enough?

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
~~~

Service calls `order.getLines().remove(line)` without removing Order.

**Question:** Is Line guaranteed to be DELETEd?

**Answer:** No. `CascadeType.REMOVE` alone applies when removing the parent; it does not turn removing a collection element into removing the child entity. Consider `orphanRemoval=true` if the lifecycle matches.

### Exercise 4: Employee changing departments

Department has `@OneToMany(mappedBy="department", orphanRemoval=true)`. Employees must be allowed to transfer Departments while keeping their ID.

**Question:** Is that annotation appropriate?

**Answer:** Usually no. Employees have independent lifecycles; removing from the old department must not mean deleting Employee. Change mapping/lifecycle, update owning FK and both collections in a transfer operation.

### Exercise 5: Many-to-Many between Student and Course

Student removes a Course from `student.courses`.

**Questions:** Should the Course entity be deleted? Does `@ManyToMany` have `orphanRemoval`?

**Answer:** No. Course is shared by many Students. JPA `@ManyToMany` has no `orphanRemoval` attribute; unlinking usually only deletes the join-table row.

### Exercise 6: Replacing One-to-One

Account has old Settings and a `UNIQUE` FK `account_id`. Service removes old Settings and creates new Settings immediately in the same transaction.

**Question:** What is the risk?

**Answer:** If the new INSERT runs before the old DELETE, it can violate UNIQUE. With a shared PK there is also identity collision in the persistence context. Prefer updating existing Settings or structuring replacement with clear boundaries and provider tests.

### Exercise 7: Detaching an orphan and attaching to another parent

~~~java
orderA.removeLine(line);
orderB.attachExistingLine(line);
~~~

OrderA has `orphanRemoval=true`.

**Question:** Is this considered a safe move under standard JPA?

**Answer:** No. An orphaned entity may be processed for removal; JPA does not guarantee "rescuing" it via reassociation. If business rules allow moving with the same identity, avoid orphanRemoval; if only moving data, create a new child and delete the old child.

### Exercise 8: Bulk DELETE

~~~java
em.createQuery(
    "DELETE FROM OrderLine l WHERE l.order.id = :orderId"
)
.setParameter("orderId", orderId)
.executeUpdate();
~~~

**Question:** Does an already loaded `order.lines` automatically lose all its elements?

**Answer:** Not guaranteed. Bulk DML bypasses per-managed-entity synchronization; manage context/reloads properly and understand affected FKs/callbacks.

### Exercise 9: DB cascade and ORM orphan removal

DB has `ON DELETE CASCADE` on `order_line.order_id`, yet the service only removes one line from the collection without deleting Order.

**Question:** Does DB cascade automatically delete the line?

**Answer:** No. `ON DELETE CASCADE` triggers when the parent row is deleted. To delete an individual line, use ORM orphanRemoval or an explicit line DELETE.

### Exercise 10: Flush and rollback

~~~java
tx.begin();
order.removeLine(line);
em.flush();
tx.rollback();
~~~

**Question:** If logs show `DELETE FROM order_line`, is the row definitely gone after rollback?

**Answer:** No. DELETE belonged to an uncommitted transaction; rollback undoes transaction effects per DB rules.

### Exercise 11: Soft-deleting invoice history

An issued Invoice must retain all lines for auditing; UI asks to "delete" a line.

**Question:** Should `orphanRemoval=true` be used for InvoiceLine?

**Answer:** Usually no if immutable history retention is required. Use adjustments, credit notes, or cancelled/versioned statuses instead of physical deletion.

### Exercise 12: Editing DTOs without accidental deletion

Client sends `orderId=10` and only one line in the list, while the DB has three lines.

**Question:** If the request is a PATCH, should the remaining two lines be deleted by default?

**Answer:** Not until the API explicitly defines list-field semantics. "Omitted list" may mean no change while "full list sent" means full sync. Distinguish absent fields, null, and empty lists; verify ownership of line IDs before deleting.

## 30. Core summary

~~~text
                 PurchaseOrder
             (business lifecycle owner)
                          |
             @OneToMany(mappedBy="order")
                 orphanRemoval=true
                          |
                          | inverse side
                          v
                     OrderLine
                          |
              @ManyToOne(optional=false)
              @JoinColumn(name="order_id")
                          |
                          | JPA owning side
                          v
                order_line.order_id
                   FK + NOT NULL
                          |
                          v
               purchase_order.id

Line removal operation:
    Order.removeLine(line)
             |
             +-- remove from Order.lines
             +-- sync line.order
             |
             v
    JPA detects orphan at flush
             |
             v
    DELETE child (per mapping)
             |
             v
    COMMIT succeeds: row disappears
    ROLLBACK: effect is cancelled
~~~

Principles to remember:

1. **`orphanRemoval = true` is for lifecycle-dependent components**, not shared referenced entities or objects that frequently switch parents.
2. **Business ownership and JPA owning side are two different concepts.** Parent may own lifecycle, yet child's `@ManyToOne` is the FK owning side.
3. **`mappedBy` points to the Java property on the owning side**, not the foreign key column name.
4. **Bidirectional relationships must be synchronized with helpers.** Editing only the inverse collection or only the owning field can leave an inconsistent object graph.
5. **A `NOT NULL` FK aligns with `orphanRemoval` when the goal is DELETING the child**, not setting the FK to null while keeping the row alive.
6. **`CascadeType.REMOVE` and `orphanRemoval` differ:** one propagates remove from parent, the other handles a child leaving the association.
7. **`@OneToOne` needs a UNIQUE FK or shared PK to enforce cardinality**, while in-transaction replacement can encounter SQL ordering and identity conflicts.
8. **DB `ON DELETE CASCADE` does not replace JPA `orphanRemoval`**; mechanisms, callbacks, and persistence contexts differ.
9. **Never reassociate an orphaned entity as a portable move operation.** If transferring ownership while preserving identity is needed, pick a different model.
10. **Flush is the sync point for deletions; commit confirms the transaction.** Observing SQL DELETE does not prove data vanished permanently.
11. **Bulk DML, native SQL, and non-JPA write paths can bypass standard lifecycles**, so DB constraints still must be tight enough.
12. **OrphanRemoval is not soft delete.** If history must be kept, use appropriate domain/audit mechanisms instead of physical deletion.
13. **Concurrency, unique constraints, and DTO reconciliation must be designed explicitly.** A single annotation does not solve race conditions or list-update semantics.
14. **Verify against a real database/provider**, in a fresh persistence context/transaction after commit or rollback, to distinguish managed state from committed data.

When coordinating all three layers—**business lifecycle, JPA owning side, and foreign key constraints**—`orphanRemoval` eliminates dependent components naturally, consistently, and maintainably. Skipping any of the three layers can turn a seemingly simple "remove an element from a collection" operation into an FK violation, accidental deletion of shared entities, orphaned rows, or lost business history.
