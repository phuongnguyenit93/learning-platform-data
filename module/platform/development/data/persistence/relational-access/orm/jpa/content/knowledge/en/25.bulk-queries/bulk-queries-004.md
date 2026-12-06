# Creating Modifying Queries with CriteriaUpdate and CriteriaDelete

When learning JPA, we typically modify data through **managed entities**: calling `find()`, changing attributes, and letting **dirty checking** generate SQL `UPDATE` statements on flush. Deletion also usually uses `EntityManager.remove(entity)`. This approach works very well when business rules require per-entity checks, running callbacks, applying cascades, and enforcing optimistic locking.

However, when you need to **change the status of thousands of orders** or **delete expired records** under a set of conditions, loading every entity into memory to modify or remove it is not always practical. JPA provides two Criteria APIs specifically for **bulk data modification**:

- **`CriteriaUpdate<T>`**: constructs a statement to update multiple rows of an entity type.
- **`CriteriaDelete<T>`**: constructs a statement to delete multiple rows of an entity type.

Both belong to the Jakarta Persistence Criteria API, allowing data-modification criteria to be expressed in Java instead of concatenating JPQL strings.

Brief example:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> order = update.from(PurchaseOrder.class);

update.set(order.get("status"), OrderStatus.ARCHIVED);
update.where(cb.equal(order.get("status"), OrderStatus.CANCELLED));

int affectedRows = entityManager
    .createQuery(update)
    .executeUpdate();
```

And deletion:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> target = delete.from(PurchaseOrder.class);

delete.where(cb.equal(target.get("status"), OrderStatus.ARCHIVED));

int deletedRows = entityManager
    .createQuery(delete)
    .executeUpdate();
```

These two snippets illustrate syntax, **not yet sufficient conditions for safe production use**. You still need transactions, scope-limiting predicates, foreign-key checks, and an understanding of persistence context consequences.

> **Core Principle:** `CriteriaUpdate`/`CriteriaDelete` execute bulk SQL directly against the database. They **do not go through the per-entity modification/deletion mechanism of managed entities**, so they do not automatically synchronize already-loaded entity state, do not automatically execute per-entity JPA lifecycle callbacks/cascades, and do not implicitly apply optimistic version checking like dirty checking.

This lesson belongs to the **Bulk Queries** chapter of the **Data Persistence Relational Access ORM JPA** module. We will build type-safe modifying queries, avoid unintended broad updates/deletes, handle stale data in the persistence context, foreign key constraints, concurrency, multi-tenant authorization, dynamic queries, Spring Data JPA, and common mistakes.

---

## 1. When Should You Use CriteriaUpdate or CriteriaDelete?

Suppose an e-commerce application has hundreds of thousands of orders. A periodic business task requires:

> "Mark `CANCELLED` orders created before a cutoff timestamp as `ARCHIVED`."

Modifying entity by entity:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
      and o.createdAt < :cutoff
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("cutoff", cutoff)
.getResultList();

for (PurchaseOrder order : orders) {
    order.archive();
}
```

This is sensible if `archive()` executes per-entity business logic, the system relies on callbacks, or special side effects apply. However, it can cost:

- Memory to materialize many entities.
- Time to load entities from the database into the JVM.
- Dirty-checking and per-row SQL overhead, even if batching reduces round trips.
- Association initialization overhead if the domain method accesses relationships.
- Holding many managed objects in the persistence context for a long time.

A bulk update:

```java
CriteriaUpdate<PurchaseOrder> change =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = change.from(PurchaseOrder.class);

change.set(o.get("status"), OrderStatus.ARCHIVED)
      .where(
          cb.equal(o.get("status"), OrderStatus.CANCELLED),
          cb.lessThan(o.<LocalDateTime>get("createdAt"), cutoff)
      );

int changed = entityManager
    .createQuery(change)
    .executeUpdate();
```

can translate into SQL like:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE status = 'CANCELLED'
  AND created_at < ?;
```

The database processes the matching set of rows without needing to load individual `PurchaseOrder` instances into the application.

**In return:** bulk update does not invoke `archive()` on each entity, nor automatically run JPA callbacks or increment versions. Hence it fits when the update can be safely expressed as a single set-based SQL statement.

### Quick Decision Table

| Requirement | Usually Suitable Operation |
|---|---|
| Modify one entity and run domain rules | Managed entity + dirty checking |
| Need `@PreUpdate` or entity listener per record | Managed entity |
| Bulk update by condition | `CriteriaUpdate` or JPQL bulk UPDATE |
| Bulk delete by condition | `CriteriaDelete` or JPQL bulk DELETE |
| Need per-entity `CascadeType.REMOVE`/`orphanRemoval` | `remove()` / appropriate domain operation |
| Need atomic inventory count update | Bulk UPDATE with DB-side condition and arithmetic |
| Need vendor-specific `ORDER BY / LIMIT` in DELETE | Database-specific native SQL or select IDs first |
| Want dynamic queries without JPQL string concatenation | Criteria API |
| Delete a single entity by ID with callbacks/cascades | `find()` + `remove()` or appropriate repository API |

**Do not use bulk DML merely because the code is shorter.** Choose based on data impact and business constraints.

## 2. Consistent Entity Model

We use an order entity with the necessary fields:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    @Column(name = "deleted_at")
    private LocalDateTime deletedAt;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Long getVersion() { return version; }
    public LocalDateTime getUpdatedAt() { return updatedAt; }

    public void archive() {
        if (status != OrderStatus.CANCELLED) {
            throw new IllegalStateException(
                "Only cancelled orders can be archived"
            );
        }
        status = OrderStatus.ARCHIVED;
        updatedAt = LocalDateTime.now();
    }
}
```

Enum:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED,
    ARCHIVED
}
```

Related entities:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Column(name = "active", nullable = false)
    private boolean active;

    protected Customer() {}
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}
}
```

Simplified SQL schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    active BOOLEAN NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    deleted_at TIMESTAMP NULL,
    version BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

`tenantId` is included as a reminder that bulk update/delete must **restrict the scope of modifiable data**, especially in multi-tenant systems. In real applications, the tenant value must come from a trusted security context.

Subsequent examples assume:

```java
EntityManager em = ...;
CriteriaBuilder cb = em.getCriteriaBuilder();
```

and an active appropriate transaction whenever the query performs writes.

## 3. How Does Criteria API SELECT Differ from Bulk UPDATE/DELETE?

Criteria SELECT:

```java
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);

cq.select(o).where(cb.equal(o.get("status"), OrderStatus.NEW));

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

Criteria UPDATE:

```java
CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(o.get("status"), OrderStatus.CANCELLED);
cu.where(cb.equal(o.get("status"), OrderStatus.NEW));

int affected = em.createQuery(cu).executeUpdate();
```

Criteria DELETE:

```java
CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o = cd.from(PurchaseOrder.class);

cd.where(cb.equal(o.get("status"), OrderStatus.ARCHIVED));

int deleted = em.createQuery(cd).executeUpdate();
```

| Characteristic | `CriteriaQuery<T>` | `CriteriaUpdate<T>` | `CriteriaDelete<T>` |
|---|---|---|---|
| Task | Read data | Bulk update | Bulk delete |
| Creation | `createQuery(T.class)` | `createCriteriaUpdate(T.class)` | `createCriteriaDelete(T.class)` |
| Root entity | `from(T.class)` | `from(T.class)` | `from(T.class)` |
| Data projection | `select/multiselect` | No SELECT | No SELECT |
| Modifying values | No DML `set` | `set(Path, value/expression)` | No SET |
| Predicates | `where` | `where` | `where` |
| Execution | `getResultList/getSingleResult` | `executeUpdate` | `executeUpdate` |
| Typical return | Entities/DTOs/scalars | Affected row count | Deleted row count |
| Per-entity callbacks/cascades | Not directly applicable to SELECT | Bypassed | Bypassed |
| Arbitrary JOINs like SELECT? | Yes per Criteria SELECT | Restricted in bulk DML | Restricted in bulk DML |

**Do not call `getResultList()` on bulk UPDATE/DELETE.** Standard modifying queries do not return entity lists; the primary execution API is `executeUpdate()`.

## 4. Foundational Interfaces

Key types:

```java
CriteriaBuilder
CriteriaUpdate<T>
CriteriaDelete<T>
Root<T>
Path<X>
Predicate
ParameterExpression<X>
Query
```

Syntax:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);
```

`CriteriaUpdate<T>` describes the **target entity type**; `Root<T>` is created from that update itself, and must not be taken from an independent `CriteriaQuery` SELECT.

Similarly:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> root =
    delete.from(PurchaseOrder.class);
```

Many developers accustomed to SELECT try to write:

```java
CriteriaQuery<PurchaseOrder> select =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> selectRoot =
    select.from(PurchaseOrder.class);

// Wrong idea: reusing selectRoot inside
// a different CriteriaUpdate without the same query tree.
```

Criteria nodes belong to their own query tree; when building an update/delete, **construct roots and predicates within the correct tree**.

## 5. Building CriteriaUpdate Step by Step

Requirement:

> "Transition `NEW` orders belonging to a tenant to `CANCELLED`, while updating the modification timestamp."

```java
public int cancelNewOrders(
        String tenantId,
        LocalDateTime now) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<PurchaseOrder> update =
        cb.createCriteriaUpdate(PurchaseOrder.class);

    Root<PurchaseOrder> o = update.from(PurchaseOrder.class);

    update.set(o.get("status"), OrderStatus.CANCELLED);
    update.set(o.get("updatedAt"), now);

    update.where(
        cb.equal(o.get("tenantId"), tenantId),
        cb.equal(o.get("status"), OrderStatus.NEW),
        cb.isNull(o.get("deletedAt"))
    );

    return em.createQuery(update).executeUpdate();
}
```

Step by step:

1. Obtain `CriteriaBuilder` from `EntityManager`.
2. Create `CriteriaUpdate<PurchaseOrder>`.
3. Call `update.from(PurchaseOrder.class)` to specify the target entity.
4. Use `set(...)` to specify columns/attributes to change.
5. Use `where(...)` to specify the set of records allowed to change.
6. Call `em.createQuery(update).executeUpdate()` to run the bulk DML.

Generated SQL might resemble:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED', updated_at = ?
WHERE tenant_id = ?
  AND status = 'NEW'
  AND deleted_at IS NULL;
```

This is illustrative SQL; the provider/dialect chooses binding, quoting, and exact SQL.

### Important Warning About the Method Above

The method does not yet declare `@Transactional` or validate tenant/time: in an application, add a transaction boundary and authorization checks. Do not call directly from an HTTP controller while bypassing security context.

## 6. How Does `set()` Work?

Common forms in `CriteriaUpdate`:

```java
update.set(root.get("status"), OrderStatus.ARCHIVED);
update.set(root.get("updatedAt"), now);
```

Or using the attribute-name overload:

```java
update.set("status", OrderStatus.ARCHIVED);
```

When using `Root.get(...)`, the code represents the attribute path on the target entity.

### With Typed Paths

```java
Path<OrderStatus> statusPath =
    root.get("status");

update.set(statusPath, OrderStatus.ARCHIVED);
```

For Java generic inference, when needed you can write:

```java
Path<LocalDateTime> updatedAtPath =
    root.<LocalDateTime>get("updatedAt");

update.set(updatedAtPath, now);
```

Why use explicit types?

- Makes Java overload resolution unambiguous.
- Reduces accidental passing of incompatible values.
- Improves IDE refactoring support.
- Helpful when passing arithmetic/SQL function expressions to `set`.

### Does Not Update All Attributes

`CriteriaUpdate` only updates fields specified with `set`, unlike certain ORM strategies that may send multi-column SQL updates from a managed entity.

A query:

```java
update.set(root.get("status"), OrderStatus.CANCELLED);
```

does not automatically update `updatedAt`, `version`, or other audit columns merely because the entity maps them. If business logic wants them updated, specify them explicitly.

## 7. Assigning Values from Expressions, Not Just Literals

`set()` also accepts a Criteria expression.

For example, adding a fixed service fee in a controlled business case:

```java
BigDecimal adjustment = new BigDecimal("5000.00");

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = update.from(PurchaseOrder.class);

Path<BigDecimal> amount =
    o.<BigDecimal>get("totalAmount");

update.set(
    amount,
    cb.sum(amount, adjustment)
);

update.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.NEW)
);

int changed = em.createQuery(update).executeUpdate();
```

SQL semantics:

```sql
UPDATE purchase_orders
SET total_amount = total_amount + ?
WHERE tenant_id = ?
  AND status = 'NEW';
```

**Business warning:** in practice, do not arbitrarily alter confirmed order totals or compute prices via unsubstantiated addition. The example only illustrates expressions in bulk updates. Better real-world candidates are inventory, counters, or reward points.

Common functions:

```java
cb.sum(numericExpression, number)
cb.diff(numericExpression, number)
cb.prod(numericExpression, number)
cb.quot(numericExpression, number)
cb.coalesce(expression, defaultValue)
cb.selectCase()
```

Expression usage must match field types and SQL supported by the provider. For decimals/currency, verify database precision, scale, and overflow behavior.

## 8. Inventory Example: Updating Quantity Atomically

An additional entity:

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "stock", nullable = false)
    private Integer stock;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Product() {}
}
```

Requirement:

> "Decrement `stock` by `quantity` for a Product if current stock is sufficient, only within the authorized tenant."

```java
@Transactional
public boolean reserveStock(
        String tenantId,
        long productId,
        int quantity) {

    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

    Root<Product> p = update.from(Product.class);

    Path<Integer> stock = p.<Integer>get("stock");

    update.set(
        stock,
        cb.diff(stock, quantity)
    );

    update.where(
        cb.equal(p.get("id"), productId),
        cb.equal(p.get("tenantId"), tenantId),
        cb.ge(stock, quantity)
    );

    int count = em.createQuery(update).executeUpdate();

    return count == 1;
}
```

Logical SQL:

```sql
UPDATE products
SET stock = stock - ?
WHERE id = ?
  AND tenant_id = ?
  AND stock >= ?;
```

Advantages:

- Checking and decrementing stock happen in **one atomic statement** under database semantics.
- Two concurrent requests do not need a "SELECT stock; recompute; UPDATE stock" sequence in Java, which is prone to lost updates.
- `executeUpdate() == 1` indicates the target row was updated.
- `count == 0` can mean product not found, wrong tenant, or insufficient stock; you cannot tell which solely from the count.

**Limitation:** JPA bulk update **does not automatically increment `Product`'s `@Version` field**. If the system also updates `Product` via managed entities and expects optimistic locking, design versioning appropriately (covered later).

## 9. Using `where()` to Restrict Scope

Example:

```java
update.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.CANCELLED),
    cb.lessThan(o.<LocalDateTime>get("createdAt"), cutoff)
);
```

`Predicate`s passed in a single call are combined with AND semantics.

Equivalent to:

```java
Predicate byTenant =
    cb.equal(o.get("tenantId"), tenantId);

Predicate byStatus =
    cb.equal(o.get("status"), OrderStatus.CANCELLED);

Predicate oldEnough =
    cb.lessThan(
        o.<LocalDateTime>get("createdAt"),
        cutoff
    );

update.where(cb.and(byTenant, byStatus, oldEnough));
```

### Calling `where()` Multiple Times Can Overwrite Previous Conditions

Easy mistake:

```java
update.where(cb.equal(o.get("tenantId"), tenantId));

// New call replaces existing WHERE restriction.
update.where(cb.equal(o.get("status"), OrderStatus.NEW));
```

Without preserving the first predicate, the query can **drop the tenant predicate** and update broadly.

Correct:

```java
List<Predicate> filters = new ArrayList<>();

filters.add(cb.equal(o.get("tenantId"), tenantId));
filters.add(cb.equal(o.get("status"), OrderStatus.NEW));

update.where(filters.toArray(new Predicate[0]));
```

**Never rely on multiple `where()` calls automatically joining with AND.** Build a list of predicates and apply them once, or explicitly construct `cb.and(...)`.

## 10. No WHERE: Affects the Entire Target Table

A `CriteriaUpdate` without restricting predicates:

```java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = update.from(PurchaseOrder.class);

update.set(o.get("status"), OrderStatus.ARCHIVED);

em.createQuery(update).executeUpdate();
```

semantically corresponds to:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED';
```

A `CriteriaDelete` without `WHERE`:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

delete.from(PurchaseOrder.class);

em.createQuery(delete).executeUpdate();
```

can correspond to **deleting every row** in the target table/entity, if database constraints permit.

Thus bulk DML is a high-impact API. Safeguards:

1. Require tenant/owner boundaries in multi-tenant queries.
2. Validate filter parameters and policies before execution.
3. Do not let requests arbitrarily pick entity/field names to mutate.
4. For broad deletions, require dry runs/approvals per operational procedures.
5. Log expected vs. actual row counts at a non-sensitive metadata level.
6. Use transactions, batch limits, and rollback plans.
7. Do not create `cb.conjunction()` as a default `WHERE` assuming it is a safe filter: it evaluates to TRUE, equivalent to no filtering.

## 11. Building CriteriaDelete Step by Step

Requirement:

> "Permanently delete orders that are `ARCHIVED`, past retention, and belong to the current tenant."

Criteria example:

```java
@Transactional
public int deleteExpiredArchivedOrders(
        String tenantId,
        LocalDateTime retentionCutoff) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaDelete<PurchaseOrder> delete =
        cb.createCriteriaDelete(PurchaseOrder.class);

    Root<PurchaseOrder> o =
        delete.from(PurchaseOrder.class);

    delete.where(
        cb.equal(o.get("tenantId"), tenantId),
        cb.equal(o.get("status"), OrderStatus.ARCHIVED),
        cb.lessThan(
            o.<LocalDateTime>get("createdAt"),
            retentionCutoff
        )
    );

    return em.createQuery(delete).executeUpdate();
}
```

Illustrative SQL:

```sql
DELETE FROM purchase_orders
WHERE tenant_id = ?
  AND status = 'ARCHIVED'
  AND created_at < ?;
```

**This is a syntax example, not a recommendation to immediately delete records in a financial system.** The `order_lines` table has a foreign key pointing to `purchase_orders`. Deleting the parent may fail if order lines or other tables still reference the order.

In real business workflows, evaluate retention policies, legal holds, auditing, payment history, and child data before choosing hard deletion.

## 12. Distinguishing Per-Entity Removal and Bulk CriteriaDelete

Two different approaches:

**Deleting each managed entity:**

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, id);

if (order != null) {
    em.remove(order);
}
```

**Bulk delete:**

```java
CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o = cd.from(PurchaseOrder.class);

cd.where(cb.equal(o.get("id"), id));

em.createQuery(cd).executeUpdate();
```

Even when both delete a single row, their semantics differ:

| Characteristic | `em.remove(entity)` | `CriteriaDelete` |
|---|---|---|
| Requires entity instance? | Yes | No |
| Goes through managed entity lifecycle? | Yes | Not per entity |
| `@PreRemove/@PostRemove` | Yes per lifecycle contract | Does not run per bulk-deleted entity |
| `CascadeType.REMOVE` | Yes when mapping applies | Does not run per-entity JPA cascades |
| `orphanRemoval` | Per relationship management | Not automatically triggered |
| Optimistic `@Version` | Per provider/JPA strategy | Not checked/incremented like entity removal |
| Persistence context state | Entity transitions to removed state | Loaded entities may remain managed/stale |
| Target row count | Typically one entity | One or more rows matching `WHERE` |
| Primary purpose | Domain lifecycle | Set-based physical deletion |

If relationships must be deleted according to domain rules, do not switch to `CriteriaDelete` merely to skip loading the entity while ignoring cascades/`orphanRemoval`.

## 13. Bulk Operations Do Not Invoke Entity Lifecycle Callbacks

Familiar callbacks:

```java
@PreUpdate
public void beforeUpdate() {
    updatedAt = LocalDateTime.now();
}

@PreRemove
public void beforeRemove() {
    auditService.recordDeletion(id);
}
```

The snippet above only illustrates callbacks; do not arbitrarily trigger external service side effects inside an entity listener without understanding transactions/DI configuration.

When updating entities via dirty checking, `@PreUpdate` can execute per lifecycle.

When calling:

```java
em.createQuery(criteriaUpdate).executeUpdate();
```

JPA **does not iterate through each entity instance** to invoke `@PreUpdate`.

When calling:

```java
em.createQuery(criteriaDelete).executeUpdate();
```

JPA **does not invoke `@PreRemove`/`@PostRemove` on each deleted entity** like `em.remove()`.

Consequences:

- If `updatedAt` is set in `@PreUpdate`, a bulk update must set it explicitly.
- If audits are generated in entity callbacks, bulk DML bypasses that audit path.
- If the project's soft-delete lives in an entity listener, a bulk delete may physically delete rows instead of running soft-delete logic.
- DB triggers can still execute when SQL UPDATE/DELETE runs, because they are a **database** mechanism independent of JPA callbacks.

**Bulk update/delete is a separate write path requiring its own auditing and invariant design.**

## 14. Crucial Warning: The Persistence Context May Hold Stale State

Suppose:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

System.out.println(order.getStatus()); // NEW
```

In the **same transaction**, run a bulk update:

```java
CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(o.get("status"), OrderStatus.CANCELLED)
  .where(cb.equal(o.get("id"), orderId));

em.createQuery(cu).executeUpdate();
```

The database may have recorded `CANCELLED` in the transaction, yet the Java object `order` **may still return `NEW`**:

```java
System.out.println(order.getStatus()); // May still be NEW.
```

Reasons:

- JPA manages `order` in the first-level cache/persistence context.
- Bulk update generates SQL directly without going through setters on the managed object.
- JPA does not automatically update every object in the identity map to match modified SQL rows.

Diagram:

```mermaid
sequenceDiagram
    participant S as Service
    participant PC as Persistence Context
    participant DB as Database
    S->>PC: find(Order#100)
    PC->>DB: SELECT Order#100
    DB-->>PC: status=NEW
    PC-->>S: Managed Order status=NEW
    S->>DB: Bulk UPDATE status=CANCELLED WHERE id=100
    DB-->>S: affectedRows=1
    S->>PC: order.getStatus()
    PC-->>S: status=NEW (in-memory state may be stale)
```

This is one of the most important differences between **`CriteriaUpdate`** and **dirty checking**.

## 15. Flush Before Bulk DML When Pending Changes Exist

Suppose `Order` is managed and code has modified it:

```java
order.changeSomeProperty("X");
```

but the SQL UPDATE from dirty checking has not yet been sent to the database. Then a bulk update is invoked on the same table:

```java
em.createQuery(criteriaUpdate).executeUpdate();
```

SQL execution order can affect the outcome. `AUTO` flush mode may cause the provider to synchronize prior to a modifying query under certain rules, yet when business logic needs **an explicit order**, do it intentionally:

```java
em.flush();

int affected = em.createQuery(criteriaUpdate)
    .executeUpdate();
```

`flush()`:

- Sends pending SQL from managed entities to the database within the transaction.
- **Does not commit** the transaction.
- May raise constraint or optimistic locking errors before the bulk operation.
- May flush many other entities in the persistence context, not just one object.

Do not call `flush()` as a "mini commit". If the transaction rolls back, flushed changes can still be rolled back.

## 16. Clear After Bulk DML: Use at the Right Time

If you no longer need to keep using already-loaded managed entities:

```java
em.flush();

int affected = em.createQuery(criteriaUpdate)
    .executeUpdate();

em.clear();
```

This sequence makes sense:

1. `flush()` ensures pending Java changes are synchronized before bulk.
2. `executeUpdate()` runs the set-based UPDATE/DELETE.
3. `clear()` **detaches all entities** in the persistence context so subsequent `find()` calls load fresh state.

Risks of `clear()`:

- Entity references held previously become detached.
- Unflushed changes can be lost from the persistence context.
- `LAZY` relationships on detached entities may fail to load after the context closes.
- If code continues modifying detached objects, JPA will not dirty-check them automatically.

Do not view `clear()` as an in-place "refresh all objects" button. It **clears managed status**; it does not update old Java references. If you need to keep using a specific entity, `refresh()` may be more appropriate.

## 17. Refreshing an Entity After Bulk Update

If you still need to work with one managed entity:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

em.flush();

int affected = em.createQuery(criteriaUpdate)
    .executeUpdate();

if (affected > 0) {
    em.refresh(order);
}

OrderStatus current = order.getStatus();
```

`refresh(order)` reloads database state into the managed entity, avoiding stale attributes if the bulk update modified that row.

**Notes:**

- `refresh()` may overwrite unflushed pending changes on that entity.
- If a bulk delete removed `order`'s row, `refresh` may fail because the row no longer exists; do not refresh a deleted entity.
- Not every bulk update affects the currently held entity; verify using affected rows and appropriate ID predicates if needed.
- If a second-level cache exists, the provider invalidates per its own mechanism; do not treat `refresh` of one entity as a complete solution for all cache layers.
- When a query modifies many other related entities, redesign the lifecycle explicitly.

## 18. Does CriteriaUpdate Automatically Increment `@Version`?

**No.** JPA bulk UPDATE does not automatically perform optimistic locking version management like managed entity updates.

Entity:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

Managed entity update:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.archive();

// On flush, the provider can update version
// and use old version in WHERE to detect conflicts.
```

Bulk update:

```java
CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = update.from(PurchaseOrder.class);

update.set(o.get("status"), OrderStatus.ARCHIVED);
update.where(cb.equal(o.get("id"), orderId));

em.createQuery(update).executeUpdate();
```

Under JPA bulk DML semantics, **the entity's version is not required to auto-increment and there is no automatic version check**.

If other transactions hold the same entity with an old version, the system may bypass conflict detection expected by business logic.

## 19. Adding Explicit Version Check and Version Increment

One approach for updating **by a single ID and expected version**:

```java
@Transactional
public boolean archiveIfUnchanged(
        String tenantId,
        long orderId,
        long expectedVersion,
        LocalDateTime now) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<PurchaseOrder> cu =
        cb.createCriteriaUpdate(PurchaseOrder.class);

    Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

    Path<Long> version = o.<Long>get("version");

    cu.set(o.get("status"), OrderStatus.ARCHIVED);
    cu.set(o.get("updatedAt"), now);

    cu.set(
        version,
        cb.sum(version, 1L)
    );

    cu.where(
        cb.equal(o.get("id"), orderId),
        cb.equal(o.get("tenantId"), tenantId),
        cb.equal(o.get("status"), OrderStatus.CANCELLED),
        cb.equal(version, expectedVersion)
    );

    int count = em.createQuery(cu).executeUpdate();

    return count == 1;
}
```

Logical SQL:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED',
    updated_at = ?,
    version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND status = 'CANCELLED'
  AND version = ?;
```

If `count == 0`, it could be:

- Order not found.
- Wrong tenant.
- Order no longer `CANCELLED`.
- Version changed, meaning another update occurred.
- Another additional constraint was not satisfied.

You need business rules to distinguish causes if the API must return specific errors. Do not assume `count == 0` is always `OptimisticLockException`; bulk queries do not automatically throw that exception per managed-entity version-check semantics.

### Limitations of Manual Version Increment

- Only fits when `version` is a numeric field permitted to increment this way; timestamp or vendor-generated version strategies require different handling.
- The provider does not automatically tie the version increment to already-loaded managed entities; you must still `refresh`/`clear` when needed.
- Behavior of a concurrent bulk update across multiple rows differs from updating individual `@Version` entities.
- Every other write path (native SQL, stored procedures, ORM updates) must follow the same concurrency policy.
- Do not apply this code blindly to an entity that already has a DB trigger incrementing version if it would cause double increments.

**What matters is a unified concurrency policy**, not just a `version + 1` expression.

## 20. Comparing Version Checking with Business Conditions

Many bulk updates can avoid certain races by placing the **expected current state** into `WHERE`:

```java
cu.set(o.get("status"), OrderStatus.CANCELLED);

cu.where(
    cb.equal(o.get("id"), orderId),
    cb.equal(o.get("status"), OrderStatus.NEW)
);
```

When two transactions simultaneously attempt to transition `NEW` to `CANCELLED`:

- One transaction may succeed.
- The second sees status is no longer `NEW` and updates 0 rows.
- This is a useful form of conditional update.

However, if transitions are complex or other fields change too, filtering solely by status does not completely replace optimistic version checking.

A general rule for critical bulk commands:

> Put business **preconditions** directly into the UPDATE/DELETE statement, check affected rows, and ensure appropriate transactions and locks.

## 21. CriteriaDelete and `@Version`

Bulk DELETE:

```java
CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o = cd.from(PurchaseOrder.class);

cd.where(cb.equal(o.get("id"), orderId));

int removed = em.createQuery(cd).executeUpdate();
```

does not automatically apply the version check of `em.remove(managedEntity)`.

If a user may only delete the version they observed:

```java
cd.where(
    cb.equal(o.get("id"), orderId),
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("version"), expectedVersion),
    cb.equal(o.get("status"), OrderStatus.ARCHIVED)
);
```

and check `removed == 1`.

Nevertheless, physical deletion can still be blocked by FKs. Never return HTTP 200 "deleted" simply because the predicate was constructed properly: wait for `executeUpdate()` and commit to complete.

## 22. A CriteriaUpdate Normally Targets One Entity Root

In Criteria SELECT, you can do:

```java
Root<PurchaseOrder> o = selectQuery.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> c = o.join("customer");
```

However, Criteria bulk UPDATE/DELETE **does not support the same JOIN scope as SELECT**. As with JPQL bulk DML, the operation directly has **one target entity/root**, and cannot use arbitrary JOINs in the UPDATE/DELETE part.

Example **not to treat as portable**:

```java
CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

// Do not use like a regular Criteria SELECT:
Join<PurchaseOrder, Customer> c = o.join("customer");

// Then filter by c.active...
```

Some providers may reject the syntax or implement non-portable extensions. When filtering by a related entity is needed, consider:

- A subquery in `WHERE` (if supported by grammar/provider/database).
- Filtering via mapped foreign keys/IDs.
- Selecting IDs with Criteria SELECT first, then bulk UPDATE/DELETE by IDs.
- Appropriate JPQL/native SQL based on requirements and portability.

Do not assume a bulk UPDATE can modify two different entities/tables in a single Criteria tree.

## 23. Subquery in `WHERE` of CriteriaUpdate

A requirement:

> "Archive `CANCELLED` orders belonging to deactivated customers."

Do not create `Join<PurchaseOrder, Customer>` directly on the bulk update root; use `EXISTS` instead:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

Subquery<Long> sq = cu.subquery(Long.class);
Root<Customer> c = sq.from(Customer.class);

sq.select(c.<Long>get("id"))
  .where(
      cb.equal(c, o.get("customer")),
      cb.isFalse(c.<Boolean>get("active"))
  );

cu.set(o.get("status"), OrderStatus.ARCHIVED);

cu.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.CANCELLED),
    cb.exists(sq)
);

int affected = em.createQuery(cu).executeUpdate();
```

Structure:

```text
CriteriaUpdate<PurchaseOrder>
├── Root PurchaseOrder o
├── SET status = ARCHIVED
└── WHERE
    ├── o.tenantId = :tenantId
    ├── o.status = CANCELLED
    └── EXISTS (
          SELECT c.id FROM Customer c
          WHERE c = o.customer AND c.active = false
        )
```

This describes relationships in a **`WHERE` subquery** without introducing a `JOIN` on the bulk update target.

### Portability Warning

Subqueries in `CriteriaUpdate`/`CriteriaDelete` `WHERE` are supported by the Criteria API, yet provider-generated SQL must be verified on your DBMS. Some databases restrict subqueries referencing the very table being mutated or correlated target references. **Do not infer from "Criteria compiles" that every dialect executes it.**

## 24. Subquery in CriteriaDelete

A safer requirement than "delete all ARCHIVED orders" is:

> "Only delete expired `ARCHIVED` orders that have no remaining referencing `OrderLine`s."

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o = cd.from(PurchaseOrder.class);

Subquery<Long> sq = cd.subquery(Long.class);
Root<OrderLine> line = sq.from(OrderLine.class);

sq.select(line.<Long>get("id"))
  .where(cb.equal(line.get("order"), o));

cd.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.ARCHIVED),
    cb.lessThan(
        o.<LocalDateTime>get("createdAt"), cutoff
    ),
    cb.not(cb.exists(sq))
);

int deleted = em.createQuery(cd).executeUpdate();
```

Meaning: delete the order if **no `OrderLine` exists** belonging to that order.

Illustrative SQL:

```sql
DELETE FROM purchase_orders o
WHERE o.tenant_id = ?
  AND o.status = 'ARCHIVED'
  AND o.created_at < ?
  AND NOT EXISTS (
      SELECT 1
      FROM order_lines l
      WHERE l.order_id = o.id
  );
```

Even with `NOT EXISTS` added:

- **Other tables** may still have FKs to `PurchaseOrder`.
- Another transaction may insert a referencing line before delete executes; constraints/locking determine validity.
- Do not replace database FKs with an application-side `NOT EXISTS` check.
- Different dialects support DELETE alias syntax differently; the provider determines the final SQL.
- When audit/history data exists, business rules may **prohibit hard deletion**.

## 25. Bulk DELETE Does Not Automatically Execute JPA `CascadeType.REMOVE`

Suppose:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

With:

```java
em.remove(order);
```

JPA can cascade removal to `OrderLine`s per the mapping.

With:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);
```

**JPA does not materialize each `PurchaseOrder` to traverse the `lines` collection and cascade REMOVE**.

Consequences:

- Database FK `order_lines.order_id → purchase_orders.id` may reject parent deletion if lines remain.
- If the database defines `ON DELETE CASCADE`, the database deletes children via **DB constraint**, not JPA cascade callbacks.
- Provider-specific soft-delete/cascade listeners are not guaranteed to participate.
- `orphanRemoval = true` is not an automatic SQL cascade command for bulk delete.

Do not use `CriteriaDelete` when business rules require invoking `@PreRemove` on every `OrderLine` or performing side effects per deleted child.

## 26. Delete Child First, Then Parent: Requires a Transaction

If business rules permit **permanent deletion** of orders and lines after retention, one approach is:

1. Obtain the list of eligible order IDs, verifying tenant and retention.
2. Within a transaction, delete `OrderLine`s belonging to that ID set.
3. Delete the corresponding `PurchaseOrder`s.
4. Keep database constraints as the final safeguard.
5. Check races, locking, row counts, and deletion of any other child tables.

Logical SQL example:

```sql
DELETE FROM order_lines
WHERE order_id IN (?, ?, ?);

DELETE FROM purchase_orders
WHERE id IN (?, ?, ?)
  AND tenant_id = ?
  AND status = 'ARCHIVED';
```

Separate `CriteriaDelete` queries can be built for `OrderLine` and `PurchaseOrder` by IDs. **Two statements are not automatically atomic without a transaction**; you must also guard against deleting lines of an order whose parent condition subsequently no longer holds.

If the goal is deleting the parent only when certain no children exist, understand how to re-verify conditions and choose appropriate transaction isolation/locking.

**Do not delete real financial/order data per this example without clear retention policies and audit requirements.**

## 27. Soft Delete with CriteriaUpdate

Many systems want to **hide** records rather than delete them physically. Soft delete can be represented with a `deletedAt` field:

```java
@Transactional
public int softDeleteOrder(
        String tenantId,
        Long orderId,
        LocalDateTime now) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<PurchaseOrder> cu =
        cb.createCriteriaUpdate(PurchaseOrder.class);

    Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

    cu.set(o.get("deletedAt"), now);
    cu.set(o.get("updatedAt"), now);

    cu.where(
        cb.equal(o.get("id"), orderId),
        cb.equal(o.get("tenantId"), tenantId),
        cb.isNull(o.get("deletedAt"))
    );

    return em.createQuery(cu).executeUpdate();
}
```

Logical SQL:

```sql
UPDATE purchase_orders
SET deleted_at = ?,
    updated_at = ?
WHERE id = ?
  AND tenant_id = ?
  AND deleted_at IS NULL;
```

Benefits:

- Does not violate FKs just because the parent row was physically deleted.
- Preserves history for business needs.
- The `deleted_at IS NULL` condition makes the operation generally idempotent in the sense of "mark only once".

**Warning:** merely updating `deletedAt` does not automatically ensure the entire application hides that row. SELECT/JPQL/Criteria queries, repository methods, unique constraints, scheduled jobs, and native SQL must still honor the soft-delete policy.

If the project uses Hibernate-specific `@SQLDelete`/`@Where`/`@SoftDelete` (depending on version), bulk `CriteriaDelete` must still not be assumed to invoke the provider's soft-delete lifecycle rule. Verify the corresponding policy.

## 28. Soft Delete, Unique Constraints, and Historical Data

Suppose `PurchaseOrder` has a unique constraint `order_code`. When an order is soft-deleted, the row still exists. If a new order is created with the same code, the unique constraint may block it.

Options depending on business rules and database:

- Disallow reusing codes.
- Use a composite unique key including tenant and an appropriate state/token.
- Database partial unique index on non-soft-deleted rows (if DB supports it).
- Move archived data to a history table.
- Redefine uniqueness rules per domain.

`CriteriaUpdate` does not solve this schema constraint issue by itself. It only modifies columns matching a predicate.

## 29. Bulk Update Does Not Automatically Sync `@UpdateTimestamp`/Audit Fields

Some projects use Hibernate `@UpdateTimestamp` or callbacks:

```java
@PreUpdate
void setUpdatedAt() {
    updatedAt = LocalDateTime.now();
}
```

When a bulk update bypasses individual entities, do not expect all audit fields to be updated automatically along the same path as managed entities.

Set them explicitly:

```java
cu.set(o.get("status"), OrderStatus.ARCHIVED);
cu.set(o.get("updatedAt"), now);
```

If auditing also requires `updatedBy`:

```java
cu.set(o.get("updatedBy"), authenticatedUserId);
```

This example assumes the real entity has an `updatedBy` field. The value must come from the authentication context, not merely a client-supplied parameter.

If an audit event is needed for each modified order, bulk update returns a **count**, not before/after IDs under standard JPA. You may need to select IDs beforehand, use database triggers, an audit table, or an appropriate outbox/integration strategy, handling races and transactions within that design.

## 30. Using `ParameterExpression` Instead of Embedding Literals

A `CriteriaUpdate` can contain parameters just like Criteria SELECT:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

ParameterExpression<String> tenantParam =
    cb.parameter(String.class, "tenant");

ParameterExpression<OrderStatus> fromParam =
    cb.parameter(OrderStatus.class, "fromStatus");

ParameterExpression<OrderStatus> toParam =
    cb.parameter(OrderStatus.class, "toStatus");

cu.set(o.<OrderStatus>get("status"), toParam);

cu.where(
    cb.equal(o.get("tenantId"), tenantParam),
    cb.equal(o.get("status"), fromParam)
);

Query query = em.createQuery(cu);

query.setParameter("tenant", tenantId);
query.setParameter("fromStatus", OrderStatus.NEW);
query.setParameter("toStatus", OrderStatus.CANCELLED);

int affected = query.executeUpdate();
```

Here:

- Parameter declarations belong to the Criteria tree.
- `em.createQuery(cu)` returns a `Query` suitable for bulk DML.
- `setParameter(...)` supplies data at execution time.
- Named parameters are not concatenated directly into SQL syntax.
- The JPA provider translates the Criteria update into SQL with appropriate bind markers.

### Why Are Parameters Beneficial?

- Separates query structure from data.
- Prevents injection in value positions.
- Preserves clear Java types such as enum/`Long`/`LocalDateTime`.
- Easy to reuse the same query structure for different values.
- Less dependent on string literal quoting/escaping rules in JPQL.

However, parameters **do not substitute field names, entity names, or operators**. If users may choose which field to update, whitelist allowed fields and construct Criteria accordingly.

## 31. CriteriaDelete with Parameters

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o = cd.from(PurchaseOrder.class);

ParameterExpression<String> tenant =
    cb.parameter(String.class, "tenant");

ParameterExpression<LocalDateTime> cutoff =
    cb.parameter(LocalDateTime.class, "cutoff");

cd.where(
    cb.equal(o.get("tenantId"), tenant),
    cb.equal(o.get("status"), OrderStatus.ARCHIVED),
    cb.lessThan(
        o.<LocalDateTime>get("createdAt"),
        cutoff
    )
);

Query q = em.createQuery(cd);

q.setParameter("tenant", tenantId);
q.setParameter("cutoff", retentionCutoff);

int removed = q.executeUpdate();
```

A `CriteriaDelete` declared in Java does not prevent database FK errors or bypass business permission rules; those remain the responsibility of transactions and business design.

## 32. Dynamic UPDATE: Set Only Requested Attributes

An admin API might allow updating:

- `status`;
- `updatedAt`;
- certain permitted fields.

Builder pattern:

```java
public int updateSelectedFields(
        String tenantId,
        Long orderId,
        OrderStatus newStatus,
        LocalDateTime newUpdatedAt) {

    if (newStatus == null && newUpdatedAt == null) {
        throw new IllegalArgumentException(
            "No fields to update"
        );
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<PurchaseOrder> cu =
        cb.createCriteriaUpdate(PurchaseOrder.class);

    Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

    if (newStatus != null) {
        cu.set(o.get("status"), newStatus);
    }

    if (newUpdatedAt != null) {
        cu.set(o.get("updatedAt"), newUpdatedAt);
    }

    cu.where(
        cb.equal(o.get("id"), orderId),
        cb.equal(o.get("tenantId"), tenantId)
    );

    return em.createQuery(cu).executeUpdate();
}
```

Key points to remember:

- Do not construct an update with no assignments: at least one valid `set(...)` is required.
- `null` in this example means "do not change", **not assign SQL NULL**.
- If an API needs to support "set field to NULL", you need a tri-state representation: omitted, explicitly null, or value provided.
- Updatable fields must be defined server-side, not built arbitrarily from client key/value maps.
- Perform domain transition validation before allowing arbitrary status changes.

A generic "set any field by name from request" API can let users modify `tenantId`, `version`, or financial figures—design strict whitelists and authorization.

## 33. Assigning SQL NULL with CriteriaUpdate

Suppose you want to clear `deletedAt` to restore a soft-deleted order:

```java
CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(
    o.<LocalDateTime>get("deletedAt"),
    cb.nullLiteral(LocalDateTime.class)
);

cu.where(
    cb.equal(o.get("id"), orderId),
    cb.equal(o.get("tenantId"), tenantId),
    cb.isNotNull(o.get("deletedAt"))
);
```

`cb.nullLiteral(LocalDateTime.class)` represents a typed NULL value, useful when Java overload resolution or the provider needs type information.

An overload `set(path, null)` may exist, yet with Java generics `null` easily causes ambiguity or poor type inference; a typed NULL expression is clearer.

**Restoring a soft-deleted entity** requires business decisions: FKs, unique indexes, restore permissions, and whether children were also soft-deleted. Do not simply set `deletedAt = NULL` unconditionally.

## 34. CriteriaUpdate and Business CASE Expressions

Example marking orders `PAID` or `NEW` based on total amount during an adjustment command (syntax illustration only):

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

Expression<OrderStatus> nextStatus =
    cb.<OrderStatus>selectCase()
      .when(
          cb.greaterThanOrEqualTo(
              o.<BigDecimal>get("totalAmount"),
              new BigDecimal("1000000")
          ),
          OrderStatus.PAID
      )
      .otherwise(OrderStatus.NEW);

cu.set(
    o.<OrderStatus>get("status"),
    nextStatus
);

cu.where(cb.equal(o.get("tenantId"), tenantId));
```

Logical SQL could be:

```sql
UPDATE purchase_orders
SET status = CASE
    WHEN total_amount >= 1000000 THEN 'PAID'
    ELSE 'NEW'
END
WHERE tenant_id = ?;
```

**Warning:** this pattern is not real payment business logic; never consider "orders over one million are PAID" without an actual payment transaction. It demonstrates `set(path, Expression)` with `CASE`.

When an expression uses enums, verify that the provider handles `@Enumerated(EnumType.STRING)` mapping properly within `CASE` and SQL types. If a dialect does not support the desired mapping, test on the target provider/database or use a simpler expression.

## 35. Static Metamodel for CriteriaUpdate/Delete

String-based paths:

```java
o.get("status");
o.get("createdAt");
```

are quick to write, yet typos in field names may surface only at runtime.

With the JPA static metamodel (generated by an annotation processor), you can use:

```java
Path<OrderStatus> status =
    o.get(PurchaseOrder_.status);

Path<LocalDateTime> createdAt =
    o.get(PurchaseOrder_.createdAt);

cu.set(status, OrderStatus.ARCHIVED);

cu.where(cb.lessThan(createdAt, cutoff));
```

Classes like `PurchaseOrder_` and attribute metadata must be generated by tooling compatible with Jakarta Persistence; do not assume they exist in a project that has not configured a metamodel processor.

Benefits:

- Compiler checks attribute types.
- Easy refactoring when renaming fields.
- Fewer magic strings in queries.
- Better IDE autocompletion.

However, **the static metamodel does not replace business constraints**: you still need tenant filters, transactions, and version checks.

## 36. Transactions Are Required for Bulk DML

JPA bulk UPDATE/DELETE requires an appropriate active transaction in a transaction-managed environment.

Spring example:

```java
@Service
public class OrderMaintenanceService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int archiveOldOrders(
            String tenantId,
            LocalDateTime cutoff) {

        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaUpdate<PurchaseOrder> cu =
            cb.createCriteriaUpdate(PurchaseOrder.class);

        Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

        cu.set(o.get("status"), OrderStatus.ARCHIVED);
        cu.set(o.get("updatedAt"), LocalDateTime.now());

        cu.where(
            cb.equal(o.get("tenantId"), tenantId),
            cb.equal(o.get("status"), OrderStatus.CANCELLED),
            cb.lessThan(
                o.<LocalDateTime>get("createdAt"), cutoff
            )
        );

        return em.createQuery(cu).executeUpdate();
    }
}
```

Without a valid active transaction, `executeUpdate()` may throw `TransactionRequiredException` per JPA.

### `@Transactional(readOnly = true)` Is Unsuitable for Writes

`@Transactional(readOnly = true)` is a **hint/transaction configuration for read operations**, not a SQL write permission guaranteed across stacks. Even if a provider permits DML under certain configurations, do not rely on it.

For `CriteriaUpdate` and `CriteriaDelete`, use an appropriate write transaction and control propagation/rollback per business rules.

### Self-Invocation and Spring Proxies

If `@Transactional` is placed on a method but called via `this.method()` from the same instance, Spring proxy-based interception may not apply the transaction as intended. Structure service boundaries cleanly, invoke through Spring-managed beans, or use properly configured transaction management.

## 37. What Does executeUpdate Return?

Example:

```java
int changed = em.createQuery(cu).executeUpdate();
```

In JPA, `executeUpdate()` returns the number of affected entity instances/rows reported by the provider under bulk update/delete semantics.

For target `PurchaseOrder`, it is not:

- The number of SQL statements executed.
- The number of lifecycle callbacks invoked.
- The total rows modified in other tables by triggers or DB cascades.
- A list of entity IDs.
- Proof that the transaction committed successfully.

For instance, if `changed == 12`, the application knows the bulk DML reported affecting 12 target records. It does not mean the entire business step committed (the transaction can still roll back).

### When `count = 0`

Possible causes:

- No row matched conditions.
- Wrong tenant/ID.
- Status already changed.
- Cutoff no longer matches.
- Version conflict if using `expectedVersion`.
- An idempotent bulk update had already run earlier.

Do not treat `0` as an exception by default. Service design must decide when `0` is an idempotent success and when it should raise a business error.

## 38. No Standard SELECT, ORDER BY, or LIMIT in CriteriaUpdate/Delete

You cannot write:

```java
cu.orderBy(...);
cu.setMaxResults(100);
```

because `CriteriaUpdate` has no SELECT ordering/pagination API like `CriteriaQuery`; `setMaxResults` is a method on `Query`, but does not create a portable **DELETE/UPDATE LIMIT** contract for bulk DML.

Vendor-specific SQL:

```sql
DELETE FROM purchase_orders
WHERE status = 'ARCHIVED'
ORDER BY created_at
LIMIT 100;
```

is not a portable feature of `CriteriaDelete`.

To process in batches:

1. Select a batch of IDs via Criteria SELECT with `ORDER BY` + `setMaxResults`.
2. Run `CriteriaUpdate`/`Delete` with `WHERE id IN :ids` **and all necessary protective predicates**.
3. Commit and start a new transaction per batch if business rules allow.
4. Loop in job/batch orchestration (without keeping an `EntityManager` or transaction open indefinitely).

The next section provides an example.

## 39. Deleting by Batched IDs

First step—select eligible IDs:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> idsQuery =
    cb.createQuery(Long.class);

Root<PurchaseOrder> o = idsQuery.from(PurchaseOrder.class);

idsQuery.select(o.<Long>get("id"));

idsQuery.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.ARCHIVED),
    cb.lessThan(
        o.<LocalDateTime>get("createdAt"), cutoff
    )
);

idsQuery.orderBy(
    cb.asc(o.get("createdAt")),
    cb.asc(o.get("id"))
);

List<Long> ids = em.createQuery(idsQuery)
    .setMaxResults(batchSize)
    .getResultList();
```

Then:

```java
if (ids.isEmpty()) {
    return 0;
}

CriteriaDelete<PurchaseOrder> cd =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> target =
    cd.from(PurchaseOrder.class);

cd.where(
    target.get("id").in(ids),
    cb.equal(target.get("tenantId"), tenantId),
    cb.equal(target.get("status"), OrderStatus.ARCHIVED),
    cb.lessThan(
        target.<LocalDateTime>get("createdAt"), cutoff
    )
);

int deleted = em.createQuery(cd).executeUpdate();
```

The `return 0` snippet sits inside a handler method context; structure the method accordingly in a real project.

**Important notes:**

- Empty `ids` must be handled beforehand; do not assume `IN ()` is always valid.
- `batchSize` should be bounded (e.g., 100–500 depending on DB).
- Selecting IDs and deleting are two statements; data can change between them, so DELETE must **repeat protective predicates** rather than relying solely on IDs.
- FK and retention constraints must still be satisfied.
- If a job wants each batch in its own transaction, orchestrate at an outer layer rather than managing nested transactions in the same `EntityManager`.
- When running in parallel, a claim/locking strategy may be needed so two workers do not pick the same batch.

## 40. UPDATE Query by Set of IDs

Example updating a set of approved orders:

```java
List<Long> approvedOrderIds = List.of(10L, 11L, 12L);

if (approvedOrderIds.isEmpty()) {
    return 0;
}

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(o.get("status"), OrderStatus.ARCHIVED);

cu.where(
    o.get("id").in(approvedOrderIds),
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.CANCELLED)
);

int updated = em.createQuery(cu).executeUpdate();
```

Do not bind a string `"10,11,12"` into `IN` expecting the provider to split it into IDs. Use a properly typed `List<Long>` collection.

With very large lists, database limits on bind parameters/IN lists can become an issue. Use reasonably sized ID batches, temporary tables, or database-specific techniques when needed.

## 41. Reusing Predicates Across Content Queries, Count Queries, and Bulk DML

A mistake is taking a `Predicate` from a Criteria SELECT and attaching it to a `CriteriaUpdate`:

```java
Root<PurchaseOrder> selectRoot = select.from(PurchaseOrder.class);
Predicate p = cb.equal(selectRoot.get("tenantId"), tenantId);

// Do not automatically attach p to a CriteriaUpdate with a different Root.
```

Because the predicate references a node in the SELECT tree, not the DML root.

You can **reuse predicate-building logic**, not node objects:

```java
private Predicate[] safeOrderFilters(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        String tenantId,
        OrderStatus status,
        LocalDateTime cutoff) {

    return new Predicate[] {
        cb.equal(root.get("tenantId"), tenantId),
        cb.equal(root.get("status"), status),
        cb.lessThan(
            root.<LocalDateTime>get("createdAt"),
            cutoff
        )
    };
}
```

Use for DML:

```java
Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.where(safeOrderFilters(
    cb, o, tenantId, OrderStatus.CANCELLED, cutoff
));
```

And when SELECT is needed, invoke the same helper with the corresponding **SELECT `Root`**.

**Never share `Predicate`/`Root` objects across query trees** as if they were string snippets. Providers may throw semantic/correlation errors or produce wrong SQL.

## 42. Spring Data JPA: Custom Repository for CriteriaUpdate/Delete

In Spring Data, a repository interface:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                PurchaseOrderBulkRepository {
}
```

A custom interface:

```java
public interface PurchaseOrderBulkRepository {

    int archiveCancelledBefore(
        String tenantId,
        LocalDateTime cutoff,
        LocalDateTime now
    );
}
```

Implementation:

```java
@Repository
public class PurchaseOrderBulkRepositoryImpl
        implements PurchaseOrderBulkRepository {

    @PersistenceContext
    private EntityManager em;

    @Override
    @Transactional
    public int archiveCancelledBefore(
            String tenantId,
            LocalDateTime cutoff,
            LocalDateTime now) {

        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaUpdate<PurchaseOrder> cu =
            cb.createCriteriaUpdate(PurchaseOrder.class);

        Root<PurchaseOrder> o =
            cu.from(PurchaseOrder.class);

        cu.set(o.get("status"), OrderStatus.ARCHIVED);
        cu.set(o.get("updatedAt"), now);

        cu.where(
            cb.equal(o.get("tenantId"), tenantId),
            cb.equal(o.get("status"), OrderStatus.CANCELLED),
            cb.lessThan(
                o.<LocalDateTime>get("createdAt"),
                cutoff
            )
        );

        return em.createQuery(cu).executeUpdate();
    }
}
```

Example uses Spring Boot/Spring Data JPA with `EntityManager` injected via `@PersistenceContext`.

### Where Should the Transaction Boundary Sit?

In a service-oriented architecture, it is often cleaner when the transaction sits at the service layer:

```java
@Service
public class OrderArchiveService {

    private final PurchaseOrderBulkRepository bulk;

    public OrderArchiveService(
            PurchaseOrderBulkRepository bulk) {
        this.bulk = bulk;
    }

    @Transactional
    public int archive(
            String tenantId,
            LocalDateTime cutoff) {

        return bulk.archiveCancelledBefore(
            tenantId, cutoff, LocalDateTime.now()
        );
    }
}
```

In real code, avoid unnecessary overlapping transaction annotations; pick a single owner of the unit of work. The examples above show two possible ways to organize it, without requiring `@Transactional` on both repository and service.

## 43. `@Modifying` on Spring Data `@Query` Is Not `CriteriaUpdate`

Spring Data JPA has:

```java
@Modifying
@Query("""
    update PurchaseOrder o
    set o.status = :newStatus
    where o.tenantId = :tenantId
      and o.status = :oldStatus
    """)
int bulkChangeStatus(
    @Param("tenantId") String tenantId,
    @Param("oldStatus") OrderStatus oldStatus,
    @Param("newStatus") OrderStatus newStatus
);
```

This is a **JPQL bulk UPDATE string**, not a `CriteriaUpdate` object. Spring Data needs `@Modifying` to handle UPDATE/DELETE queries declared via `@Query`.

Meanwhile, a custom repository using:

```java
em.createQuery(criteriaUpdate).executeUpdate();
```

calls JPA Criteria DML directly. Do not attach `@Modifying` onto a `CriteriaUpdate` object.

Spring Data also offers:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
```

These options apply to annotated repository query methods managed by Spring Data, **not automatically to `CriteriaUpdate` statements in a custom repository**. With custom Criteria, coordinate `flush()`/`clear()` deliberately in the `EntityManager`/service.

## 44. Spring Data Derived Delete Methods Can Differ from Bulk DELETE

Spring Data JPA supports method names like:

```java
long deleteByStatus(OrderStatus status);
```

However, whether a derived delete query executes by **loading entities and removing each one** or using a bulk statement depends on the Spring Data contract and method declaration. In particular, derived delete methods may apply different lifecycle semantics than an explicit `@Modifying @Query("delete ...")`.

Do not infer from the name `deleteBy...` that behavior matches `CriteriaDelete`.

When correctness depends on callbacks, cascades, versions, and the persistence context, clearly distinguish:

- `repository.delete(entity)` / `em.remove(entity)`;
- derived delete repository methods;
- `@Modifying` bulk delete queries;
- `CriteriaDelete`.

If the requirement is **bulk physical deletion**, declare the strategy explicitly in the repository rather than guessing SQL/lifecycle from a method name.

## 45. Foreign Key Errors with CriteriaDelete

The `OrderLine` table has an FK:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
```

If you execute:

```java
em.createQuery(criteriaDeleteOfOrders).executeUpdate();
```

while lines still exist, the database may report a **foreign key violation**.

Depending on the provider/framework, the exception may be:

- `PersistenceException`;
- a Hibernate constraint exception;
- Spring `DataIntegrityViolationException`;
- another transaction/commit exception if the DB defers constraint checks.

Do not solve this by disabling FK constraints for convenience.

Options must follow business requirements:

1. Do not delete the parent while references exist.
2. Delete dependent rows in proper order within the same transaction.
3. Configure database `ON DELETE CASCADE` if the domain genuinely allows it.
4. Use soft delete to preserve historical data.
5. Design a dedicated archival/retention job.

**JPA cascade metadata does not run automatically** when `CriteriaDelete` emits bulk SQL.

## 46. Constraint Errors with CriteriaUpdate

For example, `CriteriaUpdate` setting a non-null field to NULL:

```java
cu.set(
    o.<String>get("tenantId"),
    cb.nullLiteral(String.class)
);
```

If column `tenant_id` is `NOT NULL`, the database rejects it.

Another example: updating multiple rows to the same unique value:

```java
cu.set(o.get("orderCode"), "DUPLICATE");
```

if `order_code` has a unique constraint, the SQL statement may fail.

In the sample model, `orderCode` was not listed; this example assumes a real entity has a corresponding field, typical in order systems.

Remember:

- Criteria API builds DML syntax based on mappings.
- The database still enforces `NOT NULL`/`UNIQUE`/`FK`/`CHECK`.
- Bean Validation triggered in the entity lifecycle may **not be invoked for each row of bulk DML**.
- SQL triggers can still run.
- Constraint errors require rolling back the transaction properly.

Do not rely on entity-listener validation to enforce data constraints when using bulk updates.

## 47. Do Not Retry Inside a Failed Transaction

Example:

```java
try {
    em.createQuery(criteriaUpdate).executeUpdate();
} catch (RuntimeException ex) {
    // Unsafe to continue running other DML statements
    // inside the same failed transaction.
}
```

If the database reports a constraint error, deadlock, or serialization failure, the transaction may already be aborted/rollback-only. Do not assume the current persistence context and transaction remain usable.

Recommended approach:

1. Let the exception propagate to the transaction boundary or mark rollback.
2. Roll back the failed transaction.
3. Classify transient vs. business errors.
4. If retryable, start a **new transaction** with clean inputs/idempotency.
5. Do not retain managed entities from the old transaction to retry as if nothing happened.

For bulk updates/deletes, retries must account for the fact that the first run may have committed partially **across separate transactions** if the job batches work; track progress/idempotency accordingly.

## 48. Concurrent Bulk DML and Race Conditions

Suppose two workers simultaneously search for orders eligible to archive.

Worker A:

```text
SELECT IDs [100, 101, 102]
```

Worker B:

```text
SELECT IDs [100, 101, 102]
```

If both execute:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE id IN (...)
  AND status = 'CANCELLED';
```

one worker may update 3 rows while the other updates 0 rows upon seeing the new status. If the operation is idempotent, this outcome may be acceptable.

However, if the update is:

```sql
SET reward_points = reward_points + 10
```

two workers running the same job could add points **twice** to one record.

Solutions depend on business requirements:

- Use a transition-state predicate that matches only once.
- Use a job marker/idempotency key with a unique constraint.
- Use database locks/claim workflows for queues.
- Partition batches by shard/range.
- Manage transaction isolation and retries.
- Check the affected row count to confirm whether the statement claimed rows.

**An atomic UPDATE does not automatically make an operation idempotent.** It only ensures each statement is executed by the database with corresponding transactional semantics.

## 49. Optimistic Locking and Write Skew

Some business rules span multiple rows, for example:

> "Only delete an order if the customer still has at least one `PAID` order."

Even if `CriteriaDelete` includes a subquery in `WHERE`, concurrency between multiple transactions can create a situation where two transactions evaluate the condition on different snapshots. Depending on isolation level, both may delete and violate a cross-row invariant.

This is a **transaction isolation/locking and database constraint** problem, not solved simply by using Criteria API instead of JPQL.

When invariants are critical:

- Check whether they can be expressed as database constraints.
- Use locking or stronger isolation when necessary.
- Design a representative row/invariant owner for optimistic locking.
- Handle transaction/serialization retries properly.
- Test concurrency with integration tests on the real DB.

Bulk updates/deletes must be evaluated as concurrent SQL write operations, not single-threaded Java list operations.

## 50. Multi-Tenancy: Always Restrict Modifiable Data Scope

In a multi-tenant system, dangerous:

```java
cu.where(
    cb.equal(o.get("status"), OrderStatus.CANCELLED)
);
```

because it can affect **every tenant**.

Safeguard:

```java
cu.where(
    cb.equal(o.get("tenantId"), authenticatedTenantId),
    cb.equal(o.get("status"), OrderStatus.CANCELLED)
);
```

`authenticatedTenantId` must come from a trusted request/authentication context, not a user-editable parameter.

Still, a tenant predicate **is not the only defense layer**:

- Verify bulk operation role/permissions.
- Restrict allowed status transitions.
- Check expected row counts to prevent wiping an entire tenant due to logic bugs.
- If the database uses row-level security, design and test accordingly.
- Ensure subqueries and related-table filters also do not leak other tenants' data.
- Maintain audit identity for every critical bulk command.
- Do not assume Hibernate filters always apply to every form of bulk DML; verify provider and configuration.

Do not rely solely on entity mappings or repository method names to "automatically" block cross-tenant updates.

## 51. Handling Time-Based Data and Timezones

A purge job for old data typically has a condition:

```java
cb.lessThan(
    o.<LocalDateTime>get("createdAt"), retentionCutoff
)
```

Determine:

- Is `createdAt` stored in UTC or local time?
- `LocalDateTime` contains no timezone/offset.
- Does one retention day mean "before 00:00 UTC" or "before 00:00 in the business timezone"?
- What second/microsecond precision does the column have?
- Does business logic specify `< cutoff` or `<= cutoff`?
- Does the database have a different clock/timezone from the application?

When jobs run daily, use clear and consistent boundary intervals. If data is stored in UTC by convention, convert the cutoff from the business timezone to UTC before binding.

### Avoid Timezone Drift

Faulty thinking:

> "Passing `LocalDateTime.now()` is always right on every server."

For applications running across multiple regions/timezones, use a testable `Clock` or unified time policy:

```java
Instant now = clock.instant();
```

Then map `Instant`/database timestamps per your chosen configuration. When an illustrative model uses `LocalDateTime`, clearly document which timezone convention it represents.

## 52. How to Inspect Generated SQL

In Hibernate 6/Spring Boot, SQL logging can be enabled in development environments:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

With `CriteriaUpdate`/`Delete`, observe:

1. Does the actual SQL `UPDATE` or `DELETE` target the right table?
2. Does `WHERE` contain the tenant filter?
3. Are status/cutoff predicates complete?
4. Does `SET` update the intended columns and arithmetic expressions?
5. Are there joins/subqueries producing dialect-incompatible syntax?
6. What affected count does `executeUpdate()` return?
7. Are there stale managed entities afterward?
8. Do subsequent `SELECT`s fetch fresh data or read from the first-level cache?
9. Do `version`, `updatedAt`, and audit columns change as required?
10. Do database constraints/triggers throw exceptions at execute/commit?

**Do not enable bind `TRACE` logs indiscriminately in production**, as they can expose IDs, tenant data, financial amounts, or sensitive information.

Seeing an `UPDATE` SQL statement in logs **does not prove a successful commit**: the transaction can still roll back afterward.

## 53. Indexes and Bulk DML Performance

Example:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE tenant_id = ?
  AND status = 'CANCELLED'
  AND created_at < ?;
```

An index to consider:

```sql
CREATE INDEX idx_order_archive_candidates
ON purchase_orders(tenant_id, status, created_at);
```

However, verify against the real database because:

- An index adds write overhead and storage cost.
- A bulk UPDATE modifying `status` incurs index maintenance costs as well.
- A query modifying a large portion of the table may find a full scan more efficient.
- Locks, transaction logs/WAL, replication lag, and vacuum can become bottlenecks.
- Databases differ in MVCC implementations.

For large `DELETE`s, costs also include:

- FK checks and dependent-row locks.
- Index cleanup.
- Triggers.
- Transaction logs.
- Table/index bloat.
- Retaining old row versions for snapshot readers.

**Bulk does not mean "resource-free".** It reduces JVM entity-management overhead while shifting work to the database; benchmark under realistic workloads.

## 54. Batch Jobs and Transaction Limits

A bulk DELETE removing millions of rows in one transaction can:

- Hold locks for a very long time.
- Generate huge transaction logs.
- Increase replication lag.
- Cause deadlocks/timeouts with other transactions.
- Make rollback very expensive if a late failure occurs.
- Slow down reads/writes during peak hours.

Batching by IDs/cutoffs is commonly considered, requiring:

- Bounded batch sizes.
- Progress/idempotency tracking.
- Failure recording and retries.
- Appropriate worker concurrency.
- Consideration of isolation and lock contention.
- Ensuring every batch still satisfies constraints and permissions.
- Not deleting data under legal hold or retention exceptions.
- Ability to halt the job if affected row counts look abnormal.

If the task is deleting a very large historical range and the schema is partitioned, partition maintenance may fit better than individual DELETEs, though that is a database-specific mechanism outside `CriteriaDelete`.

## 55. CriteriaUpdate and `@GeneratedValue` or Primary Keys

Bulk DML is not an appropriate API to:

- Create new entities (INSERT).
- Change primary key values of existing rows.
- Move an owning-side association where cascades/invariants are required.
- Assign new generated identities via `set(id, ...)`.

The standard JPA Criteria API provides `CriteriaUpdate` and `CriteriaDelete` for bulk modifications; do not assume it offers a portable Criteria INSERT equivalent.

To create new data, use `persist()` or an appropriate native SQL/bulk insert strategy. When changing associations, consider FKs and whole object-graph consistency rather than just one column.

## 56. Do Not Confuse Bulk DELETE with TRUNCATE

Two distinct SQL operations:

```sql
DELETE FROM purchase_orders WHERE ...;
```

and:

```sql
TRUNCATE TABLE purchase_orders;
```

`CriteriaDelete` describes a **conditional DELETE**, not a `TRUNCATE` API.

`TRUNCATE` is a SQL DDL/administrative operation in many databases, with different locking, logging, FK checking, identity reset, and transaction semantics.

Do not use `CriteriaDelete` merely to "wipe a table super fast" without evaluating side effects, and do not replace it with `TRUNCATE` in production unless business, audit, and constraint rules permit.

## 57. No Standard DTO Returning from CriteriaUpdate/Delete

Some databases support:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE ...
RETURNING id, status;
```

or `DELETE RETURNING`. However, **standard JPA `CriteriaUpdate`/`CriteriaDelete` has no portable API to return individual rows** as DTOs/`ResultList`.

`executeUpdate()` returns a count.

If business logic needs IDs or old/new values:

- SELECT IDs first then execute DML, handling races/transactions.
- Record audit/outbox entries via DB triggers or controlled workflows.
- Use native SQL with `RETURNING` when supported by the DB/provider.
- Switch to updating managed entities if per-row callbacks/domain events are needed.

Do not assume `em.createQuery(criteriaUpdate).getResultList()` is a way to retrieve `RETURNING` results.

## 58. CQRS Approach: Separating Bulk Commands from Read Models

One way to organize:

```text
Read model:
  SELECT via JPQL/Criteria/DTO

Command:
  Update managed entity for domain rules
  or CriteriaUpdate/Delete for set-based changes

Database:
  Constraints, indexes, transaction isolation
```

For instance, an "archive expired orders" API is a command. It should have:

- Explicit authorization.
- Specific cutoff/tenant.
- Transaction boundary.
- Affected count.
- Auditing/monitoring.
- Rollback/retry policy.

Do not design it as a method that fetches a list and silently mutates data inside a getter.

Criteria bulk DML can serve as a component inside a command handler, yet **it does not replace defining business invariants**.

## 59. Complete Example: Batch Archiving with Persistence Context Synchronization

Suppose we have a service:

```java
import jakarta.persistence.*;
import jakarta.persistence.criteria.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.LocalDateTime;

@Service
public class ArchiveService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int archiveCancelled(
            String authenticatedTenantId,
            LocalDateTime cutoff,
            LocalDateTime now) {

        if (authenticatedTenantId == null ||
                authenticatedTenantId.isBlank()) {
            throw new IllegalArgumentException(
                "Tenant is required"
            );
        }

        if (cutoff == null || now == null) {
            throw new IllegalArgumentException(
                "Time parameters are required"
            );
        }

        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaUpdate<PurchaseOrder> cu =
            cb.createCriteriaUpdate(PurchaseOrder.class);

        Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

        cu.set(o.get("status"), OrderStatus.ARCHIVED);
        cu.set(o.get("updatedAt"), now);

        cu.where(
            cb.equal(
                o.get("tenantId"), authenticatedTenantId
            ),
            cb.equal(
                o.get("status"), OrderStatus.CANCELLED
            ),
            cb.isNull(o.get("deletedAt")),
            cb.lessThan(
                o.<LocalDateTime>get("createdAt"),
                cutoff
            )
        );

        // Explicit flush only when ordering must be guaranteed
        // between pending entity changes and the bulk DML statement.
        em.flush();

        int affected = em.createQuery(cu).executeUpdate();

        // Use clear only when the unit of work no longer depends
        // on currently held managed entities.
        em.clear();

        return affected;
    }
}
```

Important notes about this example:

- On entities with `@Version`, the bulk query above **does not auto-increment version**. Add a versioning policy if consistent optimistic locking is needed.
- `em.clear()` detaches all entities, so verify callers do not expect to keep modifying old instances within the same transaction.
- For per-tenant batching, the tenant must originate from a trusted authentication context in the caller/adapter.
- The service method does not cap affected rows; for large datasets, switch to batched IDs/jobs as shown earlier.
- Per-row auditing still requires a dedicated mechanism if business rules demand it.
- `@Transactional` must be applied via real transaction management infrastructure.

This example illustrates a **skeleton**; specific concurrency, retention, and audit controls must be added according to your system contract.

## 60. Complete Example: Safely Deleting Test Data

To illustrate `CriteriaDelete` in a scenario with fewer FKs, suppose an independent `TestEvent` entity with no children:

```java
@Entity
@Table(name = "test_events")
public class TestEvent {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @Column(name = "temporary", nullable = false)
    private boolean temporary;

    protected TestEvent() {}
}
```

Deleting expired temporary test events:

```java
@Transactional
public int deleteExpiredTemporaryEvents(
        String tenantId,
        LocalDateTime cutoff) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaDelete<TestEvent> cd =
        cb.createCriteriaDelete(TestEvent.class);

    Root<TestEvent> e = cd.from(TestEvent.class);

    cd.where(
        cb.equal(e.get("tenantId"), tenantId),
        cb.isTrue(e.<Boolean>get("temporary")),
        cb.lessThan(
            e.<LocalDateTime>get("createdAt"), cutoff
        )
    );

    return em.createQuery(cd).executeUpdate();
}
```

Even without child tables in the example, the operation still requires:

- Tenant deletion permission.
- A transaction.
- A retention policy.
- Anomaly checks on the count.
- Ensuring `TestEvent` has no mandatory side effects/callbacks.

This is a scenario where `CriteriaDelete` is typically more straightforward than a complex domain aggregate like `PurchaseOrder`.

## 61. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| `TransactionRequiredException` | Calling bulk DML without a write transaction | Set the proper transaction boundary |
| `createQuery(criteriaUpdate).getResultList()` fails | Bulk DML is not a SELECT | Use `executeUpdate()` |
| UPDATE affects all tenants | Missing `WHERE`/tenant predicate or `WHERE` overwritten | Build predicates once and enforce tenant |
| Calling `where()` twice loses earlier condition | Criteria restriction was replaced | Combine via `cb.and`/a single list |
| Query runs yet Java entity holds old state | Bulk DML bypasses persistence context state | `refresh` or `clear` at the right time |
| Pending Java changes lost after `clear` | Not flushed before detaching | Define flush order; avoid arbitrary clear |
| `@PreUpdate` does not run | Bulk update bypasses per-entity callbacks | Update audit fields explicitly or use managed entities |
| `@PreRemove` does not run | Bulk delete skips remove lifecycle | Choose the right deletion type |
| `@Version` does not increment | Bulk update has no automatic optimistic versioning | Design explicit version checks/increments |
| Deleting parent causes FK violation | No automatic JPA cascade to children | Preserve FK, delete children per policy, or soft delete |
| Hibernate `@SQLDelete` not applied as expected | `CriteriaDelete` bypasses entity remove | Use an explicit soft-delete update |
| `CriteriaUpdate` root join causes syntax exception | Bulk DML has no SELECT-style JOIN | Use subqueries or filter IDs |
| Update query with multiple roots fails | Bulk DML has only one target | Call `from(targetEntity)` once for the target |
| Update with empty SET fails | No assignments specified | Validate at least one field is modified |
| Assigning wrong enum/date/number type | Incompatible path and value types | Bind matching Java/mapping types |
| No DTO `RETURNING` available | Criteria DML returns no standard result set | Use count or native `RETURNING` |
| No `DELETE ORDER BY LIMIT` | Not part of standard `CriteriaDelete` | Select IDs first then delete in batches |
| Retry keeps hitting transaction aborted | Reusing a failed transaction | Roll back then retry in a new transaction |
| Count = 0 with unclear reason | Predicate combines multiple conditions | Define policy; re-query safely if needed |
| Correct in DB but unit test fails | Using mocks instead of DB for transactions/concurrency | Write proper integration tests |
| Deletion very slow | FK checks, locks, WAL, missing indexes | Inspect query plan, batch, consider retention |
| ORM overwrites after bulk update | Stale managed entity flushed later | Flush before, clear/refresh after, manage versions |
| Bulk update checks conditions properly yet loses data | Race or insufficient isolation | Concurrency model/constraints/locking |
| Incorrect UPDATE audit | Timestamp/provider callback did not run | SET `updatedAt`/`updatedBy` or separate audit job |

## 62. Practice Exercises

### Exercise 1. Transition Order Status

Requirement: move all `NEW` orders of tenant `"shop-A"` to `CANCELLED`.

```java
CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(o.get("status"), OrderStatus.CANCELLED);

cu.where(
    cb.equal(o.get("tenantId"), "shop-A"),
    cb.equal(o.get("status"), OrderStatus.NEW)
);

int affected = em.createQuery(cu).executeUpdate();
```

**Question:** why must the initial status condition be included? Because it guards against unintentionally transitioning `PAID`/`ARCHIVED` orders and keeps the statement conditional.

### Exercise 2. Deletion with Cutoff

Requirement: delete temporary `TestEvent`s older than a specified date.

```java
CriteriaDelete<TestEvent> cd =
    cb.createCriteriaDelete(TestEvent.class);

Root<TestEvent> e = cd.from(TestEvent.class);

cd.where(
    cb.isTrue(e.<Boolean>get("temporary")),
    cb.lessThan(
        e.<LocalDateTime>get("createdAt"),
        cutoff
    ),
    cb.equal(e.get("tenantId"), tenantId)
);

int deleted = em.createQuery(cd).executeUpdate();
```

**Question:** what if there is no transaction? `executeUpdate()` may throw `TransactionRequiredException`.

### Exercise 3. Two `where` Calls

```java
cu.where(cb.equal(o.get("tenantId"), tenantId));
cu.where(cb.equal(o.get("status"), OrderStatus.NEW));
```

**What is wrong?** The second call replaces the restriction from the first. Combine both predicates in a single `where(...)` call.

### Exercise 4. Recently Loaded Entity Still Shows Old Status

After a bulk update modifies `status`, calling the getter on a managed entity still returns the previous status.

**Explanation:** Bulk operations do not automatically synchronize the persistence context. Use `refresh(entity)` when you must continue working with that exact object, or `flush() → executeUpdate() → clear()` when detaching the whole context and reloading later.

### Exercise 5. `@Version` Does Not Increment

If switching to bulk updates while still requiring optimistic locking:

**Approach:** explicitly use `WHERE version = expectedVersion` and `SET version = version + 1`, then inspect the affected count. Evaluate other write paths too.

### Exercise 6. DELETE Does Not Invoke `@PreRemove`

Business logic requires writing an audit event when each entity is deleted.

**Explanation:** `CriteriaDelete` does not trigger per-entity lifecycle callbacks. Use entity removal with appropriate listeners or design dedicated database/outbox auditing for bulk DML.

### Exercise 7. Deleting Parent with Children

An order has three `OrderLine`s. `CriteriaDelete` on `PurchaseOrder` by ID reports an FK error.

**Explanation:** The database FK blocks deletion; JPA `CascadeType.REMOVE` does not run. Either keep the order, use soft delete, or delete children per policy inside the transaction before deleting the parent.

### Exercise 8. Decrementing Stock

Requirement: if `stock >= quantity`, subtract and report success.

**Approach:** `set(stock, cb.diff(stock, quantity))` with `WHERE stock >= quantity`, ID, and tenant; check `executeUpdate() == 1` rather than selecting stock and subtracting in Java outside a transaction.

### Exercise 9. DML Needing a Customer JOIN

Requirement: update orders belonging to inactive customers.

**Approach:** Use a `WHERE` subquery `EXISTS` over `Customer`, or select IDs first; avoid relying on Criteria SELECT root JOINs in bulk DML.

### Exercise 10. Deleting with LIMIT 100

**Explanation:** `CriteriaDelete` has no portable `DELETE LIMIT`. Select 100 IDs with `ORDER BY` first, then delete with `id IN :ids` alongside protective predicates and proper transaction/batching.

## 63. Self-Check Questions

**1. Which API creates a `CriteriaUpdate`?**

```java
cb.createCriteriaUpdate(MyEntity.class)
```

**2. Which API creates a `CriteriaDelete`?**

```java
cb.createCriteriaDelete(MyEntity.class)
```

**3. How do you obtain the `Root` of a `CriteriaUpdate`?**

```java
Root<MyEntity> root = update.from(MyEntity.class);
```

**4. To run the query, do you call `getResultList()` or `executeUpdate()`?**

Use `executeUpdate()`.

**5. Does the affected count mean the transaction has committed?**

Not yet; the transaction can still roll back afterward.

**6. Does bulk update invoke `@PreUpdate`?**

Not per individual entity lifecycle.

**7. Does bulk delete run `CascadeType.REMOVE`?**

Not via JPA entity cascade; database `ON DELETE CASCADE` is a separate mechanism.

**8. Does bulk update auto-increment `@Version`?**

No. You must design version checking/incrementing if needed.

**9. Does an already-loaded entity automatically update its status when a bulk update modifies the same row?**

Not guaranteed; it may be stale in the persistence context.

**10. Can you perform a root JOIN like in SELECT?**

Do not treat that as portable bulk Criteria DML; use subqueries or IDs.

**11. How do you delete the first 100 rows?**

Select IDs via an `ORDER BY` + limited query, then bulk delete by IDs with protective conditions.

**12. What condition is mandatory in multi-tenant bulk commands?**

Authenticated authorization data and a business-valid tenant/owner restriction predicate, not just a status condition.

## 64. Summary

When you need to update or delete across sets of rows, the JPA Criteria API provides two data-modifying types:

**Bulk UPDATE:**

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o = cu.from(PurchaseOrder.class);

cu.set(o.get("status"), OrderStatus.ARCHIVED);

cu.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(o.get("status"), OrderStatus.CANCELLED)
);

int updated = em.createQuery(cu).executeUpdate();
```

**Bulk DELETE:**

```java
CriteriaDelete<TestEvent> cd =
    cb.createCriteriaDelete(TestEvent.class);

Root<TestEvent> e = cd.from(TestEvent.class);

cd.where(
    cb.equal(e.get("tenantId"), tenantId),
    cb.isTrue(e.<Boolean>get("temporary"))
);

int deleted = em.createQuery(cd).executeUpdate();
```

Key rules:

1. **`CriteriaUpdate` uses `set()` + `where()`; `CriteriaDelete` uses `where()`; both execute via `executeUpdate()`.**
2. **Bulk DML does not load and modify/delete individual managed entities**, so it does not automatically run entity callbacks, cascade removals, or optimistic locking version management.
3. **The persistence context may hold stale data** after bulk operations; consider `flush` before and `refresh/clear` after per use case.
4. **Always enforce transactions and scope-limiting `WHERE` clauses**, especially tenant/permissions and current status.
5. **Do not assume native SQL `JOIN`, `ORDER BY`, `LIMIT`, or `RETURNING` exist in standard Criteria DML**; when needed, use subqueries, batched IDs, or controlled native SQL.
6. **Database constraints remain the final safeguard**; FKs, `NOT NULL`, `UNIQUE`, `CHECK`, and locks/isolation are not disabled by the Criteria API.
7. **Verify affected counts, versions, and idempotency**, especially with concurrent writers or batch jobs.
8. **Choose managed entity operations when domain lifecycle is required**, and bulk Criteria when business rules truly suit set-based updates/deletes.

Properly understanding **`CriteriaUpdate` and `CriteriaDelete`** equips learners to build flexible, data-transfer-efficient, and clearly scoped modifying queries while avoiding critical mistakes involving **transactions, persistence contexts, optimistic locking, relationships, and data access permissions**.
