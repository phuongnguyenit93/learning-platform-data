# Configuring SharedCacheMode and Cacheable

In JPA, a **cache** can help reduce the number of database reads and avoid reconstructing the same entity state repeatedly. However, the word "cache" is easily misunderstood: JPA always has an entity management mechanism in the **persistence context** (often called the first-level cache), whereas the **shared cache** (often called the second-level cache) is an **optional** capability shared across a broader scope than a single `EntityManager`.

Two key standard configurations for expressing shared cache policy are:

- **`SharedCacheMode`**: selects the default policy at the **persistence unit** scope.
- **`@Cacheable`**: declares the cacheability of an **entity type** when selective mode is in effect.

Example:

```java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
@Cacheable(true)
public class Book {
    @Id
    private Long id;
}
```

and configuration:

```xml
<shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
```

Under `ENABLE_SELECTIVE` mode, `@Cacheable(true)` means **marking Book as eligible for the shared cache**. However, it **does not promise that every read of Book will be a cache hit**, does not mean Book is retained forever, and does not turn the cache into a strongly consistent data store independent of the database.

The lesson **"Configuring SharedCacheMode and Cacheable"** belongs to the **Caching** chapter of the **Data Persistence Relational Access ORM JPA** topic. It guides you in distinguishing first-level/second-level caches, mastering the five `SharedCacheMode` values, explaining interactions with `@Cacheable`, configuring `persistence.xml`, making choices for low-volatility or sensitive data, read/write cache hints, the `EntityManagerFactory.getCache()` API, considerations for bulk SQL and multi-node environments, and testing configuration effectiveness.

The examples use Jakarta Persistence (`jakarta.persistence`) with Java 17+. For older JPA systems, replace the package with `javax.persistence` and use the corresponding configuration/hint namespaces. Specific capabilities for implementing cache regions, TTL, synchronization strategies, statistics, or query caches belong to the **provider** (Hibernate, EclipseLink, etc.) and cache infrastructure—**they are not universal JPA guarantees**.

---

## 1. First, Distinguish the Two Cache Levels

Consider a transaction reading Book #42 twice:

```java
EntityManager em = emf.createEntityManager();

Book a = em.find(Book.class, 42L);
Book b = em.find(Book.class, 42L);

System.out.println(a == b); // Typically true in the same persistence context.
```

Within the same persistence context, JPA upholds the principle of recognizing the same persistent identity and typically reuses the managed instance. This is a property of the **first-level cache / identity map**.

It **does not prove** that the shared cache is enabled.

Try with two EntityManagers:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    Book one = em1.find(Book.class, 42L);
    Book two = em2.find(Book.class, 42L);

    // Usually two Java objects managed by two separate contexts.
    System.out.println(one == two); // Do not expect the same instance.
} finally {
    em1.close();
    em2.close();
}
```

If the shared cache is active, the provider can reuse cached data when `em2` loads Book, reducing SQL/DB reads. Even so, `em1` and `em2` still have **independent persistence contexts**: `Book` across the two contexts does not become a single shared managed Java object because of the shared cache.

### Diagram

```text
                 EntityManagerFactory / persistence unit
                                  │
                      Shared cache (L2, optional)
                         ┌────────┴────────┐
                         │                 │
                  EntityManager 1    EntityManager 2
                  Persistence       Persistence
                  Context 1 (L1)   Context 2 (L1)
                         │                 │
                    Book #42 A         Book #42 B
                         │                 │
                         └────────┬────────┘
                                  │
                               Database
```

**`SharedCacheMode` and `@Cacheable` govern shared cache policy; they do not turn off the mandatory identity map of each persistence context.**

## 2. Comparison Table: L1 vs. L2

| Criterion | Persistence Context / L1 | Shared Cache / L2 |
| --- | --- | --- |
| Scope | One `EntityManager`/context | Usually shared across contexts of an `EntityManagerFactory` or broader infrastructure per provider |
| Fundamental JPA feature? | Yes, tied to entity management | Optional |
| Holds managed instances? | Yes | Not a shared entity-management context |
| Same entity ID in one context shares representative? | Yes | Does not make two contexts share a Java instance |
| Dirty checking? | Yes on managed entities | Does not replace dirty checking |
| Effect of `em.clear()`? | Detaches managed entities from the context | Not an operation to evict the whole shared cache |
| Effect of `emf.getCache().evict(...)`? | Does not auto-detach managed instances | Requests evicting entry/type from shared cache |
| Controlled by `SharedCacheMode`? | No | Yes |
| Marked by `@Cacheable`? | No | Yes under relevant modes |
| Can become stale when DB changes outside ORM? | Yes | Yes |
| Can configure TTL/regions? | Not in the same sense | Depends on provider/cache backend |

An important rule: **"L2 miss" does not mean every `find()` will emit SQL if the object is still managed in L1**. When measuring the shared cache, use fresh persistence contexts or clear contexts deliberately.

## 3. What Does the Shared Cache Store?

Conceptually, the shared cache can hold a representation of **persistent state** by entity type and identifier so a new persistence context does not have to query the database on every entity load.

It is not:

- A second copy of the entire `EntityManager`.
- A store holding all managed Java entities and all pending changes.
- A data store replacing the database.
- A transactional outbox.
- A way to guarantee reading the latest data across every node.
- A concurrency-locking mechanism replacing `@Version` or database locking.
- A place that implicitly caches every JPQL/native result list.
- An automatic cache for every association collection.

For example, if Book has Author and Reviews, Book being eligible for L2 **does not mean the entire Book–Author–Reviews graph is cached as one atomic unit**. The provider can manage separate regions/structures for entities, collections, or natural IDs.

### Shared Cache Does Not Bypass Transactions

Even when data comes from cache, an entity loaded into a persistence context remains subject to the JPA lifecycle. When modifying a managed Book and committing, the provider handles dirty checking, versioning, and database updates per application semantics. The cache has no authority to declare a transaction successful in place of the database.

## 4. Five Values of `SharedCacheMode`

JPA provides the enum:

```java
import jakarta.persistence.SharedCacheMode;
```

Values:

```java
SharedCacheMode.ALL
SharedCacheMode.NONE
SharedCacheMode.ENABLE_SELECTIVE
SharedCacheMode.DISABLE_SELECTIVE
SharedCacheMode.UNSPECIFIED
```

General meaning:

| Value | Policy for Entity Types |
| --- | --- |
| `ALL` | All entity types are considered eligible for the shared cache |
| `NONE` | No entity type is shared-cached under persistence unit policy |
| `ENABLE_SELECTIVE` | Only entity types marked accordingly with `@Cacheable(true)` are eligible |
| `DISABLE_SELECTIVE` | Entity types are eligible by default, except those marked `@Cacheable(false)` |
| `UNSPECIFIED` | No specific standard policy fixed; provider determines behavior |

**Cache eligible ≠ guaranteed cache entry present.** The provider may lack an L2 backend, the entry may not be loaded yet, may have expired, been evicted, lack region support, or be bypassed by query hints.

Thus, the following tables describe **cacheability policy**, not cache hit measurements.

## 5. `SharedCacheMode.ALL`

`ALL` selects the policy that all JPA entity types are eligible for caching:

```xml
<shared-cache-mode>ALL</shared-cache-mode>
```

With Book, Author, Category, InventoryItem:

```text
Book           → cacheable
Author         → cacheable
Category       → cacheable
InventoryItem  → cacheable
```

Under `ALL` semantics, the policy applies to **every entity** rather than selecting via `@Cacheable`.

Considerations:

- Frequently changing entities are also treated as eligible for caching.
- Sensitive data or data modified outside the ORM may need to avoid caching.
- L2 infrastructure still must be configured and operated properly.
- Benefits depend on access patterns and cache hit ratio.
- Cache regions can consume significant memory and invalidation overhead.

**`ALL` is not "the best choice for performance" merely because it caches every entity.**

If a system has a very frequently updated InventoryItem alongside a rarely changing Category, `ALL` can make retaining and invalidating inventory state costlier than its benefit, while caching Category is beneficial.

## 6. `SharedCacheMode.NONE`

`NONE` selects the policy not to shared-cache entity states:

```xml
<shared-cache-mode>NONE</shared-cache-mode>
```

Even when Book has:

```java
@Entity
@Cacheable(true)
public class Book {
    // ...
}
```

`NONE` still expresses the policy **not to let entities use the shared cache** in this persistence unit. The annotation is not interpreted as permission to enable L2 against mode NONE.

When to choose it?

- Data changes extremely frequently, with no effective cache hits.
- Want to reduce stale-state risk from updates outside JPA.
- The system lacks a suitable cache backend configuration.
- Debugging or benchmarking the difference between cached/uncached access.
- Prioritizing simplicity for a small persistence unit.
- Preferring to place caching explicitly at the application layer with custom keys/TTL/invalidation.

But note:

```java
Book a = em.find(Book.class, id);
Book b = em.find(Book.class, id);
```

can still skip the second SQL **within the same persistence context**. `NONE` does not disable L1.

## 7. `SharedCacheMode.ENABLE_SELECTIVE`

`ENABLE_SELECTIVE` fits the approach of **enabling caching only for explicitly selected entities**.

Configuration:

```xml
<shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
```

Entity:

```java
@Entity
@Cacheable(true)
public class Category {
    @Id
    private Long id;

    private String name;
}
```

Another entity without the annotation:

```java
@Entity
public class InventoryItem {
    @Id
    private Long id;

    private int quantity;
}
```

Under the `ENABLE_SELECTIVE` policy:

- Category is marked cacheable.
- InventoryItem is not opted into caching merely by being an entity.

A common approach is using this mode for read-heavy, write-light entities with clear update policies:

- Category.
- CountryCode.
- ReferenceType.
- Immutable lookup tables.
- Product taxonomy.
- Configuration parameters that rarely change within a defined scope.

Do not cache Customer or Payment by default just to cut SELECTs; these entities may change often, involve permissions, or be modified outside the ORM.

### Bare `@Cacheable` Equals true

The annotation:

```java
@Cacheable
```

defaults to `true`, so for selective modes it means the same as:

```java
@Cacheable(true)
```

If the goal is making the policy explicit for readers, `@Cacheable(true)` is usually clearer.

## 8. `SharedCacheMode.DISABLE_SELECTIVE`

`DISABLE_SELECTIVE` takes the opposite direction:

- Entity types are eligible for shared cache by default.
- Entity types marked `@Cacheable(false)` are excluded from the shared cache policy.

Example:

```xml
<shared-cache-mode>DISABLE_SELECTIVE</shared-cache-mode>
```

```java
@Entity
public class Category {
    @Id
    private Long id;
}
```

```java
@Entity
@Cacheable(false)
public class InventoryItem {
    @Id
    private Long id;
}
```

In this mode:

```text
Category       → cacheable by default
InventoryItem  → excluded by @Cacheable(false)
```

This mode suits systems where most entities genuinely benefit from shared caching and only a few types must be excluded.

However, it carries a governance risk: **new entities added to the model become cacheable unless someone actively marks them otherwise**.

For instance, the team adds `PaymentAttempt` and forgets `@Cacheable(false)`. Under `DISABLE_SELECTIVE`, that new entity becomes cache-eligible by default even though its data is highly volatile. Code reviews and exception-list policies are therefore essential.

### Comparing Mindsets

`ENABLE_SELECTIVE`:

> Do not cache by default; annotate to cache.

`DISABLE_SELECTIVE`:

> Cache by default; annotate to exclude.

No single choice fits every project. You need to know the ratio of cache-friendly entities, schema churn, and how the team governs changes.

## 9. `SharedCacheMode.UNSPECIFIED`

`UNSPECIFIED` means the policy is not explicitly set to one of the four modes above, so **the provider may choose how to handle it**.

Example:

```xml
<shared-cache-mode>UNSPECIFIED</shared-cache-mode>
```

or in a configuration omitting shared cache mode, the provider may fall back to its corresponding default behavior.

Consequences:

- One provider might choose behavior close to selective.
- Another provider might have its own default setting.
- Provider versions or integration frameworks might alter the behavior.
- Do not rely on `@Cacheable` and unverified defaults to assume L2 is on or off.

For systems needing explicit control over cacheability, **pick one of the four explicit modes** rather than relying on `UNSPECIFIED` behavior.

When upgrading providers, this is one of the settings worth auditing because defaults can affect performance and consistency.

## 10. Interaction Matrix: `SharedCacheMode` and `@Cacheable`

Suppose there are three entity classes:

```java
@Entity
@Cacheable(true)
class A {
    @Id Long id;
}

@Entity
@Cacheable(false)
class B {
    @Id Long id;
}

@Entity
class C {
    @Id Long id;
}
```

**Eligibility** matrix:

| SharedCacheMode | A: `@Cacheable(true)` | B: `@Cacheable(false)` | C: no annotation |
| --- | --- | --- | --- |
| `ALL` | Yes | Yes per mode ALL | Yes |
| `NONE` | No | No | No |
| `ENABLE_SELECTIVE` | Yes | No | No |
| `DISABLE_SELECTIVE` | Yes | No | Yes |
| `UNSPECIFIED` | Depends on provider | Depends on provider | Depends on provider |

This is the most important table in the lesson.

### Reading the Table Properly

- `ALL`: directive "all entities cacheable"; do not use `@Cacheable(false)` expecting to disable individual types in this mode. For per-entity opt-out, pick `DISABLE_SELECTIVE`.
- `NONE`: directive "no entities cacheable"; `@Cacheable(true)` does not re-enable L2.
- `ENABLE_SELECTIVE`: `@Cacheable(true)` creates an explicit opt-in.
- `DISABLE_SELECTIVE`: `@Cacheable(false)` creates an explicit opt-out.
- `UNSPECIFIED`: check provider/config rather than guessing.

### Cacheable Does Not Mean Cached

Even when A falls under "Yes":

```java
cache.contains(A.class, someId)
```

can still return `false` if A has not been loaded yet, the entry was evicted, or the provider does not maintain an L2 entry. Marking as eligible does not promise an entry already exists.

## 11. Exact Role of `@Cacheable`

JPA annotation:

```java
import jakarta.persistence.Cacheable;
```

Typically placed on an entity:

```java
@Entity
@Cacheable(true)
public class Category {
    // ...
}
```

or:

```java
@Entity
@Cacheable(false)
public class PaymentAttempt {
    // ...
}
```

Meaning: declares the **cacheability** of the entity type within the relevant shared cache policy, particularly the two selective modes.

It **does not**:

- Initialize a cache backend.
- Define TTL.
- Define cache size.
- Select a distributed cache cluster.
- Select an LRU/LFU eviction policy.
- Enable the query result cache.
- Specify a consistency strategy (e.g., READ_WRITE).
- Force every `find` to be a cache hit.
- Cache the entire association graph.
- Bypass authorization when an entity is fetched from cache.

To get those capabilities, consult the documentation and configuration of the **JPA provider/cache backend**—do not attribute them to `@Cacheable`.

## 12. Inheritance of `@Cacheable` in Entity Hierarchies

In JPA, `@Cacheable` on an entity can be inherited down an entity hierarchy and overridden on subclasses to adjust cacheability according to the specification's rules.

Inheritance model example:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
@Cacheable(true)
public class Document {
    @Id
    private Long id;
}

@Entity
public class Manual extends Document {
    private String productCode;
}

@Entity
@Cacheable(false)
public class SensitiveDocument extends Document {
    private String secret;
}
```

Under selective modes, you must understand **inheritance and overriding of Cacheable** for the mapping in use. Do not simply check annotations directly on a subclass via reflection and infer the full effect.

Notes:

- Entity inheritance can span multiple physical tables.
- Cache region/entry policies for inheritance hierarchies may be provider-specific details.
- One non-cacheable subclass does not guarantee all related entities/other classes are non-cacheable.
- If a base entity class is marked cacheable and a special subclass holds sensitive data, write dedicated integration tests/metadata reviews.
- With mapped superclasses, annotation placement/propagation must be understood per the specification and provider; the example above uses an entity base class to avoid ambiguity.

Before adopting complex inheritance, design the cacheability policy for the entire hierarchy, not just a single class.

## 13. Configuring in `persistence.xml`

A Jakarta Persistence example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="shopPU"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.domain.Category</class>
        <class>com.example.domain.Book</class>
        <class>com.example.domain.InventoryItem</class>

        <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>

        <properties>
            <!-- Datasource/JDBC/provider-specific properties
                 configured per deployment environment. -->
        </properties>
    </persistence-unit>
</persistence>
```

In the example:

- `shopPU` is the persistence unit name.
- `RESOURCE_LOCAL` indicates application-managed transactions when using SE/application-managed EntityManager.
- `shared-cache-mode` defines the persistence unit's shared cache policy.
- The `<class>` list only illustrates entity types; real projects may use class scanning or other environment configs.
- Database connections and cache infrastructure must still be supplied appropriately; the sample file is not a standalone runnable connection config.

### Changing Modes

To opt out:

```xml
<shared-cache-mode>DISABLE_SELECTIVE</shared-cache-mode>
```

To disable:

```xml
<shared-cache-mode>NONE</shared-cache-mode>
```

To make all entities eligible:

```xml
<shared-cache-mode>ALL</shared-cache-mode>
```

**Choose only one mode per persistence unit**; do not declare multiple `shared-cache-mode` elements as additive policies.

## 14. Jakarta and Javax Namespaces

A project using Jakarta Persistence 3.x typically has:

```java
import jakarta.persistence.Cacheable;
import jakarta.persistence.SharedCacheMode;
import jakarta.persistence.Cache;
```

Older JPA 2.x projects typically have:

```java
import javax.persistence.Cacheable;
import javax.persistence.SharedCacheMode;
import javax.persistence.Cache;
```

Configuration namespaces differ as well.

Jakarta:

```text
jakarta.persistence.cache.retrieveMode
jakarta.persistence.cache.storeMode
jakarta.persistence.sharedCache.mode
```

Legacy Javax:

```text
javax.persistence.cache.retrieveMode
javax.persistence.cache.storeMode
javax.persistence.sharedCache.mode
```

When upgrading Spring Boot/Hibernate/Jakarta Persistence, do not merely change `import` statements; also check:

- `persistence.xml` schema/version.
- Annotation packages.
- Hints passed to `find`/queries.
- Hibernate/provider properties.
- Cache backend integration.
- Tests verifying shared-cache behavior.

Do not mix `javax.persistence.Cacheable` with a runtime that only scans `jakarta.persistence.Cacheable` and assume the annotation is still recognized.

## 15. Configuring via Bootstrap Properties

Besides `persistence.xml`, JPA bootstrap can accept a properties map when creating `EntityManagerFactory`. Some environments allow supplying the shared-cache mode via the standard key:

```java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.sharedCache.mode",
    SharedCacheMode.ENABLE_SELECTIVE
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "shopPU",
        properties
    );
```

Follow the contract of your Jakarta Persistence version/provider regarding property value types, configuration sources, and precedence when multiple sources exist (`persistence.xml`, bootstrap map, container settings, framework overrides). For projects running inside Spring or an application server, **the framework/container typically manages the EntityManagerFactory**; do not bootstrap an extra factory just to configure caching.

### Avoiding Conflicting Configuration Sources

Example:

```text
persistence.xml: ENABLE_SELECTIVE
framework property: ALL
provider default: UNSPECIFIED
```

Without knowing which source actually takes effect, a developer might see `@Cacheable(false)` and think InventoryItem is uncached while the persistence unit actually runs in another mode.

Choose **one primary configuration source**, document environment overrides, and write integration tests verifying the active policy.

## 16. SharedCacheMode Does Not Mean the L2 Backend Is Ready

A common configuration mistake:

```xml
<shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
```

and:

```java
@Entity
@Cacheable(true)
public class Category {
    // ...
}
```

then concluding caching is already working effectively.

In practice, the provider may require:

- Enabling the shared second-level cache.
- Configuring a cache implementation/region factory.
- Integrating JCache (JSR-107) or an equivalent cache provider.
- Defining cache regions.
- Selecting a concurrency strategy.
- Having the cache provider library on the classpath.
- Configuring cache backend TTL/eviction/size.
- Configuring clustering/serialization across multiple JVMs.
- Coordinating versioning/transactions/invalidation.

**`SharedCacheMode` describes cacheability policy at the standard level; the actual cache execution infrastructure can be provider-specific.**

This is why an entity annotated `@Cacheable(true)` can still emit SQL on every new EntityManager if the shared cache is not actually enabled or supported as assumed.

## 17. Distinguishing JPA `@Cacheable` and Hibernate `@Cache`

The two annotations are not the same:

```java
import jakarta.persistence.Cacheable;
```

and, when using Hibernate:

```java
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
```

A common Hibernate setup:

```java
@Entity
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE
)
public class Category {
    @Id
    private Long id;
}
```

General meaning:

- `@Cacheable`: JPA cacheability metadata.
- `@org.hibernate.annotations.Cache`: Hibernate-specific configuration, such as concurrency strategy and cache region.
- Hibernate also requires a cache provider/region factory and matching settings.
- How a provider combines both annotations depends on version/config and should not be treated as a portable JPA rule.

The snippet above **is not runnable standalone code without a backend and mappings**. It serves to show the two configuration layers clearly.

### About `READ_WRITE`

`CacheConcurrencyStrategy.READ_WRITE` is a Hibernate strategy, not JPA's `LockModeType.PESSIMISTIC_WRITE`. They solve two different problems:

- Cache concurrency strategy: synchronization/invalidation of cached state.
- Pessimistic DB lock: coordinating transactions contending over database rows.

Do not confuse "READ_WRITE cache" with "database read/write locks."

## 18. Query Result Caching Differs from Entity State Caching

Example:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b WHERE b.price > :min",
    Book.class
).setParameter("min", new BigDecimal("100000"))
 .getResultList();
```

Even when Book is L2 cacheable, the provider may still have to run SQL to learn **which IDs** match `price > :min`.

Entity caching is useful when loading Book by ID or hydrating known keys, but it does not mean `WHERE`/`ORDER BY`/`COUNT` queries are automatically memoized.

Some providers like Hibernate offer a separate **query cache** with different configuration, regions, and invalidation policies. That is not a feature `@Cacheable` alone guarantees.

Table:

| Cache Type | Conceptual Content | Enabled by `@Cacheable` Alone? |
| --- | --- | --- |
| L1 persistence context | Managed entity state/identity map | Unrelated |
| L2 entity cache | Entity state by type/ID | Only policy eligibility; still needs provider/backend |
| Collection cache | Collection state/keys per provider mapping | Not auto-enabled for every collection |
| Query result cache | Result set/IDs of a specific query | No |
| Application DTO cache | DTO values cached by the app | No |
| HTTP/CDN cache | HTTP responses | No |

### A SELECT Can Still Run Despite an Entity Cache Hit

If a query must locate IDs, it can send SQL and then let the provider load entity states from L2. Therefore, measuring "did a SELECT run?" must distinguish:

- Querying the DB to find rows/IDs.
- SQL SELECT by primary key to load an entity.
- Additional SELECTs from lazy associations.
- Provider cache hits/misses.

## 19. `@Cacheable` and Entity Relationships

Suppose:

```java
@Entity
@Cacheable(true)
public class Book {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;

    @OneToMany(mappedBy = "book")
    private List<Review> reviews;
}
```

**Book being cacheable does not mean Author and Reviews are automatically cacheable under the same terms.**

What can happen:

- Book state is cached.
- Author is not cacheable, requiring a DB query when the lazy reference is initialized.
- The Reviews collection requires a separate SELECT unless initialized/cached via a dedicated mechanism.
- The Book entity has an updated version, yet an association cache is not properly invalidated if updated outside the ORM.
- A Book loaded from L2 can still trigger N+1 when the service traverses relationships.

Hence:

> Cache optimization does not replace fetch-plan design, JOIN FETCH, DTO projection, or batch loading.

When performance lags due to N+1, adding `@Cacheable(true)` to Book may not address the root cause that every Book lazy-loads Reviews.

## 20. Caching and `@Version`

Versioned entity:

```java
@Entity
@Cacheable(true)
public class Book {

    @Id
    private Long id;

    @Version
    private Long version;

    private String title;
}
```

`@Version` is used in JPA optimistic locking. Shared cache can store version/persistent state to coordinate with provider caching/concurrency strategies.

However:

- `@Version` does not automatically enable L2.
- L2 cache does not replace version checks.
- A cache hit does not prove data is still the latest version if writers exist outside the ORM.
- A native SQL UPDATE that fails to increment `version` can leave cached state and optimistic checks missing needed signals.
- The provider's concurrency strategy governs when the cache updates relative to transactions.
- Never manually alter a managed entity's version to "make the cache fresh again."

If updates happen across multiple nodes or outside JPA, an explicit invalidation policy is needed even when entities have versions.

## 21. Standard API `EntityManagerFactory.getCache()`

JPA provides:

```java
import jakarta.persistence.Cache;

Cache cache = emf.getCache();
```

Some operations:

```java
boolean present = cache.contains(Book.class, 42L);

cache.evict(Book.class, 42L);

cache.evict(Book.class);

cache.evictAll();
```

Interpretation:

- `contains(Book.class, 42L)`: asks whether the shared cache holds an entry for that Book ID per provider contract.
- `evict(Book.class, 42L)`: requests removing one entity instance entry.
- `evict(Book.class)`: requests removing entries belonging to the entity class.
- `evictAll()`: requests removing all shared cache entries managed via the JPA Cache API.

This is a key API for testing and operational support in a manner closer to portable than provider statistics.

### `getCache()` Does Not Guarantee a Real Cache

Shared cache is optional. If unsupported or disabled, `Cache` may behave as a no-op with respect to shared cache content. `contains` can always return false; calling `evict` does not suddenly turn caching on.

Therefore, verify capability/provider/config before treating `contains` results as proof that everything is working.

## 22. `Cache.evict(...)` Does Not Remove Managed Entities from L1

Suppose:

```java
Book book = em.find(Book.class, 42L);

emf.getCache().evict(Book.class, 42L);

Book again = em.find(Book.class, 42L);
```

Within the same EntityManager, `again` will usually still be the same managed Book, because **evicting L2 does not detach L1**.

To observe a reload from the DB in a fresh context:

```java
emf.getCache().evict(Book.class, 42L);

EntityManager freshEm = emf.createEntityManager();
try {
    Book fresh = freshEm.find(Book.class, 42L);
} finally {
    freshEm.close();
}
```

If the old `em` still keeps Book managed, it is not automatically updated after eviction. When needing to reload the state of **the same managed Book**, consider `em.refresh(book)` in an appropriate transaction/context; remember that refresh can overwrite local pending changes.

### Comparison

| Call | L1 | L2 |
| --- | --- | --- |
| `em.clear()` | Detaches all managed entities in that context | Does not auto-evict all of L2 |
| `em.detach(book)` | Detaches specific Book | Does not auto-evict L2 |
| `em.refresh(book)` | Reloads state for managed Book | May interact with cache depending on strategy |
| `emf.getCache().evict(Book.class, id)` | Does not detach managed Book | Evicts Book ID entry |
| `emf.getCache().evictAll()` | Does not remove existing managed objects | Evicts entire shared cache per API |

Do not use `clear` and `evictAll` interchangeably.

## 23. Cache Retrieve Mode: Choosing Whether to Read from L2

JPA has:

```java
import jakarta.persistence.CacheRetrieveMode;
```

Common values:

```java
CacheRetrieveMode.USE
CacheRetrieveMode.BYPASS
```

Meanings:

- `USE`: permits using the shared cache when finding data per policy.
- `BYPASS`: requests bypassing the shared cache during retrieval.

When a query needs to read fresh data instead of relying on the shared cache:

```java
Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Book book = em.find(Book.class, 42L, hints);
```

However, **BYPASS L2 does not mean BYPASS L1**. If Book #42 is already managed in `em`, the provider can return the managed object via the persistence context identity map without re-reading the DB.

### How to Inspect Fresh Database State

To avoid an already-loaded L1:

- Use a fresh EntityManager, combined with retrieve bypass when needed.
- Or intentionally refresh the managed entity.
- Or `clear()` after handling pending changes, then re-read with appropriate hints.

Do not treat an L2 query hint as a "re-read DB regardless of context" button.

## 24. Cache Store Mode: Choosing Whether to Put Results into L2

JPA has:

```java
import jakarta.persistence.CacheStoreMode;
```

Values:

```java
CacheStoreMode.USE
CacheStoreMode.BYPASS
CacheStoreMode.REFRESH
```

Overview:

- `USE`: uses the shared cache per default policy when storing state.
- `BYPASS`: does not store into the shared cache from the corresponding operation.
- `REFRESH`: requests updating/refreshing cached state per semantics when fetching appropriate data from the database.

Example:

```java
Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

hints.put(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.REFRESH
);

Book book = em.find(Book.class, 42L, hints);
```

This snippet expresses **bypassing the old L2 entry during lookup and refreshing the shared cache from the retrieved data**, provided the operation, provider, and cacheability policy support it.

### Two Modes vs. Two Policy Kinds

`SharedCacheMode` is the **persistence-unit cacheability policy**: which entity types are eligible for caching.

`CacheRetrieveMode` and `CacheStoreMode` govern **how a single operation interacts with the shared cache**.

They are not interchangeable. `BYPASS` does not turn a non-cacheable entity into a cacheable one, and `REFRESH` does not turn `NONE` into ALL.

## 25. Hints on a JPQL Query

Besides `find`, hints can be placed on a query:

```java
TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b WHERE b.id = :id",
    Book.class
);

query.setParameter("id", 42L);

query.setHint(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

query.setHint(
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

Book book = query.getSingleResult();
```

The goal is temporarily reducing interaction with L2 for this query. However:

- If Book is already managed in the context, the L1 identity map still takes effect.
- The query may still execute SQL under JPQL semantics.
- The provider may have a query cache extension beyond entity cache hints.
- Cache hints are not isolation modes and do not lock rows.
- The result of a single query does not prove the cache backend is disabled application-wide.

When applying hints, document that they belong to **operation-specific access policy**, not whole shared-cache configuration.

## 26. Combining Modes Across Three Layers

| Layer | API/Configuration | Effect |
| --- | --- | --- |
| Persistence unit | `SharedCacheMode.ENABLE_SELECTIVE` | Governs which entity classes are eligible for shared cache |
| Entity type | `@Cacheable(true)` | Marks entity eligible under selective mode |
| Operation read | `CacheRetrieveMode.BYPASS` | Do not use L2 when fetching data for the corresponding operation |
| Operation store | `CacheStoreMode.BYPASS` | Do not write state to L2 per hint |
| Operation refresh | `CacheStoreMode.REFRESH` | Requests updating cached state from fresh data per contract |
| Runtime management | `emf.getCache().evict(...)` | Evicts cached entries |
| Context management | `em.clear()` | Detaches managed entities from EntityManager's L1 |

The three policy layers should not be collapsed into a single boolean "cache on/off."

For example, Book `@Cacheable(true)` with `ENABLE_SELECTIVE` merely **allows caching**. A request reading Book with `CacheRetrieveMode.BYPASS` can skip leveraging the existing L2 entry. Conversely, a default `USE` read can hit the cache if the entry is valid and the provider supports it.

## 27. Configuring According to Data Needs

Suppose an application has:

```text
Category            rarely changes, read-heavy
CountryCode         nearly static
Book                moderately updated
InventoryItem       very frequently updated
PaymentAttempt      transaction state constantly changing
CustomerProfile     sensitive data update/deletion requirements
```

An illustrative policy:

```xml
<shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
```

```java
@Entity
@Cacheable(true)
class Category { /* ... */ }

@Entity
@Cacheable(true)
class CountryCode { /* ... */ }

@Entity
class InventoryItem { /* ... */ }

@Entity
class PaymentAttempt { /* ... */ }
```

Whether Book should be cached is a decision based on load/update patterns; do not pick it automatically just because it is an important entity.

### Evaluation Criteria

1. **Read/write ratio:** number of reads between updates.
2. **Cache hit potential:** do many requests re-read the same IDs or always touch new records?
3. **Entry size:** is the object state large or small?
4. **Update source:** do all updates go through one provider, or are there batch/JDBC/external writers?
5. **Staleness tolerance:** how long can screens tolerate stale data?
6. **Authorization scope:** is the data tenant/user-dependent?
7. **Concurrency:** do multiple nodes need coherent invalidation?
8. **Memory/cost:** does the cache backend have sufficient capacity?
9. **Recovery:** on cache outage, can the app continue reading the database?
10. **Observability:** are hit/miss/evict rates and DB latency measured?

Do not enable shared caching based on a micro-benchmark reading the same ID repeatedly in one EntityManager; L2 benefits must be proven across **independent requests/contexts**.

## 28. Do Not Blindly Cache Fast-Changing Data

Example InventoryItem:

```java
@Entity
@Cacheable(false)
public class InventoryItem {
    @Id
    private Long id;

    @Version
    private Long version;

    private int availableQuantity;
}
```

Under `DISABLE_SELECTIVE`, annotation `false` excludes InventoryItem from L2 cacheability. Under `ENABLE_SELECTIVE`, simply omitting opt-in suffices by policy; adding `false` explicitly can clarify intent.

Why does InventoryItem usually require caution?

- Quantities change constantly.
- It may be updated by batch jobs.
- Some updates use native SQL with conditional decrements.
- Stale data leads to wrong business decisions.
- Multiple concurrent writers need `@Version`/locks/constraints.

However, **disabling L2 cache does not automatically make inventory logic safe**. You still need transactions, optimistic/pessimistic locking or atomic updates, and database constraints. L1 and transaction isolation still apply.

## 29. When Entities Contain Sensitive Data

Some systems do not want a shared cache holding certain entity types longer than necessary, such as those containing PII or security-sensitive state.

`@Cacheable(false)` under `DISABLE_SELECTIVE` or mode `NONE` can be part of the policy, but does not replace:

- Encryption at rest/in memory where appropriate.
- Application cache TTL/eviction.
- Authorization and tenant isolation.
- Data retention rules.
- Auditing for external cache storage.
- Data deletion/erasure procedures.
- Protecting logs and backups.
- Mechanisms preventing caching queries with sensitive info at other layers.

In particular, turning off JPA L2 **does not turn off HTTP, Redis application caches, browser caches, or CDNs**. Inspect the entire data flow.

## 30. Multi-Node Environments: Local Cache vs. Cluster Cache

An application running on one JVM may encounter few consistency issues, while production has multiple instances:

```text
App Node A           App Node B
  L2 cache A           L2 cache B
       │                    │
       └──────── DB ────────┘
```

If A updates Book and invalidates cache A while B retains the old entry, B can return stale state depending on configuration.

Some cache backends support distributed caching or clustered invalidation. Yet `SharedCacheMode` and `@Cacheable` **do not define a coherence protocol across JVMs**.

When running multiple nodes:

- Choose a cache backend with a suitable coherence model.
- Understand invalidation vs. replication.
- Design transaction commit/invalidation ordering.
- Test versioned entities.
- Measure stale-read windows.
- Define behavior during network partitions.
- Set TTL if the policy permits eventual freshness.
- Test updates from both nodes and batch jobs.

**"Both nodes have @Cacheable" does not mean they automatically share a consistent memory space.**

## 31. Updating via a JPA Managed Entity

When a cached entity is updated normally:

```java
em.getTransaction().begin();

Book book = em.find(Book.class, 42L);
book.rename("New Title");

em.getTransaction().commit();
```

The JPA provider is responsible for executing entity lifecycle and managing cache interactions per supported cache configuration/concurrency strategy.

However, do not assume the provider always updates L2 **immediately at the setter**. Flush/commit timing determines what data counts as committed, and transaction rollback must not turn cached state into saved values.

For sensitive consistency, review the provider's cache concurrency strategy and test with actual transaction commits/rollbacks.

### `flush()` Is Not Commit

```java
book.rename("New");
em.flush();
```

SQL may have executed inside the transaction while still uncommitted. Do not conclude the shared cache already exposes state "New" to all transactions just because flush finished.

## 32. Updates Outside JPA Can Make L2 Stale

Suppose a JDBC job runs:

```sql
UPDATE books
SET title = 'New title from batch'
WHERE id = 42;
```

If Book #42 sits in the JPA provider's shared cache, a new transaction calling `em.find(Book.class, 42L)` may receive old state if the cache entry is not invalidated via an appropriate mechanism.

Why?

- SQL executed **outside ORM awareness**.
- The provider does not necessarily know when the external job commits.
- The cache backend does not understand arbitrary SQL on its own.
- `@Version` is not incremented unless the SQL does so.
- Multiple nodes may hold independent cached entries.

Countermeasures:

1. Prefer unifying write paths when possible.
2. Design invalidation after the external writer commits.
3. If the DB changes via an event stream, emit events carrying entity IDs/types to evict.
4. Use cache TTL when a staleness window is acceptable.
5. Use bypass/refresh for use cases requiring fresh reads.
6. Maintain version/optimistic-locking discipline in native/bulk writes.
7. Verify on the specific provider/cache backend.

Do not trust `@Cacheable(true)` and `@Version` to coordinate every SQL statement automatically in any system.

## 33. Bulk JPQL and Native SQL Also Require Cache Invalidation Consideration

In JPA:

```java
int changed = em.createQuery(
    "UPDATE Book b " +
    "SET b.title = :title " +
    "WHERE b.id = :id"
).setParameter("title", "Bulk change")
 .setParameter("id", 42L)
 .executeUpdate();
```

or:

```java
int changed = em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, "Native change")
 .setParameter(2, 42L)
 .executeUpdate();
```

Bulk DML does not pass through each managed entity via normal dirty checking. Consequences:

- Managed Book in L1 can become stale.
- Shared cache invalidation depends on the provider and how well it knows which tables/entities are affected.
- Some providers have automatic evict/refresh mechanisms for bulk JPQL/native DML, yet do not assume they cover all custom SQL/stored procedures.
- Native SQL does not auto-increment `@Version` unless written in SQL.
- Query caches or application DTO caches may need separate invalidation.

### An Intentional Strategy

After a bulk update of known scope, you can do:

```java
em.flush(); // Only when valid pending changes must sync before bulk DML.

int count = em.createNativeQuery(
    "UPDATE books SET title = ? WHERE id = ?"
).setParameter(1, newTitle)
 .setParameter(2, id)
 .executeUpdate();

em.clear(); // Drop potentially stale L1 state if detaching the whole context is acceptable.
```

After transaction commit and at a safe boundary, consider:

```java
emf.getCache().evict(Book.class, id);
```

However, **invalidation timing relative to commit and concurrent readers must be designed carefully**. For instance, evicting too early before commit lets another transaction load and re-cache old state; post-commit invalidation or the provider's transaction-aware cache mechanism may be better suited. Do not copy an evict call into the middle of a transaction and treat it as a strong cluster-wide guarantee.

## 34. Why Calling `clear()` Alone Does Not Fix Stale Shared Cache

Suppose Book #42 in L2 has title "Old". You call:

```java
em.clear();
```

The current context drops managed Book. However, if the shared cache still retains the "Old" entry, the next `find()` can retrieve that same entry from L2.

To separate the two layers:

```java
em.clear();

emf.getCache().evict(Book.class, 42L);

Book reloaded = em.find(Book.class, 42L);
```

This can force the provider down a path without stale L1/L2 entries, though you must still account for transaction isolation, cache backend, and real DB state. If unflushed dirty changes exist, `clear` can drop them. Thus, this pattern is only suitable when the author understands pending state and transaction boundaries.

**Clearing L1 and evicting L2 are two independent decisions.**

## 35. Why Calling `evict(Book.class,id)` Alone Can Still Read Stale Values

Suppose:

```java
Book book = em.find(Book.class, 42L);

emf.getCache().evict(Book.class, 42L);

Book again = em.find(Book.class, 42L);
```

`again` can be the same Java instance `book` in L1, with the old title.

So if a user reports "evicted cache yet the value hasn't changed," ask:

- Is the entity already managed in the same EntityManager?
- Does the persistence context have extended scope?
- Is there a query/DTO cache at another layer?
- Is there a database transaction snapshot/isolation effect?
- Has the external update committed yet?
- Did eviction run on the right EntityManagerFactory/node/cache region?
- Are entity inheritance/proxy types involved?

**Do not blame every stale read on an L2 cache bug.**

## 36. Cache and Native Queries Returning Entities

A native query:

```java
Query query = em.createNativeQuery(
    "SELECT id, version, title, price " +
    "FROM books WHERE id = ?",
    Book.class
);
```

can return a managed Book if the mapping matches. This does not mean native SQL always bypasses L1/L2 and refreshes an already-managed entity.

If Book #42 is already managed in the context, the provider must respect persistence identity semantics. A native entity result may reuse the managed representative.

Conversely, a native scalar query:

```java
String title = (String) em.createNativeQuery(
    "SELECT title FROM books WHERE id = ?"
).setParameter(1, 42L)
 .getSingleResult();
```

reads a SQL scalar result; it does not auto-update a managed Book nor mean the result is cached in the L2 entity cache.

When investigating stale state, identify whether the query returns **scalars, Object[], or managed entities**.

## 37. Caching Does Not Replace Optimistic Locking

`@Version`:

```java
@Entity
@Cacheable(true)
public class Book {
    @Id
    private Long id;

    @Version
    private Long version;
}
```

If two transactions concurrently update Book, optimistic locking still must be considered per JPA semantics. A cache entry does not render database version checks meaningless.

Cases to distinguish:

- **L2 hit + managed update:** the provider must still ensure valid updates per transaction/versioning.
- **L2 stale from native SQL outside ORM:** version check might not catch it if SQL did not increment version.
- **L1 stale after bulk DML:** even after evicting L2, a managed object could still overwrite state if flushed later.
- **READ-only caching:** some providers have strategies suited for truly immutable entities, which must not be used on frequently updated entities.
- **Replica lag:** a slow DB read replica is not a `SharedCacheMode` bug; bypassing cache does not eliminate replica lag either.

Caching is a state-access optimization, not a complete concurrency-control policy.

## 38. Configuring Shared Cache per Environment

A project might have:

```text
Development:
  Small data volume
  Sometimes SQL logging enabled

Integration test:
  Tests cacheability, eviction, and transaction correctness

Production:
  Real L2 backend
  Multiple nodes
  Monitoring hits/misses, memory, and invalidation
```

Different modes can be chosen per goal, yet avoid testing code only under `NONE` while production runs `ALL` without cache-consistency tests.

A strategy:

- Unit tests: verify entity annotations and simple DTO mappings.
- Integration tests without cache: verify business semantics.
- Integration tests with cache: verify behavior in production mode.
- Performance tests: measure hits/misses/DB SQL across multiple contexts.
- Multi-node tests: verify invalidation when other writers exist.

**Testing with real L2 requires a production-like backend/cache provider sufficient to reproduce critical configurations.**

## 39. Planning Tests via the Mode Matrix

If a project has two entities:

```java
@Entity @Cacheable(true)
class Category { /* ... */ }

@Entity @Cacheable(false)
class InventoryItem { /* ... */ }
```

Scenarios:

| Mode | Category Cacheable? | InventoryItem Cacheable? | Conclusion to Verify |
| --- | --- | --- | --- |
| ALL | Yes | Yes | ALL applies broadly |
| NONE | No | No | No shared entity cache |
| ENABLE_SELECTIVE | Yes | No | Opt-in works |
| DISABLE_SELECTIVE | Yes | No | Opt-out works |
| UNSPECIFIED | Unknown beforehand | Unknown beforehand | Provider-specific default |

With an unannotated entity, add a test to distinguish `ENABLE_SELECTIVE` and `DISABLE_SELECTIVE`.

### Do Not Expect Runtime Mode Switching on One EntityManagerFactory

`SharedCacheMode` is a persistence-unit/EntityManagerFactory-level setting. Changing mode in a test usually means creating a separate factory/configuration and ensuring resources are properly closed. Do not use `em.setProperty(...)` expecting to flip the whole factory from ALL to NONE while contexts are running.

When running matrix tests, each configuration may need its own persistence unit or bootstrapped factory.

## 40. Integration Test: Verify Context Identity First

A foundational test:

```java
@Test
void sameEntityManagerKeepsIdentity() {
    EntityManager em = emf.createEntityManager();

    try {
        Book first = em.find(Book.class, bookId);
        Book second = em.find(Book.class, bookId);

        assertSame(first, second);
    } finally {
        em.close();
    }
}
```

This test reminds us that the identity map is active **even when shared cache mode is NONE**. Thus **never use this test as proof of second-level caching**.

An anti-pattern:

```java
Book first = em.find(Book.class, id);
Book second = em.find(Book.class, id);

assertEquals(1, sqlCount);
```

and concluding `@Cacheable` worked—it may be purely L1.

## 41. Integration Test: Measuring Across Two EntityManagers

Example measuring initial and subsequent reads across two different contexts:

```java
@Test
void cacheabilityCanBeObservedAcrossContexts() {
    emf.getCache().evict(Book.class, bookId);

    EntityManager em1 = emf.createEntityManager();
    try {
        assertNotNull(em1.find(Book.class, bookId));
    } finally {
        em1.close();
    }

    EntityManager em2 = emf.createEntityManager();
    try {
        assertNotNull(em2.find(Book.class, bookId));
    } finally {
        em2.close();
    }

    // Read Hibernate/EclipseLink statistics or SQL capture
    // here if supported by the provider/backend.
}
```

This test **does not prove a cache hit by itself**: it only sets up observation across independent contexts.

To draw conclusions:

- Enable a real second-level cache.
- Configure the right shared cache mode.
- Choose a cacheable entity.
- Use SQL traces/provider statistics.
- Inspect cache entry hits/misses via backend APIs.
- Avoid warming the shared cache from fixture/setup.
- Avoid running parallel workloads that pollute statistics.

When mode is NONE or the entity is not cacheable, SQL typically fires in every fresh context absent other caching. However, exact statement counts still depend on lazy relations, provider fetching, and other queries.

## 42. `Cache.contains` as a Check

Example:

```java
Cache cache = emf.getCache();

cache.evict(Category.class, categoryId);

boolean before = cache.contains(
    Category.class, categoryId
);

EntityManager em = emf.createEntityManager();
try {
    em.find(Category.class, categoryId);
} finally {
    em.close();
}

boolean after = cache.contains(
    Category.class, categoryId
);
```

In an active L2 setup, a load can turn `after` into true. However:

- The cache entry might not be stored per hint/provider policy.
- The provider might not support shared caching, keeping `contains` always false.
- The entry might be evicted due to memory pressure or TTL.
- If the cache backend uses asynchronous operations, timing can differ.
- With entity inheritance mappings or provider-specific keys, observed behavior must be verified.

**A test relying solely on `contains` without verifying the cache backend is actually running can yield false conclusions.**

## 43. Testing Eviction: Do Not Reuse the Same Context

A properly targeted eviction test should:

1. Ensure the cache entry exists in the provider/backend.
2. Call `emf.getCache().evict(EntityClass.class, id)`.
3. Close any EntityManager used to seed/read the entry, or at least do not use a context that already manages the entity to observe reloading.
4. Open a fresh EntityManager.
5. Execute `find`.
6. Check SQL/cache statistics, not just getters.

Example:

```java
@Test
void evictionShouldForceCacheMissInFreshContext() {
    warmCacheWithCommittedCategory(categoryId);

    emf.getCache().evict(
        Category.class,
        categoryId
    );

    EntityManager fresh = emf.createEntityManager();

    try {
        Category category = fresh.find(
            Category.class,
            categoryId
        );

        assertNotNull(category);
    } finally {
        fresh.close();
    }

    // Verifying miss/SQL is provider-specific.
}
```

`warmCacheWithCommittedCategory` must be a helper using its own context/transaction; do not assume uncommitted fixtures warm the shared cache in the same way.

## 44. Testing Store/Retrieve Bypass

A test needs to verify the hints:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS,
    "jakarta.persistence.cache.storeMode",
    CacheStoreMode.BYPASS
);

EntityManager em = emf.createEntityManager();

try {
    Book book = em.find(
        Book.class,
        bookId,
        hints
    );

    assertNotNull(book);
} finally {
    em.close();
}
```

When comparing against default USE mode, use:

- Real provider/cache backend.
- A fresh EntityManager each time.
- Controlled cache entry state.
- SQL statistics/trace.
- Committed, stable data.
- No concurrent tests flushing/evicting simultaneously.

**Do not assert that calling BYPASS in a context already managing Book will always generate a SELECT**, since L1 can still return the same object.

## 45. Testing External Updates Causing Stale Cache

A valuable scenario:

1. Seed Book and commit.
2. Enable shared cache, load Book #42 via a context so the entry can be cached.
3. Close context.
4. Use JDBC or another application to update Book #42 and commit.
5. Use a fresh EntityManager to read Book with default cache settings.
6. Observe potentially stale state depending on provider/backends.
7. Evict Book #42 from shared cache or use BYPASS appropriately.
8. Use another fresh EntityManager to re-read.
9. Verify the new committed value via JDBC/SQL when needed.

This is a **stale/invalidation policy test scenario**, not a portable assertion that "every provider must return stale data at step 5."

Outcomes depend on provider/backend and update path. Some cache infrastructures have different TTL/invalidation causing immediate fresh visibility; what matters is knowing and controlling consistency boundaries.

### When the External Writer Uses Native SQL via the Same Provider

The provider may recognize certain affected tables and auto-invalidate cache regions via its own mechanism. **Do not turn one case handled by Hibernate into a standard JPA claim for every native query.** Test each kind of bulk operation in practice.

## 46. Testing Bulk Updates and First-Level Cache

An example checking the difference:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    Book managed = em.find(Book.class, bookId);

    em.createQuery(
        "UPDATE Book b " +
        "SET b.title = :title WHERE b.id = :id"
    ).setParameter("title", "Bulk changed")
     .setParameter("id", bookId)
     .executeUpdate();

    // managed.getTitle() may still hold the old state.
    // Context/refresh strategy must be determined.

    em.getTransaction().commit();
} finally {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    em.close();
}
```

Even if L2 handles invalidation properly, **the L1 of the EntityManager holding Book can still be stale**. When debugging, separate two issues:

- "Managed Book in context has not refreshed."
- "Shared cache entry remains stale after transaction."

Do not call `Cache.evictAll()` to fix a stale managed Book in the current context. That empties L2 broadly without changing L1.

## 47. Spring Boot/Hibernate: Multi-Layer Configuration

A Spring Data JPA application using Hibernate may have:

```text
Spring Boot application configuration
          │
          ▼
Hibernate/JPA EntityManagerFactory settings
          │
          ├─ SharedCacheMode policy
          ├─ @Cacheable entity metadata
          ├─ Hibernate L2 enabled/region factory
          ├─ Cache backend (JCache/Ehcache/Infinispan/...)
          └─ Hibernate cache regions/concurrency strategies
```

Familiar provider-specific property example:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=jcache
```

Exact syntax/values for `region.factory_class` and how the cache provider is supplied can change by Hibernate version. Consult docs for the deployed version and ensure the cache provider library is installed.

Do not treat two illustrative lines as a complete production config: cache regions, provider classes, properties, transaction strategies, and classpath entries may still be needed.

### Spring `@Cacheable` Is Not JPA `@Cacheable`

Spring has:

```java
org.springframework.cache.annotation.Cacheable
```

distinct from:

```java
jakarta.persistence.Cacheable
```

| Annotation | Placed On | Meaning |
| --- | --- | --- |
| `jakarta.persistence.Cacheable` | Entity class | JPA shared-cache eligibility |
| `org.springframework.cache.annotation.Cacheable` | Method/class per Spring caching abstraction | Caches method call results per Spring key, cache manager, and policy |
| `org.hibernate.annotations.Cache` | Hibernate entity/collection mapping | Provider-specific L2 cache region/strategy |

If a service method has `@org.springframework.cache.annotation.Cacheable` and returns a Book DTO, that is an **application cache**; do not assume it replaces or is controlled by `SharedCacheMode`.

Conversely, if entity Category has JPA `@Cacheable(true)`, Spring `@Cacheable` on service methods is not automatically enabled.

## 48. Monitoring: Hits, Misses, and Evictions

When enabling shared caching, measure:

- L2 cache hit count/rate.
- L2 miss count/rate.
- Cache put count.
- Eviction count.
- Cache memory footprint.
- Cache entry TTL/expiry.
- DB SELECT count.
- Response latency and p95/p99.
- Transaction contention.
- Stale-data incidents/invalidation lag.
- GC pressure or remote cache latency.
- Cluster synchronization cost.

Specific metrics are provider/backend-specific. For example, Hibernate offers a `Statistics` API for second-level cache metrics, though it is not part of the mandatory Jakarta Persistence API.

A high cache hit rate is not automatically good if:

- Cache hits return wrong data.
- Every update must invalidate huge numbers of regions.
- Serialization/network to a distributed cache costs more than a DB query.
- The cache stores huge, rarely used data.
- Cache hits appear only due to an artificial test workload.

**Measure correctness and performance together.**

## 49. A Meaningful Cache Benchmark

Do not benchmark:

```java
for (int i = 0; i < 10_000; i++) {
    em.find(Book.class, 42L);
}
```

inside **the same EntityManager** and claim L2 eliminated 9,999 SELECTs. That result mostly reflects the L1 identity map.

A more meaningful L2 benchmark:

1. Seed data and commit.
2. Close setup contexts.
3. Run multiple independent EntityManagers/transactions.
4. Distribute IDs according to a realistic workload (hot IDs and cold IDs).
5. Use a production-like cache provider/backend.
6. Measure before/after warm-up.
7. Include realistic update/evict ratios.
8. Include multi-node topology and latency if production has them.
9. Ensure DB connection pool/config does not become a confounding variable.
10. Measure end-to-end latency and memory, not only SQL counts.

Comparing `NONE` vs. `ENABLE_SELECTIVE` under the same workload helps decide which entities are worth caching. Do not look blindly at raw SELECT counts because some queries still run to pick IDs.

## 50. Common Mistakes

### Mistake 1: Thinking `SharedCacheMode.NONE` Disables L1 Too

Wrong. The persistence context still retains managed entities within an EntityManager.

### Mistake 2: Thinking `@Cacheable(true)` Alone Enables Caching

Wrong. You need the right mode, provider support, and L2 infrastructure.

### Mistake 3: Using `ALL` and Thinking `@Cacheable(false)` Excludes an Entity

Under `ALL`, all entities fall under the mode's cacheable scope. For per-entity opt-out, choose `DISABLE_SELECTIVE` and declare `@Cacheable(false)`.

### Mistake 4: Using `ENABLE_SELECTIVE` Without Annotating Entities to Cache

Unannotated entities are not automatically cacheable in this mode.

### Mistake 5: Using `DISABLE_SELECTIVE` and Adding a Sensitive Entity Without `false`

New entities become cacheable by default. Policy/code review is required.

### Mistake 6: Treating `UNSPECIFIED` as a Fixed Cross-Provider Mode

No. Providers determine default behavior.

### Mistake 7: Assuming an L2 Hit Always Means Zero SQL Executes

JPQL queries may still need SQL to find matching IDs, and associations may lazy-load.

### Mistake 8: Confusing Query Cache with Entity Cache

`@Cacheable` does not implicitly cache entire JPQL/native query result sets.

### Mistake 9: Thinking Caching an Entity Caches All Collections

Collections/associations have separate regions and fetching semantics.

### Mistake 10: Evicting L2 Then Reading the Same Managed Book in L1

Can still return the old Java object. Use a fresh context or appropriate refresh.

### Mistake 11: Clearing L1 and Thinking Shared Cache Is Cleared Too

No. `em.clear()` is not `emf.getCache().evictAll()`.

### Mistake 12: Using Retrieve BYPASS to Bypass L1 Too

No. Bypass hints control shared-cache retrieval per contract; they do not break the identity map.

### Mistake 13: Native SQL Modifies DB Without Invalidating L2

Can cause stale entries. Design an explicit policy for external writes.

### Mistake 14: Evicting Before Commit and Assuming No Stale Reloads

Concurrent readers can reload stale state before the writer commits. Account for invalidation timing and transactional cache integration.

### Mistake 15: Thinking `@Version` Automatically Handles All Native SQL Updates

No. Native SQL must honor versioning if consistent optimistic semantics are desired.

### Mistake 16: Thinking Spring `@Cacheable` Is JPA `@Cacheable`

Different packages, purposes, and cache managers.

### Mistake 17: Thinking Hibernate `@Cache` Is a Portable JPA Annotation

No. It is provider-specific.

### Mistake 18: Configuring Cache in One File Yet Overridden at Runtime

Check which configuration source actually takes effect.

### Mistake 19: Benchmarking Multiple `find` Calls in the Same EntityManager

That mainly measures L1, not L2.

### Mistake 20: Expecting the Cache API to Report Exact SQL Counts Across Providers

`Cache.contains` and `evict` do not replace provider-specific statistics and traces.

### Mistake 21: Caching Sensitive Data Without Considering Retention/Security

L2 is just one of several cache layers; control the entire system.

### Mistake 22: Enabling `ALL` on a Multi-Node System Without Coherence Policy

Stale-state risk if backend/invalidation is uncoordinated.

### Mistake 23: Enabling Cache to "Fix" N+1

N+1 requires fetch plans/projections/batching; caching only reduces part of the cost on hits.

### Mistake 24: Thinking `FORCE_INCREMENT`/Pessimistic Locking Syncs Caches Across All Nodes

Locking/versioning and shared cache invalidation are distinct mechanisms.

### Mistake 25: Calling `evictAll()` After Every Update

Evicts unrelated hot entries, creating heavy DB load. Choose appropriately scoped invalidation.

## 51. Practice Exercises

### Exercise 1: Choosing a Mode for a Low-Volatility Entity

Category is read on most requests and rarely edited. InventoryItem updates continuously.

**Question:** Which mode caches Category without caching InventoryItem via opt-in?

**Answer:** `ENABLE_SELECTIVE` with `@Cacheable(true)` on Category and no opt-in on InventoryItem.

### Exercise 2: ALL and Annotation false

```java
@Entity
@Cacheable(false)
class InventoryItem {}
```

Persistence unit has `ALL`.

**Question:** Is InventoryItem eligible for caching under mode ALL?

**Answer:** Yes under ALL semantics. To opt out per entity, use `DISABLE_SELECTIVE`.

### Exercise 3: NONE and Annotation true

```java
@Entity
@Cacheable(true)
class Category {}
```

Persistence unit has `NONE`.

**Question:** Is Category enabled for shared caching under this policy?

**Answer:** No. `NONE` prevents entities from being cacheable in the persistence unit's shared cache.

### Exercise 4: ENABLE_SELECTIVE and Missing Annotation

```java
@Entity
class Category {}
```

**Question:** Cacheable?

**Answer:** Not opted in under `ENABLE_SELECTIVE` without appropriate annotation/inherited metadata.

### Exercise 5: DISABLE_SELECTIVE

Entity Book has no `@Cacheable`; PaymentAttempt has `@Cacheable(false)`.

**Question:** Which type is cache-eligible?

**Answer:** Book is; PaymentAttempt is not.

### Exercise 6: UNSPECIFIED

Project does not configure `shared-cache-mode`.

**Question:** Can we conclude entities are uncached?

**Answer:** No. Must inspect provider defaults and runtime configuration.

### Exercise 7: L1 vs. L2

Two `em.find(Book.class, id)` calls inside the same EntityManager skip the second SQL.

**Question:** Is L2 proven?

**Answer:** Not yet. The L1 identity map can explain this behavior.

### Exercise 8: L2 Across Different Contexts

Read Category in EntityManager A then in fresh EntityManager B.

**Question:** How do we know B used L2?

**Answer:** Control shared cache state and measure provider SQL/cache statistics; do not rely solely on comparing Java references.

### Exercise 9: Evict

`emf.getCache().evict(Book.class, id)` then `em.find(Book.class,id)` in a context still holding Book.

**Question:** Will a fresh SELECT definitely fire?

**Answer:** No. L1 can return the managed Book.

### Exercise 10: Bypass

`CacheRetrieveMode.BYPASS` is used on `find`, while Book is already managed.

**Question:** Why might stale state still appear?

**Answer:** The hint bypasses shared cache; it does not clear the L1 identity map or auto-refresh managed entities.

### Exercise 11: Native SQL

A JDBC batch updates Book titles while JPA L2 retains stale entries.

**Question:** What needs to be done?

**Answer:** Design an invalidation/refresh strategy after commit, evict appropriate entries/regions, consider bypass and fresh contexts; do not assume `@Version` auto-fixes when native updates fail to bump version.

### Exercise 12: Query Cache

JPQL `SELECT b FROM Book b WHERE b.price > :min` still sends SQL even though Book is `@Cacheable(true)`.

**Question:** Is that a contradiction?

**Answer:** No. Entity cache differs from query result cache; the provider may need SQL to find IDs matching the predicate.

### Exercise 13: Association

Book is cached yet `book.getReviews()` triggers a SELECT.

**Question:** Why?

**Answer:** Cacheability of Book does not mean the Reviews collection/Review entities are cached or eager-fetched.

### Exercise 14: Spring Annotation

`@org.springframework.cache.annotation.Cacheable` on service GET BookCard.

**Question:** Can it be controlled via `SharedCacheMode.NONE`?

**Answer:** Not directly. Spring method cache is a separate application-level mechanism.

### Exercise 15: Hibernate Cache Annotation

`@org.hibernate.annotations.Cache` is added on Category.

**Question:** Is it portable across JPA providers?

**Answer:** No. It configures Hibernate-specific cache behavior/region strategies.

### Exercise 16: Cluster

Node A updates Book and evicts cache A; node B still returns old Book.

**Question:** Does `@Cacheable` automatically guarantee coherence?

**Answer:** No. Distributed cache/invalidation coordination or an acceptable staleness policy is required.

### Exercise 17: Version

Native UPDATE on Book title does not increment version.

**Question:** Is `@Version` on the entity enough to detect every stale read?

**Answer:** No. External/native writers must coordinate versioning/invalidation per business rules.

### Exercise 18: Inheritance

Base entity `@Cacheable(true)`; subclass has no annotation.

**Question:** Should we inspect only annotations placed directly on the subclass?

**Answer:** No. Consider `@Cacheable` inheritance/override semantics and how the provider organizes entity hierarchy caches.

### Exercise 19: TTL

Team wants Category to expire after 30 minutes.

**Question:** Can TTL be set directly via `@Cacheable(ttl=...)`?

**Answer:** No. JPA `@Cacheable` has no TTL attribute; configure it via the corresponding provider/cache backend.

### Exercise 20: Cache Refresh

You want a single query to skip stale shared cache and refresh cache from DB.

**Hint:** Use `CacheRetrieveMode.BYPASS` combined with `CacheStoreMode.REFRESH` in an appropriate scope, ensure no stale managed entity sits in L1, and verify provider behavior.

## 52. Pre-Production Shared Cache Checklist

1. Are L1 and L2 clearly distinguished in the architecture?
2. Which mode is the persistence unit using: ALL, NONE, ENABLE_SELECTIVE, DISABLE_SELECTIVE, or UNSPECIFIED?
3. Is the active mode verified not to be overridden by framework/container settings?
4. Is the cache provider/backend actually enabled and compatible with the JPA provider?
5. Which entities are cacheable per the mode/annotation matrix?
6. Are `@Cacheable` inheritance/override semantics in entity hierarchies understood?
7. Are fast-changing or sensitive entities excluded where needed?
8. Is it understood that `@Cacheable(true)` does not guarantee cache hits?
9. Are JPA `@Cacheable`, Hibernate `@Cache`, and Spring `@Cacheable` distinguished?
10. Is a query result cache needed separately from entity cache?
11. Do collections/associations have separate fetch/cache strategies?
12. Are `@Version` and an appropriate concurrency strategy used?
13. Do all write paths go through JPA, or are there JDBC/native/bulk/external writers?
14. Is there a post-commit invalidation strategy for external writes?
15. Have races when evicting before commit been evaluated?
16. Are there multiple nodes/JVMs needing coherence or a TTL policy?
17. Are first-level contexts controlled when testing shared-cache bypass/evict?
18. Is it clear that `CacheRetrieveMode` and `CacheStoreMode` only govern individual operations?
19. Is indiscriminate calling of `evictAll()` avoided?
20. Are cache memory size, TTL, eviction, and monitoring policies in place?
21. Is PII/tenant data protected across other cache layers?
22. Were tests run with cache NONE to verify business correctness?
23. Were tests run with a production-like L2 provider and multiple EntityManagers?
24. Was cache entry invalidation tested after managed updates/rollbacks?
25. Were native/bulk SQL tested so caches are not unexpectedly left stale?
26. Were query results/projections tested so they are not confused with entity cache?
27. Are hits/misses/puts/evictions measured rather than just repeating `find` in one context?
28. Were DB load, p95 latency, heap/GC, and network overhead evaluated?
29. Is graceful degradation available if the cache provider goes down?
30. Is cacheability policy documented for new entities as the schema evolves?

This checklist guides real-world design and rollout; it does not imply every JPA application must enable L2. Without measurable gains or a clear invalidation policy, `NONE` or a restrictive `ENABLE_SELECTIVE` can be simpler and safer.

## Conclusion

**`SharedCacheMode` is the persistence-unit-level shared cache policy; `@Cacheable` is metadata on an entity type used to select cacheability when selective mode is active.**

Five values to remember:

- **`ALL`**: all entities eligible for shared cache.
- **`NONE`**: no entities eligible for shared cache.
- **`ENABLE_SELECTIVE`**: opt-in via `@Cacheable(true)`.
- **`DISABLE_SELECTIVE`**: opt-out via `@Cacheable(false)`.
- **`UNSPECIFIED`**: provider-specific default; do not rely on it if a stable policy is required.

A `@Cacheable(true)` annotation does not supply an L2 backend, does not cache the whole object graph, does not turn on query caching, and does not guarantee always-fresh data. First-level caching still exists within every persistence context even when shared caching is off. To control a single read, JPA also provides `CacheRetrieveMode` and `CacheStoreMode`; to manage cached entries, use `EntityManagerFactory.getCache()` with appropriate `contains`/`evict`/`evictAll` calls.

In systems with multiple writers, bulk/native SQL, and multiple application nodes, correctness also depends on **versioning, transaction boundaries, cache concurrency strategy, and invalidation policy**. Test across multiple independent EntityManagers, manage L1 and L2 separately, measure cache hits/misses alongside SQL counts, and confirm updates outside the ORM do not leave the application reading data stale beyond acceptable thresholds.

Four central questions when configuring are: **"Which mode is the persistence unit in? Is this entity type cache-eligible under the mode and annotations? Does the cache provider actually store/read entries across contexts? And when the database changes outside JPA, who is responsible for refreshing or invalidating cached state?"** Answering those four questions clearly will help use `SharedCacheMode` and `@Cacheable` for their intended purpose: **improving performance without unintentionally trading away clarity and data consistency**.
