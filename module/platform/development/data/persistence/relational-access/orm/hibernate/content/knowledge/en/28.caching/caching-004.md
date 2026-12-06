# Read-Only or Read-Write Strategies Based on Provider Guarantees

In Hibernate ORM, the **second-level cache (L2 cache)** enables reusing entity and collection state across multiple `Session` or `EntityManager` instances. Instead of always hitting the database, Hibernate can retrieve data from a cache region when a record is stored and still valid. This capability is especially useful for rarely changing yet frequently accessed data, such as country lists, tax categories, business configurations, or reference tables.

However, enabling caching is not purely a performance decision. If an entity can change, the system must answer: **When a transaction updates or deletes an entity, how long may other Sessions see the old value? Does the cache know whether a transaction committed or rolled back? In a multi-node cluster, what mechanism synchronizes data across nodes?**

Hibernate provides common **cache concurrency strategies**:

- `READ_ONLY` — for data that genuinely does not change through the ORM.
- `NONSTRICT_READ_WRITE` — tolerates a stale data window, typically used when updates are rare.
- `READ_WRITE` — coordinates more tightly with ORM transactions via soft locks/invalidation, though it is not equivalent to all database isolation levels.
- `TRANSACTIONAL` — relies on a cache provider capable of participating in the required transaction semantics, usually involving JTA/transaction-aware caches.

The strategy name is only **part of the contract**. Final guarantees also depend on the Hibernate version, cache provider, region configuration, single-node vs. multi-node topology, write paths, transaction manager, and cache cluster synchronization level. This lesson distinguishes the strategies, points out what they *do* and *do not* promise, and shows how to choose safely for real applications.

## 1. First distinguish three cache layers

Hibernate has multiple caching mechanisms, and they do not share the same scope.

| Layer | Scope | Primary purpose | Who manages it? |
|---|---|---|---|
| First-level cache (L1) | One `Session`/`EntityManager` | Identity map and managed entity state | Hibernate persistence context |
| Second-level cache (L2) | Usually across `SessionFactory` and multiple Sessions | Reusing entity/collection data | Hibernate coordinating with cache provider |
| Query cache | By cache region/query metadata | Reusing results of eligible queries | Hibernate and provider |

### L1 cache is not an L2 option

Suppose within the same persistence context:

```java
Customer first = entityManager.find(Customer.class, 42L);
Customer again = entityManager.find(Customer.class, 42L);

assert first == again;
```

Normally, Hibernate returns the same managed instance thanks to the identity map. This happens **even when L2 cache is completely disabled**.

The L1 cache is also tied to dirty checking, flushing, entity identity, and lifecycle. Calling `clear()` detaches entities; closing the Session ends the persistence context.

### L2 cache can be shared across Sessions

```text
Session A -----\
                \                 +-------------+
Session B ------> Hibernate ------> L2 cache     |
                /                 +-------------+
Session C -----/                         |
                                         v
                                     Database
```

If `Country#VN` is loaded in Session A and placed into the L2 cache, Session B can later reuse the cache entry without a database SELECT, **provided the region is configured, the entry is still valid, and the provider supports that access path**.

The L2 cache usually stores a Hibernate-managed persistent state representation, not a Java managed instance that can be freely shared across Sessions. Upon materialization, each Session maintains its own identity map and lifecycle.

### Query cache does not replace entity cache

The query cache can remember IDs, scalars, or result representations suitable for the Hibernate version and query type. A query cache hit does not necessarily mean constructing the entire entity graph requires no database access. If results contain entity references whose entity state is absent from L2, Hibernate may still need to load those entities.

Therefore, when asking "read-only or read-write", first clarify that **you mean the concurrency strategy of an L2 entity/collection region**, not `setReadOnly(true)` on a query or a read-only transaction.

## 2. The core question: what consistency level does the cache promise?

An entry `Product#101` in the database has a price of 100,000 VND. The cache holds the same value.

Transaction A changes the price to 120,000 VND. Before A commits, transaction B reads `Product#101`. Later A commits, and transaction C reads again.

Questions that must be answered:

1. Can B see the uncommitted price?
2. After commit, when is the old cached price invalidated or updated?
3. If A rolls back, does the cache restore pre-transaction state?
4. If B and C run on two different application nodes, when does the invalidation message reach the other node?
5. If the database is updated by an application outside Hibernate, how does the cache know?
6. If a network partition slows down or disconnects the cache cluster, can data go stale?

These cannot be answered by the name `READ_WRITE` alone. You must check **Hibernate's strategy contract and the cache provider's actual capabilities**.

### Independent axes

- **Data consistency:** how long can the application tolerate stale values?
- **Transaction integration:** is the cache aware of commit/rollback, or does it just receive put/remove calls?
- **Cluster coherence:** how is the cache region replicated/invalidated across nodes?
- **Write sources:** do all mutations go through Hibernate, or are there JDBC, batch jobs, triggers, ETL?
- **Versioning:** does the entity have `@Version` for optimistic concurrency?
- **Expiration/eviction:** how long do entries live and under what policy are they evicted?

A strategy safe for read-only data on a single node does not automatically become safe for fast-changing prices in a distributed cluster.

## 3. Four common concurrency strategies

| Strategy | Suitable data type | On ORM writes | Consistency expectation | Conditions to watch |
|---|---|---|---|---|
| `READ_ONLY` | Immutable data | Normal updates to cached entries unsupported | Very easy to manage if data is truly immutable | External DB writes can still cause staleness |
| `NONSTRICT_READ_WRITE` | Rarely changes, tolerates brief staleness | Mostly invalidates or coordinates loosely | Allows a staleness window | Do not use for strict correctness |
| `READ_WRITE` | Mutable entity needing cache coordination with Hibernate transactions | Uses protection/invalidation protocol on transaction updates | Stricter than nonstrict, not serializable | Depends on provider, transaction, and cluster semantics |
| `TRANSACTIONAL` | Mutable data, environment with suitable transaction-aware cache | Cache participates in transaction per provider capability | Follows configured transaction guarantees | Not supported by every provider |

This table states the intent of each strategy, **not a guarantee that every provider achieves identical consistency across all topologies**.

Some Hibernate versions and integrations support a subset of strategies. Configuring an unsupported strategy may fail at bootstrap, log a warning, or require adjusting region factory/transaction setup. Never assume every combination is valid.

## 4. `READ_ONLY`: a solid default for immutable data

Suppose a system has a country list:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.Immutable;

@Entity
@Table(name = "countries")
@Immutable
@Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.countries"
)
public class Country {

    @Id
    private String code;

    private String name;

    protected Country() {}

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
```

Here:

- `@Cache(usage = READ_ONLY)` tells Hibernate to use the read-only strategy for the entity region.
- `@Immutable` signals to Hibernate that the entity does not need normal dirty checking/updates.
- Not exposing setters keeps the domain API resistant to mutation.
- Region name `reference.countries` allows independent configuration of capacity, TTL, or monitoring.

### When does `READ_ONLY` actually make sense?

- Country codes or status codes released as versioned data.
- Reference tables virtually immutable over the application's lifetime.
- Data updated via deployments/migrations with clear cache evict/warm procedures.
- If external updates occur, the update process knows to invalidate the cache.

### When does `READ_ONLY` NOT make sense?

- Product price, inventory count, account balance.
- Editable user profiles.
- Frequently toggled feature flags needing immediate visibility.
- Access permissions or security policies that can be revoked immediately.

**`READ_ONLY` does not mean "Hibernate turns the database table read-only".** It constrains how the cache region coordinates entity mutations through the ORM; it does not stop administrators or other applications from running SQL UPDATE on the table.

## 5. What happens if an entity in a `READ_ONLY` region is updated?

Consider:

```java
Country country = entityManager.find(Country.class, "VN");

// Suppose code still has a way to change a field:
country.rename("New Name");

entityManager.flush();
```

If an entity is cached `READ_ONLY` and the ORM is allowed to detect updates, the cache update path may be rejected by the strategy or throw an exception depending on Hibernate/provider/version. With `@Immutable`, Hibernate may skip dirty checking/updating the entity as a separate mechanism. Thus, exact behavior depends on mapping and update path.

Do not rely on either of these behaviors to protect business data. Other safeguards are still needed:

- APIs disallowing arbitrary mutations.
- Database roles restricting UPDATE/DELETE privileges where appropriate.
- Planned migrations for reference data changes.
- Post-deployment eviction.
- Integration tests proving how Hibernate and the provider handle changes.

**`READ_ONLY` is an application promise that the data is suitable for caching as immutable; it is not an automatic database constraint.**

## 6. `@Immutable` and `READ_ONLY` are not the same annotation

`@Immutable` and the cache concurrency strategy serve different purposes:

| Configuration | Primary effect |
|---|---|
| `@Immutable` | Hibernate treats the entity/mapping as immutable during state management |
| `@Cache(usage = READ_ONLY)` | How Hibernate's L2 cache region manages cached data |
| Without `@Cache` | Entity is not necessarily L2 cached, even if marked `@Immutable` |
| JPA `@Cacheable` | Participates in shared cache policy; does not specify Hibernate's concurrency strategy |

An entity can be immutable without using L2 cache. An entity with `@Cache(READ_ONLY)` must be designed under the assumption that data does not change, even if the Java API happens to have setters.

Example of what not to do:

```java
@Entity
@Cache(usage = CacheConcurrencyStrategy.READ_ONLY)
public class Product {

    @Id
    private Long id;

    private BigDecimal price;

    public void changePrice(BigDecimal price) {
        this.price = price;
    }
}
```

`Product` has a price-changing method, making it incompatible with the `READ_ONLY` promise unless it is an immutable snapshot/version never updated in place.

## 7. Does `READ_ONLY` still need TTL or eviction?

Yes. Even data considered immutable still requires cache capacity management.

Reasons an entry leaves the cache:

- The region fills up and the provider applies capacity eviction.
- The entry expires by TTL/TTI per provider configuration.
- Operators explicitly evict during deployment.
- Cache nodes restart, losing in-memory data.
- Application versions change serialization/mapping.
- Cache clusters rebalance or a node fails.

Crucially: **TTL does not replace the correctness of the cache strategy**. If an external writer edits a country name between TTL expirations, clients may see the old value until the entry expires or is evicted.

If data must sync immediately after a migration, do not just set a 24-hour TTL and hope every node updates in time. Establish a verified region invalidation or cache refresh step.

## 8. `READ_WRITE`: for entities updated through the ORM

Example `Product` with mutable price:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "products")
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
public class Product {

    @Id
    private Long id;

    @Version
    private long version;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Product(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void reprice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("price must be nonnegative");
        }
        this.price = newPrice;
    }
}
```

Note: this example uses an assigned identifier for entity illustration, not as a mandatory ID generation pattern. Real applications can use `@GeneratedValue` suited to the database.

### Idea behind `READ_WRITE`

When a transaction updates a cached entity, Hibernate coordinates with the region strategy so it does not simply overwrite the cache with the new value before the database commits. Common implementations use a **soft lock**/marker to guard an entry being updated, combined with invalidation or cache re-population after the transaction completes.

This prevents many cases where the cache would serve uncommitted data and coordinates better under concurrent writers.

However, it does not guarantee that:

- All reads from all nodes linearize immediately at commit.
- The cache enforces the same isolation level as the database.
- External SQL writers trigger cache invalidation automatically.
- Every provider supports the exact same algorithm and consistency level.

## 9. `READ_WRITE` and soft locks: intuitive model

Suppose `Product#101` costs 100,000 VND.

```text
T0: Database = 100000, L2 cache = 100000

T1: Transaction A begins updating Product#101
    Hibernate/region strategy may mark entry as being updated

T2: Transaction B reads Product#101
    Entry is protected: provider may bypass cache
    and load from DB or apply its specific protocol

T3: A flushes UPDATE within transaction
    Database may hold A's uncommitted data for A itself;
    other transactions observe per DB isolation

T4: A commits
    Hibernate/region strategy completes update protocol,
    invalidates or updates cache per implementation

T5: Transaction C reads
    L2 hit if entry is valid; otherwise loads from database
```

This is a **conceptual model**, not a fixed SQL/cache API trace of a specific provider. Details of soft-lock timeouts, tokens, invalidation, and after-transaction completion depend on the Hibernate strategy/provider.

### Soft locks differ from database row locks

A soft lock is a cache entry coordination mechanism. Database row locks are enforced by the DBMS. Do not mistake a soft lock for a distributed database lock providing serializability.

A cache read miss during a soft lock is also not guaranteed to block waiting for the lock: depending on the implementation, it may read from the DB and handle the entry according to its protocol.

## 10. Does `READ_WRITE` mean strong consistency?

Avoid calling it "strongly consistent" without defining exact semantics and configuration.

`READ_WRITE` aims for stricter management of cached mutable entities than `NONSTRICT_READ_WRITE`, but actual guarantees depend on:

- Hibernate version and `RegionFactory`.
- Atomicity or compare-and-swap primitives offered by the provider.
- How the cluster broadcasts invalidation/replication messages.
- Whether transaction completion callbacks execute in proper order.
- Node restarts, network partitions, clock skew, or failovers.
- Database isolation and `@Version`.
- Whether all mutations go through ORM/cache-aware paths.

Even if all application nodes share the same distributed cache, a promise like "reads immediately after commit on any node always see the new price" must be **proven by provider documentation and integration tests**, not inferred from the `READ_WRITE` enum.

### Role of `@Version`

`@Version` lets Hibernate apply optimistic locking to entity mutations. A transaction updating a stale version can fail instead of silently overwriting a newer value. The cache strategy coordinates with version metadata and transaction outcomes per mapping.

However, `@Version` does not replace cache invalidation when the database is modified directly via SQL. An external writer can even increment the version while Hibernate remains unaware that the cache entry is stale.

## 11. `NONSTRICT_READ_WRITE`: trading consistency for performance/simplicity

Example mapping:

```java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.NONSTRICT_READ_WRITE,
    region = "catalog.descriptions"
)
public class ProductDescription {

    @Id
    private Long id;

    @Version
    private long version;

    private String summary;

    protected ProductDescription() {}

    public void rewrite(String text) {
        this.summary = text;
    }
}
```

The `NONSTRICT_READ_WRITE` strategy typically fits when data **can change infrequently**, and the application tolerates a window where some reads still see stale data.

Examples:

- Marketing product descriptions updated a few times a month.
- Public display metadata not used for billing.
- Reference content where brief update propagation lag causes no critical errors.

Should NOT be used for:

- Account balances and cash flows.
- Credit limits.
- Inventory where overselling is unacceptable.
- Access permissions requiring immediate revocation.
- Transaction status deciding whether an operation may run a second time.

### Why is there a stale window?

There is no strong protection protocol like `READ_WRITE` across all update paths. Invalidation can occur at a point that does not completely stop concurrent readers/cache population from seeing the older version. In a clustered cache, messages also incur latency.

There is no standard constant in JPA or Hibernate specifying the speed or length of the stale window. Check the provider/version algorithm, TTL, and topology.

## 12. `NONSTRICT_READ_WRITE` is not `READ_ONLY`

Even though both strategies can be fast for read-heavy workloads, they carry very different meanings:

- `READ_ONLY`: the application should not mutate cached entities via normal lifecycle paths.
- `NONSTRICT_READ_WRITE`: the application **can modify data**, accepting looser cache consistency.
- `READ_WRITE`: the application modifies data and requires tighter cache coordination with transactions.

Do not pick `NONSTRICT` simply because it sounds "less lock-heavy" if a stale read could cause a business defect.

A litmus test: *If an administrator changes a product price and another user briefly sees the old price, can the system tolerate it?* If not, `NONSTRICT_READ_WRITE` is unsuitable for pricing fields used in billing.

## 13. `TRANSACTIONAL`: when the cache provider participates in transactions

Example mapping:

```java
@Entity
@Cache(
    usage = CacheConcurrencyStrategy.TRANSACTIONAL,
    region = "financial.contracts"
)
public class Contract {

    @Id
    private Long id;

    @Version
    private long version;

    private ContractStatus status;

    protected Contract() {}
}
```

`TRANSACTIONAL` is aimed at environments whose cache provider offers proper **transaction-aware** capabilities, typically deployed alongside JTA or a supported transaction integration mechanism.

Core requirement: the cache provider must be able to coordinate cache operations with transaction outcomes per Hibernate's contract. You cannot simply switch the enum from `READ_WRITE` to `TRANSACTIONAL` and assume any cache backend becomes transactional.

### JTA and XA

Some providers/topologies use JTA and can enlist the cache as a transactional resource. Yet you should not state "every `TRANSACTIONAL` cache requires two-phase XA" or "every JTA setup guarantees XA across DB and cache". The strength of atomic commits, resource enlistment, and failure handling depends on the provider, transaction manager, and configuration.

Verify:

1. Does the cache provider support Hibernate's `TRANSACTIONAL` strategy?
2. Are the transaction manager and region factory officially supported together?
3. Do cache operations participate in the same transaction boundary?
4. If the database commits successfully while the cache node fails, what behavior is guaranteed?
5. In a multi-node cluster, what are the exact read isolation and replication semantics?
6. Does startup fail fast on incompatibility, or silently degrade?

Without documentation and test proof, **do not advertise `TRANSACTIONAL` as a system-wide ACID guarantee**.

## 14. Strategies do not replace database transaction isolation

Databases typically provide isolation levels such as `READ COMMITTED`, `REPEATABLE READ`, or `SERIALIZABLE`, with engine-specific details. The L2 cache is an auxiliary state layer.

For instance, a database transaction at `READ COMMITTED` can execute two SELECTs and see changed data between them; meanwhile, a Hibernate Session has an identity map and can return the previously loaded managed entity.

```java
Account account1 = em.find(Account.class, id);

// Another transaction commits changes in the DB.

Account account2 = em.find(Account.class, id);

// Within the same persistence context, typically the same managed instance.
assert account1 == account2;
```

That is Hibernate's identity map behavior; it does not mean database isolation turned into `REPEATABLE READ` or `SERIALIZABLE`.

Conversely, a cache hit across two separate Sessions does not prove their transactions share the same database snapshot.

**L1 identity semantics, L2 concurrency strategy, and DB isolation must be evaluated separately.**

## 15. Visualizing the read and write paths

```mermaid
flowchart TD
    A["Application requests Entity#ID"] --> B{"Already in L1?"}
    B -->|Yes| C["Return managed instance"]
    B -->|No| D{"L2 region enabled and valid entry exists?"}
    D -->|Yes| E["Hydrate entity state into persistence context"]
    D -->|No| F["SELECT from database"]
    F --> G["Put state into L1"]
    G --> H{"Allowed to put into L2?"}
    H -->|Yes| I["Cache region receives entry"]
    H -->|No| J["Do not populate L2"]
    I --> K["Return entity"]
    J --> K
    E --> K
```

The write path takes different steps depending on `READ_ONLY`, `NONSTRICT_READ_WRITE`, `READ_WRITE`, or `TRANSACTIONAL`. Most importantly, cache entries must never be treated like a second database table that can be updated freely bypassing transaction protocols.

## 16. Which capabilities does the cache provider determine?

Hibernate usually provides integration via `RegionFactory`, while the cache provider handles storage and distributed coordination.

Capabilities to check:

| Provider capability | Why does it matter? |
|---|---|
| Key/value storage and expiry | Stores data, manages TTL/capacity |
| Concurrency primitives | Supports soft-lock/atomic cache operations |
| Cluster topology | Keeps nodes coordinating entries |
| Replication/invalidation semantics | Determines stale data window |
| Transaction-aware operations | Prerequisite for `TRANSACTIONAL` |
| Serialization/versioning | Reads cached values across nodes/app versions |
| Eviction APIs | Clears cache regions on deploy, bulk jobs, or external updates |
| Monitoring/metrics | Exposes cache hits/misses/puts/evictions and latency |
| Failure semantics | Defines what happens when cache is unavailable or partitioned |
| Hibernate integration version | Compatibility with APIs and region semantics |

A generic matrix cannot substitute for reading the **exact version** documentation. A provider supporting `READ_WRITE` in local cache mode does not automatically deliver the same guarantee in a distributed cluster.

## 17. Distinguishing Ehcache, Infinispan, JCache, and Hibernate

These technology names sit at different architectural layers:

- **Hibernate ORM:** manages entity state, L2 cache access strategies, and transaction callbacks.
- **JCache (JSR-107):** a standard caching API offering an abstraction over cache providers.
- **Ehcache:** a cache implementation; capabilities and integration depend on major version/configuration.
- **Infinispan:** a cache/data grid system with various cluster and transaction modes.
- **Hibernate region factory/integration module:** the bridge between Hibernate and a cache implementation.

Using the JCache API **does not mean every provider supports all cache concurrency strategies with identical semantics**. Providers may support local caches, distributed caches, or transactional modes depending on their configuration.

Likewise, adopting Infinispan or Ehcache does not automatically make an application immutable or transactional. Read the corresponding Hibernate integration documentation.

## 18. Configuring L2 cache in a Hibernate application

Conceptual configuration for Hibernate with JCache integration:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory
```

In Spring Boot this may be passed as:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=org.hibernate.cache.jcache.internal.JCacheRegionFactory
```

This snippet only illustrates the style of configuration. To make it run, you need:

- The Hibernate JCache module matching your exact Hibernate version.
- JCache API and a compatible provider implementation.
- Region/cache config, capacity, expiry, and provider-specific settings.
- Verification that the package/region factory class is valid in the version used.
- Explicit provider selection if multiple implementations exist on the classpath.

Do not add configuration with the "right class name" and assume caching works; measure cache hits/misses and inspect SQL.

### Hibernate 5, 6, and 7 can differ

Coordinates, property defaults, Jakarta/Javax package compatibility, region factory availability, and query cache internals can change across major versions. Notably, `JCache` does not mean every API namespace migrated in lockstep with Jakarta Persistence. Use dependency/plugin configs matching your project's version instead of copying old properties files.

## 19. `@Cache` annotation and shared-cache mode

Hibernate-specific annotation:

```java
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.products"
)
```

selects the strategy and region for an entity/collection mapping.

Jakarta Persistence provides `@Cacheable`:

```java
@Entity
@Cacheable
public class Country {
    @Id
    private String code;
}
```

It expresses intent to participate in the shared cache according to the persistence unit's `SharedCacheMode`, yet **does not specify `READ_ONLY` or `READ_WRITE` like Hibernate's annotation**.

`SharedCacheMode` values include `ALL`, `NONE`, `ENABLE_SELECTIVE`, `DISABLE_SELECTIVE`, and `UNSPECIFIED`. When caching intentionally, `ENABLE_SELECTIVE` is usually easier to control than caching all entities.

Example in `persistence.xml`:

```xml
<persistence-unit name="appPU">
    <shared-cache-mode>ENABLE_SELECTIVE</shared-cache-mode>
</persistence-unit>
```

Depending on Hibernate configuration, `@Cache` and shared-cache mode interact with L2 enablement policies. Do not assume a single annotation alone creates a region across every stack.

## 20. Do not cache all entities just because L2 exists

Suppose a system has:

- `Country`: 250 rows, virtually static.
- `ProductDescription`: 80,000 rows, updated weekly.
- `Product`: 5 million rows, prices change frequently.
- `InventoryBalance`: mutates continuously.
- `PaymentAttempt`: inserted frequently, status updated multiple times.
- `UserAuthorization`: permissions can be revoked immediately.

L2 cache shines when there is **data reuse** across Sessions. If each record is read once, storage, invalidation, and eviction costs can exceed benefits.

A large table with an unbounded keyspace can cause cache thrashing: entries get evicted shortly after being loaded. Evaluate:

- Working set size.
- Read/write ratio.
- Reuse distance.
- Index/query structure.
- Cost of a DB SELECT vs. cache lookup/network call.
- Entry size and serialization overhead.
- Staleness tolerance.
- Number of application nodes and cache topology.

**"Enable L2 on every entity to lower DB load" is not a sensible default strategy.**

## 21. Choosing based on data characteristics

| Data type | Strategy to consider | Conditions / exceptions |
|---|---|---|
| Immutable country codes | `READ_ONLY` | External migrations require eviction |
| Versioned tax rate categories never updated in-place | `READ_ONLY` | Insert new rows when changing definitions |
| Rarely updated product marketing descriptions | `NONSTRICT_READ_WRITE` | Brief staleness tolerated |
| Mutable product metadata, read-heavy, write-light | `READ_WRITE` | Compatible provider cluster semantics |
| Mutable contracts with transaction-aware cache | `TRANSACTIONAL` if supported | Verify JTA/provider guarantees |
| Account balances | Usually do not L2 cache | Sensitive correctness/concurrent writes |
| Inventory quantities | Usually avoid/do not L2 cache | Consistency matters more than hit ratio |
| Real-time access permissions | Extreme caution | Never rely on stale cached authorization |
| Rarely re-read append-only log data | Usually do not cache entities | Low working set reuse |

These are guidelines, not rigid laws. If an application uses an authoritative external cache, immutable read models, or specialized versioning, choices may differ.

## 22. `READ_ONLY` with truly versioned data

Instead of updating the same row:

```text
tax_rate id=7, value=0.08
   UPDATE value=0.10
```

you can create a new version record:

```text
tax_rate_revision:
    id=7, revision=1, value=0.08
    id=7, revision=2, value=0.10
```

Each revision row is immutable, fitting `READ_ONLY` nicely. However, note:

- The `TaxRateRevision` entity can be `READ_ONLY`.
- The record or pointer indicating "which revision is active" remains mutable and may need a different cache strategy or no caching.
- Queries finding the current revision must be invalidated when the active pointer changes.
- Database uniqueness/validity constraints must still prevent two invalid active revisions.

**Making data immutable by version** is a way to simplify cache consistency instead of forcing `READ_WRITE` caching onto every field.

## 23. `READ_WRITE` and transaction rollback

Suppose Transaction A calls:

```java
Product p = entityManager.find(Product.class, 101L);
p.reprice(new BigDecimal("120000.00"));
entityManager.flush();

throw new RuntimeException("Rollback");
```

The database transaction rolls back, so the new price must not be treated as committed. `READ_WRITE` cache coordination must handle transaction outcomes: it must not simply publish 120,000 as authoritative data in L2 before commit.

This is why `READ_WRITE` needs a more complex protocol than calling `cache.put()` as soon as a setter runs.

Still, exact behavior if a transaction fails between database flush and cache completion, or when a cluster node drops out, depends on the integration. Test rollback/failure paths against your real provider.

### Do not cache managed Java objects directly outside Hibernate

An anti-pattern:

```java
Map<Long, Product> cache = new ConcurrentHashMap<>();
cache.put(product.getId(), product);
```

This is not Hibernate L2 cache. It stores Java objects that may still be managed or detached without Hibernate's identity, versioning, lazy loading, invalidation, or transaction coordination guarantees. With mutable objects, concurrent threads also face data races.

If a custom application cache is needed, usually cache immutable DTOs/projections with an explicit invalidation contract rather than managed entities.

## 24. Updates from other applications: a major blind spot

Suppose backend A uses Hibernate and caches `Product#101` at price 100,000. An external ERP runs:

```sql
update products
set price = 120000.00,
    version = version + 1
where id = 101;
```

The database changed, yet **Hibernate L2 cache does not receive automatic notification** simply because another app wrote SQL.

`READ_ONLY`, `NONSTRICT_READ_WRITE`, and `READ_WRITE` can all keep stale entries if writes bypass cache-coordinated paths. `TRANSACTIONAL` also does not automatically handle external writers outside the shared cache/transaction integration.

Options include:

- Routing all writes through a Hibernate-managed service.
- Emitting eviction/invalidation events after external updates.
- Using an outbox or CDC to synchronize caches upon commit.
- Setting a short TTL if staleness is acceptable.
- Avoiding L2 on tables modified by multiple external apps.
- Using the database as the authoritative read source for information needing immediate consistency.

If using CDC, account for event ordering, retries, duplicate events, and propagation lag. "Having CDC" does not automatically mean strong consistency.

## 25. How do bulk HQL/JPQL UPDATE and DELETE affect the cache?

Example:

```java
int count = entityManager.createQuery("""
    update Product p
    set p.price = p.price * :factor
    where p.category.id = :categoryId
    """)
    .setParameter("factor", new BigDecimal("1.05"))
    .setParameter("categoryId", categoryId)
    .executeUpdate();
```

Bulk DML bypasses the per-instance entity lifecycle and does not automatically update managed `Product` objects. Hibernate tracks query spaces/entity mappings in many HQL/JPQL mutation paths to perform appropriate cache cleanup/invalidation. Yet **do not assume all cached objects, collections, and query results sync as cleanly as when calling setters on individual entities**.

Distinguish:

1. **L1:** can still hold stale `Product` instances; requires `refresh` or `clear`/a separate context.
2. **L2:** provider/Hibernate may invalidate affected regions by query spaces; scope depends on strategy/version.
3. **Query cache:** cached query results also undergo freshness/invalidation tied to tables.
4. **Collection cache:** relationships may change via bulk/native SQL without the ORM fully observing them.
5. **Native SQL / external SQL:** carries less metadata or sits outside ORM integration, requiring active synchronization/eviction.

## 26. Native SQL and stored procedures pose distinct cache risks

Example:

```java
entityManager.createNativeQuery("""
    update products
    set price = price * 1.05
    where category_id = :categoryId
    """)
    .setParameter("categoryId", categoryId)
    .executeUpdate();
```

Or:

```java
entityManager.createStoredProcedureQuery("reprice_products")
    .execute();
```

Hibernate cannot infer all side effects from inside a stored procedure; native SQL can also lack mapping/query space metadata depending on the API call.

If a stored procedure modifies `products`, `product_categories`, and an audit table, evicting a single `Product` is not enough.

Options:

- After the operation, evict all affected entity/collection/query regions.
- Declare synchronized entity/query spaces where supported by that Hibernate version's API.
- Run the procedure in an isolated boundary and avoid reusing stale managed entities.
- Avoid caching tables with write paths unobservable by the ORM.
- Build post-commit event invalidation.

Do not confuse `entityManager.clear()` with L2 eviction: `clear` only affects the current persistence context.

## 27. Eviction via the JPA Cache API

Jakarta Persistence exposes cache access from `EntityManagerFactory`:

```java
EntityManagerFactory emf = entityManager.getEntityManagerFactory();

// Evict one specific entity instance from shared cache:
emf.getCache().evict(Product.class, 101L);

// Evict all cache entries for an entity class:
emf.getCache().evict(Product.class);

// Evict entity data across the shared cache:
emf.getCache().evictAll();
```

This is a portable API example for evicting shared entity caches. It does not promise that all Hibernate query cache regions and collection regions are cleared to the exact scope you desire.

Hibernate's `SessionFactory.getCache()` offers Hibernate-specific APIs for entity, collection, and query region eviction. Check exact method names for your major version.

### Eviction does not update already-managed objects

```java
Product cachedInSession = entityManager.find(Product.class, 101L);

emf.getCache().evict(Product.class, 101L);

Product again = entityManager.find(Product.class, 101L);
```

In the same EntityManager, `again` is normally still `cachedInSession` due to the L1 identity map. To see fresh database state, call `refresh()` where appropriate or open a new persistence context.

## 28. `CacheMode` and cache hints are not concurrency strategies

Hibernate provides `CacheMode` and related APIs to control cache reads/writes within a Session or query. Jakarta Persistence also provides cache hints such as `CacheRetrieveMode` and `CacheStoreMode`.

Example:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.cache.retrieveMode",
    CacheRetrieveMode.BYPASS
);

Product product = entityManager.find(
    Product.class,
    101L,
    hints
);
```

This requests bypassing shared-cache retrieval per JPA semantics. However, **if the entity is already managed in L1**, `find` usually still returns the managed instance; bypassing L2 is not a force-refresh command.

Comparison:

- `CacheConcurrencyStrategy.READ_WRITE`: region protocol for mutable cached entities.
- `CacheRetrieveMode.BYPASS`: controls reading from the shared cache.
- `CacheStoreMode.BYPASS`: controls writing to the cache per JPA semantics.
- Hibernate `CacheMode.IGNORE`/`GET`/`PUT`/`REFRESH`: controls Hibernate-specific cache behavior.

Do not use `CacheMode.IGNORE` as a band-aid for flawed concurrency/invalidation design.

## 29. Query cache is a separate layer

To cache query results, Hibernate can use:

```properties
hibernate.cache.use_query_cache=true
```

Hibernate-specific API example:

```java
Session session = entityManager.unwrap(Session.class);

List<Product> products = session.createSelectionQuery("""
    from Product p
    where p.category.id = :categoryId
    order by p.name
    """, Product.class)
    .setParameter("categoryId", categoryId)
    .setCacheable(true)
    .getResultList();
```

Query caching is not implied by `@Cache(READ_ONLY)` on an entity. An entity can be cached in L2 while a query still hits the database to determine the matching IDs. Conversely, a query cache hit combined with an entity cache miss can still produce SELECTs.

### Query cache freshness

Hibernate tracks modified data/query spaces to decide whether cached results remain valid. Timestamp/query cache region names, stored representations, and invalidation internals vary across Hibernate versions.

If TTL on the timestamp/update-tracking region is misconfigured relative to query-result regions, stale results can occur. Therefore **do not apply arbitrary uniform TTL policies across all regions** without reading Hibernate/provider docs.

## 30. `READ_ONLY` entities do not mean query results stay fixed

Suppose each `Country` is immutable, yet a query fetches active countries:

```java
select c from Country c where c.active = true
```

If an administrator inserts a new country, or active flags are toggled outside Hibernate, the query result set changes even though old entities were immutable.

A `READ_ONLY` entity region protects the assumption that **each cached row does not mutate**, not that **membership of a query result set never changes**.

If query caching is enabled, ensure proper invalidation when inserts/deletes can affect result sets. If the table has external writers, design freshness explicitly.

## 31. Collection caching: what if members change?

Parent entity with a collection:

```java
@Entity
public class Catalog {

    @Id
    private Long id;

    @OneToMany(mappedBy = "catalog")
    @Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
    private List<Product> products = new ArrayList<>();
}
```

A collection cache can store membership/identifiers and metadata per mapping, not just each Product's state. Distinguish:

- `Product` entity cache region.
- `Catalog` entity cache region.
- `Catalog.products` collection cache region.

If direct SQL modifies `products.catalog_id`, the database association changed while cached collection membership can go stale. Evicting only the `Product` entity region may not be enough.

### Questions to ask before caching a collection

- Does the collection change frequently?
- How many elements does it have? Could it grow huge?
- Must ordering be preserved?
- Is there a many-to-many join table?
- Do all association changes pass through the ORM?
- Do bulk/native SQL/stored procedures alter membership?
- Do the strategy and cache provider properly support collection access semantics?

In many cases, optimizing the query/fetch plan is better than caching a massive collection.

## 32. Consistency across multiple application nodes

Consider two application instances:

```text
                 +-------------------+
 Node A -------->| L2 cache node A   |
                 +-------------------+
                        |
                        | cluster communication
                        |
                 +-------------------+
 Node B -------->| L2 cache node B   |
                 +-------------------+
                        |
                     Database
```

If Node A updates `Product#101`, Node B may need invalidation/replication. Providers can run in modes such as:

- **Local-only cache:** each node has isolated memory with no automatic coordination.
- **Distributed/partitioned cache:** keys live across a set of nodes with ownership/rebalancing.
- **Replicated cache:** multiple nodes keep copies.
- **Invalidation mode:** a write on one node invalidates entries on other nodes.

Mode names and guarantees depend on the provider. `READ_WRITE` in a local-only cache **cannot tell other nodes about updates** without an invalidation channel.

### Cluster lag is part of the SLA

If the business tolerates 1–5 seconds of staleness, some asynchronous invalidation topologies may work. If staleness right after commit is unacceptable, you need a provider mode, transaction integration, and tests proving that guarantee—or avoid caching that data.

Do not rely solely on TTL to solve cross-node invalidation if data is latency-sensitive.

## 33. Network partitions and cache failures

Even in well-configured clusters, situations arise:

- A node loses contact with the cache cluster.
- Network latency spikes.
- The cluster is rebalancing.
- A node restarts after a commit before receiving all messages.
- The provider times out or throws errors.
- The cache service is unavailable.

Systems differ in favoring availability vs. consistency during network partitions. Hibernate's concurrency strategy does not dictate this policy for every cache provider.

Therefore, you should:

1. Read failure behaviors from provider documentation.
2. Test failover and partitions where feasible.
3. Decide whether to fall back to DB reads or fail closed.
4. Identify data that must never be served when the cache is suspected stale.
5. Set up health checks, metrics, alerting, and circuit breakers appropriately.

For financial or authorization data, **it is better to reject an operation or read the authoritative source than to serve an unacceptable stale value**.

## 34. TTL, TTI, and capacity are not transaction protocols

TTL (time-to-live) defines how long an entry lives from a provider-defined point. TTI (time-to-idle) is based on time without access, if supported by the provider.

Conceptual region policy example:

```text
reference.countries:
    maxEntries: 1000
    timeToLive: 24 hours

catalog.products:
    maxEntries: 100000
    timeToLive: 5 minutes
```

This is a **conceptual** configuration example, not valid YAML for every provider.

TTL bounds staleness caused by external writes in some cases and helps manage capacity. However:

- A 5-minute TTL does not guarantee every reader sees updates within 5 minutes if query caches or L1 retain older state.
- Very short TTLs can collapse cache hit ratios.
- Entries can be evicted earlier than TTL due to memory pressure.
- TTI can keep hot stale keys alive indefinitely without invalidation.
- Timestamp/query metadata regions may need different policies than entity regions.

Hence, design **invalidation correctness** first, then tune TTL for performance.

## 35. Cache stampede and hot keys

When a popular key expires, thousands of requests can query the database simultaneously to reload it. This is a **cache stampede** or thundering herd.

For instance, `Product#101` is viewed 20,000 times/minute. Simultaneous TTL expiration across nodes can trigger a traffic spike.

Options:

- Request coalescing/single-flight in the provider if supported.
- Adding expiry jitter in configurable caches to avoid synchronized expiration.
- Workload-aware warm-up.
- Proper capacity sizing.
- Keeping fetch/query paths efficient even on a cache miss.
- Limiting caching on keys whose invalidation cost exceeds benefits.

Not every cache backend supports locking a key while loading. `READ_WRITE` does not automatically prevent stampedes across all application queries.

## 36. Multi-tenancy and cache key isolation

A multi-tenant system may have `Product#101` in tenant A and `Product#101` in tenant B. If cache keys used only the numeric ID, the two tenants' data could collide.

Hibernate supports multi-tenancy via appropriate mechanisms and cache key management, yet real configurations must be verified. Do not build auxiliary external caches keyed solely by `productId` if data depends on tenant.

Conceptually proper key:

```text
(tenantId, entityType, entityId)
```

Besides tenant, data sometimes depends on role, locale, currency, or authorization scope. Do not put user-specific data in shared entity/query caches unless cache keys and authorization boundaries fully reflect that scope.

### Cache is a security boundary

Improper cache isolation can leak information across tenants. This is a correctness/security issue, not just performance. Tests must cover two tenants sharing identical entity IDs over the same cache cluster.

## 37. Cache serialization and rolling deployments

If a cluster has Node A running an old app version and Node B running a new app version, cached values may carry an old schema/serialization format.

Risks:

- Entity mappings add or remove fields.
- Enum types or converters change.
- Cache key formats change.
- Java serialization formats change.
- Hibernate/provider major versions change.
- Two incompatible data shapes share the same region name.

Mitigations:

- Version cache regions or cache namespaces when needed.
- Plan eviction/warm-up during deployment.
- Never assume cached representations are portable across Hibernate versions.
- Test rolling deployments if zero-downtime is required.
- Avoid storing managed entity objects directly in custom caches.

An L2 cache hit with the wrong schema can be worse than a cache miss. When incompatibility is suspected, evicting the affected region is safer than continuing to reuse old data.

## 38. Auditing and sensitive data

Caches may keep copies of sensitive data in RAM, on disk, or over the network. Before enabling L2 on an entity, assess:

- Does it contain sensitive personal data?
- Are there retention/erasure deletion requirements?
- Does the cache backend spill data to disk?
- Is there appropriate encryption at rest/in transit and access control?
- Do logs/metrics expose keys or values?
- When a record is deleted, are all related cache regions evicted?
- Do query caches or other application caches still hold copies of results?

`READ_ONLY`/`READ_WRITE` are concurrency strategies, **not security classifications**. Choose cache providers and deployment topologies to comply with your system's data policies.

## 39. Observing cache behavior with Hibernate statistics

Enable statistics in test environments:

```properties
hibernate.generate_statistics=true
```

Or with Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Reading counters from `SessionFactory`:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long hits = stats.getSecondLevelCacheHitCount();
long misses = stats.getSecondLevelCacheMissCount();
long puts = stats.getSecondLevelCachePutCount();

System.out.printf(
    "L2 hits=%d, misses=%d, puts=%d%n",
    hits, misses, puts
);
```

Imports:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
```

API names and region-level statistics collection may change across Hibernate major versions. Counters are important signals, yet insufficient on their own:

- High hit rates do not prove data freshness.
- High miss rates may indicate an oversized working set, overly short TTL, or lack of reuse.
- Measure DB queries, cache lookup latency, heap/network traffic, evictions, and transaction throughput.
- Statistics add overhead and should not be enabled wholesale in production without evaluation.

## 40. Testing `READ_ONLY` with two EntityManagers

An illustrative integration test:

```java
@Test
void immutableCountryCanBeReusedAcrossSessions() {
    // Fixture must contain Country("VN", "Vietnam").
    EntityManager first = emf.createEntityManager();
    try {
        Country country = first.find(Country.class, "VN");
        assertNotNull(country);
    } finally {
        first.close();
    }

    EntityManager second = emf.createEntityManager();
    try {
        Country again = second.find(Country.class, "VN");
        assertEquals("Vietnam", again.getName());
    } finally {
        second.close();
    }

    // Observe L2 cache hits and SQL count via instrumentation.
}
```

Do not just assert getters, because the query could still be hitting the database. To prove caching works, ensure:

- The L2 region is genuinely enabled.
- Sessions/EntityManagers are independent.
- Statistics or SQL capture is active.
- Provider configuration loaded properly.
- The test has no accidental L1 reuse.

To test `READ_ONLY` mutation behavior, run a dedicated test with real transactions, mappings, and provider; do not assume one exact exception class across all versions.

## 41. Testing `READ_WRITE` update/commit and rollback

Test design:

1. Open Session A, read `Product#101` to populate L2.
2. Close A.
3. Open Session B in a transaction, update price, and commit.
4. Open Session C, read `Product#101` again.
5. Compare the read price against the committed DB state and inspect cache stats.
6. Repeat with B rolling back after flush; ensure C does not see the uncommitted price.

Skeleton example:

```java
// 1. Cache warm-up in a separate transaction.
readProduct(101L);

// 2. Update through Hibernate lifecycle and commit.
transactionTemplate.executeWithoutResult(status -> {
    Product p = entityManager.find(Product.class, 101L);
    p.reprice(new BigDecimal("120000.00"));
});

// 3. Use a new persistence context to avoid stale L1.
BigDecimal current = readProductPriceInNewTransaction(101L);

assertEquals(0, new BigDecimal("120000.00").compareTo(current));
```

Helper methods here are test-infrastructure placeholders. Never reuse the same `EntityManager` across all steps and claim you tested L2 concurrency.

### Rollback test

In transaction B: update `Product`, flush, mark rollback-only. After the transaction, Session C reads `Product` in a fresh context. State from the rolled-back transaction must never appear as committed.

### Concurrent writers test

Use `@Version` and two transactions to create a conflict. Optimistic locking outcomes must follow DB/ORM semantics; verify the cache after conflict does not hold values written by the failed transaction.

## 42. Testing the real cache provider and topology

A test running an in-memory provider in one JVM cannot prove cluster consistency for a distributed Infinispan or clustered Ehcache deployment.

Tests should mirror the real environment:

- Same major versions of Hibernate, cache provider, and JDBC driver.
- Same region/access strategy.
- Same JTA/transaction manager if using `TRANSACTIONAL`.
- Two or more application nodes when verifying multi-node behavior.
- Concurrent update/commit/rollback execution.
- Node restarts and cache invalidation propagation.
- External SQL writers.
- Bulk HQL/JPQL and native SQL updates.
- Cache eviction by ID and region.
- Rolling deployments if sharing cached values across versions.

No single integration test proves every failure mode, yet primary write paths must have observable evidence rather than hope grounded in a strategy name.

## 43. Anti-pattern: using `READ_WRITE` to "fix" write-path design

Suppose an application has three write sources for `Product`:

```text
Admin UI --Hibernate--> products table
ERP ------JDBC--------> products table
Batch ----stored proc--> products table
```

Then a developer adds:

```java
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
```

This does not automatically sync data from the ERP and stored procedure with the L2 cache. Unless those two paths emit invalidations, the cache can retain stale entries.

Right approach:

1. Map all write paths.
2. Establish authoritative sources and transaction boundaries.
3. Choose ORM caching if all writes are cache-aware or follow an invalidation protocol.
4. If external writers cannot be controlled, use a business-approved TTL/stale policy or omit L2 for that entity.
5. Test end-to-end using the real writing systems.

**A concurrency strategy is not an automatic change-sync service across all actors.**

## 44. Anti-pattern: using `NONSTRICT_READ_WRITE` for authorization

Suppose `User#99`'s permissions are revoked in the database, yet a node still holds cached authorization state. If the application uses that cached value to grant new access after revocation, a stale read becomes a security vulnerability.

For sensitive authorization data, you need a mechanism enforcing revocation within SLA, such as:

- Reading the authoritative source at critical decision points.
- Versioned permissions or short-lived signed tokens with proper revocation checks.
- Confirmed invalidation events with a failure policy.
- Not using L2 for access rights needing stronger guarantees than the provider supplies.

Never trade away access-control correctness for a "high cache hit ratio".

## 45. Anti-pattern: unbounded cache

A region holds millions of `Product` entries with many fields while heap/cache node RAM is limited. Without proper capacity/eviction limits, the cache can:

- Increase memory pressure or trigger OOMs.
- Generate heavy network traffic during replication.
- Raise GC latency.
- Lower hit ratios due to thrashing.
- Prolong startup/warm-up.
- Slow down failover/rebalancing.

Size region capacity based on working set, entry size, replication factor, and query reuse—not total database row count.

For small `READ_ONLY` reference tables, capacity is easy to manage. For large `READ_WRITE` product datasets, invalidation/replication costs can outweigh benefits.

## 46. Options when very strong guarantees are required

If correctness requires "every decision must rely on the latest committed state and never use a stale value even briefly", L2 cache is usually not the right starting point unless the provider/topology offers proven guarantees.

Approaches:

- Do not cache that entity/field in L2.
- Read the database inside a transaction with appropriate isolation/locking.
- Use optimistic `@Version` or pessimistic locks where needed.
- Design clear command/aggregate boundaries.
- Use a transactional cache **only when** the provider fully supports the required contract.
- Use immutable snapshots/versioned data if the domain permits.

L2 cache is a read optimization tool. It must never become a competing "second truth" alongside the database without a well-defined consistency protocol.

## 47. Checklist for choosing a concurrency strategy

Before annotating an entity with `@Cache`, answer:

1. Is the entity genuinely re-read frequently across Sessions?
2. How many rows are in the working set, and how big is a cache entry?
3. Is the data immutable or mutable?
4. Do all write paths go through Hibernate?
5. Are there bulk JPQL, native SQL, JDBC, stored procedures, ETL, or admin scripts?
6. How long can stale reads be tolerated?
7. Are `@Version` and a transaction concurrency policy present?
8. Do transactions roll back and retry frequently?
9. Does the cache provider support the chosen strategy per version documentation?
10. Is the region local or clustered; what cluster mode is used?
11. Is cross-node invalidation synchronous or asynchronous?
12. How does the provider react to node failures/network partitions?
13. Are capacity, TTL, eviction, and serialization configs clear?
14. Does the entity have dependent collection caches or query caches?
15. Are multi-tenant keys and authorization boundaries safe?
16. Is there an eviction plan for migrations/rolling deployments?
17. Are there metrics measuring hits/misses/puts/evictions and DB query load?
18. Are commit, rollback, concurrent writers, and external writes tested?
19. If the cache is unavailable, does the app have a clear fallback/fail policy?
20. Which portions of data should stay uncached to prioritize correctness?

## 48. Pragmatic decision matrix

```mermaid
flowchart TD
    A["Does entity clearly benefit from L2 cache?"] --> B{"High cross-session reuse?"}
    B -->|No| C["Do not enable L2 for entity"]
    B -->|Yes| D{"Is data truly immutable?"}
    D -->|Yes| E["READ_ONLY + eviction process on data change"]
    D -->|No| F{"Can brief stale reads be tolerated?"}
    F -->|Yes| G["Consider NONSTRICT_READ_WRITE"]
    F -->|No| H{"Does provider properly support READ_WRITE?"}
    H -->|Yes| I["READ_WRITE + versioning + concurrency tests"]
    H -->|No| J{"Is a supported transaction-aware cache available?"}
    J -->|Yes| K["Consider TRANSACTIONAL per JTA/provider contract"]
    J -->|No| L["Skip L2 cache or change read model"]
    E --> M["Check external writers, cluster, and TTL"]
    G --> M
    I --> M
    K --> M
    M --> N["Benchmark and test failure paths"]
```

This diagram is a thinking tool, not a rigid "upgrade" ladder. `TRANSACTIONAL` is not an automatic fallback whenever `READ_WRITE` is unavailable; it demands specialized infrastructure. When consistency cannot be met, the safer choice is usually **not to cache that entity**.

## 49. Summary: choose strategy by data and real guarantees

In Hibernate, the L2 cache strategy affects both performance and how the cache participates in entity lifecycles:

- **`READ_ONLY`:** best for truly immutable data. Easy to manage and efficient for reference data, though external writers still require eviction.
- **`NONSTRICT_READ_WRITE`:** for rarely modified data where the business accepts a stale window. Do not use for sensitive correctness decisions.
- **`READ_WRITE`:** coordinates mutable entity updates with the cache using a stricter protocol. It does not automatically guarantee serializability, linearizability, or perfect coherence across every cluster.
- **`TRANSACTIONAL`:** choose only when the cache provider, region factory, and transaction manager support the needed semantics; do not mistake this enum for a default XA/ACID guarantee.

Guiding principles throughout:

1. **L1, L2, and query cache are three separate mechanisms.** `clear()` is not L2 eviction.
2. **`@Immutable` differs from `@Cache(READ_ONLY)`.** One describes entity state, the other cache concurrency.
3. **`@Version` helps mutable entities but does not invalidate external writes.**
4. **Hibernate sees some ORM mutation paths, not all external SQL.** Bulk/native/stored procedures need explicit cache synchronization strategies.
5. **TTL only bounds retention per provider, replacing neither transaction protocols nor event invalidation.**
6. **Cluster topology and failure behavior can dictate correctness.** A strategy working on one node is not automatically safe on many nodes.
7. **Query/collection regions carry their own invariants** and must not be inferred solely from the entity cache strategy.
8. **Cache provider support is a prerequisite.** You need version-accurate documentation, real config, and commit/rollback/concurrency tests.
9. **Never cache data sensitive to stale reads just to raise hit ratios.** Sometimes hitting the database with a SELECT is the right call.
10. **Measure hits/misses/puts, SQL load, and tail latency together**, because a useful cache must be both fast and correct.

Caching problems do not begin with "Should I pick `READ_ONLY` or `READ_WRITE`?". They begin with determining **whether the data changes, who is allowed to change it, how much staleness the application can tolerate, and what the provider actually guarantees**. Once you answer those four questions, picking a strategy becomes a grounded architectural decision—not an annotation placed on instinct.
