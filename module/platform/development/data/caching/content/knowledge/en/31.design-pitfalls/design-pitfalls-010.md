# Clearing the Entire Cache Causes Source Overload

A cache flush looks deceptively simple: wipe out stale entries so the application fetches fresh data. Yet if millions of keys disappear within seconds, every incoming request turns into a cache miss. Requests previously absorbed by Caffeine, Redis, or another cache layer all hit PostgreSQL, Elasticsearch, or partner APIs at once. The data source can suddenly receive many times its normal query rate, exhausting connection pools, building queues, pushing p99 past deadlines, and triggering retry amplification. A "data refresh" operation can thus cause a wider outage than the issue operators wanted to fix.

Depending on scope and mechanism, this is commonly called a **cache stampede**, **thundering herd**, or **cache avalanche**. When one hot key expires, concurrent requests reloading one value cause a stampede. When many keys expire together or get wiped en masse, entire request groups slam the source in an avalanche. Clearing the entire cache can trigger both at once.

The lesson **"Clearing the Entire Cache Causes Source Overload"** belongs to the **Design Pitfalls** chapter of the **DATA_CACHING** module. The module focuses on designing caches to cut latency and source load while controlling **correctness, freshness, and capacity**—practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, **Caffeine, Redis, and Spring Cache**, and measuring operational effectiveness. This lesson covers avoiding broad flushes, pacing warm-ups, shielding sources via single-flight/bulkheads/rate limits, and recovering safely after cache loss.

**Core principle:** whenever a cache is cleared, the system must already have a plan for the traffic shifting onto the source. Never treat "cache cleared successfully" as complete without proving the source survives the resulting miss load.

## 1. Why Clearing the Entire Cache Can Cause an Outage

A typical read stack:

```text
HTTP request
  -> Caffeine L1 (local per JVM)
  -> Redis L2 (shared)
  -> PostgreSQL / downstream API (source of truth)
```

While L1 and L2 are warm, most requests stop in cache. Wiping both tiers:

```text
Before:
  100,000 requests/s
  L1 + L2 serve 98,000 requests/s
  source receives about 2,000 requests/s

After global clear:
  L1 = empty
  L2 = empty
  nearly every eligible request becomes a source candidate
```

The source can abruptly face nearly 100,000 requests/s instead of 2,000—a **50x surge** in this example. If each query holds a connection for 200 ms, concurrency explodes, exhausting connection pools, saturating CPU/IO, and stacking queues.

Not every request necessarily runs a source query: some coalesce via single-flight, some get shed by bulkheads, and some routes are uncached. Yet **without explicit safeguards, clearing the cache turns smoothed traffic into an immediate load spike**.

## 2. Normal Cache Misses vs. Cache Avalanches

| Phenomenon | Scope | Common Causes | Symptoms |
| --- | --- | --- | --- |
| Single-key stampede | A few hot keys | Key expires, evicts, or deletes | Multiple concurrent loaders for one key |
| Cache avalanche | Many keys / regions | Synchronized TTLs, flush, deploy, restart | Widespread miss-rate and source QPS surge |
| Cold-start storm | One or more JVMs | Pod restarts/scale-outs, empty L1 | L1 misses climb while L2 may still hit |
| L2 outage fallback storm | Many pods | Redis timeouts / cluster failure | L2 errors climb alongside source fallbacks |
| Hot-key refill loop | One key / group | Large values, repeated admission/eviction | Same key keeps missing, loading, evicting |
| Retry storm | Many requests | Synchronized retries after timeouts | Physical attempts far exceed logical loads |

These phenomena often stack. Flushing Redis turns L2 cold while a rolling deploy chills Caffeine L1; the source slows down, clients retry, and an avalanche turns into a retry storm.

**Never let one `cache_miss_total` metric represent all of these.** Separate backend `MISS`, backend `ERROR`, expiration, eviction, explicit invalidation, cold starts, and origin fallbacks.

## 3. Which Operations Can Chill Caches Broadly?

- Redis `FLUSHALL` wipes keyspaces across every database on the instance.
- Redis `FLUSHDB` wipes the selected database's keyspace.
- Deleting all keys matching a service or region prefix.
- `@CacheEvict(allEntries = true)` or `Cache.clear()` on a large region.
- Clearing all Caffeine entries whenever pods receive a broadcast clear event.
- Changing cache namespaces/versions so lookups hit a brand-new empty keyspace.
- Changing serializers/key formats so legacy entries fail to decode.
- Restarting all JVMs simultaneously, wiping every L1.
- Redis failovers, restores, resharding, or losing a node holding hot keys.
- Synchronized TTLs expiring huge batches together.
- Rebuilding a data projection and invalidating every dependent cache.
- Deploying new code that alters key dimensions or tenant/view scopes.

**Changing prefixes leaves legacy bytes behind**, yet to the new build the new keyspace is cold—still capable of overloading the source.

## 4. Simple Math to Visualize the Scale

Suppose an API handles 20,000 read requests/s. Normally:

- L1 usable hit = 90%.
- Redis L2 conditional usable hit = 90% of L1 misses.
- Each source load takes one physical query on average (assumed for calculation).

Then:

\[
Q_{L2}=20{,}000(1-0.90)=2{,}000/s
\]

\[
Q_{\text{source,normal}}=2{,}000(1-0.90)=200/s
\]

If both L1 and L2 are cleared:

\[
Q_{\text{source,candidate}}\approx20{,}000/s
\]

The source faces roughly **100x** normal candidates before accounting for single-flight and limiters.

If each query holds a connection for an average of 300 ms:

\[
L=\lambda W=20{,}000\times0.3=6{,}000
\]

By Little's Law, roughly **6,000 source operations can be in-flight** if all candidates are admitted and service time stays at 300 ms. In real overloads, latency degrades further, making concurrency and queues even worse.

**This is a capacity estimate, not an exact prediction without measuring the workload.** One loader may run multiple SQL queries; retries raise physical attempts above candidates; single-flight lowers leader counts.

## 5. Why Is the Source So Much Slower Than Cache?

Caches typically bypass several costs:

- Network round trips to databases or downstream services.
- SQL parsing, planning, execution, or remote compute.
- Index and disk I/O scans.
- Joins and aggregations.
- Connection pool acquisition and waits.
- Serialization from source models.
- Partner rate-limit quotas.

If a cache HIT takes 1–3 ms while a source load takes 100–500 ms, clearing the cache does more than raise QPS—it stretches per-operation duration, multiplying concurrent in-flight requests.

Once the DB pool drains, requests queue longer. Deadlines expire, clients retry, and new queries pile on while old ones keep running. **Higher load → higher latency → more timeouts → more retries → even higher load** forms the positive feedback loop of an outage.

## 6. Clearing Caches Can Collapse Multiple Tiers Together

```mermaid
flowchart TD
    A[Global cache clear / namespace change] --> B[Caffeine L1 cold]
    A --> C[Redis L2 cold]
    B --> D[Requests reach Redis]
    C --> E[Redis misses]
    D --> E
    E --> F[Many source-load candidates]
    F --> G[DB pool / CPU / IO saturation]
    G --> H[Latency and timeouts]
    H --> I[Client and application retries]
    I --> F
    G --> J[5xx / degraded responses]
```

Having L1 and L2 does not protect you when both go cold together. L1 shields Redis QPS; L2 shields source QPS. When both go cold, **all load normally absorbed across two layers hits the source at once**.

## 7. Clearing Everything Is Rarely the Only Fix for Stale Data

Common excuses for global flushes:

- "One entry is wrong; clear everything to be clean."
- "Serializer changed; just flush to avoid errors."
- "We just deployed and want a fresh cache."
- "Redis is under memory pressure."
- "One tenant reported stale data."
- "A dashboard shows wrong numbers."
- "Cache went out of sync after a transaction."

Each cause has a narrower fix:

| Root Cause | Preferred Approach |
| --- | --- |
| Single wrong entity | Invalidate only the affected key/entity |
| Single wrong tenant | Invalidate tenant-scoped namespace after verification |
| Serializer changed | Versioned namespace + planned migration/dual-read |
| TTL too long | Enforce hard freshness; tune TTL + targeted invalidation |
| Redis memory pressure | Right-size / admission / eviction policy; never flush to hide capacity |
| Lost invalidation event | Durable outbox / reconciliation |
| One corrupt region | Clear only that region with rate-limited recovery |
| Full dataset rebuild | Staged generation switch + controlled warm-up |
| Security leak | Disable unsafe read path immediately, incident response + source guardrails |

**A global flush is a blunt instrument, never a default repair tactic.**

## 8. When Is Broad Invalidation Actually Necessary?

Sometimes a whole dataset truly becomes unsafe to serve:

- Cache keys omitted tenant dimensions, risking cross-tenant leaks.
- Broken serializers return payloads violating schema contracts.
- Cached values were computed under a changed security policy.
- Projections or source revisions corrupted broadly.
- A bad deploy left entries unverifiable for scope or freshness.
- An older generation was explicitly invalidated by business contract.

In those cases, **stop serving unsafe data immediately**. Yet disabling the cache does not permit sending unbounded traffic to the source. Pair it with bounded source loaders, degraded responses, business-approved stale windows where safe, queue shedding, or traffic caps.

Never keep serving wrong data just to protect DB load—and never drop protections without **throttling source reads**.

## 9. Global Clear vs. Entity/Version-Scoped Invalidation

Given a key:

```text
product-card:{tenant}:{productId}:{viewVersion}
```

When a product updates, invalidate only that entity/representation. For derived dependencies (category lists, dashboards, search indexes), maintain an explicit dependency map or generation key.

Options ordered by blast radius:

- **Key-level eviction:** delete only the changed key.
- **Entity-level invalidation:** clear representations tied to that entity.
- **Tenant-scoped invalidation:** clear one tenant namespace when corruption is tenant-local.
- **Region invalidation:** clear one cache region if its schema or logic broke.
- **Global generation switch:** point readers to a new generation while old entries age out.
- **Global flush:** last resort only when errors are genuinely global and recovery capacity is proven.

Invalidation breadth must **match the scope of change or untrusted data**.

## 10. Versioned Namespaces: Switch Generations Instead of Deleting Millions of Keys

A generation-prefixed keyspace:

```text
catalog:g41:tenant-A:product:p42
catalog:g41:tenant-B:product:p81
```

During a rebuild, shift active generation from `g41` to `g42`:

```text
Before:
    activeGeneration = g41
    readers use g41

During rebuild:
    populate selected hot keys in g42
    validate source revision and completeness

Cutover:
    activeGeneration = g42
    readers use g42
    g41 remains until safe expiry/cleanup
```

Advantages:

- Avoids deleting millions of keys at once.
- Lets you batch-warm the new generation beforehand.
- Preserves a rollback path if `g42` breaks.
- Lets old generations expire cleanly via TTL.
- Lets you verify completeness and versions prior to cutover.

Tradeoffs:

- Temporarily uses extra RAM for two coexisting generations.
- Requires consistent active-generation coordination across pods.
- Cold misses in `g42` still need a source budget.
- Bumping generations does not fix permission revocations if readers still hold stale unverified entries.
- Rolling back to `g41` is safe only while `g41` data remains valid.

**Generation switches avoid mass deletion, yet do not pre-populate new keys.** Pair them with staged warm-up and bounded fallbacks.

## 11. TTL Jitter to Avoid Mass Synchronized Expiration

If 1 million keys are written together with a 10-minute TTL, huge batches expire together. Add jitter to **physical TTL**:

\[
TTL_{\text{effective}}=TTL_{\text{base}}+U(-j,+j)
\]

For instance, 600s base with ±60s jitter—valid only within hard freshness contracts:

\[
TTL_{\text{effective}}\le hardDeadline-now
\]

If values must never exceed 10 minutes of age, never add positive jitter past 10 minutes; use negative-only jitter or lower the base TTL below the hard cap.

### What Jitter Solves

- Spreads expiration load over time.
- Stops huge batches from becoming `MISS` simultaneously.
- Smooths synchronized refresh jobs.
- Curbs synchronized-TTL cache avalanches.

### What Jitter Does Not Solve

- Does not protect the source if Redis is flushed.
- Does not coalesce concurrent requests for a single hot key.
- Does not cap source QPS.
- Does not replace invalidation after business writes.
- Does not guarantee high key reuse.

**TTL jitter lowers avalanche probability, not a complete source-protection mechanism.**

## 12. Soft TTL and Hard TTL: Controlled Stale Serving

An envelope:

```json
{
  "sourceRevision": 1842,
  "loadedAt": "2026-12-05T03:00:00Z",
  "softExpiresAt": "2026-12-05T03:00:20Z",
  "hardExpiresAt": "2026-12-05T03:00:30Z",
  "value": {"status":"ACTIVE"}
}
```

- Before `softExpiresAt`: fresh, serve normally.
- Between soft and hard expiry: serve stale **if business permits**, while one background loader refreshes.
- Past hard expiry: never serve as valid; load source or return degraded/error per contract.

This keeps concurrent requests from blocking on the source right at soft TTL expiry. Still, stale-while-revalidate does not suit checkout prices, inventory reservations, permissions, or balances requiring strict verification.

**Never use stale data to hide outages indefinitely.** Enforce hard deadlines and revision checks even when Redis or sources fail.

## 13. Single-Flight: One Running Loader per Key Within a Defined Scope

When multiple requests miss the same key:

```text
Request A ----\
Request B -----+--> shared in-flight load(key) --> source
Request C ----/              |
                              +--> same result to waiters
```

Local single-flight merges concurrent same-key calls inside a single JVM. Caffeine loading/cache APIs provide atomic per-key computation per provider contract. Note:

- Caffeine L1 is isolated per JVM.
- 20 JVMs can still launch 20 leaders for one key.
- If a leader fails, followers may retry together.
- Single-flight maps must clean up after success, errors, and timeouts.
- Keys must include tenant, representation, and scope.
- Follower waits must fit within request deadlines.
- Failed futures must never linger and wedge the key.

**One loader per JVM is not one loader cluster-wide.**

## 14. Distributed Single-Flight: Leases and Locks Have Their Own Risks

Redis locks/leases can coordinate one loader across JVMs when built carefully:

- Acquire atomically with a TTL.
- Use a unique random owner token.
- Only the owner releases its lock (compare-and-delete).
- Never run blind `DEL lockKey` since an old owner might delete a newer owner's lock post-expiry.
- Enforce fencing/versions if source or cache writes can outlive leases.
- Give loaders timeouts and bounded renewals where appropriate.
- Bound follower waits, falling back to valid stale entries or degraded responses.
- Never let a Redis lock outage turn into unbounded source fan-out.

A distributed lock **never replaces a source bulkhead**. During lock outages, clients still need protection, and expired leases can overlap two leaders. Where global single-flight is unnecessary, local coalescing + global source limits are simpler and safer.

## 15. Bulkheads: Cap Concurrent Source Loads

Suppose the DB safely handles 120 concurrent read loads. With 20 JVMs each configuring a 10-permit semaphore:

\[
C_{\text{cluster,max}}=20\times10=200
\]

200 exceeds the 120 budget. Local limits do not automatically enforce global limits.

Solutions:

- Size per-instance permits against **max autoscaled replicas**, not current replica count.
- Add global/token-bucket limiters where architecture allows.
- Enforce DB pool / source-side concurrency limits.
- Partition quotas by service, tenant, and operation.
- Keep queues and queue wait times strictly bounded.
- Reserve headroom for uncached queries.
- Re-verify load under autoscaling events.

**Bulkheads must guard the source at the exact boundary where capacity is shared.**

## 16. Rate Limiting: Cap Source QPS After Clearing

Concurrency caps alone do not cap requests/second when latency drops or shifts. Pair with token/leaky buckets:

```text
Source budget:
    sustained = 500 physical attempts/s
    burst = 100 tokens
    concurrency = 120
    queue wait <= 20ms
    overall request deadline = 250ms
```

Illustrative values. Rate budgets must account for:

- Normal cache misses.
- Refreshes and background warm-up.
- Retries.
- Other services sharing the source.
- Read-replica and failover capacity.
- Varying query costs.
- Peak traffic and incident headroom.

Rejected candidates must never return `NOT_FOUND`; return explicit degraded/`503` responses or contract-permitted stale values. **Intentional load shedding beats crashing the source for everyone.**

## 17. Queues Must Be Bounded and Followers Must Enforce Deadlines

After a clear, queueing loads smooths spikes, yet unbounded queues merely trade DB saturation for JVM OOM and huge latency.

Design needs:

- Max queue depth.
- Max queue wait time.
- Per-key coalescing.
- Per-source concurrency caps.
- Request deadline propagation.
- Cancellation when callers abort.
- Not retaining tens of thousands of request bodies/closures on the heap.
- Distinguishing leaders from followers.
- Degraded responses once budgets exhaust.

If 50 ms remains on a request deadline while source p99 is 300 ms, queueing for 5 seconds is pointless. **Queues help only when work can realistically finish inside the deadline.**

## 18. Exponential Backoff and Jitter After Source Errors

When the source slows down, loaders retrying uniformly at 100 ms create a second spike. Apply backoff:

\[
d_n=\min(d_{\max},d_0\times2^n)\times J
\]

where `J` is a suitable jitter factor (e.g., random around 1). Verify values against request deadlines and retry budgets.

Rules:

- Cap total attempts including the initial try.
- Keep backoff inside overall deadlines.
- Never retry validation or authorization failures.
- Retry only idempotent operations or those backed by idempotency contracts.
- Never retry Redis `GET` or DB queries infinitely.
- Avoid stacked retries across multiple layers simultaneously.
- Enforce retry budgets and track retry amplification metrics.
- Stop hammering sources per request while circuit breakers are `OPEN`.

**Retries create zero new capacity; they recover transient glitches only while the source still has headroom.**

## 19. Circuit Breakers: Stop Calling a Collapsing Source

When source timeouts/errors cross thresholds, open a circuit breaker briefly to shed calls and follow explicit fallback rules:

| Condition | Acceptable Behavior |
| --- | --- |
| Fresh cache hit | Serve per contract |
| Stale within hard deadline | Serve if business permits |
| Cache miss, source healthy | Bounded load |
| Cache miss, breaker `OPEN` | Degraded/`503` or permitted stale |
| Cache unavailable, source healthy | Bounded fallback |
| Cache unavailable, breaker `OPEN` | Never fake `NOT_FOUND`; explicit failure/degraded |
| Unverifiable permissions | Fail closed |

Circuit breakers do not hide outages—they protect the source and respond deliberately while metrics expose shed requests and stale responses.

## 20. Pre-Warming: Target Only the Hot Set, Never Scan the Full Keyspace

After a generation switch or deploy, selectively pre-warm high-value keys:

- Top catalog/hot products.
- Frequently read tenant configurations.
- Heavily accessed dashboard aggregates.
- Small immutable reference datasets.
- Keys with high source cost and strong reuse.

A warm-up plan requires:

- Key lists derived from safe aggregates/inventories.
- Concurrency and QPS caps.
- Batch sizes and pacing.
- Deadlines and cancellation hooks.
- Lower priority than live interactive traffic where needed.
- Accounting within the shared source budget alongside live traffic.
- Writing only when revisions and freshness remain valid.
- Dedicated background warm-up metrics.
- Auto-abort switches if DB/Redis p99 or memory pressure breach guardrails.

**Never warm every single key across millions of entries.** Full scans can exceed real traffic load and evict the actual hot set from bounded caches.

## 21. Warm-Ups Must Not Starve Real User Traffic

Budget example:

```text
Source safe budget = 500 physical reads/s
Normal interactive reads = 300/s
Reserved headroom = 100/s
Warmup budget = at most 50/s
Remaining safety margin = 50/s
```

Hypothetical split requiring source-owner approval and tracking of physical attempts. If interactive reads rise to 430/s, warm-up must throttle down or pause. Dynamic token buckets can allocate budgets continuously based on live traffic and health.

Never give warm-up and user traffic independent retry budgets whose sum exceeds source capacity. **Background load is still source load.**

## 22. Staged Invalidation: Split by Tenant, Partition, or Region

Instead of clearing globally:

1. Pinpoint the exact corrupted data scope.
2. Partition by tenant, shard, partition, or entity class.
3. Invalidate a small batch.
4. Wait for cache and source metrics to stabilize.
5. Advance to the next batch.
6. Auto-pause whenever source QPS, p99, pool wait, or errors breach guardrails.
7. Checkpoint progress with idempotent batch cursors.
8. Ensure retries never replay batches uncontrollably.

Example:

```text
Total tenants = 10,000
Batch size = 100 tenants
Pause = controlled by source headroom
Each batch has an idempotent invalidation job id
```

Never hardcode batch sizes and pauses by guesswork; pace dynamically from **remaining source capacity** and observed refill rates. Split very large tenants further by key range or partition.

## 23. Caffeine: Calling `invalidateAll` on Every JVM Chills L1 Everywhere

Caffeine is process-local. Calling `invalidateAll()` on each pod wipes all local entries; broadcasting one clear event across 30 JVMs drops all 30 L1s at once.

Design considerations:

- Do you truly need to invalidate every local key?
- Can you invalidate strictly by key, tenant, or region?
- Are event consumers idempotent?
- Could broadcasts replay repeatedly?
- Do newly started pods pick up the active generation?
- Can Caffeine L1 refill cleanly from Redis L2 after invalidation?
- If Redis L2 was also wiped, can the source survive the load?
- Should local rebuilds be jittered or staggered?

Aggregate Caffeine stats per pod/region without turning high-cardinality pod IDs into long-lived labels if the metric backend cannot handle them.

## 24. Redis: Avoid `FLUSHALL`/`FLUSHDB` for Single-Region Fixes

`FLUSHALL` wipes every database on the Redis instance; `FLUSHDB` wipes the selected database. On shared Redis, that hits other services and cache regions too.

Prefer:

- Versioned key prefixes / generations.
- Targeted deletes for identified entities, tenants, or regions.
- Durable invalidation events.
- TTLs so old generations age out naturally.
- Controlled batched `SCAN` + `UNLINK` inside an approved runbook when cleanup is genuinely needed.
- Dry-runs/counts prior to deletion.
- Throttling and per-node observation in Cluster deployments.
- Owner sign-off and rollback/recovery plans.

Never run `KEYS *` on large keyspaces because it blocks Redis. `SCAN` is incremental yet still adds load and Cluster client complexity. `UNLINK` offloads memory freeing compared to `DEL` in many cases, yet **never makes deleting millions of keys free**.

## 25. Spring Cache: `allEntries=true` Is a Broad Operation

Example:

```java
@CacheEvict(
    cacheNames = "productCard",
    allEntries = true
)
public void rebuildCatalog() {
    catalogRebuilder.rebuild();
}
```

This evicts every entry in `productCard` per provider/cache-manager semantics. With millions of cached keys, subsequent requests can trigger a miss storm.

Evaluate:

- Can you evict by key, entity, or tenant instead of `allEntries`?
- Can rebuilds switch namespace versions instead?
- Does `@CacheEvict` run before or after the method (`beforeInvocation`)?
- If the transaction rolls back, does invalidation stay consistent with the source?
- Should post-commit invalidation publish via an outbox?
- Do all pods receive the invalidation event?
- Do both local L1 and shared L2 invalidate cleanly?
- Are rate-limited warm-up and source guards active afterward?

`@CacheEvict(allEntries=true)` does not automatically clear every cache tier in your architecture unless wired to explicit multi-tier orchestration.

## 26. Transactions: Timely Invalidation Without Stale Refills

Race scenario:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Source DB
    participant W as Writer
    participant C as Cache
    R->>C: GET K -> MISS
    R->>DB: Load old revision 8
    W->>DB: Update revision 9
    W->>DB: COMMIT
    W->>C: Invalidate K
    R->>C: PUT revision 8 (late)
    Note over C: Old value resurrected
```

Even after a broad post-commit clear, an older reader can still finish and write back a stale value. Require:

- Revision-aware cache writes.
- Generation/version floors.
- Compare-and-set where supported.
- Appropriately aged tombstones or invalidation markers.
- Reliable event delivery and retries.
- Never relying on short TTLs alone to solve stale-fill races.

**Global clears do not enforce consistency**; they often worsen reload load and stale-fill races.

## 27. Outbox/CDC: Durable and Ordered Invalidation Events

Reference pipeline:

```text
DB transaction:
    update product revision 9
    insert outbox event ProductUpdated(tenant, product, rev9)
    COMMIT

Event publisher:
    deliver outbox event at least once

Cache invalidator:
    compare revision/generation
    invalidate only affected keys or advance generation
    record applied revision
    retry safely on failure
```

Events may arrive more than once; consumers must be idempotent. Monitor event lag, retry backlogs, dead-letter queues, and commit-to-visible latency. If a single change invalidates millions of keys, switch generations or partition invalidation.

**Never emit a `ClearEverything` event on every update** out of convenience. Match event scope to the data dependency graph.

## 28. Lost Invalidation Events vs. Flushed Caches

When a cache is flushed, entries vanish and source load spikes. When invalidation events drop, stale entries linger and serve outdated data. These are opposite failure symptoms that can still happen in the same pipeline.

Safeguards:

- Watermark/revision tracking.
- Reconciliation jobs comparing source vs. caches/projections.
- Durable outbox/CDC offsets.
- Invalidation lag alerts.
- Hard freshness enforcement on the read path.
- Never fix stale caches with a global flush if the source cannot survive refill load.
- Disable unsafe regions temporarily when needed, backed by bounded fallbacks or degraded responses.

**Freshness correctness cannot rely on periodically flushing Redis.**

## 29. Configure Recovery Limits Before Incidents Happen

Illustrative resilience config:

```yaml
app:
  cache-recovery:
    source:
      max-concurrent-loads-per-instance: 8
      max-queue-wait: 20ms
      max-attempts: 1
    warmup:
      enabled: true
      max-requests-per-second: 25
      max-concurrent-loads: 4
      batch-size: 100
      jitter: 20%
    invalidation:
      batch-size: 500
      max-events-per-second: 100
```

These fields are an **illustrative custom application schema**, not built-in Spring Boot properties. Bind typed properties, validate units, verify aggregate budgets against max replicas, and instrument physical source attempts.

A local limit of 8 permits/JVM across 30 JVMs allows 240 concurrent source loads; enforce a global budget, with `warmup` and `invalidation` sharing the same capacity plan.

## 30. Why You Need a Source Budget Before Clearing Caches

Approve large clears only when you know:

- Source safe QPS and concurrency.
- Baseline source QPS.
- Expected miss rate post-clear.
- Key hotness and skew.
- Loader duration p50/p95/p99.
- Current and max autoscaled replica counts.
- Single-flight scope (JVM vs. cluster).
- Retry amplification.
- Background job and warm-up budgets.
- Request deadlines and degraded policies.
- DB pool headroom and read-replica capacity.
- Rollback and abort criteria.

For example, with 500 physical reads/s safe capacity and 400/s normal traffic, **only 100/s headroom remains**. A global clear can generate thousands of candidates/s; batching, throttling, and degraded responses are mandatory since sources cannot scale infinitely on demand.

## 31. Phased Recovery Algorithm

```mermaid
flowchart TD
    A[Incident / rebuild approved] --> B[Stop broad invalidation trigger]
    B --> C[Confirm scope and source budget]
    C --> D[Create new generation or targeted batch]
    D --> E[Warm selected hot keys at bounded rate]
    E --> F[Enable small reader cohort]
    F --> G{Source and user SLO healthy?}
    G -->|No| H[Pause warmup / shed load / rollback cohort]
    H --> G
    G -->|Yes| I[Increase traffic and warmup gradually]
    I --> J{All guardrails pass?}
    J -->|No| H
    J -->|Yes| K[Complete rollout, retain old generation until safe]
```

Active incidents may require **stopping warm-up first** before adding any load. If the DB is already saturated, restore source health, curb retries, and serve permitted stale data within bounds.

## 32. Define Abort Criteria Upfront

Illustrative thresholds:

- Source physical QPS > 90% of safe budget for 2 minutes.
- DB pool wait p95 > 50 ms.
- Source in-flight exceeds concurrency budget.
- API p99 breaches objective for 5 minutes.
- `5xx`/degraded rate exceeds error budget.
- Hard freshness violations rise.
- Redis errors or evictions jump abnormally.
- Queue waits exceed request deadlines.
- Retry amplification > 1.5 physical attempts per logical load.
- Any single tenant-scope mismatch occurs.

Tune thresholds to real SLOs and capacity benchmarks. For correctness or security mismatches, **never wait 2–5 minutes**—block bad read paths immediately per incident policy.

## 33. How to Roll Back After a Clear

Rollback does not mean "blindly restore all old keys":

- If the old generation matches schema and freshness rules, route readers back to it.
- If the old generation is invalid, never serve it just to spare the DB.
- If the source is overloaded, enforce admission caps, queue shedding, and valid stale serving.
- Stop non-essential warm-ups.
- Shrink rollout/canary cohorts.
- Restore compatible TTL and namespace settings.
- Never restore old Redis snapshots if that could resurrect stale data or revoked permissions.
- Check stale L1 entries on older pods.
- Watch source QPS and error budgets throughout recovery.

**Rollbacks must preserve business correctness**; legacy caches are reusable only when revisions, scopes, schemas, and hard deadlines remain verified.

## 34. Pre-Approval Checklist Before Any Large Clear

- [ ] Concrete justification and proof of which entries are unsafe.
- [ ] Affected cache tiers, regions, and tenants identified.
- [ ] Targeted invalidation or versioned generation evaluated first.
- [ ] Source safe QPS and concurrency budgets confirmed.
- [ ] Baseline source load and projected miss rate calculated.
- [ ] Max replicas and local bulkheads accounted for.
- [ ] Single-flight scope and failure behavior understood.
- [ ] Retries, backoff, and timeouts fit inside deadlines.
- [ ] Warm-up bounded and prioritized around the hot set.
- [ ] Bounded queues and explicit degraded responses configured.
- [ ] Hard freshness, revision, and authorization rules preserved.
- [ ] Canary, batch, abort, and rollback plans ready.
- [ ] Dashboards and alerts verified working prior to execution.
- [ ] Redis command scope verified so shared instances are not flushed mistakenly.
- [ ] Clear operational owner and approver assigned.
- [ ] Post-change observation window scheduled.
- [ ] No `KEYS *` or global flush shortcuts used.

## 35. Quantitative Problem: Cluster-Wide Cache Clear

A system runs:

```text
API eligible reads             = 30,000/s
L1 Caffeine usable hit         = 90%
L2 Redis conditional hit       = 95%
Normal source physical queries = 150/s (simplified)
Source safe budget             = 500/s
Source read duration           = 200ms
App replicas                   = 20 JVM
Per-JVM source semaphore       = 10
```

### Before Clearing

\[
Q_{L2}=30{,}000\times0.10=3{,}000/s
\]

\[
Q_{\text{source}}=3{,}000\times0.05=150/s
\]

Approximate mean concurrency:

\[
L=150\times0.2=30
\]

### After Clearing Both L1 and L2

\[
Q_{\text{candidate}}\approx30{,}000/s
\]

If every request hit the source, approximate concurrency:

\[
L=30{,}000\times0.2=6{,}000
\]

Yet total local permits are:

\[
20\times10=200
\]

Local semaphores cap in-flight source loads near 200 (assuming 1 permit = 1 load), yet 200 can still exceed safe QPS. From Little's Law, 500/s × 200 ms = 100 average concurrent calls. With 200 permits and 200 ms service time, theoretical throughput reaches ~1,000/s—double the 500/s safe budget. **Concurrency limits and QPS limits must work together.**

A sound plan pairs global QPS budgets/permits, per-instance caps sized for max replicas, single-flight, and explicit rejection/degraded paths—never relying naively on `20 × 10`.

## 36. Single-Flight Reduces Candidates, Yet May Still Not Suffice

Suppose 30,000 candidates/s arrive after a clear. Under load, 80% coalesce into followers while 20% become leaders due to key diversity:

\[
Q_{\text{leaders}}\approx30{,}000\times0.20=6{,}000/s
\]

Still 12x the 500/s source safe budget. High key cardinality cuts coalescing even more, whereas one mega-hot key taking 80% of traffic lets single-flight absorb more.

**Measure key popularity distributions and physical source attempts** instead of assuming a fixed coalescing ratio in capacity plans.

## 37. Restoring Redis Snapshots Is Not a Safe Instant Warm-Up

Some teams try restoring an old Redis snapshot after a flush. Risks:

- Snapshots hold stale entries or incompatible schemas.
- Permissions or tenant memberships may have changed.
- Source revisions have advanced.
- Remaining TTLs and absolute expirations need validation.
- Restoring/replicating spikes memory and CPU.
- Previously invalidated entries can resurrect.
- Keyspaces may belong to another deployment.

Any restore requires **validity proof** across generations, revisions, freshness, and scopes. Caches are rebuildable copies; never blindly restore stale snapshots just to dodge miss storms.

## 38. Observability: Measure the Full Invalidation and Recovery Funnel

Suggested metrics:

```text
app_cache_lookup_total{tier,region,outcome}
app_cache_invalidation_total{region,scope,outcome}
app_cache_generation_switch_total{region,generation}
app_cache_warmup_total{region,outcome}
app_cache_warmup_inflight{region}
app_cache_singleflight_leader_total{region}
app_cache_singleflight_follower_total{region}
app_source_load_started_total{region,reason}
app_source_attempt_started_total{source,operation}
app_source_inflight{source}
app_source_bulkhead_rejected_total{source}
app_source_queue_wait_seconds{source}
app_source_load_duration_seconds{source}
app_cache_stale_served_total{region}
app_cache_stale_rejected_total{region}
app_api_degraded_total{route,reason}
```

Keep labels bounded in cardinality. Never put raw cache keys, `userId`, `tenantId`, `orderId`, query strings, or exception messages into Prometheus labels. Use region, tier, bounded reason/outcome, route template, and source name.

### Keep Units Explicit

- `lookup_total`: logical lookups, one final outcome per lookup.
- `source_load_started_total`: leader loads started.
- `source_attempt_started_total`: actual physical DB/HTTP attempts.
- `singleflight_follower_total`: requests waiting on a leader, not source queries.
- `warmup_total`: background work, isolated from interactive traffic.
- `invalidation_total`: processed events, never mixed into lookups.

## 39. PromQL: Spotting Source Surges After a Cache Clear

Physical source attempts/s:

```promql
sum by (source) (
  rate(app_source_attempt_started_total[1m])
)
```

Cache lookup misses/errors per tier:

```promql
sum by (tier, region, outcome) (
  rate(app_cache_lookup_total{
    outcome=~"miss|error|invalid"
  }[1m])
)
```

Source QPS relative to safe budget (assuming budget exported as `app_source_safe_qps`):

```promql
sum by (source) (
  rate(app_source_attempt_started_total[1m])
)
/
clamp_min(app_source_safe_qps, 1)
```

Names illustrate a custom schema; verify actual Micrometer/Prometheus exporter names. If one logical load executes multiple queries, instrument physical attempts at the driver/repository boundary.

## 40. Avalanche Alerts Must Pair Cache and Source Signals

A naive alert like `cache_miss_rate > 50%` fires falsely during normal pod cold starts on low traffic. Combine:

- Sharp miss-rate climb vs. baseline.
- Physical source QPS climbing.
- DB pool wait / in-flight climbing.
- API p99 / `5xx` / degraded rates rising.
- Redis evictions, flushes, or config changes.
- Warm-up or invalidation batch rates.
- Pod restarts or scaling events.
- Error-budget burn.

Illustrative pseudo-PromQL alert:

```promql
(
  sum(rate(app_source_attempt_started_total[5m]))
    > 0.8 * sum(app_source_safe_qps)
)
and
(
  sum(rate(app_cache_lookup_total{outcome="miss"}[5m]))
    > 2 * sum(rate(app_cache_lookup_total{outcome="miss"}[30m]))
)
```

Illustrative only; comparing windows requires care around traffic shifts, labels, and sample presence. **Alert when the source faces overload risk**, not solely when cache misses tick upward.

## 41. Runbook After Accidentally Clearing the Entire Cache

1. **Halt any further clears, flushes, or warm-ups immediately.**
2. Determine blast radius: L1, L2, region, tenant, service, or whole Redis.
3. Inspect source QPS, in-flight, pool waits, DB CPU/IO, API p99, and `5xx`.
4. Check retry amplification and request queues.
5. Disable non-critical background warm-ups competing for source budget.
6. Enforce or tighten source admission limits per approved caps.
7. Serve stale values strictly where hard deadlines, revisions, and security allow.
8. Coalesce hot keys so pods do not reload redundantly.
9. Shed load via queue caps / rate limits when the source nears saturation.
10. Never retry unboundedly or blindly raise timeouts.
11. Resume budgeted hot-key warm-ups once the source stabilizes.
12. Monitor usable cache hits, physical source attempts, freshness, and user impact.
13. Confirm the source suffers no duplicate side effects.
14. Once steady, verify invalidation/version state and cache generations.
15. Document the incident timeline, commands run, and missing guardrails.

**First priority is keeping the source alive and preserving correctness**; optimizing re-warming speed comes second.

## 42. Runbook When Redis Fails While Caffeine L1 Survives

Never wipe Caffeine automatically just because Redis L2 is unreachable. L1 may still hold fresh, usable values that shield the source.

- Verify L1 hit usability and freshness.
- Distinguish Redis `GET` timeouts from Redis `MISS`.
- For L1 misses, fall back to source strictly through bulkheads.
- Avoid retry storms hitting Redis on every request.
- Pause refreshes/warm-ups while Redis is unavailable.
- When Redis recovers, repopulate L2 controlledly while preserving source hard deadlines.
- Never promote a stale L1 entry back to "fresh" by resetting its TTL.
- Monitor source QPS and Redis connection recovery.

**Keeping healthy cache tiers alive aids resilience** as long as data remains valid.

## 43. Runbook When an Invalidation Storm Emits Millions of Keys

- Check whether producers are emitting duplicates or wrong scopes.
- Pause producer/consumer batches per procedure if an event storm is driving load.
- Measure backlogs, retries, and dead-letter queues.
- Throttle consumers to match source and cache backend capacity.
- Collapse multiple entity events into a generation/version advance if semantics allow.
- Never drop critical permission/revocation events.
- Reconcile watermarks after the backlog drains.
- Monitor Caffeine local invalidation fan-out.
- Cap batch sizes with conditional pauses.
- Confirm source load stays within budget.

Even a valid "clear tenant" event (e.g., compromised tenant) must bound **key scope and refill rate**.

## 44. Test Strategy: Prove Clears Do Not Trigger Source Stampedes

| Test Tier | Scenario | Assertion |
| --- | --- | --- |
| Unit | Concurrent misses on one hot key in Caffeine | One leader per provider contract |
| Component | Clear a small region and reload | Source loader invoked, right value stored |
| Integration | Controlled Redis key invalidation | `MISS` distinct from `ERROR`, bounded source fallback |
| Multi-JVM | N pods miss one key together | Measure cluster-wide leaders and physical attempts |
| Load | Clear hot set under peak traffic | Source QPS and concurrency stay inside budget |
| Failure | Slow source + cold cache | Bounded queues, deadlines, clear degraded responses |
| Redis outage | L2 timeouts while L1 stays warm | Usable L1 hits keep serving |
| Cold start | Rolling Caffeine restarts | Healthy Redis L2 absorbs load |
| Version migration | Cold `g42` generation | Staged warm-up and rollback verified |
| Invalidation race | Old loader puts after clear | Revision guard blocks stale fill |
| Security | Tenant scope mismatch | Zero cross-tenant values served |
| Recovery | Source recovers | Warm-up triggers no second spike |

## 45. Concurrency Test: Verifying Per-Key Single-Flight

Illustrative JUnit test:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class CacheStampedeTest {
    @Test
    void concurrentSameKeyReadsShareOneLoaderInOneCache() throws Exception {
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(100)
            .build();

        AtomicInteger loads = new AtomicInteger();
        CountDownLatch loaderEntered = new CountDownLatch(1);
        CountDownLatch releaseLoader = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(20);

        try {
            List<Future<String>> futures = new ArrayList<>();
            for (int i = 0; i < 20; i++) {
                futures.add(pool.submit(() ->
                    cache.get("hot-key", key -> {
                        loads.incrementAndGet();
                        loaderEntered.countDown();
                        try {
                            if (!releaseLoader.await(2, TimeUnit.SECONDS)) {
                                throw new IllegalStateException("timeout");
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            throw new RuntimeException(ex);
                        }
                        return "source-value";
                    })
                ));
            }

            assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
            releaseLoader.countDown();

            for (Future<String> future : futures) {
                assertEquals("source-value", future.get(2, TimeUnit.SECONDS));
            }
            assertEquals(1, loads.get());
        } finally {
            releaseLoader.countDown();
            pool.shutdownNow();
        }
    }
}
```

Illustrates single-flight within **one Caffeine cache instance** for the same key; pin provider versions and run in a real test suite. It does not prove multi-JVM single-flight or behavior after leader timeouts/errors. Add tests for leader failure, follower timeouts, retries, and cache admission rejections.

## 46. Multi-JVM Test: Never Assume Global Single-Flight

A harness can boot 3 application contexts with 3 Caffeine instances sharing one Redis test backend and a fake source counting physical queries:

```text
3 app instances
100 concurrent requests per instance
same key, all L1 cold, L2 cold

Measure:
    logical fallback requests
    local single-flight leaders
    distributed lock winners (if implemented)
    actual physical source attempts
    follower wait and timeout
```

Expectations depend on design:

- Without distributed coordination: up to several leaders (typically one per JVM), not one global leader.
- With distributed locking: typically one owner at a time, though lease expiry/failures can overlap.
- During Redis outages: distributed locks fail, yet source guards must still shield the DB.
- On cache `PUT` errors: leaders must never loop infinitely reloading.

**Tests must assert source budgets and correctness**, not merely lock-winner counts.

## 47. Fault Injection Tests After a Global Clear

Fault matrix:

- DB query p99 jumps 10x.
- DB connection pool acquisition timeouts.
- Redis `GET` timeouts while L1 holds data.
- Redis `GET` timeouts while L1 is also cold.
- Source returns `429`/`503`.
- Source leader gets canceled mid-flight.
- One pod restarts during warm-up.
- Duplicate invalidation events delivered.
- Old loader finishes after generation switch.
- Warm-up pauses and resumes.
- Circuit breaker opens while caches are cold.
- Autoscaling doubles replica count.
- Redis Cluster failover mid-refill.

Every test must observe **physical source attempts, in-flight, queues, retries, freshness, API responses, and recovery times**. Mocking one bare exception misses pooling, cluster topology, and thread scheduling realities.

## 48. Common Design Mistakes

1. Running `FLUSHALL` to fix one bad entry.
2. Clearing L1 and L2 simultaneously with zero source budget.
3. Invoking `@CacheEvict(allEntries=true)` on hot request paths.
4. Giving all keys the exact same TTL with no jitter.
5. Pre-warming the entire keyspace at once post-deploy.
6. Sizing local semaphores without multiplying by max replicas.
7. Enabling retries across HTTP client, repository, and cache adapter simultaneously.
8. Mistaking per-JVM single-flight for global coalescing.
9. Letting followers wait unboundedly, pinning heap and threads.
10. Confusing cache `MISS` with Redis timeouts.
11. Having `CacheErrorHandler` swallow errors and return `null`/empty.
12. Serving stale without hard freshness deadlines.
13. Omitting version guards on late loader puts post-invalidation.
14. Using Redis locks lacking owner tokens or fencing semantics.
15. Budgeting warm-up independently of interactive source budgets.
16. Failing to monitor actual physical DB attempts.
17. Deploying canaries without abort criteria.
18. Restoring legacy cache snapshots without checking revisions or permissions.
19. Running `KEYS *` on large production Redis instances.
20. Lacking a post-clear recovery runbook.

**Most outages stem not from the delete command itself**, but from assuming the source can absorb all resulting misses instantly.

## 49. Decision Matrix: What to Do Instead of Clearing Everything?

| Situation | Preferred Action | Guardrail |
| --- | --- | --- |
| Single bad entity | Invalidate only that key/entity | Version-aware reload |
| Single bad tenant | Tenant-scoped generation | Verify tenant scope |
| Serializer v2 → v3 | New namespace + staged migration | Dual-read / rollback compatibility |
| Broken schema in one region | Disable region cleanly, rebuild | Source bulkhead |
| Synchronized TTLs | TTL jitter, refresh-ahead | Hard freshness |
| Hot-key stampede | Single-flight, stale-while-revalidate | Follower deadlines |
| Redis memory pressure | Admission/weight/eviction sizing | Source QPS budget |
| Redis outage | Keep usable L1, bounded fallbacks | Circuit breaker / bulkhead |
| Corrupted full projection | New generation + staged warm-up | Completeness/revision checks |
| Security scope leak | Block unsafe reads immediately, incident response | Fail-closed + bounded source |
| Cold L1 on deploy | Rolling rollout + warm L2/hot keys | Source capacity |
| Legacy cache region | Canary bypass and evidence-backed retirement | Rollback and monitoring |

## 50. Runbook: Before, During, and After Broad Invalidation

### Before

- Record change/incident ID, owner, and exact scope.
- Verify target cache regions, tiers, and key namespaces.
- Document why targeted invalidation is insufficient.
- Measure source baseline and capacity headroom.
- Verify source limits, retry budgets, and circuit breakers.
- Verify dashboards, alerts, abort triggers, and rollback steps.
- Select high-value hot keys/partitions for warm-up.
- Confirm authorization, freshness, and revision behavior.
- Confirm commands affect only the intended instance/namespace.

### During

- Execute in small batches or switch generations gradually.
- Watch cache misses/evictions, source attempts/in-flight, and API p99.
- Pace batches and warm-ups to match live headroom.
- Abort immediately on any correctness or security failure.
- Pause if the source exceeds its budget.
- Never retry non-idempotent clears/deletes unboundedly.
- Track progress and active generation.

### After

- Confirm usable cache hits recover steadily.
- Confirm source QPS and pool waits return to safe levels.
- Verify freshness/`minRevision` compliance and clear invalidation backlogs.
- Verify zero stale-fill or cross-tenant responses occurred.
- Expand warm-up/traffic only while guardrails hold green.
- Document outcomes and harden invalidation tooling.

## 51. Comprehensive Exercise: Recovering After Wiping Redis Cache

A service runs:

```text
API reads                         = 25,000/s
Caffeine L1 usable hit             = 88%
Redis L2 conditional usable hit    = 92%
Source safe QPS                    = 600 physical queries/s
Source query duration              = 250ms
Application replicas               = 24 JVM
Per-JVM source semaphore           = 8
HTTP request deadline              = 300ms
Redis region keyspace              = 15 million entries
```

A full Redis keyspace wipe ran while Caffeine L1 stayed warm on existing pods. Afterward, 12 pods underwent a rolling restart. Some dashboards still showed old data, so the team plans to flush Caffeine cluster-wide.

### Questions

1. Before wiping Redis, how many lookups/s reached L2?
2. What was normal source candidate load?
3. After wiping Redis while L1 stayed warm, what could source candidates climb to?
4. When 12/24 pods restarted, how did the cold L1 fraction shift?
5. If all L1s were flushed too, roughly what source candidate QPS results?
6. What is the total count of local semaphore permits?
7. Does `24 × 8` local concurrency protect a 600 QPS DB limit?
8. At 250 ms source duration, what average concurrency corresponds to 600 QPS?
9. If 70% of same-key requests coalesce, how many leaders remain?
10. Is that within the 600/s source budget?
11. Why must you avoid pre-warming all 15 million keys?
12. Should Caffeine L1 be kept running while Redis is failing?
13. Why would flushing Caffeine after wiping Redis worsen the incident?
14. Which metrics confirm a source avalanche?
15. Give two abort criteria for warm-up.
16. How should a broadly corrupted Redis keyspace use generation switching?
17. How do you guard stale loaders when writers commit newer revisions?
18. Does a Redis lock guarantee a single global leader unconditionally?
19. If the source breaker is `OPEN` and caches are cold, what should the API return?
20. If a value is stale by 10 seconds inside a 30-second hard deadline, may it be served?
21. What changes if the data is checkout payment pricing?
22. When Redis `GET` times out, may it be counted as a cache miss?
23. Why does `@CacheEvict(allEntries=true)` not automatically clear every tier?
24. How do you recover from lost invalidation events?
25. Outline the before/during/after runbook for a broad clear.

### Quantitative Analysis

Before wiping Redis:

\[
Q_{L2}=25{,}000(1-0.88)=3{,}000/s
\]

\[
Q_{\text{source}}=3{,}000(1-0.92)=240/s
\]

With Redis cold and L1 holding 88% hits, source candidates climb up to:

\[
Q_{\text{source candidates}}=3{,}000/s
\]

12.5x above the 240/s baseline prior to single-flight/limiters. If L1 is also cleared:

\[
Q_{\text{candidate}}\approx25{,}000/s
\]

Local permits:

\[
24\times8=192
\]

At 250 ms source duration, 600 QPS corresponds to mean concurrency:

\[
L=600\times0.25=150
\]

192 permits allow higher concurrency than the 150 mean for 600 QPS. With each load holding a permit for 250 ms, theoretical throughput reaches:

\[
Q\approx192/0.25=768/s
\]

Exceeding the 600/s safe budget. You need global rate limits/budgets or fewer permits sized for max replicas, leaving headroom for uncached DB traffic.

If 70% of candidates coalesce:

\[
Q_{\text{leaders}}\approx3{,}000(1-0.70)=900/s
\]

Still above the 600/s budget. **Single-flight is not enough; bulkheads, rate limits, and degraded responses remain necessary.**

## 52. Design Checklist to Avoid Avalanche From Cache Clears

- [ ] Every cache region has an owner, source of truth, and freshness contract.
- [ ] Clears separated by scope: entity, tenant, region, global.
- [ ] Prefer targeted invalidation or versioned generations.
- [ ] Measured source QPS and concurrency budgets documented.
- [ ] Miss candidates projected from L1 and conditional L2 hit ratios.
- [ ] Physical source attempts counted separately from logical requests.
- [ ] Single-flight scope defined explicitly (JVM vs. cluster).
- [ ] Follower waits enforce deadlines and cancellation.
- [ ] Source bulkheads and rate limits enforced at the shared source boundary.
- [ ] Per-JVM permits sized against max autoscaled replicas.
- [ ] Queues bounded with finite wait limits.
- [ ] Retries enforce budgets, jitter, and overall deadlines.
- [ ] Circuit breakers define explicit degraded policies.
- [ ] TTL jitter remains within hard freshness bounds.
- [ ] Soft/hard TTLs and stale policies cleanly separated.
- [ ] Warm-ups target only the hot set within budgets.
- [ ] Warm-ups share the source budget with interactive traffic.
- [ ] Redis cleanup avoids `FLUSHALL` and `KEYS *`.
- [ ] Caffeine L1 preserved when it still holds usable data.
- [ ] Spring `allEntries=true` treated as a high-impact operation.
- [ ] Post-transaction invalidations enforce version guards.
- [ ] Outbox/CDC events are idempotent, durable, and lag-monitored.
- [ ] Generation switches include rollbacks and old-generation retention plans.
- [ ] Any Redis locks use owner tokens, leases, and fencing.
- [ ] Observability separates `MISS`, `ERROR`, eviction, expiry, and fallback reasons.
- [ ] Dashboards track source p99, in-flight, pool waits, QPS, and retry amplification.
- [ ] Pre-approved abort thresholds established before broad clears.
- [ ] Before/during/after runbooks documented.
- [ ] Tested multi-JVM, cold starts, Redis outages, and slow sources.
- [ ] Tested tenant scope, revisions, stale fills, and authorization.
- [ ] Legacy cache snapshots never restored blindly without validity checks.
- [ ] Post-change reviews capture learnings and update controls.

## Conclusion

**Clearing the entire cache causes source overload** because it simultaneously removes the absorption layer shielding databases and downstream APIs from normal request volume. A single cache miss is routine; millions of simultaneous misses after `FLUSHALL`, `allEntries=true`, synchronized TTLs, namespace shifts, or mass restarts trigger a **cache avalanche**, driving source saturation, timeouts, and retry storms.

In **DATA_CACHING**, sound design **invalidates strictly at the needed scope**, switches generations/versions for broad rebuilds, spreads TTLs with jitter, coalesces same-key loads, shields sources with bulkheads and rate limits, bounds queues and retries within deadlines, and pre-warms selectively within budgets. **Caffeine** coalesces only within a cache instance; **Redis** shares state without imposing global source limits; **Spring Cache** `allEntries=true` can ignite miss storms if uncoordinated. Stale entries may be served only within hard freshness and security contracts.

Before clearing, confirm safe source QPS/concurrency and projected misses. During recovery, monitor **physical source attempts, in-flight counts, pool waits, p99, retry amplification, and freshness**, backed by clear abort criteria. When the source lacks headroom, shed or degrade requests intentionally instead of letting every caller retry together. **An invalidation operation is complete only when data is accurate, the source remains protected, and recovery stays observable and reversible.**
