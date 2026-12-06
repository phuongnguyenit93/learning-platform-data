# Distinguishing JPA Cascade from Database `ON DELETE CASCADE`

When building a data model with parent–child relationships in JPA, we often want an operation on the parent entity to affect related records. For example, deleting a `PurchaseOrder` must deal with the `OrderLine` instances belonging to that order. At least two mechanisms are easily confused: **JPA cascade** and **database `ON DELETE CASCADE`**. Both can contribute to making child rows disappear, yet they reside at **two different layers**, have **different triggers**, and do not have the same impact on entity lifecycle, persistence context, or accompanying executed code.

In JPA, `CascadeType.REMOVE` requests **propagating entity removal** across an association declared with cascade. Conversely, `ON DELETE CASCADE` is a **foreign key constraint action**: when the database executes `DELETE` on a referenced row, it automatically deletes rows referencing that row per the foreign key constraint. Combined with `orphanRemoval = true`, there is also a third mechanism: deleting a child entity when **it is detached from the owning relationship**, even when the parent entity is not deleted at all.

For example, the following three operations are not equivalent:

```java
em.remove(order);               // Delete entity via EntityManager.
order.removeLine(line);         // Remove one child from collection/association.
em.createQuery(
    "delete from PurchaseOrder o where o.id = :id"
).setParameter("id", orderId).executeUpdate(); // JPQL bulk delete.
```

Depending on mapping and schema, database results may look similar in certain cases, yet **callbacks, cascades, dirty checking, optimistic lock checks, and managed entity states** can be very different.

**Lesson objective:** accurately distinguish `CascadeType`, `orphanRemoval`, and `ON DELETE CASCADE`; read foreign key effect directions; select solutions matching business lifecycles; and avoid bugs when using JPQL bulk delete, native SQL, caches, and entity listeners.

## 1. Looking from two layers: JPA object graph and database constraints

An ordering system has a Java model:

```text
PurchaseOrder #101
    |
    +-- OrderLine #1001
    +-- OrderLine #1002
    +-- OrderLine #1003
```

In Java, this is an **object graph**. `@OneToMany` and `@ManyToOne` associations let the application navigate between objects. The JPA provider handles the persistence context, cascades, and `persist`, `merge`, `remove` operations.

In the database, the link is a **foreign key**:

```text
purchase_orders                   order_lines
+-----------+                     +--------------+-------------+
| id (PK)   |                     | id (PK)      | order_id FK |
+-----------+                     +--------------+-------------+
| 101       | <------------------ | 1001         | 101         |
|           | <------------------ | 1002         | 101         |
|           | <------------------ | 1003         | 101         |
+-----------+                     +--------------+-------------+
```

The database layer enforces constraints such as `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, and `UNIQUE`. If a foreign key is declared with `ON DELETE CASCADE`, the database can delete `order_lines` rows referencing `purchase_orders.id` when the corresponding parent row is deleted.

### Comparison diagram of the two deletion flows

```mermaid
flowchart TB
    A["Application calls em.remove(order)"]
    B["JPA provider traverses REMOVE cascade"]
    C["Child entities are marked for removal"]
    D["Provider executes SQL DELETEs"]
    E[("Database")]
    F["Application or JPA issues parent DELETE"]
    G["Database sees foreign key ON DELETE CASCADE"]
    H["Database automatically deletes related child rows"]

    A --> B --> C --> D --> E
    F --> E --> G --> H
```

For **JPA cascade**, the decision to propagate operations originates from entity mapping metadata and the provider. For **database cascade**, the decision to delete related rows is executed by the **database engine** based on the foreign key constraint, regardless of whether SQL came from Java, a command line, another application, or an operations tool.

## 2. Core comparison table

| Criterion | JPA Cascade (`CascadeType.REMOVE`) | Database `ON DELETE CASCADE` |
|---|---|---|
| Execution layer | JPA provider / entity lifecycle | RDBMS / foreign key action |
| Where configured? | Entity association, e.g. `@OneToMany(cascade = REMOVE)` | `FOREIGN KEY ... ON DELETE CASCADE` constraint |
| What triggers it? | `EntityManager.remove` operation propagating across association | A **referenced** row is deleted via SQL |
| Applies to direct `DELETE` executed outside JPA? | No | Yes, if FK action is enforced by database |
| Does JPQL bulk `DELETE` trigger it? | Does not propagate across entity graph | Can trigger, because parent SQL DELETE triggers FK cascade |
| Runs `@PreRemove` on child entity? | Yes per lifecycle for child entities actually removed by JPA | No; DB does not invoke JPA callbacks |
| Handles JPA cascade down to grandchild entities? | Possibly, if corresponding mappings declare it | Only if DB foreign keys configure corresponding actions |
| Auto-syncs all managed entities in context? | Provider tracks entities going through lifecycle | No; managed children can become stale |
| Is `@Version` on child checked? | Can participate in entity removal per optimistic locking | No JPA-level version check for children auto-deleted by DB |
| Requires Java to load/traverse association? | Provider may have to query/traverse related entities | Database handles child rows directly without instantiating Java entities |
| Depends on transaction? | Yes, per JPA transaction | Yes, per database transaction |
| Can be rolled back? | Yes, when transaction rolls back | Yes, cascade effects belong to the database transaction |
| JPA portability | `CascadeType.REMOVE` is standard JPA | Database DDL; exact syntax/behavior varies by RDBMS |
| Primary goal | Propagating **entity operations** | Preserving **referential integrity when deleting referenced rows** |

A rule to avoid confusion:

> **JPA cascade works with entities and lifecycles; `ON DELETE CASCADE` works with foreign keys and database rows.**

Sometimes both mechanisms produce the result "children are deleted," yet their execution paths differ and they cannot fully substitute for each other.

## 3. Building the example model: orders and order lines

We use `PurchaseOrder` and `OrderLine` entities to explain the cases.

### 3.1. Parent entity

```java
package example.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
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

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Version
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Order code is required");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return List.copyOf(lines);
    }

    public void addLine(String sku, int quantity) {
        OrderLine line = new OrderLine(sku, quantity);
        line.attachTo(this);
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFrom(this);
        }
    }
}
```

Design choices:

- `mappedBy = "order"`: the `OrderLine.order` side manages the foreign key.
- `CascadeType.PERSIST`: saving an order can propagate `persist` to new lines.
- `CascadeType.REMOVE`: `em.remove(order)` can propagate `remove` to lines.
- `orphanRemoval = true`: a line removed from the collection under lifecycle semantics can be deleted even while the order still exists.
- `@Version` on order supports optimistic locking for the order entity; child version management must be considered separately.

In the example, `getLines()` returns an unmodifiable copy to prevent external code from mutating the collection directly while bypassing two-way sync helpers. Returning a copy works for small/medium sets; for millions of children, do not load/copy the entire collection.

### 3.2. Child entity

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.PreRemove;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Version
    private long version;

    protected OrderLine() {
    }

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    void attachTo(PurchaseOrder target) {
        if (target == null || order != null) {
            throw new IllegalStateException("Line cannot be attached");
        }
        order = target;
    }

    void detachFrom(PurchaseOrder expected) {
        if (order != expected) {
            throw new IllegalStateException("Wrong order");
        }
        order = null;
    }

    @PreRemove
    void beforeRemoval() {
        // Example entity lifecycle hook.
        // Do not call EntityManager or send network requests here.
    }
}
```

`@PreRemove` here illustrates the difference between JPA directly processing child deletion lifecycles and the database auto-deleting rows via foreign keys. This lesson does not assume callbacks run on every form of SQL DELETE.

### 3.3. Relationship mapping and owning side

```text
PurchaseOrder.lines
  @OneToMany(mappedBy="order", cascade=REMOVE, orphanRemoval=true)
                |
                | inverse side: Java navigation
                v
OrderLine.order
  @ManyToOne
  @JoinColumn(name="order_id")
                |
                | owning side: foreign key
                v
order_lines.order_id --> purchase_orders.id
```

**Cascade direction does not equal foreign-key direction**. In Java, we choose to propagate deletion from `PurchaseOrder` down to `OrderLine` via the annotation on `PurchaseOrder.lines`. In SQL, the foreign key resides on `order_lines` and the reference points **from child to parent**.

Never put `CascadeType.REMOVE` on `OrderLine.order` simply because `order_id` is the owning side. Doing so can cause very dangerous effects when deleting a single child.

## 4. JPA cascade: propagating entity operations

JPA defines cascade types in `jakarta.persistence.CascadeType`:

| CascadeType | Meaning |
|---|---|
| `PERSIST` | Propagates persist operation |
| `MERGE` | Propagates merge operation |
| `REMOVE` | Propagates remove operation |
| `REFRESH` | Propagates refresh operation |
| `DETACH` | Propagates detach operation |
| `ALL` | All of the above cascade operations |

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

**`CascadeType.ALL` is not a directive to "database-cascade every operation."** It simply bundles JPA's cascade options for the corresponding entity lifecycle operations. `ALL` does not mean the database automatically adds `ON DELETE CASCADE` to foreign keys; nor does it mean enabling `orphanRemoval`.

### 4.1. When calling `em.remove(parent)`

With `cascade = CascadeType.REMOVE`:

```java
em.getTransaction().begin();

PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

em.remove(order);
em.getTransaction().commit();
```

The provider applies `remove` semantics to children linked across associations with cascade `REMOVE`. Children must be processed according to entity lifecycle, including applicable callback and version rules. The provider may have to query children, mark them removed, and emit SQL DELETEs on flush/commit.

An **illustrative** SQL sequence:

```sql
SELECT id, order_code, version
FROM purchase_orders
WHERE id = ?;

SELECT id, order_id, sku, quantity, version
FROM order_lines
WHERE order_id = ?;

DELETE FROM order_lines
WHERE id = ? AND version = ?;

DELETE FROM order_lines
WHERE id = ? AND version = ?;

DELETE FROM purchase_orders
WHERE id = ? AND version = ?;
```

There is **no guarantee** every provider generates these exact SQL statements, order, or SELECT/DELETE counts. The goal is illustrating an implementation aligned with lifecycle: JPA handles child entities before deleting the parent to satisfy foreign key constraints. Some providers use batching or other relational optimizations.

### 4.2. Child callbacks

If `OrderLine` has:

```java
@PreRemove
void beforeRemoval() {
    // Logic appropriate for a lifecycle callback.
}
```

This callback belongs to `OrderLine`'s JPA lifecycle and is invoked when JPA removes the entity per specification rules. With cascade `REMOVE`, the child goes through the removal lifecycle so the corresponding callback can run.

However, callbacks have limits:

- Do not treat callbacks as domain events guaranteed to be committed; the transaction can still roll back.
- Do not emit non-rollbackable external messages directly inside `@PreRemove` assuming DB DELETE is guaranteed to succeed.
- Do not execute complex logic touching `EntityManager` or other relationships inside callbacks contrary to JPA restrictions.
- If transactional outbox/auditing is needed, design the workflow in the service or an outbox table in the same appropriate transaction.

### 4.3. Deleting a child does not mean deleting the parent

Cascade is declared **in a specific association direction**:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

This lets removing order propagate down to lines. It **does not** say:

```java
em.remove(line); // Will this also delete order?
```

Without cascade `REMOVE` declared on `OrderLine.order`, deleting a single line does not automatically delete the order because of the mapping on the parent side. In common models, **never** enable `CascadeType.REMOVE` on the `@ManyToOne` side from child to parent, because a child may be one of many children sharing the same parent.

## 5. `ON DELETE CASCADE`: foreign key action in the database

Now ignore Java annotations and look directly at the schema:

```sql
CREATE TABLE purchase_orders (
    id         BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku      VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
        ON DELETE CASCADE
);
```

This DDL illustrates common syntax; identity declarations and certain constraints must be adjusted for your specific database.

The constraint:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

means: when the database deletes a `purchase_orders` row referenced by `order_lines` rows, it deletes those corresponding referencing rows.

Example:

```sql
DELETE FROM purchase_orders WHERE id = 101;
```

The database automatically resolves:

```text
Delete purchase_orders.id = 101
       |
       v
FK fk_order_lines_order has ON DELETE CASCADE
       |
       v
Delete order_lines rows with order_id = 101
```

No `EntityManager` needs to exist for `ON DELETE CASCADE` to work. A statement from JDBC, a migration script, a database console, or another application still triggers the FK action if the database enforces this constraint.

### 5.1. Direction of `ON DELETE CASCADE`

This is a very common confusion.

```text
order_lines.order_id  --->  purchase_orders.id
  referencing column         referenced key
    (child table)            (parent table)
```

`ON DELETE CASCADE` means: **deleting the referenced row in the parent table causes the database to delete referencing rows in the child table**.

It **does not** mean:

- Deleting an `order_lines` row deletes `purchase_orders`.
- Setting `order_lines.order_id = NULL` deletes `order_lines`.
- Moving a child to another parent deletes the child.
- Removing a Java object from a `List` automatically triggers a parent SQL DELETE.

`ON DELETE CASCADE` only triggers when **the referenced row is actually deleted** per the corresponding FK action.

### 5.2. Other foreign key actions

Depending on the RDBMS, foreign keys may support:

| FK action | General meaning when deleting parent |
|---|---|
| `ON DELETE CASCADE` | Deletes referencing child rows |
| `ON DELETE RESTRICT` | Blocks deleting parent while referencing children exist |
| `ON DELETE NO ACTION` | Disallows referential integrity violation; check timing can differ from RESTRICT in DBs with deferred constraints |
| `ON DELETE SET NULL` | Sets child FK to `NULL`, if schema allows |
| `ON DELETE SET DEFAULT` | Sets FK to default value, if DB supports it and data remains valid |

Do not assume `RESTRICT` and `NO ACTION` always have identical check timing in every database; some DBMSs support deferred constraints.

If `order_lines.order_id` is `NOT NULL`, an `ON DELETE SET NULL` policy conflicts with the nullability constraint. Choose a foreign key action aligned with business rules.

### 5.3. Database cascade also operates within a transaction

`ON DELETE CASCADE` is not an "out-of-transaction deletion." If:

```sql
BEGIN;
DELETE FROM purchase_orders WHERE id = 101;
ROLLBACK;
```

then rows deleted by the cascading action are also normally rolled back as part of the same database transaction. How the database manages undo logs, MVCC, locking, and triggers depends on the engine, yet under transaction semantics, deleting the parent and related FK cascade actions belong to the same rollbackable operation.

Therefore, do not believe `ON DELETE CASCADE` makes children disappear permanently even if the parent-deleting transaction rolls back.

## 6. `@JoinColumn` does not automatically add `ON DELETE CASCADE`

Consider:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
```

The `@JoinColumn` annotation only describes the **join/foreign key column** and related metadata. It does not mean the database constraint uses `ON DELETE CASCADE`.

Similarly:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

only declares JPA cascade. If the actual schema is:

```sql
FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
```

then **do not infer** the database has ON DELETE CASCADE. When running:

```sql
DELETE FROM purchase_orders WHERE id = 101;
```

the DB can reject it if referencing child rows remain, even though the Java mapping has `CascadeType.REMOVE`, because that direct SQL statement does not go through the JPA lifecycle.

### 6.1. Jakarta Persistence `@ForeignKey`

JPA can specify constraint name metadata via:

```java
@JoinColumn(
    name = "order_id",
    foreignKey = @ForeignKey(name = "fk_order_lines_order")
)
private PurchaseOrder order;
```

`@ForeignKey` describes the foreign-key constraint during schema generation, such as name and constraint mode. **It is not a portable annotation for declaring an `ON DELETE CASCADE` action.**

To use DB cascade, ensure the actual DDL declares the appropriate action, usually via **managed schema migrations**.

### 6.2. Hibernate-specific annotation: `@OnDelete`

Hibernate provides an annotation:

```java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
@OnDelete(action = OnDeleteAction.CASCADE)
private PurchaseOrder order;
```

This Hibernate-specific annotation can specify the foreign key action in schemas generated/managed by Hibernate, depending on mapping and version. It **differs** from JPA's `CascadeType.REMOVE`:

- `@OnDelete` targets **database-level delete action**.
- `CascadeType.REMOVE` targets **JPA entity lifecycle**.
- When using independent migrations, you still must verify DDL in the real database; annotations do not automatically alter every existing constraint.
- `@OnDelete` is not portable Jakarta Persistence, and optimization/caching behavior depends on Hibernate version/configuration.

Do not add `@OnDelete` merely to "run faster" without confirming lifecycle, audit, and cache policies.

## 7. `orphanRemoval`: a third mechanism often conflated

Two annotations look like they both delete children:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Yet they have **different triggers**.

### 7.1. `CascadeType.REMOVE`: delete parent, propagate remove to children

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
```

Here, the application **deletes order**. Cascade REMOVE applies to related lines per the mapping.

### 7.2. `orphanRemoval = true`: detach one child while parent stays alive

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
OrderLine line = order.getLines().get(0);

order.removeLine(line);
// order still exists; one line is removed from the relationship.
```

If `OrderLine` is genuinely a dependent object and has been orphaned under JPA semantics, the provider processes removing the line at synchronization time. `PurchaseOrder` does not need to be deleted.

### 7.3. `ON DELETE CASCADE` does not handle this child removal

Suppose the database has:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

If the application only calls:

```java
order.removeLine(line);
```

the parent row **is not deleted**. Therefore ON DELETE CASCADE **does not trigger** merely because a Java relationship was detached.

If `orphanRemoval = false` and the foreign key is `NOT NULL`, setting `line.order = null` and flushing can violate the constraint. To delete the line, call `em.remove(line)` or use intentional orphan removal.

### 7.4. Three-mechanism table

| Business need | `CascadeType.REMOVE` | `orphanRemoval=true` | `ON DELETE CASCADE` |
|---|---|---|---|
| Delete parent via `em.remove(parent)` | Propagates remove to child entities | Has semantics to delete children in dependent lifecycle, if mapping fits | DB auto-deletes referencing rows if FK action present |
| Remove one child from collection while parent remains | Not triggered by REMOVE alone | **Yes** in appropriate relationships | **No** |
| Delete parent via native SQL | No | No | **Yes** |
| Delete parent via JPQL bulk DELETE | Does not traverse entity graph | Not per-entity collection removal | **Yes**, if DB FK action present |
| Want `@PreRemove` callback on child | Yes per JPA child lifecycle | Yes per child removal lifecycle | No |
| Want DB to clean up children without ORM | Not guaranteed | Not guaranteed | **Yes** |

`orphanRemoval` fits when **children have no independent lifecycle outside the parent**. JPA permits it on `@OneToOne` and `@OneToMany`; never use `orphanRemoval` on `@ManyToMany` because records on the other side may be shared by multiple owners.

### 7.5. Do not use orphan removal as a "transfer owner" API

Suppose we remove `OrderLine` from order A and add it to order B:

```java
orderA.removeLine(line);
orderB.addExistingLine(line); // Assuming helper exists.
```

With `orphanRemoval=true`, the line may already be considered an orphan to delete. The specification does not require portable semantics for transferring an orphaned entity to another parent as a safe reuse operation. If business rules truly allow children to switch owners, consider avoiding orphan removal or designing a transfer operation with clear boundaries, controlling the owning side and constraints.

## 8. Three scenarios for deleting the same parent

Suppose an order has 10 lines, all with foreign keys pointing to `purchase_orders.id`.

### Scenario A — JPA cascade only, no DB cascade

Mapping:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

Database:

```sql
CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
-- No ON DELETE CASCADE.
```

Calling:

```java
em.remove(order);
```

JPA processes child entities then parent per lifecycle. If the mapping is right and no other unhandled constraints remain, the transaction can commit successfully.

However, if a tool runs:

```sql
DELETE FROM purchase_orders WHERE id = 101;
```

the database usually rejects it because referencing lines remain, since that tool **does not run JPA cascade mappings**.

### Scenario B — DB cascade only, no JPA REMOVE cascade

Mapping:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

Database:

```sql
CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

Calling:

```java
em.remove(order);
```

The provider may execute `DELETE` on parent without passing through per-child removal lifecycles. The database sees the parent deleted and automatically deletes child rows. The storage result may look like Scenario A, **yet child `@PreRemove` does not automatically run** for rows deleted by database cascade; managed child instances already in the context can become stale.

If deleting parent via direct SQL, DB cascade still works.

### Scenario C — Both JPA REMOVE cascade and DB cascade

Mapping:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

Database:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

Calling:

```java
em.remove(order);
```

The provider may still run lifecycle removal and DELETE each child entity individually, then delete the parent. When the parent is deleted, DB cascade may have no remaining child rows to delete.

**Do not assume adding `ON DELETE CASCADE` makes the provider automatically skip all child remove operations.** Optimizations depend on provider and mapping. If Hibernate uses `@OnDelete` or specific settings, SQL, caching, and lifecycle coordination can differ; verify in your project environment.

A system may intentionally keep both in order to:

- Have lifecycle semantics when deleting via JPA.
- Have DB referential integrity when deleting via native SQL/migrations.

Yet you must also weigh SQL overhead, double handling, caching, and whether events/audits remain consistent across deletion paths.

## 9. What happens to `@PreRemove` and entity listeners?

Suppose the child has:

```java
@Entity
@EntityListeners(OrderLineListener.class)
public class OrderLine {
    @Id
    private Long id;
    // ...
}
```

Listener:

```java
public class OrderLineListener {
    @PreRemove
    public void beforeRemove(OrderLine line) {
        // Example: only update/log appropriate internal state.
    }
}
```

When JPA handles `em.remove(line)` or cascades remove to line, entity lifecycle callbacks can execute per JPA rules. When the database deletes rows automatically because of:

```sql
DELETE FROM purchase_orders WHERE id = 101;
```

the database **does not know about or invoke** Java's `OrderLineListener`.

### Do not use lifecycle callbacks as the sole audit mechanism if DB cascade is allowed

If the application expects every order line deletion to record an audit entry:

```text
@PreRemove(OrderLine)
  -> Write audit record in Java
```

yet operations allow deleting the parent via SQL and letting DB cascade remove children, those deletions **bypass JPA callbacks**. Audit trails can miss entries.

Design choices depend on requirements:

1. **Service-layer auditing:** all deletions pass through one consistent use case, saving audit/outbox records inside the transaction.
2. **Database-layer auditing:** triggers/temporal tables/CDC can capture FK-cascade deletions as well; trigger behavior and capture capability must be tested on the actual RDBMS.
3. **Explicit dual mechanism:** application events serve domain workflows and database auditing serves data history, avoiding assuming they are identical.

Do not send emails, HTTP requests, or broker messages **directly inside `@PreRemove` assuming the DB transaction is guaranteed to commit**. If the transaction rolls back, external side effects cannot roll back with it. An outbox pattern or post-commit transaction event is better suited for reliability.

## 10. Are `@Version` and optimistic locking affected?

Suppose `OrderLine` has:

```java
@Version
private long version;
```

When JPA removes a managed child entity per lifecycle, the provider can use version to detect concurrent updates under optimistic locking. Illustrative SQL:

```sql
DELETE FROM order_lines
WHERE id = ? AND version = ?;
```

If the version has changed, the provider can throw `OptimisticLockException` per JPA rules.

Conversely, when the database executes `ON DELETE CASCADE`, it deletes child rows per the foreign key action and **does not call JPA to check each child entity's `@Version`**. The database still has its own locking/concurrency control, yet it is not the same JPA-layer optimistic locking mechanism.

| Scenario | Child `@Version` in JPA |
|---|---|
| `em.remove(child)` | Can be checked by provider during lifecycle remove |
| `em.remove(parent)` + JPA cascade REMOVE | Can be checked when child is removed via JPA |
| `DELETE parent` with FK `ON DELETE CASCADE` | Does not automatically apply JPA version check per child |
| JPQL bulk `delete from Child ...` | Does not apply standard per-managed-entity optimistic locking |

If you must enforce an invariant like "cannot delete an order while a line is being processed by another transaction," relying solely on ON DELETE CASCADE is insufficient. You may need status checks, aggregate root versioning, database locking, or a `DELETING` status workflow before deletion.

## 11. Persistence context and the risk of stale child entities

A key issue with DB cascade: **the database has deleted the row, yet the Java persistence context does not necessarily know each child row disappeared**.

Example:

```java
em.getTransaction().begin();

OrderLine line = em.find(OrderLine.class, lineId);
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

em.remove(order); // No JPA REMOVE cascade on lines.
// Database has ON DELETE CASCADE for order_lines.order_id.
em.flush();

// Java line in context may still hold old state,
// even though its row was deleted by database cascade.

em.getTransaction().commit();
```

From the database's perspective, the `order_lines` row may already be deleted. From JPA's identity map perspective, `line` was loaded earlier and **was not subjected to lifecycle removal by the provider** via JPA cascade.

Possible consequences:

- `line.getSku()` still returns stale data from the Java object.
- `em.find(OrderLine.class, lineId)` in the same context can return the already cached managed instance without re-querying the database.
- Continuing to edit `line` can cause stale-state/optimistic-lock errors on the next flush or other provider-specific behavior.
- If second-level cache is enabled, affected cache entries may need appropriate invalidation.

### 11.1. `clear()` after database-side bulk/cascade

An intentional workflow when the application executes native parent deletion:

```java
em.getTransaction().begin();

em.flush(); // Sync any needed pending changes before bulk SQL.

em.createNativeQuery(
    "DELETE FROM purchase_orders WHERE id = :orderId"
).setParameter("orderId", orderId)
 .executeUpdate();

em.clear(); // Detach all managed entities in current context.

em.getTransaction().commit();
```

This snippet assumes database FK `ON DELETE CASCADE` is properly deployed and no other constraint blocks the delete.

**`em.clear()` does not clear the application-wide second-level cache and does not commit.** It detaches every entity in the first-level persistence context. If you hold other managed objects with unflushed pending changes, understand the impact before clearing; hence native/bulk operations are often easier to manage inside a dedicated transaction/context.

### 11.2. `refresh(child)` is not a general solution after row deletion

Do not assume calling `em.refresh(line)` transitions a managed entity cleanly into a valid removed state when its row no longer exists. Refreshing a deleted row can throw exceptions depending on provider and lifecycle. When you know DB cascade deleted an entire child branch, usually **stop using those Java references** and re-read in a fresh context.

### 11.3. Second-level cache and query cache

The database cannot automatically emit a JPA lifecycle event to invalidate entries in Hibernate/EclipseLink caches when SQL runs outside the ORM. Provider-specific features may have eviction/tracking mechanisms for certain deletes, yet do not assume **every native SQL statement and every trigger/FK cascade** always keeps the second-level cache consistent.

If the system uses L2 cache:

- Identify which entity/collection regions may be affected.
- Consider cache eviction after native SQL or design deletion through the ORM when cache coherence is required.
- Verify cache behavior on your actual provider/version.
- When multiple applications access one database, design an appropriate cache invalidation/sharing strategy.

## 12. JPQL bulk DELETE: a major boundary between the two cascade types

JPQL supports bulk delete:

```java
int affected = em.createQuery(
        "delete from PurchaseOrder o " +
        "where o.id = :orderId"
    )
    .setParameter("orderId", orderId)
    .executeUpdate();
```

**Bulk JPQL `DELETE` does not share the same semantics as `em.remove(order)` per entity.** It does not traverse the entity graph to run cascading REMOVE, orphan removal, or callbacks on individual child entities in the normal way.

### 12.1. When the database LACKS ON DELETE CASCADE

If the order still has child rows with a foreign key blocking parent deletion, bulk delete can fail:

```text
JPQL bulk DELETE PurchaseOrder
    |
    v
SQL DELETE purchase_orders
    |
    v
DB sees order_lines referencing parent
    |
    v
Foreign key violation
```

Having on the entity mapping:

```java
@OneToMany(cascade = CascadeType.REMOVE)
```

**cannot save this bulk delete**, because bulk queries do not go through per-entity lifecycle cascades.

### 12.2. When the database HAS ON DELETE CASCADE

```text
JPQL bulk DELETE PurchaseOrder
    |
    v
SQL DELETE purchase_orders
    |
    v
DB FK ON DELETE CASCADE
    |
    v
DB deletes related order_lines
```

This is a case where DB cascade is helpful: it preserves integrity even for bulk operations bypassing the ORM graph.

Still remember:

- `OrderLine`'s `@PreRemove` does not run for rows deleted by database cascade.
- Persistence context and caches may not auto-synchronize.
- Child JPA optimistic locking does not run automatically.
- SQL may delete more rows than the `affected` value returned by the bulk query. `executeUpdate()` typically reflects the parent/target entity rows affected by the bulk DML, not necessarily every child row implicitly deleted by FK cascade.

### 12.3. Does bulk DELETE of children need DB cascade?

If calling:

```java
em.createQuery(
    "delete from OrderLine l where l.order.id = :orderId"
).setParameter("orderId", orderId)
 .executeUpdate();
```

the application deletes **child rows directly**. The FK `order_lines.order_id -> purchase_orders.id ON DELETE CASCADE` does not delete the parent, because parent is the referenced table. Afterward, the order can be deleted by another bulk operation if no other dependent tables remain.

## 13. Native SQL, JDBC, ETL, and operations from other systems

A real system does not consist solely of JPA. The database may be accessed by:

- A Java application using JDBC.
- Migration or database administration tools.
- ETL / data import jobs.
- Another microservice using a different ORM.
- Batch jobs running direct SQL.

In those cases, annotations like `CascadeType.REMOVE` exist only inside the **specific JPA application** and do not govern SQL statements running outside the provider's path.

If the schema uses `ON DELETE CASCADE`, the database applies it **uniformly across every DELETE source** going through that same constraint. This is a major advantage of DB-level cascade for enforcing referential integrity.

However, there are downsides too:

- A "simple-looking" parent DELETE can wipe out multiple layers of data.
- An ops tool unaware of the schema can trigger unintended chain deletions.
- Application-side side effects do not execute.
- With multiple services, deleting in one database does not delete data in external systems outside that database.

Therefore, `ON DELETE CASCADE` is a **powerful schema-level rule** and must be reviewed as part of the data deletion policy, not as a harmless performance tweak.

## 14. Many-to-one relationships: why not cascade REMOVE upward to parent?

Suppose each `OrderLine` belongs to a `PurchaseOrder`:

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

If you add:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private PurchaseOrder order;
```

then `em.remove(line)` can propagate `remove` to `PurchaseOrder`. The order may still have many other lines. This action is usually **wrong for the business lifecycle**, causing a single line deletion to delete the whole order.

This is not an equivalent "reverse" of `ON DELETE CASCADE`. DB cascade on child → parent FK means **deleting parent deletes child**, not deleting child deletes parent. `CascadeType.REMOVE` placed on `@ManyToOne` instead propagates `remove` from child **to parent** along the Java association.

**Distinguish the two effect directions:**

```text
JPA cascade placed on property of object receiving remove:
  Order.remove() --cascade REMOVE--> OrderLine.remove()

DB ON DELETE CASCADE placed on FK residing on child table:
  DELETE purchase_orders --> DB DELETE order_lines

Usually wrong:
  OrderLine.remove() --cascade REMOVE on ManyToOne--> Order.remove()
```

To model lifecycles properly, usually declare cascades from the **aggregate root** down to dependent entities, not from a child up to an object shared by many children.

## 15. `@ManyToMany`: deleting link rows differs from deleting opposite-side entities

Suppose `User` and `Group` have a many-to-many relationship:

```text
users
  id PK

groups
  id PK

user_groups
  user_id  FK -> users.id
  group_id FK -> groups.id
  PRIMARY KEY(user_id, group_id)
```

`Group` can be shared by many users. If we do:

```java
@ManyToMany(cascade = CascadeType.REMOVE)
private Set<Group> groups;
```

deleting one user can propagate `remove` to shared `Group`s, causing system-wide data deletion or foreign key violations.

**Generally do not use `CascadeType.REMOVE` or `ALL` on `@ManyToMany` between entities with independent lifecycles.**

### 15.1. Database cascade on join tables

A common schema:

```sql
CREATE TABLE user_groups (
    user_id BIGINT NOT NULL,
    group_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, group_id),
    CONSTRAINT fk_user_groups_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_user_groups_group
        FOREIGN KEY (group_id) REFERENCES groups(id)
        ON DELETE CASCADE
);
```

When deleting a user, the database deletes related **`user_groups` rows**. **It does not delete `groups` rows**, because `groups` is not a child table referencing user through this foreign key.

When deleting a group, the database can delete the group's join rows without deleting users.

### 15.2. Comparing removing a member vs. deleting a group

```java
user.getGroups().remove(group);
```

If operated properly on the owning association, JPA can delete a `user_groups` row. Yet that is not equivalent to `em.remove(group)`.

If business rules need membership metadata such as `joinedAt`, `role`, `status`, or history retention, use a dedicated `Membership` entity with clearly designed foreign keys and lifecycle, rather than attempting to cascade REMOVE to group.

## 16. `@OneToOne` and `@MapsId` shared primary keys

A fully dependent one-to-one relationship also frequently raises cascade questions.

Schema:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL
);

CREATE TABLE account_profiles (
    account_id BIGINT PRIMARY KEY,
    display_name VARCHAR(200),
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
        ON DELETE CASCADE
);
```

`account_profiles.account_id` is both the profile's PK and an FK to account.

Mapping:

```java
// Account
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private AccountProfile profile;

// AccountProfile
@Id
private Long id;

@OneToOne(optional = false)
@MapsId
@JoinColumn(name = "account_id")
private Account account;
```

In this model:

- `@MapsId` expresses shared primary key, **not** delete cascade.
- JPA cascade `REMOVE` from `Account.profile` puts profile through entity lifecycle when deleting account via `em.remove`.
- `orphanRemoval` allows deleting profile when detached from account while keeping account.
- `ON DELETE CASCADE` lets the database automatically delete the profile row when the account row is deleted via SQL, even outside JPA.

This is a case where using both JPA lifecycle cascade and DB referential action can be considered, provided callbacks/caching/performance and all deletion paths are clearly defined.

## 17. Performance: deleting many entities with JPA vs. deleting via FK

Suppose an order has **200,000 lines**.

### 17.1. JPA cascade REMOVE

When calling:

```java
em.remove(order);
```

the provider must honor the entity lifecycle of related children. It may need to query or manage state for many children, run callbacks and optimistic locking, and generate many SQL DELETEs. JDBC batching can reduce round-trips, yet does not turn every case into a single DELETE statement.

Potential costs:

- Instantiating many entity instances in the persistence context.
- Querying associations to discover entities needing cascade.
- Dirty checking/action queues and entity listeners.
- Per-row SQL DELETEs, possibly batched.
- Many rows/constraints/indexes touched.
- Transaction logs and database locks.

A child set with millions of rows should usually not be handled as one giant object graph merely for the convenience of `CascadeType.ALL`.

### 17.2. Database ON DELETE CASCADE

When the parent is deleted:

```sql
DELETE FROM purchase_orders WHERE id = 101;
```

the database handles child rows with FK cascade directly, without materializing 200,000 `OrderLine` instances in Java. This **can significantly reduce memory and ORM round-trip overhead**.

However, do not view DB cascade as "free":

- The database still must locate, lock, and delete child rows.
- Indexes and transaction logs must be updated.
- It can acquire many locks, causing contention or deadlocks.
- If child data has multiple FK/trigger levels, cascading deletion cost can be huge.
- A single parent DELETE can run long and hurt system latency.
- Concurrency, partitioning, timeouts, and replication lag still need consideration.

### 17.3. Cost comparison

| Aspect | JPA cascade REMOVE | DB ON DELETE CASCADE |
|---|---|---|
| Java heap for child entities | May spike if provider must manage many children | Usually avoids creating Java child instances |
| Application–DB round trips | Potentially many; batching helps reduce | One parent SQL DELETE from app; DB cascades internally |
| Lifecycle callbacks | Yes | No for children deleted by DB cascade |
| Child JPA version checks | Possibly yes | Not automatic |
| Database logs/locks | Still incurred | Still incurred |
| Handling huge graphs | Requires evaluating memory/batching | Usually lower ORM overhead, though DB work can still be heavy |
| Applies when running SQL from multiple apps | Only through JPA lifecycle | Yes |

If the main requirement is **purely deleting dependent data per FK**, DB cascade has advantages. If each child must go through **business methods, callbacks, validation, or events**, JPA cascade or a dedicated batch workflow may fit better.

## 18. Batch deletion when avoiding a giant transaction

`ON DELETE CASCADE` typically deletes all referencing rows inside the same database transaction. When a parent has several million children, a single parent DELETE can hold too many locks and generate massive logs.

An alternative workflow:

1. Mark parent `DELETING` to block adding new children.
2. Select a batch of child IDs using an index.
3. Delete the batch in a short transaction.
4. Repeat until no children remain.
5. Delete the parent.

Example JPQL selecting IDs:

```java
List<Long> ids = em.createQuery(
        "select l.id from OrderLine l " +
        "where l.order.id = :orderId " +
        "order by l.id",
        Long.class
    )
    .setParameter("orderId", orderId)
    .setMaxResults(500)
    .getResultList();
```

Then bulk delete by IDs:

```java
int removed = em.createQuery(
        "delete from OrderLine l where l.id in :ids"
    )
    .setParameter("ids", ids)
    .executeUpdate();
```

Each batch should run in an appropriate transaction; if short transactions are wanted, **do not wrap the entire loop in one giant transaction**. Bulk delete bypasses entity callbacks/cascades and can leave the context stale, so this workflow fits when business rules allow.

During multi-transaction deletion, the parent temporarily exists with only part of its children: the application must accept and model this intermediate state. If "delete all or nothing" atomicity is mandatory, choose another strategy and potentially accept larger transactions.

### Race condition when new children arrive

If another worker can still insert `OrderLine` rows during cleanup, the batch process might never finish or the final parent delete could hit an FK violation. Block child additions via business state/locking or appropriate transaction/constraint design.

`ON DELETE CASCADE` helps the database maintain integrity when deleting a parent, yet does not replace the business domain's policy on "can lines be added to an order being deleted?".

## 19. DDL migration: changing constraints must happen in the database

If the existing database has:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id);
```

adding `cascade = CascadeType.REMOVE` in Java **does not alter this constraint**. To enable DB cascade, a schema migration usually needs to **drop the old foreign key and recreate it with `ON DELETE CASCADE`** per database syntax.

PostgreSQL example:

```sql
ALTER TABLE order_lines
DROP CONSTRAINT fk_order_lines_order;

ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
```

Before applying a production migration:

- Confirm the exact existing constraint name.
- Check for orphaned/FK-violating data.
- Verify no workflow depends on the database **blocking parent deletion** when children exist.
- Evaluate locking/migration downtime and impact on running application versions.
- Check historical data, auditing, and retention policies.
- Plan schema rollback if needed, not just data-delete transaction rollback.

With schemas managed by Flyway, Liquibase, or an equivalent migration tool, treat migrations as the source of truth instead of expecting the ORM's schema auto-update mode to always alter FK actions safely. Provider schema generation also does not automatically update every existing constraint when annotations change.

## 20. Why can `ON DELETE CASCADE` be the wrong business choice?

Some data must not be chain-deleted even though it references a parent.

### 20.1. Orders and issued invoices

An `Invoice` may relate to a `PurchaseOrder` yet have to be retained for years due to accounting or legal rules. If the `invoices.order_id` FK uses `ON DELETE CASCADE`, deleting the order could erase required financial documents.

Reasonable options may include:

- Disallowing deletion of orders with issued invoices (`RESTRICT` FK or business rule).
- Using business-layer soft delete/archival.
- Keeping invoices independent with snapshots of preserved information.
- Enforcing retention per approved policies.

**Foreign keys express links; not every link means "child dies with parent."**

### 20.2. Products and historical OrderLines

If `OrderLine` references `Product`, deleting a product from the catalog should not necessarily be allowed to delete historical order lines. This is usually a **reference** relationship, not lifecycle ownership.

Dangerous error:

```sql
FOREIGN KEY (product_id)
REFERENCES products(id)
ON DELETE CASCADE
```

If business rules require keeping history, use `RESTRICT`, soft-delete products, or snapshot product details on the line; never allow database cascade to erase history just because a catalog item was deleted.

### 20.3. Users and audit data

When a user is deleted per account policies, audit logs may still need to be kept, anonymized, or stripped of identifying fields. `ON DELETE CASCADE` across every table referencing user can wipe audit data contrary to requirements. Design retention and privacy policies explicitly, instead of picking DB cascade just to "avoid dealing with FKs."

## 21. Soft delete does not trigger `ON DELETE CASCADE`

Some systems mark rows instead of physically deleting them:

```sql
UPDATE purchase_orders
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 101;
```

Or:

```java
order.markDeleted();
```

That is an **UPDATE**, not a SQL DELETE. A foreign key with `ON DELETE CASCADE` **does not trigger** to delete `order_lines` merely because `deleted_at` was set.

Similarly, if using a provider-specific soft-delete mechanism that turns `em.remove(order)` into a SQL UPDATE instead of DELETE, inspect the actual semantics of cascade, filtering, entity listeners, and DB FK actions. You cannot assume child rows are deleted by DB cascade when the parent is only marked deleted.

For soft-deleting aggregates, you may need to:

- Store deleted status separately on parent and/or children.
- Configure filters so queries hide soft-deleted data.
- Have a cleanup workflow for physical rows after retention expires.
- Guard SQL queries outside the ORM from accidentally reading soft-deleted data.

## 22. When can JPA cascade be combined with DB cascade?

Using both **is not automatically wrong**. The key is knowing which need each mechanism serves.

A design may require:

1. When deleting an aggregate via JPA services, child entity lifecycles must run.
2. When running SQL maintenance outside JPA, the database must enforce foreign-key integrity.
3. Child data has no independent lifecycle and may be deleted with the parent.

Then:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

and:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

can coexist.

However, evaluate:

- Will the provider still run per-child DELETEs/SELECTs?
- Will callbacks run on the `em.remove` path yet not on native/bulk paths?
- Is cache eviction handled for native SQL?
- Are domain events/audits consistent across deletion paths?
- Can constraint conflicts arise from grandchild tables or SQL ordering?
- Are all children truly data allowed to vanish when the parent is gone?

**Do not enable both "just to be safe" without understanding semantic differences.** They are two distinct mechanisms, not two equivalent switches.

## 23. Multi-level foreign keys and deletion chains

Suppose:

```text
PurchaseOrder
   |
   +-- OrderLine
           |
           +-- LineAdjustment
```

In JPA:

```java
// PurchaseOrder
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;

// OrderLine
@OneToMany(mappedBy = "line", cascade = CascadeType.REMOVE)
private List<LineAdjustment> adjustments;
```

`em.remove(order)` can propagate remove from order to lines, and then to adjustments across the **two declared cascade relationships**.

In the database:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE

FOREIGN KEY (line_id)
REFERENCES order_lines(id)
ON DELETE CASCADE
```

Deleting a parent row can trigger deleting lines and adjustments across **two FK cascade levels**.

Yet having ON DELETE CASCADE on just one FK level does not ensure the whole tree is deleted if rows deeper down still reference a child and block deletion. Examine the **entire dependency graph** and per-table policies.

### 23.1. Cyclic references

If two tables cross-reference each other or have complex self-referencing relationships, cascade deletion can run into database limits, constraint cycles, or specialized execution behavior. Avoid sprinkling annotations/DDL everywhere without reviewing relationship rules and deletion cases.

### 23.2. Cascade does not automatically cross database boundaries

`ON DELETE CASCADE` only affects related rows inside the database per FK constraints. It does not delete files in object storage, records in another database, search index documents, or data in another microservice. If business logic requires multi-system cleanup, use appropriate workflows/events/outbox/sagas.

## 24. Transactions, locking, and atomicity

### 24.1. JPA cascade REMOVE

A transaction can do:

```java
em.getTransaction().begin();
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
em.getTransaction().commit();
```

The provider schedules/emits appropriate SQL, then the transaction manager commits. On error or rollback, DELETEs already sent in the transaction also roll back per database semantics.

### 24.2. Database cascade

A transaction can do:

```sql
BEGIN;
DELETE FROM purchase_orders WHERE id = 101;
ROLLBACK;
```

The database deletes child rows per FK action in the same transaction; rollback cancels the effect. **The transaction does not auto-commit merely because the FK action completed.**

### 24.3. Concurrency issues

If one transaction is deleting an order while another tries inserting an order line referencing that order, the database must resolve it via locks/FK checks and isolation per engine rules. The insert may block, fail, or behave differently depending on transaction scheduling.

Thus DB cascade protects referential integrity, yet does not automatically protect all **business invariants** like "shipped orders cannot be deleted." Business rules still must be enforced in services/database logic.

### 24.4. When is success verified?

Some constraints may be checked at statement execution or at commit (if the DBMS supports deferred constraints). `em.flush()` succeeding does not necessarily guarantee `commit()` will succeed. Do not trigger external side effects before transaction confirmation or without using a transactional outbox.

## 25. Counting deleted rows: do not guess from `executeUpdate()`

Example:

```java
int count = em.createQuery(
    "delete from PurchaseOrder o where o.status = :status"
).setParameter("status", OrderStatus.CANCELLED)
 .executeUpdate();
```

Suppose the query deletes 20 parents and database cascade removes 5,000 child rows as well. The `count` value from JPQL bulk DML reflects the bulk operation's target entities/rows per API, **not a total sum across every table deleted by FK cascade**.

If auditing/reporting deleted child counts is needed:

- Query/count matching criteria beforehand inside a transaction with an appropriate concurrency policy.
- Use database auditing/triggers/CDC or create batch cleanup records.
- Avoid relying on `executeUpdate()` as the exact count for the entire delete graph.

Likewise, the application may send just one JDBC statement while the actual database row count deleted is huge.

## 26. Diagnosing behavior with SQL logging and schema inspection

When unsure which mechanism is deleting children, separate the sources:

1. **Read JPA mappings:** which associations have `cascade=REMOVE` or `ALL`? Is `orphanRemoval=true` set?
2. **Read schema:** which foreign keys actually have `ON DELETE CASCADE`? What is the child column?
3. **Identify deletion API:** `em.remove`, `orphanRemoval`, JPQL bulk, native SQL, or external tool?
4. **Observe SQL from application:** does the provider emit child DELETEs or only parent DELETE?
5. **Inspect database:** were child rows deleted, and which FK/trigger action was responsible?
6. **Check callbacks/caches:** was child `@PreRemove` expected; is managed state synchronized?

Note: with DB cascade, JPA/JDBC SQL logging **may only show the parent DELETE**; child DELETEs executed internally by the database do not necessarily appear as separate statements sent by the application. To observe details, use appropriate database logging/monitoring tools.

### Two experiments to tell them apart

**Experiment A — Call `em.remove(parent)`**

```java
em.getTransaction().begin();
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
em.getTransaction().commit();
```

Observe child callbacks and provider-emitted SQL. With JPA cascade REMOVE, the provider handles child lifecycles.

**Experiment B — Call native parent DELETE**

```java
em.getTransaction().begin();
em.createNativeQuery(
    "DELETE FROM purchase_orders WHERE id = :id"
).setParameter("id", orderId)
 .executeUpdate();
em.clear();
em.getTransaction().commit();
```

If child rows are deleted, it is due to a DB constraint/trigger or related SQL mechanism, **not JPA cascade REMOVE across the object graph**.

Run both experiments on dedicated test data with proper transactions/rollbacks. Never test carelessly on real data because `ON DELETE CASCADE` can chain-delete across multiple tables.

## 27. Common bugs and remedies

| Symptom | Possible cause | Remedy |
|---|---|---|
| Deleting parent via native SQL hits FK violation | DB lacks ON DELETE CASCADE and children remain | Clean up children via workflow or design appropriate FK actions |
| `em.remove(parent)` deletes children, yet bulk delete fails | Only JPA cascade REMOVE exists | Do not equate entity remove with bulk DML |
| Deleting parent via SQL succeeds, yet child `@PreRemove` does not run | DB cascade does not invoke JPA callbacks | Design alternative audit/service/trigger mechanisms |
| Deleting one child removes parent too | `CascadeType.REMOVE` placed on `@ManyToOne` child → parent | Remove dangerous upward cascade; evaluate real lifecycle |
| Deleting user deletes shared group | `CascadeType.REMOVE` on `@ManyToMany` | Remove join row, not Group |
| Removing line from collection leaves row intact | Missing orphanRemoval/proper remove, or only mutated inverse side | Sync relationship, decide orphanRemoval explicitly |
| Removing line from collection hits `NOT NULL` violation | Provider tries setting FK null while child remains | Use orphanRemoval/remove or change business model/schema |
| Managed child still readable after DB cascade | Stale persistence context | Clear/re-read in fresh context; stop using stale objects |
| Cache returns already deleted child | Cache not invalidated by native/DB action | Check provider cache eviction/invalidation |
| Deleting parent is very slow despite ON DELETE CASCADE | Many children, indexes/locks/logs/triggers | Measure DB workload; use batch cleanup/partitioning if suitable |
| JPA cascade emits many SQL DELETEs | Provider runs per-entity lifecycle | Use batching or DB cascade/workflow if callbacks are unnecessary |
| `CascadeType.ALL` does not create DB FK cascade | ALL is only JPA lifecycle cascade | Schema migration adding ON DELETE CASCADE when needed |
| `@OnDelete` works in Hibernate but not another provider | Hibernate-specific annotation | Use migration DDL for portable schema solutions |
| Soft-deleting parent leaves children untouched | DB ON DELETE only triggers on SQL DELETE | Design separate soft-delete propagation |
| DELETE statement wipes more data than expected | Multi-level `ON DELETE CASCADE` FK chain | Review dependency graph and retention policies |
| Audit only counts parent, misses children | Relied on bulk DELETE affected row count | Record audits at the right layer and measurement point |

### 27.1. Wrong: equating `CascadeType.ALL` with `ON DELETE CASCADE`

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;
```

This mapping **does not guarantee** DDL generates:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

Verify schema and migrations separately.

### 27.2. Wrong: thinking database cascade deletes an orphan

```java
order.removeLine(line);
```

The parent still exists; FK actions are not triggered by removing from a Java collection. To delete orphans in JPA, use `orphanRemoval=true` where appropriate or remove the child directly.

### 27.3. Wrong: mistaking bulk SQL for JPA lifecycle

```java
em.createQuery("delete from PurchaseOrder").executeUpdate();
```

This is bulk DML. It does not invoke per-child `@PreRemove` or JPA `CascadeType.REMOVE` even if entity mappings have those annotations. If the database lacks ON DELETE CASCADE, the statement can also hit an FK violation.

### 27.4. Wrong: enabling ON DELETE CASCADE on every foreign key

If the child is `Invoice`, `AuditLog`, or an `OrderLine` referencing `Product`, deleting the parent may need to be **blocked** or preserve history. DB cascade is a **business decision about which data may be lost**, not a default setting.

### 27.5. Wrong: continuing to use managed child after native parent DELETE

```java
OrderLine line = em.find(OrderLine.class, lineId);
em.createNativeQuery("DELETE FROM purchase_orders WHERE id = :id")
  .setParameter("id", orderId).executeUpdate();

line.changeQuantity(10); // Row may have already vanished from DB.
```

After DB cascade, managed children may no longer reflect the database. Separate contexts or clear/re-read appropriately before continuing.

## 28. Design decision matrix

| Context | Mechanism to consider | Reason |
|---|---|---|
| Small aggregate needing callbacks/invariants per deleted child | JPA `CascadeType.REMOVE` | Goes through entity lifecycle |
| Child deleted when removed from living parent | `orphanRemoval=true` | Triggered by orphan relationship, not parent removal |
| Purely dependent data that must be cleaned when parent is deleted from any app | Database `ON DELETE CASCADE` | DB enforces referential integrity |
| Parent with millions of children, no per-child callbacks needed | DB cascade or bulk/batch cleanup | Avoids materializing huge graphs in Java |
| Child shared across multiple parents (e.g., `Group`) | No cascade REMOVE to shared entity | Avoids deleting shared data by mistake |
| Need to preserve history when parent is "deleted" | FK RESTRICT, soft delete, archival | Avoids chain-deleting data that must be retained |
| Bulk JPQL/native DELETE on parent still needs to delete children | DB cascade or delete child SQL first | JPA cascade does not run on bulk DML |
| Need full auditing across every deletion path | Service/outbox or appropriate DB audit | JPA callbacks do not run on DB cascade |
| Want to avoid stale context after DB-side delete | Clean context / deliberate clear / refresh | DB does not automatically update Java instances |
| Committed to Hibernate-only provider and schema generation | May evaluate `@OnDelete` | Provider-specific; check DDL/cache/lifecycle |

**Lifecycle selection rules:**

1. Can the child entity live independently?
2. If the parent is deleted, is deleting child data **allowed**?
3. When a single child is detached, should the row be deleted or only the association updated?
4. Are callbacks/domain events/auditing mandatory per child?
5. Are there deletion paths outside `EntityManager.remove`?
6. How large can the child count grow?
7. Do caches and concurrency require special handling?
8. Do other tables reference the child without wanting cascade deletion?

Answer these questions before deciding which layer handles cascading.

## 29. Practice exercises

### Exercise A — Order and OrderLine

Schema:

```text
orders(id PK)
order_lines(id PK, order_id FK -> orders.id)
```

Requirements:

- Deleting an order via a JPA service must delete its lines.
- Removing one line from a living order must delete that specific line.
- There is an admin endpoint to bulk-delete cancelled orders.

**Questions:**

1. Is `CascadeType.REMOVE` or `orphanRemoval` needed for the first two operations?
2. Does bulk delete trigger JPA cascade?
3. If bulk delete must succeed in the DB while lines exist, what DB FK action or cleanup is needed?
4. If line has `@PreRemove` for auditing, does bulk delete via DB cascade guarantee the callback runs?

**Explanation guide:** `CascadeType.REMOVE` handles the parent-entity deletion path; `orphanRemoval=true` handles detaching a single child. Bulk JPQL does not invoke lifecycle cascades; if relying on DB cascade, Java auditing on lines will not run.

### Exercise B — User and Group

A user belongs to many groups, and a group has many users. There is a `user_groups` join table.

**Questions:**

1. Should `CascadeType.REMOVE` be used on `User.groups`?
2. On which foreign keys should `ON DELETE CASCADE` be placed to delete join rows when a user or group is deleted?
3. Do those constraints cause the database to delete the `Group` entity itself when a `User` is deleted?

**Explanation guide:** Never cascade remove to shared Groups. DB cascade on join-table FKs only cleans up links, without deleting records in the opposite entity table.

### Exercise C — Account and AccountProfile shared PK

`AccountProfile.account_id` is both the PK and an FK to `Account.id`.

**Questions:**

1. Does `@MapsId` automatically create `ON DELETE CASCADE`?
2. To remove a profile from an account while keeping the account, which mechanism fits?
3. If deleting the account via direct SQL, which mechanism ensures the profile row is deleted?

**Explanation guide:** `@MapsId` only expresses shared identity. `orphanRemoval` handles removing the profile in JPA, while DB cascade handles deleting the account via SQL.

### Exercise D — Comparing callbacks and DB deletion

Give `OrderLine` a `@PreRemove`; create two orders with equal line counts:

1. Order A deleted via `em.remove(orderA)` when mapping has `cascade=REMOVE`.
2. Order B deleted via native SQL with FK `ON DELETE CASCADE`.

**Task:** observe SQL, callback counts, post-commit data, and state of children already loaded in the persistence context.

**Explanation guide:** JPA callbacks belong to entity lifecycle removal; DB cascade does not call Java callbacks. If children were managed before running direct SQL, stale state must be handled.

### Exercise E — Very large data volumes

A `Customer` has 3 million `ActivityLog` rows; logs require no JPA callbacks yet must be retained for 90 days.

**Questions:**

1. Should removing a customer cascade REMOVE every log?
2. Can DB cascade be used if retention policy requires keeping logs for 90 days?
3. If cleaning up in batches, how should workers creating new logs be blocked or states coordinated?

**Explanation guide:** Prioritize retention/invariants over performance. Archiving/anonymizing, status flags, and post-retention batch cleanup may be needed. Never auto-chain-delete all logs merely because a foreign key exists.

## 30. Self-check questions

**1. Does `CascadeType.REMOVE` create `ON DELETE CASCADE` in the database?**

No. It is JPA metadata for propagating `remove` operations across an association. DB actions are declared separately in foreign-key constraints.

**2. Does `ON DELETE CASCADE` invoke child entity `@PreRemove`?**

No. The database does not execute JPA lifecycle callbacks.

**3. Does JPQL bulk `DELETE` automatically apply `CascadeType.REMOVE`?**

No. Bulk DML bypasses standard entity lifecycle cascades.

**4. If a bulk DELETE on parent succeeds and children disappear, is that definitely JPA cascade?**

No. It may be due to a foreign key `ON DELETE CASCADE` or another database trigger/SQL. Check the schema and executed SQL.

**5. Does deleting one child cause `ON DELETE CASCADE` to delete the parent?**

No. This FK action triggers when the referenced parent row is deleted, not when a referencing child row is deleted.

**6. Is `CascadeType.REMOVE` on child → parent `@ManyToOne` dangerous?**

Yes. Deleting one child can propagate remove to a parent used by other children.

**7. How does `orphanRemoval=true` differ from `CascadeType.REMOVE`?**

Orphan removal triggers when a child is detached from an association with appropriate lifecycle ownership; cascade REMOVE propagates when the parent entity is removed.

**8. Does `ON DELETE CASCADE` delete an orphan when simply removing an element from a collection?**

No, because the parent row remains; to delete orphans in JPA, use orphan removal or remove the child explicitly.

**9. If `User` and `Group` have a many-to-many link, what does DB cascade on the join table delete?**

It deletes rows in the join table referencing the deleted row; it does not automatically delete entities in the opposite table.

**10. Is `@OnDelete` portable across all JPA providers?**

No. `org.hibernate.annotations.OnDelete` is a Hibernate-specific annotation.

**11. Why can JPA cascade REMOVE be slow with hundreds of thousands of children?**

The provider may have to manage lifecycles of many entities, callbacks, version checks, and multiple SQL DELETEs, incurring memory/round-trip overhead.

**12. Is DB cascade always fast and zero-cost?**

No. The database still deletes every related row, updates indexes/logs, holds locks, and enforces constraints/triggers.

**13. Why can the persistence context become stale after database-side cascade?**

Because the database deletes rows outside the provider's entity lifecycle; managed Java instances may still retain stale values.

**14. Does `em.clear()` after native SQL automatically clear the second-level cache?**

No. `clear()` detaches first-level managed entities; it is not a system-wide cache invalidation mechanism.

**15. Is child `@Version` automatically checked when DB cascade deletes children?**

Not under JPA optimistic locking. The DB has its own concurrency/locking.

**16. When deleting parent via `em.remove` and the FK also has ON DELETE CASCADE, does JPA automatically skip deleting children?**

Do not assume so. SQL and coordinated optimizations depend on mapping/provider.

**17. Can child rows deleted by database cascade be rolled back?**

Yes, if the transaction deleting the parent rolls back per database semantics.

**18. Does soft-deleting parent via `UPDATE deleted_at` trigger DB ON DELETE CASCADE?**

No. The ON DELETE CASCADE FK action is triggered by SQL DELETE of the referenced row, not by updating a deletion-marker column.

**19. Is JPA's `@ForeignKey` the same as `ON DELETE CASCADE`?**

No. `@ForeignKey` describes schema-generation metadata/constraints, not portable configuration of an ON DELETE CASCADE action.

**20. If child data has historical/legal value, what should be prioritized before enabling cascade?**

Retention policies, lifecycles, and business integrity. Never delete historical data just to avoid FK violations.

## 31. Summary

In JPA's relational model, deletions can originate from **entity lifecycles** or **database foreign-key actions**. Identical storage outcomes can hide critical differences in callbacks, optimistic locking, caching, concurrency, and multi-application handling.

Core principles:

1. **`CascadeType.REMOVE` is a JPA entity lifecycle cascade.** It propagates `remove` across configured associations; it is not a SQL foreign-key action.
2. **`ON DELETE CASCADE` is a database rule.** When a referenced parent row is deleted, the database deletes referencing child rows automatically, regardless of whether SQL came through JPA.
3. **`orphanRemoval=true` handles removing a child from a relationship while the parent stays alive.** It differs from both parent removal and DB cascade.
4. **JPQL bulk DELETE and native SQL bypass JPA REMOVE cascade.** To delete children via FK on these paths, DB cascade or explicit SQL/cleanup handling is required.
5. **JPA callbacks and `@Version` on children do not auto-run when database cascade deletes rows.** If per-child auditing and concurrency are mandatory, pick another workflow or add corresponding mechanisms.
6. **Database cascade can leave stale managed objects/caches.** Manage persistence contexts, transactions, and cache invalidation deliberately.
7. **Never cascade REMOVE into shared entities** such as `Group` or a `Product` referenced by historical orders.
8. **Performance does not override lifecycle decisions.** DB cascade often reduces ORM overhead for large child sets, yet the database still must delete real data and pay locking/logging costs.

**The deciding question is not "which way deletes more rows?", but "who is responsible for deleting, when, and what must the application guarantee afterward?"** Answering those questions clearly lets you choose JPA cascade, orphan removal, database `ON DELETE CASCADE`, or a batch workflow without trading away data correctness.
