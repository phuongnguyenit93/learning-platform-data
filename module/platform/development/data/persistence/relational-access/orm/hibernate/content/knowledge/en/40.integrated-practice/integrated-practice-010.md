# Experimenting with the Second-Level Cache When Data Changes Outside ORM

## 1. Scenario: the database changed yet the application still reads stale data

An application uses Hibernate to cache `Product` information. A user opens a detail page and Hibernate loads a `Product` priced at `100.00` into the second-level cache (L2). Later, an ETL process, another service, or a DBA executes SQL directly to change the price to `125.00`.

The database now contains `125.00`, yet the Hibernate application may still return `100.00` from the L2 cache.

This is the problem of **cache invalidation when data changes outside the ORM**. Hibernate can only keep caches consistent for changes it knows about or that the cache provider is notified of. SQL run from an independent JDBC connection, admin script, trigger, or another application may not notify Hibernate's cache.

The key is distinguishing three data layers:

- **Persistence context (L1):** entities currently managed within one `EntityManager`/`Session`.
- **Second-level cache (L2):** a cache shared across persistence contexts within the same cache infrastructure.
- **Query cache:** caches query results, such as lists of entity IDs or scalar values.

Each layer can hold stale data in different ways. `EntityManager.clear()` only handles L1; it does not automatically clear L2 or the query cache.

### 1.1. Learning objectives

After this lesson, you can:

1. Distinguish L1, L2 entity cache, collection cache, and query cache.
2. Reproduce stale data after JDBC/native SQL/ETL modifies the database.
3. Understand why Hibernate does not automatically learn about every change outside the ORM.
4. Use JPA `Cache.evict()` and Hibernate `SessionFactory.getCache()` for invalidation.
5. Handle entity, collection, and query caches for the affected regions accurately.
6. Perform invalidation after commit and avoid race conditions from evicting too early.
7. Design invalidation across multiple application nodes.
8. Choose a cache concurrency strategy suited to update frequency.
9. Protect `@Version`, audit fields, and business invariants when external writers update data.
10. Use `CacheRetrieveMode.BYPASS`, `CacheStoreMode.REFRESH`, and cache statistics for diagnostics.
11. Write integration tests proving cache staleness and verifying invalidation.
12. Decide when to disable L2 for entities frequently mutated outside Hibernate.

## 2. How do L1, L2, and query cache differ?

### 2.1. First-level cache: persistence context

Each `EntityManager`/Hibernate `Session` has its own persistence context. When an entity is loaded, Hibernate manages a single instance per identity within that context.

```java
Product first = entityManager.find(Product.class, 42L);
Product second = entityManager.find(Product.class, 42L);

assert first == second;
```

The second `find` can return the same object without querying the database. If an external JDBC statement changes the row, the currently managed object still retains old state.

`entityManager.clear()` detaches all managed entities in the current context. This operates on L1, not L2.

### 2.2. Second-level entity cache

The L2 cache sits outside a single persistence context and can be shared across multiple Sessions via a cache provider.

Example entity with caching enabled:

```java
@Entity
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;
}
```

When a Session loads `Product`, Hibernate can read state from L2 or put freshly read state into L2. Another Session can reuse that entry.

The L2 cache is not durable source-of-truth storage. The database remains the authoritative store; L2 is a copy to reduce database reads.

### 2.3. Collection cache

Hibernate can cache the membership/state of a collection association:

```java
@OneToMany(mappedBy = "category")
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.category-products"
)
private Set<Product> products;
```

The collection cache can store lists of identifiers or collection data per provider mechanism. If external SQL adds/removes a `Product` from a `Category` or changes a foreign key, the collection cache may still reflect old membership.

Evicting the `Product` entity does not automatically evict the `Category.products` collection. The two cache regions hold separate data.

### 2.4. Query cache

The query cache stores results of cacheable queries, typically identifiers or scalar result values; entity state may still be fetched from L2.

Example:

```java
List<Product> products = entityManager.createQuery("""
    select p from Product p
    where p.category.id = :categoryId
    order by p.name
    """, Product.class)
    .setParameter("categoryId", categoryId)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

If external SQL changes `category_id`, the query cache may still retain the old ID list. Evicting individual `Product` entities may still leave the cached query result missing the moved `Product` or retaining a `Product` that changed categories.

### 2.5. Comparison table

| Cache layer | Scope | Stale data example | Resolution |
|---|---|---|---|
| L1 / persistence context | One `EntityManager`/`Session` | Managed `Product` still holds old price | `refresh()`, `clear()`, or new transaction |
| L2 entity cache | Shared across Sessions | `Product` ID 42 still holds old state | Evict entity entry/region |
| L2 collection cache | Collection role/owner | `Category.products` holds old IDs | Evict collection entry/region |
| Query cache | Query result region | Stale list of IDs/filter results | Evict query region or invalidate via query spaces |
| Database | Durable source of truth | State after external commit | Confirm transaction/commit and replication state |

## 3. Why doesn't external SQL automatically invalidate L2?

Hibernate manages caching through events and persistence operations it executes or observes. For example, when the application runs:

```java
Product product = entityManager.find(Product.class, id);
product.changePrice(new BigDecimal("125.00"));
```

Hibernate tracks dirty state, flushes SQL, and coordinates with the cache provider according to the concurrency strategy. It knows the entity type/identifier and affected query spaces.

However, when a script executes:

```sql
UPDATE products
SET price = 125.00
WHERE id = 42;
```

over an independent connection, Hibernate receives no corresponding event. The cache provider cannot automatically infer all impacted tables and entities from a SQL statement it did not observe.

Sources of changes outside the ORM can include:

- `JdbcTemplate` or JDBC connections bypassing Hibernate.
- Another application sharing the database.
- ETL/import jobs.
- Stored procedures triggered by a scheduler.
- Database triggers fired by another operation.
- DBAs running SQL directly.
- Data migrations or backfill scripts.
- CDC/replication jobs writing data.
- Another service using a different ORM or native data access framework.

Even when an external writer uses the same database server, it does not automatically participate in Hibernate's L2 cache protocol.

### 3.1. Same database does not mean same cache

A database transaction can commit successfully while an application's cache still holds an old entry. The database does not know which Hibernate cache regions on which application nodes need invalidation unless the architecture explicitly builds that mechanism.

### 3.2. Same JVM still doesn't mean Hibernate knows

A `JdbcTemplate` inside the same Spring application may share the same `DataSource` and transaction, yet its SQL bypasses Hibernate dirty checking and the L2 cache event path.

Sharing a transaction ensures database atomicity; it does not automatically keep all cache regions synchronized.

### 3.3. Triggers are also external mutations from the ORM's perspective

A trigger can update `updated_at`, status, or foreign keys when Hibernate writes to another table. If Hibernate does not know the trigger altered other rows/entities, L2 caches for those related entities can become stale.

If triggers have side effects on cacheable tables, establish an invalidation policy for those regions or avoid caching entities mutated by triggers.

## 4. Basic experiment: reproducing a stale L2 cache

Suppose `Product` is cached via Hibernate L2 and the database initially has:

```text
products
+----+----------+--------+
| id | name     | price  |
+----+----------+--------+
| 42 | Keyboard | 100.00 |
+----+----------+--------+
```

### 4.1. Enable L2 cache

Conceptual Spring Boot configuration:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=<cache-provider-region-factory>
```

The exact region factory name and dependency depend on the cache provider and version in use. Hibernate does not supply a single built-in distributed cache backend for every application; pick a provider compatible with your Hibernate version.

Mapping:

```java
@Entity
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;
}
```

### 4.2. Session A loads Product

```java
Product product = entityManager.find(Product.class, 42L);
System.out.println(product.getPrice()); // 100.00
```

Once the Session completes, state can be placed into L2 per the cache strategy/provider.

### 4.3. External writer updates the database

```java
jdbcTemplate.update(
    "update products set price = ? where id = ?",
    new BigDecimal("125.00"),
    42L
);
```

The JDBC writer's transaction commits. The database now stores `125.00`.

### 4.4. Session B reads again

A new `EntityManager` avoids keeping the old object in L1:

```java
Product reloaded = entityManager.find(Product.class, 42L);
System.out.println(reloaded.getPrice());
```

If the L2 entry has not been invalidated, Hibernate can return `100.00` from the cache without reading the new row from the database.

### 4.5. Confirm directly from the database

Read via JDBC or a transaction bypassing cache retrieval:

```sql
SELECT price
FROM products
WHERE id = 42;
```

Seeing `125.00` in the database yet `100.00` via Hibernate demonstrates stale caching. Ensure the Hibernate read uses a fresh persistence context; otherwise stale state could come from L1 instead of L2.

## 5. Distinguishing stale L1 from stale L2 experimentally

To pinpoint the exact stale layer, follow this sequence:

1. Load the entity in `EntityManager` A.
2. Note the value and close/end A.
3. External writer updates and commits to the database.
4. Create a new `EntityManager` B.
5. Read the entity via B and observe the result.
6. Evict the L2 entry.
7. Create a new `EntityManager` C and read again.
8. Compare against a direct JDBC read.

Interpretation:

| Result | Likely cause |
|---|---|
| Same `EntityManager` returns old price; new `EntityManager` returns new price | L1 stale, L2 not stale |
| New `EntityManager` still returns old; after L2 eviction returns new | L2 stale |
| Still returns old after eviction, while direct SQL returns new | Check L1, query cache, replica lag, transaction snapshot, or cache provider |
| Direct SQL also returns old | External transaction uncommitted, wrong database/schema updated, or reading stale replica |
| Entity fields are new yet membership list is old | Collection/query cache may be stale |

Do not conclude L2 is stale solely from calling `find()` inside the same transaction that already loaded the entity.

## 6. JPA Cache API: evicting one entity or an entire entity type

JPA exposes the `Cache` API through `EntityManagerFactory`:

```java
Cache cache = entityManagerFactory.getCache();

// Evict one entity instance by primary key.
cache.evict(Product.class, productId);

// Evict all cached instances of Product.
cache.evict(Product.class);

// Evict the entire shared cache of the persistence unit.
cache.evictAll();
```

### 6.1. Evicting one entity entry

Use when you know the exact ID modified by the external writer:

```java
entityManagerFactory.getCache()
    .evict(Product.class, 42L);
```

This is a narrow choice, avoiding clearing cache entries for unrelated Products.

### 6.2. Evicting the entire entity type

If external SQL updates a large set of Product IDs and no reliable list of affected IDs is available:

```java
entityManagerFactory.getCache().evict(Product.class);
```

This invalidates all cache entries for that entity type. It is simple, though it can trigger a cache-miss burst and elevated database reads afterward.

### 6.3. Evicting the entire shared cache

```java
entityManagerFactory.getCache().evictAll();
```

This is a broad action that can trigger a cache stampede or degrade performance across the whole persistence unit. Reserve it for tightly scoped operational tasks, major migrations, or recovery when affected regions cannot be determined.

### 6.4. Cache.evict does not clear L1

JPA `Cache.evict()` acts on the shared cache. If the current `EntityManager` already holds `Product` in its persistence context, getters can still return the old object.

When synchronizing both L1 and L2:

```java
entityManager.clear(); // Current L1
entityManagerFactory.getCache().evict(Product.class, productId); // L2
```

Or refresh a specific managed entity when appropriate.

## 7. Hibernate Cache API: evicting entity, collection, and query regions

The JPA `Cache` API focuses on the shared entity cache. Hibernate provides a broader API through `SessionFactory.getCache()`.

### 7.1. Evicting entity data

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

org.hibernate.Cache cache = sessionFactory.getCache();

// One Product.
cache.evictEntityData(Product.class, productId);

// Entire entity region for Product.
cache.evictEntityData(Product.class);
```

If mappings use explicit region names, Hibernate's API also offers overloads by entity name/region depending on version. Check the Javadocs for your exact Hibernate version before using specific overloads.

### 7.2. Evicting collection data

Suppose `Category` has a cached `products` collection. You can evict the collection entry for one `Category`:

```java
cache.evictCollectionData(Category.class, "products", categoryId);
```

Or evict the collection region for that role:

```java
cache.evictCollectionData(Category.class, "products");
```

Collection roles normally take the form `fully.qualified.EntityName.collectionProperty`. Hibernate 6 APIs offer overloads by entity class/role and collection role; confirm method signatures for your project's version.

### 7.3. Evicting the query cache

If an external update can alter results of cached queries:

```java
cache.evictQueryRegions();
```

This evicts query cache regions. If the application names dedicated query regions, you can evict a specific region via the corresponding API:

```java
cache.evictQueryRegion("catalog.product-search");
```

Do not evict the query cache if query caching is unused or unaffected. However, if external SQL alters predicates, sort keys, membership, or scalar results of cached queries, appropriate invalidation is mandatory.

### 7.4. Evicting all cache regions

Hibernate has an API to evict all regions:

```java
cache.evictAllRegions();
```

Its scope is broader than a single entity entry. Avoid calling it after every small external update; target the entity/collection/query regions that need invalidation.

## 8. Entity cache, collection cache, and query cache must be handled separately

Suppose external SQL runs:

```sql
UPDATE products
SET category_id = 20,
    price = 125.00
WHERE id = 42;
```

Potentially affected regions:

1. Entity `Product#42`: stale `price` and `category_id`.
2. Collection `Category#10.products`: may still contain `Product#42`.
3. Collection `Category#20.products`: may not yet contain `Product#42`.
4. Query cache for `Product where category.id = 10`: may still hold stale results.
5. Query cache for `Product where category.id = 20`: may lack ID 42.

An invalidation policy might require:

```java
cache.evictEntityData(Product.class, 42L);
cache.evictCollectionData(Category.class, "products", oldCategoryId);
cache.evictCollectionData(Category.class, "products", newCategoryId);
cache.evictQueryRegions();
```

This illustrates the scope; you need `oldCategoryId` prior to the update and the actual collection mappings. If owner IDs are unknown or the impact is broad, evict the relevant collection region/type rather than guessing.

### 8.1. Evicting only the entity can leave collections stale

If a query reads `category.getProducts()` from the collection cache, evicting `Product#42` does not automatically force Hibernate to reload collection membership.

### 8.2. Evicting only the collection can leave entities stale

The collection might return the right IDs while each `Product` ID is still hydrated from L2 with the old price.

### 8.3. Evicting only entities/collections can leave query results stale

The query cache can return ID lists or scalar values computed before the external update. Evicting entity entries does not automatically inform the query result cache that membership changed.

## 9. Query cache and query spaces

Hibernate's query cache normally pairs query result regions with timestamp/query-space tracking. When Hibernate performs mutations on query spaces it knows about, the cache infrastructure can identify which query results must be treated as stale.

External SQL bypassing Hibernate does not update query space/timestamp tracking in the cache. Consequently, the query cache can keep serving stale results.

### 9.1. Named query cache regions

Example cacheable query:

```java
List<Product> findByCategory(Long categoryId) {
    return entityManager.createQuery("""
        select p from Product p
        where p.category.id = :categoryId
        order by p.name
        """, Product.class)
        .setParameter("categoryId", categoryId)
        .setHint("org.hibernate.cacheable", true)
        .setHint("org.hibernate.cacheRegion", "catalog.product-search")
        .getResultList();
}
```

When external SQL modifies `category_id`, the query region may need eviction:

```java
sessionFactory.getCache()
    .evictQueryRegion("catalog.product-search");
```

The query cache region name must match the actual name. If the query uses the default region, evict the default/query regions via the appropriate API/version.

### 9.2. Native SQL inside Hibernate can declare synchronized spaces

If a native query runs through Hibernate `Session`, you can declare affected entities/tables:

```java
NativeQuery<?> query = entityManager
    .createNativeQuery("""
        update products
        set price = :price
        where category_id = :categoryId
        """)
    .unwrap(NativeQuery.class);

query.addSynchronizedEntityClass(Product.class);
query.setParameter("price", new BigDecimal("125.00"));
query.setParameter("categoryId", categoryId);

int updated = query.executeUpdate();
```

Synchronized query spaces inform Hibernate about related tables for certain auto-flush and query-cache invalidation operations. This is a Hibernate-specific API.

**Declaring query spaces does not refresh managed entities in L1.** If an entity is already loaded, you still need `refresh()`/`clear()` before using fresh state.

### 9.3. JDBC outside Hibernate lacks query-space metadata

```java
jdbcTemplate.update(
    "update products set price = ? where category_id = ?",
    price, categoryId
);
```

Hibernate never sees this statement and cannot infer query spaces. The application must explicitly invalidate related entity/collection/query regions.

## 10. Timing of invalidation: after commit, not before commit

A subtle bug occurs when clearing the cache before the external writer's transaction commits.

Suppose:

1. Writer A prepares to update `Product` from `100` to `125`.
2. A evicts L2 while the transaction has not yet committed.
3. Reader B misses the cache and reads the database.
4. B still sees `100` because A has not committed.
5. B puts `100` back into L2.
6. A commits `125`.
7. No further eviction occurs.

Result: L2 holds `100` again after the database committed `125`.

### 10.1. Recommended order

```text
External writer
    |
    | UPDATE products ...
    v
Database transaction
    |
    | COMMIT
    v
Publish invalidation event
    |
    v
Cache nodes evict affected regions/keys
    |
    v
New readers load committed database state
```

Evict after commit so the next cache miss reads committed database state.

### 10.2. When external writer and Hibernate share a Spring transaction

You can register an `afterCommit` callback:

```java
@Transactional
public void updateProductWithJdbc(
        Long productId,
        BigDecimal newPrice) {

    jdbcTemplate.update("""
        update products
        set price = ?, version = version + 1
        where id = ?
        """, newPrice, productId);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                sessionFactory.getCache()
                    .evictEntityData(Product.class, productId);

                sessionFactory.getCache()
                    .evictQueryRegions();
            }
        }
    );
}
```

Specific imports include Spring transaction synchronization APIs and Hibernate `SessionFactory`. This example assumes JDBC and JPA participate in the same transaction manager/`DataSource` and `sessionFactory` is the instance serving the application.

If the method runs without active transaction synchronization, the callback cannot be registered this way; the service must have an explicit transaction boundary.

### 10.3. afterCommit callback only evicts the cache of the provider it calls

If the application runs multiple nodes with local caches, a callback on Node A does not clear Node B's cache. You need clustered cache provider invalidation or an event sent to other nodes.

### 10.4. Event delivery must be reliable

If publishing the event fails after the database commits, caches can stay stale. Ways to improve reliability:

- Transactional outbox writing the invalidation event in the same database transaction.
- CDC reading committed changes and emitting events.
- Message broker with retries/acknowledgements.
- Idempotent consumers, since repeated eviction is normally safe.
- Monitoring event lag and dead-letter queues.
- Reconciliation/periodic region eviction when lost events are detected.

Do not send fire-and-forget messages and assume caches are synchronized.

## 11. Invalidation across multiple application nodes

Suppose there are three application nodes:

```text
             Load balancer
             /     |     \
          Node A Node B Node C
            |      |      |
          L2-A   L2-B   L2-C
             \     |     /
                Database
```

If each node keeps a local L2 cache:

1. Node A receives the external update.
2. Node A evicts `Product#42` from its local cache.
3. Nodes B and C still have the old entry.
4. Subsequent requests hitting B/C can return the old price.

### 11.1. Distributed cache providers

Some cache providers support clustered invalidation/replication. Configure and verify:

- Is the region actually distributed?
- Do evictions propagate to all nodes?
- Is propagation synchronous or asynchronous?
- How are network partitions handled?
- What is the cache/state lifecycle when a new node joins?
- Are cache topology and key serialization compatible?

Do not infer that using Hibernate L2 means all nodes automatically share invalidation.

### 11.2. Pub/sub invalidation events

An external writer can emit an event:

```json
{
  "eventType": "ProductChanged",
  "entityType": "Product",
  "entityId": 42,
  "version": 18,
  "changedAt": "2026-05-01T10:30:00Z"
}
```

Each node receives the event and evicts the corresponding entry:

```java
public void onProductChanged(ProductChanged event) {
    sessionFactory.getCache()
        .evictEntityData(Product.class, event.entityId());

    sessionFactory.getCache()
        .evictQueryRegions();
}
```

Events must be emitted after commit or via outbox/CDC. `version` helps ignore old events or track ordering, though version comparisons and eviction semantics must be designed consistently.

### 11.3. Evict one key or the entire region?

- Exact IDs known: evict individual entries.
- IDs unknown, entity type known: evict entity region.
- Collection membership changed: evict affected collection regions.
- Query membership/scalars changed: evict affected query regions.
- Very broad bulk update: evicting entire affected regions may be better than emitting millions of key events.

Evicting an entire region causes many cache misses; factor in database capacity and cache warm-up after invalidation.

### 11.4. Offline nodes or lost events

A node offline while events were broadcast may return with stale cache entries if the provider does not guarantee state/invalidations on reconnect. When a node restarts or loses event bus connectivity, you need to:

- Clear/evict regions before serving traffic.
- Replay missing invalidation events.
- Use version/generation watermarks.
- Or disable cache regions during recovery.

## 12. Choosing a concurrency strategy compatible with external writers

Hibernate provides cache concurrency strategies. They govern interactions between ORM sessions and the cache provider; they do not turn external SQL into a Hibernate-aware update.

### 12.1. READ_ONLY

For data that is nearly immutable after creation, such as country codes or rarely changing catalog references.

If external SQL alters an entity cached as `READ_ONLY`, the application can still return stale data and this strategy does not synchronize external writers. Truly mutable data should not be marked `READ_ONLY` merely for speed.

### 12.2. NONSTRICT_READ_WRITE

Allows a stale window in scenarios with infrequent updates where temporary stale reads are acceptable.

This is not a reliable invalidation mechanism for external writers. Without cache notifications from external updates, stale state can persist until natural TTL/eviction.

### 12.3. READ_WRITE

Uses cache provider soft-locking/coordination around ORM updates to reduce inconsistent reads within Hibernate-managed flows.

An external JDBC writer does not participate in that soft-lock protocol. Therefore, `READ_WRITE` does not guarantee cache invalidation when SQL runs outside the ORM.

### 12.4. TRANSACTIONAL

Relies on a cache provider and transaction integration supporting transactional cache capabilities. This requires provider support for the necessary semantics; you cannot merely toggle a property and gain strong consistency between the database and external writers.

If external writers do not participate in the same transaction/cache protocol, a separate synchronization mechanism is still needed.

### 12.5. Strategy selection table

| Strategy | Suitable use case | External update |
|---|---|---|
| `READ_ONLY` | Immutable data | Does not update itself; external mutations break assumptions |
| `NONSTRICT_READ_WRITE` | Infrequently changing data, stale window acceptable | Needs TTL/invalidation; stale window can persist |
| `READ_WRITE` | Mutable data managed by Hibernate | External writers do not join the soft-lock protocol |
| `TRANSACTIONAL` | Provider with transactional cache integration | External writers must participate in compatible protocol |

**A cache strategy does not replace an invalidation contract.** When external writers exist, the first decision is whether caching still fits consistency requirements.

## 13. Cache TTL and expiry are not strong consistency

Cache providers typically allow configuring:

- Time to live (TTL).
- Time to idle (TTI).
- Maximum entries/size.
- Eviction policies.
- Expiry after access or write.

TTL bounds how long an entry lives, yet does not guarantee readers always see the new value immediately after database commit.

For example, a 5-minute TTL means an entry can remain stale for nearly 5 minutes if no invalidation event arrives. It does not mean data synchronizes itself within those first 5 minutes.

### 13.1. Choosing TTL by freshness requirement

| Data | Freshness requirement | Approach |
|---|---|---|
| Country/reference codes | Infrequent changes, brief staleness acceptable | L2 + long TTL |
| Product catalog | Batch changes, needs updates within seconds | Event invalidation + fallback TTL |
| Inventory/available quantity | Must be very fresh | Disable L2 or use strict consistency mechanism |
| Account balance | Financial/high consistency | Avoid stale caches for write decisions |
| Dashboard aggregates | Some delay acceptable | Dedicated TTL/cache with freshness metadata |

### 13.2. TTL as a safety net

If an invalidation event is lost, TTL caps how long staleness lasts. However, if the requirement is "immediately after commit every reader sees the new value", TTL is insufficient.

### 13.3. Stale-while-revalidate

Some systems accept serving old data while refreshing in the background. That is an explicit product policy, not an implicit behavior of L2. Do not use stale-while-revalidate for data requiring strict consistency without a business decision.

## 14. External updates and @Version

Cache invalidation only handles reading fresh state. It does not automatically protect optimistic locking.

Suppose `Product` has:

```java
@Version
private long version;
```

Hibernate loaded `Product` with `version=7` into L1/L2. External SQL updates the price without incrementing `version`:

```sql
UPDATE products
SET price = 125.00
WHERE id = 42;
```

Another Hibernate transaction still holding the `version=7` entity can emit an UPDATE with predicate `version=7`. Because the database version is still 7, that update can succeed and overwrite the external writer's price.

### 14.1. External writers must honor the version policy

If the version column serves as an optimistic-lock token, external SQL should increment version atomically:

```sql
UPDATE products
SET price = 125.00,
    version = version + 1
WHERE id = 42;
```

Then an ORM update with the old version affects zero rows and can detect the conflict.

### 14.2. Cache eviction does not change version increment

Evicting `Product#42` from L2 does not alter the version of managed instances already in L1. An open Session can continue holding the old version.

Therefore, external writers must coordinate all of:

1. Database updates and version policy.
2. L1 lifecycle of open Sessions.
3. L2 entity/collection cache invalidation.
4. Query cache invalidation.
5. Multi-node event propagation.

### 14.3. Bulk updating multiple rows

If external SQL modifies many entities with `@Version`, update `version` on all affected rows. When affected rows are computed by a predicate, increment `version` in the statement itself:

```sql
UPDATE products
SET status = 'INACTIVE',
    version = version + 1
WHERE last_sold_at < ?;
```

Ensure other external writers follow the same convention. One writer omitting `version` can break the optimistic-locking guarantee across the system.

## 15. External writers and audit fields/domain events

Hibernate callbacks and Envers do not automatically execute when an external process runs SQL.

If a table has:

- `updated_at`.
- `updated_by`.
- `version`.
- Audit history.
- Outbox events.
- Search-index synchronization.
- Derived tables/materialized views.

then the external writer must follow the corresponding policy.

Example:

```sql
UPDATE products
SET price = ?,
    updated_at = CURRENT_TIMESTAMP,
    updated_by = ?,
    version = version + 1
WHERE id = ?;
```

This only updates those columns; it does not automatically create an Envers revision or domain event. If downstream systems must learn about changes, use outbox/CDC or an appropriate audit mechanism.

### 15.1. A cache invalidation event is not necessarily a domain event

`ProductCacheInvalidated` only states that a cache entry should be removed. It does not fully describe the business action, actor, old/new values, or side effects.

A rich domain event can serve multiple consumers, while keeping responsibilities clear:
- Cache invalidation.
- Audit/compliance.
- Search index updates.
- Business notifications.

Do not use a bare eviction message as an audit trail.

## 16. Bypassing L2 for reads requiring high freshness

JPA provides cache retrieve/store modes. They are useful when you need to bypass L2 for a single operation.

### 16.1. CacheRetrieveMode.BYPASS

Instructs the provider not to fetch the entity from the shared cache for that load.

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product product = entityManager.find(
    Product.class,
    productId,
    hints
);
```

The entity can still be returned from L1 if already managed in the persistence context. To inspect the database, use a fresh `EntityManager` or `clear` before `find`.

### 16.2. CacheStoreMode.BYPASS

Avoids putting the read state into the shared cache:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

Product product = entityManager.find(
    Product.class,
    productId,
    hints
);
```

Use when a read path must read the database without altering shared cache state.

### 16.3. CacheStoreMode.REFRESH

If you want to read the database and refresh the shared cache entry from the fresh state:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Product product = entityManager.find(
    Product.class,
    productId,
    hints
);
```

This requests bypassing stale retrieval and updating the shared cache with the newly read data. Verify provider/version behavior and transaction semantics.

### 16.4. Bypassing cache does not solve query/collection caches automatically

The modes above apply to entity cache retrieval/storage for the corresponding JPA operation. If query results or collection caches are stale, invalidate those cache regions separately. Bypassing on an entity `find` does not guarantee query cache membership is up to date.

### 16.5. Do not use bypass as the default for every request

If every request bypasses L2, caching delivers no benefit while retaining complexity. Use it only for freshness-critical operations or deliberate diagnostic paths.

## 17. Architectural options when external writers exist

Several common models exist.

### 17.1. Model A: Hibernate is the sole writer

All mutations go through the same ORM/cache integration.

Advantages:
- Hibernate knows entity changes and query spaces.
- Lifecycle/version/cache strategies coordinate cleanly.
- Easy to control transaction boundaries.

Fits when no external ETL/SQL writers exist or all changes route through the service layer.

### 17.2. Model B: External writer emits invalidation events

The external writer commits to the database and emits an event/outbox entry. Application nodes evict affected cache regions/keys.

Advantages:
- Allows multiple writers.
- Invalidation can be near real-time.
- Scales across multiple nodes.

Must solve:
- Event delivery reliability.
- Event ordering/duplication.
- Offline nodes.
- Invalidation scope.
- Races between commit and consumer.
- Cache provider propagation.

### 17.3. Model C: CDC-based invalidation

Change Data Capture reads the transaction log/binlog/WAL and emits events post-commit.

Advantages:
- Observes multiple diverse write sources.
- Does not require every writer to publish events itself.
- Events reflect committed changes per CDC semantics.

Must solve:
- Mapping table changes to entity/collection/query regions.
- Transaction ordering.
- Schema evolution.
- Event lag and replay.
- Bulk updates generating huge event volumes.
- Identifying primary keys/tenants.

### 17.4. Model D: Disable L2 for entities mutated outside ORM

If reliable invalidation cannot be guaranteed, drop L2 for entities/collections modified by external writers.

Advantages:
- Eliminates stale shared-cache entries.
- Less reliance on event delivery.
- Simpler semantics.

Cost:
- More database reads.
- May require query/index/read-model optimization.
- Can still cache other independent reference data.

### 17.5. Model E: TTL with an acceptable stale window

Fits data not sensitive to immediate freshness. Document TTL and maximum stale window, monitor cache age, and provide a force-refresh mechanism when needed.

Do not use TTL as a guarantee of strong consistency.

## 18. Multi-node and cache invalidation experiments

Suppose two nodes A and B maintain separate L2 caches or distributed regions.

Test procedure:

1. Node A loads `Product#42` to populate the cache.
2. Node B loads `Product#42` to populate the cache.
3. External writer commits a new price.
4. Emit invalidation event.
5. Node A receives the event and evicts the entry.
6. Node B receives the event and evicts the entry.
7. Send read requests through each node.
8. Confirm both nodes see the new price.
9. Shut down one node while events are broadcast, then restart it.
10. Confirm the restarted node does not serve stale entries.

### 18.1. Testing duplicate events

Send the same invalidation event twice. Eviction should generally be idempotent; the outcome must neither error nor corrupt the cache.

### 18.2. Testing out-of-order events

Suppose `Product` versions 12 and 13 update back-to-back. If event version 12 arrives after event 13, the consumer must not resurrect old state. Evict-only events are usually safer than writing event payloads directly into cache; if populating cache from payloads, compare versions before putting.

### 18.3. Testing broker outages

Disconnect the message broker/network as the external writer commits. Verify outbox/CDC retries and confirm nodes do not serve stale data beyond the freshness contract.

### 18.4. Testing cache stampede

Evicting an entire region can send many concurrent misses straight to the database. Measure load after an invalidation burst, using provider-specific single-flight/locking/TTL jitter if appropriate.

## 19. Cache statistics and diagnostic tools

Enable Hibernate Statistics in test/diagnostic profiles:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Read counters:

```java
Statistics statistics = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long hits = statistics.getSecondLevelCacheHitCount();
long misses = statistics.getSecondLevelCacheMissCount();
long puts = statistics.getSecondLevelCachePutCount();
long queryCacheHits = statistics.getQueryCacheHitCount();
long queryCacheMisses = statistics.getQueryCacheMissCount();
```

Verify exact counter names and semantics against the Hibernate version in use.

### 19.1. Measuring before and after invalidation

A test can:

1. Reset Statistics.
2. Read `Product` to populate the cache.
3. Read again in a fresh `EntityManager`.
4. Confirm L2 hit count increased.
5. Run external update.
6. Evict the entity entry.
7. Read again.
8. Confirm cache miss/fresh load or put per provider behavior.

Do not assert a fixed hit/put count for every single read if provider access strategies, transaction timing, or cache settings vary.

### 19.2. Do not use global Statistics in parallel tests

Statistics are usually `SessionFactory`-scoped. `clear()` can affect other tests/requests. Run cache-count tests sequentially or use scoped instrumentation/provider metrics.

### 19.3. Observe cache provider metrics too

Beyond Hibernate counters, monitor:

- Region size/entry count.
- Hits/misses/puts/evictions.
- Expiration count.
- Cache memory/heap/off-heap usage.
- Replication/invalidation latency.
- Network errors.
- Rebalance/reconnect events.
- Cache provider operation failures.

Hibernate Statistics does not expose every metric of a distributed cache provider.

## 20. Integration test: external JDBC update makes L2 stale, then evict

Conceptual test example. Requires an active L2 provider and `Product` marked cacheable.

```java
@SpringBootTest(properties = {
    "spring.jpa.properties.hibernate.cache.use_second_level_cache=true",
    "spring.jpa.open-in-view=false"
})
class ExternalWriterCacheIT {

    @Autowired
    private EntityManagerFactory emf;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private TransactionTemplate transactionTemplate;

    @Test
    void evictingL2MakesExternalChangeVisible() {
        Long id = seedCommittedProduct("100.00");

        // Fresh EntityManager: load Product and populate L2.
        transactionTemplate.execute(status -> {
            Product product = entityManager().find(Product.class, id);
            assertThat(product.getPrice())
                .isEqualByComparingTo("100.00");
            return null;
        });

        // External writer commits database update.
        jdbcTemplate.update(
            "update products set price = ? where id = ?",
            new BigDecimal("125.00"),
            id
        );

        // Evict shared entity entry after external update has committed.
        emf.getCache().evict(Product.class, id);

        // Fresh transaction/EntityManager reads state from database.
        BigDecimal price = transactionTemplate.execute(status ->
            entityManager().find(Product.class, id).getPrice()
        );

        assertThat(price).isEqualByComparingTo("125.00");
    }
}
```

This is an illustrative structure; the `entityManager()` helper represents a Spring-injected transaction-scoped `EntityManager`, and `seedCommittedProduct` must commit before measurement steps. In real tests, verify L2 cache is genuinely enabled, the provider is configured, the entity mapping is cacheable, and no outer test transaction retains L1 state.

### 20.1. Test proving staleness before eviction

To reproduce completely, read `Product` in a fresh transaction after the external update yet before eviction, confirming the provider returns the stale entry if the cache strategy/provider permits that scenario. Then evict and read again.

Do not hardcode stale assertions across every provider/configuration, because a provider might have its own expiry/invalidation; target tests should confirm the deployed system's behavior.

### 20.2. Test L1 separately

Inside one transaction, load an entity and then run an external JDBC update. Even after evicting L2, the managed object can remain stale. Test `refresh()` or `clear()` separately to distinguish L1 from L2.

### 20.3. Test collection membership

Create Category A and B, and cache both collections. External SQL changes `products.category_id`. Evicting the `Product` entity alone is insufficient; test collection caches and query caches after evicting the proper regions.

## 21. Integration test: CacheRetrieveMode and CacheStoreMode

To read the database without taking stale entities from L2:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

Product product = entityManager.find(
    Product.class,
    productId,
    hints
);
```

Before running, use a fresh `EntityManager` or clear the persistence context. If the entity is already managed in L1, cache retrieve modes do not force Hibernate to discard the existing managed instance.

To load database state and refresh the shared cache:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);
```

Tests should verify:
- The returned result matches committed state.
- The stale L2 entry is replaced per provider semantics.
- A subsequent fresh `EntityManager` reads the new state.
- Related query/collection caches are invalidated separately if needed.

## 22. Race conditions in invalidation

Cache invalidation is more than just calling `evict()`. Timing and event order matter greatly.

### 22.1. Evicting before commit

A reader can repopulate the cache with old database state before the writer commits. This is the race described in Section 10.

### 22.2. Evicting after commit with delayed events

In the window between database commit and consumer eviction, readers can fetch stale entries. If absolute freshness is required, asynchronous invalidation leaves a stale window that cannot be eliminated with an event bus alone.

Options:
- Do not cache that entity.
- Synchronously invalidate before confirming completion, using an appropriate protocol.
- Read directly from the database for freshness-critical paths.
- Use versions/fencing tokens to prevent stale state from being accepted.
- Accept and document bounded staleness if business rules allow.

### 22.3. Evicting while an old request puts stale state back

A Session started before the external update may be reading old state; after the cache is evicted, that Session may finish and write stale state back into the cache depending on timing/provider strategy.

Stronger solutions require coordination/version-aware cache writes, transaction isolation, and suitable provider semantics. Do not assume a single eviction eliminates all in-flight readers.

### 22.4. Version/generation-based invalidation

You can attach a version or generation number to the event/cache protocol. When a consumer receives a newer event, it bumps the generation or evicts the key. Cache fills from a read belonging to an older generation must be rejected if the protocol supports it.

This is typically logic at the application/cache layer or provider integration, not an automatic built-in feature of `@Cache`.

## 23. Bulk external updates and invalidation scope

An ETL job may update 200,000 `Product`s. Evicting ID by ID after the update can generate huge event volume and complexity.

### 23.1. Evicting the whole entity region

If most `Product` rows changed, evicting the `Product` region can be simpler. The cache repopulates gradually on reads.

### 23.2. Evicting collection regions

If category membership changed broadly, affected collection regions need invalidation. When owner IDs are unknown, evicting the entire collection role can be safer.

### 23.3. Evicting query regions

If the query cache holds queries depending on `products`, evict the relevant query regions or the whole query cache if exact regions cannot be determined.

### 23.4. Avoiding invalidation storms

Evicting too many regions at once can overload the database with cache misses. You can:

- Run in a maintenance window or throttle traffic.
- Warm selected read models after the update.
- Partition updates/invalidations.
- Use TTL jitter and cache provider stampede protection.
- Temporarily bypass cache for affected workloads.
- Monitor DB connection pool and latency during warm-up.

## 24. Database replication and reading from replicas

One issue easily mistaken for stale L2 is replication lag.

Suppose an external writer commits on the primary, yet Hibernate's datasource reads from a replica that has not yet received that transaction. Even after evicting L2, a cache-miss query hitting the replica still sees old data.

Distinguish:

- Direct read on primary returns new state.
- Read on replica returns old state.
- L2 hit returns old state.
- L1 managed object returns old state.

If the system uses read/write splitting, invalidation consumers must understand read sources. For read-after-write consistency, route requests to primary for a time window or use replication position/LSN tokens to wait for the replica to catch up.

Evicting L2 does not fix replication lag.

## 25. When to disable L2 for entities updated by external writers

If external writes are frequent, reliable events are unavailable, or freshness requirements are strict, consider not caching that entity.

Example:

```java
@Entity
@Cacheable(false)
public class InventoryBalance {
    @Id
    private Long productId;

    private long availableQuantity;
}
```

Or omit Hibernate `@Cache` on that entity/collection.

### 25.1. No need to turn off L2 application-wide

You can exclude only mutable entities touched by external writers while continuing to cache:
- Country/reference tables.
- Rarely changing product metadata.
- Immutable lookup entities.
- Collections never altered outside the ORM.

Separate cache policies by domain and freshness requirements.

### 25.2. Application-layer caches face the same problem

Switching from Hibernate L2 to Redis/Caffeine/custom caches still requires invalidation on external updates. Changing cache technology does not make the problem disappear; it only changes keys, eviction, and propagation mechanics.

### 25.3. Caching yields little value if always bypassed

If every read requires `CacheRetrieveMode.BYPASS`, consider removing L2 from that entity instead of maintaining an unused cache.

## 26. External-writer invalidation design checklist

Before enabling L2 for an entity, answer:

1. Which writers exist outside Hibernate?
2. Which tables/columns do they update?
3. Do triggers/stored procedures mutate related tables?
4. Which entity cache regions are affected?
5. Which collection roles are affected by FK/membership changes?
6. Which query cache regions hold results depending on those tables?
7. Does the external writer know affected primary keys/owner IDs?
8. Does it increment `@Version` per policy?
9. How are audit fields and domain events generated?
10. By what mechanism does invalidation occur after commit?
11. Does event delivery have retries/outbox/CDC?
12. Do all application nodes receive invalidations?
13. How are offline/restarted nodes synchronized?
14. How long is the tolerable stale window?
15. Is TTL acting as a fallback?
16. Do freshness-critical paths bypass the cache?
17. How are currently open L1 contexts handled?
18. Is the L2 provider strategy suitable?
19. How are post-eviction cache stampedes controlled?
20. Are there integration tests with external SQL and multiple nodes?

## 27. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Current `EntityManager` returns stale state | L1 managed entity is stale | `refresh()` or `clear()` |
| New `EntityManager` still returns stale state | L2 entity entry is stale | Evict entity entry/region |
| Entity fields updated yet collection membership is stale | Collection cache is stale | Evict collection role/owner region |
| Query still returns old IDs | Query cache is stale | Evict query region/regions |
| Still see old state after `clear()` | L2/query cache or replica lag | Identify cache layer, bypass/evict, and read primary |
| Evicted before commit yet stale state returned | Reader repopulated from uncommitted DB | Invalidate after commit |
| Node A fresh, Node B stale | Local caches do not propagate evictions | Distributed invalidation/event bus |
| External update did not increment version | Optimistic locking may be bypassed | External writer increments version atomically |
| Cache stays stale until TTL | No invalidation events | Events/CDC/outbox or disable L2 |
| Cache eviction overloads DB | Region eviction/cache stampede | Warm-up, rate limiting, provider protection |
| Query cache stale after JDBC update | Hibernate unaware of query spaces | Evict query region or CDC invalidation |
| Trigger mutates related table without cache update | ORM unaware of trigger side effects | Explicit invalidation or disable caching there |
| Stale test behaves inconsistently | Different cache provider expiry/transaction/test context | Isolate provider config and cache stats |
| Evicted L2 yet getter still returns old value | Object still managed in L1 | Refresh/clear current context |
| Stale data persists after node restart | Persisted/off-heap cache or startup warm-up | Clear/reconcile cache before serving traffic |
| External update on primary yet read stays stale | Replica lag | Route read-after-write to primary or wait for replication |
| Cache invalidation event lost | Fire-and-forget publish | Transactional outbox/CDC, retries, monitoring |
| New Product missing from category list | Collection/query cache membership stale | Evict collection and query regions |
| Old Product still appears after changing category | Query/collection membership stale | Invalidate both old/new owners and affected query regions |
| Bulk update causes lock contention | One statement touches too many rows | Chunk batches carefully and measure lock duration |

## 28. Practice exercises

**Exercise 1 — Enable L2.** Configure a compatible cache provider, mark `Product` cacheable, and read a `Product` across two `EntityManager`s.

**Exercise 2 — External JDBC update.** Cache a `Product` priced at 100, use `JdbcTemplate` to update it to 125, open a new `EntityManager`, and observe cache behavior.

**Exercise 3 — Distinguish L1/L2.** Read in the same `EntityManager`, in a fresh `EntityManager`, and after L2 eviction.

**Exercise 4 — JPA Cache API.** Evict one Product ID, the entire `Product` entity type, and the entire shared cache; compare cache misses.

**Exercise 5 — Collection cache.** Cache `Category.products`, change `Product.category_id` via SQL, and inspect old/new collections.

**Exercise 6 — Query cache.** Cache a query of `Product` by category, externally update membership, and inspect the query region before/after eviction.

**Exercise 7 — Invalidation timing.** Evict before commit, run a reader while the writer is still uncommitted, and observe stale repopulation. Then move eviction to `afterCommit`.

**Exercise 8 — Spring afterCommit.** Use `TransactionSynchronization` to evict entity/query regions after a JDBC update within the same transaction.

**Exercise 9 — Multi-node.** Run two application instances with separate caches, perform an external update, and broadcast an invalidation event to both.

**Exercise 10 — Event failure.** Simulate broker downtime; use outbox/CDC retries and confirm the cache is eventually evicted.

**Exercise 11 — Version.** External SQL modifies `Product` without incrementing `version`; attempt an ORM update from a stale entity. Then add atomic version increment and confirm optimistic conflict.

**Exercise 12 — Cache modes.** Use `CacheRetrieveMode.BYPASS` + `CacheStoreMode.BYPASS` to read the database; try `CacheStoreMode.REFRESH` to update L2.

**Exercise 13 — TTL.** Experiment with different TTLs and measure maximum stale windows without event invalidation.

**Exercise 14 — Bulk ETL.** Update thousands of `Product`s, evict the region, and measure database load/cache warm-up.

**Exercise 15 — Trigger.** Create a trigger updating an audit/related table and identify which cache regions require invalidation.

**Exercise 16 — Replica lag.** If the environment supports a read replica, compare stale L2 vs stale replica after external commit.

**Exercise 17 — Cache-disabled comparison.** Disable L2 for `InventoryBalance` and measure the freshness/DB-load trade-off.

**Exercise 18 — Recovery.** Shut down one node while events are broadcast, restart it, and verify it does not serve stale cache entries.

## 29. Self-check questions

**1. Why can external SQL make L2 stale?**

Because Hibernate receives no event or query-space information from writers outside the ORM to invalidate cache entries.

**2. Does `EntityManager.clear()` clear L2?**

No. It detaches managed entities in the current persistence context.

**3. What does JPA `Cache.evict(Product.class, id)` handle?**

Evicts the shared-cache entry for that entity type and primary key; it does not clear managed instances in L1.

**4. Why must collection caches be evicted separately?**

Collection membership/IDs are separate cached data; evicting an entity entry does not guarantee its owner's collection is refreshed.

**5. Why can the query cache stay stale even after entity L2 is evicted?**

Query results can store stale ID lists/scalars, not just entity state.

**6. Why should eviction happen after commit?**

Evicting before commit allows readers to repopulate the cache with old uncommitted database state before the writer commits.

**7. Does `READ_WRITE` automatically protect against external JDBC updates?**

No. External writers do not join the Hibernate/cache provider soft-lock protocol.

**8. Does TTL guarantee strong consistency?**

No. TTL only bounds how long an entry lives; stale data can still be served before TTL expires.

**9. What should an external writer do regarding `@Version`?**

Increment `version` atomically per policy so Hibernate detects stale updates.

**10. Does cache invalidation on Node A automatically propagate to Node B?**

Only if the cache provider or event infrastructure is configured to propagate invalidations.

**11. Does `CacheRetrieveMode.BYPASS` bypass L1?**

No. Entities already managed in the persistence context can still be returned from L1; use a fresh `EntityManager` or `clear`.

**12. Do synchronized query spaces refresh managed entities?**

No. They inform Hibernate of related query spaces for certain flush/query-cache behaviors; they do not refresh L1 entities.

**13. When should L2 be disabled for an entity?**

When external updates are frequent, invalidation is unreliable, or freshness requirements cannot tolerate a stale window.

**14. How do query cache and collection cache differ?**

Query cache stores query results; collection cache stores state/membership of a collection association.

**15. If stale data persists even after evicting L2, what should be checked?**

L1, query/collection caches, replica lag, transaction snapshots, event timing, and the target database/schema being read.

## 30. Key takeaways

- The database and Hibernate L2 are two separate state systems. **External SQL commits do not automatically invalidate Hibernate caches**.
- Distinguish L1 persistence context, L2 entity cache, collection cache, and query cache; each layer requires separate handling.
- `EntityManager.clear()` only detaches managed entities in L1, not shared L2/query caches.
- JPA `Cache.evict()` can evict a single entity or entity type; Hibernate `SessionFactory.getCache()` offers broader APIs for entity, collection, and query regions.
- When external updates change fields, evict entity entries; when they change foreign keys/membership, handle collection regions; when they alter query membership/scalars, handle the query cache.
- **Evict after commit.** Pre-commit eviction lets readers cache old state again.
- Across multiple nodes, distributed invalidation, outbox/CDC, or reliable event buses are needed; local eviction on one node is insufficient.
- `READ_WRITE`/`TRANSACTIONAL` strategies do not automatically coordinate with writers outside Hibernate; TTL only creates a bounded stale window.
- External writers must respect `@Version`, audit fields, tenant scope, and business invariants.
- `CacheRetrieveMode.BYPASS`/`CacheStoreMode.BYPASS` read without taking from or storing into L2; they do not bypass entities already managed in L1.
- Synchronized query spaces on native queries inform Hibernate about involved tables without refreshing managed objects.
- If invalidation cannot meet the freshness contract, do not cache that mutable entity in L2.
- Test using external JDBC/ETL paths, fresh `EntityManager`s, cache stats, and multi-node scenarios; do not misdiagnose a stale L1 object as stale L2.

### References

- [Hibernate ORM 6.6 User Guide — Second-level Cache](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#caching)
- [Hibernate ORM 6.6 User Guide — Query Cache](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#caching-query)
- [Hibernate ORM 6.6 JavaDoc — Cache](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Cache.html)
- [Hibernate ORM 6.6 JavaDoc — CacheConcurrencyStrategy](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/CacheConcurrencyStrategy.html)
- [Hibernate ORM 6.6 JavaDoc — NativeQuery](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/NativeQuery.html)
- [Jakarta Persistence 3.1 Specification — Shared Cache](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence 3.1 API — Cache](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/cache)
- [Jakarta Persistence 3.1 API — CacheRetrieveMode](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/cacheretrievemode)
- [Jakarta Persistence 3.1 API — CacheStoreMode](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/cachestoremode)
- [Spring Framework Reference — Transaction Synchronization](https://docs.spring.io/spring-framework/reference/data-access/transaction/tx-resource-synchronization.html)
