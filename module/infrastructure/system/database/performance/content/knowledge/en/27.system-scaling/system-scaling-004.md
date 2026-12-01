# Application Caching: Hit Ratio, Invalidation, and Data Freshness

Application caching keeps copies of data close to where requests are processed to reduce access time and the number of database reads. When suitable data is already in cache, the application can respond quickly without re-executing the full query. However, caching improves a system only when data is stored under the right keys, refreshed at the right time, and invalidated when the source of truth changes. A cache with a high hit ratio that serves stale data, mixes data across tenants, or causes load spikes upon expiration can still cause severe outages.

In the **DATABASE_PERFORMANCE** module, database performance optimization is grounded in workload measurement, execution plans, statistics, and data access mechanisms. The **System Scaling** chapter examines how to distribute load and reduce pressure on data sources as request volume grows. This lesson focuses on application caching: calculating hit ratios, selecting read/write policies, designing cache keys, controlling TTLs, invalidating data, evaluating freshness, and maintaining stable behavior when the cache or database fails.

After this lesson, learners will be able to:

- Explain the role of caching in the request path and distinguish application caching from the DBMS buffer cache.
- Calculate request hit ratio, miss ratio, and byte hit ratio, and assess the limitations of each metric.
- Choose cache-aside, read-through, write-through, write-behind, or refresh-ahead based on requirements.
- Design cache keys incorporating tenant, access permissions, version, and all parameters affecting the output.
- Select TTLs and expiration strategies suited to data volatility.
- Distinguish invalidation, refresh, and eviction; identify race conditions when updating data.
- Define freshness SLOs, propagation lag, and acceptable staleness bounds.
- Prevent cache stampede, cache penetration, and cache avalanche.
- Measure cache effectiveness alongside latency, DB load, network cost, and data accuracy.
- Design fallbacks and test scenarios when the cache or invalidation event pipeline is disrupted.

## 1. Where Does Caching Sit in the Request Path?

### 1.1. Purpose of Application Caching

When an application receives a request, data may be retrieved from multiple tiers:

1. Local cache inside the application process.
2. Distributed cache shared across multiple instances.
3. The source database or upstream service.
4. Supporting services required to assemble the result.

A cache holds a copy of a previously computed or read value. If the copy is still valid, the application reuses it. This can reduce:

- Queries sent to the DBMS.
- Index and data page reads.
- Network round trips between the application and the DBMS.
- CPU spent on joins, aggregations, or repeated computations.
- Latency for requests that frequently read the same data.

A cache does not make the source query faster. It reduces how often the source query is executed. On a miss, the cache still has to fetch data from the source and may also incur the overhead of populating the cache.

### 1.2. Application Cache vs. DBMS Buffer Cache

A DBMS has a buffer pool or buffer cache to keep data and index pages read from storage. An application cache typically holds business-level values or transformed results ready for the application.

Example:

- The DBMS buffer cache holds pages of the `customer` table.
- The application cache holds customer profiles keyed by customer ID.
- The application cache may hold product listings by category.
- The application cache may hold pre-aggregated results by tenant and time range.

The two layers have different purposes and consistency mechanisms. The DBMS manages pages through its storage engine; the application is responsible for defining keys, TTLs, invalidation, and authorization for business values.

### 1.3. L1 Cache and L2 Cache

A system can use multiple cache tiers:

- **L1:** local cache inside each process, usually offering low latency, though each instance maintains its own copy.
- **L2:** shared distributed cache, such as Redis or Memcached, shared across multiple instances.
- **Source:** the DBMS or source service holding authoritative data.

The read path can look like:

~~~text
Request
   |
   v
L1 local cache
   | hit
   +----------------------> Return value
   |
   | miss
   v
L2 distributed cache
   | hit
   +----------------------> Fill L1 -> Return value
   |
   | miss
   v
Database / source service
   |
   +----------------------> Fill L2 -> Fill L1 -> Return value
~~~

L1 reduces network calls to L2, but it can retain stale data after L2 has been updated. With multiple instances, invalidation must propagate to all L1 caches or L1 must use a very short TTL. Another approach is embedding a version into the key so stale copies are no longer referenced.

### 1.4. A Cache Is Not the Source of Truth

In most business systems, the DBMS or upstream service remains the authoritative source of truth. A cache is a disposable copy that can be deleted, expired, or lost on restart.

The application must handle cases where:

- The key does not exist yet.
- The key has expired.
- A cache node is unavailable.
- The cached value cannot be read or deserialized.
- The cache returns an older version.
- Invalidation events are delayed or lost.

Never rely on a cache to guarantee durable writes. If business rules require durability, confirm the commit at the authoritative source.

## 2. Hits, Misses, and Calculating Hit Ratios

### 2.1. Request Hit Ratio

A cache hit occurs when a key is requested and a valid value is returned from the cache. A cache miss occurs when the key does not exist, has expired, was evicted, or cannot be used.

Request hit ratio:

\[
HitRatio = \frac{Hits}{Hits + Misses}
\]

Miss ratio:

\[
MissRatio = 1 - HitRatio
\]

For example, in one minute the cache receives 100,000 reads; 92,000 hit and 8,000 miss:

\[
HitRatio = \frac{92.000}{100.000} = 92\%
\]

This metric is easy to track and useful when requests have roughly uniform cost. However, a 92% hit rate does not automatically mean the cache reduced DB load by 92%.

### 2.2. Request Hit Ratio Can Mask True Cost

Suppose 90,000 hits only read a tiny configuration entry, while 10,000 misses scan a large dataset and run heavy joins. The hit ratio is 90%, yet the DBMS may still bear most of the CPU and I/O load.

Conversely, a cache with a 60% hit ratio can substantially cut load if the hits avoid very expensive queries.

Therefore, also track:

- CPU and elapsed time of queries replaced by the cache.
- Logical reads and physical reads avoided.
- Bytes read from the DBMS.
- Request volume and concurrency at the origin.
- p50, p95, and p99 latency.
- Cost of cache operations, serialization, and networking.

### 2.3. Byte Hit Ratio

For data with widely varying sizes, you can measure hit ratio by bytes:

\[
ByteHitRatio =
\frac{BytesServedFromCache}
{BytesServedFromCache + BytesFetchedFromSource}
\]

For example, if the cache hits 80% of requests but the misses carry large payloads, the byte hit ratio might be only 35%. This indicates the cache avoids many small reads while most data volume still comes from the source.

Clearly define which layer's bytes are measured: in-memory object size, serialized payload size, or network bytes transferred. Never mix incompatible units in the same calculation.

### 2.4. Origin Offload and Cache Effectiveness

A useful operational metric is source load reduction:

\[
OriginOffload =
1 - \frac{OriginRequestsWithCache}
{OriginRequestsWithoutCache}
\]

Calculating this accurately requires a reliable baseline or counterfactual model. In practice, you can compare origin query counts before and after a change under comparable workloads, or track requests served by the cache without hitting the source.

Cache effectiveness should reflect system-wide outcomes:

- How much DBMS CPU, I/O, and query executions were saved?
- How much did user-facing latency drop?
- How much network and memory cost did the cache add?
- Did stale or incorrect data rates increase?
- If the cache goes down, can the origin survive fallback traffic?

### 2.5. Measuring by Keyspace and Workload Group

An aggregate ratio can hide hot keys or ineffective data segments. Break down metrics by:

- API endpoint group or query fingerprint.
- Tenant or customer tier if policy permits.
- Data category: configuration, profile, catalog, aggregated results.
- Payload size.
- TTL class.
- Cache tier (L1/L2).
- Outcome: hit, miss, expired, evicted, and error.

Do not place individual IDs or sensitive data in high-cardinality metric labels. Use grouping classifications and sampling to avoid overloading the monitoring system.

## 3. Common Read and Write Policies

### 3.1. Cache-Aside (Lazy Loading)

In cache-aside, the application explicitly checks the cache. On a miss, it queries the source and writes the result into the cache:

~~~text
1. GET key from cache
2. If hit: return value
3. If miss:
   a. Read DBMS or authoritative source
   b. Store value in cache with TTL
   c. Return value
~~~

Example pseudocode:

~~~java
CustomerProfile getCustomer(long customerId) {
    String key = "customer-profile:" + customerId;

    CustomerProfile cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    CustomerProfile loaded = repository.findProfile(customerId);
    if (loaded != null) {
        cache.set(key, loaded, ttl);
    }
    return loaded;
}
~~~

Advantages:

- Caches only data that is actually requested.
- Simple to implement and observe.
- If the cache fails, the application can still read from the source.

Disadvantages:

- Misses add latency because the path must query the source and then write to the cache.
- Multiple concurrent misses on the same key can hit the source simultaneously.
- Data can go stale if invalidation is mishandled.
- The cache starts cold before traffic arrives.

### 3.2. Read-Through

With read-through, the application treats the cache as the read provider; the cache layer invokes a loader on a miss. The loader is responsible for reading the source and populating the cache.

This decouples caching logic from business code, but you must understand how the cache layer handles concurrency, timeouts, exceptions, TTLs, and origin errors. Some local caching libraries provide built-in loaders; distributed systems often require a service wrapper.

### 3.3. Write-Through

With write-through, writes pass through the cache layer, updating both the cache and the source as part of that mechanism's workflow.

The benefit is that cached data is updated right on the write path if the operation completes. However, not every implementation provides an atomic transaction across cache and DBMS. If the DB commits and the cache update fails, or vice versa, the two stores can diverge.

Define write ordering, retries, and recovery procedures. Never describe write-through as a distributed transaction unless a protocol actually guarantees atomicity.

### 3.4. Write-Behind (Write-Back)

With write-behind, the application writes to the cache first, and the cache or background worker flushes changes to the source asynchronously. This can coalesce multiple writes and reduce DBMS load, but the cache becomes the holder of uncommitted changes relative to the source.

Risks:

- Cache node crashes before flushing.
- Background writer lags or fails.
- Changes are flushed out of order.
- Retries cause duplicate writes if operations are not idempotent.
- Direct readers of the source see stale values.
- Difficult to guarantee durability and read-your-writes.

Use write-behind only when business semantics tolerate write delay and you have durable queues/logs, retries, deduplication, ordering, and clear recovery procedures. Never use write-behind for financial data or critical state merely to reduce query counts.

### 3.5. Refresh-Ahead

Refresh-ahead proactively reloads a key before expiration or before the next request arrives, based on access frequency and source load cost. This can reduce miss latency for hot keys.

Cap refresh concurrency. Refreshing every key at once or refreshing keys no longer in demand creates wasted load on both the source and the cache. Refreshes should use versioning or compare-and-set so stale loads do not overwrite newer data.

### 3.6. Policy Comparison

| Policy | On Read | On Write | Key Considerations |
|---|---|---|---|
| Cache-aside | App checks cache then reads source on miss | App updates source and invalidates/updates cache | Simple, must handle races and stampedes |
| Read-through | Cache invokes loader on miss | Depends on mechanism | Decouples loader, requires concurrency control |
| Write-through | Reads from cache | Updates cache and source in one flow | Understand atomicity and partial failures |
| Write-behind | Reads from cache | Writes cache first, flushes source later | Durability, ordering, and retries are complex |
| Refresh-ahead | Reads from cache | Refreshes before expiration | Avoid wasted refreshes and overwriting newer versions |

## 4. Designing Correct and Safe Cache Keys

### 4.1. Keys Must Represent Every Input Affecting Output

A cache key must include every parameter that changes the returned value. For example, a product list may depend on:

- Tenant.
- User or permission group.
- Locale/language.
- Currency.
- Filters.
- Sort order.
- Page or cursor.
- Schema or calculation algorithm version.
- Feature flag state.

Omitting any dimension can cause the application to return another tenant's data, the wrong language, or results not filtered by permissions.

Example key:

~~~text
product-list:v3:tenant-42:locale-vi-VN:currency-VND:category-8:sort-price-asc:page-1
~~~

Production keys should be normalized, bounded in length, and free of raw sensitive data in key names.

### 4.2. Access Permissions Must Be Included in the Cache Boundary

If outputs depend on user permissions, two common approaches are:

- Cache permission-neutral underlying data, then enforce authorization on every request.
- Cache permission-filtered results with a key containing the security scope or permission version.

Never share the same key across two users with different permissions if the cached value is already permission-filtered. Never treat a cache hit as proof of authorization; access control must still run per the application's security model.

### 4.3. Normalizing Keys and Parameters

Equivalent parameters must produce a stable key. For instance, identical filters serialized from an unordered map in different key orders can generate two distinct keys.

Best practices:

- Canonicalize parameter ordering.
- Normalize timezones and date formats.
- Normalize case if semantics are case-insensitive.
- Distinguish `null`, empty string, and omitted parameters.
- Include the key schema version.
- Hash long parameter segments while preserving enough metadata for diagnostics.

### 4.4. Cardinality and Cache Pollution

An endpoint with millions of distinct filter combinations can create an enormous keyspace. If each key is accessed only once, the cache fills with low-value entries and evicts hot keys.

Inspect:

- Unique keys created per hour.
- Access frequency per key.
- Share of keys accessed only once.
- Object sizes.
- Eviction rate.
- Memory fragmentation or metadata overhead.

Do not cache every query result automatically. Select datasets with high reuse and significant origin cost.

## 5. TTL, Expiration, and Data Freshness

### 5.1. TTL Is a Lifetime Bound

TTL (time to live) defines how long an entry is considered valid from the time it is written or refreshed. Once TTL expires, the cache may delete the entry immediately or stop serving it, depending on the implementation.

TTL bounds how long a stale copy can survive if an invalidation is missed. However, TTL does not guarantee that changes appear right after commit. With a 10-minute TTL, data can be nearly 10 minutes stale in the worst case, plus any refresh or propagation delay depending on policy.

### 5.2. Choosing TTL by Volatility and Staleness Impact

TTL should reflect:

- Source data mutation frequency.
- Tolerance for stale data.
- Origin query cost.
- Reuse count within the TTL window.
- Reliability of invalidation.
- Business impact if stale values are returned.

Illustrative examples:

| Data Type | Characteristics | Policy to Consider |
|---|---|---|
| Low-churn catalog | High reuse, rare edits | Long TTL plus invalidation on admin updates |
| Feature configuration | Needs fairly fast propagation | Short TTL or event-driven invalidation |
| Customer profile | Changes per business actions | Moderate TTL, versioning/invalidation |
| Price and inventory | Changes frequently, direct impact | Short TTL, events, or origin reads for decisive actions |
| Dashboard metrics | Tolerates delay | TTL aligned with aggregation cadence and freshness SLO |

Do not apply sample TTLs mechanically. Datasets with identical mutation rates may still need different freshness guarantees due to differing business consequences.

### 5.3. Absolute TTL vs. Sliding Expiration

- **Absolute TTL:** the entry expires after a fixed duration from creation or refresh.
- **Sliding expiration:** each access extends the expiration deadline.

Sliding expiration keeps hot keys cached, yet an infrequently changing key can persist indefinitely if continuously accessed. If source data changes and invalidation fails, stale values can keep getting served. Therefore, sliding expiration should carry a hard maximum age or pair with versioning/invalidation.

### 5.4. TTL Jitter

If millions of keys are written at the same time with the exact same TTL, they can expire simultaneously and trigger an origin spike. TTL jitter adds a small random offset to spread out expiration times.

For example, a base 10-minute TTL can include a defined random +/- jitter window. Keep jitter within the freshness SLO. Never add jitter that pushes staleness beyond what the business allows.

### 5.5. Freshness Differs from TTL

Freshness measures how close cached data is to the current authoritative state. TTL is only a mechanism bounding entry age. An entry with remaining TTL can still be stale if the source changed right after the entry was populated.

Track:

- Entry age: age of the copy currently served.
- Source version: version or sequence of the authoritative record.
- Invalidation lag: time from commit until the cache receives invalidation.
- Refresh lag: time from when a refresh is needed until the new value is ready.
- Stale response rate: share of requests receiving data older than allowed.

A freshness SLO might state, for example: 99% of catalog reads observe data less than 60 seconds old, while inventory checks before order confirmation must read the origin or re-verify inside a transaction. This is only an example of how to define an SLO, not a universal default.

### 5.6. Stale-While-Revalidate

With stale-while-revalidate, the cache continues returning an expired value within a bounded stale window while a background worker refreshes the data. This reduces latency and prevents multiple requests from blocking on the refresh.

Use this only when business rules allow stale data within that window. Decisive operations like checking balances, access rights, final prices, or available inventory require stricter freshness rules. Stale data can be used for initial display and then re-verified before committing an action.

## 6. Invalidation and Updating Data

### 6.1. Eviction, Expiration, and Invalidation Differ

- **Eviction:** the cache removes an entry to free memory, e.g., via LRU/LFU or an admission policy.
- **Expiration:** an entry expires based on its TTL.
- **Invalidation:** the application actively marks or deletes an entry because source data changed.
- **Refresh:** reading the new value from the source and repopulating the cache.

Eviction does not mean the data was wrong; the entry was simply dropped for space. Expiration is time-driven. Invalidation is tied to data mutations. Refresh produces a new value.

### 6.2. Cache-Aside on Writes

A common flow:

~~~text
1. Update record in DBMS
2. COMMIT transaction
3. Delete or mark cache key stale
4. Next request misses and reads new data from DBMS
5. Populate cache with new version
~~~

Updating the DB first and invalidating afterward avoids deleting the cache while the source transaction might still roll back. However, between commit and invalidation, requests can read stale values. If invalidation events are emitted asynchronously, that window can widen.

For flows needing immediate read-your-writes, the application can return the committed value directly from the write path, read from the origin on the next request, or use versions to reject stale entries.

### 6.3. Race Condition: Stale Value Repopulated After Invalidation

A common scenario:

1. Request A misses the cache and reads the old value from the DB.
2. Request B updates the DB and commits the new value.
3. Request B deletes the cache key.
4. Request A resumes and writes the old value into the cache after the key was deleted.
5. Subsequent requests receive the stale value until TTL expires or another invalidation occurs.

This is a race condition between a loader and a writer. Simply deleting after commit is not enough to eliminate all stale repopulation cases.

### 6.4. Ways to Mitigate Stale Repopulation

Techniques include:

- **Versioned values:** store a version alongside the value and accept writes only if the version is newer than the current one.
- **Generation keys:** include a generation/version in the key; on update, increment the generation so old entries are no longer referenced.
- **Per-key lock or singleflight:** allow only one loader to populate a key at a time; writers can coordinate with loaders.
- **Write fence:** the writer sets a new marker/version before a loader is allowed to publish its result.
- **Compare-and-set:** write to cache only if the token/version still matches.
- **Short TTL and refresh:** limit the blast radius if a race still occurs.

Distributed locks require leases, timeouts, and fencing tokens; a lock expiring while a loader is still running can allow two loaders concurrently. Never treat a distributed lock as an absolute guarantee without fencing or versioning.

### 6.5. Invalidating by Key, Tag, or Entity Version

A single change can affect many cache keys. For instance, renaming a product can affect:

- Product detail cache.
- Category listings.
- Search results.
- Brand summary pages.

Options:

- Enumerate and delete dependent keys.
- Use tags to group keys by entity or dataset.
- Increment the version of an entity or collection.
- Use a generation number for an entire namespace.

Synchronously deleting millions of keys during a write transaction can cause severe latency and cache load. Versioned namespaces or tag-based invalidation can lower the cost, though you must manage leftover old keys and generation lifecycles.

### 6.6. Transactional Outbox and CDC

If an application updates the DB and then publishes an invalidation event separately, the DB commit can succeed while publishing fails. A transactional outbox solves this by writing business data and the event record in the same DB transaction. A worker reads the outbox and publishes events, retrying until processed.

Change Data Capture (CDC) can capture changes from the transaction log to trigger invalidation or cache updates. Verify:

- Event ordering per entity or partition.
- Duplicate delivery.
- Consumer retries and dead-letter queues.
- Consumer lag.
- Out-of-order event processing.
- Cache rebuild after outages.
- Idempotency of invalidation operations.

Consumers should be idempotent: reprocessing the same event must not corrupt state. If an event arrives late, versions help ignore stale invalidations or prevent overwriting newer data.

## 7. Cache Stampede, Penetration, and Avalanche

### 7.1. Cache Stampede

A cache stampede occurs when a hot key expires or is evicted and many requests miss simultaneously and query the source at once. A key that previously reduced 1,000 queries/sec to nearly 0 can suddenly send 1,000 queries/sec into the DBMS.

Mitigations:

- Singleflight: coalesce multiple concurrent requests for the same key into a single load.
- Per-key locks with leases and fencing.
- Refresh-ahead before expiration.
- Stale-while-revalidate within an allowed stale window.
- TTL jitter to stagger expirations.
- Bounded loader concurrency.
- Request coalescing at the gateway or cache layer.

Do not use a single global lock across all keys if it forces independent keys to wait on each other.

### 7.2. Cache Penetration

Cache penetration happens when requests repeatedly query non-existent keys or uncacheable data. Every request bypasses the cache to hit the source, often caused by random IDs or bot scans.

Mitigations:

- Negative caching: cache "not found" results with a short TTL.
- Validate ID formats and ranges before querying the DB.
- Rate limit by client/tenant.
- Bloom filters or membership structures to reject keys guaranteed not to exist.
- Track miss rates by key group and request source.

Negative caching must distinguish "does not exist" from transient errors, timeouts, or denied access. Never cache a DBMS exception as if the record does not exist.

### 7.3. Cache Avalanche

A cache avalanche occurs when many keys expire or cache nodes fail simultaneously, sending a massive wave of requests to the source. Causes include uniform TTLs, cache restarts, network drops, or deployments wiping all local caches.

Mitigations:

- TTL jitter.
- Concurrency-bounded warm-up.
- Proper key distribution and sharding.
- Rate limiting and admission control at the source tier.
- Bounded fallbacks and circuit breakers.
- Serving stale values within an allowed window.
- Testing cache cold-starts and node failures.

### 7.4. Comparing the Three Failure Modes

| Phenomenon | Common Cause | Primary Mitigations |
|---|---|---|
| Stampede | One or a few hot keys miss together | Singleflight, locks, stale refresh |
| Penetration | Many non-existent keys repeatedly miss | Negative caching, validation, Bloom filters |
| Avalanche | Many keys or the whole cache become invalid at once | TTL jitter, warm-up, load shedding |

## 8. Consistency Across Instances and Cache Tiers

### 8.1. The Distributed Copies Problem

When an application runs multiple instances, each instance may keep an L1 local cache. If one instance updates data, other instances do not automatically know their local copies are stale.

Example:

1. Instance A reads customer profile version 12 and stores it in L1.
2. Instance B updates the profile in the DBMS, creating version 13.
3. B deletes the key in L2 without sending invalidation to A's L1.
4. A keeps returning version 12 on subsequent requests.

L1 TTL caps how long stale data survives, yet it does not eliminate the stale window right after commit.

### 8.2. Broadcast Invalidation

Events can be broadcast on data changes so instances delete or mark related keys stale. Common transports include message brokers, pub/sub, CDC, or event streams.

Design requirements:

- Events carry entity ID and version.
- Consumers handle events idempotently.
- Per-key event ordering is preserved where needed.
- Consumers track offsets or checkpoints.
- Consumer lag is observable.
- Rebuild or full-refresh mechanisms exist when events are missed.
- TTL acts as a final safety net.

Fire-and-forget pub/sub delivered only to connected subscribers is usually insufficient if subscribers can go offline. Durable event logs, replay, or resync mechanisms are needed.

### 8.3. Versioned Keys Invalidate Old Copies Indirectly

Instead of relying solely on fixed keys, embed the version into the key:

~~~text
customer-profile:customer-42:version-13
~~~

A metadata key or version store tracks the active version. When an entity updates, the version increments from 12 to 13. New requests look up the active version and read only the version-13 key; version 12 may still sit in cache, yet it is no longer referenced.

This avoids some races where an old loader tries to overwrite the current key. However, the version metadata itself must be updated reliably and read with sufficient consistency. If version lookups are also cached too long, staleness can persist.

### 8.4. Local L1 and Distributed L2

When combining L1 and L2, define:

- Maximum L1 TTL?
- Are L2 invalidations broadcast to all L1 caches?
- When L2 is down, may L1 keep serving?
- Does an L1 value carry a version to compare against L2?
- When an instance restarts, will cache warm-up cause load spikes?
- How long can two instances return different versions?

A practical policy often combines a short L1 TTL, a longer L2 TTL, and invalidation events to evict L1 early. For access-sensitive data or business-decisive state, query the source or enforce stronger versioning.

## 9. Choosing Consistency Levels and Allowed Staleness

### 9.1. Eventual Consistency

With eventual consistency, replicas/caches can differ temporarily but converge once updates stop and change propagation completes.

This model commonly fits:

- Product catalogs.
- Display content.
- Dashboard data.
- Aggregate statistics.
- Configuration that tolerates gradual propagation.

Define target convergence times and how delayed or lost events are handled.

### 9.2. Read-Your-Writes

Read-your-writes means that after a user updates data successfully, subsequent reads by that same user observe the change.

This can be satisfied by:

- Returning the committed value directly from the write path.
- Bypassing the cache for a short window after writing.
- Passing the version returned from the write into subsequent read requests.
- Reading from the primary or a source whose version is at least the committed version.
- Updating the cache with the new version after transaction commit.

Do not assume asynchronous invalidation immediately guarantees read-your-writes.

### 9.3. Monotonic Reads

Monotonic reads ensure a client never sees an older version after observing a newer version. If the first request is served from a replica or cache at version 13, a later request must not regress to version 12.

You can pass a version token in session/request context, use sticky routing to a qualifying source, or enforce a minimum version before serving from cache. This matters when traffic spans multiple application instances and replicas.

### 9.4. Bounded Staleness

Bounded staleness enforces an explicit limit on data age or update lag. For example, a dashboard may tolerate up to 2 minutes of lag; a product page may tolerate 30 seconds.

Bounds must be measured from source commit to when the cache serves the new version, not just inferred from configured TTLs. Invalidation queue lag, consumer downtime, and refresh duration all count.

### 9.5. When Must You Read the Source?

A cache should not drive decisions where stale data carries high business risk if the workflow requires the latest confirmation.

Examples:

- Checking balance before posting a financial transaction.
- Confirming inventory before finalizing an order.
- Checking access permissions that may have just been revoked.
- Confirming order state before an irreversible transition.
- Enforcing quotas or limits that require exact accounting.

Caches can support UI display or hints, while the final commit step verifies inside a transaction or appropriate synchronous check.

## 10. Cache Capacity, Eviction, and Admission

### 10.1. Caches Have Finite Memory Budgets

Every entry consumes memory for its key, value, metadata, expiration, object headers, and management structures. A 1 KB payload can consume well over 1 KB of actual RAM.

Memory estimation:

\[
CacheMemory \approx
\sum_{i=1}^{N}(KeyBytes_i + ValueBytes_i + Metadata_i)
\]

Also account for replication, allocator fragmentation, client buffers, and cache server overhead. Measure real memory usage under load rather than summing serialized payload sizes alone.

### 10.2. Eviction Policies

When exceeding its budget, a cache must select entries to remove. Common policies:

- **LRU:** evicts the least recently used entries.
- **LFU:** prioritizes keeping entries with high access frequency.
- **TTL-based:** removes expired entries.
- **Size-aware:** weighs entry size against reuse value.
- **Admission policy:** decides whether a new entry should enter the cache at all.

LRU matches temporal locality well, though a large scan can flush hot keys out. LFU can retain historically hot keys and react slowly to workload shifts unless frequency decays over time. Hybrid policies like TinyLFU help curb cache pollution.

### 10.3. Admission Control for Caches

Not every miss deserves to be cached. A key read once can displace a key read thousands of times.

Consider caching only when:

- The key has sufficient access frequency.
- The value is expensive to compute or query from the source.
- The payload stays within size bounds.
- The data has a clear TTL and semantics.
- The cache has capacity and the workload group is permitted to use it.

For large records, cache metadata or frequently accessed fields instead of entire LOBs. Monitor the ratio of single-read keys and evicted bytes.

### 10.4. Serialization and Schema Versioning

Distributed caches typically store serialized values. When deploying a new application version, object structures may change. If new code reads an incompatible old payload, decoding failures can break requests or trigger mass misses.

Mitigations:

- Include a schema version in keys or payloads.
- Support reading multiple versions during rollouts if necessary.
- Use versioned formats with forward/backward field compatibility.
- Set TTLs to phase out old payloads.
- Avoid flushing the entire cache at once unless necessary.
- Plan rate-limited warm-up.

Do not use Java native serialization or implementation-coupled formats without evaluating compatibility and security. Validate payload provenance and avoid deserializing untrusted data.

## 11. Operating When the Cache or Source Fails

### 11.1. A Cache Outage Must Not Bring Down the Source

If the cache stops working, every request can hit the DBMS simultaneously. A system handling 10,000 requests/sec behind a cache can suddenly push most of that traffic onto the origin.

Prepare:

- Concurrency limits on fallback requests to the DBMS.
- Admission control and bounded queues.
- Circuit breakers for both cache and origin.
- Short, appropriate timeouts on cache calls.
- Retries with exponential backoff and jitter.
- Stale fallback when data tolerates staleness.
- Graceful load shedding or retryable error responses.
- Capacity planning for cache cold-starts.

Never retry endlessly or in synchronized bursts. Retry storms make both the cache and the DBMS harder to recover.

### 11.2. Stale Fallback

If the cache server is unreachable while the process holds a local copy within a tolerable stale window, the application may keep serving that value if business rules permit. Surface or record metrics indicating stale data is being served.

Never serve stale fallback for data where permissions were revoked or decisive state changed if doing so creates risk. Each dataset needs its own freshness policy.

### 11.3. Circuit Breakers and Bulkheads

A circuit breaker temporarily stops calling a failing dependency so requests do not repeatedly block waiting for timeouts. After a cooldown, the system probes with limited traffic.

Bulkheads isolate resources by workload or dependency—for example, separate pools for cache refreshes and OLTP DB queries. If refreshes stall, they must not exhaust threads or connections serving OLTP.

Avoid synchronized circuit breaker trips/recoveries across all instances. Jitter and staggered retry probing prevent all instances from hammering a recovering dependency at the same instant.

### 11.4. Cache Warm-Up

After a restart or cache flush, warm-up reduces misses during the initial phase. However, preloading all hot keys at once can trigger a massive query spike.

Best practices:

- Select high-frequency, high-value keys.
- Warm up in batches with bounded concurrency.
- Prioritize data needed for upcoming traffic.
- Monitor DBMS load during warm-up.
- Allow normal requests to participate in populating the cache.
- Do not retain entries if data has expired or versions are no longer valid.

## 12. Measuring Caching in Database Systems

### 12.1. Essential Metric Groups

A cache dashboard should include:

| Group | Metrics | Meaning |
|---|---|---|
| Traffic | Hits, misses, sets, deletes | Cache utilization |
| Ratios | Request hit ratio, byte hit ratio | Share of requests/bytes served from cache |
| Origin | DB query count, CPU, logical/physical reads | How much load the cache removes from DB |
| Latency | Cache get p95/p99, source query p95/p99 | Cost of each read path |
| Freshness | Entry age, source version, invalidation lag | How stale served data is |
| Memory | Used memory, key count, evictions | Capacity pressure |
| Incidents | Timeouts, errors, reconnects, failovers | Cache reliability |
| Concurrency | Loader concurrency, lock waits, queue depth | Risk of stampede and contention |
| Outcomes | Stale response rate, correctness checks | Returned data quality |

### 12.2. Measuring Under Comparable Load Windows

Comparing hit ratios before and after a deployment without controlling the workload can mislead. Traffic mix, tenant mix, time of day, and warm vs. cold cache states all matter.

When benchmarking, hold constant:

- Request mix and key distribution.
- Read/write ratio.
- Number of application instances.
- Cache capacity and TTLs.
- Concurrency level.
- Source data and statistics.
- Warm-up duration.
- Measurement window long enough to observe expirations and evictions.

### 12.3. High Hit Ratio Yet Poor Latency

A cache with a high hit ratio can still exhibit bad latency due to:

- Distant cache servers or high network RTT.
- Oversized objects causing expensive CPU deserialization.
- Cache `get` contention or hot keys.
- L1 misses hitting a slow L2.
- Cache hits still followed by DB verification calls.
- Misses on a few very expensive queries dominating p99.
- Parallel cache refreshes competing for CPU or network.

Measure latency per tier and per key group. Hit ratio never replaces a latency histogram.

### 12.4. A Cache Hit Does Not Mean Zero Query Cost

Even on a hit, the application may still need to:

- Verify authorization.
- Validate versions.
- Deserialize payloads.
- Map objects.
- Convert timezones or currencies.
- Build responses.
- Transfer data over the network to the client.

Caching lowers certain costs, but it does not eliminate the rest of the request path.

## 13. Real-World Scenario: High Hit Ratio Yet Stale Data After Updates

### 13.1. Symptom

An e-commerce system caches product profiles in L1 inside each application instance and in L2 in Redis. Dashboards show a 96% request hit ratio and noticeably lower DB query counts. Yet after staff update product prices or statuses, some users still see old prices for several minutes.

### 13.2. Investigation

The operations team discovers:

- The write path commits data to the DBMS.
- Post-commit, the service publishes an invalidation message over pub/sub.
- One application instance briefly lost its subscriber connection.
- Pub/sub does not persist missed events for replay upon reconnect.
- That instance's L1 keeps the old price until its 5-minute TTL expires.
- Monitoring tracked only hits/misses, not entry age or invalidation lag.

A high hit ratio reflects copy reuse, not copy freshness.

### 13.3. Experimental Changes

1. Include the source version in invalidation events.
2. Use a durable event stream or outbox so instances can replay missed events.
3. On subscriber reconnect, detect the missing offset range and resync.
4. Shorten L1 TTL to bound the stale window while the event pipeline recovers.
5. Add metrics for consumer lag, entry age, and stale response rate.
6. For price-locking actions, verify the version from the origin before committing the order.
7. Use generation keys for product groups when collection-level invalidation is needed.

### 13.4. Illustrative Results

| Metric | Before | After Experiment |
|---|---|---|
| Request hit ratio | 96% | 94% |
| Invalidation lag p99 | Not measured | 2.5 seconds |
| Stale responses after update | Up to nearly 5 minutes | Under 3 seconds in test |
| Product profile DB queries | Low | Slight increase |
| Listing page p95 latency | 42 ms | 45 ms |

These figures are illustrative. The hit ratio dropped slightly due to a shorter L1 TTL and stricter invalidation, while freshness improved substantially. For sensitive business actions, the system also verifies source versions at final decision time.

## 14. Process for Designing and Verifying Caching

You can follow this sequence:

1. **Identify data:** which keys are read repeatedly and which origin queries are expensive?
2. **Define freshness:** how stale can data be, and which actions require origin verification?
3. **Design keys:** include tenant, security scope, filters, locale, version, and all output-affecting dimensions.
4. **Choose policy:** cache-aside, read-through, write-through, write-behind, or refresh-ahead.
5. **Select TTL:** based on volatility, staleness impact, and invalidation reliability.
6. **Design invalidation:** key/tag/version, outbox or CDC, retries, and replay.
7. **Handle concurrency:** singleflight, locks/fencing, bounded loaders, and TTL jitter.
8. **Set cache limits:** memory budget, max object size, admission, and eviction.
9. **Design fallbacks:** cache outages, origin overload, stale windows, and circuit breakers.
10. **Instrument:** hits/misses, byte ratio, entry age, invalidation lag, latency, DB load, and evictions.
11. **Benchmark:** warm/cold cache, read/write mix, key skew, and concurrency.
12. **Fault injection:** cache loss, subscriber drops, duplicate/out-of-order events, node restarts, and source timeouts.
13. **Verify data correctness:** read-your-writes, permissions, no tenant leakage, and no overwriting newer versions with older ones.
14. **Post-deployment monitoring:** freshness SLOs, DB query load, p95/p99 latency, and memory cost.

### 14.1. Test Matrix

| Scenario | Expected Behavior to Verify |
|---|---|
| Key missing | Loader runs only a controlled number of times |
| Hot key just expired | No stampede occurs |
| Many keys expire simultaneously | TTL jitter and admission control protect the origin |
| Entity updated | Invalidation/versioning ensures new requests see updated data |
| Stale loader finishes late | Does not overwrite newer version entry |
| Consumer disconnects | Replay or rebuild restores invalidation |
| Cache node down | Fallback does not overload the DBMS |
| Cache cold-start | Warm-up stays rate-limited |
| Different tenant user | Never receives wrong tenant's cached entry |
| Permission revoked | Requests cannot use unauthorized cached copies |
| Payload schema changes | Older cached versions are handled safely |
| Client retries same write | No corrupted state from events or duplicate writes |

### 14.2. Acceptance Criteria

A cache design is acceptable when:

- DB query count or origin cost drops under an equivalent workload.
- p95/p99 latency meets targets.
- Hit ratio and byte hit ratio are interpreted with consistent units.
- Freshness SLOs are measured and met.
- Invalidation events are not silently lost.
- Stampedes, penetration, and avalanches are controlled.
- Cache outages do not crash the origin.
- Memory usage and evictions stay within budget.
- Access permissions and tenant isolation remain intact.
- Recovery works via restarts, event replay, and bounded warm-up.

## 15. Common Mistakes

**Optimizing only for hit ratio.**  
A high hit ratio does not prove low latency, proportional DB load reduction, or fresh data.

**Setting overly long TTLs just to raise hits.**  
Long TTLs extend how long stale data is served whenever invalidation fails.

**Deleting cache entries before DB commit.**  
Concurrent requests can reload the old value before the transaction commits.

**Assuming post-commit key deletion prevents all races.**  
An older loader can finish late and write the stale value back after invalidation.

**Using non-replayable pub/sub as the sole invalidation channel.**  
Disconnected instances miss events and serve stale L1 data until TTL expires.

**Sharing cache keys across tenants or permission levels.**  
Risks cross-tenant data leaks or returning improperly filtered results.

**Caching every query.**  
Rarely reused keys and large payloads pollute the cache and evict hot keys.

**Omitting negative caching.**  
Repeated lookups for non-existent IDs can push full traffic down to the DBMS.

**Giving all keys the exact same TTL.**  
Simultaneous expiration across many keys can trigger an avalanche.

**Using distributed locks without fencing.**  
An old loader can still write after its lease expires and a new loader has started.

**Unbounded fallback during cache outages.**  
The DBMS may receive the entire traffic volume previously absorbed by the cache.

**Caching state required for exact decisions.**  
Stale balances, inventory, permissions, or final prices can cause business errors.

**Not versioning cached payloads.**  
New deployments may fail to decode old objects and trigger mass misses.

## 16. Conclusion

Application caching reduces origin queries and latency when data is reused, yet effectiveness must be judged by hit ratio, byte hit ratio, DB load, latency, and freshness together. Cache keys must capture every parameter affecting the output, including tenant and security scope. TTL bounds entry age, while invalidation and versioning govern how source changes propagate.

Cache-aside is a common starting point, provided you handle loader/writer races, coalesce concurrent key requests, emit durable invalidations, and bound stale windows. L1/L2 tiers require synchronization or well-chosen TTLs. When the cache fails, fallback traffic must be bounded so the DBMS is not overwhelmed. For data carrying high business risk, caches should assist display or acceleration while final decisive steps verify against the required consistency model.

A good cache does more than score high hits. It serves the right data to the right tenant within acceptable staleness bounds, cuts origin cost, and keeps the system stable across expirations, node losses, and dropped events.

## Self-Check Questions

1. How does an application cache differ from a DBMS buffer cache in purpose and data unit?
2. How can request hit ratio and byte hit ratio lead to different conclusions?
3. Why does a high hit ratio not guarantee proportional DBMS load reduction?
4. How do cache-aside and read-through differ in which component loads missing data?
5. What durability, ordering, and retry mechanisms does write-behind require?
6. Which dimensions should a cache key include to prevent tenant or permission leakage?
7. How do TTL and freshness differ?
8. Why does sliding expiration need a hard maximum age or explicit invalidation?
9. Describe the race condition where a loader reads an older version and populates the cache after invalidation.
10. How do versioned keys, compare-and-set, and fencing tokens reduce races?
11. What problem does a transactional outbox or CDC solve when emitting invalidations?
12. How do cache stampede, penetration, and avalanche differ?
13. When can negative caching cause a business error?
14. Why does a cache outage require admission control and bounded fallbacks?
15. Design a freshness SLO for a product catalog and an origin verification rule for checkout confirmation.
16. Propose a dashboard tracking hit ratio, byte ratio, invalidation lag, entry age, DB load, and p99 latency.
17. Design a fault test where an application instance loses its subscriber and reconnects, ensuring L1 does not serve stale versions indefinitely.

When evaluating a cache, ask: which cost is the cache avoiding, which key uniquely identifies the value, how fast do source changes reach every copy, and what does the system do when the cache cannot respond. Those questions help balance performance with data correctness.
