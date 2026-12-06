# Evaluating the Lock Scope of an Entity and Related Relationships

When a JPA application handles multiple concurrent transactions, a common way to prevent conflicting operations is to request **pessimistic locking**. However, calling `EntityManager.find()` with `PESSIMISTIC_WRITE` does not by itself state **every database row that has been locked**.

For example:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);
```

The question to ask is: does this operation lock only `purchase_orders`, or also `order_lines`, `customers`, `products`, rows in the join table `order_promotions`, and `@ElementCollection` elements?

The answer depends on **entity mapping, JPA lock scope, lock mode, the SQL executed by the provider, and the database's actual locking mechanism**. Relationships in Java **do not equate to** locking relationships.

The lesson **"Evaluating the Lock Scope of an Entity and Related Relationships"** belongs to the **Pessimistic Locking** chapter of the **Data Persistence Relational Access ORM JPA** module. We will distinguish `PessimisticLockScope.NORMAL` and `EXTENDED`, evaluate each association type, write intentional locking queries, avoid deadlocks/phantoms, design protocols for multiple writers, and test with two transactions.

> **Principle:** Locking the right entity does not necessarily protect an invariant located on another entity. Locking more broadly is not necessarily safer; sometimes it only increases wait times, deadlocks, and the amount of blocked data.

---

## 1. The problem to solve before writing a lock statement

Suppose an order-finalization workflow:

1. Read `Order#100`, verify status is `NEW`.
2. Verify `OrderLine` items are still valid.
3. Decrement `Product` inventory.
4. Transition `Order` status to `PAID`.
5. Record `Payment` and complete the transaction.

If transaction A only locks `Order#100`, transaction B may still have a write path directly into `Product` or `OrderLine`. B might get blocked by some other database locks, yet **a JPA lock on Order is not a guarantee that the entire object graph is locked**.

We must determine:

- What **invariant** must be preserved?
- Which **SQL rows** determine that invariant?
- Which rows can **other transactions** update?
- Do **all writers** use the same locking rules?
- Which conditions are already protected by **database constraints/isolation**?

That is true lock-scope evaluation—not just reading `@OneToMany` annotations.

## 2. End-to-end relationship model

Assume:

```text
customers
    ^
    | customer_id
purchase_orders -------- purchase_order_details
    |
    +------< order_lines >------ products
    |
    +------< order_labels
    |
    +------< order_promotions >------ promotions
```

Classification:

| Table | Role |
|---|---|
| `purchase_orders` | Primary table of `PurchaseOrder` |
| `purchase_order_details` | Secondary table of **the same entity** |
| `order_lines` | Table of a **separate `OrderLine` entity** |
| `customers` | Table of `Customer` entity |
| `products` | Table of `Product` entity |
| `order_labels` | Collection table of `ElementCollection` |
| `order_promotions` | Join table owned by `PurchaseOrder` |
| `promotions` | Table of `Promotion` entity |

Locking one entity can involve multiple tables **representing that entity itself**, yet does not automatically lock all entities it references.

## 3. Illustrative PurchaseOrder entity

```java
import jakarta.persistence.*;
import java.util.*;

@Entity
@Table(name = "purchase_orders")
@SecondaryTable(
    name = "purchase_order_details",
    pkJoinColumns = @PrimaryKeyJoinColumn(name = "order_id")
)
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(
        table = "purchase_order_details",
        name = "shipping_note"
    )
    private String shippingNote;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @ElementCollection
    @CollectionTable(
        name = "order_labels",
        joinColumns = @JoinColumn(name = "order_id")
    )
    @Column(name = "label")
    private Set<String> labels = new HashSet<>();

    @ManyToMany
    @JoinTable(
        name = "order_promotions",
        joinColumns = @JoinColumn(name = "order_id"),
        inverseJoinColumns = @JoinColumn(name = "promotion_id")
    )
    private Set<Promotion> promotions = new HashSet<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public String getTenantId() { return tenantId; }
    public List<OrderLine> getLines() { return lines; }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can be paid"
            );
        }
        status = OrderStatus.PAID;
    }
}
```

Enum:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

## 4. Related entities

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    private String displayName;

    protected Customer() {}
}
```

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    private String sku;
    private Integer stock;

    @Version
    private Long version;

    protected Product() {}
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    private Integer quantity;

    protected OrderLine() {}
}
```

```java
@Entity
@Table(name = "promotions")
public class Promotion {

    @Id
    private Long id;
    private String code;

    protected Promotion() {}
}
```

In this model:

- `OrderLine` is an **independent entity**; each line owns the foreign key `order_id`.
- `Customer` and `Product` are **target entities**, not auxiliary tables of Order.
- `Promotion` is an independent entity; `order_promotions` holds only link key pairs.
- `labels` are basic values in a collection table, with no separate `OrderLabel` entity carrying its own `@Id`.

## 5. Layers of meaning of "lock"

At least four layers must be distinguished:

| Layer | Question |
|---|---|
| **Business invariant** | Which condition must never be broken? |
| **JPA `LockModeType`** | Which locking/optimistic check intent is needed? |
| **JPA `PessimisticLockScope`** | Which entity/association tables belong to the lock request? |
| **Database row/range/index locks** | Which resources did the DBMS actually lock? |

An application may specify `PESSIMISTIC_WRITE`, yet the provider may emit multiple SQL statements. The database may use row locks, index range locks, or key locks, depending on dialect and transaction isolation. Do not deduce SQL statement counts or all physical lock resources directly from a Java enum.

---

## 6. LockModeType: lock request type

Relevant values:

```java
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
LockModeType.PESSIMISTIC_FORCE_INCREMENT
```

Comparison:

| Mode | Meaning |
|---|---|
| `PESSIMISTIC_READ` | Protects reads using an appropriate pessimistic locking mechanism |
| `PESSIMISTIC_WRITE` | Protects read–modify–write operations using a write locking mechanism |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock and requests incrementing the version of a versioned entity |

In addition, `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT` are **optimistic locks**, not equivalent to pessimistic row locks.

Mode answers **the coordination type**, not "are Customer and Lines locked too?"

## 7. PESSIMISTIC_READ is not one fixed SQL statement

A provider may use a shared/read lock if supported by the database, but do not conclude:

```text
PESSIMISTIC_READ == SELECT ... FOR SHARE
```

across every DBMS.

Some databases or providers may use a stronger lock under certain conditions. Whether two concurrent `PESSIMISTIC_READ` transactions can proceed simultaneously must be verified on the actual stack.

Even with a read lock, do not assume an association fetched alongside the root is automatically locked as well.

## 8. PESSIMISTIC_WRITE and SQL FOR UPDATE

In PostgreSQL, a common SQL example:

```sql
SELECT o.*
FROM purchase_orders o
WHERE o.id = ?
FOR UPDATE;
```

However, JPA does not require the provider to always emit this exact statement. There may be:

- Dialect-specific locking syntax.
- Secondary locking queries.
- Follow-on locking after the SELECT query.
- Alias-specific locking clauses.
- Restrictions when queries have `DISTINCT`, pagination, or outer `JOIN`s.

An equivalent JPQL query at the intent level does not mean identical physical locks across PostgreSQL, MySQL, Oracle, and SQL Server.

## 9. PESSIMISTIC_FORCE_INCREMENT and version

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

The goal is to acquire a pessimistic lock while forcing a revision bump on a versioned entity, even if no ordinary scalar fields of the entity changed.

However:

- It does not mean all child entities are locked.
- It does not automatically add `PessimisticLockScope.EXTENDED`.
- It does not replace mechanisms protecting `Product.stock`.
- Version increment timing may depend on flush/commit.
- On unversioned entities, spec and provider restrictions/behaviors apply.

Locking an Order and bumping `Order.version` does not automatically increment versions on `Customer` or `OrderLine`.

## 10. PessimisticLockScope has two values

```java
import jakarta.persistence.PessimisticLockScope;

PessimisticLockScope.NORMAL
PessimisticLockScope.EXTENDED
```

Standard hint in Jakarta Persistence:

```java
"jakarta.persistence.lock.scope"
```

For JPA 2.x projects using the legacy namespace, the corresponding hint is:

```java
"javax.persistence.lock.scope"
```

The hint value in the API is the `PessimisticLockScope` enum, not another `LockModeType`.

**If scope is omitted, the default is `NORMAL`**. Check `EXTENDED` support in your persistence provider and dialect; do not assume all implementations behave identically.

## 11. NORMAL: focused on the entity itself

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    100L,
    LockModeType.PESSIMISTIC_WRITE
);
```

in terms of scope corresponds to `NORMAL`.

An entity mapped to a single table may mainly correspond to one row. However, an entity mapped across multiple tables via `@SecondaryTable` or `InheritanceType.JOINED` is a different case.

**`NORMAL` pertains to the database rows representing the locked entity**, not "only the primary table in every mapping."

## 12. NORMAL and @SecondaryTable

`PurchaseOrder` has:

```text
purchase_orders[id=100]
purchase_order_details[order_id=100]
```

Both rows represent state of **the same `PurchaseOrder` entity**.

When pessimistically locking the entity with `NORMAL`, the specification considers rows mapping entity state in primary/secondary tables; it must not be interpreted as locking the root while ignoring all secondary tables by default.

How the provider generates locking SQL for each table depends on implementation; inspect SQL and database locks if business rules rely on blocking direct SQL writers on secondary tables.

## 13. NORMAL and JOINED inheritance

Example:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    private Long id;

    @Version
    private Long version;
}
```

```java
@Entity
public class CardPayment extends Payment {

    private String cardToken;
}
```

A `CardPayment` can have rows:

```text
payments[id=10]
card_payments[id=10]
```

These are two tables belonging to **one `CardPayment` entity** under JOINED inheritance. `NORMAL` scope must be evaluated across the rows representing that entity.

However, if `CardPayment` also points to `Order` or `Customer`, those are **other entities** and are not automatically included in the lock scope merely by association.

## 14. NORMAL and @ManyToOne

In:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

The Order row stores foreign key `customer_id`, while the Customer row is a separate entity.

```text
purchase_orders[id=100, customer_id=10]  ← Order
customers[id=10]                         ← Customer
```

A `NORMAL` lock on Order **makes no promise to lock the Customer entity**.

If another transaction updates `Customer.displayName`, actual blocking behavior depends on SQL/database, yet JPA lock scope `NORMAL` does not let us conclude Customer is locked as part of an aggregate.

## 15. NORMAL and @OneToMany(mappedBy)

Relationship:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

Rows:

```text
order_lines[id=1,order_id=100]
order_lines[id=2,order_id=100]
```

belong to **`OrderLine` entities**, not auxiliary rows of the `PurchaseOrder` entity.

`PESSIMISTIC_WRITE` on `PurchaseOrder` with `NORMAL` **does not automatically lock each `OrderLine`**. This remains true even after the application calls `order.getLines()` and the `OrderLine` objects exist in the persistence context.

Loaded does not mean locked.

## 16. NORMAL and @ElementCollection

```java
@ElementCollection
@CollectionTable(name = "order_labels")
private Set<String> labels;
```

The `order_labels` table holds element values. `NORMAL` does not extend to collection table rows in the `EXTENDED` sense merely because the collection belongs to a Java entity.

A use case needing to prevent modification of existing label rows can consider `EXTENDED` if supported by the provider, while also accounting for phantom inserts.

## 17. NORMAL and @ManyToMany

Example:

```text
purchase_orders[id=100]
order_promotions[order_id=100,promotion_id=20]
promotions[id=20]
```

You must distinguish:

1. Order row.
2. Join row describing membership.
3. Promotion row.

`NORMAL` does not mean locking all three layers of data.

Wanting business logic to keep membership unchanged is different from wanting to keep `Promotion.remainingUses` unchanged.

---

## 18. How far does EXTENDED reach?

Usage:

```java
Map<String, Object> props = Map.of(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE,
    props
);
```

When supported by the provider, `EXTENDED` expands lock scope to **rows representing associations/collections owned by the entity**, notably:

- Rows in join tables for entity relationships owned by the root.
- Rows in collection tables of element collections owned by the root.

Not:

- All target entities referenced by associations.
- All child entities of an inverse `@OneToMany(mappedBy=...)`.
- Every row with a foreign key pointing to the root.
- Every row that might be INSERTed in the future.
- The entire object graph in RAM.

## 19. Scope comparison table

| Data | NORMAL | EXTENDED |
|---|---|---|
| Root `purchase_orders` | In scope | In scope |
| `purchase_order_details` of the same entity | In entity scope | In entity scope |
| Joined inheritance tables of the same entity | In entity scope | In entity scope |
| Customer via `@ManyToOne` | Not automatically guaranteed | Not automatically guaranteed |
| OrderLine via `mappedBy` `@OneToMany` | Not automatically guaranteed | Not automatically guaranteed |
| Product of OrderLine | Not automatically guaranteed | Not automatically guaranteed |
| Join table `order_promotions` owned by Order | Does not extend in `EXTENDED` fashion | Existing rows may be requested for locking |
| Collection table `order_labels` | Does not extend in `EXTENDED` fashion | Existing rows may be requested for locking |
| Promotion entity on the other side of join table | Not automatically guaranteed | Not automatically guaranteed |
| Non-existent rows | No portable phantom protection | No portable phantom protection |

Cells saying "may be requested for locking" express `EXTENDED` semantics with a supporting provider; physical SQL locks and provider/dialect details must still be verified. Do not turn the table into "the database always locks strictly and only those rows."

## 20. EXTENDED and Promotion

With an owned `@ManyToMany`:

```java
@ManyToMany
@JoinTable(
    name = "order_promotions",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "promotion_id")
)
private Set<Promotion> promotions;
```

`EXTENDED` can apply to row:

```text
order_promotions(100,20)
```

Yet does not automatically request a lock on:

```text
promotions(id=20, remaining_uses=5)
```

If `Promotion` has a shared quota, the `Promotion` entity row or a corresponding counter still needs its own concurrency mechanism.

**Locking membership is not locking the contents of the target entity.**

## 21. EXTENDED and inverse OneToMany

In the model:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

`OrderLine` owns the FK `order_id`. `EXTENDED` on Order does not turn `OrderLine` into "owned join-table rows."

If the invariant must protect the count/quality of Lines, you can:

- Lock each existing `OrderLine` entity.
- Establish a parent-lock protocol for every writer modifying a Line.
- Use a counter/constraint or appropriate isolation.
- Design concurrency for the whole aggregate at the application layer.

Do not use `EXTENDED` as another name for `CascadeType.ALL`.

## 22. OneToMany using @JoinTable

A `OneToMany` can own a join table:

```java
@OneToMany
@JoinTable(
    name = "order_attachments",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "attachment_id")
)
private List<Attachment> attachments;
```

`Attachment` is an assumed entity needing a real mapping.

Here the root owns `order_attachments`. With `EXTENDED`, existing join rows may be brought into the lock scope, yet **`Attachment` entity rows are still not automatically locked**.

Therefore, inspect ownership/mapping, not just the `@OneToMany` name.

## 23. EXTENDED and ElementCollection

```text
order_labels(order_id=100,label="urgent")
order_labels(order_id=100,label="gift")
```

`EXTENDED` can lock these existing element-collection rows when supported by the implementation. However, another transaction may still attempt to INSERT:

```sql
INSERT INTO order_labels(order_id,label)
VALUES (100,'review');
```

The new row was not among the rows existing when A acquired the lock. **Do not treat `EXTENDED` as a promise to prevent phantom INSERTs.**

Depending on DB/isolation, range/index/FK locks may produce side effects; that is specific behavior requiring testing.

## 24. Phantom rows in a collection

Suppose A:

```text
BEGIN
lock Order#100 with EXTENDED
read labels = {"urgent","gift"}
```

B:

```text
BEGIN
insert label "review" for Order#100
```

Is B blocked? You cannot conclude so portably from JPA `EXTENDED` alone.

If the business rule is "once Order is `PAID`, labels may not change," you must protect:

- Existing rows.
- Future inserts.
- Writers bypassing JPA.
- Consistent reading of Order status.

One approach is mandating **every writer modifying labels must lock Order first** and check status. Add DB constraints where possible.

## 25. Distinguishing locking rows from locking a set

Locking existing rows:

```text
lock Line#1
lock Line#2
```

is not completely equivalent to protecting a predicate:

```text
"all Lines belonging to Order#100"
```

because `Line#3` can be added.

For invariants like "Order has at most 10 Lines," "no members added after closing," or "only one active booking," you need **predicate/range consistency, an owner protocol, or a database constraint**, rather than merely locking existing rows.

---

## 26. Three-ring model

```mermaid
flowchart TD
    A[Root entity PurchaseOrder] --> B[Primary + secondary tables]
    A -. EXTENDED may lock .-> C[Owned join/collection table rows]
    A -. does not auto-propagate lock .-> D[Customer / Promotion target]
    A -. does not auto-propagate lock .-> E[OrderLine / Product entities]
    C -. does not block all phantoms .-> F[Non-existent rows]
```

**Ring 1:** rows representing the entity itself — `NORMAL`.

**Ring 2:** owned join/collection rows — `EXTENDED` when supported.

**Ring 3:** other entities — require explicit lock requests/protocols if the invariant depends on them.

This is a diagram of **JPA-level semantics**, not an exact dump of physical DB locks.

## 27. PessimisticLockScope differs from FetchType

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

`EAGER` says Customer should be fetched, not that the Customer row will be locked when Order is locked.

```java
@OneToMany(fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

`LAZY` does not prevent an independent query from acquiring `PESSIMISTIC_WRITE` on `OrderLine`.

**Fetch is a data-loading decision; lock is a transaction-coordination decision.**

## 28. EntityGraph does not automatically propagate locks

A graph:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
```

and:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph", graph,
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.NORMAL
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

The graph requests loading Customer/Lines/Product; it does not mean the provider **is required to lock all Customer/Line/Product rows**.

Wide graphs can also make locking SQL complex or invalid under certain JOINs/dialects.

## 29. JOIN FETCH is not lock propagation

JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.id = :id
```

with:

```java
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
```

does not create a portable contract that "every FETCH JOINed table is locked."

The provider may emit SQL with `FOR UPDATE OF o`, an un-aliased locking clause, or a secondary locking query depending on the DBMS.

If business logic needs Customer locked, **lock Customer as a target entity** explicitly.

## 30. CascadeType does not cascade locks

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
```

`CascadeType.ALL` concerns lifecycle operations such as persist, merge, and remove. It **does not** mean `PESSIMISTIC_WRITE` propagates from Order to Lines.

Table:

| Concept | Purpose |
|---|---|
| `CascadeType` | Propagates entity lifecycle operations |
| `FetchType` | When an association is fetched per mapping |
| `EntityGraph` | Use-case fetch plan |
| `LockModeType` | Type of lock/optimistic check requested |
| `PessimisticLockScope` | Scope of entity, join/collection rows for pessimistic lock |
| `@Version` | Revision used in optimistic locking |

Do not use one annotation to substitute for another's function.

---

## 31. EntityManager.find() to lock by ID

```java
@Transactional
public void markPaid(long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (order == null) {
        throw new EntityNotFoundException(
            "Order not found"
        );
    }

    order.markPaid();
}
```

This is a syntax example; production methods also need authorization/tenant checks, business errors, related rules, and transaction management.

**`find()` by ID alone does not filter by tenant.** Do not use locking as an authorization mechanism.

## 32. EntityManager.find() with EXTENDED

```java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE,
    properties
);
```

This scope may be needed when the application modifies existing owned join/collection rows, but it is not the default choice for every command.

Locking more can increase contention while still failing to protect necessary target entities.

## 33. EntityManager.lock() for managed entities

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

em.lock(
    order,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.scope",
        PessimisticLockScope.NORMAL
    )
);
```

When calling `lock()`:

- The entity must be in an appropriate state, typically managed.
- An active transaction must exist if using a pessimistic lock.
- The provider may emit separate locking SQL.
- Locking does not automatically refresh stale fields in Java.
- Does not automatically lock target relationships.

## 34. EntityManager.refresh() with a lock mode

```java
em.refresh(
    order,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.scope",
        PessimisticLockScope.NORMAL
    )
);
```

`refresh()` requests reloading state per JPA semantics; `lock()` should not be treated as equivalent to refresh.

Caution:

- Refresh can overwrite unflushed pending changes.
- The entity must be managed.
- Does not automatically refresh/lock every deep association.
- DB snapshot/visibility still depends on transaction isolation.

Do not use refresh simply to avoid designing the right query from the beginning.

## 35. JPQL with setLockMode()

To filter by tenant:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.id = :id
      and o.tenantId = :tenant
    """,
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setParameter("tenant", authenticatedTenantId);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);

PurchaseOrder order = query.getResultStream()
    .findFirst()
    .orElseThrow(EntityNotFoundException::new);
```

Advantages over plain `find()`:

- Tenant predicate sits directly in the query.
- Can filter by status or ownership.
- Query returns a managed entity ready for updating.
- Lock request is applied during query execution.

Do not forget security/permissions beyond tenant if required by the domain.

## 36. Attaching a scope hint to a JPQL query

```java
query.setLockMode(
    LockModeType.PESSIMISTIC_WRITE
);

query.setHint(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

PurchaseOrder order = query.getSingleResult();
```

Notes:

- `setLockMode` requests the lock.
- `setHint` specifies the scope.
- Setting only the scope hint without requesting a pessimistic lock **is not a lock command**.
- `EXTENDED` support and actual SQL must be verified with the provider.

## 37. Criteria API with pessimistic locking

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);

cq.select(o).where(
    cb.equal(o.get("id"), orderId),
    cb.equal(o.get("tenantId"), tenantId)
);

TypedQuery<PurchaseOrder> query = em.createQuery(cq);

query.setLockMode(
    LockModeType.PESSIMISTIC_WRITE
);
query.setHint(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.NORMAL
);

PurchaseOrder order = query.getSingleResult();
```

Criteria defines the target entities and predicates; lock mode/scope are configured on the executed query.

Do not use `CriteriaUpdate` just to "acquire a lock then modify the entity": `CriteriaUpdate` is bulk DML with different semantics from managed entities.

## 38. Queries returning DTOs and locking

A constructor projection:

```jpql
SELECT NEW com.example.dto.OrderSummary(
    o.id, o.status
)
FROM PurchaseOrder o
WHERE o.id = :id
```

does not return a normal managed `PurchaseOrder`. Do not assume `setLockMode()` on arbitrary DTO/scalar queries is portable or locks entities like an entity-select query.

If business logic needs to lock the root before computing a response, query the **entity result** with a lock, then map to a DTO within the transaction. If specialized locking SQL is truly needed for a scalar query, use native SQL with an explicit DB contract.

---

## 39. Locking Customer separately

Example with two entities needing protection:

```java
@Transactional
public void process(
        long orderId,
        long customerId) {

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.PESSIMISTIC_WRITE
    );

    Customer customer = em.find(
        Customer.class,
        customerId,
        LockModeType.PESSIMISTIC_WRITE
    );

    validateRelationship(order, customer);

    // After locking and validating, apply business logic.
}
```

`validateRelationship(...)` is an assumed domain helper. Production code must check that the customer genuinely belongs to the Order and the user is authorized.

Important: standardize **lock ordering**. If transaction A locks Order then Customer while B locks Customer then Order, a deadlock can occur.

## 40. Locking OrderLine separately

```java
List<OrderLine> lines = em.createQuery(
    """
    select l
    from OrderLine l
    where l.order.id = :orderId
    order by l.id
    """,
    OrderLine.class
)
.setParameter("orderId", orderId)
.setLockMode(
    LockModeType.PESSIMISTIC_WRITE
)
.getResultList();
```

This query returns `OrderLine` entities, thus directly requesting pessimistic locks on the matching entities.

However, **locking existing Lines does not guarantee blocking INSERTs of new Lines**. Nor should you assume `ORDER BY id` guarantees the exact physical order in which the DB acquires locks under every query plan.

## 41. Protocol to lock parent before modifying children

A common solution for aggregates:

> Any operation adding/removing/modifying an `OrderLine` must first lock the parent `PurchaseOrder`, verify `Order.status` is still `NEW`, and then modify the Line in the same transaction.

Flow:

```mermaid
sequenceDiagram
    participant A as Transaction A: finalize order
    participant DB as Database
    participant B as Transaction B: add Line
    A->>DB: Lock Order#100
    DB-->>A: Lock acquired
    A->>DB: Read Lines, mark Order PAID
    B->>DB: Request lock Order#100
    Note over B,DB: B waits for A's transaction to finish
    A->>DB: COMMIT
    DB-->>B: Lock available
    B->>DB: Recheck status
    DB-->>B: status=PAID
    Note over B: Reject adding Line
```

Advantage: one parent row serves as a **coordination point** for the child set, even when new children do not exist yet.

Mandatory condition: **every writer must follow the protocol**, including batch jobs and native SQL write paths.

## 42. Parent-lock protocol does not protect Product.stock

Even if every Line writer locks Order, two different Orders can still sell the same Product.

If the invariant is `Product.stock >= 0`, operate on the **Product row**:

```java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
```

or atomic conditional SQL:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :productId
  AND stock >= :quantity;
```

With an atomic bulk update, check affected row count and manage `@Version` consistently if other writers go through the managed entity lifecycle.

**Locking Order does not substitute for Product locking or atomic stock updates.**

## 43. Avoiding deadlocks: standardize lock ordering

Transaction A:

```text
lock Order#100
lock Product#20
```

Transaction B:

```text
lock Product#20
lock Order#100
```

Can create a deadlock.

```mermaid
flowchart LR
    A[Transaction A holds Order] -->|waits for Product| B[Transaction B holds Product]
    B -->|waits for Order| A
```

Measures:

- Standardize lock order across all workflows, e.g., Order then Product.
- When locking multiple IDs of the same type, sort by a stable ID whenever possible.
- Keep transactions short.
- Avoid external network calls while holding locks if unnecessary.
- Bound row counts.
- Use timeouts and retries in a **new transaction** with idempotency.
- Maintain proper indexes to avoid wide scans.

SQL `ORDER BY id` helps describe the target set in order, yet is not a portable guarantee of physical DB row lock acquisition order.

## 44. Multi-row locking

```java
List<Long> ids = List.of(20L, 21L, 22L);

List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.id in :ids
    order by p.id
    """,
    Product.class
)
.setParameter("ids", ids)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
```

Check:

- Do all IDs exist?
- Is the caller authorized for those products?
- Does the SQL use the intended index and lock scope?
- Does any other query lock in the reverse order?
- Can the transaction process all rows together without holding locks too long?

Use entity-result queries with a lock mode only when business logic requires locking those entities; never let DTO/list APIs bulk-lock by default.

## 45. Phantom INSERT of a child

A:

```sql
SELECT *
FROM order_lines
WHERE order_id = 100
FOR UPDATE;
```

B:

```sql
INSERT INTO order_lines(id, order_id)
VALUES (4, 100);
```

Is B blocked? There is no portable answer solely from locking existing rows. The DBMS/isolation may generate range/gap/FK locks, yet JPA does not promise "all INSERTs matching the predicate are forbidden."

If the invariant forbids creating new children, use a parent-lock protocol, constraints, isolation, or an appropriate owner/counter design.

## 46. Foreign keys do not replace business rules

FK:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
```

only checks that the parent exists; it does not automatically verify:

```text
Order.status == NEW
```

A database may take locks when checking an FK, yet you should not rely on that side effect to enforce "no adding Lines after PAID."

Business invariants must be designed explicitly, ideally with a DB enforcement layer or a protocol obeyed by all writers.

---

## 47. SQL with FOR UPDATE OF on PostgreSQL

Illustrative query:

```sql
SELECT o.id, o.status, c.display_name
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = 100
FOR UPDATE OF o;
```

Meaning on PostgreSQL: the locking clause targets alias `o`. If Customer also needs locking:

```sql
SELECT o.id, c.id
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = 100
FOR UPDATE OF o, c;
```

This is **PostgreSQL-specific SQL**, not standard JPQL. Providers may use other forms or follow-on locking.

The example shows **JOIN does not automatically mean locking both tables**.

## 48. Restrictions with OUTER JOIN and DISTINCT

Some DBMSs forbid combining locking clauses with forms such as:

- `OUTER JOIN` on the nullable side.
- `DISTINCT`.
- `GROUP BY` or aggregates.
- Window functions.
- Certain pagination forms.

If the ORM emits invalid SQL or falls back to follow-on locking, do not assume it is a bug in your business code. Inspect query plans, result shapes, dialects, and fetch/lock strategies.

For complex use cases, query entity IDs first, lock entity rows with a simpler query, and then recheck preconditions.

## 49. MySQL InnoDB: row/gap/next-key locks

In InnoDB, a query with a locking read or UPDATE can acquire record locks, gap locks, or next-key locks depending on:

- Transaction isolation.
- Index used.
- Equality key vs range predicate.
- Query execution plan.
- DBMS version.

`PESSIMISTIC_WRITE` on an entity by PK can have different physical lock behavior than a range-scan query.

**Do not infer lock footprint from SQL WHERE alone while ignoring index plans.** Test and measure on the actual database.

## 50. PostgreSQL MVCC: locks do not block all SELECTs

With PostgreSQL MVCC, a plain SELECT can continue reading a committed snapshot even while another transaction holds `FOR UPDATE` on the row.

Therefore, it is incorrect to say:

> "`PESSIMISTIC_WRITE` means no other transaction can read this Order."

Locks primarily coordinate conflicting operations per DB semantics. Reading older committed versions and updating can behave differently.

---

## 51. Transaction required

Pessimistic locks require an appropriate transaction.

```java
@Transactional
public void updateUnderLock(long id) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );

    order.markPaid();
}
```

Without an active transaction, the provider may throw `TransactionRequiredException`.

When the transaction commits/rolls back, DB row locks are normally released. **Entity objects do not carry locks across HTTP requests.**

## 52. Locks do not live indefinitely with the persistence context

Common confusions:

- `em.flush()` is not commit.
- `em.clear()` detaches entities; it **does not release all row locks**.
- `em.detach(order)` does not roll back the transaction.
- Keeping an object reference in the JVM does not mean a DB lock is still held.
- Returning a managed object to a controller after a transaction does not let the lock wait until the user clicks a button.

Lock hold duration is tied to the transaction and database semantics, not the lifetime of a Java object.

## 53. Avoid @Transactional(readOnly=true) for write locks

A read-only service may declare `@Transactional(readOnly=true)`, yet performing `PESSIMISTIC_WRITE` and mutations requires an intended **write transaction**.

Depending on Spring/provider/DB, `readOnly` can alter flushing or mark the transaction read-only; some systems reject locking/update SQL.

Do not treat working locally as a portability guarantee.

## 54. Lock timeout

Jakarta Persistence has the hint:

```java
"jakarta.persistence.lock.timeout"
```

Example:

```java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout", 2000
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.PESSIMISTIC_WRITE,
    properties
);
```

Values are typically expressed in milliseconds. However, whether the provider/DB supports it and waits accurately to the millisecond is not always guaranteed.

Complement with:

- Statement/transaction timeouts.
- DB server timeouts.
- Wait-time metrics.
- Cleanup/rollback on failure.
- Appropriate retry policies.

## 55. NOWAIT differs from SKIP LOCKED

A hint:

```java
query.setHint(
    "jakarta.persistence.lock.timeout",
    0
);
```

usually expresses no-wait intent when supported by the implementation, and may translate to `NOWAIT` on some DBMSs.

However:

- `NOWAIT` is not guaranteed on all providers.
- `NOWAIT` is not `SKIP LOCKED`.
- `SKIP LOCKED` skips locked rows, useful for certain queue workers, yet is typically a vendor/provider-specific feature.
- A job using `SKIP LOCKED` requires idempotency, starvation handling, retries, and separate invariants.

Do not use lock scope `EXTENDED` as a toggle to enable `SKIP LOCKED`.

## 56. Exceptions when acquiring locks

Relevant types:

| Exception | General meaning |
|---|---|
| `TransactionRequiredException` | Missing required transaction |
| `LockTimeoutException` | Lock acquisition timeout per statement-rollback semantics |
| `PessimisticLockException` | Severe pessimistic lock failure per transaction-rollback semantics |
| `OptimisticLockException` | Version conflict detectable in certain concurrency paths |
| Vendor/Spring translated exceptions | Wrappers/translations from JDBC/ORM/framework |

Inspect the exception chain and transaction state rather than reading only the class name. For deadlocks or DB-aborted transactions, the safe policy is **roll back and retry in a new transaction** if the operation permits.

## 57. Do not retry in the same failed transaction

Wrong:

```java
try {
    query.getSingleResult();
} catch (RuntimeException ex) {
    // Retry immediately in the old transaction as if no error happened.
}
```

A lock/deadlock failure can leave the transaction rollback-only or aborted.

Correct approach:

1. End/roll back the failed transaction.
2. Classify transient failures.
3. If business logic is idempotent, open a new transaction.
4. Bound retries/backoff.
5. Never double-decrement stock or double-publish events.

---

## 58. Spring Data JPA @Lock

```java
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;
import java.util.Optional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select o from PurchaseOrder o
        where o.id = :id
          and o.tenantId = :tenant
        """)
    Optional<PurchaseOrder> findLocked(
        @Param("id") Long id,
        @Param("tenant") String tenant
    );
}
```

Service:

```java
@Transactional
public void markPaid(Long id, String tenantId) {
    PurchaseOrder order = repository
        .findLocked(id, tenantId)
        .orElseThrow(EntityNotFoundException::new);

    order.markPaid();
}
```

`@Lock` sets the lock mode of the repository query; it **does not automatically configure `EXTENDED`** or lock all associations.

## 59. Spring Data and the scope hint

Spring Data provides `@QueryHints`, yet the `@QueryHint` annotation stores values as strings, whereas the standard JPA `lock.scope` is expressed with the `PessimisticLockScope` enum via the runtime API.

When `EXTENDED` is needed with desired portability, a custom repository using `EntityManager` directly is easier to control:

```java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    select o from PurchaseOrder o
    where o.id = :id
    """,
    PurchaseOrder.class
);

query.setParameter("id", id);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

PurchaseOrder locked = query.getSingleResult();
```

Do not put `value="EXTENDED"` in an annotation and assume every provider converts that string to the enum properly.

## 60. Spring transaction self-invocation

In Spring proxy mode, calling `this.methodWithTransactional()` inside the same bean may not be intercepted by the transaction interceptor like a call through the proxy.

A lock request inside that method may run without the expected transaction.

The usual fix is placing transaction boundaries on application services invoked through Spring bean proxies or using programmatic transaction management. **Do not rely on an annotation's presence in source code to verify an active runtime transaction.**

---

## 61. Pagination with collection fetch and locking

Risky example:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.id
```

and:

```java
query.setMaxResults(20);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
```

One Order with many Lines produces many SQL rows. The provider may:

- Paginate in memory.
- Emit complex SQL.
- Warn or fail on collection-fetch pagination.
- Use follow-on locking.
- Be rejected by the DB for locking clauses with `OUTER JOIN`.

**Adding `PESSIMISTIC_WRITE` does not fix collection pagination bugs**, and `JOIN FETCH` does not guarantee locking `OrderLine` entities.

## 62. Paginating IDs then locking: must recheck

A pattern:

1. SELECT IDs of 20 eligible Orders in a stable order.
2. Query Order entities by those IDs with `PESSIMISTIC_WRITE`.
3. Recheck status and preconditions.
4. Process and commit.

Between step 1 and step 2, an Order's status may have changed. **Locking in step 2 does not keep step 1's snapshot intact.**

If multiple workers claim tasks, consider a dedicated strategy with claim status, leases, idempotency, and DB capabilities like `SKIP LOCKED` if accepting vendor-specific behavior.

## 63. Locking many Orders in one query can be expensive

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    select o from PurchaseOrder o
    where o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.NEW)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
```

If 100,000 Orders are `NEW`, the query can create severe contention. Never lock the entire list just to process 20 rows.

Choose clear batch/claim strategies, indexes, and transaction boundaries.

## 64. Indexes also affect lock footprint

With condition:

```sql
WHERE tenant_id = ?
  AND status = 'NEW'
  AND id >= ?
```

an index supporting the filter prevents the query from scanning too many rows. On some DBMSs/isolation levels, the index scan range affects how many locks are taken.

Candidate index:

```sql
CREATE INDEX idx_order_tenant_status_id
ON purchase_orders(tenant_id, status, id);
```

This is only a candidate; inspect actual `EXPLAIN`/DB plans. Indexes aid performance and sometimes shrink contention; they **do not replace transaction logic**.

---

## 65. Locking the parent does not replace unique constraints

If the rule "one active Reservation per Seat" must be enforced, a database unique constraint or partial unique index (if DB supports it) is a strong safeguard.

Locking Order/Reservation under a protocol reduces races, yet a bypassing code path can still create duplicates without an appropriate DB constraint.

Likewise, do not use `EXTENDED` to replace `UNIQUE(order_id,label)` when duplicate labels are disallowed.

## 66. Locking and transaction isolation

| Component | What does it decide? |
|---|---|
| `PESSIMISTIC_READ`/`WRITE` | Locks per read/write intent |
| `NORMAL`/`EXTENDED` | Scope of owned association data locked |
| `READ COMMITTED`/`REPEATABLE READ`/`SERIALIZABLE` | Snapshots and concurrency phenomena |
| `@Version` | Revision change checks |
| `UNIQUE`/`FK`/`CHECK` | DB integrity constraints |

Do not say "`EXTENDED` makes the transaction `SERIALIZABLE`." It has no such semantics.

If an invariant relies on aggregating multiple rows/predicates, additional isolation, constraints, or protocols may be required.

## 67. Locks in write/read transactions do not block all plain SELECTs

In MVCC DBMSs like PostgreSQL, normal SELECTs can read committed snapshots even while another transaction holds `FOR UPDATE` on the row.

Thus:

- Locks can block conflicting write operations.
- Not every reader is blocked.
- Transactions can observe different committed versions depending on isolation.
- Lock conflict handling depends on the statement type.

Do not explain `PESSIMISTIC_WRITE` as a JVM mutex halting the whole world from reading.

## 68. Locks do not span HTTP form edits

Wrong:

```text
GET /orders/100
  BEGIN
  lock Order
  hold transaction for 10 minutes
PATCH /orders/100
  COMMIT
```

This holds connections/locks far too long, fails to scale, and easily times out.

For long-running edits, use `@Version` and `expectedVersion`/`If-Match`. Use pessimistic locks in **short update transactions** when actually needed.

## 69. Avoid calling external services while holding locks

Bad example:

```text
BEGIN
lock Order, Product
HTTP POST payment gateway (waits 8 seconds)
send email
UPDATE Order
COMMIT
```

Problems:

- Locks held across network waits.
- Deadlocks/timeouts rise.
- Payment/email may succeed even if the DB transaction rolls back.
- Retries can cause double charges.

A better design splits the workflow into idempotent steps and short transactions, using outbox/sagas where appropriate.

---

## 70. Testing NORMAL with two transactions

An integration test:

1. Transaction A locks `Order#100` with `PESSIMISTIC_WRITE`/`NORMAL`.
2. Keep A open.
3. Transaction B tries to update **the same `Order#100`**.
4. Observe B waiting or timing out per DB/provider.
5. A commits/rolls back.
6. B proceeds or handles failure per contract.

The two transactions must belong to **two independent `EntityManager`s/database sessions**. Never share one `EntityManager` because `EntityManager` is not thread-safe and a single persistence context does not reproduce real concurrency.

## 71. Testing the Customer target separately

1. A locks `Order#100` with `NORMAL`.
2. B tries to UPDATE `Customer#10`.
3. Observe actual SQL/lock behavior.
4. Repeat when A queries with `JOIN FETCH Customer`.
5. Repeat when A explicitly locks Customer separately.

One scenario blocking Customer due to a SQL locking side effect does not mean JPA `NORMAL` **promises to lock Customer across every provider**.

Tests verify your DB stack, not to reverse-engineer false portable rules.

## 72. Testing EXTENDED

Prepare `Order#100` with:

```text
labels = {"urgent"}
promotions = {Promotion#20}
```

Across two transactions:

1. A requests `EXTENDED` on Order.
2. B tries to DELETE/UPDATE the existing `order_labels` row.
3. B tries to modify the existing `order_promotions` row.
4. B tries to UPDATE `promotions.id=20`.
5. B tries to INSERT a new label.
6. Compare wait times/locks/outcomes.

The goal is to see clearly that **join/collection rows differ from target entities** and **existing rows differ from phantom insertions**.

## 73. Testing phantoms with two protocols

**Without protocol:** A locks Order and reads Lines; B directly INSERTs a Line. Evaluate results per DB/FK/isolation without claiming portability.

**With protocol:** B must lock Order before adding a Line; after A finalizes Order and commits, B acquires the lock, sees Order is no longer `NEW`, and rejects.

The second test evaluates a **business concurrency protocol**, not merely an ORM hint.

## 74. Testing deadlocks

A:

```text
lock Order → Product
```

B:

```text
lock Product → Order
```

Arrange two independent transactions, set timeouts, and verify the DB reports deadlock and rolls back properly.

After fixing the code so all workflows lock in the same order, retest to verify reduced wait-cycle risk.

Concurrency tests should use `CountDownLatch`/barriers to coordinate, avoiding reliance solely on fixed-duration `Thread.sleep()`.

## 75. Observing SQL and locks

In Hibernate + Spring Boot in a dev environment:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Observe:

- Are there `FOR UPDATE`/`FOR SHARE`/database hints?
- Are there secondary lock queries?
- Does the SQL lock only the root alias or also joined tables?
- Are secondary table/`JOINED` inheritance rows locked?
- Does `EXTENDED` query join/collection tables?
- Which indexes does the SQL use?
- Do pagination/collection fetches cause row multiplication?
- How long is the actual lock wait?
- Are exceptions and rollbacks handled properly?

Bind TRACE logs can contain sensitive data; avoid enabling them indiscriminately in production.

## 76. Database diagnostics

Examples of DBMS tools:

- PostgreSQL: `pg_locks`, `pg_stat_activity`, deadlock diagnostics.
- MySQL/InnoDB: Performance Schema and InnoDB status.
- SQL Server: DMVs, blocking sessions, and deadlock graphs.
- Oracle: session/lock diagnostics.

Physical lock findings must be correlated with the specific transaction, SQL statement, isolation level, and provider version. Do not treat observations from one DBMS as guarantees for all DBMSs.

---

## 77. Case study: order finalization and Lines

Invariant: once Order is `PAID`, Lines may not be added/deleted/modified.

Design:

1. Every Line-changing operation locks parent Order.
2. Check status is `NEW` before writing.
3. The order-finalizing transaction also locks parent.
4. Order finalization transitions status to `PAID` and commits.
5. Any Line writer waiting on the lock checks status after gaining access and rejects if `PAID`.
6. Audit bulk/native write paths so none bypass the protocol.

`EXTENDED` locking on Order is insufficient when `lines` uses `mappedBy` and phantom inserts can occur.

## 78. Case study: Promotion quota

Order has a `ManyToMany` with Promotions via a join table. Invariant: a Promotion must not exceed its quota.

`EXTENDED` on Order only pertains to **that Order's join rows**, not locking Promotion's shared counter.

Needed:

- Promotion/counter row lock or atomic conditional update.
- Unique constraint on usage if applicable.
- Idempotency so the same request isn't applied twice.
- Transaction consistency between Order and Promotion usage.

**A membership lock is not a quota lock.**

## 79. Case study: inventory reservation

Two Orders contend on the same `Product.stock`.

Locking `Order#100` and `Order#101` does not conflict since they are two different rows; both can still attempt to decrement `Product#20`.

Solutions:

- Lock `Product#20` with `PESSIMISTIC_WRITE` then check stock.
- Atomic SQL UPDATE with `WHERE stock >= requestedQuantity`.
- Version CAS if using optimistic inventory updates.
- Transactions + idempotency + unique reservation rules.

Do not try to solve stock protection using `EXTENDED` on Orders.

## 80. Case study: non-duplicate labels

`Order.labels` is an `ElementCollection`. Rule: no duplicate labels on the same Order.

A DB constraint:

```sql
ALTER TABLE order_labels
ADD CONSTRAINT uq_order_label
UNIQUE (order_id, label);
```

enforces uniqueness. `EXTENDED` can help coordinate existing rows but does not replace the constraint, especially when INSERTing a new label that has no existing row to lock.

If there is also a rule "only modify labels when `Order.NEW`," add a parent-lock protocol.

## 81. Case study: Customer profile

Thousands of Orders reference the same Customer.

Locking each Order should not by default lock Customer, as that would expose Customer profiles to heavy contention just because Orders are being processed.

If business rules do not require protecting Customer fields, **do not lock Customer**. Locking only the entities tied to the invariant preserves better throughput.

---

## 82. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Order locked, yet Customer still modified | Customer is a separate target entity | Lock Customer if invariant requires it |
| `EXTENDED` used, yet Product still updated | Target Product not locked | Separate Product lock/CAS |
| Order locked, yet Line quantity changed | Child entity not auto-locked | Lock Line or use parent protocol |
| `EXTENDED` still allows new label INSERT | Does not guarantee phantom prevention | Protocol/constraint/isolation |
| `JOIN FETCH Customer`, thought Customer locked | Fetch differs from lock | Request explicit Customer lock |
| `CascadeType.ALL` doesn't cascade locks | Lifecycle cascade differs from pessimistic lock | Define separate lock plan |
| `NORMAL` assumed to be primary table only | Forgot secondary/`JOINED` mappings | Review full entity mapping |
| `TransactionRequiredException` | No active transaction | Create transaction at right boundary |
| Timeout while waiting for lock | Lock contention or timeout hint | Shrink lock time, handle retry/rollback |
| Deadlock when handling Order and Product | Paths lock in opposite orders | Standardize order |
| Plain SELECT still reads locked row | DB MVCC snapshot | Understand lock conflicts rather than assuming all readers block |
| `EXTENDED` hint ignored | Provider/dialect lacks expected support | Verify via API/SQL/DB tests |
| `NOWAIT` behaves unexpectedly | Timeout hint not strictly portable | Test specific provider/DB |
| `PESSIMISTIC_READ` blocks concurrent readers | Provider uses stronger lock | Inspect SQL and isolation |
| DTO query doesn't lock as expected | Not an appropriate entity result | Query entity then map DTO |
| Transaction holds lock for 10 seconds | Network call inside transaction | Split into short workflows/transactions |
| `em.clear()` doesn't release row lock | Clear detaches, doesn't commit | End the transaction |
| Lock and update in two transactions | Lock released before writing | Put in the same transaction |
| Count Lines then add past quota | Phantom/race | Parent protocol/counter/constraint |
| Locking whole Page slows DB | Join/fetch pagination and many rows | Batch selection/claim strategy |
| Bypass from native SQL | Writer ignores lock policy | Audit all write paths |
| Locked, yet cross-tenant update happens | Lock doesn't replace authorization | Tenant/security predicates |
| Single-EntityManager test shows no race | No concurrent sessions | Two independent EMs/transactions |
| Test hangs | Missing latches/timeouts/rollbacks | Coordinate threads and cleanup |
| DB locks differ from local | Dialect/isolation/index differences | Integration tests on target DB |

## 83. Exercise 1: ManyToOne

Order has `Customer customer`. A locks Order/`NORMAL`, B updates Customer.

**Question:** Does JPA guarantee B is blocked?

**Answer:** No. Customer is a separate target entity. If Customer must be locked, request an explicit lock on Customer. DB side effects are not a portability guarantee.

## 84. Exercise 2: ManyToMany

Order owns join table `order_promotions`, linking `Promotion#20`.

**Question:** Does `EXTENDED` lock `Promotion#20`?

**Answer:** Not guaranteed. `EXTENDED` aims to expand to owned join rows, not automatically lock the `Promotion` entity.

## 85. Exercise 3: OneToMany(mappedBy)

Order has `List<OrderLine> lines` with `mappedBy`.

**Question:** Is switching `NORMAL` to `EXTENDED` enough to lock all Lines?

**Answer:** No. `OrderLine` is a child entity with an FK in its own table; use explicit Line locks or a root protocol.

## 86. Exercise 4: @SecondaryTable

`Order.shippingNote` resides in a secondary table.

**Question:** Does `NORMAL` consider the row in the secondary table?

**Answer:** Yes within the state scope of the same entity per mapping; actual SQL locking must be verified with the provider/DB.

## 87. Exercise 5: Phantom

A locks existing Lines. B tries to INSERT a new Line.

**Question:** Does JPA guarantee B is blocked?

**Answer:** Not portable; examine DB/isolation/FK and use a protocol/constraint protecting the invariant.

## 88. Exercise 6: Inventory

A locks an Order, B locks a different Order; both try to decrement the same Product stock.

**Question:** Does locking Orders prevent overselling?

**Answer:** No. You need a Product row lock / atomic conditional UPDATE and corresponding transaction policy.

## 89. Exercise 7: Lock timeout

```java
query.setHint(
    "jakarta.persistence.lock.timeout",
    0
);
```

**Question:** Does this guarantee `NOWAIT` on every DB?

**Answer:** No. Verify provider/dialect support and handle lock exceptions.

## 90. Exercise 8: JOIN FETCH

```jpql
SELECT o FROM PurchaseOrder o JOIN FETCH o.customer
```

with `PESSIMISTIC_WRITE`.

**Question:** Is Customer guaranteed to be locked?

**Answer:** There is no such simple guarantee. If Customer must be locked, query/lock Customer explicitly.

## 91. Exercise 9: Deadlock

A locks Order→Product, B locks Product→Order.

**Question:** How to handle?

**Answer:** Use a shared lock ordering, short transactions, timeouts, and retries in a new transaction when business logic permits.

## 92. Exercise 10: EXTENDED and collections

`Order.labels` uses `ElementCollection`.

**Question:** Does `EXTENDED` replace `UNIQUE(order_id,label)`?

**Answer:** No. Constraints prevent duplicate data; `EXTENDED` primarily adjusts which association/collection rows are locked when supported.

---

## 93. Lock plan review checklist

**Mapping:**

- Does the root have primary/secondary tables or `JOINED` inheritance?
- Do relationships use `mappedBy`, owning FK, `JoinTable`, or `ElementCollection`?
- Which entities hold independent state?

**Correctness:**

- Which rows does the invariant depend on?
- Are phantom inserts possible?
- Do all writers obey the lock protocol?
- Are appropriate database constraints in place?
- Do Product/Customer/Promotion targets need separate locks?

**Concurrency:**

- Which transaction acquires the lock?
- Are locks held until commit/rollback?
- Is there a shared lock order?
- Is there a timeout/deadlock/rollback policy?
- Are there external calls inside the transaction?

**Provider/DB:**

- Is `EXTENDED` supported?
- Which aliases does SQL `FOR UPDATE` target?
- Does the query trigger follow-on locking?
- Are there JOIN/FETCH/pagination restrictions?
- How do indexes/isolation affect lock footprint?

**Tests:**

- Two independent EntityManagers/transactions?
- Tested target entities vs join rows?
- Tested phantom inserts?
- Tested deadlocks/timeouts?
- Tested native/batch writer bypasses?

## 94. Decision flowchart

```mermaid
flowchart TD
    A[Business invariant to protect] --> B[List entities and SQL rows]
    B --> C{Only root entity state?}
    C -->|Yes| D[NORMAL + PESSIMISTIC_WRITE or CAS]
    C -->|No| E{Owned join / element collection rows?}
    E -->|Yes| F[Check EXTENDED and provider support]
    E -->|No| G[Lock target entities or parent protocol]
    F --> H{Phantom insertion risk?}
    H -->|Yes| G
    H -->|No| I[Choose short transaction]
    D --> I
    G --> I
    I --> J[Lock ordering + timeout]
    J --> K[Observe SQL/DB locks]
    K --> L[Two-transaction integration tests]
```

## 95. Summary

Two concepts must always remain separate:

**Lock type:**

```java
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
LockModeType.PESSIMISTIC_FORCE_INCREMENT
```

**Lock scope:**

```java
PessimisticLockScope.NORMAL
PessimisticLockScope.EXTENDED
```

NORMAL example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);
```

EXTENDED example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.scope",
        PessimisticLockScope.EXTENDED
    )
);
```

Core principles:

1. **`NORMAL` protects the root entity** along with the rows representing that entity, including applicable secondary/`JOINED` tables.
2. **`EXTENDED` can extend to join/collection table rows owned by the root**; it does not lock every entity on the other side of associations.
3. **`ManyToOne` targets and `OneToMany(mappedBy)` children are separate entities** and do not automatically inherit the root lock.
4. **`FetchType`, `EntityGraph`, `JOIN FETCH`, and `CascadeType` do not replace a lock plan.**
5. **`EXTENDED` does not automatically prevent phantom inserts** into child sets.
6. **Lock the exact entity holding the state determining the invariant**, such as `Product.stock` or `Promotion` quota.
7. **A parent-lock protocol must be obeyed by all writers** if used to coordinate child changes.
8. **Transactions, lock ordering, timeouts, and rollbacks** are indispensable parts of the design.
9. **SQL and physical locks depend on provider/dialect/isolation**, so observe them on the target database.
10. **Test concurrency with two real transactions** to verify assumptions rather than merely reading Java annotations.

Properly evaluating **the lock scope of an entity and related relationships** avoids both extremes: **locking too narrowly so invariants still break**, and **locking too broadly so throughput drops, contention spikes, and deadlocks multiply**. Good design starts with which data needs protection, expresses lock mode and scope intentionally, ensures all writers comply, and verifies on a real DB.
