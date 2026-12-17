# Designing Per-Tenant Caches and Preventing Shared-Budget Exhaustion

## Why Do Shared Caches Need Per-Tenant Bounds?

In multi-tenant applications, multiple customers share heap, direct memory, CPU, and caches. Caches reduce database queries or downstream calls, yet one tenant may generate many keys, store large values, or drive unusually hot traffic. If a cache only enforces a single global limit, a heavy tenant can consume most of the capacity and evict other tenants' data.

The risks are two-fold:

- **Noisy neighbor**: one tenant dominates cache memory, degrading other tenants' hit rates and driving up database load.
- **Data isolation failure**: keys omit tenant scope or the cache shares values tied to authorization context, allowing tenant A's data to be returned to tenant B.

Good design protects both correctness and capacity. Tenant identity must be reliably verified; keys must isolate data scopes; caches must have global memory budgets and per-tenant quotas; admission/eviction must be fair; metrics must reveal which tenants hold capacity.

## 1. Distinguish Cache Data Isolation from Cache Capacity Isolation

These two requirements are related, but do not replace each other:

| Requirement | Question | Primary mechanism |
|---|---|---|
| Data isolation | Can tenant B mistakenly read tenant A's value? | Tenant-aware keys, authorization scopes, proper namespace invalidation |
| Capacity isolation | Can one tenant monopolize the cache? | Per-tenant quotas, global budget, fair admission/eviction |
| Workload isolation | Can one tenant overload cache CPU/loaders? | Per-tenant concurrency, rate limits, single-flight, and load shedding |
| Lifecycle isolation | Is deleted tenant data still retained? | Invalidation, TTL, cleanup, and retention policies |

Adding `tenantId` to keys alone does not bound memory. Setting a global `maximumWeight` alone does not prevent one tenant from consuming nearly the entire budget. These layers must be combined.

## 2. Identify Tenant Identity Reliably

The tenant ID used for keys and quotas must come from verified authentication/authorization context—never directly from arbitrary query parameters, request headers, or unvalidated payloads.

Processing flow should be:

1. Authenticate the caller.
2. Determine which tenants the caller is authorized to access.
3. Construct an immutable tenant context for the request.
4. Pass that context to the cache service.
5. The cache service builds the key and enforces quotas for that tenant.

Never let callers pass an arbitrary `tenantId` to read the cache. If a user has access to multiple tenants, the authorization layer must resolve the selected tenant and verify permissions before cache lookup.

### 2.1. Tenant scope in cache keys

A cache key must include every factor that changes the result:

\[
K=(tenantId, namespace, resourceId, version, locale, authorizationScope)
\]

Not every cache needs all of these components. Include only dimensions that genuinely affect the value; however, omitting tenant or permission scope can cause the cache to return data to the wrong user.

Example:

    record ProductCacheKey(
            String tenantId,
            String productId,
            String locale,
            long catalogVersion) {}

If product data is strictly public and identical across tenants, an intentional shared namespace may be used. If pricing, inventory, discounts, or visibility depend on tenant, the tenant must be in the key or in a controlled separate namespace.

### 2.2. Avoid key collisions from arbitrary string concatenation

Do not construct keys with unescaped/undelimited concatenation such as `tenant + productId`. Different pairs of values can produce the exact same string. Use record/value objects with clear equality semantics or length-prefixed/canonical encodings.

Never use raw user input as unbounded cache namespaces. Cap key length, normalize formats, and avoid creating millions of namespaces from arbitrary values.

## 3. Establishing a Global Memory Budget

Caches are part of the runtime budget and must never consume the entire heap or container memory. Before choosing cache limits, subtract budgets for:

- Heap for requests, domain objects, and frameworks.
- Thread stacks, queues, and in-flight tasks.
- Direct buffers, TLS/network buffers, and native memory.
- Connection pools, metadata, and observability.
- GC headroom, startup bursts, and traffic fluctuations.

For example, a process with a 4 GiB max heap cannot give 4 GiB to caches. If 1 GiB is allocated to caches, the remainder must still suffice for workloads and other object allocations.

### 3.1. Count limits and weight limits

Entry count limits (**maximumSize**) fit when values are relatively uniform in size. If one entry can be 1 KiB while another is 10 MiB, count limits fail to reflect actual memory.

For variable-sized values, use approximate weight:

\[
W_{cache}=\sum_{e\in entries}weight(e)
\]

Weight can estimate payload bytes, element counts, or measured memory cost. It does not necessarily equal exact retained heap size due to object headers, map nodes, keys, references, alignment, and cache metadata.

### 3.2. Caffeine example bounding global weight

    Cache<ProductCacheKey, ProductView> cache = Caffeine.newBuilder()
            .maximumWeight(512L * 1024) // 512 MiB if one weight unit is 1 KiB
            .weigher((ProductCacheKey key, ProductView value) ->
                    Math.max(1, value.estimatedWeightKiB()))
            .recordStats()
            .build();

This example sets a 512 MiB global weight cap via an application estimator where one weight unit represents 1 KiB. Caffeine's `Weigher` returns `int` per entry, while `maximumWeight` takes a `long` total cap. **`maximumWeight`** is a cache-wide guardrail; Caffeine does not inherently understand tenants or enforce per-tenant quotas. A tenant-aware admission layer is required to stop noisy neighbors.

`estimatedWeightKiB()` must return a positive weight within the `int` range; if a value exceeds maximum entry weight, reject it before inserting into the cache. Weight is an estimate in KiB, not an exact heap measurement, and does not replace heap profiling.

### 3.3. Reserve headroom and cap oversized entries

A single entry can approach the entire cache budget. Set a dedicated **`maxEntryWeight`** to reject oversized values or store them in object storage instead of the heap cache.

When using `maximumWeight`, every entry must have a positive weight within application-permitted bounds. Include keys and metadata in estimates, while keeping headroom for evictions/callbacks and transient allocations during entry replacement.

## 4. Allocating Per-Tenant Quotas

### 4.1. Hard quotas and soft quotas

Each tenant can have:

- **Hard quota**: maximum weight the tenant may never exceed.
- **Soft quota**: target capacity; the tenant can borrow shared headroom when spare capacity exists.
- **Minimum/reserved capacity**: capacity guaranteed for critical tenants or SLO-backed workloads.
- **Admission policy**: decides whether to cache new entries or bypass the cache when quota is full.

For example, a 1,000 MiB global cache budget. Tenant A has a 300 MiB hard cap, B has 200 MiB, C has 100 MiB; the remaining 400 MiB is shared headroom. Hard caps do not necessarily have to sum to the global budget, yet all active reservations must always stay under the global cap.

### 4.2. Weight-based quotas, not just key count

A tenant with 1,000 tiny keys does not necessarily cost more than a tenant with 10 huge values. Quotas should rely on estimated weight or actual bytes where possible.

You can add an entry-count limit as well to prevent excessive key cardinality even when weights are small. For example, each tenant gets both **maxWeight=100 MiB** and **maxEntries=100_000**.

### 4.3. New tenants and low-activity tenants

Avoid pre-allocating full quotas immediately on tenant creation if the tenant has no workload yet. Use dynamic soft quotas that allocate capacity on demand and reclaim gradually when idle. However, if a tenant has warm-cache SLOs, reserved capacity may be warranted.

Never allow tenants to spawn unbounded cache instances or partitions. Tenant registries need bounded lifecycles; long-inactive tenants must release cache metadata and reservations.

## 5. Deployment Models for Per-Tenant Caches

### 5.1. Single shared cache with tenant-aware keys

All tenants share one cache object; keys carry tenant ID. Pros: low overhead, easy global eviction, and one place to measure total weight.

Cons: cache-wide eviction policies are not inherently fair across tenants. A high-traffic tenant can generate many entries and push out other tenants' entries unless an admission/quota layer prevents it.

### 5.2. Separate cache per tenant

Each tenant gets its own cache instance with its own `maximumWeight`. This expresses per-tenant caps cleanly and isolates eviction within each tenant.

Cons: cache instances, schedulers, stats, and metadata scale with tenants. If tenant count is high or unbounded, cache registry overhead can become a problem. Total quotas across caches must also be coordinated under the global budget.

### 5.3. Partitioning/sharding by tenant group

Group tenants into a fixed number of partitions. Each partition has a cache and weight cap; tenant-aware admission still tracks per-tenant quotas inside the partition.

Pros: bounds cache instance count. Cons: tenants in the same shard can compete for shard capacity if only an aggregate quota exists. Per-tenant accounting or controlled hashing/placement is still needed.

### 5.4. Choosing a model

| Model | Suitable when | Main risk |
|---|---|---|
| Shared cache + tenant key + admission | Many tenants, want low object overhead | Requires separate quota/fairness layer |
| Cache per tenant | Bounded tenant count, distinct quotas | Many cache instances and harder global budget coordination |
| Partitioned cache | Many tenants, need bounded shard count | Co-located tenants can still noisy-neighbor |

No single model fits every system. Choose based on tenant count, value sizes, workload skew, SLOs, eviction behavior, and metadata overhead.

## 6. Admission Control: Deciding Which Entries Are Cached

When a tenant hits quota, the cache need not blindly insert and hope global eviction stays fair. Admission control can decline storing the new entry while still returning the freshly fetched source-of-truth result to the caller.

Recommended flow:

1. Resolve tenant from authenticated context.
2. Compute key and estimated weight before inserting.
3. Reject entries exceeding `maxEntryWeight`.
4. Atomically check tenant hard quota and global budget.
5. If capacity suffices, reserve weight and publish the entry.
6. Otherwise, evict eligible tenant entries per policy or bypass the cache.
7. When an entry is removed/replaced/expired, release the reservation exactly once.
8. Monitor rejected admissions, evictions, and reservation drift.

### 6.1. Never reserve with non-atomic check-then-act

Logic like **`if (used + weight <= quota) { used += weight; }`** is unsafe under concurrent threads without synchronization. Two requests can both observe available capacity and insert together, exceeding quota.

Reservations must be atomic via locks, CAS loops, or coordinator transactions. Count reservations pending publication so concurrent requests cannot overcommit.

### 6.2. Pseudocode for weighted reservation

    reserve(tenant, key, newWeight):
        reject if newWeight <= 0 or newWeight > maxEntryWeight
        lock budget coordinator
            old = accounting[key]
            delta = newWeight - old.weight if old exists else newWeight
            if tenant.used + delta > tenant.hardQuota:
                try evict eligible entries owned by tenant
            if global.used + delta > global.limit:
                try fair eviction from tenants above reserved floor
            if either limit still exceeded:
                unlock and reject cache admission
            reserve delta for tenant and global
            replace accounting[key] with new reservation generation
        unlock
        publish cache entry
        if publish fails or entry is immediately removed:
            release reservation for that generation

This is a skeleton algorithm; real implementations must handle races across publish, replace, and removal callbacks. Reservations should carry generations/tokens so old callbacks never mistakenly release a newer entry's weight for the same key.

### 6.3. Handling replacements and removal callbacks

When replacing a value under the same key, old and new accounting must adjust as one logical step. Never add the entire new weight while forgetting to subtract old weight; nor let an old value's removal callback subtract the newer reservation.

A safe approach gives each entry its own reservation token; release succeeds at most once for that exact token/generation. If the cache emits removal notifications asynchronously, accounting may temporarily hold old weight slightly longer and reject admissions conservatively; that is safer than releasing prematurely and overcommitting.

If strict byte-level quotas are required, the coordinator must be the source of truth for reservations. Cache **`maximumWeight`** serves as an additional guardrail, not a replacement for the coordinator, since caches evict according to their own policies.

## 7. Fair Eviction and Preventing Noisy Neighbors

Global eviction typically optimizes overall hit rate, not fairness across tenants. High-traffic tenants can steadily push low-activity tenants' entries out.

Combinable policies:

- Evict first from tenants exceeding soft quotas.
- Protect reserved floors for SLO-backed tenants.
- Cap max share so large tenants cannot occupy nearly the entire global budget.
- Use per-tenant LRU/LFU or admission frequencies within partitions.
- Keep a shared pool so low-load tenants can borrow unused capacity.
- Apply service-tier priorities/weights with upper bounds.

Avoid locking up huge reserved capacity for idle tenants, which lowers global utilization. Allow borrowing from shared headroom while reclaiming gradually when other tenants need space.

### 7.1. Evicting by share rather than age alone

One option identifies which tenant exceeds its fair share first, then picks a victim within that tenant using LRU/LFU. This preserves intra-tenant locality while protecting shared capacity.

When all tenants sit below quota yet the global budget is full, use a global policy or shared-headroom victim selection. Define explicit priority ordering so no tenant suffers indefinite starvation.

### 7.2. Admission frequency and scan pollution

A batch scan may read millions of keys once and evict frequently used data. Admission policies can require keys to demonstrate frequency/hit evidence before claiming cache space, or bypass caching for scan/export workloads.

Separate cacheable reads from streaming/exports. Avoid caching large payloads, one-off data, or tenant-specific items whose retention cost outweighs hit-rate gains.

## 8. TTL, TTI, and Spreading Expiration Times

TTL bounds maximum age since write; TTI bounds idle duration without access. TTL expires stale data automatically; TTI reclaims unused data. Neither replaces invalidation when data changes, nor guarantees memory reclamation at the exact millisecond of expiry.

### 8.1. TTL vs. max weight

TTL controls freshness/lifetime; max weight controls capacity. Long-TTL entries still face eviction when the cache fills. Short-TTL entries can still cause memory spikes if insertion rate outpaces expiration/cleanup.

### 8.2. TTL jitter

If millions of entries are populated in one wave with an exact 10-minute TTL, they can expire almost simultaneously and spike load on databases/downstreams. Add jitter:

\[
TTL_{effective}=TTL_{base}-U(0,j),\quad 0<j<TTL_{base}
\]

Where `U` is a random value in the jitter range; subtracting spreads expirations evenly without exceeding the original freshness deadline. Do not apply jitter if business rules require an exact expiration timestamp; use proactive refresh/invalidation instead.

### 8.3. Stale-while-revalidate

For data allowing brief staleness, you may serve old values within a window while refreshing in the background. Bound refresh concurrency per tenant/key and prevent multiple requests from triggering duplicate loads.

Never serve stale data for authorization, entitlements, balances, security state, or data where staleness causes severe business errors.

## 9. Cache Stampedes and Per-Tenant Single-Flight

Cache misses on hot keys can send hundreds of concurrent queries to the database. Single-flight coalesces same-key requests so only one loader runs while remaining requests await the shared result.

Single-flight keys must include tenant scope. Omitting tenant lets tenant B's request await tenant A's future and receive the wrong value. Loaders must also run with the authenticated tenant context.

Limit concurrent loaders per tenant and globally. If the source of truth slows down, never let future maps or pending queues grow unbounded; enforce timeouts, cancellation, and entry cleanup when loaders finish.

### 9.1. Negative caching

Caching "does not exist" results reduces repeated queries, yet requires short TTLs and invalidation when resources are created. Negative caches also consume quota and can be abused by sending random keys.

Cap max entry count/weight, rate-limit new keys, and allow negative caching only on permitted namespaces. Never cache transient errors like database timeouts as "not found".

## 10. Invalidation and Tenant Lifecycle

When a tenant is disabled, deletes data, or changes permissions, caches need a clear invalidation workflow:

1. Block new requests or update authorization state.
2. Invalidate relevant namespaces/keys.
3. Cancel in-flight refresh tasks/single-flight loads if no longer valid.
4. Release reservations and tenant metadata after entries are removed.
5. Confirm no stale values can be served from replicas/local caches.

TTL is only a final backstop, never the sole mechanism for purging sensitive data immediately when a tenant loses access.

When using local caches across multiple application replicas, invalidation must propagate to all replicas or versioned keys must render old entries unreachable. Invalidation events must be idempotent with retries and monitoring.

## 11. Caffeine Example with Tenant-Aware Keys and Global Weight

The following example illustrates a shared cache with tenant-scoped keys and a global weight cap:

    record TenantProductKey(String tenantId, String productId, String locale) {}

    Cache<TenantProductKey, ProductView> cache = Caffeine.newBuilder()
            .maximumWeight(512L * 1024 * 1024)
            .weigher((TenantProductKey key, ProductView value) ->
                    Math.max(1, value.estimatedBytes()))
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();

    ProductView findProduct(TenantContext tenant, String productId, String locale) {
        TenantProductKey key = new TenantProductKey(
                tenant.verifiedTenantId(), productId, locale);
        return cache.get(key, ignored -> loadProduct(tenant, productId, locale));
    }

`TenantContext.verifiedTenantId()` represents an API returning the verified tenant; never take arbitrary tenant IDs from requests. `cache.get(key, loader)` supports atomic per-key loading per Caffeine semantics, yet does not bound distinct-key loaders for the same tenant.

This example protects only namespacing and global weight. To stop one tenant from consuming the shared budget, add a tenant-aware admission/quota coordinator before publishing values, or use partitions with per-tenant `maximumWeight` and a global allocator.

### 11.1. Per-tenant cache configuration when tenant count is finite

If tenant count is controlled and relatively small, you can maintain separate caches per tenant with dedicated `maximumWeight`. Total quotas must be enforced by an allocator:

\[
\sum_{t=1}^{T}Quota_t\le GlobalCacheBudget
\]

When creating a new cache, the allocator grants quota from the global budget; when a tenant retires, close/clear its cache and return its reservation. Never spawn unbounded cache instances for arbitrary tenant IDs.

## 12. Capacity, Fairness, and Workload Per Tenant

Cache memory is only one dimension. A tenant can trigger cache miss storms, refresh storms, or key churn even without high weight.

Consider setting:

- Max cache weight/entries per tenant.
- Max concurrent loaders per tenant.
- Max refresh tasks and pending refreshes.
- Rate limits on new keys or cache misses.
- Max value size and max key length.
- Max tenant/partition count in the cache registry.
- Global loader concurrency and global refresh budget.

When a tenant hits quota, you may bypass the cache and read from the source of truth if downstream capacity allows; if downstream is also saturated, reject or queue boundedly. Never turn cache quota rejections into unbounded database load.

## 13. Metrics and Diagnostics for Per-Tenant Caches

### 13.1. Global metrics

- Estimated cache weight and maximum weight.
- Entry count and eviction count.
- Hits/misses/load successes/load failures.
- Load latency p50/p95/p99.
- Refresh count and refresh failures.
- Cache memory/retained heap estimate.
- Admission rejections and quota reservation failures.
- Pending single-flight/loader count.

### 13.2. Per-tenant metrics

| Metric | Meaning |
|---|---|
| Tenant estimated weight | How much cache budget the tenant occupies |
| Tenant entry count | Per-tenant key cardinality |
| Tenant quota utilization | Usage of soft/hard quotas |
| Admission reject count | New entries rejected for the tenant |
| Tenant eviction count | Tenant entries evicted |
| Tenant hit/miss ratio | Cache effectiveness for the tenant's workload |
| Loader concurrency | Active source loads |
| Refresh queue depth | Tenant's pending refresh backlog |

Do not attach raw tenant IDs as metric labels if tenant count is large or unbounded; high cardinality can exhaust the metrics system's memory. Use tiers/segments or top-N reporting, and log tenant IDs selectively during investigations.

### 13.3. Signs of noisy neighbors

| Symptom | Possible cause | What to check |
|---|---|---|
| One tenant occupies most of the weight | Missing hard quota/admission | Tenant weight and max share |
| High global eviction, small tenants' hit rates drop | Hot tenant evicting others | Fair eviction, reserved floors, partitioning |
| Sudden spike in misses/loads | Stampede or key churn | Single-flight, key cardinality, loader concurrency |
| Low cache weight but high heap | Weight estimate misses overhead or large object graphs | Heap profiling/retained size |
| Tenant repeatedly rejected by quota | Quota too small or large workloads/values | Analyze SLOs and value sizes before raising quota |
| Stale values served after invalidation | Replicas missed events or key versions unchanged | Invalidation lag, versioned keys, event retries |

## 14. Testing Isolation and Quotas

Tests should cover:

1. Tenants A and B use the same resource ID yet receive tenant-specific values.
2. Callers cannot swap tenant IDs to read another namespace.
3. Tenant A hits hard quota while B can still cache within B's quota.
4. Multiple threads reserving concurrently never exceed global or tenant quotas.
5. Replacing the same key adjusts old/new weights exactly once.
6. Expiration, eviction, invalidation, and removal callbacks release reservations for the matching generation.
7. One tenant generating many random keys does not grow the tenant registry unboundedly.
8. Values exceeding max entry weight are rejected before occupying cache space.
9. Concurrent misses on the same key spawn loaders per single-flight policy.
10. Loader failures/timeouts/cancellations release pending state.
11. TTL jitter prevents synchronized expiration under burst workloads.
12. Tenant disabling/invalidation propagates to all replicas per contract.
13. Global cache weight, retained heap size, and RSS are compared after load tests.
14. Large and small tenants run together; measure fairness, hit rates, and p95/p99.

Concurrency tests should use barriers so multiple threads reserve simultaneously, then assert `globalUsed <= globalLimit` and `tenantUsed <= tenantQuota` across all observed states.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Keys omit tenant scope | Cross-tenant data leaks | Tenant-aware keys or separate namespaces |
| Taking tenant ID from unverified headers | Callers access other cache namespaces | Read from authenticated context |
| Setting only global `maximumWeight` | One tenant consumes nearly the entire cache | Per-tenant hard/soft quotas and admission |
| Setting only per-tenant cache limits | Sum of caches exceeds global budget | Global allocator/reservations |
| Using `maximumSize` for wildly varying value sizes | Memory unbounded in bytes | `maximumWeight` and max entry weight |
| Adding weights non-atomically | Concurrent puts exceed quota | Atomic reservation/coordinator |
| Removal callback subtracts newer entry | Accounting drifts below reality | Reservation tokens/generations, release-once |
| Assuming global eviction is fair | Hot tenants evict small tenants | Fair admission/partitioning/reserved floors |
| Identical TTLs across millions of keys | Expiration/load spikes | TTL jitter or coordinated refreshes |
| Single-flight keys omit tenant | Cross-scope future/value sharing | Tenant-aware single-flight keys |
| Rejected cache misses causing DB storms | Source of truth overloaded | Loader concurrency/rate limits/bulkheads |
| Unbounded raw tenant metric labels | Metrics cardinality explosion | Tiers/top-N/aggregation |
| Relying solely on TTL to purge disabled tenants | Stale data remains accessible | Explicit invalidation and versioning |

## 16. Per-Tenant Cache Design Checklist

Before deploying, confirm:

1. Is tenant identity sourced from authenticated/authorized context?
2. Do cache keys include every dimension affecting values, especially tenant and permission scope?
3. Are data isolation and capacity isolation treated distinctly?
4. Has the global cache budget deducted headroom for heap/native/runtime?
5. Do weight estimates reasonably cover keys, values, and object overhead?
6. Are max entry weight and max key length/cardinality enforced?
7. Does each tenant have hard quotas, soft quotas, and admission policies?
8. Are global/per-tenant reservations atomic and released by generation?
9. Does eviction protect tenants from noisy neighbors and prevent starvation?
10. Do tenant registries/cache partitions have bounded lifecycles?
11. Do TTL/TTI, jitter, and invalidation align with freshness/security?
12. Are single-flight/loaders/refreshes tenant-scoped with concurrency limits?
13. Can cache misses/rejections overload the database?
14. Do metrics aggregate globally and per-tenant without unbounded cardinality?
15. Have cross-tenant isolation, concurrent reservations, eviction, invalidation, and tenant disabling been tested?

## Conclusion

Multi-tenant caches must protect both data namespaces and capacity simultaneously. Tenant IDs must come from verified context and be included in keys whenever values depend on tenant; global weight caps protect the process, while hard/soft quotas and admission coordinators prevent any single tenant from monopolizing the budget. Caffeine's `maximumWeight` bounds only the entire cache, so add a quota layer or partitioning when per-tenant fairness is required.

Weigh entries rather than just counting keys when values vary in size, reserve atomically, release by generation, bound loaders/refreshes, and use fair eviction. TTL, jitter, and invalidation control freshness; per-tenant single-flight limits stampedes. Track global weight, tenant share, quota rejections, evictions, hits/misses, and loader concurrency to spot noisy neighbors before caches pressure databases or runtime memory.
