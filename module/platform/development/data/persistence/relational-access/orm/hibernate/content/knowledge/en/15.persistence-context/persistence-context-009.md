# Distinguishing Refreshing, Detaching from Context, and Evicting Second-Level Cache in Hibernate

In Hibernate, a previously loaded entity can continue holding **stale values** even after the database record was updated by another transaction, a native SQL statement, or an external system. Beginners often try calling `refresh()`, `detach()`, `clear()`, or `evict()` to "clear the cache". However, these four operations **are not equivalent**: they act on different targets and scopes.

Two state-holding layers must be kept distinct:

- **Persistence Context / first-level cache (L1):** tied to a stateful `EntityManager` or Hibernate `Session`; holds **managed entities**, object identity, and data serving dirty checking.
- **Second-level cache (L2):** optional, typically shared across multiple sessions of the same `SessionFactory`; stores cached data per entity/collection and configured policies. L2 **does not** make entities from different sessions the same Java object.

Quick rule:

| What Do You Want to Do? | Usually Appropriate API | Scope of Impact |
| --- | --- | --- |
| Re-read the latest state *visible within the transaction* for a managed entity | `EntityManager.refresh(entity)` | The specified managed entity; may cascade if mapping requires |
| Stop managing one specific entity in the current session | `EntityManager.detach(entity)` | One entity in L1; may cascade DETACH |
| Remove all managed entities from the current Persistence Context | `EntityManager.clear()` | The entire L1 of that `EntityManager` |
| Evict one record or one entity region from L2 | `EntityManagerFactory.getCache().evict(...)` | Shared second-level cache |
| Evict all **entities** from JPA L2 cache | `EntityManagerFactory.getCache().evictAll()` | Provider-managed L2 entities |
| Evict other cache regions with Hibernate-specific API | `SessionFactory.getCache().evict...` | Entity, collection, query cache regions per API |

**Key point:** clearing L2 does not remove entities sitting in L1; conversely, `clear()` does not empty L2. Meanwhile, `refresh()` is primarily about *refreshing a managed entity's values*, not "disabling all caches".

## 1. The Big Picture: Where an Entity Is Fetched From

Suppose a product management application has record `Product#10`. When calling `find(Product.class, 10L)` inside a Persistence Context, Hibernate may:

1. Check whether the entity already exists in the current session's **L1**.
2. If not, check whether data can be fetched from a configured **L2**.
3. If there is no suitable cache hit, fetch data from the **database**.
4. Construct or restore a managed entity in L1.

```mermaid
flowchart TD
    CALL["em.find(Product.class, 10L)"] --> L1{"Product#10 already in L1?"}
    L1 -- Yes --> OBJECT["Return the same managed object"]
    L1 -- No --> L2{"Valid data in L2?"}
    L2 -- Yes --> BUILD["Create managed instance in L1"]
    L2 -- No --> SQL["SELECT from database"]
    SQL --> BUILD
    BUILD --> RESULT["Return managed Product"]
```

This is a **conceptual model**. Actual SQL also depends on fetch plans, transactions, `CacheMode`, JPA cache hints, locks, proxies, and provider rules.

### Example Entity

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    private String name;

    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Long getVersion() { return version; }

    public void rename(String newName) {
        this.name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
```

Assume the database initially contains:

```sql
INSERT INTO products(id, name, price, version)
VALUES (10, 'Mechanical Keyboard', 100.00, 0);
```

From here, we compare the operations when `Product#10`'s data changes.

## 2. L1 Is Not L2: Scope and Ownership

An `EntityManager` has its own Persistence Context. When an entity is loaded, Hibernate keeps the object along with the read state; changes to managed entities are detected via dirty checking.

```java
Product a = em.find(Product.class, 10L);
Product b = em.find(Product.class, 10L);

System.out.println(a == b); // true in the same Persistence Context.
```

This is the **identity guarantee** of the Persistence Context for the same entity identity, not a property of L2. Even if L2 is disabled, two `find` calls in the same context still typically return the same Java reference.

Across two independent contexts:

```java
Product a = em1.find(Product.class, 10L);
Product b = em2.find(Product.class, 10L);

System.out.println(a == b); // Typically false.
```

Even when both load data from L2, each context still has its own managed object.

| Characteristic | L1 / Persistence Context | L2 |
| --- | --- | --- |
| Scope | One `EntityManager` / `Session` | Usually one `EntityManagerFactory` / `SessionFactory` |
| Enabled by default | Built into stateful contexts | Depends on configuration and provider/cache region |
| Holds managed Java objects | Yes | Must not be understood as the same managed Java instance |
| Dirty checking | Yes | No |
| Guarantees same object on re-find in same context | Yes | No |
| Can retain stale state after external DB update | Yes | Possible |
| Cleared by `clear()` | Yes | No |
| Cleared by JPA `Cache.evict()` | No | Yes |

Some systems also have a **query cache**, Spring caches, Redis/CDNs, browser caches, or custom application caches. Those caches represent additional scopes; clearing L1/L2 does not implicitly clear them.

## 3. `refresh()`: Refreshing a Managed Entity

`EntityManager.refresh(entity)` instructs the provider to **re-fetch the entity's state from the database**, and **overwrite the current state** of the managed entity with the read values.

```java
Product product = em.find(Product.class, 10L);

// Record may have changed in another transaction.
em.refresh(product);

System.out.println(product.getName());
```

Key points:

- The passed object must be a **managed entity** of the active context.
- Hibernate refreshes **that entity's state**, without detaching it.
- The Java reference remains the active managed object.
- **Unsaved** in-memory edits on the refreshed entity can be overwritten.
- The refresh operation can propagate to associations declaring cascade `REFRESH` or `ALL` per mapping; not necessarily just one object in every case.
- Observed results depend on **transaction isolation** and commits of other transactions.

### Example of Stale State and `refresh`

Suppose the application loaded:

```java
Product p = em.find(Product.class, 10L);

// At load time: p.name = "Mechanical Keyboard".
```

Another connection/transaction commits:

```sql
UPDATE products
SET name = 'Wireless Keyboard'
WHERE id = 10;
```

In the old `EntityManager`:

```java
Product again = em.find(Product.class, 10L);

System.out.println(again == p); // true.
System.out.println(again.getName()); // May still be old name from L1.
```

When calling:

```java
em.refresh(p);

System.out.println(p.getName());
// May be "Wireless Keyboard" if the transaction sees
// the committed update from the other connection.
```

`refresh` differs from `detach` in that object `p` **remains managed**. Hibernate does not require creating a new object after refresh.

### Does Refresh Lose Unflushed Changes?

**Possibly yes, and this is a risk to remember.**

```java
Product p = em.find(Product.class, 10L);

p.rename("Draft edited on screen"); // Not flushed yet.

em.refresh(p); // Re-reads from database, overwrites local state.

System.out.println(p.getName()); // No longer guaranteed to be the edited name.
```

If you want to keep changes, clarify business intent before refreshing. Calling `flush` on changes to preserve within the transaction is one option, though `flush` runs SQL and can raise conflicts; moreover, **flush is not commit**. If you genuinely want to discard local changes, `refresh` may fit the intent, yet do not use it blindly to "solve cache".

### Can a Detached Entity Be Refreshed Directly?

Per the JPA model, `refresh` requires a managed entity. Calling `em.refresh(detachedEntity)` can throw `IllegalArgumentException`. Load a managed instance in the right context first and refresh that instance if needed:

```java
Product managed = em.find(Product.class, detached.getId());
em.refresh(managed);
```

Do not assume the original detached object also gets its values updated; it is a different reference.

### How Does Transaction Isolation Affect This?

Re-fetching from the database does not mean "seeing every newest system-wide value regardless of transaction".

Under a snapshot/repeatable-read transaction isolation, the current transaction may continue observing its old snapshot. Under READ COMMITTED, a new query can typically see data committed by other transactions before the read starts, depending on the DBMS.

Therefore, verify:

- Has the external transaction **committed**?
- What isolation level is the reading transaction using?
- Do locks or version policies apply?
- Does read-replica routing cause replication lag?

`refresh` is not a way to bypass database consistency rules.

### When Is Refresh Appropriate?

- You know a record was **modified outside Hibernate** and need to synchronize a managed entity.
- A stored procedure/trigger updated columns the application wants to read back.
- A workflow intentionally wants to **discard local changes** and restore database state.
- You need fresh values for an entity held in a long Persistence Context, accepting re-read cost and transaction rules.

If the transaction can end and a new transaction/context can open, avoiding holding managed entities long-term is often a simpler design.

## 4. `detach()`: Removing One Entity from the Persistence Context

`EntityManager.detach(entity)` causes the entity to **stop being managed** by the current context. The Java object still exists with its data in Java memory, yet Hibernate no longer tracks changes on that object in this context.

```java
Product p = em.find(Product.class, 10L);

System.out.println(em.contains(p)); // true.

em.detach(p);

System.out.println(em.contains(p)); // false.

p.rename("Name changed only on detached object");
```

Edits after `detach` are not automatically synchronized by dirty checking of the context that detached it.

### Scope of Detach

- Primarily affects **one entity** in the current L1.
- Does not empty the entire L1.
- Does not automatically delete the database row.
- Does not clear the L2 cache.
- Can cascade to related entities if the mapping declares `CascadeType.DETACH` or `ALL`; check association mappings for exact scope.

### Does Detach Mean "Delete Entity from Database"?

**No.** Two concepts are often confused:

```java
em.detach(p); // Stops tracking object p in the context.

em.remove(p); // Schedules deleting the entity record per JPA lifecycle.
```

`remove` has persistence deletion semantics and can lead to `DELETE` on flush. `detach` merely separates the object from the context; it is not a row-deletion statement.

### Unflushed Changes Can Be Lost

```java
Product p = em.find(Product.class, 10L);

p.rename("Local draft");
em.detach(p); // Unflushed change is no longer tracked by context.
```

If no flush happened before detach, that change is generally **not synchronized further by the persistence context** after detaching.

However, if Hibernate already flushed an `UPDATE` to the database in the same transaction beforehand, `detach` does not reverse the executed SQL. Undoing an already-flushed change may require **transaction rollback** or a valid compensating write, not detach.

### When Is Detach Useful?

- Wanting to stop managing **one entity** while keeping other entities in the context.
- Needing to treat an object like a temporary DTO/snapshot without further edits triggering dirty checking.
- Reducing managed entity counts in a long transaction without clearing everything.
- Intentionally detaching an object before crossing a lifecycle boundary, understanding that uninitialized lazy associations may fail to load afterward.

Still, detach does not make the object a deep copy or "freeze" its data; Java code can still mutate fields and collections. When an immutable snapshot is needed for an API response, a dedicated DTO/value object is usually better.

## 5. `clear()`: Emptying the Entire Current Persistence Context

`EntityManager.clear()` **detaches all managed entities** in the current context.

```java
Product p1 = em.find(Product.class, 10L);
Product p2 = em.find(Product.class, 11L);

System.out.println(em.contains(p1)); // true.
System.out.println(em.contains(p2)); // true.

em.clear();

System.out.println(em.contains(p1)); // false.
System.out.println(em.contains(p2)); // false.
```

In short: `clear()` **removes entries from L1**, rather than deleting DB data or emptying L2.

### Comparing `detach` and `clear`

| Operation | Which Entities Stop Being Managed? | Other Entities in Context |
| --- | --- | --- |
| `detach(p1)` | `p1`, plus cascades if configured | Stay managed |
| `clear()` | All managed entities | No longer managed in this context |

### After `clear`, Does `find` Yield a New Object?

```java
Product before = em.find(Product.class, 10L);

em.clear();

Product after = em.find(Product.class, 10L);

System.out.println(before == after); // Typically false.
```

The later `find` must restore a new managed instance for the context. Yet the data can come from **L2** if L2 is enabled and the entry is valid, not necessarily querying the database.

Therefore, **`clear` does not guarantee reading data directly from the DB**.

### Major Risk: Unflushed Changes Are Dropped

```java
Product p = em.find(Product.class, 10L);

p.changePrice(new BigDecimal("120.00"));

em.clear(); // Drops management of p and pending changes sitting in L1.
```

Without flushing beforehand, the price change will normally not be saved at commit; `p`'s state remains solely a detached object in Java memory.

Common pattern in batch processing:

```java
for (int i = 0; i < products.size(); i++) {
    Product product = products.get(i);
    em.persist(product);

    if ((i + 1) % 50 == 0) {
        em.flush(); // Send pending changes down to DB.
        em.clear(); // Free context of managed entities.
    }
}

em.flush();
em.clear();
```

The example assumes `Product` instances are new entities with suitable mappings/generators and an orchestrating layer opened a transaction. `flush` does not commit; the transaction can still roll back. The goal of `clear` in batches is shrinking L1, not clearing L2.

### Clear Is Not Rollback

Separate three questions:

- **Want to discard unflushed data in L1?** `clear` stops tracking pending changes, yet is not a safe transaction recovery mechanism for all cases.
- **Want to abort the entire transaction?** Use `rollback` via the transaction manager.
- **Want to re-fetch database data?** Use `refresh` on a managed entity or an appropriate reload method.

If a `DELETE` or `UPDATE` has already been flushed, `clear` does not undo that SQL statement. The transaction can still commit the flushed changes.

## 6. `Cache.evict()`: Evicting Part of the Second-Level Cache

In JPA, `EntityManagerFactory.getCache()` returns the `jakarta.persistence.Cache` interface to manage the second-level cache for provider-cached entities.

Example:

```java
EntityManagerFactory emf = em.getEntityManagerFactory();

// Evict L2 entry for Product with primary key 10.
emf.getCache().evict(Product.class, 10L);

// Evict all L2 entries for Product entity.
emf.getCache().evict(Product.class);

// Evict all entity data in JPA L2 cache.
emf.getCache().evictAll();
```

These are operations on the **shared cache**, not on a specific `EntityManager`.

### Evicting an L2 Entry Does Not Detach Current Entities

Suppose:

```java
Product p = em.find(Product.class, 10L);

// Object p is now managed in em's L1.
emf.getCache().evict(Product.class, 10L);

System.out.println(em.contains(p)); // Still true.
```

If you then call:

```java
Product again = em.find(Product.class, 10L);
System.out.println(again == p); // true.
```

Hibernate can return from L1 even though the L2 entry was evicted. Hence, if the goal is forcing **the current context** to re-read data, evicting L2 **alone** is insufficient.

### Evicting L2 Does Not Delete Database Rows

```java
emf.getCache().evict(Product.class, 10L);
```

This command does not mean `DELETE FROM products WHERE id=10`. It only discards the cached data so subsequent loads must fetch data from another source.

Even after eviction, a query from another context can reload and repopulate the cache. Eviction is not a permanent cache lock or a guarantee an entry won't be repopulated.

### Is Evict Useful If L2 Is Not Enabled?

When L2 is not configured, calling evict may have no meaningful effect because there are no entries to remove. L1 continues functioning normally. So do not sprinkle evict calls in every service just to "ensure fresh data".

### Which Operation Clears One Key, One Entity Type, Everything?

| JPA API | Scope |
| --- | --- |
| `cache.evict(Product.class, id)` | L2 entry for specific entity type/key |
| `cache.evict(Product.class)` | L2 entries for that entity type |
| `cache.evictAll()` | L2 entities managed by JPA Cache |
| `cache.contains(Product.class, id)` | Checks L2 entry info per API/provider |

`Cache.contains(...)` checks the second-level cache; it does **not** replace `em.contains(entity)`. Both methods share the "contains" naming idea yet query completely different targets.

## 7. Native Hibernate APIs: `Session.evict` and `SessionFactory.getCache()`

Beyond JPA, Hibernate provides native APIs.

### `Session.evict(entity)` Acts on L1

```java
Session session = entityManager.unwrap(Session.class);

Product p = session.get(Product.class, 10L);

session.evict(p); // Similar to detaching from Session.
```

In Hibernate, the name `evict` appears in two scopes:

- **`Session.evict(entity)`:** removes the entity from **the session's Persistence Context**.
- **`SessionFactory.getCache().evictEntityData(...)`:** removes entries from **the factory's second-level cache**.

The word `evict` is the same, yet **the target object receiving the call** determines which cache is affected.

### Hibernate Cache API and Other Regions

Common APIs in modern Hibernate:

```java
SessionFactory sessionFactory = // owned by application/container
    obtainSessionFactory();

org.hibernate.Cache cache = sessionFactory.getCache();

// Evict one entity entry in L2.
cache.evictEntityData(Product.class, 10L);

// Evict entity cache region for Product.
cache.evictEntityData(Product.class);

// Evict collection cache data for a specific role, if present.
cache.evictCollectionData("com.example.Product.tags");

// Evict query cache regions, if enabled and supported by API/provider.
cache.evictQueryRegions();

// Evict all cache regions managed by Hibernate API.
cache.evictAllRegions();
```

The collection role `"com.example.Product.tags"` is illustrative; in real projects use the **exact mapping role**. Methods and region-management behavior can vary by Hibernate version and cache provider. Do not write commands wiping entire regions if only a single entity entry is affected.

### Why Should JPA `evictAll()` and Hibernate `evictAllRegions()` Not Be Treated as Synonyms?

Per the JPA API, `Cache.evictAll()` refers to **entities** in the second-level cache. Hibernate adds region types like collection caches and query caches depending on configuration, with dedicated eviction APIs.

Two calls named "all" do not necessarily share the same scope across **two different APIs**. When needing to remove entries in query caches or collection caches, identify the exact cache type and matching Hibernate/provider API.

## 8. Complete Comparison Table of Operations

| API | Reads Database Immediately? | Changes Java Entity State? | Affects L1? | Affects L2? |
| --- | --- | --- | --- | --- |
| `em.refresh(p)` | Usually yes, to fetch state | Yes: overwrites managed `p`'s state | Updates entity state in context | Not a full L2 evict; entry handling depends on provider |
| `em.detach(p)` | Not for detach itself | Does not auto-modify fields | Stops managing `p` and cascades if configured | No |
| `em.clear()` | Not for clear itself | Does not auto-modify fields; objects become detached | Removes all managed entities | No |
| `session.evict(p)` | Not for evict itself | Does not auto-modify fields | Stops managing `p` in session | No |
| `emf.getCache().evict(Product.class, id)` | No | No | No | Removes matching L2 entity entry |
| `emf.getCache().evict(Product.class)` | No | No | No | Removes entity type data from L2 |
| `emf.getCache().evictAll()` | No | No | No | Clears L2 entities per JPA Cache API |
| `sessionFactory.getCache().evictAllRegions()` | No | No | No | Clears cache regions managed by Hibernate API |
| `em.flush()` | May send INSERT/UPDATE/DELETE, not a mandatory read | Does not detach | Keeps managed state, syncs pending SQL | May update/invalidate cache per write mechanism |
| `em.remove(p)` | May lead to DELETE on flush | Entity enters removed state | Yes | May invalidate cache per ORM rules |

"Usually yes" for `refresh` must be understood alongside transaction isolation and fetching. The table conveys the **primary purpose and scope of each API**, not an exact SQL count across all Hibernate versions/cache providers.

## 9. Scenario A: Another Transaction Updated the Database

Suppose two independent requests read `Product#10`:

```text
T0: Database name = "Old"
T1: Request A opens EM-A, finds Product#10 -> "Old" in L1-A
T2: Request B opens EM-B, edits name = "New", commits
T3: Request A calls find again for Product#10
    -> usually still "Old" from L1-A
T4: Request A needs the fresh data
```

At T4:

- Calling `emA.refresh(productA)`: makes sense if wanting to re-read state of **managed productA**, and isolation permits seeing the new update.
- Calling `emA.detach(productA)` then `emA.find(...)`: can create a new managed instance, yet **L2 may still hold stale data** if invalidation was not handled properly.
- Calling `emA.clear()` then `emA.find(...)`: can also read from L2 rather than necessarily hitting the DB directly.
- Calling `emf.getCache().evict(Product.class, 10L)` without handling L1-A: `emA.find(...)` may still return the old `productA` from L1.
- When updates are performed by Hibernate itself with a properly configured cache provider, the system can auto-update/invalidate L2 per its cache concurrency strategy; do not reflexively evict manually in every transaction.

**Scenario conclusion:** if the goal is refreshing **the currently managed object**, `refresh` expresses the clearest intent.

## 10. Scenario B: A JDBC Job Outside Hibernate Updated the Table

Suppose a service shares the same database with a batch job writing direct SQL:

```sql
UPDATE products
SET price = 125.00
WHERE id = 10;
```

If Hibernate holds the record in L1 or L2 unaware of the out-of-ORM change, the application may keep reading stale data.

A plan to consider:

1. Ensure the job's transaction has committed.
2. If L2 cached entries might be stale, **evict affected entries/regions** per application/cache provider policy.
3. For **managed** entities in contexts that must stay usable, refresh them with `refresh` or end the old context and open an appropriate new unit of work.
4. Evaluate transaction isolation; even refresh can see an old snapshot.
5. If the job touches many rows, avoid uncontrolled evict/refresh loops; assess cache scope, entry counts, and cost.
6. If multiple application instances run separate caches, use synchronized invalidation across instances or a clustered cache provider.

Example requesting a refresh of one entity:

```java
EntityManagerFactory emf = em.getEntityManagerFactory();

// If external SQL just modified Product#10:
emf.getCache().evict(Product.class, 10L);

// For the entity already managed in the current EM:
Product managed = em.find(Product.class, 10L);
em.refresh(managed);
```

This illustrates the meaning of the two steps; it is **not always a mandatory recipe**. If you only need the current managed entity refreshed, `refresh` usually expresses the re-read intent; if future sessions must also not hit stale L2 entries caused by out-of-Hibernate writers, additional eviction makes sense.

### Why Must Operation Order Be Understood?

Evicting an L2 entry does not discard values already in L1. If you `clear()` first while L2 remains un-invalidated, a subsequent `find()` can reuse stale L2 data. If you evict L2 without handling L1, `find()` in the old context can still stay stale.

Both caches must be handled according to **the exact scope needing synchronization**, rather than just "wipe all caches".

## 11. Scenario C: Using Bulk JPQL UPDATE or DELETE

Bulk JPQL DML executes operations on the database without updating individual managed objects like normal field edits.

Example:

```java
Product p = em.find(Product.class, 10L);

int updated = em.createQuery(
        "update Product p set p.price = :newPrice " +
        "where p.id = :id")
    .setParameter("newPrice", new BigDecimal("150.00"))
    .setParameter("id", 10L)
    .executeUpdate();

// Managed p may still keep the old price.
```

After a bulk UPDATE, already-managed entities may **not auto-sync** their state. Thus:

- If only `p` needs syncing, you can call `em.refresh(p)`.
- If subsequent operations need a clean context, you can `flush` appropriate changes then `clear` or end the transaction/context.
- For large bulk queries, have an appropriate cache invalidation strategy. Hibernate can perform invalidation steps for ORM-managed caches on some bulk HQL statements, yet **you must not infer all DML paths or native SQL are handled identically**.
- If other entities have unflushed changes, `clear` can discard them; clarify intent before calling.

### Spring Data JPA and `@Modifying`

Spring Data JPA supports options around bulk operations, e.g.:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query(
    "update Product p set p.price = :price where p.id = :id"
)
int updatePrice(
    @Param("id") Long id,
    @Param("price") BigDecimal price
);
```

`flushAutomatically` requests flushing the context before executing the modifying query; `clearAutomatically` clears the context afterward. They help avoid keeping stale managed entities in some workflows, yet **clear does not empty L2** and can turn active objects detached.

This is a **Spring Data JPA** feature, not a property of `EntityManager.refresh()` or Hibernate's cache API. Weigh transaction boundaries before using it.

## 12. Scenario D: Batch Processing Bloating the Persistence Context

An import process of 100,000 records using one `EntityManager` can cause L1 to hold many managed entities, consuming memory and slowing dirty checking.

Using `flush()/clear()`:

```java
@Transactional
public void importProducts(List<Product> items) {
    for (int i = 0; i < items.size(); i++) {
        em.persist(items.get(i));

        if ((i + 1) % 100 == 0) {
            em.flush();
            em.clear();
        }
    }

    em.flush();
    em.clear();
}
```

This:

- Does not require disabling or clearing L2.
- Does not intend to re-read entities from the database.
- Frees managed state in L1 after each chunk.
- Does not commit per chunk if the entire method remains inside one transaction.
- Must account for ID generators, cascades, mid-batch errors, and avoiding continuing to use detached objects as though still managed.

If the application does not need managed state when importing large volumes, consider JDBC batching or Hibernate `StatelessSession` as needed, though that is a broader design choice with lifecycle/cascade/dirty-checking trade-offs.

## 13. Scenario E: Just Wanting to Discard Local Changes on One Entity

Suppose a user opens a product edit screen, makes changes, and clicks "Cancel".

There are two scopes to distinguish.

### Discarding Unflushed Changes on the Same Managed Entity

```java
Product p = em.find(Product.class, 10L);

p.rename("Unsaved draft");

// User cancels edit; wants to revert to DB state.
em.refresh(p);
```

On refresh, unsaved local values are overwritten. Note that current database data might have been updated by another transaction, because "discard local" sometimes expects reverting to the original snapshot rather than necessarily the newest version.

### Just Stopping Tracking One Object

```java
Product p = em.find(Product.class, 10L);
em.detach(p);

p.rename("Edit only detached object");
```

Changes after detach do not auto-flush. Yet `p` still carries its existing values; detach does not revert fields back to database values.

**Do not use detach in place of refresh** if the goal is "fetching DB values back".

### Does Not Replace Rollback

If other changes already flushed in the same transaction, refreshing one entity or clearing the context does not undo the whole transaction. When wanting to cancel a transaction, use rollback through the transaction manager.

## 14. Scenario F: Wanting to Free RAM in a Long Session

If only one large entity no longer needs tracking:

```java
Product p = em.find(Product.class, 10L);

// Done processing and no longer want to track p.
em.detach(p);
```

If a whole processing chunk is done and preparing to load the next:

```java
em.flush(); // Only if there are changes needing synchronization.
em.clear();
```

If only wanting to shrink a long context's memory footprint, **there is no default reason to call `emf.getCache().evictAll()`**; wiping L2 can trigger cache misses across other requests and degrade application-wide performance.

Conversely, when using service/container-managed per-request transactions, ending the unit of work and closing the EntityManager/Session on time is usually simpler than keeping a long context and repeatedly detaching/clearing.

## 15. Cache Levels and Affected Targets

Suppose an application has two active requests:

```text
EntityManager A (L1-A):
    Product#10 (name = Old)
    Product#11 (name = Other)

EntityManager B (L1-B):
    Product#10 (name = Old)

SessionFactory (shared L2):
    Product#10 -> Old
    Product#11 -> Other

Database:
    Product#10 -> New
    Product#11 -> Other
```

Scope after each operation:

### `emA.refresh(product10A)`

- Refreshes `product10A`'s state from the DB visible to transaction A.
- `product11A` stays managed as before.
- `product10B` in L1-B is not automatically rewritten just because A refreshed.
- L2 may be handled by the provider per its mechanism; do not assume A evicted every region.

### `emA.detach(product10A)`

- `product10A` becomes detached.
- `product11A` stays managed.
- `product10B` stays managed in B.
- L2 is not cleared.

### `emA.clear()`

- Both `product10A` and `product11A` are detached.
- L1-B is unaffected.
- L2 is not cleared.

### `emf.getCache().evict(Product.class, 10L)`

- L2 entry for Product#10 is removed.
- Managed `product10A` and `product10B` **are not detached**.
- L1-A and L1-B may continue returning the old objects.
- `Product#11` is not targeted by evicting key 10.

### `emf.getCache().evictAll()`

- Entity entries in JPA L2 are evicted per provider.
- L1-A and L1-B still hold their managed entities.
- Database data is not deleted.
- Subsequent requests may have to reload data into L2.

This is why saying "I already cleared the cache" lacks information. Specify **which cache, which session, which entity, and which data needs refreshing**.

## 16. L2 Configuration: Not Every Entity Is Cached

L2 is not automatically active for all entities just because Hibernate is present. It requires:

- Appropriate cache provider/region configuration.
- Suitable cache concurrency policy.
- Entities/collections declared as cacheable per config and shared-cache mode.
- An invalidation strategy compatible with data update flows.

Conceptual example with JPA/Hibernate:

```java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
@Cacheable
@org.hibernate.annotations.Cache(
    usage = org.hibernate.annotations.CacheConcurrencyStrategy.READ_WRITE
)
public class CachedProduct {

    @Id
    private Long id;

    private String name;
}
```

`@Cacheable` is a JPA annotation, while `org.hibernate.annotations.Cache` is Hibernate-specific configuration. This example **does not complete cache setup on its own**: you need a wired cache provider and real settings matching your Hibernate version and project dependencies.

Concurrency strategies typically offer choices like read-only, read-write, or other policies depending on the provider. Choosing the wrong strategy can cause stale reads, errors when modifying entities, or poor performance.

If an entity is not stored in L2, calling `cache.evict(Entity.class, id)` yields no practical benefit.

### L2 and Multitenant Models

With multi-tenancy, cache keys and invalidation mechanisms must distinguish tenants per mapping. Entity ID 10 in tenant A must not be confused with ID 10 in tenant B when they belong to separate namespaces.

If the application builds custom caches outside Hibernate, design full keys `(tenantId, entityType, id)` when IDs are unique only per tenant. Hibernate L2 eviction calls do not automatically delete Redis keys managed by another service.

## 17. Query Cache and Collection Cache Are Separate Layers

Hibernate can store:

- **Entity cache:** entity data keyed by primary key.
- **Collection cache:** entries related to an entity's collection role.
- **Query cache:** results or result identities of a query marked cacheable.
- **Natural-id cache:** natural key to primary key mappings when configured.
- **Application-specific caches:** outside Hibernate.

They are not synonymous. For instance, evicting one entity entry:

```java
emf.getCache().evict(Product.class, 10L);
```

must not be described as "cleared all results of every query involving Product". The provider may invalidate query caches under specific rules, yet the API's scope is **an entity entry**.

If the issue lies in cacheable query results, check query cache configuration and its invalidation policy, e.g., Hibernate API:

```java
sessionFactory.getCache().evictQueryRegions();
```

If the issue lies in a cached collection like `Order.lines`, inspect the matching collection role's cache, not just `Order`'s entry.

**Recommendation:** before evicting broadly, pinpoint whether stale data comes from L1, L2 entity region, collection cache, query cache, or a cache outside Hibernate.

## 18. JPA Cache and Cache Hints: Per-Access Directives

Not every operation wanting fresh data requires evicting all of L2. JPA supports cache retrieve/store policies for specific queries or `find` calls via hints, depending on provider.

Example:

```java
import java.util.Map;
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;

Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Product p = em.find(Product.class, 10L, hints);
```

This is the modern Jakarta Persistence API; applications using the older `javax.persistence` namespace have version-specific hint names.

General meaning:

- `CacheRetrieveMode.BYPASS`: requests not reading from L2 for that access.
- `CacheStoreMode.REFRESH`: requests refreshing L2 data per provider rules.

One critical caveat: **if the entity is already managed in L1**, `find` can still return that exact instance from L1; cache hints are not commands to detach/clear/refresh an already-managed entity. To refresh a managed object, `refresh` states intent much more clearly.

Cache hints also do not bypass database isolation. They control **how the provider uses L2 during access**, not replacing transaction management.

## 19. Spring: EntityManager Proxy and Transaction Boundaries

In Spring Data JPA or Spring Boot, services are typically singletons, yet an `EntityManager` injected via `@PersistenceContext` is usually a **proxy routing to the persistence context bound to the active transaction**.

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    @PersistenceContext
    private EntityManager em;

    private final EntityManagerFactory emf;

    public ProductService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    @Transactional
    public void refreshProduct(Long id) {
        Product p = em.find(Product.class, id);
        if (p != null) {
            em.refresh(p);
        }
    }

    @Transactional
    public void stopTrackingProduct(Long id) {
        Product p = em.find(Product.class, id);
        if (p != null) {
            em.detach(p);
        }
    }

    @Transactional
    public void clearCurrentContext() {
        em.flush(); // Only if wanting to keep pending changes.
        em.clear();
    }

    public void evictProductFromL2(Long id) {
        emf.getCache().evict(Product.class, id);
    }
}
```

Reading the code by scope:

- `refreshProduct` affects the managed entity in the current transaction.
- `stopTrackingProduct` detaches only that transaction context's entity.
- `clearCurrentContext` clears L1 of the current transaction; the method can affect all managed entities in the same unit of work.
- `evictProductFromL2` uses `EntityManagerFactory`, targeting the shared cache; it does not need a specific `EntityManager`.

Be cautious calling `clear()` in a service where multiple repositories share a transaction: entities loaded by earlier repositories also become detached. Do not put `clear()` inside a helper as a hidden behavior that strips managed state from callers.

### Does `@Transactional(readOnly = true)` Prevent Refresh?

Do not rely on simplistic claims that a read-only annotation always forbids or always allows every operation. Spring can configure flush modes or read-only hints differently by provider. `refresh` still carries its own cost and semantics, and the database transaction can be configured read-only at the JDBC layer. Define freshness/transaction policies explicitly before invoking APIs.

### Open EntityManager in View

An application can be configured to keep the persistence context open across web view processing. This extends L1's lifetime and can keep loaded data sitting in L1 for the remainder of the request.

Do not rely on `refresh`/`clear` to "cure" every issue of an overly long-lived context. Usually you should revisit transaction boundaries and DTO-loading architecture.

## 20. A Three-Layer Experiment: L1, L2, and Database

Suppose L2 is properly enabled for `Product`, with initial DB data:

```text
Product#10.name = "Before"
```

In `EntityManager A`:

```java
Product p = emA.find(Product.class, 10L);
// p.getName() == "Before"
```

An independent job commits:

```sql
UPDATE products
SET name = 'After'
WHERE id = 10;
```

Observation scenarios:

| Action on EM-A / Cache | Outcome to Understand |
| --- | --- |
| `emA.find(Product.class, 10L)` again | Usually returns same `p` in L1, likely still `Before` |
| `emf.getCache().evict(Product.class, 10L)` | Evicts L2, yet `p` in L1 can still be `Before` |
| `emA.refresh(p)` | Refreshes `p` to DB value visible to transaction, potentially `After` |
| `emA.detach(p)` | `p` stops being managed, yet `p`'s fields do not auto-change |
| `emA.clear()` | L1-A emptied; object `p` detached |
| `emA.find(Product.class, 10L)` after clear | Fetches new managed instance; may use L2 if entry remains |
| `emf.getCache().evictAll()` | Removes L2 entities; does not modify existing objects in EM-A or EM-B |

To clearly observe the actual read path, combine:

- Hibernate SQL logging.
- Checking managed status with `em.contains(p)`.
- Checking second-level cache with `emf.getCache().contains(Product.class, 10L)` per provider support.
- Running two transactions with explicit commits.
- Reading via native SQL in a fresh transaction when needing to confirm physical DB values.

Cache outcomes can vary by concurrency strategy and provider; the experiment's goal is distinguishing scopes, not claiming a fixed SQL sequence.

## 21. Code Example Illustrating L1 Differences

A simple snippet requiring no L2 setup:

```java
@Transactional
public void demonstrateFirstLevelCache(Long id) {
    Product first = em.find(Product.class, id);
    if (first == null) {
        return;
    }

    Product second = em.find(Product.class, id);
    System.out.println(first == second); // true.

    em.detach(first);
    System.out.println(em.contains(first)); // false.

    Product third = em.find(Product.class, id);
    System.out.println(first == third); // Typically false.

    em.clear();
    System.out.println(em.contains(third)); // false.
}
```

Key takeaways shown:

1. Calling `find` twice in the same L1 uses the same managed instance.
2. `detach(first)` removes only `first` from L1.
3. The next `find` can create a new managed instance, fetching data from L2 or DB as configured.
4. `clear` removes all managed entries.

None of these steps calls for clearing L2.

## 22. Comparing with `close()`, `remove()`, `flush()`, and `rollback()`

Other APIs are also easily lumped into "state management".

| API | Question It Solves |
| --- | --- |
| `refresh(p)` | Refreshes a managed entity's state from DB |
| `detach(p)` | Stops tracking one specific entity |
| `clear()` | Stops tracking all managed entities in context |
| `close()` | Ends EntityManager/Session lifecycle per ownership |
| `remove(p)` | Marks managed entity for deletion from persistence at flush/commit |
| `flush()` | Synchronizes pending changes down to DB within transaction |
| `rollback()` | Aborts transaction via DB/transaction manager mechanism |
| `emf.getCache().evict(...)` | Removes data from L2 without deleting DB entity |
| `emf.getCache().evictAll()` | Removes entity entries from L2 per JPA API |

### Clear vs. Close

`clear()` only empties the Persistence Context; `EntityManager` can still be used while open and valid.

`close()` ends the lifecycle of an **application-owned** `EntityManager`. In Spring/containers, do not manually call close on a framework-managed EntityManager proxy, because the container owns releasing it.

### Detach vs. Remove

`detach` does not delete rows; `remove` can lead to `DELETE`. The two names are not interchangeable.

### Refresh vs. Rollback

`refresh` re-reads an entity but does not undo operations already flushed in the transaction. To cancel an active transaction, roll back through the transaction manager.

### Clear vs. Flush

`flush` pushes changes to the DB; `clear` stops the context from managing entities. Combining `flush(); clear();` is a batch pattern when processing many entities without retaining all of them in L1. Reversing the order can discard unflushed changes.

## 23. When Must Both Cache and Transaction Isolation Be Considered?

Suppose transaction A reads `Product#10`; transaction B updates and commits. Afterward A calls `refresh`.

In a database with MVCC and isolation like REPEATABLE READ, transaction A may **continue observing the snapshot** established earlier. Under READ COMMITTED, A can see the newly committed value per DB rules.

Similarly, if the system reads from a replica lagging behind the primary, wiping L1 and L2 still does not make the replica instantaneously consistent. "Stale data" can come from:

- L1 Persistence Context.
- L2 entity cache or collection cache.
- Query cache.
- Application cache.
- Transaction snapshot.
- Database replica lag.
- An uncommitted job.
- Client holding a stale DTO.
- Optimistic locking contention.

**Diagnose the source of stale state before evicting.** If the cause is replica lag, clearing L2 increases read load without fixing the root issue.

### Optimistic Locking with `@Version`

`@Version` helps detect many updates based on stale state:

```java
@Version
private Long version;
```

When transaction B commits an update and increments version, transaction A modifying an older-version entity can hit an optimistic locking conflict at flush. `refresh` can update entity A to the new version, yet at the same time **overwrites A's local edits**.

Therefore, do not automatically call refresh to "dodge optimistic locks" without resolving business conflicts; sometimes the UI must let the user choose whether to keep changes, load the new version, or merge per domain rules.

## 24. Performance: Do Not Overuse Cache Eviction

Caches reduce database accesses when data is cache-friendly. If every read calls:

```java
emf.getCache().evictAll();
```

the application can negate most L2 benefits, increase SQL counts, reduce throughput, and trigger cache stampedes when many requests reload data at once.

Similarly, calling `em.refresh(p)` after **every** `em.find(...)` usually adds unnecessary round trips and forfeits L1 benefits for that access.

A better strategy:

1. Identify which entities require tight consistency and which tolerate minor staleness.
2. Use short transaction boundaries; avoid keeping Persistence Contexts open longer than needed.
3. Choose cache concurrency strategies and eviction policies suited to the data.
4. When out-of-Hibernate writers alter data, invalidate **affected entries/regions** rather than wiping the whole system if possible.
5. For data that must always be read from the DB, omit caching that entity or use appropriate cache hints.
6. Measure cache hits/misses, SQL counts, latency, and DB load when tuning.

Clearing caches is an operational action impacting other requests; do not treat it as a free "refresh" method.

## 25. Common Mistakes

### Mistake 1: Calling `clear()` and Believing L2 Was Cleared

`clear` empties only the current L1. The next `find` can fetch data from L2 if caching is enabled.

**Fix:** check whether L2 eviction is truly needed; use `Cache.evict` appropriately or `refresh` to update a managed entity.

### Mistake 2: Calling `Cache.evict(...)` Yet the Object Remains Stale

Because the object sits in L1, `em.find` returns the same reference.

**Fix:** use `refresh` on the managed entity or end/recreate the context appropriately; L2 eviction does not auto-sync L1.

### Mistake 3: Thinking `refresh` Only "Re-reads Without Touching Local Changes"

`refresh` overwrites managed entity state. Unflushed edits can be lost.

**Fix:** decide beforehand which source of truth wins; do not refresh while local changes needing preservation remain unhandled.

### Mistake 4: Detaching an Entity and Expecting It to Auto-Update from DB

`detach` merely stops management; it does not load data. Detached objects keep their current fields.

**Fix:** look up a new managed object and refresh/reload when fresh data is needed.

### Mistake 5: Calling `em.refresh(detached)`

An object that is no longer managed can cause JPA to throw `IllegalArgumentException`.

**Fix:** refresh a managed instance inside the context, never a DTO or detached entity.

### Mistake 6: Using `clear()` to Cancel a Flushed Update

`clear` does not roll back SQL already flushed in the transaction.

**Fix:** use transaction rollback if wanting to cancel the whole transaction.

### Mistake 7: Calling `clear()` Before `flush()` in a Batch

Pending changes can be discarded, leaving data unsaved contrary to intent.

**Fix:** if changes must be saved, flush before clear and commit the transaction at the right boundary.

### Mistake 8: Calling `Session.evict` Thinking It Evicts L2

`Session.evict(entity)` detaches the entity from L1; `SessionFactory.getCache().evictEntityData(...)` targets L2.

**Fix:** inspect **the exact receiver object** of the method.

### Mistake 9: Using `Cache.evictAll()` Expecting It Clears All Cache Kinds

The JPA Cache API focuses on entity caches; query caches, collection caches, or application Redis caches may need separate APIs.

**Fix:** identify exact cache region names and invalidation policies.

### Mistake 10: Enabling L2 Without Handling Out-of-Hibernate Writers

A direct SQL job updates the DB while cached entries stay stale.

**Fix:** build invalidation mechanisms when data changes outside the ORM, accounting for clustering and concurrent access paths.

### Mistake 11: Clearing in a Sub-Service Drops Caller's Managed Entities

An internal method calls `em.clear()` inside the same transaction, unexpectedly detaching entities the caller is still processing.

**Fix:** control Persistence Context ownership explicitly; never clear silently inside shared helpers.

### Mistake 12: Believing Refresh Always Sees What Another Transaction Just Wrote

If the other transaction hasn't committed yet or current isolation pins an old snapshot, refresh may not see the change.

**Fix:** inspect commit status, isolation, and read replicas before blaming the cache.

### Mistake 13: Wiping All of L2 to Fix N+1

Cache eviction does not fix N+1 query patterns and can even trigger more SELECTs.

**Fix:** analyze fetch plans, entity graphs, batch fetching, and projections.

### Mistake 14: Thinking `Cache.evict(...)` Deletes Data in the DB

Cache eviction is not `DELETE`.

**Fix:** use `remove` or repository delete inside a transaction when business logic genuinely wants to delete the record.

### Mistake 15: Refreshing an Entity and Forgetting Associations

Refresh is scoped to the entity and cascade mappings; lazy collections/associations or separate caches may need separate handling.

**Fix:** check relationships, cascade REFRESH, and which cache is stale; do not assume refreshing one object always syncs the entire aggregate.

### Mistake 16: Clearing Server Caches When Stale State Is on the Client

The backend may already have accurate data while the UI holds a stale DTO or HTTP cache.

**Fix:** inspect timestamps, network requests, responses, and every cache layer before doing expensive DB work.

## 26. Thought Exercises

### Exercise 1: Only One Entity Changed Outside Hibernate

You loaded `Product#10` and `Product#11` in one `EntityManager`. A stored procedure just updated `Product#10`, and you want to continue using both entities in the same context.

**Choice:** `em.refresh(product10)` is the most direct choice to keep `Product#11` managed, provided the transaction sees the new data. Do not use `clear()` if you do not want to detach `Product#11`.

### Exercise 2: Only Want to Stop Dirty Checking One Entity

You do not need further edits to `Product#10` yet still need to track `Product#11`.

**Choice:** `em.detach(product10)`. Do not evict L2 because the requirement has nothing to do with the shared cache.

### Exercise 3: Importing 50,000 Entities

You want to bound L1 memory after every 100 persisted entities.

**Choice:** `em.flush(); em.clear();` at suitable checkpoints. The transaction must still be committed after processing succeeds.

### Exercise 4: A Batch Job Updates the Table Directly

L2 is enabled; the job just modified thousands of entities, yet new requests might receive stale data.

**Choice:** design L2 invalidation matching the scope of modified rows, coordinating with any live Persistence Contexts if needed. Do not assume calling `clear` in a single request suffices.

### Exercise 5: Evicted `Product#10` from L2, Yet `em.find` Still Returns the Old Name

**Explanation:** `Product#10` is already in L1 of the current EntityManager. L1 takes precedence for identity and managed state.

### Exercise 6: An Edit Screen Has Unsaved Changes

The user changed `price`, then the application called `refresh` and got the old price back.

**Explanation:** refresh overwrites state from the DB. This is intentional API behavior, not a dirty-checking bug.

## 27. Self-Check Questions

**1. What is the fundamental difference between `refresh(p)` and `detach(p)`?**

`refresh` reloads DB state into a managed entity; `detach` stops managing the entity without reloading values.

**2. Does `clear()` delete all L2 entries?**

No. It clears L1 of the current EntityManager.

**3. After `Cache.evict(Product.class, 10L)`, does an EntityManager that already loaded `Product#10` automatically pick up the new price?**

Not by itself. The managed object in L1 still remains.

**4. Where does `Session.evict(product)` act?**

On the Session's L1, similar to detach. To evict L2, use the Cache API on SessionFactory/EntityManagerFactory.

**5. Does `EntityManagerFactory.getCache().evictAll()` delete records from the table?**

No. It is a cache operation, not SQL DELETE.

**6. Why can `refresh` lose data a user just edited?**

Because refresh restores state from the DB and overwrites unsynchronized changes on the managed entity.

**7. Why do `flush(); clear();` often appear together in batch processing?**

Flush sends pending SQL to the DB, while clear releases managed entities from L1 to prevent unbounded context growth. Commit is a separate transaction operation.

**8. If a bulk JPQL UPDATE just modified a row, why can the managed object stay stale?**

Because bulk DML does not update individual managed objects like standard dirty checking. Appropriate refresh/clear is needed to resync context.

**9. Does refresh always see the latest record from another transaction?**

No. It still depends on whether the other transaction committed, isolation, read replicas, and database rules.

**10. To clear Hibernate's query cache, should you assume JPA `Cache.evictAll()` suffices?**

No. Query cache has its own API/regions in Hibernate; identify the exact scope needing invalidation.

**11. If a detached entity is edited after `detach`, does Hibernate auto-flush that change on transaction commit?**

No. That entity is no longer managed in the current context; saving requires a valid persistence operation in an appropriate context.

**12. If L2 is disabled, does calling `clear` then `find` always see updates from other transactions?**

Not necessarily. The query can hit the DB, yet transaction isolation still restricts visible data.

## 28. Process for Choosing the Right Operation

Before picking a call, answer three questions:

**Question 1 — Do you want to change values, management state, or cached data?**

- Want Java values updated from the database: consider `refresh`.
- Want an entity to stop being managed: consider `detach`.
- Want all entities to stop being managed: consider `clear`.
- Want an entry removed from shared L2: consider `Cache.evict`.

**Question 2 — What is the scope of impact?**

- One entity in one context?
- The entire context of one transaction?
- One entity entry in the shared cache?
- A cache region, all of L2, or query/collection caches too?

Do not choose an operation with a wider scope than necessary without a clear operational reason.

**Question 3 — Is there unflushed data or an active transaction?**

- `refresh` can overwrite local edits.
- `detach`/`clear` can drop unflushed pending changes.
- `flush` does not commit.
- `rollback` is the mechanism to cancel a transaction.
- Cache eviction does not alter transaction isolation or delete managed objects.

## 29. Key Takeaways

- **`refresh(entity)`:** refreshes a **managed entity's** state from the database per transaction visibility; can overwrite unflushed edits.
- **`detach(entity)` / `Session.evict(entity)`:** stops managing **one entity** in L1; does not delete from DB and does not refresh fields.
- **`clear()`:** stops managing **all entities** in the current Persistence Context; does not clear L2 and does not roll back flushed SQL.
- **`EntityManagerFactory.getCache().evict(...)`:** removes entries/regions from **shared L2**; does not mutate already-managed entities in L1.
- **`Cache.evictAll()`:** clears entity data from JPA L2; query caches, collection caches, and application caches may need separate APIs.
- **`flush()` differs from `commit()` and `rollback()`:** never use a cache operation to replace transaction management.
- **Stale data is not necessarily caused by cache:** isolation, uncommitted transactions, replica lag, and client caches can also be responsible.

When dealing with a stale value in Hibernate, the most important step is **identifying where it lives and who owns it**. Refreshing a managed object, detaching an object, clearing the Persistence Context, and evicting L2 are four distinct actions. Picking the right API for the scope preserves unsaved edits, prevents accidental data loss, and avoids unnecessary database query costs.
