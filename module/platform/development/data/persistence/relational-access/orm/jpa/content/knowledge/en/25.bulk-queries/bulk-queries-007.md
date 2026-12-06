# Evaluating Impact on Callbacks, Cascades, and Version Checks in JPA Modifying Queries

## 1. The Problem: Bulk Updates Are Not Like Managed Entity Updates

A JPA application needs to cancel 15,000 draft purchase orders after their reservation window expires. There are two very different ways to write this in terms of **persistence semantics**, even though both ultimately produce SQL `UPDATE`.

**Approach A — load entities and change state:**

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    WHERE o.status = :draft AND o.expiresAt < :now
    """,
    PurchaseOrder.class
)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.getResultList();

for (PurchaseOrder order : orders) {
    order.expire();
}
```

**Approach B — bulk update using JPQL:**

```java
int changed = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.status = :draft
      AND o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.executeUpdate();
```

Both approaches may produce the same visible result in the database for the `status` column. Yet **they are not equivalent in lifecycle**:

- Approach A works with **managed entities** and business methods.
- Approach B is a **bulk update query**: it sends a conditional change request directly to the database.
- `@PreUpdate`/`@PostUpdate` callbacks on entities modified by a bulk query **are not invoked under normal entity-update mechanics**.
- Cascade persistence operations and `orphanRemoval` **are not executed per entity** merely because a bulk query touches the corresponding rows.
- Automatic optimistic locking based on `@Version` **is bypassed** unless the query explicitly incorporates version logic.
- Managed entities already in the persistence context can **retain stale state**, contradicting the database after a bulk query.

Calling `executeUpdate()` is not just a "shorter way to write it". It is a **decision to switch execution models**: from managing an object graph to executing set-based operations in the database.

This lesson evaluates that impact on **callbacks, cascades, and version checks** when using JPQL `UPDATE`/`DELETE`, Criteria API `CriteriaUpdate`/`CriteriaDelete`, or Native SQL DML.

---

## 2. Distinguishing Update Paths in JPA

An entity can be modified along several paths:

| Modification Path | Input | What Executes the Change? | Goes Through Per-Entity Lifecycle? |
|---|---|---|---|
| Modifying a managed entity | Object obtained via `find`/query, then fields edited | Dirty checking + flush | **Yes**, per JPA lifecycle rules |
| `em.remove(entity)` | Managed entity | JPA remove operation | **Yes**; evaluates cascades, orphan removal, callbacks |
| `em.persist(newEntity)` | New entity | JPA persist operation | **Yes**; evaluates cascades, callbacks |
| JPQL bulk `UPDATE` | Entity type + `WHERE` | Set-based SQL update | **No** for each bulk-updated row |
| JPQL bulk `DELETE` | Entity type + `WHERE` | Set-based SQL delete | **No** for each bulk-deleted row |
| Criteria `CriteriaUpdate` | Criteria tree | Conditional bulk update | **No** per row |
| Criteria `CriteriaDelete` | Criteria tree | Conditional bulk delete | **No** per row |
| Native SQL `UPDATE/DELETE` | Real SQL table/column names | Database executes SQL | **No** via JPA entity lifecycle |

The last column does not mean "callbacks can never run in the entire transaction". For example, prior to a bulk update, JPA may flush **already-pending managed entity edits**, and callbacks from that flush can still run. What **does not happen** is JPA loading every row touched by the bulk query just to invoke its callbacks.

### 2.1. Three Layers Easily Confused

```text
Entity / object graph
    |  domain methods, dirty checking, @Version,
    |  callbacks, cascade, orphanRemoval
    v
JPA persistence context
    |  managed entity state, identity map, pending changes
    v
Database transaction
    |  SQL UPDATE / DELETE, FK, CHECK, triggers, locks
    v
Committed rows
```

**Bulk DML** enters the database layer via the query engine, but **does not execute identically to a sequence of `em.remove` calls or setters + flush on every entity**.

The database still enforces **constraints, triggers, isolation, and locks** on sent SQL statements. Those database mechanisms are distinct from JPA-managed callbacks and cascades.

## 3. Reviewing Lifecycle Callbacks in JPA

Standard callback annotations:

- `@PrePersist` — before persist.
- `@PostPersist` — after insert during persistence.
- `@PreUpdate` — before the provider updates an entity in its normal lifecycle.
- `@PostUpdate` — after updating an entity in its normal lifecycle.
- `@PreRemove` — before removing an entity.
- `@PostRemove` — after removing an entity.
- `@PostLoad` — after loading/refreshing an entity per JPA semantics.

Callbacks can live inside the entity or in a listener class registered via `@EntityListeners`.

### 3.1. Timestamp-Updating Callback Example

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    protected PurchaseOrder() {}

    @PreUpdate
    private void beforeUpdate() {
        updatedAt = LocalDateTime.now();
    }

    @PreRemove
    private void beforeRemove() {
        // Example: appropriate local validation logic.
        // Do not make non-rollbackable HTTP/email calls here.
    }

    public void expire() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only DRAFT orders can transition to EXPIRED"
            );
        }
        status = OrderStatus.EXPIRED;
    }
}
```

This snippet is illustrative; the next section presents a fuller entity. When using `LocalDateTime.now()`, production needs a consistent timezone/clock policy.

**Managed update:**

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.expire();
em.flush(); // If entity is dirty, may invoke @PreUpdate and execute UPDATE.
```

**Bulk update:**

```java
em.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :newStatus WHERE o.id = :id"
)
.setParameter("newStatus", OrderStatus.EXPIRED)
.setParameter("id", orderId)
.executeUpdate();
```

In the bulk case, `PurchaseOrder`'s `@PreUpdate` **is not triggered for the row modified by this UPDATE**, so code inside `beforeUpdate()` does not automatically update `updatedAt`.

If `updatedAt` must be updated, the bulk query must do it **explicitly**:

```java
em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :newStatus, o.updatedAt = :now
    WHERE o.id = :id
    """
)
.setParameter("newStatus", OrderStatus.EXPIRED)
.setParameter("now", now)
.setParameter("id", orderId)
.executeUpdate();
```

### 3.2. Distinguish `@PreUpdate` from Database Triggers

A database can declare a trigger such as:

```sql
-- Pseudocode; syntax varies across RDBMSs:
AFTER UPDATE ON purchase_orders
    INSERT INTO order_audit ...
```

A database trigger can fire for SQL bulk updates because it is a database mechanism. However, Java `@PreUpdate`/`@PostUpdate` **do not run simply because a database UPDATE happened**.

Do not rely on a trigger to conclude all JPA entity listeners run, or vice versa.

### 3.3. Callbacks Are Not Magic for Every State Mutation

Even on the normal managed-entity path:

- `@PreUpdate` is only invoked when the provider executes an appropriate lifecycle update, not merely because `find` ran.
- Callback timing can occur at `flush`/`commit`.
- A non-dirty managed entity may not emit a SQL UPDATE or update callback.
- Scalar/DTO queries do not automatically become entity callbacks.
- Callbacks do not guarantee an external side effect (email, HTTP) rolls back if the DB transaction fails.

Treat callbacks as **part of the JPA-managed entity lifecycle**, not the sole way to enforce invariants across every write path.

---

## 4. Reviewing Cascade and Orphan Removal

Suppose an order has multiple order lines:

```text
PurchaseOrder#10
  |
  +-- OrderLine#1001
  +-- OrderLine#1002
```

Mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

`CascadeType.ALL` includes the persistence cascade operations:

- `PERSIST`
- `MERGE`
- `REMOVE`
- `REFRESH`
- `DETACH`

`orphanRemoval = true` is a separate mechanism to delete a dependent entity when it is removed from an owning `@OneToMany` or `@OneToOne` association.

### 4.1. Deleting Individual Managed Entities

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.remove(order);
```

When `REMOVE` cascades from the parent to `lines`, the provider manages removing those lines per mapping/lifecycle. `@PreRemove`/`@PostRemove` callbacks can apply to entities removed along this path.

### 4.2. Deleting via JPQL Bulk

```java
em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.id = :id"
)
.setParameter("id", orderId)
.executeUpdate();
```

This is **not** JPA iterating over each order and calling `em.remove(order)`. Therefore:

- `CascadeType.REMOVE` **is not applied** to delete `OrderLine`s.
- `orphanRemoval = true` **is not applied** as when removing a child from a managed collection.
- `@PreRemove` and `@PostRemove` on order/lines **do not run** for the bulk DELETE itself.
- Database foreign key constraints still apply.

If `order_lines.order_id` references `purchase_orders.id` via an FK without `ON DELETE CASCADE`, a bulk DELETE on the parent may **fail due to the FK**.

**Simply having `cascade = ALL, orphanRemoval = true` in the mapping does not mean every `DELETE FROM PurchaseOrder` automatically deletes lines.**

---

## 5. Complete Example Entities: `PurchaseOrder` and `OrderLine`

The lesson uses a minimal domain with status and version.

### 5.1. Status Enum

```java
package com.example.bulk;

public enum OrderStatus {
    DRAFT,
    EXPIRED,
    PAID,
    CANCELLED
}
```

### 5.2. `PurchaseOrder` Entity

```java
package com.example.bulk;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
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

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status = OrderStatus.DRAFT;

    @Column(name = "total_amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "expires_at", nullable = false)
    private LocalDateTime expiresAt;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true,
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            BigDecimal totalAmount,
            LocalDateTime expiresAt,
            LocalDateTime now
    ) {
        this.totalAmount = Objects.requireNonNull(totalAmount);
        this.expiresAt = Objects.requireNonNull(expiresAt);
        this.updatedAt = Objects.requireNonNull(now);

        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException(
                "Total amount cannot be negative"
            );
        }
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public LocalDateTime getUpdatedAt() { return updatedAt; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(String sku, int quantity) {
        requireDraft();

        OrderLine line = new OrderLine(this, sku, quantity);
        lines.add(line);
    }

    public void expire() {
        requireDraft();
        this.status = OrderStatus.EXPIRED;
    }

    public void cancel() {
        if (status == OrderStatus.PAID) {
            throw new IllegalStateException(
                "Paid orders require a refund workflow"
            );
        }
        this.status = OrderStatus.CANCELLED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Operation is only valid in DRAFT"
            );
        }
    }

    @PreUpdate
    private void onPreUpdate() {
        this.updatedAt = LocalDateTime.now();
    }

    @PreRemove
    private void onPreRemove() {
        // Illustrative entity lifecycle callback hook.
        // Bulk DELETE does not invoke this method.
    }
}
```

`@Version` lets JPA provide optimistic locking when managing entity updates/removals normally. `@PreUpdate` adjusts `updatedAt` on entity lifecycle updates.

Important note on business methods: `expire()` rejects transitions from statuses other than `DRAFT`. However, a bulk query setting `status` directly based on `WHERE` **does not call `expire()`**. To preserve business invariants in bulk, encode matching predicates in SQL/JPQL or design another use case.

### 5.3. `OrderLine` Entity

```java
package com.example.bulk;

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

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    OrderLine(PurchaseOrder order, String sku, int quantity) {
        if (order == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid order line"
            );
        }
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }

    @PreRemove
    private void beforeRemove() {
        // Callback belongs only to JPA remove lifecycle.
    }
}
```

`OrderLine.order` is the owning side of the FK, while `PurchaseOrder.lines` is the inverse side with cascade because the domain owns line lifecycles.

### 5.4. SQL DDL

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
);

CREATE INDEX ix_orders_status_expiry
    ON purchase_orders(status, expires_at);

CREATE INDEX ix_lines_order
    ON order_lines(order_id);
```

The DDL does not declare `ON DELETE CASCADE`. Hence the database refuses to delete a parent if child rows still reference it, unless those rows are deleted or updated beforehand in another valid way.

IDENTITY key syntax is illustrative only and must be adapted to your actual database dialect.

---

## 6. Direct Comparison: Managed Update vs. Bulk Update

Suppose we have:

```text
PurchaseOrder#42
  status = DRAFT
  version = 5
  updated_at = 2026-11-01 09:00
```

### 6.1. Managed Update

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

order.expire();
em.flush();
```

With appropriate mapping and transaction:

1. `PurchaseOrder#42` is managed by JPA.
2. `expire()` enforces the `DRAFT` invariant.
3. When dirty checking detects modifications, the provider executes an update lifecycle.
4. `@PreUpdate` can reset `updatedAt`.
5. `@Version`-based optimistic locking can generate SQL checking the version and incrementing it per provider mechanics.
6. `@PostUpdate` runs if configured and the update lifecycle executed.
7. If another transaction changed the version, the provider can raise `OptimisticLockException`.

Conceptual SQL:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED',
    updated_at = ?,
    row_version = 6
WHERE id = 42
  AND row_version = 5;
```

Actual SQL and execution timing depend on provider/dialect; this example highlights the **version check** accompanying normal entity updates.

### 6.2. Bulk JPQL Update

```java
em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.id = :id
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 42L)
.executeUpdate();
```

Conceptual SQL:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE id = 42;
```

Differences:

- Does not call `expire()`.
- No `@PreUpdate` callback is triggered by this row update.
- Does not auto-update `updated_at` via callback.
- Does not automatically check `row_version = 5`.
- Does not auto-increment `row_version` just because `@Version` is present.
- Managed `PurchaseOrder#42` in the context may still hold `status = DRAFT`.

### 6.3. Impact Matrix

| Attribute | Managed Entity Update | Bulk JPQL UPDATE |
|---|---|---|
| Invoke domain method | Per app code, usually yes | Not automatically invoked |
| Dirty checking | Yes | Bypassed for bulk rows |
| `@PreUpdate` / `@PostUpdate` | Applied per lifecycle | **Not called** for bulk-updated rows |
| Automatic `@Version` | Yes per JPA optimistic locking | **Not required to check/increment**; must design manually |
| Cascade PERSIST/MERGE/REMOVE | Per corresponding JPA operation | Does not cascade entity ops just via bulk UPDATE |
| Orphan removal | Per edited association lifecycle | Not triggered automatically |
| Database constraints | Still enforced | Still enforced |
| Database triggers | Per actual SQL | Per actual SQL |
| Persistence context state | Managed state synced via flush | May be stale after query |
| SQL volume | Potentially multiple per-entity UPDATEs, with batching | Usually set-based expression, sometimes multiple SQLs per inheritance/provider |

**Key message:** bulk updates do not "turn off database transactions"; they **bypass the per-entity processing layer**.

---

## 7. JPQL Bulk UPDATE Syntax

General syntax:

```text
UPDATE EntityName [alias]
SET attribute = expression [, attribute = expression ...]
[WHERE predicate]
```

Example:

```java
int changed = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired,
        o.updatedAt = :now
    WHERE o.status = :draft
      AND o.expiresAt < :now
    """
)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("now", now)
.executeUpdate();
```

The `o.status = DRAFT` condition is a way to **encode part of the business rule** into `WHERE`. If another transaction already changed status to `PAID`, the conditional update leaves that row untouched.

Yet this statement **still does not automatically protect** complex invariants, especially when invariants span multiple tables, concurrent data, or side effects.

### 7.1. What Does `executeUpdate()` Return?

For JPQL update/delete, `executeUpdate()` returns the number of entities affected by the bulk operation per the JPA contract. This value is **not the total callbacks executed** and does not necessarily equal the sum of SQL rows across secondary tables when an inheritance strategy causes the provider to emit multiple SQL statements.

Example:

```java
int changed = query.executeUpdate();

log.info("Affected orders: {}", changed);
```

If the query targets **one specific entity**, checking `changed == 1` helps confirm the operation matched exactly one row/entity.

If the query intentionally modifies a large set, `changed` is a scope-control metric; do not treat it as a substitute for per-row audit reporting when business rules need the exact modified IDs.

### 7.2. Omitting `WHERE` Modifies the Entire Set

```java
em.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :status"
)
.setParameter("status", OrderStatus.EXPIRED)
.executeUpdate();
```

This can update **every order** of the entity type regardless of status. It skips domain methods and version handling like other bulk updates.

In production, require a clear scope predicate (tenant, prior status, time, job batch ID, etc.) and verify expected affected counts.

### 7.3. Do Not Write JPQL with SQL Table Names

JPQL:

```sql
UPDATE PurchaseOrder o
SET o.status = :status
WHERE o.id = :id
```

not:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE id = 42
```

The second is **native SQL** and is executed via `createNativeQuery` or JDBC. Both paths bypass entity lifecycle when executing bulk DML, though syntax and portability differ.

---

## 8. JPQL Bulk DELETE Syntax

```java
int deleted = em.createQuery(
    """
    DELETE FROM PurchaseOrder o
    WHERE o.status = :expired
      AND o.expiresAt < :before
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("before", cutoff)
.executeUpdate();
```

This is a set-based deletion: **it does not automatically call `em.remove` on each `PurchaseOrder`**.

### 8.1. An Immediate Issue: Child Foreign Keys

With a schema containing:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
```

if a bulk-deleted order still has referencing lines, the database can reject it:

```text
foreign key violation:
order_lines.order_id references purchase_orders.id
```

The mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

**does not make the FK error disappear**, because bulk delete does not use JPA's `REMOVE` cascade.

### 8.2. Why Not Just Add Cascade for Children?

You might try changing it to:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

Yet `ALL` already includes `REMOVE`. It operates inside the **entity remove lifecycle**, not by converting a JPQL bulk DELETE into a loop of JPA removes.

You must change the **deletion strategy**, not pile on cascade annotations.

---

## 9. Three Strategies for Deleting Data with Dependent Entities

### 9.1. Strategy A — Load Then `em.remove`: Prioritize JPA Semantics

```java
List<PurchaseOrder> expiredOrders = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    WHERE o.status = :expired
      AND o.expiresAt < :cutoff
    """,
    PurchaseOrder.class
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("cutoff", cutoff)
.getResultList();

for (PurchaseOrder order : expiredOrders) {
    em.remove(order);
}
```

Pros:

- `@PreRemove`/`@PostRemove` are handled per JPA lifecycle.
- `CascadeType.REMOVE` and dependent associations are honored.
- Optimistic locking of managed entities can be used.
- Domain conditions can be checked before each remove.

Cons:

- Must load entities.
- With many children, the provider may execute many SQL statements and use significant memory.
- Transactions and locks may last longer.
- Callback/domain logic must still be designed carefully; JPA cascades do not automatically guarantee all audit/legal requirements.

### 9.2. Strategy B — Bulk Delete Child First, Then Parent

When business rules permit bypassing callbacks and set-based SQL is desired:

```java
// Step 1: delete children of eligible parents.
int linesDeleted = em.createQuery(
    """
    DELETE FROM OrderLine l
    WHERE l.order.id IN (
        SELECT o.id
        FROM PurchaseOrder o
        WHERE o.status = :expired
          AND o.expiresAt < :cutoff
    )
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("cutoff", cutoff)
.executeUpdate();

// Step 2: delete parent.
int ordersDeleted = em.createQuery(
    """
    DELETE FROM PurchaseOrder o
    WHERE o.status = :expired
      AND o.expiresAt < :cutoff
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

Points that **must be evaluated**:

- Both steps must be in an **appropriate transaction** to roll back everything if either step fails.
- No `@PreRemove`/`@PostRemove` runs on bulk children/parents.
- No JPA cascade/`orphanRemoval` runs.
- If a parent is modified/changes status between the two statements in a concurrent system, deleted children and parents to delete can diverge; isolation/locks or explicit ID selection must satisfy invariants.
- Other FKs or deeper descendants may require a different deletion order.
- Two `executeUpdate` counts do not express full per-order audit events.
- If second-level caches or stale managed entities exist, synchronization must be handled.

This example only illustrates simple relational deletion, not a universal solution for every schema.

### 9.3. Strategy C — Database `ON DELETE CASCADE`

Schema:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_line_order
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE;
```

This DDL only illustrates the concept; on a database with an existing FK, drop/alter the constraint per your dialect rather than assuming adding a duplicate-named constraint works.

When the database has `ON DELETE CASCADE`, a bulk DELETE on the parent causes the database to delete child rows automatically.

**However:**

- This is a **database-level referential action**, not JPA `CascadeType.REMOVE`.
- Child `@PreRemove`/`@PostRemove` **do not run**.
- The persistence context may still hold managed `OrderLine` instances whose DB rows were deleted.
- ORM caches/audit lifecycles do not synchronize automatically.
- DB triggers can run per database rules (distinct from JPA callbacks).
- Impacts on retention, compliance, event sourcing, and data recovery must be evaluated.

Choose DB cascade when those trade-offs are well understood; do not treat it as a "quick fix" because bulk DELETE skips JPA cascades.

---

## 10. `orphanRemoval` Is Not Triggered by Bulk FK UPDATEs

In an entity-managed workflow:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
OrderLine line = ...; // line belongs to order.

order.removeLine(line); // Helper updates collection and owning side.
```

With `@OneToMany(orphanRemoval = true)`, a dependent child removed from the association under JPA semantics can be deleted at flush.

A bulk update like:

```sql
-- Native SQL illustrative only, not a replacement for orphanRemoval.
UPDATE order_lines
SET order_id = NULL
WHERE id = 1001;
```

**does not automatically trigger JPA orphan removal**, even though SQL may leave the line "parentless" at the FK level.

With `optional=false` and `order_id NOT NULL` in the example, the DB rejects setting the FK to NULL even before considering orphan removal.

### 10.1. Do Not Assume Every NULL FK Is an Orphan to Delete

Some domains allow children to change owners or exist independently. A nullable DB FK can be valid; orphan removal applies only when **entity ownership lifecycle** mandates deleting detached children.

If you want a bulk job to delete orphan rows, that is an **explicit data cleanup query**, not JPA observing object-graph changes and cascading per entity.

### 10.2. Soft Delete Does Not Equal `orphanRemoval`

Marking:

```java
UPDATE OrderLine l SET l.deleted = true WHERE ...
```

(assuming the entity has a `deleted` property) is a **soft delete**. It is not equivalent to `em.remove(line)` and does not invoke `@PreRemove`.

If the system requires auditing, retention, or events on soft deletion, the application must pick a compatible audit/event mechanism across both bulk and managed paths.

---

## 11. How Do `@Version` and Optimistic Locking Work?

Suppose the entity has:

```java
@Version
@Column(name = "row_version", nullable = false)
private Long version;
```

In a managed workflow:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);
// version = 5
order.expire();
em.flush();
```

The provider can generate conceptual SQL:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED',
    row_version = 6
WHERE id = 42
  AND row_version = 5;
```

If the database version is no longer 5 (updated by another transaction), matched rows can be 0, leading to an optimistic lock conflict. The provider throws `OptimisticLockException` or a corresponding error at flush/commit.

### 11.1. Bulk UPDATE Bypasses This Mechanism

```java
em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.id = :id
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 42L)
.executeUpdate();
```

**There is no automatic JPA rule** adding `AND row_version = ?` or `SET row_version = row_version + 1` to bulk updates.

Even though `PurchaseOrder` has `@Version`, the bulk update above can still change `status` without incrementing the version.

### 11.2. How Dangerous Is That?

Two transactions:

```text
Database: Order#42 (status=DRAFT, version=5)

T1:
    load Order#42 -> DRAFT, version=5

T2:
    bulk UPDATE status=EXPIRED
    (DOES NOT increment version)
    COMMIT
    DB: EXPIRED, version=5

T1:
    order.cancel() -> status=CANCELLED
    flush: UPDATE ... WHERE version=5
    succeeds because version is still 5
    COMMIT

Result: CANCELLED, version=6
        T2 was overwritten with no optimistic conflict.
```

Because T2 modified data **without incrementing version**, T1 cannot detect the modification via `@Version`.

This is a **business lost update**. T2 using a bulk query is not forbidden by the API, yet if the same data is concurrently updated via managed entities, lack of version discipline can break overall concurrency safety.

### 11.3. Bulk DELETE Does Not Auto-Check Version Either

```java
em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.id = :id"
)
.setParameter("id", 42L)
.executeUpdate();
```

There is no `WHERE o.version = :expectedVersion` unless code adds it explicitly. A transaction can delete the row even if someone else just modified it, unless predicates restrict it.

Additionally, bulk DELETE bypasses `@PreRemove` and cascade/`orphanRemoval`, so deleting data with history/dependents requires evaluating both **concurrency and lifecycle**.

---

## 12. Manual Optimistic Locking Pattern for Bulk UPDATE of One Entity

To preserve discipline with `@Version Long`:

```java
int updated = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired,
        o.updatedAt = :now,
        o.version = o.version + 1
    WHERE o.id = :id
      AND o.status = :draft
      AND o.version = :expectedVersion
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.setParameter("id", orderId)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();

if (updated != 1) {
    throw new ConcurrentModificationException(
        "Order does not exist, has invalid status, or version changed"
    );
}
```

This approach achieves three things:

1. **`WHERE` by ID**: targets one specific order.
2. **`WHERE` by expected version and status**: updates only while preconditions still hold.
3. **`SET version = version + 1`**: signals to other managed transactions that the row changed.

A conditional UPDATE in the database evaluates preconditions and mutates the row **atomically in one SQL statement**, well-suited for single-row compare-and-set.

### 12.1. Can Every `@Version` Type Be Incremented by `+ 1`?

No. The example uses `Long`, an incrementable numeric version. If the version is a timestamp or provider-managed type with custom generation rules, never mechanically write `version + 1`.

Even numeric versions may follow provider/configuration conventions. When an application chooses to **increment version manually in bulk queries**, ensure the rule stays consistent with how regular entity updates manage versions.

### 12.2. What Error Does `updated != 1` Mean?

A result of `0` may mean:

- ID does not exist.
- Status is no longer `DRAFT`.
- Version did not match.
- Other `WHERE` predicates failed.

You cannot conclude **definitely a version conflict** solely from `0` when `WHERE` has multiple predicates.

The service layer may return a general "Cannot update in current state" error or re-read to distinguish causes, depending on UX/contract. If re-reading, account for isolation, transaction boundaries, and avoid assuming the readback is the sole historical cause under concurrency.

### 12.3. Do Not Run a Separate SELECT Before an Unconditional UPDATE

Incorrect:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

if (order.getVersion().equals(expectedVersion)) {
    // Between these lines another transaction can update.
    em.createQuery(
        "UPDATE PurchaseOrder o SET o.status = :status WHERE o.id = :id"
    ).executeUpdate();
}
```

This is a **check-then-act** race condition. For meaningful protection against concurrent writes, put the version check inside the **same UPDATE statement** or use appropriate locking/transaction isolation.

### 12.4. End with Transaction Commit

`executeUpdate() == 1` only says the UPDATE affected one entity in the current transaction. The transaction can still roll back on a later error. Do not emit "durably saved" outcomes before the transaction boundary commits successfully.

---

## 13. Manual Optimistic Locking Pattern for Bulk DELETE of One Entity

If business rules permit permanently deleting an order **with no dependent rows**, you can write:

```java
int deleted = em.createQuery(
    """
    DELETE FROM PurchaseOrder o
    WHERE o.id = :id
      AND o.version = :expectedVersion
      AND o.status = :draft
    """
)
.setParameter("id", orderId)
.setParameter("expectedVersion", expectedVersion)
.setParameter("draft", OrderStatus.DRAFT)
.executeUpdate();

if (deleted != 1) {
    throw new IllegalStateException(
        "Cannot delete: order changed or ineligible"
    );
}
```

With DELETE, there is no need to increment the version of the **deleted row** since it will not exist after commit. However, the version precondition prevents deleting a row modified since the caller read it.

**Additional checks needed:**

- FKs to lines, payments, audit records.
- Retention/legal hold rules.
- `@PreRemove` and cascades not running.
- Stale caches/persistence context.
- External events needed after commit.
- Row absence at query time vs. commit outcome.
- Affected row counts under inheritance mappings.

If business logic needs callbacks/cascades without extreme throughput demands, `find + em.remove` usually expresses semantics more cleanly.

---

## 14. Multi-Row Bulk UPDATE and Version Meaning

A batch:

```java
int affected = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired,
        o.updatedAt = :now,
        o.version = o.version + 1
    WHERE o.status = :draft
      AND o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.executeUpdate();
```

ensures the numeric version of updated rows increments upon successful execution. That helps managed updates from older sessions detect version changes.

However, this **differs from per-ID compare-and-set**:

- The batch does not know what specific version a caller expected for each row.
- `affected = 1000` does not prove 1,000 independent user expectations were all valid.
- A row is updated simply if it satisfies `status`/`expiresAt` when the statement evaluates predicates per DB semantics.
- Rows modified earlier by another transaction may simply no longer match.
- Multi-table invariants may require extra isolation/locking.

If the goal is "expire all `DRAFT` orders past deadline at run time", the query above may fit. If the goal is "update exactly 1,000 approved orders each with its own expected version", you need a **per-version mechanism** or batch conditions/table of expected values.

### 14.1. Why Doesn't Manual Version Increment Replace Callbacks?

The query incremented `version` and set `updatedAt`, yet it still did not invoke:

- `PurchaseOrder.expire()`.
- `@PreUpdate`.
- `@PostUpdate`.
- Domain events created in service methods.
- Custom validations executed on Java entity instances.

Each invariant must be evaluated independently. Never treat "version incremented" as meaning lifecycle was preserved.

### 14.2. Root and Child Versions

If `OrderLine` is modified by a bulk UPDATE:

```java
UPDATE OrderLine l
SET l.quantity = l.quantity + 1
WHERE l.id = :lineId
```

`PurchaseOrder.version` **does not auto-increment** merely because the line belongs to the order's collection. This also applies when modifying children through managed entities: aggregate-level concurrency must be designed explicitly.

If a business invariant depends on both the root and lines, you can:

- Conditionally update the root version via a query in the same transaction.
- Choose an appropriate locking strategy, such as `OPTIMISTIC_FORCE_INCREMENT` on the managed root when working through entities.
- Use database constraints/atomic updates to guard invariants.
- Design commands carrying expected aggregate versions.

Do not rely on `@OneToMany` as a promise that every bulk child update automatically protects the root version.

---

## 15. Persistence Context State After Bulk Queries: The "Two Truths" Problem

Example within the **same `EntityManager`**:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

// Java object is currently DRAFT.
System.out.println(order.getStatus());

int changed = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.id = :id
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 42L)
.executeUpdate();

// Managed entity may STILL be DRAFT.
System.out.println(order.getStatus());
```

The database row was updated in the current transaction, yet JPA may not update the already-managed Java object accordingly.

### 15.1. Why Doesn't JPA Automatically Sync All Managed Entities?

Bulk queries can update thousands of rows under complex conditions. JPA does not execute them as an entity-by-entity loop, so it does not automatically locate and update every object already sitting in the persistence context.

The specification recommends executing bulk operations in a **fresh persistence context** or **before finding/loading potentially affected entities**, avoiding divergence between managed state and the database.

### 15.2. Subsequent Risk: Dirty Checking Overwriting Bulk Results

Suppose `order` is managed with:

```text
status = DRAFT
version = 5
```

Bulk changes DB to:

```text
status = EXPIRED
version = 5
```

Later, code edits another field on `order` and flushes. Because version did not change, a SQL update from stale state can produce unexpected data depending on dirty fields, update strategy, and provider.

Never use stale managed entities to continue a transaction as though the bulk query updated them in memory.

### 15.3. Does Calling `find()` Again Guarantee Fetching the Fresh Row?

Do not assume:

```java
PurchaseOrder again = em.find(PurchaseOrder.class, 42L);
```

will force a fresh `SELECT` from the DB. If the entity already resides in the identity map, `find` can return **the same old managed instance**.

To observe the new database state, use a fresh context or appropriate refresh; see the next section.

---

## 16. The `flush → bulk query → clear` Flow

When managed edits and bulk updates must be combined in one unit of work, a common flow is:

```java
em.flush(); // Synchronize pending managed entity changes.
int affected = em.createQuery(jpql)
        .setParameter("status", newStatus)
        .executeUpdate();
em.clear(); // Detach managed entities to avoid using stale state.
```

Three operations address three distinct concerns:

| Operation | Purpose |
|---|---|
| `em.flush()` | Pushes pending managed changes to the database transaction before the bulk query. |
| `executeUpdate()` | Runs bulk update/delete over matching rows. |
| `em.clear()` | Detaches managed entities so they are no longer treated as synchronized with the DB after bulk. |

### 16.1. Critical Point: `clear()` Can Lose Pending Changes

```java
PurchaseOrder a = em.find(PurchaseOrder.class, aId);
a.cancel();

// Very dangerous if not yet flushed:
em.clear();
```

`em.clear()` detaches all managed entities. Unflushed pending changes **are not automatically saved just because clear is called**.

That is why, to preserve pre-bulk changes, you must intentionally call `flush()` **before** `clear()`.

### 16.2. `flush` Before Bulk Can Trigger Normal Callbacks

If there is a dirty managed `PurchaseOrder` before bulk, `em.flush()` can trigger `@PreUpdate` for those edits. This **does not contradict** the rule that bulk updates bypass callbacks.

Identify the source of each change clearly:

```text
Managed changes -- flush --> entity callbacks may run.

Bulk UPDATE -------- SQL --> no per-row bulk callbacks invoked.
```

### 16.3. `clear()` Affects Only the First-Level Persistence Context

`em.clear()` does not automatically clear entries in:

- JPA second-level cache.
- Spring application caches.
- Distributed Redis caches.
- HTTP caches.
- DTO caches.

Depending on the provider, bulk operations may have specific invalidation policies, yet **never assume every cache in the system is synchronized**. When needed, call `EntityManagerFactory.getCache().evict(...)` or the appropriate tier's invalidation policy after assessing scope.

### 16.4. Be Careful with `clear()` Mid-Way Through Complex Use Cases

If the application holds managed entities and wants to continue calling domain methods after bulk, `clear()` detaches them.

This can cause:

- No more automatic dirty checking.
- Lazy association access errors outside an appropriate context.
- Re-`merge`ing graphs at the wrong time.
- Using stale detached objects unwittingly.

Thus a simpler option is sometimes **isolating the bulk operation in its own `EntityManager`/transaction** instead of inserting it mid-way through complex aggregate logic.

---

## 17. Using `refresh()` Instead of `clear()` When Only One Entity Is Needed

To synchronize one specific managed entity after bulk:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

em.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :expired WHERE o.id = :id"
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 42L)
.executeUpdate();

em.refresh(order);

System.out.println(order.getStatus()); // Reads post-refresh state.
```

`refresh` reloads entity state per persistence context/transaction/isolation semantics.

**However:**

- Unflushed local changes on the refreshed entity may be overwritten.
- `refresh` is not an automatic strategy for syncing thousands of entities.
- If a bulk DELETE removed the row, `refresh` on the old object is inappropriate for "reading new state"; it can throw `EntityNotFoundException` or similar.
- Transaction isolation governs visible data.
- `refresh` can cascade if the mapping includes `CascadeType.REFRESH`, affecting related entities.

`clear` and `refresh` serve different purposes; pick the tool based on the **scope of entities needing synchronization**.

---

## 18. `FlushModeType.AUTO` Does Not Solve Post-Bulk Stale State

JPA has two common flush modes:

- `FlushModeType.AUTO`.
- `FlushModeType.COMMIT`.

Under `AUTO`, the provider ensures managed edits that could affect query execution are visible per specification rules; the provider may flush as needed.

However, **that does not mean** after a bulk query the provider automatically updates affected managed entities.

Two different directions:

```text
Before query:
  Managed changes -> database visibility for query.

After bulk query:
  Database changes -> already-loaded managed entities?
                     Auto-synchronization is NOT guaranteed.
```

When correctness depends on ordering:

```java
em.flush();
query.executeUpdate();
em.clear();
```

makes intent explicit.

Do not use `FlushModeType.COMMIT` as a workaround to avoid callbacks/cascades or skip understanding state; it only affects flush timing, not bulk DML semantics.

---

## 19. `CriteriaUpdate` and `CriteriaDelete` Are Also Bulk DML

Some developers think that using the Criteria API makes the provider "understand entities" and automatically run callbacks/cascades. **False.**

`CriteriaUpdate` and `CriteriaDelete` were introduced in JPA 2.1 to build bulk DML via the Criteria API.

### 19.1. `CriteriaUpdate`

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaUpdate;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> order =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.EXPIRED);
update.set("updatedAt", now);

update.where(
    cb.and(
        cb.equal(order.get("status"), OrderStatus.DRAFT),
        cb.lessThan(
            order.<LocalDateTime>get("expiresAt"),
            now
        )
    )
);

int changed = em.createQuery(update).executeUpdate();
```

This is a **bulk update**, even though `CriteriaUpdate` uses type-safe constructs.

It still:

- Bypasses `@PreUpdate`/`@PostUpdate` for bulk rows.
- Does not cascade persistence operations.
- Does not auto-check/increment `@Version`.
- Does not synchronize existing managed instances with the database.

### 19.2. `CriteriaDelete`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> order =
    delete.from(PurchaseOrder.class);

delete.where(
    cb.equal(order.get("status"), OrderStatus.EXPIRED)
);

int count = em.createQuery(delete).executeUpdate();
```

Also a bulk delete: **does not invoke `@PreRemove`, cascade REMOVE, or orphanRemoval per entity**.

### 19.3. Manual Version in `CriteriaUpdate`

When version is `Long`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> order =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.EXPIRED);

update.set(
    order.<Long>get("version"),
    cb.sum(order.<Long>get("version"), 1L)
);

update.where(
    cb.and(
        cb.equal(order.get("id"), orderId),
        cb.equal(order.get("version"), expectedVersion),
        cb.equal(order.get("status"), OrderStatus.DRAFT)
    )
);

int changed = em.createQuery(update).executeUpdate();
```

Semantically identical to the JPQL compare-and-set in Section 12. Import the corresponding Criteria/Java types. `cb.sum` is not automatic `@Version` handling; the application **explicitly** added the version-update expression.

### 19.4. Criteria Does Not Replace Scope Review

Even with typed paths, Criteria does not automatically know which use cases require auditing, events, ownership, or soft deletes. Callback/cascade/version risks match those of JPQL bulk DML.

---

## 20. Bulk DML Syntax Limits: Do Not Write Arbitrary JOINs

In standard JPQL, bulk `UPDATE`/`DELETE` has **one target entity** in the FROM/UPDATE clause. You cannot directly write arbitrary JOINs like in a `SELECT` query:

```sql
-- Not portable JPQL bulk UPDATE:
UPDATE PurchaseOrder o JOIN o.lines l
SET o.status = :status
WHERE l.quantity > 10
```

If conditions depend on an association, use a **subquery** in `WHERE` when appropriate:

```java
int changed = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :review
    WHERE o.status = :draft
      AND EXISTS (
          SELECT l.id
          FROM OrderLine l
          WHERE l.order = o
            AND l.quantity > :threshold
      )
    """
)
.setParameter("review", OrderStatus.CANCELLED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("threshold", 10)
.executeUpdate();
```

This is a predicate syntax example; domain-wise, transitioning to `CANCELLED` may need a different business process. **Subqueries in `WHERE` do not make callbacks/cascades/versions run automatically**.

### 20.1. Do Not Expect `JOIN FETCH` for Bulk UPDATE

`JOIN FETCH` is a tool for loading associations in select queries. It cannot turn a bulk UPDATE into loading a graph and processing each entity.

### 20.2. Use Native SQL When Dialect-Specific DML Syntax Is Needed

Some RDBMSs support:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
FROM order_lines
WHERE ...
```

or `DELETE ... USING`, CTEs, `RETURNING`. These are **SQL dialect-specific**; when needed, use native queries/JDBC while still designing callbacks/cascades/versions and caching according to bulk DML principles.

---

## 21. Native SQL UPDATE/DELETE: Even Further from the Entity Lifecycle

Example:

```java
int changed = em.createNativeQuery(
    """
    UPDATE purchase_orders
    SET status = ?,
        row_version = row_version + 1,
        updated_at = ?
    WHERE id = ?
      AND row_version = ?
    """
)
.setParameter(1, "EXPIRED")
.setParameter(2, now)
.setParameter(3, orderId)
.setParameter(4, expectedVersion)
.executeUpdate();
```

Because this is raw SQL:

- Uses actual table/column names.
- Does not use automatic JPA enum mapping like JPQL's `o.status`; e.g., passes `"EXPIRED"` per the `VARCHAR` schema.
- Does not invoke lifecycle callbacks.
- Does not cascade entity operations.
- Does not auto-synchronize the first-level cache.
- Version must be handled by SQL/caller if optimistic discipline is desired.

### 21.1. DB Triggers Still Run

If the database has an audit trigger running after UPDATE/DELETE, native SQL can fire the trigger under database rules. However, audits written by DB triggers do not necessarily match events emitted in `@PostUpdate` or domain methods.

### 21.2. Native Query `executeUpdate` Count

With native SQL, the returned count follows JDBC/database semantics for the statement. Do not equate **affected parent rows** with child rows deleted by DB cascades or business entities receiving events.

### 21.3. Native SQL Can Bypass Schema-Level Abstractions

JPQL UPDATE works on the entity model/attribute names and can be translated differently by the provider for inheritance mappings. Native SQL hits actual tables directly, so when an entity spans multiple tables (`JOINED` inheritance, secondary tables), a single native UPDATE may **fail to update all related state** as the developer imagined.

Native queries are an intentional database choice, not a "better default" path for every write.

---

## 22. Spring Data JPA `@Modifying`: A Common Trap

In a Spring Data JPA application, a repository might declare:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying
    @Query("""
        UPDATE PurchaseOrder o
        SET o.status = :expired
        WHERE o.status = :draft
          AND o.expiresAt < :now
        """)
    int expireDrafts(
        @Param("draft") OrderStatus draft,
        @Param("expired") OrderStatus expired,
        @Param("now") LocalDateTime now
    );
}
```

This is still a **JPQL bulk UPDATE**, even though the method lives in a Spring Data repository.

### 22.1. What `@Modifying` Does Not Change

- Does not run `@PreUpdate` per row.
- Does not invoke the `expire()` domain method.
- Does not apply JPA cascade remove/`orphanRemoval`.
- Does not auto-bump `@Version`.
- Does not automatically update loaded managed instances.

### 22.2. `flushAutomatically` and `clearAutomatically`

Spring Data JPA provides options:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.status = :draft
    """)
int expireAllDrafts(
    @Param("draft") OrderStatus draft,
    @Param("expired") OrderStatus expired
);
```

General meaning:

- `flushAutomatically = true`: flush the persistence context before the modifying query.
- `clearAutomatically = true`: clear the persistence context after the modifying query.

They help manage stale state in certain cases. **They do not turn a bulk query into an entity-lifecycle update.**

An appropriate transaction boundary is required, such as a `@Transactional` service. Clearing can detach prior objects, affecting code running after the repository call.

### 22.3. Repository Delete Methods Can Have Different Semantics

In Spring Data JPA, normal entity-by-entity deletion and batch/bulk query deletion are not always identical:

- Deleting via `EntityManager.remove`/per entity: goes through lifecycle/cascades per mapping.
- A bulk repository delete/query: bypasses per-entity lifecycle.

Never deduce from a method name containing `delete` that every operation runs `@PreRemove`; check the specific implementation and API.

---

## 23. Soft Delete, `@PreRemove`, and Auditing: Business Consequences

An accounting system has a rule: **paid orders must never be hard-deleted**. Normally the service has a domain guard:

```java
public void deleteDraftOrder(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        return;
    }

    if (order.getStatus() != OrderStatus.DRAFT) {
        throw new IllegalStateException(
            "Cannot delete order outside DRAFT status"
        );
    }

    em.remove(order);
}
```

A bulk query:

```java
em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.id = :id"
)
.setParameter("id", orderId)
.executeUpdate();
```

bypasses the service guard if invoked elsewhere.

**Consequence:** critical data-retention rules must not live solely in callbacks or one service path if the application also has bulk/native DML, migrations, standalone jobs, or other DB writers.

### 23.1. Defense Layers to Consider

- Domain methods/application commands guarding normal workflows.
- Query predicates restricting status for bulk operations.
- Database constraints for DB-enforceable invariants.
- Permissions controlling who may run DML.
- Audit logs/outbox designed across both managed and bulk paths.
- Retention/soft-delete policies in the data architecture.
- Integration tests covering both execution paths.

### 23.2. Provider-Specific Soft Delete Annotations May Not Apply to Bulk

Some ORMs offer extensions turning entity `remove` into SQL UPDATEs or filtering soft-deleted entities.

Do not assume a JPQL/native bulk `DELETE` is automatically rewritten like `em.remove(entity)` across all providers/versions. Verify extension semantics and generated SQL.

### 23.3. Bulk Soft Delete Must Explicitly Protect Audit Fields and Version

Example:

```java
int affected = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :cancelled,
        o.updatedAt = :now,
        o.version = o.version + 1
    WHERE o.status = :draft
    """
)
.setParameter("cancelled", OrderStatus.CANCELLED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.executeUpdate();
```

Setting `updatedAt`, bumping version, and filtering status are **explicit responsibilities** of the query. If `cancelledBy`, `cancelReason`, audit events, or permissions are also needed, add matching data and logic; the query above is only a starting point.

---

## 24. Domain Events, Outbox, and Callbacks Do Not Replace Transactional Messaging

If an entity has `@PostUpdate` or a listener to emit events, bulk updates do not call that listener for each modified row. Thus a bulk job:

```java
UPDATE PurchaseOrder o SET o.status = :expired WHERE ...
```

will **not automatically emit 15,000 domain events** simply because the managed entity path has a listener.

### 24.1. Risks of Auditing Only in Callbacks

Suppose a system has:

```text
@PreUpdate  -> update updatedAt
@PostUpdate -> log event
@PreRemove  -> validate certain rules
```

A bulk query can:

- Change `status` without updating `updatedAt`.
- Skip emitting callback-based events.
- Bypass callback validations.
- Leave reporting or other caches unaware of changes.

If auditing is mandatory, the system must control **all write paths**, not just JPA managed entity updates.

### 24.2. Transactional Outbox Can Fit

One design:

```text
DB Transaction:
  1. Identify set of orders to modify.
  2. UPDATE the orders.
  3. INSERT corresponding outbox messages.
  4. COMMIT both data and outbox.

Separate Worker:
  5. Read outbox.
  6. Publish messages idempotently.
  7. Mark as published.
```

However, for a bulk query changing thousands of rows, **one event per row** does not emerge automatically from `executeUpdate()`. Pick a compatible ID-capture and snapshot strategy, such as:

- Selecting target IDs and preserving scope via transactions/locking.
- Using DB-appropriate staging tables/batch IDs.
- Using database-specific `UPDATE ... RETURNING` or CTEs if supported.
- Emitting a **batch-level event** if consumers only need "batch finished" and can query by version/snapshot.

Do not create outbox rows post-commit assuming they will definitely be written; if outbox records must stay atomic with DB mutations, write them in the **same transaction** or use an equivalent reliable mechanism.

### 24.3. Side Effects Outside the DB Are Not Rolled Back Automatically

Calling email/HTTP before commit:

```java
externalClient.notifyExpiredOrders(...);
tx.commit();
```

can send notifications even if commit fails. Bulk DML does not solve this; the use case needs outbox/idempotency/compensation depending on system requirements.

---

## 25. Proper Transaction Handling for Bulk DML

Bulk UPDATE/DELETE must run inside an **appropriate transaction**.

### 25.1. Resource-Local Example

```java
public int expireOrders(
        EntityManagerFactory emf,
        LocalDateTime now
) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        int affected = em.createQuery(
            """
            UPDATE PurchaseOrder o
            SET o.status = :expired,
                o.updatedAt = :now,
                o.version = o.version + 1
            WHERE o.status = :draft
              AND o.expiresAt < :now
            """
        )
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("draft", OrderStatus.DRAFT)
        .setParameter("now", now)
        .executeUpdate();

        tx.commit();
        return affected;
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Advantage of this example: each job creates a fresh `EntityManager` with no pre-existing managed graph before bulk. After commit, the `EntityManager` closes, leaving no stale managed entities for subsequent use cases.

### 25.2. JTA/Spring

In JTA or Spring-managed transaction environments, never call `em.getTransaction().begin()` on a JTA `EntityManager`; use container/framework-managed transaction boundaries.

Spring example:

```java
@Service
public class OrderExpirationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int expire(LocalDateTime now) {
        return em.createQuery(
            """
            UPDATE PurchaseOrder o
            SET o.status = :expired,
                o.updatedAt = :now,
                o.version = o.version + 1
            WHERE o.status = :draft
              AND o.expiresAt < :now
            """
        )
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("draft", OrderStatus.DRAFT)
        .setParameter("now", now)
        .executeUpdate();
    }
}
```

Example assumes Spring `@Service`, `@Transactional`, and JPA `@PersistenceContext`/`EntityManager` imports. Transactional advice must actually apply when the method is called; do not treat self-invocation via `this` in standard proxy mode as a new transaction boundary.

**Distinguish** method return from interceptor commit: commit can fail **after the method body has returned**. Callers must not declare success solely from the count before the transaction completes.

---

## 26. Bulk UPDATE Alongside Dirty Managed Entities: Execution Order Matters

Suppose:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);
order.cancel(); // Pending managed change.

em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.id = :id
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 42L)
.executeUpdate();

tx.commit();
```

You have **two sources of mutation** on the same row:

1. `order.cancel()` mutates managed state (likely written at flush).
2. Bulk UPDATE mutates DB state directly.

Depending on flush timing, the provider may flush the managed edit before the query; after the query, the entity may still carry the state set earlier. Subsequent steps or the final flush can produce surprising results if code edits the entity again.

### 26.1. Do Not Let Query Ordering Decide Business Rules by Accident

If business intent is "cancel the order", choose **one primary write path** rather than calling `cancel()` and bulk-setting `EXPIRED` on the same ID within one unit of work.

If a managed workflow is followed by a batch update on a **different entity set**, you can:

```java
em.flush();
int affected = em.createQuery(...).executeUpdate();
em.clear();
```

and avoid keeping old managed objects for further edits.

### 26.2. If Synchronizing One Specific Entity Is Mandatory

After bulk you can do:

```java
em.refresh(order);
```

but this **discards unsaved local state** on the refreshed entity and can trigger refresh cascades. Be intentional about state loss and transaction isolation.

### 26.3. Why Not "Let Flush Handle It Automatically"?

`FlushModeType.AUTO` and providers give query-visibility guarantees, yet they do not replace distinguishing:

- Which fields were modified in managed objects.
- Which fields were modified by the bulk query in the database.
- Whether versions were bumped properly.
- Which objects remain managed vs. need reloading.

Explicit transaction boundaries without mixing write paths are usually easier to maintain than relying accidentally on flush order.

---

## 27. Bulk DELETE and Second-Level Cache

JPA's **first-level cache** is the persistence context bound to the `EntityManager`. It holds managed entity instances by identity.

A **second-level cache** may be configured by the provider and deployment, typically shared across `EntityManager`s.

### 27.1. Deleting Database Rows While Objects Remain in Context

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);

em.createQuery(
    "DELETE FROM PurchaseOrder o WHERE o.id = :id"
)
.setParameter("id", 42L)
.executeUpdate();

// The order variable still points to the old Java object.
```

Never treat `em.contains(order)` or old field values as proof the row still exists. JPA does not automatically put that object into `REMOVED` state under the `em.remove` lifecycle just because of a bulk DELETE.

### 27.2. Cache Invalidation Policies

Some providers handle/invalidate specific cache regions for bulk queries they recognize. Extent and timing should not be assumed as universal guarantees for:

- Native SQL UPDATE/DELETE.
- Cross-application writes.
- Custom application caches.
- Distributed caches.
- DTO/materialized report caches.

If correctness depends on caching, define an explicit invalidation strategy and write integration tests.

Factory-level JPA API:

```java
em.getEntityManagerFactory()
  .getCache()
  .evict(PurchaseOrder.class);
```

can evict cache entries for an entity type if caching is used. It is a tool, not a replacement for context management, and does not automatically handle caches outside JPA.

### 27.3. Do Not Call `clear` Thinking Every System Memory Layer Is Clean

`em.clear()` only detaches managed entities in the current persistence context. It does not wipe DTOs already handed to callers, objects in HTTP sessions, or distributed caches.

---

## 28. Performance: Why Bulk DML Is Attractive, and the Price Paid

### 28.1. Managed Loop

```java
for (PurchaseOrder o : orders) {
    o.expire();
}
```

Costs may include:

- `SELECT` loading each entity and needed associations.
- Persistence context memory.
- Dirty checking.
- Callback invocations.
- Optimistic version checks.
- Multiple `UPDATE`s, though JDBC batching reduces round trips.

In exchange, object lifecycle semantics are preserved.

### 28.2. Bulk DML

```java
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE ...
```

Common advantages:

- Set-based operation directly in the database.
- Little need to load entities.
- Low Java heap memory usage.
- Can leverage indexes and the SQL optimizer.
- Suitable for large datasets when per-entity lifecycle behavior is unneeded.

Trade-offs:

- No callbacks.
- No JPA cascades/orphan removal.
- No automatic `@Version`.
- Stale persistence context/caches.
- Harder to generate per-row domain events.
- Requires managing concurrency/isolation and SQL constraints directly.

### 28.3. Do Not Assume Bulk Is Always Faster in Every Case

A very broad UPDATE can:

- Hold locks across many rows.
- Cause deadlocks or timeouts.
- Grow transaction logs/WAL.
- Create replication pressure.
- Fire heavy database triggers.
- Contend with online requests.
- Cause index updates/fragmentation.

When processing millions of rows, plan batch sizes, transaction lengths, lock strategies, indexes, and rollback/retries. Splitting across multiple transactions can break use-case atomicity; only do so when business rules allow partial processing.

---

## 29. Multi-Tenant Scope: Special Risk of Bulk UPDATE/DELETE

Suppose the table has `tenant_id` and the entity has `tenantId`.

A bulk query:

```java
em.createQuery(
    """
    DELETE FROM PurchaseOrder o
    WHERE o.status = :expired
    """
).executeUpdate();
```

can affect multiple tenants if framework/security filters do not apply as the author assumed.

Define **tenant filtering as part of the query contract**:

```java
int affected = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired
    WHERE o.tenantId = :tenantId
      AND o.status = :draft
    """
)
.setParameter("tenantId", tenantId)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("expired", OrderStatus.EXPIRED)
.executeUpdate();
```

`tenantId` is a hypothetical attribute in an extended multi-tenant model, absent from the Section 5 demo `PurchaseOrder`.

Depending on multi-tenancy approach and provider, automatic tenant filters or database row-level security may exist, yet **never rely on the assumption** that every entity-select extension/filter definitely protects native/bulk DML. Inspect actual SQL and database access rights.

### 29.1. Data Safety Starts with Blast Radius

Before running a destructive query, know upfront:

- Tenant scope.
- Status/age predicates.
- Maximum expected affected count.
- Dependent FK graph.
- Audit/retention requirements.
- Who is authorized to run the job.
- How to roll back or recover if conditions were wrong.

Callbacks, cascades, and versions are only part of the overall evaluation.

---

## 30. A Two-Phase Strategy for Both Bulk Efficiency and Auditing

Some problems want:

1. Faster execution than loading tens of thousands of entities.
2. Still recording every modified ID.

One approach:

```text
Transaction:
  - Identify target IDs with exact conditions.
  - Record batch marker / audit scope.
  - UPDATE those IDs with matching preconditions.
  - Write outbox/audit rows for actually affected IDs.
  - COMMIT.
```

However, concurrency must be accounted for.

### 30.1. Why Doesn't `SELECT` IDs Then `UPDATE` Always Guarantee the Same Set?

Between:

```sql
SELECT id FROM purchase_orders WHERE status = 'DRAFT';
```

and:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE status = 'DRAFT';
```

another transaction may change an order's status. The previously fetched ID list may not match the set actually updated.

For reliable per-row auditing, design transaction isolation/locking or use a compatible DB mechanism returning affected IDs (`RETURNING`, table-valued output, staging tables, etc.).

### 30.2. Checking Count Alone Is Not Enough for Per-Row Auditing

`executeUpdate() == 500` does not tell you **which 500 order IDs** changed. It only gives an affected count for the query. If the system requires events with per-row old/new state, build a deliberate ID-capture and snapshot mechanism.

### 30.3. Evaluating Database Triggers as an Option

A database trigger can log an audit row on every SQL UPDATE, including bulk. Benefit: covers write paths outside JPA too. Trade-offs: logic lives in the DB, harder deployments/migrations, transaction log overhead, and semantics may differ from entity/domain events.

Triggers are not always necessary; however, if the requirement is auditing **all DB changes regardless of source**, relying solely on JPA callbacks is insufficient.

---

## 31. When Should You Use `em.remove` Instead of Bulk DELETE?

Compare both options side by side.

| Question | Prefer Managed Remove When | Bulk DELETE May Fit When |
|---|---|---|
| Need `@PreRemove`/`@PostRemove`? | Yes. | No; or another audit/validation mechanism exists. |
| Need `CascadeType.REMOVE`? | Yes. | Handling children/DB FKs explicitly and appropriately. |
| Need `orphanRemoval`? | Yes, children depend on lifecycle. | Not relying on orphanRemoval for the job. |
| Need per-entity optimistic version checks? | Yes, supported by JPA lifecycle. | Putting version in `WHERE` explicitly or using other locking. |
| Dataset size | Small/moderate, or requires per-row logic. | Large, simple predicate-based operation. |
| Per-row domain events | Yes. | Outbox/trigger design captures affected rows. |
| SQL/database constraints | Must obey. | Must obey. |
| Current managed context | Many entities already loaded for processing. | Best in a fresh context or before loading affected entities. |

### 31.1. Financial Data Should Usually Not Be Hard-Deleted

For payments, invoices, accounting ledgers, transaction lists, or records requiring reconciliation, `DELETE` may be inappropriate whether managed or bulk. Instead use:

- Business status transitions.
- Policy-driven soft deletes.
- Archival with retention periods.
- Refunds/reversing journal entries instead of deleting history.

Cascades are not the tool for deciding data deletion rights.

---

## 32. When Should You Use Managed Update Instead of Bulk UPDATE?

Especially suitable when:

- The entity has a complex state machine: `DRAFT → PAID → REFUNDED`.
- Domain methods emit events or enforce invariants.
- Callbacks update critical metadata.
- Multiple entities in an aggregate must update consistently.
- Optimistic locking must validate expected versions per command.
- You need exact **per-entity failure** details.
- Orders/records have associated external actions.
- The dataset is small enough for per-entity processing with reasonable batching.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

order.expire(); // Guards DRAFT.

em.flush();     // Dirty checking, callbacks, @Version.
```

If the requirement is simply "expire all overdue `DRAFT` orders" with simple invariants, bulk can be cleaner, provided status, version, auditing, and consistency are encoded by design.

---

## 33. Testing Callbacks: How Managed Differs from Bulk

Do not test only that a bulk update returns the right `executeUpdate()` count. Test **what does not happen**, because developers easily misunderstand those omissions.

### 33.1. Conceptual Callback Test Listener

A test-only listener can be configured:

```java
public class OrderLifecycleProbe {

    public static final AtomicInteger updates =
            new AtomicInteger();

    public static final AtomicInteger removes =
            new AtomicInteger();

    @PreUpdate
    public void beforeUpdate(PurchaseOrder order) {
        updates.incrementAndGet();
    }

    @PreRemove
    public void beforeRemove(PurchaseOrder order) {
        removes.incrementAndGet();
    }
}
```

Entity declaration:

```java
@EntityListeners(OrderLifecycleProbe.class)
@Entity
public class PurchaseOrder {
    // ...
}
```

**This is only a test fixture example:** mutable static variables are unsuitable for production auditing, offer no isolation across parallel tests, and JPA callbacks firing before transaction commit are not equivalent to durable events.

### 33.2. Managed Update Test

Pseudocode:

```java
OrderLifecycleProbe.updates.set(0);

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order =
            em.find(PurchaseOrder.class, knownDraftOrderId);

    order.expire();
    em.flush();

    assertEquals(1, OrderLifecycleProbe.updates.get());

    tx.rollback(); // Leave DB fixture unchanged.
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}
```

In an isolated fixture, `@PreUpdate` is expected when the entity is dirty and flush executes the update.

### 33.3. Bulk Update Test

```java
OrderLifecycleProbe.updates.set(0);

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    int affected = em.createQuery(
        """
        UPDATE PurchaseOrder o
        SET o.status = :expired
        WHERE o.id = :id
          AND o.status = :draft
        """
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("draft", OrderStatus.DRAFT)
    .setParameter("id", knownDraftOrderId)
    .executeUpdate();

    assertEquals(1, affected);
    assertEquals(0, OrderLifecycleProbe.updates.get());

    tx.rollback();
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}
```

The test assumes the transaction has no other dirty managed entities triggering callbacks. Never run tests on a shared database with concurrent threads/tasks and conclude bulk callbacks ran just because a static counter changed.

**Point to prove:** a bulk update by itself does not invoke JPA callbacks for modified rows.

---

## 34. Integration Test: Bulk Query Does Not Auto-Increment `@Version`

A test with a numeric version:

```java
@Test
void bulkUpdateDoesNotAutomaticallyIncrementVersion() {
    Long id = knownDraftOrderId;

    EntityManager initial = emf.createEntityManager();
    Long before;
    try {
        PurchaseOrder order =
                initial.find(PurchaseOrder.class, id);
        before = order.getVersion();
    } finally {
        initial.close();
    }

    EntityManager work = emf.createEntityManager();
    EntityTransaction tx = work.getTransaction();

    try {
        tx.begin();

        int count = work.createQuery(
            """
            UPDATE PurchaseOrder o
            SET o.status = :expired
            WHERE o.id = :id
            """
        )
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("id", id)
        .executeUpdate();

        assertEquals(1, count);
        tx.commit();
    } finally {
        if (tx.isActive()) tx.rollback();
        work.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        PurchaseOrder reloaded =
                verify.find(PurchaseOrder.class, id);

        assertEquals(OrderStatus.EXPIRED, reloaded.getStatus());
        assertEquals(before, reloaded.getVersion());
    } finally {
        verify.close();
    }
}
```

Conditions for a clear conclusion:

- Test uses an isolated fixture with no other transaction updating the same row.
- Query **does not `SET` version**.
- Re-reads in a fresh context after commit.
- No database triggers or custom provider extensions alter version outside specification.
- If second-level cache is enabled, confirm provider invalidation or read directly from the database in verification to avoid cache staleness.

This is an **illustrative integration test**, not advice to disable `@Version`. It demonstrates why bulk operations can break optimistic locking discipline unless version logic is added.

### 34.1. Test with Manual Version Bump

```java
@Test
void bulkUpdateWithExpectedVersionRejectsStaleVersion() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        int count = em.createQuery(
            """
            UPDATE PurchaseOrder o
            SET o.status = :expired,
                o.version = o.version + 1
            WHERE o.id = :id
              AND o.version = :expected
              AND o.status = :draft
            """
        )
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("draft", OrderStatus.DRAFT)
        .setParameter("id", knownDraftOrderId)
        .setParameter("expected", staleVersion)
        .executeUpdate();

        assertEquals(0, count);
        tx.rollback();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

`staleVersion` is a test fixture value (a known outdated version), not a JPA-provided variable. In another test, supply the current expected version and assert `count == 1` and version incremented by one.

### 34.2. Testing Real Conflict with Two `EntityManager`s

A stronger test:

1. T1 loads entity at version 5.
2. T2 runs bulk UPDATE **with version bump**, committing version 6.
3. T1 modifies the managed entity and attempts flush/commit at version 5.
4. Expect an optimistic locking conflict per provider/transaction semantics.
5. Roll back T1, close context, re-read database.

If T2 does not bump version, the test may show T1's update succeeding unexpectedly; that is why version discipline is needed when mixing bulk and managed writes.

---

## 35. Integration Test: Bulk DELETE Does Not Execute Cascade/Remove Callbacks

With the FK from the Section 5 schema:

```java
@Test
void bulkDeleteParentWithLinesHitsForeignKey() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        int deleted = em.createQuery(
            """
            DELETE FROM PurchaseOrder o
            WHERE o.id = :id
            """
        )
        .setParameter("id", orderIdWithLines)
        .executeUpdate();

        // Depending on DB, constraints may be checked at
        // executeUpdate or commit.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();

        // In this fixture, FK lacks ON DELETE CASCADE
        // so a constraint error is the expected outcome.
        // Test framework should assert exception at proper boundary.
        throw ex;
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

The snippet illustrates the flow hitting an FK error, **not yet a complete test assertion**. A real integration test should:

- Create an order with at least one referencing line.
- Attempt to bulk-delete the parent.
- Assert the error at `executeUpdate()` or `commit()` per DB constraint timing.
- Roll back/clean up.
- Confirm rows still exist.
- Compare with `em.remove(order)` on a similar fixture, where `REMOVE` cascade deletes lines cleanly.

Do not claim every RDBMS throws at the exact same line of code; some constraints may be checked deferred.

### 35.1. When the Database Has `ON DELETE CASCADE`

Another test can confirm bulk DELETE on the parent deletes children **in the database** while **not calling JPA child `@PreRemove`**. Isolate caches/contexts and listener probes so DB cascade is not confused with JPA cascade.

---

## 36. Common Mistakes When Using Bulk UPDATE/DELETE

| Symptom / Anti-Pattern | Cause | Resolution |
|---|---|---|
| Updating `status` via JPQL yet `@PreUpdate` does not run | Bulk update bypasses per-entity callbacks. | Set audit fields in DML or use managed update. |
| Deleting via `DELETE FROM Entity` yet `@PreRemove` does not run | Bulk delete does not call `em.remove` per entity. | Use managed remove when lifecycle is needed or design separate auditing. |
| `cascade=ALL` present yet bulk parent DELETE hits FK error | JPA REMOVE cascade does not run on bulk DELETE. | Delete children intentionally, use managed remove, or DB cascade per policy. |
| `orphanRemoval=true` present yet bulk FK UPDATE does not delete orphans | Orphan removal ties to entity relationship lifecycle. | Design explicit cleanup/bulk delete if truly required. |
| Row updated yet `@Version` stays unchanged | Bulk UPDATE does not auto-bump version. | Add version logic or choose managed path. |
| Managed transaction after bulk overwrites data | Version not bumped, stale object. | Manual version bump + `WHERE` version and context management. |
| `executeUpdate()==1` yet callback did not run | Row count is unrelated to callback count. | Never treat row count as per-entity lifecycle. |
| `executeUpdate()==0` and code concludes definite conflict | `WHERE` also has status/tenant/time predicates. | Distinguish not found, wrong status, and stale version per contract. |
| Setting `version = version + 1` on timestamp version | Version type is not numeric. | Pick policy fitting version type/provider. |
| Bulk query updates DB yet `em.find` returns old value | Persistence context identity map holds managed instance. | New context, `clear`, or deliberate `refresh`. |
| `em.clear` loses unsaved edits | `clear` detaches unflushed pending state. | Flush first or separate transactions/contexts. |
| Calling `refresh` after bulk DELETE fails | Row was deleted. | Do not refresh deleted entities; `clear`/new context. |
| Spring `@Modifying` assumed to be lifecycle-safe | Still a bulk query. | Evaluate callbacks/cascades/versions like JPQL DML. |
| `@Modifying(clearAutomatically=true)` detaches active objects | Clears entire persistence context. | Adjust transaction boundaries; do not keep old managed objects. |
| Native SQL UPDATE does not trigger entity listeners | Direct DB access skips JPA lifecycle. | Use callback-independent auditing or managed operations. |
| Database trigger runs while JPA callback does not | Two mechanisms at different layers. | Set accurate layer-specific audit expectations. |
| Bulk job emits no domain events | Events tied to domain methods/listeners do not fire. | Dedicated outbox/trigger/event logic for batches. |
| Bulk query modifies rows across multiple tenants | Scope predicate missing tenant. | Add tenant predicates/DB security to contract; test real SQL. |
| Root `@Version` unchanged on child bulk update | Child DML does not auto-bump root. | Define explicit aggregate concurrency policy. |
| Using JPQL `JOIN` in bulk UPDATE like SELECT | Bulk DML grammar is restricted. | Use `WHERE` subqueries or intentional native SQL. |
| Using JPQL entity name in native SQL | Confusing JPQL and SQL. | Native uses real table/column names. |
| Bulk DELETE by `PAID` status wipes history | Missing business/retention guards. | Soft delete/archive/domain policy. |
| Mistaking `executeUpdate` for commit | DML runs in transaction; commit can still fail. | Handle transaction boundaries and outcomes. |
| Relying solely on `@PreRemove` to block legal-data deletion | Bulk/native DML skips callbacks. | Add DB constraints/permissions/retention processes. |
| Bulk query modifies DB yet Redis/DTO cache stays stale | Clearing L1 does not handle application caches. | Invalidation/versioned cache strategy. |
| DB cascade count mismatches `executeUpdate` | Row count measures direct target, not all children. | Use DB auditing/metrics for total effects. |
| Bulk job updating millions of rows times out | Transaction/locks/logs too large. | Batch design and operational plan per invariants. |
| Query works on H2 yet differs in production | Native SQL/dialect/constraint timing differences. | Integration-test on production-like database. |

---

## 37. Review Process for a Modifying Query

Before approving an `UPDATE`/`DELETE` via `executeUpdate()`, ask in order.

### Step 1 — Is This Actually a Bulk Operation?

- `em.find` then mutate managed entity?
- `em.remove`?
- `createQuery("UPDATE ...")`?
- `CriteriaUpdate`/`CriteriaDelete`?
- Native SQL/JDBC?

The execution path dictates callback/cascade/version semantics.

### Step 2 — Which Callbacks Are Bypassed?

- `@PreUpdate`/`@PostUpdate`?
- `@PreRemove`/`@PostRemove`?
- Entity listeners supplying audit timestamps?
- Domain methods holding validations/state checks?

Do not merely inspect existing annotations; check **which business rules truly depend on them**.

### Step 3 — Are Cascades or Orphan Removal Needed?

- Does the parent have children?
- Does the FK have `ON DELETE CASCADE`?
- Are there dependent entities subject to retention?
- Do DB triggers participate?
- Must `em.remove` run per entity to preserve lifecycle?

### Step 4 — How Is `@Version` Handled?

- Can the bulk query modify rows concurrently in use by other managed transactions?
- Is numeric version incremented?
- Is an `expectedVersion` predicate needed?
- Does updating a child need to bump the root version?
- Is versioning consistent between bulk and managed paths?

### Step 5 — What About Persistence Context and Caches?

- Are affected entities already loaded in the current context?
- Are there pending changes needing `flush` first?
- Should we `clear`, `refresh`, or close the `EntityManager` after bulk?
- Are there second-level or other application caches needing invalidation?

### Step 6 — Transactions and Concurrency

- Is the query inside a valid transaction?
- Are tenant and status predicates right?
- Are snapshots/locks required across multiple statements?
- How are `count = 0` or partial counts interpreted?
- If commit fails, how do rollback and cleanup behave?

### Step 7 — Auditing and Operations

- Are per-row events required?
- Are outbox/triggers/backups in place?
- Is the data allowed to be hard-deleted?
- Are batch sizes, indexes, and lock durations appropriate?
- Do integration tests cover both managed and bulk paths?

This is not a QA checklist for the current repository, but a **technical design process for this lesson**, preventing a bulk DML statement from running cleanly while violating domain semantics.

---

## 38. Realistic Scenarios to Practice Evaluation

### Scenario A — Auto-Expiring DRAFT Orders

Requirement: move all overdue `DRAFT` orders to `EXPIRED`; per-row callbacks are unnecessary, yet version must increment and timestamp must update.

**Likely suitable choice:** JPQL bulk UPDATE with:

```sql
SET o.status = :expired,
    o.updatedAt = :now,
    o.version = o.version + 1
WHERE o.status = :draft
  AND o.expiresAt < :now
```

**Still needed:** audit/outbox if consumers must know each expired order; concurrency and time-boundary tests.

### Scenario B — Deleting Order and Lines, Requiring `@PreRemove` on Every Line

**Avoid:** bulk DELETE on the parent expecting `cascade=ALL` to handle it automatically.

**Better choice:** load the order and call `em.remove(order)` inside a transaction, ensuring proper cascade/ownership mapping and callback semantics.

If the set is huge and callbacks are mandatory, batch managed deletes or redesign the audit architecture—you cannot switch to bulk and demand all callbacks still fire.

### Scenario C — Updating a Product Price Under Concurrent Requests

If using bulk UPDATE without updating version, managed requests can overwrite the change. For one specific product, use `expectedVersion` in `WHERE` and bump version, or use a managed entity update.

**Insufficient:** checking version first with a `SELECT` and then running an unconditional bulk UPDATE.

### Scenario D — Bulk Deleting Inactive Users with Audit History

Hard deletion can break retention. Decide on soft-delete, anonymization, or archiving. `@PreRemove` is not the "last line of defense" if tools, migrations, or bulk jobs still have direct DB delete paths.

### Scenario E — `CriteriaUpdate` to Change Status

Even though built via the Criteria API, the operation remains bulk DML, **no different from JPQL UPDATE** regarding callbacks, cascades, and versions. Criteria type safety only assists query construction, not invoking Java domain logic.

### Scenario F — Bulk DELETE in a Database with `ON DELETE CASCADE`

Child rows can be deleted by the database. Yet `OrderLine.@PreRemove` does not run and managed `OrderLine`s in context can go stale. If auditing relies on JPA listeners, **do not treat DB cascade as an equivalent replacement**.

### Scenario G — Spring Data `@Modifying(clearAutomatically=true)`

After the update, earlier entities become detached; code after the repository call cannot assume dirty checking continues. Use separate command boundaries or reload in an appropriate context.

### Scenario H — Job Updates All Tenants Due to Missing Filter

Whether callbacks or versions are handled cannot save an overly broad UPDATE scope. Bulk DML requires scope predicates, execution permissions, safe rollouts, row counts, and audits.

### Scenario I — Report Wants "Which Orders Changed" After `executeUpdate()`

Row count gives only a quantity. To obtain an ID list, you need a target-retrieval mechanism with consistency/locking or dialect-specific SQL returning/output; you cannot deduce IDs from a single integer.

### Scenario J — Order Version Bumped When Child Was Bulk-Updated

If a business invariant spans both order and lines, bumping the root version when needed is a separate design decision. Updating only `OrderLine.quantity` does not automatically increment `PurchaseOrder.version` across all providers.

---

## 39. Self-Check Questions

**1. Does JPQL `UPDATE` invoke `@PreUpdate` on each modified entity?**

No. It is a bulk operation and does not pass through entity-by-entity lifecycle updates.

**2. Does `CriteriaUpdate` differ from JPQL bulk update regarding callbacks?**

No. It is also bulk DML and bypasses per-entity callbacks.

**3. Does `DELETE FROM PurchaseOrder` apply `CascadeType.REMOVE` down to `OrderLine`?**

No. Cascade REMOVE is a mechanism of entity remove operations, not bulk delete queries.

**4. With `orphanRemoval = true`, does bulk-updating `order_id = NULL` automatically delete children?**

No. Bulk SQL/JPQL does not trigger orphan removal like modifying managed associations.

**5. Is database `ON DELETE CASCADE` bypassed during bulk DELETE?**

No. That is a database constraint; SQL DELETE can trigger DB cascades. It **does not trigger JPA callbacks**.

**6. Does bulk UPDATE auto-increment `@Version`?**

Not under the automatic optimistic locking mechanism of managed entities. Add explicit version logic to the bulk query if needed.

**7. What is the common way to protect a bulk UPDATE with a numeric version?**

`WHERE id = :id AND version = :expected` along with `SET version = version + 1`; check the affected count.

**8. Does `executeUpdate() == 0` always mean an optimistic lock conflict?**

No. The row might not exist or might fail status/tenant/time predicates.

**9. After a bulk UPDATE, do already-loaded managed entities update their fields automatically?**

Not guaranteed. They may be stale; use a fresh context/`clear`/`refresh` appropriately.

**10. Why is `flush()` needed before `clear()`?**

Because `clear()` detaches managed entities, risking that unflushed pending changes are never written.

**11. Does re-running `em.find` with the same ID after a bulk query guarantee selecting fresh DB data?**

No. If the entity is already in the persistence context, JPA can return the old managed instance.

**12. Can `@PreUpdate` still run in a transaction containing a bulk UPDATE?**

Yes, if separate managed entity edits are flushed. However, that callback is **not invoked by the bulk UPDATE for every row**.

**13. Is bulk DELETE always faster than managed removal?**

No guarantee. It typically cuts object work yet can cause heavy lock, transaction log, FK, or trigger overhead.

**14. Should bulk DELETE be used for paid invoices?**

Evaluate retention, auditing, and deletion permissions. Many systems must retain history or soft-delete/reverse transactions.

**15. Does `@Version` on `PurchaseOrder` auto-increment when `OrderLine` is bulk-updated?**

No. A dedicated aggregate concurrency policy is needed.

**16. Does Spring Data `@Modifying` make entity lifecycle callbacks run?**

No, if the method is a JPQL/native bulk modifying query.

**17. What does `@Modifying(flushAutomatically=true, clearAutomatically=true)` solve?**

It flushes pending changes before and clears the persistence context after the modifying query, but does not provide automatic callbacks, cascades, or optimistic locks.

**18. Why can auditing built solely on `@PostUpdate` miss data?**

Because bulk/native DML and other DB writers do not run JPA listeners for those rows.

**19. To know the ID of every affected row, is `executeUpdate` enough?**

No. It returns a count, not a list of IDs; design ID retrieval/DB returning/auditing with consistency.

**20. Why can't you declare commit succeeded solely from `executeUpdate`'s result?**

Because the transaction can still roll back or fail at commit. Durable outcomes are confirmed only at the transaction boundary.

**21. Does bulk UPDATE allow `JOIN FETCH` directly like `SELECT`?**

No. Bulk DML has its own grammar; use subqueries in `WHERE` or native SQL when needed.

**22. Why doesn't manual version updating guarantee domain invariants?**

Because bumping version does not invoke business methods, run callbacks, or handle cascades/audits automatically.

**23. What risks does calling `refresh` after a bulk update carry?**

It can overwrite pending local edits, cascade `REFRESH`, and is subject to transaction isolation.

**24. How does bulk DELETE affect the second-level cache?**

Depends on provider/configuration; never assume all caches synchronize automatically. Define an explicit invalidation policy.

**25. When is entity-by-entity updating better than bulk?**

When domain methods, callbacks, cascades, per-entity version checks, and real event semantics are needed.

---

## 40. Summary: The Difference Lies in Semantics, Not Just SQL

When calling `em.remove(managedEntity)` or modifying a managed entity, JPA manages object lifecycles, callbacks, cascades, and optimistic locking based on `@Version`.

When using **JPQL bulk UPDATE/DELETE, `CriteriaUpdate`/`CriteriaDelete`, or native SQL DML**, data is modified directly in the database by condition:

```text
                       Managed entity path       Bulk DML path
                       -------------------       -------------
Domain methods         Can be called             Not auto-called
@PreUpdate/@PostUpdate Per entity lifecycle      Not run for bulk rows
@PreRemove/@PostRemove Per entity lifecycle      Not run for bulk rows
Cascade REMOVE         Via em.remove             Not applied
orphanRemoval          Via managed relation      Not applied
@Version               Managed by JPA            Add to query manually if needed
Persistence context    Tracks managed state      Can become stale
DB constraints         Still enforced            Still enforced
DB triggers            Per actual SQL            Per actual SQL
Transaction            Requires proper boundary  Requires proper boundary
```

### 40.1. Version-Aware Bulk UPDATE Pattern

```java
int affected = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :expired,
        o.updatedAt = :now,
        o.version = o.version + 1
    WHERE o.status = :draft
      AND o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("draft", OrderStatus.DRAFT)
.setParameter("now", now)
.executeUpdate();
```

It **enforces several rules** (prior status, deadline, audit timestamp, numeric version increment), yet still **does not** invoke callbacks, cascades, or domain methods.

### 40.2. Single-Entity Bulk UPDATE with Expected Version Pattern

```java
int count = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :newStatus,
        o.version = o.version + 1
    WHERE o.id = :id
      AND o.version = :expectedVersion
    """
)
.setParameter("newStatus", OrderStatus.EXPIRED)
.setParameter("id", id)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();

if (count != 1) {
    // Classify not found / version mismatch / etc...
    throw new IllegalStateException(
        "Cannot update given the current data state"
    );
}
```

### 40.3. Rules to Remember

1. **Bulk DML bypasses lifecycle callbacks of directly updated/deleted entities.**
2. **Bulk DELETE does not apply JPA cascade REMOVE or `orphanRemoval`**, though database FKs/`ON DELETE CASCADE` still take effect.
3. **Bulk DML has no automatic `@Version` optimistic locking**; add matching predicates/increments deliberately if needed.
4. **The persistence context is not auto-synchronized after bulk**; avoid reusing stale managed state. Consider a fresh context or `flush → bulk → clear` with awareness of pending edits.
5. **Database triggers, constraints, and transactions remain active**, yet are not equivalent to JPA lifecycle/domain events.
6. **Auditing, soft deletes, versions, and business invariants must cover every write path**, not only managed entity methods.
7. **Choose bulk when set-based benefits outweigh bypassing per-entity lifecycles**, and design explicit compensations for semantics that must be preserved.

The core question before any `executeUpdate()` call is:

> **If every callback, cascade, and version check that normal entities rely on is skipped, will the data and business workflow still remain correct?**

If the answer is unclear, revisit the update path or add required safeguards explicitly, rather than treating bulk queries as a "faster yet identical" version of entity management.

### References

- [Jakarta Persistence — Official Specifications](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1 — Full Specification, Bulk Update and Delete Operations](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence 3.2 — Official Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
- [Jakarta Persistence API — `Query` / `executeUpdate()`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/query)
- [Jakarta Persistence API — `CriteriaUpdate`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriaupdate)
- [Jakarta Persistence API — `CriteriaDelete`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriadelete)
- [Jakarta Persistence API — `Version`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/version)
- [Jakarta Persistence API — `PreUpdate`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/preupdate)
- [Jakarta Persistence API — `PreRemove`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/preremove)
