# Evaluating the Scope and Risks of `CascadeType.ALL` in JPA

## 1. The problem: one annotation can affect an entire entity graph

In Jakarta Persistence (JPA), an entity often has relationships with other entities. For example:

```text
Customer
   |
   | places
   v
PurchaseOrder
   |
   | has many
   v
OrderLine --------> CatalogProduct
          references
```

A `PurchaseOrder` *owns the lifecycle* of its `OrderLine` items: when an order is genuinely deleted, its lines usually have no independent meaning. However, `CatalogProduct` is catalog data that may be used by many orders; deleting an order **must not delete the product**. `Customer` also normally exists independently of any specific order.

JPA supports **cascade** to propagate persistence operations from one entity to referenced entities across a relationship. Configuring:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

means the JPA operations defined in `CascadeType.ALL` can propagate from `PurchaseOrder` to related `OrderLine` instances.

This is useful when two entities share the same business lifecycle. Yet placing `cascade = CascadeType.ALL` arbitrarily on other relationships can lead to:

- Unintended deletion of **shared** entities.
- Copying stale state from detached entities into managed instances.
- Losing unsaved edits when refreshing the whole graph.
- Detaching entities that downstream code still expects to be dirty-checked.
- Mistakenly persisting an already existing or detached entity.
- Emitting many SQL statements and prolonging transactions.
- Hitting foreign key, unique, or optimistic locking errors at flush/commit time.

**Core principle:** choose cascade based on **direction and genuine lifecycle ownership of the relationship**, not on how many entities reference each other.

This lesson focuses on thoroughly evaluating the scope of `CascadeType.ALL`, the risks of each operation, differences from `orphanRemoval`, and how to decide between `ALL` and specific cascades.

## 2. What cascade is and what it is not

### 2.1. An operation initiated on one entity

Suppose:

```java
em.persist(order);
```

This is a `persist` operation initiated from `order`. If the `order.lines` relationship has `cascade = PERSIST`, the provider also executes persist on linked `OrderLine` instances eligible under JPA rules.

Similarly:

```java
em.remove(order);
```

If `order.lines` has `cascade = REMOVE`, the remove operation propagates to the related order lines.

Cascade follows **the relationship paths configured by annotations**, rather than automatically finding every SQL table with a foreign key to the entity.

### 2.2. Cascade is not synonymous with foreign-key ownership

Distinguish:

- **Owning side of a JPA relationship:** the side deciding how the foreign key/join table is mapped, e.g., `OrderLine.order` having `@ManyToOne @JoinColumn`.
- **Cascade direction:** the side configured to propagate operations, e.g., `PurchaseOrder.lines` having `cascade = ALL`.
- **Domain aggregate ownership:** which entity is responsible for managing the lifecycle and invariants of another entity.

The three concepts are related but not identical.

In a bidirectional relationship:

```java
// In PurchaseOrder: inverse side.
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;

// In OrderLine: owning side holding FK.
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
```

`PurchaseOrder.lines` is the **inverse** side regarding FK metadata, yet it can still be the right place to declare cascade from the **aggregate root** to dependent lines.

### 2.3. Cascade does not set fetch mode

`CascadeType.ALL` **does not mean switching all relationships to EAGER**. `fetch` determines the data-loading strategy, while `cascade` determines propagation of supported persistence operations.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    fetch = FetchType.LAZY
)
private List<OrderLine> lines;
```

This configuration is completely valid: the collection is requested to load lazily, while persist/merge/remove/refresh/detach operations cascade per metadata.

### 2.4. Cascade is not `orphanRemoval` either

`CascadeType.REMOVE` propagates `remove` when **deleting the source entity**. `orphanRemoval = true` handles the case where **the target entity is removed from the configured relationship**.

The two behaviors are related but have different triggers. Section 13 distinguishes them in detail.

## 3. Which operations does `CascadeType.ALL` actually include?

Standard Jakarta Persistence `CascadeType` contains these values:

- `PERSIST`
- `MERGE`
- `REMOVE`
- `REFRESH`
- `DETACH`
- `ALL`

`CascadeType.ALL` semantically includes the **first five operations**:

```java
cascade = CascadeType.ALL
```

is equivalent in cascade operation set to:

```java
cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE,
    CascadeType.REMOVE,
    CascadeType.REFRESH,
    CascadeType.DETACH
}
```

Meaning table:

| Cascade | When operation starts from source entity | Risks to evaluate |
|---|---|---|
| `PERSIST` | Propagates persist to eligible target entities. | Attempting to persist an already existing/detached referenced entity; saving objects unintentionally. |
| `MERGE` | Propagates state merge to target entities. | Copying stale detached state; overwriting attributes; version conflicts. |
| `REMOVE` | Propagates remove to target entities. | Deleting shared data; mass deletions; foreign key errors. |
| `REFRESH` | Propagates refresh down to target entities. | Losing unsynchronized local edits. |
| `DETACH` | Propagates detach to target entities. | Post-detach edits stop being saved automatically by dirty checking. |
| `ALL` | Includes all five mechanisms above. | Accepts all benefits **and** all risks of all five operations. |

In particular, `ALL` **does not mean "automatically do everything related to the object graph"**: it does not include arbitrary behaviors like auto-calling `find`, auto-loading every LAZY relationship on read, or emitting events after commit. It is strictly the defined set of cascade operations.

### 3.1. Why is there no cascade by default?

For ordinary relationship mappings, if `cascade` is omitted, none of the operations above cascade by default. This makes independent behavior the safe default before a developer intentionally propagates operations.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Having no cascade here is a sound design: deleting an order does not alter `Customer`'s lifecycle.

## 4. Understanding propagation direction across an entity graph

Cascade is **directional**. From the source entity, the provider follows relationships declared with the corresponding cascade.

Suppose:

```text
                       cascade ALL
          PurchaseOrder -------------> OrderLine
                 |
                 | no cascade
                 v
               Customer

          OrderLine -----------------> CatalogProduct
                    no cascade
```

When calling:

```java
em.remove(order);
```

assuming `order` is managed, the remove operation goes from order to `OrderLine` instances across the edge with `REMOVE`. It **does not** automatically travel to `Customer` or `CatalogProduct` across edges without cascade.

### 4.1. Cascade can propagate across multiple levels

Another chain:

```text
Project --ALL--> Task --ALL--> Comment
```

If `em.remove(project)` is called, the operation can propagate to tasks, and from tasks to comments. Therefore, risk review must examine **how far the cascade graph can reach**, not just one annotation on the first field.

### 4.2. The reverse direction does not happen automatically

Having cascade on:

```java
// Project.tasks
@OneToMany(mappedBy = "project", cascade = CascadeType.ALL)
private List<Task> tasks;
```

does not imply deleting a `Task` deletes `Project`. The reverse direction only occurs if the relationship from `Task` to `Project` also configures the relevant cascade.

**Major hazard:** placing `CascadeType.ALL` in both directions for "symmetry" often makes the graph unpredictable, especially when shared entities exist. Never add symmetric cascade merely because a relationship is bidirectional.

## 5. Aggregate ownership thinking before choosing `ALL`

An effective way to evaluate is treating the primary entity as an **aggregate root**—responsible for managing the lifecycle of dependent objects.

Order example:

```text
PurchaseOrder  [aggregate root]
    |
    +--> OrderLine #1  [dependent on order]
    |
    +--> OrderLine #2  [dependent on order]

PurchaseOrder --> Customer        [independent entity]
OrderLine     --> CatalogProduct  [shared entity]
```

Although both `Customer` and `CatalogProduct` have foreign keys/references in the object graph, they **do not belong to the lifecycle ownership** of a `PurchaseOrder`.

Key questions:

1. If the source entity is deleted, must the target entity also be deleted?
2. Can the target entity validly exist when the source entity is gone?
3. Are other entities referencing the target entity?
4. Does the target entity have an independent ID, history, permissions, or administrative actions?
5. Is it acceptable to merge/refresh/detach all target entities together with the source entity?
6. When creating the source entity, are the target entities truly all **new**?

If the answers only support **persisting together** and not **removing together**, do not choose `ALL` merely for convenience when calling `em.persist(parent)`.

## 6. A relatively safe example: `PurchaseOrder` and `OrderLine`

### 6.1. Shared entity: `CatalogProduct`

`CatalogProduct` has an independent identity and lifecycle from orders. One product can be referenced by many orders.

```java
package com.example.shop;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "catalog_products")
public class CatalogProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "product_name", nullable = false, length = 160)
    private String productName;

    protected CatalogProduct() {}

    public CatalogProduct(String sku, String productName) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (productName == null || productName.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }
        this.sku = sku.trim();
        this.productName = productName.trim();
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

`CatalogProduct` is created and managed via a separate workflow. When creating an order line, we **reference** an existing product, with no intention to persist/merge/remove the product alongside the order line lifecycle.

### 6.2. Dependent entity: `OrderLine`

```java
package com.example.shop;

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
    private CatalogProduct product; // NO cascade.

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    @Column(
        name = "unit_price",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            CatalogProduct product,
            int quantity,
            BigDecimal unitPrice
    ) {
        this.order = Objects.requireNonNull(order, "order");
        this.product = Objects.requireNonNull(product, "product");
        changeQuantity(quantity);

        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Unit price cannot be negative");
        }
        this.unitPrice = unitPrice;
    }

    void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.quantity = newQuantity;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public CatalogProduct getProduct() {
        return product;
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(
            BigDecimal.valueOf(quantity)
        );
    }
}
```

Key point:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private CatalogProduct product;
```

**There is no `cascade = ALL` on the relationship to the product**. Having an order line reference `CatalogProduct` is a data requirement; it does not mean the order line owns authority to create, overwrite, or delete products.

Nor should we **cascade REMOVE from line up to order**. Deleting a single line must not delete the whole order.

### 6.3. Aggregate root: `PurchaseOrder`

```java
package com.example.shop;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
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
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    public enum Status {
        DRAFT, PLACED, CANCELLED
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Column(name = "order_number",
            nullable = false, unique = true, length = 64)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private Status status;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true,
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid order number"
            );
        }

        this.orderNumber = orderNumber.trim();
        this.status = Status.DRAFT;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(
            CatalogProduct product,
            int quantity,
            BigDecimal unitPrice
    ) {
        requireDraft();
        lines.add(
            new OrderLine(this, product, quantity, unitPrice)
        );
    }

    public void removeLine(OrderLine line) {
        requireDraft();
        Objects.requireNonNull(line, "line");

        if (!lines.remove(line)) {
            throw new IllegalArgumentException(
                "Line does not belong to order"
            );
        }

        // Update owning side of the relationship in the object graph.
        // With orphanRemoval, the detached line will be processed for deletion.
        line.detachFromOrder();
    }

    public BigDecimal totalAmount() {
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public void place() {
        requireDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot place an order with no lines"
            );
        }

        this.status = Status.PLACED;
    }

    private void requireDraft() {
        if (status != Status.DRAFT) {
            throw new IllegalStateException(
                "Only orders in DRAFT status can be modified"
            );
        }
    }
}
```

Important configuration:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true,
    fetch = FetchType.LAZY
)
private List<OrderLine> lines;
```

**Why can `ALL` make sense here?**

- `OrderLine` is created via `PurchaseOrder.addLine()`.
- Each line belongs to only one order and has no independent lifecycle under the example's rules.
- Deleting the entire order normally includes deleting lines.
- When merging aggregate state from a trusted source, dependent lines must be processed along with the aggregate—yet detached graph merge risks still must be evaluated.
- Domain methods manage both sides of the relationship and guard editable states.

**Why is caution still needed?**

`CascadeType.ALL` follows JPA semantics and does not check `DRAFT`/`PLACED` status during `em.remove(order)`. If the system must retain placed orders for reconciliation, the service must not call remove simply because a customer clicks "Cancel order."

The cascade mechanism **does not replace business invariants** or authorization checks.

### 6.4. Note on `List`

In the example, the `lines` collection uses `List` without `@OrderColumn`. That **does not guarantee line ordering after reload**. If stable ordering is needed, design a `lineNumber`, `@OrderColumn`, or explicit query ordering.

For a new `OrderLine` without an ID yet, do not write `equals()/hashCode()` relying solely on `id == null` and treating all new objects as equal. This example uses default object identity and only accepts an existing line object present in the collection when removing; the application service must load the aggregate to get the exact object in the collection.

## 7. Corresponding schema: JPA cascade does not alter FK structure

Illustrative DDL:

```sql
CREATE TABLE catalog_products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    order_number VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(16) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL,

    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id),

    CONSTRAINT fk_order_line_product
        FOREIGN KEY (product_id)
        REFERENCES catalog_products(id)
);
```

In this schema:

- `order_lines.order_id` references order.
- `order_lines.product_id` references product.
- `CatalogProduct` **does not belong to the lifecycle** of `OrderLine`.
- `CascadeType.ALL` is JPA metadata on a Java relationship; there is no SQL column named `cascade_all`.
- `DELETE` statements executed by JPA during cascade REMOVE must respect FK constraints.

The DDL above intentionally **omits `ON DELETE CASCADE`** to highlight the difference from JPA-coordinated cascades.

### 7.1. Visualizing an order deletion

Suppose:

```text
purchase_orders:
  id=200

order_lines:
  id=1, order_id=200, product_id=10
  id=2, order_id=200, product_id=20

catalog_products:
  id=10 ("Java Book")
  id=20 ("Pen")
```

Calling `em.remove(order200)` on a managed order, with `cascade = ALL` on `lines`:

```text
PurchaseOrder#200
      |
      +-- remove OrderLine#1
      |
      +-- remove OrderLine#2
      |
      +-- remove PurchaseOrder#200

CatalogProduct#10: still exists
CatalogProduct#20: still exists
```

The provider chooses an SQL order compatible with metadata and FKs. Do not write brittle tests asserting that all providers always emit exactly three DELETE statements in the exact logged order; what must be verified is the **resulting data**.

## 8. Persisting a graph: benefits and limits of `PERSIST`

### 8.1. Creating order and lines in the same transaction

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    CatalogProduct book =
            em.find(CatalogProduct.class, bookId);
    CatalogProduct pen =
            em.find(CatalogProduct.class, penId);

    if (book == null || pen == null) {
        throw new IllegalArgumentException(
            "Product does not exist"
        );
    }

    PurchaseOrder order = new PurchaseOrder("PO-2026-001");

    order.addLine(
        book,
        2,
        new BigDecimal("120000.00")
    );
    order.addLine(
        pen,
        3,
        new BigDecimal("15000.00")
    );

    em.persist(order); // PERSIST propagates from order to lines.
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

This example uses resource-local transactions; import `jakarta.persistence.*` and `java.math.BigDecimal` per your environment.

We **do not call `em.persist(book)` or `em.persist(pen)`**, because they are pre-existing catalog entities already retrieved in the current context. Nor do we call `em.persist(line)` separately because `PurchaseOrder.lines` has cascade PERSIST.

### 8.2. Cascade PERSIST does not mean "save everything"

A dangerous mistake:

```java
@ManyToOne(cascade = CascadeType.ALL)
private CatalogProduct product;
```

If a new `OrderLine` links to an already existing yet detached `CatalogProduct` object, cascade PERSIST can cause the provider to attempt persisting an entity that already has an identity, leading to detached-entity or duplicate-key errors.

More importantly, it is a modeling mistake: creating an order **does not mean requesting creation/lifecycle ownership of products**.

For references to existing entities, services usually use:

```java
CatalogProduct product =
        em.getReference(CatalogProduct.class, productId);
```

or `em.find(...)` when existence must be confirmed and data read. `getReference` can return a proxy/reference without immediately querying; if the ID does not exist, an error may surface on access or when the database checks FKs.

### 8.3. Just needing to persist together does not necessarily require `ALL`

If an order and lines must be created together yet later have independent lifecycles, you may only need:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

There is no `REMOVE` in this mapping. When deleting an order, the application must handle lines/FKs per separate rules; that is an intentional consequence when you do not want children auto-deleted.

## 9. MERGE: major risks when working with detached graphs

### 9.1. `merge` does not make the original object managed

When an entity is detached:

```java
PurchaseOrder detachedOrder = ...;

PurchaseOrder managedOrder = em.merge(detachedOrder);
```

`em.merge(...)` returns a **managed instance** valid in the current context. The passed-in `detachedOrder` object **does not itself become managed**.

If `detachedOrder.lines` has `CascadeType.MERGE` or `ALL`, the provider handles merging related entities per JPA semantics.

### 9.2. Risk of copying stale state

Suppose:

```text
09:00   UI loads Order#200
        lines:
          - Line#1 quantity=2
          - Line#2 quantity=3

09:05   User B edits Line#2 quantity=5 and commits

09:10   User A submits the whole detached Order graph
        still having Line#2 quantity=3
```

If the service simply does:

```java
em.merge(detachedOrder);
```

then stale state from the graph can be copied into the managed graph and cause unintended updates without proper concurrency control.

`@Version` on updated entities can detect certain conflicts. Yet **you should not assume the root's version always increments when any child is modified independently** across all providers/mappings.

### 9.3. Incomplete detached graphs

An API might only send:

```json
{
  "id": 200,
  "status": "DRAFT",
  "lines": [
    { "id": 1, "quantity": 2 }
  ]
}
```

Meanwhile the database has Line#1 and Line#2. If code turns the payload into a detached entity whose collection only contains Line#1 and calls merge, how the absence of Line#2 is interpreted can cause unintended consequences, especially when the mapping has `orphanRemoval = true` and the collection state is treated as a change.

Do not treat a JSON DTO **missing fields** as equivalent to a complete entity graph safe to merge.

### 9.4. Using a clearer command DTO

An order-line quantity-editing use case should accept:

```java
public record ChangeLineQuantityCommand(
    Long orderId,
    Long lineId,
    int quantity,
    Long expectedVersion
) {}
```

In the service:

```java
@Transactional
public void changeQuantity(ChangeLineQuantityCommand command) {
    PurchaseOrder order = repository.findByIdWithLines(
        command.orderId()
    );

    if (!Objects.equals(
            order.getVersion(),
            command.expectedVersion()
    )) {
        throw new ConcurrentModificationException(
            "Order has changed"
        );
    }

    order.changeLineQuantity(
        command.lineId(),
        command.quantity()
    );
}
```

This is an application-layer sketch: assume `repository.findByIdWithLines` returns a managed entity and `PurchaseOrder.changeLineQuantity` has been added with valid state guards. Example uses Spring `@Transactional` or equivalent transaction boundaries, plus Java's `Objects` and `ConcurrentModificationException`.

**Benefit:** the service loads the current aggregate and applies an **intentional action**, instead of merging an entire entity graph from the client.

If business rules need to protect the whole aggregate against concurrent child edits, consider a root locking/versioning strategy as in Section 17.

## 10. REMOVE: the highest-risk operation when overusing `ALL`

### 10.1. One remove call can become many deletions

```java
em.remove(order);
```

If `PurchaseOrder.lines` has `CascadeType.REMOVE`, the provider must process remove for related lines.

This is good when lines are data completely dependent on the order. Yet if cascade reaches a shared entity, the effect can be dangerous.

### 10.2. Anti-pattern: child cascading REMOVE up to parent

Example:

```java
@Entity
public class OrderLine {

    @ManyToOne(
        cascade = CascadeType.ALL
    )
    @JoinColumn(name = "product_id")
    private CatalogProduct product;
}
```

When:

```java
em.remove(orderLine);
```

cascade REMOVE in the `OrderLine → CatalogProduct` direction can try to **delete the referenced catalog product**. Other orders use this product too.

Possible outcomes:

- The database rejects the deletion because foreign keys from other lines still reference the product.
- If the schema and graph allow it, product data is unintentionally deleted.
- Another cascade chain expands deletion to further related entities.
- The transaction fails at flush/commit rather than immediately at the `remove` call.

Do not assume "there is an FK, so the database will always save us." Constraints can differ, `ON DELETE CASCADE` might exist, or relationships might lack constraints. The right practice is **never configuring cascade REMOVE toward an entity that does not belong to the source's lifecycle**.

### 10.3. Why is `@ManyToOne` almost never suitable for `ALL`?

`@ManyToOne` typically represents many child entities referencing **one shared object**, such as:

- Many orders belonging to one customer.
- Many order lines referencing the same product.
- Many employees belonging to one department.
- Many invoices sharing one currency.
- Many posts authored by one author.

If deleting one "many side" also deletes the "one side," the graph inverts business ownership.

Practical rule: `@ManyToOne` usually **has no cascade**, unless a special case is proven regarding lifecycle and the semantics of every chosen operation. Furthermore, `CascadeType.REMOVE` on relationships other than one-to-one/one-to-many raises **portability issues under the JPA specification**; avoid applying it.

## 11. `@ManyToMany(cascade = ALL)` and the risk of deleting shared objects

A familiar example is `User` and `Role`:

```text
User A ----+--> Role ADMIN
           |
User B ----+--> Role ADMIN
           |
User C --------> Role VIEWER
```

Each role can be shared by many users. SQL uses a join table:

```text
users                 user_roles                 roles
id | username         user_id | role_id           id | name
1  | alice            1       | 10                10 | ADMIN
2  | bob              2       | 10                20 | VIEWER
3  | carol            3       | 20
```

Lifecycle error:

```java
@ManyToMany(cascade = CascadeType.ALL)
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles = new HashSet<>();
```

If `em.remove(userA)` is called, cascade REMOVE can attempt to delete `Role ADMIN`—a role `User B` still uses. This is completely different from the reasonable requirement of **deleting only the link row** between `User A` and `Role ADMIN`.

### 11.1. Usually better mapping

```java
@ManyToMany
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
private Set<Role> roles = new HashSet<>();
```

No cascade REMOVE to `Role`.

When removing a role from a user:

```java
user.getRoles().remove(role);
```

the provider can synchronize the **join table** per owning side and current mapping. `Role` continues to exist.

When deleting a user, related join table rows must be handled to satisfy SQL constraints; that **does not mean deleting the Role entity**.

### 11.2. Specification note

`CascadeType.REMOVE` is designed for one-to-one and one-to-many relationships with dependent lifecycles. Applying cascade REMOVE to other association types, including `@ManyToMany`, **is not considered a portable choice under JPA guidelines**.

Because `ALL` includes `REMOVE`, placing `ALL` on `@ManyToMany` must especially be avoided.

### 11.3. Many-to-many with relationship attributes

If the join table also carries status, assignment time, grantor, or history, you can design a separate **association entity**:

```text
User --OneToMany--> UserRoleAssignment --ManyToOne--> Role
```

Then you can cascade from `User` to `UserRoleAssignment` if assignments belong to User's lifecycle, while **not cascading REMOVE from assignment to Role**.

## 12. `@OneToOne`: when is `ALL` reasonable, when is it dangerous?

One-to-one does not automatically mean dependent lifecycle.

### 12.1. Appropriate: profile is a component of account

Suppose:

- Each `Account` has one `AccountPreferences`.
- Preferences are not shared.
- When the account is permanently deleted, preferences are also deleted.
- Application code creates and manages preferences through the account.

You can consider:

```java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountPreferences preferences;
```

The owning side holding the FK:

```java
@OneToOne(optional = false)
@JoinColumn(
    name = "account_id",
    nullable = false,
    unique = true
)
private Account account;
```

Both sides of the mapping must reflect the same relationship, and helpers should update both sides. `ALL` makes sense **only when all five cascade operations** are acceptable.

### 12.2. Inappropriate: entities with separate identities/lifecycles

For example, `Person` and `Passport` may have a one-to-one link in a simple model, yet a passport usually has its own legal lifecycle, history, and revocation/replacement rules.

Deleting a `Person` in the database does not necessarily allow auto-deleting all passport data. In that case, cascade REMOVE or `ALL` can violate retention and reconciliation rules.

Similarly, `User` and `PaymentAccount`, `Employee` and `PayrollRecord`, or `Patient` and `MedicalRecord` may be linked one-to-one without implying automatic deletion authority over the accompanying data.

**1–1 cardinality only describes reference count; aggregate ownership answers cascade questions.**

## 13. `orphanRemoval` is not part of `CascadeType.ALL`

### 13.1. Two different triggers

With:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

There are two scenarios:

**A. Deleting the entire parent**

```java
em.remove(order);
```

Cascade REMOVE from `ALL` propagates remove from order to related lines.

**B. Removing one child from the collection**

```java
order.removeLine(line);
```

`orphanRemoval = true` causes a persistent line detached from the owner relationship to be processed for deletion when synchronized per JPA rules.

Distinction table:

| Action | `cascade = REMOVE`, no orphanRemoval | `orphanRemoval = true` |
|---|---|---|
| Call `em.remove(parent)` | Propagates remove to related children. | Also has semantics to remove dependents when parent is removed per orphan removal rules; declaring `REMOVE` separately is not mandatory for this case alone. |
| Remove child from `parent.children` | **Does not auto-delete child solely from REMOVE**. | A persistent child detached from the association can be marked for deletion. |
| Edit another attribute on parent | Does not delete child. | Does not delete while child remains in association. |
| Call `em.remove(child)` directly | Deletes child per direct call, if managed. | Does not need orphanRemoval for this direct operation to happen. |

### 13.2. `orphanRemoval` only applies to appropriate relationships

In standard JPA, `orphanRemoval` is an attribute of `@OneToOne` and `@OneToMany`; **there is no `orphanRemoval` on `@ManyToMany`** or `@ManyToOne`.

If an element can be shared or frequently switch owners, orphan removal is usually unsuitable. Its purpose is **deleting a dependent entity when detached from its owning relationship**.

### 13.3. Avoid "reparenting" a managed orphan as an independent entity

Confusing code:

```java
orderA.removeLine(line);
orderB.addExistingLine(line);
```

When `orphanRemoval = true` is set, removing the line can mark it as an orphan needing deletion. JPA does not intend orphan removal for "detaching from A to reuse the exact same entity in B" as a normal move operation.

If business rules need to move a line to another order, it is usually better to design it explicitly: create a new line in B, adjust the old order, preserve history and constraints; or change the model so lines have an independent lifecycle if moving is a primary operation.

### 13.4. New, detached, or already removed orphans

Orphan removal rules focus on **persistent target entities detached from the relationship**. Do not rely on orphan removal to delete new/transient, detached, or already removed target objects in all situations.

For instance, creating a new `OrderLine` and removing it from the collection before persisting the order is not a "DELETE existing row" operation; it may simply be an object that was never saved.

### 13.5. Why do `ALL` and `orphanRemoval` often appear together?

In a lifecycle-dependent aggregate:

- `ALL` allows persisting, merging, removing, refreshing, and detaching children with the parent.
- `orphanRemoval = true` allows deleting a child when removed from the collection.

However, **this is not a mandatory annotation pair**. If you only want to create children with the parent and delete orphans, consider:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Confirm the lifecycle semantics and the merge/refresh/detach operations the system needs; do not pick `ALL` merely by copying from examples.

## 14. Do not equate JPA cascade with database `ON DELETE CASCADE`

The two mechanisms operate at different layers:

```text
Java / JPA
   em.remove(order)
       |
       +-- cascade=REMOVE
       |       |
       |       +-- provider manages OrderLine removal
       |
       v
  SQL DELETE ... in transaction

Database
   FOREIGN KEY order_id REFERENCES purchase_orders(id)
       ON DELETE CASCADE
       |
       +-- database auto-deletes child rows when parent row deleted
```

Comparison:

| Criterion | JPA `CascadeType.REMOVE` | SQL `ON DELETE CASCADE` |
|---|---|---|
| Who coordinates? | JPA provider based on association metadata. | Database based on foreign key constraint. |
| Triggered by | A remove operation propagated across the JPA graph. | A SQL DELETE on the referenced table. |
| Affects entity lifecycle callbacks? | Provider runs lifecycle for removed entities per JPA semantics. | SQL DB does not run JPA callbacks for auto-deleted rows. |
| Applies on bulk JPQL DELETE/native DELETE? | Bulk operations do not use entity-by-entity cascade like `em.remove`. | FK with `ON DELETE CASCADE` still applies when SQL DELETE executes. |
| Updates other managed entities automatically? | Managed by provider/context per operation. | Does not automatically update managed objects loaded in JPA context. |
| Replaces business authorization? | No. | No. |

Some providers offer extensions coordinating JPA mapping with DB-level deletes, yet that does not mean every `CascadeType.ALL` creates `ON DELETE CASCADE` in SQL.

### 14.1. Do not declare both without understanding the consequences

If the database has `ON DELETE CASCADE` and the provider is also trying to remove each child, coordination must be understood per implementation. SQL/row-count behavior, callbacks, or cache invalidation may differ from expectations.

Choose a consistent architecture, especially when per-child auditing or lifecycle callbacks are required.

## 15. Risk from `REFRESH`: losing pending changes across the graph

`CascadeType.REFRESH` often gets little attention because cascade examples mostly discuss persist/remove. Yet it is also inside `ALL`.

Suppose:

```java
PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);
line.changeQuantity(7);

// Not yet flushed/committed.
em.refresh(order);
```

If `order.lines` has cascade REFRESH, the provider can refresh linked `OrderLine` instances alongside order. The unsynchronized `quantity = 7` state can be **overwritten by state re-read from the database**.

This can cause hard-to-diagnose bugs in multi-step wizards when a service calls `refresh(order)` intending to "fetch the order overview," accidentally wiping edits in progress on children.

### 15.1. When to choose cascade REFRESH?

Allow it only when the desired behavior is: **refresh parent while simultaneously refreshing lifecycle-dependent children, accepting loss of unsaved local state**.

If refreshing children is not a business requirement, consider avoiding `ALL` and choosing specific cascades:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    }
)
private List<OrderLine> lines;
```

### 15.2. Refresh is not a lost-update prevention tool

`refresh` reloads state per current transaction semantics, yet does not replace `@Version` and conflict handling. Another transaction can still update between refresh and commit.

## 16. Risk from `DETACH`: changes stop being tracked

`CascadeType.DETACH` is also inside `ALL`.

Example:

```java
PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

em.detach(order);

// When cascade DETACH follows the relationship,
// line can also become detached.
line.changeQuantity(9);

// Do not assume this change is saved automatically.
```

A managed entity is dirty-checked inside an appropriate persistence context. After detaching, modifying Java objects **does not automatically synchronize** to the database.

### 16.1. Distinguishing `detach` from `clear`

- `em.detach(order)` requests detaching one entity, and can cascade across edges with `DETACH`.
- `em.clear()` detaches **all managed entities** in the context; this behavior does not require `CascadeType.DETACH` on every edge.

Do not write:

```java
em.detach(order);
line.changeQuantity(9);
tx.commit(); // Expecting line is still managed and auto-updates.
```

if the mapping cascades DETACH to line.

### 16.2. DETACH does not guarantee data disappears from memory

Detaching only stops persistence management; Java objects can still be held by variables, collections, or HTTP sessions. It is not data deletion and does not guarantee objects are reloaded when reused.

## 17. `@Version` and transactions reduce risk but do not rescue every bad cascade

### 17.1. Optimistic locking for updated entities

`@Version` on `PurchaseOrder` or `CatalogProduct` helps the provider detect certain stale-state cases on update/delete inside a transaction.

Example:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

If another transaction updated the entity and the version changed, the provider can throw `OptimisticLockException` at flush/commit. Yet version **does not make accidentally deleting a completely valid entity safe**.

If code puts `cascade = ALL` from `OrderLine` to `CatalogProduct` and deletes a product with no version conflict, `@Version` cannot know the business did not want to delete the product. Lifecycle rules still must be right.

### 17.2. Root version and child edits

When editing only `OrderLine`, do not assume all providers/mappings increment `PurchaseOrder`'s version. If an aggregate invariant relies on "placing an order" not running concurrently with "adding a line," the service may need an explicit root locking strategy.

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);

// Then perform the child modification
// belonging to the same use case.
```

Or evaluate `PESSIMISTIC_WRITE` with short transactions under high contention. Imports and transactions must conform to JPA. `OPTIMISTIC_FORCE_INCREMENT` should not be overused; it is a concurrency choice for a specific invariant boundary.

### 17.3. Cascade errors can surface late

An operation:

```java
em.remove(order);
```

may only record a change in the persistence context; SQL executes at `flush()` or `commit()`. Only then does the provider detect:

- Unhandled FKs to other children.
- Unique/check constraints.
- Optimistic lock conflicts.
- Lock timeouts or deadlocks.
- Data changed by another transaction.

Therefore, services must govern the **entire transaction boundary**, not just catch exceptions right at `em.remove`.

## 18. Cascade does not replace atomic transactions

Suppose:

```java
em.persist(order); // cascade persists lines.
```

If entities are written inside an appropriate database transaction, commit or rollback protects atomicity of writes within that transaction. Cascade only specifies **which entities receive the operation**.

A resource-local structure:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = ...;
    em.persist(order);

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

**`flush()` is not `commit()`.** Even if the provider already executed INSERT/DELETE for children at flush, rollback can still cancel the transaction per database semantics.

### 18.1. Rollback does not fix Java objects automatically

If a Java entity was mutated and then the transaction rolls back:

```text
Database: rolls back to previously committed state
Java object: may still hold modified state or be marked removed
```

Do not arbitrarily reuse a graph from a failed transaction. Closing the failed unit of work's EntityManager and reloading in a new context is the clear strategy.

## 19. Be careful with bulk JPQL and native SQL

JPA entity-by-entity cascade applies when executing persistence operations on managed entities per JPA semantics.

However:

```java
em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.status = :status"
)
.setParameter("status", PurchaseOrder.Status.CANCELLED)
.executeUpdate();
```

is a **JPQL bulk DELETE**. Bulk operations do not run entity lifecycle cascades like `em.remove(order)` on individual managed entities.

Consequences:

- `CascadeType.REMOVE` does not run as a loop calling `em.remove` for each root.
- Child rows with FKs to order can block the DELETE if the database lacks an appropriate SQL cascade rule.
- If the database has `ON DELETE CASCADE`, children can be deleted by the DB, yet JPA entity callbacks and managed state are not synchronized like normal entity deletion.
- Managed entities already loaded in the persistence context can become stale.

When bulk-deleting via JPQL/native SQL, **explicitly design** constraints, deletion order, archive/audit, cache invalidation, and transactions. Do not assume adding `CascadeType.ALL` on the entity mapping is enough.

### 19.1. Bulk UPDATE can also bypass invariants

```java
em.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :status"
)
.setParameter("status", PurchaseOrder.Status.CANCELLED)
.executeUpdate();
```

does not invoke `PurchaseOrder.cancel()` to check domain rules, nor does it run entity-by-entity lifecycle callbacks like updating managed entities.

If the domain requires checking order status before cancelling, bulk UPDATE needs a dedicated strategy instead of treating cascade as protection.

## 20. Evaluating SQL count and deletion scope

A relationship:

```java
@OneToMany(mappedBy = "project", cascade = CascadeType.ALL)
private List<Task> tasks;
```

might have 50,000 tasks. One `em.remove(project)` call can trigger processing a massive number of entities/rows depending on provider and mapping.

Risks:

- Loading and managing many objects in the persistence context.
- Many `DELETE`/`UPDATE` statements or SQL batches.
- Long transactions, increasing lock hold times.
- Lock contention and timeouts.
- Memory pressure when graphs are huge.
- Missing HTTP request deadlines.
- Overhead on second-level caches and lifecycle callbacks if used.

Do not pick `ALL` just because a 3-line example runs fast. Distinguish small aggregates with dependent lifecycles from large data trees that need dedicated deletion/archival jobs.

### 20.1. When should batch deletion be considered?

If deleting a parent means deleting huge numbers of children, you may need:

- Permission and data-scope confirmation workflows prior to deletion.
- Archiving/soft deletion if data must be retained.
- Controlled chunked transactions when business rules allow.
- Purpose-built bulk SQL/JDBC or DB cascades, with clear understanding of lifecycle/cache differences.
- Async job mechanisms in real application systems rather than holding an HTTP request open.
- Monitoring, auditing, and recovery plans.

These options must be selected **according to invariants and transaction boundaries**; never split an atomic operation into multiple batch commits if business rules forbid intermediate states.

## 21. Cascade and soft delete / auditing

An order can pass through states:

```text
DRAFT -> PLACED -> PAID -> CANCELLED/REFUNDED
```

These states are the **business lifecycle**, distinct from `EntityManager.remove()`.

If the system must retain orders for reconciliation, a service should call a domain method:

```java
order.cancel(reason);
```

and commit the new state, **without calling `em.remove(order)`**.

`CascadeType.REMOVE` does not understand business "soft delete" or "cancel." It propagates remove per JPA semantics. A provider may offer extensions turning remove into a SQL UPDATE via soft-delete mappings, yet that is **provider- and configuration-dependent**, not the default meaning of `CascadeType.ALL`.

### 21.1. Audit records must not be cascade-removed with the root aggregate

If `OrderAuditLog` or `PaymentRecord` must outlive `PurchaseOrder`, configuring:

```java
@OneToMany(cascade = CascadeType.ALL)
private List<OrderAuditLog> auditLogs;
```

can cause loss of historical data when deleting an order. Where retention policies or legal rules exist, **navigational convenience** does not prove lifecycle ownership.

An audit table might store only a business identifier or an FK with explicit retention/deletion policies. Do not default to cascading REMOVE from business entities to all logs.

## 22. `@ElementCollection` does not need `CascadeType.ALL`

An `@ElementCollection` stores a set of basic or embeddable values owned by the owner:

```java
@ElementCollection
@CollectionTable(
    name = "customer_tags",
    joinColumns = @JoinColumn(name = "customer_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

`String` elements are not entities with `@Id` and do not use `CascadeType` like relationships to `@Entity`. JPA synchronizes element collections as part of the owner's state.

Do not replace `@ElementCollection` with `@OneToMany(cascade = ALL)` just to "auto-save every element" if elements are genuinely values without entity identity.

Conversely, if an element needs an independent identity/lifecycle and is referenced by multiple owners, it should likely be an entity with cascade evaluated per ownership.

## 23. Different cascades can be chosen for each relationship

An aggregate can have several link types:

```text
PurchaseOrder
   |
   +--> OrderLine          : lifecycle dependent
   |
   +--> Customer           : shared/independent
   |
   +--> DeliveryAddress    : value object
   |
   +--> PaymentTransaction : independently reconciled
```

Suggested mapping:

```java
// Order -> line: lifecycle dependent.
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;

// Order -> customer: exists independently.
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;

// Order -> deliveryAddress: embeddable value.
@Embedded
private DeliveryAddress deliveryAddress;

// Order -> transactions: must preserve history and reconciliation.
@OneToMany(mappedBy = "order")
private List<PaymentTransaction> transactions;
```

This is a conceptual sketch, not a complete entity file; types `Customer`, `DeliveryAddress`, and `PaymentTransaction` require corresponding mappings.

Observations:

- `ALL` can fit `lines`.
- No cascade to `customer`.
- `deliveryAddress` is embeddable, needing no entity-operation cascade.
- `transactions` may need to be handled by a separate payment service; do not auto-cascade REMOVE.

### 23.1. Cascade is a **per-edge** decision on the graph

Do not ask "Does the PurchaseOrder entity need CascadeType.ALL?". Ask:

> On **the PurchaseOrder.lines relationship**, should PERSIST, MERGE, REMOVE, REFRESH, and DETACH propagate in the PurchaseOrder → OrderLine direction?

Then ask **the exact same question independently for every other relationship**.

Evaluating edge by edge prevents dragging cascades onto shared entities merely because they appear in the same object graph.

## 24. Decision matrix for using `ALL` vs. selective cascade

| Relationship | Typical ownership | Suggested cascade to evaluate | Why |
|---|---|---|---|
| Order → OrderLine | Child belongs to order lifecycle. | `ALL` or selective set; `orphanRemoval=true` if deleting line on detach. | Creating/deleting children with the aggregate usually makes sense. |
| OrderLine → Order | Order independent; one order has many lines. | Usually **no cascade**. | Deleting one line must not delete the order. |
| OrderLine → Product | Product belongs to catalog, shared. | Usually **no cascade**. | Must not delete/merge product via line. |
| Order → Customer | Customer exists independently. | Usually **no cascade**. | Deleting order must not delete customer. |
| User → Roles (`ManyToMany`) | Roles are shared. | Usually **no REMOVE/ALL**. | Deleting user only handles link rows, not roles. |
| Account → Preferences (`OneToOne`) | Preferences depend on account. | Possibly `ALL` + orphanRemoval. | If all operations should follow account. |
| Person → Passport | Both have separate identity/lifecycle. | Usually selective or no cascade. | Must consider retention/legal rules. |
| Post → AuditLog | Audit has independent retention. | Usually **no REMOVE/ALL**. | Do not auto-delete history with post. |
| Project → Task | May be dependent or independent. | Depends on real requirements. | Tasks may move across projects or have separate workflows. |
| Folder → File | Files may be shared or privately owned. | Depends on model; avoid `ALL` if shared. | Deleting a folder must not necessarily delete shared files. |

This table is an **analytical guide**, not a mandatory formula. Relationships with identical annotations can have different ownership in two systems.

### 24.1. When only creating and updating together are needed

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private List<OrderLine> lines;
```

No REMOVE, REFRESH, or DETACH cascades. This can fit when children must not be auto-deleted with the parent yet need to persist/merge together. However, if children are truly dependent with a non-null FK, the service still must define **how to validly delete the parent**.

### 24.2. When only creating new children is needed

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

This configuration is much narrower than `ALL`. It does not implicitly allow merging/refreshing/detaching/removing children when operating on the parent.

### 24.3. When should no cascade be chosen?

For independent references:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "product_id")
private CatalogProduct product;
```

No cascade is the right choice in many models: products are created, updated, and deleted via the catalog service, not through the order lifecycle.

## 25. Do not use cascade to fix inconsistent bidirectional relationships

Setting `cascade = ALL` **does not make JPA automatically fix object graphs missing owning-side links**.

Wrong example:

```java
PurchaseOrder order = new PurchaseOrder("PO-001");
OrderLine line = ...;

// Only adding to order.lines,
// while line.order stays null.
order.getLines().add(line);
```

When `OrderLine.order` is the owning side with a `NOT NULL` FK, failing to set the owner can cause INSERT failures or wrong FK values. Cascade PERSIST only propagates the operation; it **does not replace business helpers that establish relationships properly**.

Helper pattern:

```java
public void addLine(
        CatalogProduct product,
        int quantity,
        BigDecimal price
) {
    requireDraft();

    OrderLine line = new OrderLine(
        this,
        product,
        quantity,
        price
    );

    lines.add(line);
}
```

Creating the child with `order = this` and adding to the collection keeps both sides consistent.

Similarly, with orphanRemoval, remove the child from the collection and update the owning side appropriately so the object graph accurately expresses "no longer belongs to parent."

## 26. Cases prone to dangerous cascade cycles

### 26.1. Cascading in both directions on a bidirectional relationship

```java
// In Parent:
@OneToMany(mappedBy = "parent", cascade = CascadeType.ALL)
private List<Child> children;

// In Child: dangerous.
@ManyToOne(cascade = CascadeType.ALL)
private Parent parent;
```

Placing `ALL` from Child up to Parent is unnecessary to sync FKs and can cause remove operations from a child to reach the parent. The provider must handle graph traversal per its semantics, yet **the business effect is still wrong** if deleting one child deletes the parent and sibling children.

### 26.2. Cascading from many entities to one shared entity

```text
OrderLine A --ALL--> Product X
OrderLine B --ALL--> Product X
OrderLine C --ALL--> Product X
```

A shared entity can suffer remove or refresh/merge operations from multiple unrelated sources. Deleting one small owner can impact another owner's data.

### 26.3. Cascading across multiple child-dependent levels

```text
Customer --ALL--> Order --ALL--> Line
```

Even if Order → Line is valid, Customer → Order may be **invalid** because deleting a customer would delete orders and all history. Evaluate each level; never deduce "since it is 1–N, use ALL."

## 27. Migration: reviewing risk when adding `ALL` to a running system

Suppose current code has:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

A developer adds:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.ALL
)
private List<PurchaseOrder> orders;
```

A single annotation change can alter semantics for many existing use cases:

- `em.remove(customer)` can now propagate to all orders.
- `em.merge(customerDetachedGraph)` can merge orders and child graphs.
- `em.refresh(customer)` can refresh orders too.
- `em.detach(customer)` can detach orders.
- `em.persist(customer)` can attempt persisting orders in the graph when not all are new.

This is a **high-risk runtime behavior change**, even when the SQL schema does not change.

### 27.1. Review before changing the annotation

Questions to check:

1. Does the target entity exist independently?
2. Do multiple parents reference the child?
3. Which use cases call `remove`, `merge`, `refresh`, `detach` on the source?
4. Is the source loaded and passed around as a detached graph from UI/cache/session?
5. Are callbacks, auditing, soft delete, or retention policies involved?
6. Does the database have other FKs pointing to the target entity?
7. How large is the graph, and how many rows could a cascade DELETE touch?
8. Is optimistic locking/versioning present at the right invariant boundary?
9. Are bulk SQL jobs or other applications writing to the same tables?
10. Are backup, migration, rollout, and config rollback plans needed?

### 27.2. Do not look only at the SQL schema

A database FK constraint does not reveal the full semantics of JPA cascades. Changing to `cascade=ALL` can cause the provider to emit extra `DELETE`s or merge graph state that was previously untouched.

You must inspect code paths using EntityManager, repository remove/delete, detached merges, refreshes, detaches, and transaction boundaries. That is a real project code review task; this lesson provides the evaluation criteria.

## 28. Testing cascade risks with integration tests

Because cascade governs what data is actually written or deleted, **integration tests with a database** matter more than checking that an annotation exists.

Assume the test environment has:

- `PurchaseOrder`, `OrderLine`, `CatalogProduct` as in Section 6.
- `EntityManagerFactory emf` created from a test persistence unit.
- JUnit 5.
- An isolated database initialized with suitable fixtures.

### 28.1. Persisting order saves lines together

```java
@Test
void persistOrderCascadesToLines() {
    EntityManager em = emf.createEntityManager();
    Long orderId;

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        CatalogProduct product =
                em.find(CatalogProduct.class, existingProductId);

        PurchaseOrder order =
                new PurchaseOrder("PO-TEST-CASCADE-001");

        order.addLine(
            product,
            2,
            new BigDecimal("90000.00")
        );

        em.persist(order);
        tx.commit();
        orderId = order.getId();
    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        PurchaseOrder reloaded = verify.find(
            PurchaseOrder.class,
            orderId
        );

        assertNotNull(reloaded);
        assertEquals(1, reloaded.getLines().size());
    } finally {
        verify.close();
    }
}
```

Verify the business requirement of **persisting children together**. No need to assert how many INSERT statements the provider emitted.

### 28.2. Deleting order must not delete product

```java
@Test
void removingOrderDoesNotRemoveSharedProduct() {
    EntityManager em = emf.createEntityManager();

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        PurchaseOrder order =
                em.find(PurchaseOrder.class, existingOrderId);

        em.remove(order);
        tx.commit();
    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        assertNull(
            verify.find(PurchaseOrder.class, existingOrderId)
        );

        assertNotNull(
            verify.find(CatalogProduct.class, existingProductId)
        );
    } finally {
        verify.close();
    }
}
```

This test is critical because if someone accidentally adds `cascade = ALL` to `OrderLine.product`, order deletion can break the product lifecycle. Fixture data must ensure the tested order has a line referencing `existingProductId`.

### 28.3. Orphan removal deletes only the detached line

```java
@Test
void removingOneLineKeepsOrderAndOtherLines() {
    EntityManager em = emf.createEntityManager();
    Long removedLineId;
    Long keptLineId;

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            existingDraftOrderId
        );

        OrderLine removed = order.getLines().get(0);
        OrderLine kept = order.getLines().get(1);

        removedLineId = removed.getId();
        keptLineId = kept.getId();

        order.removeLine(removed);
        tx.commit();
    } finally {
        em.close();
    }

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(verify.find(OrderLine.class, removedLineId));
        assertNotNull(verify.find(OrderLine.class, keptLineId));
        assertNotNull(
            verify.find(PurchaseOrder.class, existingDraftOrderId)
        );
    } finally {
        verify.close();
    }
}
```

The fixture must have at least two lines in `existingDraftOrderId`. The test verifies **orphanRemoval** does not accidentally delete the parent or sibling.

### 28.4. Testing `REFRESH` risk

A test can:

1. Open a transaction, load order and line.
2. Edit quantity on the managed line without flushing.
3. Call `em.refresh(order)` when the relationship configures `CascadeType.REFRESH`.
4. Verify local state was replaced by database state per provider semantics.
5. Roll back/clean up the test transaction.

This test shows cascade REFRESH **is not always a harmless read operation**.

### 28.5. Testing `DETACH` risk

A test can:

1. Load order and line in a persistence context.
2. Call `em.detach(order)`.
3. Verify `em.contains(order) == false`; with cascade DETACH, verify line state accordingly.
4. Edit line after detach.
5. Commit a transaction without re-merging and re-read in a new context.
6. Verify edits on the detached instance **were not automatically persisted**.

### 28.6. Testing version conflicts

Two independent transactions editing an entity require `@Version`/locking; tests should verify stale versions do not silently overwrite. If business invariants cover the whole child collection, test conflicts on root/children per the actual locking strategy.

Test examples use JUnit `@Test` and assertions, requiring corresponding imports plus `jakarta.persistence.*` and `java.math.BigDecimal`. Do not copy raw fixture variables like `existingOrderId` into production without initializing them.

## 29. Common errors when using `CascadeType.ALL`

| Symptom | Common cause | Remedy |
|---|---|---|
| Deleting order deletes or tries to delete product | `ALL/REMOVE` from line to product. | Remove cascade toward shared entity. |
| Deleting one child affects parent and siblings | Cascade REMOVE from child to parent. | Cascade only in the direction of genuine ownership. |
| Deleting user causes FK error on roles | `ManyToMany(cascade=ALL)` tries to delete shared Role. | Do not REMOVE/ALL roles; manage join table only. |
| Persisting aggregate throws "detached entity passed to persist" | PERSIST cascades to an already existing/detached entity. | Cascade only to new owned children; existing referenced entities must be validly linked. |
| Merging detached graph loses data | Cascade MERGE copies stale state or incomplete collection. | Use DTO/command, load managed aggregate, check version, apply explicit changes. |
| Refreshing parent loses child edits | `ALL` includes REFRESH. | Refresh intentionally or remove REFRESH from cascade set. |
| After detaching parent, child edits are not saved | `ALL` includes DETACH. | Follow proper lifecycle; do not assume child stayed managed. |
| Removing a line from collection leaves row in DB | Only cascade REMOVE, no orphanRemoval or owning side not updated properly. | Use `orphanRemoval=true` if child must delete on detach; update both sides. |
| Removing from collection deletes shared entity | Orphan removal used on entity without exclusive ownership. | Do not use orphan removal for shareable/transferable children. |
| Deleting parent hits FK violation | Another entity still references target; cascade graph or DB constraints mismatch. | Determine deletion scope and FKs; do not blindly expand `ALL`. |
| `cascade=ALL` present, yet bulk DELETE leaves children | Bulk JPQL/native delete skips entity-by-entity cascade. | Design bulk SQL/DB constraints explicitly. |
| DB row deleted via non-JPA SQL, yet entity in context lives on | Cache/context not invalidated by external SQL. | Manage `clear`/evict and transactions properly. |
| Cascade DELETE runs too slow | Huge graph or provider processing many children. | Evaluate batching, archiving, dedicated DB cascade, or another deletion workflow. |
| Entity callbacks/audits do not run as expected | Using DB ON DELETE CASCADE or bulk SQL instead of JPA remove. | Pick a deletion mechanism matching audit/callback requirements. |
| Adding ALL causes deleting customer to delete all orders | Cascading across 1–N relationship lacking lifecycle ownership. | Do not cascade REMOVE across order history. |
| Placing ALL on both sides of the same relationship | Confusing symmetric cascade with FK sync. | Keep cascade direction from aggregate root to dependents. |
| EntityManager merge returns unexpected state while input remains unmanaged | Misunderstanding merge semantics. | Use returned managed instance; avoid merging client graphs. |
| Order line added from UI disappears after reload | Only modified inverse collection, forgot owning-side FK field. | Helper updates both sides of the relationship. |
| Rollback leaves Java object showing edited state | DB rollback does not automatically revert all in-memory objects. | Use a fresh context when continuing. |
| `@Version` still fails to prevent accidental deletion | Version guards concurrency, not business ownership. | Fix cascade graph and authorization/domain invariants. |
| Using `CascadeType.ALL` to fix lazy loading errors | Confusing cascade with fetching. | Design queries, fetch joins/entity graphs, and transactions properly. |

## 30. An operation-by-operation decision process

Instead of picking `ALL` or none by intuition, evaluate each of the five operations.

### 30.1. PERSIST

Ask: **Is the target entity typically created new together with the source entity?**

- Yes, new child belonging to aggregate → consider `PERSIST`.
- No, target entity already exists like Customer/Product → usually no cascade.

### 30.2. MERGE

Ask: **Do we genuinely want to copy the target entity's state when merging a detached source?**

- Yes, complete and trusted graph with versions/guards → can consider `MERGE`.
- No, receiving commands/DTOs or independent target entity → usually no cascade.

### 30.3. REMOVE

Ask: **Should deleting the source be allowed to permanently delete the target?**

- Yes, target only lives with source and has no separate retention → consider `REMOVE`.
- No, target is shared or has separate history → **do not cascade REMOVE**.

### 30.4. REFRESH

Ask: **Should refreshing the source discard all unsaved local edits on the target?**

- Yes, refreshing the whole graph is intentional → consider `REFRESH`.
- No or unclear → no need to rush adding REFRESH.

### 30.5. DETACH

Ask: **Should detaching the source stop tracking the target?**

- Yes, lifecycles of both objects are tightly bound and context needs to detach the entire graph → consider `DETACH`.
- No, code still needs to update the target as managed → avoid unnecessary DETACH cascade.

**Only when all five questions are clearly answered in the affirmative** does `CascadeType.ALL` genuinely reflect intent.

## 31. Analysis practice scenarios

### Scenario A: customer and orders

A customer has 200 paid orders. Design:

```java
@OneToMany(mappedBy = "customer", cascade = CascadeType.ALL)
private List<PurchaseOrder> orders;
```

**Risk:** if deleting the customer to process an account closure request, `REMOVE` can propagate to all 200 orders and their detail data. Systems needing to retain invoices/reconciliation may violate retention rules.

**Design direction:** evaluate anonymization, soft-deletion, preserving historical orders, and separating lifecycles. Do not auto-cascade REMOVE merely because the relationship is one-to-many.

### Scenario B: posts and tags

A `Post` has many `Tag`s, and tags are used across many posts. `Post.tags` is `@ManyToMany`.

**Risk:** `CascadeType.ALL` can cause deleting a post to attempt deleting shared tags.

**Design direction:** do not cascade REMOVE onto Tag. Only manage post-tag links and let Tag have its own managed lifecycle.

### Scenario C: order and order lines

Order lines have no meaning without an order, are not shared, and services manage line edits through the aggregate root.

**Conclusion:** `ALL + orphanRemoval` can fit if propagating MERGE/REFRESH/DETACH down to lines is also acceptable. If only PERSIST + REMOVE are actually needed, pick the narrower set.

### Scenario D: account and UI preferences

Preferences only exist with one account; are unshared; deleting the account means deleting preferences.

**Conclusion:** `@OneToOne(cascade = ALL, orphanRemoval = true)` is a reasonable candidate. Still verify account deletion policies and whether refreshing/detaching/merging the whole graph is truly desired.

### Scenario E: employee and department

An employee belongs to a department, with many employees in the same department.

**Conclusion:** `@ManyToOne Department` usually has no cascade. Deleting an employee must not delete the department. When transferring departments, edit the FK/relationship in a separate transaction with its own invariants.

### Scenario F: folder and files

Each file can belong to multiple collections or be shared by multiple users. Deleting a folder should only remove the link or reference status.

**Conclusion:** do not assume a file is a dependent entity merely because it is held in a collection; `ALL` can lead to deleting data other users rely on.

### Scenario G: order with payment history

`Order` has multiple `PaymentTransaction`s recorded and reconciled. When an order is cancelled, payment data must still be retained.

**Conclusion:** do not arbitrarily cascade REMOVE from order to payment history; use business statuses, retention, and separate refund workflows.

## 32. Self-check questions

**1. What does `CascadeType.ALL` include?**

It includes `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. Not just persist and remove.

**2. Is it mandatory to enable cascade on both sides of a bidirectional relationship?**

No. Cascade is directional and independent of syncing owning/inverse sides. Usually it flows from aggregate root to dependents, not both ways.

**3. Should a `@ManyToOne` from OrderLine to Product use `ALL`?**

Usually no, because Product is independent and can be shared by many OrderLines. `ALL` includes REMOVE/MERGE/REFRESH/DETACH which do not fit its lifecycle.

**4. Why is `@ManyToMany(cascade = ALL)` dangerous?**

Target entities are usually shared. Cascade REMOVE can try to delete shared entities instead of only join-table rows, and REMOVE here is also not portable per JPA.

**5. Does `CascadeType.REMOVE` auto-delete a child when removing it from a collection?**

Not merely from removing from the collection. That case is the goal of `orphanRemoval = true` when the child belongs to the parent's lifecycle.

**6. Is `orphanRemoval = true` included in `CascadeType.ALL`?**

No. It is a separate attribute on `@OneToOne`/`@OneToMany`.

**7. Why must `CascadeType.MERGE` be evaluated carefully?**

It can copy stale detached graph state into a managed graph, overwriting data if proper versioning and application command semantics are lacking.

**8. Can `CascadeType.REFRESH` cause data loss?**

It can discard pending local changes on refreshed children when propagating from the parent via cascade.

**9. What does `CascadeType.DETACH` do?**

When detaching the parent, it can detach targets along the configured edge, stopping subsequent edits on them from being automatically tracked by JPA.

**10. Is JPA cascade equivalent to SQL `ON DELETE CASCADE`?**

No. JPA cascade propagates entity operations in the persistence context; SQL ON DELETE CASCADE is a database constraint triggered on row deletion.

**11. Does bulk JPQL DELETE invoke cascade REMOVE like `em.remove(entity)`?**

Not via standard entity-by-entity mechanics. You must design FKs/DB cascades or appropriate bulk handling.

**12. With `@Version`, is accidentally cascading REMOVE to Product now safe?**

No. `@Version` guards concurrency; it cannot understand the policy "orders must not delete shared products."

**13. Why might deleting an Order delete Lines yet not Customer?**

Lines are aggregate-dependent; Customer is an independent entity referenced by many orders with its own lifecycle.

**14. Does `fetch = LAZY` mean `CascadeType.ALL` only works if the collection was read beforehand?**

Do not view cascade through fetch like that. Cascade operations are defined by mapping/persistence semantics; the provider may have to access related data to carry out the operation. LAZY and cascade solve two different concerns.

**15. If an aggregate only needs creating new children together with the parent, what should be chosen?**

Consider `CascadeType.PERSIST` instead of `ALL`, if you do not want to auto-merge/remove/refresh/detach children.

**16. After `em.remove(order)` succeeds, is it definitely deleted in the database?**

Not yet. SQL may run at flush/commit, and the transaction can still roll back. Treat the result as durable only after commit succeeds.

**17. To remove a persistent child and delete it from the DB when detaching from parent, which feature fits?**

`orphanRemoval = true` on `@OneToMany` or `@OneToOne` if the child has dependent ownership/lifecycle by design.

**18. Why shouldn't you receive a detached graph missing fields from REST and `merge` the whole thing?**

Because an incomplete or stale graph can modify/delete data unintentionally. Accept a command DTO, load the managed aggregate, and apply intentional changes.

## 33. Summary: `ALL` must be justified by lifecycle, not convenience

`CascadeType.ALL` is a powerful tool for managing **tightly bound entity lifecycle graphs**. Within the right scope, it helps create aggregates in a single transaction, delete dependent entities, and keep the object graph aligned with JPA operations.

Yet because `ALL` includes **PERSIST, MERGE, REMOVE, REFRESH, and DETACH**, one short annotation can accidentally:

- Delete shared entities.
- Persist/merge objects outside the source's authority.
- Overwrite with stale detached state.
- Wipe pending changes on refresh.
- Stop dirty checking on detach.
- Trigger multi-level side effects across huge graphs.

Pattern suitable when children belong to parent's lifecycle:

```java
// Aggregate root:
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Pattern suitable for shared entities:

```java
// Reference without lifecycle ownership:
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private CatalogProduct product;
```

Selective pattern when only a few operations are needed:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private List<OrderLine> lines;
```

One question should precede every `cascade = CascadeType.ALL`:

> **If someone calls `remove`, `merge`, `refresh`, or `detach` on the source entity, are we certain that operation should propagate to every target across this relationship?**

If uncertain, **choose narrower cascades operation by operation** and explicitly define transactions, orphan removal, ownership, and database constraints. That is how to gain the benefits of JPA cascades without turning Java relationships into a source of data risk.

### References

- [Jakarta Persistence — official specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `CascadeType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/cascadetype)
- [Jakarta Persistence API — `@OneToMany`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/onetomany)
- [Jakarta Persistence API — `@ManyToOne`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/manytoone)
- [Jakarta Persistence API — `@ManyToMany`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/manytomany)
- [Jakarta Persistence API — `@OneToOne`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/onetoone)
