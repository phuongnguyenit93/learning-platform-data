# Managing Child Entities with Properly Scoped cascade and orphanRemoval

In JPA, operating on one entity often entails changes to related entities. For example, an order has multiple order lines: when creating an order, the system needs to save its lines; when removing a line from an order, the system must decide whether to delete the line record, keep it, or reassign it to another order. Two mechanisms commonly used for this are **cascade** and **`orphanRemoval`**.

Misusing these two mechanisms can cause unintended data loss, especially when multiple entities reference a shared object. Therefore, the first question is not "which annotation should I add?", but **which entity actually owns the lifecycle of the child entity?**

This hands-on guide builds the **`PurchaseOrder` – `OrderLine`** aggregate with JPA/Hibernate, applies `cascade` and `orphanRemoval` within the proper scope, handles updates through a transactional Service, and highlights designs to avoid.

## 1. Define Ownership Boundaries Before Mapping

Consider a sales system with:

- `PurchaseOrder`: an order, with an ID, status, and version.
- `OrderLine`: an order line, with SKU at order time, quantity, and unit price; it exists only within a single order.
- `Product`: a product in the catalog, which can be used by many orders.
- `Customer`: a customer who can own many orders.

The appropriate lifecycle relationships are:

```text
Customer (exists independently)
   |
   +-------> PurchaseOrder (aggregate root)
               |
               +-------> OrderLine A (exclusively belongs to one order)
               |
               +-------> OrderLine B (exclusively belongs to one order)

Product (shared data, outside PurchaseOrder's lifecycle)
```

**`OrderLine` is a child entity under the exclusive ownership of `PurchaseOrder`.** When an order ceases to exist, its lines cease to exist as well. When a line no longer belongs to any order, there is usually no business reason to keep that line record.

Conversely, `Product` or `Customer` must not be deleted simply because an order is deleted. This is the critical boundary for deciding where to place `cascade`.

| Relationship | Who manages the lifecycle? | Cascade delete? | `orphanRemoval`? |
|---|---|---|---|
| `PurchaseOrder → OrderLine` | `PurchaseOrder` exclusively manages each `OrderLine` | Can be used; fits exclusive ownership | Can be used |
| `OrderLine → Product` | `Product` exists independently | **No** | No |
| `PurchaseOrder → Customer` | `Customer` exists independently | **No** | No |
| `Student ↔ Course` (many-to-many) | Each side exists independently | Do not cascade delete the other side's entity | Do not use |

A practical rule of thumb: **If the link to the parent object is removed, does the child object still have meaning and can it be referenced by another entity?** If yes, you generally should not use `orphanRemoval=true` and should not cascade delete operations from parent to child.

## 2. Distinguishing cascade and orphanRemoval

### 2.1. Cascade Propagates EntityManager Operations

`cascade` specifies which JPA operations executed on the parent entity should propagate to associated entities.

| `CascadeType` | Propagated Operation | Use Case |
|---|---|---|
| `PERSIST` | `persist(parent)` propagates to new child objects | Create an order and its lines in a single save |
| `MERGE` | `merge(parent)` propagates to child objects | Merge detached state; data sources must be controlled |
| `REMOVE` | `remove(parent)` propagates to child objects | Deleting the parent deletes exclusively owned children |
| `REFRESH` | `refresh(parent)` propagates to children | Refresh managed state |
| `DETACH` | `detach(parent)` propagates to children | Detach the entire entity graph from the persistence context |
| `ALL` | All of the operations above | Use only when children truly belong to the parent's lifecycle |

Example:

```java
@OneToMany(mappedBy = "purchaseOrder", cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();
```

When `entityManager.persist(order)` is called, newly associated `OrderLine` instances are persisted along with it. However, **`PERSIST` does not mean "removing an element from the list deletes the row from the database"**.

### 2.2. orphanRemoval Handles Child Objects Removed from an Ownership Relationship

`orphanRemoval=true` is designed for `@OneToOne` or `@OneToMany` relationships with lifecycle ownership. When a persisted child entity is removed from its relationship with the parent, the provider schedules deletion of the child entity when the persistence context is synchronized with the database.

```java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Example behavior:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 10L);
OrderLine oldLine = order.getLines().get(0);
order.removeLine(oldLine.getId());
// At flush/commit: the line detached from order is DELETED.
```

Comparison of the two mechanisms:

| Scenario | `cascade=REMOVE` only | With `orphanRemoval=true` |
|---|---|---|
| Delete parent entity via `EntityManager.remove(parent)` | Propagates delete to children | Dependent children are also deleted |
| Remove an element from collection while keeping parent | Does not automatically mean deleting the child entity | The detached child is deleted |
| Create a new parent along with new children | Requires `PERSIST` or `ALL` | `orphanRemoval` by itself does not persist children |
| Reference to a shared entity | Risks accidentally deleting shared data | Unsuitable for shared relationships |

For an aggregate whose children belong completely to the parent's ownership, combining `cascade=ALL` with `orphanRemoval=true` is often convenient. For more complex lifecycles, list the exact `CascadeType` values needed rather than defaulting to `ALL`.

> `orphanRemoval` is **not** a garbage collection mechanism for every entity no longer referenced in Java. It acts on changes to managed JPA relationships according to the mapping and persistence context rules.

## 3. Hands-On: Designing the PurchaseOrder – OrderLine Entities

The example uses the `jakarta.persistence` API (Spring Boot 3+, Jakarta Persistence 3). Getters follow standard JavaBean conventions; the sample focuses on lifecycle management and can be extended with application-specific validation and domain rules.

### 3.1. Aggregate Root PurchaseOrder

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 30)
    private String status = "DRAFT";

    @OneToMany(
        mappedBy = "purchaseOrder",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // JPA
    }

    public static PurchaseOrder draft() {
        return new PurchaseOrder();
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getStatus() {
        return status;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(String sku, int quantity, BigDecimal unitPrice) {
        requireDraft();
        OrderLine line = new OrderLine(sku, quantity, unitPrice);
        line.attachTo(this);
        lines.add(line);
    }

    public void changeQuantity(Long lineId, int quantity) {
        requireDraft();
        findLine(lineId).changeQuantity(quantity);
    }

    public void removeLine(Long lineId) {
        requireDraft();
        Iterator<OrderLine> iterator = lines.iterator();
        while (iterator.hasNext()) {
            OrderLine line = iterator.next();
            if (Objects.equals(line.getId(), lineId)) {
                iterator.remove();
                line.detachFromOrder();
                return;
            }
        }
        throw new OrderLineNotFoundException(id, lineId);
    }

    private OrderLine findLine(Long lineId) {
        return lines.stream()
            .filter(line -> Objects.equals(line.getId(), lineId))
            .findFirst()
            .orElseThrow(() -> new OrderLineNotFoundException(id, lineId));
    }

    private void requireDraft() {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only a DRAFT order can change its lines");
        }
    }
}
```

Notable design characteristics:

1. **`PurchaseOrder` is the gateway for modifying the collection.** Callers cannot grab `getLines()` and directly call `clear()` or `add()`.
2. `addLine`, `removeLine`, and `changeQuantity` enforce the order status rule in a single place.
3. `removeLine` searches only within **the current order's own collection**. A `lineId` belonging to another order cannot be used to delete across aggregate boundaries.
4. For newly created entities not yet persisted, `OrderLine`'s `id` may be `null`. The `removeLine(id)` example targets lines that already have an ID; to remove an unsaved line added in memory, you can add a dedicated command based on a stable business identifier.
5. The collection uses `List`, avoiding placing a transient entity into a `Set` whose `equals/hashCode` relies on an unassigned ID.

### 3.2. Child Entity OrderLine and the Owning Side

```java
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

@Entity
@Table(name = "purchase_order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "purchase_order_id", nullable = false)
    private PurchaseOrder purchaseOrder;

    @Column(nullable = false, length = 64)
    private String productSku;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {
        // JPA
    }

    OrderLine(String productSku, int quantity, BigDecimal unitPrice) {
        if (productSku == null || productSku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Unit price must be non-negative");
        }
        this.productSku = productSku;
        this.unitPrice = unitPrice;
        changeQuantity(quantity);
    }

    void attachTo(PurchaseOrder order) {
        if (purchaseOrder != null && purchaseOrder != order) {
            throw new IllegalStateException("Line already belongs to another order");
        }
        purchaseOrder = order;
    }

    void detachFromOrder() {
        purchaseOrder = null;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        quantity = newQuantity;
    }

    public Long getId() {
        return id;
    }

    public String getProductSku() {
        return productSku;
    }

    public int getQuantity() {
        return quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

With bidirectional mapping:

- `OrderLine.purchaseOrder`, declared with `@ManyToOne` and `@JoinColumn`, is the **owning side** directly managing the `purchase_order_id` foreign key.
- `PurchaseOrder.lines`, configured with `mappedBy="purchaseOrder"`, is the **inverse side** representing the child collection.
- Every operation must keep both sides consistent **in memory**, because updating only one side causes business code to observe inconsistent data and may produce unintended SQL.
- `nullable=false` expresses the rule that any surviving order line must belong to an order. When `removeLine` breaks the association, `orphanRemoval` deletes the child row at flush/commit; we do not expect to keep a row with `purchase_order_id=NULL`.

The example intentionally stores `productSku` and `unitPrice` as a **snapshot** rather than cascading to a `Product` entity. If you instead map:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

then **do not add `cascade=REMOVE` or `cascade=ALL`** to the relationship with `Product`: deleting an order line must never delete a product from the catalog.

## 4. Repository and Service: Modifying Through the Aggregate Root

The aggregate root's repository is the primary entry point:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

In basic business logic, there is no need to expose a delete endpoint using `OrderLineRepository.deleteById(lineId)`. Doing so can bypass order status checks, ownership verification, and synchronization of the root's collection.

### 4.1. Creating a New Order Along with Its Lines

```java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderService {
    private final PurchaseOrderRepository orders;

    public PurchaseOrderService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public Long createDraft() {
        PurchaseOrder order = PurchaseOrder.draft();
        order.addLine("BOOK-JPA", 2, new BigDecimal("199.00"));
        order.addLine("PEN-BLUE", 3, new BigDecimal("12.50"));

        return orders.save(order).getId();
    }

    @Transactional
    public void addLine(Long orderId, String sku,
                        int quantity, BigDecimal unitPrice) {
        PurchaseOrder order = requiredOrder(orderId);
        order.addLine(sku, quantity, unitPrice);
        // Managed entity: JPA tracks the updated collection and PERSISTs the child.
    }

    @Transactional
    public void changeQuantity(Long orderId, Long lineId, int quantity) {
        PurchaseOrder order = requiredOrder(orderId);
        order.changeQuantity(lineId, quantity);
        // Dirty checking UPDATEs the corresponding OrderLine.
    }

    @Transactional
    public void removeLine(Long orderId, Long lineId) {
        PurchaseOrder order = requiredOrder(orderId);
        order.removeLine(lineId);
        // orphanRemoval schedules DELETE for the corresponding OrderLine.
    }

    private PurchaseOrder requiredOrder(Long orderId) {
        return orders.findById(orderId)
            .orElseThrow(() -> new PurchaseOrderNotFoundException(orderId));
    }
}
```

`PurchaseOrderNotFoundException` and `OrderLineNotFoundException` are domain exceptions specific to your system; they can be mapped to HTTP `404`. When an API manipulates a line via `/orders/{orderId}/lines/{lineId}`, verify that the line truly belongs to the specified order.

**You do not need to call `orders.save(order)` after every mutation on a managed entity** inside a transaction; JPA uses dirty checking on flush/commit. Conversely, when creating a new aggregate with `save(order)`, cascade persist saves the new lines together with the order.

With `@OneToMany`'s default `FetchType.LAZY`, accessing `getLines()` inside a transaction initializes the collection on demand. For read paths loading many orders, use DTO projections, `@EntityGraph`, or an appropriate fetch join to avoid N+1 queries; do not switch the whole collection to `EAGER` just for convenience when updating.

### 4.2. Expected SQL Statements

When creating an order with two lines:

```sql
INSERT INTO purchase_orders (status, version) VALUES ('DRAFT', 0);
INSERT INTO purchase_order_lines
    (purchase_order_id, product_sku, quantity, unit_price)
VALUES (?, 'BOOK-JPA', 2, 199.00);
INSERT INTO purchase_order_lines
    (purchase_order_id, product_sku, quantity, unit_price)
VALUES (?, 'PEN-BLUE', 3, 12.50);
```

When removing a line from the collection via `removeLine`:

```sql
DELETE FROM purchase_order_lines
WHERE id = ?;
```

This illustrates the intended semantics of the statements, **not a verbatim SQL guarantee** across every JPA provider: flush ordering, exact SQL syntax, and version predicates depend on the mapping, ID generation strategy, and Hibernate/provider in use.

## 5. Adding, Updating, and Removing Children: How Do They Differ?

| User Intent | Operation on Root | Expectation |
|---|---|---|
| Add a new line | `order.addLine(...)` | `INSERT` new line on flush, via `PERSIST` |
| Change quantity of existing line | `order.changeQuantity(lineId, ...)` | `UPDATE` that specific line |
| Remove a line from the order | `order.removeLine(lineId)` | `DELETE` the removed line, via `orphanRemoval` |
| Delete the entire order | `repository.delete(order)` | Delete the order and all exclusively owned lines |
| Move a line to another order | Not supported as a standard operation | Define explicit business semantics and transfer strategy |

For new, unpersisted data, do not rely on orphan removal to "clean up" objects that were never saved. JPA defines `orphanRemoval` primarily for managed child entities; handling new, detached, or already removed objects has different constraints. If you create and then discard a line in memory before the first persist, simply not keeping it in the final collection is enough so no row is created.

### 5.1. Why Not Replace the Entire List Directly from the Request?

A very common anti-pattern:

```java
// DO NOT do this directly with client JSON requests.
order.setLines(request.getLines());
orders.save(order);
```

If the request only sends a partial list, omitted lines can be interpreted as removed, triggering mass deletions when `orphanRemoval=true`. Replacing the Hibernate-tracked collection with a brand new collection instance can also cause orphan management errors or inconsistent state, depending on mapping and provider.

Design **commands with clear business intent** instead:

```text
POST   /orders/{orderId}/lines           add a line
PATCH  /orders/{orderId}/lines/{lineId}  change quantity
DELETE /orders/{orderId}/lines/{lineId}  remove a line
```

If you genuinely need an endpoint to **replace the entire list**, state explicitly that it is a *full replacement*, verify ownership of all IDs, diff the old vs. new ID lists inside a single transaction, and explicitly determine which lines to **update**, **insert**, or **delete**. Never treat the absence of an item in a PATCH-style payload as a delete command.

### 5.2. Why Not Delete Children Directly via a Bulk Query?

```java
@Modifying
@Query("delete from OrderLine l where l.purchaseOrder.id = :orderId")
int deleteAllLinesByOrderId(Long orderId);
```

JPQL bulk deletes and methods like `deleteAllInBatch` operate directly against the database, **bypassing per-entity managed lifecycle behavior**, callbacks, and entity-level cascades. The persistence context may still hold stale entities if the query is invoked after entities were loaded. For managed aggregates, prefer modifying the collection in a controlled manner within a transaction; use bulk queries only when you have explicitly accounted for and designed around their effects on entity state, callbacks, and caching.

## 6. Safety Boundaries When a Child Is Shared Data

Suppose you add an `OrderLine → Product` relationship. One product is referenced by many orders. The following mapping is very dangerous:

```java
// WRONG when Product is a shared entity.
@ManyToOne(cascade = CascadeType.ALL)
private Product product;
```

When an `OrderLine` is deleted, cascade remove may attempt to delete `Product`; the result is either a foreign key constraint violation or data loss if the schema does not guard against it.

Appropriate mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

Additional considerations:

- With `@ManyToMany`, removing an element from the association should normally delete only the **link row** in the join table. Do not cascade `REMOVE` to the entity on the other side if it is shared.
- If an order line is moved from order A to order B, `orphanRemoval` on A may mark that line for deletion. Transferring ownership within a single flush can yield unpredictable behavior; define an explicit transfer command (for example, creating a new line on B and removing the line on A) or choose a model where the child has an independent lifecycle if business rules genuinely allow moving lines.
- For a shared entity that can be "unlinked" yet must continue to exist, use a normal relationship **without `orphanRemoval`**. The decision to delete the shared entity should live in that entity's own business workflow.
- `@OneToOne(orphanRemoval=true)` fits exclusively dependent objects such as a configuration record belonging solely to one aggregate; still verify lifecycle requirements before enabling it.

## 7. Bidirectional Relationships: Always Update Both Sides

In a bidirectional JPA model, `mappedBy` does not mean the parent-side collection is unimportant. On the contrary, the collection determines which orphans are removed from the aggregate, while the field on the child holds the foreign key.

Error-prone patterns:

```java
// Adding only on the parent side without setting the owning side:
order.getMutableLines().add(line);

// Setting only the child FK to null without updating the collection:
line.setPurchaseOrder(null);

// Deleting only via child repository while parent's managed collection still holds a reference:
orderLineRepository.delete(line);
```

In the design built above, `PurchaseOrder`'s helpers update both sides in pairs:

```java
// When adding:
line.attachTo(order);
lines.add(line);

// When removing:
lines.remove(line);
line.detachFromOrder();
```

Do not expose public setters for `purchaseOrder` or a mutable collection outside the aggregate if business rules require going through the root. This also centralizes ownership checks, order status validation, and invariants like "disallow edits on CONFIRMED orders".

Another issue is `equals/hashCode`: if implemented solely using a database-generated ID, two new entities with `id=null` may be considered equal, or their hash code may change after persisting. With a `Set`, this is a common source of missing elements and confusing orphan behavior. Using a `List` and identifying elements to remove by an already assigned ID reduces this class of bugs.

## 8. Transactions, Versioning, and Concurrent Updates

`@Transactional` must span loading the aggregate, checking business rules, mutating the collection, and flushing/committing. Accessing a lazy collection outside a transaction in Hibernate can trigger a `LazyInitializationException`.

### 8.1. Is @Version on the Root Enough to Protect Every Child Change?

`PurchaseOrder` has `@Version`, but when only fields of `OrderLine` are modified, **you cannot assume every JPA provider increments `PurchaseOrder`'s version**. In particular, modifying a scalar field on a child does not necessarily modify the root row. Even when modifying the collection, the fact that the root is the `mappedBy` side affects if and when a provider bumps the version.

If the business rule is that **any change to order lines must increment the version of the whole order**, you can apply optimistic locking to the root in the Service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import java.util.Objects;

@PersistenceContext
private EntityManager entityManager;

private void requireExpectedVersion(
        PurchaseOrder order, Long expectedVersion) {
    if (!Objects.equals(order.getVersion(), expectedVersion)) {
        throw new OrderVersionConflictException(order.getId());
    }
    entityManager.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
}
```

Call `requireExpectedVersion(order, request.expectedVersion())` **inside the transaction before modifying children**. `OPTIMISTIC_FORCE_INCREMENT` instructs the provider to verify and increment the root entity's version; if another transaction modifies the root first, the current transaction will fail instead of silently accepting the change. This lock level reduces concurrency when two users edit different lines of the same order simultaneously, so use it only when you actually require an "order-wide version" invariant.

If business rules allow independent updates per line, you can put a dedicated `@Version` on `OrderLine` and expose a per-line version contract. In that case, identify which order-level invariants still require synchronization via locks or other conditions (e.g., total amount, inventory, CONFIRMED status).

### 8.2. Distinguishing Not Found from Conflict

For `DELETE /orders/10/lines/99`, look up within the scope of `Order 10`. If line 99 does not belong to Order 10, the API contract can respond with `404`. If the client sends an outdated order version, the contract can return `409 Conflict` or `412 Precondition Failed` when using HTTP `If-Match`.

Optimistic locking errors can also surface at flush/commit after the Service has already loaded the entity. Do not blindly catch all such errors to automatically reload the aggregate and retry writing: doing so can overwrite edits made by another transaction. On conflict, the caller needs to inspect the current version and decide whether to reapply the command.

## 9. Considering orphanRemoval vs. Database Foreign Key Constraints

An illustrative schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE purchase_order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    purchase_order_id BIGINT NOT NULL,
    product_sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(19, 2) NOT NULL,
    CONSTRAINT fk_line_order
      FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_quantity_positive CHECK (quantity > 0)
);
```

Exact DDL types/syntax vary by DBMS; the goal is to express a mandatory foreign key and data integrity constraints.

**`orphanRemoval` operates at the ORM layer:** when a line is removed from a managed parent entity's collection, JPA issues a delete statement for that line.

**`ON DELETE CASCADE` operates at the database layer:** when a parent row is deleted directly, the DB automatically deletes child rows via the FK. It does not replace `orphanRemoval` for the "keep parent, delete one line" case. Both mechanisms can coexist, but they require careful design to avoid conflicts between persistence context state and out-of-band deletions outside the ORM.

If direct record deletion via SQL/bulk delete or other services is allowed, those paths do not automatically invoke JPA lifecycle/callbacks. Teams must align on the primary write path and whether database-level safeguards are needed across all write paths.

## 10. Common Mistakes and How to Fix Them

### Mistake 1: Cascade ALL on Every Relationship

**Wrong:** adding `cascade=ALL` to `@ManyToOne Product`, `Customer`, or `@ManyToMany Tag` just to make a single `save()` call persist everything.

**Fix:** cascade according to **lifecycle ownership**. Shared entities are loaded/referenced separately; only children exclusively owned by the root receive cascade remove.

### Mistake 2: Enabling orphanRemoval on a Shared Collection

**Wrong:** removing an association should delete only the link row, yet `orphanRemoval` implies deleting the child entity itself.

**Fix:** use a join table or update the FK appropriately when unlinking an association; delete shared entities only through their own dedicated workflow.

### Mistake 3: Updating Only One Side of a Bidirectional Relationship

**Wrong:** calling `order.lines.add(line)` while `line.purchaseOrder` remains null, or clearing the collection without updating the back-reference.

**Fix:** use `addLine` / `removeLine` on the aggregate root to keep both sides consistent.

### Mistake 4: Binding Request JSON Directly into the Entity and Merging

**Wrong:** receiving a request with a partial child list and replacing the managed entity's collection directly. With `orphanRemoval`, "missing" lines can be deleted.

**Fix:** use DTOs and explicit commands (`add`, `changeQuantity`, `remove`). If performing a full replacement, diff by ID and confirm replacement semantics.

### Mistake 5: Using Bulk Delete While Expecting JPA Cascades

**Wrong:** executing a bulk JPQL query or `deleteAllInBatch` while expecting `@PreRemove`, orphan removal, or per-object cascades to fire.

**Fix:** delete via the EntityManager for aggregates with lifecycle behavior; use bulk deletes only when you have explicitly handled their impact on callbacks, versions, and the persistence context.

### Mistake 6: Detaching a Child from One Parent and "Reattaching" It to Another in the Same Flush

**Wrong:** treating an orphaned child as an independent entity that can be freely moved around. Orphan removal may already have scheduled it for deletion.

**Fix:** clarify whether ownership transfer is allowed. If not, create a new line on the new parent and remove the old line in a single business command; if allowed, consider a model without orphan removal.

### Mistake 7: Assuming Root @Version Alone Protects All Child Fields

**Wrong:** two transactions modify different children while relying solely on the parent's version, even though the provider does not increment the parent version for those edits.

**Fix:** define the desired conflict granularity: forced optimistic locking on the root for the whole aggregate, or separate versions/write conditions per child.

## 11. Verification with Integration Tests

For JPA, critical scenarios must run against a real database or a test environment with mappings and transactions matching production. Key behavioral test cases include:

| Scenario | Initial Data | Expectation After Commit |
|---|---|---|
| Create order with 2 lines | Order does not exist | 1 order, 2 lines with FK pointing to the order |
| Add a line | DRAFT order with 2 lines | 3 lines; existing lines unmodified |
| Change quantity | DRAFT order with line ID 5 | Line 5 is `UPDATE`d, not deleted and re-inserted |
| Remove a line | DRAFT order with IDs 5 and 6 | ID 5 deleted; ID 6 remains with unchanged FK |
| Delete order | Order with owned lines | Order and all its lines deleted; Product/Customer remain |
| Remove line belonging to another order | Order 10 does not own line 99 | Rejected; line 99 and its owning order unchanged |
| CONFIRMED order | Collection has data | Cannot add/update/remove lines; transaction writes no changes |
| Two transactions editing the same aggregate | Two independent transactions read the same version | Per optimistic locking policy, silent overwrite is rejected |

To verify `orphanRemoval` behavior, you must **flush and clear the persistence context** and then query again, rather than inspecting only the in-memory collection:

```java
// Illustrative check inside a test transaction.
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
Long lineToRemove = order.getLines().get(0).getId();

order.removeLine(lineToRemove);
entityManager.flush();
entityManager.clear();

OrderLine removed = entityManager.find(OrderLine.class, lineToRemove);
assert removed == null;
```

In real tests, use JUnit/AssertJ assertions rather than Java `assert`, since assertions may be disabled at runtime. Do not check only that the line disappeared from `getLines()`: that alone does not prove the database deleted it.

For concurrency tests, create two independent transactions and persistence contexts, coordinating read/write ordering to simulate a race condition. Running two sequential updates within the same transaction does not prove optimistic locking works.

## 12. Decision Workflow for Real Projects

Before adding `cascade` or `orphanRemoval` to a relationship, work through these steps in order:

1. Identify the **aggregate root** and which child objects genuinely have dependent lifecycles.
2. Distinguish **exclusively owned** entities from **shared** entities; apply cascade remove/orphan removal only within the proper scope.
3. Choose `@OneToMany`/`@ManyToOne` mappings and the owning side managing the FK; write helper methods to keep both sides synchronized.
4. Encapsulate collection mutations behind domain methods on the root; have the Service load the root and modify it inside `@Transactional`.
5. Clarify whether an API endpoint performs **add**, **update**, **remove**, or **full replace**; never infer delete commands from omitted fields in a payload.
6. Decide on the concurrency policy: per-child versioning or aggregate-wide versioning, and guard the corresponding write paths.
7. Verify after flush/commit that only the intended child rows were affected and shared data remains intact.

In practical JPA development, **cascade governs propagation of persistence operations; `orphanRemoval` governs deletion of children detached from an ownership relationship**. Both are safe only when the relational mapping reflects true lifecycle ownership, operations go through the aggregate root, and each mutation has a clear scope. Under those conditions, saving an order along with its lines or removing a single line becomes predictable, maintainable, and data-safe behavior.
