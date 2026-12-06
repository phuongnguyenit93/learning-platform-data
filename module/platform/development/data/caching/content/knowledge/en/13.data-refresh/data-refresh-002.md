# Scheduled Refresh vs. Access-Triggered Refresh

> **Chapter:** Data Refresh  
> **Module:** DATA_CACHING  
> **Focus:** Choosing when and how to repopulate cache entries to keep read latency low, limit database/upstream load, control freshness, and stay within capacity budgets.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **scheduled refresh** (*scheduled/proactive refresh*) from **access-triggered refresh** (*access-triggered/lazy refresh*).
2. Distinguish refresh from **expiration**, **cache miss load**, **prefetch**, **invalidation**, and **expire-after-access**.
3. Design timelines for hot keys, cold keys, and keys updated between two refreshes.
4. Select policies based on key hotness, load cost, key cardinality, freshness contracts, and cache topology.
5. Use Caffeine, Redis, and Spring Cache according to each provider's actual capabilities; avoid assuming a cron job or annotation automatically solves distributed consistency.
6. Add jitter, load limiting, duplicate-load prevention, retries, version/generation guards, and observability to prevent cache avalanches, stampedes, and stale overwrites.

## 1. Why Proactively Decide How Refresh Works?

Caching reduces latency and source load by reusing loaded values. However, those values can become stale after the source changes. If you simply let every key expire on TTL and reload on demand, hot keys suffer noticeable cache misses, and keys expiring close together can overload the DB.

There are two independent questions:

- **When should the cache attempt to load a new copy?** On a periodic schedule, or only when a request shows interest?
- **While loading, what does the reader receive?** A bounded stale value, waiting for fresh data, an approved fallback, or an error?

Scheduled and access-triggered refresh primarily answer **the first question**. Neither creates a consistency contract on its own, nor strictly dictates whether readers receive stale data.

**Running example:** a catalog service has keys `catalog:{tenantId}:{locale}`, read heavily throughout the day; the database is the authoritative source. Catalog updates can happen at any time, and each load takes 80–250 ms.

## 2. Exact Definitions of the Two Strategies

### 2.1. Scheduled Refresh

An agent runs periodically, on a cron schedule, or via a task queue and **proactively** fetches fresh copies for selected keys without waiting for a user to access those keys.

```text
Scheduler / refresh coordinator
      |
      +-- scheduled time reached for key K
                |
                +-- check eligibility and load budget
                +-- read source / recompute value
                +-- verify revision/generation
                +-- publish new cache entry or retain old per policy
```

For example: every 5 minutes attempt to refresh the 500 most-accessed catalogs, spreading the work across the 5 minutes rather than starting everything in the same second.

**Strength:** hot keys are likely to already contain a fresh copy before the next request; avoids expensive misses during peak hours.

**Cost:** may reload keys that are no longer read, consuming DB QPS, CPU, network, and memory; if the job runs on every replica without coordination, the same key may be loaded multiple times.

### 2.2. Access-Triggered Refresh

An entry is marked **eligible for refresh** once it reaches a configured age, but **the next access** triggers the reload.

```text
Request -> cache.get(K)
             |
             +-- hit, refresh threshold not reached -> return current copy
             |
             +-- hit, refresh threshold reached
                      -> trigger/join shared refresh
                      -> return old copy per provider/policy if allowed
                      -> when load completes, publish valid new copy
             |
             +-- miss/expired -> handle load via miss path
```

This focuses cost on keys **actually being used again**, avoiding mass refreshes of cold keys. However, without accesses, the entry is not refreshed; **the first read after the threshold** may still observe the old value.

### 2.3. They Are Not Mutually Exclusive

A system can:

- Schedule refreshes for 1,000 critical hot keys.
- Use access-triggered refresh for moderately warm keys.
- Let cold keys expire on TTL and reload on demand.
- Invalidate immediately after source updates for data groups with strict freshness requirements.

Good strategies are usually **per data group or hotness tier**, rather than forcing one choice on every key.

## 3. Easily Confused Terms

| Mechanism | Trigger | Can Run Without Requests? | Important Caveats |
| --- | --- | --- | --- |
| **Scheduled refresh** | Cron / fixed delay / queue | Yes, while scheduler and workers run | Generates source load even if keys go unread |
| **Access-triggered refresh** | Access after reaching age threshold | Usually no | First read after threshold may get stale data |
| **Load on cache miss** | Cache holds no valid value | No, unless separate prefetch exists | Not a refresh of a still-usable entry |
| **Expire-after-write** | Age since write/load | Does not auto-reload fresh data | Determines whether entry is still valid per TTL |
| **Expire-after-access** | Idle time since last valid access | Does not auto-reload fresh data | Hot keys can live indefinitely even if source changed |
| **Refresh-after-write** | Refresh age reached, then per provider semantics | May trigger only upon read | Not synonymous with expiration |
| **Invalidate** | Source write, event, admin action | Yes, via event/job | Removes old copy; does not populate new copy by default |
| **Prefetch / warm-up** | Traffic prep / startup | Yes | Creates entries not yet read |

**Critical distinction:** `expireAfterAccess` means *extending lifetime based on access*, **not** *refreshing data from the source on access*. Re-reading an entry does not change the payload inside it.

## 4. Comparing Timelines for a Single Key

Suppose a catalog entry contains revision 10, loaded at `t=0`; the source commits revision 11 at `t=40s`.

### 4.1. Scheduled Refresh Every 60 Seconds

```text
t=0        Refresh and cache revision 10
t=40       DB commits revision 11
t=60       Scheduler loads revision 11
t=60+L     Publish revision 11 if valid
t=65       Read request can receive revision 11
```

Under an ideal schedule—where jobs always run on time, source loads return committed data, publishes are safe, and no errors occur—the stale window after commit is bounded near **time until next refresh + load latency**.

However, a job starting at `t=60` does not mean the new copy appears at `t=60`; queues, DB/API calls, retries, network latency, multi-tier invalidation, and job failures all add delay.

### 4.2. Access-Triggered Refresh

```text
t=0        Cache revision 10
t=40       DB commits revision 11
t=60       Entry becomes eligible for refresh
t=240      First read after threshold -> triggers refresh
t=240+L    New copy can be published
```

If configured to return the old value while refreshing, **the request at t=240 may still receive revision 10**, even though the source changed 200 seconds earlier. Without expiration or a proper maximum-stale guard, access-triggered refresh provides no fixed upper bound on data age after commit.

### 4.3. What If a Cold Key Expires Before Being Read?

An unread entry can expire due to TTL or eviction. The subsequent access is a **cache miss**, usually waiting for the loader or hitting a fallback. Do not call this miss "refreshed in the background on schedule."

## 5. Policy Comparison Matrix

| Criterion | Scheduled | Access-Triggered |
| --- | --- | --- |
| Cost for cold keys | Can be wasteful if schedule scans all keys | Usually low when there are no reads |
| Hot key readiness | High when hot set is chosen accurately | Depends on reads occurring after threshold |
| First read after refresh threshold | Likely already has the new copy | Can trigger refresh and receive old copy / wait |
| Source load | Determined by scheduler; smoothable over time | Driven by traffic; bursts when many keys are read together |
| Control scope | Cluster-wide coordination possible with a coordinator | Typically initiated per instance/provider |
| Complexity | Key selection, scheduling, ownership, checkpoints, retries | Handling concurrent refreshes, Future failures, stale/expiry |
| Unread keys | Can still be updated | Not updated automatically |
| Correctness | Does not guarantee always-fresh data | Does not guarantee always-fresh data |
| Best fit | Predictable hot sets, high load cost | Long tail, uneven hotness, avoiding wasted refreshes |

**Do not reduce this to "scheduled is always fresher."** A failed scheduler or one reading a lagging read replica can load stale data. On-access refresh triggers very quickly for continuously read keys and can outperform a coarse scheduled job.

## 6. Separating Three Deadlines: Refresh, Expiry, and Maximum Stale

A configuration may define:

- `refreshThreshold = 5m`: after 5 minutes, the entry is **eligible to attempt renewal**.
- `expireAfterWrite = 15m`: when the entry reaches its provider age limit, it is no longer treated as a valid hit under that expiry policy.
- `maximumSourceStaleness = 30s`: after the DB commits a new version, the old entry must not be served for more than 30 seconds; this is a **business contract** and generally cannot be inferred from the two numbers above alone.

```mermaid
flowchart TD
    A["Cache entry written"] --> B{"Refresh threshold reached?"}
    B -- "No" --> C["Hit per cache policy"]
    B -- "Yes" --> D{"Trigger strategy?"}
    D -- "Scheduled" --> E["Scheduler queues refresh"]
    D -- "Access-triggered" --> F["Read triggers refresh"]
    E --> G["Load and verify version"]
    F --> G
    G --> H{"Load succeeded and still valid?"}
    H -- "Yes" --> I["Publish new copy"]
    H -- "No" --> J["Keep/drop old copy per expiry and freshness"]
```

### Terminology Pitfalls

The refresh threshold is **not** the point by which every user is guaranteed to see the new version. Expiry is **not** elapsed time since DB commit. And business-acceptable staleness **cannot be created** merely by setting a very short refresh interval.

For access permissions, checkout prices, or quotas, you need version checks or authoritative reads at the decision point—not just scheduled refreshes.

## 7. Designing Refresh Schedules: Fixed Rate, Fixed Delay, and Cron

A scheduler can run via:

| Mechanism | Characteristics | Risks to Watch |
| --- | --- | --- |
| **Fixed delay** | Waits a set interval after the previous run finishes per scheduler | Slow jobs stretch the actual cycle |
| **Fixed rate** | Runs scheduled at a steady cadence | Can build backlog when loads are slow; overlap/queuing depends on scheduler and worker count |
| **Cron** | Wall-clock schedule, e.g., every 5 minutes | Multiple instances fire at the exact same instant |
| **Per-key due time** | Each key has its own jittered refresh time | Needs registry/queue, checkpoints, restart handling |
| **On-change event** | When the source commits a change | Not time-based refresh, but valuable in combination to cut staleness |

**In Spring:** schedulers run in **every application instance with scheduling enabled**. If 10 replicas all have `@Scheduled(cron = ...)`, by default 10 jobs run at every tick unless coordination is added.

Local-timezone cron schedules can skip or repeat ticks on DST transitions; specify explicit timezones for operational schedules. For relative TTL cycles, elapsed-time intervals are usually simpler than local wall-clock schedules.

### Scheduling Per Key

Suppose 30,000 hot keys need refreshing every 5 minutes on average. Theoretical mean load if all are loaded periodically:

\[
Q_{\text{mean refresh}}=\frac{30.000}{300s}=100\ \text{loads/s}
\]

If the scheduler kicks off all 30,000 loads in **one second**, the instantaneous peak can hit 30,000 attempts/s even though the 5-minute average is 100/s. Thus you must **spread the schedule and cap total load**, not just set a 5-minute cron.

If 10 replicas run that same job without coordination, work can multiply nearly 10x—to 1,000 loads/s average and an even higher peak. That is separate from duplicate delivery of a single event.

## 8. Scheduled Refresh: Refresh Only Keys Worth Refreshing

Refreshing every key that ever existed is usually wasteful. An eligible key list can be based on:

1. **Hot working set:** keys whose recent access count exceeds a threshold.
2. **Load cost:** a key taking 500 ms to build benefits more from proactive refresh than one taking 2 ms.
3. **Stability and freshness rules:** data that must reflect source updates quickly.
4. **Expected reads before the next refresh:** avoid loading keys that will never be read again.
5. **Size:** large-payload entries need separate admission rules.
6. **Tenant quotas:** one tenant with many hot keys must not monopolize the source budget.

A smart scheduler can track sliding-window hotness and prioritize keys by estimated benefit:

\[
\text{refresh benefit} \approx
P(\text{key will be read})\times\text{cost of an avoided cache miss}
-\text{cost of refresh}
\]

This is a qualitative model, not a standard measurement formula. Collect real traces, read counts, source latencies, and value sizes.

**Cold keys:** if unread for hours, usually let TTL/eviction remove them and reload on demand rather than scheduling refreshes forever.

## 9. Practicing with Caffeine `refreshAfterWrite`

Caffeine's `LoadingCache` supports age-based entry refresh. Java example with a synchronous repository:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class CategoryCacheService {
    private final LoadingCache<CategoryKey, CategoryDto> cache;

    public CategoryCacheService(
            CategoryRepository repository,
            Executor boundedRefreshExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .executor(boundedRefreshExecutor)
            .recordStats()
            .build(repository::loadCategory);
    }

    public CategoryDto get(CategoryKey key) {
        return cache.get(key);
    }
}
```

`CategoryKey`, `CategoryDto`, and `CategoryRepository` are hypothetical application types. This snippet demonstrates the API, not a standalone compilable project.

### Behavior You Must Understand

- `refreshAfterWrite(5m)` marks an entry **eligible for refresh** once it reaches that age; it does not mean Caffeine runs a background job at minute 5 for the whole cache.
- With a loading cache, a read of an eligible entry can trigger a refresh; while the refresh runs, readers may receive the **currently held** value per Caffeine semantics.
- If the refresh loader fails, Caffeine may retain the old value and record the error; continuing to serve it must be governed by `expireAfterWrite` and your freshness contract, never assuming permanent validity.
- `expireAfterWrite(15m)` is a separate expiration policy. Entries can still be evicted earlier due to capacity before 15 minutes.
- `boundedRefreshExecutor` does not turn a blocking JDBC call into non-blocking I/O; it only dispatches the blocking work to another thread if reload executes on the executor.
- Concurrency for the same key within **one JVM** can be coordinated by the provider; across multiple instances, Caffeine does not share in-flight refreshes.

**Note:** detailed loading/refresh semantics and executor usage must be tested against your exact Caffeine version. If the refresh path runs on an unbounded executor or unbounded queue, many hot keys reaching refresh age together can cause backlog and DB overload.

## 10. Access-Triggered Refresh Is Not `expireAfterAccess`

Two configurations look similar but have completely different purposes:

```java
// Example A: triggers loading a fresh copy after reaching age threshold.
Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofMinutes(5));

// Example B: entry expires only after 5 minutes without any access.
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5));
```

In Example B, a continuously read hot key may never remain idle for 5 minutes and therefore stays alive **even though the DB has changed**. `expireAfterAccess` cannot substitute for refresh or post-commit freshness bounds.

A design can combine expire-after-access to evict cold keys and refresh-after-write to renew hot keys, while still defining separate staleness bounds and handling source updates.

## 11. Scheduled Refresh with Spring `@Scheduled`

A Spring service can run a job refreshing a hot-key list:

```java
import java.time.Duration;
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CategoryRefreshJob {
    private final HotKeyRegistry hotKeys;
    private final CategoryRepository repository;
    private final VersionedCacheWriter cacheWriter;

    public CategoryRefreshJob(
            HotKeyRegistry hotKeys,
            CategoryRepository repository,
            VersionedCacheWriter cacheWriter) {
        this.hotKeys = hotKeys;
        this.repository = repository;
        this.cacheWriter = cacheWriter;
    }

    @Scheduled(fixedDelay = 60_000)
    public void refreshSelectedKeys() {
        // Take a small batch only; cluster-wide limits must exist outside this example.
        List<CategoryKey> batch = hotKeys.nextBatch(100);

        for (CategoryKey key : batch) {
            try {
                CategorySnapshot snapshot = repository.loadCurrent(key);
                cacheWriter.publishIfCurrent(key, snapshot,
                    Duration.ofMinutes(10));
            } catch (RuntimeException error) {
                // Emit controlled metrics/logs and schedule appropriate retry.
                recordRefreshFailure(key, error);
            }
        }
    }
}
```

This code is an **architectural sketch**, using interfaces/types/methods that the application must implement. Running `@Scheduled` requires enabling scheduling and configuring an appropriate executor/task scheduler.

### What Production Must Add

1. **Cluster coordination:** this job runs on every replica that enables scheduling. Use key sharding, a coordinator/lease, a dedicated worker, or assignment logic to avoid duplicate loads.
2. **Bounded source load:** `nextBatch(100)` does not enforce a concrete QPS or bounded concurrency cap. If each load takes 300 ms, the job can run long and delay the next cycle.
3. **Timeouts and retries:** enforce repository/API timeouts and backoff; never hammer a failing DB with rapid retries.
4. **Publish the right revision:** `publishIfCurrent` must check version/generation safely so late old copies are never written.
5. **Do not extend stale data:** if the source returns an outdated snapshot due to replica lag, enforce a minimum valid revision.
6. **Partitioning/fairness:** do not let one tenant's first 100 keys constantly get refreshed while other keys starve.
7. **Verification checkpoint:** track which cache tier succeeded and whether other L1/L2 caches can still be stale.

If a single job is enforced via a distributed lock, an expired lock while the old worker is still running can cause **two jobs to publish concurrently**. Version/fencing remains essential even with a distributed lease.

## 12. Spring Cache: How `@Cacheable`, `@CachePut`, and `@Scheduled` Work Together

Spring Cache provides annotation-based cache access, with each annotation playing a distinct role:

| Annotation | Typical Meaning | What It Does Not Do Automatically |
| --- | --- | --- |
| `@Cacheable` | Looks up cache, invokes method on miss per configuration | Does not run periodic refreshes |
| `@CachePut` | Executes method and stores result in cache per configuration | Does not detect which keys need refresh or handle source revisions |
| `@CacheEvict` | Removes specified cache entry/scope | Does not load a fresh value from the source |
| `@Scheduled` | Triggers method on a schedule | Does not perform cache ops or coordinate replicas |
| `@Transactional` | Manages transactions via Spring | Does not make DB + Redis a single atomic transaction |

Example calling a refresh method from **another bean**:

```java
import org.springframework.cache.annotation.CachePut;
import org.springframework.stereotype.Service;

@Service
public class CategoryRefreshWriter {
    private final CategoryRepository repository;

    public CategoryRefreshWriter(CategoryRepository repository) {
        this.repository = repository;
    }

    @CachePut(
        cacheNames = "category-details",
        key = "#key.tenantId() + ':' + #key.locale()"
    )
    public CategoryDto refresh(CategoryKey key) {
        return repository.loadCurrent(key).toDto();
    }
}
```

The scheduled job calls `CategoryRefreshWriter.refresh(key)` through the Spring proxy. Calling a `@CachePut` method from **inside its own bean** via `this.refresh(key)` typically bypasses the caching advice under standard proxy settings.

**Important limitation:** standard `@CachePut` puts by key and **does not automatically perform revision CAS**. When concurrent writers/refreshes/loaders exist, use a version-aware adapter if stale overwrites must be prevented. With Redis, verify serializers, actual TTLs, key prefixes, `CacheManager`, and transaction ordering.

## 13. Redis Does Not Refresh Source Data on Its Own

Redis manages keys/values, expiry, and eviction; it has no knowledge of which SQL query or API to call when a value reaches a refresh threshold. For example:

```redis
SET catalog:t42:vi "value-revision-28" PX 600000
PTTL catalog:t42:vi
```

`PX 600000` sets a 10-minute relative expiry. When it expires, Redis treats the key as expired and lookups return a miss; it **never** calls your repository to reload from the DB.

Refreshing Redis requires an application actor:

- A scheduler/background worker selects keys and calls the source.
- A Redis GET request hits a miss or an application-managed refresh threshold.
- Events/outbox from DB commits trigger invalidation/refresh.
- A combination of the above, guarded by version/generation for correctness.

### Attaching Metadata to Decide Refresh on Request

An illustrative cache envelope:

```json
{
  "tenantId": "t42",
  "key": "catalog:t42:vi",
  "revision": 28,
  "valueSchema": "catalog-v3",
  "refreshedAt": "2026-12-05T02:00:00Z",
  "payload": {
    "items": ["A", "B"]
  }
}
```

`refreshedAt` helps track age since load, but it is **not the DB commit timestamp**. If clocks skew between the app and Redis, wall-clock age calculations can be wrong. For strict source staleness bounds, use source revisions/generations or a trustworthy time source rather than just comparing `Instant.now()` across machines.

## 14. Access-Triggered Refresh on Redis: Designing Outside the Cache

A service-layer logic pattern:

```text
GET Redis key
   |
   +-- missing -> bounded source load, then cache
   |
   +-- hit and refresh threshold not reached -> return value
   |
   +-- hit and refresh threshold reached
            -> try to register one in-flight refresh for the key
            -> if refresh already running, do not start a duplicate
            -> return old value only if within freshness policy
            -> worker loads source and publishes if revision is valid
```

**Difference from Caffeine:** Redis does not hold an application loader Future for you. With multiple replicas, each replica may hit the same key and decide to refresh unless coordination is in place.

You can use:

- **Per-key single-flight within a JVM** to coalesce requests for the same key.
- **Distributed refresh lease** when the benefit outweighs cost and timeout, fencing, and crash recovery are designed.
- **Refresh coordinator** selecting keys and publishing results by source revision.
- **Jittered refresh due times** to avoid many keys triggering simultaneously.

A simple Redis distributed lock like `SET refresh-lock:key token NX PX 5000` only grants lock ownership **for an interval**. A worker may take longer than 5 seconds, letting the lock expire and another worker run. Never assume that lease alone prevents old results from overwriting new ones; enforce **fencing/version checks** at publish time.

## 15. Latency and Cost: Calculating Refresh Load

Suppose a system has:

- 100,000 keys currently in cache.
- 10,000 keys read continuously.
- 90,000 keys almost never read again during the day.
- Planned refresh every 5 minutes.
- Each refresh executes 1 source query.

If scheduled refresh scans **all** 100,000 keys:

\[
Q_{\text{all}} = \frac{100.000}{300}
\approx333{,}3\ \text{loads/s}
\]

If refreshing only the 10,000 hot keys:

\[
Q_{\text{hot}} = \frac{10.000}{300}
\approx33{,}3\ \text{loads/s}
\]

This saves roughly 300 loads/s on average under these assumptions. If all 10,000 hot keys are read frequently and access-triggered refresh also runs every 5 minutes, cost approaches 33.3 loads/s plus cold misses.

**Note:** these numbers represent *average intended job starts*, not actual peak QPS. If the scheduler launches all tasks simultaneously, peaks are much higher. If DB queries vary in cost, weight by CPU/I/O time and concurrency rather than merely counting queries.

### Net Benefits to Balance

A refresh can:

- **Avoid** an expensive miss on the next request.
- **Create** a source query for a key nobody reads.
- **Increase** staleness risk if reading a lagging replica and overwriting blindly.
- **Alter** entry lifetime and memory footprint.
- **Smooth** load work instead of concentrating it when TTLs expire.

Tune `refreshInterval` by testing multiple values against real workloads and measuring hit/miss, p95/p99, source QPS, queue depth, memory, and freshness.

## 16. Preventing Cache Avalanches from Synchronized Schedulers

A cron running at minutes 0, 5, 10... on every instance can cause all keys to **load together** and **receive new TTLs together**. Over time, keys expire together again, triggering a cache avalanche.

Protective layers:

1. **Spread per-key refresh due times:** use jitter within acceptable bounds.
2. **Rate-limit the source:** cap QPS and total in-flight loads cluster-wide.
3. **Bounded queues/executors:** never accept unbounded refresh tasks.
4. **Prioritize hot keys:** do not scan cold keys without benefit.
5. **Shard by key/tenant:** prevent every replica from doing the same work.
6. **Per-key single-flight:** avoid duplicate loads across requests/jobs.
7. **Timeouts, backoff, circuit breakers:** avoid amplifying source load on errors.
8. **Staged rollout/warm-up:** avoid new namespace keys going cold simultaneously.

A bounded refresh queue needs a full-queue policy: defer, drop low-priority tasks, enforce deadlines, or trigger read fallbacks. Never let overdue refresh tasks accumulate unbounded in memory.

## 17. Access-Triggered Refresh: Single-Flight and Deadlines

Suppose entry K hits its refresh threshold and 1,000 requests arrive within 100 ms. If each request initiates its own HTTP/DB call, that is a **cache stampede**.

Coordinating them:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Cache as Refresh coordinator
    participant DB as Source
    A->>Cache: get(K) eligible for refresh
    Cache->>DB: load(K) once
    B->>Cache: get(K)
    Cache-->>B: join in-flight refresh
    DB-->>Cache: new revision
    Cache->>Cache: publish if version valid
```

**Subtlety:** Requests A and B may have different deadlines; one request timing out or canceling **must not accidentally cancel** the shared refresh that other requests depend on. Decouple the refresh task's lifetime from individual callers while ensuring orphan refreshes cannot live forever.

With 10,000 distinct keys hitting their refresh threshold together, per-key single-flight still produces 10,000 loads. You also need a **global concurrency/QPS budget**.

## 18. Combining Refresh with Expiration and Stale Fallback

A common organization:

| Situation | Recommended Behavior |
| --- | --- |
| Valid entry, before refresh threshold | Return immediately |
| Valid entry, refresh threshold reached | Trigger or join refresh; return stale if allowed |
| Expired entry, no stale policy | Cache miss; load fresh or fail by deadline |
| Valid stale grace available | Return stale within approved window; initiate controlled refresh |
| Maximum stale exceeded | Do not return old copy; read authoritative source or error |
| Source failure during refresh | Retry/backoff; keep or drop old copy strictly per policy |
| Critical DB update | Invalidate/version immediately via event, do not wait for schedule |
| Cache entry evicted | No stale value available; follow miss path |

**Warning:** a cache entry expired and removed by the provider cannot serve as a stale fallback automatically. If stale grace is needed, design storage/retention bounds compatible with your provider and expiration rules. Never assume every cache lets you read expired entries.

**Never extend stale data indefinitely:** if refreshes fail repeatedly, the system must not keep "extending the old value's TTL" just to preserve hit rate and silently break the business contract.

## 19. Refresh Can Cause Version Regression After an Update

A serious race:

1. Refresh worker A starts reading revision 15 from DB/read replica.
2. Write request B commits revision 16 and invalidates or publishes to cache.
3. A completes after B and puts revision 15.
4. Subsequent requests see the old revision 15, sometimes with a fresh TTL.

```mermaid
sequenceDiagram
    participant Refresh as Refresh worker A
    participant DB as DB
    participant Writer as Writer B
    participant Cache as Redis/Caffeine
    Refresh->>DB: Start loading revision 15
    Writer->>DB: Commit revision 16
    Writer->>Cache: Invalidate/publish revision 16
    DB-->>Refresh: Revision 15 arrives late
    Refresh->>Cache: PUT revision 15
    Note over Cache: Without guards, cache regresses
```

Protect **every cache-population path**, not just scheduled refresh:

- Load-on-miss.
- Access-triggered refresh.
- Scheduled refresh.
- Event-driven refresh.
- Write-through publish.
- Repair/reconciliation jobs.

### Available Guardrails

- **Monotonically increasing source-assigned revision**, carried alongside the value.
- **Version-aware atomic put:** publish only when the candidate is no older than the valid entry, or matches generation.
- **Generation token/fencing:** workers started under an old generation cannot publish once the generation advances.
- **Versioned keys:** each snapshot/version has its own namespace and readers select the current trusted version.
- **Source check on the decision path:** for operations requiring strong consistency.

**Empty-cache case:** comparing only against the revision currently in cache is insufficient. When an entry is invalidated/evicted, an old refresh can see an empty slot and put the stale value. Maintain trusted generation markers or enforce strict source/read-path verification so stale values are rejected.

## 20. Scheduled Refresh Does Not Automatically Achieve Bounded Staleness

Suppose a job runs every `P=60s`, source loads take at most `L=2s`, and publish/multi-tier propagation takes at most `D=1s`.

Under an **ideal model**—where the job always runs on time, the source returns the latest copy, every update is picked up on the next run, no races occur, and no errors pause execution—the delay from DB commit until readers stop seeing the old copy is roughly:

\[
S_{\text{ideal}}\lesssim P + L + D
=63s
\]

This is only a **conditional upper bound**. If the source updates right after a job reads, the next job picks it up, making delay close to `P`. However, if a scheduler skips a cycle, queues stall, reads hit a lagging replica, publishes fail, or an L1 misses an update, staleness can exceed 63 seconds.

### Same for Access-Triggered Refresh

Without reads there is no refresh; the first read after the threshold can receive stale data. Thus `refreshAfterWrite(60s)` alone cannot promise "every read 60 seconds after a DB commit sees the new copy."

If the business requires a hard bound after commit, use **event-driven invalidation, revision/read validation, stale deadlines, and fail-closed/bypass** when unverifiable. TTL or cron are only supporting layers.

## 21. Redis L2 and Caffeine L1: Who Refreshes Which Tier?

A multi-tier application:

```text
API instance A -> Caffeine L1(A) -\
API instance B -> Caffeine L1(B) --+--> Redis L2 --> DB
API instance C -> Caffeine L1(C) -/
```

At least three coordination patterns exist:

1. **Refresh Redis L2 only:** a scheduler publishes new copies into Redis; Caffeine L1 may still hold old copies until expired or invalidated.
2. **Refresh each L1 on access:** L1 loads from Redis; Redis may still be stale while L1 assigns a fresh TTL, extending copy lifetime.
3. **Refresh Redis + event/generation to L1s:** reduces the chance an instance keeps serving stale data, though events can lag or be lost.

### Sound Handling

- Define the **valid source of each tier**. Is refreshing L1 from Redis different from refreshing L2 from DB?
- When L1 pulls a value from L2, never grant it a lifetime longer than **the remaining validity budget of the origin copy** if multi-tier age bounds are required.
- Use source revisions/generations for bounded staleness from DB commit; Redis `PTTL` does not prove the DB has not changed.
- If an L1 misses events or went offline, it must resync generation or bypass until validity is confirmed.
- Measure `stale-served` on the request path, not just Redis publish latency.

With multiple replicas, having **one assigned coordinator** run scheduled refreshes into Redis L2 is usually simpler than every API replica refreshing the same L2 keys. Still, coordinator failures need failover and late-task protection.

## 22. Handling Refresh Failures and "Unknown" States

Classifying refresh outcomes:

| Status | Meaning | Handling |
| --- | --- | --- |
| **SUCCESS** | Load/publish confirmed across target tiers | Record new revision and refresh timestamp |
| **SOURCE_TIMEOUT** | Could not fetch source data within deadline | Retry with backoff; never mark old copy as fresh |
| **SOURCE_NOT_FOUND** | Source confirms entity is absent | Separate negative-cache / DELETE policy |
| **PUBLISH_TIMEOUT_UNKNOWN** | Unclear whether Redis applied the put | Idempotent/version-aware retry and reconcile |
| **VERSION_REJECTED** | Stale refresh rejected due to newer revision/generation | Do not treat as data error; track to investigate races |
| **OVER_CAPACITY** | No permits/executor slots remaining | Defer/drop by priority; never queue unbounded |
| **CONSUMER_STOPPED** | Scheduler/worker no longer running | Alert and trigger failover / read fallback |
| **SCHEMA_MISMATCH** | Deserialization failure or incompatible projection | Controlled quarantine/invalidation; no blind retries |

**Refresh failure differs from cache miss failure:** if an entry remains valid under stale policy, return it and log the refresh failure. For cold misses or transaction-critical data, wait for a trustworthy source or return an error.

Unbounded retries can create a **retry storm** right when the DB is struggling. Apply exponential backoff with jitter, retry budgets, and circuit breakers.

## 23. Optimizing Schedules by Hotness and Efficiency Thresholds

Example composite policy:

| Group | Characteristics | Approach |
| --- | --- | --- |
| **Hot, expensive load** | Heavily read, 200–500 ms to build | Jittered scheduled refresh + single-flight |
| **Hot, cheap load** | Heavily read, 3–10 ms DB/API load | Access-triggered refresh or load on miss |
| **Long-tail** | Most keys read once | TTL/eviction; no bulk periodic refresh |
| **Event-driven changes** | Infrequent updates needing fast reflection | Event invalidation/versioning + refresh as needed |
| **Immutable snapshots** | Clear `datasetVersion`, payload unchanged within version | Key by version; refresh adds little, TTL manages capacity |
| **Sensitive data** | Needs source-verified authorization/decisions | Authoritative read or version validation; refresh only for display path |

Track **read benefit per refresh**:

\[
\text{Refresh efficiency}
= \frac{\text{estimated cache misses avoided}}
{\text{actual refresh loads executed}}
\]

Exact measurement is not always possible without a counterfactual. Use A/B tests, trace replay, or source QPS comparisons under equivalent traffic to estimate. If a group refreshes 100,000 times/day to avoid only 50 misses, scheduled refresh for that group is usually not worth the cost.

## 24. Observing the Refresh System

| Suggested Metric | What You Need to Know |
| --- | --- |
| `cache_refresh_due_total` | How many entries reached the refresh threshold? |
| `cache_refresh_attempts_total` | How many refresh tasks actually started? |
| `cache_refresh_success_total` | How many refreshes published successfully? |
| `cache_refresh_failure_total` | Errors broken down by source, timeout, Redis, schema |
| `cache_refresh_skipped_total` | Deferred/skipped due to capacity, cold keys, or generation change |
| `cache_refresh_duration_seconds` | Load + publish duration p50/p95/p99 |
| `cache_refresh_queue_wait_seconds` | How long tasks wait for permits/executors |
| `cache_refresh_inflight` | Active refreshes per instance/cluster |
| `cache_refresh_duplicate_avoided_total` | Coalescing/lease effectiveness |
| `cache_last_refresh_age_seconds` | Time since last successful refresh |
| `cache_revision_mismatch_total` | Refreshes inconsistent with source |
| `cache_stale_served_total / stale_age_seconds` | Stale serves and age vs. source |
| `cache_hit / miss / eviction` | Effectiveness and capacity cost |
| `db_upstream_qps / latency / connections` | Source load driven by refreshes and misses |
| `api_p95/p99_latency / error_rate` | Actual user experience |

With schedulers, include **heartbeats, overdue task counts, and oldest queued task age**. A job silently not running due to a config bug can make "refresh errors = 0" look healthy; alert on **zero refresh attempts when attempts are expected**.

**Freshness metrics:** if the contract ties to DB commits, measure from source commit until the last request stops receiving the old revision. Cache `refreshedAt` is no substitute for source commit timestamp. Cross-host time deltas must account for clock skew or use reliable revisions/generations.

Never put raw keys, user IDs, payloads, or high-cardinality tenants into metric labels. Use cache group, outcome, source type, or bounded tenant buckets.

## 25. Testing Refresh Timing and Failures

| Scenario | Test Method | What Must Be Proven |
| --- | --- | --- |
| No accesses | Entry reaches refresh threshold without GETs | Access-triggered does not self-refresh without another schedule |
| First read after threshold | Fake ticker advances entry past threshold | Refresh triggers per provider semantics; response obeys stale policy |
| Refresh failure | Loader throws/times out | Not marked successful; stale never served past limit |
| Scheduler on multiple replicas | Run 3 instances with same cron | Does not triple source load beyond budget |
| Scheduler slower than period | Job exceeds next tick interval | Does not create unbounded queues/overlaps |
| Many keys due together | 10,000 keys cross threshold quickly | Bounded concurrency, QPS, and jitter cap peak load |
| Cold key | No GETs for hours | No wasted refreshes if group is on-access only |
| 1,000 concurrent hot-key requests | Multi-worker test | Does not run 1,000 duplicate refreshes on same key |
| 5,000 distinct keys due together | Multi-key request burst | Global load limit still protects the source |
| DB commit mid-refresh | Loader v12 starts; writer commits v13 | v12 neither published nor served in violation of contract |
| Read replica lag | Loader reads replica with older revision | Version validation / bypass behaves properly |
| Redis unavailable | Block Redis during publish | Bounded retries; not falsely marked synced |
| L1 out of sync with L2 | Redis updates while one Caffeine instance offline | Resync/invalidation; SLO verified on read path |
| Cache evicted during refresh | Entry evicted due to capacity | Cold keys not resurrected outside admission policy |
| Negative caching and DELETE | Create/delete during in-flight refresh | Deleted object not resurrected; false 404 not retained |
| Rolling upgrade | Change `keyfmt`/`projectionVersion` | Old refresh worker cannot publish into new namespace |

### Deterministic Testing with Tickers/Clocks

With Caffeine, pass a **fake ticker** to control entry age deterministically in unit tests. For schedulers, abstract the clock or use a virtual scheduler to inspect due-time plans; Redis and Spring scheduling still require integration tests against the actual provider versions.

**Never rely solely on `Thread.sleep(...)`** to prove refresh boundaries, as CI runners can stall. For network/DB timeouts and races, use latches/futures or fault injection rather than hoping timing aligns by chance.

### Effectiveness Comparison Matrix

To evaluate, run the same workload under:

1. TTL and load-on-miss only.
2. Access-triggered refresh with concurrency limits.
3. Scheduled hot-key refresh with jitter and rate limiting.
4. Hybrid scheduled + access-triggered + event invalidation.

Compare holistically: load QPS, refresh QPS, miss rate, p95/p99, memory, queues, stale-served count, and error rate. An option that lowers miss rate while increasing DB QPS 5x is not automatically better.

## 26. Deployment Scenario: Multi-Tenant Catalog

Suppose a system has:

- 12 Spring Boot replicas.
- Shared Redis L2, Caffeine L1 on each replica.
- 50,000 catalog keys by tenant/locale.
- 5,000 hot keys generating 90% of reads; 45,000 cold keys rarely accessed.
- Average DB catalog load = 120 ms.
- Safe remaining source refresh capacity = **200 loads/s** after subtracting business traffic.
- Catalogs may lag at most 60 seconds after source commit per display contract; sensitive visibility permission changes must never rely on stale cache to grant access.

### An Intentional Configuration

1. **Hot key tier:** scheduler spreads 5,000 keys over a 5-minute cycle, averaging ~16.7 loads/s, with jitter and a cluster QPS cap under 200/s.
2. **Long-tail tier:** on-access refresh when an entry exists, load-on-miss when expired/evicted. Do not refresh all 45,000 keys every 5 minutes.
3. **Source changes:** outbox/event invalidates or advances revision/generation on DB commit; scheduler does not replace the 60-second bound if events lag.
4. **Multiple replicas:** one coordinator/sharded scheduler refreshes Redis L2; L1 verifies versions / receives invalidations or resyncs.
5. **Race prevention:** every publish carries its revision; workers reading old snapshots cannot overwrite backward.
6. **Source failures:** retry/backoff without exceeding 200 loads/s; serve stale only within contract, otherwise bypass/fail fast.
7. **Verification:** measure from commit until the last read still seeing the old revision on each instance; monitor QPS, misses, queues, stale serves, and p95.

**Quick math:** if scheduled refresh ran on all 50,000 keys every 5 minutes, average demand is:

\[
50.000/300\approx166{,}7\ \text{loads/s}
\]

That consumes nearly the entire 200 loads/s budget **before** counting cache misses, retries, spikes, or source failover. Refreshing only the hot set preserves headroom for other load.

## 27. Practice Exercise: Choosing Schedule and Read Path

A product recommendation service has:

- 20,000 keys, of which 2,000 hot keys serve 85% of reads.
- Building recommendations from upstream takes 300 ms per call.
- The API needs p95 under 150 ms for most reads, though responses may serve recommendations up to 2 minutes stale if still valid per contract.
- Upstream allocates only 80 requests/second for refreshes and cache misses.
- Users update recommendation preferences; the source increments a revision.
- Three replicas use Caffeine L1 and Redis L2; each replica has its own Spring scheduler.

### Questions

1. Explain the difference between scheduled refresh and access-triggered refresh when a key goes unread for 1 hour.
2. If all 20,000 keys refresh every 5 minutes, what is the average refresh rate in requests/s? What about just the 2,000 hot keys?
3. If all three replicas run the same cron without coordination, by how much can the load multiply?
4. Does Caffeine's `refreshAfterWrite(5m)` guarantee upstream is called every 5 minutes for every key? Why?
5. If the first request after the refresh threshold gets the old value, what conditions allow returning that result?
6. If loader A fetches revision 41 before a writer commits revision 42, how do you stop A from publishing revision 41 afterward?
7. How would you combine TTL, scheduler, on-access refresh, and invalidation to reduce p95 without exceeding 80 upstream QPS?
8. Which metrics and fault injections prove the design meets requirements?

### Reference Answers

**1. No reads:** a scheduler may still reload the key if selected; access-triggered refresh does not run without requests. Cold keys should generally expire/evict.

**2. Averages:**

\[
20.000/300\approx66{,}7/s,\quad
2.000/300\approx6{,}7/s
\]

66.7/s for the full set nearly exhausts 80/s before misses or retries; hot-set-only saves substantial capacity.

**3. Duplicate schedulers:** if all three replicas run the same job, load can reach ~3x unless coordinator/sharding/leases are used. TTL jitter alone does not prevent duplicate per-key work across replicas.

**4. Caffeine:** no. `refreshAfterWrite` sets an eligibility threshold; a subsequent read triggers the reload, rather than a cron refreshing every entry at minute 5.

**5. Serving stale:** only when the held snapshot is within business limits, violates no permissions or required minimum revision, and has a defined error/fallback path.

**6. Preventing regression:** use revision/generation with atomic conditional publish or versioned keys and a trustworthy current-version source; apply this to read-loaders and refresh jobs alike.

**7. Combined strategy:** jittered scheduled refresh for the 2,000 hot keys, access-triggered for the long tail, event invalidation on source updates, a global 80 QPS budget with headroom, single-flight, and timeouts/backoff. L1/L2 must coordinate versions/TTLs so stale values are not re-extended indefinitely.

**8. Measurement:** refresh attempts/success/fail/queue, upstream QPS, cache hit/miss, p95/p99, stale-served/age, revision mismatches, scheduler lag, duplicates avoided, and memory. Test many keys due together, 3-replica scheduler duplication, upstream timeouts, writer commit mid-refresh, and an L1 missing an event.

## 28. Refresh Strategy Selection Checklist

- [ ] Distinguished refresh from expiry, load-on-miss, prefetch, and expire-after-access.
- [ ] Measured hot/long-tail working set and per-group load cost.
- [ ] Defined a freshness contract tied to source commits, not just entry age.
- [ ] Identified which schedulers run on how many replicas, and whether sharding/leases/failover exist.
- [ ] Scheduled refresh uses jitter, bounded QPS/concurrency, timeouts, and backoff.
- [ ] Access-triggered refresh has single-flight, deadlines, and proper error handling.
- [ ] Behavior when there are no reads is explicitly defined for refresh and expiry.
- [ ] Rules exist for serving stale during refresh along with an absolute staleness limit.
- [ ] Every refresh/load/put path enforces version or generation guards where needed.
- [ ] Anti-stale publish protection holds even when the cache is empty or evicted.
- [ ] Redis L2 and Caffeine L1 do not re-grant lifetimes that make data overly stale.
- [ ] Spring Cache annotations are verified against the actual `CacheManager` and proxy behavior.
- [ ] Memory/eviction accounted for; rarely read keys are not warmed indiscriminately.
- [ ] Monitoring covers heartbeats, queues, refresh lag, revision mismatches, and stale age.
- [ ] Tested source failures, stopped schedulers, lost events, concurrent writes, and cold starts.
- [ ] Load-shedding/bypass/fail-closed modes exist for high-correctness data.

## Conclusion

**Scheduled refresh** proactively loads fresh copies ahead of readers; it suits valuable hot-key sets within source budgets. **Access-triggered refresh** expends effort only when read demand exists, fitting the long tail, though unread keys are not updated and the first read after the threshold may observe the old copy.

Both mechanisms decide only **when to attempt loading**—neither guarantees post-commit consistency on its own. A solid DATA_CACHING design pairs refresh with TTL/eviction, event-driven invalidation, revision/generation anti-regression guards, load/concurrency bounds, stale/fallback rules, and end-to-end freshness measurement. That way the cache maintains low latency and reduces source load while keeping correctness, capacity, and resilience under control.
