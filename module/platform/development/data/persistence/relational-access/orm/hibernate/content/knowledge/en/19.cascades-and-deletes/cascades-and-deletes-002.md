# PERSIST, MERGE, REMOVE, REFRESH, DETACH, and the Meaning of ALL in Hibernate

In Jakarta Persistence and Hibernate, an entity can be linked to other entities. When the application invokes a lifecycle operation such as `persist()`, `merge()`, `remove()`, `refresh()`, or `detach()`, the question arises: **does that operation apply only to the target entity passed to it, or does it also propagate to related entities?**

The **cascade** mechanism answers this question. If an association mapping declares the appropriate cascade, a lifecycle operation on the source entity can be propagated to the target entity. For example, when a new order is persisted, the order lines belonging exclusively to that order can also be persisted automatically.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

The mapping above is usually appropriate when `OrderLine` is a component whose lifecycle depends on `PurchaseOrder`. However, you should not add `CascadeType.ALL` to every relationship out of habit. If an order references a shared `Customer`, deleting the order must not automatically delete the customer.

This lesson explains the meaning of each cascade type, how they behave within a persistence context and transaction, why `ALL` does not mean "everything," the difference from `orphanRemoval` and database `ON DELETE CASCADE`, and how to choose the right configuration for relationships in Hibernate.

## 1. What Is Cascade?

**Cascade** (*lifecycle operation propagation*) is a rule in a relationship mapping specifying whether an operation on a source entity is also applied to target entities.

For example, an order has many order lines:

```mermaid
classDiagram
    class PurchaseOrder {
      -Long id
      -List~OrderLine~ lines
      +addLine(OrderLine)
      +removeLine(OrderLine)
    }
    class OrderLine {
      -Long id
      -PurchaseOrder order
      -String sku
      -int quantity
    }
    PurchaseOrder "1" --> "0..*" OrderLine : owns lifecycle
```

If `cascade = CascadeType.PERSIST` is declared on the association from `PurchaseOrder` to `OrderLine`, calling `persist(order)` can propagate the persist operation to the linked order lines.

```java
PurchaseOrder order = new PurchaseOrder();
order.addLine(new OrderLine("SKU-01", 2));
order.addLine(new OrderLine("SKU-02", 1));

entityManager.persist(order);
// PERSIST is cascaded to OrderLine according to the mapping.
```

Cascade **is not a SQL statement**. It is a rule at the ORM/JPA layer to propagate lifecycle operations across the object graph. Hibernate then performs the corresponding persistence work within the transaction and according to the mapping.

### 1.1. Cascade Is Directional, Not Automatically Symmetric

Suppose:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

`PurchaseOrder.lines` has PERSIST cascade to `OrderLine`. That does not automatically mean a persist operation on `OrderLine` will propagate back to `PurchaseOrder`. To cascade in the reverse direction, the mapping on the corresponding association must declare it separately.

A bidirectional relationship in Java can be navigated both ways, but cascade is configured **per association attribute**. It is not inferred automatically from a bidirectional diagram.

### 1.2. Default Cascade Is None

If no cascade is declared:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

then persist/merge/remove operations on the source entity do not automatically propagate to `Customer` merely because a reference to it exists. The application must manage the target entity's state appropriately, typically by loading a managed Customer instance and assigning it to the order.

This is a useful default: having a relationship to another entity does not by default mean that entity falls under the lifecycle ownership of the current entity.

### 1.3. Cascade and Owning Side Are Two Separate Concepts

- **Owning side** determines which side of the mapping controls the foreign key or join table being written.
- **Cascade** determines whether lifecycle operations propagate from source entity to target entity.
- **Helper methods** keep references/collections in Java consistent.
- **Transaction/flush** determines when SQL is synchronized to the database.

An association having PERSIST cascade does not change the owning side. In a bidirectional relationship, if code only adds an entity to the inverse collection without updating the owning side, the FK may still not be written as desired.

## 2. Five Cascade Types in Jakarta Persistence

`jakarta.persistence.CascadeType` defines the operations that can propagate:

| Cascade type | Propagated operation | Main meaning |
|---|---|---|
| `PERSIST` | `EntityManager.persist()` | Persist related entities when persisting the source entity |
| `MERGE` | `EntityManager.merge()` | Merge state of related entities when merging the source entity |
| `REMOVE` | `EntityManager.remove()` | Delete related entities when removing the source entity |
| `REFRESH` | `EntityManager.refresh()` | Reload related entities when refreshing the source entity |
| `DETACH` | `EntityManager.detach()` | Detach related entities when detaching the source entity |
| `ALL` | All five operations above | Shorthand for PERSIST, MERGE, REMOVE, REFRESH, and DETACH |

Remember that `ALL` **does not** mean "every possible ORM operation." It does not include `orphanRemoval`, does not configure database cascades, does not mean every field change propagates across associations, and does not replace transactions.

## 3. CascadeType.PERSIST

`PERSIST` is commonly used when target entities are created together with the source entity and have a lifecycle dependent on the source.

### 3.1. Without cascade: new entities must be persisted appropriately

For example, `PurchaseOrder` has a collection of `OrderLine`, but the mapping does not declare cascade:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

```java
PurchaseOrder order = new PurchaseOrder();
OrderLine line = new OrderLine("SKU-01", 2);

order.addLine(line);
entityManager.persist(order);
entityManager.flush();
```

If `line` is a new entity referenced by a managed/new entity under a mapping without persist cascade, Hibernate may report an error referencing a transient entity on flush. The fix is to explicitly persist the child entity:

```java
entityManager.persist(order);
entityManager.persist(line);
```

or declare PERSIST cascade if the child genuinely belongs to the parent's lifecycle.

### 3.2. With PERSIST cascade

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

When calling:

```java
entityManager.persist(order);
```

Hibernate/JPA applies the persist operation to eligible target entities in the association with PERSIST cascade. The new child entities are brought into the persistence context and inserted according to ID, FK, and flush rules.

Example of two-sided synchronization helpers:

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }
}

@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

In this example, `OrderLine.order` is the owning side because it contains `@JoinColumn`. The `addLine` helper updates both the parent's collection and the FK-owning reference on the child. PERSIST cascade allows insert lifecycle to propagate from parent to child; the helper is what keeps the object graph consistent.

### 3.3. Persisting an existing or detached entity

PERSIST cascade is not a way to reattach a detached entity. If an association contains a detached entity incompatible with persist, the provider may throw an error such as `EntityExistsException` or a corresponding Hibernate exception, depending on state and detection timing.

For example, a `Customer` already existing in the database should not be recreated as a new object and persist-cascaded from an order. Typically, load a managed Customer:

```java
Customer customer =
    entityManager.find(Customer.class, customerId);

PurchaseOrder order = new PurchaseOrder(customer);
entityManager.persist(order);
```

Do not declare PERSIST cascade from order to customer just to "auto-save everything." Customer is an independent entity that can be referenced by many orders.

### 3.4. When should PERSIST be used?

Appropriate for:

- Order → OrderLine.
- Invoice → InvoiceLine.
- BlogPost → Attachment metadata owned exclusively by the post.
- Aggregate root → child entities created and saved together with the root.

Use caution with:

- Order → Customer.
- Employee → Department.
- Article → shared Category.
- Multiple entities referencing the same catalog item or user.

Practical rule: **cascade PERSIST when creating the parent naturally includes creating the children as part of the same business operation**.

## 4. CascadeType.MERGE

`MERGE` applies when merging state from a new or detached object into the current persistence context.

### 4.1. Merge does not attach the input object itself

```java
PurchaseOrder detached = loadFromPreviousRequest();

PurchaseOrder managed =
    entityManager.merge(detached);
```

`merge` copies state from `detached` into a corresponding managed instance and returns the managed instance. The input may remain detached. For subsequent operations, use the returned object:

```java
PurchaseOrder managed = entityManager.merge(detached);

managed.changeDeliveryNote("Deliver during business hours");
// Do not keep modifying detached expecting managed to pick up changes automatically.
```

This is an important piece of semantics: **merge copies state; it does not attach the input object to the Session**.

### 4.2. MERGE cascade on a graph

Suppose the mapping is:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.MERGE
)
private List<OrderLine> lines = new ArrayList<>();
```

When merging a detached `PurchaseOrder`, the merge operation can propagate to related `OrderLine` instances per the mapping. The provider merges the state of each target entity and maintains a managed graph per JPA semantics.

Example:

```java
@Transactional
public PurchaseOrder mergeOrderSnapshot(
        PurchaseOrder detachedOrder) {

    PurchaseOrder managed =
        entityManager.merge(detachedOrder);

    return managed;
}
```

This is only an example for a controlled snapshot. You should not take JSON from a client, deserialize it straight into an entity graph, and merge it without controlling modifiable fields, versions, ownership, cascades, and collection semantics.

### 4.3. MERGE cascade does not make PATCH safe

Suppose a client sends only:

```json
{
  "id": 42,
  "deliveryNote": "Call before delivery"
}
```

If the deserialized object has other fields as `null` or empty collections, merge may copy those values into the managed representation. Hibernate does not automatically know that "field omitted from request means leave unchanged."

For partial updates, use a request DTO and load the managed entity:

```java
@Transactional
public void changeNote(Long id, String note) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    order.changeDeliveryNote(note);
}
```

Merge is better suited when the application genuinely has a complete, trusted detached snapshot with clear graph-merging rules.

### 4.4. MERGE cascade and shared target entities

If an order has an association to Customer with MERGE cascade, merging the order can copy Customer state from the detached graph into the managed Customer. This can accidentally overwrite the customer's name, address, or status when the "edit order note" use case never intended to change them.

Do not cascade MERGE across every relationship simply because the source entity references the target entity. Ask: **does updating the source entity genuinely own the right to merge the target entity's state?**

## 5. CascadeType.REMOVE

`REMOVE` propagates the delete operation from the source entity to target entities in an association with remove cascade.

### 5.1. Example: deleting parent aggregate and children

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
```

When calling:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.remove(order);
```

related `OrderLine` entities can be marked removed via cascade. SQL deletes are synchronized upon flush and transaction commit.

### 5.2. REMOVE can fail if the target is still referenced

If a target entity is referenced by multiple other entities, deleting it can violate FKs or destroy data belonging to remaining objects.

For example, `Customer` used by many `PurchaseOrder`s:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

If `cascade = CascadeType.REMOVE` is declared on `PurchaseOrder.customer`, deleting one order can propagate remove to Customer. This is usually wrong: Customer is still referenced by other orders.

**Per Jakarta Persistence, REMOVE cascade should only be applied to OneToOne and OneToMany associations; applying it to ManyToOne or ManyToMany is non-portable.** With many-to-many relationships or references to shared entities, take special care to avoid deleting the target just because one source was deleted.

### 5.3. REMOVE cascade does not mean deleting every related database row directly

REMOVE cascade is an ORM lifecycle operation. It can cause Hibernate to load/traverse the graph and emit appropriate DELETE statements. The outcome is also affected by FK constraints, mappings, and transactions.

If the DB schema declares `ON DELETE CASCADE`, the database can automatically delete child rows when the parent row is deleted. That is a database-layer mechanism, distinct from JPA cascade. The two mechanisms can be combined, but must be designed to avoid redundant operations, stale caches, and false callback expectations.

## 6. CascadeType.REFRESH

`REFRESH` requests reloading entity state from the database and can propagate to related entities if the association declares REFRESH cascade.

### 6.1. Refreshing a managed entity

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.changeDeliveryNote("Unflushed change");

entityManager.refresh(order);
```

`refresh` reloads state from the database. Thus, unflushed Java changes on the entity can be **overwritten** with the values visible in the database. Refresh is not "save" or "flush"; it is a re-read operation.

If an entire graph needs reloading:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REFRESH
)
private List<OrderLine> lines;
```

then refresh on the order can propagate to eligible lines per the mapping. This may be desirable when refreshing a previously loaded graph, but can also overwrite unflushed changes in child entities.

### 6.2. When to use REFRESH?

Some scenarios:

- Database triggers or generated columns altered data and the application needs to re-read it.
- An external DB operation outside the ORM updated a row and the application wants to refresh a managed entity.
- Intentionally discarding unsaved Java changes and reloading DB state.

Do not call refresh arbitrarily after every operation. It can issue extra SELECTs, overwrite pending changes, and remains subject to transaction isolation. Inside a stable snapshot transaction, refresh does not necessarily see new commits from other transactions.

### 6.3. Cascade REFRESH requires caution

If a graph contains multiple managed entities with separate unflushed changes, refreshing the parent with REFRESH cascade can lose changes on the children. Only declare REFRESH cascade if synchronously reloading the entire graph is a clear business intent.

## 7. CascadeType.DETACH

`DETACH` propagates detaching an entity from the persistence context to related entities.

### 7.1. Detaching an entity

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.detach(order);

assert !entityManager.contains(order);
```

After detach, the object still exists in Java and its references remain intact, but Hibernate no longer dirty-checks that object in the current persistence context.

```java
entityManager.detach(order);

order.changeDeliveryNote("Changed only in RAM");
entityManager.flush();

// Do not expect flush to save changes on a detached order.
```

`detach` is neither update nor delete. It does not send the object's pending changes to the database; if changes were unflushed, they are not synchronized by the old persistence context merely by detaching.

### 7.2. Cascade DETACH

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.DETACH
)
private List<OrderLine> lines = new ArrayList<>();
```

When detaching the order, lines in an association with DETACH cascade are detached along with it. Without DETACH cascade, a related entity may remain managed if it is separately managed in the same context.

### 7.3. Why is DETACH needed?

Some cases may need it:

- Preventing an object from continuing to be dirty-checked in the context.
- Processing an isolated entity after flushing and wanting to reduce managed state.
- Controlling persistence context size when processing batches or large graphs.

In batch processing, `entityManager.clear()` usually detaches the entire context instead of detaching entities individually. However, clear does not auto-flush; changes to keep must be flushed before clearing.

Do not use DETACH to work around transaction design or replace DTOs. If the goal is merely returning data from an API, DTOs/projections are usually clearer.

## 8. Exact Meaning of CascadeType.ALL

`CascadeType.ALL` is shorthand for **five cascade types**:

```java
cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE,
    CascadeType.REMOVE,
    CascadeType.REFRESH,
    CascadeType.DETACH
}
```

Therefore:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines = new ArrayList<>();
```

is cascade-equivalent to declaring all five types above.

### 8.1. ALL does not include orphanRemoval

`orphanRemoval` is a separate mapping attribute, not a `CascadeType` value.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

The two parts have different meanings:

- `cascade = ALL`: propagates persist, merge, remove, refresh, and detach from order to line.
- `orphanRemoval = true`: when a line is removed from its owning relationship per orphan removal rules, JPA applies the remove operation to the orphan on flush per specification semantics.

If you only have `cascade = ALL` without `orphanRemoval = true`, removing an element from the collection **does not automatically mean deleting the child entity**. The outcome still depends on the owning side, nullable FK, and how helpers update the relationship. With a NOT NULL FK, simply removing the reference without deleting the child can lead to a constraint violation.

### 8.2. ALL does not include database ON DELETE CASCADE

`CascadeType.REMOVE` is the ORM propagating remove across the entity graph. `ON DELETE CASCADE` is a database constraint/action. The two mechanisms are not the same and are not enabled together automatically.

### 8.3. ALL does not mean cascading all Hibernate operations

Hibernate-specific APIs or operations like lock, evict, replicate, native SQL, and bulk mutations do not become cascaded simply by declaring `ALL`. `ALL` is solely the set of standard Jakarta Persistence CascadeType enum values.

### 8.4. ALL can be too broad

If the target entity has an independent lifecycle, `ALL` can bring unintended REMOVE or REFRESH/DETACH behavior. It is often better to declare only the cascades genuinely needed:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private List<OrderLine> lines = new ArrayList<>();
```

Or use `ALL` when the child belongs completely to the aggregate root and all five operations truly make sense.

## 9. Distinguishing CascadeType.REMOVE from orphanRemoval

These two features are often used together, but have different triggers.

| Situation | `cascade = REMOVE` | `orphanRemoval = true` |
|---|---|---|
| Calling `remove(parent)` | Propagates remove to target | Orphaned child entities are removed per orphan removal rules |
| Removing child from collection | Does not automatically delete child solely from REMOVE cascade | Can mark child for deletion on flush |
| Setting OneToOne association to null | Not a general trigger for REMOVE cascade | Can delete the orphaned child entity |
| Is it a `CascadeType` value? | Yes | No |
| Used for child with independent lifecycle? | Usually no | Not suitable if child is shared/independent |
| Association restrictions | REMOVE recommended for OneToOne/OneToMany per JPA | Intended for OneToOne/OneToMany |

### 9.1. Example of an aggregate with orphanRemoval

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.setOrder(null);
        }
    }
}
```

When `removeLine` is called, the object graph is updated. With orphanRemoval, Hibernate/JPA can schedule deleting the line from the database on flush. There is no need to call `entityManager.remove(line)` manually for orphans managed by the mapping.

The example helper setting the FK to null is only suitable if the domain/mapping permits that transient state. With `nullable=false`, the ORM can still perform orphan deletion per lifecycle, but code and SQL ordering must be verified against the actual mapping; do not use this helper to detach a child and keep it as an independent entity.

### 9.2. Child transferred to another parent

If an `OrderLine` can move to another order while keeping its identity, that is a sign to reconsider whether `orphanRemoval=true` is right. Removing the line from the old parent can schedule its deletion, making reassignment no longer a simple move operation.

`orphanRemoval` expresses strict lifecycle ownership: a child removed from its parent no longer exists as an independent entity. If the domain allows reassignment, design mappings/helpers and transaction operations accordingly.

## 10. Cascade Does Not Replace Synchronizing Both Sides of a Relationship

Cascade controls **lifecycle operation propagation**. It does not automatically fix all Java references on both sides.

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

If you only call:

```java
order.getLines().add(line);
entityManager.persist(order);
```

without setting `line.order`, the owning side still has no value. Hibernate may fail to write the FK properly or raise a NOT NULL error.

The helper should do both:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}
```

Similarly when removing, handle the owning side and orphan semantics according to the domain. **Cascade is not an association synchronization tool.**

## 11. Choosing Cascade Based on Actual Entity Lifecycle

An easy design heuristic is to distinguish:

- **Owned child:** meaningful only within the parent aggregate; lifecycle depends on the parent.
- **Shared reference:** usable by multiple entities; has its own lifecycle.
- **Independent entity:** exists independently and only links to other entities for reference or business processes.

Examples:

| Relationship | Characteristic | Configuration commonly considered |
|---|---|---|
| PurchaseOrder → OrderLine | Order line belongs exclusively to order | PERSIST, MERGE; often REMOVE/ALL and orphanRemoval if domain requires |
| Invoice → InvoiceLine | Invoice line belongs to invoice | Similar to aggregate child |
| BlogPost → Comment | Comment may belong to post lifecycle | PERSIST/MERGE/REMOVE depending on deletion policy |
| PurchaseOrder → Customer | Customer shared across many orders | Usually no REMOVE cascade; possibly no cascade or very selective cascade |
| Employee → Department | Department referenced by many employees | No REMOVE cascade |
| Article → Tag (ManyToMany) | Tag shared across many articles | Avoid REMOVE cascade; usually manipulate join table |
| User → Role (ManyToMany) | Role shared | Avoid REMOVE cascade to Role |

### 11.1. Why not cascade ALL from ManyToOne?

Example:

```java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL
)
@JoinColumn(name = "customer_id")
private Customer customer;
```

When deleting a PurchaseOrder, REMOVE cascade can propagate to Customer. Yet Customer may have hundreds of other orders. That violates domain lifecycle ownership and can violate FKs.

With `ManyToOne`, the association usually points to a shared entity, so the safe configuration is normally no cascade or cascading only a specific operation when there is a clear reason. In particular, JPA does not guarantee portability for REMOVE cascade on ManyToOne.

### 11.2. Why not cascade ALL from ManyToMany?

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Tag> tags = new HashSet<>();
```

A tag can be used by many articles. Deleting an article should not delete the tag. With ManyToMany, removing a link usually needs to delete a row in the join table, not the Tag entity. REMOVE cascade can delete a shared target and violate constraints from other articles.

Usually only cascade operations suited to how tags are created/managed, or do not cascade if Tag is a separately administered shared catalog.

## 12. Cascade and Database ON DELETE CASCADE

Both mechanisms may mention the word "cascade," but they operate at two different layers.

### 12.1. JPA REMOVE cascade

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

When the application calls `entityManager.remove(order)`, JPA/Hibernate propagates remove across the graph per the mapping. The ORM can execute multiple DELETE statements and corresponding lifecycle callbacks.

### 12.2. Database foreign key ON DELETE CASCADE

```sql
CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    CONSTRAINT fk_order_line
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
        ON DELETE CASCADE
);
```

When the database executes a DELETE on `purchase_orders`, the DBMS automatically deletes referencing `order_lines` rows per the FK rule. This mechanism still works with direct SQL outside Hibernate.

### 12.3. Comparison

| Criterion | JPA `CascadeType.REMOVE` | Database `ON DELETE CASCADE` |
|---|---|---|
| Execution layer | ORM/JPA lifecycle | Database FK engine |
| Trigger | `EntityManager.remove(parent)` and cascade mapping | SQL DELETE of parent row |
| JPA callbacks per child | Can be invoked per ORM lifecycle | Does not automatically invoke Java callbacks |
| Applies to native SQL outside ORM | Not applied automatically | Yes, if FK rule is declared in DB |
| Cache/persistence context | Hibernate manages participating lifecycle entities | Entities/caches can go stale if DB deletes children without ORM knowing |
| Schema dependency | Cascade mapping | Actual FK constraint |
| Impact on bulk delete | Bulk DML bypasses entity lifecycle cascade | DB FK cascade can still run |

If using DB cascade, consider how Hibernate learns children were deleted by the DB, along with second-level cache/query cache and managed collections. A native/bulk DELETE can leave the persistence context holding references to children that no longer exist in the DB.

Hibernate has mapping-specific capabilities such as `@OnDelete` in certain configurations, but this is a Hibernate-specific feature and must be verified for your exact version. Do not lump it into the standard semantics of `CascadeType.REMOVE`.

## 13. Cascade Differs from Bulk JPQL/HQL DELETE

A statement like:

```java
entityManager.createQuery(
    "delete from PurchaseOrder o where o.status = :status")
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

is a direct bulk mutation on the database. It is **not equivalent** to:

```java
List<PurchaseOrder> orders = ...;

for (PurchaseOrder order : orders) {
    entityManager.remove(order);
}
```

Therefore, bulk DELETE does not iterate over each entity to apply JPA REMOVE cascade, orphan removal, callbacks, or domain methods like normal lifecycle operations. If the DB has `ON DELETE CASCADE`, the database can still delete children per the FK rule.

Bulk update/delete can also make existing managed entities in the persistence context stale. Flush pending ORM changes beforehand if ordering requires it, then refresh/clear or close the context appropriately. `clear()` detaches everything and does not auto-flush.

## 14. Detailed Cascade and Lifecycle Behavior per Operation

The following table summarizes how operations interact with associations:

| Operation on source | With corresponding cascade | Without cascade |
|---|---|---|
| `persist(parent)` | Eligible target entities persisted per mapping | Target entity not auto-persisted |
| `merge(parent)` | Target entity state merged into managed graph | No merge cascade from that association |
| `remove(parent)` | Target entity removed per cascade | Target entity not auto-removed; FK/constraints must still hold |
| `refresh(parent)` | Target entity refreshed per cascade | Target entity not auto-refreshed |
| `detach(parent)` | Target entity detached per cascade | Target entity may remain managed independently |

Cascade does not automatically make a source operation valid if a target entity is in an incompatible state. For example, persisting a parent referencing a detached child without appropriate management can still fail; cascade is not a tool to legitimize every object graph.

### 14.1. Cascade does not propagate all field changes

Once two entities are managed, editing:

```java
order.getCustomer().rename("New Name");
```

does not require MERGE cascade for Hibernate to dirty-check Customer if Customer **is already managed in the same persistence context**. MERGE cascade only relates to the merge operation. A modified managed Customer will be dirty-checked under its own lifecycle, regardless of whether Order has MERGE cascade.

This is a commonly confused distinction: cascade controls **operation propagation**, not ownership of all field changes on the target entity.

## 15. Cascade with Managed, Detached, and New States

### 15.1. Parent managed, child new

If a new child is added to an association with PERSIST cascade and flushed, Hibernate can persist the child. Without cascade, the application must persist the child separately or use an appropriate mapping/flow.

### 15.2. Parent detached, child detached

When merging a parent with MERGE cascade, child states can be copied into the managed graph. Use the object returned by merge and ensure graph identity/versions do not conflict.

### 15.3. Parent managed, child detached

You cannot assume simply assigning a detached child to an association will make Hibernate auto-attach the child. If the target entity is unmanaged or not managed properly, flush may report a transient/detached reference or another error. Load a managed reference with `find`/`getReference` or merge properly before attaching.

### 15.4. Parent removed

REMOVE cascade propagates to configured children. If a child references another shared entity, do not cascade REMOVE onward to those entities without a genuine lifecycle dependency.

### 15.5. Refresh and detach on a graph

REFRESH and DETACH also follow entity and association states. If a child is managed without cascade, refreshing the parent does not by default reload the child; detaching the parent does not by default detach every entity it referenced without DETACH cascade.

## 16. A Common Practical Aggregate Mapping

Example modeling an order with private order lines and a reference to a shared customer.

### 16.1. PurchaseOrder owns the child collection

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        this.customer = Objects.requireNonNull(customer);
    }

    public void addLine(String sku, int quantity) {
        OrderLine line = new OrderLine(sku, quantity);
        line.setOrder(this);
        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.setOrder(null);
        }
    }

    public Long getId() {
        return id;
    }
}
```

`Customer` has no cascade. This is deliberate: a customer has an independent lifecycle and can be referenced by many orders.

### 16.2. OrderLine as the child

```java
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
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        this.sku = Objects.requireNonNull(sku);
        this.quantity = quantity;
    }

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

`setOrder` can be package-private so callers outside the domain cannot mutate one side independently. In the example, `orphanRemoval` expresses that a line belongs exclusively to an order. If the domain allows moving lines between orders, redesign the lifecycle and do not assume orphan removal still fits.

### 16.3. Order creation service

```java
@Transactional
public Long createOrder(Long customerId, List<LineInput> inputs) {
    Customer customer =
        entityManager.find(Customer.class, customerId);

    if (customer == null) {
        throw new NoSuchElementException("Customer not found");
    }

    PurchaseOrder order = new PurchaseOrder(customer);

    for (LineInput input : inputs) {
        order.addLine(input.sku(), input.quantity());
    }

    entityManager.persist(order);
    // Cascade ALL includes PERSIST to OrderLine.
    // Does not persist or REMOVE-cascade to Customer.

    return order.getId();
}
```

```java
public record LineInput(String sku, int quantity) {}
```

### 16.4. Order deletion service

```java
@Transactional
public void deleteOrder(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        return;
    }

    entityManager.remove(order);
    // REMOVE propagates to OrderLine via cascade ALL.
    // Customer is not deleted.
}
```

This is the key idea of aggregate-based cascading: operations on the root affect children owned by the root, while references to shared entities remain independent.

## 17. Choosing ALL vs. Listing Individual Cascades

There is no rule that `ALL` is always better or always worse. The decision depends on the actual lifecycle.

### 17.1. When ALL can make sense

- The target entity is completely owned by the source entity.
- Creating the source requires creating children.
- Merging the source graph requires merging the child graph.
- Deleting the source means children cannot exist independently.
- Refreshing/detaching the source should take children along.
- No shared entity can be accidentally deleted through that association.

In a simple aggregate, `cascade = ALL` helps the mapping express the complete lifecycle relationship.

### 17.2. When only a few cascades are needed

For example, an entity with a relationship to audit metadata or a value-related entity that only needs persist/merge. If you do not want remove, refresh, or detach to propagate, list them explicitly:

```java
@OneToOne(
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    }
)
private DraftMetadata draftMetadata;
```

### 17.3. When not to cascade

- The target entity is shared across multiple sources.
- The association is purely a read reference.
- The parent does not own the child's lifecycle.
- The target entity has independent permissions/lifecycle.
- Removing the parent does not mean removing the target.
- Detached graphs are untrusted or incomplete for merging.

Examples:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

```java
@ManyToMany
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

In these examples, REMOVE/ALL cascade is usually inappropriate if Department/Tag is shared.

## 18. Common Mistakes When Configuring Cascade

### 18.1. Cascade ALL on ManyToOne deletes shared entities

**Symptom:** deleting an order causes Hibernate to try deleting the Customer, resulting in an FK violation or unintended data deletion.

**Cause:** ALL includes REMOVE and was declared on an association referencing an entity with an independent lifecycle.

**Resolution:** remove REMOVE/ALL cascade; load and assign a managed Customer; only declare PERSIST/MERGE when there is a specific business reason compatible with the mapping.

### 18.2. Missing PERSIST cascade for new children

**Symptom:** flush reports a transient object/reference or fails to persist children as intended.

**Cause:** parent is persisted, but new children are unmanaged and the association lacks PERSIST cascade.

**Resolution:** persist children separately or declare PERSIST cascade on the association owning child lifecycle; also update the owning side.

### 18.3. Using merge to PATCH an entity

**Symptom:** fields not sent by the client become null or collections are modified unexpectedly.

**Cause:** merge copies input object state without understanding HTTP PATCH absent-field semantics.

**Resolution:** DTO command + load managed entity + domain methods; only merge complete, controlled snapshots.

### 18.4. Assuming Cascade REMOVE deletes children when removed from a collection

**Symptom:** removing a line from a collection leaves the row in the DB or causes FK null/constraint errors.

**Cause:** REMOVE cascade triggers when removing the parent, not on every association removal operation.

**Resolution:** use orphanRemoval if the child truly belongs exclusively to the parent; or call remove explicitly when the domain allows.

### 18.5. Confusing orphanRemoval with ALL

**Symptom:** mapping has cascade ALL, but removing a child from the collection does not produce the expected DELETE.

**Cause:** ALL does not include orphanRemoval.

**Resolution:** declare `orphanRemoval=true` separately and only use it on OneToOne/OneToMany associations with private ownership.

### 18.6. Cascade does not fix the owning side

**Symptom:** persisting the graph succeeds, but FK is null/wrong.

**Cause:** only modifying the inverse collection; cascade does not synchronize both sides.

**Resolution:** write add/remove link helpers that update both the owning side and inverse side.

### 18.7. REFRESH cascade loses unflushed changes

**Symptom:** a recently modified Java field suddenly reverts to the DB value.

**Cause:** refresh reloads database state and can cascade to children.

**Resolution:** only refresh when intentionally discarding pending state and re-reading the DB; flush beforehand to keep changes, while considering transaction isolation.

### 18.8. DETACH cascade stops tracking entities

**Symptom:** modifying a child after detaching the parent does not save on flush.

**Cause:** DETACH cascade detached the child from the persistence context.

**Resolution:** use managed entities in a new transaction or merge deliberately; operate on the instance returned by merge.

### 18.9. Bulk DELETE does not run JPA cascades

**Symptom:** deleting parent via JPQL bulk leaves children behind or FK constraints block deletion.

**Cause:** bulk mutation does not invoke per-entity remove lifecycle.

**Resolution:** use entity remove/cascade or design DB FK ON DELETE CASCADE intentionally; synchronize persistence context/cache after bulk operations.

### 18.10. Cascading on large graphs generates too much SQL

**Symptom:** persisting/merging/removing a root causes many SELECT/INSERT/UPDATE/DELETEs and long transactions.

**Cause:** cascade traverses a large graph, many children/associations, or triggers lazy loads.

**Resolution:** narrow the aggregate, load graphs per use case, batch/chunk transactions appropriately, and do not cascade across unowned entities.

## 19. Cascade and Performance

Cascade is convenient for aggregate lifecycles, but not free. Hibernate must process the graph and may issue additional queries or SQL.

### 19.1. Merging large graphs

Merging a root with thousands of children can force the provider to find managed counterparts, load data, and copy state. If the detached graph came from a request, merge also risks copying missing/invalid values.

Only use merge for graphs genuinely needing merging; for small updates, loading the managed entity and editing a few fields is usually simpler and cheaper.

### 19.2. Removing large graphs

REMOVE cascade can produce many DELETE statements depending on batching and mapping. Deleting millions of children by loading the entire graph into the persistence context can consume excessive memory and time. If bulk deletion is needed, design DB constraints, auditing, callbacks, and caches explicitly rather than expecting JPA cascade to apply to bulk queries.

### 19.3. Refreshing large graphs

REFRESH cascade can reload many related entities. Only use when refreshing the entire graph is required; if one generated field needs re-reading, refresh only the relevant entity/field via an appropriate mechanism rather than refreshing the entire aggregate.

### 19.4. Detaching large graphs

DETACH cascade can be useful to detach a specific graph, though in batch processing it may be simpler to flush and clear the entire persistence context per chunk. Ensure no pending work to keep remains before clearing.

## 20. Testing Cascade Properly

Verify not just object state in RAM, but the database after flush/clear/reload. Example tests for Order/OrderLine:

### 20.1. PERSIST cascade

```java
@Test
@Transactional
void persistCascadesToOrderLines() {
    PurchaseOrder order = new PurchaseOrder(customer);

    order.addLine("SKU-01", 2);
    order.addLine("SKU-02", 1);

    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertEquals(2, reloaded.getLines().size());
}
```

Assumes `customer` is a valid managed entity and the mapping has PERSIST cascade to lines. Tests should prepare fixtures using an appropriate real/embedded database.

### 20.2. REMOVE cascade

```java
@Test
@Transactional
void removeCascadesToOwnedLines() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    entityManager.remove(order);
    entityManager.flush();
    entityManager.clear();

    assertNull(
        entityManager.find(PurchaseOrder.class, orderId)
    );

    Long lineCount = entityManager.createQuery(
        "select count(l) from OrderLine l where l.order.id = :id",
        Long.class
    )
    .setParameter("id", orderId)
    .getSingleResult();

    assertEquals(0L, lineCount);
}
```

This test verifies lifecycle cascade on the example mapping. If the database uses ON DELETE CASCADE instead of JPA cascade, design tests for the DB mechanism and cache accordingly.

### 20.3. Orphan removal

```java
@Test
@Transactional
void removingLineDeletesOrphan() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    OrderLine line = order.getLines().get(0);
    Long lineId = line.getId();

    order.removeLine(line);
    entityManager.flush();
    entityManager.clear();

    assertNull(
        entityManager.find(OrderLine.class, lineId)
    );
}
```

This test proves `orphanRemoval=true`, not merely cascade ALL.

### 20.4. MERGE returns a managed instance

```java
@Test
@Transactional
void mergeReturnsManagedCopy() {
    PurchaseOrder detached =
        entityManager.find(PurchaseOrder.class, orderId);

    entityManager.detach(detached);
    assertFalse(entityManager.contains(detached));

    PurchaseOrder managed =
        entityManager.merge(detached);

    assertTrue(entityManager.contains(managed));
    assertFalse(entityManager.contains(detached));
}
```

In real tests, ensure the input object is genuinely detached and not re-managed as the same instance by the test framework.

### 20.5. REFRESH discards pending changes

```java
@Test
@Transactional
void refreshReloadsDatabaseState() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    String original = order.getDeliveryNote();

    order.changeDeliveryNote("Temporary");
    entityManager.refresh(order);

    assertEquals(original, order.getDeliveryNote());
}
```

This tests the meaning of refresh: unflushed pending changes are replaced by DB state visible to the transaction. Do not use this test to claim refresh always sees new commits from other transactions across all isolation levels.

### 20.6. DETACH stops dirty checking

```java
@Test
@Transactional
void detachedChangesAreNotFlushed() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    String original = order.getDeliveryNote();

    entityManager.detach(order);
    order.changeDeliveryNote("Detached change");

    entityManager.flush();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertEquals(original, reloaded.getDeliveryNote());
}
```

The test should use a transaction with a clear fixture and ensure no other operation wrote the same field.

## 21. Process for Choosing Cascade on an Association

Before declaring cascade, answer these questions:

1. **Does the target entity have a lifecycle dependent on the source entity?** If not, do not cascade REMOVE/ALL.
2. **When creating the source, do we need to create the target?** If yes, consider PERSIST.
3. **When merging a source snapshot, do we own merging the target's state?** If yes, consider MERGE.
4. **When deleting the source, must the target disappear?** If yes, consider REMOVE and JPA-supported association types.
5. **When refreshing the source, do we want to overwrite unflushed state on the target?** If intentional, consider REFRESH.
6. **When detaching the source, should the target also stop being managed?** If yes, consider DETACH.
7. **When removing the target from the relationship, does that mean deleting the target entity?** If yes, consider orphanRemoval separately.
8. **Is the target entity shared elsewhere?** If yes, avoid REMOVE/orphanRemoval.
9. **Is the owning side updated properly?** Cascade does not replace two-sided synchronization helpers.
10. **Are there bulk/native SQL operations or DB cascades?** Identify which caches, callbacks, and lifecycles are bypassed.

### 21.1. A simple decision table

| Relationship | Persist | Merge | Remove | Refresh | Detach | ALL? |
|---|---|---|---|---|---|---|
| Aggregate root → private child | Usually yes | Usually yes if merging graph | Yes if child dies with root | As needed | As needed | Can fit |
| Order → shared Customer | Usually no | Usually no | No | Only with reason | Only with reason | Usually no |
| Article → shared Tag | Per tag management flow | Per tag management flow | Avoid | Rarely needed | Rarely needed | Usually no |
| Parent → private metadata | Can have | Can have | Can have | As needed | As needed | Possible |
| Entity → read-only/report entity | Usually no | Usually no | No | Possibly no | As needed | No |

This table is only a design guide; the domain's real lifecycle determines the final configuration.

## 22. Conclusion

**Cascade determines which JPA lifecycle operations propagate from source entity to target entity.** The five standard types are `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. `CascadeType.ALL` is shorthand for all five, but **does not include orphanRemoval and is not database ON DELETE CASCADE**.

Apply cascade according to lifecycle ownership:

- For private children of an aggregate, PERSIST/MERGE/REMOVE or ALL may make sense; orphanRemoval fits when removing a child from the relationship means deleting it.
- For shared entities such as Customer, Department, or Tag, do not cascade REMOVE/ALL carelessly.
- For refresh/detach, only cascade when you genuinely want the entire graph reloaded or removed from the persistence context together.
- Always keep cascade separate from owning side, transactions, dirty checking, and database-level cascade mechanisms.

Good cascade configuration makes aggregate operations natural and consistent. Overly broad configuration can cause accidental data deletion, state overwrites, large queries, or a hard-to-control persistence context.

### References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — lifecycle operations, relationship mappings, cascade semantics, orphan removal, and entity removal.
- [Jakarta Persistence API: CascadeType](https://jakarta.ee/specifications/persistence/) — values `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, `DETACH`, and `ALL`.
- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — entity associations, cascading, orphan removal, persistence context, and flushing.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — related Hibernate-specific annotations and APIs.

When implementing, cross-check against your exact Hibernate/Jakarta Persistence version and DBMS. In particular, REMOVE cascade on ManyToOne/ManyToMany, SQL ordering, orphan removal, and database FK cascades must be verified against the actual mapping and schema.
