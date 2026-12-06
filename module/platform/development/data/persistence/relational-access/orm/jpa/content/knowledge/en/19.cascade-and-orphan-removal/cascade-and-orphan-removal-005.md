# The Role of REFRESH and DETACH in Propagation

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Cascade and orphanRemoval

In applications using Jakarta Persistence (JPA), an entity often has relationships with many other entities. When a lifecycle operation is invoked on a root entity, JPA can **propagate** that operation across associations declared with `cascade`. Two important yet frequently overlooked cascade types are **`CascadeType.REFRESH`** and **`CascadeType.DETACH`**.

- `REFRESH`: extends the operation of **refreshing persistent state from the database** to related entities.
- `DETACH`: extends the operation of **detaching an entity from the persistence context** to related entities.

These two operations **are not DELETE**, do not commit/roll back transactions on their own, and are not synonymous with `orphanRemoval=true`. REFRESH can overwrite unflushed changes; DETACH can cause unflushed changes to stop being saved automatically because the entity is no longer tracked. To use them safely, you must understand **cascade direction**, **managed/detached state**, **flush timing**, and **business lifecycle boundaries**.

## 1. Lesson objectives

After this lesson, you will be able to:

1. Describe the distinct roles of `EntityManager.refresh()` and `EntityManager.detach()`.
2. Explain why `CascadeType.REFRESH` can alter the state of **multiple managed entities** with a single call on the parent.
3. Explain why `CascadeType.DETACH` causes an entire branch of an entity graph to stop being tracked by dirty checking.
4. Distinguish cascade from the foreign key owning side in bidirectional relationships.
5. Analyze the effects when an association has cascade REFRESH, cascade DETACH, both, or no cascade.
6. Write Java/JPA examples with parent and child entities, verifying state yourself using `em.contains()`.
7. Compare `detach()`, `clear()`, and `close()`.
8. Distinguish REFRESH/DETACH from `CascadeType.REMOVE` and `orphanRemoval=true`.
9. Understand the impact of flush, rollback, lazy loading, transactions, and optimistic locking.
10. Evaluate when to enable or avoid cascade on entities with **independent lifecycles** or **shared across multiple parents**.
11. Read SQL logs and design controlled experiments with and without cascade.
12. Avoid using refresh or detach as a "workaround" for a failed transaction.

## 2. Persistence context and entity states

The persistence context is the region where JPA manages entity instances and their persistent state.

| State | Meaning | Dirty checking |
|---|---|---|
| **New/transient** | Newly created object, not yet placed in context | No |
| **Managed** | Entity currently managed by the context | Yes, under appropriate transaction/flush conditions |
| **Detached** | Entity no longer managed by the context | No |
| **Removed** | Entity marked for removal per JPA lifecycle | Not treated as an active normal entity |

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

System.out.println(em.contains(order)); // true if found.
```

When managed, the provider can track changes such as:

```java
order.changeNote("New note");
```

However, context operations affect state:

```java
em.refresh(order); // Reload persistent state from DB.
em.detach(order);  // Detach order from context.
```

After a successful refresh, `order` remains managed. After detach, `order` is no longer managed in that EntityManager. **Cascade** decides whether entities referenced by associations also undergo the corresponding operation.

### 2.1. Database rows and Java objects are two different things

A detached entity still has an ID and Java fields; that does not mean the database row was deleted. Conversely, a managed entity can hold uncommitted in-memory changes. Therefore, always ask separately:

- **Java:** which objects are currently managed?
- **Database:** which data has been flushed, committed, or rolled back?

These two questions prevent conflating REFRESH or DETACH with write/delete operations.

## 3. CascadeType overview

The `jakarta.persistence.CascadeType` enum has these values:

| CascadeType | When is it propagated? | Main effect |
|---|---|---|
| `PERSIST` | `em.persist(parent)` | Manages related new entities |
| `MERGE` | `em.merge(parent)` | Copies state into managed entities |
| `REMOVE` | `em.remove(parent)` | Requests removal of related entities |
| `REFRESH` | `em.refresh(parent)` | Reloads related state from the database |
| `DETACH` | `em.detach(parent)` | Detaches related entities from context |
| `ALL` | All of the above operations | Includes REFRESH, DETACH, and REMOVE |

One or multiple cascade types can be declared:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REFRESH,
        CascadeType.DETACH
    }
)
private List<OrderLine> lines = new ArrayList<>();
```

`CascadeType.ALL` is not a "safe default." On an association to a shared entity, especially `@ManyToOne` or `@ManyToMany`, using ALL can propagate `REMOVE` unexpectedly. REFRESH/DETACH can also affect other parts of the unit of work.

### 3.1. Cascade is a lifecycle policy, not SQL FK CASCADE

JPA cascade is an **entity operation propagation rule**. It is not equivalent to:

```sql
FOREIGN KEY (...) REFERENCES ... ON DELETE CASCADE
```

DB cascade is a database mechanism when deleting a parent; JPA REFRESH/DETACH does not ask the database to delete rows.

## 4. Understanding propagation direction

Suppose a one-to-many relationship:

```text
PurchaseOrder 1 ------ N OrderLine

PurchaseOrder.lines:
  @OneToMany(mappedBy = "order",
             cascade = {REFRESH, DETACH})

OrderLine.order:
  @ManyToOne
  @JoinColumn(name = "order_id")
```

If cascade is placed on `PurchaseOrder.lines`:

```text
em.refresh(order)
    |
    +-- REFRESH Order
    +-- REFRESH Line A
    +-- REFRESH Line B

em.detach(order)
    |
    +-- DETACH Order
    +-- DETACH Line A
    +-- DETACH Line B
```

Yet when no cascade is declared on `OrderLine.order`:

```java
em.refresh(line); // Does not auto-propagate to Order.
em.detach(line);  // Does not auto-propagate to Order.
```

**Cascade is directional.** It travels from the entity being operated on across **associations configured with cascade on that entity's side**. A bidirectional relationship must not be read as cascade automatically traveling both ways.

### 4.1. Owning side and cascade direction are two separate concerns

In the example:

- `OrderLine.order` is the owning side because it maps the `order_id` FK column.
- `PurchaseOrder.lines` is the inverse side because it uses `mappedBy="order"`.
- REFRESH/DETACH cascade placed on the **inverse side** still propagates from Order down to Lines.

The owning side determines who manages the FK, whereas cascade determines the path of lifecycle operations. There is no need to move cascade to the owning side simply because the FK column lives on the child table.

## 5. Sample model: PurchaseOrder and OrderLine

We use an order aggregate: each `OrderLine` belongs to only one `PurchaseOrder`. This is a reasonable case to examine cascades from owner down to children.

### 5.1. Schema

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    note VARCHAR(255),
    version BIGINT NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT chk_order_lines_quantity CHECK (quantity > 0)
);
```

DDL is illustrative; IDENTITY syntax varies across DBMSs. The main point is that `order_lines.order_id` points to `purchase_orders.id`.

### 5.2. Parent entity

```java
package demo.domain;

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
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number",
            nullable = false, unique = true, length = 40)
    private String orderNumber;

    @Column(name = "note", length = 255)
    private String note;

    @Version
    private Long version;

    @OneToMany(
        mappedBy = "order",
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REFRESH,
            CascadeType.DETACH
        },
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // JPA
    }

    public PurchaseOrder(String orderNumber, String note) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.note = note;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getNote() {
        return note;
    }

    public Long getVersion() {
        return version;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void changeNote(String newNote) {
        this.note = newNote;
    }

    public void addLine(String sku, int quantity) {
        lines.add(new OrderLine(this, sku, quantity));
    }

    public void removeLine(OrderLine line) {
        Objects.requireNonNull(line);

        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }
}
```

### 5.3. Child entity

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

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

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Version
    private Long version;

    protected OrderLine() {
        // JPA
    }

    OrderLine(PurchaseOrder order, String sku, int quantity) {
        this.order = Objects.requireNonNull(order);
        this.sku = Objects.requireNonNull(sku);
        changeQuantity(quantity);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Long getVersion() {
        return version;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }

        quantity = newQuantity;
    }

    void detachFromOrder() {
        this.order = null;
    }
}
```

**Things to notice:**

1. Each Order and Line is an entity with its own ID.
2. `OrderLine.order` is the side managing the FK.
3. `PurchaseOrder.lines` is the inverse side yet carries REFRESH/DETACH cascades.
4. `OrderLine.order` has no cascade, so operations on Line do not auto-propagate back to Order.
5. `orphanRemoval=true` is a policy for **deleting children when leaving the lifecycle-owning association**, not a REFRESH or DETACH cascade.
6. `@Version` on both entities illustrates concurrency/optimistic locking; it does not decide cascade.
7. The getter returns a read-only view so association mutations go through aggregate helpers.
8. This model is only for the lesson: real order business logic also requires totals, pricing, SKU handling, order states, and many other invariants.

### 5.4. Creating seed data

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        PurchaseOrder order =
            new PurchaseOrder("ORD-001", "Initial note");

        order.addLine("SKU-A", 2);
        order.addLine("SKU-B", 5);

        em.persist(order);
        tx.commit();

        System.out.println("Order ID: " + order.getId());
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;
    }
} finally {
    em.close();
}
```

Because the association has `CascadeType.PERSIST`, persisting Order persists new Lines in the collection per the mapping. After creating seed data, use a **new EntityManager** for each experiment so you do not confuse first-level cache data with committed data.

## 6. REFRESH: reloading managed state from the database

`EntityManager.refresh(entity)` asks the provider to refresh the persistent state of **a managed entity** from the database.

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.changeNote("Temporary note");

em.refresh(order);
```

Suppose the database stores:

```text
purchase_orders.note = "Initial note"
```

and the local change `"Temporary note"` has not been flushed; when refresh succeeds:

```text
Before refresh:
  order.note = "Temporary note"

After refresh:
  order.note = "Initial note"
  em.contains(order) = true
```

REFRESH **does not detach** the entity; the instance stays managed. The primary effect is **overwriting persistent state held in memory** with state read from the database.

### 6.1. Refresh is not like find()

```java
PurchaseOrder first =
    em.find(PurchaseOrder.class, orderId);

PurchaseOrder second =
    em.find(PurchaseOrder.class, orderId);
```

In the same context, both variables typically reference **the same managed Java instance**, and the second `find` does not necessarily issue a new SQL SELECT.

`refresh(first)` differs: it is an explicit request to **reload state** of a managed entity, rather than just retrieving the entity identity from context. Hence it can be used when the context holds stale data due to another transaction, DB triggers, or SQL executed outside the ORM.

### 6.2. Refreshed state is not an "absolute latest global result"

REFRESH reads under current database and transaction isolation rules. If the transaction is at a given isolation level or data is concurrently changed by another transaction, refresh does not create a system-wide synchronization protocol. It does not guarantee a "globally newest across the world" answer at every instant.

## 7. CascadeType.REFRESH: refreshing related parts too

For example, Order has:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REFRESH
)
private List<OrderLine> lines;
```

When:

```java
em.refresh(order);
```

JPA refreshes Order and **propagates the refresh operation** to related OrderLines per configuration. Thus, if an unflushed edit was made to a managed Line, the Line's local state can be overwritten.

### 7.1. Concrete example

Suppose the database already committed:

```text
Order#10.note = "Initial note"
Line#100.quantity = 2
```

In a new transaction:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

order.changeNote("Draft");
line.changeQuantity(99);

em.refresh(order);
```

With REFRESH cascade on the association and no prior flush of local changes, the expected outcome on successful refresh is:

```text
order.note returns to "Initial note"
line.quantity returns to 2

em.contains(order) == true
em.contains(line) == true
```

This is very different from calling `detach()`. Both objects remain managed; only persistent state was reloaded.

### 7.2. Without declaring REFRESH

If `Order.lines` **lacks** `CascadeType.REFRESH` or `CascadeType.ALL`, calling:

```java
em.refresh(order);
```

does not require JPA to refresh **each Line** via cascade. A managed Line with local values may continue holding that state. The provider may update association/collection parts according to its own rules, so do not absolutize that every reference or list membership always stays untouched. However, **refreshing the parent does not replace refreshing children without cascade**.

### 7.3. When is it beneficial?

Cascade REFRESH can be helpful if Order and Lines form a small aggregate with clear ownership and the use case **intentionally reloads the entire aggregate** (e.g., "Reload last saved version" in an editing UI).

Conversely, when you only need to refresh a single Line:

```java
OrderLine line = em.find(OrderLine.class, lineId);
em.refresh(line);
```

usually has a more controllable scope than refreshing an Order with hundreds of children.

## 8. REFRESH can discard local edits

A common design mistake:

```java
order.changeNote("Customer just edited the note");
line.changeQuantity(10);

// A helper assumes refreshing order is always safe:
em.refresh(order);
```

If the association has cascade REFRESH, **both the edited note and the edited quantity that were not flushed** can be overwritten. REFRESH is not a pure read operation with no side effects on the object graph.

In editing workflows:

- If you want to keep unsaved changes, do not refresh the graph arbitrarily.
- If you want user confirmation to "Discard changes," determine the exact scope to revert.
- If there is an optimistic locking conflict, do not refresh and silently overwrite the user's intent.
- If you only need to view current data, use a query/projection/DTO in a separate context rather than refreshing a managed aggregate being edited.

### 8.1. Do not use refresh to undo flushed SQL

Example:

```java
tx.begin();

line.changeQuantity(15);
em.flush();       // UPDATE may have already run in TX.

em.refresh(line); // Not a rollback of UPDATE.

tx.commit();
```

If flush already wrote `quantity=15` to the database **inside this transaction**, refresh may simply read back `15` because the transaction sees its own changes.

To cancel the entire transaction, use:

```java
tx.rollback();
```

Do not use refresh instead of rollback. A provider can flush at different times depending on operations, generators, and flush mode, so control the unit of work instead of relying on a rigid SQL timeline.

### 8.2. If refresh happens after an exception at flush

```java
try {
    em.flush(); // May throw constraint exception.
} catch (RuntimeException ex) {
    em.refresh(order); // Not a cure for a broken transaction.
}
```

A persistence error can mark the transaction rollback-only or leave the context unfit to continue. The generally safe approach is to roll back, end the unit of work, and load data in a new transaction/context if needed.

## 9. REFRESH and version/concurrency

An entity with:

```java
@Version
private Long version;
```

supports optimistic locking on updates. Suppose:

```text
Transaction A:
  load Line#100, version=3, quantity=2

Transaction B:
  load Line#100, version=3
  quantity=4
  commit -> version=4

Transaction A:
  still holding version=3 in context
```

If A updates with the stale version, the provider can report `OptimisticLockException` at flush/commit.

`em.refresh(line)` can reload state and version per transaction visibility, yet that **can erase A's local changes**. It does not automatically resolve business conflicts.

A proper workflow when a conflict occurs:

1. Roll back the failed transaction.
2. Open a new transaction/context.
3. Load the committed data.
4. Compare versions or change intent.
5. Decide which edits to keep, prompt the user to confirm, or retry with limits.
6. Commit when invariants remain valid.

JPA also provides an overload:

```java
em.refresh(managedLine, LockModeType.OPTIMISTIC);
```

A suitable transaction is required for lock modes; exact requirements and behavior depend on the JPA provider/database. Do not use strong locks as a default "shield" for every refresh.

## 10. DETACH: stopping management of an entity

`EntityManager.detach(entity)` stops the current persistence context from tracking a managed entity.

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

System.out.println(em.contains(order)); // true

em.detach(order);

System.out.println(em.contains(order)); // false
```

After detaching:

- The `order` object still exists in memory.
- Loaded fields can still be read/modified like a normal Java object.
- Persistent changes after detach **are not automatically written by dirty checking** of the old context.
- Unloaded lazy proxies/collections may become inaccessible without an appropriate context.
- There is no SQL DELETE of rows or clearing of foreign keys merely because of detaching.

### 10.1. DETACH is not unlinking an association

```java
em.detach(order);
```

is not equivalent to:

```java
order.removeLine(line);
```

With detach, Java references like `order.getLines()` and `line.getOrder()` can still exist. There is no rule that "detach means set `order_id=NULL`."

### 10.2. DETACH is not rollback

If a SQL `UPDATE` has already run in the transaction, detach does not cancel that SQL statement. If the transaction commits, SQL statements that executed successfully within the transaction can still be committed.

## 11. CascadeType.DETACH: detaching a graph along an association

On Order:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.DETACH
)
private List<OrderLine> lines;
```

When calling:

```java
em.detach(order);
```

JPA propagates detach to related Lines across that association.

```text
BEFORE:
  Persistence Context
      Order#10          managed
        |
        +-- Line#100    managed
        +-- Line#101    managed

Call em.detach(order)
with cascade DETACH on Order.lines

AFTER:
      Order#10          detached
        |
        +-- Line#100    detached
        +-- Line#101    detached

Database rows are not deleted merely because of detach.
```

### 11.1. Verifying with em.contains()

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine firstLine = order.getLines().get(0);

System.out.println(em.contains(order));     // true
System.out.println(em.contains(firstLine)); // true

em.detach(order);

System.out.println(em.contains(order));     // false
System.out.println(em.contains(firstLine)); // false
```

This assumes Order has at least one Line and Line is already managed. Testing on an actual provider can observe cascade behavior whether the collection is initialized or not, though you should not assert that DETACH definitely emits or omits specific SELECTs across all providers.

### 11.2. What if cascade DETACH is not configured?

Suppose `Order.lines` does not declare DETACH or ALL. When:

```java
em.detach(order);
```

Order ceases to be managed, yet **a loaded, managed Line can remain managed** in the same EntityManager.

```text
Order#10:   detached
Line#100:   still managed

Line#100.order:
  can still point to the detached Java object Order#10.
```

This is not an association error. A managed object can perfectly well reference a detached object in Java memory. Each object's management state is separate and does not mean the FK changed.

### 11.3. Impact on child dirty checking

If `line` was not detached:

```java
em.detach(order);       // No cascade.
line.changeQuantity(9); // Line stays managed.
tx.commit();
```

the quantity change can be flushed/committed if the transaction is valid. If `line` was cascade-DETACHed with Order, setters after detach are not tracked by the old context.

**Do not assume detaching the parent detaches the entire graph without cascade.**

## 12. DETACH before flush and after flush

### 12.1. Modify then detach before flush

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

order.changeNote("Draft");
line.changeQuantity(99);

em.detach(order); // Cascade DETACH.

tx.commit();
```

When those changes were not synchronized before detach, the provider stops tracking parent/child to auto-flush them at commit. Therefore, do not expect `"Draft"` and `quantity=99` to be saved.

This differs from refresh: refresh can **overwrite Java state**; detach usually **leaves Java objects with their mutated state while stopping tracking**.

### 12.2. Flush then detach

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);
line.changeQuantity(8);

em.flush();       // SQL UPDATE may have run in TX.
em.detach(order); // Cascade DETACH to Line.

tx.commit();
```

If flush and commit succeed, SQL already executed in the transaction can still be committed. DETACH does not roll back flushed SQL.

### 12.3. Modifying objects after detach

```java
em.detach(order);

order.changeNote("Edited while detached");
line.changeQuantity(77);
```

These setters only modify detached Java objects. They do not automatically emit SQL UPDATEs in the EntityManager that detached them. To save, load managed entities in a new unit of work and apply changes or use `merge` properly.

## 13. Comparing detach(), clear(), and close()

| Operation | Detach scope | Needs cascade DETACH? | Can EntityManager continue being used? |
|---|---|---|---|
| `em.detach(order)` | One entity and cascaded entities | Yes, if detaching related entities is desired | Yes |
| `em.clear()` | All managed entities in the context | No | Yes |
| `em.close()` | Ends an application-managed EntityManager and its context | No | No |
| Ending a transaction-scoped context | Entities in that context | No cascade DETACH configuration needed to close context | Managed by container/framework |

### 13.1. Selective detach

```java
em.detach(order);
```

An Order and cascaded Lines stop being tracked, while an unrelated `Customer` can remain managed.

### 13.2. Clearing the whole context

```java
em.clear();
```

All managed entities become detached, regardless of whether associations have cascade DETACH. The EntityManager stays open and can load other entities.

### 13.3. Closing an application-created EntityManager

```java
em.close();
```

Ends the EntityManager. Do not continue calling `find`, `refresh`, or `detach` on a closed EM. Do not use `close` instead of `commit` or `rollback` while a transaction is active.

### 13.4. With transaction-scoped contexts

In container-managed transaction-scoped models or common Spring JPA bindings, the context typically ends when the transaction ends. Entities become detached when that context closes **without needing cascade DETACH**.

An injected EntityManager may be a long-lived proxy inside a bean, yet the proxy's lifetime is not the managed context's lifetime. Never manually call `close` on an injected container-managed EntityManager.

## 14. DETACH and MERGE

A detached entity is not automatically persisted when calling setters. If you want to update:

```java
em.detach(order);

order.changeNote("Edited offline");

PurchaseOrder managedCopy = em.merge(order);
```

`merge` copies state from the detached object onto a managed instance. It **does not necessarily turn the input object itself into managed**.

```java
System.out.println(em.contains(order));       // false
System.out.println(em.contains(managedCopy)); // true
```

### 14.1. Why is cascade MERGE independent of cascade DETACH?

If Order and Lines are detached together and the application modifies several Lines, merging the graph with child changes usually requires an appropriate cascade MERGE on the association:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.MERGE,
        CascadeType.DETACH
    }
)
private List<OrderLine> lines;
```

However, merging deep graphs or untrusted client data can overwrite fields unintentionally. In real APIs, it is often easier to control by using DTOs, reloading the managed Order, and applying permitted changes.

### 14.2. REFRESH is not MERGE

- `refresh(managed)` pulls state **from database to managed entity**.
- `merge(detached)` copies state **from detached object to managed entity**.
- `detach(managed)` stops managing the object.

The three methods move data in different directions; they are not interchangeable.

## 15. CascadeType.ALL and risks on shared entities

Consider an invoice referencing a customer:

```java
@Entity
public class Invoice {

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

`Customer` has its own identity and can be referenced by many Invoices.

If you declare:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
```

removing an Invoice can propagate REMOVE to Customer—which is usually **domain-wrong**. Additionally:

- Refreshing Invoice can propagate refresh to Customer.
- Detaching Invoice can propagate detach to Customer.
- Persist/Merge also propagate per their respective rules.

**Do not enable ALL just to simplify code.** On shared references, default to limiting cascade, declaring it only with clear justification.

### 15.1. REFRESH risk on shared Customer

Suppose a service is editing Customer:

```java
Customer customer = em.find(Customer.class, customerId);
customer.rename("Recently edited name, not flushed");

Invoice invoice = em.find(Invoice.class, invoiceId);
em.refresh(invoice);
```

If `Invoice.customer` has cascade REFRESH, operating on Invoice can overwrite Customer state being edited in the same persistence context. Code intending only to reload an invoice ends up affecting the customer management unit of work.

### 15.2. DETACH risk on shared Customer

```java
Invoice invoice = em.find(Invoice.class, invoiceId);
Customer customer = invoice.getCustomer();

em.detach(invoice);
```

If `Invoice.customer` has cascade DETACH, Customer is also detached from context. Subsequent setters on Customer may no longer be dirty-checked as the caller expects.

**Rule:** when the related entity is shared or has an independent lifecycle, REFRESH/DETACH cascade must be evaluated carefully; never infer propagation merely from the existence of a reference.

## 16. Cascade on ManyToMany

A Project has many Users and a User participates in many Projects:

```java
@ManyToMany
@JoinTable(
    name = "project_members",
    joinColumns = @JoinColumn(name = "project_id"),
    inverseJoinColumns = @JoinColumn(name = "member_id")
)
private Set<User> members = new HashSet<>();
```

If `CascadeType.REFRESH` or `CascadeType.DETACH` is enabled, operations on Project can affect managed Users.

For example:

- Refreshing Project can overwrite local edits on Users.
- Detaching Project can cause Users to become detached and lose dirty checking.
- With ALL, REMOVE could even try deleting Users used by many Projects.

Many-to-many relationships typically link **independent entities**. Do not use REMOVE/DETACH/REFRESH cascades by default on shared graphs without a specific use case and clear policy.

## 17. REFRESH/DETACH differ from orphanRemoval

`orphanRemoval` applies to `@OneToOne` or `@OneToMany` when a child belonging to the owner's lifecycle is removed from the association.

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

If the application runs:

```java
order.removeLine(line);
```

with a managed child in a valid orphan-removal association, JPA applies the remove operation to the orphan per specification semantics. After a successful transaction, the child row can be DELETEd.

However:

```java
em.detach(order);
```

does not mean children are removed from the association and does not automatically delete rows.

### 17.1. Distinction table

| Operation | Purpose | Does it delete child rows because of this operation? |
|---|---|---|
| `em.refresh(order)` | Refresh state | No |
| `em.detach(order)` | Stop managing | No |
| `em.clear()` | Stop managing whole context | No |
| `em.remove(line)` | Delete managed entity | Can DELETE after flush/commit |
| `order.removeLine(line)` + orphanRemoval | Delete child from lifecycle-owning aggregate | Can DELETE managed orphan |
| `tx.rollback()` | Cancel uncommitted DB changes | Not deleting child due to unlinking |

### 17.2. DETACH does not create orphans

If `order.lines` still contains `line` and `line.order` still points to order, detach only affects **persistence management**. It does not set FKs to null or remove elements from Java collections.

### 17.3. REFRESH is not an API to undo orphan removal

If you already ran:

```java
tx.begin();

PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

order.removeLine(line); // orphanRemoval=true

em.refresh(order);      // Not a portable undo.
```

Do not rely on refreshing the parent to reverse an established orphan removal. How JPA handles orphans, scheduled removes, and flushes can make reattach/re-add assumptions non-portable.

To cancel an operation in a transaction, **rollback** is the explicit mechanism. Start a new unit of work and reload the aggregate if needed.

### 17.4. DETACH is not an API to cancel pending DELETEs

Similarly:

```java
order.removeLine(line);
em.detach(order);
tx.commit();
```

is not a reliable pattern to cancel a pending orphan removal. If you do not want to commit changes, roll back the transaction instead of trying to detach the graph to "erase the trace."

## 18. REFRESH and lazy loading

`@OneToMany` associations typically have fetch type LAZY:

```java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.LAZY,
    cascade = CascadeType.REFRESH
)
private List<OrderLine> lines;
```

When refreshing Order, the provider must refresh persistent state and execute cascade rules; SQL cost can depend on whether the collection is initialized, the fetch plan, and the implementation.

Do not claim:

- "With cascade REFRESH, there is always exactly one SELECT."
- "Cascade REFRESH always loads the whole graph in one JOIN."
- "Seeing no SQL means the data is definitely up to date."

On large graphs, cascade REFRESH can refresh more entities than needed and increase round-trips. If you only need the current quantity of one Line, refreshing that Line alone or reading a projection can be more efficient.

### 18.1. REFRESH and collection state

A managed collection may have unflushed membership changes. Refreshing the parent is not a universal API to restore all collection mutations in every situation, especially with `orphanRemoval`, pending inserts/removes, or complex relationships. Rather than guessing edge cases, use transaction rollback when you need to discard a unit of work.

## 19. DETACH and lazy loading

`@OneToMany(fetch=LAZY)` also requires attention on detach.

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

em.detach(order);

order.getLines().size();
```

If the `lines` collection has not been loaded and the provider uses lazy proxies, accessing it after detach can fail—for instance with `LazyInitializationException` in Hibernate. That is a Hibernate exception, not a standard JPA exception name across all providers.

Already loaded fields can still be read because the Java object remains. Yet a detached object has no guarantee of loading additional associations from the old persistence context.

### 19.1. DTOs provide a clear boundary

Instead of returning an entity graph to a controller/serializer, you can use:

```java
public record OrderLineDto(
    Long id,
    String sku,
    int quantity
) {}

public record OrderDto(
    Long id,
    String orderNumber,
    List<OrderLineDto> lines
) {}
```

Build DTOs inside the unit of work using an appropriate fetch plan. Afterward, the EntityManager can close without the response depending on lazy loading.

### 19.2. Do not rely on DETACH never emitting SQL

DETACH is not meant to reload data, yet the provider may need to traverse associations per cascade rules, and behavior on lazy proxies/collections can vary. Therefore, when optimizing, observe actual SQL on your stack instead of inferring from method names.

## 20. Transaction-scoped contexts and Spring applications

In Spring Data JPA, services commonly use:

```java
@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void updateNote(Long id, String note) {
        PurchaseOrder order = repository.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found"));

        order.changeNote(note);
    }
}
```

In typical Spring transaction-bound configurations, entities are managed within the transaction and the context ends per the transaction manager. You do not need manual `em.detach(order)` just for entities to become detached when the service transaction/context closes.

`@Transactional` also does not automatically turn the persistence context into an extended context. If Spring OSIV is enabled, the EntityManager may stay open until the end of the web request—**longer than the service transaction**—yet that does not mean a single transaction spans until the end of the request.

### 20.1. When is manual DETACH needed in Spring?

There may be use cases needing to stop tracking an entity or graph **before the transaction/context ends**. In that case `em.detach` can be suitable, provided you clearly verify:

- Why not keep the entity managed until commit?
- Do changes before detach need to be flushed?
- Does cascading to related entities stop tracking them unexpectedly?
- Will code keep using the detached graph after the method?
- Is there a merge/reload mechanism if further saving is wanted?

Do not overuse DETACH as a "memory saver" for every short request. For large batch processing, chunked `flush`/`clear` or new transactions are usually easier to manage.

## 21. JTA and extended persistence contexts

In Jakarta EE environments with a container-managed EntityManager:

```java
@PersistenceContext(type = PersistenceContextType.TRANSACTION)
private EntityManager em;
```

a transaction-scoped context is usually bound to the JTA transaction. In some stateful workflows:

```java
@PersistenceContext(type = PersistenceContextType.EXTENDED)
private EntityManager em;
```

the context can span multiple transactions and continue managing entities.

In an extended context, `detach` can be useful to **selectively** separate a graph from long-lived managed state. However, an extended context does not merge multiple transactions into one long transaction. Nor does REFRESH commit pending changes.

If the context is unsynchronized with JTA, understand `joinTransaction()` rules. Calling REFRESH/DETACH does not replace transaction participation or rollback-only handling.

## 22. REFRESH on new or detached entities

`EntityManager.refresh()` operates on valid **managed** entities.

Wrong:

```java
PurchaseOrder newOrder =
    new PurchaseOrder("ORD-X", "Draft");

em.refresh(newOrder); // Not persist.
```

Wrong:

```java
PurchaseOrder detached = obtainFromClosedContext();

em.refresh(detached); // Not reattach.
```

For non-managed entities, the API can throw `IllegalArgumentException` per contract. If the row no longer exists in the database, `EntityNotFoundException` or other persistence exceptions can occur depending on timing/retrieval method.

To refresh a detached entity:

```java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, detached.getId());

if (managed != null) {
    em.refresh(managed);
}
```

This illustrates operating directly on a **managed instance**. Never use REFRESH to save a detached object's state; that is the reverse data direction from merge or load-and-edit.

## 23. Common mistakes with REFRESH

### 23.1. Refreshing parent discards local edits in child

```java
line.changeQuantity(15);
em.refresh(order); // Has cascade REFRESH.
```

Unflushed quantity changes can be overwritten. If the task only needs to refresh the Order note, do not default to refreshing the whole aggregate.

### 23.2. Using refresh to fix a broken transaction

```java
em.flush();  // May fail constraint.
em.refresh(order);
tx.commit();
```

A transaction marked rollback-only does not become valid just because of refresh. Roll back and start another unit of work.

### 23.3. Refreshing a detached entity

```java
em.detach(order);
em.refresh(order);
```

Not portable as a "reattach." Load a managed instance and refresh that instance when needed.

### 23.4. Refreshing everything as a generic caching strategy

Cascade REFRESH only applies per association mappings. It does not automatically invalidate all second-level/query caches or synchronize all requests. When data is updated outside the ORM, a comprehensive cache invalidation and consistency strategy is needed.

### 23.5. Thinking refresh does not mutate Java objects

This is a core misconception. REFRESH can directly **change persistent field values** in managed objects; it is not a read-only operation without state impact.

## 24. Common mistakes with DETACH

### 24.1. Detach then expect commit to auto-save local changes

```java
line.changeQuantity(20);
em.detach(line);
tx.commit();
```

If changes were not flushed, they are no longer automatically dirty-checked after detach.

### 24.2. Detaching parent and assuming every child is detached

When cascade DETACH is not declared, managed children can stay managed. Check `em.contains(child)` or define scope accurately.

### 24.3. Using detach as association removal

Detach does not break Java links, does not set FKs to null, and does not delete rows.

### 24.4. Using detach to roll back

Flushed SQL still belongs to the transaction. On commit, it can be persisted. To discard changes, roll back the transaction.

### 24.5. Cascading DETACH to shared entities

A shared Customer or Product can be detached unintentionally, causing another service in the same context to lose dirty checking for that entity.

### 24.6. Using detached entities in HashSet/Map without an equality policy

A detached entity still has an ID, yet Java objects from different contexts can be different references. If the domain requires identity equality across contexts, design `equals()/hashCode()` properly. Cascade DETACH does not guarantee equality between two objects for the same row.

### 24.7. Accessing lazy graphs after detach

An unloaded collection may fail to fetch. Use DTOs or a fetch plan in the right context.

### 24.8. Calling APIs on a closed EntityManager

`em.close()` ends an application-managed EM. Do not call `em.detach`, `find`, or `refresh` on a closed EM.

## 25. Comprehensive comparison table

| Criterion | REFRESH | DETACH |
|---|---|---|
| Method | `em.refresh(entity)` | `em.detach(entity)` |
| Corresponding cascade | `CascadeType.REFRESH` | `CascadeType.DETACH` |
| Goal | Sync persistent state from DB | Stop managing entity |
| Source entity after successful operation | Managed | Detached |
| Related entities with cascade | Refreshed | Detached |
| Unflushed local edits | Can be overwritten | May not be saved when tracking stops |
| Dirty checking after operation | Continues with managed state | Stops for detached state |
| Can emit SELECTs? | Yes | Not intended to reload; traversal cost varies by provider |
| Auto INSERT/UPDATE/DELETE? | Not refresh's purpose | Not detach's purpose |
| Auto commit/rollback? | No | No |
| Deletes children via orphanRemoval? | Not an orphan removal operation | Not an orphan removal operation |
| Callable on detached entity? | Not to reattach | Detaching an already detached entity does not restore managed state |
| Suitable for privately owned graphs? | When intentionally reloading graph | When intentionally stopping tracking of graph |
| Main risk | Losing local edits; widening read/refresh scope | Losing dirty checking; unexpectedly detaching shared entities |

### 25.1. Annotation impact table

Assuming Order and related Lines are managed, with no special delete/flush operations pending:

| Cascade on `Order.lines` | `em.refresh(order)` | `em.detach(order)` |
|---|---|---|
| None | Refreshes Order; does not require refreshing each Line via cascade | Only detaches Order |
| `REFRESH` | Refreshes Order and propagates to Lines | Does not auto-detach Lines |
| `DETACH` | Does not auto-refresh Lines | Detaches Order and propagates to Lines |
| `REFRESH, DETACH` | Propagates REFRESH | Propagates DETACH |
| `ALL` | Includes REFRESH | Includes DETACH plus all other cascades |
| Only `orphanRemoval=true` | Does not create REFRESH cascade | Does not create DETACH cascade |

**Important:** this table describes semantics; special states such as removed/new entities, unloaded lazy collections, pending orphans, or multiple cascaded associations add conditions that must be evaluated specifically.

## 26. Lab 1 — Cascaded REFRESH

1. Persist an Order with two Lines and commit.
2. Open a new EntityManager and start a transaction.
3. Load Order and call `getLines().size()` so Lines are managed.
4. Record `note` and `quantity` from DB.
5. Edit both fields without **flushing**.
6. Call `em.refresh(order)` with `CascadeType.REFRESH` on the collection.
7. Print note/quantity after refresh and `em.contains`.
8. Commit and re-read with a new EM.

Core code:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    OrderLine line = order.getLines().get(0);

    String noteBefore = order.getNote();
    int quantityBefore = line.getQuantity();

    order.changeNote("Temporary");
    line.changeQuantity(99);

    em.refresh(order);

    System.out.println(
        "Order restored = " + noteBefore.equals(order.getNote()));
    System.out.println(
        "Line restored = " + (quantityBefore == line.getQuantity()));

    System.out.println(em.contains(order)); // true
    System.out.println(em.contains(line));  // true

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

**Control check:** remove cascade REFRESH in a test configuration and repeat. Observe Line state and SQL logs. Do not change production mappings just to run the control check.

## 27. Lab 2 — DETACH with and without cascade

### Case A — With cascade DETACH

```java
EntityManager em = emf.createEntityManager();

try {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    OrderLine line = order.getLines().get(0);

    System.out.println(em.contains(order)); // true
    System.out.println(em.contains(line));  // true

    em.detach(order);

    System.out.println(em.contains(order)); // false
    System.out.println(em.contains(line));  // false
} finally {
    em.close();
}
```

This is a lifecycle check, not a write transaction. Specific environments/providers may have transaction requirements when loading/locking entities.

### Case B — Without cascade DETACH

1. Remove `CascadeType.DETACH` from the association in a test configuration.
2. Open a new context and load Order/Line.
3. Call `em.detach(order)`.
4. Verify Order is detached.
5. Verify Line can remain managed.
6. Explain why `line.getOrder()` can still point to the detached Order without changing the database FK.

## 28. Lab 3 — DETACH before/after flush

**Case 1:**

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

line.changeQuantity(12);
em.detach(order); // Cascade DETACH.
tx.commit();
```

**Case 2:**

```java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

OrderLine line = order.getLines().get(0);

line.changeQuantity(15);
em.flush();
em.detach(order);
tx.commit();
```

Run each case in a **separate EntityManager and separate transaction**, with rollback on error and close in finally. Re-read quantity using a new EM. Explain why flushing before detach changes the outcome, and why detach is not commit.

## 29. Lab 4 — REFRESH after update from another transaction

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    OrderLine lineA =
        emA.find(OrderLine.class, lineId);

    int original = lineA.getQuantity();

    EntityTransaction txB = emB.getTransaction();
    txB.begin();

    try {
        OrderLine lineB =
            emB.find(OrderLine.class, lineId);

        lineB.changeQuantity(original + 2);
        txB.commit();
    } catch (RuntimeException ex) {
        if (txB.isActive()) {
            txB.rollback();
        }
        throw ex;
    }

    OrderLine againA =
        emA.find(OrderLine.class, lineId);

    System.out.println(lineA == againA); // true

    emA.refresh(lineA); // Reload per current visibility.

    System.out.println(lineA.getQuantity());
} finally {
    emA.close();
    emB.close();
}
```

Observations:

- Context A can hold a stale instance when finding the same ID again.
- Refresh actively fetches appropriate database state.
- If database isolation/provider requires an active transaction, run refresh inside a suitable transaction.
- Do not treat refresh as protection against all race conditions.

## 30. Lab 5 — Comparing cascade with orphanRemoval

1. Create an Order with two Lines and commit.
2. Open a new context and call `em.detach(order)` with cascade DETACH, without removing Lines from the association.
3. Re-read the database and verify Lines still exist.
4. In another transaction, load the managed Order and call `order.removeLine(line)`.
5. Commit and verify the Line row was deleted per `orphanRemoval=true`.
6. In another transaction, call `em.refresh(order)` with cascade REFRESH; verify this is not a DELETE command.
7. Explain why the three actions have different semantics.

Conclusion:

```text
DETACH:
    stop tracking object

REFRESH:
    reload persistent state

ORPHAN REMOVAL:
    delete child when removed from ownership association
```

## 31. Lab 6 — Impact on shared entities

Create an `Invoice` with `@ManyToOne Customer`:

1. Load a managed Customer.
2. Edit Customer's name without flushing.
3. Load an Invoice linked to that Customer.
4. Enable REFRESH cascade on `Invoice.customer` in a test configuration.
5. Call `em.refresh(invoice)`; observe Customer's name in context.
6. Remove REFRESH cascade and rerun.
7. Enable DETACH cascade on `Invoice.customer` in another test configuration.
8. Call `em.detach(invoice)`; check `em.contains(customer)`.
9. Explain the risk to a Customer being edited by another module.

Do not use `CascadeType.ALL` on the shared Customer just to run this exercise, because ALL also includes REMOVE.

## 32. Experimental observation table

| Scenario | Impact on objects | Expected semantic SQL | DB data |
|---|---|---|---|
| Refresh Order without cascade | Order loads DB state | SELECT parent | No DELETE from refresh |
| Refresh Order with REFRESH | Order and Lines refreshed | SELECT parent and possibly SELECT child | No DELETE from refresh |
| Detach Order without cascade | Order detached; Lines may stay managed | No intentional DB update | Rows remain |
| Detach Order with DETACH | Order and Lines detached | Traversal cost varies by provider | Rows remain |
| Edit Line then refresh before flush | Local value may be overwritten | SELECT | DB value reloaded |
| Edit Line then detach before flush | Stops tracking local value | Not necessarily UPDATE | Edit may not be saved |
| Edit Line, flush, detach, commit | Object detached after SQL emitted | UPDATE | UPDATE may be committed |
| `clear()` | All managed entities detached | Not DELETE | Not deleted by clear |
| `close()` | Ends context | Cleanup | Not deleted by close |
| Remove Line with orphanRemoval | Line leaves aggregate | DELETE child | Row may be deleted |
| Transaction rollback | Uncommitted SQL cancelled | ROLLBACK | Uncommitted data not kept |

This is a **semantic** table, not a SQL count benchmark on a specific Hibernate version. Enable SQL logging and inspect the database from a new context when evaluating results.

## 33. Checklist before adding REFRESH/DETACH cascade

| Question | Decision to make |
|---|---|
| Does the child belong exclusively to an aggregate? | Cascade is more reasonable when ownership is clear |
| Is the entity shared elsewhere? | Avoid unintended propagation |
| Can refreshing parent overwrite child local edits? | Explicitly decide refresh scope |
| Only need to refresh one child? | Can call `em.refresh(child)` |
| Has a flush happened before refresh? | Refresh does not undo flushed SQL |
| Are there pending changes before detach? | They may not be saved |
| Is detaching parent while child stays managed acceptable? | If not, need DETACH cascade/different scope |
| Is orphanRemoval present? | Distinguish unlink/delete from detach |
| Is it a lazy association or large graph? | Weigh SQL/memory traversal |
| Is there a transaction-scoped context? | Entities may detach automatically when context ends |
| Are multiple threads or requests involved? | EntityManager must not be shared concurrently |
| Is optimistic locking present? | Refresh does not resolve conflicts |
| Are there shared Customer/Product entities? | Be careful cascading on ManyToOne/ManyToMany |
| Returning detached entities from APIs? | Prefer DTOs |
| Tested both with and without cascade? | Observe exact state and SQL |

## 34. Review questions

1. Which EntityManager operation does `CascadeType.REFRESH` propagate?
2. Which operation does `CascadeType.DETACH` propagate?
3. After `em.refresh(entity)`, is the entity still managed?
4. After `em.detach(entity)`, are setters still automatically dirty-checked?
5. Why can refresh discard unflushed local changes?
6. Why is detach not a save operation?
7. Why does detach not delete FKs or child rows?
8. Does cascade follow the FK owning side or the association declaring cascade?
9. Why does `mappedBy` not block REFRESH/DETACH cascade from parent down to child?
10. If Order has REFRESH but not DETACH, what happens when detaching Order?
11. If Order has DETACH but not REFRESH, what happens when refreshing Order?
12. Does `CascadeType.ALL` include REFRESH, DETACH, and REMOVE?
13. Why can ALL on `@ManyToOne Customer` be dangerous?
14. Without DETACH cascade, can a managed child remain managed after detaching the parent?
15. How does `clear()` differ from `detach()` in scope?
16. How does `close()` differ from `clear()` in ability to keep using the EM?
17. Does flushing then detaching roll back the flushed SQL?
18. Does refreshing after flush guarantee restoring the database to pre-transaction state?
19. Does `orphanRemoval` automatically create REFRESH/DETACH cascade?
20. Can refresh be used to undo a scheduled orphan removal?
21. Why does REFRESH not replace rolling back a failed transaction?
22. Why does DETACH not replace rollback?
23. Can a detached entity keep its ID and Java references intact?
24. When wanting to save detached changes, how does `merge` differ from `refresh`?
25. How can REFRESH affect shared entities?
26. How can DETACH affect dirty checking of shared entities?
27. What problem can lazy collections encounter after detach?
28. What cost can REFRESH on a large graph incur?
29. What role does optimistic locking play when a context holds a stale entity?
30. When should DTOs be used instead of returning detached entities from an API?

## 35. Summary

```text
                 Order [managed]
                      |
                      | @OneToMany(cascade = {REFRESH, DETACH})
                      v
                 Line [managed]

REFRESH:
  em.refresh(order)
    -> Order is refreshed from DB
    -> Line is also refreshed if mapping has REFRESH
    -> Entities remain managed
    -> Unflushed local edits may be overwritten

DETACH:
  em.detach(order)
    -> Order detached
    -> Line also detached if mapping has DETACH
    -> Does not auto DELETE, COMMIT, or ROLLBACK
    -> Java fields may remain but are no longer tracked

ORPHAN REMOVAL:
  order.removeLine(line)
    -> Child removed from owning association
    -> Managed orphan may be DELETEd on flush/commit

TRANSACTION:
  tx.rollback()
    -> Cancels uncommitted DB changes
    -> Not REFRESH or DETACH
```

| Need | Mechanism |
|---|---|
| Reload state of a managed entity | `em.refresh(entity)` |
| Propagate reloading state | `CascadeType.REFRESH` |
| Stop tracking one entity | `em.detach(entity)` |
| Propagate stopping tracking | `CascadeType.DETACH` |
| Stop tracking entire persistence context | `em.clear()` |
| End application-managed context | `em.close()` |
| Cancel uncommitted transaction | `tx.rollback()` |
| Delete managed entity | `em.remove(entity)` |
| Delete child leaving aggregate | `orphanRemoval=true` |
| Save changes from detached entity | Load managed then update or controlled `em.merge(...)` |

**Final principle:** **REFRESH propagates reloading persistent state; DETACH propagates stopping entity management.** They are not mechanisms for deleting relationships, deleting records, or committing/rolling back. Configure cascade only when propagation **matches the business lifecycle**, avoid affecting independent shared entities, and strictly control unflushed changes before refreshing or detaching an entity graph.
