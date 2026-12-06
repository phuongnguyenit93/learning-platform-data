# Handling Stale Data When Another Source Updates the Database Directly

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Caching

In a JPA system, the application is not always the sole writer of data. An admin tool may run SQL directly, an ETL job may perform bulk updates, another service may write via JDBC, or a stored procedure may alter record state. Those changes are persisted by the database yet **do not automatically synchronize Java entities currently managed in a persistence context**; depending on caches and providers, subsequent transactions also risk reading stale state.

Example: the application loads Product#42 with price 100,000 VND. Another job executes:

~~~sql
UPDATE products
SET price = 120000.00
WHERE id = 42;
~~~

The job committed. The application still holds a managed Product object:

~~~java
Product product = em.find(Product.class, 42L);
// product.getPrice() may still be 100000.00.
~~~

Calling `em.find` again **does not necessarily re-query the database**: the first-level cache can return the exact old instance. If the application also has **second-level cache** enabled, even a fresh EntityManager may receive state from an uninvalidated cache. And if a **query cache** is in use, cached query results can likewise go stale when external sources emit no change signals.

This lesson focuses on identifying, explaining, and handling scenarios where **another source updates the database directly** without JPA observing it automatically, covering:

- Distinguishing **database state**, **first-level cache**, **second-level cache**, and **query cache**;
- Choosing properly among **refresh, clear, detach, evict**, or a **fresh persistence context**;
- Bypassing/refreshing shared cache using **standard JPA cache hints** when appropriate;
- Avoiding confusion between **cache staleness** and **transaction isolation/snapshot visibility**;
- Preventing **lost updates** when external SQL fails to update **@Version**;
- Designing invalidation, TTL, CDC/events, or versioning contracts across multiple services;
- Testing with two database sessions/transactions and multiple persistence contexts.

**Guiding principle:** Caching saves queries, yet correctness must be engineered at read/write boundaries. You cannot assume an external SQL UPDATE will automatically refresh every entity sitting in RAM.

## 1. One Record Can Have Multiple Copies in the System

As data flows through JPA and cache layers, multiple logical copies of Product#42 can exist:

~~~text
                       External Source
                 (SQL / JDBC / ETL / service)
                            |
                            | UPDATE + COMMIT
                            v
                    +---------------+
                    |   DATABASE    |
                    | Product#42    |
                    | price=120000  |
                    +---------------+
                            ^
                            |
                  JDBC SQL / JPA provider
                            |
              +-------------+-------------+
              |                           |
     +-----------------+       +---------------------+
     | Shared/L2 cache |       | Query result cache  |
     | Product#42      |       | IDs/results of      |
     | price=100000?   |       | an old query?       |
     +-----------------+       +---------------------+
              ^
              |
     +---------------------+
     | EntityManager A     |
     | Persistence context |
     | Product#42 managed  |
     | price=100000        |
     +---------------------+
              ^
              |
       Service / Controller
~~~

Not every project enables L2 or query caches; the **first-level cache/persistence context** is fundamental to JPA whenever EntityManager is used. Consequently, stale data can occur **even with zero Redis or Hibernate second-level caching enabled**.

### 1.1. Four Concepts to Distinguish

| Component | Scope | Can Retain Stale Data After External SQL? | Primary Mitigation |
|---|---|---|---|
| Database row | Committed data source | Can read old snapshot due to isolation/replica lag | Fresh transaction, inspect isolation/replica |
| Persistence context / L1 | One EntityManager/context | **Yes**, managed entity does not auto-refresh | `em.refresh`, `em.clear`, `em.detach`, fresh context |
| Shared second-level cache / L2 | EntityManagerFactory/provider, sometimes across nodes via cache backend | **Yes**, external writer does not auto-trigger provider invalidation | `emf.getCache().evict`, cache policy/invalidation |
| Query cache | Provider-dependent, typically stores ID sets/query results | **Yes**, when changes bypass invalidation mechanisms | Provider-specific query cache eviction/TTL |

**No single portable call guarantees refreshing all four layers simultaneously across every DB/provider/cache/cluster.** Handle the layer at fault and ensure transactions see fresh data.

### 1.2. "Committed" Does Not Mean "Immediately Visible to Every Reader"

After an external job COMMITs:
- A new transaction reading from the primary DB under appropriate isolation can usually see the new state;
- An ongoing transaction holding a snapshot under REPEATABLE READ/SNAPSHOT may continue seeing earlier data;
- An EntityManager holding an old managed instance can return the old price even though the DB committed;
- L2/caches on other nodes may not have received invalidation yet;
- A read replica may trail behind primary due to replication lag.

Thus "the DB updated yet JPA is still old" requires investigating **where reads come from, inside which transaction, and through which cache**.

### 1.3. Common Direct-Update Sources

- Admin scripts run via psql, SSMS, SQL Developer;
- Batch migrations/repairs via JDBC;
- ETL jobs or data warehouse syncs;
- Another microservice writing to the same database;
- Stored procedures, triggers, or scheduled DB jobs;
- Native SQL or JPQL bulk DML sent by the application itself;
- External importers, replication/synchronization processes;
- Operational hotfix tools.

**All of them must follow a consistent cache invalidation and versioning policy** if JPA read paths need to observe changes immediately or within a defined bound.

## 2. Example Model: Product with Version and Price

We use a `Product` entity throughout this lesson's examples.

### 2.1. Product Entity

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, unique = true, length = 64)
    private String sku;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected Product() {}

    public Product(String sku, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        changePrice(price);
        this.active = true;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null
                || nextPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price cannot be negative"
            );
        }
        this.price = nextPrice;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

Mapping uses Jakarta Persistence (**jakarta.persistence**). In legacy JPA applications using the `javax.persistence` namespace, imports and hint keys must match the provider/framework version.

**@Version** is an optimistic concurrency token. It does not auto-refresh Product when external SQL updates the database and does not auto-increment if external SQL only modifies price.

### 2.2. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL UNIQUE,
    price NUMERIC(19, 2) NOT NULL
        CHECK (price >= 0),
    active BOOLEAN NOT NULL
);
~~~

Schema is illustrative. In deployment, DDL/version initialization must match the JPA provider and migration system; do not assume every provider starts `@Version` at the same number.

### 2.3. Sample Data

Suppose initially:

| ID | SKU | Price | Active | Version |
|---:|---|---:|---|---:|
| 42 | KB-001 | 100000.00 | true | 7 |
| 43 | MS-002 | 250000.00 | true | 4 |
| 44 | HD-003 | 900000.00 | false | 2 |

EntityManager A has already read Product#42 and keeps it managed at **price=100000.00, version=7**.

SQL writer B updates Product#42's price to **120000.00** and commits. The question is not merely "which price is right"—clearly the database recorded the new price—but **when, at which layer, and how A is allowed to observe the new price**.

## 3. First-Level Cache: An Often-Overlooked Source of Stale Data

In JPA, each persistence context stores managed entities and maintains an identity map for them.

~~~java
Product first = em.find(Product.class, 42L);
Product second = em.find(Product.class, 42L);

System.out.println(first == second); // true
~~~

Within the same persistence context, two `find` calls for the same entity identity usually return **the same Java instance**. This enables dirty checking and identity consistency, yet has consequences when external SQL alters the row.

### 3.1. Stale Object Scenario

~~~java
Product product = em.find(Product.class, 42L);

// At this moment:
// product.getPrice() = 100000.00

// Another connection:
// UPDATE products SET price=120000.00 WHERE id=42;
// COMMIT;

Product again = em.find(Product.class, 42L);

System.out.println(again == product); // true
System.out.println(again.getPrice());
// May still be 100000.00.
~~~

The second `find` call **is not a promise to re-read the database**. Because the persistence context already holds an instance with this ID, the provider can return the existing state.

### 3.2. Why Is This Sensible JPA Behavior?

JPA needs:
- A single managed instance per entity identity within a context;
- Ability to track changes on objects;
- Relationship management among managed entities;
- Avoiding multiple distinct Java objects for the same identity in one unit of work.

If every `find` silently overwrote managed state, unflushed application edits could be lost. Therefore **refresh is an intentional operation**, separate from `find`.

### 3.3. You Do Not Need Hibernate L2 Enabled to Have L1

Many developers disable:

~~~properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=false
~~~

and think no cache remains. That only disables Hibernate's L2 feature; **the EntityManager's persistence context still exists**.

You cannot disable identity map/managed entity semantics simply by turning off the second-level cache. To avoid re-reading a stale managed instance, manage context lifecycle or refresh.

### 3.4. In Spring, One Transaction Usually Has Its Own Persistence Context

In typical Spring Data JPA setups, a transaction-scoped persistence context follows transaction boundaries. A new request and new transaction usually get a fresh context, avoiding holding managed Java instances for too long.

Still, scenarios exist that extend it:
- A long-running `@Transactional` method;
- Open EntityManager In View;
- Extended persistence contexts;
- Manually managed EntityManagers left unclosed;
- Imports/jobs retaining a context across many batches.

Do not equate "new HTTP request" with "guaranteed no stale L1" if transaction/context configuration differs from normal.

### 3.5. The Persistence Context Also Retains Loaded Relationships

If Product already loaded a Category or PriceRule relationship, refreshing Product does not mean every related entity in the context auto-updates for external changes. Inspect `cascade=REFRESH` and graph scope, or refresh related managed entities intentionally.

Conversely, clearing the whole context detaches **every entity** currently managed, not only Product#42. That impact must be weighed in large services.

## 4. L1-Level Solution: EntityManager.refresh

**`em.refresh(entity)`** requests syncing a **managed entity's** state from the database.

~~~java
Product product = em.find(Product.class, 42L);

// External source commits update to Product#42.

em.refresh(product);

System.out.println(product.getPrice());
// Can become 120000.00 when the current transaction's
// DB snapshot sees the new version.
~~~

### 4.1. Refresh Updates the Same Managed Instance

Unlike `em.clear` followed by `find`, `em.refresh` typically refreshes state into the **existing managed object**:

~~~java
Product sameReference = product;
em.refresh(product);

System.out.println(product == sameReference); // true
~~~

This helps when other code in the same context still holds a reference to that Product instance and expects to see fresh state.

### 4.2. Refresh Requires a Managed Object

~~~java
em.clear();

em.refresh(product); // Wrong: product is already detached.
~~~

For a detached entity, JPA forbids refreshing it as a normal managed target and may throw `IllegalArgumentException`. Re-fetch the entity in a suitable context and refresh if needed.

### 4.3. Caution: Refresh Can Lose Unflushed Changes

Example:

~~~java
Product product = em.find(Product.class, 42L);

product.changePrice(
    new BigDecimal("110000.00")
);

// Not flushed yet: new price exists only in managed state.
em.refresh(product);

// The 110000.00 change can be overwritten by the
// database price; it is not preserved automatically.
~~~

**`em.refresh` is not a three-way merge.** It mainly loads state from DB into the object, potentially overwriting unflushed Java edits. If business logic must preserve dirty changes, decide how to handle them before refreshing.

### 4.4. Refresh and Transaction Isolation

Suppose:
1. Transaction A starts under snapshot-style isolation;
2. A reads Product price=100000;
3. Transaction B updates price=120000 and commits;
4. A calls `em.refresh(product)` inside **the same transaction A**.

If A reads from a fixed snapshot under REPEATABLE READ/SNAPSHOT, it may **fail to see price 120000** even after refreshing. That does not prove `em.refresh` is broken; the DB does not expose the newer version inside the current snapshot.

To observe B's commit, you may need to:
- End transaction A;
- Open a fresh read transaction/context;
- Ensure reads hit the primary DB or a caught-up replica;
- Apply an isolation level matching requirements.

**Refresh does not break database transaction isolation.**

### 4.5. Refresh Differs from Flush

| Operation | Primary Data Direction | Effect |
|---|---|---|
| `em.flush()` | Managed state → DB | Writes pending changes in transaction, without committing |
| `em.refresh(entity)` | DB → Managed entity | Reloads entity, can overwrite dirty state |
| `em.clear()` | Managed state → detached | Stops managing all entities, deletes no DB rows |
| `em.detach(entity)` | Managed → detached | Stops managing one entity |
| `em.find(...)` | Gets entity by identity | May return an existing managed instance |

Calling **`em.flush()` after an external UPDATE does not give Product the new price**. Worse, flushing a stale Product can trigger a lost update or optimistic conflict depending on version and SQL strategy.

### 4.6. Refreshing Graphs/Cascades

With a relationship:

~~~java
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.REFRESH
)
private Category category;
~~~

refresh can cascade across the relationship per mapping. **Do not add `CascadeType.REFRESH` or `CascadeType.ALL` indiscriminately**: it can reload objects carrying other dirty state, increase SQL, and discard unsaved edits.

For large aggregates, refreshing the entire graph just to update one price field can be very expensive. Scope deliberately.

### 4.7. Refresh Is Not a Multi-Node Invalidation Substitute

Refreshing Product in EntityManager A only addresses state in context A (plus whatever cache actions the provider performs). It **does not guarantee** wiping L2/query caches across other JVMs or cached REST responses/CDNs.

Across multiple services, a broader cache consistency strategy is needed.

## 5. L1-Level Solutions: clear, detach, and a Fresh Context

When needing to re-read one or more entities without reusing old managed state, you can remove them from the persistence context.

### 5.1. em.clear(): Detach All Managed Entities

~~~java
Product old = em.find(Product.class, 42L);

// External SQL writer committed.

em.clear();

Product current = em.find(Product.class, 42L);

System.out.println(em.contains(old));     // false
System.out.println(em.contains(current)); // true
~~~

**`old`** remains a Java object holding the old price; `em.clear` does not mutate it. **`current`** is the managed instance fetched after clear, though its source could still be L2 cache if L2 is enabled and stale.

### 5.2. Clear Before Flush Can Drop Pending Changes

~~~java
Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("115000.00"));

em.clear();

// The unflushed 115000.00 change
// may never be synchronized to the database.
~~~

If business logic wants to keep pending changes, consider **`em.flush()` before `em.clear()`**, yet only when certain no stale data will be pushed to the DB. If the context holds a Product stale from external SQL, flushing can be dangerous.

Thus do not apply "always flush then clear" blindly under stale-data scenarios. Know **which entities are dirty, which DB rows were modified externally, and whether `@Version` is honored**.

### 5.3. em.detach(entity): Remove One Entity from Context

~~~java
Product old = em.find(Product.class, 42L);

em.detach(old);

Product current = em.find(Product.class, 42L);
~~~

`detach` targets only that entity, aside from mapped DETACH cascades. Other entities stay managed. This fits when one specific Product must be reloaded without clearing the whole persistence context.

**Caution:** If `old` Product has pending dirty changes, detaching can prevent those edits from flushing. Also, related already-managed association entities may still keep their own stale state.

### 5.4. A Fresh Persistence Context Is a Clean Boundary

~~~java
EntityManager fresh = emf.createEntityManager();

try {
    Product product = fresh.find(Product.class, 42L);
    // Fresh context contains no Product#42 instance
    // from the old EntityManager.
} finally {
    fresh.close();
}
~~~

To ensure observing an external commit, also verify:
- Whether the fresh context's transaction sees the new commit under isolation;
- Whether L2 cache is stale;
- Whether reads hit a lagging read replica.

A fresh context **resolves stale L1, not automatically stale L2**.

### 5.5. Do Not Share an EntityManager Across Threads

When multiple jobs/processes update the same database, never share one EntityManager across threads to "see the same state." EntityManager is not designed for concurrent use as a thread-safe shared cache.

Each unit of work needs an appropriate context. To coordinate across writers, use transactions, database concurrency control, and invalidation events—never share Java entity references across threads.

## 6. Deciding When to refresh, clear, or detach

| Need | Preferred Consideration | Reason |
|---|---|---|
| Refresh one managed Product while keeping same reference | `em.refresh(product)` | Reloads state into existing object |
| Drop one stale entity while keeping other managed entities | `em.detach(product)`, re-find | Narrow scope |
| Drop all stale managed state | `em.clear()` | Clean context, yet whole-context side effects |
| Finish long workflow then read fresh state | Fresh transaction/context | Clear boundary |
| Stale L2 cache | `emf.getCache().evict(...)` | Not `em.clear`'s job |
| Stale query cache | Provider-specific query cache invalidation | Standard `Cache.evict` does not imply clearing query cache |
| Old transaction snapshot | Fresh transaction/appropriate isolation | Cache ops do not break snapshots |
| Read replica lag | Read primary/consistency routing | Not a JPA L1 bug |

### 6.1. When to Use refresh Immediately?

Appropriate when:
- Still in a transaction able to see fresh data;
- Product is managed;
- No dirty changes on Product need preserving;
- Only a few entities are involved;
- Needed associations are clearly known.

### 6.2. When to Prefer a New Transaction?

Appropriate when:
- The old transaction has a fixed snapshot;
- The workflow finished and needs to verify another writer's outcome;
- Many stale managed entities are hard to untangle;
- The service does not need to keep old object identities;
- The read model can be cleanly reconstructed from the DB.

### 6.3. When Not to Call Any Cache Operation Yet?

If business rules do not require seeing the new price **immediately**, refreshing/evicting on every request defeats caching. Define consistency requirements first:
- Strong/transactional consistency;
- Read-your-writes;
- Bounded staleness of a few seconds;
- Eventual consistency;
- Point-in-time reporting snapshots.

Not all data needs "absolute latest" regardless of cost; equally, never relax consistency for pricing/inventory/finance when business rules disallow it.

## 7. Second-Level Cache: Stale Data Can Cross Multiple EntityManagers

**Second-level cache (L2)** is a cache shared at the provider/EntityManagerFactory scope or provider-configured backend. It differs from **L1**, which belongs to one persistence context.

Suppose:
1. EntityManager A reads Product#42, causing L2 to cache price=100000;
2. A closes;
3. An external job updates DB price=120000 and commits;
4. Fresh EntityManager B looks up Product#42;
5. If L2 still holds price=100000 and the provider uses it, B can receive the old price even though B's L1 is brand new.

~~~text
EntityManager A → L2 { Product#42 price=100000 }
                    |
External SQL → DB { Product#42 price=120000 }
                    |
EntityManager B → L2 hit { price=100000? }
                    |
                 Stale read
~~~

Whether L2 is enabled, which entries are cached, cache concurrency strategy, and how the provider invalidates data **depend on configuration/provider**.

### 7.1. Not Every JPA Setup Enables L2 by Default

Standard JPA defines the shared cache mechanism and APIs, yet having an actual L2, participating entities, and provider support depend on the implementation and persistence-unit configuration.

**`SharedCacheMode`** options include:
- ALL;
- NONE;
- ENABLE_SELECTIVE;
- DISABLE_SELECTIVE;
- UNSPECIFIED.

Annotation configuration example:

~~~java
import jakarta.persistence.Cacheable;

@Entity
@Cacheable
public class Product {
    // ...
}
~~~

**@Cacheable** and SharedCacheMode determine eligibility per JPA, yet do not build a full L2 backend if the provider is unconfigured. Hibernate typically requires a specific cache provider/region strategy too.

### 7.2. Standard Cache API via EntityManagerFactory

JPA provides:

~~~java
Cache cache = emf.getCache();
~~~

where **Cache** is **`jakarta.persistence.Cache`**.

Common operations:

~~~java
cache.contains(Product.class, 42L);
cache.evict(Product.class, 42L);
cache.evict(Product.class);
cache.evictAll();
~~~

These operations target **the shared cache for entities** on that EntityManagerFactory, not all other object caches in the system.

### 7.3. Evicting One Product Entry

~~~java
emf.getCache().evict(Product.class, productId);
~~~

This requests removing the specific Product from the shared cache. In a system with one EntityManagerFactory and a provider managing L2, it can suffice so a **fresh load** does not receive the stale entry from that factory's cache.

However, **evict does not update Product Java objects already managed in other EntityManagers**.

### 7.4. Evicting an Entire Entity Region

~~~java
emf.getCache().evict(Product.class);
~~~

Removes all Product entries from the shared cache per contract. Useful when an external job updated a large set of IDs that cannot be listed compactly, though it causes more cache misses and requires performance consideration.

### 7.5. Evicting All Entity Cache Regions

~~~java
emf.getCache().evictAll();
~~~

This is a very broad option that can trigger a **cache stampede**/sudden DB load spike. Use only when truly necessary or in evaluated recovery/operations; never after every small SQL update.

### 7.6. Evict Does Not Mean Clearing L1

~~~java
Product product = em.find(Product.class, 42L);

// External SQL commits ...
emf.getCache().evict(Product.class, 42L);

Product same = em.find(Product.class, 42L);
~~~

Within the same EntityManager, **`same`** can still be **`product`** carrying the old price. Reason: L2 eviction does not remove managed instances in L1.

To re-read state:
- `em.refresh(product)`, or
- `em.detach(product)` then find again, or
- `em.clear` then find again, or
- use a fresh context.

Also verify transaction visibility and L2 strategy as analyzed above.

### 7.7. em.clear Does Not Mean Evicting L2

The reverse matters just as much:

~~~java
em.clear();

Product product = em.find(Product.class, 42L);
~~~

If L2 is still stale, Product read after clear can still fetch the old price from L2. **Clear addresses L1; it does not implicitly invalidate the shared cache**.

### 7.8. Multiple EntityManagerFactories, Multiple Nodes

Suppose two JVMs are deployed:

~~~text
Application Node A                 Application Node B
EntityManagerFactory A            EntityManagerFactory B
L2 cache A                        L2 cache B
        \                           /
           Shared production DB
                    ^
                    |
              External writer
~~~

Calling **`emfA.getCache().evict(...)`** does not prove **L2 cache on node B** was invalidated. That depends on:
- Whether the cache backend is distributed;
- Whether the provider has cluster invalidation;
- Whether Node B subscribes to events;
- Whether cache regions/version strategies are consistent;
- Whether the external write path emits necessary signals.

Do not invoke one JPA Cache call on node A and declare all replicas/nodes clean.

### 7.9. Cache contains Is Not Proof of Fresh Data

~~~java
boolean cached =
    emf.getCache().contains(Product.class, 42L);
~~~

`contains` reports entry presence (per contract/provider); **it does not compare version/price columns against the database**. Returning true could be a stale entry; false does not guarantee other layers (L1/query cache/Redis/read replica) lack stale state.

### 7.10. Row Deletion from an External Source

External SQL:

~~~sql
DELETE FROM products WHERE id = 42;
COMMIT;
~~~

A stale Product#42 in L1/L2 can keep the app seeing a deleted entity until refresh/reload/invalidation and transaction visibility allow otherwise. When re-reading the DB and the row is gone, `em.find` in a clean context typically returns null, while `em.refresh` on a deleted entity can throw an exception per JPA/provider.

Do not treat L2 eviction as a DELETE or a SQL query: it pertains only to cache.

## 8. CacheRetrieveMode and CacheStoreMode: Controlling JPA Shared Cache

JPA provides **standard cache modes** passed via properties/hints on EntityManager operations or queries:

- **`jakarta.persistence.cache.retrieveMode`**
- **`jakarta.persistence.cache.storeMode`**

Example:

~~~java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
~~~

These enums request whether the provider reads from cache and how data is stored into the shared cache. They **are not mechanisms to bypass the L1 identity map**, nor commands altering transaction isolation.

### 8.1. CacheRetrieveMode

| Mode | Meaning |
|---|---|
| USE | Permits retrieving data from the shared cache |
| BYPASS | Bypasses the shared cache when retrieving entity state |

Example:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
~~~

If a query truly needs to load the entity from the DB and it is not already held in L1, BYPASS reduces the risk of picking up a stale entry from L2.

### 8.2. CacheStoreMode

| Mode | Primary Meaning |
|---|---|
| USE | May put newly loaded state into shared cache per provider rules |
| BYPASS | Do not put new state into shared cache per hint |
| REFRESH | Requests refreshing shared cache entry with state read from DB |

Example:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);
~~~

**REFRESH here is a cache store mode**, not an `em.refresh(entity)` call and does not directly mean "reload every managed entity in the persistence context."

### 8.3. Combining BYPASS and REFRESH for One Load

When wanting to read state from the DB and refresh the corresponding L2 entry, request:

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Product current = em.find(
    Product.class,
    productId,
    properties
);
~~~

**Important condition:** If Product#42 is already managed in **the same EntityManager**, `em.find` can return the prior L1 instance. The two cache hints do not force an already-managed object to update itself.

To experiment or implement a cache-bypassing read:
- Use an EntityManager that does not already hold Product#42;
- Or detach/clear beforehand per policy;
- Ensure the transaction can see the new commit;
- Then apply the hints.

### 8.4. BYPASS and BYPASS: Read Without Using/Writing L2

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);
~~~

Fits a read flow wanting to avoid interacting with the shared cache, though it can raise database traffic. Do not view BYPASS as deleting existing stale entries; it only specifies cache read/write behavior for the operation.

### 8.5. USE + REFRESH vs. BYPASS + REFRESH

Cache modes have provider/JPA-specific semantics; when the goal is **forcing DB state over L2**, setting **`retrieveMode=BYPASS`** expresses intent more clearly. **`storeMode=REFRESH`** aims to update the cache when state loads.

Do not assume adding REFRESH to any `em.find` guarantees bypassing every cache and DB snapshot. If the persistence context already manages the entity, L1 still must be addressed.

### 8.6. Hints on TypedQuery

~~~java
TypedQuery<Product> query = em.createQuery(
    """
    select p
    from Product p
    where p.id = :id
    """,
    Product.class
);

query.setParameter("id", productId);
query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);
query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Product product = query.getSingleResult();
~~~

If Product is already managed in the same context, the provider can return the managed instance per the identity map. Thus a query bypassing L2 is no guarantee against stale L1.

### 8.7. Legacy JPA Namespaces

For APIs using `javax.persistence`, the equivalents are:

~~~java
"javax.persistence.cache.retrieveMode"
"javax.persistence.cache.storeMode"
~~~

and enums from **`javax.persistence`**. Do not mix Jakarta and javax imports/hint names expecting the provider to recognize both.

### 8.8. Must Test Against the Real Provider

Shared cache hints are standardized by JPA, yet support levels and interactions with query shapes, multi-table joins, cache regions, and transaction contexts can vary. When correctness matters:
- Use the real provider/database;
- Observe SQL and cache hits/misses;
- Measure on fresh contexts;
- Check transaction visibility;
- Do not rely solely on `setHint` returning without error.

## 9. Query Cache: Stale Results Differ from Stale Entity State

Many providers offer a **query result cache** (typically a provider-specific feature), separate from caching entities by ID.

For example, a query:

~~~java
select p
from Product p
where p.active = true
order by p.id
~~~

may be cached as IDs or result data depending on the provider. External SQL:

~~~sql
UPDATE products
SET active = false
WHERE id = 42;
COMMIT;
~~~

can leave the "active products" list in the query cache still containing Product#42 even though the DB turned off `active`.

### 9.1. Two Distinct Stale Layers

~~~text
Stale query cache:
    List active IDs = [42, 43]

Stale L2 entity cache:
    Product#42 {active=true, price=100000}

New database state:
    Product#42 {active=false, price=120000}
~~~

If you only evict Product#42 from L2 while the query cache still believes #42 is in the active list, the application may still process stale membership (depending on provider/query cache mechanism).

Conversely, clearing the query cache while keeping a stale L2 entity entry lets query execution see the right list yet still load stale entity state.

### 9.2. JPA Cache.evict Is Not a Portable API to Clear Every Query Cache

~~~java
emf.getCache().evict(Product.class, 42L);
~~~

is the standard API for the **shared entity cache**. Do not claim it necessarily clears every provider-installed query result cache.

Hibernate query cache/regions have dedicated invalidate/evict APIs; EclipseLink and other providers have different API names and behaviors. Check your exact version before calling provider-specific eviction.

### 9.3. Native SQL/Bulk DML May or May Not Be Known to the Provider

Distinguish:

1. **JPA provider executes a JPQL mutation**: the provider can recognize affected entities/tables and invalidate certain cache regions per its strategy.
2. **JPA provider executes native SQL**: the provider may fail to infer all affected tables/regions, or have mechanisms to synchronize query spaces per configuration.
3. **A tool outside the JVM runs SQL directly**: the provider does not receive mutation events automatically without another mechanism.

Do not claim Hibernate automatically invalidates query/L2 caches for all SQL/native procedures under every configuration. **Writers outside the provider are special cases requiring invalidation coordination.**

### 9.4. A Query Cache Hit Does Not Prove the Result Is Still Valid

A cache hit only says the result was served from cache, not that source data hasn't changed. When external writers exist, apply one of these policies:
- Explicit invalidation;
- TTL matching bounded staleness;
- Version-based cache keys;
- CDC/invalidation events;
- Not caching sensitive queries;
- Consistent DB reads on critical operations.

### 9.5. Separate Query Result Freshness from Entity Freshness in Tests

Test:
- External INSERT Product#45 active=true to see query membership update;
- External UPDATE Product#42 active=false to see it drop out of the list;
- External UPDATE price to see new entity values;
- Repeat with fresh L1 contexts and query cache/L2 toggled on/off.

Testing only price changes without membership changes can miss a stale query cache. Testing only membership can miss stale L2 entity state.

## 10. Three Common Stale-Read Scenarios

### 10.1. Scenario A: Only L1 Is Stale

- EntityManager A reads Product#42;
- External job updates/commits;
- A calls `find` with the same ID again;
- L1 returns the old Java instance;
- L2 is off.

Solution: refresh in a transaction that sees fresh data, detach/clear, or fresh context.

### 10.2. Scenario B: L2 Is Stale, Context Is Fresh

- A reads Product#42, populating L2 with the old version;
- External SQL updates/commits;
- B uses a fresh EntityManager;
- B calls `find` and hits L2 with the old price.

Solution: cache eviction/invalidation or targeted L2 bypass+refresh; verify cache provider and propagation across nodes.

### 10.3. Scenario C: DB Snapshot Is Old Despite Clean Caches

- Transaction A reads Product under REPEATABLE READ/snapshot;
- B updates/commits;
- A clears/evicts and refreshes or re-queries;
- A can still see the old snapshot per isolation.

Solution: end transaction A and open a new transaction with appropriate consistency routing. This is not a Cache API bug.

### 10.4. A Real Case May Combine All Three

In production with multiple nodes and read replicas, stale state can stem from:
- L1 instance;
- Local L2 cache;
- Query result cache;
- Redis cache-aside;
- MVCC snapshot;
- Replica lag.

Never throw a blanket **`evictAll`** to "fix" everything right away and declare the problem solved. Isolate which layer holds the stale state via controlled experiments.

## 11. A Graver Risk Than Stale Reads: Lost Updates

Stale data does not merely display wrong numbers on screen. If a managed entity was loaded before an external SQL update, and the application then modifies and flushes it, it can **overwrite part or all of the external change**, depending on mapping, dirty checking, SQL UPDATE strategy, and versioning.

### 11.1. Conflict Timeline

~~~text
T0  DB Product#42:
    price=100000, active=true, version=7

T1  App A em.find:
    managed Product#42 price=100000, active=true, version=7

T2  External writer B:
    UPDATE products SET price=120000 WHERE id=42;
    COMMIT;
    DB price=120000, active=true, version=7

T3  A calls product.deactivate():
    managed price=100000, active=false, version=7

T4  A flush/commit:
    Provider UPDATEs per dirty state/version strategy.

Risk:
    - active changes to false;
    - price may be rewritten as 100000 if SQL UPDATE
      includes price from the old managed snapshot;
    - @Version may still see version=7 match,
      since B did not increment version.
~~~

This is a **lost update**: B's price change can be overwritten by A even though A only meant to toggle `active`. Do not assume the bug always triggers; a provider using dynamic update strategies may write only dirty columns. Yet **you cannot rely on that to protect every write path**.

### 11.2. Conceptual ORM SQL

One provider might emit:

~~~sql
UPDATE products
SET price = 100000.00,
    active = false,
    version = 8
WHERE id = 42
  AND version = 7;
~~~

Because the external UPDATE did not bump version, **`version=7`** still matches; A's update can succeed and revert `price` back to the old price.

Another provider might emit only:

~~~sql
UPDATE products
SET active = false,
    version = 8
WHERE id = 42
  AND version = 7;
~~~

sparing `price` in this instance. Even so, if the external writer touched `active` too or invariants depend on `price`, races and stale state remain.

### 11.3. @Version Only Works Properly When Every Writer Participates

If writer B alters protected columns, it should increment version under the same policy. With numeric versions:

~~~sql
UPDATE products
SET price = 120000.00,
    version = version + 1
WHERE id = 42;
~~~

Then:
- A loaded version=7;
- DB after B is version=8;
- A tries UPDATE with `WHERE version=7`;
- The provider sees zero matching version rows and can throw **`OptimisticLockException`**.

This prevents A from silently overwriting a changed row. However, it must be enforced **consistently across all write paths**; one ETL job skipping version suffices to open a hole.

### 11.4. Incrementing Version Does Not Refresh Caches

External SQL:

~~~sql
UPDATE products
SET price = 120000.00,
    version = version + 1
WHERE id = 42;
~~~

helps detect stale updates, yet:
- Managed Product in L1 still has old price/version;
- L2 entry may still be stale;
- Query cache may still hold old results;
- Transaction snapshots may still see old versions.

**Versioning protects against write conflicts; invalidation/refresh manages read freshness.** Both are needed when business rules require them.

### 11.5. Conditional Update by Expected Version

An external writer can also use compare-and-set:

~~~sql
UPDATE products
SET price = :new_price,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

The caller must verify **affected row count = 1** for a valid ID. If 0:
- Row was deleted;
- Version changed;
- Wrong ID;
- Or additional predicates failed to match.

Do not automatically assume every 0 count is an optimistic conflict if the SQL also checks tenant/status predicates.

### 11.6. Never Reset @Version When Writing Externally

Some people run SQL like:

~~~sql
UPDATE products
SET version = 0
WHERE id = 42;
~~~

to "sync" version back to default. That breaks the concurrency token. Never lower versions so old detached objects can overwrite rows. When data migrations must touch versions, follow a consistent plan—never reset arbitrarily on live transactional data.

### 11.7. Are Version-Managing Triggers the Answer?

A database trigger can increment version on any column UPDATE; this helps when multiple writers cannot modify their SQL. However, check ORM compatibility:
- The ORM may also increment version, causing double increments if the trigger adds another;
- The version held by JPA in the managed entity may mismatch the DB if changed behind the provider's back;
- Some mappings support database-generated versions, requiring matching provider configuration;
- Trigger semantics vary across INSERT, UPDATE, no-op updates, and tables.

Do not enable version-bumping triggers without testing insert/update/merge/refresh against your actual provider. Prefer explicit SQL writer policies or an ORM-supported generated-version mechanism.

### 11.8. Optimistic Conflicts Are Errors to Resolve, Not Simple Cache Glitches

If A flushes and hits `OptimisticLockException` after an external version-incrementing update:
1. Roll back transaction A;
2. Stop treating the stale managed context as source of truth;
3. Reload Product in a new transaction;
4. Re-check business invariants;
5. Apply the edit deliberately or report the conflict.

Never catch the exception and blindly "refresh + re-save immediately" if doing so could overwrite prices or violate business rules.

## 12. Read-After-Write Strategies with External Writers

Different systems need different consistency levels; decide this before enabling/disabling caches.

### 12.1. Strong Read-After-Write on Primary

If an admin API updates price through an external service and must return the exact new price right away:
1. Wait for the external writer to commit successfully;
2. Start a new read transaction/context or refresh when isolation permits;
3. Do not use stale L1;
4. Bypass/evict L2 if the external writer did not invalidate it;
5. Read from primary or a consistency-guaranteed source;
6. Return verified data.

Do not simply add **`Thread.sleep(1000)`** and call `find` again in the same context. Sleeping neither clears L1 nor guarantees L2/replicas caught up.

### 12.2. Bounded Staleness

A public catalog may tolerate displayed prices lagging by a few seconds if business allows, while checkout must calculate authoritative price and stock.

Then:
- Short cache TTL;
- Invalidation events on update;
- Cache miss on expiry;
- Monitoring staleness windows;
- Authoritative read path for critical steps.

Separate **display experience** from **financial decisions**; never base checkout safety on an eventual cache value if business contracts require strong consistency.

### 12.3. Snapshot Reporting

A report may intentionally read a snapshot at time T even if the DB changes after T. That **is not a stale-cache bug** when semantics are documented; it is snapshot consistency.

Do not force mid-report refreshes during a report requiring a consistent snapshot, as that can mix figures from multiple points in time. Align isolation/transaction boundaries with reporting needs.

### 12.4. Eventual Consistency Across Multiple Services

External service B updates the DB and publishes a `ProductPriceChanged` event. Service A receives the event and clears L2/Redis entries.

~~~text
Service B                Database             Event Bus              Service A
    |                        |                    |                      |
    +-- UPDATE+COMMIT ------>|                    |                      |
    |                        |                    |                      |
    +-- publish event --------------------------->|                      |
    |                        |                    +-- notify ---------->|
    |                        |                    |                  evict cache
    |                        |                    |                      |
    |                        |<-------------------+-- next DB read ------+
~~~

Between commit and the invalidation event there is always a potential stale window. If "immediate fresh reads" are required, event-driven invalidation alone may fall short; synchronous consistency protocols or read bypasses are needed.

### 12.5. Never Publish Events Before Commit

If B publishes `ProductPriceChanged` **before the UPDATE commits**, A can evict cache, re-read DB **seeing the old price**, and cache the old price again before B commits. This creates a subtle stale-data race.

Solutions to consider: **transactional outbox**, transaction log CDC, or publish-after-commit with appropriate recovery semantics.

### 12.6. Invalidation Events Can Be Delayed or Lost

An event bus can:
- Deliver late;
- Deliver duplicates;
- Deliver out of order;
- Retry slowly;
- Drop events due to misconfiguration/bugs;
- Find Service A temporarily offline.

For fault tolerance, consider:
- Idempotent invalidation;
- Version numbers inside events;
- Ordered processing by entity key;
- Outbox + retries;
- TTL fallback;
- Reconciliation jobs;
- Event-lag metrics.

**Never treat publishing an event as proof that every node finished evicting its cache.**

## 13. Multi-Node Cache Invalidation: Strategies and Trade-Offs

### 13.1. Invalidate by ID

When Product#42 changed:

~~~java
emf.getCache().evict(Product.class, 42L);
~~~

Fast and narrow. Ideal for update events carrying exact Product IDs.

However, a consumer on node A calling JPA `Cache.evict` does not necessarily evict node B's cache. Broadcast messaging or a distributed-invalidation cache provider is needed.

### 13.2. Invalidate the Whole Region

When a batch job updates 1,000,000 Products without an ID list:

~~~java
emf.getCache().evict(Product.class);
~~~

More accurate than incomplete individual evictions, though it drops hit rates and raises DB traffic. In multi-node setups, send region-invalidate events to all relevant nodes or use cache infrastructure capable of doing so.

### 13.3. Using TTL to Bound the Stale Window

Example cache entry with a 30-second TTL:
- An external writer may alter Product right after caching;
- Without invalidation events, the entry can stay stale for nearly 30 seconds;
- After TTL expires, the next load can read the DB.

TTL is not an exact guarantee if:
- Refresh-ahead caches auto-extend lifetimes;
- Reads hit lagging replicas;
- L1 retains entities longer than TTL;
- Query caches have different TTLs;
- Other CDN/Redis layers exist.

If business requires at most 5 seconds of staleness, account for **all layers**, not just L2 TTL.

### 13.4. Versioned Cache Keys

One pattern:

~~~text
Product#42:version=8
Product#42:version=9
~~~

prevents accidentally overwriting newer data when consumers know the new version. However, clients must know the **current version** to build the key; if the current version itself is cached stale, the problem persists.

Versioning events/cache keys distinguishes generations; it does not solve detecting DB changes on its own. Reliable version sources or invalidation signals are still needed.

### 13.5. Do Not Cache Read Paths Requiring Strict Freshness

For critical operations, the simplest solution may be:
- Disable L2/query cache for sensitive entities;
- Use a fresh EntityManager;
- `CacheRetrieveMode.BYPASS`;
- Read primary DB inside an appropriate transaction;
- Rely on DB constraints/optimistic locking on writes.

Caching does not have to cover every entity. Measure hit rates and staleness tolerance before caching data frequently modified by external writers.

### 13.6. Invalidation Ordering

Example:
- Event v8 arrives late;
- Event v9 arrives first;
- Consumer invalidates and reads DB version=9;
- Event v8 arrives later and invalidates again.

Pure eviction simply causes an extra cache miss without bringing back old data. However, if the consumer **writes a v8 payload directly into cache after v9**, it can downgrade the cache.

For stateful event payloads, enforce monotonic version checks or compare-and-set on cache entries. ID-only invalidation events are generally simpler than full-object cache update events.

### 13.7. Cache Stampede

After `evictAll`, thousands of requests may query the Product catalog simultaneously. You may need:
- Batching;
- Request coalescing/single-flight;
- TTL jitter;
- Rate limiting;
- Stale-while-revalidate **only when business permits**;
- Pre-warming critical keys.

Never apply stale-while-revalidate to account balances or authorization decisions requiring authoritative data.

## 14. CDC, Outbox, and External SQL: Keeping Events Tied to Commits

### 14.1. Why Direct Publishing Easily Fails

If a batch updates 1,000 rows and publishes events per ID, yet crashes between UPDATE and publishing:
- The DB may have committed;
- Not all cache invalidation events were emitted;
- Caches on other nodes keep serving stale data.

If it publishes before commit, cache consumers may read un-updated state. Both are consistency gaps needing design.

### 14.2. Transactional Outbox

A common pattern:

~~~text
BEGIN TRANSACTION
    UPDATE products ...
    INSERT INTO outbox_events (
        event_id,
        aggregate_type,
        aggregate_id,
        event_type,
        version,
        payload
    ) VALUES (...)
COMMIT

Outbox publisher (retry/idempotent)
    → event bus
    → consumers evict Product cache
~~~

Updating Product and writing the outbox event in **the same DB transaction** avoids committing DB changes without recording the event. Consumers still need idempotency, ordering, and replay handling.

### 14.3. CDC from Database Change Logs

Change Data Capture reads transaction logs/redo/WAL to detect changes from **any writer** (within configured scope), including SQL scripts and other services.

Benefits:
- No need for every SQL caller to publish events;
- Detects UPDATE/DELETE/INSERT across many sources;
- Provides transaction order/LSN or matching metadata;
- Supports invalidation/reconciliation pipelines.

Risks:
- CDC lag;
- Restarts/replays;
- Snapshot bootstrapping;
- Schema evolution;
- Duplicate/out-of-order delivery;
- Database log read privileges and security;
- Mapping table changes back to JPA entities/cache regions.

Do not assume CDC means all readers are synchronously fresh. It is usually an **eventual invalidation** pipeline.

### 14.4. Distinguish Business Events from Cache Events

A business event:

~~~json
{
  "eventId": "e-123",
  "type": "ProductPriceChanged",
  "productId": 42,
  "version": 8
}
~~~

can serve multiple consumers. A technical event:

~~~json
{
  "eventId": "invalidate-456",
  "type": "InvalidateProductCache",
  "productId": 42
}
~~~

simply says "drop the cache entry." Both may be useful, yet clarify:
- Who is the source of truth;
- Whether consumers should re-read DB;
- What happens if events arrive late;
- Whether schema changes when adding Product columns;
- Which caches (L2, Redis, REST responses) actually consume the event.

### 14.5. Never Share Raw JPA Entities Directly Over Events

Never serialize a managed Product with lazy relationships into an event to use as an authoritative cache payload in another service. Use an independent event DTO/schema with explicit versions and fields to avoid cyclic relations and Hibernate proxy coupling.

## 15. Distinguishing Stale JPA from Read Replica Lag

A system with primary and read replicas:

~~~text
External writer → Primary DB
                       |
                  replication
                       |
                 Read replica (lag)
                       |
                JPA read service
~~~

What can happen:
- External writer commits price=120000 on primary;
- Service creates a fresh EntityManager;
- L2 is disabled, cache BYPASS;
- Reading from the replica still returns 100000 because replication has not applied the transaction yet.

In that case `em.refresh`/`clear`/`evict` will not help if every query still hits the lagging replica.

### 15.1. How to Diagnose

- Verify datasource/connection URLs and read-write routing;
- Query the same Product#42 directly on primary and replica;
- Record commit LSN/replication lag from the DB;
- Check transaction snapshots/isolation;
- Test reading on primary with a fresh context and cache bypass;
- Ensure you did not accidentally write on pool A and read on pool B.

### 15.2. Read-Your-Writes Routing

Some architectures enforce policies to **read primary for a window after a write** or **wait for replicas to catch up to a commit token**. That is a datasource/DB replication strategy, not something `EntityManager.refresh` provides automatically.

If an API requires reading exact committed versions, infrastructure-level read-after-write consistency is needed, not just cache invalidation.

### 15.3. Stale L1 and Replica Lag Can Coexist

A stale Product sits in L1; even after clearing, the DB replica is still stale. Once the replica catches up, a stale L2 can still serve the old price. This illustrates why **you must isolate each layer's root cause** before picking a fix.

## 16. Spring Data JPA: Encapsulating Fresh-Read Paths

A Spring application should establish clear contracts for reading via cache versus reading from authoritative sources, rather than letting controllers call `refresh`/`clear` arbitrarily on entities already in use.

### 16.1. DTOs Decoupled from Entity Lifecycle

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductSnapshot(
    Long id,
    String sku,
    BigDecimal price,
    boolean active,
    Long version
) {
    public static ProductSnapshot from(Product p) {
        return new ProductSnapshot(
            p.getId(),
            p.getSku(),
            p.getPrice(),
            p.isActive(),
            p.getVersion()
        );
    }
}
~~~

Returning DTOs removes reliance on lazy loading and dirty checking after the transaction. However, **DTOs do not make data fresher on their own**: you still must choose the right context/cache/database source.

### 16.2. Service Read Bypassing the Shared Cache

~~~java
package com.example.catalog;

import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductReadService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public ProductSnapshot readCurrentProduct(Long id) {
        Product product = em.find(
            Product.class,
            id,
            Map.of(
                "jakarta.persistence.cache.retrieveMode",
                CacheRetrieveMode.BYPASS,
                "jakarta.persistence.cache.storeMode",
                CacheStoreMode.REFRESH
            )
        );

        if (product == null) {
            throw new IllegalArgumentException(
                "Product does not exist"
            );
        }

        return ProductSnapshot.from(product);
    }
}
~~~

**Conditions:** This counts as a DB-oriented read only if the context **does not already hold a managed Product**, the transaction can see external commits, and the datasource hits a fresh primary/replica. Default `@Transactional` can join a caller's existing transaction, so a fresh context is not guaranteed in all cases.

### 16.3. When a New Transaction Is Needed

~~~java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    readOnly = true
)
public ProductSnapshot readAfterExternalCommit(Long id) {
    // Load in a fresh unit of work,
    // with cache bypass per the earlier example.
}
~~~

`Propagation` is **`org.springframework.transaction.annotation.Propagation`**. This is solely a boundary design, not advice to turn on `REQUIRES_NEW` everywhere: it increases DB connection demand, splits atomicity, remains vulnerable to replica lag, and requires Spring proxies to actually apply. The caller's older context can still hold a stale Product.

### 16.4. Refresh When Caller Already Holds a Managed Entity

~~~java
@Transactional
public ProductSnapshot reloadManaged(Product p) {
    em.refresh(p);
    return ProductSnapshot.from(p);
}
~~~

This snippet requires **`p` to be managed in the exact persistence context** being used. If `p` is detached, refresh can fail. If `p` has unflushed dirty edits, they may be replaced by DB state. Never use refresh as a hidden helper on every read path.

### 16.5. External Writers and Invalidation Consumers

When an event emitted after an external commit carries the Product ID:

~~~java
public void onProductChanged(Long productId) {
    entityManagerFactory.getCache().evict(
        Product.class,
        productId
    );
}
~~~

This only removes the shared entity entry from that factory; an event bus/consumer on each node, duplicate handling, query cache/Redis invalidation if present are needed, and it cannot force open EntityManagers to auto-refresh.

### 16.6. Native Scalar Queries Do Not Fix Stale L1

If a service uses a native `SELECT price` directly and continues mutating the same old managed Product, that object does not auto-adopt the new price. Do not mix a freshly read DB scalar with an old managed snapshot without clarifying business consistency.

## 17. Layer-by-Layer Stale Data Diagnostics

Follow an ordered process instead of calling `evictAll` immediately on seeing an old price.

### 17.1. Verify the External Commit

Use an independent connection reading **primary DB**:

~~~sql
SELECT id, price, active, version
FROM products
WHERE id = 42;
~~~

Confirm the writer committed, table/schema/tenant/ID match, and triggers/procedures did not revert values. If the database lacks the new price, do not blame JPA caching.

### 17.2. Inspect L1/Persistence Context

Check:
- Was Product#42 found before the external update?
- Does the EntityManager still hold the managed object?
- Is there a long-running `@Transactional`, Open EntityManager In View, or extended context?
- Are there unflushed pending changes?
- Does calling `find` again return the exact old reference?

If the context holds the old object, **refresh or a fresh context** is the first step depending on business rules.

### 17.3. Try a Fresh Context

~~~java
EntityManager fresh = emf.createEntityManager();

try {
    Product p = fresh.find(Product.class, 42L);
    // Record the value.
} finally {
    fresh.close();
}
~~~

If the fresh context sees the right price, L1 in the old context is the likely culprit. If still stale, test bypassing L2 in **a context not yet holding Product#42**.

### 17.4. Try Bypassing L2

~~~java
Product p = fresh.find(
    Product.class,
    42L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS,
        "jakarta.persistence.cache.storeMode",
        CacheStoreMode.BYPASS
    )
);
~~~

If bypassing L2 shows the fresh price while normal loading shows the old price, inspect L2 hits/eviction. Never call normal `find` first and `BYPASS` afterward in the same context expecting independent loads.

### 17.5. Try Evicting the Entry Then Reading in a Fresh Context

~~~java
emf.getCache().evict(Product.class, 42L);
~~~

If the issue vanishes, you need an automated invalidation policy from external writers rather than operators running manual evictions forever.

### 17.6. Check Transaction Isolation

If the transaction uses snapshot isolation or REPEATABLE READ, it may not see new commits even with clean L1/L2. Open a **fresh transaction** after commit and re-check on primary.

### 17.7. Check Query Cache, Redis, and Replicas

If the Product entity is right yet the active products list is wrong, suspect the query result cache. If JPA reads fine yet HTTP APIs stay stale, suspect Redis/gateway/CDN caches. If primary is right yet replica is wrong, suspect replication lag.

### 17.8. Check @Version Before Writing

After external updates, inspect the DB version. If price changed while version stayed unchanged, the external writer failed to participate in optimistic locking. Cache invalidation **is insufficient** to stop a stale managed entity in another transaction from overwriting data.

### 17.9. Diagnostic Table

| Observation | Primary Suspect | Action Needed |
|---|---|---|
| `find` in same context returns old object | L1 identity map | refresh/detach/clear/fresh context |
| Fresh context stale, BYPASS accurate | Stale L2 | shared cache invalidation |
| Evicting L2 leaves same EM stale | L1 still managed | refresh or detach |
| Refresh still stale in snapshot transaction | Isolation | fresh transaction |
| Fresh context + BYPASS still stale on replica | Replication lag | read primary/consistency routing |
| Entity accurate yet query membership wrong | Query result cache | provider query cache invalidation |
| Backend accurate yet API response stale | Redis/CDN/gateway cache | invalidate corresponding layer |
| JPA UPDATE overwrites external price | Writer skipped @Version/stale state | versioning and concurrency policy |
| Node A accurate, Node B stale | Invalidation did not propagate | cluster/event coordination |
| External SQL not committed yet | DB lacks new state | fix writer transaction |
| Cache after v9 event holds v8 again | Late payload overwrote cache | version-aware cache updates |

## 18. Anti-Patterns and Fixes

### 18.1. Calling EvictAll to Fix a Transaction Snapshot

~~~java
emf.getCache().evictAll();
~~~

does not let an existing REPEATABLE READ transaction see newer versions; it only causes cache misses.

### 18.2. Refreshing Inside Every Getter

~~~java
public BigDecimal getCurrentPrice(Product p) {
    em.refresh(p);
    return p.getPrice();
}
~~~

fires continuous SELECTs, increases DB load, and overwrites dirty edits. Only refresh at designed boundaries.

### 18.3. Calling Clear Without Notifying Callers

A helper calling `em.clear` mid-transaction can detach unrelated Customer/Order entities, dropping unflushed dirty edits. Never wipe the whole context just because one Product is stale.

### 18.4. Thread.sleep Instead of Cache Invalidation

~~~java
Thread.sleep(1000);
return em.find(Product.class, id);
~~~

Sleeping does not clear L1, guarantee L2 expiry, or prove replicas caught up.

### 18.5. Cache Eviction Instead of Versioning

If an external writer fails to bump `@Version`, JPA updates from old snapshots still risk lost updates. Cache freshness and write conflicts are two separate problems.

### 18.6. Treating Query Cache Eviction as Cache.evict

Standard **`emf.getCache().evict(...)`** primarily targets the shared entity cache; it is not guaranteed to purge all provider-specific query cache regions.

### 18.7. Assuming Publishing an Event Completes Invalidation

Events can be delayed, lost, or reordered. Use outbox/CDC, retries/idempotency, TTL fallbacks, and metrics as needed.

### 18.8. Using L2/Cache-Aside as Truth for Money/Inventory

If prices/stock/balances are modified by other writers without strong cache consistency guarantees, critical logic must rely on DB atomic constraints/locking/concurrency strategies rather than stale cached state.

### 18.9. Cache Keys Omitting Tenant/Authorization

If query results also depend on tenant, locale, or pricing tier, cache keys must capture security/variant scope. Cache invalidation cannot replace authorization checks or fix leaks caused by incomplete keys.

### 18.10. Changing Every Cache Layer at Once

Turning off L2, changing Redis TTL, raising isolation, and calling `evictAll` in one deploy obscures root causes. Measure layer by layer and apply the smallest change meeting business consistency.

## 19. Integration Testing: External JDBC Writer Updating DB

A trustworthy test must have **two independent data-access paths**:
- **Reader A** via EntityManager/JPA;
- **Writer B** via a JDBC connection or SQL client bypassing A's JPA provider.

If B runs a JPQL bulk query known to the provider, the provider might auto-invalidate some cache regions; that test **no longer fully simulates an external source bypassing JPA**.

### 19.1. Environment Setup

- Real database or Testcontainers matching production type/version;
- Committed Product fixture with an ID;
- DataSource pointing to the same primary DB, with B using an **independent physical connection**;
- EntityManager A never shared across threads;
- Explicit transaction isolation (e.g., READ_COMMITTED so refresh observes B's commit);
- L2/query caches toggled per test scenario;
- Test closes connections/EM and rolls back in finally;
- Do not assume the JPA provider automatically detects a JDBC UPDATE outside EntityManager;
- SQL statements/parameters compatible with the target dialect.

### 19.2. External JDBC Writer Helper Outside JPA

~~~java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ExternalProductSqlWriter {

    private final DataSource dataSource;

    public ExternalProductSqlWriter(
            DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void updatePriceWithoutVersion(
            long productId,
            BigDecimal newPrice) throws SQLException {

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);

            try (PreparedStatement ps = c.prepareStatement(
                    """
                    UPDATE products
                    SET price = ?
                    WHERE id = ?
                    """
            )) {
                ps.setBigDecimal(1, newPrice);
                ps.setLong(2, productId);

                int updated = ps.executeUpdate();
                if (updated != 1) {
                    throw new IllegalStateException(
                        "Expected Product not found"
                    );
                }

                c.commit();
            } catch (SQLException | RuntimeException ex) {
                c.rollback();
                throw ex;
            }
        }
    }
}
~~~

**Important:** This JDBC connection must truly sit outside reader A's transaction/persistence context. In Spring, using `DataSourceUtils` or `TransactionAwareDataSourceProxy` on the same thread may accidentally join the active transaction. In integration tests, keep writer connections/transactions isolated and verify connection IDs if needed.

### 19.3. Test: L1 Keeps the Old Product

~~~java
@Test
void externalJdbcCommitDoesNotRefreshManagedProduct()
        throws Exception {

    EntityManager a = emf.createEntityManager();

    try {
        a.getTransaction().begin();

        Product managed =
            a.find(Product.class, productId);

        BigDecimal originalPrice =
            managed.getPrice();

        externalWriter.updatePriceWithoutVersion(
            productId,
            new BigDecimal("120000.00")
        );

        // Managed object does not auto-update just because another JDBC writer committed.
        assertEquals(
            0,
            originalPrice.compareTo(managed.getPrice())
        );

        Product again =
            a.find(Product.class, productId);

        assertSame(managed, again);

        a.getTransaction().rollback();
    } finally {
        if (a.getTransaction().isActive()) {
            a.getTransaction().rollback();
        }
        a.close();
    }
}
~~~

The fixture must ensure `initialPrice` differs from `120000.00`. This test proves **managed state does not update automatically**, not that the DB failed to update.

### 19.4. Test: Refresh After External Commit

~~~java
@Test
void refreshReloadsExternalValueWhenTransactionCanSeeIt()
        throws Exception {

    EntityManager a = emf.createEntityManager();

    try {
        a.getTransaction().begin();

        Product managed =
            a.find(Product.class, productId);

        externalWriter.updatePriceWithoutVersion(
            productId,
            new BigDecimal("130000.00")
        );

        a.refresh(managed);

        assertEquals(
            0,
            new BigDecimal("130000.00")
                .compareTo(managed.getPrice())
        );

        a.getTransaction().rollback();
    } finally {
        if (a.getTransaction().isActive()) {
            a.getTransaction().rollback();
        }
        a.close();
    }
}
~~~

**Condition:** runs under isolation/path allowing transaction A to see the new external commit, such as many READ_COMMITTED configurations reading primary. Under fixed snapshot isolation, outcomes may differ. Do not use this test to claim refresh always cuts through MVCC snapshots.

### 19.5. Test: em.clear Does Not Keep Dirty Changes

~~~java
@Test
void clearDetachesManagedProduct() {
    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Product old = em.find(
            Product.class,
            productId
        );

        em.clear();

        assertFalse(em.contains(old));

        Product current =
            em.find(Product.class, productId);

        assertTrue(em.contains(current));

        em.getTransaction().rollback();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
~~~

This test only checks state transitions. To verify **losing pending changes**, use a separate fixture and transaction comparing the DB after clear/commit, avoiding interference from automatic provider flushes or callbacks.

### 19.6. Test: Shared Cache Eviction

A scenario for providers with L2 genuinely enabled:
1. Create EntityManager A, load Product#42, close A.
2. Verify cache entry/metric if supported by provider; do not assume entry is always cached.
3. Use JDBC B to update Product#42 and commit.
4. Create EntityManager C and observe state on the normal read path.
5. Call `emf.getCache().evict(Product.class, 42L)`.
6. Create EntityManager D and re-read Product per appropriate transaction visibility.
7. Compare against a fresh read with `retrieveMode=BYPASS`.

Tests must distinguish **supported caching scenarios** from **providers not caching this entity**. If L2 is disabled, C reading new state does not prove eviction works; it is merely a normal DB read.

### 19.7. Test: Cache Modes on a Fresh Context

~~~java
@Test
void bypassSharedCacheOnFreshContext() {
    EntityManager em = emf.createEntityManager();

    try {
        Product product = em.find(
            Product.class,
            productId,
            Map.of(
                "jakarta.persistence.cache.retrieveMode",
                CacheRetrieveMode.BYPASS,
                "jakarta.persistence.cache.storeMode",
                CacheStoreMode.BYPASS
            )
        );

        assertNotNull(product);
    } finally {
        em.close();
    }
}
~~~

Correctness results should be compared against a committed external JDBC UPDATE and a direct SELECT on the primary DB. Merely calling `assertNotNull` is an **API illustration skeleton**, insufficient to prove freshness.

### 19.8. Test: Optimistic Conflict When External Writer Bumps Version

~~~java
@Test
void externalVersionIncrementRejectsStaleJpaUpdate()
        throws Exception {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Product stale =
            em.find(Product.class, productId);

        // An independent JDBC connection:
        // UPDATE products
        // SET price=?, version=version+1
        // WHERE id=?;
        // COMMIT;
        externalWriter.updatePriceAndIncrementVersion(
            productId,
            new BigDecimal("140000.00")
        );

        stale.deactivate();

        assertThrows(
            PersistenceException.class,
            () -> {
                em.flush();
                em.getTransaction().commit();
            }
        );
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
~~~

**`updatePriceAndIncrementVersion`** is a helper implemented similarly to the earlier JDBC writer, with SQL incrementing the numeric version in the same statement/transaction. Exception types must be tuned to the provider/framework and throw point; JPA may raise `OptimisticLockException` on flush or `RollbackException` on commit.

If B does not increment version, A's `@Version` may fail to detect the external price change; that test can be added to demonstrate the impact of version policy, not to claim lost updates happen identically across all providers.

### 19.9. Test: Stale Query Membership

Initial data:
- Product#42 active=true;
- Product#43 active=true.

B uses JDBC:

~~~sql
UPDATE products
SET active = false,
    version = version + 1
WHERE id = 42;
COMMIT;
~~~

With provider query cache enabled, run the "all active products" query before and after the external update. Verify:
- Whether the query cache is used;
- Which cache regions are invalidated;
- Whether Product#42 remains in the stale cached IDs;
- Whether membership updates after query-cache eviction or TTL;
- Whether L2 entity state refreshes separately.

Do not rely on a price-only edit test to evaluate query cache membership.

### 19.10. Test: Transaction Snapshot Separate from Cache

On a DB supporting snapshot/repeatable-read behavior:
1. A begins a transaction under the required isolation and reads Product;
2. B updates/commits;
3. A clears/refreshes/bypasses L2 along the appropriate path;
4. Observe that A can still read the old snapshot;
5. A finishes its transaction;
6. C opens a new transaction reading primary;
7. C sees the new version.

Tests must use real isolation configs; do not assume H2 behaves identically to PostgreSQL/MySQL.

### 19.11. Test: Multi-Node Invalidation

In a staging environment:
1. Node A and B both read Product#42, populating L2/local cache entries.
2. External job updates Product#42 and commits.
3. Publish invalidation event.
4. Await consumer acknowledgments or measure lag per design.
5. Open fresh read contexts on both nodes.
6. Verify the new version/price.
7. Test when Node B is offline, events duplicate, or events arrive out of order.
8. Measure bounded staleness if events are lost.

A test running inside one JVM never proves cluster-wide invalidation.

## 20. Practice Exercises

The exercises use the `products` table and `Product` entity presented earlier. For cache questions, always specify whether you are analyzing **L1, L2, query cache, or database snapshot**, because each layer behaves differently.

### Exercise 1. L1 and em.find

A calls:

~~~java
Product p1 = em.find(Product.class, 42L);
~~~

Another JDBC writer UPDATEs price and commits. A calls again:

~~~java
Product p2 = em.find(Product.class, 42L);
~~~

Why can **`p1 == p2`** be true with both still returning the old price? What must A do to keep the same reference `p1`?

### Exercise 2. Refresh or Flush?

A holds managed Product at price 100000; external B commits price 120000. A calls `em.flush()`. Does the price in A's object automatically become 120000? Compare the data direction of flush and refresh.

### Exercise 3. Refresh and Dirty Changes

A called `product.changePrice(115000)` without flushing. Then A calls `em.refresh(product)`. What can happen to the 115000 edit? Propose a service structure that avoids silently losing data.

### Exercise 4. Clear Does Not Fix L2

A has second-level caching on with Product#42 cached at 100000. External SQL updates/commits 120000. A calls `em.clear` then `em.find`. Why might it still receive 100000? Fix the flow using cache invalidation or BYPASS on an appropriate context.

### Exercise 5. Evict Does Not Fix L1

A already manages Product#42. An event executes:

~~~java
emf.getCache().evict(Product.class, 42L);
~~~

Afterward in the same EntityManager, A calls `em.find` with the same ID. Is A guaranteed the new-price object? Why?

### Exercise 6. Comparing detach and clear

A transaction manages Product#42, Customer#7, and Order#10. Only Product#42 was updated by an external writer. When should `em.detach(product)` be used instead of `em.clear()`? Analyze cascading detach and pending changes.

### Exercise 7. Fresh Context

Close EntityManager A, create EntityManager B, read Product#42 after an external commit. Is B guaranteed to get the new DB row if L2 is stale? Apply cache retrieve mode and explain L1 preconditions.

### Exercise 8. CacheRetrieveMode.BYPASS

Write `em.find(Product.class, id, properties)` with:

~~~java
CacheRetrieveMode.BYPASS
~~~

Explain which cache layer this API targets and why it does not auto-refresh a Product already managed in the context.

### Exercise 9. CacheStoreMode.REFRESH

Write a Product load in a clean context with `retrieveMode=BYPASS` and `storeMode=REFRESH`. What is REFRESH's goal? Is it synonymous with `em.refresh(product)`?

### Exercise 10. BYPASS/BYPASS

Compare properties:
- `retrieveMode=BYPASS, storeMode=REFRESH`;
- `retrieveMode=BYPASS, storeMode=BYPASS`.

When do you want to update the shared cache after reading DB, and when do you want no L2 interaction? Which conditions still yield stale data?

### Exercise 11. Cache.evict Overloads

Explain the difference among:

~~~java
cache.evict(Product.class, 42L);
cache.evict(Product.class);
cache.evictAll();
~~~

In a batch updating 10 Products with known IDs, which choice has the narrowest scope? If updating 1,000,000 Products without IDs, what is the trade-off of region eviction?

### Exercise 12. Cache.contains

If `cache.contains(Product.class, 42L)` returns true, can you conclude the cached data matches the current database row? How should freshness be checked?

### Exercise 13. Stale Query Cache Membership

Query cache stores active Product IDs `[42,43]`. A JDBC writer sets Product#42 `active=false` and commits. Does evicting Product#42 from L2 necessarily fix the ID list in the query cache? Propose a test.

### Exercise 14. Bulk SQL Within the Same Application

Compare:
- JPQL bulk UPDATE via EntityManager;
- Native SQL via the same provider;
- SQL executed from external psql/ETL.

Why must you not assume all three mutation paths trigger identical invalidation?

### Exercise 15. Lost Update When B Fails to Bump Version

Product#42 version=7, price=100000, active=true. A loads the entity. B executes:

~~~sql
UPDATE products SET price=120000 WHERE id=42;
~~~

and commits. A deactivates and flushes. Write two hypothetical SQL UPDATEs provider A could generate (updating all columns vs. dirty columns) and explain the risk when DB version remains 7.

### Exercise 16. External Writer Bumps Version

Modify B's SQL to increment numeric `@Version` in the same transaction. A still holds version=7. When A flushes, what normally occurs? Why doesn't bumping version auto-refresh L1/L2?

### Exercise 17. Conditional Update CAS

Write external SQL with:

~~~sql
WHERE id = :id AND version = :expected_version
~~~

and increment version on update. If row count=0, list possible causes besides concurrent edits when the query also includes tenant/status predicates.

### Exercise 18. @Version and Triggers

A DB trigger auto-increments version while Hibernate also increments version. What problems can occur without configuring the provider for DB-generated versions? Design an integration test covering INSERT, managed UPDATE, external SQL UPDATE, and stale merge.

### Exercise 19. REPEATABLE READ Transaction

A opens a snapshot transaction and reads price 100000. B commits 120000. A calls `em.refresh` yet still sees 100000. Why isn't this necessarily a cache bug? Propose how to read from a fresh transaction.

### Exercise 20. Replica Lag

A service opened a fresh EntityManager and bypassed L2, yet price is still old. Primary DB returns 120000, replica returns 100000. Do cache operations help? How must datasource routing/consistency requirements change?

### Exercise 21. Spring Service Reading Fresh Data

Write a service method returning `ProductSnapshot`, using an appropriate context and `retrieveMode=BYPASS`. Analyze conditions where the name **`readCurrentProduct`** can mislead if a caller invokes it mid-way through a long transaction.

### Exercise 22. Multi-Node Invalidation

Node A and Node B use separate L2 caches. An external job updates Product#42 and only Node A gets the event. Users hitting Node B see the old price. Design a protocol so both nodes invalidate caches and handle Node B being temporarily offline.

### Exercise 23. Out-of-Order Events

Events v8 and v9 are reordered. If a consumer uses payload to set cache state, what happens when v8 arrives after v9? Compare ID-only cache invalidation events against payload updates and propose monotonic version checks.

### Exercise 24. Publishing Before Commit

External service B publishes `ProductChanged` before committing SQL. Consumer A receives the event, evicts, and reads the old price before B commits, re-caching the stale price. Describe the race and explain transactional outbox.

### Exercise 25. CDC and ETL

An ETL batch cannot publish events after each SQL row update. How can CDC from transaction logs help? What limitations persist regarding lag, duplicates, schema changes, and replays?

### Exercise 26. TTL and Bounded Staleness

A Product cache has a 30-second TTL. Business requires prices never lag more than 5 seconds. Is that enough? If event invalidation is added, can you guarantee a strict 5 seconds unconditionally? Identify metrics to measure.

### Exercise 27. Cache Stampede

After an external migration, the system calls `cache.evictAll` and 50,000 requests query Product simultaneously. What problems can arise? Describe request coalescing, TTL jitter, warm-up, and rate limiting.

### Exercise 28. Display Price vs. Checkout

Catalog UI tolerates a few seconds of staleness, while checkout must use the authoritative current price. Propose two distinct read paths and explain why stale L2 must never decide payment amounts.

### Exercise 29. API Caching and Tenants

An API returns Products with different prices for Tenant A and Tenant B. Cache key is only `productId`. What risk arises, and does it relate directly to JPA `Cache.evict`? Design proper key/authorization policies.

### Exercise 30. Hands-On Two-Writer Integration Test

Design:
1. Persist Product fixture, commit;
2. JPA EntityManager A loads Product;
3. Separate JDBC Connection B UPDATEs price and commits;
4. Assert managed Product A still holds old state;
5. `em.refresh(A)` under READ_COMMITTED to observe the new price;
6. Rollback/cleanup;
7. Test again with B bumping version, A doing dirty update, and catching optimistic conflict.

Do not share one EntityManager for A and B; do not leave test fixtures uncommitted.

### Exercise 31. Testing L2 Cache

Enable real L2 for Product in the target provider. After an external JDBC commit:
- Read via a fresh context normally;
- Read with BYPASS L2;
- Evict entity cache;
- Re-read via a fresh context.

Observe hits/misses, SQL, and state. Why does a test with L2 disabled fail to prove cache eviction works?

### Exercise 32. Testing Query Cache

Enable provider-specific query cache; query active Products. B executes:
- UPDATE `active=false` on one Product;
- INSERT a new Product `active=true`;
- DELETE another Product.

Check membership and entity states after invalidation. Distinguish query cache and L2.

### Exercise 33. Testing Snapshot Isolation

Start transaction A under snapshot isolation, external writer B commits, then A refreshes/clears/bypasses L2. Compare against fresh transaction C. Explain why results depend on DB isolation rather than a JPA caching bug.

### Exercise 34. Production Incident Analysis

One hour after a price batch update, 10% of requests still return the old price. There are 5 app nodes, local L2 cache, Redis cache-aside, and 2 read replicas. Lay out a layer-by-layer investigation sequence:
- Writer commit;
- Primary/replica;
- Context lifetime;
- L2/Redis hits;
- Query cache;
- Invalidation event delivery;
- `@Version`;
- Metrics and logging.

### Exercise 35. Picking the Right Solution

Choose among **refresh, detach/clear, L2 eviction, cache retrieve BYPASS, fresh transaction, replica routing, events/CDC, and versioning** for each case:
1. A managed Product is stale inside a READ_COMMITTED transaction;
2. A fresh EntityManager still gets the old price from L2;
3. Active Product query includes an archived row;
4. REPEATABLE READ snapshot stays stale;
5. Node B misses invalidation;
6. External SQL fails to bump `@Version`;
7. API reads from a lagging replica;
8. Client requires immediate read-after-write.

You cannot use the same operation for all of them.

## 21. Quick Lookup Table

| Goal | Mechanism | Scope and Limitations |
|---|---|---|
| Refresh managed entity | `em.refresh(entity)` | L1 entity; does not break DB transaction snapshots |
| Drop entire context managed state | `em.clear()` | Detaches all entities; can lose dirty edits |
| Drop one managed entity | `em.detach(entity)` | Narrow scope; cascades per mapping |
| Read with fresh context | New EntityManager/transaction | Does not auto-bypass L2/replicas |
| Evict L2 entry by ID | `emf.getCache().evict(Entity.class, id)` | Factory/backend L2; does not alter L1 |
| Evict L2 entity region | `emf.getCache().evict(Entity.class)` | Increases misses |
| Evict L2 across entity types | `emf.getCache().evictAll()` | Broad scope; does not clear all query caches |
| Check L2 entry presence | `emf.getCache().contains(Entity.class, id)` | Does not prove freshness |
| Skip reading shared cache | `CacheRetrieveMode.BYPASS` | Does not auto-refresh L1 |
| Skip writing shared cache | `CacheStoreMode.BYPASS` | Does not delete existing stale entries |
| Refresh shared cache on load | `CacheStoreMode.REFRESH` | Not synonymous with `em.refresh` |
| Control query cache | Provider-specific invalidation/TTL | No portable API identical across providers |
| Guard against stale writes | `@Version` + all writers honor version | Does not auto-invalidate caches |
| External SQL with version | `SET version=version+1` / CAS `WHERE version` | Numeric version, test ORM compatibility |
| Fresh read after commit | Fresh context/transaction + primary read | Depends on isolation and routing |
| Propagate invalidation | Outbox/event bus/CDC | Subject to lag, retries, duplicates |
| Bound stale window | TTL + monitoring | Does not guarantee strict freshness |
| Multi-replica reads | Consistency-aware routing/commit tokens | Outside JPA scope |
| Diagnose cache cause | Fresh context + BYPASS + SQL stats | Requires real DB/provider tests |

## 22. Checklist Before Handling Stale Data

### 22.1. Identify Source and Consistency Needs

1. **Who is the external writer?** JDBC, ETL, SQL script, stored procedure, or another service?
2. **Has the writer truly COMMITted?** Verified via fresh connection on primary?
3. **Right database/schema/tenant/row?**
4. **Which fields did the update touch?** Did status/soft delete/relationships change?
5. **Does the use case need strict freshness, read-your-writes, bounded staleness, or a snapshot?**
6. **Do any read paths hit read replicas?** Has replication lag been measured?
7. **Does any business process use stale state for money/inventory/permissions decisions?**
8. **Can caching be restricted solely to read paths that tolerate staleness?**

### 22.2. First-Level Cache

9. **Was the entity already managed before the external writer ran?**
10. **Are there long-lived contexts, Open EntityManager In View, or extended contexts?**
11. **Does a second `em.find` return the same Java reference?**
12. **Do you need to preserve the old reference or can a fresh instance be read?**
13. **Will refresh overwrite pending changes?**
14. **If detaching/clearing, will other entities' dirty edits be lost?**
15. **Do REFRESH/DETACH cascades affect the whole graph?**
16. **Is a fresh transaction/context needed due to snapshot isolation?**

### 22.3. Shared Cache and Query Cache

17. **Is L2 truly enabled and is Product cached?**
18. **Are SharedCacheMode/@Cacheable/provider cache regions understood?**
19. **Is `Cache.evict` called with the exact Entity type and key?**
20. **Is `em.clear` being confused with L2 eviction?**
21. **Is L2 eviction being confused with refreshing managed entities?**
22. **Is `cache.retrieveMode=BYPASS` used on a clean context when needed?**
23. **Are `cache.storeMode=REFRESH/BYPASS` used for the intended goal?**
24. **Does the query cache hold stale membership after INSERT/DELETE/UPDATE?**
25. **How does the provider support provider-specific query cache invalidation?**
26. **Do all app nodes receive invalidation events equally?**
27. **Outside JPA, are there Redis/CDN/HTTP caches?**

### 22.4. Versioning and Transaction Correctness

28. **Does the entity have `@Version`?** Do all write paths honor the policy?
29. **Does external SQL increment the numeric version properly?**
30. **Have double version bumps between triggers and ORM been prevented?**
31. **Could a JPA update from an old snapshot overwrite other columns?**
32. **Are DB constraints/optimistic checks protecting business invariants?**
33. **Does `OptimisticLockException` roll back the whole unit of work?**
34. **Are retries avoiding replaying the exact stale entity?**
35. **Do retries open a new transaction and reload fresh state to reapply intent?**
36. **Are transaction snapshot staleness and cache staleness distinguished?**

### 22.5. Invalidation and Operations

37. **Does the external writer publish events after commit?**
38. **If the writer crashes, do outbox/CDC guarantee eventual invalidation?**
39. **Are event consumers idempotent and resilient to out-of-order delivery?**
40. **Are TTL fallbacks and stale-window metrics in place?**
41. **Does `evictAll` risk a cache stampede?**
42. **Can invalidation be scoped by ID instead of whole regions?**
43. **Are cache hits/misses, replica lag, and event lag monitored?**
44. **Do tests run on a production-like DB/provider/cache backend?**
45. **Do tests include an external JDBC writer bypassing the ORM?**
46. **Are stale managed entities and fresh contexts tested separately?**
47. **Are L2 and query caches tested separately?**
48. **Are optimistic conflicts tested after an external writer bumps version?**
49. **Are PII/SQL secrets kept out of observability logs?**
50. **Is the difference between "requesting a fresh read" and "guaranteeing freshness" clearly documented?**

### 22.6. Decision Tree

~~~text
App sees stale data after external SQL COMMIT
                           |
                           v
             Verified primary DB is fresh?
                    |
            +-------+--------+
            |                |
           No               Yes
            |                |
      Check writer           v
      commit/schema      Reader holds managed entity?
                             |
                      +------+------+
                      |             |
                     Yes            No
                      |             |
               refresh/detach       v
               /clear or       Fresh context still stale?
               fresh context        |
                            +-------+-------+
                            |               |
                           Yes              No
                            |               |
                    Bypass/evict L2    L1 is the primary
                    and query cache         cause
                            |
                            v
                  Still stale after bypass?
                            |
                   +--------+--------+
                   |                 |
                  Yes                No
                   |                 |
            Transaction snapshot    L2/query cache
            /replica lag / routing  invalidation
                   |
                   v
               Writing next?
                   |
                  Yes
                   |
          Check if external writer
          incremented @Version?
                   |
          +--------+---------+
          |                  |
         No                 Yes
          |                  |
   Fix version policy     Handle optimistic conflict
   + guard stale writes   and transaction rollback
~~~

## 23. Summary

When **another source updates the database directly**, JPA has no reason to automatically mutate every live object across persistence contexts. Stale data can reside in multiple independent layers: **L1**, **L2**, **query caches**, distributed system caches, DB transaction snapshots, and read replicas.

Key rules:

1. **If stale in L1:** `em.refresh` for a managed entity needing update, or `em.detach`/`em.clear`/a fresh context as appropriate. Never treat calling `em.find` again in the same context as a guarantee to hit the DB; never call refresh/clear without understanding dirty edits.
2. **If stale in L2:** use `Cache.evict` by key/region, or `CacheRetrieveMode.BYPASS`/`CacheStoreMode.REFRESH` when reading in a clean context. Never confuse L2 eviction with L1 refresh, and never assume `Cache.evict` clears query caches too.
3. **If stale due to transaction isolation or replica lag:** cache operations are not enough. Use a fresh transaction, primary/read-consistency routing, or wait on replicas per an appropriate commit token.
4. **If stale-write risk exists:** external SQL must honor `@Version`/CAS/version increments or an equivalent concurrency protocol. Cache invalidation does not replace optimistic locking.
5. **If multiple services/nodes exist:** design post-commit invalidation via events/outbox/CDC, handling lag/duplicates/out-of-order delivery, TTL, and monitoring per consistency SLA.
6. **If proving correctness:** run integration tests with an independent external JDBC writer/connection, JPA EntityManager, and target DB/provider/cache backend.

~~~text
External SQL UPDATE + COMMIT
            |
            +-- Fresh database row
            |
            +-- Stale L1 Product?      → refresh / detach / clear
            |
            +-- Stale L2 Product?      → cache eviction / BYPASS
            |
            +-- Stale query result?    → provider cache invalidation
            |
            +-- Stale replica/snapshot?→ transaction/routing policy
            |
            +-- @Version unbumped?     → fix writer contract / CAS
            |
            +-- Other nodes unaware?   → outbox / CDC / event invalidation
~~~

**Most important practical lesson:** Never try to solve all stale data by "wiping the whole cache." Identify which layer holds the stale state, protect transactions and versioning on writes, and pick a targeted refresh/invalidation mechanism verified in a real environment. When designed properly, the application captures caching benefits without sacrificing the accuracy of critical data.
