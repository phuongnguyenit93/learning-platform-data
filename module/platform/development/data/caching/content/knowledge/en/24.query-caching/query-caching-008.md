# ORM Second-Level Cache and Multi-Session Coordination

## 1. Reading One Entity Across Sessions: Which Cache Is Actually Shared?

In the **Query Caching** chapter of **DATA_CACHING**, the goal is to reduce latency and origin load while preserving **correctness, freshness, and capacity**. When using JPA/Hibernate, distinguish two very different storage scopes:

- **First-level cache (L1)** resides in the `persistence context` of **a single `EntityManager` / Hibernate `Session`**.
- **Second-level cache (L2)** is an **optional** cache tied to the `EntityManagerFactory` / Hibernate `SessionFactory` that can serve **multiple sessions** depending on the provider and topology.

A realistic scenario:

~~~text
Request A / Transaction A
    EntityManager A
       -> find(Product, 42): initial DB SELECT
       -> find(Product, 42): retrieves managed entity from L1

Request B / Transaction B
    EntityManager B
       -> find(Product, 42):
          With L1 only: typically SELECTs DB again
          With L2 enabled and valid entry: may hydrate snapshot from L2

Request C / Different JVM
    EntityManager C
       -> whether L2 HITs depends on L2 provider:
          per-JVM local cache vs. distributed cache with coherence
~~~

**The second-level cache does not share the same managed Java object across sessions.** Each persistence context maintains its own identity map, change tracking, dirty checking, and transaction boundaries. L2 reuses **cached entity/association state**, never another session's uncommitted state.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish L1, L2, query caches, and application caches (`@Cacheable`/Redis/Caffeine).
2. Understand when `EntityManager.find`, JPQL, or collection accesses pass through caches.
3. Configure and bound L2 regions for suitable entities in Spring Boot + Hibernate.
4. Select cache concurrency strategies based on immutability, update frequency, and freshness requirements.
5. Explain how multiple sessions/JVMs concurrently read, update, and invalidate an entity.
6. Detect when native SQL, batch updates, external systems, and replica lag leave caches stale.
7. Measure L2 effectiveness using Hibernate statistics, SQL counts, DB QPS, JVM RAM, and p95/p99.
8. Design multi-session, multi-transaction, multi-JVM, and controlled race tests.

## 2. What Is the First-Level Cache? A Per-Context Identity Map

### 2.1. Enabled by default, yet never spans independent sessions

`EntityManager` tracks `managed` entities inside its persistence context. Hibernate generally maintains an identity map keyed by entity type and relevant identifier.

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    Product first = em.find(Product.class, 42L);
    Product second = em.find(Product.class, 42L);

    assert first == second; // Same managed instance within one context.
} finally {
    em.close();
}
~~~

Once loaded in L1, a subsequent `find` inside **that exact persistence context** usually skips extra SQL for the same identity. `assert first == second` demonstrates single-context identity, not L2 activity.

Note: context memory, dirty checking, flush modes, lock modes, and APIs like `refresh` can alter DB access behavior; never assume JPQL skips SQL just because an entity sits in L1.

### 2.2. Two `EntityManager`s do not share L1

~~~java
EntityManager a = entityManagerFactory.createEntityManager();
EntityManager b = entityManagerFactory.createEntityManager();

try {
    Product pa = a.find(Product.class, 42L);
    Product pb = b.find(Product.class, 42L);

    // Never assume pa == pb.
    // They may start with identical data yet remain distinct Java instances.
} finally {
    a.close();
    b.close();
}
~~~

Even on an L2 HIT, Hibernate still instantiates/populates a managed entity inside each session's persistence context. **L2 does not share mutable entities across transactions.**

### 2.3. L1 can stay stale after another transaction commits

~~~text
T0: Session A finds Product42 rev10 -> L1 A holds rev10
T1: Session B UPDATEs Product42 -> COMMITs rev11
T2: Session A finds Product42 again -> may return L1 rev10
~~~

An L2 invalidation **does not refresh entities already managed inside L1 A**. If Session A requires the newest version per contract, consider:

- `entityManager.refresh(entity)` under valid transaction/locking semantics.
- Controlled `entityManager.clear()` or `detach`, followed by reload.
- Ending the transaction/request and opening a fresh persistence context.
- Optimistic locking / `@Version` on writes to catch conflicts.
- Appropriate isolation/origin reads when a consistent snapshot is mandatory.

Never call `clear()` mid-transaction with unflushed changes, as it drops pending edits and disrupts business workflows.

### 2.4. L1 vs. Spring Cache `@Cacheable`

`@Transactional` methods use JPA L1; `@Cacheable` methods can skip the entire method body on cache HITs. Combined carelessly, a Spring result cache can serve a stale DTO even when `EntityManager`/Hibernate caches already know a newer revision.

| Characteristic | JPA/Hibernate L1 | Spring `@Cacheable` |
| --- | --- | --- |
| Unit | Managed entity in persistence context | Method return value by `CacheManager`/key |
| Enabled by default | Built into persistence context | Must be explicitly enabled/configured |
| Scope | One `EntityManager` / `Session` | Local or remote depending on provider |
| Identity | Identity map, dirty checking | Does not manage entity state |
| End of life | `close`/`clear`/`detach` | TTL/eviction/invalidation per provider |
| External DB changes | L1 can go stale | Method results can also go stale |

## 3. What Is the Second-Level Cache? Shared State Across Sessions

### 3.1. `SessionFactory` scope, provider-dependent

In Hibernate, L2 is an optional cache for entity state, collection state, and related cache regions. Regions are managed at the `SessionFactory` level, while backing storage may reside:

- In a local in-process cache provider shared across sessions **in the same JVM/`SessionFactory`**.
- In a distributed/clustered cache provider supporting multiple JVMs when topology and invalidation/coherence are configured.
- In a remote backend via compatible Hibernate integrations—**Spring's `RedisCacheManager` is not a Hibernate L2 provider by default**.

~~~mermaid
flowchart TD
    A["Session A / EntityManager A"] --> L1A["Session A L1"]
    B["Session B / EntityManager B"] --> L1B["Session B L1"]
    L1A --> L2["Hibernate L2 regions via SessionFactory"]
    L1B --> L2
    L2 --> DB[("Database / authoritative source")]
    C["Other JVM"] --> L2C["Other JVM L2"]
    L2C <-. "Only if provider supports sharing / invalidation" .-> L2
~~~

**L2 is not a singleton Java `Map<Long, Product>` holding shared managed entities.** Hibernate stores serialized/disassembled state that providers use to rehydrate entities per context. Exact internal formats depend on provider, Hibernate version, and mappings.

### 3.2. Path of a `find` lookup

Simplified flow of `find(Product, 42)`:

~~~text
Session:
    1. If Product42 is already managed in L1 -> return from L1.
    2. Otherwise, if Product is L2-cacheable and fetch mode permits:
        -> look up entity region entry in L2.
        -> HIT: hydrate/attach into current persistence context.
    3. On L2 MISS/bypass:
        -> read DB via SQL/origin.
        -> place entity state in L1, and populate L2 if permitted.
    4. Return managed entity belonging to current Session.
~~~

This is a learning model. Real execution involves load plans, lazy proxies, associations, locks, transaction hints, and provider specifics; never treat this diagram as rigid ordering for all JPQL/SQL statements.

### 3.3. Only opted-in entities use the L2 entity region

Entities do not all enter L2 merely by setting `hibernate.cache.use_second_level_cache=true`. Review mappings, providers, and JPA's `SharedCacheMode`. Stable, rarely updated reference entities are strong candidates:

~~~java
@Entity
@Table(name = "countries")
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_ONLY,
    region = "reference.country"
)
public class Country {

    @Id
    private String code;

    @Column(nullable = false)
    private String displayName;

    // Constructors, getters... omitted.
}
~~~

Use **`jakarta.persistence.Cacheable`** in this example, **not** Spring Cache's `@Cacheable`. The two annotations share a name yet live in completely different packages and scopes.

An entity can sit in JPA L1 without **ever entering Hibernate L2** if no provider/region is configured or the mapping does not opt in.

### 3.4. What L2 does not do automatically

- Does not demote the database: DB stays the source of truth.
- Does not route every SQL query through L2 to skip SQL.
- Does not share L1/dirty checking/change tracking across Sessions.
- Does not guarantee cluster-wide coherence if the provider is local.
- Does not magically sync updates from JDBC, native SQL, ETL, or external services.
- Does not upgrade transaction isolation/linearizability beyond DB guarantees.
- Does not preserve entries for their full TTL if capacity eviction strikes.

## 4. Entity Cache vs. Collection Cache vs. Natural-ID Cache vs. Query Cache

L2 is an umbrella concept; pick the right **region type** rather than assuming "turning on L2 caches all queries."

| Region / mechanism | Logical content stored | Used for | Caveats |
| --- | --- | --- | --- |
| Entity cache | Entity state by ID | `find` or entity hydration | Does not automatically cache arbitrary search results |
| Collection cache | Association keys/state for marked collections | Loading owner collections | Relationship edits require proper invalidation |
| Natural-ID cache | Maps natural key to entity ID | Looking up entities by business key | Mutating natural IDs must update mapping |
| Query results cache | Query output per query + params (often IDs/scalars) | Repeating identical JPQL/HQL shapes | Must configure separately; depends on update timestamps |
| Persistence context L1 | Managed instances & snapshots per Session | Transaction identity & dirty checking | Never shared across Sessions |
| Spring result cache | Service-method DTO/output | API/service caching | Keys, TTL, invalidation designed by the app |

### 4.1. Entity regions do not cache `SELECT` queries automatically

~~~java
Product p = entityManager.find(Product.class, 42L);
~~~

uses the entity lookup path and can hit entity L2.

By contrast:

~~~java
List<Product> list = entityManager.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();
~~~

is not automatically served as a **complete filtered result** by the entity region, because the ORM must determine **which product IDs match the predicate**. Without query caching enabled for that query, SQL still runs even when entity state in L2 is reused in other steps.

### 4.2. Query caches do not hold all entity state automatically

Hibernate's query results cache typically stores enough to identify query results (IDs/tuples/scalars depending on query/version) rather than **replacing the entity cache**. When a query cache HIT returns entity IDs, the ORM may still resolve entity state from L2 or the DB.

Enabling query caching without proper entity caching can cause:

~~~text
Query cache HIT -> returns 100 IDs
Entity cache MISS on many IDs
    -> ORM hits DB to hydrate entities
    -> fails to save expected SQL
~~~

Never claim query caching caches all entities/results automatically: each query usually requires **explicit opt-in** and provider support.

### 4.3. Collection caches do not cache whole object graphs

A cached collection reveals `Order`'s list of `OrderItem` IDs, yet reading properties of each item still loads item state if absent from the entity region. Design collection caches carefully to avoid broad invalidation on frequently changing relationships.

### 4.4. Natural IDs do not replace entity versions

`Country.code` or `User.username` are natural/business keys. Natural-ID caching maps natural IDs to primary keys without guaranteeing immutable business data. If mutable, the ORM/provider must update mappings; external writers can break expectations.

Specifically, **natural-id caches must never store authorization claims merely because usernames match**; read paths must still authorize callers.

## 5. Integrating Hibernate L2 in Spring Boot: Selective Configuration

### 5.1. Pick a provider before flipping the switch

`hibernate.cache.use_second_level_cache` is a Hibernate toggle, **not a storage backend**. Working L2 requires a `RegionFactory` and a cache provider compatible with your Hibernate version.

Viable paths include:

- **JCache/JSR-107 providers** such as a Hibernate-compatible Ehcache integration.
- **Infinispan/Hazelcast or dedicated providers** when clustered/distributed semantics and integrations are needed.
- Local in-process providers when sharing only across Sessions within **one JVM**.
- Remote-backed providers supported by your Hibernate version with matching region semantics—never drop in `StringRedisTemplate` arbitrarily.

**Never confuse Spring Cache's `RedisCacheManager` with Hibernate's `RegionFactory`.** They have distinct APIs, cache keys, concurrency/versioning, and invalidation. Having Spring Data Redis does not place Hibernate L2 entities in Redis automatically.

### 5.2. Illustrative dependencies

With Spring Boot managing a compatible Hibernate version (e.g., Hibernate 6.x on Boot 3.x), a Gradle snippet:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.hibernate.orm:hibernate-jcache'
    implementation 'org.ehcache:ehcache'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Providers may require extra artifacts/classifiers and matching `javax.cache` JCache APIs depending on Hibernate/Ehcache/Jakarta stacks. **Never treat these three lines as guaranteed across all Boot versions**, and never mix Boot-managed Hibernate versions with mismatched providers. Verify BOMs, JCache implementations, Jakarta namespaces, JDK, and runtime region configs before production.

### 5.3. Hibernate configuration (reference example)

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        cache:
          use_second_level_cache: true
          use_query_cache: false
          region:
            factory_class: jcache
        generate_statistics: true
~~~

- `use_second_level_cache=true` enables L2 for opted-in mappings.
- `region.factory_class=jcache` shows Hibernate's JCache `RegionFactory` alias on supporting versions; if unrecognized, supply the exact FQCN for your version.
- `use_query_cache=false` keeps **query results caching disabled** while focusing on entity state caching. Query caching is a separate decision.
- `generate_statistics=true` aids measurement; monitor overhead/logging in production and scope metrics accurately.

Properties vary across versions; inspect startup logs and bean wiring to verify `RegionFactory` actually initialized. **Successful app startup is not proof of L2 HITs.**

### 5.4. Mark only appropriate entities

~~~java
import jakarta.persistence.Cacheable;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Table(name = "products")
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "catalog.product"
)
public class Product {

    @Id
    private Long id;

    private String name;

    @Version
    private long version;

    protected Product() {}

    // Business constructors, getters, methods... omitted.
}
~~~

`@Cacheable` here is the **JPA entity annotation**. Hibernate's `@Cache` selects the concurrency strategy and region. `@Version` enforces DB optimistic locking; it does not create distributed locks or refresh L1 in other sessions automatically.

Rarely updated **Country** records suit `READ_ONLY`. Read-and-updated **Product** records can use `READ_WRITE` if the provider supports it properly and freshness contracts allow. High-churn entities, log tables, or massive personalized variants rarely fit L2.

### 5.5. `SharedCacheMode` and default annotations

JPA supports `SharedCacheMode` values (`ENABLE_SELECTIVE`/`DISABLE_SELECTIVE`/`ALL`/`NONE`/`UNSPECIFIED`) governing entity cacheability. Verify exact settings and how Hibernate interprets them with your provider/mappings.

A controllable approach is **explicit opt-in for reviewed entities**, rather than enabling L2 globally via `ALL`. Cache only tables with proven hit potential, reasonable sizes, moderate write rates, and compatible consistency contracts.

### 5.6. Cache regions need individual limits

`catalog.product`, `reference.country`, and `order.items` behave differently:

| Region | Characteristics | Policy to consider |
| --- | --- | --- |
| `reference.country` | Small, rarely changes | Read-only, sized to dataset |
| `catalog.product` | Read-heavy, occasional updates | Read-write, tested versioning |
| `orders.items` | Relationships change frequently | Careful with collection caching |
| `user.profile` | Sensitive or user-specific | Avoid global L2 without strict isolation |
| `audit.event` | Write-heavy, read-rarely | Typically skip L2 |

TTL/TTI and capacity are managed by **provider/region configuration**—no universal Hibernate annotation guarantees N-second lifetimes. Check region modes, capacity eviction, serialization, and cluster topology.

## 6. Multiple Sessions Reading One Entity: What Is Shared?

### 6.1. Read sequence through L2

Suppose `Product` uses `READ_WRITE` with a working provider:

~~~mermaid
sequenceDiagram
    participant A as Session A
    participant L2 as Hibernate L2
    participant DB as Database
    participant B as Session B
    A->>A: L1 lookup Product 42
    Note over A: L1 MISS
    A->>L2: L2 GET Product 42
    L2-->>A: MISS
    A->>DB: SELECT Product 42
    DB-->>A: rev10
    A->>L2: Cache entry rev10 (if permitted)
    A-->>A: L1 A holds managed instance A
    B->>B: L1 lookup Product 42
    Note over B: L1 MISS
    B->>L2: L2 GET Product 42
    L2-->>B: HIT rev10
    B-->>B: L1 B holds managed instance B
~~~

L2 cuts **DB reads for cached entity state**, especially when consecutive Sessions call `find` by ID. Yet nothing guarantees every hydration uses a single Redis/SQL call; associations, proxies, and filters can emit extra reads.

### 6.2. Session A and Session B hold different identities

~~~java
// Pseudocode: two independent EntityManagers with L2 configured.
Product a = emA.find(Product.class, 42L);
Product b = emB.find(Product.class, 42L);

assert a != b;
assert a.getId().equals(b.getId());
~~~

Never pass `a` (managed by A) into Session B expecting shared dirty checking. Moving entities across contexts requires understanding `detach`/`merge`/optimistic locking and proxy/lazy-collection lifecycles.

### 6.3. Writer commits do not refresh a reader's L1

~~~mermaid
sequenceDiagram
    participant A as Session A
    participant L2 as L2 region
    participant B as Session B
    participant DB as Database
    A->>L2: GET Product42
    L2-->>A: HIT rev10
    Note over A: Managed rev10 sits in L1 A
    B->>DB: UPDATE Product42 rev11
    B->>DB: COMMIT
    B->>L2: L2 invalidation/update per strategy
    A->>A: find(Product42) again
    Note over A: L1 A may still hold rev10
~~~

L2 consistency post-commit **does not mutate already-loaded instances in L1**. Understand transaction isolation and persistence-context scope before claiming "Hibernate L2 guarantees every Session sees new versions."

### 6.4. When fresh versions are required

In ordinary reads, a transaction-consistent snapshot is fine until transaction end. When business rules must observe a writer's commit:

- Open a new transaction/persistence context as appropriate.
- `refresh` the entity per isolation and locking semantics.
- Compare revisions or business timestamps against an authoritative source.
- On concurrent updates, use `@Version` to catch lost updates.
- Pick DB locking/isolation explicitly rather than expecting caches to upgrade isolation.

Never use `entityManager.clear()` as a blanket optimization: it detaches all entities in context and risks dropping unflushed changes.

## 7. Choosing a Concurrency Strategy for Hibernate L2

Hibernate supports concurrency strategies depending on provider and cache type. They define how the ORM interacts with L2 under concurrent reads/writes, **not database transaction isolation contracts**.

| Strategy | Best suited for | High-level meaning | Risks |
| --- | --- | --- | --- |
| `READ_ONLY` | Immutable / reference entities | Cache does not support mutable updates | Attempting updates fails or breaks assumptions |
| `NONSTRICT_READ_WRITE` | Rarely updated data tolerating stale windows | Cache does not enforce strict sync during updates | Transient stale reads |
| `READ_WRITE` | Mutable entities needing tighter coordination | Provider-backed cache-aware updates/invalidation and soft locks | No linearizability; ignores external writes |
| `TRANSACTIONAL` | Setups with transactional cache providers | Joins provider transaction semantics | Not supported/safe across all providers/topologies |

### 7.1. `READ_ONLY`: never use for frequently changing records

A `Country` mapping:

~~~java
@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_ONLY)
public class Country {
    @Id private String code;
    private String name;
}
~~~

works when country records are managed as nearly immutable reference data with controlled updates. **Never mark `Product`/`Inventory` as `READ_ONLY` simply because reads outnumber writes.** If writers update it, read-only contracts break.

### 7.2. `NONSTRICT_READ_WRITE`: controlled staleness permitted

Entries are invalidated around updates without strict synchronization for concurrent readers. Choose only when:

- Data changes rarely and brief staleness is business-approved.
- TTL/invalidation and authoritative fallbacks catch prolonged staleness.
- Stale-read SLOs are measured alongside hit rates.

Never use it for recently revoked permissions, checkout prices, or transactional inventory.

### 7.3. `READ_WRITE`: verify provider and transaction boundaries

Under `READ_WRITE`, Hibernate/providers use mechanisms such as **soft locks** and entry versioning to prevent serving bad data across update races. Still, this:

- Does not turn DB and cache backend into one distributed ACID transaction.
- Does not update L1 inside Sessions that loaded the entity earlier.
- Does not detect changes made by applications outside Hibernate.
- Does not replace `@Version`, locks, isolation, or authoritative reads.
- Does not guarantee multi-JVM validity if local L2 lacks cluster invalidation.

Test concurrent updates, rollbacks, failures/retries, multi-node setups, and slow/disconnected cache providers.

### 7.4. Never enable `TRANSACTIONAL` merely because the name sounds safe

`TRANSACTIONAL` requires a provider/integration genuinely supporting transaction-aware cache semantics. Never assume `JCache`, local Caffeine, or Spring Redis Cache implements it fully.

Unsupported providers fail configuration or behave unexpectedly. Check compatibility matrices and run integration tests on your exact Hibernate/provider versions first.

### 7.5. DB optimistic locking vs. L2 strategy roles

~~~java
@Entity
@Cacheable
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    @Id private Long id;

    @Version
    private long version;

    private String name;
}
~~~

In the DB, `@Version` detects lost updates when two transactions edit the same revision. In the cache, the concurrency strategy governs how Hibernate reads/writes/invalidates cached entity state. **Entity `@Version` alone does not sync replicas/caches**, and L2 soft locks do not replace DB locks/transactions.

### 7.6. Select per entity, never blanket-enable

Before marking an entity cacheable, ask:

1. Do multiple sessions repeatedly read the same entity ID?
2. What are update volatility and write QPS?
3. What is the maximum tolerable staleness window?
4. How big are the entity and its collection graph?
5. Do **all** updates pass through Hibernate, or also JDBC/ETL/microservices?
6. Is the provider local or clustered, and is invalidation reliable?
7. How are authorization and tenant isolation enforced?
8. When the cache fails, can the DB survive the miss burst?

## 8. Dirty Checking, Commits, Bulk Updates, and Writes Bypassing L2

### 8.1. Updates via managed entities let Hibernate coordinate L2

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(long productId, String newName) {
        Product product = repository.findById(productId)
            .orElseThrow();

        product.rename(newName); // Assumes domain method on entity.
        // Hibernate dirty checking / flush / commit.
    }
}
~~~

When `Product` is loaded and mutated via the persistence context, Hibernate knows which entity changed and coordinates L2 per concurrency strategy. **Exact L2 put/evict/soft-lock timing** still depends on flush, transaction, provider, and mapping.

Never equate `repository.save` with "data committed." If a transaction rolls back post-flush, the DB never commits; L2 actions must avoid exposing uncommitted or wrong versions to readers.

### 8.2. JPQL bulk updates differ from per-entity dirty checking

~~~java
@Modifying
@Query("""
    update Product p
       set p.active = false
     where p.categoryId = :categoryId
""")
int deactivateCategory(long categoryId);
~~~

This is a **bulk update**. It skips loading managed entities and invoking setters/dirty checking; entities already in L1 keep old values. Hibernate has sync/invalidation mechanisms for some bulk HQL/JPQL statements and recognized query spaces, yet **never assume it refreshes all L1 managed entities, all query/collection caches, or external JVMs**.

After bulk updates, plan to:

- Handle the current persistence context (e.g., Spring Data JPA `clearAutomatically`/`flushAutomatically`, or controlled `flush` then `clear`).
- Identify affected entity/query/collection regions and verify version/provider invalidation.
- Note that ORM invalidation **does not clear Spring `@Cacheable`/Redis DTO caches**.
- Test transactions/rollbacks and read from fresh persistence contexts rather than inspecting already-loaded objects.

**Never call `clear` inside a transaction holding unflushed changes**; understand lifecycles to avoid silently dropping pending edits.

### 8.3. Native SQL, JDBC, migrations, and external services

~~~sql
UPDATE products
   SET name = 'New Name',
       version = version + 1
 WHERE id = 42;
~~~

Updates executed via JDBC/ETL/other services without notifying Hibernate leave L2 stale. For native SQL run through Hibernate, invalidation depends on declared synchronized query spaces, APIs, and Hibernate version—often invalidating broadly. **Never assume Hibernate native queries or external JDBC UPDATEs automatically refresh exact L2 regions.**

Write paths requiring special checks:

- Spring Data JPA `@Modifying(nativeQuery=true)`.
- `JdbcTemplate`, batch imports, stored procedures.
- Out-of-band migrations/seeds, `sqlcmd`/DB scripts.
- Other microservices writing the same tables, CDC/reconciliation.
- Mass updates/deletes skipping entity callbacks.
- Association-table edits affecting collection caches.

With multiple writers, either **unify writes/invalidation** or use outbox/CDC/region eviction/version checks aligned with the consistency contract.

### 8.4. Post-commit invalidation and the process-crash gap

~~~text
T0: DB Product42 rev10, L2 rev10
T1: writer UPDATEs Product42 rev11
T2: DB COMMIT succeeds
T3: JVM crashes before notifying other nodes to invalidate
T4: node B still holds L2 rev10
~~~

Distributed providers with proper coherence protocols reduce part of this risk; local multi-JVM caches or external event invalidations must specify **delivery guarantees**. Never treat "published to Redis Pub/Sub" as guaranteed delivery to all nodes; offline subscribers miss messages.

A durable pattern:

~~~text
DB transaction:
    UPDATE products SET version = 11
    INSERT outbox(ProductChanged, productId=42, version=11)
    COMMIT

Outbox relay/consumer:
    read committed event
    invalidate/version affected L2 regions and application caches
    retry with idempotency, checkpoints, lag metrics
~~~

Outbox reduces lost events yet **does not eliminate lag** between DB commit and cache invalidation. For strict read-after-write, read paths may need source revision validation or temporary L2 bypass.
This is the **transactional outbox** pattern: business data and events commit in the same DB transaction, then relays/consumers process with retries. It prevents lost events without making multi-tier caches instantaneously consistent.

### 8.5. Consistency is more than "evict one key"

Updating `Product.categoryId` can affect:

- Entity cache entry `Product#42`.
- Collection caches `Category#oldId.products` and `Category#newId.products`.
- Query caches filtering `categoryId=:oldId` or `:newId`.
- DTO caches `categoryProductIds:tenant:sort`.
- HTTP/CDN caches for list and detail endpoints.

Invalidating only `Product#42` can leave list responses showing ID 42 under its old category. **Map dependency graphs before deciding what to evict.**

## 9. How Do Query Cache and L2 Entity Cache Work Together?

### 9.1. A query cache HIT is not automatically a free full-entity fetch

~~~java
List<Product> products = entityManager
    .createQuery("""
        select p
        from Product p
        where p.categoryId = :categoryId
        order by p.id
    """, Product.class)
    .setParameter("categoryId", 7L)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
~~~

`org.hibernate.cacheable` is a Hibernate-specific query hint on supporting versions, not portable across all JPA providers like EclipseLink. Query caching requires `hibernate.cache.use_query_cache` and a configured provider.

Query cache keys consider **query plan/SQL shape, bind values, pagination, and relevant metadata** per implementation. When a query cache HIT returns IDs, Hibernate still needs entity states from L1, entity L2, or the DB.

~~~mermaid
flowchart TD
    Q[JPQL query with cacheable=true] --> QC{Query results cache}
    QC -- MISS --> SQL[SQL returns result rows/IDs]
    SQL --> QC2[Store query result if eligible]
    QC -- HIT --> IDS[List of IDs/tuples]
    QC2 --> IDS
    IDS --> E{Entities already in L1/L2?}
    E -- Yes --> OBJ[Construct/attach managed entities]
    E -- No --> LOAD[DB loads entity states]
    LOAD --> OBJ
~~~

This conceptual diagram varies by query shape, projections/scalars, provider/version, and fetch strategies. Never assume every query cache entry is literally `List<Long>`.

### 9.2. Update timestamps / query spaces drive invalidation

Hibernate tracks table/`query space` modification timestamps to decide whether cached query results remain valid. Storage, region names, and timestamp TTLs vary across Hibernate versions/providers.

**Never set ultra-short TTLs or aggressive eviction on the timestamps region without understanding the impact.** Losing timestamp metadata while query results remain alive causes constant misses or stale reuse bugs in untested setups. Modern Hibernate versions differ from older blog posts in region naming and timestamp mechanics; verify at runtime.

### 9.3. Query caches can be terrible for unbounded query variants

A list endpoint receiving:

~~~text
GET /products?category=7&sort=price&page=0&size=20
GET /products?category=7&sort=price&page=1&size=20
GET /products?category=7&sort=name&page=0&size=20
GET /products?category=8&sort=price&page=0&size=20
~~~

creates distinct entries per parameter/paging combination. Across hundreds of thousands of variants and frequent writes, query caches suffer **low hit rates + heavy invalidation + memory churn** even when entity-by-ID caching performs well.

Measure:

- Hit probability per **identical params/filters/sort/page**.
- Real query execution cost on MISS.
- ID/row counts, memory/codec overhead, and pagination skew.
- Write rates on tables tied to query spaces.
- Invalidation / update-timestamps overhead.
- Origin DB query time and API tail latency.

### 9.4. Query caches do not replace SQL indexes and query planning

If a query has a bad execution plan, caching only hides it on hits. When TTLs/evictions/deployments trigger MISSes, the DB still runs full scans/sorts. Optimize SQL indexes, projections, and pagination before enabling query caches. **Fast, accurate DB queries are the foundation; caching is supplementary.**

### 9.5. Selectively combining entity L2 and query caches

| Access pattern | Candidate | Reason |
| --- | --- | --- |
| Repeated `findById` across Sessions | Entity L2 | Stable IDs, strong entity HIT reuse |
| Low-churn reference table lists | Query results cache + entity L2 if appropriate | Few parameters, stable output |
| Searches with hundreds of filter combos | Leave query cache off by default | Extremely high cardinality |
| Per-second updating pageable feeds | Careful; TTL/bypass/other projections | Constant invalidation |
| Scalar aggregations | Query cache / DTO cache if measured | No entity hydration needed |
| Per-user/tenant dashboards | Strict scope or skip shared cache | Permissions and multi-dimensional variants |

Never flip `hibernate.cache.use_query_cache=true` and slap `cacheable` onto every query. Choose only queries with **real reuse**, stability, and manageable invalidation.

## 10. Multi-Tenancy, Authorization, and ORM Cache Keys

### 10.1. Is entity ID alone enough to distinguish tenants?

In multi-tenant apps, you might have:

~~~text
Tenant t17: Product id=42 -> "Keyboard"
Tenant t18: Product id=42 -> "Mouse"
~~~

If shared L2 keys omit tenant isolation, **severe data leakage** occurs. Hibernate multi-tenancy integrations incorporate tenant identifiers per configuration, yet custom `RegionFactory`/key factories or manual tenant keying must be verified.

Specifically, if tenant filtering happens only via repository predicates while ORM entity IDs are global in a shared cache, verify keys and authorization carefully. **Never rely on checks inside a method body when L2 or Spring result caches HIT.**

### 10.2. Separate tenant isolation from row-level authorization

An entity may belong to tenant t17 without every user in t17 having read rights. L2 may hold shared tenant/entity state, yet **controllers/services must enforce caller permissions** before returning fields.

Never place JWTs/emails directly into cache keys by default. Instead:

- Resolve trusted tenant IDs from the security context.
- Separate public/shared entity state from user-specific projections.
- Cache separate DTOs or skip shared caching when outputs depend on fast-changing entitlements.
- Ensure no path bypasses authorization when reading from L2.

### 10.3. Handle Hibernate filters and collection caches carefully

Collections/associations affected by tenant/soft-delete/custom filters can vary by access context. If collection caching cannot capture filter predicates or Hibernate forbids caching filtered associations, respect provider limits.

**Never key a collection cache solely by owner ID** when membership depends on request-scoped filters, entitlements, or tenants. Prefer explicitly keyed projections or authorized origin queries.

### 10.4. Schema migrations and rolling deployments

When two app versions share L2 with differing mappings/schemas/serialization formats, deserialization fails or hydration breaks. Some providers tie serialization formats to Hibernate version/entity metadata. Verify rolling-deploy compatibility; version region names/namespaces or run budgeted coordinated clears and gradual warm-ups.

Never assume a cache provider's serialization support guarantees arbitrary Hibernate versions can safely share a byte stream.

## 11. Coordinating L2 Across Multiple JVMs and `SessionFactory` Instances

### 11.1. Local L2 vs. distributed L2 are distinct architectures

Suppose three JVMs access one DB:

~~~text
                      Load balancer
                        /    |    \
                     JVM A JVM B JVM C
                       |     |     |
                    Session Session Session
                       |     |     |
                      L2 A  L2 B  L2 C
                         \   |   /
                            DB
~~~

If `L2 A`, `L2 B`, and `L2 C` are **local cache providers lacking cluster coherence**, a write on JVM A updates/evicts only A; B and C retain stale entries. Local L2 shares state across Sessions **within one JVM/`SessionFactory`**, never across JVMs automatically.

With a coherent distributed provider:

~~~text
JVM A SessionFactory ---\
JVM B SessionFactory ---- Cache cluster / shared regions
JVM C SessionFactory ---/
                              |
                         Database
~~~

This requires a provider implementing Hibernate region semantics, concurrency/locking, and invalidation. **Simply pointing all JVMs to Redis via Spring `RedisCacheManager` does not create distributed Hibernate L2.**

### 11.2. Coherence approaches

| Model | How it works | Risks / trade-offs |
| --- | --- | --- |
| Local-only + TTL | Each JVM keeps local L2 expiring by age | Stale window across nodes |
| Broadcast invalidation | Writers emit evict notifications to peers | Lost/delayed events when offline |
| Distributed region | Nodes share clustered cache provider | Network RTT, availability, provider consistency |
| Revision watermark | Readers compare loaded version against required version | Extra metadata/read latency |
| Bypass cache | Read authoritative DB on critical paths | Higher DB QPS |

Never pick by library name alone without testing **network partitions, reconnects, node restarts, transaction rollbacks, and concurrent writers**.

### 11.3. Redis Pub/Sub is not a durable invalidation log

Redis Pub/Sub delivers only to online subscribers; a JVM B disconnected when writer A commits rev11 misses the evict event. On reconnect, B needs a policy:

- Clear suspect regions before trusting L2 again.
- Replay from a durable stream/broker with retention and checkpoints.
- Compare revision watermarks against a fresh source.
- Bypass caches temporarily until coherence is verified.

Redis Streams retain messages within retention, yet consumer groups distribute work across consumers **in one group** rather than broadcasting to every JVM. Design per-node fan-out/checkpoints if every JVM needs every invalidation.

### 11.4. Providers handle network partitions differently

Distributed providers may block, error, fall back, or serve local stale data on disconnect depending on consistency settings. Never claim `READ_WRITE` guarantees cluster-wide strong consistency. For data that must never go stale, test fail-closed or authoritative fallbacks under partition faults.

### 11.5. Hibernate L2 invalidation does not clear Spring/HTTP caches

~~~text
DB COMMIT Product rev11
    -> Hibernate entity/collection/query regions
    -> Spring @Cacheable DTO keys
    -> HTTP/CDN representations, if any
~~~

Each layer owns distinct namespaces, data formats, and invalidation triggers. Sharing Redis as a backend does not unify keys or event logic. Maintain dependency maps, idempotent invalidations, retries, and commit-to-invalidation lag SLOs.

## 12. L2 Capacity, TTL, and Eviction: Cut DB QPS Without Exhausting JVM RAM

### 12.1. L2 entries can evict before TTL expires

~~~text
T0: Product42 rev10 cached in L2 with long TTL
T1: preload many cold products
T2: provider evicts Product42 due to capacity
T3: new Session finds Product42 -> L2 MISS -> DB SELECT
~~~

That is capacity **eviction**, distinct from TTL **expiration** and writer **invalidation**. For reconstructible caches, occasional MISSes are fine if DB capacity handles them.

### 12.2. TTL does not prove data is fresh

~~~text
Database: Product42 rev11 committed
L2: Product42 rev10, 8 minutes TTL left
~~~

An L2 entry can HIT while stale if invalidations/updates failed to arrive. Provider TTLs cap maximum lifetime, never replacing transaction-aware invalidation, external events, or revision checks.

### 12.3. L1 and L2 have separate memory budgets

| Memory type | Measured by | Risk |
| --- | --- | --- |
| L1 persistence context | Managed instances/snapshots | Long transactions retain huge graphs and inflate dirty-check cost |
| Local L2 | Entries, heap, GC, cache stats | Long-lived object state bloats live heap |
| Distributed L2 | Cluster used memory, RTT, evictions | Network and replication overhead |
| Query cache | Query combos, row IDs/scalars | Cardinality and invalidation churn |
| DB fallback | Query QPS, pool concurrency, p99 | Miss bursts overload the origin |

Capping L2 **does not cap L1**. A batch transaction loading 100,000 entities bloats the persistence context regardless of L2 `maximumSize`. In batch jobs, flush/clear periodically in the right order without dropping unflushed edits.

### 12.4. Query result cardinality is another capacity dimension

Across 100,000 filter/page/sort combinations, query caches hoard rarely reused keys. Even when entity-by-ID hits thrive, query caching can inflate memory and invalidation cost. Opt into query caching based on **real traffic patterns**, never blanket-enable across all repositories.

### 12.5. Prewarming needs origin budgets and admission

Preloading hundreds of thousands of entities can:

- Evict hot entries under tight RAM.
- Spike DB QPS, heap allocations, and network across deploying JVMs.
- Trigger cold-start request cascades if all nodes preload at once.
- Waste hits if preloaded entries go unread.

Target measured hot sets with rate/concurrency limits and gradual rollouts. Never treat "100% full cache" as a goal.

### 12.6. Schema migrations and region lifecycles

When mappings/serializers shift across Hibernate upgrades, shared L2 regions can hold incompatible representations. Plan rolling deploys, versioned region names, migration/bypass toggles, and bounded rewarming. Never wipe an entire shared Redis/cluster namespace just to migrate one entity region.

## 13. Hibernate L2, Spring `@Cacheable`, and Redis/Caffeine: Combine or Pick One?

### 13.1. Each layer stores a different data shape

~~~mermaid
flowchart TD
    HTTP["GET /products/42/card"] --> SC{"Spring @Cacheable DTO"}
    SC -- HIT --> RESPONSE["Return ProductCard"]
    SC -- MISS --> SERVICE["ProductService.getCard"]
    SERVICE --> L1{"JPA EntityManager L1"}
    L1 -- MISS --> L2{"Hibernate entity L2"}
    L2 -- MISS --> DB[("Database")]
    L2 -- HIT --> SERVICE
    DB --> SERVICE
    SERVICE --> SC
    SC --> RESPONSE
~~~

- **L1:** identity and dirty checking of managed entities in one Session.
- **Hibernate L2:** cached entity/association state across Sessions.
- **Spring `@Cacheable`:** method results/DTOs; skips method body on HIT.
- **Caffeine/Redis:** backing providers/integrations; regions/keys do not automatically unify across Spring and Hibernate.
- **HTTP/CDN:** response representations by URL, headers, `Cache-Control`/`Vary`.

### 13.2. When is Hibernate L2 most useful?

Try L2 first when multiple transactions repeatedly read **the same entity IDs**, entities are small/stable, most writes flow through Hibernate, and the provider supports the required concurrency strategy. Verify SQL/DB QPS and API latency drop in statistics; never enable L2 to mask N+1 queries instead of fixing fetch plans and indexes.

### 13.3. When does Spring/Redis DTO caching fit better?

Service result caching fits immutable DTOs, aggregations, or multi-source projections. Key explicitly by tenant, locale, currency, filters, and schema version; design TTLs and invalidation around business dependencies.

Remember `@Cacheable` HITs skip the entire method body. Putting **authorization solely inside the cached method** lets hits skip security checks. Authorize before cache lookup and enforce trusted key scopes.

### 13.4. Two `@Cacheable` annotations share a name, not semantics

~~~java
@jakarta.persistence.Cacheable        // JPA entity cache eligibility.
@Entity
public class Country {
    @Id private String code;
}
~~~

~~~java
@org.springframework.cache.annotation.Cacheable("countryDto")
public CountryDto getCountry(String code) {
    return countryRepository.fetchDto(code);
}
~~~

JPA `@Cacheable` does not wire Spring `RedisCacheManager`, and Spring `@Cacheable` does not enable Hibernate L2 entity regions. Use explicit imports and separate integration tests if both coexist.

### 13.5. Two layers are not automatically better

If a Redis DTO cache hits 99% of traffic, Hibernate L2 serves only the remaining sliver while adding RAM, GC, and invalidation complexity exceeding saved SQL.

| Workload | L1 | Hibernate L2 | Spring/Redis result cache |
| --- | --- | --- | --- |
| Managed entities within one transaction | Always active | Does not replace L1 | Usually unnecessary |
| Many Sessions calling `findById` on same entity | Per-Session only | Often beneficial | Endpoint-dependent |
| Aggregations / search projections | Does not cache whole results | Query cache needs explicit setup | Often beneficial |
| Ultra-hot public endpoints | Insufficient | Reduces origin reads on MISS | Redis/CDN close to use case |
| High-churn entities | Transaction snapshot | Watch churn/staleness | Tight TTL/invalidation |
| Multi-JVM | Per-context | Provider-dependent | Shared Redis when configured |

A writer moving a category may need to invalidate entity regions, collection regions, query results cache, Spring DTO list cache, and HTTP/CDN caches. **No single annotation clears everything**; assign clear ownership per layer.

## 14. Measuring Hibernate L2 with Statistics and Operational Metrics

### 14.1. Collect statistics at the right scope

With Hibernate statistics enabled:

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();

long l2Hit = stats.getSecondLevelCacheHitCount();
long l2Miss = stats.getSecondLevelCacheMissCount();
long l2Put = stats.getSecondLevelCachePutCount();

long queryHit = stats.getQueryCacheHitCount();
long queryMiss = stats.getQueryCacheMissCount();
long prepared = stats.getPrepareStatementCount();
~~~

Imports for `SessionFactory`/`Statistics`, beans, and configuration are omitted. APIs vary by Hibernate version. `SessionFactory` counters are **per-process**, not cluster-wide; keep provider-native metrics distinct in scope.

### 14.2. An L1 HIT is not an L2 HIT

Calling `em.find(Product.class,42L)` twice in **the same `EntityManager`** skips SQL via L1 without ever querying L2, leaving `getSecondLevelCacheHitCount()` unchanged.

To test L2, use two separate persistence contexts—not two calls on one context. Also, when Spring DTO `@Cacheable` hits, the service method doesn't run, so neither L1 nor L2 is touched.

### 14.3. Metrics to monitor

| Group | Metric | Question answered |
| --- | --- | --- |
| Hibernate entity L2 | hit, miss, put per `SessionFactory`/region | Is entity state actually reused? |
| Hibernate query cache | query hit/miss/put | Does query caching pay off? |
| Database/JDBC | SQL count, DB QPS, query p99, pool waits | Is origin load dropping? |
| API | p50/p95/p99, timeouts/5xx | Are users seeing faster responses? |
| Local cache | entries, heap, GC pauses, evictions | Is heap retention excessive? |
| Distributed provider | RTT, errors/retries, node skew | Is the cache cluster healthy? |
| Consistency | stale reads, revision mismatches, invalidation lag | Are results accurate and fresh? |
| Loaders | in-flight loads, duplicate loads, fallback QPS | Are MISSes causing stampedes? |

Never quote `SessionFactory` stats from one JVM as cluster-wide hit rates, or stick raw product IDs into high-cardinality metric labels. Micrometer instrumentation helps once metric types and labels are verified for your framework version.

### 14.4. Illustrative math

~~~text
1,500 L2 lookups/s (hypothetical)
80% HIT -> 1,200 L2 HIT/s
20% MISS -> 300 L2 MISS/s

If each HIT avoids one SQL entity read,
    DB reads avoided ≈ 1,200/s.
~~~

This is **not a real benchmark**. Query batching, L1 hits, JDBC joins, retries, or Spring result caches alter actual DB queries. Compare SQL/prepared statement counts, DB QPS, and API p99 on identical real workloads.

### 14.5. Measure percentiles end-to-end on the API

A clustered L2 with high HIT rates yet slow network/locking/deserialization can yield worse p99 than an indexed DB query. Track **request-path histograms** across warm, cold, and failover states; never sum or average per-JVM p99s into a fake cluster p99.

### 14.6. Freshness metrics must stay independent of hit rate

~~~text
Product catalog illustration:
    after DB COMMIT rev11, do not serve rev10
    beyond 30 seconds unless transaction snapshot permits

Access control illustration:
    never serve revoked permissions after confirmation checkpoint
~~~

These bounds are examples; align with real business contracts. Track commit-to-invalidation lag, revision mismatches, and stale-read SLOs; 99% HITs serving stale state remain broken.

### 14.7. When should L2 or query caching be turned off?

- High churn/evictions with low hit rates.
- Entities updated more often than reused.
- Provider lock contention/serialization inflates latency.
- Query caches suffer huge parameter cardinality or constant invalidation.
- Heap/GC blows past budget.
- Cross-node or external-writer correctness cannot be guaranteed.
- DB QPS savings are negligible relative to operational complexity.

Disable selectively per region or query rather than ripping everything out blindly. Benchmark before/after at matched freshness with a rollback plan.

## 15. Testing L2 Properly: At Least Two `EntityManager`s and Real Transactions

### 15.1. Never use one `EntityManager` to "prove" L2

A basic test:

~~~java
Product first = entityManager.find(Product.class, 42L);
Product again = entityManager.find(Product.class, 42L);
assertSame(first, again);
~~~

tests **L1's identity map**, not L2. Measuring L2 requires **distinct persistence contexts** comparing before/after SQL and stats inside an isolated test cache region.

### 15.2. Integration test skeleton with two persistence contexts

~~~java
@SpringBootTest
class HibernateL2IntegrationTest {
    @Autowired EntityManagerFactory emf;

    @Test
    void cachedProductIsReusableAcrossTwoEntityManagers() {
        long productId = 42L; // Fixture created before test.
        emf.getCache().evict(Product.class, productId);

        SessionFactory sf = emf.unwrap(SessionFactory.class);
        Statistics stats = sf.getStatistics();
        stats.clear(); // Reset stats only in isolated test.

        EntityManager a = emf.createEntityManager();
        try {
            a.getTransaction().begin();
            Product first = a.find(Product.class, productId);
            assertNotNull(first);
            a.getTransaction().commit();
        } finally {
            if (a.getTransaction().isActive()) a.getTransaction().rollback();
            a.close();
        }

        EntityManager b = emf.createEntityManager();
        try {
            b.getTransaction().begin();
            Product second = b.find(Product.class, productId);
            assertNotNull(second);
            b.getTransaction().commit();
        } finally {
            if (b.getTransaction().isActive()) b.getTransaction().rollback();
            b.close();
        }

        assertTrue(stats.getSecondLevelCacheHitCount() >= 1L);
    }
}
~~~

This is a **test skeleton**, requiring imports, fixtures, L2 provider, and `hibernate.generate_statistics`. Transaction management depends on JTA/resource-local/Spring test wiring. Do not copy verbatim under JTA-managed `EntityManager`s. When providers only populate caches post-commit, separate committed transactions as shown accurately verify sharing.

Never put `@Transactional` directly on the test method assuming it commits; Spring tests normally roll back at test end. Use real commits when verifying post-commit events or transaction-aware L2.

### 15.3. Why tests can fail even when `@Cacheable` mapping looks right

Common culprits:

- `RegionFactory` not properly enabled; only L1 is active.
- Provider lacks the `catalog.product` region or region config is missing.
- Mapping excluded by `SharedCacheMode`/`@Cache`.
- Entry evicted/expired between the two sessions.
- Another parallel test cleared the shared region.
- Transaction/read mode requested cache bypass.
- Hibernate statistics disabled, leaving counters zero.
- Query path ran JPQL without query cache enabled rather than `findById`.
- L2 is local-only while the test ran across two JVMs.

Investigate via statistics, SQL logs, provider region metrics, and bean config—**never downgrade the test to one `EntityManager` called twice** just to force a HIT.

### 15.4. Testing Session A holding stale data after writer commit

~~~text
1. Session A begins and finds Product42 rev10.
2. Session B begins, updates Product42 -> rev11, COMMITs.
3. Session A finds Product42 again.
4. Verify Session A may still hold managed rev10.
5. Open new Session C and read per current consistency policy.
6. If A needs fresh state, test refresh/clear inside appropriate transaction.
~~~

Not every Session is expected to see rev11 instantly, as L1 and DB isolation govern visibility. Document whether each use case expects **read-your-writes, snapshot isolation, repeatable read, or freshness bounds** rather than writing one blanket assertion across all isolation levels.

### 15.5. Optimistic locking between two writers

~~~text
T0: Session A reads Product42 version=10
T1: Session B reads Product42 version=10
T2: B updates and COMMITs -> version=11
T3: A updates based on version=10 and attempts COMMIT
T4: A must handle optimistic lock conflict per DB/Hibernate,
    never blindly overwriting rev11
~~~

With proper `@Version` mappings and write paths, Hibernate raises an optimistic lock exception. Test commits, rollbacks, post-conflict cache state, and bounded API retries; avoid infinite retries on non-idempotent transactions.

### 15.6. Bulk updates and native JDBC need dedicated tests

~~~text
1. Read Product42 to populate L2.
2. Execute an external JDBC UPDATE outside Hibernate to rev11.
3. Open a fresh Session and read Product42.
4. Observe whether L2 still holds rev10 because the provider missed the external write.
5. Apply designed invalidation/revision check.
6. Open another Session and verify rev11 and metrics.
~~~

If your app updates via Hibernate HQL bulk operations, do not assume identical behavior with **external JDBC**: Hibernate tracks query spaces and invalidates differently. Test every actual write path.

### 15.7. Multi-JVM and invalidation delivery tests

| Scenario | Setup | What to verify |
| --- | --- | --- |
| Two-JVM local L2 | Local provider per node | Local HIT is never mistaken for shared HIT |
| Distributed provider | Node A populates, Node B finds | Shared/coherent hit per contract |
| Writer B commits | Node A holds stale L2 entry | Provider/event converges new readers |
| Node C misses event | C offline when B commits | Reconnect clears/replays/checks revision |
| Duplicate event | Deliver event twice | Invalidation is idempotent |
| Out-of-order events | rev12 arrives before rev11 | Never reintroduces rev11 after rev12 |
| Cache failover | Provider restarts/partitions | Bounded fallback, zero business loss |
| External writer | SQL from another service | L2 does not stay stale beyond bound |
| Query cache post-update | Query result already cached | Timestamps/invalidation block stale membership |
| Collection membership change | Product moves categories | Old and new owner collections stay consistent |

An integration test inside one `@SpringBootTest` using two threads does not prove multi-process sharing; spin up separate processes, contexts, or containers as needed.

### 15.8. Barrier-based race testing to enforce ordering

Test skeleton with `CountDownLatch`:

~~~java
CountDownLatch oldReadComplete = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Loader or cache adapter test:
long observedGeneration =
    cacheCoordinator.currentGeneration(42L);

ProductSnapshot old = source.loadProductSnapshot(42L);
oldReadComplete.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean accepted =
    cacheCoordinator.putIfGenerationMatches(
        42L, observedGeneration, old);
~~~

Coordinator thread:

~~~text
1. Await oldReadComplete.
2. Writer COMMITs Product42 rev11 and advances generation/invalidates.
3. Call allowPublish.countDown().
4. Expect accepted=false per guarded-put contract.
5. Next reader must not observe rev10 beyond freshness bound.
~~~

`cacheCoordinator` is not a built-in Hibernate API; it is a **testable adapter** when building version-aware caches. When testing pure ORM L2 providers, replace this with provider-appropriate transaction/concurrency tests verifying whether `READ_WRITE` satisfies the real contract—never assume Hibernate exposes a public `putIfGenerationMatches` API.

### 15.9. Using JPA `Cache` API to evict entities in tests/operations

~~~java
Cache jpaCache = entityManagerFactory.getCache();
jpaCache.evict(Product.class, 42L);
~~~

`jakarta.persistence.Cache` evicts provider-managed entity entries—**not `org.springframework.cache.Cache`**. Under distributed L2, verify cross-node propagation. Never run `evictAll()` across production caches for one product update; mass simultaneous MISSes flood the DB.

### 15.10. Test result caches and entity caches separately

1. Call `find(Product,42)` across two Sessions → verify **entity L2**.
2. Call a cacheable JPQL query twice across distinct sessions → verify **query cache**.
3. Update `Product.categoryId` in a committed transaction → verify query membership and collection caches.
4. Call a Spring `@Cacheable` service → verify **DTO cache** and security.
5. Toggle individual layers off to observe how SQL/HITs shift across other layers.

Separating measurements prevents misattributing a 90% SQL drop from Redis DTO caching—or one long transaction's L1—to Hibernate L2.

## 16. Runbook, Capstone Lab, and Self-Check Questions

### 16.1. Runbook: Stale API or Low Hibernate L2 HITs

When production latency spikes or entity state goes stale, triage in order:

~~~mermaid
flowchart TD
    A["Slow API / stale data"] --> B{"Which cache tier hit?"}
    B -- "Spring DTO / CDN" --> C["Check keys, TTL, event invalidation for that tier"]
    B -- "Hibernate L1" --> D["Check transaction scope, refresh/clear, isolation"]
    B -- "Hibernate L2" --> E{"L2 HIT/MISS and revision?"}
    E -- "HIT yet stale" --> F["Check external writers, multi-node coherence, cache strategy"]
    E -- "Many MISSes" --> G["Check region config, TTL, eviction, query access patterns"]
    F --> H["Check versions, after-commit, event lag, origin consistency"]
    G --> I["Check capacity, hot set, SQL counts, origin limits"]
~~~

**Step 1 — Separate layers:** check whether requests hit Spring `@Cacheable`/Redis DTOs, opened a Hibernate `Session`, or hit L1. If Spring HITs skipped the method, Hibernate stats cannot explain the response.

**Step 2 — Verify configuration:** provider/`RegionFactory`, entity annotations, `SharedCacheMode`, region names, query cache flags, JPA hints, statistics, and TTLs. On multi-node setups, check topology, unhealthy nodes, and serialization compatibility.

**Step 3 — Check freshness:** DB revisions, commit timing, writer paths (ORM, JDBC, ETL, peer services), invalidation lag, L1 lifetimes, and query/collection dependencies. Pinpoint whether staleness lives in L1, L2, or another DTO cache.

**Step 4 — Protect the origin:** if cache purges/evictions trigger MISS bursts, enforce concurrency/rate limits, single-flight where appropriate, timeout/retry budgets, and bounded preloads. Never call global `evictAll()` while the DB is already overloaded.

**Step 5 — Fix and re-measure:** fix invalidation ownership, region concurrency strategies, mappings/cache keys, or origin reads; verify p95/p99, DB QPS, stale-read rates, and memory/GC before closing.

### 16.2. Lab: Multi-session product management app

Build a Spring Boot service with JPA/Hibernate and a DB origin:

~~~text
Product(id, tenantId, name, categoryId, version)
Category(id, name)
Category.products (association)

GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
PATCH /products/{id}/category
POST  /products/bulk-deactivate
~~~

Run two JVMs for testing against the DB as source of truth. Services access entities via `findById`, JPQL lists, and DTO endpoints. Define business freshness contracts before enabling caching.

### 16.3. Lab tasks

1. **Baseline:** disable Hibernate L2 and Spring result caches; measure `SELECT` counts, DB QPS, and API p95/p99 on hot and cold keys.
2. **L1:** inside one `EntityManager`, read Product42 twice; prove same managed instance. Open another `EntityManager` and explain why L1 isn't shared.
3. **Enable L2:** wire a compatible `RegionFactory`/provider, opt in `Product` and `Country`, and pick regions/strategies. Leave query caching off initially.
4. **Measure two sessions:** Session A reads Product42 to populate, closes/commits; Session B reads the same ID and measures L2 HITs/statements.
5. **`READ_ONLY`:** use rarely changing reference `Country`; test what happens when attempting mutations.
6. **`READ_WRITE` + `@Version`:** run two concurrent writers on Product42; verify optimistic-lock conflicts and L2 state across rollbacks/commits.
7. **Long Session:** A holds Product rev10 in L1 while B commits rev11, then A re-reads; demonstrate why L1 stays stale and how to refresh properly.
8. **Query cache:** selectively enable for a category query with identical parameters; measure query cache hits and entity L2 hydration, then change category and check membership.
9. **Collection cache:** cache the association appropriately, move a product from old to new category, and verify both owner collections post-commit.
10. **Bulk updates:** test JPQL bulk updates and external JDBC writers separately; verify which Hibernate invalidates and which need manual events/evictions.
11. **Multi-node:** compare independent local L2s against a distributed L2 provider if available; write on A, read on B.
12. **Event loss:** disconnect invalidation subscriber B while A commits; design reconnect clear/replay/version watermarks to stay within SLO.
13. **Cache stampede:** send 100 concurrent requests for an evicted hot entity; measure DB pool waits/duplicate loads, add origin budgets, and explain local vs. distributed single-flight.
14. **Capacity:** vary entry counts, TTLs, and value sizes; track L1 heap, L2 memory, GC, evictions, and p99.
15. **Spring DTO layer:** add `@Cacheable` for `ProductCard`, prove Spring HITs bypass Hibernate L2, and design invalidation on `Product` changes.
16. **Decision report:** justify which entity/query/collection regions to keep or disable based on both metrics and correctness.

### 16.4. Results table to populate with real measurements

| Metric | L1 only | L1 + Hibernate L2 | L1 + L2 + query cache | Added Spring DTO cache |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure | Measure |
| SQL prepared statements/s | Measure | Measure | Measure | Measure |
| DB read QPS / query p99 | Measure | Measure | Measure | Measure |
| Hibernate L2 HIT/MISS/PUT | N/A | Measure | Measure | Measure |
| Query cache HIT/MISS | N/A | N/A | Measure | Measure |
| Spring DTO HIT/MISS | N/A | N/A | N/A | Measure |
| Cache memory / evictions | Measure L1 | Measure | Measure | Measure |
| JVM heap / GC pauses | Measure | Measure | Measure | Measure |
| Commit→invalidation lag | N/A | Measure | Measure | Measure |
| Stale-read violations | Measure | Measure | Measure | Measure |
| Timeouts / 5xx / fallback QPS | Measure | Measure | Measure | Measure |
| Estimated infrastructure cost | Measure | Measure | Measure | Measure |

Never copy hypothetical numbers from lessons as benchmark results. Keep workload/hot-key distribution, transaction isolation, origin DB, JVM count, TTLs, and error policies constant; test cold starts, warm steady state, update bursts, and cache outages separately.

### 16.5. Self-check questions

- Does L1 live on `EntityManager` or `SessionFactory`?
- Do two Sessions in the same JVM automatically share L1?
- Does L2 share the same managed Java object across two Sessions?
- Does enabling `hibernate.cache.use_second_level_cache=true` automatically configure a working provider?
- How does JPA `@Cacheable` differ from Spring Cache `@Cacheable`?
- What data types do entity L2 caches and query results caches store?
- Why can a query cache HIT still need to load entities from the DB?
- Does a JPQL `SELECT` automatically use the query cache just because entity caching is on?
- How does entity `@Version` protection against lost updates differ from L2 strategy protection?
- When Session B commits rev11, does Session A holding rev10 in L1 automatically refresh?
- Is `READ_ONLY` suitable for a `Product` updated hourly?
- Does `READ_WRITE` form a distributed ACID transaction between DB and cache?
- Under what freshness contract should `NONSTRICT_READ_WRITE` be used?
- Why does `TRANSACTIONAL` require a compatible provider rather than just flipping the name?
- How do bulk JPQL updates, native SQL, and external JDBC writes differ from ORM dirty checking?
- When a `Product` changes category, is deleting `Product#42` enough to invalidate all query/collection caches?
- Why is a local cache provider not automatically coherent across three JVMs?
- Does Redis Pub/Sub replay missed events for offline subscribers?
- Does Spring's `RedisCacheManager` automatically act as Hibernate's L2 provider?
- Are two `em.find` calls in one `EntityManager` sufficient to prove L2 hits?
- Why can Spring DTO cache HITs leave Hibernate L2 stats nearly flat?
- Do TTL and max size replace post-commit consistency/invalidation?
- Does a query cache spanning thousands of filter/page/sort combos reliably save DB load?
- Which mechanisms protect read-after-write and recently revoked permissions?
- Which metrics prove L2 actually cut SQL/DB QPS and API p99 without increasing stale reads?

**Conclusion:** Within **Query Caching**, **L1** belongs to each persistence context, while **Hibernate L2** shares cached entity/collection state across Sessions via a `SessionFactory` and configured provider; **query caching** is a distinct mechanism that does not replace entity caching. Sound multi-session coordination requires understanding identity and transaction boundaries, selecting concurrency strategies, `@Version`, bulk/native/external write impacts, multi-JVM coherence, and how Hibernate L2 differs from Spring `@Cacheable`/Redis/Caffeine. Only by measuring **entity L2 HIT/MISS, SQL/DB QPS, API p95/p99, memory, and freshness** on real workloads can DATA_CACHING cut latency and origin load while controlling **correctness, freshness, and capacity**.
