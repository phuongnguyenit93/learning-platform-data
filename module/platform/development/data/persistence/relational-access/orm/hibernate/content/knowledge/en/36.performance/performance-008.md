# Read-Only Mode, Immutable Entities, and Dirty-Checking Overhead

Hibernate manages entity lifecycles inside a **persistence context**. Once an entity is loaded and becomes managed, the ORM tracks its persistent state. At flush time, Hibernate determines which attributes changed and need INSERT/UPDATE/DELETE statements. This mechanism is called **dirty checking**.

~~~java
@Transactional
public void approve(Long id) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, id
    );
    order.approve();
    // Hibernate detects changes on flush.
}
~~~

Dirty checking makes business code feel natural, yet for read-only requests or genuinely immutable data, keeping snapshots and tracking changes can introduce unnecessary overhead. A batch reading 200,000 entities can consume substantial memory; a report query hydrating a whole graph must track huge numbers of objects even though nobody intends to modify them.

Mechanisms for reducing this overhead include:

- **Read-only transactions**: declaring read-only intent so the Spring transaction manager/ORM can apply appropriate optimizations.
- **Read-only entities/sessions/queries**: instructing Hibernate not to dirty-check entities loaded in read-only mode.
- **Immutable mappings**: declaring an entity/property/collection unmodifiable per Hibernate mapping.
- **DTO/scalar projections**: fetching only returned data without creating managed entities.
- **`StatelessSession`**: using a Hibernate session without a standard persistence context, fitting certain large data-processing workloads.

These concepts **are not equivalent**. `@Transactional(readOnly = true)` does not automatically make an entity immutable; `@Immutable` does not replace authorization; DTO projections need no dirty checking because they are not managed entities; read-only database connections live at yet another layer.

This lesson belongs to the **Performance** chapter, focusing on choosing the right mechanism to reduce dirty-checking, memory, and flush overhead while preserving Hibernate/JPA semantics.

---

## 1. Distinguish Concepts Often Lumped Together as “Read-Only”

| Mechanism | Scope | Primary Goal | Automatically Blocks All DB Writes? |
| --- | --- | --- | --- |
| `@Transactional(readOnly = true)` | Transaction method/boundary | Declare read-only intent for transaction manager/ORM optimization | Not guaranteed |
| Hibernate read-only entity | Single entity instance | Skip dirty checking/snapshot sync for entity state | Not a security boundary |
| Hibernate default read-only Session | Entities loaded after enabling | Default to loading entities in read-only state | Does not block raw SQL |
| Hibernate `@Immutable` | Entity/property/collection mapping | Declare data cannot be modified per mapping | Does not stop arbitrary SQL writers |
| Database read-only transaction/permissions | Connection/transaction/database role | DB rejects certain writes per DB semantics | Stronger at DB layer, depends on configuration |

DTO projections and `StatelessSession` are two ways to cut overhead by changing the data-access model rather than toggling a read-only flag.

### 1.1. Read-Only Does Not Mean “Java Object Cannot Mutate”

An entity can still have setters or domain methods:

~~~java
order.changeStatus(OrderStatus.CANCELLED);
~~~

If the entity is in Hibernate read-only state, mutating the Java object can still happen in memory, yet **Hibernate does not synchronize it into a normal UPDATE**. Developers may mistakenly think data was saved while the DB keeps the old value.

With immutable mappings, entity state modifications are also not synchronized per mapping contract; depending on the case, mutations may be ignored or rejected as invalid, especially for immutable collections.

### 1.2. Read-Only Does Not Mean No Transaction

A read-only query may still need a transaction for consistent snapshot isolation, reading multiple tables within one boundary, managing lazy loading/persistence context, routing to replicas per policy, or ensuring read-your-writes.

`readOnly=true` is not an instruction to “skip opening a transaction”.

### 1.3. Immutable Differs from Per-Request Read-Only

A currency lookup table may be domain-immutable for the lifetime of the application. `@Immutable` mapping fits much better than a temporary read-only flag on a report query.

An order entity remains mutable in update use cases, yet can be loaded read-only when used solely for display. That is a **per-use-case** decision, not an inherent immutability of the entity.

## 2. How Does Dirty Checking Work?

When Hibernate loads a managed entity, the persistence context (first-level cache) keeps an entry keyed by entity identity along with management metadata. With snapshot-based dirty checking, the ORM retains the initial persistent state.

~~~java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 9001L
);
~~~

State at load time:

~~~text
id          = 9001
status      = PAID
totalAmount = 100.00
version     = 4
~~~

Afterward:

~~~java
order.changeStatus(OrderStatus.COMPLETED);
~~~

At flush time, Hibernate detects `status` differs from the snapshot and emits an appropriate `UPDATE`, also handling optimistic versioning if the entity has `@Version`.

~~~sql
UPDATE purchase_orders
SET status = 'COMPLETED',
    version = 5
WHERE id = 9001
  AND version = 4;
~~~

Actual SQL depends on mapping, dialect, dynamic updates, version type, and configuration.

### 2.1. Dirty Checking Usually Occurs at Flush Time

A flush can occur on transaction commit, when calling `EntityManager.flush()`/`Session.flush()`, or before a query that must synchronize pending changes based on flush mode and query spaces.

~~~java
@Transactional
public void updateStatus(Long id) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, id
    );
    order.changeStatus(OrderStatus.COMPLETED);

    // UPDATE SQL may not have run yet here.
    entityManager.flush();
}
~~~

`flush()` is not commit. The transaction can still roll back after SQL has been sent.

### 2.2. Overhead Is More Than Comparing Fields

When managing many entities, costs can arise from:

1. Creating Java entity objects and proxies.
2. Storing them in the persistence context.
3. Retaining snapshot/state metadata for dirty checking.
4. Tracking collections and associations.
5. Scanning entities on flush.
6. Comparing property values/type-specific state.
7. Building the action queue and SQL statements.
8. Handling cascades, callbacks, interceptors, and optimistic locking.
9. Keeping the graph in heap until detach/clear/session close.

Hence, a read-only query hydrating hundreds of thousands of entities can burn CPU and memory even if it ultimately **emits zero UPDATEs**.

### 2.3. Complexity Depends on Mapping and Hibernate Version

Do not claim every flush is simply an `O(entityCount × fieldCount)` comparison. Hibernate employs various optimizations, dirty-tracking strategies, bytecode enhancement, collection tracking, and action-queue optimizations. Still, managed entity count, properties, collections, and mapping types have a significant impact.

## 3. Bytecode-Enhanced Dirty Tracking

Hibernate can use bytecode enhancement so entities track which fields were mutated instead of always comparing entire snapshots.

~~~java
order.setStatus(OrderStatus.COMPLETED);
// Enhanced entity can mark status as dirty.
~~~

| Approach | General Mechanism | Overhead Potentially Reduced |
| --- | --- | --- |
| Snapshot-based dirty checking | Compares current state with snapshot on flush | No manual update calls by developer |
| Bytecode-enhanced inline tracking | Entity marks modified attributes on setter/field access | Reduces property comparison work on some mappings |

Inline tracking helps entities with many fields where only a few change. However, it **does not eliminate** the persistence context, entity objects, SQL generation/flush, collection tracking, graph memory, database work, network round-trips, or hydration cost.

### 3.1. Watch Out for Mutable Custom Types

~~~java
order.getMetadata().put("source", "batch");
~~~

A property holding a mutable object can be mutated internally without going through a setter in a way enhancement tracks. If Hibernate fails to detect mutations inside custom types/value mappings, state might not persist or dirty tracking may behave unexpectedly. Use immutable value objects, appropriate mutability plans/type semantics, and integration tests.

### 3.2. Enhancement Does Not Replace a Read-Only Strategy

If a use case only needs `id`, `status`, and `totalAmount`, a DTO projection is usually more economical than loading managed entities and optimizing dirty checking. Enhancement optimizes entity management; it does not make constructing unneeded entity graphs free.

## 4. Spring `@Transactional(readOnly = true)`

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public List<OrderView> findRecentOrders() {
        return orders.findRecent()
            .stream()
            .map(OrderView::from)
            .toList();
    }
}
~~~

`readOnly = true` is a transaction attribute/hint. The Spring transaction manager can propagate this intent to the JDBC connection, Hibernate Session, or JPA provider to apply appropriate optimizations.

### 4.1. Hibernate Integration Can Reduce Flushing and Dirty Checking

With an appropriate Spring transaction manager/JPA dialect integrated with Hibernate, read-only transactions can often:

- Set Hibernate flush mode to `MANUAL` for that transaction.
- Set default read-only state for entities loaded in the session.
- Reduce snapshot/dirty-checking overhead for read-only entities.
- Pass a read-only hint to the JDBC connection when supported by the transaction manager.

Details depend on Spring Framework, Hibernate, the transaction manager, and how `EntityManagerFactory` is bootstrapped. Do not assume every `@Transactional(readOnly=true)` across every stack applies all of these optimizations.

### 4.2. `readOnly=true` Is Not Write Prohibition

~~~java
@Transactional(readOnly = true)
public void incorrectlyWrite() {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, 9001L
    );
    order.changeStatus(OrderStatus.CANCELLED);
}
~~~

Never treat the annotation as an authorization or validation guard guaranteeing writes will be rejected.

In Spring/Hibernate integration, a read-only transaction may skip normal flushes or load entities in read-only mode so changes get ignored. Yet raw JDBC, native SQL, stored procedures, or different databases behave differently. Some DBs/transaction managers enforce read-only at the DB layer; others treat it merely as a hint.

If the business requirement strictly forbids writes, enforce DB permissions/transaction policies and do not expose write operations in read APIs.

### 4.3. `readOnly=true` Does Not Replace `@Immutable`

A query service can use a read-only transaction even when entities inside remain domain-mutable. An immutable-mapped entity can be loaded in a read-write transaction while Hibernate still refuses to synchronize field mutations per its immutable mapping.

### 4.4. Existing Transactions Govern Semantics

~~~java
@Transactional
public void outerWrite() {
    queryService.readSomething();
}
~~~

If the inner method uses `REQUIRED` propagation, it joins the existing read-write transaction. Do not assume `readOnly=true` on the inner method converts an already-open transaction into read-only or changes physical transaction isolation/flush semantics.

Conversely, if a read-only outer transaction calls an inner `REQUIRED` write method, the inner method may join that read-only transaction. Outcomes depend on transaction manager, flush mode, database enforcement, and rollback rules.

Design transaction boundaries per use case; do not mix reads and writes in one call graph without understanding propagation.

### 4.5. Checking Existing Transaction Mismatches

Spring provides transaction manager options to validate joining an existing transaction with incompatible attributes in certain configurations. That is not a universal default across all apps. If fail-fast behavior on read-only/write mismatches is required, verify support in your transaction manager/version and write integration tests.

## 5. JPA `FlushModeType` and Hibernate Flush Modes

JPA defines `FlushModeType.AUTO` and `FlushModeType.COMMIT`:

- `AUTO`: the provider must ensure queries see relevant changes per JPA semantics; it may flush before queries.
- `COMMIT`: the provider defers synchronization until commit, while query visibility and provider behavior must conform to the JPA contract.

Hibernate also provides its own flush modes, such as `MANUAL`, `COMMIT`, `AUTO`, and `ALWAYS` depending on version/API. `MANUAL` is Hibernate-specific and is often used in read-only integration paths to avoid automatic flushes.

~~~java
Session session = entityManager.unwrap(Session.class);
FlushMode previous = session.getHibernateFlushMode();

try {
    session.setHibernateFlushMode(FlushMode.MANUAL);
    // Explicitly designed and controlled read-only workload.
} finally {
    session.setHibernateFlushMode(previous);
}
~~~

This is Hibernate-specific; in Spring apps, the transaction manager may already manage flush mode. Do not override it casually and forget to restore it, especially when the Session is framework-managed.

### 5.1. `MANUAL` Does Not Mean “Cannot Write”

If code explicitly calls `flush()` or runs native SQL/JDBC, SQL can still execute along those paths. `MANUAL` primarily alters Hibernate's automatic flush behavior.

### 5.2. Do Not Change Flush Mode Globally to Fix One Query

Flush mode affects query visibility, transaction semantics, and pending updates. Use transaction/read-only boundaries or query-specific strategies when appropriate, and test cases with pending changes.

## 6. Hibernate Session Default Read-Only

Hibernate lets you mark subsequently loaded entities as read-only:

~~~java
Session session = entityManager.unwrap(Session.class);
session.setDefaultReadOnly(true);

PurchaseOrder order = session.find(
    PurchaseOrder.class, 9001L
);
~~~

In Hibernate versions supporting this API, entities loaded after enabling default read-only are typically managed in read-only state.

### 6.1. Call Timing Matters

`setDefaultReadOnly(true)` applies to entities **loaded after the mode is enabled**. Entities already loaded and managed beforehand do not automatically become read-only just because the default changed.

~~~java
PurchaseOrder first = session.find(PurchaseOrder.class, 1L);
session.setDefaultReadOnly(true);
PurchaseOrder second = session.find(PurchaseOrder.class, 2L);
// first and second do not necessarily share the same read-only status.
~~~

To change an already-managed entity's state, use the appropriate per-entity API and understand the effects of switching states.

### 6.2. Query-Level Read-Only

~~~java
org.hibernate.query.Query<PurchaseOrder> query =
    session.createQuery(
        "from PurchaseOrder o where o.status = :status",
        PurchaseOrder.class
    );

query.setParameter("status", OrderStatus.PAID);
query.setReadOnly(true);

List<PurchaseOrder> rows = query.getResultList();
~~~

`setReadOnly(true)` is Hibernate-specific. Verify the exact API for your Hibernate version; query read-only state applies to entities loaded by that query per provider semantics.

### 6.3. Per-Entity Read-Only

~~~java
PurchaseOrder order = session.find(PurchaseOrder.class, 9001L);
session.setReadOnly(order, true);
~~~

This marks a specific instance. A read-only entity does not have persistent property changes dirty-checked/synchronized like a standard mutable entity.

### 6.4. Can It Be Switched Back to Mutable?

~~~java
session.setReadOnly(order, false);
~~~

Hibernate provides an API to toggle read-only status of managed entities in supported cases. However, do not use it casually to “re-enable tracking” after mutating an object. Check snapshots, collection changes, versioning, and Hibernate version semantics. It is safer to establish the mode before mutating or reload in an appropriate persistence context.

## 7. Which Costs Do Hibernate Read-Only Entities Reduce?

For read-only entities, Hibernate can avoid keeping full snapshot state for standard dirty-field comparisons.

| Cost | Mutable Managed Entity | Read-Only Entity |
| --- | --- | --- |
| Entity object | Yes | Yes |
| Persistence context entry | Yes | Yes |
| First-level identity management | Yes | Yes |
| Dirty-checking snapshot | Typically yes per strategy | Can be eliminated/reduced per read-only semantics |
| Persistent scalar dirty checking | Yes | No per read-only semantics |
| Automatic UPDATE on field mutation | Possible | Normal field mutations not synchronized |
| Hydration from ResultSet | Yes | Still occurs |
| Collection/association management | Yes | Check separate semantics |
| SQL SELECT | Yes | Yes |

**Read-only does not eliminate entity hydration.** If a query returns one million entities, data must still be transferred, objects instantiated, and identity/persistence context managed; read-only primarily trims state tracking.

### 7.1. Memory Can Still Be High

Even without snapshots, entity instances, proxies, collection wrappers, persistence context entries, and associated data still consume memory.

For very large batch reads, DTO projections, pagination/scrolling, or `StatelessSession` may be necessary rather than just enabling read-only.

### 7.2. Skipping Dirty Checking Does Not Skip Every Synchronization

Collection state, associations, cascades, and explicit operations must be evaluated separately. Read-only entity mode is not a “deep immutable object graph” applied recursively to every related entity.

## 8. `@Immutable` on Entities

Hibernate provides `org.hibernate.annotations.Immutable`:

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "currencies")
public class Currency {

    @Id
    private String code;

    @Column(nullable = false)
    private String displayName;

    @Column(nullable = false)
    private int minorUnits;

    protected Currency() {}

    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
    public int getMinorUnits() { return minorUnits; }
}
~~~

### 8.1. Mapping Semantics

`@Immutable` on an entity tells Hibernate the entity is considered immutable. Hibernate does not need to dirty-check persistent state the way it does for mutable entities, and property state changes on the entity **are not synchronized into UPDATEs**.

This is Hibernate-specific mapping metadata, not standard JPA.

### 8.2. When Does It Fit?

- Lookup/reference tables that rarely or never change.
- Catalog data managed via migrations.
- Read-only historical snapshots.
- Entities representing append-only data never updated by the app.
- Read models built and replaced by version.

### 8.3. `@Immutable` Does Not Make the Java Class Immutable

The class can still have setters if a developer adds them. The annotation does not make fields `final`, prohibit all Java mutations, or stop DBAs/JDBC clients from updating the table.

Combine it with APIs exposing only appropriate getters/constructors, domain models without mutation methods, and DB privileges/policies when data-layer enforcement is required.

### 8.4. Hibernate Ignoring Entity Changes Does Not Mean Code May Assume Data Was Saved

~~~java
Currency currency = entityManager.find(Currency.class, "USD");
currency.rename("US Dollar Revised");
entityManager.flush();
~~~

With an immutable entity, Hibernate does not emit normal UPDATEs for that change. The Java object inside the persistence context may reflect the new value while the DB retains the old value. Never return such an object as if the mutation succeeded.

If reference data needs updating, use an intentional write path with a mutable mapping; do not try to update an immutable entity via setters.

### 8.5. `@Immutable` and Optimistic Locking

Since Hibernate does not synchronize standard entity property updates, do not rely on `@Version` on an immutable entity to turn it into a mutable entity with optimistic locking. If the entity actually needs updates, revisit mapping/ownership. If only version history is needed, create new records using an append-only or versioned reference-data model.

## 9. `@Immutable` on Attributes

Hibernate also supports marking a property/attribute as immutable in mappings in compatible versions.

~~~java
@Entity
public class Product {

    @Id
    private Long id;

    @org.hibernate.annotations.Immutable
    @Column(name = "external_reference")
    private String externalReference;

    private String displayName;
}
~~~

This fits external immutable identifiers, source data locked at creation, domain-immutable values, or fields owned by another system that this app only reads.

Do not use it for fields that merely “seldom change”. If a field can validly change per business rules, even rarely, do not mark it immutable just for optimization.

### 9.1. Do Not Confuse with `updatable=false`

~~~java
@Column(updatable = false)
private String externalReference;
~~~

`updatable=false` instructs the JPA provider to exclude the column from standard ORM-generated SQL UPDATEs. `@Immutable` is Hibernate-specific mutability metadata. Both overlap in intent, yet differ in semantics and implementation.

Neither automatically creates a DB-level permission stopping native SQL/scripts/DBAs from modifying the column.

## 10. `@Immutable` on Collections

~~~java
@Entity
public class Customer {

    @Id
    private Long id;

    @org.hibernate.annotations.Immutable
    @OneToMany(mappedBy = "customer")
    private List<LegacyRecord> legacyRecords;
}
~~~

With an immutable collection mapping, attempting to modify the collection in ways Hibernate detects can throw `HibernateException` rather than silently synchronizing changes.

~~~java
customer.getLegacyRecords().add(newRecord);
~~~

### 10.1. Immutable Collections Differ from Immutable Entities

| Mapping | General Behavior |
| --- | --- |
| Entity `@Immutable` | Persistent property changes on the entity are not synced into UPDATEs |
| Attribute `@Immutable` | Property is treated as immutable per mapping |
| Collection `@Immutable` | Collection modifications are rejected per Hibernate semantics, typically throwing an exception |

An immutable entity does not make every association immutable. An `@Immutable` entity can point to a mutable entity; modifying that target entity may still be managed by Hibernate per the target's mapping if loaded mutably.

Java collections like `List.of()` are not equivalent to Hibernate's collection wrapper/lifecycle. Ensure proper mapping and test persist/load/update.

## 11. Does a Read-Only Entity Mean Immutable Collections?

No. Loading an entity read-only in a Session may skip scalar dirty checking, yet collection/association mutations follow separate semantics.

~~~java
PurchaseOrder order = session.find(PurchaseOrder.class, id);
session.setReadOnly(order, true);

order.changeStatus(OrderStatus.CANCELLED);
order.getLines().add(new OrderLine(...));
~~~

Never assume both mutations are ignored identically or that the whole graph becomes automatically read-only. Outcomes depend on collection mapping, ownership, child entity state, Hibernate version, and cascade settings.

If modifications must not occur, do not expose mutation APIs on read models; use DTO projections for read-only needs; use `@Immutable` for genuinely immutable mappings; apply DB permissions/constraints when enforcement is required; and write integration tests for collection/child mutations.

## 12. DTO Projection: Avoid Creating Managed Entities for Reads

For API queries, a strong way to reduce overhead is **not loading entities at all**.

~~~java
List<PurchaseOrder> orders = entityManager
    .createQuery("""
        select o from PurchaseOrder o
        where o.organizationId = :org
        order by o.createdAt desc
        """, PurchaseOrder.class)
    .setParameter("org", organizationId)
    .getResultList();
~~~

DTO projection:

~~~java
public record OrderSummary(
    Long id,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) {}
~~~

~~~java
List<OrderSummary> rows = entityManager
    .createQuery("""
        select new com.example.api.OrderSummary(
            o.id, o.status, o.totalAmount, o.createdAt
        )
        from PurchaseOrder o
        where o.organizationId = :org
        order by o.createdAt desc
        """, OrderSummary.class)
    .setParameter("org", organizationId)
    .getResultList();
~~~

DTO projections do not hydrate full entity graphs, do not register every row as a managed entity in the persistence context, require no entity dirty checking, select only needed columns, and reduce the risk of serializers triggering N+1.

Projections are not always faster: many joins, heavy SQL computations, or huge row counts can still slow the DB/network. DTO constructor expressions also allocate objects; measure actual rows, bytes, execution plans, and allocations.

### 12.1. Spring Data Interface Projections

~~~java
public interface OrderSummaryView {
    Long getId();
    OrderStatus getStatus();
    BigDecimal getTotalAmount();
}
~~~

~~~java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<OrderSummaryView>
    findByOrganizationId(String organizationId);
}
~~~

Spring Data can create projection proxies/tuple mappings depending on projection type and query. Interface projections do not guarantee SQL selects only the exact columns across every query shape; inspect generated SQL.

### 12.2. Scalar/Record Projections for Reports

~~~java
List<Object[]> totals = entityManager.createQuery("""
    select o.status, count(o), sum(o.totalAmount)
    from PurchaseOrder o
    where o.organizationId = :org
    group by o.status
    """)
    .setParameter("org", organizationId)
    .getResultList();
~~~

For cleaner APIs, use constructor projections or map results to records. Do not load entities just to obtain `COUNT`, `SUM`, or a few fields.

## 13. When to Choose Read-Only Entities Instead of DTOs?

| Need | Usually Suitable Choice |
| --- | --- |
| Display a few fields, large list | DTO/scalar projection |
| Read entity graph to invoke domain read methods | Read-only entity/read-only session |
| Reference entity never modified | `@Immutable` |
| API service query needing read-only transaction semantics | `@Transactional(readOnly=true)` |
| Very large batch scan, no identity map/cascades needed | `StatelessSession` or JDBC streaming |
| Read and potentially mutate in the same transaction | Managed mutable entity |
| Aggregate/count/sum reports | Scalar/DTO projection |
| Live data needing a transaction snapshot | Read-only transaction with suitable isolation |

Read-only entities remain useful when domain methods, association navigation, and entity mappings are needed without keeping dirty-checking snapshots. DTOs have no automatic lazy loading; if many associations are needed, design appropriate queries/projections.

## 14. `StatelessSession`: Skipping the Standard Persistence Context

Hibernate `StatelessSession` is a different API from standard `Session`.

~~~java
try (StatelessSession stateless =
         sessionFactory.openStatelessSession()) {

    try (Transaction tx = stateless.beginTransaction()) {
        // Read/insert/update/delete explicitly.
        tx.commit();
    }
}
~~~

`StatelessSession` typically lacks a standard first-level persistence context, identity map, or automatic dirty checking; does not use write-behind/action queues in the managed-entity model; does not auto-cascade operations; does not manage collections/lazy association graphs like a standard `Session`; and requires explicit insert/update/delete calls.

### 14.1. Not Just Enabling Read-Only

`StatelessSession` can execute explicit writes; it does not make the DB transaction read-only. It fits bulk/streaming workloads needing lower persistence-context overhead, though the developer takes more responsibility for mappings, associations, and lifecycles.

If a use case relies on automatic dirty checking, cascades, collection management, first-level identity, lifecycle callbacks/interceptors, or lazy graph loading, `StatelessSession` may not fit.

For an endpoint returning 20 rows, DTO projections or read-only queries are usually simpler. `StatelessSession` makes sense when persistence-context overhead is a measured bottleneck and the team accepts explicit semantics.

## 15. Read-Only Mode and Persistence Context Memory

~~~java
List<PurchaseOrder> orders = entityManager
    .createQuery("from PurchaseOrder", PurchaseOrder.class)
    .getResultList();
~~~

With Java objects, Strings/`BigDecimal`s/`Instant`s, `EntityEntry`, identity map structures, snapshot arrays, and collections/proxies/associations per entity, heap usage can vastly exceed raw DB row sizes.

Read-only entities can reduce snapshot state and dirty checking, yet 100,000 entities are still 100,000 Java objects in the persistence context. DTOs are not managed as entity instances, avoiding `EntityEntry`/dirty checking; however, a DTO list still takes heap. For large results, use pagination/streaming.

### 15.1. Keyset Pagination

~~~sql
SELECT id, status, total_amount, created_at
FROM purchase_orders
WHERE organization_id = :org
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT 500;
~~~

Requires an appropriate index and stable cursor. If data changes continuously, define snapshot/consistency semantics for the entire batch.

## 16. Scrolling/Streaming Large Result Sets

Hibernate provides scroll/stream APIs depending on version:

~~~java
try (Stream<PurchaseOrder> stream =
         session.createQuery(
             "from PurchaseOrder o order by o.id",
             PurchaseOrder.class
         )
         .setReadOnly(true)
         .setFetchSize(500)
         .stream()) {

    stream.forEach(order -> {
        // Process immediately; avoid holding references long.
    });
}
~~~

Streaming behavior depends on dialect, JDBC driver, cursor mode, and transaction/autocommit settings.

- Always close the stream: it can hold a ResultSet, Statement, and connection.
- Do not pass managed entities to worker threads: `Session`/`EntityManager` are not thread-safe.
- Fetch size is a hint, not a cursor guarantee: drivers may ignore it or impose specific preconditions.
- Clear the persistence context per chunk when semantics allow; do not clear when managed references or pending operations are still needed.

If parallel processing is required, map to immutable DTOs/commands and hand off data detached from the persistence context.

## 17. Read-Only Mode and Collection/Association Loading

~~~java
PurchaseOrder order = session.find(PurchaseOrder.class, id);
session.setReadOnly(order, true);
int lineCount = order.getLines().size();
~~~

Accessing a lazy collection can still emit SQL and hydrate collection elements. A read-only root does not mean collections load for free.

`@BatchSize` can reduce N+1 when multiple associations are accessed, yet still hydrates many collections/rows. EntityGraph defines associations to load per use case; fetch-joining multiple to-many relationships can multiply rows. DTO projections are usually easier to control for read APIs.

If a collection truly never changes, `@Immutable` on the collection is a Hibernate-specific option. If only a single endpoint should not mutate the collection, DTO/read-only design fits better.

## 18. Read-Only Cache and `@Cache(usage = READ_ONLY)`

~~~java
@Entity
@org.hibernate.annotations.Immutable
@org.hibernate.annotations.Cache(
    usage = org.hibernate.annotations.CacheConcurrencyStrategy.READ_ONLY
)
@Table(name = "currencies")
public class Currency {
    @Id
    private String code;
    private String displayName;
}
~~~

The `READ_ONLY` cache strategy suits **truly immutable** data. It is not synonymous with `@Transactional(readOnly=true)`.

Use it for rarely changing lookup/reference tables, versioned static catalogs, or immutable dictionaries. If data needs updates, pick an appropriate cache concurrency strategy or do not cache it. Attempting to update an entity in a `READ_ONLY` cache can trigger exceptions/invalid cache behavior depending on Hibernate/cache provider.

Second-level cache hits can reduce SQL, yet cache misses still query the DB. Query cache, first-level cache, and second-level entity cache have distinct semantics; measure hit/miss and invalidation. In multi-tenant systems, custom Redis/application cache keys must include tenant identity.

## 19. Read-Only Transactions and Database Replicas

~~~text
Read API
   -> read-only transaction
   -> replica datasource

Write API
   -> read-write transaction
   -> primary datasource
~~~

`@Transactional(readOnly=true)` **does not automatically route to a replica**. Routing typically requires `AbstractRoutingDataSource`, transaction routing policies, or a dedicated datasource architecture.

### 19.1. Routing Must Happen Before Connection Acquisition

If the transaction/session has already acquired a connection from primary, flipping a `ThreadLocal` to replica afterward does not switch the active connection.

### 19.2. Replica Lag

A write recently committed on primary may not yet appear on a replica. If a user writes and immediately reads, you may need read-your-writes routing to primary, eventual consistency acceptance, or replication position/consistency tokens if supported by your architecture.

Read-only only expresses transaction intent, not global freshest data. Nor does it select `REPEATABLE_READ` or `SERIALIZABLE`; isolation must be designed per database and use case.

## 20. Read-Only Does Not Replace Authorization or Tenant Isolation

~~~java
@Transactional(readOnly = true)
public PurchaseOrder getOrder(Long id) {
    return repository.findById(id).orElseThrow();
}
~~~

A read-only method can still read the **wrong tenant** if the query is not properly scoped. Read-only does not add an `organization_id` predicate or prevent users from accessing unauthorized resources.

~~~java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder>
    findByOrganizationIdAndId(
        String organizationId, Long id
    );
}
~~~

The organization context must come from verified server-side identity/authorization. Read-only is a performance/transaction hint, not a security boundary.

## 21. Flush Behavior Under Unintended Mutations

~~~java
@Transactional(readOnly = true)
public OrderView queryAndMutate(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    order.changeStatus(OrderStatus.CANCELLED);
    return OrderView.from(order);
}
~~~

The response might return `CANCELLED` because the Java object mutated, while the DB remains `PAID` because the entity was managed read-only/flush mode did not sync changes. This is a dangerous bug because the client thinks the write succeeded.

### 21.1. Separate Commands and Queries

~~~java
@Service
public class OrderQueryService {
    @Transactional(readOnly = true)
    public OrderView get(Long id) {
        // Read-only, return DTO.
    }
}

@Service
public class OrderCommandService {
    @Transactional
    public void cancel(Long id) {
        // Load mutable entity and execute domain command.
    }
}
~~~

Separating CQ paths keeps transaction boundaries, authorization, and tests clear.

### 21.2. Do Not Call `save()` to “Force Writes” in a Read-Only Flow

`repository.save()` may call `persist`/`merge`, yet does not turn a read-only transaction into a write transaction. Never design write operations inside read-only methods.

### 21.3. Native SQL/JDBC May Still Write

If the transaction manager only passes a read-only hint and the DB does not enforce it, `JdbcTemplate.update()` or native SQL can still execute writes. For strict read-only guarantees, use DB roles/permissions or a database-enforced transaction policy.

## 22. `@Immutable` and Envers

If an entity is audited with Envers and mapped immutable, clarify the intent:

- Envers records history for lifecycle writes it tracks.
- Immutable entities do not undergo standard Hibernate UPDATEs.
- If data changes via JDBC/native SQL, Envers does not see those updates automatically.
- If data is append-only, each change should probably create a new entity/version instead of modifying old entities.

To keep history of `Currency`/`TaxRate` changes, use a mutable entity + Envers, or a versioned-rows model:

~~~text
tax_rate_id | valid_from | valid_to   | rate
------------+------------+------------+-----
VAT         | 2025-01-01 | 2026-01-01 | 0.10
VAT         | 2026-01-01 | NULL       | 0.12
~~~

A published row version can be immutable; changes insert a new row. This is temporal domain design, not just an annotation.

## 23. Dirty-Checking Cost in Large Read Batches

~~~java
@Transactional(readOnly = true)
public void exportOrders(String organizationId) {
    List<PurchaseOrder> orders =
        repository.findByOrganizationId(organizationId);

    for (PurchaseOrder order : orders) {
        writeCsv(order);
    }
}
~~~

If the list has 500,000 entities, `readOnly=true` alone may trim snapshot/dirty checking depending on Hibernate integration, yet the list and persistence context still hold all entities.

### 23.1. Switch to DTO Streaming

~~~java
@Transactional(readOnly = true)
public void exportOrders(String organizationId) {
    try (Stream<OrderExportRow> rows =
             repository.streamExportRows(organizationId)) {
        rows.forEach(csvWriter::write);
    }
}
~~~

The repository query must project to `OrderExportRow` and close the stream inside a suitable transaction. Verify driver fetch behavior, and do not let slow CSV downloads hold connections open longer than intended.

### 23.2. Chunked Keyset Export

~~~java
Long lastId = 0L;

while (true) {
    List<OrderExportRow> chunk =
        repository.fetchAfter(organizationId, lastId, 1000);

    if (chunk.isEmpty()) {
        break;
    }

    writeChunk(chunk);
    lastId = chunk.get(chunk.size() - 1).id();
}
~~~

Each chunk can use a short independent transaction. Determine consistency needs: if data mutates during export, do you need a point-in-time snapshot at start or best-effort current state? Watermarks, snapshot isolation, or immutable export sources may be required.

Do not hold one transaction open for hours unnecessarily; long transactions retain snapshots/connections and can cause vacuum/undo pressure.

## 24. When Is `StatelessSession` Worth Considering?

~~~java
try (StatelessSession stateless =
         sessionFactory.openStatelessSession()) {

    try (Transaction tx = stateless.beginTransaction()) {
        // Read/insert/update/delete explicitly.
        tx.commit();
    }
}
~~~

Benefits: does not accumulate persistence context entries like a standard `Session`, no automatic dirty checking, lower memory for multi-row workloads, and explicit operations.

Risks: no standard identity map; cannot rely on cascade/lifecycle semantics; relationships/collections must be handled explicitly; can bypass callbacks/interceptors/audit behavior; developer must carefully manage transactions and ordering.

`StatelessSession` is not the first choice for CRUD APIs. Use it when persistence-context overhead is a measured bottleneck and the team accepts explicit semantics.

## 25. Interaction with `@Version` and Optimistic Locking

~~~java
@Entity
public class InventoryItem {
    @Id
    private Long id;

    @Version
    private long version;

    private int available;
}
~~~

Hibernate uses version to detect stale updates. Read-only entities do not synchronize normal persistent field changes, so they do not issue optimistic updates the way mutable entities do.

### 25.1. Read-Only Is Not “Skip Version Checks to Go Faster” for Writes

If a command path needs optimistic locking, keep the entity mutable inside a write transaction. Do not mark an entity read-only just to avoid dirty checking and then write custom update SQL forgetting the version predicate.

### 25.2. DTO Commands Need Expected Version

~~~json
{
  "status": "CANCELLED",
  "expectedVersion": 4
}
~~~

The server loads the managed entity and verifies version per policy; do not let clients overwrite `@Version` arbitrarily. Optimistic locking remains a concurrency mechanism, not a read-only feature.

### 25.3. Bulk DML

Bulk JPQL/native SQL generally bypasses entity dirty checking and lifecycle callbacks; if concurrency control is needed, put expected version/tenant predicates explicitly in SQL and check affected-row counts. Read-only transactions do not change those semantics.

## 26. Testing: Proving No UPDATE Is Emitted

A unit test calling only getters cannot prove Hibernate skips dirty checking or DB writes. Write integration tests with a real database/SQL capture.

~~~java
@SpringBootTest
class OrderReadOnlyIT {

    @Autowired
    OrderQueryService queryService;

    @Test
    void queryDoesNotModifyDatabase() {
        OrderView result = queryService.getAndReturn(9001L);

        assertThat(result.status())
            .isEqualTo(OrderStatus.PAID);

        // Re-read committed state in a new transaction/persistence
        // context or after the test transaction ends.
    }
}
~~~

If the test class/method itself carries `@Transactional`, it can alter boundaries and mask service behavior.

### 26.1. Counting SQL Statements

Use JDBC proxies/instrumentation, Hibernate SQL logging, or a test datasource wrapper to count UPDATE/INSERT/DELETE statements. Note:

- Schema setup/teardown also runs SQL.
- Hibernate statistics are SessionFactory-scoped.
- Concurrent requests can skew counters.
- Native SQL may not appear in Hibernate SQL loggers.
- SQL logs do not prove commit; re-read from the DB to confirm.

### 26.2. Testing Mutation on a Read-Only Entity

~~~java
PurchaseOrder order = session.find(PurchaseOrder.class, id);
session.setReadOnly(order, true);

order.changeStatus(OrderStatus.CANCELLED);
session.flush();
~~~

Assert that the DB retains the old status per the read-only entity contract of your Hibernate version. Also note that the Java object may still show the new value in memory; never use it as a success response.

### 26.3. Testing an Immutable Entity

- Load the `@Immutable` entity.
- Modify a property in Java.
- Flush/commit.
- Re-read with a fresh Session.
- Confirm the DB was not updated per mapping.
- Verify `@Immutable` collection mutations exhibit expected rejection behavior.
- Verify native SQL can still modify the DB if DB permissions allow, proving the annotation is not a security boundary.

Test collection/child state, inverse/owning sides, cascades, and join tables separately. If DB-enforced read-only is required, test `EntityManager`, `JdbcTemplate`, native queries, and stored procedures on the real database; do not rely on H2/in-memory DBs to infer PostgreSQL/MySQL/Oracle behavior.

## 27. Benchmarking Dirty Checking and Memory

Compare options on the same dataset:

1. Managed mutable entities.
2. `@Transactional(readOnly=true)` per Spring/Hibernate integration.
3. `Session.setDefaultReadOnly(true)` or query `setReadOnly(true)`.
4. `@Immutable` entity mapping (if domain is genuinely immutable).
5. DTO projection.
6. `StatelessSession` (if appropriate).

### 27.1. Metrics

| Metric | Meaning |
| --- | --- |
| Query elapsed p50/p95/p99 | Client-observed latency |
| DB execution/rows | Database work |
| SQL count | Round-trips/statements |
| Rows/bytes returned | Data transferred |
| Entity load count | Entities hydrated |
| Collection fetch count | Collections loaded |
| Heap allocation | Object/snapshot allocations |
| Peak heap/retained heap | Memory retained by persistence context |
| GC pause/frequency | Heap pressure |
| Flush duration | Dirty checking/action queue cost |
| Connection usage | Time holding DB resources |
| Throughput | Rows/second or requests/second |

Keep database/schema/indexes/dataset, query predicates/sort, page/fetch size, warm/cold cache state, JVM heap/GC, connection pool, and concurrency constant. Warm up JIT/pool, run multiple iterations, and compare percentiles.

If a DTO projection selects 4 columns while an entity query selects 40 columns, the speedup comes not solely from dirty checking; that is still a valid benefit, though you should attribute the cause accurately.

### 27.2. Use JFR/Profilers When Needed

Java Flight Recorder or an allocation profiler can pinpoint Hibernate entity/collection hydration, snapshot/state arrays, proxy/collection wrappers, DTO/Jackson allocations, GC pauses, thread blocking, and CPU hot methods.

Do not infer memory savings from SQL statement counts alone.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `@Transactional(readOnly=true)` blocks all writes | Raw SQL or non-enforcing DBs still write | DB permissions/policies and service design |
| Marking every entity `@Immutable` for performance | Domain updates get ignored | Use only for genuinely domain-immutable data |
| Loading 500,000 entities and only enabling read-only | Still incurs object/PC memory | DTOs, pagination, streaming |
| Returning entities directly to JSON | Lazy loading/N+1 and accidental mutations | DTO projections |
| Changing Session default read-only after loading entities | Old entities keep different state from new ones | Set mode before querying or set per entity |
| Assuming read-only root makes collections immutable | Collections/children have separate lifecycles | Explicit mapping/tests |
| Using `MANUAL` then calling explicit flush casually | Can still write SQL | Transaction contract and tests |
| Using `@Immutable` on a mutable field | Java state and DB state diverge | Mutable mapping or versioned model |
| Using `StatelessSession` for CRUD graphs | Loses cascade/identity/lazy semantics | Standard `Session` |
| Choosing `READ_ONLY` L2 cache for mutable data | Cache update errors/inconsistency | Appropriate cache strategy |
| Assuming read-only transactions auto-route to replicas | Queries still hit primary | Routing datasource policy |
| Switching read-only to write mid-transaction | Unpredictable flush/resource semantics | Separate command/query transactions |
| Using `ThreadLocal`/OSIV to keep sessions across async | Thread/session safety and context leaks | DTOs/IDs + separate transaction worker |
| Calling `save()` to force persists in read-only flow | Writes do not commit as expected | Command service write transaction |
| Testing only Java object state | Object may mutate without DB changing | Re-read in a fresh context |
| Looking only at SQL count | Misses rows/bytes/hydration | Combine DB/JVM/pool metrics |

## 29. Strategy Selection Process

1. **Is a managed entity needed?** If returning only 3–5 fields, prefer DTO/scalar projections first. If domain behavior/associations are needed, a managed entity may make sense.
2. **Is the entity truly domain-immutable?** If data is never modified after creation, consider `@Immutable`. If only the current query should avoid modifications, use read-only query/session/transaction modes.
3. **Is a read-only transaction needed?** If the use case needs a consistent read boundary or Spring/Hibernate optimizations, `@Transactional(readOnly=true)` can fit. Verify transaction manager and DB behavior.
4. **What is the result/persistence context size?** For hundreds of thousands of rows, prefer DTO streaming/keyset/chunking or `StatelessSession`.
5. **Are collections/associations loaded?** Evaluate fetch plans, batch sizes, collection mutability, lazy access, and serializer behavior.
6. **Are there non-ORM write side effects?** For JDBC/native SQL/stored procedures, verify database enforcement.
7. **Measure before and after.** Measure query count, rows/bytes, pool usage, DB execution, heap allocation, GC, flush duration, and latency percentiles.

## 30. Implementation Checklist

- [ ] Distinguish read-only transactions, read-only entities, and immutable mappings.
- [ ] Do not use read-only annotations as authorization/security controls.
- [ ] Verify how the transaction manager/provider actually applies read-only hints.
- [ ] Do not assume `readOnly=true` alters an already-open transaction.
- [ ] Set Session default read-only before loading target entities.
- [ ] Use per-entity/query read-only when narrow scope is needed.
- [ ] Use `@Immutable` only for domain-immutable data.
- [ ] Verify immutable collection and association behaviors separately.
- [ ] Do not assume a read-only root makes all children immutable.
- [ ] Use DTO/scalar projections for APIs/reports needing a subset of fields.
- [ ] Use pagination/streaming/chunking for large results.
- [ ] Close streams/ResultSets and manage transaction lifetimes.
- [ ] Never pass Sessions/EntityManagers/managed entities across threads.
- [ ] Use `StatelessSession` only when accepting explicit/no-persistence-context semantics.
- [ ] Do not use `@Cache(READ_ONLY)` for mutable entities.
- [ ] Define routing/consistency if reading from replicas.
- [ ] Check native SQL/JDBC/stored procedures when DB-level read-only is required.
- [ ] Test DB state after flush/commit using a fresh persistence context.
- [ ] Test collection/child updates and version behavior.
- [ ] Benchmark heap/GC/flush/SQL/network on the same workload.

## 31. Practice Exercises

### Exercise 1 — Dirty Checking

Explain why `order.setStatus(...)` does not necessarily send an UPDATE immediately. List the moments when Hibernate may flush.

### Exercise 2 — Snapshot Overhead

A request reads 100,000 entities without modifying them. What memory structures can the persistence context hold? Which parts do read-only entities reduce, and which do they not?

### Exercise 3 — Read-Only Transaction

Does `@Transactional(readOnly=true)` guarantee JDBC UPDATEs are always rejected by the database? Distinguish Spring hints, Hibernate flush modes, and DB permissions.

### Exercise 4 — Transaction Propagation

An inner `REQUIRED(readOnly=true)` method is called inside an outer write transaction. Why should you not assume the existing transaction became read-only?

### Exercise 5 — Default Read-Only

One entity is loaded before `session.setDefaultReadOnly(true)`, and another is loaded after. Are both guaranteed to share the same read-only status? How do you set it per entity?

### Exercise 6 — Query Read-Only

Write a Hibernate query with `setReadOnly(true)` and explain why this API is not part of standard JPA.

### Exercise 7 — Immutable Entity

A `Currency` entity has `@Immutable`; code calls a setter to change `displayName`, flushes, and commits. Does the DB automatically update? Why should that object not be returned as write success?

### Exercise 8 — Immutable Collection

Compare `@Immutable` on an entity vs. on a collection. When attempting to add an element to an immutable collection, what behavior can occur?

### Exercise 9 — Immutable Attribute

Compare `@Immutable` on a field vs. `@Column(updatable=false)`. Do either prevent native SQL updates?

### Exercise 10 — DTO Projection

An API needs only `id`, `status`, and `totalAmount`. Write a constructor projection and explain its advantages over loading entities + lazy associations.

### Exercise 11 — `StatelessSession`

Name at least four standard `Session` semantics that `StatelessSession` does not provide in the same way. When does it fit?

### Exercise 12 — Bytecode Enhancement

What work does inline dirty tracking reduce? Why are persistence context and memory management still needed?

### Exercise 13 — Collection Caveat

A root entity is set read-only, yet an element is added to a child collection. Why should you not assume the whole graph is read-only? Design the necessary integration test.

### Exercise 14 — Read-Only Cache

When does `@Cache(usage=READ_ONLY)` fit? What happens if the entity actually needs updates?

### Exercise 15 — Replica Routing

Does `@Transactional(readOnly=true)` automatically route datasources to a replica? Under replication lag, how is read-your-writes handled?

### Exercise 16 — Bulk SQL

A read-only transaction executes `JdbcTemplate.update()`. Is it guaranteed to fail? At which layer must you check?

### Exercise 17 — Batch Export

An export loads 500,000 managed entities into a `List`. Compare read-only entities, DTO keyset pagination, and streaming.

### Exercise 18 — Flush Mode

Does `FlushMode.MANUAL` stop explicit `flush()` calls? Why should you not alter flush mode on a Spring-managed Session without restoring it?

### Exercise 19 — Versioning

A read-only entity has `@Version`. Should it be used as a mutable optimistic locking mechanism? Distinguish read-only mappings from write transactions.

### Exercise 20 — Testing

Design an integration test proving an `@Immutable` entity emits no UPDATE, an immutable collection rejects mutations, and a native SQL write still depends on DB permissions.

### Exercise 21 — Dirty-Checking Benchmark

Propose a benchmark comparing mutable managed entities, Hibernate read-only entities, and DTO projections. What metrics beyond query latency should be measured?

### Exercise 22 — Misleading Read-Only Response

A service mutates an entity inside a read-only transaction and returns a DTO with the new status, yet the DB did not change. Why does the client receive misleading data? Design separate command/query services.

### Answer Hints

- **Exercise 1:** Java state changes sync on flush; flush can occur at commit, explicit flush, or auto-flush before queries per flush mode.
- **Exercise 2:** Entity objects, identity map, snapshots, collections/proxies, and graphs; read-only reduces dirty-check snapshots, not hydration/objects.
- **Exercise 3:** No; `readOnly` is a hint/provider integration; DB permissions/transaction policies enforce writes.
- **Exercise 4:** Inner `REQUIRED` joins the outer transaction; method attributes do not automatically alter an already-open physical transaction.
- **Exercise 5:** No; default applies to entities loaded after enabling; use `setReadOnly` per instance.
- **Exercise 6:** Call `query.setReadOnly(true)` on a Hibernate `Query`; this is provider-specific.
- **Exercise 7:** Hibernate emits no UPDATE per immutable mapping; the Java object can diverge from DB state.
- **Exercise 8:** Entity changes are ignored per mapping; immutable collection mutations are typically rejected with an exception.
- **Exercise 9:** Semantics differ, yet both are ORM mapping behaviors and do not stop raw SQL/DBAs.
- **Exercise 10:** Constructor projections select exact columns and build no managed entity graph.
- **Exercise 11:** No identity map/automatic dirty checking/cascades/collection lifecycles in the same way; used for explicit bulk processing.
- **Exercise 12:** Reduces field comparisons at flush; entity objects/persistence context/collections/SQL still remain.
- **Exercise 13:** Collection/child state has its own lifecycle; test root scalars and child/join tables separately.
- **Exercise 14:** Truly immutable data; mutable data needs a fitting cache strategy or no cache.
- **Exercise 15:** No; routing requires datasource policy prior to acquire; read-your-writes can route to primary.
- **Exercise 16:** Not guaranteed; DB/driver/transaction manager enforcement varies; test JDBC/native paths on the real DB.
- **Exercise 17:** Read-only trims snapshots; DTO keyset cuts hydration/PC; streaming trims peak list memory while requiring cursor/connection management.
- **Exercise 18:** Explicit flushes can still execute; restore mode to avoid affecting other code.
- **Exercise 19:** No; read-only state is not for optimistic updates; mutable command paths need version checks.
- **Exercise 20:** Count SQL and re-read DB; test collection exception; verify native SQL under DB roles.
- **Exercise 21:** Measure heap/allocation/GC/flush/entity loads/rows/bytes/pool/DB with identical datasets and cache states.
- **Exercise 22:** Java object mutated without DB commit; DTO reflected unsaved state; split read queries and write commands.

---

## Summary

**Read-only mode, read-only entities, and immutable mappings are three distinct tools for managing persistence overhead.**

1. `@Transactional(readOnly = true)` expresses transaction intent and can let Spring/Hibernate optimize flush/read-only state; it **does not guarantee the DB cannot be written to** and does not replace authorization.
2. Hibernate Session/query/entity read-only mode can skip dirty checking and reduce snapshot memory for entities loaded in that state. Entity objects, persistence context, and hydration still exist; collections/associations must be evaluated separately.
3. `@Immutable` is for mapping-level immutable data. Hibernate does not synchronize standard entity/property changes; immutable collections reject mutations. This is not DB-level protection.
4. DTO/scalar projections are usually effective for read APIs needing a subset of data; pagination/streaming/chunking further bound memory on large reads.
5. `StatelessSession` reduces persistence context/automatic dirty-checking overhead while dropping many managed-entity conveniences; use only when explicit semantics are acceptable.
6. Bytecode-enhanced dirty tracking can reduce state-comparison cost, yet does not replace fetch planning, projections, and memory management.
7. Measure the right workload using SQL counts, rows/bytes, heap allocation, GC, flush duration, and database metrics; verify DB state with a fresh context instead of checking only Java objects.

**Choose mechanisms based on data nature and use case:** genuinely immutable data gets immutable mappings; read-only transactions declare read-only; presentation-only needs use projections; huge batches manage persistence context/streaming; and mutating commands use mutable entities inside write transactions with appropriate optimistic locking.
