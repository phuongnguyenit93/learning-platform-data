# Changes via JDBC, Other Applications, or Native SQL and Stale Data Risks

## 1. Why can Hibernate return an old value even after the database updated?

Suppose a product pricing application uses Hibernate ORM. At 09:00, a request loads `Product#42` with a price of 100. At 09:01, an ETL job using direct JDBC changes the price to 120. The next request still receives 100 even though the ETL's SQL statement committed successfully.

This does not mean the database "failed to save". Hibernate may be serving data from the **persistence context (first-level cache)**, **second-level cache**, or **query cache**, while those cache layers remain unaware of a modification that occurred outside Hibernate's entity lifecycle.

~~~text
Application A / Hibernate               Application B / JDBC
--------------------------------        ----------------------------
Session A / persistence context         UPDATE products
  Product#42.price = 100                 SET price = 120
               |                         WHERE id = 42;
          L2 cache                       COMMIT;
  Product#42.price = 100                         |
               |                                 |
               +--------------?------------------+
                              |
                     No mandatory notification /
                     invalidation
                              |
                              v
                   Database price = 120
                   Cached Java price = 100
~~~

This risk arises whenever data is modified via:

- `JdbcTemplate`, JDBC `PreparedStatement`, jOOQ, MyBatis, or another JDBC connection.
- `EntityManager.createNativeQuery("update ...")` or Hibernate `Session` native mutations.
- JPQL/HQL **bulk UPDATE/DELETE**, which bypass dirty checking on individual managed entities.
- Stored procedures, triggers, foreign-key cascades, or database jobs.
- Another microservice, batch ETL, admin script, or external app sharing the database.
- Another Hibernate `SessionFactory` whose cache/provider lacks proper invalidation coordination.

This lesson in the **Caching** chapter explains why stale data appears, how to distinguish the three cache layers, what Hibernate synchronizes automatically versus what **the application must manage itself**, and solutions matched to business consistency needs.

**Key principle:** Hibernate cannot automatically detect every SQL statement executed by an external connection, service, or program. `flush`, `refresh`, `clear`, **eviction**, and **cache invalidation** serve different purposes; no single command fixes every kind of stale data.

## 2. Three data storage layers to separate

### 2.1. First-level cache (L1) / persistence context

Each `EntityManager` or Hibernate `Session` manages a consistent set of entities by **identity** within the context scope. For a given entity class and identifier, there is normally only one managed instance:

~~~java
Product first = entityManager.find(Product.class, 42L);
Product second = entityManager.find(Product.class, 42L);

System.out.println(first == second); // true within the same context
~~~

L1 is bound to the context, not an application-wide shared cache. It underpins entity identity, dirty checking, lazy loading, and transactional write-behind.

When another SQL statement directly updates `products.id = 42`, a `Product` already loaded in L1 can still hold `price = 100`. Even if a native SQL query returns price 120, getters on the managed entity may still return 100.

**L1 always exists in the standard EntityManager/Session model.** It is not disabled by `hibernate.cache.use_second_level_cache=false`.

### 2.2. Second-level cache (L2) / cross-Session cache

The L2 cache is optional, typically configured via a Hibernate cache region factory and a compatible cache provider (e.g., JCache + provider). It stores entity/collection state by cache region so other Sessions can reuse it instead of querying the DB.

~~~text
Session 1  ----\
Session 2  -----+--> SessionFactory / L2 cache --> Database
Session 3  ----/
~~~

For example:

1. Session 1 loads `Product#42` from DB: `price=100`.
2. L2 is configured to cache entity state.
3. Session 1 closes.
4. External JDBC changes DB to 120 and commits.
5. A new Session 2 calls `find(Product.class, 42L)`.
6. If L2 still holds entry 100 without invalidation, Session 2 can read the stale price.

Therefore, **opening a new Session only clears stale L1**; it does not protect against stale L2.

### 2.3. Query cache

The query cache is a separate, optional feature. It stores result metadata for queries marked cacheable—such as lists of identifiers or scalar result values—along with information to verify validity against query spaces/timestamps.

~~~text
HQL: select p from Product p where p.active = true
       |          + parameters + pagination + query key factors
       v
 Query-result cache
       |
       +--> May contain IDs [42, 43, 44]
       |
       +--> L2/entity cache may provide each Product's state
       |
       v
 Database when cache misses / entry is invalid
~~~

The query cache **is not the same as** the L2 entity cache. At least two failure modes exist:

- The query-result cache holds an outdated ID list, omitting a newly eligible Product or keeping a Product that no longer matches.
- The query-result cache is still valid, yet the L2 entity cache holds stale field values, yielding entities with outdated state.

For scalar/DTO queries, data returned from the cache can be directly stale, not merely stale at the entity-loading step.

### 2.4. Layer scope and behavior comparison

| Layer | Scope | Default / how enabled | Stale data from external writes? |
|---|---|---|---|
| Persistence context (L1) | One EntityManager/Session | Integral to entity management | Yes, if the instance was already loaded |
| Entity/collection L2 | Typically per SessionFactory/cache regions | Depends on provider and mapping config | Yes, if external write does not invalidate |
| Query cache | Per SessionFactory/query-result regions | Enabled separately and opted in per query | Yes, if query results/timestamps are not invalidated |
| Redis/API/CDN/application caches | Depends on application | Outside default JPA/Hibernate contracts | Yes, requires dedicated invalidation |
| Database buffer cache | Database engine | Managed by DB | Different nature: not a Java entity cache |

Do not confuse the database buffer cache with Hibernate caches; the SQL engine maintains transactional correctness for its buffer pages, whereas Java caches require an explicit coordination protocol with write sources.

## 3. Illustrative entity and setup

Suppose the table:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(18, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL
);
~~~

Sample entity using Jakarta Persistence and Hibernate-specific cache annotations:

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @Version
    private long version;

    protected Product() {}

    public Long getId() { return id; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }
    public long getVersion() { return version; }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        price = nextPrice;
    }
}
~~~

`@Cacheable` and `@Cache(READ_WRITE)` **do not enable the entire cache infrastructure by themselves**. The project still needs a compatible cache provider/region factory, Hibernate configuration, cache regions, and synchronization strategy. This is a mapping example for analyzing behavior, not a complete compilable project.

### 3.1. Enabling caching with proper configuration

Illustrative configuration:

~~~properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.use_query_cache=true
hibernate.generate_statistics=true
~~~

In Spring Boot, Hibernate properties can be passed via:

~~~properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.use_query_cache=true
spring.jpa.properties.hibernate.generate_statistics=true
~~~

For L2 to work, you must also configure a real **region factory/provider**; these three lines alone are insufficient in most environments. Different cache providers have distinct limits regarding clustering, TTL, serialization, eviction, and transactional consistency.

**Do not enable the query cache blindly for every query.** Query caching works well in workloads with repeated reads using stable predicates and rare writes; queries over frequently modified conditions suffer constant invalidation, turning caching into pure overhead.

### 3.2. `READ_ONLY`, `NONSTRICT_READ_WRITE`, `READ_WRITE` do not track external SQL

Cache concurrency strategies govern how Hibernate coordinates the cache with **changes Hibernate knows about and manages**; they cannot automatically detect external JDBC updates.

| Strategy | Directional meaning | Risk with external writers |
|---|---|---|
| `READ_ONLY` | For data never updated through the ORM | External updates violate the immutable assumption; cache can stay stale for a long time |
| `NONSTRICT_READ_WRITE` | Accepts a stale-read window in some cases | External writes still require separate invalidation |
| `READ_WRITE` | Coordinates cache with Hibernate writes per provider strategy | Does not automatically detect JDBC/external apps |
| `TRANSACTIONAL` | Depends on provider and transaction coordination | Does not handle writers outside the coordinated mechanism |

Never pick `READ_WRITE` and conclude all write sources stay synced in real time. The strategy is only one piece of the consistency model.

## 4. Scenario 1: native SQL makes L1 stale inside the same transaction

### 4.1. Direct update example

Suppose the initial DB price is 100:

~~~java
@Transactional
public BigDecimal updateAndRead(Long id) {
    Product product = entityManager.find(Product.class, id);

    entityManager.createNativeQuery(
        """
        UPDATE products
           SET price = :newPrice,
               version = version + 1
         WHERE id = :id
        """
    )
    .setParameter("newPrice", new BigDecimal("120.00"))
    .setParameter("id", id)
    .executeUpdate();

    return product.getPrice(); // May still return 100!
}
~~~

Because the native UPDATE bypasses `product.changePrice()` and dirty checking of the managed `Product`, the instance in L1 can still retain `100`. `@Version` does not magically notify the Java object that SQL incremented the version.

Even calling:

~~~java
Product second = entityManager.find(Product.class, id);
~~~

within **the same EntityManager** can return the exact same stale `product` object without querying the DB again.

### 4.2. Minimal fix: refresh an existing entity

~~~java
Product product = entityManager.find(Product.class, id);

int updated = entityManager.createNativeQuery(
    """
    UPDATE products
       SET price = :price,
           version = version + 1
     WHERE id = :id
    """
)
.setParameter("price", new BigDecimal("120.00"))
.setParameter("id", id)
.executeUpdate();

if (updated != 1) {
    throw new IllegalStateException("Product not found");
}

entityManager.refresh(product);

BigDecimal freshPrice = product.getPrice();
~~~

`refresh(product)` requires the object to remain managed and the row to exist/be visible under current transaction isolation; it reloads state from the database into the managed object.

Notes:
- Unflushed local changes on the refreshed entity can be **overwritten**.
- `refresh` cannot make changes from another transaction visible if isolation/snapshot rules forbid it.
- Refreshing one `Product` does not update other managed objects, collections, DTOs, or caches in other systems.
- If native SQL deleted the row, `refresh` can throw an exception.

### 4.3. When many rows are modified: `clear` / context boundaries

~~~java
entityManager.flush(); // Only when there are pending changes to preserve.

entityManager.createNativeQuery(
    "UPDATE products SET active = false WHERE price > :threshold"
)
.setParameter("threshold", new BigDecimal("1000.00"))
.executeUpdate();

entityManager.clear(); // Detaches all managed entities.

List<Product> reloaded = entityManager.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();
~~~

`clear()` addresses **L1**; it does not force L2/query caches to invalidate across all environments. Check whether native queries executed via Hibernate carry appropriate dependency metadata and what invalidations the cache provider receives.

### 4.4. Why can `clear()` be dangerous?

~~~java
Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("105.00")); // Pending change.

entityManager.clear(); // Can discard unflushed pending changes.
~~~

`clear` detaches managed entities; dirty checking stops tracking them. If local changes must be saved, call `flush()` before `clear()` when consistent with business ordering. Never drop `clear()` into every repository method just to "ensure a clean cache"; it can break larger transactions sharing the persistence context.

### 4.5. Scalar queries do not update entities automatically

~~~java
Product product = entityManager.find(Product.class, id);

Number value = (Number) entityManager.createNativeQuery(
    "SELECT price FROM products WHERE id = :id"
).setParameter("id", id)
 .getSingleResult();
~~~

For a DECIMAL column, the JDBC result may be `BigDecimal`; use an appropriate mapping type instead of assuming `Number` across all providers/drivers. The SQL query can read fresh data while `product.getPrice()` still holds stale Java state. The two reads hit different layers and need not match until refreshed.

## 5. Scenario 2: JDBC or another app updates the DB while L2 remains stale

### 5.1. A new Session does not guarantee seeing the new value

Suppose `Product#42`'s L2 cache holds price 100:

~~~java
// Session A
Product p = entityManagerA.find(Product.class, 42L);
// p.price = 100

entityManagerA.close();
~~~

An independent admin application executes:

~~~sql
UPDATE products
SET price = 120.00, version = version + 1
WHERE id = 42;

COMMIT;
~~~

Afterward:

~~~java
// New Session B, same SessionFactory / cache region.
Product freshSessionProduct =
    entityManagerB.find(Product.class, 42L);
~~~

Session B has a **fresh L1**, yet if the L2 cache retains the old entry without notification/invalidation, the read price can still be 100.

This is why **`entityManager.clear()` is insufficient to fix all stale data**. Clearing only resets the current EntityManager's identity map; it has no power to purge stale entries in a cache provider or another process.

### 5.2. Why doesn't Hibernate automatically know about external UPDATEs?

Hibernate tracks DML it manages directly because it knows entity mappings, table spaces, cache regions, and transaction lifecycles. An independent JDBC connection talks only to the database.

~~~text
ETL Application                       Hibernate ORM
-------------                         -------------
UPDATE products
COMMIT  ------------------------->    Database
                                           ^
                                           |
                                   L2 cache not notified
                                           |
                                     Cache hit -> 100
~~~

Databases do not by default emit an event to Hibernate saying "Product#42 changed" with entity type, ID, query-space, and commit time. Receiving notifications requires an **application-designed architecture**, such as events, CDC, outbox, or centralized invalidation.

### 5.3. Evicting an L2 entity via Jakarta Persistence

JPA offers the `Cache` API:

~~~java
import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;

Cache cache = entityManagerFactory.getCache();

// After confirming Product#42 changed in the database:
cache.evict(Product.class, 42L);
~~~

This requests removing that entry from the **shared cache** per provider capability. If external SQL updated multiple Product IDs:

~~~java
for (Long productId : changedIds) {
    cache.evict(Product.class, productId);
}
~~~

Or when exact IDs cannot be determined:

~~~java
cache.evict(Product.class); // Evicts the entire Product entity cache region.
~~~

If a very broad operation is needed:

~~~java
cache.evictAll(); // Evicts entity cache entries for all entity classes.
~~~

Scope, implementation, and cost depend on the JPA provider and cache provider. Evicting many entries can trigger cache misses and sudden DB load spikes.

**Crucially:** `Cache.evict(...)` does not update `Product` instances already managed in any EntityManager. An open context holding `Product#42` can keep returning `price=100` until refreshed, cleared, or replaced with a new context.

### 5.4. Hibernate `SessionFactory` Cache API

When Hibernate dependency is acceptable:

~~~java
import org.hibernate.SessionFactory;

SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

// Entity data:
factory.getCache().evictEntityData(Product.class, 42L);

// All entity data for Product:
factory.getCache().evictEntityData(Product.class);
~~~

Hibernate also exposes APIs for collection, natural-id, and query regions depending on version. Evicting only the `Product` entity does not mean any associated collection caches or query caches were cleaned up at the right moment.

For example, if a list of Product IDs was cached in a query-result region, `evictEntityData(Product.class, 42L)` only handles `Product` entity data. If the ID list itself grew stale due to an external update, you must handle the query cache as well.

### 5.5. When Product is accessed via a collection cache

Suppose `Category.products` is a separately cached association collection. External SQL inserts a new Product into `Category#9`. The Product L2 entity cache has no stale entry for the new Product, yet `Category#9`'s **collection cache** still holds the old ID list:

~~~text
Category#9.products cached IDs = [41, 42]
Database Category#9 product IDs = [41, 42, 99]
~~~

Evicting `Product#99` does not insert ID 99 into `Category#9`'s collection cache. You must invalidate the **affected collection region/key** or avoid caching mutable collections modified by external systems.

In Hibernate's Cache API, methods like `evictCollectionData(...)` exist depending on version and mapping role. If exact role/owner ID is uncertain, you can evict the whole collection region after weighing scope impact.

### 5.6. Watch out when the app has multiple `SessionFactory` instances or processes

Eviction invoked on one `SessionFactory` affects only the cache managed by that factory/provider. If multiple JVMs run independent local caches, calling `evictEntityData(...)` on node A **does not automatically** clear node B's cache. Synchronizing across nodes requires:
- A provider supporting shared/distributed invalidation.
- An event/invalidation channel reaching all nodes.
- Or disabling L2 for mutable data with external writers when coordination cannot be guaranteed.

A shared Redis cache does not solve this automatically either if an ETL runs SQL and **never deletes the Redis entry**. A shared cache does not mean shared change notifications.

## 6. Scenario 3: the query cache holds stale results

### 6.1. How the query cache is enabled and used

In a Hibernate environment with a configured cache provider and query cache:

~~~properties
hibernate.cache.use_query_cache=true
~~~

A query intending to cache results generally must be marked cacheable:

~~~java
import org.hibernate.Session;
import org.hibernate.query.SelectionQuery;

Session session = entityManager.unwrap(Session.class);

SelectionQuery<Product> query = session.createSelectionQuery(
    """
    select p
    from Product p
    where p.active = true
    order by p.id
    """,
    Product.class
);

query.setCacheable(true);

List<Product> products = query.getResultList();
~~~

Not every HQL SELECT is cached just by setting `hibernate.cache.use_query_cache=true`. Hibernate typically requires per-query opt-in or matching configuration/hints.

### 6.2. A change can make query results wrong even when the entity cache is fresh

Suppose the query cache stores IDs:

~~~text
Query key: all active products
IDs: [41, 42]
~~~

Application B runs SQL flipping `Product#42` to `active = false` and inserting an active `Product#99`. The database truthfully returns `[41, 99]`. Yet an un-invalidated query cache may keep returning `[41, 42]`.

Even if `Product#42` was evicted from entity L2, the query-result cache can still supply **the wrong ID list**. Think of query cache and entity cache as two distinct kinds of data:

- **Entity data**: price, name, status of a single `Product` by ID.
- **Query result set**: which Product IDs or scalar rows satisfy a specific predicate.

If a status change alters result-set membership, merely reloading one entity does not fix the count or order of IDs returned by the query cache.

### 6.3. Query-space timestamps and invalidation

In modern Hibernate, the query cache relies on metadata about **query spaces** (the tables read by a query) and Hibernate's timestamp/invalidation tracking to judge whether cached results remain valid.

Conceptual model:

~~~text
Query result cached at T1
    query spaces: products
               |
               v
Hibernate-managed UPDATE products at T2
               |
               v
Update timestamps / invalidation recorded for products
               |
               v
Query cache recognizes T1 result is old -> re-queries DB
~~~

When an UPDATE passes through Hibernate and it knows which table/query space changed, the provider can invalidate affected query results.

**External JDBC UPDATEs do not automatically notify Hibernate's update-timestamps tracking.** Thus, a query-result entry may still be treated as valid even after the database changed.

Exact mechanics and region names vary by Hibernate version. Hibernate 6.x has default regions for query results and update timestamps (e.g., `default-query-results-region` and `default-update-timestamps-region`), so verify config/Javadoc for your exact version.

### 6.4. Never let the query timestamp cache expire before query results

The Hibernate User Guide notes that the cache region tracking update timestamps must be retained appropriately relative to query results' TTL/eviction; if timestamps are evicted or expire prematurely, freshness validation loses critical metadata.

Do not put a short TTL/LRU on the update-timestamps region assuming the query cache tracks everything automatically anyway. In systems with external writers, query timestamps only handle writes that Hibernate knows about and participates in invalidating.

### 6.5. Proactively evicting query-result cache regions

Hibernate's Cache API supports evicting query caches per version, for instance:

~~~java
SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

factory.getCache().evictQueryRegions();
~~~

This is a broad-scope operation: it clears query-result cache regions managed by the factory. It can cause heavy cold-cache traffic; avoid running it after every single-row update if narrower options exist.

If using named query regions, Hibernate may allow evicting a specific region:

~~~java
factory.getCache().evictQueryRegion("catalog-active-products");
~~~

Ensure the query is actually assigned to that region and check your Hibernate version's exact API. Also handle entity/collection caches if they are stale too.

### 6.6. Cache invalidation and mutations altering query results

| DB change | Entity L2 risk | Query cache risk |
|---|---|---|
| `Product#42` price changes 100 → 120 | `#42`'s price is stale | Scalar queries returning price may be stale; queries filtering/sorting by price may be wrong |
| `Product#42` active → false | Entity state stale | "Active products" query may still include `#42` |
| INSERT active `Product#99` | `#99` has no entity entry yet, though collection caches may be stale | Active query may omit `#99` |
| DELETE `Product#42` | Stale entity entry | Cached query IDs may still contain `#42` |
| External UPDATE to foreign key | Entity/association state may be stale | Relationship queries or cached collection membership may be stale |
| DB trigger modifies another table | Dependent table regions may be stale | Queries touching the secondary table may be stale |

Which cache layers require invalidation depends on **the affected columns and relationships**, not just the primary table name in the original SQL statement.

## 7. Native SQL via Hibernate: when Hibernate can know the query space

### 7.1. Native SQL still passes through Hibernate

Not all native SQL is "outside Hibernate" to the same degree. SQL run via `EntityManager.createNativeQuery()` or `Session.createNativeQuery()` is created/executed through the provider, giving Hibernate some visibility into the SQL, transaction, and query spaces.

However, Hibernate **is not a universal SQL parser** capable of always deducing accurately:
- Which tables/columns are modified across every vendor's SQL dialect.
- Side effects of triggers/stored procedures.
- Which entity/collection cache regions are affected.
- Database-generated values on every modified row.
- Other processes writing the same data concurrently.

Therefore, never assume native DML always invalidates all caches minimally and accurately. Read your Hibernate version's docs on native query synchronization and test actual behavior.

### 7.2. `addSynchronizedEntityClass`

Hibernate lets you declare entities associated with a native query:

~~~java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = entityManager.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery(
    """
    UPDATE products
    SET price = :price, version = version + 1
    WHERE id = :id
    """
);

query.addSynchronizedEntityClass(Product.class);
query.setParameter("price", new BigDecimal("120.00"));
query.setParameter("id", 42L);

int affected = query.executeUpdate();
~~~

`addSynchronizedEntityClass(Product.class)` declares a dependency on the tables/query spaces mapped for `Product`. Hibernate can use this metadata for **auto-flush checks** and **cache invalidation** on native queries per version contract.

In some Hibernate versions, running a native mutation without synchronization metadata can trigger **broader invalidation than necessary** for safety; other versions/API paths behave differently. Hence do not claim "native SQL always leaves caches stale" **or** "native SQL always evicts only Product#42". Verify the exact query API path, version, and SQL impact.

### 7.3. `addSynchronizedQuerySpace`

When specifying table/query space names:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    "UPDATE products SET active = false WHERE id = :id"
);

query.addSynchronizedQuerySpace("products");
query.setParameter("id", 42L);
query.executeUpdate();
~~~

`addSynchronizedQuerySpace` declares a dependency by query space. Names must align with mapping/schema. If native SQL touches multiple tables or triggers fire on other tables, a single query space does not capture the full impact.

**Easy-to-miss trap:** synchronization metadata informs Hibernate about **flush/cache coordination**, yet **does not** automatically call `refresh()` on a `Product#42` already managed in L1. L1 staleness remains a separate concern.

### 7.4. Native SELECTs also need query spaces for auto-flush

Suppose the context holds a pending change on `Product#42` and SQL needs to read the new state:

~~~java
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("130.00"));

Session session = entityManager.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery(
    "SELECT price FROM products WHERE id = :id"
);

query.addSynchronizedEntityClass(Product.class);
query.setParameter("id", 42L);

Object price = query.getSingleResult();
~~~

In `AUTO` flush mode, Hibernate can use query space metadata to realize the SQL needs pending entity updates and flush appropriately. `EntityManager` native queries and `Session` native queries have differing auto-flush histories across Hibernate/JPA versions.

When correctness depends on SQL seeing pending updates, an explicit `entityManager.flush()` **before the native SELECT** makes execution order crystal clear within the transaction.

### 7.5. Knowing the table still does not mean knowing every ID

Even when Hibernate invalidates an entity/query region for a native mutation, it may not be able to tell **which exact IDs** a complex SQL statement modified. Region-level invalidation is often the conservative choice.

When updates happen over JDBC **completely outside a Hibernate Session** or from another app, `addSynchronizedEntityClass` on a query that doesn't even exist in that process helps nothing. You need event/cache eviction from the write source or narrower caching.

### 7.6. Bulk HQL/JPQL UPDATE/DELETE are also set-based changes

~~~java
int updated = entityManager.createQuery(
    "update Product p set p.active = false where p.price > :threshold"
)
.setParameter("threshold", new BigDecimal("1000.00"))
.executeUpdate();
~~~

Bulk HQL/JPQL lets Hibernate know the statement's entity/query spaces so it can coordinate shared cache invalidation per provider rules. **However**, a bulk UPDATE does not synchronize Java fields of `Product` instances already managed in L1, nor does it invoke entity lifecycle callbacks, cascades, or optimistic locking like entity-level updates.

Therefore:

- **L1:** may require `refresh` or `clear`.
- **L2/query cache:** Hibernate may invalidate per capability and query spaces when DML passes through it; still verify provider behavior, especially with native SQL, triggers, and custom providers.
- **External application caches:** receive no automatic notification unless integrated.

Do not lump bulk JPQL and external JDBC into an oversimplified claim that "no cache invalidation happens at all".

## 8. Same transaction, two different kinds of stale data

### 8.1. Flush before SQL, refresh after SQL

Sometimes a service both edits an entity and executes native SQL:

~~~java
@Transactional
public Product updateAndNormalize(Long id) {
    Product product = entityManager.find(Product.class, id);

    product.changePrice(new BigDecimal("115.00"));
    entityManager.flush(); // Managed changes -> DB inside transaction.

    entityManager.createNativeQuery(
        """
        UPDATE products
        SET price = round(price * 1.05, 2),
            version = version + 1
        WHERE id = :id
        """
    ).setParameter("id", id)
     .executeUpdate();

    entityManager.refresh(product); // DB -> Java managed instance.
    return product;
}
~~~

This example coordinates two write paths on the same row—requiring extreme care around `@Version` and flush ordering. In real applications, prefer choosing **a single primary write path** for business invariants rather than routinely mixing entity dirty checking with native DML.

### 8.2. Flush is not commit

~~~text
Java changes
   |
   v
flush() ------> SQL UPDATE executed in transaction
                         |
                         | not yet committed
                         v
                  SQL/native reads in same transaction
                         |
                         v
                     commit/rollback
~~~

`flush()` only pushes pending SQL into the transaction. It does not commit, does not make changes visible to other transactions, and does not resolve caches in other processes.

### 8.3. Refresh does not break transaction isolation

If transaction A runs under snapshot isolation/`REPEATABLE READ` while transaction B just committed an update, A calling `refresh` still reads only the version permitted by isolation/database rules. Never loop `clear(); refresh();` hoping to bypass MVCC.

Such cases require appropriate transaction boundaries/isolation. L1 staleness and DB snapshot visibility are two separate causes even though both look like "seeing old data".

## 9. JDBC, `JdbcTemplate`, and updates bypassing entity cache tracking

### 9.1. Plain JDBC writing directly

A price-import program might use:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
         """
         UPDATE products
         SET price = ?, version = version + 1
         WHERE id = ?
         """
     )) {

    ps.setBigDecimal(1, new BigDecimal("120.00"));
    ps.setLong(2, 42L);
    int count = ps.executeUpdate();

    if (count != 1) {
        throw new SQLException("Product not found");
    }
}
~~~

If the connection is in auto-commit mode, each statement commits immediately; otherwise, the transaction owner commits or rolls back per policy. This code calls no Hibernate APIs, so **no automatic signal** reaches L2/query caches of any Hibernate `SessionFactory` running elsewhere.

If `products` is cached and readers exist:
- Open read contexts may hold stale managed `Product` instances.
- L2 entity cache may hold stale state.
- Query cache may hold stale membership or scalar values.
- Application/HTTP cache layers may keep returning stale responses.

An ETL program must be treated as **a write source** in the system-wide consistency strategy, not merely a bunch of SQL statements.

### 9.2. JDBC inside the same Hibernate Session also skips entity dirty checking

Hibernate offers the `Session.doWork` API:

~~~java
Session session = entityManager.unwrap(Session.class);

session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
        """
        UPDATE products
           SET price = ?,
               version = version + 1
         WHERE id = ?
        """
    )) {
        ps.setBigDecimal(1, new BigDecimal("125.00"));
        ps.setLong(2, 42L);
        ps.executeUpdate();
    }
});
~~~

`doWork` hands the Session's JDBC `Connection` to the callback, yet that SQL remains **application-executed JDBC**. Hibernate does not parse every `PreparedStatement` to figure out which `Product` changed. Plan for:
- L1 holding affected `Product` instances.
- L2/query/collection regions turning stale.
- Generated values, triggers, and version increments.
- Transaction/connection ownership.

Never manually call `connection.commit()`, `rollback()`, or `close()` inside the callback when the connection is managed by Hibernate/transaction manager. Close only `PreparedStatement`/`ResultSet` objects opened by your code.

### 9.3. Spring `JdbcTemplate` and JPA in one service

~~~java
@Service
public class ProductMaintenanceService {

    private final JdbcTemplate jdbcTemplate;

    @PersistenceContext
    private EntityManager entityManager;

    public ProductMaintenanceService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public BigDecimal adjustPrice(Long id, BigDecimal next) {
        Product product = entityManager.find(Product.class, id);
        if (product == null) {
            throw new IllegalArgumentException("Product missing");
        }

        // If pending entity changes exist that the SQL depends on,
        // flush explicitly in the required order.
        entityManager.flush();

        int affected = jdbcTemplate.update(
            """
            UPDATE products
               SET price = ?,
                   version = version + 1
             WHERE id = ?
            """,
            next, id
        );

        if (affected != 1) {
            throw new IllegalStateException("No row updated");
        }

        // Refresh the managed object in the current context.
        entityManager.refresh(product);

        return product.getPrice();
    }
}
~~~

This illustrates **L1 synchronization**. It is not a full strategy for L2/query caches. It is also transactionally atomic only when `JdbcTemplate` and JPA share **the exact same** transaction resource/manager.

A `@Transactional` method does not automatically make two different DataSources or transaction managers commit/roll back together. Verify Spring configuration, XA/JTA if needed, connection routing, and propagation.

### 9.4. Spring Data `@Modifying` solves only part of the problem

A repository may define:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query(
    value = "UPDATE products SET active = false WHERE id = :id",
    nativeQuery = true
)
int deactivate(@Param("id") Long id);
~~~

In Spring Data JPA:
- `flushAutomatically` flushes the `EntityManager` **before** the modifying query.
- `clearAutomatically` clears the `EntityManager` **after** the modifying query.

These two flags manage **the persistence context (L1)**. They do not promise evicting all L2/query regions across every provider/version, nor do they send invalidations to other applications. Furthermore, `clearAutomatically` detaches all managed entities in the transaction, which can surprise callers still holding references to them.

If cache correctness relies on complex SQL effects, manage caching in a dedicated layer rather than treating `@Modifying(clearAutomatically=true)` as a total cure.

## 10. When to evict: commit timing matters just as much as the target

### 10.1. Evicting before commit can cause a race

Suppose Application A runs an UPDATE in an uncommitted transaction and immediately evicts L2 `Product#42`:

~~~text
T0: DB committed price=100, L2 price=100
T1: Transaction A UPDATE price=120 (uncommitted)
T2: A evicts L2 Product#42
T3: Reader B misses cache -> reads committed DB price=100
T4: B repopulates L2 with price=100
T5: A commits price=120
T6: L2 can still hold 100 unless another invalidation occurs
~~~

This shows why a single eviction **before** the write transaction commits may not suffice. A concurrent reader can refill the cache with the old value in the meantime.

### 10.2. Post-commit eviction also has a lag window

If A commits at T5 and evicts at T6, readers between T5 and T6 can still read the stale cache. Post-commit eviction reduces the risk of caching uncommitted data, yet does not turn DB and cache into an atomically coordinated distributed transaction.

To decide whether to tolerate or eliminate that window, answer the business question:

- Does displayed pricing only need eventual consistency within a few seconds?
- Must checkout pricing read authoritative DB state?
- Does inventory require atomic writes/invariants?
- Can a financial decision tolerate reading a stale cache?

Required consistency strictness dictates the right strategy.

### 10.3. Registering post-commit invalidation in Spring

If SQL runs inside a Spring-managed transaction and only a single `Product` is affected, you can **register a callback** to evict the shared cache after the transaction actually commits:

~~~java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Transactional
public void changePriceWithJdbc(Long id, BigDecimal price) {
    int affected = jdbcTemplate.update(
        """
        UPDATE products
           SET price = ?,
               version = version + 1
         WHERE id = ?
        """,
        price, id
    );

    if (affected != 1) {
        throw new IllegalStateException("Product not found");
    }

    // Current L1 may still hold stale Product if already loaded.
    entityManager.clear(); // Safe only when intentional.

    if (!TransactionSynchronizationManager.isSynchronizationActive()) {
        throw new IllegalStateException("Transaction synchronization required");
    }

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                entityManagerFactory.getCache().evict(Product.class, id);

                // If external JDBC makes query-result caches stale:
                SessionFactory sf =
                    entityManagerFactory.unwrap(SessionFactory.class);
                sf.getCache().evictQueryRegions();
            }
        }
    );
}
~~~

This is an **illustrative pattern**; it assumes `jdbcTemplate`, `entityManager`, and `entityManagerFactory` are injected, transactions target the same DB, and Hibernate is the JPA provider. In real applications, avoid evicting **all** query regions as shown here due to its sweeping impact.

Points to weigh:
- `entityManager.clear()` detaches **all** entities in the context, not just `Product`. If the caller holds pending changes, this can be wrong.
- The callback can hit cache/network errors **after the DB already committed**; rolling back the DB is no longer possible.
- If the process crashes after DB commit before the callback runs, invalidation is lost.
- Multiple nodes with local caches will not automatically receive callbacks executed on the current node.
- Evicting a single entity entry is insufficient if query/collection caches or triggers were also affected.
- Internal self-invocation inside the same Spring bean may bypass the `@Transactional` proxy.

Hence **`afterCommit` eviction fits simple cases accepting a brief stale window**, not requirements demanding exactly-once DB-to-cache invalidation.

### 10.4. Higher reliability needed: transactional outbox or CDC

When external writes, cache consistency, and multiple service instances are strict requirements, a stronger model is:

~~~text
Database write transaction
       |
       +--> UPDATE products
       |
       +--> INSERT outbox event(productId=42, version=8)
       |
       v
   COMMIT atomically
       |
       v
Outbox publisher / CDC reads committed change
       |
       v
Durable message bus
       |
       +--> Node A: evict L2/query/application cache
       +--> Node B: evict L2/query/application cache
       +--> Node C: evict L2/query/application cache
~~~

With transaction-log CDC, an outbox table isn't always needed for every write type; however, you must map change events to entity/collection/query cache invalidations. With complex joins/triggers, changing one SQL table can affect many cache keys.

To preserve reliability:
- Use event IDs, versions, and idempotent consumers.
- Implement retries, dead-letter queues, and monitoring.
- Account for event ordering.
- Prevent delayed old events from wiping newer cached state; cached values can carry versions/timestamps for comparison.
- Have a cold-cache/reconciliation plan for missed events.
- Measure **DB commit → all nodes invalidated** latency, not just publisher send time.

CDC/outbox still generally gives eventual consistency for caches, not an instant synchronous distributed transaction across DB and cache.

## 11. Other applications and multiple nodes: choose cache policy by data ownership

### 11.1. One database, multiple write sources

An architecture might include:
- A Catalog service using Hibernate L2/cache.
- A Pricing service using JDBC to update prices.
- Partner ETLs running staging SQL and merges.
- Admins running migrations.
- Reindexing workers or DB triggers.

If `Product` fields have multiple write sources, read caches cannot rely on "all writes go through the Hibernate Catalog Service".

Establish **ownership for each data type**:

| Write model | Policy guidance |
|---|---|
| Hibernate service is the sole writer | Hibernate L2 can work well with ORM-managed invalidation |
| Another service writes and emits reliable events | Can cache with subscriber invalidation and bounded stale window |
| Any SQL client may edit the data | Consider disabling L2/query caching for mutable entities |
| Updated only on schedule; minutes of lag allowed | Scheduled TTL + refresh/invalidation may suffice |
| Checkout price must be immediately accurate | Read/verify authoritative state inside transaction, not eventual cache |
| Virtually immutable data (country codes, static catalog) | `READ_ONLY` cache fits if publish/invalidation workflow is explicit |

### 11.2. Shared cache does not solve everything

A Redis/Hazelcast/Infinispan cluster synchronizes entries across JVMs when **cache APIs** are called. Yet when a JDBC script runs:

~~~sql
UPDATE products SET price = 120 WHERE id = 42;
~~~

no cache operation is invoked. The provider remains unaware unless integrated with external events/CDC or a designed polling/TTL flow.

### 11.3. Multi-node L1 caches are separate objects

Each request/session on every node still has its own L1. Evicting L2 via a distributed cache does not update a managed `Product#42` sitting in a long-running transaction on another node. For long transactions:
- `refresh` or a new context may be required there.
- DB isolation/snapshots still govern visibility.
- Java references are never updated across JVMs.
- Avoid keeping Sessions/EntityManagers open longer than a unit of work.

### 11.4. Application-level caches and API response caches are another layer

Even after `SessionFactory.getCache().evictEntityData(...)`, a Spring Cache `@Cacheable`, Redis DTO cache, or HTTP/CDN cache may keep returning stale JSON.

List **every cache key** holding `Product` data:

~~~text
Hibernate L1:            Product#42 in current Session
Hibernate L2:            Product#42
Hibernate query cache:   active-products query, price filters
Collection cache:        Category#9.products
Spring Cache:            product-summary:42
Redis DTO cache:         catalog-card:42
CDN:                     /catalog/product/42
Client app cache:        cached API response
~~~

No single Hibernate eviction call clears all of those layers.

## 12. Forced fresh reads: bypass caches at the right layer

### 12.1. JPA cache retrieve hints

Jakarta Persistence defines cache modes/hints for the shared cache:

~~~java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;

Product product = entityManager.find(
    Product.class,
    42L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.REFRESH
    )
);
~~~

Intent:
- `CacheRetrieveMode.BYPASS`: do not read from the **shared cache** for this load, per JPA provider contract.
- `CacheStoreMode.REFRESH`: allow updating the shared cache with newly loaded data, per provider semantics.

**However:** if current L1 already manages `Product#42`, `find` usually returns that instance. Shared-cache bypass does not bypass the persistence context identity map. When fresh DB data is required:
- `entityManager.refresh(product)` for an already-managed entity.
- Or `entityManager.clear()` followed by `find` with cache bypass (only when `clear` is safe).
- Or a new transaction/context with shared-cache bypass.

### 12.2. Hints are not a command to "disable every cache everywhere"

JPA cache hints target the shared persistence cache; they do not by default control:
- Spring/Redis/CDN caches.
- Connection pools.
- Database buffer caches.
- Query caches on other queries lacking hints.
- Transaction isolation snapshots.

Apply the right tool for each layer.

### 12.3. Consider not caching entities modified by many writers

Often the most reliable choice is **turning off L2/query caching** for highly mutable data with multiple external writers. A well-indexed database, proper connection pooling, and DTO projections can already be fast enough.

Never sacrifice correctness of checkout prices, balances, credit limits, or permissions to shave milliseconds off with caching lacking an explicit consistency contract.

## 13. Optimistic locking does not keep caches fresh automatically

### 13.1. `@Version` primarily protects concurrent updates

Suppose `Product` has:

~~~java
@Version
private long version;
~~~

Hibernate entity-level UPDATEs generally include `version` in optimistic checks:

~~~sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If the row's database version changed, Hibernate detects a conflict when flushing the stale entity.

However, **optimistic locking is not a subscription mechanism**:
- It does not notify loaded L1 contexts.
- It does not evict shared L2 caches when external SQL updates the DB.
- It does not invalidate cached query results whose membership changed from external INSERT/DELETE.
- It does not update client response caches holding Product DTOs.

### 13.2. External writers must honor the version strategy

If external JDBC runs:

~~~sql
UPDATE products
SET price = 120
WHERE id = 42;
~~~

without incrementing `version`, entity-level optimistic locking in another transaction may fail to detect the modification, risking lost updates depending on transaction order and SQL.

Pattern when an external writer read a version:

~~~sql
UPDATE products
   SET price = :new_price,
       version = version + 1
 WHERE id = :id
   AND version = :expected_version;
~~~

The app checks the affected row count. If 0, handle the conflict or missing row per business logic rather than retrying blindly forever.

Even when external SQL increments `version` properly, **stale cache reads can still occur** without invalidation. Versions catch write conflicts; they do not guarantee reads see the latest state.

### 13.3. A cached Product with an old version is still stale data

If L2 returns `Product#42` at `version=7` after the DB is at `version=8`, the UI still displays the stale price. When the app tries updating the entity, optimistic locking catches the error, yet the user already saw wrong data.

For operations making immediate decisions on fresh data (inventory, balances, risk limits), relying on "a later write will conflict" is not enough to excuse stale reads. Re-read authoritative state inside the decision transaction and enforce update preconditions with DB constraints/conditional SQL.

## 14. Indirect changes: triggers, stored procedures, FKs, and relationships

### 14.1. Triggers can make multiple tables stale

For instance, an UPDATE on `order_lines` fires a trigger recalculating `purchase_orders.total_amount`. The visible SQL only touched `order_lines`, yet **`PurchaseOrder` entity caches** and revenue query caches also became stale.

~~~text
UPDATE order_lines
      |
      v
Database trigger
      |
      +--> UPDATE purchase_orders.total_amount
      |
      +--> INSERT audit_entries
      |
      v
Cache regions potentially stale:
  OrderLine
  PurchaseOrder
  Order.total projection / query results
  Audit query results
~~~

When mapping invalidation, account for **all side effects**, not just the table named immediately after `UPDATE` in the initial SQL.

### 14.2. Stored procedures are usually blind boundaries

~~~java
StoredProcedureQuery procedure =
    entityManager.createStoredProcedureQuery("reprice_catalog");

procedure.execute();
~~~

A procedure might modify `Product`, `PriceHistory`, `CategorySummary`, and more. Hibernate cannot infer every side effect merely from a procedure name. After calling a procedure:
- If reading managed entities, `refresh`/`clear` appropriately.
- If L2/query caches hold affected data, plan invalidation.
- If the procedure opens its own transaction, verify commit boundaries.
- For broad changes, publish events/CDC or evict targeted regions deliberately.

### 14.3. `FK ON DELETE CASCADE` can bypass the Java graph

SQL like:

~~~sql
DELETE FROM categories WHERE id = 9;
~~~

can trigger database cascade deletes on many `Products` (if the schema defines it), while `Product` instances already managed in L1 and Product/collection caches remain untouched. Never evict only `Category#9` assuming all related `Products` and query results stayed valid.

If ORM callbacks and cascade semantics are required, entity-level `remove` may be better suited than bulk/native SQL, carrying its own performance/transaction trade-offs.

### 14.4. Natural-ID caches

If an entity has a `@NaturalId` and natural-id cache, external SQL modifying a natural key like `sku` can leave the old SKU → ID mapping stale. Entity cache eviction does not automatically invalidate all natural-id/collection/query regions.

When natural IDs are mutable with multiple write sources, consider skipping natural-id caching or designing comprehensive invalidation. Check your Hibernate version's Cache API for natural-id region eviction.

## 15. Diagnosing stale data layer by layer instead of wiping all caches

A common bug report is "Hibernate cache is wrong". To pinpoint the faulty layer, **isolate observation sources**.

### 15.1. Layer-by-layer inspection workflow

1. **Check the authoritative DB** using a scalar SQL query against the primary DB/tenant/schema in an appropriate transaction. Watch out for lagging read replicas.
2. **Check transaction visibility**: did the external UPDATE commit? What snapshot isolation does the reader have?
3. **Check L1**: is the current `EntityManager` already managing this entity?
4. **Check L2**: is the entity cacheable, are region/config active, is it hitting or missing?
5. **Check query cache**: does the query have `setCacheable(true)`/hint, and which query-result region?
6. **Check association/collection caches**: is there a stale child ID list?
7. **Check Spring/Redis/API/CDN caches** if Hibernate returns fresh data yet responses remain old.
8. **Check the invalidation path**: who emits events/evicts after external DB commits? Are there retry failures, lag, or dropped connections?
9. **Check version and driver/dialect** if native query synchronization differs from expectations.

Do not call `evictAll` first and walk away from root-cause analysis. That temporarily masks symptoms while leaving a recurring invalidation bug intact.

### 15.2. `em.contains` and `Cache.contains` do not prove freshness

~~~java
Product product = entityManager.find(Product.class, 42L);
boolean managed = entityManager.contains(product);

boolean maybeCached = entityManagerFactory.getCache()
    .contains(Product.class, 42L);
~~~

`entityManager.contains(product)` tells you it is managed in the context, not that its fields match the latest DB commit. Shared `Cache.contains` tells you the provider considers an entry present per contract, not that it reflects the latest commit from an external application.

### 15.3. Hibernate statistics

When Hibernate statistics are deliberately enabled:

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory factory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = factory.getStatistics();

System.out.println(
    "L2 hits = " + stats.getSecondLevelCacheHitCount()
);
System.out.println(
    "L2 misses = " + stats.getSecondLevelCacheMissCount()
);
System.out.println(
    "Query cache hits = " + stats.getQueryCacheHitCount()
);
~~~

These counters are `SessionFactory`-scoped, varying by Hibernate version and cache provider. Traffic from other threads creates noise. Seeing an L2 hit coincide with a stale read is a useful clue, though insufficient alone if L1/query/application caches also exist.

Do not enable full SQL bind-value logging uncontrollably in production when sensitive data is present.

### 15.4. Building a "source of truth" table for a request

Example during an incident investigation:

| Observation | Price | Possible explanation |
|---|---:|---|
| Committed primary DB | 120 | Current authoritative value |
| Raw JDBC SELECT on primary | 120 | SQL reads fresh state |
| Open EntityManager | 100 | L1 retains stale entity |
| Fresh EntityManager (L2 on) | 100 | Likely hitting stale L2 |
| Fresh EntityManager, bypass L2 | 120 | L2/invalidation likely culprit |
| Cached HQL scalar SELECT | 100 | Query-result cache may still hold stale entry |
| API response after ORM | 100 | Spring/Redis/CDN cache may still serve old data |

Do not assume this exact pattern appears across every provider: isolation, cache setup, and SQL paths dictate outcomes. The table is an investigative organizer.

## 16. Which boundaries should integration tests prove?

### 16.1. Test 1: native UPDATE and stale managed entity

Seed `Product#42` with `price=100`.

~~~java
@Transactional
public BigDecimal readAfterNativeUpdate(Long id) {
    Product product = entityManager.find(Product.class, id);

    entityManager.createNativeQuery(
        """
        UPDATE products
           SET price = :price,
               version = version + 1
         WHERE id = :id
        """
    )
    .setParameter("price", new BigDecimal("120.00"))
    .setParameter("id", id)
    .executeUpdate();

    // Do not assume product.getPrice() is already 120.

    entityManager.refresh(product);
    return product.getPrice();
}
~~~

An integration test verifies price is 120 after refresh, given proper transactions, fixtures, and DB version. There is no need to assert "before refresh it is definitely 100" if the test simply verifies service correctness after refresh; separate tests can probe provider semantics.

### 16.2. Test 2: external JDBC commit followed by opening another Session

Structure the test with **two genuinely independent transactions**:

~~~text
Transaction A: JPA loads Product#42, L2 enabled -> close/commit
Transaction B: external JDBC UPDATEs Product#42 -> COMMIT
Transaction C: JPA finds Product#42 using a new EntityManager
Check: price under current cache policy
Then evict affected L2/query cache
Transaction D: new EntityManager find -> verify new price
~~~

Wrapping the whole test in Spring `@Transactional` can accidentally fold JDBC calls into the test transaction and roll them back together. Use explicit transaction boundaries (e.g., appropriately configured `TransactionTemplate` or an independent committed connection) to mimic external writers accurately.

After external writes, observe L2 hits/misses and staleness **under the tested config**; do not require every provider to go stale for the test to "pass". The goal is proving your invalidation policy restores fresh results per contract.

### 16.3. Test 3: cached query changing membership

1. Cache query "select active Products" with 2 entries.
2. External SQL updates one Product to inactive and inserts a new active Product, then commits.
3. Run the query with the same cacheable hint.
4. Verify your invalidation policy removes the deactivated ID and includes the new ID.
5. Also test the case where entity L2 was evicted while query cache was not.
6. If using a dedicated query-result region, test that exact region rather than evicting everything.

Compare results against authoritative DB state, not just entity load counts.

### 16.4. Test 4: event invalidation across two app instances

With two `SessionFactory` instances or two real app nodes:
- Warm caches on both nodes A and B.
- Execute external write and commit.
- Emit event/CDC/outbox.
- Wait for each subscriber to confirm the event with ID/version.
- Re-query from both A and B using fresh EntityManagers.
- Monitor stale window and missed events.
- Test taking one node offline then back online: verify replay or reconciliation.

Unit tests sharing one `SessionFactory` cannot validate cluster invalidation.

### 16.5. Test 5: transaction failure/rollback

1. External JDBC UPDATE runs in a transaction that later rolls back.
2. Must not publish a "committed change" when no commit occurred.
3. If cache eviction ran too early, observe whether readers repopulate the cache with old state.
4. If an `afterCommit` callback fails, verify retry/monitoring or an acceptable stale window.
5. Verify event idempotency when duplicate events arrive.

### 16.6. Test 6: trigger or stored procedure modifying a second table

If a `Product` update triggers a `CategorySummary` update:
- Use real SQL to fire the trigger.
- Check both `Product` and `CategorySummary` L2 caches.
- Check summary report query caches.
- Ensure the invalidation map covers both tables and related collections.

## 17. Common errors and remedies

| Symptom | Likely cause | Approach |
|---|---|---|
| After native UPDATE, getter stays old | Managed entity holds L1 state | `refresh` single entity or safe `clear` |
| Calling `find` again in same EntityManager stays old | Identity map returns old object | Refresh instead of re-finding in same context |
| Fresh Session still sees stale data | L2 cache entry is stale | Evict affected entity region/key, reload |
| Active Products query still contains inactive ID | Query-result cache stale | Invalidate query cache/query spaces |
| Entity fields updated, yet category list misses child | Cached collection membership stale | Evict collection cache role/owner |
| `Cache.evict` called, yet getter in transaction stays old | L1 not refreshed | Refresh/clear/new context |
| `clear` called, yet new Session still sees stale data | L2/query/app cache or replica lag | Investigate layer by layer |
| Native query registered query spaces, yet object stays old | Query-space metadata does not refresh L1 | Refresh/clear |
| External JDBC never evicts Hibernate cache | Bypasses ORM/cache integration | Events/CDC/evict or disable caching |
| After HQL bulk UPDATE, L1 stays stale | Bulk mutation skips managed object sync | Refresh/clear within transaction |
| `@Modifying(clearAutomatically=true)` still returns stale cache | Handles only L1 | Check L2/query cache and provider |
| Evicted before commit, then old price returns | Reader repopulated before commit | After-commit/event coordination, consistency design |
| `AfterCommit` callback failed | DB commit and cache invalidation are non-atomic | Outbox/CDC/retries/monitoring |
| Node A evicted, Node B still stale | Independent local caches or missing subscriber | Distributed invalidation/replay |
| `CacheStoreMode.REFRESH` yet `find` returns old object | L1 already has managed identity | `refresh` object or open new context |
| `@Version` did not stop stale read | Version guards write conflicts, does not refresh cache | Dedicated read consistency |
| Trigger modified another table, only evicted Product | Invalidation missed side effects | Map all entity/query/collection regions |
| Query cache "missed", yet response stays stale | L2 or Spring/Redis/CDN cache | Identify which layer served response |
| `refresh` misses B's commit | DB snapshot isolation/replica lag | Check transaction visibility |
| `evictAll` spikes latency | Cache stampede / cold cache | Narrow invalidation, warm-up |
| External DELETE, yet Product still exists in Java | Stale L1/entity/collection caches | Detach/clear and invalidation |
| Query cache constantly expires / ineffective | Data changes often or broad invalidation | Reduce cacheable queries or disable query cache |

## 18. Practice exercises

### Exercise 1 — Distinguishing L1 and L2

Session A loads `Product#42`, external JDBC changes price, Session A calls `find` again and sees the old price.

**Question:** Which layer should you suspect first?

**Answer:** Session A's L1 persistence context. `find` can return the same managed instance. `refresh`/`clear`/context boundaries address it immediately.

### Exercise 2 — Fresh Session still stale

Session A closes; fresh Session B still gets the old price.

**Question:** Why can this happen even though L1 A is gone?

**Answer:** L2 entity cache or query/application caches—plus check DB transactions/replicas. Opening a new Session does not automatically clear L2.

### Exercise 3 — Cached query holds wrong IDs

An "active products" query caches IDs `[41, 42]`; external SQL disables `Product#42`.

**Question:** Is evicting `Product#42`'s entity data enough?

**Answer:** Not by default. The query-result cache still holds the stale ID list; appropriate query cache/query space invalidation is required.

### Exercise 4 — JDBC changes one Product's price

An ETL knows the modified Product IDs and just committed.

**Question:** Which JPA API can evict a single entry?

**Answer:** `entityManagerFactory.getCache().evict(Product.class, id)`, alongside handling any other cache layers if present.

### Exercise 5 — Why is `clear` insufficient?

`em.clear()` followed by opening a new EntityManager still reads the old price.

**Guidance:** `clear` affects only L1. L2, query cache, Spring cache, or a read replica may still hold stale data.

### Exercise 6 — `NativeQuery` query space

`Session.createNativeQuery` updates `products` and calls `addSynchronizedEntityClass(Product.class)`.

**Question:** Does this metadata automatically update fields on managed `Product#42`?

**Answer:** No. It supports query-space/flush/cache coordination per Hibernate version, without replacing L1 `refresh`.

### Exercise 7 — Update with trigger

SQL UPDATE on `Products` triggers an update to `CategorySummary`.

**Question:** Is evicting only the `Product` cache guaranteed sufficient?

**Answer:** No. Account for entity/query/collection caches on every table touched by the trigger.

### Exercise 8 — Is the query cache still worthwhile?

The active products list changes hundreds of times per second.

**Question:** Should you cache every active-products query?

**Guidance:** Probably not. Frequent invalidation undermines query caching; consider caching fewer queries or optimizing DB/DTO reads.

### Exercise 9 — Evicting before commit

A updates `price=120` uncommitted and evicts cache; B reads and re-caches `price=100`; A commits.

**Question:** Why was a single eviction insufficient?

**Answer:** A concurrent reader repopulated the cache with old committed data before A committed. You need commit-aware invalidation and a well-defined stale window.

### Exercise 10 — Crash after commit

The DB commits successfully, then the process crashes before sending the cache eviction event.

**Question:** Does a non-durable `afterCommit` callback guarantee zero missed invalidations?

**Answer:** No. You need durable outbox/CDC/event replay or reconciliation.

### Exercise 11 — Shared Redis

Two nodes share a Redis cache, and an admin runs a direct DB UPDATE.

**Question:** Does Redis update values automatically?

**Answer:** No, unless integrated via notifications/TTL/invalidation. Shared caches do not automatically observe arbitrary SQL.

### Exercise 12 — Cache bypass

`em.find(Product.class, id, hints)` passes `CacheRetrieveMode.BYPASS`, while the `EntityManager` already manages `Product#42`.

**Question:** Does `BYPASS` guarantee getting a fresh instance from the DB?

**Answer:** No. `BYPASS` affects the shared cache; the L1 identity map still applies. Use `refresh` or a fresh context when needed.

### Exercise 13 — Optimistic locking

External SQL updates price without incrementing `version`.

**Question:** What problem arises besides stale caches?

**Answer:** It defeats concurrent-write conflict detection and risks lost updates. External writers must follow the system's locking/versioning strategy.

### Exercise 14 — Data needing strong consistency

Checkout must verify final prices and stock before payment.

**Question:** Should it rely on a cached `Product` from an earlier request?

**Guidance:** Never rely on eventual caches as the final source of truth. Use authoritative transactions/conditional SQL/appropriate locking and handle conflicts.

### Exercise 15 — Spring Data `@Modifying`

A repository method sets `clearAutomatically=true`.

**Question:** Does it automatically send invalidations to L2 caches on other nodes?

**Answer:** There is no such guarantee. That flag clears the current `EntityManager`; L2/distributed cache invalidation must be designed separately.

### Exercise 16 — Integration testing

A mocked repository returns price 120 after an external update.

**Question:** Does that prove Hibernate cache invalidation works?

**Answer:** No. Test against a real DB, `SessionFactory`/cache provider, and real transaction boundaries.

## 19. Summary: caches stay accurate only when every write source has a consistency policy

From native SQL, JDBC scripts, or external apps, **three independent layers of stale data** can emerge:

| Where stale | Symptom | Remedy |
|---|---|---|
| **L1 persistence context** | Getters/`find` in same EntityManager stay old | `refresh`/`clear`/`detach`/fresh context per scope |
| **L2 entity/collection/natural-id caches** | Fresh Session still sees old entity/association | Evict exact entries/regions, event invalidation, or skip caching |
| **Query-result cache** | ID lists or scalar/aggregate rows miss new conditions | Query-space invalidation/evict query region or skip caching queries |

In addition, inspect Spring/Redis/CDN caches, read replica lag, and database transaction isolation; Hibernate does not manage those sources.

Remember:

1. `flush()` sends pending managed changes to the DB inside the transaction; it is **not** a cache-refresh command.
2. `refresh(entity)` reloads a managed entity from the database; it can overwrite unflushed local changes.
3. `clear()` detaches all managed entities in L1, without clearing L2/query/application caches.
4. `EntityManagerFactory.getCache().evict(...)` targets the shared entity cache per provider contract; it does not update open L1s.
5. `SessionFactory.getCache().evictQueryRegions()` clears query-result caches, carrying broad scope and cost.
6. Native SQL via Hibernate supports query-space synchronization/invalidation per version, yet cannot infer every SQL/trigger side effect automatically.
7. External JDBC, ETLs, or microservices writing to the DB **do not automatically notify** Hibernate caches.
8. `@Version` protects concurrent writes when all writers obey the strategy; it does not guarantee fresh reads.
9. Post-commit eviction reduces certain races yet leaves a failure/staleness window; stricter needs require outbox/CDC/retries/reconciliation.
10. **Skipping caching for overly mutable or multi-writer data** is often better than an unreliable invalidation scheme.

A final mental model:

~~~text
Data write source
     |
     v
Database commit
     |
     +--> Current Session users?
     |        refresh / clear L1
     |
     +--> Entity/collection/natural-id L2?
     |        eviction / provider coordination / events
     |
     +--> Query-result cache?
     |        query-space invalidation / query region eviction
     |
     +--> App/Redis/CDN/client caches?
              separate invalidation outside Hibernate
~~~

The decisive question is not simply **"is caching turned on?"**, but **"who has permission to write this data, and after each commit, who refreshes or invalidates every cache holding it?"**.

### Official documentation

- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — pick the User Guide/Javadocs for your exact version and dialect.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — caching, flushing, native SQL synchronization, bulk mutations.
- [Hibernate ORM 6.6 Javadocs — Cache](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Cache.html) — cache eviction APIs.
- [Hibernate ORM 6.6 Javadocs — NativeQuery](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/NativeQuery.html) — `addSynchronizedEntityClass` and `addSynchronizedQuerySpace`.
- [Hibernate ORM 6.6 Javadocs — Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html) — cache statistics.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, Cache API, cache modes, refresh/clear, and bulk DML.
- [Spring Data JPA Documentation](https://docs.spring.io/spring-data/jpa/reference/) — repository modifying queries and transactions.
- [Spring Framework Transaction Synchronization](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — commit callbacks, transaction boundaries.

> Examples target Hibernate ORM 6.x/Jakarta Persistence. Real cache invalidation also depends on Hibernate version, cache region factory/provider, region config, query-space metadata, transaction integration, and database concurrency. When high correctness is required, verify against your real database/cache provider and design policies for **every write source**, not solely SQL generated directly by Hibernate.
