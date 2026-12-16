# Cache Disconnection, Eviction/Flush, or Restart

## Lesson Objectives

Cache helps reduce latency and load on the primary storage system, but it is usually state that can be lost or reconstructed. When the cache loses connectivity, has its data cleared, or restarts, the application must continue protecting business correctness, limiting fallback load, and recovering the cache in a controlled manner.

A cache outage can cause more impact than just an increase in cache misses. If all requests simultaneously fall back to the database, the source system may become overloaded. If the cache stores sessions, idempotency keys, rate-limit counters, or temporary locks, losing the cache can also affect business behavior and data safety. After the cache restarts, many hot keys being reloaded at the same time can create a sudden load spike.

Reliability testing must separately simulate connection loss, data loss, and restarts, then measure fallback behavior, consistency, origin load, and recovery time. This lesson focuses on identifying the role of the cache, designing failure scenarios, and verifying post-recovery evidence.

After this lesson, you will be able to:

- Distinguish between cache outage, cache flush/eviction, restart, and failover.
- Identify which data can be reconstructed and which temporary data has business impact.
- Design fallbacks when the cache is unavailable without overloading the data source.
- Control cache stampede, hot keys, stale data, and reconnect storms.
- Test cache cold-start, restart, partial loss, and cluster recovery.
- Measure cache hit ratio, fallback load, goodput, latency, and warm-up time.
- Verify data and business state after the cache returns.

## 1. The Role of Cache in a System

A cache holds copies or time-bounded state to accelerate access. A cache can reside in-process, on a dedicated node, in a distributed cluster, or at a CDN/edge. How cache loss is handled depends on the stored data and the cache's role in the architecture.

### 1.1. Caches Do Not Always Hold Disposable Data Only

Classify data before designing fault tests:

| Data Type | Examples | Consequence of Cache Loss |
|---|---|---|
| Reconstructible copy | Product details, read configuration, query results | Increased origin load and latency during reload |
| Derived data | Search results, aggregates, computed views | Must be rebuilt or re-read from the authoritative source |
| Session/temporary state | User sessions, wizard state | Users may lose their session or need to re-authenticate |
| Idempotency/deduplication state | Duplicate-prevention keys, processed markers | May cause duplicate side effects if no other durable store exists |
| Rate-limit counter | Request counters per tenant or API key | Limits may be reset or applied inconsistently |
| Temporary lock/lease | Distributed locks, leader leases | Risk of two workers both believing they own the work |
| Temporary queue/buffer | Buffer before durable persistence | May lose work not yet saved at the primary source |

Do not assume all data in Redis or a cache store can be lost safely. Product names do not define semantics. You must know who creates each key, where the authoritative source is, how long the TTL is, whether persistence is enabled, and what happens when the key disappears.

### 1.2. Cache and Source of Truth

With standard cache-aside, the database or primary storage system is the authoritative source. A cache miss causes the application to read from the authoritative source and then repopulate the cache. If the cache holds unique data or critical coordination state, it must be treated as a stateful storage component with its own durability/consistency requirements, rather than applying a generic cache-loss policy.

Document for each key group:

- Source of truth and reconstruction method.
- TTL, eviction policy, and freshness requirement.
- Behavior when cache read/write fails.
- Whether stale values are allowed or fail-closed is required.
- Whether a key can be lost without causing incorrect side effects.
- Recovery procedure if the key cannot be reconstructed from the authoritative source.

### 1.3. Common Cache Patterns

| Pattern | How It Works | Risk When Cache Is Lost |
|---|---|---|
| Cache-aside | Application reads cache; on miss, reads origin and populates cache | Many simultaneous misses can surge load to the origin |
| Read-through | Cache layer loads data itself on miss | The cache layer or loader can become a point of failure |
| Write-through | Writes updates to cache and origin in a synchronous flow | Failure on one side can create an inconsistent state |
| Write-behind | Cache accepts writes first and persists to origin later | Restart/loss can drop unflushed writes |
| Local/in-process cache | Each instance keeps its own copy | Restart loses the instance's cache; nodes can diverge |
| Distributed cache | Multiple instances share a cache service | Outage has a wide blast radius and simultaneous fallback |

The pattern determines how unavailability is handled. For example, with write-behind, you must identify which data was durably flushed before restart; the cache cannot be treated merely as a read copy.

## 2. Distinguishing Disconnection, Data Deletion, and Restart

These scenarios have different symptoms and evidence. A test that only stops the cache process may not verify behavior during a network partition or when the cache starts with empty data.

### 2.1. Cache Disconnection

The application cannot establish or maintain a connection to the cache. Causes may include network failure, DNS, TLS/authentication, firewall, connection limit, node unavailability, or client pool errors.

Questions to verify:

- Does the client have finite deadlines and timeouts?
- Do requests hang waiting to reconnect?
- Do cache errors fail business requests according to policy?
- Is fallback triggered and does it limit concurrency?
- When connectivity returns, do clients create a reconnect storm?

### 2.2. Cache Cleared or Keys Lost

The cache service remains operational, but keys or the entire dataset disappear. This can happen due to flush, eviction, TTL expiration, operator error, data corruption, or restoration from an old snapshot.

The application may see valid misses and not realize that many keys disappeared at once. Therefore, monitor the miss rate and backend load, not just the cache client error rate.

### 2.3. Cache Restart

The cache process or node stops and starts again. Depending on persistence, replication, and configuration, the cache may start with all data, partial data, or an empty state. A cluster may need time to elect a primary, synchronize replicas, or recover slots/shards.

Verify all of the following:

- Time until the cache endpoint is ready.
- Time until the cluster reaches a healthy state.
- Data restored or lost according to configuration.
- Client reconnection and topology refresh.
- Warm-up load and impact on the source of truth.

### 2.4. Failover and Partial Failure

Failover can shift traffic to another node without guaranteeing that all keys have been replicated. Some shards may be ready while others are not. Clients may be able to connect to the endpoint while certain commands or key ranges still fail.

Do not check only ping or TCP connect. Run representative operations across multiple key partitions and verify results according to the cache engine's semantics.

## 3. Application Behavior When Cache Is Unavailable

Fallback must be designed by data type and criticality. The goal is to maintain functionality within safe limits without turning a cache outage into a database or downstream service incident.

### 3.1. Cache-Aside Fallback

For data with a durable authoritative source, the application can bypass the cache and read directly from the source. However, fallback request count and wait time must be controlled.

Conceptual logic example:

```java
public Product getProduct(String id) {
    try {
        Product cached = cache.get(id);
        if (cached != null) {
            return cached;
        }
    } catch (CacheUnavailableException ex) {
        metrics.increment("cache.read.failure");
    }

    return productRepository.findByIdWithDeadline(id)
        .orElseThrow(ProductNotFoundException::new);
}
```

This snippet illustrates falling back when a cache read fails. In a real system, you must also add request coalescing, concurrency limits, deadlines, a circuit breaker, and handling for cache write failures. Do not catch all exceptions and silently treat them as cache misses; programming or data errors must be distinguished from cache unavailability.

### 3.2. When to Use Stale Values?

Some data can continue using a stale copy for a bounded time if business rules permit. For example, a product catalog or infrequently changing content can use stale-while-revalidate. However, inventory counts, access permissions, transaction prices, or payment status may require reading the authoritative source.

Clearly define:

- Maximum age of a stale value.
- Data groups permitted to be stale.
- Behavior when the stale limit is exceeded.
- How stale responses are marked/recorded.
- Refresh conditions and fallback if refresh fails.

Do not apply a single stale policy to all keys.

### 3.3. Fail Open vs. Fail Closed

Fail open means continuing functionality when the cache is unavailable; fail closed means rejecting or restricting operations to protect correctness/security.

| Case | Typically Appropriate Behavior |
|---|---|
| Public catalog copy cache | Can read from origin or use stale value within limits |
| Access permission decision cache | Read authoritative source or fail closed when verification is impossible |
| Rate-limit counter cache | Have a clear fallback policy to avoid bypassing limits or blocking all traffic |
| Idempotency key cache | Rely on a durable store or another mechanism to prevent duplicate side effects |
| Distributed lock cache | Do not assume the lock is still valid; use leases/fencing and verify ownership |
| Session cache | Fall back to re-authentication or restore the session per policy |

The fail-open/closed decision must be based on business and security impact, not solely on the desire to preserve availability.

## 4. Cache Stampede and Origin Load Surge

When the cache disconnects or is cleared, many keys miss at once. If every request queries the database to reload, the origin can receive a sudden burst of requests. This is a cache stampede or thundering herd.

### 4.1. Symptoms

- Cache hit ratio drops sharply.
- Backend QPS spikes suddenly.
- Database connection pool usage or CPU increases.
- p95/p99 latency increases even on functions that are not failing.
- Multiple concurrent requests load the same key.
- Database retries or timeouts increase.

### 4.2. Request Coalescing / Single-Flight

For the same key, only one request performs the load from the origin while other requests wait for the shared result or receive a stale value if policy allows. This reduces duplicate queries.

In a multi-instance environment, local single-flight only coalesces requests within one process. If cluster-wide coalescing is needed, use a distributed mechanism with lease/fencing and handling for owner death. Do not let a distributed lock become an additional point of failure without timeouts.

### 4.3. TTL Jitter and Early Refresh

If many keys are loaded together with the same TTL, they can expire at the same time. Adding jitter to TTL spreads out expiry times. For hot keys, early refresh or stale-while-revalidate can be used.

### 4.4. Limiting Fallback Load

- Use a bulkhead/semaphore for origin read requests.
- Set short, finite deadlines for fallback.
- Rate limit by key, tenant, or endpoint when needed.
- Prioritize critical business functions.
- Use a circuit breaker when the source of truth is overloaded.
- Return a degraded response or controlled error when the origin cannot be protected.

Unbounded fallback can turn a cache outage into a database outage.

## 5. Cache Warm-Up After Restart or Data Loss

After the cache returns, do not always reload all data immediately. Warm-up must be planned to balance recovery speed and origin load.

### 5.1. Warm-Up Strategies

- **Lazy warm-up:** load keys only on request. Simple, but miss latency is high initially.
- **Pre-warm:** preload a set of critical keys based on a list or access statistics.
- **Background warm-up:** load in batches with bounded concurrency and rate limits.
- **Read-through:** let the cache loader load on miss, combined with coalescing and deadlines.
- **Hybrid:** pre-warm hot keys and load remaining keys on demand.

### 5.2. Selecting Warm-Up Data

Prioritize based on:

- Access frequency and key hotness.
- Cost of querying the origin.
- Impact if the key is not yet cached.
- Freshness requirement and TTL.
- Data size, memory budget, and eviction policy.
- Tenants/regions with critical workloads.

Do not warm up the entire dataset if the data exceeds cache capacity or many keys are rarely used. Overloading the cache can evict hot keys and increase the miss rate.

### 5.3. Controlling Load During Warm-Up

Configure batch size, concurrency, rate limits, and pause/resume controls. Monitor backend QPS, replication lag, cache memory, eviction, and latency. Warm-up must pause or throttle down when the origin exceeds thresholds.

### 5.4. Confirming Warm-Up Completion

Do not rely only on the number of keys loaded. Measure hit ratio against a representative workload, miss/hit latency, backend load, and the state of critical keys. A cache can reach 90% of keys and still miss the 10% of hot keys that account for most traffic.

## 6. Consistency and Stale Data

Caches typically lag behind the source of truth. During disconnection, write invalidations or refreshes can fail and old data continues to exist.

### 6.1. Cache Invalidation

When source data changes, the system may delete keys, update the cache, or emit invalidation events. If events are lost during a cache outage, stale keys can remain after connectivity recovers.

Ways to reduce risk:

- Bounded TTL aligned with freshness requirements.
- Version or generation numbers in cache keys/values.
- Reconciliation after cache reconnect.
- Durable event log/outbox to replay missed invalidations.
- Reading the authoritative source for decisions requiring high freshness.

### 6.2. Race Between Write and Refill

One request may read old data from the database while another request updates the database and deletes the cache. The first request then writes the old value into the cache, leaving a stale value until TTL expires.

This risk can be mitigated with version checks, conditional writes, fencing tokens, controlled write-through, or generation-based invalidation. The right mechanism depends on semantics and the cache engine.

### 6.3. Cache Reconnect Does Not Mean Data Is Synchronized

After the cache reconnects, clients can execute operations, but keys may still be missing or stale. Verify replication state, versions, invalidation backlog, and warm-up. Do not mark recovery complete simply because a ping or health endpoint returns OK.

## 7. Temporary State: Session, Idempotency, Rate Limit, and Lock

A cache outage has different impacts depending on the temporary state stored. This must be tested specifically in reliability testing.

### 7.1. Session

If sessions are stored in the cache, losing keys can log users out or lose in-progress state. Define acceptable user experience, session lifetime, re-authentication mechanisms, and ways to prevent session fixation or restoring the wrong user.

Do not restore a session solely based on an unauthenticated key. Re-authentication and authorization checks must remain enforced when the cache is lost.

### 7.2. Idempotency and Deduplication

If idempotency keys are stored only in the cache, a restart can lose records of processed requests. Client retries can create duplicate side effects. For critical operations, idempotency records should reside in a durable store or rely on a unique constraint at the authoritative source; cache can speed up lookups, not serve as the sole safeguard.

### 7.3. Rate Limit

If counters are lost, a client may temporarily exceed quota. If fallback fails closed, a cache outage can block all legitimate requests. Define policies per API type, temporary limits, and how counters are resynchronized.

### 7.4. Distributed Lock and Lease

A cache restart can lose locks or leases. An old worker may keep running while a new worker acquires the lock, resulting in two owners performing the work simultaneously. Use expiring leases, fencing tokens, or ownership enforcement at the authoritative source. Do not treat the existence of a lock key as proof that a worker still holds valid ownership.

### 7.5. Queue and Write-Behind Buffer

If the cache is used as a buffer before durable persistence, test persistence, replication, and acknowledgement semantics. Clearly define when a producer is allowed to report success. A write residing only in memory cache may not be protected when a process or node restarts.

## 8. Designing Fault-Injection Scenarios for Cache

Each scenario needs a hypothesis, scope, fault type, duration, workload, guardrails, and recovery criteria.

### 8.1. Scenario Matrix

| Scenario | Fault / Condition | Result to Verify |
|---|---|---|
| Cache connection loss | Block connections from a group of app instances to cache | Finite timeouts, bounded fallback, critical functions maintain correct behavior |
| Cache latency | Increase read/write latency | Deadlines and bulkheads prevent threads/pools from being held too long |
| Key eviction | Delete a set of test keys | Cache misses are handled; origin suffers no stampede |
| Full flush | Clear the isolated cache dataset | Controlled backend load; warm-up and goodput recover |
| Cache restart | Restart test node/service | Clients reconnect, refresh topology, and data follows persistence policy |
| Partial shard failure | Make one shard/partition unavailable | Errors are isolated to the key range; other shards continue working properly |
| Failover | Switch primary/replica per product mechanism | Clients follow new topology; consistency is verified |
| Reconnect storm | Have multiple app instances reconnect simultaneously | Backoff/jitter and connection limits prevent overload |
| Cold cache load | Start with empty cache and representative workload | Source of truth handles load within limits; hit ratio rises steadily |
| Stale invalidation | Drop invalidation events during test | Reconciliation/TTL/version detects or repairs stale values |
| Temporary-state loss | Delete test session/idempotency/lock keys | Behavior follows policy without granting wrong permissions or side effects |

### 8.2. Scope and Escalation Order

Start with a single key or a single client in a test environment. After verifying fallback, expand to one service or one shard. Only rehearse full-cache restart/flush once scope, data, owners, and recovery paths are confirmed.

Never flush shared or production caches just to test behavior. Use dedicated namespaces, clusters, or datasets and target allowlists. The kill switch must be independent of the affected cache.

### 8.3. Pre-Fault Baseline

Record:

- Cache hit/miss ratio and read/write latency.
- Connection count, command rate, memory, eviction, and replication lag.
- Backend QPS, connection pool, and latency.
- Goodput, request rate, error rate, and p95/p99 latency.
- Queue depth, retries, stale reads, and critical temporary data.
- Key sets or version markers to reconcile.

Without a baseline, it is difficult to separate fault impact from normal workload variation.

## 9. Cache Outage and Recovery Testing Procedure

### 9.1. Preparation

1. Identify the cache pattern and source of truth for each key group.
2. Select an isolated environment, namespace, tenant, and dataset.
3. Prepare a representative workload and markers for reconciliation.
4. Define timeouts, fallback limits, stop conditions, and fault duration.
5. Verify telemetry, kill switch, and restore/reconnect procedures.
6. Run the baseline long enough to collect comparison metrics.

### 9.2. Applying the Fault

Inject one fault at a defined boundary, such as blocking network traffic from a group of app instances to the test cache. Record when the fault takes effect and verify that the exact target is impacted.

Do not assume a fault command succeeded just because the tool returned exit code 0. Verify from the client perspective using representative connections/commands and confirm out-of-scope components remain healthy.

### 9.3. Observing During the Fault Window

Monitor cache errors, fallback QPS, database pool, goodput, latency, queues, retries, and correctness. Check that circuit breakers open properly, requests time out as expected, and unrelated flows continue operating.

If the backend exceeds thresholds, stop conditions must trigger before the database or other services suffer severe impact.

### 9.4. Removing the Fault and Reconnecting

After removing the fault:

- Verify the cache endpoint and required shards are ready.
- Check client topology refresh and connection pools.
- Observe reconnect rate and authentication/TLS errors.
- Check invalidation backlog or version mismatches.
- Run rate-limited warm-up if needed.
- Monitor backend load until it returns to baseline.

### 9.5. Post-Recovery Reconciliation

Check critical keys, TTLs, versions, and data against the source of truth. For sessions, idempotency, or locks, verify business behavior rather than just key existence. Reconcile operation IDs to detect duplicate or missing side effects.

Recovery is complete only when end-to-end functions meet criteria, data is accurate, backlogs are cleared, and resources return to a stable range.

## 10. Measuring SLIs/SLOs During Cache Failure

Cache hit ratio is useful, but it is not the only target metric. A system with a low hit ratio but fast, accurate fallback can still meet its SLO; conversely, a high hit ratio can hide stale data or correctness bugs.

### 10.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| Cache hit/miss ratio | Share of requests served from cache |
| Cache command error rate | Rate of failed cache operations |
| Cache read/write latency | Latency of cache operations |
| Fallback request rate | Number of requests diverted to the source of truth |
| Backend QPS/latency | Impact of cache failure on the data source |
| Goodput | Logical operations completed accurately and on time |
| Stale response rate | Share of responses using stale data per policy |
| Reconnect rate | Number of connections re-established after outage |
| Warm-up completion | Recovery level of the critical key set |
| Eviction/memory pressure | Memory pressure and key eviction rate |
| Data reconciliation errors | Discrepancies between cache and source of truth |

### 10.2. Defining SLIs by Business Journey

For example, for a product page:

- Requests complete on time even when the cache is lost.
- Displayed data is not older than the freshness limit.
- Fallback does not push the database past capacity.

For order creation:

- Operations do not create duplicate orders when the idempotency cache is lost.
- Prices and inventory are verified against the authoritative source.
- Order-creation goodput meets the target or returns controlled errors.

Do not evaluate every endpoint using the same cache fallback policy.

### 10.3. Example Pass Criteria

A test can define criteria such as:

- Cache read timeouts do not exceed the defined deadline.
- Backend QPS does not exceed the fallback budget.
- Goodput of critical flows does not drop below the agreed threshold.
- No duplicate operations or consistency violations occur.
- After reconnect, hit ratio and latency return to baseline within the recovery window.
- No persistent reconnect storms or growing backlogs remain.

Specific thresholds must come from service baselines and SLOs, not generic defaults.

## 11. Example: Cache-Aside During Cache Restart

Suppose the Catalog API uses cache-aside. The database is the authoritative source; the cache stores product details with a TTL. When the cache restarts empty, every initial request can become a miss.

### 11.1. Expected Flow

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Catalog API
    participant C as Cache
    participant D as Catalog DB
    U->>A: GET /products/42
    A->>C: GET product:42
    C-->>A: Cache unavailable / miss
    A->>D: Read with deadline and fallback limit
    D-->>A: Product 42
    A-->>U: Product response
    A->>C: Best-effort SET with TTL
    Note over A,C: Cache reconnects and warms gradually
```

This flow illustrates a cache holding reconstructible copies. For data requiring strong consistency, the API must query the authoritative source or avoid returning stale values.

### 11.2. Risk When Multiple Requests Miss Simultaneously

If 500 requests ask for `product:42` at once, without request coalescing the database could receive 500 identical queries. Use per-key single-flight, limit fallback concurrency, and cache the result after a successful load.

If a key does not exist, consider negative caching with a short TTL to avoid repeated queries. Negative caches also need invalidation when new data is created.

### 11.3. Verification Criteria

- Cache outage does not make requests wait indefinitely.
- Database QPS does not exceed the fallback budget.
- The same hot key does not generate duplicate queries beyond the limit.
- Product responses do not violate the freshness policy.
- After reconnect, the cache repopulates and hit ratio recovers.
- When the database is overloaded, fallback stops or degrades per policy instead of amplifying errors.

## 12. Examples of Testing Temporary State

### 12.1. Idempotency Key Loss

Create a simulated payment operation in a test environment. After the operation commits, delete the idempotency cache key and resend the same request. The result must prove that the authoritative source or unique constraint prevents a second side effect. If the system creates a duplicate payment, the cache is acting as the sole safeguard and the design must be reviewed.

### 12.2. Distributed Lock Loss

Hold a test job using a lease, then restart the cache node. Verify whether the old worker keeps running, whether a new worker acquires ownership, and whether a fencing token prevents both workers from writing results. Merely confirming that the lock key disappeared is not enough.

### 12.3. Session Loss

Delete a test session or restart the cache. Verify that the user is prompted to log in again or recovered per policy, access permissions remain enforced, and an expired old session cannot be reused.

## 13. Cache Incident Runbook

A practical runbook must specify:

1. How to identify cache outage, partial failure, or data loss.
2. Affected services, shards, tenants, and key types.
3. Source of truth and fallback policy for each flow.
4. Fallback load limits and database protection thresholds.
5. How to prevent cache stampedes and reconnect storms.
6. Failover/restart conditions and authorized operators.
7. How to warm up and verify replication/topology.
8. How to reconcile sessions, idempotency, locks, and stale data.
9. Conditions for complete recovery and returning to normal mode.
10. Evidence to retain by incident/run ID.

If a cache outage persists, it may be necessary to shed non-essential features, use stale data within limits, or reject certain operations to protect the authoritative source. Decisions must be grounded in business impact and correctness.

## 14. Common Mistakes

- **Treating cache as an unrecognized source of truth:** restart loses unique business state.
- **Unbounded fallback:** the database becomes overloaded when the cache fails.
- **Checking ping only:** the endpoint is alive while a shard or key range still fails.
- **Not testing cold cache:** cache restart causes stampedes and steep latency spikes.
- **Warming up all data simultaneously:** the backend overloads or hot keys get evicted.
- **Missing TTL jitter:** many keys expire at the exact same time.
- **Using stale data for all key types:** risks returning wrong permissions, prices, inventory, or transaction states.
- **Ignoring missed invalidations:** the cache reconnects while keeping outdated data.
- **Using cache as the sole duplicate guard:** losing idempotency keys can create duplicate side effects.
- **Trusting lock keys after restart:** an old worker may still run after the lock vanishes.
- **Reconnecting too aggressively:** app instances trigger a reconnect storm.
- **Marking recovery complete on ping success:** data, hit ratio, and dependencies may not have recovered yet.
- **Skipping post-outage reconciliation:** misses dropped/duplicate operations or inconsistent temporary states.

## 15. Completion Checklist

- [ ] Classified keys by source of truth, TTL, freshness, and loss consequences.
- [ ] Distinguished cache connection loss, key eviction/flush, restart, and partial failover.
- [ ] Defined fail-open/fail-closed behavior for each business flow.
- [ ] Fallback has appropriate deadlines, concurrency limits, rate limits, and circuit breakers.
- [ ] Request coalescing/single-flight or an equivalent mechanism is in place for hot keys.
- [ ] TTL, refresh, and warm-up avoid simultaneous load spikes.
- [ ] Cache invalidation and stale data have clear versions/TTLs/reconciliation.
- [ ] Sessions, idempotency, rate-limit counters, and locks have cache-loss plans.
- [ ] Fault tests run in isolated scope with allowlists and stop conditions.
- [ ] Tested cold cache, reconnect storms, partial shard failures, and restarts.
- [ ] Measured cache metrics alongside backend load, goodput, latency, and correctness.
- [ ] Verified warm-up, data consistency, and backlog after cache recovery.
- [ ] Saved timeline, fault profile, metrics, logs, traces, and reconciliation results.
- [ ] Runbook includes owners, recovery paths, and incident closure criteria.

Cache disconnection, data eviction, or restart are distinct failure conditions and must be tested separately. By clearly identifying which data is reconstructible, protecting critical temporary state, bounding fallbacks, and performing controlled warm-ups, a system can recover its cache without turning a cache outage into a cascading failure across the database or dependent services.
