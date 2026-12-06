# Enabling/Disabling Filters and Limitations When the Persistence Context Already Holds Entities in Hibernate ORM

## 1. The Filter Is Enabled, So Why Is the Deleted Order Still Visible?

Suppose a sales system uses Hibernate ORM. The `purchase_orders` table has a `deleted_at` column; a row with `deleted_at IS NOT NULL` is considered soft-deleted. The application wants:

- Regular users to see only non-deleted orders.
- Administrators to have permission to view deleted orders as well.
- Every query in a business operation to be scoped by `tenant_id`.

Hibernate supports **dynamic filters** using `@FilterDef`, `@Filter`, and `Session.enableFilter()`. A naive implementation enables the filter when querying lists and disables it when admin mode is needed.

Now imagine the following sequence of operations in the **same persistence context**:

~~~java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 101L);

Session session = entityManager.unwrap(Session.class);
session.enableFilter("visibleOrders")
    .setParameter("tenantId", 7L);

PurchaseOrder again = entityManager.find(
    PurchaseOrder.class, 101L);
~~~

If `order` is already managed, the second `find()` call can return **the exact same instance already sitting in the first-level cache**, regardless of the filter just enabled. No new SQL runs for the filter to intercept.

Another scenario:

~~~java
List<OrderItem> items = order.getItems();
items.size(); // Collection has already been initialized.

session.enableFilter("activeItems");

items.size(); // Still the previously initialized collection.
~~~

The newly enabled filter is not automatically reapplied to elements already inside the collection.

**This is the central theme of this lesson:** a Hibernate Filter affects the **SQL/load plan when the ORM decides to fetch data**; it is not a mechanism that immediately transforms the entire object graph already living in an `EntityManager` or `Session`.

### Learning Objectives

After this lesson, you will be able to:

1. Declare and use Hibernate `@FilterDef`, `@Filter`, `enableFilter()`, and `disableFilter()`.
2. Distinguish dynamic filter conditions from fixed soft-delete restrictions.
3. Understand that filters are **Session-scoped**, whereas managed entities are **persistence-context-scoped**.
4. Explain why entities and collections loaded before enabling a filter are not automatically refiltered.
5. Recognize the limitations of load-by-key, `find()`, `getReference()`, and to-one associations.
6. Design filter enable/disable boundaries inside Spring `@Transactional` services without leaking filters across business operations.
7. Avoid relying on Hibernate Filter as the sole security layer in a multi-tenant system.
8. Identify that native SQL, bulk DML, caches, and external writers do not automatically obey every filter.
9. Write integration tests verifying both already-managed and unloaded data.
10. Choose the right mechanism among filters, `@SQLRestriction`, `@SoftDelete`, repository conditions, and row-level security.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, and PostgreSQL. Hibernate Filter is a **Hibernate-specific** API, not a portable feature across all Jakarta Persistence providers. Several options, especially around load-by-key and soft delete, vary by Hibernate version; verify them against your actual runtime version.

## 2. Distinguishing the Layers Responsible for Filtering Data

Before writing annotations, identify which layer controls the dataset.

| Mechanism | Scope | Dynamically changeable? | Automatically evicts managed instances from L1? |
|---|---|---|---|
| `WHERE` in HQL/JPQL | One specific query | Yes, via parameters/query builder | No |
| Hibernate `@Filter` | Applicable load/query operations in a Session with filter enabled | Yes | No |
| `@SQLRestriction` | Static mapping restriction applied by Hibernate on supported load paths | Cannot toggle via Session | No |
| Hibernate `@SoftDelete` | Mapping-level soft-delete semantics in supported versions | Not an arbitrary toggle switch | No |
| Persistence context/L1 cache | One EntityManager/Session | Managed instances remain until detach/clear/close | Holds the instances |
| Second-level cache | SessionFactory/provider/cache region | Depends on cache configuration | Does not alter existing L1 |
| PostgreSQL row-level security | Database session/role/policy | Per database policy/context | Does not recheck on L1 hits |
| Application authorization | Service/API/business boundary | Per principal, tenant, permissions | Must be checked independently |

A filter does not become an effective security condition on every Java read path. If an entity is already in the context, many operations simply consult the identity map. If the application runs native SQL, a Hibernate filter does not automatically rewrite that SQL. If data comes from a separate application cache, the ORM filter does not control reads from that cache either.

### 2.1. ID Lookup Flow

~~~mermaid
flowchart TD
    A[entityManager.find ID] --> B{Is entity already managed in L1?}
    B -->|Yes| C[Return managed instance]
    B -->|No| D[ORM decides how to load]
    D --> E{Does load path apply enabled filter?}
    E -->|Yes| F[SQL with filter predicate]
    E -->|No| G[SQL without that predicate]
    F --> H[Hydrate or return null based on result]
    G --> H
~~~

The branch from L1 to a managed object **does not go through SQL**. Thus `enableFilter()` cannot be guaranteed to make an already-managed object "disappear".

### 2.2. List Query Flow

An HQL query:

~~~hql
select o
from PurchaseOrder o
order by o.createdAt desc
~~~

when the corresponding filter is enabled, allows Hibernate to add the tenant/soft-delete predicate to the generated SQL. However, if a returned row corresponds to an entity with the same key already managed in the context, Hibernate typically reuses the managed instance instead of creating a new object and overwriting all state.

**Filtering keys from the database** and **the state of already-managed objects** are two separate concerns.

## 3. Data Model for the Examples

Suppose the PostgreSQL schema is:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_number VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uk_order_number_per_tenant
        UNIQUE (tenant_id, order_number)
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES purchase_orders(id),
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_order_items_quantity
        CHECK (quantity > 0)
);

CREATE INDEX idx_orders_tenant_active_created
ON purchase_orders(tenant_id, created_at DESC, id DESC)
WHERE deleted_at IS NULL;

CREATE INDEX idx_items_order_active
ON order_items(order_id)
WHERE deleted_at IS NULL;
~~~

An illustrative dataset:

| Order ID | Tenant | Deletion status | Meaning |
|---:|---:|---|---|
| 101 | 7 | `NULL` | Active order of tenant 7 |
| 102 | 7 | `2026-01-10...` | Soft-deleted order of tenant 7 |
| 103 | 8 | `NULL` | Active order of tenant 8 |
| 104 | 8 | `2026-02-01...` | Soft-deleted order of tenant 8 |

When the "tenant 7 and not deleted" filter is enabled, a compatible list query should only receive ID 101. When that filter is disabled, the result depends on other HQL conditions and application permissions; **disabling a filter does not equal automatic authorization to read all tenants**.

### 3.1. Minimal Entities

~~~java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    @Version
    private long version;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public Instant getDeletedAt() { return deletedAt; }
    public List<OrderItem> getItems() { return items; }
}
~~~

~~~java
@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "deleted_at")
    private Instant deletedAt;

    protected OrderItem() {}
}
~~~

Actual public classes should reside in separate source files with appropriate constructors/domain methods. The code does not enable any filter yet; the following sections add Hibernate metadata intentionally.

## 4. Declaring a Dynamic Filter with `@FilterDef` and `@Filter`

Hibernate supports defining filter names and parameters:

~~~java
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;

@Entity
@Table(name = "purchase_orders")
@FilterDef(
    name = "visibleOrders",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    )
)
@Filter(
    name = "visibleOrders",
    condition = "tenant_id = :tenantId and deleted_at is null"
)
public class PurchaseOrder {
    @Id
    private Long id;
    // Other persistent fields.
}
~~~

This is an abbreviated version illustrating **annotations added to the existing `PurchaseOrder` entity**, not a requirement to create two identically named entities in the project.

### 4.1. Role of `@FilterDef`

`@FilterDef` declares:

- **name**: the filter name, e.g., `visibleOrders`.
- **parameters**: typed parameters, here `tenantId` as `Long`.
- Additional options/default conditions/auto-enable settings depending on the Hibernate version.

Filter definitions reside in the persistence unit/SessionFactory metadata. Defining one does not automatically keep the filter enabled in every Session.

### 4.2. Role of `@Filter`

`@Filter` attaches a SQL condition to an entity or association. The condition `tenant_id = :tenantId and deleted_at is null` uses **physical database column names**, not the Java properties `tenantId` or `deletedAt`.

When Hibernate builds SQL for a load path supporting filters and that filter is enabled, it can append the corresponding condition to the SQL:

~~~sql
SELECT o.*
FROM purchase_orders o
WHERE o.tenant_id = ?
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC;
~~~

Actual SQL may use aliases, joins, and different syntax; this illustrates the semantics.

### 4.3. Defining a Filter Does Not Mean Enabling It

By default, normal dynamic filters must be enabled on the `Session`. Writing only:

~~~java
@Filter(name = "visibleOrders", condition = "...")
~~~

is not enough to guarantee every query automatically applies it. Some Hibernate versions offer auto-enabled options, but you must explicitly configure them and their parameter resolution mechanism; never assume the application automatically infers the tenant ID from Spring Security.

### 4.4. Avoid Mixing Two Purposes If They Must Be Toggled Separately

If one filter checks both tenant and soft delete:

~~~sql
tenant_id = :tenantId AND deleted_at IS NULL
~~~

then disabling it to view deleted orders **also disables the tenant condition**. That is a major risk. A better design is usually:

- Tenant constraints must never be casually bypassed.
- Soft-delete conditions can be enabled/disabled by permission and use case.

The next section shows separating this into two clearly named filters.

## 5. Separating the Tenant Filter and Soft-Delete Filter

Illustrative metadata:

~~~java
@Entity
@Table(name = "purchase_orders")
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    )
)
@FilterDef(name = "activeOrders")
@Filter(
    name = "tenantScope",
    condition = "tenant_id = :tenantId"
)
@Filter(
    name = "activeOrders",
    condition = "deleted_at is null"
)
public class PurchaseOrder {
    @Id
    private Long id;
    // Other mapped fields.
}
~~~

`@FilterDef` annotations are repeatable in supported versions; if a project/version requires a container annotation, use the corresponding metadata form. The main point remains: **tenantScope** and **activeOrders** are two independently manageable conditions.

When both are enabled in a Session, the conditions apply together (effectively the intersection of both sets):

~~~sql
WHERE tenant_id = ?
  AND deleted_at IS NULL
~~~

When only `activeOrders` is disabled while keeping `tenantScope`, an applicable query can return both active and deleted orders for the current tenant.

### 5.1. Mode Matrix

| tenantScope | activeOrders | Expected result on applicable queries | Permission needed? |
|---|---|---|---|
| Enabled tenant 7 | Enabled | Only active orders of tenant 7 | Normal read permission |
| Enabled tenant 7 | Disabled | Including deleted orders of tenant 7 | View-deleted permission |
| Enabled tenant 8 | Enabled | Only active orders of tenant 8 | Tenant 8 permission |
| Disabled | Enabled | Active orders across tenants | Only for controlled special workflows |
| Disabled | Disabled | All orders the query can see | **Never allow solely because filters were disabled** |

In a multi-tenant application, the fact that a Session can disable `tenantScope` is a technical capability, **not an authorization policy**. Authorization must live in a trusted layer or DB policy.

### 5.2. Filters Do Not Automatically Propagate to All Associations

Having `@Filter` on `PurchaseOrder` does not necessarily make independent queries on `OrderItem` inherit the same tenant restriction. For child entities, direct queries or association-specific loads must be designed explicitly.

For example, `OrderItemRepository.findAll()` can generate SQL against `order_items` without going through an Order query. Therefore, a filter on the parent **does not replace** filters/query policies on child entities that need protection.

## 6. Enabling, Parameterizing, and Disabling Filters via Session

Hibernate-specific API:

~~~java
import org.hibernate.Filter;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

Filter tenantFilter = session.enableFilter("tenantScope");
tenantFilter.setParameter("tenantId", trustedTenantId);

session.enableFilter("activeOrders");

// Execute queries affected by the filters.

session.disableFilter("activeOrders");
session.disableFilter("tenantScope");
~~~

### 6.1. Session, Not SessionFactory

`SessionFactory` is shared across requests. `Session` is a persistence context dedicated to a unit of work. **Enabled filter state belongs to the Session**, not a global flag toggled across all requests.

This works well for per-tenant/request scoping, but also means you must manage scope carefully: the same Session can serve multiple operations under Spring/OSIV lifecycles, and filter state can outlive a single method if left enabled.

### 6.2. Always Set Parameters Before Running Queries

~~~java
Filter f = session.enableFilter("tenantScope");
f.setParameter("tenantId", trustedTenantId);
~~~

Do not run a query before supplying required parameters expecting Hibernate to infer the tenant. If a filter is missing a parameter, the provider may fail when executing the query.

`trustedTenantId` must come from a verified security context; never take a raw `?tenantId=...` query parameter and let the client pick any tenant.

### 6.3. Parameter Binding Instead of SQL String Concatenation

Prefer:

~~~java
session.enableFilter("tenantScope")
    .setParameter("tenantId", trustedTenantId);
~~~

Avoid building condition strings from user input:

~~~java
String condition = "tenant_id = " + rawClientTenantId;
// Never use client-controlled strings as SQL conditions.
~~~

`@Filter`'s condition is static developer-defined metadata; dynamic values are bound via the Filter API. For parameter lists, Hibernate offers `setParameterList()` in supported use cases/versions, though you must still validate list size, types, and handle empty lists whose semantics can be subtle.

### 6.4. `disableFilter` Affects Subsequent Loads

~~~java
session.disableFilter("activeOrders");
~~~

This call does not automatically:

- Remove already-managed entities.
- Reload an already-initialized collection.
- Refresh properties on existing entities.
- Commit the transaction.
- Restore an older data snapshot.

It changes **the filter configuration for subsequent applicable load/query operations** in that Session.

## 7. Filter Scope in Spring `@Transactional`

In a Spring Data JPA application, the EntityManager is typically bound by Spring to the current transaction. A dedicated service can be used:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class VisibleOrderReader {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public List<PurchaseOrder> findCurrentOrders(Long trustedTenantId) {
        Session session = entityManager.unwrap(Session.class);

        session.enableFilter("tenantScope")
            .setParameter("tenantId", trustedTenantId);
        session.enableFilter("activeOrders");

        try {
            return entityManager.createQuery("""
                select o
                from PurchaseOrder o
                order by o.createdAt desc, o.id desc
                """, PurchaseOrder.class)
                .getResultList();
        } finally {
            session.disableFilter("activeOrders");
            session.disableFilter("tenantScope");
        }
    }
}
~~~

The code above illustrates the enable → query → disable lifecycle. In a real project, **do not return entities with lazy associations directly to a web serializer**; map to DTOs inside the transaction before disabling filters/closing the context and control which associations get loaded.

### 7.1. `try/finally` Matters

If a query throws an exception and code fails to disable the filter, a Session that remains alive could carry the previous operation's filter:

~~~text
Call 1: enable tenant 7
  -> query fails
  -> forgot disableFilter
Call 2: another operation reuses same Session
  -> tenant 7 still active, producing wrong or missing results
~~~

`try/finally` restores state even when a query fails. However, once a transaction has failed, you should not try to keep using the EntityManager as if nothing happened; let the transaction boundary roll back properly.

### 7.2. Do Not Disable Filters Too Early While Lazy Access Remains

Wrong timing:

~~~java
List<PurchaseOrder> orders;
session.enableFilter("activeOrders");
try {
    orders = queryOrders();
} finally {
    session.disableFilter("activeOrders");
}

for (PurchaseOrder o : orders) {
    o.getItems().size(); // Lazy load after the filter was disabled.
}
~~~

If `items` has its own filter to preserve and is not yet initialized, lazy loading occurring **after `disableFilter`** can fetch excluded data.

Perform all needed loading and DTO mapping **within the scope where filters are enabled**:

~~~java
session.enableFilter("activeItems");
try {
    List<PurchaseOrder> orders = loadOrders();
    return orders.stream()
        .map(o -> new OrderRow(
            o.getId(),
            o.getItems().stream()
                .map(OrderItem::getSku)
                .toList()
        ))
        .toList();
} finally {
    session.disableFilter("activeItems");
}
~~~

This snippet can still produce N+1 queries without a fetch plan; production code should optimize queries/batching. The key point is that **lazy association initialization must happen inside the filter scope** if you want the filter to apply to that association's load query.

### 7.3. Do Not Toggle Filters in a Controller Hoping Services Share the Same Session

A controller can call multiple services with different transaction propagations. Enabling a filter in a controller does not guarantee it touches the same Hibernate Session used by queries in the service, especially if no outer transaction has started or if `REQUIRES_NEW` is used.

Configure filters inside the transaction-boundary/service **where queries actually execute**, and test that the right Session is targeted. If a policy must apply across all repository queries, design a controlled shared scoping mechanism rather than relying on controller call order.

## 8. First-Level Cache: The Most Important Point in This Lesson

Hibernate's persistence context has an **identity map**. When an entity with the same entity type and identifier is already managed, Hibernate usually returns the exact same Java object on subsequent accesses within the same context.

Example:

~~~java
PurchaseOrder first = entityManager.find(
    PurchaseOrder.class, 102L);

// Suppose first was loaded while activeOrders was off,
// and order #102 has deleted_at != NULL.

Session session = entityManager.unwrap(Session.class);
session.enableFilter("activeOrders");

PurchaseOrder second = entityManager.find(
    PurchaseOrder.class, 102L);

assert first == second; // Same managed instance if first is still in context.
~~~

Because the object is already managed, there may be no new SELECT. The filter never gets a chance to exclude it from the identity map.

### 8.1. Filters Do Not Modify the Set of Already-Managed Entities

Some people think:

~~~text
Session enables activeOrders
  -> Hibernate scans all managed entities
  -> Evicts any entity with deleted_at != NULL
~~~

**Hibernate does not perform this step as a consequence of `enableFilter`.**

L1 is an identity/dirty-checking mechanism; filters are applied when generating queries or loading associations via supported paths. Automatically detaching every object failing a filter would break pending state changes, cascades, and existing Java references, so filters cannot be treated as "re-scrubbing the persistence context".

### 8.2. Queries Returning Already-Managed IDs Still Reuse Managed Instances

Suppose:

1. The Session already loaded Order 101.
2. Another transaction updates some columns of Order 101.
3. The current Session runs a filtered query whose SQL returns ID 101.
4. Hibernate can return the managed Order 101 instance with its older state.

Thus, a filter determines **which SQL rows match**, not that every field of an already-managed entity is always fresh from the DB.

### 8.3. HQL Queries Differ from Lookup by ID

An HQL query:

~~~hql
select o
from PurchaseOrder o
where o.id = :id
~~~

by shape can emit a SELECT applying enabled `@Filter` predicates. By contrast:

~~~java
entityManager.find(PurchaseOrder.class, id);
~~~

has its own load-by-key and first-level cache path. **Never assume both APIs always share identical filter behavior.** This is critical for tenant scoping and soft-delete requirements.

## 9. Timeline Example: Enabling a Filter After Loading an Entity

Suppose Order 102 was soft-deleted:

~~~sql
UPDATE purchase_orders
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 102;
~~~

Test transaction/persistence context timeline:

~~~text
T0  New Session S, activeOrders disabled
T1  S.find(Order, 102) -> Order 102 becomes managed
T2  S.enableFilter("activeOrders")
T3  S.find(Order, 102) -> can still return Order 102 from L1
T4  S runs HQL list with filter -> SQL includes deleted_at IS NULL
T5  HQL list excludes Order 102 if DB state is deleted
T6  S still holds managed Order 102 in L1
~~~

Both observations T3 and T5 can happen **within the same Session**:

- `find(102)` returns the already-managed entity.
- The filtered list query omits the deleted row.

This does not mean Hibernate is contradicting its own SQL; it reflects two access paths with different semantics.

### 9.1. When a Filter Is Disabled After a Query

~~~text
T0  Session S enables activeOrders
T1  List query returns Orders 101, 103
T2  S disables activeOrders
T3  Unfiltered list query can now include Order 102
T4  Orders already managed from T1 remain managed
~~~

Disabling a filter widens the results of subsequent applicable queries; **it does not recreate new entities for keys already in L1**.

### 9.2. Do Not Use the Same Session to Measure the Safety of Two Modes

If a test reads in admin mode, then enables a user filter and checks `em.find()`, L1 can easily mask reality. Filter tests must cover both **fresh contexts** and **contexts already holding entities**, rather than comparing one list inside a single transaction.

## 10. Already-Initialized Collections Are Not Refiltered

To-many relationships are even easier to misunderstand than root entities.

~~~java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 101L);

List<OrderItem> items = order.getItems();
items.size(); // Hibernate initializes the collection.

session.enableFilter("activeItems");

int after = items.size();
~~~

If `items` was initialized while the filter was off, `after` remains the element count inside that collection object. Hibernate does not re-execute a SELECT to strip soft-deleted OrderItems.

### 10.1. `@Filter` on a Collection

Illustrative mapping:

~~~java
@OneToMany(
    mappedBy = "order",
    fetch = FetchType.LAZY
)
@Filter(
    name = "activeItems",
    condition = "deleted_at is null"
)
private List<OrderItem> items = new ArrayList<>();
~~~

`@FilterDef(name="activeItems")` must be registered in the persistence unit. When `activeItems` is enabled **before the first applicable collection initialization**, Hibernate can append `deleted_at IS NULL` to the collection load SQL.

If the collection was already initialized earlier, enabling the filter does not alter existing elements.

### 10.2. Diagram of Both Cases

~~~mermaid
flowchart TD
    A[Order with lazy items] --> B{Items already initialized?}
    B -->|No| C[Enable activeItems]
    C --> D[Access items]
    D --> E[Collection load SQL includes applicable filter]
    B -->|Yes| F[Enable activeItems]
    F --> G[Read existing collection]
    G --> H[No SQL reload; old data remains intact]
~~~

### 10.3. Disabling a Filter Does Not Reload Hidden Elements

Reverse scenario:

~~~java
session.enableFilter("activeItems");
order.getItems().size(); // Loads only active items.

session.disableFilter("activeItems");
order.getItems().size(); // Still the initialized collection.
~~~

The collection does not automatically expand to include soft-deleted items. An admin UI reading the same managed Order expecting all items after disabling the filter may receive an incomplete list.

### 10.4. Why You Should Not Manually Mutate an Initialized Collection to "Apply a Filter"

~~~java
order.getItems().removeIf(
    item -> item.getDeletedAt() != null);
~~~

If the association has `orphanRemoval=true` or cascades, removing items from a managed collection can be interpreted by Hibernate as a relationship mutation requiring DELETE/UPDATE. **Filtering elements for display is not an aggregate mutation.**

Create a separate DTO/list with a Java predicate if you only need a filtered view:

~~~java
List<OrderItem> visible = order.getItems().stream()
    .filter(item -> item.getDeletedAt() == null)
    .toList();
~~~

Keep in mind: filtering in Java neither reduces rows fetched from the DB nor replaces security data boundaries; it only builds an in-memory view over already-authorized data.

## 11. Direct Key Access and `@Filter` Limitations

This is the biggest trap if using Filters as a security condition.

~~~java
entityManager.find(PurchaseOrder.class, 102L);
session.byId(PurchaseOrder.class).load(102L);
entityManager.getReference(PurchaseOrder.class, 102L);
~~~

These APIs load or reference by identifier key. In many Hibernate versions, normal filters **are not automatically applied to load-by-key** the same way as HQL queries. Some versions offer an option like `applyToLoadByKey` on `@FilterDef`, but its capabilities and association consequences must be verified on your specific version.

### 11.1. Load-by-Key Also Involves the First-Level Cache

Even when the provider supports applying filters during SQL load-by-key, an object already managed in L1 can still be returned without issuing SQL. Thus enabling `applyToLoadByKey` **does not solve the problem of objects already present in the persistence context**.

### 11.2. `getReference` May Not Query Immediately

`getReference()` may return a proxy/reference and defer querying until a property is accessed, depending on provider/mapping. Filter state when creating the reference is not necessarily the filter state when the proxy initializes.

Do not write business rules like:

~~~java
session.enableFilter("tenantScope")
    .setParameter("tenantId", tenantId);
PurchaseOrder order = em.getReference(
    PurchaseOrder.class, orderId);
session.disableFilter("tenantScope");
return order; // May lazy-load at a later point.
~~~

If permissions must be verified, use an explicit query with a tenant predicate and map to a DTO inside the transaction, or use an independent authorization mechanism.

### 11.3. To-One Associations Also Commonly Load by Key

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

When code accesses `order.getCustomer()`, Hibernate can load Customer by FK/ID rather than necessarily through a root query carrying the same filter as PurchaseOrder. If Customer's filter forbids reading that object, the provider faces an association referencing a row not permitted to be seen.

Load-by-key filtering options may raise `EntityFilterException` or similar behavior on to-one references depending on Hibernate version; do not assume they safely turn the association into `null`.

### 11.4. Filters Cannot Make a Valid FK "Non-Existent" on Every Path

The database still has the FK `purchase_orders.customer_id` pointing to Customer. A filter is a read row-selection rule; it does not alter referential integrity. If UI logic encounters hidden/soft-deleted customers, decide explicitly:

- Are orders allowed to reference soft-deleted customers?
- Should snapshot info be displayed instead of loading Customer?
- Should the service return `null`/placeholder if the user lacks access?
- Which to-one associations are mandatory in the domain model?

Do not expect a single `@Filter` to solve every relationship semantic.

## 12. Do `clear()`, `detach()`, and `refresh()` Help Apply a New Filter?

When data must be re-read under a different filter, relevant JPA/Hibernate APIs include:

| API | Primary effect | Caveat |
|---|---|---|
| `entityManager.clear()` | Detaches all entities in context | Can lose unflushed pending changes |
| `entityManager.detach(entity)` | Detaches one entity | Callers may still hold Java references to associations/collections |
| `entityManager.refresh(entity)` | Reloads managed entity state from persistence store | Not a mechanism to switch security scope for an entire graph |
| `entityManager.close()` | Closes persistence context | Only call directly if you own EM lifecycle |
| Creating a new EntityManager/Session | Provides a fresh persistence context | Best fit when switching visibility scope cleanly |

### 12.1. `clear` Is Not a "Refresh Filters" Button

~~~java
entityManager.clear();
session.enableFilter("activeOrders");
~~~

`clear()` prevents subsequent loads from reusing old managed instances, but it **does not guarantee all load paths apply filters**, does not grant authorization, and does not fix direct find-by-key behavior on versions where filters do not apply to that load path.

Moreover, any unflushed changes prior to `clear()` will not be synchronized because those entities are now detached.

### 12.2. `refresh` Is Not a General Solution

Calling:

~~~java
entityManager.refresh(order);
~~~

may cause the ORM to reload field values, but does not convert an already-initialized collection into "a different collection under the new filter" with guaranteed semantics across all versions. It can also overwrite unflushed in-memory modifications.

Do not use `refresh` for access control checks; validation/authorization must occur via service or database policies.

### 12.3. Simplest Way to Switch Visibility Modes

For operations that **change data visibility mode**, use a **new persistence context**, enable the appropriate filters before the first query, map to DTOs, and close the transaction/context.

This is especially important when:

- Switching from user mode to admin mode.
- Switching tenant ID.
- Switching from "active only" to "include deleted".
- Re-accessing entities/collections already loaded under an older scope.

A new transaction does not always mean a brand-new EntityManager if OSIV/custom context configuration keeps the EntityManager alive across the request; verify the actual lifecycle.

## 13. The Persistence Context Can Live Longer Than You Think

In Spring, the persistence context is usually bound to a transaction. However, several configurations extend its lifetime beyond a single service method:

- Open EntityManager/Session in View (OSIV).
- Extended persistence contexts in stateful workflows.
- Manually managed Sessions.
- Batch jobs reusing one Session across multiple steps.
- Non-default transaction propagation/EntityManager binding.

### 13.1. Open Session in View and Scope Leakage

When OSIV keeps the EntityManager open for the entire HTTP request:

~~~text
HTTP request
  -> Controller
      -> Service A enables activeOrders, queries
      -> Service A forgets to disable filter
      -> Service B reads Orders in same request
      -> JSON serializer accesses lazy items
  -> EntityManager closes at end of request
~~~

Service B or the serializer can inherit leftover filter state. Conversely, if Service A disables the filter before the serializer lazy-loads, a collection may be loaded **without the filter**.

Therefore, avoid returning entities directly across the JSON boundary; map complete DTOs inside a transaction/service with clearly managed filter scope. Consider disabling OSIV where the architecture permits.

### 13.2. Extended Persistence Context

In an application keeping an EM across multiple user workflow steps, entities loaded before a filter was enabled may already be managed. Toggling filters between steps does not evict retained objects. When visibility modes must change, design explicit context boundaries rather than just flipping a flag.

### 13.3. A Session Is Not Safe to Share Across Threads

Never keep one shared Hibernate Session across HTTP requests or parallel tasks and toggle filters via ThreadLocal/tenant:

~~~text
Thread A enables tenant 7
Thread B enables tenant 8 on the same Session
Thread A queries...
~~~

A normal Hibernate Session/EntityManager is not thread-safe. Because filter state lives on the Session, this sharing pattern breaks both isolation and concurrency.

### 13.4. Async Tasks Do Not Automatically Inherit the Session

`@Async`, background workers, or separate executor threads do not automatically inherit the request thread's transaction-bound EntityManager or filter state. Pass tenant/actor info as controlled data and create a dedicated transaction/Session for the worker.

## 14. Toggling Filters Mid-Transaction Can Create Inconsistencies

Within a single transaction:

~~~text
T0  activeOrders = enabled
T1  Load Order 101 and active items
T2  activeOrders = disabled
T3  Query fetches additional deleted Orders
T4  activeOrders = re-enabled
T5  Use references loaded at T3
~~~

At T5, entities managed during T3 remain valid Java objects and can still be read by the service. Re-enabling the filter does not revoke those references.

### 14.1. Visibility Is Not an Entity Attribute

Entities do not carry a tag saying "loaded while filter was enabled" that Hibernate checks to block access once filters change. Visibility is a query rule, whereas a managed entity is an object in context.

### 14.2. Do Not Switch Modes via Filters Inside One Long Request

If one workflow must read both admin and user data sequentially, consider:

1. Separate services with explicit authorization.
2. DTOs built within each transaction/scope.
3. Independent persistence contexts when visibility sets differ.
4. Never passing a managed entity from an admin context into a user context as "already safe" data.

### 14.3. Clear Service Boundaries Beat Mid-Flight Filter Toggling

For instance, a privileged `findDeletedForAdmin()` method should use an explicit query:

~~~hql
select o
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.deletedAt is not null
order by o.id
~~~

and a dedicated DTO. When toggling filters creates too many state transitions, a query with an explicit `WHERE` clause is easier to control and test.

## 15. Never Treat Hibernate Filter as the Sole Tenant Security Layer

Filters are helpful for avoiding repeated predicates, but they have bypass paths and limits:

- A Session may fail to enable the filter if a service forgets.
- Some load-by-key APIs may skip filters depending on version.
- Already-managed entities can still be returned from L1.
- Native SQL does not get filters injected automatically.
- Bulk writes have different semantics from entity queries.
- DTOs from JDBC/jOOQ/reports do not pass through Hibernate entity filters.
- Application caches or event payloads are outside ORM filters.
- Admin code could disable a filter and hand objects to regular code.

**Tenant authorization must be enforced as an independent security rule.** If you must guarantee cross-tenant reads never occur at the database, design appropriate repository predicates, schema isolation, or database row-level security (RLS), paired with service-layer authorization checks.

### 15.1. Limits of Relying Only on `@Filter` for Multi-Tenancy

~~~java
session.enableFilter("tenantScope")
    .setParameter("tenantId", tenantId);
~~~

is opt-in mutable state. If a method forgets to enable it or invokes native SQL, the condition may not hold.

If the application separates tenants using Hibernate's dedicated multi-tenancy support (Session tenant identifier and connection/schema resolution), use that mechanism directly rather than simulating everything with an arbitrary filter. Even then, multi-tenancy must be configured and tested across every access path.

### 15.2. Enforcing Permissions at the Service Layer

~~~java
@Transactional(readOnly = true)
public OrderRow findForTenant(
        Long orderId,
        Long authenticatedTenantId) {

    PurchaseOrder order = em.createQuery("""
        select o
        from PurchaseOrder o
        where o.id = :orderId
          and o.tenantId = :tenantId
          and o.deletedAt is null
        """, PurchaseOrder.class)
        .setParameter("orderId", orderId)
        .setParameter("tenantId", authenticatedTenantId)
        .getResultStream()
        .findFirst()
        .orElseThrow(OrderNotFoundException::new);

    return OrderRow.from(order);
}
~~~

This query specifies the tenant predicate explicitly for **row selection from the DB**; however, an already-managed entity with the same ID can still be returned by the ORM with stale state. If permissions or soft-delete status change mid-transaction, appropriate transaction isolation/snapshots/business checks are still required. This query does not replace all authorization policies.

### 15.3. Database RLS

PostgreSQL RLS can restrict rows at the database layer when roles, policies, and session context are configured correctly. However, if Hibernate serves an entity from L1 or a provider cache without executing SQL, RLS **gets no chance to recheck that read**.

When combining RLS + ORM caching:

- Separate persistence contexts by tenant/principal scope.
- Never pass managed entities between scopes with different permissions.
- Set connection RLS role/context reliably and prevent leaks across connection pools.
- Consider limiting L2 caching for data governed by rapidly changing permission policies.
- Write integration tests covering real RLS and cached access paths.

## 16. Soft Delete: Dynamic Filter or Static Restriction?

A table with `deleted_at` has two groups of requirements:

1. **Default to viewing only active records** in most use cases.
2. **Some admin use cases view deleted records too** or only deleted records.

Choose a mapping where normal read paths are protected and admin read paths retain clear semantics.

### 16.1. `@Filter` for Toggleable Conditions

~~~java
@FilterDef(name = "activeOrders")
@Filter(
    name = "activeOrders",
    condition = "deleted_at is null"
)
@Entity
class PurchaseOrder {
    // ...
}
~~~

Pros:

- Can be enabled in user workflows and disabled in admin workflows.
- Can compose with `tenantScope`.
- Fits when Session scope is strictly controlled and query paths are tested.

Risks:

- Not enabled by default.
- Forgetting to enable or disabling in the wrong scope leaks deleted rows.
- Direct key loads and already-managed entities have the limitations noted above.
- Unsuitable as sole security enforcement.

### 16.2. `@SQLRestriction` for Static Conditions

In Hibernate 6 versions supporting `@SQLRestriction`:

~~~java
@Entity
@SQLRestriction("deleted_at is null")
public class PurchaseOrder {
    // ...
}
~~~

This annotation declares a static SQL restriction with no `Session.disableFilter()` toggle to bypass it at will. It fits better when **deleted orders should never be queried through this entity mapping** in normal workflows.

Limitations:

- Cannot be easily toggled off to build an admin view on the same entity mapping.
- Condition cannot accept dynamic tenant parameters like `@Filter`.
- Still requires understanding L1, native SQL, and bulk DML behavior.
- Admin access to deleted rows may require repository/native queries or a separate model/read path.

`@Where` appears widely in older docs and is deprecated in newer Hibernate 6 versions; do not copy legacy guides blindly across versions.

### 16.3. Hibernate's `@SoftDelete`

Hibernate 6.4+ provides `@SoftDelete` with official soft-deletion semantics, typically using an indicator column instead of hand-rolling every operation. Illustrative example:

~~~java
@Entity
@SoftDelete
public class CatalogItem {
    @Id
    private Long id;
}
~~~

Column naming, strategy/indicator, converter, and entity/collection applicability depend on the Hibernate version. Do not assume `@SoftDelete` automatically adapts to a `deleted_at TIMESTAMPTZ` schema without compatible configuration/conversion.

`@SoftDelete` is not simply a session filter you can switch off. If querying deleted records is required, design an appropriate query path instead of assuming `disableFilter` enables a deleted view for `@SoftDelete`.

### 16.4. `@SQLDelete` and the Legacy Pattern

In older systems, soft delete was implemented using:

~~~java
@SQLDelete(sql =
    "UPDATE purchase_orders SET deleted_at = CURRENT_TIMESTAMP WHERE id = ?")
~~~

paired with `@Where`/restrictions. Custom DELETE SQL depends on mapping, optimistic version, parameter ordering, and dialect. Never copy this snippet directly onto an entity with `@Version` without handling SQL placeholders/version checks properly.

`@SQLDelete` defines the deletion operation when the ORM invokes `remove`, **not** the post-deletion read filtering mechanism. You must define both the write path and read visibility.

### 16.5. Choosing Based on Business Contract

| Requirement | Direction to consider |
|---|---|
| Read only active; deleted excluded from normal entity views | `@SoftDelete` or static restriction if version-compatible |
| Toggle soft delete per transaction/use case | Dynamic `@Filter` with controlled scope |
| Admin needs deleted view in a separate read model | Authorized explicit SQL/DTO/repository |
| Tenant policy must hold across all SQL | App auth + query policy, DB isolation/RLS, not filter alone |
| Multiple external writers | DB constraints/triggers or shared policy, never a single callback/filter |

## 17. `@Filter` on To-Many Collections and Join Tables

Beyond entity filters, Hibernate can attach filters to collection mappings.

### 17.1. One-to-Many via Child Column

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Filter(
    name = "activeItems",
    condition = "deleted_at is null"
)
private List<OrderItem> items = new ArrayList<>();
~~~

The condition typically references a column on the target table matching the collection mapping. When the collection is loaded within filter scope, Hibernate can inject the predicate into the SQL.

### 17.2. Many-to-Many and `@FilterJoinTable`

Association:

~~~text
users
  <- user_roles(user_id, role_id, revoked_at) ->
roles
~~~

To filter on the **join table column** `revoked_at`, Hibernate provides `@FilterJoinTable` on the appropriate mapping:

~~~java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "user_roles",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "role_id")
)
@FilterJoinTable(
    name = "activeMembership",
    condition = "revoked_at is null"
)
private Set<Role> roles = new HashSet<>();
~~~

`@FilterDef(name = "activeMembership")` must be declared. `@Filter` on the target entity and `@FilterJoinTable` on the association table are not the same condition.

### 17.3. Do Not Inspect Only a Single Outcome

Tests must verify:

- Collection **uninitialized**, filter enabled before load.
- Collection initialized before filter.
- Filter disabled after initialization.
- Loading the same data in a fresh Session.
- Whether adding/removing memberships behaves properly on writes.

### 17.4. Watch Out for Bags, Fetch Joins, and Pagination

Filters only narrow matching child rows; they do not change the fact that to-many joins duplicate parent rows. `JOIN FETCH` on a collection combined with `Pageable` can still trigger in-memory pagination or Hibernate warnings. When paginating roots and fetching children, paginate IDs first and then fetch collections for those IDs, ensuring filters stay enabled across all needed loads.

## 18. Filtering a Collection Does Not Create a New Collection Model

`order.getItems()` under the `activeItems` filter may contain fewer elements than total rows in the DB. To Hibernate, however, it remains a persistent collection bound to that owner/entity mapping.

### 18.1. Do Not Mutate a Collection Simply to Hide Items in the UI

If a collection was initialized with a filter hiding some rows, and user code then adds/removes elements, the ORM must manage snapshots/dirty actions per collection mapping semantics. Especially with `orphanRemoval`, join tables, or ordered collections, **do not use a partially visible collection as the basis for replacing entire membership**.

When modifying a subset, load/check the full aggregate state or operate via child repositories with explicit predicates and clear transactions/locking.

### 18.2. Use DTOs for Filtered Views

A query:

~~~hql
select new com.example.app.dto.OrderItemRow(
    i.id, i.sku, i.quantity
)
from OrderItem i
where i.order.id = :orderId
  and i.deletedAt is null
order by i.id
~~~

can be cleaner when an API only needs the active items list without initializing a managed Order's collection.

DTO read models avoid confusing "an entity's collection" with "a filtered view", though tenant/authorization conditions are still required as needed.

### 18.3. Avoid Paginating an Initialized Filtered Collection

Do not load all items and run `.stream().skip(offset).limit(size)` if an Order can have hundreds of thousands of children. SQL filters reduce rows by condition, but child pagination needs a separate query with `ORDER BY`, `LIMIT`, and `OFFSET`/keyset.

## 19. Combining Multiple Filters: AND Semantics and Condition Differences

Suppose:

- `tenantScope`: `tenant_id = :tenantId`
- `activeOrders`: `deleted_at is null`
- `paidOrders`: `status = 'PAID'`

When all three are enabled on PurchaseOrder, semantically all predicates must hold together:

~~~sql
WHERE tenant_id = ?
  AND deleted_at IS NULL
  AND status = 'PAID'
~~~

### 19.1. Do Not Use `enableFilter` to Replace Every Dynamic Search Input

If a user picks date ranges, minimum amount, order status, product SKU, and pagination, a Criteria query/Specification with explicit parameters is usually easier to manage than creating dozens of Session filters for every input.

Filters fit **cross-cutting visibility policies** reused across many queries. Endpoint-specific conditions belong in queries/repositories with clear contracts.

### 19.2. OR Differs from AND

A requirement:

~~~text
Active orders or orders deleted within the last 7 days
~~~

cannot be expressed simply by enabling two independent filters with `deleted_at IS NULL` and `deleted_at >= :cutoff`, because two filters normally combine with AND and can yield an empty set.

Write a proper OR predicate:

~~~sql
(deleted_at IS NULL OR deleted_at >= :cutoff)
~~~

inside a specific filter or dedicated query depending on the use case. Do not treat multiple filters as an automatic boolean OR expression composer.

### 19.3. Enabling Order Does Not Alter Basic Logic

Enabling `activeOrders` before `tenantScope` or vice versa usually does not change the logical SQL AND condition. However, **load timing** still matters: if a query or lazy load runs between two enable calls, already-loaded data will miss the remaining conditions.

Therefore, enable and parameterize **all required filters before the first query** in scope.

## 20. Filter Parameters and Data Type Risks

Example `tenantId` parameter:

~~~java
@FilterDef(
    name = "tenantScope",
    parameters = @ParamDef(
        name = "tenantId",
        type = Long.class
    )
)
~~~

This tells Hibernate the appropriate Java/SQL binding type per mapping/provider. Do not pass `"7"` as a String when the filter expects `Long` hoping the driver will convert it.

### 20.1. Date/Time Filters

~~~java
@FilterDef(
    name = "recentOrders",
    parameters = @ParamDef(
        name = "fromTime",
        type = Instant.class
    )
)
@Filter(
    name = "recentOrders",
    condition = "created_at >= :fromTime"
)
~~~

With `TIMESTAMPTZ`, ensure Java `Instant`, JDBC timezone, and Hibernate dialect are configured consistently. Use validated/parsed `fromTime` values in the service; never concatenate raw timestamp strings into the condition.

### 20.2. ID Lists That May Be Empty

If a filter uses `region_id in (:allowedRegions)`, semantics when `allowedRegions` is empty must be explicit: no regions allowed, or skip filter? Never disable the filter on an empty list if empty means **see nothing**.

Handle it in the service:

~~~java
if (allowedRegions.isEmpty()) {
    return List.of(); // When policy means no regional access.
}

session.enableFilter("regionScope")
    .setParameterList("allowedRegions", allowedRegions);
~~~

Running an unfiltered query for an empty list can be a severe data leak. Validate list sizes and test against the target database/dialect.

### 20.3. SQL Aliases in Complex Conditions

For filters on entities with JOINs/subqueries, Hibernate provides alias injection and SQL fragment alias options in certain annotations/versions. A condition that does not clarify which table owns a column can fail with ambiguous column errors.

For example, if two tables both have `deleted_at`, injecting `deleted_at is null` into a complex SQL join may require proper aliasing. When complex conditions are needed, inspect Hibernate-generated SQL, use supported alias mechanisms, or write an explicit repository query. Never hard-code a guessed SQL alias like `o.deleted_at` in an annotation when the provider does not guarantee alias `o`.

## 21. Bulk HQL/Native DML Differs from Entity Filtering

Hibernate Filter is usually discussed for **SELECT/load** paths. Writes take different paths:

~~~java
entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.createdAt < :cutoff
    """)
    .setParameter("status", "ARCHIVED")
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Or:

~~~sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE created_at < :cutoff;
~~~

Never assume an enabled Session filter automatically injects tenant/deleted predicates into **every** bulk HQL/SQL UPDATE or DELETE. Exact behavior varies by Hibernate version and DML type; native SQL you provide is executed as its own SQL statement.

### 21.1. Write Tenant Conditions Directly in Bulk DML

Prefer:

~~~hql
update PurchaseOrder o
set o.status = :status
where o.tenantId = :trustedTenantId
  and o.deletedAt is null
  and o.createdAt < :cutoff
~~~

with `trustedTenantId` from the auth context. For bulk operations, check affected row counts as well as business preconditions and authorization.

### 21.2. Native SQL Is an Explicit Bypass Path

~~~java
entityManager.createNativeQuery("""
    select *
    from purchase_orders
    where id = :id
    """)
    .setParameter("id", id)
    .getResultList();
~~~

This SQL **does not automatically gain** `tenant_id = :tenantId` just because you enabled `tenantScope` on the Hibernate Session. If native SQL is the source of truth, every predicate must be written in SQL or enforced via DB policy.

### 21.3. Bulk DML Can Leave L1 Stale

After a bulk UPDATE:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
// Entity is managed with the old status.

em.createQuery("""
    update PurchaseOrder o
    set o.status = 'ARCHIVED'
    where o.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();

// order object may still retain the old status in L1.
~~~

Toggling filters does not fix this stale state. Choose `refresh`/`clear`/a fresh context carefully with awareness of pending changes and authorization. Also note that bulk DML can bypass entity callbacks and optimistic version semantics unless the statement handles them explicitly.

## 22. Soft Delete Is a Data Mutation, Not Just a Filter

A soft-delete operation might look like:

~~~java
@Transactional
public void softDelete(
        Long id,
        Long authenticatedTenantId) {

    PurchaseOrder order = repository
        .findVisibleForTenant(id, authenticatedTenantId)
        .orElseThrow();

    order.markDeleted(Instant.now());
}
~~~

`findVisibleForTenant` must have explicit tenant/visibility predicates; `markDeleted` is a domain method updating `deletedAt` and invariants. For a managed entity, dirty checking emits an UPDATE on flush.

### 22.1. Filters Do Not Automatically Update `deleted_at`

Enabling `activeOrders` only specifies how to **read**; it does not turn `entityManager.remove(order)` into an UPDATE unless soft-delete behavior (e.g., `@SoftDelete`, custom SQL DELETE, or an application service) is configured.

### 22.2. Soft Delete Updated the DB, Yet the Entity Remains Managed

After:

~~~java
order.markDeleted(now);
em.flush();
~~~

the `order` object can remain in L1 with `deletedAt != null`. Enabling `activeOrders` afterward does not detach it; this happens frequently right after soft deletion within the same service.

If subsequent code keeps accessing `order.getItems()` in the same transaction, understand its separate authorization and filter scope rather than assuming the soft-deleted object is "no longer reachable".

### 22.3. Soft Delete and Unique Constraints

If business rules allow recreating an `order_number` after an older order is soft-deleted, a table-wide `UNIQUE(tenant_id, order_number)` can block the INSERT. PostgreSQL can use a partial unique index:

~~~sql
CREATE UNIQUE INDEX uk_active_order_number_per_tenant
ON purchase_orders(tenant_id, order_number)
WHERE deleted_at IS NULL;
~~~

This is a DDL/migration decision, not a filter feature. If an old full-table UNIQUE constraint still exists, migrate/clean up before adding the partial index to achieve the new business semantics.

### 22.4. Do Not Use Filters to Hide Constraint-Violating Data

A soft-deleted record still exists in the database. FK, CHECK, UNIQUE, and transaction rules still apply per the DDL. Filters neither physically delete rows nor resolve existing data conflicts.

## 23. Second-Level Cache and Query Cache: Another Layer to Understand

L1 is already surprising enough, and L2/query caches deserve attention as well.

### 23.1. L2 Is Not Filtered Per User

Hibernate's second-level cache can store entity state across Sessions. Filters apply on eligible load paths; never assume an L2 entry is "tagged with the reading user's permissions".

In multi-tenant applications, verify cache keys, session tenant identifiers, and proper isolation. If you simulate tenancy via a mutable `@Filter` instead of a Hibernate multi-tenancy strategy, **do not cite L2 caching as proof that cross-tenant object access is protected**.

### 23.2. L1 Can Win Before Reaching L2

If Order 102 is already managed in the Session, checking L2 or SQL filters does nothing when `find(102)` returns the object from L1. Thus, evicting L2 does not remove an already-managed object.

### 23.3. Query Cache Requires Testing Filter Parameters

When Hibernate's query cache is enabled and a query is marked cacheable, filter state/parameters may affect cache keys or validity of cached results depending on version/implementation. Never assume every query cache region separates users/tenants as expected.

Test specifically:

- Same HQL with tenant 7 and tenant 8 must return isolated results.
- Enabling/disabling `activeOrders` must not reuse the wrong cached result set.
- Data modifications must trigger proper invalidation.
- Cached results must still respect business authorization.

When security correctness outweighs performance, consider disabling the query cache for sensitive queries or using provider-supported tenant isolation tested thoroughly.

### 23.4. Application Caches Sit Outside Hibernate Too

If a `@Cacheable` service (Spring Cache) returns `OrderRow` keyed only by `orderId`, a tenant 8 user can receive a DTO cached from tenant 7 if method/authorization/keys are wrong. Hibernate Filter cannot fix this. Cache keys and authorization scopes must be designed in the application caching layer separately.

## 24. Transaction Isolation and Filter Consistency

Filters only control predicates at query/load time. They do not create immutable snapshots or prevent concurrent writes.

Example:

~~~text
T1 enables activeOrders and queries Order 101 (deleted_at NULL).
T2 soft-deletes Order 101 and commits.
T1 still holds managed Order 101.
T1 re-enables activeOrders, reads Order 101 from L1.
~~~

Even though the database changed, the already-managed entity in T1 does not auto-refresh.

### 24.1. READ COMMITTED

Under PostgreSQL `READ COMMITTED`, separate SELECT statements can observe different committed snapshots; a list query after T2 commits may omit Order 101, yet T1 still retains managed Order 101.

### 24.2. REPEATABLE READ

Under PostgreSQL `REPEATABLE READ`, the same transaction sees a more stable snapshot for database reads, but L1 remains its own identity map. Filters do not replace isolation, and long transactions can create resource/MVCC pressure.

### 24.3. Do Not Use Filters to "Lock" Read Permissions

If access permissions are revoked while a transaction is running, a filter already enabled with old parameters does not automatically pick up the new policy. Sensitive operations need contract-based authorization checks, tight transaction boundaries, and no sharing of managed objects across user scopes.

## 25. Registering Filters Across Multiple Entities and Graph Consistency

A larger system has:

~~~text
Tenant
  -> Customer
      -> PurchaseOrder
          -> OrderItem
          -> Shipment
~~~

If `tenantScope` is only attached to `PurchaseOrder`, an independent `select c from Customer c` query may not carry that condition.

### 25.1. Identify Every Entry Point

List all access paths:

1. Root HQL/Criteria queries.
2. Repository `findById`.
3. Lazy `@ManyToOne` and `@OneToMany`.
4. Named queries and native queries.
5. Batch/subselect loads.
6. DTO projections.
7. Bulk UPDATE/DELETE.
8. Caches and external integrations.

Each path may need its own predicate/authorization. Do not infer "we put a filter on Order so the entire object graph is safe".

### 25.2. Cross-Tenant FKs Are a Data Bug

If a tenant 7 Order has a `customer_id` pointing to a tenant 8 Customer, a filter may make queries show a missing Customer without fixing the broken business constraint. Enforce consistency in the service and, where feasible, in the database via composite FKs/unique keys or proper schema isolation.

### 25.3. Do Not Let Filters Hide Data Design Bugs

A query returning fewer rows with active filters enabled may be due to legitimate soft-deleted data—or due to bad joins, wrong FKs, broken alias conditions, or missing associations. Debug using SQL, direct database queries, and domain invariants rather than disabling filters and assuming hidden rows do not matter.

## 26. Explicit Repository Queries When Permissions Must Be Certain

For critical endpoints, explicit predicates are often easier to audit than mutable Session filter state.

~~~java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.id = :id
          and o.tenantId = :tenantId
          and o.deletedAt is null
        """)
    Optional<PurchaseOrder> findActiveForTenant(
        @Param("id") Long id,
        @Param("tenantId") Long tenantId
    );

    @Query("""
        select o
        from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.deletedAt is not null
        order by o.deletedAt desc, o.id desc
        """)
    List<PurchaseOrder> findDeletedForAdmin(
        @Param("tenantId") Long tenantId
    );
}
~~~

### 26.1. When Is `@Filter` Still Worth Using?

- Many HQL/Criteria queries share the same visibility rule.
- Services have clear transaction scopes and always set parameters before loading data.
- Required load paths have integration tests on the real Hibernate version.
- Filters are not relied on as the sole authorization source.
- Separate contexts exist for admin/user and tenant switches.

### 26.2. When Are Explicit Queries Better?

- An endpoint needs exact per-tenant access control.
- Only a few queries exist and visibility rules are simple.
- Multiple admin/restore/soft-delete modes exist.
- Queries must run as native SQL or bulk DML.
- Reviewers must clearly see whether a query enforces the tenant predicate.

### 26.3. DTOs Beat Returning Entities at API Boundaries

A DTO captures a concrete snapshot of values at creation time. It does not drag along lazy associations after filters are disabled or the EntityManager closes.

This reduces the risk of serializers firing out-of-scope queries. Still, an already-created DTO does not self-destruct if permissions change: APIs still need request-time authorization and proper cache/retention policies.

## 27. Intentional Filter Scope Management in Spring Services

A practical pattern is **using a Session only within a short transaction** and constructing DTOs before exiting scope:

~~~java
@Service
public class OrderQueryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<OrderRow> listActive(
            Long trustedTenantId) {

        Session session = em.unwrap(Session.class);
        session.enableFilter("tenantScope")
            .setParameter("tenantId", trustedTenantId);
        session.enableFilter("activeOrders");

        try {
            List<PurchaseOrder> orders =
                em.createQuery("""
                    select o
                    from PurchaseOrder o
                    order by o.createdAt desc, o.id desc
                    """, PurchaseOrder.class)
                    .setMaxResults(100)
                    .getResultList();

            return orders.stream()
                .map(o -> new OrderRow(
                    o.getId(), o.getTenantId()
                ))
                .toList();
        } finally {
            session.disableFilter("activeOrders");
            session.disableFilter("tenantScope");
        }
    }
}

public record OrderRow(Long id, Long tenantId) {}
~~~

This example maps only scalars without touching lazy associations. If items are needed, decide the fetch plan/child queries and matching filter scope.

### 27.1. Avoid Repeated Nested Enable/Disable Calls

If a service enables `tenantScope` itself while called inside another service that already enabled `tenantScope` with another parameter, the inner method's `finally` can **disable the outer method's filter**. Because filter state is shared on the Session, nested scopes do not automatically maintain a push/pop stack.

Dangerous example:

~~~text
Outer: enable tenantScope(tenant 7)
  Inner: enable tenantScope(tenant 8)
  Inner: finally disable tenantScope
Outer: continues querying -> filter is now gone
~~~

**`try/finally` does not solve reentrant/nested filter scopes** when multiple layers claim ownership of the filter. Usually there should be **a single owner** for filter configuration at the transaction boundary.

### 27.2. Nested Filter Scopes Need a Policy

If an internal framework provides a `withTenantFilter` helper, it must:

- Know whether the filter was already enabled beforehand.
- Avoid overwriting the tenant parameter unexpectedly.
- Only disable the filter if it was the one that enabled it.
- Forbid switching tenants inside the same persistence context if managed entities exist.
- Have tests covering nested calls and exceptions.

`Session.getEnabledFilter(name)` can help inspect filter state depending on version; there is no automatic full "push old filter state" across all versions. A simpler policy is **forbidding nested overrides**: keep tenant scope immutable across the entire use case.

### 27.3. Avoid Self-Invocation and Broken Transaction Scope

With Spring proxy-based `@Transactional`, calling an annotated method via `this.method()` bypasses the proxy and skips creating the expected transaction. If a filter helper runs before a transaction-bound EntityManager is established, code may configure the wrong Session.

Place `@Transactional` on service methods invoked through the Spring bean/proxy, and integration-test that the Session filter is enabled on the exact Session executing queries.

## 28. Admins Viewing Deleted Data: Safer Options Than Disabling All Filters

An admin may need:

~~~text
GET /admin/tenants/7/orders/deleted
~~~

This differs completely from:

~~~text
GET /orders?includeDeleted=true&tenantId=7
~~~

If there is only an `includeDeleted` query parameter and the service disables filters based on unverified input, any user can enable admin mode for themselves.

### 28.1. Check Permissions Before Selecting the View

~~~java
@PreAuthorize("hasAuthority('ORDERS_VIEW_DELETED')")
@Transactional(readOnly = true)
public List<DeletedOrderRow> listDeleted(
        Long trustedTenantId) {

    return repository.findDeletedForAdmin(trustedTenantId)
        .stream()
        .map(DeletedOrderRow::from)
        .toList();
}
~~~

This snippet assumes Spring Security/method security configuration and the corresponding DTO implementation. It illustrates the principle of **verifying permissions before querying deleted rows**.

### 28.2. Do Not Pass Managed Objects from Admin Contexts to User Contexts

If an admin method loads Order 102 (deleted) and passes that Java entity to a user service that enabled `activeOrders`, the user service can read fields directly without hitting SQL filters. Never treat an entity reference as a capability token proving authorization.

Instead, pass IDs or explicitly authorized DTOs, and if reloading in user context is needed, do so in an independent context/transaction with mandatory predicates.

### 28.3. Restoring Soft-Deleted Entities

Restoring a soft-deleted Order is a **write workflow**. A dedicated admin query can locate the deleted row for the tenant, check permissions, and update `deletedAt = null` with optimistic locking/constraints.

Do not simply do:

~~~java
session.disableFilter("activeOrders");
PurchaseOrder order = em.find(PurchaseOrder.class, id);
order.setDeletedAt(null);
~~~

without verifying direct find behavior, tenant ownership, managed state, and uniqueness constraints. Restoration must validate business rules: for example, the order number may have been reused after soft delete, causing restoration to violate the partial unique index.

## 29. SQL Logging and Verifying Filters Actually Apply

In development/test:

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Do not enable `TRACE` bind-parameter logging by default in production, as logs may expose tenant IDs, customer data, and sensitive values.

### 29.1. Positive Signs

When list queries run under `tenantScope`/`activeOrders`, expected SQL contains predicates:

~~~sql
... WHERE ... tenant_id = ? AND ... deleted_at IS NULL
~~~

When filters are disabled in a new Session, list SQL may omit those predicates.

### 29.2. What SQL Logs Cannot Tell You Alone

If `em.find()` returns from L1, no SQL runs to inspect predicates. If a collection is already initialized, checking `size()` again produces no SQL either. That is evidence of **cache/context reuse**, not proof the filter applied.

### 29.3. Hibernate Statistics

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

long before = stats.getPrepareStatementCount();
// Run one use case in an isolated test.
long delta = stats.getPrepareStatementCount() - before;
~~~

Statistics are SessionFactory-level counters and can be affected by other threads. Use SQL capture when asserting specific predicates in generated SQL; statement count deltas only measure query counts.

### 29.4. Watch Plan Caching and SQL Aliases

Hibernate filter parameters can alter SQL depending on filter state. The PostgreSQL query planner may choose different plans for queries with tenant/soft-delete predicates. Enabling a filter does not guarantee faster queries if indexes/cardinality are unsuitable. Measure plans with `EXPLAIN (ANALYZE, BUFFERS)` on a test database with representative data.

## 30. Indexes for Tenant and Soft Delete

A query:

~~~sql
SELECT id, order_number, created_at
FROM purchase_orders
WHERE tenant_id = 7
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

can be supported by a partial index:

~~~sql
CREATE INDEX idx_orders_active_per_tenant
ON purchase_orders(
    tenant_id,
    created_at DESC,
    id DESC
)
WHERE deleted_at IS NULL;
~~~

### 30.1. Filters Determine Conditions; Indexes Determine Cost

`@Filter` does not create indexes or pick good plans. With millions of orders, missing indexes can make SELECTs slow even when filters are right.

### 30.2. Admin Queries Reading Deleted Rows Use a Different Index

~~~sql
SELECT id, deleted_at
FROM purchase_orders
WHERE tenant_id = 7
  AND deleted_at IS NOT NULL
ORDER BY deleted_at DESC, id DESC
LIMIT 50;
~~~

For frequent admin workloads, consider a separate index:

~~~sql
CREATE INDEX idx_orders_deleted_per_tenant
ON purchase_orders(
    tenant_id,
    deleted_at DESC,
    id DESC
)
WHERE deleted_at IS NOT NULL;
~~~

Do not create every illustrative index blindly: indexes carry write and storage costs. Use `EXPLAIN ANALYZE`, data statistics, and business SLAs to decide.

### 30.3. Do Not Forget Indexes for Child Filtering

If `order_items` loads by `order_id` and `deleted_at IS NULL`, a partial index on `order_id` for active children can help. If queries also sort by `lineNumber`, the index may need to support sorting too; choose based on real SQL.

## 31. Integration Tests Need Two Axes: Filter State and Persistence Context State

A simplistic test "enable filter then `findAll` sees fewer rows" **is not enough**. You need at least two variables:

1. Whether the filter is enabled or disabled.
2. Whether the entity/collection was loaded beforehand or not.

### 31.1. Core Test Matrix

| Case | Scenario | What to observe |
|---|---|---|
| A | Fresh Session, enable filter before list query | SQL has predicate, expected results |
| B | Fresh Session, filter disabled | List query matches unfiltered contract |
| C | Deleted entity already managed, then enable filter | `find` can return managed object from L1 |
| D | Collection initialized before filter | Enabling filter does not alter existing collection |
| E | Collection initialized under filter, then disabled | Disabling does not load hidden items |
| F | HQL list under filter, entity ID already managed | Query filters keys; managed instance may be reused |
| G | Direct load-by-key in fresh Session | Verify behavior per Hibernate version |
| H | Lazy to-one reference with filter | Check load-by-key and exception/null semantics |
| I | Native SQL in Session with filter | Native SQL does not inject Hibernate filter |
| J | Bulk DML and managed entities | Never assume DML honors filter; L1 can become stale |
| K | Two tenants with same query shape | No data leakage via filters/caches |
| L | Nested service enable/disable | Does not disable outer service's scope |
| M | OSIV or extended context | No lazy loads escaping filter scope |
| N | Transaction rollback/soft-delete | State after rollback and in fresh Session is right |

### 31.2. Fixture Data

Create:

~~~text
Order 101 tenant=7 deleted_at=NULL
Order 102 tenant=7 deleted_at=2026-01-10
Order 103 tenant=8 deleted_at=NULL
Order 104 tenant=8 deleted_at=2026-02-01

Order 101:
  Item 201 active
  Item 202 deleted
~~~

Commit the fixture, then run tests using a **fresh** EntityManager/transaction. If tests create fixtures and query within the same persistence context, L1 can mask filter behavior.

### 31.3. Testing List SQL Queries in a Fresh Session

~~~java
@Test
void filtersListForTenantAndActiveState() {
    try (Session session = sessionFactory.openSession()) {
        session.enableFilter("tenantScope")
            .setParameter("tenantId", 7L);
        session.enableFilter("activeOrders");

        List<Long> ids = session.createQuery("""
            select o.id
            from PurchaseOrder o
            order by o.id
            """, Long.class).getResultList();

        assertEquals(List.of(101L), ids);
    }
}
~~~

This is a test skeleton assuming pre-assigned fixture IDs. When using generated identities, capture actual IDs from fixtures or seed SQL with fixed IDs so tests do not depend on sequence values. Simple read Sessions may work without explicit transactions in some setups, though production integration tests should manage transactions/isolation explicitly.

### 31.4. Testing That L1 Does Not Auto-Evict

~~~java
@Test
void enablingFilterDoesNotEvictManagedOrder() {
    try (Session session = sessionFactory.openSession()) {
        PurchaseOrder loaded = session.find(
            PurchaseOrder.class, deletedOrderId);
        assertNotNull(loaded);

        session.enableFilter("activeOrders");

        PurchaseOrder again = session.find(
            PurchaseOrder.class, deletedOrderId);
        assertSame(loaded, again);
    }
}
~~~

This test outcome relies on `loaded` already being managed, not as a guarantee about load-by-key filtering in a fresh Session. This is the core case of the lesson.

### 31.5. Testing an Already-Initialized Collection

~~~java
@Test
void initializedCollectionIsNotRefiltered() {
    try (Session session = sessionFactory.openSession()) {
        PurchaseOrder order = session.find(
            PurchaseOrder.class, orderId);

        int allCount = order.getItems().size();
        // Load collection while activeItems is disabled.

        session.enableFilter("activeItems");
        int afterEnable = order.getItems().size();

        assertEquals(allCount, afterEnable);
    }
}
~~~

If the collection has caching, special association mapping, or default filters, isolate the test properly. The critical verification is **no automatic reload**.

### 31.6. Testing a Fresh Context When Switching Modes

~~~java
List<Long> activeIds;
try (Session active = sessionFactory.openSession()) {
    active.enableFilter("activeOrders");
    activeIds = active.createQuery("""
        select o.id from PurchaseOrder o
        order by o.id
        """, Long.class).getResultList();
}

List<Long> allIds;
try (Session admin = sessionFactory.openSession()) {
    allIds = admin.createQuery("""
        select o.id from PurchaseOrder o
        order by o.id
        """, Long.class).getResultList();
}
~~~

In a real project, add tenant predicates/filters and authorization policies before allowing admin queries; this skeleton only illustrates **two independent Sessions** with separate state.

## 32. Testing Security Beyond Hibernate Filter

A solid security test suite should exercise every access path:

- `findById` or `getReference` for another tenant's ID.
- List queries, Criteria/Specification, pagination.
- Lazy to-one/to-many associations.
- Native SQL, JDBC/jOOQ adapters.
- Bulk UPDATE/DELETE by ID.
- Query result caches and application caches.
- Services receiving detached entities from other layers.
- Admin mode after user mode and vice versa.
- Async workers with their own tenant context.

### 32.1. Policy-Based Assertions

For example, tenant 7 must never receive Order 103 belonging to tenant 8:

~~~java
assertThrows(AccessDeniedException.class, () ->
    orderService.getForTenant(103L, 7L));
~~~

However, do not only assert an exception coming from Hibernate `@Filter`. Services may return not-found/forbidden per policy; what matters is zero cross-tenant leakage across any API path.

### 32.2. When Using RLS, Test with the Real DB Role/Context

Tests running as owner/superuser may bypass PostgreSQL RLS policies depending on configuration. Always test with the runtime application DB role and actual tenant context mechanism. Never infer from Hibernate filter tests that RLS works.

## 33. Common Pitfalls and How to Handle Them

| Symptom | Common cause | Resolution |
|---|---|---|
| Enabled filter yet `find` still returns deleted entity | Entity already managed in L1 | Use fresh context; do not treat filter as access-control check |
| Disabled `activeItems` yet collection still lacks deleted item | Collection initialized under filter | Reload via fresh context or separate query |
| Enabled `activeItems` yet collection still contains deleted item | Collection initialized before filter | Do not expect refiltering; use DTO/proper query |
| List query lacks tenant predicate | Filter not enabled/parameterized or missing on mapping | Check Session, annotations, SQL logs |
| Native query reads deleted rows | Hibernate filter does not rewrite native SQL | Add explicit predicate or DB policy |
| Direct `find` bypasses filter | Load-by-key differs from HQL/filter behavior | Check version, use explicit query/authorization |
| To-one association fails when filtering by key | FK points to entity excluded by filter | Design valid association/visibility model |
| After admin query, user sees admin data | Same persistence context or filter disabled in wrong scope | Separate contexts; never pass managed entities |
| Service B inherits Service A's tenant filter | Forgot to disable or nested scopes | Single owner, `try/finally`, and tests |
| Inner service disables outer filter | Filter state has no auto push/pop | Forbid nested overrides/restore state carefully |
| Lazy association loads after filter disabled | DTO mapping/serialization too late | Map DTOs inside filter scope |
| Row filter creates false sense of authorization | Filter is only an ORM load policy | Authorization + query predicates/RLS |
| `@Filter` on Order yet Item query leaks data | Filter does not cascade across all entities | Cover every entry point |
| `@Filter` alias conflict | Condition cannot resolve column/alias | Inspect generated SQL/alias options |
| `IN` filter with empty list exposes rows | Code disabled filter when list empty | Fail closed/return empty per policy |
| Tenant filter enabled yet cache serves wrong data | Cache/context scope poorly designed | Isolate tenant/context/cache and test |
| Soft-deleted Order still returned by `find` | Order still managed after UPDATE | Understand L1; use fresh query/transaction |
| Bulk UPDATE affects multiple tenants | Assumed filter applies to all DML | Explicit tenant predicate in DML |
| Filter works yet query is slow | Missing index/poor cardinality | `EXPLAIN ANALYZE` and indexes |
| Admin cannot restore record | Static restriction or `@SoftDelete` blocks normal load | Separate authorized admin write path |
| `@SQLRestriction` cannot be disabled | Static restriction, not `@Filter` | Use dynamic filter or separate admin query |
| Query cache returns unexpected results | Cache key/invalidation/filter state untested | Isolate caches, verify parameters and regions |

## 34. Step-by-Step Hands-On Exercises

### Exercise A — Basic Filter Enable/Disable

1. Create table `purchase_orders` with `tenant_id` and `deleted_at`.
2. Seed two tenants, each with active and deleted orders.
3. Declare `tenantScope` and `activeOrders`.
4. Enable both in a fresh Session and query the list.
5. Disable `activeOrders` alone while keeping `tenantScope`, and compare results.
6. Disable `tenantScope` and explain why this is not a normal user permission.

### Exercise B — Persistence Context Already Holds the Entity

1. Create a deleted Order and commit the fixture.
2. Open a Session without filters and call `find` so the entity becomes managed.
3. Enable `activeOrders` and call `find` with the same ID.
4. Check Java reference identity and SQL statement count.
5. Close the Session, open a fresh Session enabling the filter before querying.
6. Compare HQL query vs direct key load on your Hibernate version.

### Exercise C — Collection Initialized Before/After Filter

1. Give an Order two Items: one active, one deleted.
2. In Session A, read `order.items.size()` before enabling `activeItems`.
3. Enable the filter and read again: observe no reload occurs.
4. In Session B, enable the filter before initializing items.
5. Read items and verify only matching rows appear.
6. Disable the filter, read the same collection again, and explain why no extra items appear.

### Exercise D — Spring Transaction Scope

1. Write a `@Transactional` service reading orders after `enableFilter`.
2. Add `try/finally` to call `disableFilter`.
3. Intentionally make the query throw an exception and verify filter state cleanup.
4. Write a nested service trying to override the same tenant filter.
5. Explain how inner disable can break the outer scope.
6. Refactor so only one layer owns filter configuration.

### Exercise E — OSIV and Lazy Loading

1. Create an endpoint returning an Order entity with lazy items.
2. Enable the filter in the service, then disable it before serialization.
3. Observe lazy-load SQL in the web layer when OSIV is enabled.
4. Refactor the service to return a DTO mapped inside filter scope.
5. Verify no SQL fires inside the serializer.
6. Evaluate disabling OSIV in the architecture.

### Exercise F — Native SQL and Bulk DML

1. Enable `tenantScope` in a Session.
2. Run an HQL SELECT and inspect the SQL.
3. Run a native SELECT without a tenant predicate and observe the difference.
4. Run a bulk HQL UPDATE on a test DB and measure affected row counts.
5. Add an explicit tenant predicate to the DML.
6. Verify that managed entities can become stale after bulk DML.

### Exercise G — Soft-Delete Strategy

1. Use the dynamic `activeOrders` filter.
2. Try an admin query viewing deleted records in a separate Session.
3. Switch to `@SQLRestriction` on a test branch and observe it cannot be disabled.
4. If your Hibernate version supports it, try `@SoftDelete` on a separate entity.
5. Compare how DELETE executes and read visibility across strategies.
6. Write a restoration plan for a soft-deleted Order hitting a unique index conflict.

### Exercise H — Multi-Tenant Security

1. Seed tenant 7 and tenant 8 with the same types of data.
2. Test every repository entry point returns only the authorized tenant.
3. Test direct ID loading and lazy associations.
4. Test native SQL/JDBC read paths.
5. Test that managed/cached entities or DTOs are never passed from admin scope to user scope.
6. If using RLS, run tests under a database role that does not bypass policies.

### Exercise I — Performance

1. Create 100,000 Orders with a representative active/deleted ratio.
2. Run tenant/active queries with and without a partial index.
3. Use `EXPLAIN (ANALYZE, BUFFERS)`.
4. Track SQL count, memory, and latency during collection lazy loads.
5. Try two-step ID-first pagination when fetching collections.
6. Evaluate trade-offs among filters, explicit predicates, and DTO projections.

## 35. Pre-Production Checklist for Filters

1. **What is the filter's purpose?** Soft-delete display or data access restriction?
2. If tenant/authorization related, is there a security layer independent of `@Filter`?
3. Are `@FilterDef` and `@Filter` attached to all needed entities/collections?
4. Should the filter be enabled by default? Who owns enabling and setting parameters?
5. Do tenant parameters come from a verified context?
6. Are all filters enabled **before the first query/lazy load**?
7. Is there a single owner managing filters within a transaction?
8. Can nested calls override/disable an outer scope's filter?
9. Do all error paths clean up state with `finally` appropriately?
10. Are any entities already managed before enabling the filter?
11. Are any collections already initialized before enabling or disabling the filter?
12. Have direct `find`/`getReference`/to-one associations been tested on your Hibernate version?
13. Does OSIV/extended context/async alter Session lifecycle?
14. Are all DTOs mapped while filters still apply to lazy loads?
15. Do any native SQL/bulk DML/JDBC paths bypass filters?
16. Are tenant/soft-delete predicates included in appropriate write operations?
17. Does the soft-delete strategy (`@Filter`, `@SQLRestriction`, `@SoftDelete`) fit admin/restore needs?
18. Are entity/collection/query/application caches isolated and invalidated properly?
19. Is PostgreSQL RLS or database-level isolation needed?
20. Can cross-tenant data leak through detached references/API caches?
21. Do filtered queries have proper indexes and execution plans?
22. Are there integration tests with fresh contexts **and** contexts holding managed entities/collections?
23. Have rollback, concurrent soft delete, and transaction isolation been tested?
24. Have SQL logs been inspected to confirm no queries execute outside filter scope?

## 36. Summary: Filters Change Queries, Not the History of a Context

~~~mermaid
flowchart TD
    A[Need to change query filtering] --> B{Does context already hold related entities/collections?}
    B -->|No| C[Enable filter before loading]
    C --> D[Applicable queries/lazy loads include filter predicate]
    B -->|Yes| E[Filter does not auto-refilter managed state]
    E --> F{Need to switch visibility mode?}
    F -->|Yes| G[Prefer fresh Session/EntityManager and clear auth]
    F -->|No| H[Use managed state within scope; do not expect filter to reload]
    G --> I[Map DTOs and close scope]
    D --> I
~~~

Core principles:

1. **`@FilterDef` declares the filter; `@Filter` attaches the condition; `Session.enableFilter`/`disableFilter` controls state on the Session.**
2. **Filters apply when Hibernate generates SQL or loads data through supported paths**, not as a direct transformation over every Java object in the persistence context.
3. **Entities already managed in the first-level cache remain reachable after enabling a filter.** A `find()` call can return the same instance without running SQL.
4. **Already-initialized collections are neither refiltered when enabling a filter nor expanded when disabling one.**
5. **Direct load-by-key, `getReference`, and to-one associations must be tested separately**, as list-query semantics cannot be assumed; newer Hibernate versions offer extra options but do not alter L1.
6. **Filter state belongs to the Session, not globally to a transaction or principal.** Scope clearly in services, enable before loads, clean up properly, and avoid nested overrides.
7. **An existing Session is unsuitable for cleanly switching visibility permissions across user/admin/tenant modes.** Use a fresh persistence context and a DTO boundary when needed.
8. **Dynamic filters differ from static soft-delete restrictions:** `@SQLRestriction` and `@SoftDelete` cannot simply be disabled like `@Filter`.
9. **Native SQL, bulk DML, caches, and external writers do not automatically obey all filters.** Critical security conditions must be enforced on those access paths as well.
10. **Never rely on Hibernate Filter as the sole tenant authorization layer.** Combine service authorization, query predicates, tenant isolation, or DB RLS when required.
11. **Tests must cover both filter state and persistence context state:** fresh contexts, stale managed objects, initialized collections, lazy loads, key loads, and caches.

Core takeaway: **enabling or disabling a filter changes conditions for future eligible data loads; it never deletes, modifies, or reloads entities Hibernate already manages.** Recognizing this boundary and establishing clear Session/transaction/authorization walls lets you use Hibernate Filters for soft delete and conditional querying without mistaking them for security enforcement or absolute data-state consistency.
