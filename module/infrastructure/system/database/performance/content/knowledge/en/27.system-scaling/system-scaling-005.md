# Preventing Stampedes on Cache Expiration or Restart

Caching reduces database accesses by keeping frequently used results in RAM or a cache system such as Redis. However, a cache can also introduce a risk point: when a popular key expires, is deleted, or disappears after a cache restart, many requests encounter a cache miss simultaneously and query the database at once to rebuild the data. This phenomenon is commonly called a cache stampede or thundering herd.

A single cache miss is usually harmless. The problem arises when many requests concurrently rebuild the same hot data within the same interval, causing a sudden spike in DB queries. The database can exhaust connections, suffer rising lock waits, CPU, and I/O, and drive up response times. When requests time out and retry, load multiplies further. A minor cache event can escalate into a cascading outage.

Within the scope of DATABASE_PERFORMANCE, this lesson explains what causes stampedes upon TTL expiration or cache restarts; how to stagger expiration times, coalesce refresh requests, serve stale data under control, warm up caches in batches, and protect the database using concurrency limits and backpressure. The goal is to keep latency stable when the cache is cold, impaired, or when many hot keys need refreshing at once.

## 1. What Is a Cache Stampede?

Suppose an aggregate page uses the cache key `dashboard:tenant-42`. One thousand requests read this key together. While the cache is valid, most requests receive the cached result. At the exact moment TTL expires:

1. Request A reads the cache and gets a miss.
2. Request B also reads the cache and gets a miss.
3. Requests C through Z continue getting misses.
4. Each request runs the same heavy aggregation query against the DB.
5. The DB must process hundreds or thousands of identical queries to compute one shareable result.
6. While the DB slows down, requests keep queueing or timing out; retries pile on even more load.

This is a cache stampede. If many keys expire together or the entire cache is wiped, the volume of data needing regeneration can create a massive, wide-reaching load spike.

### Distinguishing Scenarios

| Scenario | Symptoms | Typical Impact |
|---|---|---|
| Normal cache miss | A few keys are absent from cache | DB absorbs a small number of extra queries |
| Cache stampede | Many concurrent requests refresh the same key | Duplicate queries concentrated on hot data |
| Cache avalanche | Many keys expire around the same time | Load spikes across many queries/tables at once |
| Cold start | Cache is empty after deploy, restart, or failover | Many keys must be reloaded in a short window |
| Hot-key contention | One very popular key is read/written continuously | A single cache or DB point suffers contention |
| Cache outage | Cache is unreachable | Requests can flood straight into the DB if fallbacks are unbounded |

These phenomena can occur together. For example, a Redis restart leaves the cache cold, and then many keys expire simultaneously if the warm-up worker is not throttled.

## 2. Why Can Cache Misses Overload the Database?

Caching normally lowers average cost by avoiding repeated queries. On a miss, however, the cost of generating data can be far higher than a cache read. If each request independently recomputes the same value, DB query count scales with concurrent requests.

Example:

- An aggregation query takes 150 ms and consumes substantial CPU/I/O.
- 800 requests ask for a key that just expired.
- If every request runs its own query, the DB absorbs up to 800 identical computations.
- If only one request refreshes while the others wait or receive stale data, the DB performs only one computation during that interval.

### Amplification Through Queues

When the DB nears saturation, a query that normally takes 150 ms can stretch to several seconds waiting on CPU, I/O, or connections. Requests hold workers and connections longer, inflating in-flight work. On timeout, clients retry, creating new requests. The system enters a feedback loop:

```text
Simultaneous cache misses
        |
        v
Many identical queries hit the DB
        |
        v
DB saturates CPU / I/O / connections
        |
        v
Queries and requests slow down, time out
        |
        v
Retries and queues grow
        |
        +------ feeds back into DB load
```

The crucial point is that a cache stampede does not merely raise query count. It also stretches connection and worker hold times, slowing down unrelated requests as well.

### Estimating with Little's Law

Little's Law describes the average relationship:

```text
L = λ × W
```

Where `L` is the average number of in-flight items in the measured boundary, `λ` is the arrival rate, and `W` is the average time a request occupies the system.

If cache misses generate 300 queries/sec and each query takes 0.4 seconds on average, the average in-flight query count is around 120. When the DB slows to 1.5 seconds per query, the estimate climbs to 450 if arrival rate stays constant. This is an average model and does not predict bursts or p99, yet it illustrates why slower queries rapidly inflate busy connections and workers.

## 3. Common Causes of Stampedes

### Synchronized TTLs

A job populates the cache for thousands of tenants at once with a fixed 10-minute TTL. Because keys are written in a narrow window, they expire close together. If traffic rises at that time, many keys miss simultaneously.

### Deploys or Restarts Wipe Local Caches

In-memory L1 caches inside application instances vanish on process restart. If a rolling deployment restarts many instances nearly simultaneously, all start cold. Each instance may reload the same data from Redis or the DB.

### Redis Restarts, Failovers, or Flushes

Distributed cache restarts, failovers, evictions, or flushes wipe large numbers of keys. Incoming requests continue arriving before the cache is repopulated, generating cold-start load.

### Bulk Group Invalidations

An administrative action deletes all cached entries for a tenant, catalog, or reference table. If related keys are cleared at once, subsequent requests rebuild them all together.

### One Extremely High-Traffic Key

A homepage, pricing table, or dashboard may receive a large share of traffic. When that single key expires, one key alone is enough to trigger a stampede.

### Repeated Failed Refreshes

If the DB is degraded, a cache miss triggers a refresh. The refresh fails, the cache stays empty, and the next request tries again. The system enters a loop hammering a degraded DB or downstream service.

## 4. Staggering TTLs with Jitter

TTL jitter adds a random offset to cache expiration so keys do not expire at the exact same time.

If the hard freshness limit is 600 seconds, you can choose a random TTL between 540 and 600 seconds:

```text
base_ttl = 600 seconds
jitter   = random integer in [-60, 0]
ttl      = base_ttl + jitter
```

Example:

| Key | Chosen TTL |
|---|---:|
| tenant-A:summary | 548 seconds |
| tenant-B:summary | 587 seconds |
| tenant-C:summary | 583 seconds |
| tenant-D:summary | 594 seconds |

Keys refresh at staggered times, reducing the likelihood of a load spike concentrated in a single minute.

### Choosing Jitter Bounds

Jitter can be applied by:

- Adding a random positive offset to the TTL.
- Adding or subtracting a random offset around a base TTL.
- Multiplying the TTL by a random factor within a range.

If data must never be older than 10 minutes, do not add positive jitter that pushes TTL to 12 minutes. Define the freshness SLA first, then choose a distribution strictly within allowed bounds. For time-sensitive data, use negative jitter or enforce a separate hard expiry.

### Pseudocode Example

```text
function cacheTtl(baseSeconds, jitterSeconds):
    offset = randomInteger(-jitterSeconds, 0)
    return max(1, baseSeconds + offset)

ttl = cacheTtl(600, 60)
cache.set(key, value, ttl)
```

Generate jitter per write or per key, rather than reusing one random value across an entire batch. If every restarted process uses the same random seed or identical write schedule, TTL spreading may fall short of expectations.

### Jitter Does Not Solve a Single Hot Key

TTL jitter spreads expiration times across many keys. It does not stop thousands of requests from hitting a single key right after that key expires. For hot keys, combine jitter with request coalescing, locks/leases, or stale-while-revalidate.

## 5. Soft TTL and Hard TTL

One way to reduce stampedes is separating when data should be refreshed from when data may no longer be served.

- **Soft TTL:** the point at which the cache should refresh. Past this mark, data is considered stale yet may still be served within limits.
- **Hard TTL:** the point at which data may no longer be served; requests must fetch fresh data or return an appropriate error.

Example:

| Window | Behavior |
|---|---|
| 0–5 minutes | Cache is fresh, return immediately |
| 5–8 minutes | Cache is stale, return stale data and trigger a refresh |
| After 8 minutes | Cache exceeds hard TTL, require successful refresh or policy fallback |

A stale window is appropriate only if business rules tolerate slightly older data. Account balances, access permissions, or transaction state may need tighter consistency than statistics pages or product catalogs.

### Stale-While-Revalidate

When an entry passes soft TTL:

1. Requests read the stale value.
2. One request wins the right to refresh.
3. That request loads fresh data from the DB and updates the cache.
4. Other requests keep receiving the stale value within allowed bounds.
5. Once the refresh finishes, the cache switches to the new value.

This reduces the number of requests blocked waiting on the DB. Bound the maximum stale age and define behavior if the refresh fails.

### Stale-If-Error

If the DB or source service experiences transient errors, the system can continue serving a validated stale value for an extra grace period. This is a business-driven choice, not a blanket fallback for all data.

Never serve stale data indefinitely. Once hard TTL is exceeded or a mandatory invalidation event occurs, reject, return a degraded state, or fall back to a reliable backup source.

## 6. Coalescing Refresh Requests Within a Process

Singleflight / request coalescing ensures that multiple requests needing the same key trigger only one refresh operation inside a single process. Other requests share the result or await the first request's future/promise.

Flow:

```text
Request A ----\
Request B -----+--> Singleflight(key) --> One DB query
Request C ----/                           |
                                          v
                                    Shared result
```

Pseudocode:

```text
function getValue(key):
    value = cache.get(key)
    if value exists and isFresh(value):
        return value

    return singleflight.run(key, function():
        secondRead = cache.get(key)
        if secondRead exists and isFresh(secondRead):
            return secondRead

        fresh = loadFromDatabase(key)
        cache.set(key, fresh, ttlWithJitter())
        return fresh
    )
```

The second cache read is critical. While Request A was waiting to enter singleflight, another request may have already finished refreshing. Without re-checking, Request B would still run a DB query even though fresh data is already cached.

### Scope of Singleflight

In-memory singleflight coordinates requests only within the same process. With 20 application instances, each instance can still run one refresh for the same key, generating up to 20 queries. That is a major improvement over thousands of queries, though not yet a single cluster-wide refresh.

You can combine:

- In-process singleflight to coalesce local requests.
- Distributed leases/locks to coordinate across instances.
- Stale-while-revalidate so requests do not block waiting on refreshes.
- Service-wide refresh concurrency limits.

## 7. Distributed Locks or Leases Across Multiple Instances

A distributed lock lets one instance claim the right to refresh a cache key. Other instances see the lock held and briefly wait, serve stale, or return an appropriate state.

In Redis, a basic acquire command looks like:

```text
SET refresh-lock:<cache-key> <random-owner-token> NX PX 5000
```

- `NX` sets the key only if it does not already exist.
- `PX` sets a 5,000 ms lease duration.
- `owner-token` is a unique random value for that acquire attempt.

If successful, that instance holds refresh rights for the lease window. If unsuccessful, it must not independently run the same heavy query.

### Release Must Verify the Owner Token

Never release a lock with a bare `DEL`. Suppose Worker A's lease expires and Worker B acquires a new lock. If Worker A finishes late and calls `DEL`, Worker A could delete Worker B's lock.

Release must compare tokens and delete only if the current token still belongs to the caller:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

This Lua snippet illustrates an atomic compare-and-delete in Redis. Use your client's proper scripting API and handle Redis errors or timeouts explicitly.

### Lease Expiring While a Refresh Is Still Running

If a DB query takes 8 seconds while the lease is only 5 seconds, Worker A may still be executing when the lease expires. Worker B acquires a new lease and starts refreshing too. Duplicate queries reappear.

Mitigations:

- Set leases longer than expected refresh duration, yet still bounded.
- Renew the lease while the worker remains active, checking the owner token.
- Enforce DB query timeouts so refreshes cannot run indefinitely.
- Use fencing tokens/versions to prevent older workers from overwriting newer results.
- If the lease is lost, the worker must abort or refrain from publishing results.

### Fencing Tokens Against Stale Workers

A timed lock alone cannot guarantee only one worker is still executing. Worker A may pause for a long time, its lease expires, Worker B finishes refreshing and writes the new value, and then A wakes up and overwrites it with older data.

A fencing token is a monotonically increasing number issued on each lock acquisition. The target store tracks the highest accepted token and rejects writes whose token is older than the latest accepted token. The implementation must check the token atomically at write time; merely logging a token without enforcing it on write does not protect data.

If the data source provides a reliable monotonic `version`/`updated_at`, compare-and-set conditions can reject older results. Never use a worker machine's wall-clock timestamp as a fencing token because clocks drift.

### Locks Do Not Replace Load Limits

A distributed lock prevents duplicate queries for the same key. If a thousand *different* keys expire simultaneously, a thousand concurrent refreshes can still fire. You still need service-wide or query-group semaphores/concurrency limits.

## 8. Stale-While-Revalidate Pattern with Leases

A practical flow can work as follows:

1. Read a cache entry containing `value`, `soft_expiry`, `hard_expiry`, and `source_version`.
2. If before soft expiry, return `value`.
3. If stale but before hard expiry, return the old `value` immediately.
4. Try acquiring a refresh lease for the key.
5. If acquired, refresh asynchronously with a timeout and concurrency limit.
6. If not acquired, do not launch a duplicate DB query; requests continue receiving stale data.
7. When the refresh succeeds, write the new value only if the version/fencing token is valid.
8. If the refresh fails, retain stale data within hard expiry and record metrics/errors.

Pseudocode:

```text
function readCached(key):
    entry = cache.get(key)

    if entry is null:
        return loadThroughWithCoalescing(key)

    if now() < entry.softExpiry:
        return entry.value

    if now() < entry.hardExpiry:
        triggerRefreshIfOwner(key, entry.sourceVersion)
        return entry.value

    return loadThroughWithCoalescingOrFallback(key)
```

`triggerRefreshIfOwner` must return quickly. Do not make every stale request wait to acquire the lock or wait on the DB. If the lease cannot be acquired, another worker is already refreshing; remaining requests use stale data or follow hard-expiry policy.

## 9. Refresh-Ahead and Pre-Expiration Refresh

Refresh-ahead proactively reloads data before TTL ends. You can schedule a refresh when an entry has a fraction of its lifetime left—for example, 10% TTL remaining—or when a hot key crosses an access threshold.

Advantages:

- Lowers the probability that user requests hit a cache miss.
- Spreads refresh work ahead of expiration time.
- Can prioritize high-read-frequency keys.

Risks:

- Refreshes rarely used data, wasting DB queries.
- If all entries refresh at the same fixed pre-TTL threshold, load spikes can still occur.
- Refresh-ahead can compete with live foreground traffic.

Combine jitter, concurrency limits, hotness prioritization, and refresh only keys with high likelihood of reuse.

### Probabilistic Early Refresh

For hot keys, the system can probabilistically pick a request to refresh early as TTL approaches expiration. Probability rises as remaining time shrinks. This avoids having all requests trigger at one exact timestamp.

Not every request needs to run a full refresh decision. A probability function based on remaining time, refresh cost, and access rate can decide, backed by singleflight/leases so multiple requests picking early refresh do not launch multiple jobs.

### Negative Caching

If a query returns "does not exist," caching the negative result with a short TTL prevents repeated requests from hammering the DB with identical lookup misses—for example, clients repeatedly requesting non-existent product codes.

Negative caches need short, appropriate TTLs and invalidation when a new record is created. Never cache transient DB errors as if the record does not exist; distinguish "not found" from timeouts, permission errors, and service unavailability.

## 10. Warming Up the Cache After Restarts or Deploys

A cold cache after a restart is especially risky because many keys disappear together. If warm-up scans all data the moment a service starts, it can unleash a massive DB load spike before real user traffic even arrives.

### Prioritize by Hotness

Do not preload every key. Prioritize:

- Keys with high request rates.
- Keys with expensive query costs.
- Keys on critical request paths.
- Keys predictable from historical usage or scheduled jobs.

Low-traffic keys can be loaded on demand upon their first request.

### Batched Warm-Up

A safe procedure:

1. Start a small number of warm-up workers.
2. Fetch a bounded list of priority keys.
3. Split keys into small batches.
4. Cap concurrent queries.
5. Enforce timeouts and retry budgets.
6. Pause or throttle down if the DB/replica shows saturation signals.
7. Ramp in traffic gradually based on readiness and system capacity.
8. Continue warming remaining keys in the background.

### Rolling Deployments

When deploying across multiple instances, do not let every instance run a full warm-up independently. You can:

- Use a shared cluster-wide warm-up worker.
- Partition keys by shard/partition so each worker handles its own slice.
- Use distributed leases per key group.
- Enforce cluster-wide limits instead of per-process limits alone.
- Keep shared L2 warm while each instance's L1 restarts.

If warm-up gates readiness, avoid waiting for the entire cache to populate before accepting traffic. Wait only for the minimum dataset needed for core functions; load the rest gradually.

### Staggered Startup

You can delay worker startup or traffic admission per instance by a randomized offset. This reduces all processes connecting to the DB, running migration/health queries, or warming up at the exact same instant.

Staggering does not replace rate limits. If every instance still executes the same key list a few seconds later, the load spike is simply shifted in time.

## 11. Protecting the Database with Concurrency Limits

Cache stampedes must be mitigated at multiple layers. Singleflight eliminates duplicate per-key queries; semaphores cap total refreshes; connection pools cap backend connections; backpressure caps queued requests.

Example:

```text
refreshConcurrency = 20
refreshQueueLimit  = 100
refreshTimeout     = 2 seconds

if refreshSemaphore.acquire(timeout = shortWait):
    try:
        refreshFromDatabase()
    finally:
        refreshSemaphore.release()
else:
    serveStaleOrReject()
```

The limit `20` is illustrative only. Real limits must reflect DB capacity, query type, pool size, and headroom reserved for live traffic.

### Multi-Dimensional Limits

- Service-wide: caps total refreshes.
- Per-database: prevents overloading one DB instance.
- Per-tenant: prevents one large tenant from starving others.
- Per-query-class: limits heavy aggregation queries separately.
- Per-key: allows only one concurrent refresh for the same key.

Per-key limits do not stop many different keys from refreshing together. Service-wide limits do not ensure tenant fairness. Combining multiple levels gives tighter control.

### Keep Connection Pool Headroom

Do not let background refreshes consume the entire connection pool. Use a dedicated pool or a small semaphore for refresh tasks so live requests and administrative operations still have connections.

If a pool has 100 connections, never allow 100 heavy refreshes simultaneously when the DB must also serve live traffic, replication, backups, and other jobs. Refresh limits must stay well below their allocated share of capacity.

### Bounded Queues and Load Shedding

Unbounded queues merely convert overload into latency and memory growth. Cap:

- Active running refreshes.
- Waiting refreshes.
- Maximum queue wait time.
- Maximum age of queued tasks.

When the queue is full, drop duplicate refreshes, serve stale data, reject non-essential requests, or return retryable errors with `Retry-After`. Never fire a new DB request for every item dropped from the queue.

## 12. Timeouts, Retries, and Circuit Breakers

Refreshes need dedicated timeouts. If a DB query hangs, a lease can expire while the worker still holds a connection. Timeouts free resources and stop one stalled refresh from occupying a slot indefinitely.

### Controlled Retries

When a refresh fails:

- Retry only classified transient errors.
- Use exponential backoff and jitter.
- Cap retry counts and total elapsed time.
- Avoid uncoordinated retries at every layer (client, service, proxy, job) without a shared retry budget.
- Record the last failure and next eligible attempt time.

If every request retries three times on its own, 1,000 misses can generate 3,000 queries. Apply coalescing and retry budgets before retrying.

### Circuit Breakers

When the DB repeatedly fails or latency breaches thresholds, a circuit breaker can temporarily halt launching new refreshes. Read requests may receive stale data if still within hard TTL; writes or strict-consistency reads follow dedicated policies.

A circuit breaker needs:

- `CLOSED`, `OPEN`, and `HALF-OPEN` states.
- Limited probe count during recovery testing.
- Timeouts on probes.
- Meaningful error/latency thresholds for state transitions.
- Metrics and logs showing refreshes blocked by the breaker.

Do not allow all requests to become probes simultaneously when transitioning to `HALF-OPEN`. Only a tiny number of probes should test the DB.

## 13. Multi-Tier Caches and Restarts

A common architecture combines an in-process L1 cache with a distributed L2 cache:

```text
Request
  |
  v
L1: local memory cache
  |
  | miss
  v
L2: shared cache (Redis)
  |
  | miss
  v
Database
```

L1 eliminates network hops, though each instance holds its own copy. When one instance restarts, L1 starts cold while L2 may still hold data. When Redis restarts, L2 starts cold while L1 instances may hold data of varying ages.

### Cross-Tier TTL Rules

L1 should not outlive the hard TTL of the source data. You can set L1 TTL shorter than L2 TTL and retain metadata for source version/expiry. If L2 invalidation occurs, L1 must update or expire quickly enough to meet consistency requirements.

### Unsynchronized L1 Caches

When each instance has a local cache, one instance refreshing does not automatically update other instances. Use pub/sub invalidation, versioned keys, or short TTLs. Pub/sub can drop messages while subscribers disconnect, so combine it with version checks or bounded L1 lifetimes.

### Redis Restarts and Warm-Up

Do not let all application instances query the DB simultaneously when L2 is empty. Combine:

- Serving stale L1 within permitted bounds.
- Cluster-wide rate-limited warm-up.
- Singleflight/leases for hot keys.
- TTL jitter.
- Traffic ramp-up.
- DB concurrency budgets.

If Redis persistence/replication is enabled, it reduces cache loss across restarts, yet persistence does not replace a cold-start strategy. Data can still vanish due to evictions, deployments, failovers, or flushes even with persistence enabled.

## 14. Invalidation and Refresh Race Conditions

Cache invalidation can race with refreshes:

1. Worker A reads version 10 from the DB.
2. A transaction updates the DB to version 11 and invalidates the cache.
3. Worker A writes version 10 into the cache after invalidation.
4. The cache now holds stale data even though the DB has version 11.

This is a stale write race. A refresh lock alone does not prevent it if invalidation does not participate in the same coordination mechanism.

### Using Versioning or Fencing

One approach attaches a monotonically increasing version to the data. The cache accepts writes only if the incoming version is newer than the current cached version. Invalidation can write a tombstone or minimum version so older refreshes cannot overwrite it.

Example logic:

```text
if incoming.version >= cached.version:
    write cache
else:
    discard incoming value
```

The comparison and write must be atomic. Reading the version and writing in two separate commands without CAS/scripting/transactions still leaves a race window.

### Transactional Outbox

When DB changes must synchronize with cache invalidations, write the invalidation event to an outbox table in the same transaction as the data change. A worker reads the outbox and publishes invalidations. Consumers must be idempotent and handle duplicate events.

An outbox prevents losing notifications if the DB commits and the process crashes before publishing. However, invalidation still carries propagation delay, during which the cache can be stale. Define the consistency window and how critical requests behave during it.

### Versioned Key Invalidation

Instead of deleting every related cache key, increment a namespace/tenant version. Cache keys include the active version; old entries become unreachable and expire naturally. This cuts bulk deletion cost, though versions must be managed consistently and old entries cleaned up via TTL.

## 15. Which Data May Be Served Stale?

Not all data can be served from stale caches:

| Data Type | Typically Appropriate Policy |
|---|---|
| Product catalogs, static content | Can be stale briefly if business permits |
| Statistical dashboards | Usually tolerates bounded staleness |
| Exchange rates / market prices | Needs strict freshness SLA; staleness can cause financial harm |
| Balances, quotas, payment statuses | Do not use stale data for critical write/authorization decisions |
| Access rights, token revocation states | Needs tight invalidation/freshness to avoid unauthorized access |
| Search results | May be stale within search SLA |
| Negative cache for not-found | Short TTL and invalidation when a record is created |

A cached value may be used for display without being trusted as the basis for a write. For instance, a dashboard may display a recent balance with an "as-of" timestamp, whereas a fund transfer always checks the balance inside a DB transaction.

Store metadata such as `generated_at`, `source_version`, and `stale_until` so the application layer can decide whether to serve or reject.

## 16. Reducing Refresh Cost

If a refresh still takes several seconds and heavy I/O, singleflight merely ensures it runs once; it does not make the query faster. Optimize the cache-building work:

- Read only needed columns; avoid `SELECT *`.
- Add indexes supporting filters, joins, and ordering.
- Aggregate incrementally instead of rescanning full history.
- Use materialized views or summary tables when appropriate.
- Partition refreshes by tenant/partition.
- Precompute data on a schedule instead of waiting for the first user request.
- Use consistent snapshots/versions across multi-part datasets.
- Bound payload size and serialization cost.

### Incremental Refresh

If aggregate data is derived from new events, summary rows can be updated by delta:

```sql
INSERT INTO daily_sales (sales_date, tenant_id, total_amount, order_count)
VALUES (:sales_date, :tenant_id, :amount, 1)
ON CONFLICT (sales_date, tenant_id)
DO UPDATE SET
    total_amount = daily_sales.total_amount + EXCLUDED.total_amount,
    order_count = daily_sales.order_count + 1;
```

This is a conceptual example; you must handle duplicate events, order updates/cancellations, event ordering, and idempotency to avoid double counting. Incremental refreshes reduce scans but shift cost onto the write path and can create hot keys on summary rows.

### Splitting Cache Keys

One monolithic key can force heavy queries and serialization. Split by tenant, date, category, or partition to refresh in smaller pieces. However, too many tiny keys increase metadata overhead and cache round trips. Size keys according to read patterns and aggregation boundaries.

## 17. Observing Cache Stampedes

Do not monitor only cache hit ratio. A high hit ratio can mask a handful of hot keys causing severe load spikes whenever they miss.

### Cache Metrics

- Hits, misses, stale hits, and negative hits.
- Miss rate by key namespace/tenant.
- Keys expiring per time bucket.
- Active running and queued refreshes.
- Refresh success/failure counts and duration p50/p95/p99.
- Requests coalesced by singleflight.
- Lock/lease acquire successes, contention, expirations, and renewal failures.
- Clients blocked/waiting if cache proxies or client pools are bounded.

### Database Metrics

- Query rate by fingerprint.
- Duplicate refresh queries.
- Active sessions, connection pool utilization, and acquire wait times.
- CPU, I/O latency, buffer/cache hits.
- Lock waits, deadlocks, and transaction age.
- Replication lag and log generation rate.

### Application Metrics

- Request rate by endpoint and key group.
- p50/p95/p99 latency.
- Timeouts, retries, and circuit breaker states.
- Worker/thread pool queue depth.
- Refresh concurrency and connection hold duration.
- Share of requests returning stale or degraded responses.

### Correlation

Include cache key hashes or namespaces, `refresh_id`, `trace_id`, source query fingerprints, and worker instance IDs in logs/traces. Avoid logging payloads or keys containing personal data unnecessarily. Sharing the same `refresh_id` across coalesced requests helps distinguish one background work item from many waiters.

## 18. End-to-End Example: Multi-Tenant Dashboard

A system serves 2,000 tenants. Each dashboard reads a summary cached for 10 minutes. After a deploy, new instances start up and many cache keys are lost. If all tenants open dashboards at the top of the hour, the database gets hit by thousands of aggregation queries.

### Design Before Fixing

- Fixed 600-second TTL.
- Every missing request runs its own query.
- No stale window.
- Warm-up loads all tenants simultaneously.
- Immediate retry on query timeout.

### Design After Fixing

1. TTL uses jitter within freshness limits.
2. Cache entries store soft expiry, hard expiry, and source version.
3. Requests inside the stale window receive stale data immediately.
4. Singleflight coalesces requests within each process.
5. Distributed leases limit refreshes to one owner per key across the cluster.
6. Refreshes run through a service-wide semaphore with a bounded queue.
7. Queries enforce statement timeouts and a retry budget.
8. Warm-up prioritizes hot tenants in rate-limited batches.
9. Refreshes write to cache only if the version is newer.
10. Dashboards display when data was aggregated; critical writes still read authoritative data inside transactions.

### Illustrative Comparison

Suppose 600 requests read one dashboard key within a short interval:

| Metric | Before | After |
|---|---|---|
| Requests reading same key | 600 | 600 |
| DB refresh queries | Up to ~600 | Typically 1 for that key |
| Requests served stale | 0 | Up to ~599 during stale window |
| Service-wide refresh concurrency | Unbounded | Capped by semaphore/queue |
| Retries when DB slows | Immediate multi-layer retries | Retry budget and backoff |

This is illustrative, not a promise of strictly one refresh across every network failure or lease expiration. Measure in practice and verify fencing/versioning to stop older refreshes from overwriting newer data.

## 19. Testing Cache Expiration and Cold Starts

Do not wait for production to suffer a stampede. Run controlled tests:

1. **Single hot key expiry:** expire one key receiving heavy concurrent traffic.
2. **Mass expiry:** give a large batch of keys close TTLs and apply load.
3. **Cold cache:** wipe the cache in staging and ramp traffic gradually.
4. **Rolling restart:** restart multiple instances in waves and observe warm-up.
5. **Cache outage:** disconnect the cache or inject high cache latency to test fallbacks.
6. **DB degraded:** slow down queries or cap connections to verify backpressure.
7. **Lease expiry:** make a refresh outlast its lease to verify duplicate-refresh handling and fencing.
8. **Invalidation race:** update the DB while a refresh is mid-read/write.
9. **Worker crash:** kill a worker after acquiring a lease or finishing a query before writing cache.
10. **Retry storm:** inject transient errors and confirm retry budgets do not amplify load.

Monitor DB query rates, connection utilization, lock waits, p95/p99 latency, duplicate refreshes, stale responses, and cache recovery time.

## 20. Cache Stampede Incident Response Runbook

1. **Identify the cache layer.** Is L1 local, L2 distributed, or both missing?
2. **Locate the hot key/namespace.** Are misses concentrated on one key, one tenant, or the entire cache?
3. **Find the trigger.** Synchronized TTLs, deploy, restart, eviction, flush, or bulk invalidation?
4. **Protect the DB immediately.** Cap refresh concurrency, queues, and retries; serve stale if policy allows.
5. **Coalesce refreshes.** Enable singleflight or leases for hot keys; stop individual requests from querying directly.
6. **Inspect the DB.** Check query fingerprints, active sessions, pool waits, CPU/I/O, locks, and replication lag.
7. **Restore the cache in waves.** Warm priority keys with rate limits and staggering.
8. **Verify data integrity.** Check versions, stale age, invalidations, and ensure no stale workers overwrite fresh entries.
9. **Adjust TTLs.** Add jitter/soft TTLs and refresh-ahead where appropriate.
10. **Measure post-recovery.** Compare query rates, refresh durations, p95/p99 latency, and DB headroom.

While the DB is saturated, never run a full-cache warm-up to "warm up fast." That can prolong the incident. Recover in priority order within remaining capacity.

## 21. Common Mistakes

- **Adding only TTL jitter:** fails to prevent thousands of requests from missing a single hot key together.
- **Using in-process singleflight and assuming cluster-wide coordination:** each instance can still run one refresh.
- **Distributed locks without owner tokens:** a slow worker can delete a newer worker's lock.
- **Leases shorter than query duration without fencing:** a stale refresh can overwrite newer results.
- **Serving stale data indefinitely:** data can violate freshness SLAs or business rules.
- **Running refresh-ahead on every key:** creates wasted DB load for unused data.
- **Warming up all data simultaneously:** turns the warm-up job itself into a cold-start stampede.
- **Enlarging connection pools to absorb misses:** pushes even more concurrency onto an already saturated DB.
- **Unbounded queues:** turn overload into latency spikes and memory exhaustion.
- **Immediate retries across multiple layers:** multiply query volume and trigger retry storms.
- **Falling back all misses straight to the DB during a cache outage:** turns a cache outage into a database outage.
- **Ignoring invalidation races:** a stale refresh can repopulate old data right after cache deletion.
- **Using stale data for critical writes:** risks wrong balances, permissions, or transaction states.
- **Looking only at hit ratio:** hides hot keys, duplicate refreshes, and p99 spikes.

## 22. Design and Operations Checklist

| Question | What to Verify |
|---|---|
| Which cache keys carry hot traffic? | Metrics broken down by namespace/key group |
| Are TTLs synchronized? | Jitter applied within freshness SLA |
| Are soft TTL and hard TTL defined? | Maximum stale age is bounded |
| Can stale data be served? | Datasets classified by consistency needs |
| Are concurrent requests per key coalesced? | Singleflight includes a second cache check |
| Do multiple instances coordinate refreshes? | Leases/locks verify owner tokens |
| Can a lease expire while a query runs? | Timeouts, renewals, and fencing/versioning exist |
| Is warm-up bounded? | Priority order, batching, concurrency, and rate limits exist |
| Will a cache outage flood the DB with all traffic? | Backpressure, load shedding, and bounded fallbacks exist |
| Are retries budgeted? | Backoff, jitter, and total caps enforced |
| Can refreshes exhaust connection pools? | Dedicated pool/semaphore and headroom reserved |
| Can invalidation race with refreshes? | Versioning/CAS or outbox handles ordering |
| Can the DB survive a cold start? | Mass expiry and restarts tested |
| Is effectiveness observable? | Refresh duration, duplicate queries, pool waits, and p95/p99 tracked |

## 23. Decision Principles

A cache stampede occurs when many requests rebuild data simultaneously after a miss—especially with synchronized TTLs, cache restarts, or hot-key expirations. Jitter staggers expirations across keys; singleflight coalesces requests within a process; distributed leases coordinate across instances; stale-while-revalidate avoids blocking requests; and batched warm-ups plus concurrency limits protect the database when the cache is cold.

No single technique solves every case. Combine freshness-SLA-aligned TTLs, bounded stale windows, refresh coalescing, fencing/versioning against stale writes, bounded queues, timeouts, retry budgets, and backpressure. Optimize refresh queries so each reload carries reasonable cost.

Finally, test hot-key expiration, mass expiration, rolling restarts, cache outages, and degraded DB states. Measure query rates, refresh concurrency, connection pools, lock waits, replication lag, and p95/p99 latency to confirm controlled recovery without turning a cache miss into a database outage.
