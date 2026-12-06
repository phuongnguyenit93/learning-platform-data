# Eviction, Expiration, and Avoiding Overly Broad Cache Clears

Caching helps Hibernate cut database queries and improve latency for repeatedly read data. However, caching raises a vital question: **when source data changes, which components must be removed from the cache, within what scope, and at what time?**

If stale data is not invalidated when needed, the application can return outdated results (*stale data*). If you wipe the entire cache too frequently, the application loses nearly all caching benefits while triggering sudden database load spikes as concurrent requests reload data together (*cache stampede*).

This lesson distinguishes three operations commonly conflated:

- **Evict/invalidate**: remove a cache entry or set of entries so the next read fetches data from the appropriate source.
- **Expiration**: let an entry expire after a duration or cache provider policy, such as time-to-live (TTL).
- **Refresh/reload**: re-read current data and update the object or cache per policy.

In Hibernate, distinguish the **first-level cache of the Persistence Context**, the **second-level cache (L2) shared across sessions**, and the **query results cache**. They have different scopes, APIs, and consistency conditions. Calling `EntityManager.clear()` does not clear L2 entries; calling `Cache.evict(Customer.class, id)` does not update entities already managed in another EntityManager; deleting an L2 entity does not guarantee query caches, collection caches, or external caches are consistent.

Guiding principle: **invalidate only the narrowest scope sufficient to guarantee correctness, based on transaction boundaries, cache strategy, and real write paths**.

## 1. Why must eviction be managed?

Suppose the database holds:

```text
customers
+----+------+--------+
| id | name | status |
+----+------+--------+
| 42 | An   | ACTIVE |
+----+------+--------+
```

The application read `Customer#42`, putting data into L2. Afterward, another system runs direct JDBC:

```sql
UPDATE customers
SET status = 'INACTIVE'
WHERE id = 42;
```

If Hibernate does not know about this operation, subsequent reads through a new Persistence Context may keep receiving stale data from L2, depending on cache policy and entry validity.

For the application to see the change, invalidate the exact entry:

```java
EntityManagerFactory emf = ...;

emf.getCache().evict(Customer.class, 42L);
```

However, if an EntityManager already loaded and holds `Customer#42`, the call above **does not update that managed object**. To pull fresh state into the current context, you may need:

```java
em.refresh(customer);
```

or close the context, open a new one, and reload after confirming L2 was invalidated.

This scenario highlights three separate parties:

```text
Database row Customer#42
        |
        +----> Persistence Context A / L1
        |         └─ Customer#42 is managed
        |
        +----> Hibernate L2 cache
        |         └─ Customer#42 cache entry
        |
        +----> Query results cache (if enabled)
                  └─ Related query keys/results
```

Clearing one layer does not automatically drop data in the others.

## 2. Three common cache layers

| Layer | Scope | Primary contents | Typical management APIs |
| --- | --- | --- | --- |
| First-level cache (L1) | One `EntityManager` / Hibernate `Session` | Managed entities, entity entries, snapshots | `detach`, `clear`, `refresh`, Hibernate `Session.evict` |
| Second-level cache (L2) | `EntityManagerFactory` / `SessionFactory`, per provider | Entity state, collection cache, natural-id cache | JPA `Cache.evict`, Hibernate `Cache.evictEntityData`, `evictCollectionData` |
| Query results cache | Cache for results of queries marked cacheable | Query results by query key/params/pagination | Hibernate `evictQueryRegion`, `evictQueryRegions`, query cache settings |

Applications may also have:

- Application caches like Spring Cache (`@Cacheable`, `@CacheEvict`).
- Redis/caches at service boundaries.
- CDN/browser caches.
- Database buffer caches.
- HTTP response caches.

Layers outside Hibernate **are not automatically cleared** simply by calling `EntityManagerFactory.getCache()` APIs.

### 2.1. A lookup may never touch L2

L2 is not always enabled or configured for every entity. If no L2 provider is installed, `@Cacheable` does not place entities in an actual cache region.

An entity may also already reside in L1: `em.find(Customer.class, 42L)` can return the managed object directly without asking L2 or the database. Therefore, eviction experiments must separate **re-reading inside the same EntityManager** from **reading in a new EntityManager**.

## 3. Illustrative entities with cache configuration

Suppose we have `Customer` and `PurchaseOrder`:

```java
package com.example.domain;

import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.NaturalId;
import org.hibernate.annotations.NaturalIdCache;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "customer.entity"
)
@NaturalIdCache(region = "customer.natural-id")
public class Customer {

    @Id
    private Long id;

    @NaturalId(mutable = false)
    @Column(nullable = false, unique = true)
    private String email;

    private String displayName;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    @Cache(
        usage = CacheConcurrencyStrategy.READ_WRITE,
        region = "customer.orders"
    )
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }
    public List<PurchaseOrder> getOrders() { return orders; }

    public void rename(String name) {
        displayName = name;
    }
}
```

```java
package com.example.domain;

import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "purchase_orders")
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "order.entity"
)
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(nullable = false)
    private String orderNumber;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
}
```

Regions are explicitly named:

```text
customer.entity      -> State of Customer by identifier
customer.orders      -> Cache for collection role Customer.orders
customer.natural-id  -> Natural-id mapping to look up Customer
order.entity         -> State of PurchaseOrder
```

**Cache regions are not one giant bucket.** You can evict `Customer#42`'s entity entry while `Customer.orders`'s collection cache still retains its entry under the owner key.

`@Cache` here is `org.hibernate.annotations.Cache`, not Spring Framework's `@Cacheable`. Functionality depends on the configured Hibernate cache provider and region factory.

## 4. Configuring L2 cache and query cache

A typical Hibernate configuration includes:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=jcache
hibernate.cache.use_query_cache=true
```

This is a directional example for systems using JCache integration. Add the compatible Hibernate `hibernate-jcache` module, a real JCache provider, and provider-level region/TTL configs. Strategy/region factory aliases vary across Hibernate major versions; if the `jcache` alias is unsupported in your release, specify the region factory class documented in Hibernate's Javadoc.

With Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=jcache
```

This merely enables the feature. It does not guarantee a region exists with the proper TTL or concurrency strategy. Verify dependencies, boot logs, and the actual cache regions created.

### 4.1. L2 and query cache can be enabled independently

- L2 entity/collection caching can be used without caching query results.
- Query result caching requires `hibernate.cache.use_query_cache` plus marking specific queries cacheable.
- Enabling query caching globally **does not automatically cache every query**.
- A query cache hit does not guarantee every entity's state is already in L2; the cache often still resolves identifiers via L1/L2/database.

### 4.2. Match provider versions carefully

Hibernate 5, 6, and 7 differ in APIs and caching internals. JCache/Ehcache/Infinispan also differ in expiry, clustering, and transaction integration. Always check your deployed versions before copying XML/configs from older projects.

## 5. `EntityManager.clear()`: drops L1 management, not L2

```java
EntityManager em = emf.createEntityManager();

Customer c = em.find(Customer.class, 42L);
System.out.println(em.contains(c)); // true

em.clear();

System.out.println(em.contains(c)); // false
```

After `clear()`:

- `c` is **detached**, no longer managed by this EntityManager.
- Dirty checking will not synchronize subsequent edits on `c`.
- Uninitialized lazy associations may fail if accessed without an active context.
- `clear()` does not delete all L2 entries in `EntityManagerFactory`.
- `clear()` does not force other EntityManagers to drop their own managed objects.

### 5.1. Flush/clear ordering when edits exist

Do not write:

```java
Customer c = em.find(Customer.class, 42L);
c.rename("New Name");

em.clear(); // Pending changes may be discarded.
em.flush();
```

To persist and then release the context:

```java
c.rename("New Name");
em.flush();
em.clear();
```

**Flush is not commit.** SQL has been sent inside the transaction, yet it can still roll back. `clear()` does not replace transaction commit.

### 5.2. `Session.evict(entity)` is a different L1 operation

A Hibernate Session can detach a specific entity:

```java
import org.hibernate.Session;

Session session = em.unwrap(Session.class);
session.evict(c);
```

Conceptually, this operates on the Session/Persistence Context, close to `em.detach(c)`:

```java
em.detach(c);
```

Do not confuse `Session.evict(c)` with `SessionFactory.getCache().evictEntityData(...)` on L2. Despite sharing the word "evict", they operate on completely different scopes.

## 6. `EntityManager.detach(entity)` and `refresh(entity)`

To stop managing just one entity:

```java
em.detach(customer);
```

To resynchronize a managed entity's state with the database:

```java
em.refresh(customer);
```

Differences:

- `detach`: removes from L1; does not re-read DB.
- `refresh`: reloads appropriate state from the database into the managed entity.
- `clear`: detaches **all** entities in the context.
- `flush`: syncs pending state to DB within the transaction.
- L2 `evict`: removes an entry from the shared cache; does not update already-managed Java objects.

A `refresh` operation interacts with optimistic locking/isolation, cascade refresh, pending changes, and cache-store rules. Never call `refresh` on thousands of entities just to "clear the cache".

### 6.1. `find()` in the same context can still return the old object

```java
Customer first = em.find(Customer.class, 42L);

emf.getCache().evict(Customer.class, 42L);

Customer second = em.find(Customer.class, 42L);

System.out.println(first == second); // Typically true.
```

Evicting L2 does not break `em`'s identity map. If the database was updated outside Hibernate, `second` may still hold stale state identical to `first` until the context is refreshed, cleared, or closed per proper semantics.

## 7. JPA `Cache.evict(entityClass, primaryKey)`: deleting one exact ID

Standard API:

```java
import jakarta.persistence.Cache;

Cache cache = emf.getCache();

cache.evict(Customer.class, 42L);
```

This aims to remove state for that entity type + identifier from the shared second-level cache per the JPA provider.

A subsequent read through a **new Persistence Context** may have to fetch from the DB or lower cache/provider layers depending on configuration.

### 7.1. `Cache.contains()` checks presence, not freshness

```java
boolean present =
    emf.getCache().contains(Customer.class, 42L);
```

`true` indicates the provider considers an entry present in the shared cache per API. It **does not prove** cached data matches the latest DB state, nor does it inspect caches on other cluster nodes.

### 7.2. Key scope

Better:

```java
cache.evict(Customer.class, 42L);
```

than:

```java
cache.evict(Customer.class);
```

when only `Customer#42` was modified outside the ORM and the provider/policy supports key-level eviction.

A class-level eviction clears **every `Customer` entry** in L2—a far broader blast radius.

## 8. JPA `Cache.evict(entityClass)` and `Cache.evictAll()`

JPA supports:

```java
Cache cache = emf.getCache();

cache.evict(Customer.class); // Every entry for entity type Customer.
cache.evictAll();            // All cached entities within JPA Cache scope.
```

Use according to actual need:

| API | Intended scope | Cost / risk |
| --- | --- | --- |
| `evict(Customer.class, 42L)` | One entity by ID | Narrowest in this group |
| `evict(Customer.class)` | All `Customer` entries | Drops hit rate for the entire entity type |
| `evictAll()` | Whole entity cache per JPA API | Very broad, can trigger a read miss spike |

**Never assume `Cache.evictAll()` clears all Hibernate collection/query/natural-id regions or caches outside the ORM.** The JPA API targets the shared entity second-level cache; Hibernate provides additional APIs for other region types.

### 8.1. When does class-level eviction make sense?

For example:

- A migration updates a huge percentage of records of the same entity type outside Hibernate.
- Keys changed in a way where listing all affected IDs is impossible.
- Security/consistency policy requires reloading all `Customer` entries, paired with an operational plan against thundering herds.
- A rare event lacks sufficient metadata to pinpoint individual keys.

Never call `cache.evict(Customer.class)` after updating a single customer profile when the exact ID is already known.

## 9. Hibernate `SessionFactory.getCache()` manages more regions than JPA `Cache`

Hibernate exposes a dedicated API:

```java
import org.hibernate.SessionFactory;
import org.hibernate.Cache;

SessionFactory sf = emf.unwrap(SessionFactory.class);
Cache hibernateCache = sf.getCache();
```

Illustrative operations:

```java
hibernateCache.evictEntityData(Customer.class, 42L);

hibernateCache.evictEntityData(Customer.class);

hibernateCache.evictCollectionData(
    "com.example.domain.Customer.orders",
    42L
);

hibernateCache.evictNaturalIdData(Customer.class);

hibernateCache.evictQueryRegion("orders.search");

hibernateCache.evictQueryRegions();
```

Meaning:

- `evictEntityData(Customer.class, 42L)`: entity cache entry by ID.
- `evictEntityData(Customer.class)`: all `Customer` entity entries in that region.
- `evictCollectionData(role, ownerId)`: collection cache entry for role + owner.
- `evictNaturalIdData(Customer.class)`: natural-id cache data for the entity type.
- `evictQueryRegion(name)`: a named query-results cache region.
- `evictQueryRegions()`: associated query-result regions.

Method signatures and package names can vary in older Hibernate major versions; check exact Javadocs. These operations apply only to regions managed by Hibernate/the cache provider, not every Redis/Spring cache across the system.

### 9.1. Use role names, not table names, when evicting collections

A collection role is typically:

```text
com.example.domain.Customer.orders
```

which is **entity name + collection property**, not the `purchase_orders` table name.

If the application renames the entity, field, or mapping role, verify the region/role names accordingly.

### 9.2. Natural-ID cache is a separate kind of state

If `Customer` uses:

```java
@NaturalId(mutable = false)
private String email;
```

with `@NaturalIdCache`, Hibernate caches the natural key → identifier mapping.

Evicting an entity by ID **should not be relied on as a promise that all natural-id cache keys reset cleanly after arbitrary external writes**. If an external process modifies natural IDs, address the natural-id region separately—and better yet, avoid mutating immutable natural IDs outside mapping contracts.

## 10. Priority order: ID → owner key → region → all

When invalidation is required, determine **what actually changed**.

Suppose an external system updates `Customer#42.displayName`:

```java
cache.evict(Customer.class, 42L);
```

If it inserts/deletes an order for `Customer#42` outside Hibernate, also address the collection cache:

```java
hibernateCache.evictCollectionData(
    "com.example.domain.Customer.orders",
    42L
);
```

If `PurchaseOrder#901` has an attribute modified:

```java
hibernateCache.evictEntityData(PurchaseOrder.class, 901L);
```

For query caches holding scalar reports like order totals, invalidate the affected query-result region or rely on proper query-space synchronization.

### 10.1. Scope selection table

| Out-of-ORM change | Potentially stale caches | Targeted eviction |
| --- | --- | --- |
| Rename `Customer#42` | `Customer#42` L2 | Entity by ID |
| Add `Order#901` to `Customer#42` | `Customer.orders` collection by owner; query results | Collection owner key and dependent query cache |
| Change `Order#901` total | `PurchaseOrder#901` L2; cached aggregate queries | Entity by ID and appropriate query-result invalidation |
| Change natural-id email | `Customer` entity, natural-id index | Entity entry and natural-id region/keys appropriately |
| Bulk update 100 known Customer IDs | 100 entity entries | Evict per ID, or by region if cost/operations justify |
| Migration updates nearly all Customers | Many `Customer` entries | Planned region-level eviction |
| Incompatible deployment schema/type | Affected cache payloads/regions | Roll/version cache regions or affected areas |
| DB data changed, unknown tables/IDs | Unknown | Add change metadata/CDC; broad invalidation is only a fallback |

L2 eviction by ID does not cause Hibernate to update cached scalar query results automatically. Distinguish the types of cached state.

## 11. Collection cache differs from child entity cache

In our example:

```java
@OneToMany(mappedBy = "customer")
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "customer.orders"
)
private List<PurchaseOrder> orders;
```

Collection caches usually store information needed to reconstruct collection membership/associations, such as the identifiers of orders belonging to a customer. That does not mean every `PurchaseOrder`'s full attributes live inside that collection entry.

Diagram:

```text
customer.entity:
  Customer#42 -> Customer state

customer.orders:
  Customer#42 -> membership [901, 902, 903]

order.entity:
  Order#901 -> Order#901 state
  Order#902 -> Order#902 state
  Order#903 -> Order#903 state
```

If external SQL inserts `Order#904` for `Customer#42`, `Customer.orders` collection cache may still return `[901,902,903]`.

Evicting only:

```java
hibernateCache.evictEntityData(PurchaseOrder.class, 904L);
```

does not refresh collection membership. You must invalidate the owner's collection entry if this region is cached:

```java
hibernateCache.evictCollectionData(
    "com.example.domain.Customer.orders",
    42L
);
```

Conversely, evicting collection membership does not evict state for individual child entities. Each target has its own region and key.

### 11.1. Bidirectional relationships and FK changes

If an order moves from `Customer#42` to `Customer#43` outside the ORM, both owner collections change:

```java
hibernateCache.evictCollectionData(role, 42L);
hibernateCache.evictCollectionData(role, 43L);
```

The affected `PurchaseOrder` entity must also be invalidated if the FK is stored in entity state. This is a classic case requiring **both the old owner ID and new owner ID** to evict just the exact keys.

## 12. What is the query results cache?

For a Hibernate HQL query:

```java
import org.hibernate.Session;
import org.hibernate.query.Query;

Session session = em.unwrap(Session.class);

Query<PurchaseOrder> query = session.createQuery("""
    select o
    from PurchaseOrder o
    where o.customer.id = :customerId
      and o.status = :status
    order by o.id
    """, PurchaseOrder.class);

query.setParameter("customerId", 42L);
query.setParameter("status", "PAID");

query.setCacheable(true);
query.setCacheRegion("orders.search");

List<PurchaseOrder> orders = query.getResultList();
```

When `hibernate.cache.use_query_cache=true`, Hibernate can store query results keyed by SQL/HQL semantics, bind parameters, pagination/filters, and related factors.

The query cache is not a simple `Customer#42 -> object` map. It may store identifiers for entity results and/or scalar values to return when the same query runs again.

### 12.1. Query caching does not automatically mean fewer SQL statements

If cached query results hold entity identifiers while entity state is absent from L2, Hibernate may still run SQL to resolve entities.

Conversely, if a projection returns scalar aggregates that are cached, those scalar values can go stale if the database changes outside Hibernate without invalidation.

### 12.2. Query caching does not cache every query

Setting:

```properties
hibernate.cache.use_query_cache=true
```

only enables the capability. Individual queries still need:

```java
query.setCacheable(true);
```

or an equivalent hint/configuration per your Hibernate version. Never assume all repository queries are cached solely because of that property.

## 13. Clearing one query region instead of the entire query cache

If a query specifies a region:

```java
query.setCacheRegion("orders.search");
```

then when clearing results for that query group:

```java
sf.getCache().evictQueryRegion("orders.search");
```

This has a narrower scope than:

```java
sf.getCache().evictQueryRegions();
```

since `evictQueryRegions()` broadly invalidates query-result regions.

A system may define:

```text
orders.search
orders.statistics
reference-data.lookups
dashboard.summary
```

When an external update affects only the dashboard summary, avoid wiping all lookup/search regions when the specific region is known.

### 13.1. Evicting a region is not evicting a single query key

Across common Hibernate Cache APIs, the eviction unit for query results is the **region**, not an arbitrary individual query key + parameter tuple. If ultra-granular invalidation per individual query result is needed, design a dedicated mechanism rather than expecting an API that doesn't exist.

Region design is therefore strategic: group queries with distinct update/invalidation frequencies into separate regions.

## 14. How does Hibernate track query cache invalidation?

To avoid serving stale query results after ORM updates, Hibernate tracks modified query spaces/tables and corresponding timestamp/invalidation metadata. Region names and implementation details vary across versions, yet the core idea is:

```text
Query results cache
  Query key -> cached results + valid-as-of timestamp

Update-timestamps/invalidation metadata
  Table/query space -> most recent modification mark

On cache read:
  if involved query spaces changed after cached result -> miss/requery
```

Changes **known to and synchronized properly by Hibernate** automatically trigger query cache invalidation across affected query spaces.

**Changes outside Hibernate** (direct JDBC, other services, external migrations) generally fail to update this metadata. That is why event-driven invalidation or TTL/other consistency guarantees are required.

### 14.1. Never let the timestamps region expire earlier than query results

A rule emphasized in Hibernate docs: the cache holding update timestamps/invalidation metadata must not expire before live query results. If metadata vanishes early, Hibernate loses the information required to tell whether cached query results became stale.

For providers using TTL/TTI, inspect how your Hibernate version uses the timestamps region and **never slap a short TTL on it arbitrarily**. The query results region and the update timestamps region serve distinct purposes.

### 14.2. Evicting the query cache does not refresh L1

Even after the query cache is evicted, a query can return a managed entity of the same ID already sitting in L1 with old state. Verifying consistency must account for both object lifecycle and transaction isolation.

## 15. Normal ORM updates usually coordinate with the cache

Example:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Customer c = em.find(Customer.class, 42L);
c.rename("New Name");

tx.commit();
```

When updates flow through Hibernate with properly configured and supported cache strategies, Hibernate updates or invalidates L2 entries and related query cache spaces as part of lifecycle/transaction management.

**Never reflexively add `Cache.evictAll()` after every `save()`/`commit()`**:

- Wastes or undermines the existing consistency strategy.
- Unnecessarily crushes hit rates.
- Creates database load spikes.
- Still fails to clear other layers like HTTP caches or local business caches.

Verify that your cache concurrency strategy, query caching, and transaction provider align with application write patterns. Manual invalidation matters primarily when data **is changed outside Hibernate's observable paths** or in application-specific scenarios.

## 16. Bulk HQL/JPQL DML and native SQL differ

A bulk HQL statement:

```java
int updated = em.createQuery("""
    update Customer c
    set c.displayName = :name
    where c.id in :ids
    """)
    .setParameter("name", "New display name")
    .setParameter("ids", List.of(42L, 43L))
    .executeUpdate();
```

does not pass through per-entity dirty checking like calling `c.rename()`.

Hibernate generally knows which entity/query spaces a bulk HQL update touches and performs corresponding cache invalidation; however, `Customer#42` and `Customer#43` already sitting in the current EntityManager's L1 can still keep old state.

With native SQL:

```java
em.createNativeQuery("""
    update customers
    set name = ?
    where id = ?
    """)
    .setParameter(1, "New name")
    .setParameter(2, 42L)
    .executeUpdate();
```

whether Hibernate accurately knows affected query spaces depends on the API path, synchronization info, and provider/version. Hibernate may apply very broad invalidation when lacking details; in other situations, an external SQL writer outside Hibernate emits zero cache events.

### 16.1. Supplying synchronized query spaces for `NativeQuery`

When using Hibernate `NativeQuery`:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> q = session.createNativeQuery("""
    update customers
    set name = :name
    where id = :id
    """);

q.addSynchronizedEntityClass(Customer.class);
q.setParameter("name", "New name");
q.setParameter("id", 42L);

q.executeUpdate();
```

Synchronized entity/query space APIs inform Hibernate which tables/entity spaces the operation touches so it handles flush and cache invalidation per that version's mechanism.

For native queries **outside the ORM** (JDBC from another process), this call never runs; you need a dedicated change-notification mechanism.

### 16.2. Avoid wiping the entire cache just because of a native query

When a native query can declare synchronized spaces, doing so is usually far better than suffering coarse invalidation because Hibernate could not tell which table changed. If modified IDs are known, the application can also perform ID-level invalidation on specific cache regions in a well-designed flow.

Do not assume native SQL always invalidates just one row; query spaces are table/space-level metadata, whereas key-level invalidation requires knowing exact changed identifiers.

## 17. Writes outside Hibernate: event-driven invalidation

Example:

```text
Service A (JDBC writer) ---> UPDATE customers
                           |
                           v
                       DB COMMIT
                           |
                           v
                     Change event:
                     CustomerUpdated(id=42)
                           |
                           v
                Service B (Hibernate cache)
                     evict Customer#42
```

Ways to deliver events:

- Transactional outbox.
- CDC (change-data-capture) from database logs.
- Message broker with retries and deduplication.
- In-process post-commit events, if all writers live in the same process.
- Scheduled reconciliation when real-time events are unavailable.

Minimum metadata for precise invalidation generally includes:

- Entity/table type.
- Primary key/tenant key.
- Change type: INSERT/UPDATE/DELETE.
- Old/new relationship owner IDs if collection membership changed.
- Version/sequence or a mechanism handling out-of-order events.
- Dependent queries/materialized views.

### 17.1. Events missing IDs cause overly broad eviction

An event shaped like:

```text
"Customer table changed"
```

only identifies an affected region, not `Customer#42`. Receiving such coarse events forces evicting the entire `Customer` region, sacrificing huge hit rates.

An event shaped like:

```text
CustomerUpdated(tenantId=5, customerId=42)
```

enables precise key-based invalidation, provided provider APIs and tenant key models support it.

### 17.2. After-commit does not eliminate every race

If you evict **before the database transaction commits**, a concurrent reader can miss the cache, read the **old value** from the database, and populate the old data back into the cache. Hence invalidation usually needs to tie to successful commit completion or use a transaction-aware cache strategy.

Yet even with after-commit events, if event delivery lags, readers experience a stale window. State the consistency model clearly and handle retries/out-of-order events; never promise absolute zero staleness with asynchronous invalidation.

## 18. Eviction and transaction boundaries

Three distinct moments to separate:

```text
(1) UPDATE executes inside DB transaction
(2) DB COMMIT succeeds
(3) Cache entry is invalidated across node(s)
```

If (3) occurs too early, readers risk re-populating from uncommitted/old state.

If (3) occurs too late, readers can observe stale entries between (2) and (3).

Some cache concurrency strategies/providers offer dedicated transactional or locking behavior to narrow races during Hibernate-managed updates. For external writers, design an appropriate invalidation protocol—such as outbox/CDC, versioned keys, or DB-level consistency boundaries.

### 18.1. Do not call `evictAll()` inside a transaction "just to be safe"

```java
tx.begin();
updateOneCustomer();
emf.getCache().evictAll();
tx.commit();
```

This approach can:

- Clear far too many entries.
- Cause cache misses before commit.
- Let concurrent readers reload old data.
- Still fail to refresh managed entities in other sessions.

The right solution is not "wider eviction is safer"; it is syncing **the right keys at the right time**.

## 19. TTL: time-based expiration

*Time-to-live (TTL)* sets the maximum lifetime of a cache entry from a provider-defined reference point (usually creation/update).

Cache provider policy example:

```text
region: customer.entity
TTL: 10 minutes
```

If an entry is written at 10:00:

```text
10:00  Cache put Customer#42
10:05  Cache hit
10:10  Entry expires per TTL policy
10:11  Next read -> cache miss -> DB load
```

This is illustrative. Some providers enforce expiry **lazily** on access; others run background sweeps. "Expired" does not mean the JVM instantly reclaims every byte at the exact second TTL elapses.

### 19.1. TTL does not replace consistency when immediate updates are needed

If the DB changes at 10:01 while TTL lasts until 10:10, the cache can serve stale state for roughly nine minutes unless another eviction/invalidation happens.

Therefore:

- Rarely changing reference data can tolerate long TTLs.
- Access permissions, inventory, credit limits, or strictly consistent state require stronger mechanisms than TTL alone.
- TTL serves as a **safety net** for lost invalidation events, not a zero-staleness guarantee.

### 19.2. TTL is configured on the provider, not just Hibernate annotations

`@Cache(usage=READ_WRITE, region="customer.entity")` specifies cache strategy and region, not "expire this entry after 10 minutes".

Expiry policies live in JCache/Ehcache/Infinispan configurations or corresponding backend policies. Different providers use different XML/YAML/Java config formats; there is no universal Hibernate property `hibernate.cache.ttl=600` across all regions and providers.

## 20. TTI and TTL are different

*Time-to-idle (TTI)* expires an entry if it has not been accessed within a duration. TTL usually bounds lifetime from creation/update regardless of read counts.

| Criterion | TTL | TTI |
|---|---|---|
| Baseline | Entry age per policy | Idle duration without access |
| Continuously read "hot" entry | Can still expire at TTL | Can stay alive indefinitely |
| Stale risk without invalidation | Bounded by entry age | Hot stale entries can linger for a very long time |
| Best suited for | Bounding time-based staleness windows | Keeping hot entries, dropping cold ones |
| Configured by | Cache provider | Cache provider |

If data can change outside Hibernate, **TTI alone can be very dangerous** for hot keys: every read extends its lifetime, keeping stale entries alive forever.

TTL + TTI can be combined if the provider supports both and semantics are clear.

## 21. Capacity eviction differs from expiration

A cache provider can evict entries due to capacity limits:

```text
Max entries/weight reached
       |
       v
Evict entries per policy
```

This is eviction for memory management, unrelated to whether data is stale.

- LRU/LFU or similar policies pick least-used entries.
- TTL/TTI pick entries by age/idle time.
- Manual eviction picks entries via application logic.
- ORM invalidation picks entries upon persistence state changes.

An entry evicted for capacity might be 100% accurate; the next read simply reloads it.

An entry still sitting within capacity might already be stale if an external writer modified the DB without invalidation.

**Never mistake "the cache evicts automatically when full" for a mechanism ensuring data freshness.**

## 22. Cache concurrency strategies and consistency scope

Hibernate entity/collection cache strategies include:

| Strategy | Key characteristic | Considerations |
| --- | --- | --- |
| `READ_ONLY` | Fits unchanging data | Do not use for frequently updated entities |
| `NONSTRICT_READ_WRITE` | Accepts a stale window in certain situations | Use only when business tolerates eventual consistency |
| `READ_WRITE` | Stronger update/invalidation coordination for mutable data | Locking/soft-lock/coordination cost varies by provider |
| `TRANSACTIONAL` | Relies on transactional cache provider capabilities | Not supported by every provider/region |

Never pick a concurrency strategy solely from benchmark speed; start from **consistency requirements**.

For instance, a rarely changing province/city table fits `READ_ONLY`. A user profile updated daily might use `READ_WRITE` if the provider properly supports it. A counter requiring linearizable reads cannot be made safe merely by setting a 30-second TTL.

### 22.1. `READ_ONLY` and exceptional updates

Truly immutable data rarely needs eviction. Yet if a migration modifies a reference table cached as `READ_ONLY`, plan rolling invalidation/restarts/versioned cache regions. Never assume out-of-ORM DB updates automatically refresh `READ_ONLY` entries across nodes.

## 23. Avoid overly broad region clears after individual changes

An anti-pattern:

```java
public void renameCustomer(long id, String name) {
    updateDatabase(id, name);

    emf.getCache().evictAll();
}
```

When only one customer changes, `evictAll()` wipes out hit rates across all cached entities, not just `Customer#id`.

At thousands of requests per second:

```text
Each single customer update
        |
        v
Evict entire entity cache
        |
        v
Flood of subsequent cache misses
        |
        v
Database SELECT spike
        |
        v
Cache warms back up
        |
        v
Next update wipes everything again
```

This turns the cache into a permanently cold cache.

### 23.1. Widen scope by necessity, not convenience

Decision order should be:

1. Evict the exact entity ID.
2. Evict the exact collection owner key if membership changed.
3. Evict the affected natural-id/query region.
4. Evict the entity type/region if individual keys cannot be determined.
5. Evict the entire cache only for extraordinary events with a reload plan.

**You cannot assume deleting one entity ID automatically invalidates all dependent regions.** Precision relies on your dependency model and the ORM/provider mechanisms actually in place.

## 24. Designing cache regions to support narrow invalidation

A system might partition regions like:

```text
Region: customers.core
  - Customer state

Region: customers.orders
  - Collection membership

Region: orders.core
  - Order state

Region: orders.search
  - Order search query results

Region: dashboard.daily
  - Aggregate query results

Region: reference.country-codes
  - Rarely changing lookup data
```

If all query caches share the default region, invalidating one business group forces clearing an overly broad area.

Splitting into too many regions complicates configuration and observability. Group regions by:

- Data update frequency.
- Shared dependencies/invalidation policies.
- Different TTL/TTI needs.
- Throughput, size, and hot keys.
- Provider operability and metrics.

Do not treat region names as security boundaries; cache keys still need tenant/context isolation per provider/application design.

## 25. Distinguishing Spring `@CacheEvict` from Hibernate L2 eviction

Spring Framework also provides:

```java
@org.springframework.cache.annotation.CacheEvict(
    cacheNames = "customerDetails",
    key = "#customerId"
)
public void invalidateCustomerView(Long customerId) {
    // ...
}
```

This annotation targets the **Spring Cache abstraction** and its configured `CacheManager`. It is not automatically equivalent to:

```java
emf.getCache().evict(Customer.class, customerId);
```

An application can have both:

```text
Spring Cache "customerDetails"
      |
      └─ CustomerView DTO

Hibernate L2 "customer.entity"
      |
      └─ Customer#42 entity state
```

When data changes:

- Spring Cache may need evicting the DTO view.
- Hibernate L2 may need evicting the entity entry if modified outside the ORM.
- The query cache may need independent invalidation.
- HTTP/browser caches may still hold old responses.

### 25.1. `allEntries=true` in Spring is also broad eviction

```java
@CacheEvict(
    cacheNames = "customerDetails",
    allEntries = true
)
```

clears every entry in that Spring cache region, not just one customer. When an ID is known, prefer key-level eviction if business logic allows.

### 25.2. Redis does not automatically become Hibernate's L2 cache

Redis can back Spring Cache or serve as a backend for a Hibernate-compatible provider/integration. Simply having Redis in an app does not mean Hibernate uses Redis for L2.

To tell which cache is actually evicted, check the **active `CacheManager`/`RegionFactory`** and where the API call runs.

## 26. Multi-node deployments and distributed invalidation

Consider two application nodes:

```text
Node A:
  EntityManagerFactory A
  L2 cache A

Node B:
  EntityManagerFactory B
  L2 cache B

          Shared database
```

If Node A calls:

```java
emfA.getCache().evict(Customer.class, 42L);
```

this affects the cache managed by Node A's provider. If each node runs a local-only cache, Node B can keep holding stale `Customer#42`.

You may need:

- A distributed/cluster-aware cache provider with invalidation/replication.
- Pub/Sub invalidation events reaching all nodes.
- Versioned cache keys or a shared coherent cache.
- TTL as a fallback.
- Traffic routing/consistency boundaries for operations needing read-after-write.

### 26.1. Do not assume "shared cache" means zero staleness

A distributed cache can replicate/invalidate asynchronously. Node B may still read a stale entry briefly. Verify provider consistency guarantees and network failure handling.

### 26.2. Node restart differs from cluster-wide eviction

Restarting Node A clears L1 and local L2 on that node, without deleting entries in a distributed cache or on Node B. Never use "restarts fix stale data" as a long-term invalidation strategy.

## 27. Cache stampede after broad eviction

If a hot region is wiped completely:

```text
Evict 100,000 keys
      |
      v
10,000 concurrent requests
      |
      v
10,000 cache misses
      |
      v
Database suffers sudden spike
```

In practice, the same hot key gets reloaded simultaneously by many requests (*thundering herd*).

Mitigations:

- Evict by ID rather than all/region.
- Use request coalescing/single-flight where supported by provider/app.
- Pre-warm critical hot keys after planned invalidation.
- Stagger/jitter TTLs in application caches where applicable.
- Cap concurrent DB reads during recovery.
- Use circuit breakers/rate limiting carefully without losing data.
- Monitor cache miss spikes and DB CPU/latency.

### 27.1. Do not pre-warm before DB commit

Preloading caches before the write transaction commits risks populating stale data right back in. Pre-warming must honor proper consistency boundaries.

## 28. Overly short TTLs can also render a cache useless

Suppose a region holds entries accessed a few minutes apart, yet TTL is only 2 seconds. Hit rates drop near 0 even though caching is technically active.

Conversely, a 24-hour TTL keeps stale data alive far too long without event invalidation.

When selecting expiry policies, measure:

- Data mutation rate.
- Read frequency and locality.
- Per-region hit/miss rates.
- Share of entries evicted by expiry vs. capacity.
- Business staleness tolerance.
- DB query cost and p95/p99 latency.
- Cost of invalidation events.
- Recovery behavior after failover/cold start.

**TTL is a per-data, per-business policy—not a magic "optimal Hibernate number" applied uniformly to every region.**

## 29. Jakarta Persistence cache retrieve/store modes

JPA defines cache hints for the shared cache:

```java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;

Map<String, Object> properties = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

Customer customer = em.find(
    Customer.class,
    42L,
    properties
);
```

Intent:

- `CacheRetrieveMode.USE`: allow reading from the shared cache.
- `CacheRetrieveMode.BYPASS`: skip reading state from the shared cache for this operation.
- `CacheStoreMode.USE`: store to cache per normal policy.
- `CacheStoreMode.BYPASS`: avoid writing to the shared cache.
- `CacheStoreMode.REFRESH`: force refreshing the shared cache from the DB per JPA/provider semantics when applicable.

### 29.1. Hints do not replace refreshing L1

If `Customer#42` **is already managed** in the same EntityManager, `find()` can return the L1 object even with cache-retrieve bypass. To reload that exact entity from the DB, call:

```java
em.refresh(customer);
```

or load inside a fresh context.

### 29.2. Hints affect the shared cache, not necessarily all query caches

Retrieve/store hints govern shared entity cache interactions, while Hibernate's query result cache is a separate mechanism. To disable query caching on a query:

```java
session.createQuery(hql, Customer.class)
    .setCacheable(false)
    .getResultList();
```

Never pass one generic hint and assume every cache layer is bypassed across all APIs/providers.

## 30. `refresh()` may be needed when L1 is stale

Suppose `Customer#42` was loaded before another service updated it:

```java
Customer customer = em.find(Customer.class, 42L);
```

An external update committed:

```sql
UPDATE customers
SET display_name = 'New Name'
WHERE id = 42;
```

Then:

```java
emf.getCache().evict(Customer.class, 42L);
```

This affects only L2, so the managed `customer` can still carry the old `displayName`.

To update its state:

```java
em.refresh(customer);
```

Do not call `clear()` when the context holds unflushed edits on other entities, as it detaches everything.

### 30.1. `refresh()` can discard unflushed edits

If the application just ran:

```java
customer.rename("Temporary Name");
```

without flushing, `em.refresh(customer)` can overwrite the in-memory value with database data. Before refreshing, decide clearly whether to **discard local changes or persist them**.

### 30.2. Read-after-write across transactions

Even after L2 is evicted, an active transaction holding an older snapshot under isolation levels like repeatable read can keep seeing stale state. Cache invalidation **does not override transaction isolation**.

To ensure seeing fresh commits, close the current transaction/open a new one or adopt a matching consistency mechanism.

## 31. Eviction after bulk imports or migrations

A SQL migration updates 50,000 Customers outside Hibernate:

```sql
UPDATE customers
SET status = 'VERIFIED'
WHERE imported_batch_id = 778;
```

Two strategies:

**A. Affected IDs are known**

- Reliably query/capture the list of modified IDs.
- Evict those entity keys.
- Evict dependent collection/query regions if necessary.
- Broadcast events to all nodes if L2 is local.

**B. IDs are unknown or almost the entire region changed**

- Evict the whole `Customer` entity region.
- Invalidate only affected query-result regions.
- Prepare for miss spikes / pre-warm hot keys.
- Coordinate distributed cache nodes.
- Monitor the DB post-migration.

Never automatically call `evictAll()` across the entire system when only `Customer` changed.

### 31.1. Evict after commit, not after every row during import

If an import updates 50,000 rows, evicting after every UPDATE before commit wastes resources and creates races. It is better to collect changed keys per chunk/transaction and invalidate after successful commit per your event/consistency strategy.

For data directly managed by Hibernate, prefer ORM cache consistency mechanisms over duplicating invalidation manually.

## 32. Diagnosing stale caches layer by layer

When users report "DB updated yet API still returns old data", do not immediately nuke every cache.

Walk through these questions:

1. **Did the DB change actually commit?** Check the transaction.
2. **Did the read use a new EntityManager or a long-lived context?** If the same context, L1 may hold old state.
3. **Does the entity have an L2 region?** Check `@Cache`, provider, and config.
4. **Is query caching used?** Does the query set `setCacheable(true)`/region?
5. **Is collection caching used?** Membership may be stale.
6. **Are there Spring/Redis/HTTP caches?** Those layers need separate invalidation.
7. **Is the write path ORM or JDBC/external service?** External writes do not automatically notify Hibernate.
8. **Which node served the response?** Are local caches synchronized?
9. **Is a transaction isolation snapshot active?** An older transaction may not see new commits.
10. **Where are TTL/TTI configured?** Are provider policies working as expected?

### 32.1. Hypothesis-driven testing

If suspecting L1:

```java
Customer fromCurrent = em.find(Customer.class, id);
```

Compare against a fresh `EntityManager` after external commit and targeted L2 eviction. If the fresh context has right data while the old one is wrong, L1/transaction visibility is the culprit.

If suspecting query cache: run the same HQL with `.setCacheable(false)` in a fresh context. If results differ from the cached query, inspect query cache invalidation/update timestamps and external writes.

This is a diagnostic technique, not a recommendation to "bypass caches" permanently in production.

## 33. Hibernate Statistics: measuring hits, misses, puts, and eviction impact

Enable statistics (in appropriate environments):

```properties
hibernate.generate_statistics=true
```

Read counters:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf = emf.unwrap(SessionFactory.class);
Statistics stats = sf.getStatistics();

long l2Hits = stats.getSecondLevelCacheHitCount();
long l2Misses = stats.getSecondLevelCacheMissCount();
long l2Puts = stats.getSecondLevelCachePutCount();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();

System.out.println(
    "L2 hits=" + l2Hits +
    ", misses=" + l2Misses +
    ", puts=" + l2Puts
);
```

Metrics to track:

- L2 hits/misses/puts by region and workload.
- Query cache hits/misses/puts.
- Cache evictions/expirations reported by the provider.
- SQL SELECT counts before and after invalidation.
- Database CPU/latency during broad evictions.
- Cache memory/entry counts and capacity evictions.
- Stale-read incidents or lag from DB commit to invalidation event.
- Retries/out-of-order events in distributed systems.

### 33.1. Statistics are not an absolute measure of every cache layer

Hibernate Statistics reveal nothing about Spring Cache/Redis/HTTP cache hit rates, and can be noisy when multiple transactions/tests share a `SessionFactory`.

You cannot rule out stale data from hit rate alone. A region with a great hit rate yet broken invalidation can constantly serve outdated data.

### 33.2. Avoid tests relying on exact GC/TTL timings

TTLs may be enforced lazily or asynchronously. Tests should control the clock where the provider permits, or configure test expiry policies and verify behavior reliably instead of sleeping a few milliseconds and asserting strict timing.

## 34. Integration test: evicting one L2 entity

Tests require a real L2 provider and entity cache setup.

```java
import static org.junit.jupiter.api.Assertions.*;

@Test
void evictOneEntityDoesNotRequireEvictAll() {
    EntityManagerFactory emf = ...;
    Long id = 42L;

    try (EntityManager first = emf.createEntityManager()) {
        Customer customer = first.find(Customer.class, id);
        assertNotNull(customer);
    }

    jakarta.persistence.Cache cache = emf.getCache();

    // Entry may have been put into L2 depending on strategy/provider.
    cache.evict(Customer.class, id);

    assertFalse(cache.contains(Customer.class, id));

    try (EntityManager second = emf.createEntityManager()) {
        Customer loaded = second.find(Customer.class, id);
        assertNotNull(loaded);
    }
}
```

This is an illustrative test body: it requires JUnit fixtures, a seeded row, and a real cache provider. On Jakarta Persistence versions where `EntityManager` does not implement `AutoCloseable`, use `try/finally { em.close(); }`.

### 34.1. Tests must open a new EntityManager

Calling `find()` twice in the same `EntityManager` lets L1 keep the test from ever exercising L2. This is a very common testing bug.

### 34.2. Testing presence is not testing SQL

`cache.contains(...)` inspects whether the provider reports an entry present. To confirm a post-eviction read actually hits the DB, use SQL/`StatementInspector` metrics or Hibernate Statistics in an isolated test environment.

## 35. Integration test: evicting L2 does not refresh L1

A test demonstrating the difference:

```java
EntityManager em1 = emf.createEntityManager();

try {
    Customer managed = em1.find(Customer.class, 42L);
    String before = managed.getDisplayName();

    // Assume another external JDBC connection ran UPDATE and COMMIT.
    externalJdbcUpdateAndCommit(42L, "Updated externally");

    emf.getCache().evict(Customer.class, 42L);

    // Managed object in em1 may still hold stale state.
    String stillInMemory = managed.getDisplayName();

    em1.refresh(managed);

    assertEquals("Updated externally", managed.getDisplayName());
} finally {
    em1.close();
}
```

`externalJdbcUpdateAndCommit` is a test helper implemented over a separate connection/transaction, not a built-in API.

This test must account for transaction isolation: if `em1` sits in an older snapshot transaction, `refresh` might not see the new update. For deterministic tests, pick an isolation/transaction boundary that allows reading new commits, or open a new context/transaction.

## 36. Integration test: collection cache and query cache

Seed `Customer#42` and `PurchaseOrders`.

Flow for collection membership:

1. EntityManager A loads and initializes `customer.getOrders()`.
2. Close EntityManager A so data enters the collection cache.
3. External JDBC INSERTs a new order for `Customer#42`, then commits.
4. Evict the collection owner key via Hibernate Cache.
5. Open fresh EntityManager B and load the collection.
6. Assert membership includes the new order.

```java
sf.getCache().evictCollectionData(
    "com.example.domain.Customer.orders",
    42L
);
```

If child entities also hold stale cached state, evict those entity entries too. Do not expect collection eviction to refresh child fields.

Flow for query cache:

1. Enable query cache and execute `.setCacheable(true).setCacheRegion("orders.search")`.
2. Run the query twice across appropriate contexts to confirm cache behavior.
3. Modify the DB via an external writer.
4. Evict **just the `orders.search` query region**.
5. Re-run the query in a fresh context, asserting accurate results.

Do not run tests sharing the same provider regions in parallel, as cache statistics and invalidations will interfere.

## 37. Multi-tenancy and key isolation scenarios

When multiple tenants can share `Customer#42` across two distinct tenants:

```text
Tenant A / Customer#42
Tenant B / Customer#42
```

Proper cache keys must isolate tenants per the multi-tenancy provider mechanism. Never build custom shared cache keys using just `customerId` if cross-tenant leakage is possible.

When handling an external invalidation event:

```text
CustomerUpdated(tenantId=A, id=42)
```

know which tenant-aware eviction APIs your provider offers and how its cache keys are structured. Never assume the `(Customer.class, 42L)` overload targets only Tenant A across all multi-tenancy setups.

If the provider lacks a tenant-aware targeted eviction API, build an adapter or appropriate invalidation event. Never evict the entire cluster just because tenant metadata is missing without assessing the blast radius.

### 37.1. Cache invalidation is also a security concern

Access permissions, per-tenant pricing configs, and session revocations carry stricter consistency needs than catalog lookups. Where stale caches could leak data or permit unauthorized actions, pick stronger strategies than TTL alone: verify authoritative data at security checkpoints or use invalidation/consistency mechanisms with clear guarantees.

## 38. Common errors

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Called `evict(Customer.class, id)` yet still see old value | Entity managed in L1 or stale transaction snapshot | `refresh`, fresh context/transaction with right isolation |
| Called `em.clear()` yet reads still return old state | L2 entry not invalidated | Evict exact L2 key or fix write path |
| Evicted entity yet collection still lacks new child | Separate collection membership cache | Evict collection role + owner ID |
| Aggregate query still returns old result | Query result cache un-invalidated or external write | Evict query region, check update timestamps/query spaces |
| `Cache.evictAll()` triggers DB spike | Cache cleared too broadly | Invalidate narrower IDs/regions, pre-warm where needed |
| TTL set in `@Cache` has no effect | Hibernate annotation does not configure provider expiry | Configure expiry on cache provider |
| Hot entry never expires | Using TTI without a hard TTL | Add TTL or event invalidation |
| Cache expired yet heap does not shrink immediately | Lazy/background expiration cleanup | Inspect provider eviction/storage metrics |
| Query cache hit yet SELECTs still run | Resolving entity IDs lacks L2 state | Review entity caching and fetch plans |
| ORM updates stay stale after native bulk SQL | L1 out of sync or cache spaces untracked | Clear/refresh, synchronized spaces, test APIs |
| Node A evicted, Node B still stale | Local cache and un-distributed invalidation | Cluster-aware provider/pubsub events |
| Natural-id lookup returns old ID | Natural-id region stale | Invalidate matching natural-id mapping |
| Out-of-ORM SQL updates cause no cache miss | Hibernate misses external writes | Outbox/CDC/eviction events/TTL |
| Evicted before commit, then stale state cached again | Race between DB visibility and cache reads | After-commit coordination / transactional strategy |
| Spring `@CacheEvict` does not clear L2 | Two separate cache abstractions | Clear Spring cache and/or Hibernate L2 explicitly |
| Low L2 hit rate despite cache enabled | TTL too short, undersized capacity, unsuited entities | Inspect region config, hits/misses, workload |
| `evictAll()` fails to clear HTTP cache | Cache sits outside Hibernate | Invalidate each system cache layer |
| Cache test passes despite broken L2 | Test reused a single EntityManager | Use separate contexts and SQL/Statistics metrics |
| Multi-tenant cross-reads | Custom cache key omits tenant | Ensure key isolation and permission checks |

## 39. Anti-patterns to avoid

**"Just wipe the entire cache on every save to be safe."** No. ORM updates coordinate caches on their own; overly broad eviction kills hit rates and can cause races.

**"Evicting one ID automatically refreshes every related query."** Not guaranteed. Entity L2, collection membership, and query results are separate cache targets.

**"`clear()` is the same as `evictAll()`."** No. `clear` applies to one EntityManager's L1; `evictAll` applies to the shared entity cache.

**"`Session.evict()` clears the distributed cache."** No. It merely detaches an entity from the Session.

**"Short TTL means data is always accurate."** No. A stale window and transaction isolation edge cases still exist.

**"TTI works for every hot key."** No. Hot entries can stay alive indefinitely while stale unless backed by a hard TTL or invalidation.

**"`Cache.contains()` proves database and cache match."** No. It only checks provider entry presence per API.

**"A cache miss after eviction always reads the latest version."** Not if an old transaction snapshot, DB replica lag, uncommitted external write, or stale L1 object is involved.

**"Cluster nodes always sync caches automatically."** No. Depends on provider topology and invalidation protocol.

**"Spring `@CacheEvict` clears Hibernate L2."** No. The two cache managers can be completely independent.

**"Clearing the cache frequently fixes data bugs."** It masks bugs in change events, transaction ordering, security filters, and cache key design. Find the root cause.

## 40. Decision process: evict, refresh, or let expire?

**Step 1 — Locate the stale data.** L1 entity, L2 entity, collection region, natural-id region, query cache, Spring/Redis, or HTTP cache?

**Step 2 — Check the writer.** Hibernate managed update, bulk HQL, native SQL, out-of-ORM JDBC, another service, or migration?

**Step 3 — Check commit and isolation.** Has DB state committed? Is the reader holding an older transaction snapshot?

**Step 4 — Determine consistency requirements.** Can data tolerate seconds/minutes of staleness or does it demand read-after-write?

**Step 5 — Pick the narrowest scope.** Entity ID first; collection owner key; affected natural-id/query region; entity type/region; entire cache only when essential.

**Step 6 — Pick invalidation timing.** Avoid pre-commit eviction if stale repopulation is possible. With async events, accept/minimize the stale window.

**Step 7 — Decide whether L1 needs refresh.** Evicting L2 does not update existing managed objects. When fresh state is needed immediately, use `refresh` or a fresh context/transaction.

**Step 8 — Choose TTL/TTI.** Tailor per region, churn rate, and data sensitivity. Never set short hard TTLs on timestamps metadata meant to outlive query results.

**Step 9 — Review cluster topology.** Local vs. distributed regions, whether invalidation events reach all nodes, and whether tenant keys are right.

**Step 10 — Measure impact.** Hits/misses, SQL SELECT counts, DB CPU, p95 latency, stampedes, and stale-read incidents.

**Step 11 — Test edge cases.** External updates, relationship changes, scalar query caches, node A/B, missed events, rollbacks, concurrency.

**Step 12 — Monitor post-deploy.** Broad invalidation needs logging, rate limiting, metric alerts, and DB load mitigation plans.

## 41. Scenario exercises

### Exercise 1 — L1 and L2

An EntityManager already loaded `Customer#42`. You call:

```java
emf.getCache().evict(Customer.class, 42L);
```

Will `em.find(Customer.class, 42L)` in **the same EntityManager** definitely hit the DB again?

**Answer:** No. The entity is already managed in L1 and can be returned from the identity map. Use `refresh` or a fresh context/transaction when fresh DB reads are needed.

### Exercise 2 — One customer changes

Only `Customer#42` changes `displayName`. Should you call:

```java
cache.evict(Customer.class, 42L);
```

or:

```java
cache.evictAll();
```

**Answer:** Key-level eviction by ID when the provider and write path need manual invalidation. Evicting everything is overly broad.

### Exercise 3 — `clear()` before flush

You edit a managed `Customer` without flushing, then call `em.clear()`. What can happen?

**Answer:** Unsynchronized edits can be discarded when the entity detaches. To save changes before freeing L1, call `flush` before `clear`.

### Exercise 4 — Adding an order outside the ORM

An external writer inserts an `Order` for `Customer#42`. Is evicting `PurchaseOrder#newId` enough to update `Customer.orders` cached membership?

**Answer:** Not guaranteed. The collection cache entry by owner ID may need separate eviction, alongside checking dependent query caches.

### Exercise 5 — Query cache

The `orders.search` query cache region goes stale after an external update. Must you call `evictQueryRegions()` for all regions?

**Answer:** If the specific region is known, prefer `evictQueryRegion("orders.search")`. Reserve broad eviction for when it's genuinely necessary.

### Exercise 6 — 10-minute TTL

DB data changes after one minute with no invalidation event. Nine minutes of TTL remain. How long can the cache stay stale?

**Answer:** Potentially until the entry reaches TTL expiration or is evicted by another policy, depending on provider behavior. TTL does not ensure immediate visibility of updates.

### Exercise 7 — TTI

An entry is read every 10 seconds with a 1-minute TTI. Can it live forever despite out-of-ORM DB edits?

**Answer:** Yes, if TTI resets on every access and there is no hard TTL or invalidation.

### Exercise 8 — Spring Cache

Does Spring `@CacheEvict(cacheNames="customerDetails")` automatically clear Hibernate L2 `customer.entity`?

**Answer:** No. Spring Cache abstraction and Hibernate L2 are separate layers unless explicitly bridged/integrated.

### Exercise 9 — Two-node

Node A evicts local L2 `Customer#42`; Node B keeps returning old state. Why?

**Answer:** Local-only caching without distributed invalidation; you need a cluster-aware provider or event fanout to all nodes.

### Exercise 10 — Pre-commit eviction

A transaction updates `Customer` and evicts L2 before commit; a concurrent reader misses cache, reads old state, and re-caches it. What bug is this?

**Answer:** A race between transaction visibility and cache repopulation. Coordinate invalidation with commit/consistency protocols.

### Exercise 11 — Natural ID

`email` is a separately cached natural ID. External SQL updates `email`. Is evicting only the entity L2 ID sufficient?

**Answer:** Never assume so. Natural-id mappings can also go stale; invalidate appropriately and reconsider caching mutable natural IDs.

### Exercise 12 — Query cache timestamps

Why avoid setting a 2-second TTL on the update timestamps cache when query results live for 30 minutes?

**Answer:** Invalidation metadata risks expiring before query results, leaving the provider unable to detect modified data; follow Hibernate guide/version expiry policies.

### Exercise 13 — Bulk HQL

You run a bulk HQL update, yet managed `Customer#42` stays stale. Why?

**Answer:** Bulk DML bypasses dirty checking on already-managed objects; L1 needs `refresh`/`clear`/a fresh context depending on the use case.

### Exercise 14 — Capacity eviction

A region evicts an entry because memory is full. Does that prove the entry was stale?

**Answer:** No. The entry may be completely up-to-date and evicted solely due to capacity policies.

### Exercise 15 — Stale dashboard

A dashboard cache holds an aggregate `count(*)`, and `Customer#42` was just invalidated. Does the dashboard automatically update?

**Answer:** Not guaranteed. Cached scalar query results need query-space/region invalidation or out-of-ORM refresh logic.

### Exercise 16 — Class-level eviction

A migration updates 99% of `Customer` entries without a list of IDs. Is region-wide eviction reasonable?

**Answer:** It can be a sensible fallback for consistency, provided you prepare for reloads, monitor DB spikes, and handle distributed caches/query dependencies.

### Exercise 17 — Security cache

A user's access is revoked, yet a DTO in an application cache has a 24-hour TTL remaining. Should you just wait for TTL?

**Answer:** No, if business policy demands prompt revocation. Perform authoritative permission checks or strong invalidation instead of relying on long TTLs.

### Exercise 18 — Measuring true impact

After `evictAll()`, SQL SELECT rates surge. What should you measure to decide eviction scope?

**Answer:** Per-region hits/misses, DB statements/latency, affected ID counts, query cache dependencies, and cache stampedes. Favor targeted invalidation wherever feasible.

## 42. Official references

- [Hibernate ORM User Guide — Caching](https://docs.hibernate.org/stable/orm/userguide/html_single/#caching): L2 cache, cache concurrency strategies, collection/query caching, and invalidation.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/stable/orm/userguide/html_single/#pc): L1 cache, managed/detached entities, `clear`, `detach`, `refresh`.
- [Hibernate ORM Javadoc — `Cache`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/Cache.html): entity, collection, natural-id, and query region eviction.
- [Hibernate ORM Javadoc — `Session`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/Session.html): L1 `evict`, `clear`, `refresh`.
- [Hibernate ORM User Guide — Query Cache](https://docs.hibernate.org/stable/orm/userguide/html_single/#caching-query): query results, update timestamps, and query cache management.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): shared cache, entity lifecycle, cache interaction modes.
- [Jakarta Persistence 3.2 — `Cache`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Cache.html): `contains`, `evict(Class, key)`, `evict(Class)`, `evictAll()`.
- [Jakarta Persistence 3.2 — `EntityManager`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html): `clear`, `detach`, `refresh`, `find`.
- [Jakarta Persistence 3.2 — `CacheRetrieveMode`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/CacheRetrieveMode.html): USE/BYPASS.
- [Jakarta Persistence 3.2 — `CacheStoreMode`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/CacheStoreMode.html): USE/BYPASS/REFRESH.
- [Spring Framework Reference — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html): Spring `@CacheEvict` and application caches.
- [JCache JSR-107 Specification](https://jcp.org/en/jsr/detail?id=107): cache expiry policy abstraction and semantics.
- [Ehcache Documentation](https://www.ehcache.org/documentation/3.10/expiry.html): TTL/TTI configuration per cache provider; verify your exact version.

**Version scope:** `EntityManagerFactory.getCache()` APIs belong to Jakarta Persistence. Hibernate `Cache.evictEntityData`, `evictCollectionData`, `evictNaturalIdData`, `evictQueryRegion`, and RegionFactory/JCache integration are Hibernate-specific. TTL/TTI, capacity eviction, and cluster semantics depend on the cache provider. Verify your exact Hibernate/JCache/Ehcache/Infinispan versions before selecting configuration.

## Conclusion

Proper eviction is not **"clear as much as possible to be safe"**, but **"invalidate the right cache layer, the right keys, at the right time, along with the right dependencies"**. `EntityManager.clear()` and `detach()` affect L1; `EntityManagerFactory.getCache().evict(Entity.class, id)` clears an entity entry in shared L2; Hibernate adds APIs for collection, natural-id, and query-result regions. Managed objects in L1 do not change automatically just because L2 was evicted, and Spring/Redis/HTTP caches must be handled separately.

TTL/TTI help bound lifetimes and manage capacity, yet cannot replace consistency when data is written outside Hibernate. Exercise special care with query-cache update timestamps, pre/post-commit races, external writes, and multi-node synchronization.

Start with **evicting by ID/collection owner key**, widen to exact regions only when needed, and reserve `evictAll()` for events that genuinely demand it alongside a hit-rate recovery plan. Finally, measure SQL, cache hits/misses, stale-read incidents, and DB latency; test across isolated EntityManagers/transactions/nodes to prove data truly refreshes, rather than merely checking that an eviction call threw no exception.
