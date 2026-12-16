# Caching Changing Data and Invalidation Conditions

A cache holds a copy of data or computation results to serve subsequent reads faster. Caching reduces latency, database load, and external service call costs. Yet source data can change while a copy is cached. If a cache continues returning stale values after data updates, the system can display wrong states, make decisions on outdated facts, or violate business rules.

Therefore, cache design is not merely picking storage and a lifetime. We must specify **which data is cached, what degree of freshness is acceptable, which changes invalidate the copy, and how processes coordinate on updates**. An *invalidation condition* is part of the data contract: when the condition occurs, the cache must evict, replace, or mark stale copies so future reads do not use them beyond defined policy.

In declarative programming, cache keys, lifetimes, refresh policies, and invalidation events can be declared via configuration or annotations. The cache engine handles storage, lookup, expiration, and eviction; the application remains responsible for defining consistency semantics suited to business data.

## 1. Caches hold copies of a data source

Suppose a service reads customer profiles from a database. A request might:

1. Look up the profile by `customerId`.
2. If found in cache, return the copy.
3. If missing, query the database.
4. Store the result in the cache.
5. Return data to the caller.

This flow is commonly called *cache-aside* or *lazy loading*:

```mermaid
flowchart TD
    A[Read customer request] --> B{Cache has key?}
    B -->|Yes| C[Return cached value]
    B -->|No| D[Read database]
    D --> E[Store in cache]
    E --> F[Return data]
```

The cache holds a copy of database data. When a customer changes their name or address, the cached copy may still contain old values. Without invalidation rules, subsequent reads can return outdated data.

### 1.1. A cache is not a source of truth

In most applications, the database or data-owning service is the *source of truth*. A cache is a copy reconstructible from that source. When cached data is lost, the application can reload it; when cached data is wrong, there must be a way to discard or refresh it.

Never let cache data accidentally become the sole source of truth. If a value exists only in cache with no recovery mechanism, the cache has effectively become primary storage and must be engineered with matching durability requirements.

### 1.2. Caching data vs. caching computed results

Caches can store:

- Records or DTOs read from databases.
- Aggregate query results.
- Expensive computation outputs.
- HTTP responses or UI fragments.
- Computed metadata, configuration, or access permissions.
- External service responses.

For computed results, invalidation must account for all source inputs participating in the calculation. If a revenue summary report depends on orders, refunds, and exchange rates, changes to any source can invalidate the cached output.

## 2. Freshness contracts: how much staleness is acceptable?

Before choosing a TTL or cache technology, define how fresh callers require data to be. Not all data demands absolute freshness; nor can all data tolerate staleness.

| Data type | Typical freshness fit | Risk if stale |
|---|---|---|
| Avatars, rarely changing public content | Can tolerate minutes or longer staleness | Displays outdated content |
| Product catalogs and descriptions | Business-dependent; TTL or event invalidation | Displayed prices or descriptions lag updates |
| Inventory and available seats | High freshness needed at confirmation step | Overselling or double-booking |
| Account balances and payment status | Authoritative read when deciding debits/charges | Wrong financial decisions |
| Access permissions and memberships | Fast invalidation needed; re-check on sensitive actions | Revoked permissions remain accepted |
| Summary reports | Delayed data acceptable if reporting timestamp is shown | Readers misinterpret reporting period |

A freshness contract should specify:

- Maximum staleness duration callers can tolerate?
- Must callers immediately see their own writes (*read-your-writes*)?
- Must all requests observe the same version?
- For critical operations, is re-verification against the primary source required?
- When cache is unavailable, does the system read the database, return an error, or serve last-known stale data?

Defining freshness by business semantics guides strategy selection. A 30-second TTL may suit catalogs, yet fail to protect inventory deductions or revoked permission checks.

## 3. Cache keys: identifying exactly what is stored

A cache key identifies a stored value. The key must include every factor that changes the cached result.

For example, product search results depend on:

- Tenant or data region.
- Search keywords.
- Category and status filters.
- Locale.
- Page number and page size.
- Role or visibility scope if results are filtered by permissions.

A key can be modeled as:

\[
K = f(tenant, query, filters, locale, page, visibilityScope)
\]

Omitting `tenant` risks sharing cache entries across tenants and leaking data. Omitting `locale` can return responses formatted in the wrong language. Omitting permission scope can expose admin-filtered results to regular users.

### 3.1. Keys must be stable and normalized

Equivalent inputs should produce equivalent keys per contract. For instance, if search queries are case-insensitive, normalize by trimming and lowercasing before building keys. Normalize only when business semantics genuinely treat forms as equivalent.

Avoid using default `toString()` on complex objects as keys because representations can be unstable or include irrelevant fields. Build structured keys, deterministic serialization, or hashes over normalized fields.

### 3.2. Avoid overly long keys or sensitive data in keys

Keys can be hashed from normalized parameters to reduce size. Never put passwords, access tokens, or sensitive personal data directly into keys. Keys often appear in metrics, logs, and cache administration tools.

### 3.3. Cache keys and schema versions

If cached data structures change across deployments, old entries can become incompatible with new code. Add a namespace/version to keys:

```text
customer-profile:v3:tenant-42:customer-1008
```

Incrementing the version prevents new code from misreading old entries. This is *cache namespace versioning*; old entries expire or get cleaned out by TTL/eviction policies.

## 4. Cache write and update strategies

Several patterns coordinate databases and caches, each producing different update orders and failure modes.

| Strategy | Write flow | Characteristics |
|---|---|---|
| Cache-aside | Write database; evict cache; reload on next read | Common, simple; races exist between write and reload |
| Read-through | App reads cache; cache loader loads source on miss | Loader centralized in cache layer |
| Write-through | Write via cache; cache updates source and entry per contract | Centralized write path; depends on cache provider |
| Write-behind/write-back | Write cache first, persist to source asynchronously | Fast, yet increases data loss risk and needs durable queue |
| Write-around | Write directly to source, bypassing cache | Avoids caching rarely re-read data; next read misses |

### 4.1. Cache-aside with post-write invalidation

A common pattern:

1. Write changes to database and commit.
2. Delete related cache keys.
3. Next read misses and loads the new version.

```java
public Customer updateCustomer(long id, UpdateCustomer command) {
    Customer updated = repository.update(id, command);
    cache.evict(customerKey(id));
    return updated;
}
```

This snippet illustrates the idea only. In production, ensure cache eviction occurs after commit. Evicting before commit lets concurrent requests reload stale data before rollback. If evicting post-commit fails because the process crashes beforehand, stale entries remain; use an outbox or retry mechanism if invalidation must be durable.

### 4.2. Write-through

With write-through, callers write through the cache abstraction, which updates both the source and entry. This can clarify the write path, yet check provider semantics: are database and cache writes genuinely atomic? If not, partial failure states still exist where one succeeds and the other fails.

The term write-through does not guarantee a distributed transaction between database and cache. Check the specific product's contract and test failures at each boundary.

### 4.3. Write-behind

Write-behind writes to cache first and flushes updates to the source later. It boosts throughput by batching writes, yet unpersisted updates can be lost if cache nodes or queues crash. Use this strategy only with strong durability, retries, ordering, deduplication, and reconciliation, and when business semantics tolerate persistence lag.

For balances, permissions, or critical records, never pick write-behind purely for performance without proven data-loss and recovery contracts.

## 5. Invalidation conditions: when does an entry become invalid?

Invalidation conditions specify events or changes making a cached entry no longer representative of source data.

Common conditions:

- Record updated or deleted.
- New record added affecting aggregate query results.
- Relationships between records changed.
- Access rights, roles, or memberships changed.
- Configuration or policies updated.
- Any dependency of a computed result changed.
- Schema version or calculation algorithm changed.
- Entry exceeded TTL or got evicted under memory pressure.
- External source event announced data changed.

### 5.1. Entity-level invalidation

If the cache key is `customer:{id}`, updating a customer can evict that exact key. This narrow scope is usually easy to manage.

### 5.2. Query-level or collection-level invalidation

A product listing page depends on many records. Adding or recategorizing one product affects multiple cache entries:

- Listing pages of the old category.
- Listing pages of the new category.
- Search results containing that product.
- Total product counters.
- Aggregated filters.

Deleting only `product:{id}` leaves query caches stale. Use group tags/indexes, collection versioning, invalidation events, or short TTLs matching the freshness contract.

### 5.3. Dependency-graph invalidation

An aggregated view can depend on multiple sources. For example, `customer-dashboard:{id}` depends on profile, orders, reward balance, and access policy. Model it explicitly:

```mermaid
flowchart TD
    A[Customer profile] --> E[Customer dashboard cache]
    B[Orders] --> E
    C[Reward balance] --> E
    D[Access policy] --> E
```

Whenever any source changes, the dashboard cache must be evicted or re-versioned. Dependency graphs prevent forgetting an upstream source that leaves cached views stale.

## 6. TTL and expiration

TTL (*time to live*) bounds how long an entry is considered valid from creation or refresh, per cache semantics.

TTL helps when:

- Invalidation events cannot be received from every write source.
- Data changes, yet brief staleness is tolerable.
- Sensitive data retention in cache must be capped.
- Entries should never stay unrefreshed indefinitely.

TTL cannot substitute for exact invalidation on critical data. If access is revoked while TTL is 30 minutes, the system may honor revoked permissions for 30 minutes unless immediate invalidation or authoritative re-checks exist.

### 6.1. Fixed TTL vs. sliding expiration

- **Fixed TTL:** expires a set duration after creation or refresh.
- **Sliding expiration:** each access can extend the entry's expiration.

Sliding expiration keeps hot items cached, yet entries under constant traffic can live indefinitely. It is unsuitable when maximum data age must be capped; combine absolute and sliding expiration when needed.

### 6.2. Jitter to prevent synchronized expiration

If millions of keys are cached with an identical 10-minute TTL, they can expire simultaneously and overwhelm the database. Adding small random jitter to TTL spreads out expiration times.

Jitter is an operational policy. When expiration enforces security or compliance rules, never extend mandatory deadlines solely to smooth load.

### 6.3. TTL per data category

Do not apply one blanket TTL across every cache. Public profiles, exchange rates, inventory, permissions, and reports have distinct freshness requirements. Group caches by semantics and document why each TTL is chosen.

## 7. Post-commit invalidation and transactional outbox

A common bug evicts cache before database commit:

1. Request A deletes the cache entry.
2. Request B hits a cache miss and loads stale data because A has not committed.
3. B writes stale data back into the cache.
4. A commits new data.
5. Cache continues serving stale data.

This is a race between invalidation and read-through. Evicting after commit reduces this risk, yet if the process crashes post-commit before eviction, invalidation can still be lost.

### 7.1. Recording invalidation events in the same transaction

Write an outbox event within the same transaction as source changes:

```sql
BEGIN;

UPDATE customer
SET display_name = :name
WHERE customer_id = :id;

INSERT INTO outbox(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CustomerUpdated', :id, :payload);

COMMIT;
```

A background publisher reads the outbox and sends `CustomerUpdated`. Consumers receive the event and evict related cache keys. If the process crashes after commit, the event remains in the outbox for retry.

### 7.2. Events may arrive duplicated or out of order

Outbox usually provides at-least-once delivery. Consumers must be idempotent; deleting the same key multiple times is generally safe, whereas applying payload-based cache updates requires version checks.

If event version 12 arrives before version 11, consumers must not overwrite the cache with older data. Store versions in cache entries and accept only newer versions, or emit invalidation-only events that delete entries so reads reload from the source of truth.

## 8. Race conditions during cache reads and writes

Even with post-commit eviction, a race remains:

1. Reader A queries the database and gets an old snapshot.
2. Writer B updates the database and commits.
3. Writer B evicts the cache.
4. Reader A populates the cache with its old snapshot after eviction.

The cache becomes stale again right after invalidation. Invalidation and cache population must coordinate when strict freshness is required.

### 8.1. Versioned cache entries

Attach a monotonic version or revision to source data. Readers may populate the cache only if the read version matches the current version.

```text
cache entry:
  key = customer:42
  version = 18
  value = {...}
```

When a writer updates, the version increments to 19. If a slow reader later tries to write version 18, the cache layer rejects it because 18 is lower than the current version.

Versions must increment monotonically and be checked atomically. If version markers and cached values live in uncoordinated stores, the version check itself can race.

### 8.2. Delete-then-fill and tombstones

Upon evicting a key, a temporary marker/tombstone can hold the minimum known valid version. Readers holding older versions cannot repopulate the entry. Tombstones need TTLs and cleanup policies; purging markers too soon reopens the race window.

### 8.3. Read-your-writes

After callers mutate data, they typically expect their next read to reflect their own update. Return committed objects directly, update the cache with the new version, or bypass cache briefly. Choose based on consistency needs and cache topology.

## 9. Cache stampedes and expiration traffic spikes

When a hot key expires, many concurrent requests can miss simultaneously and slam the database. This is a *cache stampede* or *thundering herd*.

Common mitigations:

- **Single-flight/request coalescing:** only one request loads data per key; others await the same result.
- **Distributed lock:** one process acts as loader across shared instances.
- **Refresh-ahead:** refresh before expiration.
- **Stale-while-revalidate:** serve bounded stale data while one request refreshes asynchronously.
- **TTL jitter:** stagger expiration times.
- **Backoff and concurrency limits:** protect degraded upstream sources from traffic floods.

### 9.1. In-process single-flight

A map of in-flight futures lets requests within one JVM share a single load. However, it does not coordinate across multiple pods. With distributed caches or multi-instance services sharing a database, broader coordination or bounded multi-loader concurrency is needed.

### 9.2. Conditional stale-while-revalidate

Serve stale responses only when permitted by the freshness contract. For permissions, balances, or inventory confirmation, serving stale data during refresh is hazardous. For public content or non-critical dashboards, seconds of staleness may be an acceptable trade-off.

## 10. Negative caching and missing records

Caches store not only hits. They can also cache "not found" outcomes (*negative caching*) to prevent repeated database hits for non-existent IDs.

For example, `customer:999` returns not found. Without caching, bots or clients could hammer the database repeatedly.

Negative caches need short TTLs or invalidation upon new record creation. Keeping `NOT_FOUND` too long causes newly registered customers to appear non-existent.

Clearly distinguish:

- Data does not exist.
- Data source is temporarily unavailable.
- Caller lacks permission to view data.
- Result not yet loaded / cache miss.

Never cache transient errors as "not found" if doing so masks source outages.

## 11. Invalidation by tags, namespaces, and versions

When one mutation affects many cache keys, enumerating and deleting every key can be costly or impossible.

### 11.1. Tag-based invalidation

Cache entries can carry tags like `category:books`, `tenant:42`, or `customer:42`. When a category updates, the system evicts or invalidates all entries carrying that tag.

Not all cache providers support tags natively. Maintaining a key-to-tag index requires synchronized updates and cleanup; otherwise tag invalidation can miss entries.

### 11.2. Namespace versioning

Instead of bulk key deletion, store a namespace version:

```text
catalog:version = 27
catalog:v27:category:books:page:1
```

When the catalog changes, increment version to 28. New keys query the new namespace and ignore v27 entries. This makes invalidation instantaneous, though old entries still occupy memory until TTL/eviction clears them.

### 11.3. Entity-level versioning

An entity can maintain a `revision` incremented on each update. Cache keys include the revision or entries carry it, allowing callers to verify whether a cached copy matches a known version.

Versioning helps when requests compare freshness, at the cost of extra version management and old key buildup. Define cleanup and version-handling policies during data imports/restores.

## 12. Local cache vs. distributed cache

Caches can live in each process's memory or in a shared cluster.

| Attribute | Local/in-process cache | Distributed cache |
|---|---|---|
| Latency | Very low, no network hop | Higher due to network and serialization |
| Sharing across instances | Not shared automatically | Shared across instances |
| Invalidation | Must broadcast to every instance to stay synced | Shared entries can be deleted, though replica/client caches need attention |
| Capacity | Bounded by process heap | Scales independently |
| Failure mode | Lost on process restart | Depends on cluster, network, persistence, and eviction |
| Consistency | Easily diverges across instances | Must account for replication, failover, and client-side caching |

### 12.1. Two-tier caching

Applications may combine L1 local cache and L2 distributed cache. On writes, invalidate both tiers or use versions/events so L1 does not retain stale data after L2 updates.

If instances keep L1 caches without broadcast invalidation, TTL approximates the upper bound of staleness per policy. For sensitive data, skip L1 or bypass caching on critical decision paths.

### 12.2. Eviction is not business invalidation

Eviction removes entries due to memory limits or replacement policies like LRU/LFU. Invalidation removes entries because source data changed or became invalid. Both cause cache misses, yet their causes and correctness guarantees differ.

Unexpected eviction mainly adds read load; missed invalidation serves incorrect data. Never treat eventual cache eviction as a sufficient invalidation strategy if freshness contracts are shorter than TTL or entries can linger.

## 13. Caching and authorization: stale data can become a security flaw

If results are cached by `userId` while permissions also depend on tenant, role, resource ownership, or policy version, keys may lack sufficient context. A response built for a privileged user could be served to another user if keys omit visibility scope.

Rules to verify:

- Do keys include tenant and visibility scope?
- When roles or memberships are revoked, which caches are invalidated?
- Must authorization be re-checked before returning cached payloads?
- Do cached responses hold private fields or role-masked attributes?
- Can shared data be cached raw and filtered by permissions afterward?

For sensitive operations, caches should not act as the sole authorization authority. Policies can be cached briefly, paired with rapid invalidation or authoritative checks when executing actions.

## 14. HTTP caching and validators

HTTP supports caching in browsers, proxies, and CDNs. Common headers:

- `Cache-Control: max-age=...` specifies how long responses remain fresh.
- `ETag` supplies a validator representing content version.
- `Last-Modified` indicates when content changed.
- `If-None-Match` and `If-Modified-Since` let clients ask whether representations changed.
- `Vary` tells caches which request headers affect representations and must differentiate cache keys.

Example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "product-list-v18"
Vary: Accept-Language
Content-Type: application/json
```

Clients can send `If-None-Match` on follow-up requests. If unchanged, the server replies `304 Not Modified`, letting the client reuse its cached copy.

### 14.1. Private vs. public caches

User-specific responses require matching policies, typically `private` or `no-store`. Never mark responses containing personal data or permission-gated content as `public` if CDNs might share them across users.

### 14.2. `Vary` is part of the cache key

If content varies by `Accept-Language` without `Vary: Accept-Language` where needed, intermediate caches can serve the wrong language. Every header or context shaping the representation must factor into cache keys or be guarded by appropriate policies.

## 15. Spring Cache: declaring caching and invalidation via annotations

Spring's Cache abstraction lets applications declare caching behavior with annotations while a cache provider manages storage.

```java
@Service
public class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "customers", key = "#customerId")
    public CustomerView findCustomer(long customerId) {
        return repository.findViewById(customerId)
            .orElseThrow(() -> new CustomerNotFoundException(customerId));
    }

    @CacheEvict(cacheNames = "customers", key = "#customerId")
    public void updateCustomer(long customerId, UpdateCustomer command) {
        repository.update(customerId, command);
    }
}
```

`@Cacheable` can return cached values when keys exist. `@CacheEvict` removes entries after method execution per configuration semantics. This simplified snippet omits database transaction commits; with transactions, ensure invalidation runs after commit if entries must not be evicted before source updates persist.

### 15.1. `beforeInvocation`

`@CacheEvict` has a `beforeInvocation` attribute. When `true`, eviction occurs before invoking the method; if the method fails, the entry is still gone. By default, eviction occurs after successful method completion via interceptors. However, "method return" does not always mean the database transaction committed if transaction and cache interceptors are ordered differently.

When post-commit invalidation is required, verify advisor/interceptor ordering and consider `AFTER_COMMIT` transaction events or an outbox. Never infer interceptor order purely from annotation source order.

### 15.2. Self-invocation and proxies

Spring Cache typically relies on proxies. One method calling another `@Cacheable` method on the same instance bypasses the proxy and skips caching. Likewise, directly instantiating with `new` bypasses cache interceptors. Test through container-managed beans or separate cache boundaries into distinct beans.

### 15.3. Cache providers and configuration

Annotations do not create a cache cluster. Applications require a cache manager/provider such as Caffeine, Redis, or others configured with TTL, max size, serialization, key strategies, and failure behaviors. Providers vary in expiration, eviction, atomic operation, and replication semantics.

### 15.4. `condition`, `unless`, and `sync`

`@Cacheable` supports `condition` to decide before execution whether to cache, and `unless` evaluated post-execution to decide whether to store results. Example:

```java
@Cacheable(
    cacheNames = "public-products",
    key = "#productId",
    condition = "#productId > 0",
    unless = "#result == null"
)
public ProductView findPublicProduct(long productId) {
    return repository.findPublicView(productId).orElse(null);
}
```

`condition` and `unless` prevent caching invalid inputs or null results. Watch out for negative caching: if you intend to cache non-existent results, define an explicit result representation and TTL/invalidation rather than inadvertently excluding it via `unless`.

`sync = true` can ask the provider/framework to synchronize so only one computation runs per key across concurrent requests. Synchronization scope, limits, and support depend on the provider; never assume it acts as a cross-instance distributed lock.

`@CachePut` always executes the method and updates the cache with its return value, unlike `@Cacheable`, which skips execution on hits. `@Caching` groups multiple cache operations on one method; `@CacheEvict(allEntries = true)` clears all entries in a cache name. Use these deliberately, as clearing an entire cache can trigger stampedes on subsequent requests.

## 16. Cache invalidation is a side effect that must be designed

Deleting or refreshing a cache is a side effect of write operations. It can fail, duplicate, or arrive out of order. Thus, invalidation needs explicit contracts and observability.

Profile update example:

```mermaid
sequenceDiagram
    participant API
    participant DB
    participant Outbox
    participant Publisher
    participant Cache
    API->>DB: UPDATE customer
    API->>Outbox: INSERT CustomerUpdated
    API->>DB: COMMIT
    Publisher->>Outbox: Read pending event
    Publisher->>Cache: Evict customer key
    Publisher->>Outbox: Mark delivered
```

If the publisher crashes after evicting before marking delivered, the event can be reprocessed. Repeated eviction must be safe. If the publisher marks delivered before deleting the cache and crashes, invalidation is lost; thus ordering and acknowledgement semantics are crucial.

For event-driven invalidation, prefer idempotent actions like key deletion, or attach versions so consumers discard stale events. Monitor pending event counts and ages to detect potential cache staleness.

## 17. Failure modes and fallbacks when caches are unavailable

A cache is an operational dependency. When caches time out or clusters fail, applications need clear policies:

- **Fail open:** bypass cache and read primary source.
- **Fail closed:** return an error because freshness or policy cannot be guaranteed.
- **Serve stale:** return last-known stale copy within acceptable bounds.
- **Controlled degradation:** cap concurrency or rate to protect databases when bypassing cache.

No single policy fits all data. Public product caches can fail open or serve stale; permission or financial status caches may need to fail closed or read authoritative sources.

### 17.1. Preventing cache outages from overloading databases

If a cache goes down, all traffic can hit the database directly. Add circuit breakers, concurrency limits, rate limits, request coalescing, or bounded fallbacks. Simply skipping the cache can turn a cache outage into a system-wide outage.

### 17.2. Never cache source errors as valid data

If the database times out, never store an empty object or fake `NOT_FOUND` to avoid retries. Distinguish load errors from valid outcomes. When negative caching is needed, cache only confirmed not-found outcomes with suitable TTLs/invalidation.

## 18. Testing caches and invalidation conditions

Cache tests must verify both returned values and when entries are dropped or replaced.

| Scenario | What to verify |
|---|---|
| Cache miss | Loader reads source and stores right key/value |
| Cache hit | Source is not re-queried while entry is valid |
| Entity update | Corresponding key is invalidated or updated |
| Entity delete | Cache stops returning deleted entity |
| Collection addition | Related query caches are invalidated/versioned |
| TTL expiration | Entry is no longer treated as fresh |
| Negative cache | Creating a new record invalidates not-found entry |
| Concurrent misses | Single-flight works or duplicate loads stay bounded |
| Slow reader refills after invalidation | Version/tombstone prevents stale refill if required |
| Duplicate invalidation events | Consumer is idempotent |
| Out-of-order events | Versions prevent overwriting newer data with older data |
| Cache cluster unavailable | Fallback protects source and meets freshness contract |
| Different tenants/roles | Entries are never shared outside permitted scope |
| New schema deployment | Namespace/version prevents incompatible deserialization |

### 18.1. Testing TTL with controllable clocks

Avoid long `sleep` calls in unit tests. If the cache abstraction or application allows injecting a `Clock`/ticker, advance fake time to expiration. For concrete providers, write integration tests verifying actual expiration semantics.

### 18.2. Testing race conditions with synchronization

Use latches/barriers to pause a reader holding an old snapshot, let a writer commit and invalidate, and then let the reader attempt cache writes. Verify versions/tombstones or chosen policies stop stale entries from becoming active.

### 18.3. Multi-instance testing

Local caches can work properly in a single JVM while diverging across instances. Integration tests should simulate two cache clients or two service instances reading/writing, receiving invalidation events, and handling duplicates.

### 18.4. Fault injection for invalidation

Actively halt the publisher after database commit, time out cache backends, crash consumers post-processing before ACK, and deliver events out of order. After recovery, confirm outbox retries, consumers avoid duplicate effects, and staleness stays within the freshness contract. For non-critical caches, verify source fallback; for authorization or financial caches, verify the system rejects or re-queries authoritative sources per policy.

## 19. Observing caches in production

A fast cache serving wrong data is not a good cache. Monitor both performance and correctness signals.

Useful metrics:

- Hit rate and miss rate by cache name.
- Load latency and load failure rate.
- Eviction and expiration counts.
- Cache size, memory usage, and entry counts.
- Estimated staleness or entry age.
- Invalidation event lag and pending event counts.
- Duplicate loader executions for the same key.
- Cache backend timeouts, connection errors, and retries.
- Rate of requests bypassing cache or serving stale.

High hit rates do not prove freshness. If invalidation breaks, a cache can hit 99% while returning wrong data. For critical caches, store `loadedAt`, source version, or event version to monitor age and freshness.

Never put raw cache keys containing personal data into metric labels, which creates high cardinality and leaks information. Use cache names, operation types, or normalized key groups.

## 20. Checklist for designing caches over changing data

1. What is the data's source of truth?
2. How long can callers tolerate stale data?
3. Are read-your-writes or strong consistency required on critical operations?
4. Do cache keys include tenant, locale, filters, permissions, and every factor affecting output?
5. Is the cache storing entities, collections, query results, or aggregated outputs?
6. Which changes invalidate entries: updates, deletes, creates, relations, policies, or upstream dependencies?
7. Can invalidation target exact keys, tags, namespace versions, or events?
8. Is TTL a staleness bound or merely memory cleanup?
9. Are database writes and invalidation ordered properly post-commit?
10. Could races allow slow readers to refill stale cache after invalidation?
11. Are versions, revisions, or tombstones needed to prevent stale refills?
12. Are cache stampedes mitigated via single-flight, locks, refresh-ahead, or stale-while-revalidate?
13. Do negative caches have TTLs and invalidation when new records are created?
14. Are local and distributed cache invalidations synchronized?
15. Are invalidation events idempotent, version-aware, and retryable?
16. On cache failure, does the system fail open, fail closed, serve stale, or degrade gracefully?
17. Could the cache leak data across tenants or roles?
18. Have TTLs, updates/deletes, duplicate/out-of-order events, races, and multi-instance behavior been tested?
19. Do metrics track freshness and invalidation lag alongside hit rates?

Caching cuts read costs by holding copies, yet every copy introduces extra state to manage. Cache keys bound data scope; freshness contracts set tolerable staleness; invalidation conditions specify when copies expire; TTLs limit age; versions and events handle concurrent changes; and tests plus metrics verify operational policy. When these rules are explicit, caching becomes a controllable optimization rather than an unexplainable source of stale data.
