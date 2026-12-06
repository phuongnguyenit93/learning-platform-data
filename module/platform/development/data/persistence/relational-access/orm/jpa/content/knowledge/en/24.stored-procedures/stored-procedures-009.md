# Resynchronizing the Persistence Context When a Procedure Modifies Managed Data

In an application using **Jakarta Persistence (JPA)**, an entity may already be loaded into an `EntityManager` in a *managed* state while a **stored procedure** directly modifies the corresponding rows in the database. In that situation, the data in the database has changed, yet the Java object held by the application **is not necessarily updated**. To handle this properly, you must understand the boundary between transactions, the *persistence context*, and cache layers, and actively resynchronize at the right moment.

## 1. The problem: database changes while entities hold stale state

The *persistence context* is the set of entities managed by an `EntityManager`, typically bound to a transaction in a Spring application. For each entity type and primary key pair, the context maintains a single managed Java instance and tracks changes for *dirty checking*. This also serves as the **first-level cache**.

For example, the application loads order `id = 42`:

```java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
System.out.println(order.getStatus()); // PENDING
```

Then a procedure `sp_approve_order` updates the corresponding row to `APPROVED` using SQL inside the database. If the procedure runs inside the same transaction, the state can become:

| Location | `status` | `version` (if using optimistic locking) |
| --- | --- | --- |
| Row in database after procedure | `APPROVED` | `6` |
| Managed `order` object | `PENDING` | `5` |

JPA knows about changes made through managed entities and operations tracked by the provider. However, the provider **cannot automatically infer every side effect inside a stored procedure**. Calling `find(PurchaseOrder.class, 42L)` again in the same context can also return **the same stale object**, because `find()` prioritizes entities already managed.

Common consequences:

- Reading `order.getStatus()` returns stale data even though the procedure succeeded.
- Subsequent business rules, API responses, or calculations rely on stale state.
- A subsequent `flush()` may partially overwrite the procedure's changes or throw `OptimisticLockException` because the `@Version` column incremented in the database.
- Previously loaded associations, child lists, and second-level caches may still hold inaccurate information.

> **Distinction:** `flush()` pushes changes *from the persistence context down to the database*. `refresh()` reloads state *from the database up into a managed entity*. The two operations solve synchronization in opposite directions.

## 2. Safe sequence around a stored procedure call

For a procedure that modifies an already-loaded entity, the workflow is typically:

1. Ensure JPA operations and the procedure participate in the intended transaction.
2. Call `entityManager.flush()` if there are pending changes that the procedure needs to read or process. Explicit flushing makes operation order easy to control.
3. Execute the procedure and handle results or errors returned by the database.
4. Use `entityManager.refresh(entity)` for a specific entity, or `clear()`/`detach()` and re-query if changes span multiple entities.
5. Consider invalidating the second-level cache and query cache when the procedure modifies data beyond what the provider tracks.
6. Only continue business processing using synchronized entities or query results.

```mermaid
flowchart TD
    A[Entity is already in persistence context] --> B[flush necessary JPA changes]
    B --> C[Execute stored procedure]
    C --> D{Which data was modified?}
    D -->|One specific entity| E[refresh managed entity]
    D -->|Multiple entities or associations| F[clear or detach then reload]
    E --> G[Continue processing with fresh data]
    F --> G
```

Do not assume that calling `execute()`, completing the procedure, or committing the transaction automatically replaces every value inside managed Java entities. Likewise, do not call `flush()` a second time as a way to "re-read": that operation has no data-refreshing capability.

## 3. Approach 1: `EntityManager.refresh()` for a specific entity

`refresh(entity)` reloads the persistent state of a managed entity from the database and overwrites the corresponding values in the current object. This fits when you know the procedure modifies a single row that the application currently holds.

Suppose the business domain has this entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected PurchaseOrder() {}

    public OrderStatus getStatus() {
        return status;
    }
}
```

`OrderStatus` is an application enum, e.g., containing `PENDING`, `APPROVED`, `REJECTED`. A service calls the procedure and resynchronizes the entity as follows:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.StoredProcedureQuery;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApprovalService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public OrderStatus approve(Long orderId) {
        PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
        if (order == null) {
            throw new EntityNotFoundException("Order not found: " + orderId);
        }

        // Write pending JPA changes before running the procedure.
        entityManager.flush();

        StoredProcedureQuery procedure =
                entityManager.createStoredProcedureQuery("sp_approve_order");
        procedure.registerStoredProcedureParameter(
                "p_order_id", Long.class, ParameterMode.IN);
        procedure.setParameter("p_order_id", orderId);
        procedure.execute();

        // Procedure modified the row in DB; reload the managed entity.
        entityManager.refresh(order);
        return order.getStatus();
    }
}
```

This example assumes the procedure exists and supports the named parameter `p_order_id`; procedure definition syntax, invocation, and named parameter support can differ across databases and JPA providers. Spring-managed transactions ensure the service's operations join the same transaction when the datasource is configured appropriately. The procedure should not perform transaction operations itself that break the desired transaction scope.

**Points to note when using `refresh()`:**

- The argument must be a managed entity. If the entity was `detach()`ed or the context was `clear()`ed, you must `find()` again before `refresh()`; passing a detached object can throw `IllegalArgumentException`.
- `refresh()` **overwrites unflushed changes** on that entity. If you want to keep Java changes, order operations carefully and flush deliberately before refreshing.
- `refresh()` only refreshes the target entity per JPA semantics and cascade-refresh settings. Do not assume all related entities or already-initialized collections are also fully synchronized.
- If the procedure **deleted** the entity's row, `refresh()` can fail because the row no longer exists; handle deletions by discarding old references and re-querying.
- Reloading only sees data the current transaction is permitted to see under the database's isolation level. `refresh()` does not bypass transaction isolation rules.

## 4. Approach 2: `clear()` or `detach()` and reload

When a procedure updates many rows, multiple entity types, changes associations, inserts/deletes child rows, or affects a query result set, calling `refresh()` on each entity can miss things. In those cases, it is usually easier to control by evicting old objects from the context and re-querying.

```java
@Transactional
public PurchaseOrder approveAndReload(Long orderId) {
    PurchaseOrder oldOrder = entityManager.find(PurchaseOrder.class, orderId);
    if (oldOrder == null) {
        throw new EntityNotFoundException("Order not found: " + orderId);
    }

    entityManager.flush();
    callApproveProcedure(orderId); // Application's stored-procedure helper method.

    entityManager.clear();
    // oldOrder is detached; do not continue using it to read new state.
    return entityManager.find(PurchaseOrder.class, orderId);
}
```

`clear()` detaches **every** entity in the context; unflushed changes can be lost. Therefore, consider the context scope and call `flush()` first if you want to keep prior changes. If you only need to evict one object, you can use:

```java
entityManager.flush();
callApproveProcedure(orderId);

entityManager.detach(order);
PurchaseOrder reloaded = entityManager.find(PurchaseOrder.class, orderId);
```

`detach(order)` removes only one entity from the context; other managed entities can remain stale. In addition, the original `order` variable still points to the **old detached object**. When using `clear()` or `detach()`, pass the **newly loaded** object to subsequent processing steps.

If the procedure modified child tables, an already-loaded `order.getItems()` list, or a related aggregate, reload those parts properly. You can run a fresh query after `clear()`, combining `JOIN FETCH` or `EntityGraph` when the application needs a specific set of associations. A standalone `refresh(order)` call is not a guarantee that the entire object graph is reloaded.

## 5. Distinguishing the persistence context from the second-level cache

An application may also have a **second-level cache** shared across `EntityManager`s, for example when Hibernate caching is configured. Stored procedures updating the database directly can make these caches stale, especially when the provider does not know which tables or entities were modified.

| Tool | Scope of impact | What it does **not** do |
| --- | --- | --- |
| `entityManager.flush()` | Writes pending JPA changes to the database | Does not reload data modified by the procedure |
| `entityManager.refresh(entity)` | Reloads one managed entity | Does not refresh all other entities by default |
| `entityManager.detach(entity)` | Removes one entity from the current context | Does not clear the whole context or second-level cache |
| `entityManager.clear()` | Removes all entities from the current context | Does not clear the second-level cache automatically |
| `entityManagerFactory.getCache().evict(type, id)` | Evicts the second-level cache entry for one entity when caching is supported | Does not change managed entities in the current context |

If you know the procedure updated order `42`, you can evict the corresponding second-level cache entry before reloading:

```java
entityManager.flush();
callApproveProcedure(orderId);

entityManager.getEntityManagerFactory()
             .getCache()
             .evict(PurchaseOrder.class, orderId);

entityManager.clear();
PurchaseOrder freshOrder = entityManager.find(PurchaseOrder.class, orderId);
```

JPA provides `Cache.evict(Class, id)`, `Cache.evict(Class)`, and `Cache.evictAll()` to clear entity caches at progressively broader scopes. **Evict only what is needed**, because `evictAll()` can degrade caching effectiveness across the entire application. Second-level cache and query cache are distinct mechanisms: if Hibernate's or another provider's query cache is enabled, invalidating cached query results after direct modifications may require provider-specific APIs or settings. Do not assume JPA's `Cache.evict()` handles every query cache.

Calling `clear()` then `find()` is also insufficient if stale data can still come from the second-level cache. Conversely, merely calling `evict()` on the second-level cache does not update Java objects still managed in the current context. In cached systems, you usually need to address **both layers**.

## 6. When a procedure affects `@Version` and optimistic locking

An entity using `@Version` is normally checked by JPA to detect concurrent updates. For example, a procedure changing an order's status:

```sql
-- Illustrative SQL; exact procedure syntax depends on the DBMS.
UPDATE purchase_orders
SET status = 'APPROVED',
    version = version + 1
WHERE id = :order_id;
```

Suppose the managed entity still has `version = 5`, while the database now has `6`. If you continue modifying the old entity and flush, the update statement may fail the version check and JPA will throw `OptimisticLockException`. This demonstrates the danger of using stale managed state; **do not disable optimistic locking to dodge the error**.

If a procedure intentionally modifies data of a `@Version`-annotated entity, align versioning rules with JPA updates. Updating the `version` column inside the procedure must match the data type and optimistic locking mechanism in use; hand-written procedures should also include version-check conditions when write contention is possible. After the procedure, `refresh()` or reloading brings the new version onto the entity, yet **does not replace conflict checks** inside the procedure's SQL.

If the procedure **does not** update `version` despite modifying JPA-managed columns, the system risks missing conflicts or overwriting data later. That is a coordination design flaw between JPA and the procedure that cannot be solved purely by calling `refresh()`.

## 7. Choosing a strategy based on the scope of changes

| Scenario | Usually suitable handling |
| --- | --- |
| Procedure modifies columns of a single managed entity | `flush()` if needed, call procedure, then `refresh(entity)` |
| Procedure modifies many entities of the same type | `flush()`, call procedure, consider `clear()` and re-query needed datasets |
| Procedure adds/deletes child rows or alters associations | Invalidate old references/collections and reload the needed graph |
| Procedure modifies data cached in second-level cache | Evict affected entity/region, and refresh or clear the persistence context |
| Procedure modifies data cached by query cache | Apply provider-specific query-cache invalidation mechanism |
| Procedure deletes a managed entity's row | Drop the old managed reference, re-query, and handle missing-row cases |
| Procedure is read-only without modifying data | Usually no entity refresh needed solely because a procedure ran |

Never use `merge()` as a way to "re-read from the database." `merge()` copies state from a detached entity onto a managed entity and can cause stale data to be written back to the database on flush. To obtain fresh state, use `refresh()` or reload after removing stale state from the context.

## 8. Common mistakes and how to avoid them

**Mistake 1 — Calling `find()` again and still seeing stale data.** Within the same persistence context, `find()` can return the already-managed entity. Call `refresh(entity)` or `clear()`/`detach()` then `find()` again, while also considering the second-level cache if enabled.

**Mistake 2 — Calling `refresh()` before flushing changes that must be kept.** `refresh()` can overwrite new values that exist only in Java. Decide which changes must be persisted before the procedure, call `flush()` at the right point, and only afterward synchronize from the database.

**Mistake 3 — Refreshing only the parent entity when the procedure modified child lists.** An already-initialized collection may hold stale state. Refresh or reload the specific affected associations; in complex cases, `clear()` and re-querying the aggregate is easier to reason about.

**Mistake 4 — Evicting the second-level cache without clearing the current context.** Managed entities remain the old Java objects. Refresh or evict the first-level objects accordingly.

**Mistake 5 — Calling `clear()` while many unflushed changes remain.** Unwritten changes can be lost, and all old entities become detached. Call `clear()` only at appropriate transaction points and switch to the newly loaded entities.

**Mistake 6 — Assuming finishing the procedure means data is committed.** Procedure execution succeeding and transaction commit are two separate events. When a procedure joins an open transaction, changes normally commit only when the transaction completes; visibility from other transactions still depends on isolation and commit.

**Mistake 7 — Relying on `@Modifying(clearAutomatically = true)` as a universal guarantee for all procedures.** This attribute primarily serves Spring Data JPA `@Modifying` methods executing update/delete statements; do not infer every `@Procedure` method automatically clears/refreshes the persistence context. With stored procedures, control synchronization explicitly in the service and verify real provider behavior.

## 9. Design principles for real applications

Ideally, every procedure call has an explicit **data-impact contract**: which tables or entities are modified, whether `@Version` changes, whether relational rows are inserted/deleted, whether it manages its own transactions, and which caches may be affected. From that contract, the service chooses the exact scope of refresh or invalidation.

Keeping **flush → call procedure → synchronize → continue processing** close together avoids accidentally using stale references. If a procedure modifies data broadly, keep transactions short, reload only what is actually needed for subsequent steps, and avoid holding many managed entities too long. When a procedure touches rows updated concurrently by multiple transactions, combine versioning, locking, and isolation at the database/JPA layers; resynchronizing the persistence context alone does not resolve concurrency issues.

When writing integration tests for a procedure, create a scenario where the entity is loaded with `find()` **before** calling the procedure, and verify state **after** `refresh()` or reloading. Test cases where the procedure changes associations, versions, and cached data if those features are enabled; testing only with a brand-new `EntityManager` from scratch can miss stale-state bugs in an active context.

**Takeaway:** JPA manages entity state in the persistence context, whereas a stored procedure can modify the database outside the direct observation of dirty checking. When both mechanisms operate on the same data, the application must proactively decide when to flush, refresh managed state, and invalidate relevant caches so subsequent business steps work with consistent data.
