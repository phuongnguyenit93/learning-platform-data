# Optimistic Locking with Forced Version Increment in Hibernate

In Hibernate, **optimistic locking** helps detect when two transactions concurrently modify the same data based on a stale version. The common mechanism is declaring a `@Version` attribute: each time an entity is successfully updated, Hibernate checks the current version in the database and increments it so other transactions notice that the data has changed.

There is a special scenario: a use case needs to signal to other transactions that **an aggregate or entity has changed from a business perspective, even though the entity's own ordinary attributes did not change**. For instance, a `PurchaseOrder` has a list of `OrderLine`s; a transaction only adds a child line or updates a related entity, while the parent row has no scalar field changes. If you want the root's version to also participate in conflict detection, JPA provides **`LockModeType.OPTIMISTIC_FORCE_INCREMENT`**.

This mode asks the provider to increment the locked entity's version within the transaction, even when the entity has no normal dirty changes to write. It remains **optimistic locking**: it does not hold a row lock to block other transactions like `PESSIMISTIC_WRITE`; conflicts are detected via version checks when the provider performs the corresponding operation.

This lesson explains `@Version`, the differences between `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT`, usage in JPA/Hibernate and Spring Data JPA, coordination with aggregate roots, when the version actually increments, conflict handling, and limitations to understand before applying it.

## 1. Reviewing optimistic locking and `@Version`

Optimistic locking assumes write conflicts do not occur frequently. Instead of locking rows upfront, Hibernate allows multiple transactions to read the same version and then checks whether the data still matches that version upon writing.

A simple entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private int availableQuantity;

    @Version
    private Long version;

    protected InventoryItem() {}

    public InventoryItem(Long id, String name, int quantity) {
        this.id = id;
        this.name = name;
        this.availableQuantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0");
        }
        if (availableQuantity < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        availableQuantity -= quantity;
    }
}
```

Corresponding database columns:

```sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    available_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL
);
```

`@Version` marks the attribute the provider uses to control optimistic locking. The version type must be one of the types supported by Jakarta Persistence/the provider, usually an integer or an appropriate timestamp. This example uses `Long`.

**Do not manually increment or reassign the version field in business code.** Hibernate/JPA manages this value. The application can read the version for display or to include in an API concurrency token, but must not edit the field like a regular property.

### How does Hibernate generate version-checking SQL?

Suppose the database currently holds:

```text
id = 10
available_quantity = 8
version = 4
```

A transaction loads the entity, deducts quantity, and flushes. Illustrative SQL:

```sql
UPDATE inventory_items
SET available_quantity = 5,
    version = 5
WHERE id = 10
  AND version = 4;
```

The `WHERE version = 4` predicate guarantees the update only succeeds if the row is still at the version the transaction read. If another transaction updated earlier and version became 5, this statement fails to update the row as expected; the provider detects an optimistic locking conflict and reports an appropriate error.

Actual SQL shape can vary by dialect, version type, batching, and Hibernate version, but the principle is **atomically comparing the old version and writing the new version**.

## 2. Why is forced version increment needed?

In standard cases, when an entity's persistent fields change, Hibernate automatically increments its version on update. However, not every change in an object model necessarily alters the row version of the entity that the business treats as the **aggregate root**.

Example order model:

```text
PurchaseOrder (root, version = 7)
    ├── OrderLine #1 (quantity = 2)
    └── OrderLine #2 (quantity = 1)
```

Two transactions both load the order at version 7:

- Transaction A adds a new `OrderLine`.
- Transaction B modifies an existing `OrderLine`.
- The write operations focus on the child table; depending on mapping and ownership, the `purchase_orders` row might not be updated like a normal scalar entity.

If the root version does not increment, another transaction relying on root version 7 might not receive a signal that the aggregate has changed through child operations.

This is when you can request **force increment** on the root:

```text
Transaction A:
    Reads PurchaseOrder version 7
    Requests OPTIMISTIC_FORCE_INCREMENT
    Modifies OrderLine
    Root version is incremented per provider mechanism
    Commits

Transaction B:
    Also relies on PurchaseOrder version 7
    Requests OPTIMISTIC_FORCE_INCREMENT
    One transaction fails to validate the old version
    -> Optimistic locking conflict
```

Business meaning: **every operation modifying the aggregate participates in the same version protocol on the root**.

Do not assume Hibernate always increments the parent's version whenever any child entity changes. Versioning behavior also depends on mapping, ownership, and the kind of change. If an invariant requires the root version to reflect aggregate changes, express that policy explicitly and verify it in your actual mapping/operations.

## 3. Distinguishing `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT`

JPA offers two frequently compared optimistic lock modes:

- `LockModeType.OPTIMISTIC`: requests an optimistic lock check for a versioned entity within the transaction. If the version changes in a conflicting way, the provider must report an error. This mode **does not require incrementing version merely because the lock was acquired**.
- `LockModeType.OPTIMISTIC_FORCE_INCREMENT`: requests an optimistic lock check and **increments the entity's version** within the transaction, even when no ordinary state changes need to be written.

| Criterion | `OPTIMISTIC` | `OPTIMISTIC_FORCE_INCREMENT` |
| --- | --- | --- |
| Checks version | Yes | Yes |
| Actively increments version when entity is not dirty | Not required | Yes |
| Used to verify entity was not modified during transaction | Yes | Yes, while also changing version |
| Suitable when signaling change at root is needed | Insufficient if version must increment | Suitable |
| Creates row lock blocking other transactions from the start | No | No |
| Can raise optimistic lock exception | Yes | Yes |
| Can increase writes/version conflicts | Not just from the lock mode | Yes |

### Intuitive example

Suppose a transaction only checks order status without modifying the entity:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

em.lock(order, LockModeType.OPTIMISTIC);
// Only requests optimistic locking version verification.
```

If you want to **increment the version even without editing any field**:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
// Provider is instructed to force a version increment.
```

The two snippets mean different things. Do not replace `OPTIMISTIC_FORCE_INCREMENT` with `OPTIMISTIC` if business logic depends on the root version changing.

### Optimistic locks differ from pessimistic locks

`OPTIMISTIC_FORCE_INCREMENT` is not equivalent to `PESSIMISTIC_FORCE_INCREMENT` or `PESSIMISTIC_WRITE`.

| Lock mode | Primary mechanism |
| --- | --- |
| `OPTIMISTIC` | Checks version, does not force increment merely for locking |
| `OPTIMISTIC_FORCE_INCREMENT` | Checks version and requests version increment |
| `PESSIMISTIC_READ` | Requests pessimistic read lock per DB/provider capabilities |
| `PESSIMISTIC_WRITE` | Requests pessimistic write lock, usually row-lock based |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock and requests version increment |

Choose optimistic force increment when you want to detect conflicts without actively holding row locks throughout the work. If other transactions need to be blocked immediately upon contention, evaluate pessimistic locking and its lock/timeout/deadlock costs.

## 4. Using `EntityManager.lock()` to force increment

JPA example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void recordAggregateChange(Long orderId) {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException(
                "Order not found");
        }

        em.lock(
            order,
            LockModeType.OPTIMISTIC_FORCE_INCREMENT
        );

        // Operations modifying the aggregate happen here.
        // For example, adding/removing OrderLine or changing business state.
    }
}
```

`EntityManager.lock(entity, lockMode)` applies a lock mode to an entity already managed by the current EntityManager. Therefore, load the entity via the current context and then request the lock. Calling lock on a detached object is not a valid way to apply a lock mode; JPA may throw `IllegalArgumentException`.

### Locking right when loading the entity

You can request the lock mode right in `find`:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
```

This makes the use case's intent clear as soon as the entity is loaded: the transaction needs a version check and a version increment.

### Locking on a JPQL query

JPA queries support `setLockMode`:

```java
PurchaseOrder order = em.createQuery(
        "select o from PurchaseOrder o where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .setLockMode(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
    .getSingleResult();
```

If a query returns many entities and the lock mode applies to all returned entities, the number of version updates can increase substantially. Only request force increment on entities whose invariants genuinely require protection.

### An active transaction is required

Optimistic lock modes are used within a clearly bounded transaction. Place the call inside an active transaction; the example above uses `@Transactional`. If the operation is invoked outside a transaction or in a persistence environment that does not support the lock mode as expected, the provider may throw an error or semantics will not fulfill the goal.

## 5. Aggregate root example: modifying order lines while incrementing root version

Suppose `PurchaseOrder` has many `OrderLine`s. The root has `@Version`:

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "purchaseOrder",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @OrderBy("id ASC")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.assignTo(this);
    }

    public void removeLine(OrderLine line) {
        lines.remove(line);
        line.assignTo(null);
    }
}
```

Child entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "purchase_order_id", nullable = false)
    private PurchaseOrder purchaseOrder;

    private String sku;
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    void assignTo(PurchaseOrder order) {
        this.purchaseOrder = order;
    }

    public void changeQuantity(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0");
        }
        this.quantity = quantity;
    }
}
```

In this model, `OrderLine.purchaseOrder` is the owning side of the foreign key. Modifying the collection on `PurchaseOrder.lines` must synchronize the owning side via `addLine`/`removeLine` helpers.

### Service explicitly incrementing the root version

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void addOrderLine(
            Long orderId,
            String sku,
            int quantity) {

        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException(
                "PurchaseOrder does not exist");
        }

        em.lock(
            order,
            LockModeType.OPTIMISTIC_FORCE_INCREMENT
        );

        OrderLine line = new OrderLine(sku, quantity);
        order.addLine(line);

        // Cascade PERSIST/ALL manages the child entity per mapping.
        // Root version is requested to increment even though root scalar fields did not change.
    }
}
```

Two distinct things happen here:

1. `order.addLine(line)` modifies the aggregate and creates the child entity.
2. `em.lock(order, OPTIMISTIC_FORCE_INCREMENT)` requests incrementing the root version, creating a conflict checkpoint for other transactions operating on the same aggregate.

In practice, you can choose whether to call lock before or after editing the collection depending on the flow, though it is good to **request the lock right after loading the root and before executing state-based logic** so concurrency intent is clear. What matters is that all related write paths follow this same protocol.

### Why not rely solely on OrderLine's version?

If two transactions update **two different OrderLines**, each child line can have its own version and both updates are valid. Yet the aggregate may have cross-line invariants, such as:

- Total quantity across the order must not exceed a limit.
- Total order value must stay within a cap.
- At most one line can represent a product group.
- Lines cannot be added once the order transitions to closed status.
- Editing a line must coordinate with root status/approval.

Each child's version only protects that child. Force-incrementing the root version makes operations modifying the aggregate **contend on a single shared version**.

## 6. Conflict detection mechanism when two transactions both force increment

Suppose the initial root row is:

```text
purchase_orders:
    id = 501
    version = 7
```

Two transactions A and B both load root version 7, and then both request `OPTIMISTIC_FORCE_INCREMENT`.

One way to visualize the SQL the provider may execute:

```sql
UPDATE purchase_orders
SET version = 8
WHERE id = 501
  AND version = 7;
```

One transaction updates the row. The other no longer finds a row with `version = 7`, so the provider detects an optimistic locking conflict.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: Read root version 7
    B->>DB: Read root version 7
    A->>DB: Force increment: WHERE version=7
    DB-->>A: Update 1 row, version=8
    B->>DB: Force increment: WHERE version=7
    DB-->>B: Update 0 rows
    DB-->>B: Optimistic lock conflict
    A->>DB: Commit
    B->>DB: Rollback
```

The diagram illustrates one possible execution order. In practice, the provider may defer the version update until flush/commit; the two transactions do not necessarily send SQL right at the `lock` call. The invariant is that only one transaction can validate against the same old version under the optimistic locking protocol.

### This is not a blocking lock

Both A and B can read the same version and continue computing in memory. One transaction does not necessarily have to wait for the other to release a row lock as with pessimistic locking. The conflict is detected when the provider performs the version check/update.

Therefore, if business requirements need to prevent other transactions from entering the critical section right from the start, optimistic force increment does not serve the same goal as `PESSIMISTIC_WRITE`.

### Where can the error surface?

Depending on the provider and when the version check runs, the exception may occur when:

- Calling `lock` or acquiring the lock.
- Calling `flush`.
- `commit`ting the transaction.
- Exiting the transaction through a Spring interceptor.

Do not assume the `em.lock(...)` line is always where the exception is thrown. In Spring, commit failures can happen after the `@Transactional` method body has finished running.

## 7. Does version increment immediately when calling lock?

Do not rely on reading the version field immediately after calling `OPTIMISTIC_FORCE_INCREMENT` to conclude the version has already incremented.

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
Long before = order.getVersion();

em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

Long immediatelyAfter = order.getVersion();
// Do not assume the value here is always before + 1.
```

JPA allows the provider to perform the version increment at an appropriate point within the transaction; incrementing may be deferred until flush or commit. Therefore:

- Do not write business logic depending on version incrementing right at the `lock` line.
- Do not manually increment the `version` field to "sync" the value.
- To verify the outcome, inspect after the transaction completes and load the entity in a fresh Persistence Context.
- Optimistic locking exceptions can also be thrown at flush/commit time rather than when requesting the lock.

### Example post-commit verification

An integration test can:

1. Open a transaction and load the root.
2. Record the current version.
3. Call `OPTIMISTIC_FORCE_INCREMENT`.
4. Commit the transaction.
5. Open a new EntityManager/transaction.
6. Load the root and verify the version changed.

Do not use the same managed instance to inspect database values after commit if the goal is to observe the actually persisted value; the Persistence Context may hold current state without issuing a new SELECT.

## 8. Using `find(..., LockModeType.OPTIMISTIC_FORCE_INCREMENT)`

If you know right at the start of a use case that version must increment, you can use the `find` overload:

```java
@Transactional
public void changeOrderContents(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.OPTIMISTIC_FORCE_INCREMENT
    );

    if (order == null) {
        throw new IllegalArgumentException("Order does not exist");
    }

    // Check state and modify aggregate.
}
```

Advantages:

- Lock policy appears right when the entity is loaded.
- Callers can easily see this use case participates in the version protocol.
- Avoids loading an entity and forgetting to request force increment.

If only certain business branches need the version incremented, calling `em.lock` in those branches may express intent better.

## 9. Using JPQL queries with a lock mode

JPA supports applying a lock mode to a SELECT query:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
);

PurchaseOrder order = query
    .setParameter("id", orderId)
    .setLockMode(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
    .getSingleResult();
```

Some points to note:

- The lock mode applies to the entity returned by the query per JPA semantics.
- Not every query shape or projection supports entity locking the same way; use queries returning appropriate entities.
- If a query returns multiple roots, each locked entity can increment its version and increase conflicts.
- Do not apply force increment to a large list just to "ensure fresh cache"; this is a concurrency policy with actual write impact.

## 10. Spring Data JPA: declaring `@Lock` on a repository

Spring Data JPA provides `org.springframework.data.jpa.repository.Lock` to attach a lock mode to a query method.

Example:

```java
import java.util.Optional;

import jakarta.persistence.LockModeType;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Lock(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
    @Query("select o from PurchaseOrder o where o.id = :id")
    Optional<PurchaseOrder> findAndForceIncrementVersion(
        @Param("id") Long id
    );
}
```

Service:

```java
@Service
public class PurchaseOrderApplicationService {

    private final PurchaseOrderRepository orders;

    public PurchaseOrderApplicationService(
            PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void addLine(Long orderId, String sku, int quantity) {
        PurchaseOrder order = orders
            .findAndForceIncrementVersion(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order does not exist"));

        order.addLine(new OrderLine(sku, quantity));
    }
}
```

Here `@Lock` specifies the lock mode for the repository query. The service still needs a transaction boundary so the entire operation is managed consistently.

### Using derived query methods

Spring Data can also attach `@Lock` to query-derivation methods if supported:

```java
@Lock(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
Optional<PurchaseOrder> findById(Long id);
```

However, the repository already inherits `findById` from `JpaRepository`; if customizing an inherited method, verify override rules and how Spring Data applies annotations in your version. A dedicated method like `findAndForceIncrementVersion` makes intent clearer and prevents readers from assuming every find-by-ID operation increments versions.

## 11. Force increment to protect aggregate root invariants

An aggregate can contain multiple entities and collections. Invariants often live at the root level, whereas SQL updates happen on children.

For example, `ShoppingCart` has `CartLine`s. Business rule: total quantity must not exceed 20.

Two transactions:

- A reads current total of 12 and adds 5.
- B also reads total of 12 and adds 6.
- If each transaction merely inserts a child row independently, both think the condition holds; the resulting 23 violates the cap.

If both operations force-increment `ShoppingCart`'s version, only one transaction can commit against the old version. The other must roll back, load fresh state, and recompute the total.

### Example

```java
@Entity
public class ShoppingCart {

    @Id
    private Long id;

    @Version
    private Long version;

    @OneToMany(mappedBy = "cart", cascade = CascadeType.ALL)
    private List<CartLine> lines = new ArrayList<>();

    public int totalQuantity() {
        return lines.stream()
            .mapToInt(CartLine::getQuantity)
            .sum();
    }

    public void addLine(CartLine line) {
        if (totalQuantity() + line.getQuantity() > 20) {
            throw new IllegalStateException(
                "Cart exceeds 20 items");
        }
        lines.add(line);
        line.setCart(this);
    }
}
```

Service:

```java
@Transactional
public void addCartLine(Long cartId, CartLine line) {
    ShoppingCart cart = em.find(
        ShoppingCart.class,
        cartId,
        LockModeType.OPTIMISTIC_FORCE_INCREMENT
    );

    if (cart == null) {
        throw new IllegalArgumentException("Cart does not exist");
    }

    cart.addLine(line);
}
```

Result: the root version becomes the shared contention point. If A commits first, B hits an optimistic lock conflict. When B retries in a new transaction, B reads the increased total and can receive the limit-exceeded error.

**Mandatory condition:** all write paths capable of affecting the invariant must follow the same protocol. If a batch job, native SQL, or another service inserts a `CartLine` without checking/incrementing the root version, this mechanism cannot protect the invariant from that write path.

### Force increment does not automatically recompute business rules

A version conflict only tells you that data changed since the transaction read it. It does not automatically re-run `totalQuantity()` or decide whether the line can be added. The application must roll back, load the fresh state, and **re-run all business checks**.

## 12. Combining root version and child version

A system can version both root and child:

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @Version
    private Long version;

    private int quantity;
}
```

Benefits:

- `OrderLine.version` protects concurrent updates to the same line.
- `PurchaseOrder.version` protects aggregate changes needing coordination at the root.

The two versions protect different scopes. If two transactions edit two different child lines that must still satisfy a shared invariant, per-child versions are insufficient; force-incrementing the root makes them contend at a single checkpoint.

Conversely, if you only need to protect individual child rows and have no cross-line invariant, forcing every update to increment the root can create unnecessary contention.

### Should every child change increment the root version?

Only when that is the aggregate's consistency policy. A large aggregate with thousands of children can become a hotspot if every operation increments the same root version. In that case, consider:

- Splitting the aggregate along actual consistency boundaries.
- Force-incrementing only for use cases affecting cross-entity invariants.
- Using database-level locking/constraints for suitable rules.
- Turning some operations into atomic database commands.
- Measuring actual conflict and retry rates.

Force increment is a tool for creating **a single concurrency checkpoint**, yet a centralized checkpoint can also limit throughput.

## 13. Optimistic force increment does not replace validation and database constraints

Suppose an order cannot have two lines with the same SKU. You can check in Java:

```java
if (order.containsSku(sku)) {
    throw new DuplicateSkuException(sku);
}
```

Yet two transactions both checking "this SKU is not present yet" and both inserting can still race without proper synchronization.

Complementary tools:

- `OPTIMISTIC_FORCE_INCREMENT` on the root so transactions following the same version protocol conflict with each other.
- A database unique constraint on the appropriate business columns to block duplicates from any write path.
- Domain validation to return clear errors.
- Locking or atomic SQL if invariants require it.

Unique constraint example:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT uk_order_line_sku
UNIQUE (purchase_order_id, sku);
```

This constraint fits if the domain allows at most one line per SKU in an order. If a SKU may appear on multiple lines with different configurations, the constraint must reflect the true business key rather than copying the example mechanically.

**Force increment does not replace unique constraints.** It coordinates writers participating in the same protocol; database constraints protect data at the storage layer.

## 14. Forced version increment and detached data / API concurrency tokens

An API can return the root's version for the client to send back on the next operation.

Example response:

```json
{
  "id": 501,
  "version": 7,
  "lines": [
    {"sku": "KB-01", "quantity": 2}
  ]
}
```

The client holds version 7. Meanwhile, another operation adds a line and force-increments the root to version 8. The stale client sends a command based on version 7.

The server can use the version to reject stale commands via optimistic locking or input version validation:

```java
@Transactional
public void updateOrder(
        Long orderId,
        Long expectedVersion,
        OrderCommand command) {

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.OPTIMISTIC_FORCE_INCREMENT
    );

    if (order == null) {
        throw new IllegalArgumentException("Order does not exist");
    }

    if (!order.getVersion().equals(expectedVersion)) {
        throw new StaleOrderCommandException();
    }

    order.apply(command);
}
```

In real code, you must determine when the provider updates the version field and how to compare the client-supplied version. A common pattern is comparing expected version against the version read **before modifications**, then letting the provider check/increment at flush/commit. Never manually alter the version to make the check pass.

Version tokens are useful for APIs, but they do not replace authorization. A client is not permitted to edit an order merely because it knows the right version; the server must still verify access rights and tenant ownership.

## 15. `OPTIMISTIC_FORCE_INCREMENT` and `@Version` on unversioned entities

Optimistic lock modes rely on a version attribute. An entity needs a valid `@Version` for the provider to execute the standard mechanism.

Unversioned entity example:

```java
@Entity
public class LegacyRecord {

    @Id
    private Long id;

    private String value;
}
```

Do not call:

```java
em.lock(record, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

and expect Hibernate to synthesize a version counter for the entity. If an entity is unversioned, requesting optimistic locking can result in `PersistenceException`/provider errors per API rules.

Add `@Version` and migrate the version column if you want to use this strategy. If the schema cannot be changed, consider other concurrency solutions such as pessimistic locks, constraints, or dedicated database controls.

### The version column must be provider-managed

DDL example:

```sql
ALTER TABLE purchase_orders
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

This is only an illustrative migration. When adding a version to a table with existing data, verify defaults, backfill, column type, and how Hibernate validates the schema. Do not add a version field in Java while neglecting the production schema.

## 16. When can force increment increase contention?

Suppose a `Project` has 5,000 tasks. If every status change on a task force-increments `Project.version`, 100 transactions updating different tasks still contend on a single version.

Consequences:

- Many transactions read the same old version.
- Some commit, while the rest roll back.
- Retries increase database load and can increase latency.
- A single root version becomes a bottleneck despite distinct child rows.

### Choosing the right protection scope

| Scenario | Typically suitable choice |
| --- | --- |
| Two users editing the same entity | Automatic `@Version` on update |
| Two different operations on the same aggregate with shared invariant | Consider root force increment |
| Many independent children without cross-child invariants | Per-child version may suffice |
| Need to block other transactions upon entering critical section | Consider `PESSIMISTIC_WRITE` |
| Uniqueness rule on column/column pair | Database unique constraint |
| Modifying data via bulk/native SQL | Version/constraint mechanism must be handled explicitly in SQL or workflow |

Do not use force increment just to make versions "increment uniformly" for prettier logs. Every increment creates an observable conflict for transactions relying on the previous version.

## 17. Handling optimistic lock exceptions properly

Possible errors include:

- `jakarta.persistence.OptimisticLockException` at the JPA layer.
- `org.hibernate.StaleObjectStateException` or equivalent stale-state types at the Hibernate layer.
- `ObjectOptimisticLockingFailureException` in Spring integration, depending on exception translation.
- Errors may appear at flush/commit rather than only at the lock call.

When a conflict happens, the current transaction is usually marked rollback-only or cannot proceed normally. **Do not catch the exception and keep modifying entities in the same Persistence Context as if nothing happened.**

### Handling workflow

1. Let the current transaction roll back.
2. End/close the Persistence Context belonging to that unit of work.
3. If the use case is retryable, open a new transaction.
4. Reload the latest visible root and child state.
5. Re-run validation and business rules.
6. Execute the command again if still valid.
7. Bound the retry count and apply appropriate backoff.

### Why not retry just the old SQL statement?

Suppose transactions A and B both add a line subject to a total quantity cap of 20. A commits first. If B only retries the version-increment operation without reloading the line list and recomputing the total, B still uses the computation from stale state. The new version check might succeed on a later attempt, yet the invariant can still be violated if the logic is not re-executed.

**Retries must encompass the entire business decision**, not just the version-update statement.

### Example retry at an outer boundary

A coordinator that does not hold a transaction across attempts:

```java
@Service
public class OrderRetryCoordinator {

    private final OrderAttemptService attempts;

    public OrderRetryCoordinator(OrderAttemptService attempts) {
        this.attempts = attempts;
    }

    public void addLineWithRetry(
            Long orderId,
            String sku,
            int quantity) {

        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                attempts.addLine(orderId, sku, quantity);
                return;
            } catch (ObjectOptimisticLockingFailureException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                // Bounded backoff can be added here.
            }
        }
    }
}

@Service
public class OrderAttemptService {

    @Transactional
    public void addLine(Long orderId, String sku, int quantity) {
        // Each call through the Spring proxy creates a new unit of work.
        // Reload root, force increment, validate, and edit.
    }
}
```

This example illustrates placing retry logic outside the transactional method. Ensure `OrderAttemptService` is a separate bean so calls go through the proxy, and that Spring translates exceptions to the type caught by the coordinator. In real systems, add backoff/jitter and error classification so you do not retry every exception.

## 18. Combining with `PESSIMISTIC_FORCE_INCREMENT` and `PESSIMISTIC_WRITE`

Sometimes optimistic conflicts occur too frequently, or a use case needs to prevent other transactions from reading/writing in a certain way while a critical section runs.

### `PESSIMISTIC_WRITE`

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);
```

The provider asks the database to apply a pessimistic write lock per dialect/database capabilities. Other transactions may wait, time out, or encounter deadlocks depending on the situation.

### `PESSIMISTIC_FORCE_INCREMENT`

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

This mode combines pessimistic locking with requesting a version increment on a versioned entity.

### Choosing by goal

- **Want to detect if someone changed the row since read:** `OPTIMISTIC`.
- **Want to force version increment so same-aggregate transactions conflict:** `OPTIMISTIC_FORCE_INCREMENT`.
- **Want to hold a database lock during the critical section:** `PESSIMISTIC_WRITE`.
- **Want a pessimistic lock while also incrementing version:** `PESSIMISTIC_FORCE_INCREMENT`.

Pessimistic locking can reduce retries, but it increases lock hold duration, deadlock risk, and database dependency. Do not switch to pessimistic locking merely after seeing one optimistic exception; first measure conflict rates and define invariants.

## 19. Points of attention with collections and associations

Root force increment is useful when association or child edits are part of an aggregate. However, you must understand the mapping:

- With `@OneToMany(mappedBy = "...")`, the child usually owns the foreign key; child changes may emit SQL on the child table.
- With `@ManyToMany`, modifying the join table differs from updating a scalar field on the root.
- With `@ElementCollection`, the collection table is managed by the owner; version behavior must be verified per mapping/provider.
- When child entities have their own `@Version`, root version and child version protect different scopes.
- `CascadeType.ALL` and `orphanRemoval` govern lifecycle, not the version protocol.

If a business invariant requires "every association change alters the root version," invoke force increment on the root in the relevant use cases and check all write paths. Never infer this rule merely from a Java field being a `List` or `Set`.

### Should `OPTIMISTIC_FORCE_INCREMENT` be used with `@ManyToMany`?

It can be applied to a locked versioned entity, but determine which root truly owns the business concern. A `Tag` may be shared by many `Article`s; changing one article's tags does not necessarily have to increment the version of every tag or other article. Select the right root entity and aggregate boundary before adding lock modes.

## 20. Force increment and bulk updates / native SQL

Bulk JPQL/SQL statements bypass standard per-entity dirty checking. If there is a write path outside Hibernate:

```sql
UPDATE order_lines
SET quantity = 4
WHERE id = 900;
```

the database does not automatically know to increment `purchase_orders.version` unless SQL, triggers, or the workflow are designed to do so.

If an invariant relies on the root version, all writers must comply:

- Hibernate operations invoke `OPTIMISTIC_FORCE_INCREMENT`.
- Bulk JPQL/native SQL may need to update the root version explicitly and check the old version.
- Stored procedures must enforce the same concurrency rules.
- Import jobs and other services must follow the protocol or use database mechanisms to protect invariants.

Illustrative explicit SQL for compare-and-increment:

```sql
UPDATE purchase_orders
SET version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
```

The application must check the updated row count. If the count is 0, the root is no longer at the expected version or does not exist; handle as conflict/not found per context.

**Do not update version directly with native SQL and then keep using an old managed entity** without synchronizing the Persistence Context. The entity may retain the old version and hit an optimistic conflict on the next flush. Refresh/clear or close the context according to the appropriate workflow.

## 21. Lock scope: root force increment does not automatically lock the entire object graph

JPA defines a lock scope concept for some lock modes, but `OPTIMISTIC_FORCE_INCREMENT` should not be thought of as recursively locking every child entity in an aggregate.

Force increment on the root affects the version of **the entity requested to be locked**. If you need to check child versions or protect children independently, configure/apply corresponding locks to the children. If an invariant spans the aggregate, the root version serves as the synchronization point actively joined by all writers.

Example:

```java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

does not mean every `OrderLine.version` increments automatically. Keep boundaries clear:

```text
PurchaseOrder.version -> protects aggregate-level decisions
OrderLine.version     -> protects per-line updates
Database constraints  -> protect storage-layer rules
```

Each layer addresses a different class of conflicts.

## 22. Testing two concurrent transactions

An integration test should use two independent EntityManagers/transactions and a database with real concurrency support. Do not test force increment by calling twice inside the same Persistence Context, as L1 identity prevents the two operations from representing two independent transactions.

### Conceptual test scenario

1. Create `PurchaseOrder` with version 3 and commit.
2. Open EntityManagers A and B.
3. A loads root version 3.
4. B loads root version 3.
5. Both A and B request `OPTIMISTIC_FORCE_INCREMENT`.
6. A modifies the aggregate and commits.
7. B attempts to commit based on the old version.
8. B must receive an optimistic locking conflict when the provider checks version.
9. Open a new context and verify the root version incremented once from the winning transaction.

Diagram:

```mermaid
sequenceDiagram
    participant Test
    participant A as EM/Tx A
    participant B as EM/Tx B
    participant DB as Database
    Test->>DB: Seed root version 3; commit
    Test->>A: Load root
    Test->>B: Load root
    A->>DB: Read version 3
    B->>DB: Read version 3
    A->>A: OPTIMISTIC_FORCE_INCREMENT
    B->>B: OPTIMISTIC_FORCE_INCREMENT
    A->>DB: Flush/commit version check
    DB-->>A: Success, version 4
    B->>DB: Flush/commit version check
    DB-->>B: Conflict
    B->>DB: Rollback
```

In the test, the exception may occur at `flush` or `commit`; do not hardcode an assertion that it must throw right at `em.lock`. After rolling back B, close context B and verify data in a fresh context.

### Why must tests use two real transactions?

Optimistic locking is a database concurrency problem. A pure Java unit test with two new objects only checks `equals` or business logic; it does not prove the version predicate executes properly.

Use Testcontainers or a production-compatible integration database when verifying dialect/locking behavior. H2 can be useful for some tests, but does not replace verifying concurrency behavior on the deployed database.

## 23. Observing SQL and version via logs

Enable Hibernate SQL logging in development to inspect the version UPDATE statement. Spring Boot with Hibernate 6 example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

For a force-only update, you may observe a form like:

```sql
UPDATE purchase_orders
SET version = ?
WHERE id = ?
  AND version = ?;
```

Whereas an ordinary field update might look like:

```sql
UPDATE purchase_orders
SET status = ?,
    version = ?
WHERE id = ?
  AND version = ?;
```

Column names, bind order, and SQL statement counts vary by mapping/dialect. `OPTIMISTIC_FORCE_INCREMENT` may execute at a point in the transaction chosen by the provider; logs help confirm it actually participated in SQL.

Do not leave sensitive bind logging enabled indiscriminately in production. Logs can contain parameter values, business IDs, and personal data.

## 24. Common mistakes

### Mistake 1: confusing `OPTIMISTIC` with `OPTIMISTIC_FORCE_INCREMENT`

`OPTIMISTIC` requests version checking, whereas `OPTIMISTIC_FORCE_INCREMENT` requests incrementing version even when the entity is not dirty.

**Fix:** pick the mode matching the goal. If the root version must change after child/aggregate edits, use force increment or another explicit version-update mechanism.

### Mistake 2: entity lacks `@Version`

Optimistic lock modes rely on a version attribute. Unversioned entities lack the basis for this strategy.

**Fix:** add `@Version` and an appropriate version-column migration, or pick a different concurrency mechanism.

### Mistake 3: manually incrementing the version field in Java

Writing `version++` can conflict with the provider, corrupting dirty checking and the version predicate.

**Fix:** let Hibernate/JPA manage version; request a force increment via the lock mode.

### Mistake 4: expecting version to change immediately after `em.lock`

The provider may defer the version increment until flush/commit.

**Fix:** verify in a new context after the transaction finishes; do not branch business logic on the immediate post-lock version value.

### Mistake 5: assuming force increment creates a row lock

It is still optimistic locking. Other transactions are not necessarily blocked upfront.

**Fix:** if blocking is required, evaluate `PESSIMISTIC_WRITE` and timeout/deadlock policies.

### Mistake 6: using force increment in one service while ignoring other write paths

Background jobs, native SQL, or another service may modify children without incrementing the root version.

**Fix:** every writer affecting the invariant must join the protocol; add constraints/triggers or SQL compare-and-increment for non-ORM write paths.

### Mistake 7: versioning only the child when the invariant lives on the root

Two transactions editing two different children may not conflict, even if their combined result violates a shared rule.

**Fix:** force-increment the root or design synchronization at the aggregate level.

### Mistake 8: catching optimistic exceptions and continuing in the old transaction

The transaction may be rollback-only and the persistence context unreliable.

**Fix:** allow rollback, open a fresh transaction/context, and reload/recompute the whole business operation if retryable.

### Mistake 9: retrying only the version-update statement

Business logic computed from stale data may still be wrong after reloading version.

**Fix:** retry the entire use case from reading and validation, not just the final SQL update.

### Mistake 10: incrementing the root version for every minor edit

A hot root can become a contention point, causing excessive rollbacks/retries.

**Fix:** only force increment when invariants require synchronization; measure conflict rates and consider splitting the aggregate.

### Mistake 11: using force increment as a unique constraint

Version conflicts do not replace unique constraints on order numbers, SKUs, or business key pairs.

**Fix:** keep proper database constraints and handle duplicates at the business layer.

### Mistake 12: passing a detached entity to request a lock

`EntityManager.lock` requires an entity managed in the current context.

**Fix:** load a managed instance via `find`/query inside the transaction and then apply the lock mode.

### Mistake 13: assuming every child automatically bumps the root version

That depends on mapping and provider; never infer it from Java associations.

**Fix:** if root version is a required invariant, explicitly request force increment and inspect the SQL.

### Mistake 14: applying a lock mode on a query returning too many entities

Force-incrementing many entities can generate unnecessary updates and contention.

**Fix:** query only the target roots needing protection and narrow the scope.

### Mistake 15: using force increment to fix stale caches

Versioning is a concurrency mechanism, not a cache-eviction API. Incrementing version may affect cache/version state per provider, but should not be used as a "clear cache" operation.

**Fix:** manage caches via proper cache APIs; use force increment only when a concurrency token change is needed.

## 25. Decision checklist for using force increment

Before using it, answer:

1. **Does the invariant belong to one entity or the whole aggregate?** If just one row, normal versioning may suffice.
2. **Are child edits guaranteed to auto-increment the root version under the current mapping?** If not and the invariant needs a root token, force increment is an option.
3. **Do all write paths capable of altering the aggregate follow the same protocol?** If not, root version alone cannot protect all data.
4. **Are conflicts rare?** If very frequent, optimistic retries may be inefficient; consider pessimistic locking or aggregate redesign.
5. **Can a unique/check/FK constraint express the invariant directly in the database?** Use constraints where appropriate.
6. **Is retrying safe?** The use case must be able to reload state, recompute, and avoid duplicating side effects.
7. **Is the version exposed to APIs or caches?** If so, proactively incrementing version makes stale clients recognize stale state as intended.

### Choosing lock mode by goal

| Goal | Choice |
| --- | --- |
| Entity only needs verification that it did not change during transaction | `OPTIMISTIC` |
| Want root version to increment even without modifying root fields | `OPTIMISTIC_FORCE_INCREMENT` |
| Want to block other writers with a database lock | `PESSIMISTIC_WRITE` |
| Want a pessimistic lock and version increment | `PESSIMISTIC_FORCE_INCREMENT` |
| Protect uniqueness of a business key | Unique constraint |
| Protect value within bounds | Check constraint or appropriate atomic update |
| Protect invariant across multiple children | Root version protocol, locking, or suitable data model |

## 26. Self-check questions

**1. What is `@Version` for?**

It provides a version attribute so the provider detects updates based on stale versions. On successful update, the provider updates the version under optimistic locking.

**2. How does `OPTIMISTIC_FORCE_INCREMENT` differ from `OPTIMISTIC`?**

Both request optimistic lock checking; force increment also requests incrementing the entity's version even without normal persistent state changes.

**3. Does force increment create a row lock and block other transactions immediately upon invocation?**

No. It is optimistic locking. Conflicts are detected when the provider performs the version check/update, usually at flush or commit.

**4. Why might an aggregate root need force increment when only a child changes?**

Because an invariant may span multiple children; per-child versions do not create a single shared conflict point. The root version provides a synchronization token for the entire aggregate if all writers join the protocol.

**5. Can you manually write `order.version++`?**

You should not. The provider manages version; use lock modes or properly designed persistence mechanisms.

**6. Does version necessarily increment right after `em.lock`?**

No. The provider may defer the increment until flush/commit; inspect in a new context after the transaction to verify the result.

**7. Can you call `em.lock` on a detached entity?**

Not in standard JPA workflows; load a managed entity inside the current EntityManager and then apply the lock mode.

**8. If an optimistic conflict occurs, should you catch the exception and continue that transaction?**

No. Roll back, end the failed context, and only retry in a new transaction if the use case is safe.

**9. Are two transactions modifying two different children guaranteed to conflict?**

No if only child versions are checked and there is no root-level protocol. Force-incrementing the root makes them contend on the root version.

**10. Does force increment replace unique constraints?**

No. Unique constraints enforce uniqueness in the database; version locks protect concurrent state based on version.

**11. If a native SQL batch job modifies a child without incrementing the root version, does root force increment protect sufficiently?**

No. Non-ORM write paths must follow the same protocol or have equivalent database constraints/triggers/mechanisms.

**12. When should pessimistic locking be used instead of force increment?**

When other transactions must be blocked inside a critical section or optimistic conflicts/retries occur too frequently, after evaluating lock duration, timeouts, and deadlocks.

## 27. Takeaways

- **`@Version` is the foundation of optimistic locking**: the provider checks the old version and writes the new version when the entity is written.
- **`OPTIMISTIC` checks version; `OPTIMISTIC_FORCE_INCREMENT` also requests incrementing version**, even when the entity is not dirty.
- **Force increment is useful for aggregate roots** when a child modification must notify other transactions that the entire aggregate changed.
- **It is not a pessimistic row lock.** Transactions can read the same old version concurrently; conflicts arise when checking/updating the version.
- **Version increment timing may be deferred** until flush/commit; do not depend on the field value immediately after the lock call.
- **All writers must follow the same version protocol.** Native SQL, bulk updates, and external jobs do not automatically participate.
- **Optimistic lock exceptions require rollback and a new context**; retries must re-run the entire business decision, not just the final update statement.
- **Root version and child version protect different scopes.** Apply them precisely where invariants need control.
- **Force increment carries contention cost.** Increment version only when business rules require a shared synchronization point.
- **Constraints, validation, and locking complement one another.** Never use versioning in place of unique/check/FK constraints.

In Hibernate, optimistic locking with forced version increment explicitly states that **a business operation altered state that other transactions must observe**, even if no ordinary field changed on the root entity row. When force increment is applied to the right aggregate, all writers follow the same protocol, and retries are designed properly, the version becomes a meaningful concurrency signal rather than just an auto-incrementing number column.
