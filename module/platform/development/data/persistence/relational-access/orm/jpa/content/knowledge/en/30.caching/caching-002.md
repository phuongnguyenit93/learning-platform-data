# Distinguishing First-Level Cache and Shared Cache

When working with **JPA (Jakarta Persistence)**, developers often encounter two seemingly similar phenomena:

1. Calling `EntityManager.find(Order.class, 101L)` twice within the same transaction yet seeing only one `SELECT`.
2. Closing the current `EntityManager`, opening another `EntityManager`, calling `find` with the same ID, and sometimes **still seeing no SQL SELECT**.

The first phenomenon typically comes from the **first-level cache** (more accurately, the **persistence context / identity map**). The second phenomenon can come from the **shared cache** (commonly called the *second-level cache* or *L2 cache*), if the JPA provider and application have appropriate configuration enabled.

Both mechanisms can reduce database queries, but they **do not share the same scope, lifecycle, data representation, consistency, or level of support in the JPA specification**. Confusing them can lead an application to make wrong decisions about performance, stale data, transactions, or correctness in multi-user systems.

Example:

```java
Order first = em.find(Order.class, 101L);
Order second = em.find(Order.class, 101L);

System.out.println(first == second); // true if same managed entity
```

Within the same persistence context, JPA guarantees the **identity** of a managed entity by entity type and primary key. It is not caused by a global cache automatically sharing Java objects across all transactions.

Conversely:

```java
EntityManager em1 = emf.createEntityManager();
Order first = em1.find(Order.class, 101L);
em1.close();

EntityManager em2 = emf.createEntityManager();
Order second = em2.find(Order.class, 101L);
em2.close();

System.out.println(first == second); // Do not expect true.
```

If a shared cache is used, the JPA provider can reconstruct a managed instance in `em2` from data stored in L2 without querying the entity row from the database. However, **the Java object instance belonging to em1 does not become a shared managed object for em2**.

This lesson focuses directly on **distinguishing the first-level cache and the shared cache** in the **Caching** chapter of the **Data Persistence Relational Access ORM JPA** module. We will cover the persistence context, JPA identity semantics, cache lifecycle, configuring `@Cacheable` and `SharedCacheMode`, `EntityManagerFactory.getCache()`, cache retrieval/store hints, Hibernate examples, stale data, bulk updates, transactions, multi-tenant systems, measurement, and testing.

## 1. Map of Cache Layers Around JPA

A JPA application often has multiple cache types along the data-read path:

```text
              HTTP / Application Service
                         |
                         v
                  EntityManager
                         |
                Persistence Context
                L1 / Identity Map
                         |
                    (L1 miss)
                         |
                         v
                  JPA Provider
                         |
               Shared Cache / L2?
                         |
                    (L2 miss)
                         |
                         v
                 JDBC / Database
                         |
                      Tables
```

This is a **conceptual diagram for finding an entity by primary key**, not an exact description of every SQL statement. JPQL queries, native SQL, lazy collection loading, and the Hibernate query cache follow different paths.

### 1.1. Terms to Distinguish

| Term | Meaning |
|---|---|
| **Persistence context** | Set of managed entities with identity, state tracking, and lifecycle managed by `EntityManager` |
| **L1 cache** | Practical name commonly used for the mechanism storing managed entities in the persistence context |
| **Identity map** | Within one persistence context, one persistent identity corresponds to one managed object instance |
| **Shared cache** | Cache that can be shared across multiple persistence contexts, depending on configuration and provider capabilities |
| **L2 cache** | Common name for the shared entity-state cache, especially in Hibernate |
| **Query cache** | Caches query results or lists of result identifiers; distinct from entity cache and not a default JPA mechanism |
| **Application cache** | Cache built by the application itself, such as Spring Cache or Redis at the service/API layer |
| **Database buffer cache** | Internal RDBMS cache for pages/indexes; not synonymous with JPA L1/L2 |

**Key takeaway:** calling a mechanism a "cache" does not mean it is the same kind as the others. L1 is also where the ORM tracks changes for flushing, whereas L2 primarily reuses state across contexts.

### 1.2. Two Concepts That Should Not Be Merged

**L1** answers:

> In this unit of work, is entity ID X already managed? If so, use the exact managed object.

**L2** answers:

> Across multiple units of work, does the provider have state for entity ID X sufficient to avoid re-reading from the database?

There is no guarantee that L2 always holds the data, is always used, always skips SQL, or is always fresh when writers exist outside the ORM.

## 2. Quick Comparison Table: L1 vs. Shared Cache

| Criterion | L1 / Persistence Context | Shared Cache / L2 |
|---|---|---|
| Primary scope | One persistence context bound to an `EntityManager` | Shared across multiple persistence contexts, typically scoped to `EntityManagerFactory`/provider |
| JPA support | **Core, mandatory** for managed entities | **Optional**; determined by provider/config |
| Content type | Managed entity instances and tracked state | Entity/association state/cache entries per provider, not the same managed Java object |
| Object identity | Same persistent identity → same managed instance in context | No guarantee of same instance across EntityManagers |
| Dirty-checking tracking | Yes | Does not replace L1 for dirty checking |
| Lifetime | Follows persistence context; can outlive a transaction in an extended context | Follows cache region/EMF/provider, eviction/expiration, and configuration |
| Can be completely disabled via `@Cacheable(false)`? | **No** | Eligibility can be controlled per shared-cache mode |
| Clear/evict commands | `em.clear()`, `em.detach(...)`, close context | `emf.getCache().evict(...)`/`evictAll()` |
| Shared across applications/JVMs | No | **Not by default**; requires a provider/cache backend with distributed support |
| Does cache eviction affect managed entities? | `clear` detaches current entities | Evicting L2 **does not auto-detach** already-managed entities |
| Change synchronization | Flush/dirty checking | Provider + cache strategy/invalidation, with limits for writes outside the ORM |
| Used for `find` by ID | Yes, prioritizes already-managed object | Can be consulted by provider on L1 miss |
| Avoids all JPQL SELECTs | No | No; entity L2 differs from query result cache |
| Stale data risk | Managed state can be stale relative to DB | Cached state can become stale if invalidation/consistency is misconfigured |
| Configuration mechanism | `EntityManager` lifecycle and standard JPA operations | `shared-cache-mode`, `@Cacheable`, provider-specific config |

### 2.1. Rule of Thumb

**L1 = "the object currently being managed in this working session."**

**L2 = "data that can be reused across working sessions."**

The two mechanisms complement each other; an entity retrieved from the shared cache must still become a **managed instance of the current persistence context** when used as an entity.

## 3. What is the Persistence Context?

According to JPA, a **persistence context** is an environment managing entity instances with persistent identity and lifecycle. Typically, one `EntityManager` manages one persistence context.

Example:

```java
EntityManager em = emf.createEntityManager();

try {
    Order order = em.find(Order.class, 101L);
    order.changeStatus(OrderStatus.PAID);

    // If an appropriate transaction is active, changes can
    // be flushed via dirty checking.
} finally {
    em.close();
}
```

L1 is not merely a simple `Map<ID, Entity>`:

- It tracks managed instances.
- Guarantees identity within context scope.
- Maintains state required for dirty checking.
- Serves lifecycle operations: persist, merge, remove, flush, refresh, detach.
- Manages association proxies/collection wrappers per provider.
- Helps resolve multiple references pointing to the same entity identity.

### 3.1. Identity Map

Suppose:

```java
Order a = em.find(Order.class, 101L);
Order b = em.find(Order.class, 101L);

assert a == b;
```

Within the same persistence context, two accesses to an entity with the same persistent identity must resolve to the same managed entity instance. This prevents code from having **two different managed Java objects representing the same row while carrying conflicting states**.

### 3.2. Does Not Mean the Entity Is Always "Newest"

Suppose:

```text
T1: EntityManager A reads Order#101 status=PAID
T2: EntityManager B updates status=SHIPPED and commits
T1: EntityManager A calls find(Order, 101) again
```

If Order#101 is still managed in A, `find` typically returns the exact managed object; **it is not required to query the DB to fetch SHIPPED**. That is an identity/stability characteristic of the context, not a SQL bug.

To observe current state according to transaction/isolation semantics, the application can use `refresh`, `clear`/a new context, or manage transaction boundaries appropriately. Do not automatically refresh every entity, as unflushed changes may be lost.

## 4. A Sample Entity for Observing Cache Behavior

We use a `Product` entity with primary key, name, and price.

```java
package example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Long getVersion() { return version; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank");
        }
        name = newName;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid product price");
        }
        price = newPrice;
    }
}
```

A corresponding schema:

```sql
CREATE TABLE products (
    id       BIGINT PRIMARY KEY,
    sku      VARCHAR(100) NOT NULL UNIQUE,
    name     VARCHAR(255) NOT NULL,
    price    DECIMAL(15, 2) NOT NULL,
    version  BIGINT NOT NULL
);
```

The DDL is illustrative; ID generation and sequences are configured appropriately for the actual database. In the following sections, product ID 101 is assumed to exist.

## 5. How Does L1 Work When Calling `find`?

Example with resource-local JPA:

```java
EntityManager em = emf.createEntityManager();
try {
    Product a = em.find(Product.class, 101L);
    Product b = em.find(Product.class, 101L);
    Product c = em.find(Product.class, 101L);

    System.out.println(a == b); // true
    System.out.println(b == c); // true
} finally {
    em.close();
}
```

Conceptual flow:

```mermaid
flowchart TD
    A["em.find(Product, 101)"]
    B{"Is Product#101 already managed\nin the persistence context?"}
    C["Return same managed instance\nno need to load another entity"]
    D["Look up data via provider\nL2 if enabled/eligible"]
    E{"Is L2 data usable?"}
    F["Take cached state\nhydrate new managed entity"]
    G["Read database\nhydrate managed entity"]
    H["Register managed Product#101\nin persistence context"]

    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D --> E
    E -->|"Yes"| F --> H
    E -->|"No"| G --> H
```

This is the common model for **primary-key lookup**. JPA does not mandate that providers use L2 in these exact steps; proxies, lock modes, hints, inheritance, and cache configuration can alter the execution path.

### 5.1. Why Does the Second `find` Usually Not Issue a SELECT?

Because `Product#101` is already managed in L1. The provider returns the same instance. A cache hit here does not require L2 to be enabled.

### 5.2. Why Can a Call on a Second `EntityManager` Issue a SELECT?

`em2` has a different persistence context and does not own `em1`'s managed instance. If L2 is disabled, the entity is ineligible, or the cache entry was evicted, the provider needs to query the database.

### 5.3. Is `find` Returning null Cached Forever?

Do not assume standard JPA must negative-cache every nonexistent ID. A provider may have miss-caching mechanisms under its own policies, but caching "entity absent" is no reason to design business logic without considering the database.

### 5.4. L1 Is Not a General Query Cache

`em.find(Product.class, 101L)` leverages the identity map. However:

```java
em.createQuery(
    "select p from Product p where p.price > :min",
    Product.class)
  .setParameter("min", new BigDecimal("100"))
  .getResultList();
```

may still issue a SQL SELECT on every query even if the returned `Product`s are already managed. L1 helps **return the same Java instances** for existing IDs, but **does not by default retain every result list to skip running JPQL again**.

## 6. Is L1 Bound to the Transaction or to the EntityManager?

Importantly: **the persistence context does not always coincide exactly with a single transaction**.

In typical applications:

- `EntityManager` uses a transaction-scoped persistence context.
- Each service transaction usually has a corresponding context.
- When the transaction ends, the context is typically no longer kept as a managed context for the next request.

However, JPA also supports other scopes, such as an **extended persistence context** in certain component lifecycle models.

### 6.1. Resource-Local `EntityManager`

```java
EntityManager em = emf.createEntityManager();

em.getTransaction().begin();
Product p = em.find(Product.class, 101L);
em.getTransaction().commit();

// em is still open.
Product again = em.find(Product.class, 101L);
```

In a still-open resource-local `EntityManager`, the persistence context can continue managing the entity after a transaction ends, until `clear`/`close`/detach. Therefore, one cannot state "L1 is always cleared immediately on COMMIT" as a rule for every type of EntityManager.

### 6.2. Container-Managed Transaction-Scoped EntityManager

With Jakarta EE/JTA or a Spring transaction-bound EntityManager, the framework can manage the lifetime per transaction/request. L1 is normally not arbitrarily shared across HTTP requests.

### 6.3. Extended Persistence Context

An extended context can retain managed entities across multiple transactions belonging to the same conversational workflow. It extends identity/state duration, but increases stale-state risk and memory footprint. Do not create an extended context merely to "cache longer" instead of using L2 or application-level DTO caching.

### 6.4. `EntityManager` Is Not Thread-Safe

Do not share a mutable `EntityManager` / persistence context across multiple threads, users, or HTTP requests to exploit L1. JPA EntityManager is not designed for that kind of concurrent access. If shared caching is needed, use a shared cache/provider configured for that purpose rather than turning a persistence context into a singleton.

## 7. L1 and Dirty Checking

The persistence context needs to know the state of managed entities to detect changes:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("199.00"));

tx.commit(); // flushes managed changes per JPA semantics
```

There is no need for:

```java
em.merge(product);
```

when `product` is already managed. The provider uses dirty checking and lifecycle rules to synchronize SQL upon flush/commit.

### 7.1. L1 Holds Both Identity and Uncommitted State

Suppose a product has price 150 in the DB. The transaction reads the product and changes it to 199 without flushing yet:

```java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("199.00"));

Product q = em.find(Product.class, 101L);
System.out.println(q.getPrice()); // 199.00 on managed object
```

Calling `find` again returns the same modified object. It does not re-read price 150 just to "refresh the cache," because L1 is **the working state of the transaction**, not a simple read-only cache copy.

### 7.2. Shared Cache Does Not Replace L1 for Dirty Checking

L2 does not hold a system-wide managed Java `Product` singleton for multiple transactions to mutate concurrently. Doing so would risk exposing transaction A's uncommitted changes to transaction B; JPA keeps identity and dirty tracking per persistence context to isolate them.

### 7.3. Flushing and Visibility

`em.flush()` synchronizes pending changes to the database within the current transaction; **it does not commit**. Whether other transactions see the changes depends on isolation and commit. Do not use cache hits/misses to infer that uncommitted data has been published to all contexts.

## 8. L1 Lifecycle: `detach`, `clear`, `close`, `refresh`

Four key operations:

```java
em.detach(product);
em.clear();
em.close();
em.refresh(product);
```

They do not all "clear the cache" in the same sense.

### 8.1. `detach(entity)` — Stop Managing One Entity

```java
Product p = em.find(Product.class, 101L);
em.detach(p);
```

`p` is no longer tracked by the persistence context. Modifications after detachment do not auto-flush as managed changes. The entity can later be reloaded as a managed instance in a context.

Note that cascading DETACH can affect associations configured with cascade; do not assume detaching one object is always isolated from the rest of the graph in every mapping.

### 8.2. `clear()` — Detach All Managed Entities

```java
em.clear();
```

All managed entities in the context are detached. The next `find` cannot simply return the old managed entry from L1; the provider may read from L2 or the database.

**Risk:** unflushed changes may not be saved upon detach/clear. When pending changes must be kept:

```java
em.flush();  // Within an appropriate transaction.
em.clear();  // Then detach.
```

However, flush can push many pending updates; you must understand the unit of work rather than applying it mechanically.

### 8.3. `close()` — End the EntityManager

```java
em.close();
```

For an application-managed EntityManager, `close` ends management of the corresponding context. Previous objects can no longer be used as managed instances of the closed EM.

In container-managed environments, lifecycle and permission to call `close()` are managed by the container/framework; do not manually close an injected EntityManager if the container contract forbids it.

### 8.4. `refresh(entity)` — Reload State According to Database Semantics

```java
Product p = em.find(Product.class, 101L);
em.refresh(p);
```

`refresh` replaces the managed entity's state with database data read by the provider (potentially with appropriate locks/hints), rather than returning the existing L1 state. It can **overwrite unflushed changes** on that object.

Do not use `refresh` to resolve conflicts by silently discarding user changes. Its usage must belong to a clear transaction/consistency policy.

### 8.5. Impact on the Shared Cache

`em.clear()` or `em.detach(p)` alters **persistence context membership**, not a portable command to "wipe all shared cache entries." Conversely, `emf.getCache().evict(Product.class, 101L)` targets the shared cache and does not make an already-managed `Product#101` in the current EM vanish.

## 9. `contains` on EntityManager vs. `contains` on Cache

Two easily confused APIs:

```java
em.contains(product);
```

and:

```java
emf.getCache().contains(Product.class, 101L);
```

Meanings:

| API | Question Answered |
|---|---|
| `em.contains(product)` | Is this Java object currently managed in em's persistence context? |
| `emf.getCache().contains(Product.class, 101L)` | Does the shared cache hold an entry for this entity identity per the cache API? |

### 9.1. An Entity Can Be Managed Without Being in L2

```java
Product p = em.find(Product.class, 101L);
boolean managed = em.contains(p); // true if p is managed
```

Even when `shared-cache-mode=NONE`, the managed check remains meaningful and can return true.

### 9.2. An Entity Can Be in L2 Without Being Managed in the Current EM

Suppose EM1 closed after reading Product#101 and the provider placed state in L2. Newly opened EM2 has not loaded the entity yet:

```java
boolean inShared =
    emf.getCache().contains(Product.class, 101L);

// EM2 does not yet have a managed Product#101 just because inShared == true.
```

Calling `em2.find` can instantiate a managed instance in EM2 from the cached state.

### 9.3. `Cache.contains` Is Not a Consistency Proof

Even if `contains` returns true, data can be evicted or changed between checking and using it. Do not use `contains` as a correctness/concurrency condition. It is an API for observing cache state, not a database lock or authorization check.

## 10. What Is the Shared Cache / L2 Cache?

The **shared cache** allows the provider to reuse cached entity state across multiple persistence contexts. It usually lives at the `EntityManagerFactory`/SessionFactory scope and can use a configured cache backend.

Example flow:

```text
EntityManager A
   L1 A: does not have Product#101 yet
   -> DB SELECT -> hydrate Product#101
   -> Provider may store entity state in L2
   -> L1 A manages Product instance A
   close A

EntityManager B
   L1 B: does not have Product#101 yet
   -> L2 hit for Product#101
   -> hydrate Product instance B
   -> L1 B manages Product instance B
   -> does not necessarily SELECT the entity row from DB
```

Points to remember:

- **L2 is not a shared persistence context.**
- Entity instances in A and B **do not share Java identity**.
- It only caches state/entries sufficient for the provider to materialize objects when appropriate.
- Cache misses, eviction, expiration, lock hints, bypasses, or SQL from associations can still occur.
- L2 is an optional feature depending on configuration/provider.

### 10.1. What Data Can Reside in L2?

Depending on the provider:

- Persistent state of eligible entities.
- Certain association/collection state if supported and separately configured.
- Cache entries related to versions/identifiers.

Do not assume L2 contains:

- Every entity in the persistence unit.
- Every JPQL query result.
- Entire entity object graphs.
- JDBC ResultSets.
- Managed object identities of persistence contexts.
- Computed API response values that were not separately cached.

### 10.2. Shared Cache Is Not Automatically a Distributed Cache

An L2 cache implemented in-process inside one JVM does not automatically synchronize with caches in other JVMs. When deploying multiple application instances:

```text
App node A -> L2 cache A
App node B -> L2 cache B
App node C -> L2 cache C
```

For cross-node consistency/invalidation, a supporting backend/cluster topology or an appropriate eviction policy is needed. "Shared" here primarily means **shared across persistence contexts**, not "shared across every server in the entire system."

## 11. Why Can L2 Improve Performance?

Suppose the `Product` table holds a catalog that rarely changes but is read frequently:

```text
10,000 requests/hour
Each request creates a separate EntityManager/transaction
Many requests repeatedly read 200 popular products
```

L1 only helps **within each individual request/context**. Once the request finishes, that locally managed cache does not help the next request. L2 allows state for those 200 popular products to be reused across requests, reducing:

- How often the database must read entity rows by ID.
- Data transferred over JDBC/network.
- CPU for row deserialization and SQL execution in some workloads.
- Latency of repeated primary-key lookups.

However, benefits depend on hit rate, entry sizes, eviction rate, and consistency management cost. For frequently changing data or data rarely read repeatedly, L2 can consume RAM and overhead for little gain.

### 11.1. Suitable Workloads

Usually worth considering:

- Country code tables, currency metadata, relatively static catalogs.
- Repeatedly read product/reference data.
- Entities with a very high read-to-write ratio.
- Datasets small enough with enough access locality to achieve good hit rates.

### 11.2. Workloads Requiring Caution

- Inventory quantities or seat counts that change constantly.
- Payment states requiring strong freshness/transactional consistency.
- Sensitive tenant data with complex invalidation.
- Very large entities or short-lived entities.
- Bulk SQL/JDBC writers frequently modifying the DB outside the provider.

There is no universal list saying "always cache Product, never cache Order." Evaluate based on **frequency, consistency, invalidation, and measurement**.

## 12. What Does the JPA Specification Define for Shared Cache?

Jakarta Persistence includes standard components:

- `@Cacheable` on entities.
- `SharedCacheMode` for the persistence unit.
- `EntityManagerFactory.getCache()` returning `jakarta.persistence.Cache`.
- `CacheRetrieveMode` and `CacheStoreMode` controlling shared-cache usage in supported operations.
- Standard properties/hints under the `jakarta.persistence.cache.*` namespace in modern Jakarta Persistence.

However, **JPA does not require every provider to implement the same cache topology or the same number of SQL statements**. Whether an actual shared cache exists, cache eviction policies, backends (heap/off-heap/distributed), query caches, and statistics are generally provider-specific.

### 12.1. Minimum Always Present

`EntityManager` must manage the persistence context/identity of managed entities according to JPA semantics; that is the mechanism developers call L1.

### 12.2. Shared Cache Is Optional

If the provider does not enable or support L2 under the configuration, the application still runs JPA normally. `@Cacheable(true)` is not a command guaranteeing zero SQL, and `emf.getCache()` does not mean cache entries are definitely stored.

## 13. `SharedCacheMode`: Controlling Which Entities Are Eligible

Standard enum:

```java
import jakarta.persistence.SharedCacheMode;
```

Main values:

| Value | Intent |
|---|---|
| `ALL` | Allows caching all entities/eligible state in the persistence unit per shared-cache semantics |
| `NONE` | Disables shared caching for the persistence unit |
| `ENABLE_SELECTIVE` | Caches only entities marked `@Cacheable(true)` |
| `DISABLE_SELECTIVE` | Caches by default, except entities marked `@Cacheable(false)` |
| `UNSPECIFIED` | No specific policy mandated; behavior depends on the provider |

### 13.1. Recommendation for Explicitness

For systems needing clear control, `ENABLE_SELECTIVE` is usually easier to review:

```text
By default, entities are not placed into the shared cache.
Developers only annotate @Cacheable(true)
on types that have been evaluated for performance and consistency.
```

Conversely, `ALL`/`DISABLE_SELECTIVE` can result in more entity types being cached than intended as the system grows.

### 13.2. `UNSPECIFIED` Should Not Be a Production Assumption

`UNSPECIFIED` leaves behavior up to the provider. If the application depends on the presence or absence of L2, choose an explicit mode/config and verify it on the provider in use.

### 13.3. `ALL` Does Not Mean "Every SELECT Hits"

Shared caching eligibility does not mean every entity ID already has an entry, every query result is cached, or data is preloaded. The cache still has misses/evictions/lock constraints; `ALL` does not make JPQL query caching default.

## 14. Configuring `shared-cache-mode` in `persistence.xml`

Persistence unit example using Jakarta Persistence:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="catalogPU"
                      transaction-type="RESOURCE_LOCAL">
        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>
        <class>example.catalog.Product</class>

        <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/catalog"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="catalog_user"/>
            <!-- Real passwords/credentials must be managed securely. -->
        </properties>
    </persistence-unit>
</persistence>
```

This is a **structural illustration**, not a standalone runnable application config: JDBC password/secret management, JPA provider/driver dependencies, transaction setup, and actual cache backend configuration are needed. With Spring Boot, properties can be passed via `spring.jpa.properties.*` per the framework/provider; `persistence.xml` is not strictly required.

### 14.1. Alternative: Properties When Creating EntityManagerFactory

Jakarta Persistence provides an API:

```java
Map<String, Object> props = new HashMap<>();
// Provider/container-specific bootstrap properties.
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("catalogPU", props);
```

A persistence unit's shared cache policy is usually declared via metadata/container/provider config. Do not invent a property key to override `SharedCacheMode` if the provider has not documented it.

### 14.2. Shared Cache Mode Only Specifies Eligibility

Even when `ENABLE_SELECTIVE` is chosen, **the backend/region factory and provider strategy** may still need configuration. Do not treat a single line of XML as proof that L2 is actually operating.

## 15. `@Cacheable`: Selecting Entities for Shared Cache

When mode is `ENABLE_SELECTIVE`:

```java
package example.catalog;

import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;

@Cacheable(true)
@Entity
public class Product {
    // ... persistent fields, @Id, @Version ...
}
```

`@Cacheable(true)` expresses that Product **is opted in** for shared caching under the appropriate metadata policy.

With `DISABLE_SELECTIVE`, a sensitive or frequently changing entity can be marked:

```java
@Cacheable(false)
@Entity
public class LiveInventory {
    // ... fields ...
}
```

### 15.1. Do Not Confuse `@Cacheable(false)` with Disabling L1

`@Cacheable(false)` **does not forbid the EntityManager from managing the entity in the persistence context**. You can still do:

```java
LiveInventory a = em.find(LiveInventory.class, 7L);
LiveInventory b = em.find(LiveInventory.class, 7L);

System.out.println(a == b); // true when same managed entity
```

Even when the entity does not participate in the shared cache.

### 15.2. Do Not Assume Every Mode Interprets the Annotation identically

`SharedCacheMode` determines how selective eligibility is interpreted. With `ALL` or `NONE`, do not deduce behavior from the annotation alone while ignoring the persistence-unit policy. Understand the full metadata and provider setup.

### 15.3. Associations Are Not Necessarily Cached Alongside the Entity

Having `Product` eligible for shared cache does not mean:

```java
product.getReviews();
product.getCategories();
```

are returned from L2. Lazy collections/associations have their own strategies and cacheability per provider. `@Cacheable` on the root does not promise caching the entire object graph.

## 16. JPA Cache API: Inspecting and Evicting Shared Entries

Jakarta Persistence provides:

```java
import jakarta.persistence.Cache;
import jakarta.persistence.EntityManagerFactory;

Cache cache = emf.getCache();
```

Useful methods:

```java
boolean cached = cache.contains(Product.class, 101L);
cache.evict(Product.class, 101L);
cache.evict(Product.class);
cache.evictAll();
```

Meanings:

| API | Purpose |
|---|---|
| `contains(Entity.class, id)` | Checks if the shared cache holds an entry for the given identity |
| `evict(Entity.class, id)` | Evicts the entry of one entity identity from the shared cache |
| `evict(Entity.class)` | Evicts entries of an entity class from the shared cache |
| `evictAll()` | Requests eviction of all entity entries managed through the shared cache |

### 16.1. Eviction Example After a Change Outside the ORM

Suppose a JDBC integration job updates the price of Product#101 **outside the JPA provider**, and the application knows for sure that the job has committed.

```java
EntityManagerFactory emf = ...;

// Only after confirming the external writer has committed:
emf.getCache().evict(Product.class, 101L);
```

This requests **L2 to stop reusing that cached entry** on subsequent loads.

**However, it does not mean every currently open EntityManager has reloaded Product#101.** If a context already manages Product#101 in L1, it still keeps its own instance. Thus:

```java
emf.getCache().evict(Product.class, 101L);

// If em already manages Product#101:
Product p = em.find(Product.class, 101L);
// p can still be the exact old instance in L1!
```

To control state in an existing context, use `refresh` or a new context under an appropriate transaction policy.

### 16.2. Eviction Is Not Rollback

`cache.evict(...)` only affects cache state; **it does not roll back a database transaction** and does not delete the entity row in the DB. Conversely, `em.remove(product)` is a persistence lifecycle operation leading to DELETE on flush/commit, not merely "removing an entry from L2."

### 16.3. Evict Does Not Fix Every Data Source

If the application also uses Spring Cache, a Redis API response cache, or a CDN cache, `EntityManagerFactory.getCache().evict(...)` does not automatically clear all those layers. Ownership/invalidation must be clearly defined for each layer.

### 16.4. Do Not Use `evictAll()` as a Routine Solution

Clearing the entire cache can trigger a **cache stampede**: many requests simultaneously forced to hit the DB again. Prefer eviction by entity identity/region when changed data can be identified; only use full-cache eviction deliberately.

## 17. Shared Cache Hints: Reading from and Writing to Cache

Jakarta Persistence defines:

```java
import jakarta.persistence.CacheRetrieveMode;
import jakarta.persistence.CacheStoreMode;
```

Two control groups:

**CacheRetrieveMode**

- `USE`: provider is allowed to use the shared cache when reading per supported semantics.
- `BYPASS`: bypass the shared cache when retrieving data per operation/hint.

**CacheStoreMode**

- `USE`: use normal cache storage behavior.
- `BYPASS`: do not store results in the shared cache per operation/hint.
- `REFRESH`: request refreshing/updating the shared cache according to the store/operation semantics.

### 17.1. Example: `find` Bypassing Shared Cache

```java
Map<String, Object> properties = new HashMap<>();
properties.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS);
properties.put(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.USE);

Product product =
    em.find(Product.class, 101L, properties);
```

Goal: avoid reading cached entity state from the shared cache when the provider needs to load Product#101.

**Crucial point:** if Product#101 **is already managed in L1**, the cache retrieve hint **does not turn `find` into a forced DB query**. Persistence context identity still takes precedence for managed entities. To reload managed state, look at `refresh` or a fresh context.

### 17.2. Query Hint Example

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.price >= :minPrice",
        Product.class)
    .setParameter(
        "minPrice", new BigDecimal("100.00"))
    .setHint(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS)
    .getResultList();
```

This is a hint for **shared entity caching** during the query operation per provider capability; it is not a standard API to enable/disable a **JPQL query result cache**. The query can still issue SQL to identify result rows.

### 17.3. Refreshing Shared State

Example:

```java
Map<String, Object> properties = new HashMap<>();
properties.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS);
properties.put(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH);

Product latest =
    freshEntityManager.find(
        Product.class, 101L, properties);
```

Intent: read without relying on L2's cached value and request the shared cache to be updated when appropriate. The name `freshEntityManager` intentionally emphasizes **no Product#101 is already managed in L1** in this context.

### 17.4. Selection Table

| Retrieve | Store | Typical Intent |
|---|---|---|
| `USE` | `USE` | Use default shared-cache policy |
| `BYPASS` | `USE` | Do not read from L2, but allow storing results |
| `BYPASS` | `BYPASS` | Bypass both reading and storing in shared cache when supported by the operation |
| `BYPASS` | `REFRESH` | Re-fetch from appropriate source and refresh shared cached data |

These modes do not replace transaction isolation or "guarantee the database has the system-wide latest state" when there are multiple writers, replicas, or async replication.

### 17.5. Namespaces in Legacy Code

JPA applications prior to migrating to Jakarta may show:

```text
javax.persistence.cache.retrieveMode
javax.persistence.cache.storeMode
```

Modern Jakarta Persistence uses the `jakarta.persistence` package and corresponding property namespace. Do not mix the two generations uncontrollably within the same project.

## 18. Three Easily Confused Operations: `clear`, `refresh`, `evict`

Put side by side in one table:

| Operation | Primary Target | Impact on Managed Java Object | Impact on DB |
|---|---|---|---|
| `em.clear()` | L1 of current EntityManager | Detaches all managed entities | Does not directly modify DB |
| `em.detach(entity)` | L1 of current EntityManager | Detaches specific entity | Does not directly modify DB |
| `em.refresh(entity)` | Managed entity in L1 | Overwrites/reloads state via DB operation | Appropriate SELECT/refresh; does not auto-commit |
| `emf.getCache().evict(Entity.class, id)` | Shared cache | Does not auto-detach instance in L1 | Does not modify DB row |
| `emf.getCache().evictAll()` | Shared cache | Does not auto-detach all managed entities | Does not modify DB row |
| `em.remove(entity)` | Persistence lifecycle | Entity transitions to removed state | Can DELETE on flush/commit |

### 18.1. Stale State Story

```text
EM-A already manages Product#101 price=100 (L1-A)
L2 also has Product#101 price=100
JDBC job commits price=120

Application calls L2 evict(Product#101)

Newly opened EM-B finds Product#101 -> can read price=120
EM-A calls find Product#101 -> can still see price=100
```

Eviction helped **future cache lookups** avoid the stale L2 entry, but **did not refresh L1-A**.

### 18.2. When to Use a New Context?

For independent requests, giving each transaction/request an appropriate persistence context is the standard approach. There is no need to sprinkle `clear()` after every repository call; clean scope and transaction boundaries are usually easier to understand than manual cache calls everywhere.

## 19. Query Cache Is Neither L1 Nor Entity L2

This is a major source of confusion:

```java
em.createQuery(
    "select p from Product p " +
    "where p.price >= :minPrice",
    Product.class)
  .setParameter(
      "minPrice", new BigDecimal("100.00"))
  .getResultList();
```

Running it twice can still generate **two SELECT statements** even though:

- The same persistence context holds managed Product entities (L1).
- The shared cache holds states for many Products (L2).

Why? The query needs to determine **which IDs match the predicate** according to database state. Caching entities by ID does not automatically build a general index for arbitrary predicates like `price >= :minPrice`.

### 19.1. What Does a Query Result Cache Do?

Some providers like Hibernate offer an optional **query cache**, which can cache configured query results (typically involving identifiers or scalar results) and invalidation metadata. This is a **different** layer from entity state L2:

```text
Query cache:
    "select p ... where price>=100" + params
        -> IDs [101, 105, 108]

Entity L2:
    Product#101 -> cached state
    Product#105 -> cached state
    Product#108 -> cached state

Persistence context:
    Managed Product objects of one EntityManager
```

If the query cache hits while entity states are absent from L2, the provider may need extra database reads to hydrate entities. Query cache and L2 typically complement each other when used; **enabling one does not mean the other automatically works well**.

### 19.2. Query Cache Is Not Part of the Portable JPA Contract

There is no standard Jakarta Persistence annotation/hint guaranteeing "cache the results of any JPQL query for 10 minutes." Specific features live in Hibernate/the provider or an application cache.

Hibernate-specific example:

```java
List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.sku like :prefix",
        Product.class)
    .setParameter("prefix", "BOOK-%")
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

The hint only takes effect when Hibernate query caching is properly configured/enabled, the version/provider supports it, and the data is eligible. It is not standard JPA, and it does not automatically solve cache invalidation with external writers.

### 19.3. Do Not Cache Query Results Indiscriminately

Query results depend on:

- Parameter values.
- Sorting, pagination, tenant filters.
- Newly inserted/deleted data, not just updates to already-cached entities.
- Changes in related tables/JOINs.
- Transaction consistency.

Thus, results of `select Product where price>=100` can become **stale in membership** if product prices or the product list changes. You must consider invalidation, query spaces, TTL, and freshness requirements per use case.

## 20. Hibernate: Configuring L2 Is More Specific Than Standard JPA

In practice, Hibernate typically uses a separately configured cache backend/region factory and concurrency strategy.

### 20.1. Required Components

A typical Hibernate L2 configuration needs:

1. Appropriate Hibernate version.
2. Cache integration module (e.g., JCache integration, per version).
3. Compatible cache provider/backend.
4. Provider-specific properties enabling L2 and selecting the region factory.
5. Metadata selecting entity/collection regions and access strategies.
6. Measuring hit/miss and verifying invalidation against a real DB.

Do not assume `@Cacheable(true)` is enough without supplying a backend or verifying region setup.

### 20.2. Conceptual Example with JCache Backend

In an appropriate Hibernate configuration:

```properties
# Property names belong to Hibernate, not JPA standard.
hibernate.cache.use_second_level_cache=true

# When using Hibernate JCache integration (module/backend required):
hibernate.cache.region.factory_class=jcache

# Query cache is a separate option, not enabled just because L2 exists.
hibernate.cache.use_query_cache=false
```

The `jcache` alias and property/backend options must be verified against the exact **Hibernate version**. With Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=jcache
```

These lines only illustrate how to pass properties, **not a complete production configuration**. You must still add the right dependencies, JCache provider, cache region configs, sizing/expiry, and support for your current environment.

### 20.3. Hibernate `@Cache`

Beyond JPA `@Cacheable`, Hibernate has an annotation to choose concurrency strategy:

```java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    // ... @Id, @Version, fields ...
}
```

`@Cache` here is **org.hibernate.annotations.Cache**, not `jakarta.persistence.Cache`. `CacheConcurrencyStrategy` and supported strategies depend on the provider/backend; choose according to write behavior and consistency requirements.

### 20.4. Commonly Mentioned Concurrency Strategies

| Strategy | Conceptual Meaning | Warning |
|---|---|---|
| `READ_ONLY` | Suitable for nearly immutable cached entities | Should not be used for entities with legitimate updates |
| `READ_WRITE` | Supports applications with both reads/writes via appropriate invalidation/locking | Requires backend/provider support and concurrency testing |
| `NONSTRICT_READ_WRITE` | Accepts a brief inconsistency window in exchange for lower overhead in some workloads | Unsuitable when stale reads are unacceptable |
| `TRANSACTIONAL` | Aims to integrate cache with transactional consistency per backend | Not every cache backend supports it; complex configuration |

Not every strategy is available/recommended across all versions or providers; the table illustrates **trade-offs**, not a replacement for the API docs of the deployed version.

### 20.5. Collection Caching Is Configured Separately

Hibernate example:

```java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE)
private Set<ProductReview> reviews = new HashSet<>();
```

This is an example of a **collection cache region**, not standard JPA. Using it requires the `ProductReview` entity, proper mapping/schema, and the corresponding backend strategy. Caching collection membership does not necessarily cache the state of every child entity. When an association changes from another writer, invalidation is even more complex than caching entities by ID.

### 20.6. Do Not Enable Caching Just to Hide N+1

If an endpoint loads 100 products and then touches a lazy collection for each product, it can issue 100 SQL queries. L2 may reduce some queries on hits, but proper design should evaluate:

- DTO projections for lists.
- `JOIN FETCH` on one association within reasonable bounds.
- Batch fetching/subselect fetching.
- Querying ID sets and aggregations as needed.

Caching cannot fix a fundamentally flawed fetch plan, especially when entries are cold or evicted.

## 21. L2 and Transactions: Who Sees Changes When?

Database versions change by transaction:

```text
T1: reads Product#101 price=100, version=3
T2: reads Product#101 price=100, version=3
T1: UPDATE price=120 -> version=4, commit
T2: still holds Product#101 price=100 in L1-T2
```

After T1 commits, the provider may update/evict the L2 entry per strategy. However, T2 holds its own managed object and may still see the old snapshot/state in L1. The existence of L2 does not force T2 to refresh its entity.

### 21.1. L1 Must Preserve Identity and Unit-of-Work State

Mutating a managed Product's state mid-flight simply because L2 changed could break dirty checking, business calculations, and object-level repeatable-read expectations. Therefore, do not treat L1 as a live view automatically synced with every writer.

### 21.2. L2 Consistency Depends on Provider and Cache Strategy

In a deployment:

- A transaction commits.
- The provider updates or evicts the cache entry.
- New transactions can receive valid cached state.

However, there are edge cases:

- Transaction rollback.
- DB connection failure after a cache operation.
- Application nodes using independent cache regions.
- Native SQL/JDBC not notifying the ORM.
- Data changed by external batches/triggers.
- Cache TTL and replica lag.

Correctness must be designed at the **database/transaction/version level**, rather than assuming L2 always serves fresh state.

### 21.3. `@Version` Protects Updates, Not Always Fresh Reads

An entity with `@Version` cached in L2 can still be returned with an older version snapshot if a reader previously loaded it into L1. When that transaction tries to update, the optimistic check can detect the changed version; however, **the user may have already seen stale information** before writing.

If the requirement is to always see the latest state, use an appropriate read strategy (transaction/isolation, cache bypass, refresh, primary/replica routing, update events). `@Version` is not a "freshness guaranteed" mechanism for every GET.

## 22. Writers Outside JPA: A Major Source of Stale Cache

Suppose:

```text
Application A (Hibernate/JPA) reads Product#101 -> L2 stores price=100.
Data import job (JDBC/native SQL) updates price=120 and COMMITs.
Application A opens a new EntityManager -> L2 may still return price=100.
```

The JPA provider **does not automatically know about every DB change** if another writer bypasses the integration/invalidation paths monitored by the provider.

### 22.1. Native SQL Update

```sql
UPDATE products
SET price = 120
WHERE id = 101;
```

There is no portable JPA contract forcing every L2 provider to recognize SQL executed outside EntityManager and update the cache immediately.

### 22.2. Bulk JPQL Update

```java
em.createQuery(
        "update Product p " +
        "set p.price = p.price * 1.05 " +
        "where p.sku like :prefix")
    .setParameter("prefix", "BOOK-%")
    .executeUpdate();
```

Bulk mutations bypass per-entity lifecycle/managed state synchronization. Some providers like Hibernate can perform cache invalidation by query spaces/regions for bulk statements they know about, but **do not assume this is portable and flawless across all native SQL, stored procedures, or triggers**.

### 22.3. Three Mitigation Strategies

1. **Do not cache entities with many external writers** if consistency requirements are strict.
2. **Coordinate invalidation:** jobs/events trigger cache eviction after commit, by entity ID or appropriate region.
3. **Read from controlled sources** for operations requiring freshness: cache bypass, fresh context, appropriate DB/transaction strategy.

If choosing event-driven invalidation, you must handle event delivery failures, duplicate events, ordering, and multi-node propagation. A dropped "evict event" due to a network error can leave the cache stale for an extended time.

### 22.4. TTL Is Not a Proof of Freshness

A 5-minute TTL only caps entry lifetime in the cache backend (plus refresh/expiry details); **it does not guarantee data is always fresher than 5 minutes in business terms** when replication lag, stale reload sources, or event delays exist. For financial/payment data, a stronger freshness contract than an arbitrary TTL is needed.

## 23. Entity Cache vs. Application Cache

An application might use:

```java
@Cacheable("productSummaries")
public ProductSummary getSummary(Long id) {
    ...
}
```

Note: `@Cacheable("productSummaries")` in this example is the **Spring Cache annotation** (`org.springframework.cache.annotation.Cacheable`), **not JPA `jakarta.persistence.Cacheable`**.

The name collision easily causes confusion:

| Annotation/API | Package | What Does It Cache? |
|---|---|---|
| JPA `@Cacheable` | `jakarta.persistence.Cacheable` | Metadata for entity eligibility in shared persistence cache |
| Spring `@Cacheable` | `org.springframework.cache.annotation.Cacheable` | Method return values by application-defined key/cache backend |
| Hibernate `@Cache` | `org.hibernate.annotations.Cache` | Provider-specific entity/collection region strategy |

### 23.1. Spring Cache Can Cache DTOs

For example, `ProductSummary` containing ID, name, price, and public fields. Caching service results can save both JPA queries and DTO mapping, but:

- Keys must distinguish tenant/role if responses differ.
- Choose TTL/invalidation when Product changes.
- Do not cache sensitive data into broad scopes.
- Do not rely on Spring Cache to manage Hibernate L1/L2.

### 23.2. Two Caches Can Coexist

```text
HTTP GET /products/101
 -> Spring Cache lookup ProductSummary
     miss
 -> Service / JPA EntityManager
     L1 lookup Product
       miss
     L2 lookup Product state
       hit or miss
 -> map ProductSummary
 -> Spring Cache store summary
```

These are **three distinct types of cached state** with different lifecycles, keys, and invalidation rules. The more cache layers you have, the clearer consistency ownership and cache metrics must be.

## 24. Consistency Across Update Scenarios

| Scenario | Can L1 See Stale State? | Can L2 Hold Stale State? | Action to Consider |
|---|---|---|---|
| Another transaction modifies same entity | Yes, as instance is managed | Depends on provider/strategy | Refresh/new context if needed; @Version on update |
| UPDATE via managed JPA and commit | Other contexts can be stale | Provider may invalidate/update | Test cache strategy/transactions |
| Bulk JPQL UPDATE | Yes | Depends on provider invalidation | Clear/refresh; review L2 rules |
| JDBC/native SQL outside provider | Yes | Clear risk | Invalidation or cache bypass |
| DB trigger modifies related table | Yes | Possibly | Avoid caching sensitive relations or sync invalidation |
| Row deleted outside ORM | Old context may retain entity | Stale entry may persist | Evict, verify DB, constraints |
| Entity moves tenant/role scope | Can cause security issue if cache/keys wrong | Possibly | Tenant isolation/keys and access checks |
| L2 entry expires by TTL | L1 not directly affected | Entry removed/expired | Next load uses L2 miss path |
| `em.clear()` | Objects detached | Not cleared by this operation alone | L2 cache remains active |
| `emf.getCache().evictAll()` | Managed objects keep state | L2 entries evicted | Fresh context/read needed |

### 24.1. Do Not Use Cache to Enforce Access Control

If the same Product ID can be viewed by user A but not user B, having Product in L2 grants no permissions to B. Every query/API must still enforce authorization/tenant filtering at the proper layer.

### 24.2. Do Not Modify the DB Manually and Only Clear One EntityManager

If an external job updates Product#101 and the application calls `em.clear()` on one EM, another EM can still use the stale L2 entry. You must identify accurately **which cache layer** holds the stale state.

## 25. Multi-Tenant Caching: Security Boundaries

A multi-tenant system requires careful attention:

```text
Tenant A: Order #101
Tenant B: Order #101
```

If the DB schema has a composite key `(tenant_id, order_id)`, the JPA identity mapping must accurately reflect the key; if the provider uses multi-tenancy integration, cache keys must properly distinguish tenants per the supported mechanism.

### 25.1. Entity Identity and Cache Key

JPA identity normally relies on **entity type + primary key** within a persistence context, along with discriminator/tenant semantics configured by the provider. If two tenants share the same numeric ID and the application maps IDs incorrectly, the problem is not just caching: entity identity mapping and authorization are broken as well.

With provider-specific multi-tenancy, verify that L2 cache keys/regions include tenant context according to documentation—do not guess.

### 25.2. Shared Cache Does Not Know Who Has Permission

Even when Product#101 sits in L2, a REST call must still verify:

```text
authenticated principal
 + tenant/organization boundary
 + resource-level ownership
 + field-level permissions
```

Never return a raw entity merely on a cache hit. L2 is a data source, not an access-control decision.

### 25.3. Risk of Caching Queries or DTOs with Tenant-Missing Keys

Incorrect example in an application cache:

```text
cacheKey = "orders:page:0:size:20"
```

when the response depends on the tenant. A proper key must distinguish tenant + filter + sort + page/cursor + permission view where needed. Provider-specific query caches must also be verified with tenant filters and security parameters.

### 25.4. When Not to Enable Shared Cache?

If data spans multiple tenants, permissions change frequently, or invalidation is complex, proactively disable shared entity caching for those types rather than betting security/correctness on unproven isolation.

## 26. L1/L2 and Optimistic Locking

With entity:

```java
@Entity
public class Product {
    @Id
    private Long id;
    @Version
    private Long version;
    // ...
}
```

Two contexts:

```text
EM1: Product#101 version 7, price=100
EM2: Product#101 version 7, price=100

EM1 updates -> DB version 8, price=120
EM2 tries to update v7 state
   -> Optimistic locking check should detect stale write
      when the provider executes appropriate versioned DML.
```

### 26.1. L1 Manages State, @Version Detects Conflicts

L1 does not stop two EntityManagers from updating the same row; each context holds its own managed state. `@Version` checks state at database write/flush/commit time, reducing lost-update risk.

### 26.2. L2 Does Not Replace @Version

If Product#101 is hydrated from L2 into EM2, EM2 still needs optimistic locking when modifying the entity. Cached state does not grant a "guaranteed write success" just because of an L2 hit.

### 26.3. @Version Does Not Guarantee Cache Freshness on Read

A GET API can read old state from L1 or an inconsistently configured L2 before a user submits an update. A version check at write time protects against lost updates, but does not erase the fact that the user saw stale info. For data needing fresh reads, design bypass/invalidation/transactions appropriately.

### 26.4. Bulk DML May Skip Per-Entity Version Handling

```java
em.createQuery(
    "update Product p set p.price = :price " +
    "where p.id = :id")
  .setParameter("price", new BigDecimal("120"))
  .setParameter("id", 101L)
  .executeUpdate();
```

Under JPA bulk update semantics, this statement does not automatically apply per-entity optimistic locking and version increments like managed entity dirty checking. If the operation needs a version guard, add an explicit version predicate and increment, check affected rows, and handle L1/L2 stale state per provider/cache config.

## 27. Cache and Lazy Associations

An entity:

```java
@Entity
public class Category {
    @Id
    private Long id;

    @OneToMany(mappedBy = "category",
               fetch = FetchType.LAZY)
    private List<Product> products;
}
```

If Category#10 is L2 cached, calling:

```java
Category category = em.find(Category.class, 10L);
category.getProducts().size();
```

can still issue SQL to load products. Because:

1. The lazy collection may not be initialized yet.
2. Caching Category entity state does not necessarily include collection membership.
3. Collection caching may be off or miss.
4. Hydrating Product entities also requires appropriate L1/L2/database reads.

### 27.1. Entity L2 ≠ Collection L2 ≠ Query Cache

```text
Category#10 entity cache:
    name, version, scalar fields

Category#10.products collection cache:
    list of Product IDs / collection metadata (provider-specific)

Product entity cache:
    Product#101, Product#102 states

Query cache:
    results of a chosen JPQL/SQL query
```

Enabling just one layer does not force all other layers to be ready.

### 27.2. N+1 Can Still Exist

Returning 100 categories and serializing `category.getProducts()` can issue many lazy SELECTs without batching/fetching. L2 hit rate is not the primary design solution for N+1.

### 27.3. Do Not Fetch Every Collection with JOIN Just to Reduce Cache Misses

A query JOIN FETCHing multiple to-many collections can cause Cartesian row explosion. Choose a fetch plan per use case, potentially using DTO projections, batch fetching, split queries, and bounds.

## 28. Cache and JPQL/Native Query Results

Within the same EntityManager:

```java
Product p1 = em.find(Product.class, 101L);

List<Product> products = em.createQuery(
        "select p from Product p " +
        "where p.sku = :sku",
        Product.class)
    .setParameter("sku", "BOOK-101")
    .getResultList();
```

If the query returns Product#101, JPA identity semantics bind the managed result to the exact `p1` instance in the same persistence context. However, **the JPQL SQL SELECT may still run** to identify matching rows, because L1 only tracks entities by identity, not by SKU/predicate indexes.

### 28.1. `find` by ID vs. Query by Business Key

`em.find(Product.class,id)` follows the entity identity lookup path, which can often utilize L1/L2 effectively.

`select p from Product p where p.sku=:sku` requires a database/index or a separate query cache to locate the ID, unless the provider has special optimizations. Therefore, do not benchmark L2 merely by watching a `WHERE sku` query and concluding L2 "isn't working."

### 28.2. Native Queries May Still SELECT Even with a Warm L2

`em.createNativeQuery("select ...")` does not inherently share `find` semantics to reuse cached entity state in all cases. SQL can still execute; mapping results to managed entities and cache interaction depend on the provider/mapping.

### 28.3. DTO Projection and L2

```java
select new example.catalog.ProductSummary(
    p.id, p.name, p.price)
from Product p
```

The query returns DTO scalar values. Do not assume entity L2 will serve an entire DTO projection without running database SQL. To cache DTO responses, use an application cache/query cache with an explicit invalidation policy.

## 29. Cache Size, Eviction Policies, and Memory

A useful L2 cache needs to **fit the working set capacity**:

```text
1,000,000 products in database
20,000 products repeatedly read in 90% of requests
Cache holds enough for 20,000 hot entries -> potentially good hit rate
Cache holds only 1,000 entries -> constant churn/evictions
```

However, keeping every entity on the heap can:

- Increase memory footprint.
- Create garbage collector pressure.
- Increase invalidation/serialization overhead.
- Retain references/state longer than desired.
- With remote caches, increase network latency instead of lowering it in some workloads.

### 29.1. Common Policies

- **Capacity bound:** limit on entry count/bytes.
- **LRU/LFU or approximations:** eviction when cache is full.
- **TTL/TTI:** expire by time-to-live or time-to-idle, per backend.
- **Region sizing:** configured per entity/collection type.
- **Memory/off-heap/remote:** chosen by topology and latency.

These details belong to the cache provider/backend, not standard `EntityManagerFactory.getCache()`.

### 29.2. Older Data Is Not Automatically Worth Caching

Caching pays off when data is **re-read frequently enough**. An entity read only once, even if immutable for 10 years, may yield no benefit if placed in L2.

### 29.3. Cache Stampede

When a hot entry hits TTL or is evicted, hundreds of concurrent requests may query the DB simultaneously to reload it. Backends/providers may support locking/single-flight or backoff, but do not assume that is portable JPA behavior.

### 29.4. Large L1 Is Also a Problem

In a batch job:

```java
for (Long id : millionsOfIds) {
    Product p = em.find(Product.class, id);
    process(p);
}
```

if the same EntityManager lives too long, the persistence context can hold huge numbers of managed entities and dirty-checking state, spiking RAM even when L2 is off. For batch processing, use paged/chunked transactions and `flush`/`clear` as needed, or appropriate DTO/stream processing—never keep a gigantic L1.

## 30. Cache Hit and Performance: What to Measure?

Evaluating L2 solely by **SQL SELECT count** is helpful but insufficient. Measure:

| Metric | Why It Matters |
|---|---|
| L2 hit/miss/put | Is the cache actually serving requests? |
| L1 managed instance count | Is the context holding too many objects? |
| SQL statement count | How many database round-trips were eliminated? |
| SQL rows/bytes | Is transferred data huge even if statement count is low? |
| Query latency p50/p95/p99 | Does caching improve tail latency? |
| DB CPU/IO/connection usage | Is database pressure actually reduced? |
| Heap/off-heap occupancy | RAM/GC cost of the cache |
| Eviction/churn rate | Are entries being pushed out too often? |
| Stale-read incidents | Are there real data discrepancies? |
| Cache invalidation latency | How long from writer commit until readers see new state? |
| Error/rollback rate | Does cache consistency affect transactions? |

### 30.1. Hibernate Statistics

Hibernate provides provider-specific statistics:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf =
    emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();
long puts = stats.getSecondLevelCachePutCount();
long sqlPrepared = stats.getPrepareStatementCount();
```

Appropriate configuration must be enabled for statistics:

```properties
hibernate.generate_statistics=true
```

Counters may span the entire `SessionFactory` and be affected by other workloads. To benchmark one use case, isolate the environment/test or subtract before/after deltas while controlling transaction/cache state.

### 30.2. High Hit Rate Alone Is Not Enough

A 95% hit rate looks good, yet if the 5% misses hit expensive queries or frequent invalidations cause latency spikes, overall experience may still degrade. Measure end-to-end alongside data freshness.

### 30.3. Do Not Enable Sensitive SQL Bind Logging Broadly

Observing SQL to understand cache behavior can leak prices, emails, tokens, or tenant IDs in logs. In production, use proper instrumentation and data redaction.

## 31. Experiment: L1 Identity in One EntityManager

Assuming Product#101 already exists, run:

```java
EntityManager em = emf.createEntityManager();
try {
    Product a = em.find(Product.class, 101L);
    Product b = em.find(Product.class, 101L);

    if (a == null) {
        throw new IllegalStateException("Fixture missing");
    }

    System.out.println(a == b);        // true
    System.out.println(em.contains(a)); // true
} finally {
    em.close();
}
```

Both `find` calls return the same managed entity within the same persistence context. This demonstrates **L1/identity map**, not proof that L2 is enabled.

Next:

```java
Product first = em.find(Product.class, 101L);
em.detach(first);
System.out.println(em.contains(first)); // false

Product second = em.find(Product.class, 101L);
```

After `detach`, first is no longer managed. Second is fetched as a managed instance; do not rely on first and second sharing a Java reference. Using `em.clear()` instead of `detach(first)` detaches **all** managed entities in the context.

## 32. Experiment: L2 Across Two EntityManagers

You can only distinguish L2 clearly from L1 by using **two separate persistence contexts**. Resource-local example:

```java
EntityManager em1 = emf.createEntityManager();
Product first;
try {
    em1.getTransaction().begin();
    first = em1.find(Product.class, 101L);
    em1.getTransaction().commit();
} finally {
    if (em1.getTransaction().isActive()) {
        em1.getTransaction().rollback();
    }
    em1.close();
}

boolean inL2 =
    emf.getCache().contains(Product.class, 101L);

EntityManager em2 = emf.createEntityManager();
Product second;
try {
    em2.getTransaction().begin();
    second = em2.find(Product.class, 101L);
    em2.getTransaction().commit();
} finally {
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    em2.close();
}

System.out.println("L2 entry: " + inL2);
System.out.println("same instance: " + (first == second));
```

If L2 is configured and Product is eligible, the provider can reuse cached state when EM2 loads. Still, the two EntityManagers **do not share the same managed object**. If `cache.contains` returns false, inspect `SharedCacheMode`, entity eligibility, backend/region, expiration, and hints—do not conclude that JPA persistence context is off.

To prove an L2 hit, combine **provider statistics** or SQL instrumentation. Seeing two Java objects with equal values does not prove a cache hit.

## 33. Experiment: Clearing L1 vs. Evicting L2

**Case A:**

```java
Product a = em.find(Product.class, 101L);
em.clear();
Product b = em.find(Product.class, 101L);
```

The old L1 entry was detached, yet `b` can be loaded from L2 without necessarily issuing a SELECT.

**Case B:**

```java
Product a = em.find(Product.class, 101L);
emf.getCache().evict(Product.class, 101L);
Product b = em.find(Product.class, 101L);
System.out.println(a == b); // true if a is still managed
```

The L2 entry was evicted, but L1 still holds managed `a`, so `find` can return that exact object. **Evict is not refresh**.

If the database was updated by a JDBC job after `a` was loaded, then:

- `em.find` can still return old state from L1.
- Evicting L2 does not auto-update `a`.
- A fresh EntityManager can read DB according to transaction/replica visibility after eviction.
- `em.refresh(a)` requests reloading managed state, but may overwrite unflushed changes.

Thus there are three key sources of staleness: **L1 managed state, L2 cached state, and database transaction snapshot or read replica**.

## 34. Integration Testing

A test suite should include:

| Scenario | What to Verify |
|---|---|
| Calling `find` twice in one EM | Same managed reference |
| `detach` and `contains` | Object is no longer managed |
| `clear` then find | Old L1 gone; L2 can serve next load |
| Evict L2 while entity still managed | L1 object not auto-detached/refreshed |
| Load in EM1 then EM2 | Each context has its own managed instance |
| L2 enabled and warm | Hit/miss observable per config |
| L2 disabled | L1 identity still works |
| `@Cacheable(false)` | Only excludes shared cache eligibility |
| Re-running JPQL SELECT | Can still run SQL even with managed entity |
| Bulk UPDATE | Managed instances can be stale |
| External JDBC update | Invalidation/bypass plan works |
| @Version across two transactions | Conflict on updating stale entity |
| Multi-tenant IDs | No data leak across tenants |
| Lazy collection | Root entity cache does not guarantee child collection cache |
| Multi-node app | Invalidation reaches nodes as designed |

### 34.1. Testing L1 Independently of L2

```java
EntityManager em = emf.createEntityManager();
try {
    Product a = em.find(Product.class, 101L);
    Product b = em.find(Product.class, 101L);

    assertNotNull(a);
    assertSame(a, b);
    assertTrue(em.contains(a));
} finally {
    em.close();
}
```

This is a JUnit skeleton requiring fixtures and an appropriate JPA bootstrap.

### 34.2. Testing L2

To measure shared cache: configure a real cache backend; mark Product eligible; clear entries before testing; warm via EM1; close EM1; open EM2; use L2 statistics/SQL counters; verify EM2 has a separate managed object; update Product and measure invalidation. For concurrency tests, use **two independent transactions/EntityManagers**, not a single context.

### 34.3. Testing Changes Outside JPA

Warm the entry, use another JDBC transaction to update Product and commit; execute eviction after commit; use a **fresh EntityManager** to re-read. If a read replica exists, check visibility/lag separately. Do not use mocks to prove real cache backend and database consistency.

## 35. Common Pitfalls and Fixes

| Symptom | Possible Reason | Resolution |
|---|---|---|
| L2 disabled yet two `find` calls skip second SELECT | L1 identity map | Normal |
| Two EMs create two distinct Product instances | Independent persistence contexts | Normal |
| `@Cacheable` present yet still SELECTs | L2 not enabled/miss/evicted | Check mode, backend, stats |
| `em.clear()` yet no SQL issued | L2 hit | Clear only affects L1 |
| Evicted yet still reads old price | Product is managed in L1 | Refresh/fresh context |
| JPQL query still SELECTs despite warm L2 | Query results differ from entity cache | Evaluate query cache/projection |
| Product cached yet lazy reviews SELECT | Separate collection cache | Fetch/batch/caching strategy |
| JDBC job committed yet API still stale | Stale L1/L2/replica | Identify layer, invalidate |
| Bulk DML done yet RAM entity still old | Bulk bypasses managed state sync | Clear/refresh/fresh context |
| High cache hit rate yet slow response | N+1, hydration, JSON, network | Measure end-to-end |
| Memory grows when batching millions of entities | L1 context too large | Chunk/flush/clear |
| READ_ONLY cache fails with updates | Wrong strategy chosen | Change strategy or do not cache |
| Tenant A sees tenant B entry | Wrong tenant key/authorization | Fix mapping/guard |
| Node caches diverge | Separate in-process caches | Cluster-aware invalidation |
| CacheRetrieveMode.BYPASS still returns old object | L1 hit | Bypassing L2 does not bypass L1 |
| `refresh` loses unflushed edits | Refresh overwrites state | Use only intentionally |
| `evictAll` causes database overload | Cache stampede | Targeted eviction |
| Testing one EM and concluding L2 hit | Misattributed L1 | Use two EMs and stats |

## 36. Practice Exercises

### Exercise 1 — Cache Identity

One EM calls `find(Product,101)` three times. Explain why it returns the same reference even with L2 disabled. What happens after `clear()`?

### Exercise 2 — Shared Cache

EM1 and EM2 read Product#101. Describe L2 hit/miss cases, why the two managed instances are not necessarily reference-equal, and how to observe SQL counts.

### Exercise 3 — Two Types of `contains`

Compare `em.contains(product)` and `emf.getCache().contains(Product.class,id)`. Give a scenario where they return different booleans without any bug.

### Exercise 4 — Selective Caching

Write `persistence.xml` with `ENABLE_SELECTIVE` and a Product entity with `@Cacheable(true)`. Explain what else the backend needs configured.

### Exercise 5 — Query Cache

Explain why running `select p from Product p where p.price >= 100` twice can still issue SELECTs even though all Products are already managed.

### Exercise 6 — Bypassing L2

Write `em.find` with `CacheRetrieveMode.BYPASS`. Why might an entity already managed in L1 still be returned without reading the database?

### Exercise 7 — Writer Outside the ORM

A JDBC job changes price from 100 to 120. Analyze L1 staleness, L2 staleness, eviction, refresh, and read replica lag.

### Exercise 8 — N+1

A list page reads 100 Categories and iterates each Category's lazy Products. Propose a fetch/query strategy instead of merely hoping for L2 hits.

### Exercise 9 — Cache and Version

Two EMs both read Product version 7; one EM commits version 8. Explain the distinct roles of L1/L2 and `@Version`.

### Exercise 10 — Multi-Tenant

Two tenants use the same orderId. State the mapping/tenant-aware cache key requirements and why API authorization is still necessary.

### Exercise 11 — Cache Metrics

The catalog has 1 million rows but only 20 thousand hot Product IDs. Propose cache sizing, eviction policy, and metrics to measure benefit.

### Exercise 12 — Integration Test

Write a test with two EMs, warm L2 in EM1, verify a cache hit via provider stats when EM2 reads, then evict and reload.

## 37. Self-Check Questions

**1. What is the scope of L1?** The persistence context managed by an EntityManager.

**2. What is the scope of L2?** A cache shared across multiple persistence contexts per provider/config.

**3. Is L1 mandatory?** Yes, because identity/lifecycle is core JPA semantics.

**4. Is L2 mandatory?** No; shared cache is optional.

**5. Do two `find` calls for the same ID in one context yield the same managed instance?** Yes.

**6. Do two EMs share the same managed Java instance thanks to L2?** No.

**7. What does `em.clear()` do?** Detaches all managed entities in the context.

**8. What does `Cache.evict` do?** Removes a shared cache entry; does not delete from the DB.

**9. Does `@Cacheable(false)` disable L1?** No.

**10. What does `em.contains(p)` answer?** Whether object `p` is managed in the current EM.

**11. What does `Cache.contains` answer?** Whether the shared cache holds an entry for that entity identity.

**12. When is `ENABLE_SELECTIVE` used?** When you want to cache only explicitly opted-in entities.

**13. Is the query cache the same as entity L2?** No.

**14. Does entity L2 automatically cache every JPQL result list?** No.

**15. Does `CacheRetrieveMode.BYPASS` bypass L1?** No.

**16. What does `CacheStoreMode.REFRESH` do?** Requests refreshing the shared cache on appropriate operations.

**17. Can `refresh` overwrite unflushed changes?** Yes.

**18. Do external JDBC updates automatically invalidate JPA L2?** Not portably guaranteed.

**19. Does `@Version` guarantee reads are always fresh?** No, it mainly protects optimistic writes.

**20. Does root entity caching mean all lazy collections are cached?** No.

**21. Does an in-process shared cache automatically sync with other JVMs?** No.

**22. Why shouldn't EntityManager be a multi-threaded singleton?** It is not thread-safe and holds mutable managed state.

**23. Does a cache hit replace authorization?** No.

**24. Why isn't TTL strong consistency?** It does not resolve transaction snapshots, external writers, or replica lag.

**25. What must an L2 test use to avoid confusing it with L1?** Two independent persistence contexts and SQL/cache stats.

**26. Does `evictAll()` make DB data disappear?** No.

**27. What can L2 cache improve?** Reducing repeated entity loads across contexts on hits.

**28. Why shouldn't you measure only hit rate?** You also need to consider latency, SQL rows, memory, and stale-read incidents.

**29. How does JPA `@Cacheable` differ from Spring `@Cacheable`?** Entity eligibility versus method-result caching.

**30. Shortest sentence distinguishing L1/L2?** L1 retains managed instances within one context; L2 shares cached entity state across contexts.

## 38. Summary

**First-level cache and shared cache can both reduce repeated queries, yet they serve two very different purposes.**

1. **L1 is the persistence context**, holding managed entities, the identity map, dirty checking, and unit-of-work state. It is a core part of JPA.
2. **L2 is an optional shared cache**, holding cached state for multiple persistence contexts to reuse, without sharing the same managed Java objects.
3. **Two `find` calls with the same ID in one context** usually skip the second query due to L1; this does not prove L2 is active.
4. **`clear`/`detach` affect L1, while `getCache().evict` affects L2.** Evicting L2 does not refresh an already-managed entity.
5. **L2 entity cache differs from query cache and collection cache.** A JPQL SELECT or lazy association can still issue SQL when L2 entities are already warm.
6. **`SharedCacheMode`/`@Cacheable` determine eligibility**, whereas backend, cache region, concurrency strategy, and hit/miss behavior depend on the provider.
7. **Caching does not replace transactions, optimistic locking, or authorization.** External writers, bulk DML, stale L1, replicas, and multi-node topologies require explicit consistency policies.
8. **Optimize only after measuring.** Hit rate, SQL counts, response latency, memory, and stale-read incidents together determine real benefit.

How to remember:

```text
L1 = managed identity + state within one EntityManager.
L2 = cached state usable across multiple EntityManagers.
Query cache = caches query results (another layer).
Application cache = caches DTO/method responses (another layer).
```

Once you understand the scope of each layer, you will know **why `find` does not issue SQL, why `clear` does not necessarily cause a SELECT, why `evict` has not updated a managed entity's price**, and **at which layer stale data must be resolved** instead of toggling caches blindly.
