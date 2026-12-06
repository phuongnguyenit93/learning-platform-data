# `orphanRemoval` When Elements No Longer Belong to a Relationship

In Jakarta Persistence and Hibernate, `orphanRemoval = true` describes a very specific lifecycle rule: **when a child entity no longer belongs to a `@OneToOne` or `@OneToMany` relationship marked for orphan removal, the remove operation is applied to the child entity upon flush**.

For example, a `PurchaseOrder` owns its `OrderLine` instances. If the user deletes a line from the order, that line no longer has independent meaning and must be deleted from the database:

```java
order.removeLine(line);
```

With `orphanRemoval = true`, this operation can cause Hibernate to issue a `DELETE` for the `order_lines` row itself, rather than merely clearing a foreign key or deleting a link row.

Crucially, `orphanRemoval` expresses **lifecycle ownership** (*private ownership*): the child entity depends on the parent entity and cannot be shared or arbitrarily transferred to another relationship. It differs from `CascadeType.REMOVE`, from deleting a row in a join table, and from database `ON DELETE CASCADE`.

This lesson focuses on when an element becomes an orphan, how to keep both sides of a relationship consistent, behavior when deleting the parent, limitations with new/detached/reassigned entities, and how to test to avoid accidental data deletion.

## 1. What Is an Orphan in an Entity Model?

Suppose an order has three lines:

```text
PurchaseOrder #500
  ├─ OrderLine #1: SKU-A, quantity=2
  ├─ OrderLine #2: SKU-B, quantity=1
  └─ OrderLine #3: SKU-C, quantity=4
```

Each `OrderLine` is an entity with its own database identity. However, in this domain, an order line only has meaning as part of the order containing it.

If the user removes `OrderLine #2`, the desired business state is:

```text
PurchaseOrder #500
  ├─ OrderLine #1
  └─ OrderLine #3

OrderLine #2: deleted from the database
```

This is a case of **orphan removal**. The child entity has been removed from the owning relationship and must not be retained as an independent record.

If only the link were removed while keeping the child entity, the state might be:

```text
PurchaseOrder #500
  ├─ OrderLine #1
  └─ OrderLine #3

OrderLine #2: still exists, no longer has order_id
```

These two outcomes differ in lifecycle. `orphanRemoval` chooses the first outcome.

### 1.1. Not every element removed from a collection is an orphan

Ask: **after being removed from the relationship, does that entity still have meaning and can it be managed independently?**

| Element | Should orphan removal be used? | Reason |
| --- | --- | --- |
| Private `OrderLine` of an order | Usually yes | Order line depends on order lifecycle |
| Private `Address` of a `Customer` | Possibly | Address may be a private component of customer |
| `User` in a `Team` member list | Usually no | User exists independently and can join other teams |
| `Product` referenced from `OrderLine` | No | Product is shared data |
| `Tag` shared across many articles | No | Removing tag from one article does not mean deleting tag |
| `InvoiceAttachment` belonging only to one invoice | Possibly | Attachment lifecycle depends on invoice |

Do not choose `orphanRemoval = true` just to clean up data automatically. First determine ownership and the child entity's lifecycle.

## 2. Declaring `orphanRemoval`

Jakarta Persistence allows this attribute on:

- `@OneToOne`
- `@OneToMany`

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Or:

```java
@OneToOne(
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
@JoinColumn(name = "profile_id")
private CustomerProfile profile;
```

`orphanRemoval` is an attribute of the association mapping. There is no `orphanRemoval` attribute on `@ManyToMany` or `@ElementCollection`.

### 2.1. Scope of meaning

| Annotation | Can `orphanRemoval` be declared? | Affected target |
| --- | --- | --- |
| `@OneToMany` | Yes | Target entity removed from relationship |
| `@OneToOne` | Yes | Target entity replaced or detached from relationship |
| `@ManyToMany` | No | Only unlinks; entity at other end is usually shared |
| `@ElementCollection` | No | Values in collection table are added/deleted per collection mapping |

`@ElementCollection` does not need orphan removal because elements are basic values or embeddables, not entities with independent lifecycles. When removing a value, Hibernate synchronizes the corresponding row in the collection table.

## 3. Bidirectional `@OneToMany` Example with `Order` and `OrderLine`

In this example, each `OrderLine` belongs exclusively to one `PurchaseOrder`. Child entities cannot be moved to another order after becoming orphans.

### 3.1. Parent entity

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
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

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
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
                "OrderLine already belongs to another order"
            );
        }

        if (!lines.contains(line)) {
            lines.add(line);
        }

        line.assignTo(this);
    }

    public boolean removeLine(OrderLine line) {
        if (!lines.remove(line)) {
            return false;
        }

        line.detachFromOrder();
        return true;
    }
}
```

### 3.2. Child entity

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
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {
    }

    public OrderLine(String sku, int quantity, BigDecimal unitPrice) {
        this.sku = Objects.requireNonNull(sku);

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        this.quantity = quantity;
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    void assignTo(PurchaseOrder order) {
        this.order = Objects.requireNonNull(order);
    }

    void detachFromOrder() {
        this.order = null;
    }
}
```

These classes illustrate modern Jakarta Persistence mappings. `PurchaseOrder.lines` is the inverse side because it has `mappedBy = "order"`; `OrderLine.order` is the owning side of the `order_id` foreign key.

### 3.3. Why do helper methods update both sides?

In a bidirectional relationship, there are two in-memory representations:

```text
PurchaseOrder.lines  ↔  OrderLine.order
```

When adding:

```java
order.addLine(line);
```

the helper must:

1. Add `line` to `order.lines`.
2. Assign `line.order = order`.

When removing:

```java
order.removeLine(line);
```

the helper must:

1. Remove `line` from `order.lines`.
2. Clear the `line.order` reference in the object graph.
3. Let orphan removal handle the entity deletion lifecycle on flush.

**The owning side controls FK updates in a bidirectional relationship.** Mutating only the inverse collection without synchronizing `OrderLine.order` can make the object graph conflict with the mapping and cause unexpected SQL. Keep both sides consistent via helper methods.

`detachFromOrder()` in the example sets the field to `null` in memory. Because the entity has become an orphan, Hibernate must delete it per `orphanRemoval`; do not design this operation as a way to retain a child row with a `NULL` FK. The `order_id NOT NULL` schema expresses that a persisted `OrderLine` must always belong to an order.

## 4. Removing an Element from a Managed Collection

Suppose the order has been loaded and is managed:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = em.find(PurchaseOrder.class, 500L);
    OrderLine line = findLine(order, 2L);

    order.removeLine(line);

    em.flush();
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

`findLine()` is a helper locating an element in the collection by ID, for example:

```java
private static OrderLine findLine(PurchaseOrder order, Long lineId) {
    return order.getLines().stream()
        .filter(line -> line.getId().equals(lineId))
        .findFirst()
        .orElseThrow();
}
```

When `order.removeLine(line)` is called, Hibernate records the collection membership change. At flush, the orphaned child entity is put through the remove workflow per `orphanRemoval` semantics.

Desired business result:

```text
Before:
  purchase_orders: 500
  order_lines:     1, 2, 3

After commit:
  purchase_orders: 500
  order_lines:     1, 3
```

With a direct FK mapping, the final SQL may include:

```sql
DELETE FROM order_lines
WHERE id = 2;
```

Do not rely on **an exact single SQL statement or specific statement order**. Hibernate may issue additional SQL for associations, collections, callbacks, or batching depending on mapping and version. What matters to verify is that the `order_lines` row is deleted after commit and constraints remain valid.

### 4.1. Deletion occurs at flush time

`removeLine()` only modifies the object graph and managed collection. Per JPA semantics, the remove operation triggered by orphan removal is applied **at flush time**.

Common flush points:

- Explicit call to `em.flush()`.
- Before commit depending on flush mode.
- Before a query in certain `FlushModeType.AUTO` cases.
- Certain operations requiring early SQL due to ID generation strategies or mappings.

Therefore, immediately after:

```java
order.removeLine(line);
```

do not infer that SQL `DELETE` has already executed. The database is only synchronized at an appropriate flush.

### 4.2. Flush is not commit

```text
BEGIN
  order.removeLine(line)
  FLUSH   → DELETE may have executed inside the transaction
  ROLLBACK
```

If the transaction rolls back, the database restores the deleted row per transaction semantics. `orphanRemoval` does not turn deletion into an out-of-transaction action.

## 5. What If `orphanRemoval` Is Not Enabled?

Replace the mapping with:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

Suppose the helper still removes the element and sets `line.order = null`. At flush, with a nullable FK, Hibernate may emit:

```sql
UPDATE order_lines
SET order_id = NULL
WHERE id = 2;
```

The `order_lines` row remains in the database, just no longer belonging to the old order.

If `order_id NOT NULL`, such an unlinking operation is invalid: the database will reject setting the FK to `NULL`. When a child entity needs to be kept independently, the schema and domain must permit a parentless state or transfer it to another owner through a valid workflow.

With a unidirectional `@OneToMany` mapping using a join table, removing an element usually deletes the row in the join table; the child entity can remain in the entity table.

| Behavior when removing element | `orphanRemoval = true` | `orphanRemoval = false` |
| --- | --- | --- |
| Removed from collection | Yes | Yes |
| Child entity deleted | Yes, when orphan semantics apply and flush | Not automatically |
| Child row kept in DB | No, after remove executes | Possible |
| Nullable FK set to `NULL` | Not the goal; child is deleted | Possible, depending on mapping |
| Used when child has independent lifecycle | Usually inappropriate | Can be appropriate |
| Used when child only exists in owner | Appropriate | Must delete child another way if orphans are unwanted |

Do not confuse "no `orphanRemoval`" with "child entity cannot be deleted." The application can still call `em.remove(line)` directly or configure remove cascade when deleting the parent.

## 6. `orphanRemoval` Differs from `CascadeType.REMOVE`

This is the most important distinction when studying cascades and deletes.

- `CascadeType.REMOVE` propagates deletion **from parent to child when the parent is removed**.
- `orphanRemoval = true` deletes a child entity **when the child is removed from the relationship**, in addition to deleting children when the parent is removed.

Comparison table:

| Scenario | `cascade = REMOVE` | `orphanRemoval = true` |
| --- | --- | --- |
| Deleting parent | Remove cascades to target entities | Remove cascades to target entities |
| Removing one child from collection | Does not auto-delete child solely for leaving collection | Deletes child on flush |
| Replacing child in OneToOne | Does not auto-delete old child just for changing reference | Old child becomes orphan and is deleted |
| Child needs to exist independently | May fit | Incompatible with private ownership |
| Meaning | Propagate remove operation | Child lifecycle tied to association |

Per Jakarta Persistence, when `orphanRemoval = true` is declared on `@OneToOne` or `@OneToMany`, remove cascading when deleting the source entity is already implied; adding `CascadeType.REMOVE` as well is redundant for that specific behavior.

However, orphan removal **does not automatically enable all other cascades**. If you want new children persisted together with the parent, you still need `CascadeType.PERSIST` or separate `persist(child)` calls. If you want graph merge cascading, consider `CascadeType.MERGE`.

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

This mapping explicitly selects PERSIST/MERGE and uses orphan removal for deletion lifecycle when detaching children. Adding REMOVE just to delete children when the parent is deleted is unnecessary because orphanRemoval already encompasses those semantics per the specification.

## 7. Deleting the Parent Also Deletes Children in an Orphan-Removal Relationship

When deleting the entire order:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 500L);
em.remove(order);
```

With `orphanRemoval = true`, the remove operation cascades to the relationship's target entities. The `OrderLine`s belonging to the order will be removed according to their lifecycle.

In terms of data:

```text
Before:
  purchase_orders: 500
  order_lines:     1, 2, 3

After commit:
  purchase_orders: 500 gone
  order_lines:     1, 2, 3 gone
```

Hibernate must execute FK-compatible DML. An illustrative SQL sequence:

```sql
DELETE FROM order_lines WHERE id = 1;
DELETE FROM order_lines WHERE id = 2;
DELETE FROM order_lines WHERE id = 3;
DELETE FROM purchase_orders WHERE id = 500;
```

Actual SQL may batch DELETEs or use another strategy. What matters is that the database is not left with FKs referencing a deleted parent.

### 7.1. `orphanRemoval` does not mean deleting everything referenced indirectly

If `OrderLine` references `Product`:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Product product;
```

deleting `OrderLine` does not mean deleting `Product`. The relationship from line to product has its own lifecycle. `Product` is shared data and should usually not receive REMOVE cascade from order lines.

Be cautious with `CascadeType.ALL` on relationships pointing to shared entities. REMOVE cascade can accidentally delete products, customers, or users still used by other aggregates.

## 8. `orphanRemoval` in `@OneToOne`

An account can own a private profile:

```java
@Entity
@Table(name = "customer_accounts")
public class CustomerAccount {

    @Id
    private Long id;

    @OneToOne(
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    @JoinColumn(name = "profile_id", unique = true)
    private CustomerProfile profile;

    protected CustomerAccount() {
    }

    public CustomerProfile getProfile() {
        return profile;
    }

    public void replaceProfile(CustomerProfile replacement) {
        this.profile = replacement;
    }

    public void removeProfile() {
        this.profile = null;
    }
}
```

If the account currently has `CustomerProfile #10` and assigns a new profile:

```java
account.replaceProfile(new CustomerProfile(...));
```

the old profile is removed from the association and becomes an orphan. At flush, Hibernate applies remove semantics to the old profile.

If calling:

```java
account.removeProfile();
```

the current profile also becomes an orphan and will be deleted at flush.

### 8.1. Do not replace a shared profile

If `CustomerProfile` is an entity that multiple accounts can reference, it is not a private-owned target suited for orphan removal. For shared relationships, replacing one account's reference should only unlink the association; it should not delete an entity needed by another account.

For `@OneToOne`, a unique FK usually guarantees a profile is linked to at most one account via that column. Yet a schema constraint **does not replace lifecycle decisions**: determine whether the profile genuinely belongs exclusively to the account.

## 9. Why Does `@ManyToMany` Not Have Orphan Removal?

Suppose an `Article` has many `Tag`s, and a `Tag` is used across many articles:

```text
Article A ──┬── Tag: java
            └── Tag: hibernate

Article B ────── Tag: java
```

When removing tag `java` from Article A, only the A–java association needs removal. `Tag: java` is still used by Article B.

Mapping:

```java
@ManyToMany
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

When calling:

```java
article.removeTag(javaTag);
```

Hibernate deletes the corresponding row from `article_tags`; the `Tag` entity still exists.

There is no `orphanRemoval` on `@ManyToMany`, because target entities can usually be shared. Carelessly enabling REMOVE cascade could cause deleting one article to delete tags still used by other articles.

### 9.1. If the relationship needs its own attributes, use an association entity

If the link table has `addedAt`, `addedBy`, `position`, or its own status, map that table as an entity, such as `ArticleTagAssignment`:

```java
@Entity
@Table(name = "article_tag_assignments")
public class ArticleTagAssignment {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Article article;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Tag tag;

    @Column(name = "added_at", nullable = false)
    private Instant addedAt;
}
```

Then Article owns the assignments:

```java
@OneToMany(
    mappedBy = "article",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<ArticleTagAssignment> tagAssignments = new ArrayList<>();
```

When removing an assignment, the `ArticleTagAssignment` entity is deleted while `Tag` remains. This is the right way to model when **the link itself** has its own lifecycle.

## 10. `@ElementCollection` Has Its Own Value Deletion Semantics

Example:

```java
@ElementCollection
@CollectionTable(
    name = "order_labels",
    joinColumns = @JoinColumn(name = "order_id")
)
@Column(name = "label")
private Set<String> labels = new HashSet<>();
```

When calling:

```java
order.getLabels().remove("priority");
```

Hibernate synchronizes deleting the value from the collection table. `String` is not a target entity, has no `@Id`, and has no entity lifecycle on which to invoke remove.

Therefore:

- Do not declare `orphanRemoval` on `@ElementCollection`.
- Do not use `CascadeType.REMOVE` for values.
- Deleting a value does not mean deleting the owner entity.
- Deleting the owner can remove collection data per mapping/database behavior.

## 11. Private Ownership: The Most Important Rule

Jakarta Persistence describes orphan removal for entities **privately owned by a parent entity**. This leads to design rules:

1. A child must not be shared across multiple parents.
2. When a child leaves a parent, business logic intends to delete the child.
3. A child must not be moved to another association after becoming an orphan.
4. Do not depend on a specific deletion order outside specified semantics.
5. If a child needs to exist independently, do not use orphan removal.

Reasonable example:

```text
PurchaseOrder
  └── OrderLine

OrderLine has no independent meaning after being removed from the order.
```

Unreasonable example:

```text
Team A ── User #10
Team B ── User #10

Removing User #10 from Team A must not delete User #10.
```

If an entity can change owners, design it as an entity with an independent lifecycle and update FK/associations transactionally. Do not use orphan removal as an "auto-cleanup" and then try to reassign the same entity to a new parent.

## 12. Do Not Reassign an Entity That Has Become an Orphan

The Jakarta Persistence specification explicitly states that portable applications **must not rely on any specific remove order** and **must not reassign an entity that has become an orphan to another relationship**.

Example to avoid:

```java
PurchaseOrder oldOrder = em.find(PurchaseOrder.class, 1L);
PurchaseOrder newOrder = em.find(PurchaseOrder.class, 2L);

OrderLine line = findLine(oldOrder, 10L);

oldOrder.removeLine(line); // line becomes an orphan.
newOrder.addLine(line);    // Do not reuse this orphan.
```

With `orphanRemoval = true`, Hibernate can schedule deleting `line` on flush. Adding it back to another parent in the same unit of work creates a conflict between remove intent and reassignment; results may depend on provider, action ordering, or mapping.

### 12.1. If business logic moves a child from A to B

If `OrderLine` is genuinely allowed to move, disable orphan removal for that association and design an intentional transfer operation:

```java
public void transferLineTo(
        PurchaseOrder target,
        OrderLine line) {

    if (!lines.remove(line)) {
        throw new IllegalArgumentException("Line is not in this order");
    }

    line.assignTo(target);
    target.addExistingLine(line);
}
```

This is only a domain method sketch; real implementations must prevent duplicate additions, synchronize both collections and the owning side, check permissions/business conditions, and run inside a transaction.

The schema must allow the FK to change from order A to order B. If `OrderLine` has its own ID, history, or references, it is an entity with an independent lifecycle; orphan removal is usually not the right mapping.

If an order line belongs exclusively to one order, when "moving" is needed you can create a new `OrderLine` in the target order and delete the old line, recording business history if required.

## 13. New, Detached, and Removed Entities: Limits of Orphan Semantics

This is an easily overlooked detail in Jakarta Persistence: if an orphaned entity is **new, detached, or removed**, `orphanRemoval` semantics do not apply in the same way as for an existing managed entity.

### 13.1. New entity never persisted

```java
OrderLine line = new OrderLine(
    "SKU-X", 1, new BigDecimal("10.00")
);

order.addLine(line);
order.removeLine(line);
```

If `line` was never persisted and has no row in the database, there is no existing entity row to delete. Do not rely on orphan removal as a substitute for managing new objects in Java.

### 13.2. Detached entity

```java
em.detach(line);
order.removeLine(line);
```

A detached object is no longer dirty-checked as a managed entity in that context. Do not expect merely mutating a collection with a detached object to generate a portable delete action.

Load managed entities within the transaction and perform the remove operation via the aggregate; or design an explicit merge flow and test against the specific provider.

### 13.3. Removed entity

If `em.remove(line)` has already been called on an entity, continuing to remove or reuse it in a collection is not valid lifecycle management. Do not add a removed entity back to an association expecting the ORM to restore its state.

### 13.4. Why does the specification limit these cases?

Orphan removal is designed to manage child entities **that are managed and privately owned by the parent**. It is not a general mechanism scanning arbitrary detached/new object graphs and inferring that every absent element must be DELETED.

## 14. Unidirectional and Bidirectional: FK Location Does Not Change Orphan Meaning

`orphanRemoval` can be used with unidirectional or bidirectional `@OneToMany`. FK location and SQL details depend on the mapping.

### 14.1. Bidirectional with FK in child table

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

`OrderLine.order` owns `order_id`. Removing a line makes it an orphan and Hibernate deletes the child entity at flush.

### 14.2. Unidirectional with `@JoinColumn`

```java
@OneToMany(
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
@JoinColumn(name = "order_id")
private List<OrderLine> lines = new ArrayList<>();
```

The relationship is declared on the parent, yet the FK resides in the target entity table `order_lines`. When removing an element, the target entity is still an orphan and must be deleted per semantics. Do not assume `@JoinColumn` turns the operation into "just set FK null" when orphan removal is enabled.

### 14.3. Unidirectional with join table

```java
@OneToMany(
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
@JoinTable(
    name = "purchase_order_lines",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "line_id")
)
private List<OrderLine> lines = new ArrayList<>();
```

Here there is a join table. When orphan removal triggers, Hibernate must handle both association rows and target entities per the mapping. Inspect actual SQL because synchronizing a unidirectional collection via a join table can emit more DELETE/INSERT statements than the number of elements actually changed.

Regardless of mapping style, **orphan removal is a lifecycle rule for the target entity**. FK location only determines how the relationship is stored and updated.

## 15. Orphan Removal and SQL Ordering

Removing a line can produce several steps:

1. Mark the collection modification.
2. Identify orphaned child entities.
3. Schedule entity removal.
4. Handle required FKs/associations.
5. Execute DELETE at flush.

Hibernate has a dedicated action for orphan removal in ActionQueue. However, do not take a specific internal order as a portable guarantee across all providers/versions.

Illustrative SQL with direct FK:

```sql
DELETE FROM order_lines
WHERE id = 2;
```

With a join table, you may also see:

```sql
DELETE FROM purchase_order_lines
WHERE order_id = 500 AND line_id = 2;
```

Depending on mapping, Hibernate may batch or synchronize collections via its own strategy. If FKs, unique constraints, triggers, or complex associations exist, the database checks each statement per its semantics.

### 15.1. Not every DELETE is an orphan delete

Distinguish:

| SQL DELETE affecting | Meaning |
| --- | --- |
| Entity table `order_lines` | Deletes child entity |
| Join table `purchase_order_lines` | Removes association row |
| Collection table `order_labels` | Deletes value row |
| Entity table `purchase_orders` | Deletes parent |
| Child table via database `ON DELETE CASCADE` | Database automatically deletes due to FK rule |

Seeing a `DELETE` statement in logs is not enough to conclude orphan removal deleted the entity. Check **table name, condition keys, and final state**.

## 16. `orphanRemoval` Is Not `ON DELETE CASCADE`

The two mechanisms have different scopes:

- `orphanRemoval = true` is ORM-level lifecycle behavior when an association is removed or the source entity is removed.
- `ON DELETE CASCADE` is a database constraint/action when the referenced row is deleted.

Example:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

If the parent is deleted directly via SQL, the database can delete child rows without Hibernate managing the entity graph.

Conversely, if only a child is removed from a collection without deleting the parent, `ON DELETE CASCADE` **is not triggered**, because no parent deletion occurred.

A system can intentionally combine ORM orphan removal and database cascade, but must understand whether the provider emits per-child DELETEs or relies on the DB. Do not assume the two mechanisms automatically synchronize cache state or lifecycle callbacks identically.

## 17. Cascade REMOVE, Orphan Removal, and Soft Delete

Orphan removal expresses removing the target entity. If the application uses soft delete, know how soft delete is implemented:

- If Hibernate maps remove operations to SQL updating a flag/logical deletion via an appropriate extension, orphan removal may travel through that remove path.
- If soft delete is only performed via a custom service method, orphan removal does not automatically call that business method.
- If a database trigger replaces DELETE with another action, Hibernate still has ORM remove semantics while physical data may be retained.

Therefore, do not assume `orphanRemoval = true` always means **physical hard delete** in every system. It requests the remove lifecycle; final SQL is influenced by mappings, Hibernate extensions, and the database.

If auditing who removed an order line is required, record actor/reason/time using lifecycle callbacks, entity listeners, service/domain events, or an appropriate audit system. Orphan removal alone does not provide full business audit context.

## 18. PERSIST/MERGE Cascade and Orphan Removal Are Separate Choices

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Meaning:

- `PERSIST`: when persisting order, new lines are persist-cascaded.
- `MERGE`: when merging order, targets are merged per cascade and merge semantics.
- `orphanRemoval`: deletes child entity when it no longer belongs to the relationship.
- `REMOVE` is unnecessary solely for remove behavior when deleting parent, since orphanRemoval already includes remove cascade for that association.

If you write:

```java
@OneToMany(orphanRemoval = true)
private List<OrderLine> lines;
```

that **does not automatically mean PERSIST/MERGE cascade**. When creating a parent with new children, the application must still persist children validly or declare persist cascade.

### 18.1. Do not overuse `CascadeType.ALL`

`CascadeType.ALL` includes PERSIST, MERGE, REMOVE, REFRESH, and DETACH. It can fit when children genuinely depend completely on the parent. However, if the relationship only needs persist/merge and orphan deletion, declaring each cascade explicitly helps readers understand the lifecycle.

More importantly, do not use `ALL` on relationships to shared entities such as `Product`, `User`, or `Tag` if doing so could propagate REMOVE unintentionally.

## 19. Detached Graphs, `merge()`, and Risk of Accidental Orphan Deletion

A common real-world bug occurs when an API receives a DTO or detached entity with a collection.

Suppose:

```text
Time A loads order:
  lines = [1, 2]

Transaction B adds line 3 and commits:
  database lines = [1, 2, 3]

A sends back old object/DTO:
  lines = [1, 2]
```

If the application merges an old detached graph with MERGE cascade and orphan removal, the provider may treat elements absent from the merged state as removed from the association, leading to orphan deletion. Exact collection merge and loaded/unloaded state details depend on mapping/provider; **do not treat a stale payload as a safe update**.

### 19.1. Do not turn a missing PATCH field into an empty collection

An API might receive:

```json
{
  "id": 500,
  "status": "CONFIRMED"
}
```

If a mapper initializes `lines = []` for the omitted field and merges the whole object, the application may accidentally interpret "list not sent" as "delete all order lines."

Distinguish:

- Field absent from request: no collection change requested.
- Explicitly empty collection: did the user mean delete all or just omit elements?
- Specific delete command: which exact child ID did the user want removed?

### 19.2. Load the managed aggregate and apply explicit commands

A safer pattern for partial-update APIs:

```java
@Transactional
public void removeOrderLine(long orderId, long lineId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();

    OrderLine line = order.getLines().stream()
        .filter(candidate -> candidate.getId().equals(lineId))
        .findFirst()
        .orElseThrow();

    order.removeLine(line);
}
```

This is a Spring-style example; repository and exceptions are application components. The service loads the managed aggregate in a transaction, identifies the exact child, and invokes the specific domain action. Hibernate executes orphan removal upon flush/commit.

If data can be updated concurrently, add appropriate versioning/locking to the aggregate or child and handle stale requests. Do not use an old detached collection snapshot as the source of truth for all changes.

## 20. `@Version` and Concurrent Orphan Removal

Suppose two requests operate on an order simultaneously:

```text
A: load Order#500, lines=[1,2]
B: load Order#500, lines=[1,2]

A: remove line 1
B: edit quantity of line 1
```

One transaction wants to delete the entity, while the other wants to update it. The result depends on mapping, versioning, transaction isolation, and flush ordering. If the line has `@Version`, an appropriate UPDATE/DELETE can detect the stale version; otherwise, races can lead to update/delete conflicts or unintended business outcomes.

### 20.1. Child version and parent version have different scopes

- `@Version` on `OrderLine` protects optimistic updates/deletes of the **line row** when the provider applies version checks.
- `@Version` on `PurchaseOrder` protects state/version of the **order row**.
- Do not assume every change on an inverse collection automatically increments the parent's version across all mappings/providers.
- If aggregate invariants require all line changes to conflict via the root version, design force-increment/locking on the root or an explicit version-update mechanism.

For example, requirement: "Two requests must not concurrently modify the line structure of the same order without conflict detection." Test on the real mapping and choose appropriate version/lock scope; merely adding `@Version` to an arbitrary entity may not protect the entire aggregate.

### 20.2. Do not blindly retry after a delete conflict

If a transaction hits an optimistic lock or deadlock while deleting an orphan:

1. Roll back the failed transaction.
2. Discard the no-longer-valid persistence context.
3. Re-read the aggregate in a new transaction.
4. Check whether the child still exists and still belongs to the parent.
5. Decide business action: already deleted, status changed, or report conflict.
6. Retry with bounds only if the command is idempotent and still valid.

If the child was already deleted by someone else, retrying the same command might be treated as idempotent success or return 404/409 depending on API contract. That is a business decision, not something an annotation decides for the application.

## 21. Orphan Removal and Database Constraints

JPA mappings do not replace schema constraints.

With the `Order`–`OrderLine` relationship:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_lines_quantity
        CHECK (quantity > 0)
);
```

Constraints protect:

- FK: prevents `order_lines.order_id` from referencing a nonexistent order.
- NOT NULL: every saved line must have an order.
- CHECK: quantity must be positive.
- UNIQUE if the domain forbids duplicate SKUs within the same order, e.g. `(order_id, sku)`.

Orphan removal handles lifecycle through the ORM. FK/NOT NULL/CHECK/UNIQUE protect data in the database, even when SQL runs outside Hibernate.

### 21.1. Why doesn't an FK automatically delete orphans when removing from a collection?

An FK only expresses a reference. If you unlink and set FK to NULL, the database does not know whether that means "orphan to delete" or "entity allowed to exist independently." `orphanRemoval` is the ORM rule providing that semantics.

If you want the database to delete children when the parent is deleted, use `ON DELETE CASCADE` appropriately. That is not equivalent to removing a child from a collection.

## 22. Interaction with `@OnDelete`

Hibernate has the `@OnDelete` extension to declare database cascade delete behavior on an FK in eligible mappings:

```java
@OnDelete(action = OnDeleteAction.CASCADE)
```

This is Hibernate-specific, not a direct replacement attribute for `orphanRemoval`.

| Mechanism | Triggered when | Execution layer |
| --- | --- | --- |
| `orphanRemoval = true` | Child entity removed from privately owned OneToOne/OneToMany | ORM lifecycle |
| `CascadeType.REMOVE` | Source entity removed | ORM cascade |
| `@OnDelete(CASCADE)` | DDL/FK configured and referenced row deleted | Database |
| `ON DELETE CASCADE` | DELETE parent row | Database |

Database cascade can be useful when deleting large numbers of children, but if the database deletes rows without Hibernate processing each entity, the persistence context or second-level cache may need an appropriate synchronization/invalidation strategy.

In particular, `@OnDelete` does not turn removing an element from a collection into orphan removal. When a child must be deleted because it was removed from an association, an appropriate lifecycle mapping must be used.

## 23. Testing Orphan Removal with Integration Tests

A unit test merely calling `removeLine()` can verify the Java collection changed, yet **does not prove the child row was deleted from the database**. Test with Hibernate and a test database using real mappings.

### 23.1. Testing child removal and verifying after commit

Assuming `EntityManagerFactory emf` is created, order ID `500` and line `2` are seeded:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrphanRemovalTest {

    private final EntityManagerFactory emf;

    OrphanRemovalTest(EntityManagerFactory emf) {
        this.emf = emf;
    }

    @Test
    void removingLineDeletesChildRow() {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            PurchaseOrder order = em.find(PurchaseOrder.class, 500L);
            assertNotNull(order);

            OrderLine line = order.getLines().stream()
                .filter(item -> item.getId().equals(2L))
                .findFirst()
                .orElseThrow();

            assertTrue(order.removeLine(line));

            em.flush();
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }

        try (EntityManager verifyEm = emf.createEntityManager()) {
            assertNull(verifyEm.find(OrderLine.class, 2L));
        }
    }
}
```

This is an illustrative test body; you need a JUnit fixture creating `emf`, seeding data, cleanup, and complete imports. JUnit 5 does not automatically inject `EntityManagerFactory` into a constructor unless an appropriate extension is configured.

Notable point: verify with a **new EntityManager** after commit, avoiding reading an old managed instance from the first-level cache.

### 23.2. Testing that without orphan removal, the child remains

Use a separate test mapping without orphan removal enabled and a schema allowing unlinking:

```java
// Illustrative mapping: nullable FK and orphanRemoval=false.
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

After removing the child and synchronizing the owning side, verify:

```java
assertNotNull(verifyEm.find(OrderLine.class, lineId));
```

The entity row still exists, even though the association with the parent was removed. Do not reuse the same class mapping and swap annotations at runtime; create a separate test entity/fixture or separate persistence unit.

### 23.3. Testing rollback

```java
tx.begin();

PurchaseOrder order = em.find(PurchaseOrder.class, 500L);
OrderLine line = findLine(order, 2L);

order.removeLine(line);
em.flush();

tx.rollback();
```

After rollback, use a new `EntityManager` to verify `OrderLine#2` still exists and the association remains intact. This test proves orphan deletion participates in the transaction rather than deleting physically outside the transaction.

### 23.4. Testing parent deletion

Delete `PurchaseOrder#500`, commit, and verify:

```java
assertNull(verifyEm.find(PurchaseOrder.class, 500L));
assertNull(verifyEm.find(OrderLine.class, 1L));
assertNull(verifyEm.find(OrderLine.class, 2L));
assertNull(verifyEm.find(OrderLine.class, 3L));
```

This tests parent remove cascade semantics via orphanRemoval. If other tables have FKs to order line, seed and handle those dependencies properly.

### 23.5. Testing ManyToMany shared target

Create two articles referencing the same tag. Remove the tag from article A, commit, and confirm:

- The A–tag association row is gone.
- Article B still references the tag.
- The `Tag` entity row still exists.

This test protects the application from misconfiguring REMOVE cascade on shared targets.

## 24. Inspecting SQL and Entity State

Enable SQL logging in the test environment:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

Or use a logger matching your Hibernate version:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

When removing a child with orphan removal, observe:

1. Which SQL touches link/collection tables?
2. Is there a DELETE on the child entity table?
3. When deleting the parent, are child rows processed before the parent row is deleted?
4. Are there any FK/NOT NULL/UNIQUE violations?
5. Does rollback restore database state?

Do not enable bind-parameter logging in production if values may contain sensitive data.

### 24.1. Do not portably assert fixed SQL counts

An integration test can assert **final database state** and invariants. Do not require every provider to always emit exactly one DELETE, because:

- Join tables may require deleting association rows.
- Collection mappings can issue multiple statements.
- JDBC batching changes how statements are sent.
- Hibernate versions/dialects can change SQL.
- Callbacks, auditing, soft deletes, or triggers may add operations.

If the project depends on SQL shape for performance, write dedicated tests/benchmarks on the exact production Hibernate version and DBMS.

## 25. Common Mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Removed child from collection, but child row remains | `orphanRemoval=false` | Enable orphan removal if child is truly private-owned, or call remove explicitly |
| Removing child causes FK NOT NULL error | Mapping does not orphan-delete, yet sets FK NULL | Decide unlink vs. delete; choose compatible lifecycle/schema |
| Deleting parent removes shared entity | REMOVE/ALL cascade on non-owned association | Remove cascade remove and model shared reference |
| Re-adding removed child causes unpredictable errors | Orphaned and reassigned in the same unit of work | Do not reuse orphans; design transfer without orphanRemoval |
| `removeLine()` cannot find child | Wrong `equals()`/`hashCode()` or object from another persistence context | Find by ID in managed collection; check equality |
| Removed on parent, but FK unchanged | Modified only inverse collection without syncing owning side | Helper updates both `parent.children` and `child.parent` |
| DTO PATCH deletes all children | Mapper turns missing field into empty collection and merges graph | Distinguish absent/null/empty and apply explicit commands |
| `merge()` of old graph loses children | Stale detached collection snapshot | Load managed aggregate, apply delta and concurrency checks |
| Adding then removing new entity expects DELETE | Orphan semantics do not apply to new entities | Manage transient objects in Java; do not assume a row exists to delete |
| Detached child removed, but no DELETE | Orphan tracking requires managed lifecycle | Load managed child/aggregate inside transaction |
| Removing ManyToMany deletes target entity | REMOVE cascade on shared entity | Only remove association; do not cascade delete target |
| `@ElementCollection` rejects `orphanRemoval` | Annotation does not apply to value collections | Use collection mapping semantics |
| SQL DELETE appears, yet target remains | DELETE only affected join/collection table | Check entity table and post-commit state |
| Java object remains modified after rollback | Persistence context/object graph does not auto-revert all fields like DB | Discard context after rollback, reload with new context |
| Concurrent update and orphan delete conflict | Two transactions edit/delete same child | Use version/lock, roll back, and handle conflict |

## 26. Decision Process for Using `orphanRemoval`

Before enabling the annotation, answer these questions:

**1. Does the child belong exclusively to the parent?** If the child can be shared by multiple parents or has an independent lifecycle, do not use orphan removal.

**2. Does removing from the relationship mean deleting the entity?** If you only want to unlink, choose `orphanRemoval=false` and design a nullable FK/association table appropriately.

**3. Does the child need to move to another owner?** If yes, do not orphan and reassign the child; design transfer with an independent lifecycle.

**4. Is the relationship OneToOne or OneToMany?** These are the two associations supporting orphanRemoval in Jakarta Persistence. ManyToMany and ElementCollection do not have this attribute.

**5. Are PERSIST/MERGE cascades needed separately?** Orphan removal does not automatically replace those cascades.

**6. Are both sides of the association kept synchronized?** In bidirectional mappings, helper methods must maintain the owning side.

**7. Are there detached graphs or PATCH requests?** Do not let an incomplete collection snapshot be accidentally interpreted as a bulk delete command.

**8. Is there concurrency?** Check versioning/locking and handle stale requests when multiple transactions edit collection membership concurrently.

**9. Are database constraints right?** PK/FK/UNIQUE/NOT NULL/CHECK must reflect the intended lifecycle.

**10. Is audit/soft delete required?** `orphanRemoval` requests remove semantics; it does not automatically record deletion reasons or determine retention.

## 27. Scenario Exercises

### Exercise 1 — Removing an order line

`PurchaseOrder.lines` has `orphanRemoval=true`. Call `order.removeLine(line)` on a managed aggregate and commit. What is the expected database result?

**Answer:** The `OrderLine` entity is removed and the row in `order_lines` is deleted upon successful flush/commit.

### Exercise 2 — Cascade REMOVE only

Mapping has `cascade=REMOVE` but `orphanRemoval=false`. Remove a line from the collection while keeping the parent. Is the line automatically deleted?

**Answer:** No. Cascade REMOVE propagates when the source parent is removed; it does not automatically delete a child merely because the association was removed.

### Exercise 3 — Deleting the parent

Parent has `orphanRemoval=true`, and `em.remove(parent)` is called. Is `CascadeType.REMOVE` also required just to delete children?

**Answer:** Not for that specific remove cascade semantics; orphanRemoval on OneToOne/OneToMany already implies removing targets when the source is removed. PERSIST/MERGE cascades remain separate choices.

### Exercise 4 — Moving a child to a new parent

An `OrderLine` is removed from order A and added to order B in the same transaction, while A uses orphanRemoval. Should you rely on the provider to handle it?

**Answer:** No. The specification requires portable applications not to rely on specific remove ordering and not to reassign an orphaned entity. If transfer is needed, use a mapping/lifecycle without orphanRemoval and manipulate the owning-side FK explicitly.

### Exercise 5 — User in multiple Teams

A `User` belongs to Team A and Team B. Should removing User from Team A delete the User entity?

**Answer:** No. User has an independent lifecycle and is shared. Remove the association, do not orphan-delete the target.

### Exercise 6 — Tags of an Article

`Article.tags` is ManyToMany. Can `orphanRemoval=true` be added?

**Answer:** No. ManyToMany does not support this attribute; removing a tag only deletes the join row. If a lifecycle is needed for the relationship, create an association entity and orphan-remove the association entity.

### Exercise 7 — New unpersisted child

Create a new line, add it to the order, then immediately remove it before the first persist/flush. Should you expect orphan removal to issue a DELETE?

**Answer:** No. Orphan semantics do not apply to new entities; there is no persistent row to delete yet.

### Exercise 8 — DTO omits collection

A PATCH API sends only status, yet the mapper turns `lines` into an empty list and merges. What can happen?

**Answer:** The application may accidentally interpret the collection state as having removed all lines, leading to orphan deletion. Distinguish absent fields from empty collections, load the managed aggregate, and apply submitted fields/commands.

### Exercise 9 — FK NOT NULL

Mapping has no orphanRemoval, yet the helper sets `line.order = null`. The database reports NOT NULL. Why?

**Answer:** The application is requesting to unlink and keep the entity, but the schema does not allow a line to exist without an order. You must decide to delete, transfer, or change the schema.

### Exercise 10 — Rollback

After removing a line and calling `flush()`, the transaction rolls back. Does the database row still exist?

**Answer:** Yes, if the database transaction rolls back successfully. Flush is not commit. Verify with a new EntityManager because objects in the already-used context may still reflect Java operations prior to rollback.

### Exercise 11 — Soft delete

Entity uses soft delete via custom SQL. Does `orphanRemoval=true` automatically record the actor and deletion reason?

**Answer:** No. Orphan removal requests remove lifecycle; audit context and reasons must be designed separately by the domain/service/listener/audit system.

### Exercise 12 — Competing update/delete

Transaction A deletes a line while transaction B updates the quantity of the same line. What needs checking?

**Answer:** Child version, locking/isolation, commit order, and how the provider detects stale deletes/updates. Roll back the conflicting transaction and re-handle business logic in a new context.

## 28. Official References

- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): relationship mappings and orphan removal sections; OneToOne/OneToMany scope, private ownership, flush timing, and reassignment restrictions.
- [Jakarta Persistence 3.2 — `@OneToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html): `orphanRemoval`, `cascade`, `mappedBy` attributes and association semantics.
- [Jakarta Persistence 3.2 — `@OneToOne`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/OneToOne.html): orphan removal in one-to-one relationships.
- [Jakarta Persistence 3.2 — `CascadeType`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/CascadeType.html): meaning of PERSIST, MERGE, REMOVE, REFRESH, and DETACH cascade operations.
- [Hibernate ORM User Guide — One-to-many associations](https://docs.hibernate.org/stable/orm/userguide/html_single/#associations-one-to-many): bidirectional/unidirectional mappings, collection lifecycle, orphan removal, and SQL.
- [Hibernate ORM User Guide — One-to-one associations](https://docs.hibernate.org/stable/orm/userguide/html_single/#associations-one-to-one): one-to-one mapping and association lifecycle.
- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/stable/orm/userguide/html_single/#flushing): when the ORM synchronizes entity/collection changes and transactions.
- [Hibernate ORM User Guide — Database-level cascade](https://docs.hibernate.org/stable/orm/userguide/html_single/#associations-on-delete): distinguishing database `ON DELETE CASCADE` from ORM lifecycle.
- [PostgreSQL Documentation — Foreign Key Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): FK, NOT NULL, UNIQUE, and database cascade behaviors.

Examples use the `jakarta.persistence.*` namespace. Legacy Hibernate projects using `javax.persistence.*` need to cross-check exact API/provider versions. SQL in the article is illustrative; statement ordering, batching, soft-delete SQL, and collection handling depend on mappings, Hibernate version, and DBMS.

## Conclusion

`orphanRemoval = true` is for `@OneToOne` or `@OneToMany` relationships where the target entity **belongs exclusively to the parent**. When a child entity no longer belongs to the managed relationship, Hibernate/JPA applies remove semantics at flush; when the parent is deleted, the remove operation also cascades to the target. Thus `orphanRemoval` differs from `CascadeType.REMOVE`: one handles **removing a child**, while the other describes **deleting a parent** propagating down to children.

Do not enable orphan removal for shared entities or entities that need to change owners. For bidirectional relationships, keep collections and the owning side synchronized; for detached graphs, avoid turning missing fields into empty collections; for new/detached/removed entities, do not assume orphan semantics behave like an existing managed child. Combine lifecycle mappings with FKs/constraints, transactions, versioning/locking, and integration tests to ensure **removing an element deletes only the exact entities defined by the domain as orphans**.
