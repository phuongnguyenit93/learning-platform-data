# Designing Caches with Expiration and Refresh Rules

Caching reduces response latency and load on underlying data sources by keeping copies of frequently read data. However, caching also introduces another copy of data that can grow stale, be lost, or fall out of sync with the primary source. Without clearly defining what data may be cached, how long it lives, when it must refresh, and how update failures are handled, a performance optimization can turn into a root cause of serving wrong data or overloading systems when entries expire simultaneously.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, cache design is part of maintaining performance and consistency in production operations. Every cache requires a purpose, authoritative source, expiration rules, refresh mechanism, owner, monitoring metrics, and runbooks. Operational Readiness Review (ORR) must verify that these rules align with the business's data freshness tolerance and that the system operates safely when caches are slow, unreachable, or stale.

## 1. Cache Is a Purposeful Copy, Not the Source of Truth

A cache stores a copy or precomputed result to make subsequent reads faster. The source of truth remains the system with authority to determine the valid value—such as a transactional database, data-owning service, or dedicated business system.

For instance, a product page can cache descriptions and images for several minutes; inventory prices need more frequent updates; payment status or access rights may be unsuitable to serve from a stale cache. A single application may therefore require multiple caching policies tailored to each data type.

Caches typically help:

- Reduce latency for repeatedly read data.
- Reduce query counts and load on databases or dependent services.
- Absorb short bursts and eliminate redundant computation.
- Reduce traffic to external services or CDNs.
- Enable bounded stale serving when the primary source is temporarily unavailable, if business rules allow.

At the same time, caches introduce risks:

- Returning stale data after the primary source has changed.
- Multiple copies across cache tiers expiring at different times.
- Cache misses or synchronized expirations dumping traffic onto the primary source.
- Cache loss or unreachability overloading the database.
- Poorly designed keys mixing data across tenants, users, or permission scopes.
- Unbounded cache growth causing memory exhaustion, evictions, or high costs.

Therefore, the first question is not "Redis or which cache?"—it is "how stale can this data be, who decides that, and what must the application do when the cache cannot serve it?"

## 2. Selecting Appropriate Data to Cache

Not all frequently read data belongs in a cache. Consider read frequency, retrieval cost, change rate, staleness tolerance, and the impact of serving inaccurate data.

### 2.1. Evaluating by Data Characteristics

| Characteristic | Sign of cache suitability | Questions to answer |
|---|---|---|
| Read frequency | Read repeatedly many times | Is the read-to-write ratio high enough to reduce load? |
| Computation or query cost | Generating results consumes heavy CPU, I/O, or multiple dependency calls | Is caching cheaper than recomputing? |
| Stability | Changes infrequently or tolerates update lag | What is the maximum tolerable data age? |
| Rebuildability | Can be retrieved from the source of truth | If cache is lost, can it be rebuilt safely? |
| Sharing scope | Many requests can share the exact same value | Can keys distinguish tenant, locale, and permissions? |
| Sensitivity | Data does not require strict ephemeral handling or has proper protection controls | Is it permitted to store in cache and at that tier? |

Commonly suitable candidates include product metadata, public configuration, catalogs, aggregated query results, slow-changing reference data, static content, sessions per security policy, and rebuildable computed outputs.

Data requiring caution includes account balances, payment statuses, high-contention inventory, access permissions, personal data, data subject to deletion requirements, and business decisions requiring strong consistency. Parts of such data may be cached, provided consistency models, lifetimes, and final verification points are clearly defined.

### 2.2. Estimating Benefits Before Adding Caching

Measure a baseline before implementation:

- Latency and throughput of the underlying query or dependency.
- Read/write ratio and repeat frequency of the same keys.
- CPU, I/O, connections, and query cost at the origin.
- Key counts, value sizes, and data growth rate.
- Data mutation frequency and the cost of reading stale versions.

A cache with a high hit ratio that holds low-value or hard-to-invalidate data can add complexity without commensurate benefit. Evaluate by user latency, origin load, and operational cost—not hit ratio alone.

### 2.3. Defining Data Freshness by Business Need

Ask concrete questions:

- What is the maximum age of data a user may observe?
- Once an update is confirmed, must the updating user's next request see the new value?
- Can stale data cause financial loss, overselling, unauthorized access, or policy violations?
- When the source of truth is unreachable, is serving stale values permitted?
- Do specific events require immediate invalidation regardless of remaining TTL?

Express outcomes as testable freshness requirements—for example, "product catalog may lag up to 5 minutes," "users must see their own profile edits on the next read," or "payment status must be verified against the transactional source before confirming orders."

## 3. Selecting Cache Scope and Tiers

Caches can reside on the client, CDN, reverse proxy, application process, or a shared caching service. Each tier carries distinct sharing scope, latency, control, and risk characteristics.

### 3.1. Common Tiers

| Cache tier | Scope | Example usage | Key considerations |
|---|---|---|---|
| Browser/client cache | One device or client app | Images, CSS, static assets, client-permitted data | Cache may persist across logout or user switches on the same device |
| CDN/edge cache | Many users in a region or edge location | Static content, public pages, shareable API responses | Cache keys, headers, purging, and personal data must be strictly controlled |
| Reverse proxy/API gateway | Multiple requests passing through gateway | Public responses or reference data | Must understand cache directives, authorization, and Vary headers |
| In-process cache | Within one process/instance | Metadata, computed objects, local config | Each instance holds its own copy; distributed invalidation is harder |
| Distributed cache | Shared across many instances | Sessions, query results, shared data | Introduces network dependency, clustering, quotas, and new failure modes |
| Database/materialized view | Close to data source | Precomputed query results or aggregations | Requires managing refresh, lag, and view consistency |

An application may span multiple tiers—for example, CDN caching product images, in-process caching short-lived metadata, and distributed caching shared query results. Across multiple tiers, define cross-tier TTLs and invalidation; deleting from L2 does not automatically purge L1 or browser caches without a notification mechanism.

### 3.2. In-Process vs. Distributed Cache

**In-process cache** offers low latency, avoids network hops, and is simple to read. However, every instance keeps an independent copy. With 10 instances, invalidating only one instance leaves 9 stale copies. It is also wiped on process restart and competes with application heap memory.

**Distributed cache** shares data across instances and supports centralized invalidation. In exchange, it becomes a network dependency requiring latency management, timeouts, authentication, TLS, capacity planning, replication, failover, and unavailable-cache handling.

Choice depends on freshness needs, scale, cost, and blast radius. An L1 local cache with a very short TTL can pair with an L2 distributed cache for shared copies, provided cross-tier invalidation lag is acceptable and controlled.

### 3.3. Designing Cache Keys

Keys uniquely pinpoint a cached value. Incomplete keys can leak one tenant's or user's data to another.

A key should reflect every dimension altering the output:

- Data domain or resource type.
- Tenant or account scope if data is partitioned.
- Record or query identifier.
- Locale, currency, or schema version if they affect results.
- Permission group or data scope if responses depend on authorization.
- Algorithm or value structure version for upgrades.

Examples:

```text
catalog:v3:tenant-42:locale-vi:product-981
profile:v2:tenant-42:user-7301
pricing:v4:tenant-42:currency-VND:segment-retail:item-981
```

These are illustrative keys. Never embed passwords, access tokens, session secrets, or personal data directly in keys. Use internal identifiers or appropriate hashes when keying off sensitive values, and guard against guessability. Canonicalize query parameters so equivalent requests do not proliferate redundant keys.

### 3.4. Values, Serialization, and Schema Versions

Cache values need stable formats, bounded sizes, and schema versions when structures evolve. A helpful envelope stores `value`, `source_version`, `created_at` or `refreshed_at`, and `schema_version`.

Avoid storing serialized objects tied to a specific runtime or library version without a compatibility plan. During rollouts, old and new versions may read the same cache concurrently; support compatible schemas, introduce a new key namespace, or perform a controlled cache purge.

## 4. Choosing Cache Patterns for Read and Write Paths

Cache patterns describe how applications retrieve data from caches and sources of truth. Each pattern carries distinct failure modes and consistency behavior.

### 4.1. Cache-Aside (Lazy Loading)

The application checks the cache directly. On a valid hit, it returns the value; on a miss or expiry, it reads the source of truth, writes the result into the cache, and returns it.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant K as Cache
    participant D as Source of truth
    C->>A: Request data
    A->>K: GET key
    alt Cache hit
        K-->>A: Cached value
    else Cache miss/expired
        K-->>A: Miss
        A->>D: Read current value
        D-->>A: Value + source version
        A->>K: SET value with TTL
    end
    A-->>C: Response
```

Advantages:

- Caches only data actually accessed.
- Application explicitly controls when to read the source and populate cache.
- Easy to adopt alongside existing databases or services.

Risks:

- Cache misses increase latency due to origin reads.
- Concurrent misses on the same key can flood the source (cache stampede).
- Cache can be populated with stale data during races between origin reads and invalidation.
- Rarely accessed entries may never populate, yet stale entries persist until TTL unless invalidated.

Cache-aside fits read-heavy data tolerating brief eventual consistency and recoverable from the source.

### 4.2. Read-Through

The application reads through a caching layer. On a miss, the cache layer itself loads data from the source and stores it before returning. This consolidates caching logic into an adapter or provider, hiding details from callers.

Read-through works well when multiple applications share uniform read rules. Define how the cache provider handles timeouts, origin errors, serialization, TTLs, and concurrency. Never assume read-through automatically resolves invalidation of newly written data.

### 4.3. Write-Through

On write, the application or cache layer updates the source of truth and cache synchronously in one workflow. The goal is ensuring subsequent reads observe the updated cache entry immediately after write completion.

The upside is fresh cache entries on the write path. The downside is slower writes, and updating database plus cache is not inherently one atomic transaction. If database commit succeeds while cache update fails, retries or invalidation are needed. If cache updates first and database fails, the cache holds uncommitted data.

### 4.4. Write-Around

The write path updates the source of truth while bypassing the cache. The cache populates on the next read miss. This avoids polluting the cache with write-once, rarely read data.

After write-around, invalidate old keys or use versioned keys so the next read does not retrieve stale data. Otherwise, the cache keeps serving pre-write values until TTL expires.

### 4.5. Write-Behind (Write-Back)

The application writes to the cache first, and a worker asynchronously syncs changes to the source of truth. This lowers write latency and batches updates, but introduces data loss risk if the cache or sync queue fails before durable persistence.

Use write-behind only when the business tolerates write lag and backs it with durable queues/logs, retries, idempotency, ordering, reconciliation, and backlog alerts. Never use it by default for payments, balances, or zero-loss data.

### 4.6. Quick Pattern Comparison

| Pattern | Read path | Write path | Strengths | Key risks |
|---|---|---|---|---|
| Cache-aside | App reads cache, reads source on miss | Usually writes source then invalidates cache | Simple, explicit control | Stampedes and fill/invalidate races |
| Read-through | Cache layer loads on miss | Depends on write pattern | Clean caller, centralized read logic | Coupled to provider and cache layer policy |
| Write-through | Reads cache | Updates source and cache synchronously in flow | Fresh cache right after write succeeds | Slower writes and cross-system partial errors |
| Write-around | Reads source on miss | Writes source, skips cache | Avoids caching write-once data | Must invalidate old entries |
| Write-behind | Reads cache | Writes cache first, updates source later | Fast writes, supports batching | Data loss, lag, and ordering issues if weakly designed |

No pattern is universally best. Choose based on freshness demands, data criticality, read/write ratios, and recoverability.

## 5. Designing Expiration Rules

TTL (time to live) defines how long an entry remains valid from a chosen baseline. TTL is a freshness and capacity policy, not merely a knob to trim key counts.

### 5.1. Fixed TTL

Fixed TTL starts when an entry is created or refreshed. Once elapsed, the entry expires and the next read reloads it or applies an approved stale strategy.

For example, catalog metadata may use a few minutes' TTL; reference configs may use longer TTLs paired with event-driven invalidation. Values are illustrative only: real TTLs depend on change rates and business staleness tolerance.

### 5.2. Sliding Expiration and Time-to-Idle

With sliding expiration, expiry extends each time an entry is accessed. Some caches call a similar policy time-to-idle (TTI): entries expire if unaccessed for a set duration.

This retains hot items and drops cold ones. The risk is that heavily accessed keys stay alive indefinitely even after origin changes. When using sliding expiration, pair it with a maximum age cap or event invalidation so stale data cannot live forever.

### 5.3. Absolute Expiration

Absolute expiration specifies an exact point in time when data expires—such as promotional content expiring at 23:59 UTC or token metadata expiring at a fixed timestamp. This fits data tied to business deadlines.

Standardize timezones, handle clock skew, and define behavior once expiration passes. For scheduled-validity data, never rely solely on relative TTLs if exact cutoffs must be enforced.

### 5.4. TTL by Data Type

TTLs should reflect:

- Actual rate of data mutation.
- Freshness required by users or business processes.
- Cost of re-reading from the source of truth.
- Availability of write-event invalidation.
- Consequences of serving stale data.
- Cache capacity and key creation rate.

Avoid applying one global TTL across catalogs, inventory, sessions, permissions, and transactional data. Each domain has different freshness objectives.

### 5.5. Adding Jitter to Prevent Synchronized Expiration

If millions of keys are created simultaneously with identical TTLs, they expire together and hammer the origin. TTL jitter adds a bounded random offset:

\[
TTL_{effective}=TTL_{base}+J
\]

Where \(J\) is chosen within a small range, positive or negative per policy. For example, a 300-second base TTL can be spread around that window to avoid synchronized expiration. Do not add positive jitter if data must expire strictly before a business deadline; instead preserve absolute expiry and stagger early refreshes.

### 5.6. Expiration and Eviction Are Separate Concerns

TTL governs when an entry becomes invalid under freshness policy. Eviction occurs when the cache removes entries to free memory upon hitting capacity limits via LRU, LFU, or other policies.

Entries can be evicted before TTL due to memory pressure. Conversely, expired entries may only be reclaimed physically via lazy or background engine sweeps. Applications must treat expired entries as invalid even if memory has not been reclaimed yet.

Never use TTL as a substitute for capacity planning. Cap value sizes, key counts, total memory, eviction policies, and monitor eviction rates. If hot keys evict constantly, hit ratios drop and origin load surges.

## 6. Cache Refresh and Controlled Stale Serving

Expiration only determines when an entry is no longer fresh per policy. Refresh determines when and how fresh data is fetched from the source.

### 6.1. Lazy Refresh on Cache Miss

In basic cache-aside, the first request after TTL expiry reads the source of truth and repopulates the cache. This is simple and avoids refreshing unused keys.

The downside is that the first request pays miss latency. If multiple requests arrive simultaneously, all may query the origin. Pair this with single-flight, lease locks, or per-key anti-stampede controls.

### 6.2. Proactive Refresh Before Expiration

A job or worker refreshes keys prior to TTL expiry. This fits hot keys, keys predictably needed at peak hours, or schedulable pre-fetches.

Proactive refreshes need concurrency, rate, and runtime limits. Never refresh all keys simultaneously. Prioritize hot, critical, or soon-to-expire keys, leaving cold keys to lazy load on demand.

### 6.3. Stale-While-Revalidate

Stale-while-revalidate (SWR) serves a stale copy during a defined stale window while one background request refreshes the entry. This reduces user-facing latency while keeping the cache updated.

An entry can carry two thresholds:

- **Fresh TTL:** duration the entry is considered fresh.
- **Stale window:** interval past fresh TTL where stale values may still be served during refresh.

Once the stale window expires, the entry must not be served and requires reading the origin or returning an appropriate error. SWR is safe only when stale data poses no business harm. Never use it by default for access permissions, payment statuses, or data where a stale value causes severe consequences.

### 6.4. Stale-If-Error

Stale-if-error serves stale data when the source of truth temporarily errors, strictly within approved limits. Distinguish transient origin failures from business errors, authorization denials, or invalidated data.

For instance, a product catalog can keep displaying cached data briefly during a catalog service outage. However, final price or stock verification at checkout must still check the authoritative source.

### 6.5. Refresh-Ahead

Refresh-ahead predicts soon-to-be-accessed or soon-to-expire keys and refreshes them proactively. Useful for ultra-hot data, though care is needed to avoid refreshing keys no longer in demand. Base candidate selection on hit rates, expiry proximity, and query cost.

### 6.6. Decision Rules: Fresh, Stale, or Origin

A policy can be expressed as:

```text
If entry is within fresh TTL:
    return cache
If entry is stale but within stale window and data allows stale serving:
    return stale, trigger a single background refresh
If entry passed stale window or stale serving is disallowed:
    read source of truth
    if read succeeds: update cache and return new value
    if read fails: apply business fallback/error policy
```

This is conceptual logic. Real systems must handle concurrency, timeouts, lock expiry, refresh failures, and entries deleted mid-request.

## 7. Invalidation When Source Data Changes

TTLs bound data age, but do not replace invalidation when the business demands rapid updates. Invalidation stops an entry from being used after a change event.

### 7.1. Write Source Then Delete Cache

A common cache-aside approach:

1. Write the change to the source of truth.
2. Wait for the transaction to commit successfully.
3. Invalidate the affected key or key group.
4. Let the next read load the new value.

Never invalidate before transaction commit if the origin operation could roll back, as concurrent reads might reload stale data before commit. Even post-commit deletion suffers a race condition if a concurrent read fetches old data and writes it to the cache after invalidation occurred.

### 7.2. Race Between Cache Fill and Invalidation

Example:

1. Request A misses cache and reads version 10 from the database.
2. Request B updates the database to version 11 and deletes the cache key.
3. Request A finishes slowly and writes version 10 into the cache.
4. Request C reads the cache and receives stale data.

Short TTLs bound how long the defect persists, but do not eliminate the race. For critical data, embed version/generation in keys, compare source versions before writing cache, use fencing tokens, or add appropriate synchronization. Where strict read-after-write is required, have the writer read the source directly or supply the minimum version required.

### 7.3. Event-Driven Invalidation

When data changes, the origin emits events like `ProductUpdated` or `PriceChanged`; consumers receive them and delete or update corresponding keys.

Events should contain:

- Entity identifier and tenant scope.
- Version or sequence to detect late stale events.
- Event ID for idempotent processing.
- Event timestamp and mutation type.
- Retry, dead-letter, and lag monitoring rules.

If events emit after database commit and the application crashes before publishing, caches miss invalidation. Transactional outbox writes events inside the same transaction as origin updates, with a separate publisher delivering them afterward. Consumers must handle duplicates and out-of-order arrivals.

### 7.4. Tag, Namespace, or Generation Invalidation

When one change impacts many keys, deleting keys individually can be costly or incomplete. Use tags, namespace versions, or generations:

- Each key belongs to a group or tag.
- When group data changes, increment the generation or mark the tag invalid.
- New keys use the new generation; old keys become unreachable and age out via TTL/eviction.

This helps when enumerating all affected keys is difficult. Manage tag/generation metadata carefully to avoid creating a central bottleneck or losing invalidation capability.

### 7.5. Multi-Tier Invalidation

With browser, CDN, gateway, L1 local, and L2 distributed caches, define which tiers receive events and how invalidation propagates. Deleting from L2 does not purge L1 on individual instances. Use pub/sub invalidation, short L1 TTLs, versioned keys, or skip L1 for high-freshness data.

For CDNs, define `Cache-Control`, surrogate keys/tags, purge APIs, and propagation delays. Never cache private responses at the edge unless cache keys and authorization guarantee strict user isolation.

## 8. Preventing Common Cache Failure Modes

### 8.1. Cache Stampede (Thundering Herd)

A stampede occurs when a hot key expires and many concurrent requests hit the source to reload it, spiking database load right when the entry disappears.

Mitigations:

- **Single-flight:** within a process, only one request loads the key while others await its shared result.
- **Distributed lease lock:** one worker holds refresh rights for a bounded lease; handle lock expiry and fencing so stalled workers cannot overwrite newer writes.
- **Stale-while-revalidate:** continue returning safe stale data while one refresh executes.
- **TTL jitter:** spread expiry timestamps across keys.
- **Refresh-ahead:** refresh hot keys before expiry.
- **Origin load limiting:** semaphores, rate limits, or bulkheads for cache misses.

Never hold locks indefinitely. If a refreshing worker crashes, its lease must expire so another worker can proceed. If a slow refresh completes after lease expiry and a newer worker wrote fresher data, use versions/fencing to prevent stale overwrites.

### 8.2. Cache Penetration

Penetration happens when requests repeatedly query nonexistent or invalid keys; the cache stores nothing, so every request hits the origin.

Mitigations:

- Validate input before querying the origin.
- Negative caching for "not found" outcomes with short, bounded TTLs.
- Bloom filters or membership checks for large datasets where probabilistic false positives are acceptable.
- Rate limits and protection against anomalous queries.

Negative caches must distinguish "not found" from "origin error," "unauthorized," or "timeout." Never cache a transient error as "not found." Short TTLs allow newly created records to surface promptly; invalidate negative keys upon record creation.

### 8.3. Cache Avalanche

An avalanche occurs when many keys expire simultaneously or a cache node goes down, sending massive traffic to the source of truth.

Mitigations include TTL jitter, rate-limited batch refreshes, prioritized warm-up, capacity headroom, miss rate limiting, and controlled fallbacks. When a cache cluster restarts, avoid reloading every key at once if the origin lacks capacity.

### 8.4. Hot Keys

One heavily accessed key can overload a single shard or node even when overall cluster capacity is healthy. Use short-lived L1 local caches, replicas/read replicas, request coalescing, appropriate sharding, or meaningful key partitioning.

Never append random suffixes to keys without consistent aggregation or invalidation; doing so multiplies cached copies and increases refresh load.

### 8.5. Cache Poisoning and Key Collisions

If inputs are uncanonicalized or keys omit tenant and permission context, wrong data can be cached and served across requests. Validate parameters, canonicalize keys, isolate namespaces, and never treat cached data as proof of authorization.

Access rights must always be evaluated against current policy. A response cached from a privileged request must never be reused for a lower-privileged user merely because URLs match.

## 9. Handling Slow or Unavailable Caches

A cache is a dependency subject to timeouts, network partitions, failovers, unexpected evictions, and memory exhaustion. Applications must define behavior when caches become unavailable.

### 9.1. Fail-Open and Fail-Closed

**Fail-open** means bypassing a failed cache to read the source of truth directly. Suitable if the origin has capacity and data can be fetched safely. The risk is cache outages flooding the database.

**Fail-closed** means rejecting or halting operations when the cache is unavailable. Necessary where caches hold states or tokens critical to safety decisions, though you must separate rebuildable caches from durable stores. Never treat a standard volatile cache as the sole store for critical data.

Policies can vary by flow: catalogs may use stale fallback; payment confirmation must query the transactional source; sessions or tokens must follow security policy and the identity source.

### 9.2. Protecting the Source of Truth During Cache Outages

If every cache miss routes straight to the database, a cache outage triggers cascading failure. Safeguards include:

- Capping fallback concurrency and rate.
- Dedicated bulkheads for cache-miss traffic.
- Circuit breakers and timeouts on both cache and origin.
- Admission control, queuing, or load-shedding errors when capacity saturates.
- Serving bounded stale data where permitted.
- Prioritized, batched cache warm-up upon recovery.
- Monitoring database connections, CPU, latency, and error rates throughout outages.

Never retry caches or origins continuously without backoff. Aggressive retries prolong outages and trigger secondary overload storms.

### 9.3. Never Use Cache as Durable Storage Without Appropriate Design

Caches routinely evict, flush, or lose data on node restarts. If an application writes exclusively to a cache, verify whether it is truly a durable datastore with backups, replication, persistence, recovery, consistency, and auditing. Write-behind requires durable logs/queues and reconciliation; a volatile cache alone cannot guarantee transactions.

## 10. Security and Privacy of Cached Data

Caches can hold personal data, sessions, authorized responses, or internal records. Temporary storage does not lower protection requirements.

Controls to evaluate:

- Classify data before caching; never store secrets or sensitive fields without approved justification and safeguards.
- Encrypt in transit and at rest when required by platform or data classification.
- Enforce authentication, ACLs, network isolation, and least privilege on cache services.
- Partition keys by tenant, user, or permission when responses depend on access scope.
- Never let a cache hit bypass active authorization checks.
- Align TTLs and purges with retention, logout, permission revocation, and deletion requests.
- Never log sensitive values in logs, traces, metric labels, or debug dumps.
- Restrict cache read access and audit admin, flush, or export operations.

For user-scoped data, define what happens on logout, permission changes, account lockouts, or deletion requests. Invalidation must cover every tier holding copies. TTL is only a final backstop, not a substitute for timely revocation when business rules demand it.

## 11. Example Cache Policy for a Checkout Service

Suppose checkout uses product catalogs, prices, inventory, user profiles, and transaction statuses. Each carries distinct freshness needs.

| Data | Reference policy | Refresh / invalidation rule | Rationale |
|---|---|---|---|
| Product names & descriptions | Few minutes TTL, SWR optional | Invalidate on `ProductUpdated` | Low sensitivity to brief lag |
| Product images | Longer CDN TTL, versioned URLs | New URL on change or tag purge | Static content, easy to version |
| Displayed price | Short TTL, store source version | Invalidate on `PriceChanged`; re-verify at checkout | Stale price causes billing errors |
| Displayed stock | Very short TTL or event-driven update | Verify source at reserve/checkout step | High contention, constantly changing |
| User profile | Cache by user/tenant, suited TTL | Invalidate after profile or permission update | Must never mix data across users |
| Payment status | Do not rely on stale cache to confirm | Read transactional source or latest version | Avoid misconfirming transactions |

These TTLs illustrate differences across categories. Product Owners and Service Owners must validate tolerable staleness; Development and Operations verify enforceability; Data/Security Owners approve data controls.

### Declarative Configuration Example

```yaml
cache_policies:
  product_description:
    backend: distributed-cache
    ttl_seconds: 300
    stale_while_revalidate_seconds: 120
    refresh: on_demand
    invalidation_events:
      - ProductUpdated
    owner: catalog-service-owner

  displayed_price:
    backend: distributed-cache
    ttl_seconds: 30
    stale_while_revalidate_seconds: 0
    refresh: on_demand
    invalidation_events:
      - PriceChanged
    source_version_required: true
    owner: pricing-service-owner

  inventory_display:
    backend: distributed-cache
    ttl_seconds: 5
    stale_while_revalidate_seconds: 0
    refresh: event_driven
    verify_source_on_reservation: true
    owner: inventory-service-owner

  payment_status:
    cache_enabled: false
    source_of_truth: payment-ledger
    owner: payment-service-owner
```

This is an illustrative example, not a standard engine schema. Real configurations must support exact TTL, stale window, and event delivery semantics, clearly defining units, error handling, and change permissions. For prices or inventory, final confirmation steps must enforce business consistency rather than relying solely on TTLs.

### Price Update Flow

When a product price changes, the pricing service commits the new price and writes a `PriceChanged` event into the transactional outbox in the same transaction. The publisher emits the event; the cache consumer processes it idempotently, compares versions, and invalidates relevant price keys. Subsequent reads load the new price. While events are in flight, short TTLs bound staleness; checkout still verifies prices and rules directly at the authoritative source.

If the consumer stops, outbox backlog and event lag must trigger alerts. Upon consumer recovery, process events by version so late stale events cannot overwrite newer data. If read-after-write is required for the user editing the price, return the new version in the response and require subsequent reads to see at least that version.

## 12. Observing and Operating Caches in Production

A cache cannot be judged by hit ratio alone. A cache with a high hit ratio that serves overly stale data or leaks across tenants still fails operational standards.

### 12.1. Metrics to Track

| Group | Suggested metrics | Operational question |
|---|---|---|
| Effectiveness | Hits, misses, hit ratio by namespace/keyspace | Is the cache cutting load and latency as targeted? |
| Freshness | Entry age, stale served, source version lag, refresh age | How stale is data and does it breach freshness objectives? |
| Refresh | Refresh success/failure, duration, concurrency, retries | Is the cache refreshing on schedule? |
| Invalidation | Event lag, consumer errors, invalidation counts, dead-letters | Are origin changes reaching the cache? |
| Stampede | Concurrent misses, lock contention, origin query bursts | Does key expiry cause load spikes? |
| Capacity | Memory, key count, value size, evictions, fragmentation | Does cache have headroom or abnormal evictions? |
| Availability | Timeouts, connection errors, failovers, replication lag | Is the cache dependency stable? |
| Performance | Cache p95/p99 latency, origin latency, network | Is cache faster without creating new bottlenecks? |
| Security | Auth failures, access audits, flush/admin events | Are permissions and admin actions normal? |

Distinguish fresh hits from stale hits when using SWR. Break down metrics by namespace or data type to spot low hit ratios, failing refreshes, or high evictions. Avoid placing raw cache keys, user IDs, or sensitive data in metric labels due to cardinality and privacy risks.

### 12.2. Impact-Driven Alerts

Alert examples:

- Cache latency or timeouts breaching thresholds affecting requests.
- Sudden hit ratio drop paired with rising origin query rate.
- Refresh failures or event lag exceeding freshness objectives.
- Rising stale-served counts or entry age surpassing stale windows.
- Memory nearing limits, rising evictions, or abnormal key growth.
- Cache node failovers or replication lag exceeding thresholds.
- Simultaneous cache misses spiking for a hot namespace.

Alerts require an owner, runbook, severity, and action. A low hit ratio alone may not indicate an incident right after deployment or workload shifts; correlate with origin load, latency, and freshness.

### 12.3. Runbooks for Common Scenarios

**Slow or timing-out cache:** pinpoint node/cluster, network, connection pools, and latency by namespace; check origin load before routing all traffic to the database; apply rate limits or degrade features if needed.

**Sudden hit ratio drop:** inspect deployments, key schemas, TTLs, evictions, flushes, and workload shifts; check for cold starts or bugs generating unique keys continuously.

**Delayed refresh/invalidation:** check outbox backlog, consumer lag, dead-letters, and permission errors; process by version, replay events idempotently, and verify origin/cache alignment after catch-up.

**Cache stampede:** throttle cache-miss loads, enable single-flight or safe stale serving, cap origin queries, and refresh in batches; avoid raising database concurrency blindly.

**Corrupt data or tenant bleed:** identify keyspace, blast radius, and onset time; block serving bad data, invalidate affected keys, verify authorization, and evaluate security response if data leaked.

**Cache full or abnormal evictions:** inspect key cardinality, value sizes, TTLs, hot keys, and eviction policies; never flush the entire cache unless the source of truth has capacity to reload everything simultaneously.

## 13. Testing Cache Policies Before Production

Testing must verify performance, freshness, concurrency, and failure behavior. A test proving hits are fast does not prove a cache is safe.

### 13.1. Functional and Expiration Tests

- Cache hits return accurate values within the right tenant/authorization scope.
- Cache misses read the source of truth and store valid schemas/versions.
- Expired TTL entries are no longer treated as fresh.
- Sliding expiration does not extend data past maximum age.
- Absolute expiration respects business cutoffs.
- Stale windows apply only to permitted data types.
- Negative caches distinguish not-found from timeouts or origin errors.
- Invalidation removes target keys or namespaces from active use.

### 13.2. Race and Consistency Tests

Simulate concurrent scenarios: one request hits a cache miss, another updates the origin, a consumer invalidates, and another reads. Verify stale values are not written back after invalidation per consistency rules.

Test duplicate, out-of-order, and late events, plus consumer restarts. Confirm event handlers are idempotent, version checks work, and backlogs drain cleanly.

### 13.3. Load and Failure Tests

- Many requests simultaneously missing one hot key.
- Mass simultaneous key expirations.
- Cache node disconnections or failovers.
- Slow or failing source of truth during cache misses.
- Exhausted cache memory and rising evictions.
- Stalled refresh workers or slow backlog processing.
- Cold starts post-deploy or post-flush.
- Tenant bursts or high-cardinality keys.

Measure latency, origin query rate, queue lag, freshness, memory, and SLIs/SLOs. Set abort thresholds so tests do not impact shared environments or real data sources.

### 13.4. Security Tests

Verify keys isolate tenants and permissions; private responses are not publicly cached; logouts or permission revocations trigger proper invalidation; sensitive data stays out of logs; cache admin credentials obey least privilege; and flush/export operations are audited.

## 14. Bringing Cache Design into Operational Readiness Review

ORR must confirm caches have explicit policies and tested behavior, with evidence tied to owners and production environments.

| Item | Required evidence | Typical appropriate owner |
|---|---|---|
| Purpose and cached data | Data inventory, source of truth, freshness objective | Service Owner / Data Owner |
| Cache architecture | Tier diagrams, sharing scope, dependencies, failure domains | Development / Platform |
| Cache keys/schemas | Key rules, tenant scope, schema versions, serialization | Application Owner |
| TTL/expiry | Policies by data type, stale windows, jitter, eviction | Application Owner / Operations |
| Refresh/invalidation | Jobs, event flows, outbox, consumer lag, retry policies | Data Owner / Development |
| Consistency | Eventual/read-after-write models, versioning, race tests | Service Owner / Development |
| Capacity | Memory, key cardinality, value size, throughput, headroom | Platform / Performance Engineering |
| Failure behavior | Cache outage, fallback, stampede, origin protection tests | Reliability / Operations |
| Security | Access policies, encryption, tenant isolation, retention, audits | Security / Data Owner |
| Observability | Dashboards, freshness metrics, alerts, runbooks | Operations / Observability |
| Recovery | Warm-up, failover, restore/rebuild, cold-start controls | Platform / Operations |

### Readiness Checklist

- [ ] Source of truth and owners for each data category are defined.
- [ ] Freshness objectives and maximum business-tolerable staleness are documented.
- [ ] Cache keys include required tenant, locale, version, and authorization scope.
- [ ] Cache patterns match read/write ratios and consistency requirements.
- [ ] TTL, absolute expiry, sliding expiry, and stale windows are clearly defined.
- [ ] TTL jitter, eviction, and capacity limits fit target scale.
- [ ] Refresh and invalidation include retries, idempotency, versioning, and lag tracking.
- [ ] Races between cache fill and source updates have been tested.
- [ ] Stampede, penetration, avalanche, and hot keys have been tested within scope.
- [ ] Cache outages do not push the source of truth past safe capacity.
- [ ] Sensitive data, tenant isolation, permissions, and retention are controlled.
- [ ] Dashboards show hit/miss, freshness, refresh, invalidation, capacity, and errors.
- [ ] Runbooks cover slow cache, stale data, miss storms, failovers, and rebuilds.
- [ ] Plans exist for warm-up and recovery after cold starts or flushes.
- [ ] Open limits, exceptions, and action items have owners and deadlines.

If invalidation or freshness cannot be demonstrated for critical data, narrow what gets cached, shrink stale windows, mandate origin verification at the final business step, or add tests before confirming readiness.

## 15. Common Pitfalls

- **Using one TTL for all data:** catalogs, stock, sessions, and permissions have distinct freshness needs. Build policies per data type and business impact.
- **Treating TTL as the sole consistency mechanism:** data can remain stale until TTL expires. Use event invalidation or versioning when rapid updates are needed.
- **Deleting cache before origin commit:** concurrent requests can reload stale values. Define write ordering and resolve races.
- **Assuming write-through is an atomic transaction:** database and cache rarely share a transaction. Use retries, outboxes, or reconciliation.
- **Uncapped refresh queues:** concurrent misses trigger stampedes. Apply single-flight, lease locks, and origin load caps.
- **Sliding TTL without maximum age:** hot keys retain stale data indefinitely. Combine with absolute bounds or invalidation.
- **Caching every response:** permission- or tenant-dependent responses can leak. Design keys and authorization scopes carefully.
- **Using cache as the sole store:** evictions or restarts lose data. Critical data requires durable datastores.
- **Ignoring eviction and memory:** TTL does not guarantee cache headroom. Monitor key counts, value sizes, and evictions.
- **Flushing the entire cache on bad data:** triggers avalanches onto the origin. Scope invalidation by namespace or key.
- **Tracking hit ratio alone:** high hit ratios do not guarantee freshness or privacy. Monitor stale age, invalidation lag, and per-flow errors.
- **Skipping cold-start tests:** empty caches post-deploy or failover can overwhelm origins. Test warm-up and admission control.

Reliable cache design begins with data requirements: which source holds authority, how long users tolerate stale data, and what must happen when data changes. When cache patterns, TTLs, refreshes, invalidation, consistency, capacity, and security are defined per data type, development and operations teams can reduce latency while controlling staleness and overload risks. Tests, dashboards, and runbooks turn cache policy into concrete evidence enabling ORR to decide whether a service is ready for production.
