# Running a Bulk Update and Continuing to Use an Unsynchronized Context in Hibernate

## 1. Error Scenario: The Database Changed, Yet Java Entities Still Hold Old Values

A service needs to transition many orders from `PENDING` to `EXPIRED`. Rather than loading and modifying each entity individually, a developer uses bulk JPQL:

```java
int updated = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :expired
    where o.status = :pending
      and o.expiresAt < :now
    """)
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();
```

The database updates the matching rows. However, earlier in the same transaction, the service had loaded a `PurchaseOrder`:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);

// Bulk update executes here.

System.out.println(order.getStatus());
```

`order.getStatus()` may still print `PENDING`, even though the database row is already `EXPIRED`.

This is not a database read bug. It is an important property of bulk DML in JPA/Hibernate: **bulk updates/deletes execute directly against the database and do not synchronize managed entities already held in the persistence context**.

If code keeps using already-loaded entities/collections, it can read stale data, overwrite the bulk update's result, or make wrong business decisions. The fix is usually placing bulk operations in a separate transaction boundary, or flushing before bulk DML and clearing/refreshing the persistence context before continuing to use data.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish standard entity updates from JPQL/HQL bulk updates/deletes.
2. Explain why the database changed while managed entities remain stale.
3. Understand the role of the persistence context/first-level cache.
4. Order `flush()`, `executeUpdate()`, and `clear()` properly.
5. Choose between `clear()`, `refresh()`, and re-reading in a new transaction.
6. Configure Spring Data JPA `@Modifying` safely.
7. Identify impacts on `@Version`, callbacks, cascades, orphan removal, and Envers.
8. Handle L2 cache/query cache and native SQL/JDBC updates.
9. Write integration tests reproducing stale state and verifying fixes.
10. Choose between bulk DML and entity-by-entity updates based on business requirements.

## 2. What Is a Persistence Context?

A persistence context is the region managing entity instances within an `EntityManager`/Hibernate `Session`. For a given entity identity, the context typically maintains a single unique managed instance within that context's scope.

Example:

```java
PurchaseOrder first = entityManager.find(PurchaseOrder.class, 42L);
PurchaseOrder second = entityManager.find(PurchaseOrder.class, 42L);

assert first == second;
```

The second `find` usually returns the managed instance already in the first-level cache without necessarily issuing a new SELECT.

The persistence context also tracks modifications on managed entities so Hibernate performs dirty checking on flush:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
order.setStatus(OrderStatus.PAID);

// Hibernate writes UPDATE on flush/commit.
```

When mutating an entity this way, Hibernate knows Java state and database state must be synchronized at flush.

### 2.1. Bulk DML Takes a Different Path

Bulk JPQL/HQL update/delete operates at the statement level:

```java
int count = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.customer.id = :customerId
    """)
    .setParameter("status", OrderStatus.SUSPENDED)
    .setParameter("customerId", customerId)
    .executeUpdate();
```

Hibernate translates the query into one or more dialect-appropriate SQL statements and executes them directly. It does not load every `PurchaseOrder`, invoke setters on each instance, and run per-entity dirty checking.

That is why bulk DML can be very fast for thousands or millions of rows, yet the persistence context does not automatically know all related Java objects changed.

### 2.2. Two-State Diagram

```text
Persistence context (L1)          Database
------------------------          --------
PurchaseOrder#42                  row id=42
status = PENDING                   status = PENDING

             bulk UPDATE
                  |
                  v

Persistence context (L1)          Database
------------------------          --------
PurchaseOrder#42                  row id=42
status = PENDING  (old)            status = EXPIRED (new)
```

Both places hold different state. Calling `find()` again in the same context still usually returns the existing managed instance. Re-reading via `find()` does not automatically resolve stale state if the entity is already managed.

## 3. How Does Bulk Update/Delete Differ from Entity-by-Entity Updates?

| Characteristic | Managed entity update | Bulk JPQL/HQL DML |
|---|---|---|
| Loads entities into persistence context | Yes | Not required |
| Per-entity dirty checking | Yes | No |
| Syncs managed objects after statement | Hibernate tracks entity state | Does not sync automatically |
| `@PreUpdate`/`@PreRemove` | Can run per lifecycle | Does not run per row |
| Entity operation cascades | Per mapping and operation | Does not cascade like entity operations |
| Automatic optimistic locking | Yes with `@Version` | Not applied automatically per entity |
| Performance on large row counts | Can cost memory/SQL | Usually more efficient |
| Updates a set of rows in one statement | Not in the usual flow | Yes |
| Persistence context after operation | Dirty checking manages state | Can hold stale state |

### 3.1. Entity-by-Entity Update

```java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o from PurchaseOrder o
    where o.status = :pending
      and o.expiresAt < :now
    """, PurchaseOrder.class)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .getResultList();

for (PurchaseOrder order : orders) {
    order.setStatus(OrderStatus.EXPIRED);
}
```

On flush, Hibernate dirty-checks the entities. This supports lifecycle callbacks, entity listeners, Envers, and per-entity optimistic locking, though it can consume more memory and emit many DML statements (which JDBC batching may group).

### 3.2. Bulk Update

```java
int updated = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :expired
    where o.status = :pending
      and o.expiresAt < :now
    """)
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();
```

The database processes the set of rows directly. Hibernate returns the affected count per `executeUpdate()` and dialect/driver semantics. Entity instances already loaded in the context are not updated automatically.

### 3.3. Bulk Delete Shares the Same Issue

```java
int deleted = entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.status = :cancelled
      and o.createdAt < :cutoff
    """)
    .setParameter("cancelled", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

If a `PurchaseOrder` was already loaded earlier, the Java object can remain in the persistence context even after the database row was deleted. Calling `find()` with the same ID in that context may return the existing managed object instead of checking the database row.

## 4. Example Reproducing a Stale Entity

Suppose `Product`:

```java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }

    public void changePrice(BigDecimal value) {
        this.price = value;
    }
}
```

Inside a transaction:

```java
@Transactional
public void demonstrateStaleState(Long id) {
    Product product = entityManager.find(Product.class, id);

    entityManager.createQuery("""
        update Product p
        set p.price = :newPrice
        where p.id = :id
        """)
        .setParameter("newPrice", new BigDecimal("99.00"))
        .setParameter("id", id)
        .executeUpdate();

    // Already-loaded object can still retain the old price.
    log.info("price={}", product.getPrice());

    // find with the same ID in the same persistence context
    // can still return the exact same old managed object.
    Product again = entityManager.find(Product.class, id);
    log.info("same instance={}", product == again);
}
```

If the prior price was `10.00`, the log may still show `10.00`, while the database row is already `99.00`.

### 4.1. Why Doesn't Re-Selecting via `find()` Help?

`EntityManager.find()` checks the persistence context first. If an entity with the same identity is already managed, JPA returns that managed instance. It does not mean "always bypass L1 and re-read the database."

That is why you must actively refresh state with `refresh()` or remove entities from the context via `clear()`/`detach()` and reload them.

### 4.2. Stale State Can Overwrite Newer Data

Example:

1. Context loads `Product` with `price=10`.
2. Bulk update sets database `price=99`.
3. Code later mutates another attribute on the old object.
4. On flush, dirty checking may emit an `UPDATE` from the stale managed state depending on mapping, dirty fields, and provider behavior.

Do not rely on Hibernate updating only dirty columns to protect every scenario. A stale managed entity can cause overwrites or unpredictable conflicts, especially when versioning, custom SQL, or merge logic is involved.

**Rule:** after bulk DML, do not keep mutating managed instances that might be affected until they have been synchronized or cleared from the persistence context.

## 5. Safe Order: flush -> bulk DML -> clear

A common pattern when needing bulk updates followed by querying/reading state:

```java
@Transactional
public int expireOrders(Instant now) {
    entityManager.flush();

    int updated = entityManager.createQuery("""
        update PurchaseOrder o
        set o.status = :expired
        where o.status = :pending
          and o.expiresAt < :now
        """)
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("pending", OrderStatus.PENDING)
        .setParameter("now", now)
        .executeUpdate();

    entityManager.clear();

    return updated;
}
```

Each of the three steps has a distinct purpose.

### 5.1. Step 1: Flush Pending Changes

`flush()` synchronizes pending changes on managed entities to the database inside the current transaction.

If pending changes exist before bulk DML, explicit flush establishes ordering:

1. Current entity changes are sent to the database.
2. The bulk statement executes against the flushed state.
3. The context is cleared after the bulk operation.

Without flushing, SQL ordering can depend on flush mode/provider and query spaces. Especially under `FlushModeType.COMMIT` or native queries, do not rely on assuming all pending changes auto-flush at the right moment.

### 5.2. Step 2: executeUpdate()

`executeUpdate()` executes bulk DML. It requires an active transaction; invoking it outside a transaction typically throws a transaction-required error.

The return value gives the statement's affected count per query/provider/database semantics. You can use the count to:

- Record how many orders expired.
- Confirm a conditional update matched exactly one row.
- Detect that state was changed by another transaction.
- Control idempotency.

Do not treat the count as proof that callbacks/audits ran; bulk DML does not pass through per-entity lifecycles.

### 5.3. Step 3: Clear the Persistence Context

`entityManager.clear()` detaches **all** managed entities from the current persistence context.

After `clear`:

- Object references still held in Java become detached.
- Subsequent `find()`/queries can load fresh state from the database.
- Lazy associations on detached objects may become inaccessible if uninitialized.
- Any unflushed changes on any managed entity may be lost from the context.

Therefore, flush before clearing if pending changes must be preserved.

### 5.4. Clear Does Not Commit the Transaction

`clear()` only alters persistence context state. The transaction remains open, and bulk DML is not yet committed. If the transaction rolls back, the database rolls back the bulk update even though the context was cleared.

### 5.5. Clear Is a Broad Operation

If a service manages multiple unrelated entities, `clear()` detaches all of them too. Retained object references are no longer managed. If code continues mutating those references, detached-entity bugs or unpersisted changes can occur.

Call `clear` at an explicit, controlled boundary—usually inside a dedicated service/repository operation—and then re-query whatever is needed afterward.

## 6. Use refresh() When Syncing Only One Entity

If only a single managed entity needs updating, you can use:

```java
entityManager.refresh(product);
```

`refresh()` re-reads state from the database and overwrites the managed entity's state.

Example:

```java
@Transactional
public Product refreshAfterBulkPriceChange(Long id) {
    Product product = entityManager.find(Product.class, id);

    entityManager.createQuery("""
        update Product p
        set p.price = :price
        where p.id = :id
        """)
        .setParameter("price", new BigDecimal("99.00"))
        .setParameter("id", id)
        .executeUpdate();

    entityManager.refresh(product);

    return product;
}
```

After `refresh`, `product.getPrice()` reflects the new database value.

### 6.1. Refresh Overwrites Unflushed Changes

Suppose code modified a field on `product` before the bulk update without flushing. Calling `refresh(product)` can overwrite in-memory state with database state, discarding unflushed changes.

If changes must be kept, flush before refreshing. If old changes are no longer valid, discard them intentionally.

### 6.2. Refreshing One Entity Does Not Refresh the Entire Graph

If `Product` has already-loaded collections or associations, refreshing only the root should not be assumed to synchronize the entire object graph under all mapping/provider configurations. JPA provides `CascadeType.REFRESH` to propagate refresh to cascade-configured associations; otherwise, reload needed parts of the graph or `clear` and re-query.

### 6.3. When Should refresh() Be Used?

- Bulk DML affects a known entity.
- You need to continue working with that exact managed object.
- You do not want to detach every entity in the context.
- You can ensure pending changes are already flushed or unneeded.

For bulk updates touching thousands of entities/collections, calling `refresh` per entity is usually inefficient; clearing and re-querying is cleaner.

## 7. Use detach() When You Know the Exact Entity to Evict

`entityManager.detach(entity)` removes one managed entity from the persistence context:

```java
entityManager.detach(product);
Product reloaded = entityManager.find(Product.class, productId);
```

This is narrower than `clear()`, though remember:

- It detaches only the passed-in instance.
- Related entities/collections may remain managed and stale.
- Existing references in code still point to the old detached object.
- Unflushed changes on that entity are no longer tracked by dirty checking.

If a bulk update affects many entities, it is hard to know every instance that must be detached. `clear()` is usually safer and easier to reason about at a controlled boundary.

## 8. Spring Data JPA: `@Modifying` and the Flush/Clear Options

A bulk update repository method can be declared as:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        update PurchaseOrder o
        set o.status = :expired
        where o.status = :pending
          and o.expiresAt < :now
        """)
    int expireOrders(
        @Param("expired") OrderStatus expired,
        @Param("pending") OrderStatus pending,
        @Param("now") Instant now
    );
}
```

Service:

```java
@Service
public class OrderMaintenanceService {

    private final PurchaseOrderRepository orders;

    public OrderMaintenanceService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public int expireOrders(Instant now) {
        return orders.expireOrders(
            OrderStatus.EXPIRED,
            OrderStatus.PENDING,
            now
        );
    }
}
```

### 8.1. flushAutomatically=true

Spring Data JPA flushes the persistence context before executing the modifying query. This ensures pending entity changes are sent prior to the bulk statement.

### 8.2. clearAutomatically=true

After the modifying query, Spring Data JPA clears the persistence context to prevent managed entities from holding stale state.

By default both attributes are typically `false`; `@Modifying` does not automatically imply the context will be flushed and cleared.

### 8.3. Why Shouldn't `clearAutomatically` Always Be Enabled?

Because `EntityManager.clear()` detaches all entities in the context. If the service continues using other managed objects after the repository call, those objects are now detached as well.

Dangerous example:

```java
@Transactional
public void updateOrderAndExpireOthers(Long id, Instant now) {
    PurchaseOrder current = entityManager.find(PurchaseOrder.class, id);

    repository.expireOrders(
        OrderStatus.EXPIRED, OrderStatus.PENDING, now
    ); // clearAutomatically=true

    current.setNote("Reviewed");
    // current is detached; this change is no longer automatically dirty-checked.
}
```

Solutions include separating the bulk operation into its own boundary, clearing intentionally and reloading the entity to edit, or leaving auto-clear off when the service holds other state it needs to keep using.

### 8.4. `flushAutomatically` and `clearAutomatically` Must Be Chosen Together Based on State

- If pending changes must be kept: flush before clearing.
- If no pending changes exist and you want to prevent stale state: clear after bulk.
- If the repository method runs in a context dedicated to the bulk operation: both flags can make sense.
- If the context holds other active state: consider splitting transactions/services or refreshing specific entities.

Do not turn both flags on as a mechanical recipe without analyzing context and caller lifecycles.

## 9. Native SQL and JDBC Bulk Updates Can Also Create Stale Contexts

Native query example:

```java
int updated = entityManager.createNativeQuery("""
    update products
    set price = :price
    where category_id = :categoryId
    """)
    .setParameter("price", price)
    .setParameter("categoryId", categoryId)
    .executeUpdate();
```

Or direct JDBC:

```java
jdbcTemplate.update("""
    update products
    set price = ?
    where category_id = ?
    """,
    price,
    categoryId
);
```

Both mutate the database outside dirty checking of managed `Product` entities. Objects already loaded in the `EntityManager` can still become stale.

### 9.1. Native Queries Do Not Automatically Understand Full Mappings

Native SQL can bypass:

- HQL entity filters or restrictions not applied automatically like entity queries.
- Entity callbacks and cascade semantics.
- Soft-delete policies enforced at the ORM tier.
- Automatic optimistic locking.
- Type conversions/mappings provided by JPQL.

You must manually supply predicates, bind parameters, and check affected row counts.

### 9.2. Synchronizing Query Spaces/Caches with Hibernate

Hibernate provides a mechanism to synchronize query spaces for native queries, such as declaring synchronized entities/query spaces after unwrapping the native query:

```java
NativeQuery<?> query = entityManager
    .createNativeQuery("""
        update products
        set price = :price
        where category_id = :categoryId
        """)
    .unwrap(NativeQuery.class);

query.addSynchronizedEntityClass(Product.class);
query.setParameter("price", price);
query.setParameter("categoryId", categoryId);

int updated = query.executeUpdate();
```

This is a Hibernate-specific API. Declaring synchronized spaces informs Hibernate which tables/regions are affected for certain auto-flush and cache invalidation behaviors. It **does not refresh managed entities inside the L1 persistence context**. You must still `clear`/`refresh` if code keeps using already-loaded entities.

With `JdbcTemplate` or a connection outside Hibernate, the provider may have no knowledge of which tables changed. You must explicitly manage cache invalidation and persistence context boundaries at that integration point.

## 10. First-Level Cache and Second-Level Cache Are Separate Concerns

### 10.1. First-Level Cache (L1)

L1 is the persistence context of an `EntityManager`/`Session`. Bulk DML does not sync managed objects inside that context. `clear()`, `refresh()`, or a new transaction addresses this.

### 10.2. Second-Level Cache (L2)

L2 is a cache shared across persistence contexts. It is a different layer from L1 managed entity instances.

Hibernate includes bulk-operation cleanup/invalidation for HQL/JPQL mutations based on affected query spaces. Exact behavior still depends on Hibernate version, cache provider, and query type. Native SQL or JDBC outside Hibernate may not supply enough information for accurate automatic invalidation.

If a writer outside Hibernate updates `Product`, you may need to evict regions/entries:

```java
entityManagerFactory.getCache().evict(Product.class, productId);
```

Or evict the entire entity type:

```java
entityManagerFactory.getCache().evict(Product.class);
```

Hibernate-specific cache APIs offer additional eviction operations for entity/collection regions and query caches. Evict only affected regions per cache policy; do not assume `EntityManager.clear()` also clears L2 cache.

### 10.3. Query Cache

The query cache stores query results via its own mechanism. Hibernate typically uses timestamps/query-space invalidation to avoid returning stale query results after HQL mutations. With native/external SQL, verify synchronized spaces and appropriate cache invalidation. When unsure, disable query caching for that flow or evict affected regions via provider APIs.

### 10.4. Clear Is Not Cache Eviction

| Operation | Primary effect |
|---|---|
| `entityManager.clear()` | Detaches all managed entities in the current L1 |
| `entityManager.refresh(entity)` | Reloads state for one managed entity |
| `entityManager.detach(entity)` | Detaches one entity |
| `entityManagerFactory.getCache().evict(...)` | Evicts shared cache data via JPA API |
| Hibernate query-cache eviction | Clears query result cache by region/provider |
| Commit transaction | Finalizes transaction; does not fix stale Java references |

Do not use `clear()` as a way to wipe all Hibernate caches.

## 11. Bulk DML and `@Version`: Optimistic Locking Does Not Run Like Entity Updates

An entity:

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal price;
}
```

When mutating a managed entity, Hibernate generates an `UPDATE` with a version predicate and increments the version. However, bulk JPQL updates do not automatically perform optimistic-lock checks/increments like entity-by-entity updates under JPA semantics.

Bulk update example:

```hql
update Product p
set p.price = :price
where p.category.id = :categoryId
```

This query can update rows without checking individual expected versions and without incrementing `version` like normal dirty checking.

### 11.1. If Optimistic Guards Are Needed, Write Predicates and Version Updates Explicitly

For a single `Product`:

```java
int changed = entityManager.createQuery("""
    update Product p
    set p.price = :price,
        p.version = p.version + 1
    where p.id = :id
      and p.version = :expectedVersion
    """)
    .setParameter("price", new BigDecimal("99.00"))
    .setParameter("id", productId)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (changed != 1) {
    throw new OptimisticLockException(
        "Product was changed by another transaction"
    );
}
```

The `version = :expectedVersion` condition checks the old version; the statement increments `version` atomically. If no row matches, the count differs from 1 and the application handles the conflict.

This is an explicit strategy for bulk DML. Verify how Spring exception translation/transaction rollback policies apply in your project.

### 11.2. Bulk Updates Over Multiple Rows Have Different Versioning Policies

When updating multiple rows conditionally, you can explicitly increment version:

```java
update Product p
set p.status = :inactive,
    p.version = p.version + 1
where p.lastSoldAt < :cutoff
```

However, this is not equivalent to checking expected versions for individual client updates. If business logic requires per-entity conflict detection, load and update managed entities or design explicit conditional updates per ID/version.

### 11.3. Hibernate HQL Has Its Own Versioned Syntax

Hibernate provides HQL extensions for versioned bulk updates in eligible versions. This is Hibernate-specific behavior, not portable JPQL. Read the HQL guide for your exact version before using it, and still handle stale persistence context state afterward.

## 12. Bulk DML Bypasses Callbacks, Cascades, and Entity Lifecycles

This is an even more critical business distinction than stale fields.

### 12.1. Entity Callbacks Do Not Run Per Row

With managed entities:

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

A bulk query:

```java
update Product p
set p.status = :inactive
where p.lastSoldAt < :cutoff
```

does not load each `Product` and does not invoke `@PreUpdate` for each row. If `updatedAt` must be updated, set it explicitly in the bulk statement:

```java
update Product p
set p.status = :inactive,
    p.updatedAt = :now
where p.lastSoldAt < :cutoff
```

If callbacks execute rich business logic, audit actors, or event publishing, bulk DML may be inappropriate.

### 12.2. Cascade Differs from Removing Individual Entities

Bulk delete:

```java
delete from PurchaseOrder o
where o.status = :cancelled
```

does not automatically execute `CascadeType.REMOVE`/`orphanRemoval` as `entityManager.remove(order)` does per entity.

If `OrderLine` has an FK to `PurchaseOrder` and the database lacks `ON DELETE CASCADE`, bulk delete can fail with an FK constraint violation; or database cascade may delete children per constraint. That is a database referential action, not a JPA cascade callback.

### 12.3. Envers and Audit Listeners

Envers relies on Hibernate event/lifecycle paths for normal entity operations. Bulk JPQL/native DML does not travel through per-entity events like dirty checking; therefore, do not expect every row to receive full audit revisions automatically.

If audit history is mandatory:

- Use entity-by-entity updates for manageable volumes.
- Write separate audit records within the same transaction by design.
- Use database auditing/triggers if that is the chosen architecture.
- Or emit an audit event describing the bulk operation, including scope and actor, per policy.

Do not claim complete auditing merely because a bulk query committed.

### 12.4. Spring Data Auditing

Listeners such as `@LastModifiedDate` or `@LastModifiedBy` are typically tied to entity lifecycles. Bulk DML must update audit columns explicitly if needed:

```java
update Product p
set p.status = :status,
    p.lastModifiedAt = :now,
    p.lastModifiedBy = :actor
where p.category.id = :categoryId
```

If actor/time are sensitive or governed by audit policy, ensure values come from a trusted source and are recorded accurately.

## 13. Bulk DML and Collection/Association State

Bulk DML can alter foreign keys or child table rows, making not only root entities stale, but also already-loaded collections.

Example:

```java
List<OrderLine> lines = order.getLines();

// Bulk update OrderLine:
entityManager.createQuery("""
    update OrderLine l
    set l.quantity = 0
    where l.order.id = :orderId
    """)
    .setParameter("orderId", order.getId())
    .executeUpdate();
```

Already-loaded managed `OrderLine`s can still hold old quantities. The `order.getLines()` collection still points to those stale objects.

If bulk-deleting child rows, collections can still hold objects deleted from the database. If bulk-updating FKs, association references on both sides may no longer match the database.

**Do not refresh only the root entity and assume the entire collection is right.** Refresh the graph per configured cascades, re-query children, or clear the context and reload the aggregate.

### 13.1. When Aggregate Consistency Matters

If domain logic enforces invariants between parent and children, consider executing the operation through aggregate methods/managed entities. Bulk DML fits maintenance jobs or set-based state transitions with clear rules that do not require per-entity lifecycles.

## 14. Bulk Updates and Flush Mode

JPA `FlushModeType.AUTO` requires the provider to ensure changes that could affect query results are synchronized before query execution. `FlushModeType.COMMIT` defers flushing until commit, though providers may flush earlier.

Example:

```java
entityManager.setFlushMode(FlushModeType.COMMIT);

Product product = entityManager.find(Product.class, id);
product.changePrice(new BigDecimal("20.00"));

// The bulk statement may execute ahead of pending state depending on flush mode/provider.
entityManager.createQuery("""
    update Product p
    set p.status = :status
    where p.price < :threshold
    """)
    .setParameter("status", ProductStatus.DISCOUNTED)
    .setParameter("threshold", new BigDecimal("25.00"))
    .executeUpdate();
```

If pending changes affect predicates or could be overwritten by bulk DML, call `flush()` explicitly beforehand. Do not use flush modes to dodge stale contexts; flush and clear solve two different problems.

### 14.1. Flushing Before Does Not Sync Objects Afterward

`flush()` sends pending entity changes to the database. It does not reload entity fields after a bulk statement mutates rows. After `flush(); executeUpdate();`, managed entities can still be stale until refreshed/cleared.

### 14.2. Auto-Flush Is Not Auto-Refresh

These are distinct concepts:

- **Flush:** Java managed state -> database.
- **Refresh:** database state -> one managed entity.
- **Clear:** drops all managed state from the persistence context.

Bulk DML usually requires thinking about both before and after the statement.

## 15. Pattern 1 — Bulk Operation in a Dedicated Transaction

If a service only needs to run bulk maintenance and return affected row counts, isolating the operation in its own transaction is the simplest approach:

```java
@Service
public class OrderExpirationService {

    private final PurchaseOrderRepository repository;

    public OrderExpirationService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int expireOrders(Instant now) {
        return repository.expireOrders(
            OrderStatus.EXPIRED,
            OrderStatus.PENDING,
            now
        );
    }
}
```

The caller holds no managed `PurchaseOrder` instances inside the bulk operation's persistence context. Once the method completes, the transaction ends; if fresh data needs to be read afterward, the caller queries in a new persistence context/transaction.

### 15.1. Benefits

- Small, easy-to-understand context.
- No stale graphs in the caller to synchronize.
- Clear boundary around bulk work.
- Easy to measure affected row counts and transaction duration.

### 15.2. Note on Propagation

If called from a method already inside a transaction, default `@Transactional` (`REQUIRED`) joins the existing transaction instead of starting a new one. If an independent transaction is needed, `REQUIRES_NEW` is an option, yet it alters atomicity and rollback semantics.

Do not add `REQUIRES_NEW` solely to avoid stale state without examining business transaction boundaries. Splitting transactions can let the bulk operation commit even if the outer transaction rolls back.

## 16. Pattern 2 — Flush, Bulk DML, Clear, Then Re-Query

When a bulk operation and continued work must happen within the same transaction:

```java
@Transactional
public List<ProductSummary> deactivateAndRead(Long categoryId) {
    entityManager.flush();

    entityManager.createQuery("""
        update Product p
        set p.status = :inactive,
            p.version = p.version + 1
        where p.category.id = :categoryId
          and p.status = :active
        """)
        .setParameter("inactive", ProductStatus.INACTIVE)
        .setParameter("active", ProductStatus.ACTIVE)
        .setParameter("categoryId", categoryId)
        .executeUpdate();

    entityManager.clear();

    return entityManager.createQuery("""
        select new com.example.ProductSummary(p.id, p.status)
        from Product p
        where p.category.id = :categoryId
        order by p.id
        """, ProductSummary.class)
        .setParameter("categoryId", categoryId)
        .getResultList();
}
```

The query after `clear` builds fresh results from the database. DTO projection also avoids bringing stale entity graphs back into the context.

### 16.1. When to Use It?

- Bulk DML affects many entities.
- No need to retain previously loaded managed instances.
- State needs to be re-queried after the operation.
- Safe to detach all managed entities in the context at that point.

### 16.2. Do Not Use When Caller Holds Pending Managed State

If the context holds unflushed edits across multiple aggregates, `clear()` can discard them from dirty checking. Flushing before `clear` ensures they reach the transaction, though you must check whether those edits conflict with the bulk DML.

If code still holds object references, reload any entities it needs to keep mutating.

## 17. Pattern 3 — Refresh a Specific Entity

```java
@Transactional
public Product updatePriceAndContinue(Long id) {
    Product product = entityManager.find(Product.class, id);

    entityManager.flush();

    entityManager.createQuery("""
        update Product p
        set p.price = :price
        where p.id = :id
        """)
        .setParameter("price", new BigDecimal("99.00"))
        .setParameter("id", id)
        .executeUpdate();

    entityManager.refresh(product);

    product.setDescription("Price refreshed");

    return product;
}
```

This pattern keeps the entity managed after refresh and works well when only a few known entities are involved. If the bulk update affects collections or multiple related entities, handle those parts explicitly.

### 17.1. Avoid Refreshing Before Flush If Keeping Pending Edits

`refresh` can discard unflushed state. If pending edits must be saved, flush first. If they are no longer valid, discard them intentionally and then refresh.

## 18. Pattern 4 — Choose Entity-by-Entity When Lifecycle Matters

Not every multi-row operation should use bulk DML. If each entity needs:

- `@PreUpdate` or listeners.
- Envers revisions.
- Spring Data auditing.
- Domain validation.
- Cascade/orphan removal.
- Per-entity optimistic locking.
- Domain events/outbox entries per change.

then loading entities in chunks and mutating managed instances can be the right choice.

Example:

```java
@Transactional
public int expireOrdersWithLifecycle(Instant now) {
    List<PurchaseOrder> batch = repository
        .findNextPendingBatch(now, PageRequest.of(0, 100));

    for (PurchaseOrder order : batch) {
        order.expire(now);
    }

    entityManager.flush();
    return batch.size();
}
```

For large datasets, loop in batches, flush/clear per chunk, and give each chunk appropriate transaction/retry semantics. This does more work than bulk DML, yet preserves the entity lifecycle.

## 19. Bulk DML with Spring Data: Common Pitfalls

### 19.1. Forgetting @Modifying

```java
@Query("""
    update Product p
    set p.status = :status
    where p.category.id = :categoryId
    """)
int updateCategoryStatus(...);
```

In Spring Data JPA, modifying queries require `@Modifying`; without it, the framework may treat it as a read query and fail because it is not a SELECT.

### 19.2. Missing transaction

Bulk updates/deletes require a transaction. Place `@Transactional` on the service or repository method by design; typically the service layer owns transaction boundaries.

### 19.3. Forgetting to clear after bulk

If the method continues using loaded entities, state can be stale. Consider:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
```

but only when clearing the whole context is safe.

### 19.4. Forgetting to flush before clear

Using `clearAutomatically=true` without flushing pending changes can detach unsynchronized changes and drop them from dirty checking. Use `flushAutomatically=true` when preserving them.

### 19.5. Assuming @Modifying runs callbacks

`@Modifying` merely marks a query as a modifying operation in Spring Data. It does not convert bulk DML into entity-by-entity lifecycle processing.

### 19.6. Assuming the returned int is the count of updated entity objects in context

The return value is the statement's affected row count. It does not mean managed instances were updated or callbacks ran.

## 20. JPQL Bulk Delete and Foreign Keys/Cascades

Example:

```java
@Modifying
@Query("""
    delete from PurchaseOrder o
    where o.status = :cancelled
    """)
int deleteCancelled(@Param("cancelled") OrderStatus cancelled);
```

If `OrderLine` has an FK to `PurchaseOrder` and the database lacks `ON DELETE CASCADE`, bulk delete can fail with an FK constraint violation. JPA cascade mappings are not applied automatically to bulk deletes.

### 20.1. Delete Children First

You can run two bulk statements in the same transaction:

```java
entityManager.flush();

entityManager.createQuery("""
    delete from OrderLine l
    where l.order.id in (
        select o.id from PurchaseOrder o
        where o.status = :status
    )
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();

int parents = entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.status = :status
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();

entityManager.clear();
```

Check dialect/HQL support for subqueries in bulk deletes and FK constraints. If using native SQL, ensure query spaces/cache invalidation are handled properly.

### 20.2. Soft Delete Is a Separate Problem

Bulk `update` setting `deleted=true` can be fast, yet does not invoke `@PreRemove`, does not cascade, and does not apply `remove()`/custom delete mapping behavior automatically. Update audit fields, versions, filters, and cache policies appropriately.

## 21. Bulk Operations and Transaction Atomicity

Two bulk statements inside one transaction can be atomic: if the second fails and the transaction rolls back, the first rolls back too (with transactional tables/databases).

However, if using `REQUIRES_NEW` or a different JDBC connection, atomicity changes. Regression tests should confirm:

- All statements commit together on success.
- Mid-way failures roll back everything that must be atomic.
- Retries do not repeat side effects outside the transaction.
- Affected counts are checked.
- Contexts are not reused after rollback as if state committed.

### 21.1. Rollback Does Not Restore Object References

If `clear()` was called and the transaction rolls back, the database reverts to old state, yet already-detached Java references stay as old objects in memory. They are not reattached automatically. Reload entities inside an appropriate persistence context.

## 22. Bulk Updates in Multi-Tenant Systems

If tables carry a tenant key, bulk queries must include tenant scope:

```java
update Invoice i
set i.status = :expired
where i.tenantId = :tenantId
  and i.status = :pending
  and i.dueAt < :now
```

Do not assume tenant filters apply uniformly across all bulk HQL, native SQL, or JDBC paths. Inspect actual SQL and test that the operation does not affect other tenants' rows.

After bulk operations, the persistence context may hold entities from multiple tenants; clear at an appropriate boundary to prevent stale state. Do not log raw tenant secrets or sensitive data while diagnosing.

## 23. Integration Testing: Reproducing Stale Context

Seed a committed `Product` before the test. Then open a new transaction, load the entity, run a bulk update, demonstrate the old object is stale, then clear and re-read.

Illustrative example:

```java
@SpringBootTest
class BulkUpdateContextIT {

    @Autowired
    private TransactionTemplate transactionTemplate;

    @Autowired
    private EntityManager entityManager;

    @Test
    void bulkUpdateDoesNotRefreshManagedEntity() {
        Long id = seedCommittedProduct("10.00");

        transactionTemplate.executeWithoutResult(status -> {
            Product managed = entityManager.find(Product.class, id);
            assertThat(managed.getPrice())
                .isEqualByComparingTo("10.00");

            entityManager.createQuery("""
                update Product p
                set p.price = :price
                where p.id = :id
                """)
                .setParameter("price", new BigDecimal("99.00"))
                .setParameter("id", id)
                .executeUpdate();

            // Same managed instance can still hold stale state.
            assertThat(managed.getPrice())
                .isEqualByComparingTo("10.00");

            entityManager.clear();

            Product reloaded = entityManager.find(Product.class, id);
            assertThat(reloaded.getPrice())
                .isEqualByComparingTo("99.00");
        });
    }
}
```

This test demonstrates persistence context behavior. `seedCommittedProduct` must run in a transaction committed prior to the measured transaction. If the test method has an outer `@Transactional`, verify context/transaction boundaries and avoid keeping the fixture managed in the same L1.

### 23.1. Testing refresh

Another test confirms:

```java
Product managed = entityManager.find(Product.class, id);

// bulk update...

entityManager.refresh(managed);

assertThat(managed.getPrice())
    .isEqualByComparingTo("99.00");
```

Do not assert that `refresh` preserves unflushed local edits; per refresh semantics, database state is reloaded and local unflushed changes may be overwritten.

### 23.2. Testing bulk delete

- Load entity into context.
- Run bulk delete.
- Confirm the old context still holds the managed object/reference.
- Clear the context.
- Look up the ID again and confirm the row is gone.
- Verify child rows/FK behavior separately.

### 23.3. Testing Spring Data flags

Create two repository methods:

- One with `flushAutomatically=true, clearAutomatically=true`.
- One without `clear`.

Confirm the first flushes pending state before the operation and detaches managed entities afterward. Also ensure callers do not keep mutating detached references.

## 24. Testing Optimistic Locking and Versions with Bulk DML

If the entity has `@Version`, write a test:

1. Seed `Product` and read its current version.
2. Run bulk update with an expected-version predicate.
3. Confirm affected count equals 1.
4. Re-read in a fresh context and confirm version incremented.
5. Re-run with the old version.
6. Confirm affected count equals 0.
7. Confirm the application reports a conflict per policy.

Example:

```java
int updated = repository.changePriceIfVersionMatches(
    productId, expectedVersion, new BigDecimal("99.00")
);

assertThat(updated).isEqualTo(1);

int stale = repository.changePriceIfVersionMatches(
    productId, expectedVersion, new BigDecimal("120.00")
);

assertThat(stale).isZero();
```

Do not use this test to claim JPQL bulk updates automatically apply version semantics; the predicate and increment themselves are written explicitly.

## 25. Testing Callbacks, Auditing, and Envers

If business logic requires callbacks/audits:

- Create and mutate a managed entity; confirm listener/callback runs.
- Run a bulk update on the same field; confirm callbacks are not expected to run.
- Confirm audit fields are set explicitly if the bulk path is still used.
- Check Envers revisions per policy.
- Check outbox/domain events are created properly.

If per-entity auditing is mandatory, bulk DML may be unsuitable. Do not try to fake the lifecycle with a post-bulk callback lacking row-level old/new values.

## 26. Bulk Updates and Query Count/Performance

Bulk DML generally reduces round trips and avoids hydrating thousands of entities. Still, measure:

- Statement count.
- Rows affected.
- Execution time.
- Lock duration.
- Transaction log/WAL volume.
- Index maintenance.
- Connection hold time.
- Replication lag if applicable.
- Cache invalidation cost.

### 26.1. Bulk Is Not Always Faster

A single `UPDATE` across a huge table can lock many rows, generate heavy transaction logs, and cause contention. Splitting batches by primary key/time range can shorten transaction duration, though it changes atomicity.

### 26.2. Chunking Batches with Stable Predicates

Processing by ID range:

```sql
UPDATE purchase_orders
SET status = 'EXPIRED'
WHERE id > ?
  AND id <= ?
  AND status = 'PENDING'
  AND expires_at < ?;
```

Giving each batch its own transaction lowers lock duration, while leaving intermediate states between batches. Design retry/idempotency and affected-count monitoring.

### 26.3. Low Query Count Does Not Mean Low Contention

A single bulk statement can lock more rows than thousands of small updates. Measure lock waits/deadlocks and transaction durations on a real database.

## 27. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Bulk update succeeded yet getters return old values | Managed entities in L1 were not synced | Clear and re-query, or refresh entity |
| Second `find()` still returns old data | Entity is already in persistence context | Clear/detach/refresh before reading |
| After `clearAutomatically`, other edits vanish | Clear detached the whole context before flushing pending edits | Use `flushAutomatically` or separate contexts/transactions |
| Entity reference after clear fails to update | Object is detached | Re-query and use the new managed instance |
| Refresh wipes Java edits | Refresh overwrote unflushed state | Flush first or discard local edits intentionally |
| Bulk delete fails FK | JPA cascade does not run on bulk DML | Delete children explicitly or use appropriate DB cascade |
| `@PreUpdate` does not fire | Bulk DML bypasses entity lifecycle | Use entity updates or set audit fields explicitly |
| Envers misses per-row entries | Bulk DML skips entity event path | Use entity operations or a separate audit strategy |
| Version doesn't increment / conflicts missed | Bulk DML doesn't apply optimistic locking like managed updates | Explicit version predicate and increment |
| Deleted entity still exists in Java | Persistence context not cleared | Clear/detach and re-query |
| Collection still holds deleted children | Collection/child entities stale | Refresh graph properly or clear and reload |
| JDBC update done yet Hibernate returns cached data | External writer bypassed Hibernate | Clear L1 and evict affected shared caches |
| Native query fails to invalidate cache properly | Hibernate unaware of affected query spaces | Register synchronized spaces/evict regions |
| Bulk update misses pending entity edits | Flush mode/transaction boundary | Flush explicitly before DML |
| Bulk query errors outside transaction | `executeUpdate()` requires a transaction | Run inside a transaction |
| Affected row count is 0 | Predicate mismatch or version/state changed | Handle idempotency/conflicts per business logic |
| Fast query yet missing audit | Used bulk where lifecycle was needed | Switch to entity-by-entity or separate audit |
| Lazy getter throws after clear | Entity is detached and association unloaded | Query DTO/fresh graph in open context |
| Bulk operation touches another tenant | Missing tenant predicate or filter skipped | Add explicit tenant scope and integration tests |
| Bulk update causes lock contention | Single statement hits too many rows | Chunk in controlled batches and measure lock duration |

## 28. Process for Choosing a Handling Strategy

When code needs to run bulk DML and then keep reading/writing:

1. Identify which entities/collections are already loaded in the persistence context.
2. Identify which tables/entities the bulk statement touches and which graphs could be affected.
3. Identify any pending changes that must be preserved.
4. Flush before bulk DML if changes must be kept/ordered.
5. Execute the bulk statement and inspect the affected count.
6. If old managed objects are no longer needed, clear the context.
7. If only a few specific entities are needed, refresh them after handling pending changes.
8. If callers need a fresh graph, re-query a DTO/entity graph with an explicit fetch plan.
9. Check whether L2/query caches or external writers require eviction.
10. Verify version, callbacks, cascade, audit, and authorization semantics.
11. Verify transaction commit/rollback and concurrency.
12. Write an integration test guarding this boundary.

### 28.1. Decision Tree

```mermaid
flowchart TD
    A["Need bulk update/delete"] --> B{"Are related managed entities used afterward?"}
    B -- "No" --> C["Run bulk in a dedicated transaction"]
    B -- "Yes" --> D{"Only a few specific entities?"}
    D -- "Yes" --> E["Flush if needed, bulk DML, refresh entity"]
    D -- "No" --> F{"Safe to discard all managed state?"}
    F -- "Yes" --> G["Flush, bulk DML, clear, re-query"]
    F -- "No" --> H["Split transaction/context or avoid bulk DML"]
    C --> I["Check count, cache, and commit"]
    E --> I
    G --> I
    H --> I
```

## 29. When Should Bulk DML Be Avoided?

Avoid bulk DML or evaluate carefully if:

- Each entity needs individual validation.
- Callbacks/listeners contain business logic.
- Envers must capture per-entity revisions.
- Cascade/orphan removal is required.
- Per-record optimistic locking is part of the contract.
- Domain events must be emitted per change.
- A wide managed graph is actively used in the same transaction.
- Native SQL struggles to guarantee tenant/security predicates.
- Audit/compliance requires row-level old/new values.

Bulk DML works well when transforming sets of rows under explicit predicates, without depending on entity lifecycles, and with clear policies for versions, auditing, caching, contexts, and concurrency.

## 30. Practice Exercises

**Exercise 1 — Reproduce a stale entity.** Load `Product` into the persistence context, run a JPQL bulk price update, read the getter, and compare with state after `clear`/reload.

**Exercise 2 — Compare `find()`.** Call `find()` with the same ID after a bulk update. Explain why L1 can return the same instance.

**Exercise 3 — Flush before DML.** Mutate a managed entity and then run a bulk update whose predicate references the edited field. Compare behavior with explicit flush vs. `FlushModeType.COMMIT`.

**Exercise 4 — Clear after DML.** Call `clear()` and re-query. Confirm old references are detached and no longer dirty-checked.

**Exercise 5 — Refresh one entity.** Bulk-update a `Product` and call `refresh()`. Try with and without pending local edits to observe state overwriting.

**Exercise 6 — Spring Data flags.** Use `@Modifying(flushAutomatically=true, clearAutomatically=true)`. Confirm pending changes flush and the entire context clears.

**Exercise 7 — Clearing too early.** Hold two managed entities, edit both, bulk-update one type, and `clear` without flushing. Observe unflushed edits lost from context.

**Exercise 8 — Bulk delete and FKs.** Create an `Order` with `Line`s, try bulk-deleting the parent. Resolve via child-first deletion or DB cascade and test results.

**Exercise 9 — Version guard.** Write a bulk update with `where version = :expectedVersion` and `version = version + 1`; verify a stale version returns affected count 0.

**Exercise 10 — Callbacks.** Compare `@PreUpdate` when mutating a managed entity vs. bulk JPQL. Confirm callbacks do not fire per bulk row.

**Exercise 11 — Envers.** Compare audit history of entity updates vs. bulk updates; establish an appropriate policy.

**Exercise 12 — Stale collection state.** Load `Order.lines`, bulk-update/delete `OrderLine`, inspect the old collection, and reload the aggregate.

**Exercise 13 — Native SQL.** Run a native update, clear L1, and inspect L2/query cache behavior per your Hibernate/cache provider.

**Exercise 14 — JDBC writer.** Use `JdbcTemplate` to update a table cached by Hibernate. Design eviction and test it.

**Exercise 15 — Tenant safety.** Bulk-update scoped by tenant ID and confirm rows of other tenants are untouched.

**Exercise 16 — Concurrency.** Two transactions run a conditional bulk update on the same row simultaneously; verify only one receives affected count 1.

**Exercise 17 — Performance.** Compare bulk updates against entity-by-entity updates on 10, 1,000, and 100,000 rows; measure duration, memory, locks, and audit overhead.

## 31. Self-Check Questions

**1. Why can a managed entity be stale after a JPQL bulk update?**

Because bulk DML executes directly against the database and does not synchronize entity instances inside the persistence context.

**2. Does `find()` with the same ID guarantee re-reading the database?**

No. If the entity is already managed in L1, `find()` can return the existing instance.

**3. What does `flush()` do?**

Pushes pending changes from the persistence context to the database within the current transaction.

**4. What does `clear()` do?**

Detaches all managed entities from the current persistence context; it does not commit the transaction and does not automatically evict the L2 cache.

**5. How does `refresh()` differ from `clear()`?**

`refresh` reloads one managed entity and overwrites local state; `clear` detaches the entire context.

**6. Why flush before clearing?**

To avoid dropping unsynchronized pending changes from dirty checking.

**7. What bug can `clearAutomatically=true` cause?**

It detaches every entity in the context, including unrelated entities the caller intended to keep modifying.

**8. Does bulk DML invoke `@PreUpdate`/`@PreRemove`?**

It does not run per-row lifecycle callbacks like entity-by-entity operations.

**9. Does bulk delete execute JPA cascades?**

Not per entity lifecycle cascading; explicit DML or appropriate database referential actions are needed.

**10. Does bulk update automatically increment `@Version` and check stale versions like managed updates?**

Not per automatic entity-update optimistic locking semantics; explicit predicates/increments must be written if needed.

**11. Does bulk DML automatically fix already-loaded collections?**

No. Child entities and collections in the context can become stale.

**12. Is the L2 cache the same as the persistence context?**

No. L2 is a shared cache; clearing L1 does not mean evicting L2/query caches.

**13. When should `refresh` be used instead of `clear`?**

When only a few managed entities need syncing and you need to keep using those exact instances.

**14. Why can bulk DML be unsuitable when using Envers?**

Because bulk operations do not pass through the per-row entity event path like normal entity updates.

**15. Where should bulk DML live?**

Inside an intentional transaction/service boundary, checking affected counts and handling context/cache/version/audit before callers use fresh state.

## 32. Key Takeaways

- Bulk JPQL/HQL/native DML mutates the database directly; **managed entities and collections in the persistence context are not synchronized automatically**.
- `find()` with the same ID in the same context can return the old managed instance due to L1 caching.
- A common pattern is **flush -> bulk DML -> clear -> re-query** when discarding all managed state is safe.
- `flush()` pushes pending changes to the database; it does not refresh entities after a bulk statement.
- `clear()` detaches all managed entities, does not commit transactions, and does not evict L2/query caches.
- `refresh(entity)` reloads one entity yet can overwrite unflushed local changes; it does not guarantee refreshing an entire graph.
- Spring Data `@Modifying` has `flushAutomatically` and `clearAutomatically`; pick flags based on context and caller lifecycles.
- Bulk DML skips entity callbacks/cascades/orphan removal unlike entity-by-entity operations; Envers/auditing requires separate policies.
- Bulk updates do not apply managed-entity optimistic locking/version semantics automatically; write expected-version predicates and increments explicitly when needed.
- Native SQL/JDBC outside Hibernate may require synchronized query spaces and explicit cache eviction; clearing L1 is still required.
- Bulk DML is efficient for large row sets, yet locks, transaction logs, tenant predicates, auditing, and business invariants must be evaluated.
- When per-entity lifecycles are required, use batched managed entity operations instead of bulk DML.

### References

- [Jakarta Persistence 3.1 Specification — Bulk Update and Delete Operations](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence 3.1 Specification — Persistence Context and Synchronization](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Hibernate ORM 6.6 User Guide — HQL Mutation Queries](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#hql-mutation-queries)
- [Hibernate ORM 6.6 User Guide — Native SQL Queries](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#sql)
- [Hibernate ORM 6.6 User Guide — Second-level Cache](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#caching)
- [Hibernate ORM 6.6 JavaDoc — NativeQuery](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/NativeQuery.html)
- [Spring Data JPA Reference — Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
