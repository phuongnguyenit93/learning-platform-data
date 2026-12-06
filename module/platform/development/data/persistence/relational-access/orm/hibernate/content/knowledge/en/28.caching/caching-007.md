# Cache Invalidation When Data Is Modified via Hibernate

## 1. Why does cache invalidation exist?

ORM applications frequently re-read the same data: product details, categories, user profiles, business configurations, or order lists. Hibernate provides multiple caching mechanisms to avoid re-running SQL or re-hydrating entities unnecessarily.

However, suppose a product was read and stored in the cache:

```text
Database: Product#101.price = 100
                 |
                 v
       Cache remembers price 100
                 |
       Application updates price to 120
                 |
                 v
Database: Product#101.price = 120
                 |
                 ?
       Cache still holds price 100?
```

If the cache is not updated or invalidated at the right time, subsequent reads can return **stale data**. This is the problem of *cache invalidation*—determining which cached data is no longer trustworthy after a transaction modifies the database.

In Hibernate, the question is not simply "does Hibernate clear the cache after INSERT/UPDATE/DELETE?". You must consider **the cache layer, update path, transaction, concurrency strategy, and related data**.

This lesson explains:

- The differences between **persistence context (first-level cache)**, **second-level cache (L2)**, and **query results cache**.
- How writes via `persist`, dirty checking, `merge`, `remove`, association updates, and HQL bulk DML affect each cache layer.
- The timing of flush/commit/rollback and cache updates or invalidation.
- How the query cache detects modified tables/query spaces.
- Cases where Hibernate **cannot automatically know** data changed, such as direct JDBC, external systems, triggers, or native SQL lacking explicit impact declarations.
- How to use `refresh`, `clear`, and eviction APIs; how to measure, reproduce, and resolve stale data.

**Main takeaway:** data modifications going through Hibernate's normal entity lifecycle are generally coordinated with Hibernate-managed caches. However, that does not mean **every cache everywhere** automatically stays consistent after arbitrary SQL.

## 2. Three cache layers to distinguish

Conceptual diagram:

```mermaid
flowchart TD
    APP["Application / Service"]
    L1["Persistence context / L1 cache<br/>per EntityManager/Session"]
    L2["Second-level cache<br/>per SessionFactory, entity/collection/natural-id regions"]
    QC["Query results cache<br/>cached query results"]
    DB[("Relational database")]
    APP --> L1
    L1 <--> L2
    L2 <--> DB
    APP -. "cacheable query" .-> QC
    QC -. "validates freshness by query spaces" .-> DB
```

This is a conceptual diagram, not a fixed call sequence for every query. Hibernate may emit SQL directly, use the query cache to resolve identifiers and then fetch entities via persistence context/L2/database, or run projections with different cache storage formats.

### 2.1. First-level cache (L1): mandatory, bound to a single Session

Every `Session`/`EntityManager` has a **persistence context** managing entities by identity.

```java
Product first = em.find(Product.class, 101L);
Product second = em.find(Product.class, 101L);

System.out.println(first == second); // Usually true within the same context.
```

If the entity is already managed in the same persistence context, Hibernate typically reuses that object rather than creating a second instance for the same entity key.

L1 is not a cache shared across requests. It lives for the Session lifecycle and is affected by `clear`, `detach`, `refresh`, and closing the Session. It has no automatic "TTL" mechanism for managed entities.

### 2.2. Second-level cache (L2): optional, shared across Sessions

L2 can store entity state, collection state, and natural-id resolutions across **cache regions**. Entity region caches can be read across multiple Sessions managed by the same `SessionFactory`.

Not every entity is L2-cached. Configuration-level L2 enablement, shared-cache policy, mapping annotations, and provider setup all govern what gets stored. Never assume `@Entity` implies "L2 cache is active".

### 2.3. Query cache: stores query results, distinct from L2

The query results cache stores results of **queries explicitly marked cacheable**, generally keyed by query text, parameter values, pagination, and related context. It is not automatically enabled for every HQL query.

Hibernate-native example:

```java
List<Product> products = session.createQuery(
        """
        select p
        from Product p
        where p.active = :active
        order by p.id
        """,
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .getResultList();
```

An update to the `Product` table can make this query's result inaccurate. Hibernate uses **query spaces / update timestamps** tracking to decide whether cached results must be discarded.

**The query plan cache** is separate: it retains parsed/compiled plans of HQL queries, not data rows. Invalidating data in the query cache does not mean "wiping all query plans".

## 3. "Invalidation" does not necessarily mean physical deletion

After the database changes, a cache entry can be handled in several ways:

1. **Eviction:** remove the entry; the next read must re-fetch state.
2. **Update/put:** write the new state to the cache when transaction and concurrency strategy allow.
3. **Soft lock or marker:** temporarily block reading old values while a write transaction is in flight.
4. **Logical invalidation:** the old entry may physically remain yet be deemed unusable because its timestamp or version is no longer valid.
5. **Region invalidation:** a coarse change may mark an entire region stale/evicted rather than targeting a single key.

Thus, "Hibernate invalidates the cache" describes **data validity**; it does not mean a `cache.remove(key)` call executes immediately upon `persist()`.

### 3.1. Examples producing different cache outcomes

Suppose Sessions access `Product#101`:

- When `Product#101.price` changes via a managed entity, the entity region may receive the new state or invalidate the old entry per concurrency strategy.
- When a new `Product` is created, a cached query for "all active products" becomes stale even though it previously **did not contain** the new Product; the query result must be invalidated.
- When moving a `Product` to another `Category`, the `Category.products` collection cache for both the old and new Categories may need adjustment even though the Product ID did not change.
- If a single Session already holds the old entity in L1, evicting L2 does not change the state of the already-managed object in that Session.

Therefore, always identify **which cache layer** is involved before applying any fix.

## 4. Example entities and cache configuration

Suppose a catalog and product system:

```java
package com.example.catalog;

import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE, region = "catalog.products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Version
    private long version;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    public Long getId() { return id; }
    public BigDecimal getPrice() { return price; }
    public Category getCategory() { return category; }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = nextPrice;
    }

    public void changeCategory(Category next) {
        this.category = next;
    }
}
```

`Category` has its own collection cache:

```java
package com.example.catalog;

import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "categories")
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Category {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "category", fetch = FetchType.LAZY)
    @Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
    private List<Product> products = new ArrayList<>();

    protected Category() {}

    public Long getId() { return id; }
    public List<Product> getProducts() { return products; }
}
```

In this mapping:

- `Product` has an entity cache region for Product state.
- `Category` has an entity cache region for Category.
- `Category.products` is a separate **collection cache**; collection entries typically represent association membership/identifiers, distinct from `Product`'s entity region.
- `@Version` supports optimistic locking for normal entity updates.
- `@Cacheable` is a JPA annotation; Hibernate's `@Cache` selects the concurrency strategy/region. The cache provider still must be properly configured and enabled.

### 4.1. JCache configuration example

Hibernate 6 integrates with JCache when you add the appropriate cache module and an actual JCache provider. Illustrative properties:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=jcache
hibernate.cache.use_query_cache=true

hibernate.generate_statistics=true
```

Configuring the JCache provider, region names, TTLs, memory limits, and clustering is provider-specific. These three properties alone do not form a complete runnable program; you need `hibernate-jcache` and a compatible provider like Ehcache or Infinispan aligned at build/runtime.

Some applications use corresponding Spring Boot property prefixes, though Spring prefixes do not alter Hibernate's cache semantics.

### 4.2. Caching does not store everything "automatically"

Putting `@Cache` on one entity does not place the entire entity graph into L2. Multi-valued associations generally require dedicated collection cache mappings. Conversely, a collection cache may store only entity IDs while each child entity is loaded from L2 or the database under its own policy.

**Enabling caching must be driven by access patterns and data traits**, rather than turning everything on and hoping Hibernate handles all invalidation cleanly.

## 5. Modifying a managed entity: the standard path

Consider a service updating a product's price:

```java
public void changePrice(
        EntityManager em,
        Long productId,
        BigDecimal newPrice
) {
    Product product = em.find(Product.class, productId);
    if (product == null) {
        throw new EntityNotFoundException("Product not found");
    }

    product.changePrice(newPrice);
    // No need to call merge because product is managed.
}
```

Assume this method runs inside a valid transaction.

### 5.1. At the L1 layer

`em.find` returns a managed entity. `changePrice` mutates the Java object inside the persistence context. Subsequent reads within **this same context** see the new price immediately on the same object:

```java
Product a = em.find(Product.class, 101L);
a.changePrice(new BigDecimal("120.00"));

Product b = em.find(Product.class, 101L);
System.out.println(a == b); // true
System.out.println(b.getPrice()); // 120.00
```

This is not "invalidate and re-fetch L1". The managed object itself was modified. Hibernate detects the change via dirty checking at flush time.

### 5.2. At the database and L2 layers

Within the transaction, Hibernate can emit SQL:

```sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
```

When the entity flushes and the transaction completes, Hibernate coordinates with the cache provider per the concurrency strategy so other transactions do not continue trusting stale state. With `READ_WRITE`, soft locks and post-transaction update/evict steps occur per strategy protocol.

Do not claim that **right on the `changePrice()` line** the L2 cache is already cleared. Hibernate still waits for flush/transaction completion and must account for rollbacks.

### 5.3. What happens if the transaction rolls back?

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("120.00"));

tx.rollback();
```

The database will not persist the rolled-back UPDATE. The cache concurrency strategy is responsible for preserving proper semantics when a transaction fails. However, the Java object inside the persistence context was already mutated in memory; continuing to use the same Session/EntityManager after rollback can be unsafe with respect to persistence state. Normally, end the unit of work and open a fresh context.

Never treat rollback as an automatic undo resetting all Java object fields back to prior values.

### 5.4. L2 eviction does not replace managed objects in L1

Suppose Session A read `Product` at price 100. Session B updates and commits price 120. L2 may be updated or invalidated. Yet Session A still holds the old `Product` object in L1:

```java
Product old = emA.find(Product.class, 101L);

// Session B updates and commits ...

Product same = emA.find(Product.class, 101L);
// Typically same == old; the object may still hold price 100.
```

L2 has no mechanism to push changes into managed objects across all open Sessions. To obtain fresh state as needed, Session A must call `refresh` or close and open a new persistence context, factoring in database transaction isolation.

This is a common source of "Hibernate cache didn't invalidate" complaints when the stale data actually resides in **L1**, not L2.

## 6. Flush, commit, and invalidation timing

### 6.1. Flush is not commit

`EntityManager.flush()` synchronizes modified state to the database inside the transaction. `commit()` finalizes the transaction.

```java
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("120.00"));

em.flush(); // SQL may have run, transaction is not yet committed.
tx.commit();
```

If the shared cache were publicly updated before commit is assured, other transactions could read state that later rolls back. Hence cache concurrency strategies use distinct transaction/locking synchronization mechanisms.

### 6.2. Why does the timeline matter?

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as Database
    participant C as Shared L2 Cache
    participant B as Session B

    A->>DB: Begin transaction
    A->>A: Change managed Product
    A->>DB: Flush UPDATE
    Note over C: Invalidation / soft lock per strategy
    A->>DB: Commit
    A->>C: Complete cache action after transaction
    B->>C: Load Product
    C-->>B: Valid state or cache miss
    B->>DB: SELECT if needed
```

This diagram shows the typical flow, without guaranteeing exact internal callback order for every cache provider. The vital invariant is never exposing uncommitted state in ways violating the concurrency strategy's consistency promise.

### 6.3. Relationship with isolation

Cache invalidation does not replace database transaction isolation. Under `REPEATABLE READ`, for example, an ongoing transaction may keep seeing an older snapshot even after another transaction commits. Under `READ COMMITTED`, new queries can observe newly committed values over time.

If you need "after I edit, the very next request anywhere in the cluster sees it immediately", you must account for commit visibility, replica lag, node propagation, and cache policy—not just call `evict`.

## 7. How does persisting a new entity affect the cache?

Creating a new product:

```java
Product product = new Product(/* sku, price, active ... */);
em.persist(product);
```

For a new entity, **no L2 entry exists yet for that ID to delete**. Hibernate can put the new entity's state into the cache per mapping and concurrency strategy after appropriate persistence/transaction completion.

More importantly, consider the **query cache**. An earlier query:

```hql
select p from Product p where p.active = true
```

cached a list of Product IDs before the new product was created. If the new Product is active, the old list is now missing an ID. Hibernate must mark the corresponding cached query result stale, even though the new Product never had an entry in the entity cache.

**ID-based entity caching** and **result-set query caching** follow different invalidation rules.

## 8. How does removing an entity affect the cache?

Deleting a managed entity:

```java
Product product = em.find(Product.class, productId);
if (product != null) {
    em.remove(product);
}
```

Hibernate coordinates the DELETE with that ID's entity cache entry and marks cached query results depending on that region/table invalid per query spaces. If the entity belonged to a cached collection association, collection membership may also need updating.

Do not conclude that "`remove` automatically clears every cache key containing Product's ID" in external systems. Hibernate only manages cache regions and dependencies it knows about; custom Redis/HTTP/CDN caches or DTO caches in other services require separate invalidation integration.

## 9. Changes via `merge` or cascades

### 9.1. `merge`

```java
Product detached = ...; // Loaded in a previous context.
detached.changePrice(new BigDecimal("120.00"));

Product managed = em.merge(detached);
```

`merge` copies detached state into a managed instance; Hibernate tracks the managed instance in the persistence context. If an UPDATE is needed, flush/transaction completion coordinates caches just like normal entity updates.

**Do not keep assuming the detached instance is managed.** The return value of `merge` is the managed instance to use going forward. Also, `merge` does not automatically detect conflicts against concurrent changes; use optimistic locking and business validation where needed.

### 9.2. Cascades

`CascadeType.PERSIST`, `MERGE`, or `REMOVE` can cause multiple entities to be inserted/updated/deleted. Hibernate handles each affected entity/collection region per known actions. Cascading is **ORM operation propagation**, not a blanket "invalidate the entire cache graph" command.

Modifying a parent might not touch a child's entity cache if the child's state did not change; however, collection membership and combined queries must still be evaluated separately.

## 10. Collection cache: relationship changes differ from entity changes

A cached `@OneToMany` or `@ManyToMany` does not depend only on parent/child scalar fields. It depends on **membership**.

For example, `Category#10` has Product IDs:

```text
Collection cache Category#10.products = [101, 102, 103]
```

If `Product#103` moves to `Category#20`, both collection caches may need updating/invalidation:

```text
Category#10.products: [101, 102]
Category#20.products: [..., 103]
```

Meanwhile, `Product#103`'s entity cache must also reflect the new category FK. These are **two distinct concerns**.

### 10.1. Update both sides of bidirectional associations

In our model, `Product.category` is the owning side holding the FK, while `Category.products` is the inverse side with `mappedBy`.

A helper can be written:

```java
public void moveProduct(Product product, Category nextCategory) {
    Category previous = product.getCategory();

    if (previous != null) {
        previous.getProducts().remove(product);
    }

    product.changeCategory(nextCategory);

    if (nextCategory != null) {
        nextCategory.getProducts().add(product);
    }
}
```

This is a conceptual helper; real domains should prevent duplicates and handle equality/identity during collection operations.

Calling only `product.changeCategory(nextCategory)` without syncing the inverse collection in memory leaves the in-Session Java graph inconsistent. Furthermore, depending on mapping/Hibernate version and how the owning side changes, invalidation of cached inverse collections **should not be assumed perfect** if Hibernate does not observe the collection mutation as expected.

When caching collections, test **additions, removals, owner changes, bulk FK updates, and `orphanRemoval`** using fresh Sessions after commit.

### 10.2. Collection caches typically store membership, not child state

A cached collection like `Category.products` can store a list of child IDs while `Product#101.price` lives in a separate entity cache. Changing `Product#101`'s price does not require dropping `Category#10`'s ID list, since membership did not change.

Conversely, changing the category FK alters membership even if every other scalar field on `Product` stays identical.

### 10.3. For `ManyToMany`

Modifying a join table affects membership on both sides depending on mapping. `@ManyToMany` can have separate collection caches for each association role. Optimization must consider join tables and collection regions, not just entity regions.

## 11. L2 concurrency strategies and invalidation

Hibernate supports multiple strategies when mapping entity/collection caches. Typical names:

- `READ_ONLY`
- `NONSTRICT_READ_WRITE`
- `READ_WRITE`
- `TRANSACTIONAL`

Each strategy carries **different consistency expectations** and cache provider requirements.

| Strategy | Suitable when | Relationship with data changes |
|---|---|---|
| `READ_ONLY` | Data is essentially immutable | Do not use for updating cached entities; updates may be unsupported or fail |
| `NONSTRICT_READ_WRITE` | Brief stale window is acceptable | Usually softer invalidation; stale reads possible under concurrency |
| `READ_WRITE` | Writes occur and stronger consistency per Hibernate cache protocol is desired | Coordinates soft-locks/updates/evictions with transactions; does not replace DB isolation |
| `TRANSACTIONAL` | Cache provider has corresponding transaction integration | Relies on transactional cache integration; requires matching stack/provider |

There is no single "strongest strategy always right for every system". `READ_WRITE` does not turn an ORM cache into a linearizable distributed store; `TRANSACTIONAL` only fits when both provider and transaction manager support it.

### 11.1. `READ_ONLY`: do not edit data frequently

```java
@Cache(usage = CacheConcurrencyStrategy.READ_ONLY)
@Entity
class CountryCode {
    // Standardized data, essentially unchanging.
}
```

If the application actually updates `CountryCode` daily, `READ_ONLY` is the wrong choice; never paper over it by catching and ignoring cache exceptions.

### 11.2. `NONSTRICT_READ_WRITE` and the stale window

This strategy suits rarely changing data where the business accepts a brief stale window. Do not use it for balances, inventory reservations, or access permissions requiring strict consistency without a complete consistency design.

### 11.3. `READ_WRITE` and soft locks

The `READ_WRITE` protocol can mark an entry undergoing modification so concurrent transactions do not trust stale state during the update. After transaction completion, the cache updates/evicts per provider/strategy rules.

Do not try to guess the exact millisecond a physical entry disappears solely from the strategy name; verify actual behavior.

### 11.4. `TRANSACTIONAL` requires compatible provider/transactions

Mapping `TRANSACTIONAL` does not turn a non-transactional local cache into a distributed transactional cache. If the provider configuration lacks support, Hibernate may reject the config or behave differently from expectations.

## 12. Optimistic locking with `@Version` complements, not replaces, cache invalidation

Our entity already has:

```java
@Version
private long version;
```

A regular update uses an optimistic check:

```sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
```

If two transactions edit from the same old version, one encounters an optimistic locking failure. This prevents lost updates at the entity level, yet **does not automatically handle all cache invalidations**.

Specifically:

- Bulk HQL `UPDATE`s usually **do not increment versions** under standard semantics.
- Raw JDBC outside Hibernate does not coordinate with L2 cache.
- Query results cache depends on result membership; checking `@Version` per entity does not reveal whether a newly inserted product matches a `WHERE` clause.
- Open Sessions holding old managed entities still suffer from L1 staleness.

Versioning and invalidation are two complementary defenses that should be designed together.

## 13. How is the query results cache invalidated?

Suppose the following query has caching enabled:

```java
List<Product> rows = session.createQuery(
        """
        select p
        from Product p
        where p.active = :active
        order by p.id
        """,
        Product.class
    )
    .setParameter("active", true)
    .setCacheable(true)
    .getResultList();
```

Hibernate must know which data a cached result depends on. It tracks **query spaces** (typically tied to involved tables) and **update timestamps** for modified spaces.

### 13.1. Illustrating query spaces

```text
Query: "active Products"
    dependency: products table/query space

Cached result: IDs [101, 104, 109]
    valid-as-of timestamp: T1

Transaction: UPDATE products ...
    query space "products" marked modified at T2

Next read:
    T2 is newer than cached result timestamp
    -> cached result cannot be used
    -> query re-executes
```

This is a logical model. Entry structures and version/time handling vary across Hibernate versions and cache providers. The crucial point is that **writing to dependent data marks cached results stale**, without necessarily deleting entries by individual key.

### 13.2. Not every query is invalidated

A query counting `Product` depends on query space `products`. An independent query on `CountryCode` can remain valid when `Product` changes. Accurate query-space detection matters more than assuming "any UPDATE clears the entire query cache".

### 13.3. Query cache does not hold only entity rows

Hibernate's query cache may store information to reconstruct results, such as entity IDs and scalar/tuple data, depending on query shape and Hibernate version. It is not a simple map from HQL to a `List<Product>` of identical managed Java objects.

When results contain entity IDs, Hibernate still resolves entity state via L1/L2/database. A query cache hit does not guarantee zero additional SELECTs.

### 13.4. Query caching can add overhead

If a query is invalidated constantly (`products` gets thousands of updates per minute), cached results are nearly always stale, causing misses and overhead. Do not enable query caching indiscriminately.

For queries on rapidly changing tables, consider:

- Not caching that query.
- Reducing write frequency or adopting a cache model matching your consistency contract.
- Using a separate read model or materialized view where appropriate.
- Measuring actual hit/miss/invalidation rates.

### 13.5. The update timestamps cache matters

Hibernate must retain update timestamps long enough to tell whether cached results are stale. Configuring cache providers with overly short TTLs/max-idle on the timestamps region can break query cache validity checks.

In query cache configurations, the timestamps region normally needs a policy preventing arbitrary expiration prior to cached query entries; consult the documentation for your Hibernate version and cache provider.

## 14. HQL bulk UPDATE/DELETE: a special exception

Updating via a managed entity:

```java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("120.00"));
```

differs fundamentally from bulk DML:

```java
int changed = em.createQuery(
        """
        update Product p
        set p.price = p.price * :factor
        where p.active = true
        """
    )
    .setParameter("factor", new BigDecimal("1.10"))
    .executeUpdate();
```

Bulk HQL updates/deletes execute directly in the database, **bypassing dirty checking and per-entity lifecycle state**, and do not invoke entity update/remove callbacks per instance.

### 14.1. Hibernate knows which query space changed

Because Hibernate parses the HQL mutation, it knows the target entity/table and runs bulk-operation cache cleanup to invalidate affected L2/query cache regions as detected.

However, **granularity can be broader than a single ID**: when executing `update Product ... where active=true`, Hibernate may not know every exact key modified before/after SQL, so it may evict entire corresponding regions rather than updating individual entries.

Never assume "bulk DML cleanly updates the exact cache entry of every Product matching WHERE". It may invalidate a wide enough region to avoid serving stale data.

### 14.2. The current persistence context is not automatically synced

Here is a major trap:

```java
Product product = em.find(Product.class, 101L);
BigDecimal before = product.getPrice();

em.createQuery(
        "update Product p set p.price = :price where p.id = :id"
    )
    .setParameter("price", new BigDecimal("120.00"))
    .setParameter("id", 101L)
    .executeUpdate();

System.out.println(product.getPrice());
// May still print the price prior to the bulk UPDATE.
```

Bulk updates do not mutate managed Java objects. L2/query cache invalidation **does not automatically update fields on `product` in L1**.

### 14.3. Controlled bulk mutation workflow

```java
public int changeActiveProductsPrice(
        Session session,
        BigDecimal factor
) {
    // Handle pending managed entity changes before bulk DML.
    session.flush();

    int affected = session.createMutationQuery(
            """
            update Product p
            set p.price = p.price * :factor
            where p.active = true
            """
        )
        .setParameter("factor", factor)
        .executeUpdate();

    // Prevent subsequent reads in the same Session from using stale state.
    session.clear();

    return affected;
}
```

This snippet must run inside a caller-managed transaction; `flush` and `clear` do not commit. Only call `clear` when detaching all managed entities is safe for the business flow. If the context holds critical uncommitted state or references held elsewhere, isolate the bulk mutation in its own transaction/Session.

### 14.4. Bulk UPDATE and `@Version`

Under standard HQL bulk update rules, the version column is not incremented automatically like entity dirty checking. Hibernate offers specialized `update versioned` syntax in supporting versions, though it is an extension with version-type restrictions.

If optimistic locking is critical, avoid bulk updates unless version semantics and stale managed entities are explicitly handled.

### 14.5. Bulk DELETE

```java
int deleted = em.createQuery(
        "delete from Product p where p.active = false"
    )
    .executeUpdate();
```

Bulk DELETE also bypasses per-entity ORM lifecycles/cascades; database FK constraints may block the statement or trigger `ON DELETE` behavior. Hibernate can invalidate affected entity cache regions, yet the application must handle collection associations, orphan logic, and query results.

Never treat bulk DELETE as a transparent drop-in replacement for calling `em.remove` per entity.

## 15. Native SQL via Hibernate: affected data regions must be identified

HQL UPDATE:

```hql
update Product p set p.active = false where p.id = :id
```

gives Hibernate `Product` entity metadata. With native SQL:

```java
session.createNativeMutationQuery(
        "update products set active = false where id = :id"
    )
    .setParameter("id", productId)
    .executeUpdate();
```

Native SQL is schema-level text. Hibernate cannot always infer precisely **which query spaces, entity regions, or collection regions** were modified.

### 15.1. Hibernate may invalidate overly broadly

Depending on API/Hibernate version and whether synchronization is declared, native mutations lacking affected-entity info can trigger broad invalidation, even clearing wide L2 cache areas. This conservative choice avoids stale data at the cost of hit rates.

Never promise native SQL "invalidates nothing" or "invalidates only a single Product entry" across all configurations.

### 15.2. Declaring synchronized query spaces/entity classes where supported

Hibernate `NativeQuery` offers APIs to declare query spaces/entity mappings to synchronize, for example:

```java
import org.hibernate.query.NativeQuery;

NativeQuery<?> query = session.createNativeQuery(
        "update products set active = false where id = :id"
    );

query.addSynchronizedEntityClass(Product.class);
query.setParameter("id", productId);
int affected = query.executeUpdate();
```

Depending on version, `addSynchronizedQuerySpace("products")` overloads and dedicated native mutation APIs exist. The goal is informing Hibernate which data the SQL touches so it manages related flushes and invalidation without overly broad clearing.

**Warning:** synchronized query spaces are Hibernate-specific metadata. Declaring the wrong tables or omitting related associations can yield stale cache results. When SQL triggers touch additional tables, account for those side effects rather than blindly listing only the table named after `UPDATE`.

### 15.3. Native SELECTs also involve query cache

A native SELECT using the query cache needs accurate query spaces so Hibernate knows when cached results turn stale. If Hibernate does not know which tables the native SELECT reads, add appropriate synchronization/affected spaces. Omitting them lets cached queries stay valid too long.

### 15.4. After a native mutation, L1 can still be stale

Even when native SQL runs through the same `Session`, previously managed entities will not have their fields updated. After mutation, use `refresh` or `clear`/open a new context as appropriate.

### 15.5. Calling JDBC via `doWork` or a direct connection

```java
session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
            "update products set active = false where id = ?"
    )) {
        ps.setLong(1, productId);
        ps.executeUpdate();
    }
});
```

Because SQL runs directly inside a JDBC callback, Hibernate does not necessarily receive semantic mutation events to update cache regions or query timestamps. You must **actively coordinate invalidation** if changes affect Hibernate-managed caches.

Safe steps depend on the use case:

- Prefer HQL/managed entity updates when feasible.
- If JDBC is mandatory, explicitly list affected tables/entities/collections.
- Pick a safe eviction scope across L2/query caches.
- Ensure transaction lifecycles and eviction timing align.
- Close or refresh persistence contexts holding old state.

## 16. Changes outside Hibernate: the database does not notify the ORM cache

Some modifications bypass Hibernate altogether:

- Migration scripts or DBAs executing SQL directly.
- ETL jobs, CDC consumers, stored procedures.
- Other applications writing to the same tables.
- Triggers updating auxiliary tables.
- Services using JDBC/jOOQ or another driver.
- Data replication/restoration outside the `SessionFactory` lifecycle.

If Hibernate does not see the mutation and the cache provider lacks a synchronized integration, L2/query caches can hold stale data.

### 16.1. Example: a trigger updating another table

```text
Hibernate UPDATE products
      |
      v
Database trigger UPDATE product_summary
      |
      v
Hibernate knows products changed
but does not automatically know the trigger modified product_summary.
```

If the application caches entities, reports, or queries depending on `product_summary`, design additional invalidation or avoid caching that data.

### 16.2. Architectural options

- **A single unified write path** through ORM/HQL with explicit dependency tracking.
- **Explicit evict/invalidate** after external writes aligned with events or transaction boundaries.
- **Short TTLs** if the business accepts eventual consistency; TTL never replaces guaranteed post-commit fresh reads.
- **Distributed cache provider** supporting cross-node invalidation/replication.
- **Skip caching** tables/associations frequently modified out-of-ORM when consistency is hard to enforce.
- **Outbox/event-driven invalidation** when multiple services manage data; account for retries/idempotency, message lag, and eventual consistency.

If strong consistency is required, asynchronous events with latency cannot guarantee "every node sees the new price right after commit".

## 17. Eviction APIs: clearing the right cache layer

Hibernate/JPA expose cache management APIs, but you must distinguish scopes.

### 17.1. JPA Cache API for L2

```java
jakarta.persistence.Cache cache =
        entityManagerFactory.getCache();

cache.evict(Product.class, productId); // Single entity key in L2.
cache.evict(Product.class);            // Product entity region.
cache.evictAll();                      // Shared cache scope defined by API.
```

`entityManagerFactory.getCache()` operates on the provider's shared cache and **does not automatically clear managed objects in open EntityManagers**.

### 17.2. Hibernate Cache API

```java
SessionFactory sessionFactory =
        entityManagerFactory.unwrap(SessionFactory.class);

org.hibernate.Cache cache = sessionFactory.getCache();

cache.evictEntityData(Product.class, productId);
cache.evictEntityData(Product.class);
cache.evictCollectionData("com.example.catalog.Category.products");
cache.evictQueryRegions();
```

These APIs illustrate Hibernate 6; region names/signatures and methods can vary across versions. Collection roles are typically the declaring entity's FQN plus property name. Query cache regions are distinct from entity/collection regions.

**A very common mistake:** calling `evictEntityData(Product.class, 101L)` while forgetting cached collection memberships or query results depending on the `Product` table. Subsequent query cache reads may still require invalidation; never conclude "evicting one entity key suffices for every consumer".

### 17.3. Do not overuse `evictAll`

`cache.evictAll()` or evicting all regions can serve as recovery after massive external bulk updates, yet it destroys hit rates and triggers sudden DB read spikes.

Prefer narrow scopes **only when dependencies are fully known**; if uncertain, a broader scope may be needed for correctness. Measure the impact of simultaneous cache misses (cache stampede).

### 17.4. Eviction timing with transactions

If an app manually evicts the shared cache **before transaction commit**, another request can re-cache the old committed value while the transaction is still uncommitted, leaving a stale entry after commit unless another invalidation follows.

For application-managed eviction around JDBC/external writes, design invalidation timing carefully (typically post-successful commit or via transaction-synchronized callbacks) alongside race guards. Calling evict right after a SQL call is not always safe under concurrency.

## 18. `refresh`, `clear`, and `detach`: fixing L1 does not fix L2

### 18.1. `refresh`: reload the state of a managed entity

```java
Product product = em.find(Product.class, productId);

// Valid change committed by another transaction.
em.refresh(product);

System.out.println(product.getPrice());
```

`refresh` instructs the provider to resynchronize a managed entity's state with the database per API semantics. Before calling it, inspect unflushed state in the context: `refresh` can overwrite in-memory Java changes.

`refresh` does not invalidate cached query results or collection regions. Cascade refresh/fetch behavior on associations depends on mapping/provider.

### 18.2. `clear`: drop all managed state in the context

```java
em.clear();
Product reloaded = em.find(Product.class, productId);
```

`clear` detaches entities in L1. Yet the subsequent `find` can still pull state from L2 if the L2 entry became stale due to a write outside Hibernate.

**`clear` does not evict L2.** If the staleness lies in the shared cache, `clear` alone is insufficient.

### 18.3. `detach`: remove one entity from L1

```java
Product product = em.find(Product.class, productId);
em.detach(product);
```

The variable `product` remains a Java object, no longer managed; to read fresh state, reload the entity properly. `detach` does not clear the shared cache.

### 18.4. Evict L2: does not change L1 object state

```java
emf.getCache().evict(Product.class, productId);
```

If `em` still manages the old `Product#101`, `em.find(Product.class, 101L)` typically returns the same old object. To update that object's state, call `refresh` or open a new context.

### 18.5. Selection table

| Goal | API / approach | Layer affected |
|---|---|---|
| Re-read state of one managed entity | `em.refresh(entity)` | Entity in L1, database per refresh semantics |
| Drop all managed entities in Session | `em.clear()` | L1 |
| Drop one managed entity | `em.detach(entity)` | L1 |
| Drop one cached entity key | `emf.getCache().evict(Entity.class, id)` | L2 entity |
| Drop entire entity region | `sessionFactory.getCache().evictEntityData(Entity.class)` | L2 entity region |
| Drop a collection region | `evictCollectionData(role)` | L2 collection region |
| Drop query result regions | `evictQueryRegions()` | Query cache |
| Sync ORM cache after external JDBC | Evict affected L2/query regions at right timing and refresh L1 | Potentially multiple layers |

### 18.6. Why isolate transactions?

If one service simultaneously holds many managed entities, runs bulk HQL updates, executes raw JDBC, and caches query results, cleaning state cleanly becomes error-prone. One design approach is placing bulk mutations in a separate transaction/Session without carrying managed graphs across the operation. When read-your-writes is needed, use crisp units of work and deliberate refreshes.

## 19. Natural-id caches also need invalidation

Hibernate supports natural identifiers, such as a business SKU key:

```java
@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
@NaturalIdCache
public class Product {

    @Id
    private Long id;

    @NaturalId(mutable = true)
    private String sku;

    // ...
}
```

This mapping is an **isolated illustration** of natural-id caching (not meant to be merged verbatim with the earlier `Product` entity). It requires `org.hibernate.annotations.NaturalId`, `NaturalIdCache`, and appropriate mapping/DDL uniqueness.

The natural-id cache can store the mapping:

```text
SKU-OLD -> Product#101
```

If SKU changes to `SKU-NEW`, Hibernate must ensure the old natural-id mapping stops pointing to the wrong entity and the new mapping is handled properly. With `@NaturalId(mutable = true)` and updates via standard ORM mechanisms, Hibernate handles natural-id synchronization/caching.

However:

- Not every natural ID should be mutable; immutable business keys are far easier to manage.
- Bulk HQL updates or raw JDBC may fail to sync natural-id state in managed entities.
- When the natural-id cache is stale due to external SQL, evicting only the entity cache may be insufficient; check the natural-id cache region.
- Having a natural-id cache does not eliminate the need for a database unique constraint.

For immutable natural IDs, altering the column via raw SQL violates a foundational mapping assumption.

## 20. Multi-node caches: what Hibernate knows in one JVM is not enough for the cluster

A system with multiple application instances:

```text
                   Database
                   /      \
                Node A    Node B
                L2 A      L2 B
```

If each node runs an **independent local cache** without synchronization, Hibernate on Node A updates Node A's L2 while Node B keeps stale state.

### 20.1. Shared cache providers and cluster invalidation

Some providers support distributed/replicated caches, invalidation messages, or transactional cache integration. You must explicitly configure topology, region factory, transport, serialization, cache keys, and transaction semantics.

Never treat the fact that two nodes share **the same `@Cache` annotation** as proof they share state or automatically receive invalidation messages.

### 20.2. Cache keys must distinguish tenants

In multi-tenant applications, identical entity IDs can exist across different tenants. Cache keys must be configured properly with tenant identifiers by Hibernate/provider; never build custom caches keyed solely by `id` for multi-tenant data.

Incorrect tenant invalidation hurts hit rates; incorrect tenant reads are far worse because they leak data. Test tenant isolation across L1/L2 and query caches.

### 20.3. Node restarts and cache warm-up

After a restart or broad eviction, miss rates spike and database load can jump abruptly. Warm-up, rate limiting, or bounded entry/TTL limits may help. However, warm-up never replaces consistency policies; only preload authorized, valid state.

## 21. Common anti-patterns

### 21.1. Clearing the query cache on every managed update

When Hibernate already tracks changes and query spaces properly, calling `evictQueryRegions()` after every `persist()` only degrades hit rates. Only evict manually when justified—such as native/externally managed writes or confirmed cache bugs.

### 21.2. Believing `@Cacheable` automatically syncs the cache with the database

`@Cacheable` does not make the database push every SQL change into Hibernate. Hibernate manages changes it knows about; external actors require integration.

### 21.3. Marking frequently repriced entities as `READ_ONLY`

Using `READ_ONLY` to try accelerating a frequently updated entity violates the contract. Switch strategies or do not cache that entity.

### 21.4. Keeping Sessions open across multiple requests

Sessions retain state in L1; when users keep a screen open for minutes, stale managed entities may miss updates from other requests. Keep transactions/units of work short and avoid long-lived sessions.

### 21.5. Calling `clear` to "reset all Hibernate caches"

`em.clear()` only clears L1. Shared L2/query caches remain intact. Do not confuse it with `emf.getCache().evictAll()`.

### 21.6. Using `@Version` to fix all stale reads

`@Version` provides optimistic locking for writes; it does not invalidate query caches after raw external SQL or instantaneously update managed objects in other Sessions.

### 21.7. Invalidating only one Product key after inserting a Product

A new `Product` can alter "top products" or "active product count" queries even though no existing Product ID was modified. Query cache dependencies are what matter.

### 21.8. Mutating the inverse collection while forgetting the owning side

Calling `category.getProducts().add(product)` without setting `product.category` can leave the FK unchanged. Learners often blame a stale cache when in reality **the database relation was never updated**. Inspect SQL and mappings before blaming the cache.

### 21.9. Evicting caches right before commit under concurrency

Another thread can re-read old database values and re-cache them before the write transaction commits. Design transaction-aware invalidation rather than simply "evicting as early as possible".

### 21.10. Assuming query cache hits mean zero SQL

The query cache can store entity identifiers; resolving entity state may still need SELECTs. Measure L2 and query cache statistics separately.

## 22. Observing invalidation via Hibernate Statistics

### 22.1. Enabling statistics in test environments

```properties
hibernate.generate_statistics=true
```

When needed:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf = emf.unwrap(SessionFactory.class);
Statistics statistics = sf.getStatistics();

statistics.setStatisticsEnabled(true);
statistics.clear();
```

Run a read → update → commit → read-in-another-Session workload, then print statistics:

```java
System.out.println("L2 hits: "
        + statistics.getSecondLevelCacheHitCount());
System.out.println("L2 misses: "
        + statistics.getSecondLevelCacheMissCount());
System.out.println("L2 puts: "
        + statistics.getSecondLevelCachePutCount());

System.out.println("Query cache hits: "
        + statistics.getQueryCacheHitCount());
System.out.println("Query cache misses: "
        + statistics.getQueryCacheMissCount());
System.out.println("Query cache puts: "
        + statistics.getQueryCachePutCount());
```

Example statistics APIs correspond to Hibernate 6.x; certain metrics, region statistics, and log categories vary by version. Check Javadocs for your deployed release.

### 22.2. Statistics are not a global source of truth

Increased L2 misses after an update **can** indicate the cache entry was invalidated. Yet misses can also stem from unwarmed regions, TTL eviction, cache capacity, mismatched keys/tenants, or noise from concurrent requests.

To diagnose root causes, combine:

- SQL logging (in environments without sensitive data).
- Hibernate Statistics under isolated workloads.
- Datasource/JDBC proxies to count actual SELECTs.
- Cache provider metrics: hits/misses/evictions, region size, replication.
- Mutation timestamps/events per transaction and node.
- Reads tested in a **new EntityManager** to eliminate L1 noise.

Never infer invalidation from a single counter alone.

### 22.3. Observing the query cache across two reads

```java
try (Session session = sf.openSession()) {
    session.createQuery(
            "from Product p where p.active = true order by p.id",
            Product.class
        )
        .setCacheable(true)
        .getResultList();
}

try (Session session = sf.openSession()) {
    session.createQuery(
            "from Product p where p.active = true order by p.id",
            Product.class
        )
        .setCacheable(true)
        .getResultList();
}
```

When properly configured and data is unchanged, the second read can produce a query cache hit. After a transaction updates active status or inserts/deletes a `Product`, the old query result must be evaluated as stale by query spaces; verify in a new Session to observe the miss and fresh results.

Never assume every provider always produces a cache hit merely because two HQL strings match; keys, hints, pagination, cache policies, and intervening transactions all matter.

## 23. Integration tests for changes through Hibernate

### 23.1. Testing entity cache on price change

A solid scenario:

1. Create `Product#101` and commit.
2. Open Session A, read `Product#101` to warm L2; close Session A.
3. Open Session B, read `Product#101`, change price via managed entity, commit; close Session B.
4. Open Session C, read `Product#101`, and verify the new price.
5. Inspect L2 hits/misses/puts and SQL rather than reading back in Session B.

Crucial note: the primary requirement is **never returning stale state after commit per strategy/provider consistency contract**, not necessarily observing a specific eviction count.

### 23.2. Testing query cache after INSERT

1. Run cacheable `active=true` query; record ID list.
2. Create a new active `Product`, commit.
3. Open a new Session, re-run the same query/parameters.
4. Confirm the list includes the new `Product`.
5. Observe query cache invalidation/miss.

### 23.3. Testing query cache after DELETE

1. Warm the "active products" query.
2. Delete an active `Product` via `em.remove` and commit.
3. Re-run the query in a new Session.
4. Confirm the deleted `Product` is absent from results.

### 23.4. Testing collection cache when changing category

1. Warm `Category#10.products` and `Category#20.products`.
2. In a new transaction, move a `Product` from `Category#10` to `#20` syncing both sides.
3. Commit, open another Session, and reload both collections.
4. Confirm membership is accurate.
5. If using bulk FK updates instead of ORM relationship updates, also test clearing L1 and appropriate region eviction/cleanup.

### 23.5. Testing bulk HQL and L1 staleness

1. Load `Product` into Session A.
2. In the same Session A, run a bulk HQL UPDATE on `Product`.
3. Verify the managed object may still hold old state.
4. Call `refresh` or `clear` then reload, confirming the new price.
5. A fresh Session B must see the correct committed state after the transaction.

### 23.6. Testing JDBC outside Hibernate

1. Warm entity L2 and query cache.
2. Run a SQL UPDATE via a JDBC connection without notifying Hibernate.
3. Open a new Session and observe potentially stale results.
4. Add transaction-aware eviction and repeat.
5. In multi-node setups, test on another node to verify propagation.

These scenarios verify cache layer responsibilities; they do not replace dedicated concurrency/transaction isolation tests.

## 24. Real-world scenario: ERP updating prices

Suppose `Product` is L2-cached in an e-commerce app. An ERP job runs direct SQL every 5 minutes to update prices.

**Scenario A:** The job updates via Spring/JPA managed entities within the same Hibernate `SessionFactory`. Hibernate sees the entity updates; the cache provider and query spaces coordinate per strategy.

**Scenario B:** The job runs raw JDBC on an independent connection. Hibernate does not necessarily know which Products changed; caches can go stale. You need event/invalidation or to stop L2-caching prices.

**Scenario C:** The job updates via bulk HQL. Hibernate knows the target `Product` and can invalidate related regions; however, open Sessions holding managed `Product` instances can still go stale and entity callbacks are skipped.

**Scenario D:** The job sends "new price" messages to multiple nodes. This achieves eventual consistency if messages incur lag. Define freshness SLAs and handle dropped or out-of-order messages.

If prices change often and immediate accuracy is vital, a long cache TTL—even with a high hit rate—may be unsuitable. Never trade away correctness for read speed without explicit business sign-off.

## 25. Quick decision table

| Change or symptom | Does Hibernate know about the change? | Layers at risk of staleness | Remedy |
|---|---|---|---|
| Edit scalar on managed entity | Usually yes | L2/query result mid-transaction; L1 in other Sessions | Let ORM handle per strategy; other Sessions need lifecycle/refresh |
| Persist new `Product` | Yes | Query results and related collections | Invalidation via query spaces; verify membership |
| `em.remove(Product)` | Yes | Entity L2, query results, collections | ORM removal and cache coordination |
| Move FK between two Categories | Yes for owning-side mutation; inverse collection depends on update method | Entity/collection cache and L1 graph | Sync both sides, test collection membership |
| HQL bulk UPDATE/DELETE | Knows target query spaces | L1 managed objects; L2/query regions | Bulk cache cleanup + context-appropriate `clear`/`refresh` |
| Native SQL via Session | Sees SQL, though dependencies may be unclear | L1/L2/query cache | Declare synchronized spaces, verify invalidation |
| Raw JDBC `doWork` | No automatic semantic mutation tracking | L1/L2/query cache | Manual invalidation with proper timing |
| DBA/ETL/trigger updates | Usually no | L2/query cache across nodes | Event-driven invalidation or avoid caching |
| `em.clear()` yet still reads stale price | Clear affects only L1 | L2/shared cache | Check external writes, evict L2 as needed |
| `evictEntityData(id)` yet query still wrong | Removed only entity key | Query cache / collections | Check query spaces, query/collection eviction |
| Node A accurate, Node B stale | Cluster cache sync issue | L2/query on Node B | Check provider, topology, invalidation transport |

## 26. Practice exercises

**Exercise 1 — Distinguishing L1 and L2.** Open two EntityManagers; the first reads `Product`, the second updates and commits. Read again in the first EntityManager, then `refresh` and compare.

**Exercise 2 — `@Cache READ_WRITE`.** Enable L2 for `Product` and write a read-update-read test across three separate Sessions. Observe hits/misses and SQL.

**Exercise 3 — Query cache INSERT.** Cache a query finding active products, insert a new active product, commit, then re-run the query in a new Session.

**Exercise 4 — Query cache DELETE.** Warm a query for Products by category, delete a Product, and verify the updated query result.

**Exercise 5 — Collection cache.** Cache `Category.products`, move a Product between two categories using an association-syncing helper; verify membership after commit.

**Exercise 6 — Bulk HQL UPDATE.** Load a managed entity, then run a bulk UPDATE in the same Session. Explain why managed state remains old and how to resolve it.

**Exercise 7 — `READ_ONLY`.** Configure an immutable entity with `READ_ONLY`, attempt an update in a test, and record provider failures/semantics.

**Exercise 8 — Out-of-ORM JDBC.** Modify a column directly with JDBC, observe cache staleness; add targeted eviction with proper transaction timing.

**Exercise 9 — Native synchronization.** Use `NativeQuery` declaring synchronized entity/query spaces; compare invalidation scopes and results against omitting synchronization.

**Exercise 10 — Natural ID.** Cache SKU natural IDs, mutate a mutable SKU via a managed entity, and test lookups by old and new SKUs.

**Exercise 11 — Multi-node.** Run two instances with local or clustered caches; update from Node A, read from Node B, and verify the consistency promise.

**Exercise 12 — Rollback.** Within a transaction, change `Product` price, flush, then roll back. In a new Session, verify both database and cached state reflect the rollback cleanly.

**Exercise 13 — Query plan cache.** Distinguish invalidating query results from HQL still reusing a compiled query plan.

**Exercise 14 — TTL and external writes.** Lower L2 TTL in a test environment to observe the stale window; explain why TTL cannot replace post-commit invalidation for strong consistency.

## 27. Self-check questions

**1. Where does the L1 cache live?**

Inside each `Session`/`EntityManager`; it is not a shared cache across requests.

**2. What is the L2 cache?**

A shared cache managed by `SessionFactory`/provider that can store entity, collection, or natural-id data when configured.

**3. How does the query cache differ from the L2 entity cache?**

The query cache holds results of cache-enabled queries; the entity cache holds entity state by identifier. Cached results can go stale when a new entity matches the `WHERE` clause even if no existing entity entry changed.

**4. Does modifying a managed entity delete it from L1?**

No. The managed object holds the new state in the same context; dirty checking/flush coordinates database and cache updates.

**5. Does evicting L2 update managed objects in other open Sessions?**

No. Existing managed objects in L1 can still keep old state; use lifecycle boundaries or `refresh` when needed.

**6. Is `flush` the same as `commit`?**

No. `flush` pushes SQL within the transaction; `commit` completes the transaction.

**7. Does an HQL bulk UPDATE synchronize managed entities in L1?**

No. It bypasses per-entity dirty checking, so `clear`/`refresh` may be needed.

**8. Does Hibernate know about SQL executed by another application?**

Not by default. You need invalidation integration, an appropriate shared provider, or a no-cache policy.

**9. What problem do query spaces / update timestamps solve?**

They determine whether cached query results remain valid after involved tables/spaces are modified.

**10. Does `@Version` replace cache invalidation?**

No. It handles optimistic locking for entity writes; cache/query/result consistency has separate requirements.

**11. Does `em.clear()` evict L2?**

No. It only detaches entities in the current persistence context.

**12. Why is `READ_ONLY` unsuitable for frequently changing prices?**

Because the strategy assumes cached entities are immutable; updates lie outside its contract.

**13. When should you manually evict query regions?**

When Hibernate cannot detect mutations/query dependencies or as part of a deliberate invalidation flow—not after every managed update.

**14. Why might Node B still read stale data after Node A commits?**

Possible causes include unsynchronized local caches, delayed/lost invalidation messages, long-lived L1 contexts, DB replica lag, or transaction isolation.

## 28. Takeaways

- **Cache invalidation** ensures stale data is no longer served; this can occur via eviction, updates, soft-locking, or logical timestamp validation.
- L1 belongs to `Session`; L2 belongs to `SessionFactory`; the query cache holds results of cacheable queries. Each layer has its own staleness and invalidation mechanics.
- Entity modifications via `persist`/dirty checking/`remove` are generally tracked by Hibernate and coordinated with L2/query caches upon flush/commit.
- HQL bulk DML can invalidate L2/query regions yet **does not update managed objects already in L1**.
- Native SQL and raw JDBC require close attention to affected query spaces, eviction scopes, and transaction timing.
- Collection caches depend on membership; changing an FK/association differs from editing a scalar field.
- `READ_ONLY`, `NONSTRICT_READ_WRITE`, `READ_WRITE`, and `TRANSACTIONAL` carry different consistency contracts; choose based on data requirements.
- `@Version` complements optimistic locking, without replacing Query Cache invalidation or cluster synchronization.
- `refresh`/`clear` act on L1; `evictEntityData`/`evictCollectionData`/`evictQueryRegions` act on shared caches.
- External changes (DBAs, ETLs, triggers, other services) are not tracked automatically by Hibernate; design event/invalidation architectures or avoid caching.
- Verify with fresh Sessions, clear transactions, and Hibernate Statistics/JDBC/cache-provider metrics; SQL logs alone do not prove all cache regions are synchronized.

### References

- [Hibernate ORM 6.6 User Guide — Caching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#caching)
- [Hibernate ORM 6.6 User Guide — Query Cache](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#caching-query)
- [Hibernate ORM 6.6 User Guide — Bulk update and delete](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#batch-bulk-hql)
- [Hibernate ORM 6.6 JavaDoc — Cache API](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/Cache.html)
- [Hibernate ORM 6.6 JavaDoc — Statistics](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/stat/Statistics.html)
- [Hibernate ORM 6.6 JavaDoc — NativeQuery](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/query/NativeQuery.html)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
