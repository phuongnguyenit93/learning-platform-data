# Using OPTIMISTIC and OPTIMISTIC_FORCE_INCREMENT in JPA

When multiple users or processes read and modify the same data concurrently, systems can suffer from **lost updates** (one write silently overwrites another), make decisions on stale state, or violate an aggregate's invariants. Java Persistence API (JPA) provides **optimistic locking** to detect many such conflicts without holding write locks on the database for the entire time users read data.

Two modes used to request JPA version control explicitly are:

- `LockModeType.OPTIMISTIC`: requests **verifying the version** of the locked entity under optimistic locking semantics, even when the transaction only reads the entity to make a decision.
- `LockModeType.OPTIMISTIC_FORCE_INCREMENT`: requests **verifying and forcing an increment of the version** of a versioned entity, even when no scalar fields on that entity itself were modified directly.

Both modes rely on comparing **the entity's version**; they are not simply alternative names for SQL `SELECT ... FOR UPDATE`. However, they serve distinct purposes:

~~~text
An Order with version = 12
          |
          +--- OPTIMISTIC
          |      |
          |      +--- Ensures the version is verified
          |      +--- Does not intentionally increment version just for reading/locking
          |
          +--- OPTIMISTIC_FORCE_INCREMENT
                 |
                 +--- Ensures the version is verified
                 +--- Requests the provider to increment version
                      even when Order is not dirty
~~~

A classic example of `OPTIMISTIC` is a service that **reads an Order and checks conditions** before updating another object, while still wanting to detect if another transaction modified the Order during processing.

A classic example of `OPTIMISTIC_FORCE_INCREMENT` is a service that **adds/edits an OrderLine** and wants that change to also advance the **revision of the `PurchaseOrder` aggregate root**, even though Order's own fields did not change directly.

This lesson examines how they work, plain JPA APIs, transaction boundaries, managed entity lifecycles, version check/increment timing, comparisons with default `@Version`, concurrency timelines, Spring Data JPA, bulk UPDATE limitations, retry strategies, API integration, and testing with multiple transactions.

## 1. The foundational problem: two transactions reading the same version

Suppose the system has a purchase order table:

~~~text
purchase_order
id  status    version
41  PENDING    7
~~~

Two transactions run concurrently:

~~~text
Transaction A                       Transaction B
----------------------------------  ----------------------------------
Read Order#41: PENDING, version 7   Read Order#41: PENDING, version 7

Confirm shipment                    Cancel Order
Change status to SHIPPED            Change status to CANCELLED

Write to database                   Write to database
~~~

If both simply execute:

~~~sql
UPDATE purchase_order
SET status = ?
WHERE id = 41;
~~~

the later write can overwrite the earlier write's result. One transaction's decision based on the stale `PENDING` state may no longer be valid.

With version-based optimistic locking, updating a managed entity conceptually follows:

~~~sql
UPDATE purchase_order
SET status = ?,
    version = 8
WHERE id = 41
  AND version = 7;
~~~

If another transaction already moved version from 7 to 8, the `version = 7` predicate no longer matches. JPA can detect the conflict and report an optimistic locking failure rather than silently overwriting.

**This SQL illustrates the logic; it is not a guarantee that a JPA provider will emit a single SQL statement with that exact ordering/values.**

### 1.1. In what sense is optimistic locking “optimistic”?

It assumes **conflicts are relatively rare**, so holding prolonged write locks on reads is unnecessary. When a transaction tries to use a stale state/version, the provider detects the conflict during its verification/update flow.

Model:

~~~text
READ entity + version
        |
        v
Work inside transaction
        |
        v
Check current version / conditional update
        |
   +----+-----+
   |          |
Match      Mismatch
   |          |
   v          v
Continue    OptimisticLockException
commit      / rollback
~~~

Yet “not intentionally holding write locks at read time” **does not mean zero database locks exist**. Physical SQL UPDATEs, row modifications, and transaction isolation still use the DB's own locking mechanisms.

### 1.2. Goals and limitations

Optimistic locking helps detect conflicts on **tracked entities/versions**. It does not automatically guarantee:

- Whole-transaction equivalence to `SERIALIZABLE` isolation.
- Protection across all rows in related tables.
- Automatic version increments from native SQL/bulk DML.
- Cross-table business rules without constraints.
- Zero conflicts between two users.

Therefore, you must determine **which entities must be version-checked** and **which operations must force a version increment**.

## 2. `@Version` is the foundation

JPA uses a version attribute to detect concurrent changes:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    // Other attributes and associations...
}
~~~

Physical table:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
);
~~~

`@Version` marks a value managed by the persistence provider across the entity lifecycle. Typically:

1. The entity is loaded with a current version.
2. When JPA updates or deletes the managed entity, the provider uses the version to detect concurrent modifications.
3. On a successful update, the version advances per provider mechanics.
4. If version verification fails, the transaction may receive `OptimisticLockException` or a wrapped exception at flush/commit.

### 2.1. Version is not business status

- `status = PENDING` is business state.
- `version = 7` is a revision marker for concurrency control.

An Order can change data while remaining in status `PENDING`, yet its version generally must change whenever JPA updates that managed state.

### 2.2. Version is not an update timestamp

`updatedAt` serves auditing and UI display, but is not an optimistic version by default. A timestamp with limited precision or multiple clock writers can introduce pitfalls as a concurrency token.

Supported `@Version` field types in JPA depend on spec version and provider. Throughout our examples, we use `long` for clarity. Do not modify `@Version` via an application setter; the provider owns this value unless using a specifically designed extension or SQL concurrency protocol.

### 2.3. Where to place `@Version` in inheritance?

If an entity belongs to a hierarchy, version mapping must obey JPA hierarchy rules, typically placed on the appropriate root entity. Do not give each subclass an independent version expecting JPA to coordinate them all.

### 2.4. Entities without `@Version`

Support for optimistic lock modes on **unversioned entities** is not required by JPA the way it is for versioned entities. A provider may throw an error if asked for an optimistic lock on such an entity.

For a portable concurrency contract, design versioned entities rather than expecting the provider to synthesize versions from every column.

## 3. Relevant `LockModeType` values

JPA provides several lock modes, though this lesson focuses on the two optimistic modes.

| Lock mode | Primary meaning |
|---|---|
| `NONE` | No new explicit lock mode requested |
| `OPTIMISTIC` | Requests optimistic version verification |
| `OPTIMISTIC_FORCE_INCREMENT` | Requests optimistic version verification and forced increment |
| `PESSIMISTIC_READ` | Requests a pessimistic read lock per DB/provider capabilities |
| `PESSIMISTIC_WRITE` | Pessimistic write lock |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock while forcing a version increment |

The names `READ` and `WRITE` are historical aliases for `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT` in JPA. In new code, prefer **`OPTIMISTIC`** and **`OPTIMISTIC_FORCE_INCREMENT`** so intent is clear and not confused with pessimistic database read/write locks.

### 3.1. `OPTIMISTIC` does not mean `SELECT FOR SHARE`

This mode requests optimistic version verification, not another name for an SQL read lock. Providers may use different queries or checks depending on implementation to uphold semantics.

### 3.2. `FORCE_INCREMENT` does not mean `PESSIMISTIC_WRITE`

Forcing a version increment causes other transactions using the old version to encounter an optimistic conflict. It does not require holding a write lock right from when the entity is read, unlike pessimistic locking.

### 3.3. `NONE` does not disable `@Version`

If a managed versioned entity is mutated through the normal lifecycle, the provider still applies optimistic locking from `@Version`, even without calling `em.lock(..., OPTIMISTIC)`.

The key distinction is that **explicit `OPTIMISTIC`** is useful to ensure version verification for **an entity read to make a decision without necessarily being modified itself**.

## 4. Core difference: `OPTIMISTIC` vs. `OPTIMISTIC_FORCE_INCREMENT`

Suppose an Order is read at version 12 and none of Order's scalar fields are changed.

### 4.1. With `OPTIMISTIC`

~~~java
em.lock(order, LockModeType.OPTIMISTIC);
~~~

The service asks the provider to verify Order's optimistic version. If another transaction modifies Order and its version incompatibly with optimistic locking, the current transaction can be rejected.

However, merely calling `OPTIMISTIC` **does not intentionally increment the version** when the entity itself is unchanged.

~~~text
Before: Order.version = 12
Read-only + OPTIMISTIC
No other updates and transaction succeeds
After:  Version can still be 12
~~~

### 4.2. With `OPTIMISTIC_FORCE_INCREMENT`

~~~java
em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

JPA must run optimistic locking and **request incrementing the version** of Order, even with zero scalar field changes on that entity.

~~~text
Before: Order.version = 12
Read-only + OPTIMISTIC_FORCE_INCREMENT
Transaction commits successfully
After:  Version is incremented per provider mechanics
~~~

Do not assume the version **always increments by exactly 1 as a `long`** across all providers/mappings or that you can immediately read the new Java value right after `em.lock`. What is guaranteed is **a forced version increment under JPA semantics**, while when the provider runs SQL and updates the in-memory field may be deferred.

### 4.3. Comparison table

| Criterion | `OPTIMISTIC` | `OPTIMISTIC_FORCE_INCREMENT` |
|---|---|---|
| Used on versioned entities | Yes | Yes |
| Verifies version | Yes | Yes |
| Increments version when locked without dirtying entity | Not intentionally | **Yes, required by semantics** |
| SQL write caused by force-only | Not necessarily | May require SQL/operation to bump version |
| Suited for conditional reads detecting Order changes | Yes | Yes, but may bump version unnecessarily |
| Suited for marking aggregate root with new revision on child edit | Usually insufficient | Usually appropriate |
| Can cause additional optimistic conflicts | Yes | **Yes, typically more because revision advances** |
| DB cost | Usually lower when only checking | Incurs write overhead for version increment |
| Blocks other transactions via long DB row locks | Not the goal | Not the goal |

**Practical rule:** When you only need to guard a decision against the current version, consider `OPTIMISTIC`. When a logical change must advance the entity/aggregate's revision even though the root is not dirty, consider `OPTIMISTIC_FORCE_INCREMENT`.

## 5. Example model: `PurchaseOrder` as aggregate root

An Order has multiple OrderLines:

~~~text
PurchaseOrder #41
  version = 12
  status  = PENDING
  |
  +-- OrderLine #7001 (SKU-A, quantity=1)
  +-- OrderLine #7002 (SKU-B, quantity=2)
~~~

Root entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private long version;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public List<OrderLine> getLines() {
        return lines;
    }

    public void approve() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Only pending orders may be approved"
            );
        }
        status = OrderStatus.APPROVED;
    }
}
~~~

Illustrative enum:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    PENDING,
    APPROVED,
    CANCELLED
}
~~~

Child entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    public Long getId() { return id; }
    public int getQuantity() { return quantity; }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        quantity = newQuantity;
    }
}
~~~

Depending on mapping and operation, editing an `OrderLine` can emit an SQL UPDATE on `order_line` **without necessarily dirtying `PurchaseOrder` or incrementing the parent's version**. This is one of the primary reasons to understand `OPTIMISTIC_FORCE_INCREMENT`.

In production code, association helper methods must maintain bidirectional consistency, recalculate totals, and enforce invariants; the example above shows only the fields relevant to locking.

### 5.1. Database version diagram

~~~text
purchase_order
id | status  | version
41 | PENDING | 12

order_line
id   | order_id | quantity
7001 | 41       | 1
7002 | 41       | 2
~~~

A transaction changing only `order_line.quantity` may not automatically alter `purchase_order.version` if the root itself was not updated. Thus another party inspecting only Order's version could miss the child change unless the application maintains root versions appropriately.

### 5.2. Which operations belong to the same aggregate?

Suppose business rules treat Order and Lines as one aggregate: any line quantity change can affect totals, inventory allocation, or approval eligibility.

Then the system can mandate that **any meaningful change to an OrderLine must advance `Order.version`**. `OPTIMISTIC_FORCE_INCREMENT` is a tool to ask the provider to enforce this on the root.

This is an **architectural convention that must be applied consistently across all write paths**, not something JPA infers from the word “aggregate.”

## 6. Using `EntityManager.find` with `OPTIMISTIC`

Direct API:

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.OPTIMISTIC
);
~~~

If Order exists, the provider loads or retrieves the entity in the persistence context and requests an optimistic lock in the specified mode. If absent, `find` returns `null`.

### 6.1. Service example: read then decide

~~~java
@Transactional
public void validateOrderAndReserve(
        long orderId,
        long authenticatedTenantId) {

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.OPTIMISTIC
    );

    if (order == null) {
        throw new NoSuchElementException(
            "Order not found"
        );
    }

    if (!order.getTenantId()
              .equals(authenticatedTenantId)) {
        throw new SecurityException(
            "Order not accessible"
        );
    }

    if (order.getStatus() != OrderStatus.PENDING) {
        throw new IllegalStateException(
            "Order is not pending"
        );
    }

    // Subsequent operations on business data.
    // Transactions, locking, and constraints of updated
    // resources must be designed separately.
}
~~~

Requesting `OPTIMISTIC` makes sense when the service must ensure the Order was not modified undetected while making its decision.

### 6.2. Checking tenant earlier via query

`find` followed by a tenant check illustrates the API, yet already loads another tenant's Order before rejecting. In multi-tenant systems, prefer a query with a tenant predicate or verified DB isolation/security:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """,
    PurchaseOrder.class
);

PurchaseOrder order = query
    .setParameter("id", orderId)
    .setParameter("tenantId", authenticatedTenantId)
    .setLockMode(LockModeType.OPTIMISTIC)
    .getSingleResult();
~~~

Authorization predicates and optimistic locks serve **two separate roles**: access permission and data freshness.

### 6.3. Transaction requirement

Requesting a lock mode on an entity requires an active transaction. Calling `find` with an optimistic lock outside an active transaction can throw `TransactionRequiredException` per the JPA contract.

An unlocked SELECT query may run outside a transaction in some environments; do not assume `find(..., LockModeType.OPTIMISTIC)` can do the same.

## 7. Using `EntityManager.lock` on a managed entity

If the entity is already loaded:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// Request version verification for the managed entity:
em.lock(order, LockModeType.OPTIMISTIC);
~~~

`em.lock(...)` differs from `em.find(...)` in that it **is not a lookup by ID**. It applies a lock mode to an already-managed entity instance in the context.

### 7.1. Entity must be managed

Easy mistake:

~~~java
PurchaseOrder detached = loadInOldEntityManager();
em.lock(detached, LockModeType.OPTIMISTIC);
~~~

If the object is detached from the current `em`, `lock` does not automatically reattach it. JPA requires a managed entity and can throw `IllegalArgumentException` if passed a non-managed entity.

To re-read an entity for a new transaction, prefer querying/`find` by ID in the current context rather than calling `merge` just to put a lock on an old detached copy.

### 7.2. Reading basic fields may not immediately emit SQL

A managed entity may already sit in the first-level cache. `em.lock(..., OPTIMISTIC)` may run verification via a statement at a later time; do not directly conclude “every `lock` call immediately sends a new SELECT.”

### 7.3. Do not confuse `lock` with `refresh`

`em.lock(order, OPTIMISTIC)` requests lock/version semantics. It **is not a promise to reload all fields from the DB** like `em.refresh(order)`.

If you need the latest state in an appropriate transaction, consider `refresh` or querying per isolation policy; remember `refresh` can overwrite pending changes on the entity.

## 8. Using `OPTIMISTIC_FORCE_INCREMENT` on a managed entity

Example:

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId
);

em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

When the transaction succeeds, the provider must increment Order's version under optimistic force-increment semantics.

### 8.1. Why call it explicitly?

A service may alter data related to Order without touching any field on the root itself—for example, adjusting an `OrderLine` quantity through a separate repository. If the root's version represents the aggregate's revision, the service can use force increment to record this change.

### 8.2. Cost of incrementing version

Incrementing version may require an SQL operation updating the parent row or an equivalent provider mechanism, incurring:

- A write operation.
- Brief DB locking/contention during the update.
- A visible version change after commit.
- Optimistic conflicts for other transactions holding the old version.
- Appropriate cache invalidation for the modified entity.

Hence **do not apply `FORCE_INCREMENT` by default to every SELECT**.

### 8.3. When does the version increment occur?

Some providers execute the increment when `lock` is called, while others defer until `flush` or `commit`. JPA does not require applications to observe the new Java version immediately after invoking `OPTIMISTIC_FORCE_INCREMENT`.

Do not write business logic like:

~~~java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

long newVersion = order.getVersion();

// Wrong if assuming newVersion already incremented immediately.
sendExternalEventWithVersion(newVersion);
~~~

To publish a committed revision, use a workflow obtaining the committed version properly—such as after transaction commit or in a new transaction—never emitting pre-commit events based on a field the provider may not have synchronized yet.

## 9. Using `Query.setLockMode` with JPQL

JPA supports requesting a lock mode on a JPQL entity query:

~~~java
TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """,
    PurchaseOrder.class
);

PurchaseOrder order = query
    .setParameter("id", orderId)
    .setParameter("tenantId", tenantId)
    .setLockMode(LockModeType.OPTIMISTIC)
    .getSingleResult();
~~~

Force-increment example:

~~~java
PurchaseOrder order = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id = :id
    """,
    PurchaseOrder.class
)
.setParameter("id", orderId)
.setLockMode(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
.getSingleResult();
~~~

### 9.1. When is `setLockMode` on a query suitable?

- The query includes necessary business/authorization WHERE clauses.
- You want to avoid `find` by ID followed by a separate tenant check.
- The query returns managed entities requiring locking.
- You want to declare the lock mode right alongside the fetch/filter definition.

### 9.2. Do not apply lock modes arbitrarily to scalar/DTO queries

A projection:

~~~jpql
SELECT new com.example.shop.read.OrderSummary(o.id, o.status)
FROM PurchaseOrder o
~~~

does not return `PurchaseOrder` entity results for JPA to apply optimistic locks the same way as entity SELECTs. `Query.setLockMode` rules apply to eligible JPQL/Criteria SELECTs; do not assume aggregates, DTO constructors, or native queries accept lock modes.

If locking an entity is needed, execute an appropriate entity read/lock inside the transaction, then read projections if required. Never think calling `setLockMode(OPTIMISTIC)` on `COUNT(*)` locks all counted entities.

### 9.3. Fetch plans and lock modes

An entity query can combine `JOIN FETCH` or an EntityGraph with an optimistic lock. However, fetched associations do not automatically get separate version checks across all related entities. Define aggregate boundaries and provider semantics rather than assuming “locking root = locking the entire database graph.”

## 10. Using `EntityManager.refresh` with lock modes

JPA provides an overload:

~~~java
em.refresh(
    order,
    LockModeType.OPTIMISTIC
);
~~~

Core meaning: instruct the provider to refresh state from the DB and apply optimistic locking under the corresponding mode.

### 10.1. Refresh can discard pending changes

Suppose:

~~~java
order.changeShippingAddress(...); // Not flushed yet.
em.refresh(order, LockModeType.OPTIMISTIC);
~~~

`refresh` can overwrite in-memory state with DB state and discard unflushed changes on the entity. Do not use `refresh` as a “harmless re-read” inside a command transaction.

### 10.2. Refresh and force increment

Providers can support:

~~~java
em.refresh(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
~~~

Yet this combines **reloading state and requesting a forced version increment**. If you do not need a refresh and only want a version increment, `em.lock(order, ...)` usually expresses the intent more clearly.

### 10.3. Missing entity

If the row was deleted, `refresh`/`find` may throw an exception or return null per API. Do not rely solely on optimistic versions to distinguish “deleted” from “modified”; handle data absence/exceptions according to the use case.

## 11. Lock modes and `EntityManager.getLockMode`

In a suitable transaction, JPA lets applications inspect the lock mode requested on a managed entity:

~~~java
LockModeType mode = em.getLockMode(order);
~~~

This is helpful when diagnosing code paths, yet **should not be treated as proof that the DB version check finished or the version incremented**. Providers may defer parts of the work until flush/commit.

## 12. Timeline: `OPTIMISTIC` when only reading an entity

Suppose Order#41 has version=12.

~~~text
                  Transaction A                  Transaction B
                  ----------------------------   -------------------------
T0                BEGIN
T1                Load Order#41 (v12)
T2                lock(OPTIMISTIC)
T3                                                 BEGIN
T4                                                 Load Order#41 (v12)
T5                                                 Edit status
T6                                                 COMMIT, version -> v13
T7                Reaches version verification
T8                Detects version changed
T9                Optimistic lock conflict
T10               ROLLBACK
~~~

Key takeaway: Transaction A **does not need to modify Order** to justify requesting a version check. It may simply read `status` to compute a subsequent decision.

### 12.1. Loading without an explicit lock

If A only reads an entity without mutating it, the provider does not necessarily force Transaction A to fail when B modifies and commits. **Explicit `OPTIMISTIC`** declares that A's decision relies on the version staying stable across the transaction.

### 12.2. Checking Order alone does not protect all related data

If B only updates Inventory or an OrderLine **without changing `Order.version`**, A may miss it via Order's version. This is a matter of choosing the right object/version to represent the invariant.

### 12.3. Database isolation still matters

Snapshot isolation, `READ COMMITTED`, `REPEATABLE READ`, and row-lock behavior affect when reads occur and when conflicts surface. JPA optimistic locking does not promise `SERIALIZABLE` semantics for the entire transaction.

## 13. Timeline: `OPTIMISTIC_FORCE_INCREMENT` when the Order root is not dirty

Suppose Order#41 has version=12 and two Lines. Transaction A modifies only one Line and wants the parent revision to advance.

~~~text
Transaction A
---------------------------------------------------------
BEGIN
Load Order#41                  (version 12)
Load OrderLine#7001
Change quantity 1 -> 3
em.lock(Order#41, OPTIMISTIC_FORCE_INCREMENT)

Provider executes version check / force increment
(exact timing at lock/flush/commit depends on implementation)

COMMIT succeeds
---------------------------------------------------------
After commit:
  order_line.quantity changed
  purchase_order.version advanced per provider
~~~

If Transaction B concurrently alters the Order root based on version 12, optimistic concurrency detects the conflict.

### 13.1. Force increment does not auto-update business totals

When changing quantity from 1 to 3, `OPTIMISTIC_FORCE_INCREMENT` **does not recalculate `totalAmount`**. The application must still enforce domain rules and update aggregate state as needed.

### 13.2. Force increment cannot replace database constraints

Foreign keys, unique constraints, check constraints, or inventory rules are not “guaranteed” merely because the parent version incremented. Concurrency versions are one protective layer; invariants must be enforced in the right places.

### 13.3. All write paths must follow the same convention

If Service A uses force increment when editing OrderLine while Service B modifies the same OrderLine with native SQL without touching `Order.version`, transactions checking only the root version can miss B's change.

No single API choice can fix **an inconsistently applied version convention**.

## 14. Complete example: OrderLine modification advancing root revision

Suppose a repository method updates a line item's quantity in an Order. The service must:

1. Modify only a Line belonging to the current tenant's Order.
2. Allow editing only while the Order is still `PENDING`.
3. Ensure concurrent aggregate updates are never silently blended.
4. Require `Order.version` to increment even if Order's scalar fields are not dirty.

Service example:

~~~java
@Service
public class OrderLineApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changeQuantity(
            long orderId,
            long lineId,
            long authenticatedTenantId,
            int newQuantity) {

        PurchaseOrder order = em.createQuery(
            """
            SELECT o
            FROM PurchaseOrder o
            WHERE o.id = :id
              AND o.tenantId = :tenantId
            """,
            PurchaseOrder.class
        )
        .setParameter("id", orderId)
        .setParameter("tenantId", authenticatedTenantId)
        .setLockMode(
            LockModeType.OPTIMISTIC_FORCE_INCREMENT
        )
        .getSingleResult();

        if (order.getStatus() != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Order cannot be edited"
            );
        }

        OrderLine line = em.createQuery(
            """
            SELECT l
            FROM OrderLine l
            WHERE l.id = :lineId
              AND l.order = :order
            """,
            OrderLine.class
        )
        .setParameter("lineId", lineId)
        .setParameter("order", order)
        .getSingleResult();

        line.changeQuantity(newQuantity);

        // If totalAmount is derived data,
        // the domain must update it properly.
        // Force increment does not calculate totals automatically.
    }
}
~~~

### 14.1. Why lock Order instead of only OrderLine?

In this design, Order is the aggregate root; any line-item edit must be visible to transactions processing Order through the root revision. If only `OrderLine` were versioned, a reader locking/checking only the Order root might miss it.

### 14.2. Why does the Line query include `l.order = :order`?

It ensures `lineId` belongs to the authenticated Order. Querying Line solely by ID without checking Order could let a caller accidentally or intentionally edit a Line belonging to another Order.

### 14.3. Does OrderLine also need `@Version`?

Depends on the consistency model. If `OrderLine` has its own lifecycle and concurrency contract, a child version can be useful. Yet child versions do not replace the root version when invariants live at the aggregate level. Not every child must have an independent `@Version`; decide by domain boundary.

### 14.4. When is this pattern insufficient?

If rules span Inventory or Payment in other aggregates, incrementing Order's version alone does not protect those aggregates. You need appropriate transactions, locks/versions on related entities, constraints, and idempotency.

## 15. Scenario using only `OPTIMISTIC`: read then decide on another object

Suppose before granting document-download permission tied to an Order, a service must ensure the Order was not cancelled during the transaction.

~~~java
@Transactional
public void issueDocumentAccess(
        long orderId,
        long tenantId) {

    PurchaseOrder order = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :orderId
          AND o.tenantId = :tenantId
        """,
        PurchaseOrder.class
    )
    .setParameter("orderId", orderId)
    .setParameter("tenantId", tenantId)
    .setLockMode(LockModeType.OPTIMISTIC)
    .getSingleResult();

    if (order.getStatus() == OrderStatus.CANCELLED) {
        throw new IllegalStateException(
            "Cannot issue access for cancelled order"
        );
    }

    // Write a permission-grant record in the same DB transaction.
}
~~~

### 15.1. Why not use `FORCE_INCREMENT`?

The service only needs to verify Order did not change during the transaction; there is no business reason to increment `Order.version` when Order itself did not change.

`OPTIMISTIC_FORCE_INCREMENT` would introduce write overhead and cause unnecessary conflicts for other transactions.

### 15.2. Version checking does not make external calls atomic

If the service sends an HTTP request to another service **before commit**, even if the `OPTIMISTIC` lock later detects a conflict and rolls back, the HTTP call already happened and may not be reversible.

For side effects outside the DB, use an outbox, after-commit events, or a consistent workflow; optimistic locking only guards DB version state, not external systems.

## 16. `OPTIMISTIC_FORCE_INCREMENT` to guard against child-level aggregate changes

Another common scenario:

- Transaction A summarizes an Order based on its set of Lines.
- Transaction B inserts a new Line.
- `Order.root.version` might not change if B merely inserts a Line via the owning association/SQL.
- A might commit a decision based on the stale set of Lines without noticing.

If every transaction editing Lines requests `OPTIMISTIC_FORCE_INCREMENT` on Order, `root.version` serves as the **aggregate's concurrency token**.

~~~text
           Aggregate root version
                       |
            +----------+----------+
            |                     |
        Root fields           Child operations
            |                     |
            v                     v
   Managed update          Force increment root
            |                     |
            +----------+----------+
                       |
                       v
            Different version after
            committed modifications
~~~

### 16.1. Never claim “every `@OneToMany` update increments parent version”

Depending on owning side, cascades, association mapping, and provider, modifying a collection may or may not advance the root version under specific rules. **Verify the exact behavior of your mapping.** When you need certainty that root version reflects child edits, explicit force increment clearly expresses that intent.

### 16.2. Design a unified write path

Consolidate child operations into application services/domain methods authorized to update the aggregate, rather than letting every controller update `order_line` independently. That prevents force increment from being forgotten in some code path.

### 16.3. Do not force-increment after the transaction already committed

An `em.lock(..., OPTIMISTIC_FORCE_INCREMENT)` call must be in the same transaction as the aggregate change being protected. Editing the child in Transaction A and force-incrementing the root in Transaction B creates an unsynchronized window and breaks atomicity of the root-revision convention.

## 17. Flush, commit, and conflict detection timing

Three commonly confused moments:

- **`em.lock(...)`**: requests the lock mode.
- **`em.flush()`**: synchronizes pending changes in the transaction to the DB.
- **`commit()`**: completes the transaction successfully or fails.

With optimistic locking, the provider can defer version verification or increments until an appropriate moment. Thus exceptions may occur when:

1. Calling `em.lock`.
2. Executing a necessary synchronization operation.
3. Calling `em.flush`.
4. Calling transaction commit.

### 17.1. Do not assume `lock()` succeeding means the transaction cannot conflict

~~~java
em.lock(order, LockModeType.OPTIMISTIC);
doWork();
tx.commit();
~~~

Another transaction can still modify the entity before the version is verified. Handle conflicts at commit as well.

### 17.2. Flush is not commit

~~~java
em.flush();
~~~

can execute SQL updates/version increments inside the transaction, yet the transaction can still roll back. Never emit external “completed” events based merely on flush succeeding.

### 17.3. In-memory version may not reflect changes immediately

After `OPTIMISTIC_FORCE_INCREMENT`, do not immediately rely on `order.getVersion()` as a committed version number. Providers may defer the version update depending on implementation.

### 17.4. Auto-flush on queries

If an entity has dirty changes and the application runs a JPQL query, `FlushModeType.AUTO` may cause the provider to flush before querying. With explicit locking, flush/SQL ordering depends on provider and query semantics. If business logic depends on specific ordering, define explicit boundaries and test on the real stack.

## 18. Transactions in `RESOURCE_LOCAL` JPA

Direct example:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.OPTIMISTIC
    );

    if (order == null) {
        throw new NoSuchElementException();
    }

    // Validate and execute business operation.

    tx.commit();

} catch (RuntimeException original) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            original.addSuppressed(rollbackError);
        }
    }
    throw original;
} finally {
    em.close();
}
~~~

### 18.1. Why catch exceptions from commit too?

An optimistic conflict may only surface at commit. Wrapping only `em.lock` in try/catch without including `tx.commit()` can miss the failure point.

### 18.2. Transaction state after conflict

An optimistic locking failure typically causes the transaction to roll back or be marked rollback-only. Never catch the exception and try to keep using the same persistence context as if nothing happened.

### 18.3. `RESOURCE_LOCAL` does not apply to every environment

In Spring/JTA applications, the transaction manager owns transactions; never call `getTransaction().begin()` on a container-managed JTA `EntityManager`.

## 19. Transactions in Spring

Example:

~~~java
@Service
public class OrderReviewService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void approve(
            long tenantId,
            long orderId) {

        PurchaseOrder order = em.createQuery(
            """
            SELECT o
            FROM PurchaseOrder o
            WHERE o.id = :id
              AND o.tenantId = :tenantId
            """,
            PurchaseOrder.class
        )
        .setParameter("id", orderId)
        .setParameter("tenantId", tenantId)
        .setLockMode(LockModeType.OPTIMISTIC)
        .getSingleResult();

        order.approve();
    }
}
~~~

Here, mutating the managed Order via a domain method already uses `@Version`. Explicit `OPTIMISTIC` may add little extra benefit when JPA writes the root itself in that transaction, though it documents the protection of a read in certain workflows.

### 19.1. With `FORCE_INCREMENT`, do not blindly use a `readOnly` transaction

~~~java
@Transactional(readOnly = true)
public void touchVersion(...) {
    em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
}
~~~

is contradictory, because force increment may require a version-write operation. Spring's `readOnly=true` is a transaction/provider hint/setting; depending on the DB/transaction manager, writes may be rejected or fail to flush as expected.

Use a writable transaction when intentionally forcing version increments.

### 19.2. Self-invocation

With Spring's standard proxy-based transaction handling, calling another `@Transactional` method inside the same bean bypasses the interceptor. Consequently `em.lock` may execute outside the intended transaction.

Place transaction boundaries on service methods invoked through the Spring proxy or use explicit transaction mechanisms.

### 19.3. Spring may translate exceptions

A JPA/Hibernate version error may be translated by Spring into Spring's `DataAccessException` optimistic-locking hierarchy, or appear inside a rollback exception from commit. Handle it at the right service/API layer and avoid locking all code to one single exception class when using a framework.

## 20. Spring Data JPA `@Lock`

Spring Data provides the `@Lock` annotation for repository query methods:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Lock(LockModeType.OPTIMISTIC)
    @Query("""
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :id
          AND o.tenantId = :tenantId
        """)
    Optional<PurchaseOrder> findForReview(
        @Param("id") Long id,
        @Param("tenantId") Long tenantId
    );
}
~~~

Another method:

~~~java
@Lock(LockModeType.OPTIMISTIC_FORCE_INCREMENT)
@Query("""
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id = :id
      AND o.tenantId = :tenantId
    """)
Optional<PurchaseOrder> findForAggregateChange(
    @Param("id") Long id,
    @Param("tenantId") Long tenantId
);
~~~

### 20.1. `@Lock` is a Spring Data API

`org.springframework.data.jpa.repository.Lock` is not a standard JPA entity annotation. It declares a query lock mode at the repository level, which Spring Data coordinates with the JPA provider.

### 20.2. Transactions are still required

Adding `@Lock` to a repository method does not ensure the application opened a transaction spanning the whole business workflow. Invoke it from a `@Transactional` service covering all related operations.

### 20.3. When to pick `@Lock` vs. `em.lock`?

- `@Lock`: mode is fixed to a repository query method.
- `em.lock`: code already holds a managed entity and wants to request a version check/increment at a specific step.
- `Query.setLockMode`: attaching a mode directly to a JPQL query without creating a repository annotation.

Do not stack all three unnecessarily; pick the API that makes intent clearest.

## 21. Automatic `@Version` vs. explicit `OPTIMISTIC`

If a transaction loads Order and changes its status:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.approve();
~~~

JPA normally checks and increments the version when flushing changes of the managed versioned entity. Hence an explicit:

~~~java
em.lock(order, LockModeType.OPTIMISTIC);
~~~

is usually unnecessary merely to get optimistic locking for **this update itself**.

### 21.1. When explicit `OPTIMISTIC` adds real value

A service:

1. Reads Order to check status.
2. Updates another entity or writes a permission record.
3. Does not mutate Order.
4. Wants the transaction to fail if Order's version changed in the meantime.

Without requesting the lock, the provider has no reason to verify `Order.version` at commit when Order was only read.

### 21.2. `@Version` does not automatically protect other read dependencies

If a business decision depends on both Order and Inventory, versioning Order alone does not protect Inventory. Place optimistic locks on relevant entities or design alternative constraints/isolation.

### 21.3. Force increment when the root entity is already dirty

If you already mutated a field on the root, JPA updates the version via the managed update. Adding `OPTIMISTIC_FORCE_INCREMENT` can be redundant and add overhead; exact timing/increment count depend on semantics and provider. Do not add it just to “be extra sure” without an aggregate-specific need.

## 22. Bulk JPQL UPDATE/DELETE can bypass version handling

A bulk JPQL statement:

~~~java
int changed = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :cancelled
    WHERE o.tenantId = :tenantId
      AND o.status = :pending
    """
)
.setParameter("cancelled", OrderStatus.CANCELLED)
.setParameter("pending", OrderStatus.PENDING)
.setParameter("tenantId", tenantId)
.executeUpdate();
~~~

does not automatically apply optimistic locking/version increments per managed entity the way calling a domain setter and flushing does.

### 22.1. Risk

Transaction A holds `Order.version=12`. Transaction B runs a bulk UPDATE changing status without incrementing the root version; A may fail to detect B's change via version 12 alone.

### 22.2. Can you write a version increment inside bulk JPQL?

Do not assume one `SET version` pattern is portable across every JPA provider, version type, and version ownership rule. Some providers offer extensions for versioned bulk updates; native SQL can also manage versions explicitly under a DB-level contract.

When end-to-end optimistic concurrency is required, safer options usually are:

- Update managed entities individually when JPA should manage `@Version`.
- Use conditional updates checking expected version and incrementing properly per a tested strategy.
- Use documented, tested provider-specific versioned bulk features.
- Avoid mixing bulk DML and entity updates on the same row without clear state/version design.

### 22.3. Native SQL must also follow the convention

An external job, update trigger, or SQL script editing the table without updating version breaks the application's optimistic locking contract. Govern all write paths, not just JPA repositories.

## 23. Can `PESSIMISTIC` and `OPTIMISTIC` coexist?

A transaction may need a pessimistic lock at one point and optimistic versioning at another. Yet **do not treat them as two names for the same locking style**.

### 23.1. Optimistic

- Does not require holding row locks from read time.
- Detects conflicts via versions per JPA semantics.
- Suited when contention is low and retries are acceptable.
- Conflicts can surface late at flush/commit.

### 23.2. Pessimistic

- Requests DB locks per lock mode, dialect, and transaction.
- Can block other transactions, time out, or deadlock.
- Better suited for high contention or resources that must serialize early.
- Can become a bottleneck if locks are held too long.

### 23.3. `PESSIMISTIC_FORCE_INCREMENT`

This mode differs from `OPTIMISTIC_FORCE_INCREMENT`. It combines pessimistic locking with forcing a version increment, not a default choice just to bump a root revision.

### 23.4. No strategy substitutes for measuring contention

If optimistic conflicts happen too often, mass retries hurt throughput. If pessimistic locks are held too long, latency and lock waits climb. Measure real workloads to choose.

## 24. `OptimisticLockException` and how failures surface

When the provider detects an optimistic conflict, JPA provides `OptimisticLockException`. In Spring/Hibernate, related exceptions or wrappers may appear.

Example:

~~~java
try {
    em.lock(order, LockModeType.OPTIMISTIC);
    // Work...
    em.flush();
} catch (OptimisticLockException ex) {
    // Current transaction must NOT proceed to commit
    // as if the operation were still valid.
    throw ex;
}
~~~

**This does not guarantee catching at flush is enough**, because conflicts can surface only at transaction commit outside the method. Handle exceptions at the transaction boundary.

### 24.1. Errors do not necessarily appear right at `lock()`

It can happen that:

~~~text
em.lock(...): succeeds
em.flush():   succeeds
commit():     optimistic conflict
~~~

or the provider reports it earlier. Never let the application send a success response before the transaction owner confirms commit.

### 24.2. Roll back after conflict

An optimistic-lock failure normally marks the transaction rollback-only or requires rollback. Do not patch the old object and retry inside **the same failed transaction**.

### 24.3. Distinguish not-found from version mismatch

`find` can return null if the ID does not exist; `getSingleResult` can throw `NoResultException`. `OptimisticLockException` indicates a conflict or failed version verification. These cases may map to different HTTP responses per API contract.

### 24.4. Exceptions are not proof of malicious user tampering

Two legitimate transactions can contend naturally. A conflict is a signal to retry or notify appropriately, not a user error.

## 25. Should you retry automatically?

An optimistic conflict can be handled with a retry, depending on the use case.

### 25.1. Retries suit short/idempotent operations

For example, a background job updating a value using a rule recomputable from fresh state. A strategy:

1. Roll back the old transaction.
2. Create a new transaction/persistence context.
3. Reload the fresh entity and version.
4. Re-evaluate business conditions.
5. Execute the new command.
6. Bound attempts and back off when needed.

### 25.2. Retries do not suit human-driven edits automatically

If a user edited a shipping address from an old form, auto-retrying by overwriting the newer record can erase someone else's change. APIs should report a conflict so clients refresh/merge under clear policies.

### 25.3. Never blindly retry external side effects

If a transaction called a payment provider or sent an email before commit and then hit a conflict, retrying could invoke it again. Use idempotency keys, outboxes, after-commit events, or suitable orchestration.

### 25.4. Retry pseudocode template

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return transactionRunner.runInNewTransaction(
            () -> performOperationWithFreshEntity()
        );
    } catch (OptimisticLockingFailureException conflict) {
        if (attempt == maxAttempts) {
            throw conflict;
        }
        // Bounded backoff if needed.
    }
}
~~~

`transactionRunner` is an illustrative abstraction; every retry must open a **new transaction**. With Spring proxy transactions, avoid self-invocation causing retries to reuse the same rollback-only transaction.

## 26. Optimistic versions and HTTP `ETag`/`If-Match`

A REST API can use version as a concurrency token:

~~~json
{
  "id": 41,
  "status": "PENDING",
  "version": 12
}
~~~

Client sends an update carrying the version it read:

~~~text
PATCH /orders/41
If-Match: "12"
~~~

The server can:

1. Authenticate caller and tenant.
2. Load the managed entity inside a transaction.
3. Verify the version/expected token.
4. Execute the domain method.
5. Let JPA optimistic locking re-verify at flush/commit.
6. Return HTTP success after commit, or conflict if the version was stale.

### 26.1. ETag does not have to equal `@Version` directly

In HTTP, ETags can be derived from representation/record revisions per API contract. If using JPA `@Version` directly as an ETag, note that version can change from operations like `OPTIMISTIC_FORCE_INCREMENT` even when response fields did not change.

### 26.2. Avoid TOCTOU

Checking version in Java before updating is an initial check, yet another transaction can alter the record **after** that check. JPA optimistic locking at flush/commit (or a conditional UPDATE) remains essential to catch races.

### 26.3. Distinguish HTTP status codes

Depending on the API contract, stale preconditions can return `412 Precondition Failed` for `If-Match`, while business conflicts can return `409 Conflict`. There is no universal one-to-one mapping from every JPA `OptimisticLockException` to the same status in every API.

## 27. Is `OPTIMISTIC_FORCE_INCREMENT` a way to create a “logical write”?

Yes. It can represent a **revision change** without mutating business fields on the root.

For example, when editing an OrderLine, a service wants `Order.version` to increment so that:

- Other editors know the aggregate changed.
- Stale forms are rejected.
- Transactions relying on the root version must re-evaluate.
- The aggregate root's concurrency token reflects significant child modifications.

### 27.1. Do not use it to track “last viewed” timestamps

If merely opening an Order page increments the version, it causes:

- Countless unnecessary updates.
- Version contention among readers.
- Editors hitting optimistic conflicts just because someone viewed the page.
- Cache churn and write amplification.

For analytics like “view count” or “last viewed at,” use dedicated event/read tracking rather than forcing optimistic version bumps on reads.

### 27.2. Do not equate version increments with domain events

A version change only indicates a revision/concurrency token. It does not automatically emit `OrderLineChanged` or `OrderApproved` domain events.

If auditing or per-change outboxes are needed, write those records/events explicitly inside the transaction.

### 27.3. Version is not audit history

Moving from `version=12` to `13` does not tell you who made the edit, which field changed, or why. Audit logs need dedicated data and mechanisms; optimistic locking does not replace auditing.

## 28. `FORCE_INCREMENT` and cascading relationships

Do not assume:

~~~java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

forces a version increment on **every child entity** in `order.getLines()`.

Lock propagation and cascade locking follow JPA/mapping rules like `CascadeType.LOCK`, yet you cannot extrapolate locking the root into “incrementing the whole object graph.” Specify which entities require locks and check versions individually when needed.

### 28.1. Aggregate versions are usually a coordination convention

If Order is chosen as the root concurrency token, incrementing the root version can suffice to signal that the aggregate changed—provided all child write paths adhere to that rule.

### 28.2. Child identities and invariants still exist

`OrderLine`s may have their own constraints/unique keys; force-incrementing the root does not automatically check `quantity > 0`, Product availability, or FK consistency. Protect those rules with domain logic and DB constraints.

## 29. When a query reads only DTOs, is `OPTIMISTIC` needed?

Suppose a query builds DTOs:

~~~java
List<OrderSummary> summaries = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderSummary(
        o.id, o.status, o.totalAmount
    )
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    """,
    OrderSummary.class
).getResultList();
~~~

If the use case only displays a dashboard, **placing optimistic locks on every Order is normally unnecessary**. The DTO is a read snapshot, not a modifying transaction.

If a user later sends a command to edit an Order from an older version, that command must **open a new transaction, load fresh state, and verify concurrency**.

### 29.1. Do not lock hundreds of thousands of entities just to render a report

Optimistic checking across an entire row set adds needless overhead, and force-incrementing a large set turns a report into a write workload.

### 29.2. When a report requires a consistent snapshot

If a report needs consistency across multiple tables and multiple SELECTs, `OPTIMISTIC` on one root will not protect all data sources. Use transaction isolation/snapshots or an appropriate reporting design.

## 30. Choosing lock modes based on invariants

A decision table:

| Use case | Option to consider | Reason |
|---|---|---|
| Load Order, change `Order.status` | `@Version` is usually sufficient | Managed update checks version |
| Load Order, only check status then write another record | `OPTIMISTIC` | Detects if Order changed during transaction |
| Edit OrderLine, must advance root revision | `OPTIMISTIC_FORCE_INCREMENT` | Root is not necessarily dirty |
| Display Order list only | No explicit lock | Avoids overhead |
| Display Order details only | No explicit lock by default | UI snapshot; commands verify later |
| Edit aggregate across multiple child tables | Root `FORCE_INCREMENT` or other locking model | Synchronizes aggregate-wide revision |
| Mass update 1 million Orders | Bulk DML / dedicated strategy | Do not needlessly force-lock each entity |
| High-contention resource needing serialized writers | Consider `PESSIMISTIC_WRITE` / DB strategy | Optimistic retries can be expensive |
| Reporting `COUNT` query | Do not call `setLockMode` on scalar query | No entity result to lock |
| Long external payment call | Do not hold transaction open around network call | Outbox / idempotency / reconciliation |
| API edit form with expected version | JPA `@Version` + client concurrency token | Prevents overwriting stale state |

Do not treat this table as absolute rules; final designs must match real transaction and concurrency semantics.

## 31. Common errors

| Symptom | Possible cause | Approach |
|---|---|---|
| `TransactionRequiredException` on lock | No suitable active transaction | Set proper transaction boundary |
| `IllegalArgumentException` on `em.lock` | Entity not managed or invalid type | Load managed entity in current EM |
| Optimistic conflict at commit | Another transaction changed version | Roll back, report conflict, or retry in new tx |
| Lock call succeeded, yet commit failed | Version check may be deferred | Catch errors at the transaction owner |
| Version did not increment after `OPTIMISTIC` | Mode does not force increment | Use `FORCE_INCREMENT` when business requires |
| Version did not increment immediately after `FORCE_INCREMENT` | Increment may be deferred | Do not read immediate version as committed version |
| `FORCE_INCREMENT` fails in `readOnly` service | Transaction forbids writes/flushes | Use a write transaction |
| Root version unchanged when editing child | Child edits do not necessarily dirty parent | Apply root force-increment convention |
| Parent force-incremented, yet conflicts still missed | Other write paths do not bump parent version | Align all code paths / DB writers |
| `@Version` bypassed by bulk UPDATE | Bulk DML does not version per entity | Conditional update / version strategy |
| Force increment on every GET causes conflicts | Reads turned into writes | Use only for revision-changing semantics |
| Native UPDATE does not change version | Raw SQL bypasses JPA lifecycle | Ensure DB-level version management |
| `setLockMode` on DTO query fails | No entity result to lock | Lock entity separately or redesign concurrency |
| Event sent before commit, then rollback | External side effects do not roll back | Outbox / after-commit / idempotency |
| Retrying with same `EntityManager` after conflict | Transaction/context may be rollback-only/stale | New transaction and context |
| Test fails to detect conflict | Shared `EntityManager`/snapshot creates no real race | Two independent EMs/transactions |
| Timestamp version behaves differently from `long` | Different version type/provider behavior | Use supported type/mapping |
| Force increment slows down DB | Extra writes / lock contention | Evaluate use case and measure workload |
| Confusing `OPTIMISTIC` with DB row lock | Misunderstood semantics | Distinguish optimistic vs. pessimistic |
| Client version mismatch | Stale form/API snapshot | Return precondition/conflict and require refresh |

### 31.1. Never catch `OptimisticLockException` and return success

If the transaction rolled back, the application must never return “saved” merely because setters or `em.lock` succeeded earlier.

### 31.2. Never convert every exception into `OptimisticLockException`

Timeouts, constraint violations, deadlocks, connection failures, and missing entities are distinct failures requiring distinct policies.

### 31.3. Never rely on SQL logs to conclude commit succeeded

An SQL version UPDATE can appear in logs right before the transaction rolls back. Only reading in a separate transaction/context after commit reflects confirmed state, subject to isolation/caching.

## 32. Integration testing with two separate transactions

To verify optimistic locks work, produce a **real conflict** on the same version.

### 32.1. Testing `OPTIMISTIC`: A only reads and locks, B updates

Fixture:

~~~text
Order#41: status=PENDING, version=12
~~~

Conceptual sequence:

~~~text
A: BEGIN
A: load Order#41 (v12), request OPTIMISTIC

B: BEGIN
B: load Order#41 (v12)
B: change status and COMMIT -> version advances

A: COMMIT
A: expected optimistic conflict / rollback
~~~

Use two separate `EntityManager`s/transactions. Never use one `EntityManager` to “simulate” two concurrent transactions by interleaving operations, because the first-level cache and shared transaction render the test meaningless.

### 32.2. Two-EntityManager setup pseudocode

~~~java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    EntityTransaction txA = emA.getTransaction();
    EntityTransaction txB = emB.getTransaction();

    txA.begin();

    PurchaseOrder fromA = emA.find(
        PurchaseOrder.class,
        orderId,
        LockModeType.OPTIMISTIC
    );

    txB.begin();

    PurchaseOrder fromB = emB.find(
        PurchaseOrder.class,
        orderId
    );

    fromB.approve();
    txB.commit();

    // Did not modify fromA, yet transaction A requested
    // OPTIMISTIC version verification.
    assertThrows(
        RuntimeException.class,
        txA::commit
    );
} finally {
    // Roll back active transactions if needed.
    // Close emA and emB.
}
~~~

**Note:** This snippet illustrates the concurrency idea. Some DBs/isolation levels/providers may cause `txB` to block or report conflicts at a different moment; production-grade integration tests should use two threads/connections, latches/timeouts, and selective exception assertions rather than assuming this single-threaded ordering never blocks on any database.

### 32.3. Why not assert one exact exception class across all layers?

JPA defines `OptimisticLockException`, yet on commit failure, `RollbackException` or Spring-translated exceptions may wrap the root cause. Tests should verify the conflict type per the real transaction stack rather than passing on any arbitrary error with a generic `RuntimeException` assertion in final tests.

## 33. Testing `FORCE_INCREMENT`: non-dirty root still increments version

Fixture:

~~~text
Order#41: version=12
~~~

Conceptual test:

~~~java
long before;
long after;

EntityManager first = emf.createEntityManager();

try {
    first.getTransaction().begin();

    PurchaseOrder order =
        first.find(PurchaseOrder.class, orderId);

    before = order.getVersion();

    first.lock(
        order,
        LockModeType.OPTIMISTIC_FORCE_INCREMENT
    );

    first.getTransaction().commit();
} finally {
    first.close();
}

EntityManager second = emf.createEntityManager();
try {
    PurchaseOrder reloaded =
        second.find(PurchaseOrder.class, orderId);

    after = reloaded.getVersion();
} finally {
    second.close();
}

assertTrue(after > before);
~~~

This example assumes a `long` version where the provider increments monotonically. In real tests, clean up transactions on error and verify the DB version after commit through a fresh context. If using timestamps or non-monotonic representations, do not use `long`-style `after > before` comparisons.

### 33.1. Do not assert immediately after `lock()` instead of after commit

False assumption:

~~~java
long before = order.getVersion();

em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);

assertEquals(before + 1, order.getVersion());
~~~

Providers can defer increments. Tests should verify after commit using a fresh context.

### 33.2. Testing `OPTIMISTIC` does not increment version

In a read-only transaction calling `OPTIMISTIC`, with no other writers and no entity edits, the version should not be force-incremented merely by the lock request.

### 33.3. Testing without `@Version`

If an entity is unversioned, the provider may not support optimistic lock modes; project tests should reflect actual provider contracts rather than assuming portability.

## 34. Testing aggregate children and root revision

An important test:

1. Insert Order with an OrderLine.
2. Read initial `Order.version` and commit.
3. In another transaction, load Order and call `OPTIMISTIC_FORCE_INCREMENT` on the root.
4. Change an OrderLine's quantity.
5. Commit.
6. Re-read Order in another `EntityManager` and verify the root version advanced.
7. Re-read Line and verify the new quantity.

### 34.1. Two-writer conflict test

With two transactions editing children/aggregates concurrently, both force-incrementing the root: test that the system does not silently accept two competing decisions based on an old version when invariants require one to retry or fail.

Use clear test orchestration with barriers/latches and a connection pool sized for two connections; never share an `EntityManager` across threads.

### 34.2. Testing write paths bypassing force increment

If native SQL or a job edits `OrderLine`, check whether `root.version` advances per policy. This is an important architectural test for catching write paths that break the concurrency contract.

### 34.3. Do not look only at SQL statement counts

Providers may emit extra SELECT/UPDATE statements or defer operations. Tests must focus on **version conflict semantics and final database state**, while SQL counts serve as supplementary performance data.

## 35. Testing on the target database

Differences across H2, PostgreSQL, MySQL, Oracle, or provider versions can affect:

- Transaction isolation.
- Row locks and update blocking.
- Version column type/precision.
- SQL emitted by the provider for optimistic checks.
- Timing of version increments.
- Exception wrappers.
- Deadlocks/timeouts and retries.
- Cache invalidation.
- Flush timing.

Therefore, critical optimistic locking tests should run against the production-equivalent DB/dialect rather than relying solely on unit tests mocking `EntityManager`.

### 35.1. Do not write mocked unit tests to prove concurrency

Mocks can verify `em.lock(order, OPTIMISTIC_FORCE_INCREMENT)` was invoked, yet cannot prove the transaction/DB/provider will detect conflicts.

### 35.2. Verify transaction rollback

After a conflict, open a fresh context and confirm changes from the failed transaction **did not commit**. Never assert on the old detached instance.

### 35.3. Set timeouts under contention tests

When testing concurrent `FORCE_INCREMENT`, lock waits can occur. Configure test timeouts to catch deadlocks rather than letting CI hang indefinitely.

## 36. Optimizing performance and reducing conflicts

### 36.1. Explicit locks only when needed

If a query only displays an Order, do not request optimistic locks every time. If a command edits the root itself and it already has `@Version`, an explicit lock may be redundant.

### 36.2. Consider version granularity

Using one root version for a huge aggregate can cause independent child edits to contend on a single row version. That is appropriate if invariants require serializing those edits, yet if children are truly independent, consider splitting aggregate/version boundaries.

### 36.3. Shorten transaction duration

Optimistic locking does not intentionally hold long read locks, yet long transactions increase the window for state to change mid-flight. Avoid external API calls or heavy processing while holding a transaction open unnecessarily.

### 36.4. Bounded retries

Under high contention, excessive retries amplify load and can create conflict loops. Use bounded retries, metrics, and conditional backoff.

### 36.5. Metrics to monitor

- Optimistic conflict rate per use case.
- Average retry count.
- Transaction rollback rate.
- P95/P99 latency.
- Lock waits/deadlocks when DB updates contend.
- Root force-increment frequency.
- Write counts from read-like workflows.
- Side-effect idempotency errors.

A system experiencing thousands of optimistic conflicts per second may need a review of domain aggregate boundaries or concurrency strategy.

## 37. Practice exercises

### Exercise 1. Distinguishing the two modes

**Question:** Both `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT` verify versions. Which mode requests incrementing the version even when the entity is not dirty?

**Answer:** `OPTIMISTIC_FORCE_INCREMENT`.

### Exercise 2. Reading an Order only

A service reads an Order solely to render it in the UI, making no write decision in the transaction.

**Question:** Is `FORCE_INCREMENT` needed?

**Answer:** Usually no. Display reads are snapshots and should not become pointless write workloads.

### Exercise 3. Reading to make a decision

A service reads `Order.status` and writes an access record without modifying Order; it must know if Order changed before commit.

**Answer:** Consider `OPTIMISTIC` on Order inside the transaction.

### Exercise 4. Editing an OrderLine

A service changes quantity while Order's scalar fields stay clean; business rules require `Order.version` to represent aggregate changes.

**Answer:** Request `OPTIMISTIC_FORCE_INCREMENT` on the managed Order root within the same transaction editing the Line.

### Exercise 5. Missing `@Version`

**Question:** Are all JPA providers guaranteed to support `em.lock(entity, OPTIMISTIC)` on an entity without `@Version`?

**Answer:** No. Support on unversioned entities is not guaranteed like on versioned entities.

### Exercise 6. Detached entity

~~~java
em.lock(detachedOrder, LockModeType.OPTIMISTIC);
~~~

**Question:** Can this reattach a detached entity?

**Answer:** No. `em.lock` requires an entity managed by the current context; use an appropriate query/`find` to get a managed instance.

### Exercise 7. `TransactionRequiredException`

**Question:** Is calling `find(Order.class, id, OPTIMISTIC)` outside a transaction safe?

**Answer:** Not by default. Optimistic lock requests need a transaction; providers may throw `TransactionRequiredException`.

### Exercise 8. Version not incremented immediately

~~~java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
System.out.println(order.getVersion());
~~~

**Question:** Why might it still print the old version?

**Answer:** The provider may defer the version increment until flush/commit. Check the committed version after the transaction.

### Exercise 9. `@Version` when the root is dirty

The root entity's `status` field was modified via a managed method.

**Question:** Must you add an explicit `OPTIMISTIC` lock for the provider to check version?

**Answer:** Usually no; `@Version` automatically handles optimistic locking for managed updates. Use explicit locks only when adding distinct semantics.

### Exercise 10. Bulk UPDATE

~~~jpql
UPDATE PurchaseOrder o SET o.status = :next
WHERE o.status = :old
~~~

**Question:** Does it automatically increment each Order's version like managed dirty checking?

**Answer:** No. Bulk DML does not manage per-entity optimistic versions like managed updates.

### Exercise 11. Does `FORCE_INCREMENT` equal `PESSIMISTIC_WRITE`?

**Answer:** No. `FORCE_INCREMENT` is an optimistic check + required version increment, not a mechanism holding a DB pessimistic write lock from read time.

### Exercise 12. Root version and external SQL

Service A force-increments Order when editing a Line; batch job B edits Line via SQL without touching `Order.version`.

**Question:** What is the gap?

**Answer:** Transactions checking only the root version can miss job B's changes. Every write path must obey the concurrency contract.

### Exercise 13. Transaction rollback

`em.lock(..., OPTIMISTIC_FORCE_INCREMENT)` ran an SQL increment, yet the transaction rolled back.

**Question:** Is the new version guaranteed to be committed?

**Answer:** No. Rollback undoes operations inside the transaction.

### Exercise 14. HTTP ETag

Client sends version 7 while DB is at version 8.

**Answer:** The server must report a stale precondition/conflict per API contract rather than silently overwriting. JPA optimistic locking is still required to guard race conditions after the check.

### Exercise 15. Retry

A transaction hits `OptimisticLockException`.

**Question:** Should you call `em.flush()` again inside the same transaction to continue?

**Answer:** No. Normally roll back, open a new transaction/context, reload fresh state, and re-evaluate invariants.

### Exercise 16. `FORCE_INCREMENT` on every GET

**Question:** What benefit is there if every page view increments the version?

**Answer:** Usually no commensurate concurrency benefit; it creates writes, cache churn, and conflicts with editors.

### Exercise 17. Two-transaction test

A test uses a single `EntityManager` and calls two methods sequentially.

**Question:** Is that sufficient to prove optimistic conflict?

**Answer:** No. You need two independent transactions/contexts with proper interleaving to observe a real conflict.

### Exercise 18. Exception at commit

`em.lock` succeeds, then `tx.commit` throws `OptimisticLockException` or a wrapper.

**Question:** Should you report the operation as succeeded because `lock` returned?

**Answer:** No. Commit failure means the transaction did not succeed.

### Exercise 19. Child version and parent version

`OrderLine` has its own `@Version`, while Order root does not increment when Line changes.

**Question:** Does a root optimistic check automatically detect Line edits?

**Answer:** Not by default. Choose the right version boundary, such as force-incrementing the root on child operations.

### Exercise 20. Aggregate depending on two roots

A business decision depends on both Order and Inventory.

**Question:** Is force-incrementing Order enough to protect Inventory from concurrent changes?

**Answer:** No. Protect Inventory invariants with an appropriate version/lock/constraint/transaction strategy.

## 38. Pre-use checklist for optimistic modes

1. Does the entity have a properly mapped `@Version`?
2. Is the goal **verifying version** or **forcing a version increment**?
3. If the entity will be dirtied and updated normally, is an explicit lock needed?
4. If only reading to decide on another record, is `OPTIMISTIC` needed?
5. If child changes must advance aggregate root revision, is `FORCE_INCREMENT` applied?
6. Do all child write paths and native/bulk SQL follow the version contract?
7. Is the entity passed to `em.lock` managed?
8. Does a transaction span the entire use case?
9. Does Spring `@Transactional` actually execute through the proxy interceptor?
10. Was `FORCE_INCREMENT` accidentally placed inside a `readOnly` transaction?
11. Does code handle exceptions from both flush and commit?
12. After conflicts, does code roll back and open a fresh context on retry?
13. Do retries re-evaluate business invariants instead of overwriting with stale state?
14. Do external side effects have idempotency/outbox/after-commit handling?
15. Are lock modes avoided on semantically incompatible DTO/scalar queries?
16. Is it understood that the Java version may not increment immediately after `lock()`?
17. Are `@Version` fields kept separate from audit timestamps/history?
18. Are optimistic locks clearly distinguished from pessimistic DB locks?
19. Do other entities like Inventory/Payment need protection too?
20. Are extra transaction isolation/constraints in place for cross-row invariants?
21. Are there two-transaction integration tests?
22. Are force increments verified post-commit via a fresh context?
23. Are child write paths via jobs/native SQL tested?
24. Are conflict rates and write overhead measured when force-incrementing?
25. Is provider/database behavior verified on the real stack?

## 39. Summary

~~~text
                  VERSIONED ENTITY
                       (@Version)
                           |
                           v
               Purpose of transaction?
                   /                \
      Only verify state        Must advance revision
      did not change           even if root not dirty
               |                      |
               v                      v
        OPTIMISTIC          OPTIMISTIC_FORCE_INCREMENT
               |                      |
               v                      v
        Version check          Version check + increment
               |                      |
               +-----------+----------+
                           |
                           v
                      Flush / commit
                           |
                 +---------+---------+
                 |                   |
               Match             Conflict
                 |                   |
                 v                   v
              Commit           Optimistic lock
              succeeds         exception / rollback
                                     |
                                     v
                              New transaction:
                              reload + re-evaluate
                              or return conflict
~~~

Core points:

1. **`@Version` is the foundation of optimistic locking** for versioned JPA entities.
2. **`OPTIMISTIC` requests version verification**, useful even when an entity is only read to make a decision inside the transaction.
3. **`OPTIMISTIC_FORCE_INCREMENT` requests verifying and incrementing the version**, even when the entity's scalar fields are not dirty.
4. **Do not apply `FORCE_INCREMENT` to every SELECT**, as it turns reads into write/revision operations and induces conflicts.
5. **Managed entities updated normally already get `@Version` handling**, so explicit `OPTIMISTIC` is not always necessary.
6. **Forcing a root version increment is useful when `OrderLine` edits must reflect in `Order` revisions**, provided all write paths obey the same convention.
7. **`EntityManager.find`, `lock`, `refresh`, and `Query.setLockMode` are key APIs to know**, along with their transaction/managed-state requirements.
8. **Version check/increment timing can be deferred by the provider**; never assume a successful `lock` means a successful commit or an immediate in-memory version change.
9. **`OptimisticLockException` can occur at flush or commit**; failed transactions must roll back without continuing from stale state.
10. **Retries must start a new transaction, reload state, and re-evaluate invariants**; never blindly retry external side effects.
11. **Bulk JPQL and native SQL do not automatically apply per-entity version semantics**, requiring a dedicated concurrency strategy where used.
12. **Optimistic locking is not equivalent to `SERIALIZABLE` transactions**, nor does it automatically guard Inventory/Payment/rows outside the tracked version.
13. **Spring Data `@Lock` declares modes on repositories**, yet does not replace service transaction boundaries.
14. **Test with two independent `EntityManager`s/transactions on a real database** to verify version conflicts and force increments.
15. **Choose modes by business intent, measuring conflict rates and write overhead** rather than applying one mode globally.

Using `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT` properly lets applications define clear read–write boundaries: **`OPTIMISTIC`** to safeguard decisions based on an observed entity version, and **`OPTIMISTIC_FORCE_INCREMENT`** to deliberately mark a new revision on an entity or aggregate root even when the root itself is not directly mutated. Ultimate effectiveness comes from combining lock modes with `@Version`, transactions, domain invariants, other write paths, and a verified conflict-handling strategy.
