# Application-Layer Result Caching and Invalidation When the Graph Changes

A graph query may traverse many relationships, group data from numerous nodes, or compute aggregate results. When the same result is read repeatedly within a short period, the application can cache the result at the service layer to cut down Neo4j queries and shorten response times.

The hardest part is not storing results in a cache, but keeping cached results consistent when the graph changes. Updating one node can affect multiple projections; adding or removing a relationship can change traversal outcomes, paths, and reachable node counts. Therefore, cache keys must fully capture the query parameters, and invalidation policies must tie into every write path in the application.

Spring Data Neo4j (SDN) does not automatically maintain an application result cache for repositories. You can use the Spring Cache abstraction at the service layer, combining `@Cacheable`, `@CachePut`, `@CacheEvict`, a TTL-capable cache provider, and post-commit events to manage result lifecycles.

## 1. Distinguishing Application Cache from Neo4j's Internal Caches

Multiple caching layers exist and address different problems:

| Mechanism | What Is Cached? | Managed By |
|---|---|---|
| Application result cache | DTOs, projections, or computed business results | Application, Spring Cache, Caffeine, Redis, or other providers |
| Neo4j page cache | Frequently read graph data pages on storage | Neo4j DBMS |
| Cypher query cache | Execution plans of Cypher queries | Neo4j DBMS |
| Driver connection pool | Reusable Bolt connections | Neo4j Java Driver |

The Neo4j query cache does not pre-store result lists of a `MATCH` query. Nor does the page cache store DTOs already mapped for your service. An application cache stores the exact result your application wants to return, such as `PersonSummary`, a list of related products, or the count of people within a three-hop network.

Do not use application caching as a substitute for indexes, constraints, query tuning, or page cache sizing. Before caching, confirm the query has a solid execution plan via `EXPLAIN`/`PROFILE` and cache only when repeat read rates are high enough.

## 2. Selecting Suitable Data to Cache

Results that usually fit well:

- DTOs aggregated from many nodes and relationships.
- Rarely changing reference lists such as categories, relationship types, or configurations.
- Expensive traversal results queried repeatedly by many requests.
- Projections displaying profiles, statistics, or summary dashboards.
- Computed outputs that can tolerate staleness within a defined TTL window.

Data requiring careful scrutiny:

- Transaction state or access permissions needing immediate consistency.
- Graph results that change frequently on every request.
- Queries returning too many nodes/relationships, causing excessive cache memory usage.
- Results depending on user, tenant, locale, or permissions where the cache key omits those factors.
- Entity graphs with partially loaded relationships or partial results from custom queries.

Prefer caching immutable DTOs or read-model projections. Avoid retaining an SDN domain entity loaded in an incomplete graph state and sharing it across requests. Cached DTOs have clear schemas, predictable sizes, and cannot accidentally be passed back as aggregates to overwrite Neo4j.

## 3. Cache-Aside with Spring Cache

Cache-aside is the standard pattern:

1. The service checks the cache by key.
2. If present, return the cached value.
3. On a cache miss, query Neo4j.
4. Store the result in the cache and return it to the caller.
5. When the graph changes, evict affected keys.

Spring Cache provides a uniform abstraction across cache providers. Enable caching with `@EnableCaching`:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CachingEnabledConfiguration {
}
```

Service using `@Cacheable`:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {
    private final PersonRepository repository;

    public PersonQueryService(PersonRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "personSummary",
        key = "#tenantId + ':' + #personCode"
    )
    public PersonSummary getSummary(String tenantId, String personCode) {
        return repository.findSummary(personCode)
            .orElseThrow(() -> new PersonNotFoundException(personCode));
    }
}
```

`PersonSummary` is a read-only DTO for display screens, not an entity to save back:

```java
public record PersonSummary(
    String code,
    String name,
    String companyName
) {
}
```

The repository can declare `findSummary(String code)` with `@Query` returning `Optional<PersonSummary>`. The caching service does not depend on how the repository builds the projection, as long as the result type is stable and the cache key captures all parameters.

When the key is absent, the method runs and its return value is cached. On subsequent calls with the same key, Spring returns the cached value and skips invoking the method. This example assumes `tenantId` is an authenticated tenant and `PersonSummary` is a read DTO.

`tenantId` in the key only isolates cache entries; it does not automatically select the Neo4j database. Database selection still requires static configuration or a matching provider/tenant context, and both contexts must stay aligned.

SpEL expressions referencing parameter names like `#tenantId` and `#personCode` require parameter names in bytecode (e.g., compiling Java with `-parameters`). If the project omits parameter names, use positional indexes like `#p0` and `#p1`, or configure a custom `KeyGenerator`.

Spring Cache relies on proxies/interceptors. Consequently, cached methods must be called through the Spring bean proxy; self-invocation such as `this.getSummary(...)` within the same object bypasses standard proxying and can skip cache annotations. Do not call an internal method directly expecting `@Cacheable` to always fire.

## 4. Designing Cache Keys for Graph Data

Cache keys must distinguish every factor capable of altering the result. For graph queries, a node ID alone is rarely sufficient.

For example, a `PersonSummary` key might look like:

```text
tenantId : personCode : projectionVersion
```

For a relationship network query, a key might include:

```text
tenantId : sourceCode : relationshipType : direction : maxDepth : statusFilter
```

For paginated search results:

```text
tenantId : normalizedQuery : sort : page : size : locale : accessScope
```

Important principles:

1. **Tenant/database:** the same node code can exist in multiple databases. Keys must include tenant or database identity.
2. **Query parameters:** include source, target, relationship type, traversal direction, hop bounds, and filters.
3. **Projection:** distinct DTO shapes need distinct keys or separate caches.
4. **Pagination/sorting:** page, size, and sort alter the returned list.
5. **Access scope:** if results are filtered by role or access scope, the key must differentiate scopes.
6. **Locale/formatting:** include only if cached content depends on locale or formatting.
7. **Schema version:** add a version segment when DTO structure or calculation rules change across deployments.

Avoid concatenating arbitrary objects whose `toString()` is unstable. For complex keys, define an immutable key record/type or a custom `KeyGenerator`. Never embed secrets like access tokens in cache keys; use a non-secret tenant or access scope identifier.

## 5. Configuring Cache Providers and TTL

`ConcurrentMapCacheManager` is handy for demos or simple apps, yet offers no automatic TTL, size bounds, or cross-instance sharing. In production, choose a provider with explicit eviction policies such as Caffeine for single-instance caches or Redis for multi-instance deployments.

Caffeine example with size bounds and TTL:

This configuration replaces the `ConcurrentMapCacheManager` example in the transaction-aware cache section below. In an application, configure a single primary `CacheManager` bean for Spring Cache.

```java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CaffeineCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "personSummary",
            "personNeighborhood",
            "companyOverview"
        );
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(5)));
        return manager;
    }
}
```

This example requires the Spring Cache Caffeine and Caffeine dependencies compatible with your project's Spring Boot/Spring Framework versions. `maximumSize` caps entry count; `expireAfterWrite` sets TTL from the last write. Pick a TTL balancing staleness tolerance against graph mutation frequency.

TTL acts as a safety net when invalidation is missed, but does not replace explicit invalidation for rapidly changing data. Long TTLs lower database load at the expense of longer staleness windows; short TTLs reduce staleness while raising cache misses.

## 6. Evicting Cache Entries When Updating a Node

When a profile changes, you can evict that node's summary:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonCommandService {
    private final PersonRepository repository;

    public PersonCommandService(PersonRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @CacheEvict(
        cacheNames = "personSummary",
        key = "#tenantId + ':' + #personCode"
    )
    public void rename(
            String tenantId,
            String personCode,
            String newName) {
        Person person = repository.findById(personCode)
            .orElseThrow(() -> new PersonNotFoundException(personCode));
        person.setName(newName);
        repository.save(person);
    }
}
```

By default, `@CacheEvict` evicts after method invocation completes normally (`beforeInvocation = false`). If the method throws an exception, eviction is skipped by default. However, a method may run inside a broader transaction that only commits after the method returns. Thus, "after method" does not automatically mean "after database commit." The transaction-aware caching section below addresses this boundary.

If summary data is cached across multiple cache names or keys, evict every affected entry. Do not evict only the profile key while leaving `personNeighborhood` or `companyOverview` entries displaying the person's stale name.

## 7. Differences Between @CachePut and @CacheEvict

| Annotation | Behavior | When to Use |
|---|---|---|
| `@Cacheable` | Reads cache; invokes method only on cache miss | Queries/read models |
| `@CachePut` | Always invokes method, then stores result in cache | Refreshing recomputed results when key and full data are guaranteed |
| `@CacheEvict` | Removes entry from cache | After mutations invalidating old cached results |
| `@Caching` | Combines multiple cache operations on one method | Single mutations affecting multiple caches |

`@CachePut` example:

```java
import org.springframework.cache.annotation.CachePut;

@CachePut(
    cacheNames = "personSummary",
    key = "#tenantId + ':' + #result.code"
)
public PersonSummary refreshSummary(String tenantId, String personCode) {
    return repository.findSummary(personCode)
        .orElseThrow(() -> new PersonNotFoundException(personCode));
}
```

`@CachePut` does not skip method execution on a cache hit. It always runs the method and replaces the cached value with the return value. Do not place both `@Cacheable` and `@CachePut` on the same method without clear intent; they serve opposing goals and cause confusing behavior.

For graph writes, evicting is usually safer than putting because one mutation can invalidate many projections that the command service does not recompute in full. Use `@CachePut` only when the method genuinely returns the complete read model and no dependent keys are overlooked.

## 8. One Mutation Can Affect Multiple Caches

In a graph, the blast radius of a change extends beyond the single updated node.

Example:

```text
(Person)-[:WORKS_AT]->(Company)
    |
    +-- [:KNOWS] --> (Person)
```

- Renaming a `Person` affects `personSummary`, company employee lists, and name search results.
- Adding/removing `WORKS_AT` affects company profiles, employee lists, and headcount stats.
- Adding/removing `KNOWS` affects neighborhoods, hop counts to other nodes, and shortest-path results.
- Changing `Company` status can affect active company lists and every query filtering people by company.

Build a dependency map linking each query/read model to the node labels, relationship types, and properties it relies on. Whenever a mutation happens, determine which caches require invalidation.

| Mutation | Potentially Affected Caches |
|---|---|
| Changing `Person.name` | `personSummary`, search results, person lists, company member displays |
| Changing `Person.status` | person summary, active-person traversals, recommendations |
| Creating/deleting `KNOWS` | neighborhoods, reachability, shortest paths, mutual connections |
| Creating/deleting `WORKS_AT` | company overview, employee list, organization graph |
| Deleting `Company` | company details, employee memberships, company search |

It is not always practical to enumerate every affected key accurately. For broad traversal queries, a single new relationship can alter results across many source nodes. When fine-grained invalidation gets too complex, use scoped/tenant eviction or version namespaces combined with TTL.

## 9. Evicting Multiple Caches with @Caching

Spring Cache lets a single mutation evict multiple caches:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Caching;
import org.springframework.transaction.annotation.Transactional;

@Transactional
@Caching(evict = {
    @CacheEvict(
        cacheNames = "personSummary",
        key = "#tenantId + ':' + #personCode"
    ),
    @CacheEvict(
        cacheNames = "personNeighborhood",
        key = "#tenantId + ':' + #personCode"
    ),
    @CacheEvict(
        cacheNames = "personSearch",
        allEntries = true
    )
})
public void updatePerson(
        String tenantId,
        String personCode,
        PersonUpdate command) {
    // Load, validate and persist the changed entity.
}
```

This example clears all of `personSearch` because a name change can impact many search keys. While simple, it can trigger a spike in cache misses. Use `allEntries = true` only when the cache scope is small enough or exact invalidation is unreliable.

`@CacheEvict(allEntries = true)` clears every entry in that cache name, not just keys for one tenant. In multi-tenant caches, use tenant-specific cache names or tenant key namespaces/versions to avoid wiping other tenants' data.

## 10. Tenant-Scoped or Generation-Based Invalidation

In multi-tenant systems, a mutation in `tenant_acme` should not wipe caches for `tenant_globex` unless the cache is shared and cannot be partitioned. Use tenant-prefixed key namespaces or dedicated cache names per dataset.

One strategy for graph queries depending on many nodes is generation keys:

```text
personNeighborhood:
  tenant_acme : generation=17 : source=P-100 : depth=3
  tenant_globex : generation=4 : source=P-100 : depth=3
```

When `tenant_acme`'s graph changes, increment that tenant's generation. Keys carrying older generations are no longer read and expire naturally via TTL. You do not need to track every affected source node explicitly.

Generations can live in Redis or a metadata store. When multiple instances read/write concurrently, incrementing the generation must be atomic and shared across instances. Do not use a per-JVM `AtomicLong` as a system-wide generation since each instance would hold a different value.

If generations are stored in Neo4j, weigh the added cost of reading the generation and keeping the cache synchronized. If updated in the same transaction as the graph, queries must read the generation from a source with matching consistency before consulting the cache. A cached generation value itself can lag; choose consistency guarantees suited to the domain.

## 11. Invalidating After Transaction Commit

Do not evict cache entries before knowing the Neo4j transaction committed cleanly. Evicting before a database rollback causes unnecessary misses that reload old data (churn). Worse, writing new values into the cache before commit followed by a rollback leaves uncommitted phantom data in the cache.

Two common techniques defer cache operations until after commit:

### Transaction-Aware CacheManager

Spring provides `TransactionAwareCacheManagerProxy`, wrapping an underlying `CacheManager` and deferring standard `put`, `evict`, and `clear` calls until after the active transaction commits successfully.

This example targets imperative Spring transactions, which rely on thread-bound transaction synchronization. For reactive transactions, hook invalidation into the reactive transaction lifecycle rather than relying on this imperative wrapper.

```java
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.cache.transaction.TransactionAwareCacheManagerProxy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TransactionAwareCacheConfiguration {

    @Bean("nativeCacheManager")
    CacheManager nativeCacheManager() {
        return new ConcurrentMapCacheManager(
            "personSummary",
            "personNeighborhood",
            "companyOverview"
        );
    }

    @Bean
    CacheManager cacheManager(
            @org.springframework.beans.factory.annotation.Qualifier("nativeCacheManager")
            CacheManager nativeCacheManager) {
        return new TransactionAwareCacheManagerProxy(nativeCacheManager);
    }
}
```

This example uses `ConcurrentMapCacheManager` to illustrate the wrapper; production setups can wrap Caffeine or Redis cache managers. Standard cache operations synchronize with the active Spring transaction. If the transaction rolls back, deferred operations are discarded.

The wrapper has limitations: methods with immediate semantics such as `putIfAbsent` and `evictIfPresent` cannot be deferred like standard `put`/`evict`. Understand which methods your cache provider or application invokes. Nor does a transaction-aware cache create a distributed atomic transaction across Neo4j and Redis; it simply defers cache calls until after the Spring transaction commits.

### Post-Commit Application Events

You can publish an event inside the transaction and evict cache entries in a post-commit listener:

```java
public record PersonChangedEvent(
    String tenantId,
    String personCode
) {
}
```

Service:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonChangeEventService {
    private final PersonRepository repository;
    private final ApplicationEventPublisher events;

    public PersonChangeEventService(
            PersonRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String tenantId, String personCode, String newName) {
        Person person = repository.findById(personCode)
            .orElseThrow(() -> new PersonNotFoundException(personCode));
        person.setName(newName);
        repository.save(person);
        events.publishEvent(new PersonChangedEvent(tenantId, personCode));
    }
}
```

Listener:

```java
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class PersonCacheInvalidator {
    private final CacheManager cacheManager;

    public PersonCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPersonChanged(PersonChangedEvent event) {
        String key = event.tenantId() + ':' + event.personCode();
        cacheManager.getCache("personSummary").evict(key);
        cacheManager.getCache("personNeighborhood").evict(key);
    }
}
```

`@TransactionalEventListener` binds to the current transaction by default; `AFTER_COMMIT` executes only after a successful commit. Without an active transaction, the listener does not run unless `fallbackExecution` is enabled.

The listener should guard against null caches before calling `evict` if caches are configured dynamically. Application events only invalidate caches inside the local application context; multi-instance deployments need cross-instance event broadcasting or a shared cache.

## 12. Distributed Caches and Multiple Application Instances

Local caches like Caffeine reside inside each JVM's memory. If an application runs three instances:

```text
             Neo4j
               ^
       +-------+-------+
       |       |       |
     App A   App B   App C
       |       |       |
    Cache A Cache B Cache C
```

If App A mutates the graph and evicts only Cache A, Cache B and Cache C keep serving stale data. Two primary solutions exist:

- Use a distributed cache like Redis so all instances read and evict shared entries.
- Broadcast invalidation events over a message broker/pub-sub so every instance evicts its matching local entries.

Redis shares entries across nodes yet does not solve every consistency issue on its own. Configure TTL, serialization, tenant namespaces, and fallback behavior when the cache is unreachable. Pub/sub can drop notifications when consumers are offline or disconnected; keep TTL as a safety net and add replay mechanisms when strong consistency is needed.

## 13. Outbox Pattern to Prevent Lost Invalidation Events

When a graph change must reliably invalidate caches across multiple instances, publishing an in-memory application event alone may be insufficient. The application can write an outbox node in the same transaction as the graph update:

```cypher
MATCH (p:Person {code: $personCode})
SET p.name = $newName,
    p.updatedAt = datetime()
CREATE (:CacheInvalidationOutbox {
    eventId: $eventId,
    tenantId: $tenantId,
    aggregateType: 'Person',
    aggregateId: $personCode,
    eventType: 'PERSON_CHANGED',
    createdAt: datetime(),
    published: false
});
```

A worker polls unpublished outbox entries, publishes invalidation messages to Redis Pub/Sub or a message broker, and marks them published. Workers must handle duplicate deliveries safely using `eventId` in case a crash occurs after publishing but before marking complete.

The outbox guarantees the graph change and invalidation record commit atomically in one Neo4j transaction. Delivery semantics remain at-least-once; consumers must be idempotent. Avoid deleting outbox entries immediately upon publish without a retention and failure-observability policy.

## 14. Invalidation When the Graph Changes Outside SDN

Mutations can arrive from many sources:

- Repository `save`, `saveAll`, `delete`.
- `@Query` with `CREATE`, `SET`, `MERGE`, `DELETE`.
- `Neo4jClient` executing custom Cypher.
- Direct Neo4j Java Driver calls.
- Migration scripts or data synchronization jobs.
- Other services or applications sharing the database.

Cache annotations on a service only cover calls passing through that service. `BeforeBindCallback`, `AfterConvertCallback`, or `@DomainEvents` are not database triggers across external clients either. If a separate script or service modifies the graph, your service's cache will not know to evict automatically.

Align write paths in your architecture:

1. If all mutations flow through a command service, centralize invalidation there.
2. For custom Cypher writes, invoke the same invalidation/event logic once the query succeeds.
3. When multiple writers exist, share an outbox/event contract or appropriate change-data notification mechanism.
4. For migrations changing read semantics, evict affected namespaces/caches on rollout or bump projection versions.
5. Use TTL to bound staleness whenever a write path cannot emit invalidations immediately.

## 15. Race Condition Between Cache Fill and Invalidation

An easily overlooked scenario:

1. Request A misses the cache and begins reading the old graph.
2. Request B updates the node, commits, and evicts the cache key.
3. Request A finishes its stale read after B evicted, then writes the old result into the cache.
4. Subsequent requests keep receiving stale data until TTL expires.

This is a race between cache fill and invalidation. Transaction-aware eviction ensures eviction happens post-commit, but does not stop an in-flight older read from repopulating the cache afterward.

Ways to mitigate this risk:

- Use short TTLs for caches facing frequent concurrent writes.
- Include a version/generation in keys and increment it on graph changes.
- Store version/timestamp metadata in cached DTOs and only write to cache if still current.
- Use write locks or per-key single-flight loading when expensive misses occur.
- For strongly consistent data, read Neo4j directly or bypass caching for that query.

No single TTL suits all result types. Rarely changing profiles can be cached longer; permissions, order statuses, or relationship-sensitive outputs usually require short TTLs or no caching.

## 16. Caching Traversal and Shortest-Path Results

Traversal results depend on more than a single node. Example key:

```text
tenant : sourceCode : relationshipType : direction : maxDepth : filters
```

When a `KNOWS` relationship is added between two nodes, neighborhood results for both endpoints and many other source nodes may change. For shortest-path queries, one new edge can alter paths across numerous source/target pairs.

Three strategies exist:

| Strategy | Pros | Cons |
|---|---|---|
| Exact key eviction | Fewer cache misses | Must accurately know every query depending on the modified node/edge |
| Evict whole cache/tenant | Easy to prevent stale reads | Can trigger cache stampedes and spike Neo4j load |
| Generation/version namespace | Fast invalidation without enumerating old keys | Requires atomic version management; old keys occupy memory until TTL |

For broad neighborhoods or shortest paths, tenant- or graph-domain-scoped generations are usually easier to operate than tracking every impacted key. If the graph has independent partitions/domains, increment generations per partition to shrink the invalidation blast radius.

## 17. Cache Stampedes and Concurrent Reloads

When a key expires or is evicted, many concurrent requests can miss simultaneously and run the exact same graph query at once. This is a cache stampede.

Mitigate the risk by:

- Setting reasonable TTLs and cache sizes.
- Enabling synchronized per-key loading if supported by the cache provider.
- Using `@Cacheable(sync = true)` when the provider and implementation support proper synchronization semantics.
- Keeping fallback queries fast and capping concurrent queries.
- Proactively refreshing hot entries before TTL expiration when needed.

`sync = true` is a synchronization hint to the cache provider; do not assume it acts as a distributed lock across every provider. Verify your provider's documentation before relying on it across multiple instances.

## 18. Reactive Services and Caching

Reactive repositories return `Mono`/`Flux`; distinguish caching a Reactor publisher from an application cache shared across requests.

`Mono.cache()` caches the signals of a single publisher instance so later subscribers reuse its outcome. It does not create a globally keyed cache, per-tenant TTL, or graph-coupled invalidation. Never store one `Mono.cache()` in a service field and share it across different `personCode` values, as callers could receive each other's results.

In reactive applications, choose a cache provider with async/reactive support or build a dedicated cache abstraction returning `Mono<T>`. Keep cache lookups, database fallbacks, and cache writes inside the Reactor chain; never call `.block()` in WebFlux. Cache keys must still include tenant, query parameters, and projections just like imperative apps.

If using Spring Cache annotations with reactive return types, check your Spring Framework version and provider semantics. Support for `Mono`/`Flux`, materializing `Flux` into collections, and storing publishers has evolved across versions; do not assume every cache provider handles reactive streams identically. For large streams, avoid stuffing an entire `Flux` into one cache entry without bounding element counts.

Reactive invalidation must likewise occur after reactive transaction commit. Hook into reactive transaction events or chain invalidation after the transaction publisher completes, ensuring no eviction runs upon rollback. For distributed caches, use the same event/outbox patterns as imperative applications.

## 19. Policies for TTL, Sizing, and Null Values

Caches need operational boundaries:

| Attribute | Question to Answer |
|---|---|
| TTL | What is the maximum tolerable staleness? |
| Maximum size | How many entries/bytes may the cache retain? |
| Serialization | Are DTO schemas compatible across rolling deployments? |
| Null caching | Should "not found" results be cached, and for how long? |
| Eviction | Which entries are dropped when memory fills up? |
| Tenant namespace | Can caches be cleared or bounded per tenant? |
| Failure mode | If Redis/Caffeine fails, can requests fall back cleanly to Neo4j? |

Negative caching (caching missing results) cuts repeated lookups for nonexistent IDs, though TTLs should stay short. If the node is later created, the negative cache entry must be evicted or expire. Avoid caching arbitrary exceptions; only cache well-defined "not found" outcomes.

## 20. Measuring Cache Effectiveness

Measure effectiveness with metrics instead of enabling caching blindly. Useful metrics include:

- Hit rate and miss rate per cache name.
- Eviction/expiration counts and current entry counts.
- Neo4j query duration on cache misses.
- Service p50/p95/p99 latency before and after caching.
- Cache provider error and fallback rates.
- Pending or failed invalidation event counts.
- Age of cached items if storing timestamps/versions.

A high hit rate does not automatically mean the cache is correct. A key missing tenant or filter dimensions can achieve great hit rates while serving wrong data. Pair metrics with tenant isolation and freshness tests.

## 21. Testing Caching and Invalidation

A test suite should cover:

| Scenario | Action | Expected Outcome |
|---|---|---|
| Cache miss | First service call | Repository query runs; result is cached |
| Cache hit | Repeat call with same key | Query does not re-run |
| Different key | Call with another personCode | Separate cache entry used |
| Different tenant | Same personCode, different tenant | Each tenant receives its own data |
| Successful mutation | Update node, then query | Old entry evicted; fresh result loaded |
| Transaction rollback | Update, then throw exception | Cache holds no uncommitted value; deferred eviction skipped with transaction-aware cache |
| Relationship mutation | Add/delete edge | Related neighborhood/path caches invalidated |
| Custom Cypher | Write via `@Query`/`Neo4jClient` | Invalidation still fires via command/event path |
| External writer | Modify graph outside current service | Event/outbox or TTL refreshes cache |
| Multi-instance | Update on instance A, read on B | Shared cache or invalidation event prevents serving stale entry beyond policy |
| Cache-fill race | Concurrent stale read alongside update | Versioning/generation or freshness policy prevents lingering stale values |

You can pair `@Cacheable` with a mock/in-memory `CacheManager` in unit tests to verify interceptor wiring. To verify transaction semantics and Neo4j state, write integration tests against a real database or test container checking commits, rollbacks, and post-mutation graph data.

## 22. Common Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Cache serves another tenant's data | Key omits tenant/database identity | Add tenant namespace and test isolation |
| Neo4j updated but cache stays stale | Mutation ran via `@Query`, Driver, or a service skipping eviction | Standardize command paths and emit invalidation events |
| Cache holds uncommitted data | Cache populated before Neo4j transaction committed | Use transaction-aware cache or `AFTER_COMMIT` events |
| Cache evicted despite rollback | Eviction ran before transaction ended or advice ordering mismatched | Use transaction-aware cache or post-commit listeners |
| Neighborhood stays stale after adding relationship | Only modified node's key evicted, ignoring endpoints and dependent traversals | Evict by tenant/graph domain or generation |
| Redis updated but other instances remain stale | Local per-instance caches missed invalidation | Use distributed cache or pub/sub invalidation |
| Cache stampede on key expiration | Many requests reload the same key concurrently | Use single-flight/provider sync, TTL jitter, or proactive refresh |
| `@Cacheable` never triggers | Self-invocation or unproxied bean call | Invoke through Spring bean proxy and verify `@EnableCaching` |
| Unbounded cache memory growth | Missing TTL or maximum size | Configure expiration and capacity limits |
| `Mono.cache()` returns wrong data | Same publisher instance reused across distinct parameters | Key properly in an appropriate cache provider |
| Clearing whole cache causes load spike | `allEntries = true` on a large cache | Evict per key/tenant or via generation namespaces |

## 23. Workflow for Implementing Application Caching on a Graph

1. Pick read models that are expensive to compute and read repeatedly.
2. Use immutable DTOs/projections instead of caching partial entity graphs.
3. Design cache keys capturing tenant/database, query parameters, filters, and projections.
4. Configure provider, TTL, maximum size, serialization, and null policy.
5. Apply `@Cacheable` on query paths and measure hit/miss rates.
6. Inventory every node, relationship, and property each cache entry depends on.
7. Wire invalidation into every write path: repositories, `@Query`, `Neo4jClient`, Driver, and external jobs.
8. Defer cache puts/evicts until after commit using transaction-aware caches or `AFTER_COMMIT` events.
9. For multi-instance apps or external writers, use distributed caches, pub/sub, or a transactional outbox.
10. Handle fill races, stampedes, and generation versioning for multi-edge queries.
11. Test commits, rollbacks, relationship mutations, tenant isolation, and multi-instance invalidation.
12. Monitor freshness alongside hit rates; drop caching if invalidation cost outweighs its benefit.

## 24. Self-Check

1. How does an application result cache differ from Neo4j's page cache and query cache?
2. Why are DTO projections usually better suited for caching than entity graphs?
3. How do `@Cacheable`, `@CachePut`, and `@CacheEvict` differ in semantics?
4. Why must cache keys include tenant/database identity?
5. Which kinds of cached results can a single new relationship invalidate?
6. Why is `@CacheEvict` after method invocation not necessarily after database commit?
7. Which cache operations does `TransactionAwareCacheManagerProxy` defer, and what are its limits?
8. When should you use `@TransactionalEventListener(AFTER_COMMIT)`?
9. Why are single-JVM application events insufficient for multi-instance deployments?
10. What does a transactional outbox guarantee when emitting invalidation events?
11. How do generation keys reduce invalidation overhead for graph traversals?
12. How does a cache stampede differ from a cache-fill/invalidation race?
13. Why is `Mono.cache()` not a substitute for a keyed distributed application cache?
14. Which test cases prove a cache does not leak tenant data?

## References

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Spring Framework — Declarative Cache Annotations](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)
- [Spring Framework — Cache and Transaction Awareness](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Data Neo4j — Reference Documentation](https://docs.spring.io/spring-data/neo4j/reference/)
- [Neo4j Operations Manual — Page Cache](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/)
- [Neo4j Cypher Manual — Query Caches](https://neo4j.com/docs/cypher-manual/current/query-caches/)
- [Caffeine — User Guide](https://github.com/ben-manes/caffeine/wiki)
