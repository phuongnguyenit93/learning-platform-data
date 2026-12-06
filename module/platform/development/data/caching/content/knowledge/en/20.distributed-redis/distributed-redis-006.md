# Role of RDB and AOF When Redis Is Used Only as a Cache

## Learning Objectives

In the **Distributed Redis** chapter of the **DATA_CACHING** module, this lesson explains how to choose a **persistence** policy for Redis when Redis serves as a **cache rebuildable from a database, search engine, or origin API** rather than an authoritative data source. The goal is not "saving cache data at all costs," but reducing latency, lowering origin load, and recovering in a controlled way without sacrificing correctness, freshness, or RAM/CPU/disk budgets.

After this lesson, you will be able to:

- Clearly distinguish **rebuildable cache data**, **source-of-truth systems**, and state that must never be lost.
- Explain **RDB snapshots**, **AOF append-only logs**, and **no persistence**: what they save, when they write to disk, and consequences on Redis restart/crash.
- Choose an option based on **RTO, post-incident cache coldness, origin load tolerance, reload time, freshness, and operational cost**.
- Understand why **AOF/RDB never guarantee restored cache data matches the latest origin version**, even when files are intact.
- Identify costs of **fork, copy-on-write (CoW), disk I/O, fsync, AOF rewrite, and startup replay**, plus their impact on Redis latency/p95/p99.
- Distinguish **persistence, replication, high availability, failover, backups, and invalidation** across Redis standalone/Sentinel/Cluster.
- Illustratively configure `save`, `appendonly`, `appendfsync`, `maxmemory`, inspect `INFO persistence`, and design controlled trials.
- Combine **Caffeine L1, Redis L2, Spring Cache**, single-flight, rate/concurrency limiters, TTL jitter, and prewarming to mitigate **cold-start cache stampedes**.
- Build crash/restart/recovery test matrices tracking cache hits, origin QPS, memory, disk/CPU, loading time, and stale violations.

## 1. Identify What Redis Holds Before Discussing Persistence

A common cache architecture:

```text
Client / API
     |
     v
Caffeine L1 per JVM
     | MISS
     v
Shared Redis L2
     | MISS
     v
Origin Database / Search / API (source of truth)
```

```mermaid
flowchart TD
    A[Client request] --> B{Caffeine L1 HIT?}
    B -->|Yes| C[Serve valid value]
    B -->|No| D{Redis L2 HIT?}
    D -->|Yes| E[Populate L1 per version/TTL]
    E --> C
    D -->|No| F[Single-flight and origin quota]
    F --> G[Authoritative database or API]
    G --> H[Write cache per freshness policy]
    H --> C
    I[RDB / AOF if enabled] -.-> D
    J[Redis restart] -.-> I
```

In this diagram, **Redis is not the sole holder of data**. If Redis loses all keys:

- Applications can still fetch data from the origin, provided the origin is healthy and has capacity.
- Some requests will be slower due to losing cache hits.
- The origin may experience a **read spike** much larger than normal levels.
- Refreshes, negative cache markers, generations, and dependency metadata may need rebuilding per contract.

Therefore, **rebuildable data** does not mean **losing the cache has no impact**.

### 1.1. Three Mandatory Classification Questions

1. **If Redis is empty, can values be reconstructed from an authoritative source?** If not, that data is not merely a cache.
2. **If all of Redis is lost in an incident, can the origin survive the miss volume while the cache warms back up?**
3. **If Redis restores a value older than current origin state, can the application detect and reject the invalid value?**

The first question concerns **source data durability**; the second concerns **availability/performance**; the third concerns **consistency/freshness**. RDB/AOF partially assist with the second question, yet do not solve the third.

### 1.2. Things Commonly Mistaken for Pure Cache

| Data in Redis | Can Persistence Be Disabled Like Normal Cache? | Condition |
| --- | --- | --- |
| Product detail DTO fetched from database | Possibly | Database is authoritative; cache misses handled safely |
| Re-queryable search results | Possibly | Origin quotas, index/query invalidation |
| Negative cache `NOT_FOUND` | Possibly | Origin confirms state; dedicated TTL, invalidated on CREATE |
| Distributed locks or leases | Cannot decide purely with cache thinking | Needs lease/fencing semantics; restarts can alter lock authority |
| Idempotency records preventing double charges | **Must not** be treated as cache if loss causes duplicate processing | Needs storage/transactions matching business commitments |
| Queues holding unique unprocessed jobs | **No** if losing a job loses business work | Needs durable queues and proper retry/ack |
| Rate limit counters enforcing hard quotas | Analyze carefully | Losing counters can unexpectedly reopen quotas |
| Sessions holding unique state | Cannot automatically assume rebuildable | Needs login/session policies and acceptable loss bounds |
| Critical version watermarks/generations | Cannot drop and default back to initial values | Needs recovery source and fail-safe handling |

**Never change persistence on a Redis instance holding mixed data types** without classifying every type. You may need **separate Redis deployments/instances** for ephemeral caches vs. state requiring durability.

## 2. What Job Does Redis Persistence Perform?

**Persistence** is the mechanism for writing representations of Redis data to storage so it can be reloaded when the Redis process/server starts.

Three foundational choices:

- **No persistence:** Redis serves from RAM; if all state-holding processes stop with no live replicas, the cache must rebuild.
- **RDB (Redis Database snapshot):** saves a point-in-time snapshot of the dataset.
- **AOF (Append Only File):** logs data-modifying operations to recover by replaying them or loading a base file plus subsequent increments, depending on version/config.

You can enable RDB, AOF, both, or neither depending on Redis/configuration. **Do not assume Redis enables or disables any mechanism by default**; config files and managed Redis services vary.

### 2.1. Distinct Concepts

| Concept | What It Protects | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| Persistence | Having data to **reload** after process loss | Cached data is correct and fresh relative to origin |
| Replication | Having Redis copies on other nodes | Copies received all writes; zero data loss |
| High availability/failover | Having a replacement node when current node fails | Zero disruption or zero stale cache |
| Backup | Ability to restore to a designated stored point | Any data newer than the backup |
| Cache invalidation | Removing stale/invalid data | Zero delayed, lost events, or refill races |
| Source-of-truth durability | Business data survives within committed guarantees | Automatic cache speed optimization |

**RDB/AOF are decisions about recovering Redis state**, not mechanisms for syncing Redis with the origin database.

## 3. RDB: Point-in-Time Dataset Snapshots

RDB saves a **snapshot** of Redis data and necessary metadata to a file. The common mechanism spawns a child process via `fork` to write the snapshot in the background while the main process continues serving commands.

```mermaid
sequenceDiagram
    participant C as Redis client
    participant P as Redis primary
    participant S as Background save
    participant D as Storage
    C->>P: SET cache:product:123 v41
    P->>P: Data resides in RAM
    P->>S: BGSAVE / snapshot trigger
    Note over S: Captures state at snapshot point
    S->>D: Write RDB
    C->>P: SET cache:product:123 v42
    Note over P: Primary may already serve v42
    Note over D: Newly written snapshot can still reflect v41
    P-->>C: ACK
```

After restarting, Redis can load data from the saved snapshot, yet changes **after the snapshot point** are not preserved automatically without another persistence mechanism.

### 3.1. What RDB Saves and Does Not Save

RDB represents Redis data at snapshot time, including keys/values and necessary expiry metadata. It is **not** a snapshot of the business database.

If the cache contains:

```text
catalog:prod:product:SKU-123 -> sourceVersion=41
Remaining TTL at snapshot time: ~180 seconds
```

RDB can restore that entry if unexpired on load. **Do not treat restored data as latest origin truth**: the database may have committed v42 while Redis was down.

### 3.2. Strengths of RDB for Caching

- Can **warm-start a large portion of keys** instead of leaving Redis empty after restart.
- Snapshots often suit full-state recovery and certain backup patterns.
- Avoids logging every cache mutation under typical AOF mechanics.
- For rebuildable data, **losing writes after the last snapshot** may be acceptable if misses are throttled.

### 3.3. Trade-Offs When Using RDB

- On crash before the next snapshot, the file lacks the latest updates.
- Snapshotting consumes **CPU, disk bandwidth, and memory headroom**; `fork` can pause the process briefly, especially with large datasets.
- **Copy-on-write** can increase memory usage during snapshotting under heavy write workloads.
- Slow/full disks or snapshot failures can disrupt operations depending on `stop-writes-on-bgsave-error` and config.
- Restored Redis keys **may not be fresh enough** relative to the origin.

### 3.4. Example Snapshot Configuration

```conf
# Example for discussion, do not apply directly to production.
save 900 1
save 300 10
save 60 10000

dbfilename dump.rdb
dir /var/lib/redis
```

The `save <seconds> <changes>` rule triggers snapshots based on time and write-count thresholds. These lines are **illustrative rules**, not a claim that every Redis version uses these exact defaults.

Balance snapshot frequency against **cache write rate, hot data value, and disk/fork overhead**. Too frequent is costly; too sparse leaves outdated cache state after crashes.

## 4. AOF: Logging Mutations and Replaying on Recovery

AOF records state-changing Redis operations into a storage log. At startup, Redis reconstructs the dataset from the AOF (or a combination of base files and incremental AOF segments, depending on version/config).

```text
SET product:123 v41
EXPIRE product:123 ...
SET product:123 v42
DEL product:999
...
```

This is a **logical illustration**; real AOF files are not necessarily plain text lines like this, and formats/layouts vary across Redis versions.

### 4.1. AOF Can Recover State Closer to Crash Time Than RDB

With appropriate fsync configuration and healthy storage, AOF can capture updates closer to crash time than periodic RDB snapshots.

However:

- **Writing to a file** and **durably fsyncing data to storage** are not the same operation.
- Durability depends on `appendfsync`, OS, disk/storage, rewrites, loading, and actual failure modes.
- AOF logs **Redis cache** changes, with no automatic transactional tie to origin database commits.
- Replaying AOF can restore **stale cache values** if invalidations were missed.
- If AOF becomes corrupted, recovery may require manual intervention and partial cache loss.

### 4.2. Three `appendfsync` Modes

| Mode | General Meaning | Trade-Off |
| --- | --- | --- |
| `always` | Requests frequent fsync aligned with AOF writes | Higher I/O and write latency; still no absolute zero-loss guarantee across all failures |
| `everysec` | Typically fsyncs roughly once per second | Balances performance/durability; can lose recent pre-crash writes and carries no strict 1-second SLA |
| `no` | Leaves flush timing to the OS | Least proactive fsyncing; larger potential data loss window on crash |

**Never write "`everysec` guarantees losing at most exactly one second."** Fsync scheduling can lag under load, storage anomalies, failovers/corruption, or other conditions. Verify Redis docs and your exact deployment before making RPO claims.

### 4.3. Why Cache-Only Often Doesn't Need Strict Fsync

If every Redis value can be rebuilt from the database, the main goal may be **reducing post-restart origin bursts**, not safeguarding **every final cache write**. Restoring a few hundred extra keys matters far less than forcing every Redis write to stall on durable I/O.

With 100,000 `SET`/sec and high churn, strict AOF policies can cause:

- Heavy disk bandwidth consumption.
- Fsync latency spikes impacting write p95/p99 and overall pipelines.
- File growth and rewrite pressure.
- Extra RAM/CPU demand during rewrites or loading.

AOF can still help when **warm restarts have high value**, provided I/O budgets and operational costs are weighed rather than turning it on out of habit.

## 5. AOF Rewrite and Multi-File Layouts

If AOF only appended every `SET`/`DEL` indefinitely, files would grow without bound even if the live dataset holds only a few hundred thousand keys. Redis uses **AOF rewrite** to produce a more compact representation of the current state needed for recovery.

For example, a key updated thousands of times:

```text
SET K v1
SET K v2
SET K v3
...
SET K v10000
```

On replay, the valid final state is `K=v10000`; rewriting represents this efficiently without retaining the entire obsolete command history.

### 5.1. Rewrite Is Not "Unconditionally Deleting Logs"

- Rewrite must produce a new AOF structure capable of restoring the current dataset.
- During rewrite, Redis keeps serving new writes and must merge incremental writes.
- The process can consume `fork`/CoW and substantial disk I/O.
- Disk capacity must fit both **existing files and newly generated files/segments** during transitions.
- Never arbitrarily delete active AOF files or manifests just because multiple files appear.

Modern Redis releases can use **multi-part AOF** comprising base, incremental, and manifest files. Operational procedures must match your version; never assume AOF is always **one single `appendonly.aof` file**.

### 5.2. RDB Preamble in AOF

Some versions/configs use an RDB-style representation for the AOF base to speed up loading and shrink size. Hence assuming "AOF always replays every historical SET from scratch" is oversimplified.

When choosing AOF, measure **active dataset volume, write rates, rewrite duration, and startup load times** on your real config rather than relying solely on theory.

### 5.3. High-Churn Caches

A query-result cache with a 30-second TTL and millions of updates per minute generates massive AOF write volume, while most entries expire before Redis restarts anyway.

Ask operationally: **how many keys stay useful after restart, and at what disk cost?** If most entries live only seconds and rebuild cheaply, AOF may offer little benefit for its overhead.

## 6. Comparing the Three Options for Cache-Only Redis

| Criterion | No Persistence | RDB | AOF |
| --- | --- | --- | --- |
| Data after full restart with no live replicas | Empty cache | Restores valid snapshot state | Restores per valid AOF and fsync config |
| Cold-miss reduction after restart | Low; needs origin warm-up | Potentially good | Potentially good |
| Preserving very recent writes | No | Depends on snapshot timing | Depends on fsync/rewrite/storage |
| Background disk I/O | Minimal (no cache-state persistence) | Periodic per snapshots | Continuous logging/rewriting/fsyncing |
| Fork/CoW | None from auto RDB/AOF persistence | Potentially significant | Potentially significant during rewrite |
| Restart load duration | Usually no disk dataset load | Depends on RDB/dataset | Depends on AOF format/dataset |
| Redis write p95/p99 | Free of AOF fsync overhead | Can feel snapshot effects | Can feel write/fsync/rewrite effects |
| Risk of restoring stale cache | Empty cache cannot resurrect old entries | Yes | Yes |
| Persistence ops complexity | Lower | Monitor snapshots/storage | Monitor AOF/fsync/rewrites/repairs |
| Guarantees consistency with database? | No | No | No |
| Turns Redis into business source of truth? | No | No | No |

**No persistence** does not mean Redis is "always faster" in every scenario. It avoids persistence I/O, yet on restart the **origin data source** and APIs can slow down or overload due to cold caches. Conversely, enabling AOF/RDB does not speed up hits because disk writes can affect latency.

### 6.1. It Is Not Strictly Binary RDB vs. AOF

A service may:

- Disable both when all data is rebuildable and cold starts are controlled.
- Enable **RDB** when fast-enough warm starts matter and losing updates between snapshots is tolerable.
- Enable **AOF** when near-crash cache state value outweighs I/O costs.
- Enable both RDB and AOF if backup/recovery policies warrant it, after understanding **Redis's persistence load precedence** and I/O impacts.
- Use separate deployments/namespaces for ephemeral caches vs. durable state.

Never pick an option merely from "Redis is just a cache" if the **origin cannot survive losing the cache**.

## 7. When Disabling Persistence Is Reasonable

Consider a cache where:

- Authoritative data lives in a backed-up, HA database with read capacity.
- Redis holds only short-TTL DTOs, query results, and negative markers.
- Per-pod Caffeine L1 absorbs part of read traffic during Redis restarts.
- Applications enforce single-flight, origin rate/concurrency limits, and bounded queues.
- Cache warm-up/preload runs within budgets without causing request storms.
- SLOs tolerate briefly lowered hit rates after incidents.

Here **disabling persistence** cuts disk writes, rewrite/fork overhead, and simplifies recovery. Still prepare for:

```text
Redis empty -> many L1 misses hit L2 -> many L2 misses
              -> origin load rises -> miss latency climbs
```

### 7.1. Risk of Looking Only at "Rebuildable Data"

If an origin supports only 2,000 reads/s while Redis normally absorbs 20,000 reads/s, when Redis comes up empty you cannot "just reload everything" within SLO without backpressure and warm-up controls.

**Rebuildability** is a property of data. **Rebuilding on time, at safe speed, and within cost** is a property of architecture. Both must be evaluated separately.

### 7.2. Redis Replication Alone Does Not Prevent All Cache Loss

If only one primary fails and a replica retains data, failover can preserve many cache entries even with persistence off. However, on **full deployment restarts**, simultaneous replica loss, or multi-node zone outages, caches can go completely cold.

Never design "persistence off because replicas keep the cache" as an absolute guarantee. Test **single-node restarts**, **full-cluster restarts**, and **failovers under replication lag**.

## 8. RDB as a Warm-Start Mechanism

Suppose Redis L2 holds a large hot set and the origin database lacks headroom to reload everything at once. Periodic RDB snapshots can restart Redis with **many still-valid keys**, dampening sudden miss spikes.

Questions to ask:

- In the snapshot, how many keys will **already be past TTL** when Redis restarts?
- How many belong to **old cache generations** or were invalidated?
- How many are **truly hot** after restart vs. rarely accessed keys?
- How long does writing the snapshot take? Does it impact Redis p95/p99?
- How long does restoring RDB take on the same disk/container type?
- Is there enough disk and memory headroom for fork/snapshot under peak writes?

### 8.1. Hot Data Differs from Lots of Data

An RDB with 5 million keys is not necessarily better than 100,000 hot keys. If 4.9 million keys were one-off queries never reused, Redis consumes lots of RAM restoring them with minimal hit-rate gain.

**Measure traffic absorbed after restart**, not just `DBSIZE` or snapshot bytes.

### 8.2. Old Snapshots Do Not Automatically Mean Wrong Values

An old snapshot might contain entry v41 while that cache key has a 30-second TTL. Restarting hours later means expired entries won't be served as valid.

Conversely, with long TTLs when the origin committed v42 and invalidations were missed, v41 can still be restored and served **for its remaining TTL**. Enforce **both expiry and source-version/freshness contracts**.

## 9. Is AOF Really Needed to Keep Every Cache Update?

The question is not "is AOF more durable than RDB?" but "**how much operational value does keeping each extra cache update add?**"

Suppose:

```text
Product v41 is already in RDB.
A refresh writes Product v42 to Redis.
Redis crashes before the next RDB snapshot.
```

- With **RDB-only**, v41 may reload from the snapshot if still valid.
- With **appropriate AOF**, v42 may reload if safely persisted.
- With **no persistence**, Redis starts empty and reloads from origin.
- In all cases, if the origin already moved to v43, both v41 and v42 are stale candidates.

AOF recovers **more Redis mutations**, without making Redis an authority over the origin.

### 9.1. Costs of an AOF Write Exceed Byte Count

- Appending to storage.
- Fsyncing per `appendfsync`.
- Triggering rewrites as files grow.
- Copy-on-write memory during rewrites.
- Startup load time for large files/segments.
- Disk quotas, corruption handling, alerting, and file repair operations.
- Impact on request latency when disks slow down.

If origin reads are cheap and caches warm rapidly, AOF is often **not worth it**. If origins are tightly rate-limited, Redis carries massive volume, and restarts are rare yet expensive, AOF may merit consideration after load testing.

## 10. Estimating Cold Cache Impact on the Origin

A simple quantitative estimate:

- Redis L2 receives `Q` logical lookups/s after L1 misses.
- Normally Redis has hit rate `hWarm`.
- Freshly restarted empty Redis has hit rate `hCold` during the initial window.
- Recovery window of interest lasts `T` seconds.

Assuming **each L2 miss translates to one origin-path lookup**, estimated additional origin-path lookups:

```text
Additional origin-path lookups
  ≈ Q × (hWarm - hCold) × T
```

Illustrative example:

```text
Q = 10,000 L2 lookups/s
hWarm = 90% = 0.90
hCold = 10% = 0.10
T = 120 seconds

Additional origin-path lookups
  ≈ 10,000 × (0.90 - 0.10) × 120
  = 960,000 origin-path lookups
```

**960,000 is not necessarily actual database RPCs**, because:

- Single-flight coalesces concurrent misses for the same key into one loader.
- Rate/concurrency limiters reject or queue part of traffic.
- Origin retries can inflate RPC counts.
- Caffeine L1, traffic mix, and L2 hit rate change dynamically over 120 seconds.
- Background prewarming adds origin calls outside user requests.

Use this number as an **upper-level demand estimate**, then measure actual **origin RPC attempts** under load tests.

### 10.1. Comparing Persistence Benefit

If an RDB snapshot restores part of the hot set and lifts early hit rate from 10% to 75%:

```text
Origin-path demand saved vs. empty Redis
 ≈ Q × (0.75 - 0.10) × T
 = 10,000 × 0.65 × 120
 = 780,000 lookups in the assumed window
```

The economic value of **780,000 avoided origin lookups** must be weighed against **disk/CPU/memory overhead**, snapshot load duration, and true utility of restored keys.

**Never judge persistence solely by RDB/AOF file size.** A 2 GiB snapshot may restore 2 GiB of mostly unused keys; a smaller snapshot might cover the critical hot set.

## 11. Persistence Does Not Guarantee Restored Data Is Still Correct

A critical race:

```mermaid
sequenceDiagram
    participant DB as Source database
    participant R as Redis cache
    participant P as Persistence
    participant E as Invalidation consumer
    DB->>R: Cache product v41
    R->>P: Snapshot/AOF records v41
    DB->>DB: Commit product v42
    Note over R,E: Redis offline, consumer misses event v42
    R->>P: Restart and load cache v41
    Note over R: v41 has not expired TTL
    DB-->>R: Current origin is v42
    Note over R: Without revalidation, readers can receive v41
```

**RDB/AOF protect Redis state against restart loss to their respective limits; they do not protect caches from staleness when the origin changes.** Losing the cache completely can produce **safer misses** (re-reading origin), whereas restoring old values can cause **wrong hits** without a freshness protocol.

### 11.1. What Protects Correctness?

Depending on business contracts:

- **TTLs/hard freshness deadlines** anchored to origin verification, never arbitrarily reset on load/copy.
- **Source versions** carried inside trusted snapshot payloads.
- **Invalidation events** with replay or reconciliation after Redis downtime.
- **Generations/high-watermarks/tombstones** preventing resurrection of obsolete-generation values.
- **Authoritative read paths** for critical permissions, payments, or inventory decisions.
- **Controlled rebuild/flush** when restored cache state cannot be verified.

### 11.2. TTLs Expiring While Redis Was Offline

Redis persists expiration metadata needed to enforce expiry semantics; do not imagine Redis restarts give "every key a fresh full TTL." Keys past their wall-clock deadline will not be served as valid hits after loading.

However:

- Unexpired TTL **never proves source version freshness**.
- Time boundaries and clock skew matter across downtime or host migrations.
- Restoring old backup files can yield mostly expired keys, defeating warm-start goals.
- Negative cache markers and search results can also be stale relative to origin despite valid TTLs.

### 11.3. Persistence and Access Control Data

If a cache stores entitlement/permission snapshots, restoring stale permissions can be more dangerous than a cache miss. Never enable persistence and treat every restored entry as trustworthy for authorization decisions. Critical decisions need an authoritative source or strong epoch/versioning.

## 12. Replication and Sentinel/Cluster Do Not Fully Replace Persistence

Distributed deployments may look like:

```text
            +------------------+
Writes ---> | Redis primary    |
            +------------------+
                    |
          async replication
                    |
            +------------------+
Reads? <--- | Redis replica    |
            +------------------+
```

Replication copies Redis state across nodes for availability or read scaling. **Replication lag and failover** mean recent cache writes may not yet exist on replicas.

### 12.1. Crucial Distinctions

- **Replication:** keeps live copies on other nodes, without guaranteeing every write reached replicas before primary ACK.
- **Persistence:** stores data to disk so a node can reload after restart.
- **Sentinel/Cluster failover:** elects/routes to a replacement node; never verifies sourceVersion itself.
- **Application cache logic:** handles MISSes, fallbacks, and version/freshness checks.

Even with Redis replicas, expect misses/origin reloads after failover. Applications must never assume every key written to primary exists immediately on replicas.

### 12.2. Disabling Persistence in Replicated Topologies

If Redis acts purely as a rebuildable cache, disabling persistence may be considered **after analyzing topology and restart mechanics**. Be especially careful if a primary restarts **empty** while replicas still hold data: certain orchestration/replication setups can cause empty state to wipe out surviving copies.

Test actual shutdowns/restarts/failovers rather than toggling two config lines and assuming replication handles everything.

### 12.3. Redis Cluster

Redis Cluster shards keys by slot across primary/replica shards:

- Persistence is managed **per node and deployment**, not one cluster-wide file.
- A shard's RDB/AOF is not a transactionally consistent snapshot **across the whole cluster**.
- Some keys may restore on shard A while shard B is cold or unavailable; apps must tolerate partial cache availability.
- Hash tags co-locate related keys in one slot for multi-key atomicity, not Redis ↔ database transactions.
- Rebalancing/failover affect cache hits/latency; watch per-shard load too.

### 12.4. Managed Redis

Managed Redis services may enforce:

- Proprietary snapshot/backup mechanisms or constrained durability policies.
- Restrictions on `CONFIG SET` or editing `redis.conf`.
- Persistent disks and failover differing from self-hosted Redis.
- Automated resharding/restarts/upgrades with provider-defined SLAs/RPO/RTO.

Never instruct operators to "disable AOF via command" if the environment forbids it. Inspect provider capabilities/configs and measure real behavior.

## 13. Background Memory Overhead for RDB/AOF: Fork and CoW

A Redis process with a large dataset may `fork` a child process to snapshot or rewrite AOF. Copy-on-write (CoW) lets parent and child share memory pages initially, yet whenever the parent modifies a page post-fork, the OS must copy that page so the child keeps seeing the snapshot state.

```text
T0  Redis uses 8 GiB RAM for dataset
T1  Forks child for snapshot/rewrite
T2  Primary continues handling heavy SET/DEL
T3  Modified pages trigger CoW
T4  Memory usage can climb sharply before child finishes
```

**Forking does not automatically double RAM.** Actual CoW depends on modified page count, child lifetime, access patterns, allocator, and OS. Yet with large datasets and heavy write churn, **headroom must be provisioned** to avoid OOM/swapping/p99 spikes.

### 13.1. Three Distinct Costs

| Cost | Symptom |
| --- | --- |
| Fork pause | Event loop briefly stalls while spawning child |
| Copy-on-write memory | RSS/CoW climbs during snapshot/rewrite |
| Disk I/O | High latency writing RDB/AOF, contending with other I/O |

AOF `everysec` also triggers periodic sync I/O; AOF rewrites add substantial read/write volume. These costs arise in high-churn caches even when all keys/values are rebuildable.

### 13.2. RAM Budget Is Not Just `maxmemory`

`maxmemory` caps memory tracked by Redis for eviction; containers/VMs still need headroom for:

- Snapshot/rewrite fork/CoW.
- Replication buffers, client output buffers, allocator fragmentation.
- Redis process/OS/native overhead.
- Persistence structures and temporary buffers.
- Workload bursts or data migrations.

Never set `maxmemory` equal to the **entire container memory limit** and assume BGSAVE/rewrites are safe.

### 13.3. Investigating OOM During BGSAVE/AOF Rewrite

Check:

- Redis `used_memory`, `used_memory_rss`, and CoW metrics if supported by your version.
- `latest_fork_usec`, BGSAVE/rewrite duration, and disk throughput.
- Write QPS, large value mutations, key churn.
- Headroom between `maxmemory`, RSS, and container limits.
- Whether snapshots/rewrites run during peak traffic.
- Whether persistence frequency can drop or cache-only deployments can be isolated.

Never blindly "increase TTL to cut writes" if doing so breaks freshness. Reducing write churn must preserve correctness.

## 14. Disk I/O, Fsync, and Persistence Error Handling

With RDB/AOF enabled, Redis faces failure modes largely absent from pure in-memory caches:

- Disk full / quota exceeded.
- Wrong storage mount or permissions.
- Read-only filesystem or I/O errors.
- AOF write/fsync lag.
- Failed BGSAVE.
- Interrupted AOF rewrites.
- Startup failures on missing or corrupt files.
- Storage bandwidth contention with co-located workloads.

### 14.1. `stop-writes-on-bgsave-error`

Redis includes a setting to **reject writes** when policy-triggered snapshots fail. When enabled, a disk issue can cause cache write commands to error out.

For a cache-only Redis, that can surprise teams: **the origin DB is healthy**, yet cache `SET`s fail because snapshotting failed. Decide deliberately:

- Should Redis keep serving cache reads?
- When cache writes fail, can requests read from origin and skip caching?
- Does monitoring clearly alert on disk/persistence failures?
- If disabling write-stop, does the team accept lost snapshot durability without masking the underlying outage?

**Do not recommend turning off safety flags by default** across all Redis deployments; instances holding irreplaceable data behave completely differently.

### 14.2. Does AOF `appendfsync always` Make Caches "Safest"?

It maximizes flush attempts per write, yet:

- Does not keep cached data fresh relative to origin.
- Does not prevent invalidation vs. stale-refill races.
- Can severely degrade Redis write paths on slow disks.
- Does not create synchronous transactions with databases.
- Does not eliminate all disk/hardware/replication failures.

Business safety of a cache rests on **data contracts and the origin**, not fsync aggressiveness alone.

## 15. Example Config A: Cache-Only Redis Without Persistence

**Use only in environments/instances confirmed to hold strictly rebuildable keys with zero unique business state.** Example `redis.conf`:

```conf
# Disable automatic snapshots.
save ""

# Disable append-only persistence.
appendonly no

# Cache budget: illustrative only, never full container RAM.
maxmemory 2gb
maxmemory-policy allkeys-lfu
```

Meaning:

- `save ""` disables **automatic `save` snapshot triggers**, without guaranteeing temporary RDB files never appear during replication or admin commands.
- `appendonly no` disables AOF persistence.
- `maxmemory` and `allkeys-lfu` evict cache entries per policy once hitting budget.
- After **total process loss with no surviving replicas**, the cache starts empty; origin fallback and warm-up are required.

`allkeys-lfu` is a sensible eviction policy to evaluate under hot/cold skew; real effectiveness depends on workload and config. Never assume it performs ideally on every trace.

### 15.1. Important Constraints

- Disabling persistence does not guarantee Redis never touches disk for any admin/replication task.
- Manual `BGSAVE` commands retain their own semantics if operators run them.
- Managed Redis services may constrain permissions/configs.
- If the instance holds locks, queues, or idempotency state, this config is **invalid**.
- Before changing production, test recovery across both primaries and replicas.

## 16. Example Config B: Periodic RDB to Reduce Cold Starts

```conf
# Illustrative snapshots; tune thresholds after measurement.
save 300 1000
save 900 1

appendonly no

maxmemory 2gb
maxmemory-policy allkeys-lfu

# In real RDB deployments, monitor disk and save status.
dbfilename dump.rdb
dir /var/lib/redis
```

Effects:

- Triggers snapshots per configured thresholds.
- Provides data to load on Redis restart if the RDB is valid.
- Accepts that updates since the last snapshot may be lost.
- Must monitor `rdb_last_bgsave_status`, snapshot duration, fork/CoW, disk/IOPS, and cold-start hit rates.

### 16.1. Should You Snapshot Right Before Deployments?

It can help in controlled procedures, yet never guarantees the snapshot stays **fresh once deployment finishes**. If a rollout bumps key schemas from k2 to k3, a k2 snapshot adds little value for k3 pods.

Therefore:

- Define key schema/codec compatibility upfront.
- Account for remaining TTL and hotness at restart.
- Measure load time and Redis readiness; do not route client traffic prematurely.
- Never let prewarming push the database past budget right after deploy.

## 17. Example Config C: AOF to Retain More Cache State

```conf
# Illustrative AOF; thoroughly evaluate disk/fsync/rewrite overhead.
appendonly yes
appendfsync everysec

# Optionally combine with RDB per operational goals.
save ""

maxmemory 2gb
maxmemory-policy allkeys-lfu

# Rewrite thresholds are illustrative; verify per Redis version/config.
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

Potential benefits:

- Recovers more near-crash cache updates than sparse RDB snapshots.
- Reduces warm-up load on Redis restart when AOF loads cleanly.
- Helps retain complex cache state provided keys/values haven't expired.

Trade-offs:

- Continuous append write/fsync I/O.
- AOF growth and rewrites.
- Fork/CoW/disk space during rewrites.
- Startup load and corruption handling.
- Risk of restoring stale values if the DB changed while invalidations were missed.

**Never paste this config straight into a live cluster.** Nodes/shards require proper topology, disk, container headroom, backups, failover policies, and tests.

### 17.1. Verify Before Enabling AOF

- Redis version and exact AOF layout (single/multi-part).
- Available disk space and write bandwidth.
- Active `appendfsync` and what the managed environment permits changing.
- AOF rewrite duration under heavy workloads.
- Startup reload duration for current dataset size.
- Recovered cache hit rate and avoided origin requests.
- Corrupt-file recovery runbook and backup/rollback plan.

If the origin can repopulate data in seconds and empty Redis restarts stay within SLO, AOF usually costs more than it returns.

## 18. Inspect Config and Telemetry Before Deciding

To verify what policy a Redis node actually runs, prefer **read-only** inspection commands where permissions allow:

```redis
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET maxmemory
CONFIG GET maxmemory-policy

INFO persistence
INFO memory
INFO stats
```

**Note:** managed Redis may restrict `CONFIG GET`/`CONFIG SET`; if restricted, use provider tools and deployment manifests.

### 18.1. Key Fields in `INFO persistence`

| Example Redis Metric | Investigative Meaning |
| --- | --- |
| `rdb_bgsave_in_progress` | Is a background snapshot running? |
| `rdb_last_bgsave_status` | Did the last snapshot succeed? |
| `rdb_last_bgsave_time_sec` | Duration of last save |
| `rdb_changes_since_last_save` | Scale of mutations since last snapshot per metric |
| `aof_enabled` | Is AOF active? |
| `aof_rewrite_in_progress` | Is a rewrite running? |
| `aof_last_bgrewrite_status` | Status of last rewrite |
| `aof_current_size` | Tracked AOF size |
| `aof_base_size` | Reference size for rewrite triggers |
| `aof_delayed_fsync` | Delayed fsync indicator (if provided by version) |
| `loading` | Is Redis currently loading data at startup? |

Field names/availability vary by Redis version and provider; **never assume every field always exists**. Pull telemetry from actual nodes/shards before building alerts.

### 18.2. Essential Operational Metrics

- Redis `used_memory`, RSS, fragmentation, and container headroom.
- Persistence fork time/CoW memory, snapshot duration, and errors.
- AOF fsync delays, rewrite duration, disk free/IOPS/latency.
- Startup duration, time to Redis readiness, key count/usable hot set.
- Separate L1/L2 hit rates, **Redis L2 misses/timeouts** per app workload.
- Origin QPS, active connections, retries, timeouts, and circuit breakers.
- API p50/p95/p99 latency, error rate, and overload rejections.
- Expired/evicted keys, TTL distribution, stale served, and invalidation lag.
- Replication lag, failover counts, and per-shard health.

### 18.3. Redis INFO Does Not Replace Service Metrics

Redis `keyspace_hits` and `keyspace_misses` are server-wide, mixing multiple apps and metadata lookups. To measure catalog Redis L2 hits, instrument the **Redis adapter** per logical application lookup.

If a pod achieves 95% Caffeine L1 hits, Redis only sees the remaining 5% of lookups. Never divide Redis keyspace hits by total HTTP requests and call it the system-wide hit rate.

## 19. Caffeine L1 and Spring Cache During Redis Recovery

A two-tier architecture may look like:

```text
[API / Spring application]
           |
       Caffeine L1
           |
        Redis L2
           |
      Origin database
```

When Redis restarts empty, Caffeine on **non-restarted** pods can keep serving part of hot keys within TTL. Newly rolled-out pods start with cold L1s and can amplify load onto Redis and the origin.

### 19.1. Spring Cache Does Not Automatically Build L1+L2 via Annotations

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadFromSource(tenantId, sku);
}
```

`@Cacheable` delegates to a configured provider/`CacheManager`; it does not build a Caffeine L1 → Redis L2 chain unless you implement the coordinating adapter.

**When Redis is empty**, handling belongs in a protected cache-aside/loader path, e.g.:

1. Valid L1 hit → return.
2. L1 miss, valid Redis L2 hit → populate L1 with remaining freshness TTL.
3. Redis L2 miss → single-flight, rate/concurrency admission to origin.
4. Origin returns snapshot + sourceVersion → conditional publish to L2 and L1 per contract.
5. Redis unavailable → fallback/fail-safe by data class; never cache errors as NOT_FOUND.

### 19.2. Safe Recovery Pseudocode

```text
readProduct(key):
    value = caffeineL1.getIfPresent(key)
    if valid(value):
        return value

    value = redisL2.get(key)
    if valid(value):
        caffeineL1.putWithRemainingLifetime(key, value)
        return value

    return singleFlight(key, () -> {
        if (!originLimiter.tryAcquire()):
            return permittedStaleFallbackOrReject()

        candidate = source.readSnapshotWithVersion(key)
        validate(candidate)

        redisL2.conditionalPublish(candidate)
        caffeineL1.putWithRemainingLifetime(key, candidate)

        return candidate
    })
```

**This is contract pseudocode**, not literal Caffeine/Spring API names. It underscores two points:

- Persistence only determines **whether Redis holds values after restart**.
- Both restored and newly loaded data must pass **validation, TTL/version checks, and origin load policies**.

### 19.3. Never Extend Data Lifetime Because Cache Restored

Suppose Redis entry v41 restores from RDB/AOF and the app copies it to Caffeine L1 with `expireAfterWrite(5m)`. If the origin freshness deadline only had 30 seconds left, L1 must not grant another 5 minutes starting from copy time.

Carry `validUntil`/hard deadlines in payloads and apply **remaining TTL**, or enforce deadlines on reads where appropriate. Freshness rules remain **independent** of enabling/disabling RDB/AOF.

## 20. Cold Starts: Single-Flight, Limiters, and Prewarming

A cache losing all data on restart can trigger a **cache stampede** as soon as traffic resumes.

```mermaid
flowchart TD
    A[Redis restart: cold cache] --> B[Many L1 misses across pods]
    B --> C[Mass Redis L2 misses]
    C --> D{Per-key single-flight}
    D --> E[Deduplicate concurrent loads]
    E --> F[Rate + concurrency limiter]
    F --> G{Origin budget left?}
    G -->|Yes| H[Call origin with deadline]
    H --> I[Populate valid cache]
    G -->|No| J[Valid fallback or controlled rejection]
```

### 20.1. Why Both Per-Key Single-Flight and Aggregate Budgets Are Needed

Single-flight coalesces concurrent requests for the **same key** within its coordination scope. Yet if 50,000 distinct keys miss at once, tens of thousands of independent origin loads can still launch.

Add:

- **Rate limits** on origin load starts/second.
- **Concurrency limits** on in-flight origin loads.
- **Bounded queues** and timeouts to prevent unbounded waiting.
- **Jittered retry backoff**; retries also consume origin budget.
- **Circuit breakers** when the origin degrades.
- **Stale fallback** policies strictly within hard freshness SLAs.

### 20.2. Budgeted Prewarming

A warm-up job must never fire `MGET`/DB queries for every historical key at once. Instead:

1. Select hot keys from access-pattern telemetry (not sweeping entire legacy namespaces).
2. Assign prewarming a dedicated budget below or isolated from interactive requests.
3. Avoid having multiple pods warm the same hot keys simultaneously.
4. Respect TTL/sourceVersion/invalidation.
5. Throttle or pause when origin CPU/QPS/p99 approaches thresholds.
6. Track warm-up progress by **recovered traffic hits**, not merely loaded key counts.

If the origin is rate-limited at 500 reads/s, prewarming 50,000 keys in 1 second is impossible no matter how rebuildable the data is.

### 20.3. Do Not Let Warm-Up Corrupt Cache Correctness

Restored snapshots may hold stale values while a warm-up job reads from a lagging replica. With unconditional `SET`, an older loader can overwrite v42 with v41.

For data forbidding regression, enforce **sourceVersion, generation/fencing, and conditional publishing**. Cold-start protection must preserve both performance and correctness.

## 21. Evaluating RTO and RPO in Cache Terms

**RTO** (*Recovery Time Objective*) and **RPO** (*Recovery Point Objective*) remain useful terms when applied appropriately:

- For an origin database, RPO bounds tolerable business data loss.
- For **cache-only Redis**, losing all cache entries is tolerable data-wise, yet losing **performance recovery time** is not.

Define explicit cache SLOs:

```text
Redis ready time after restart      <= operational threshold
L2 hit rate returns to 80%          <= 5 minutes (example)
Origin QPS during warm-up           <= origin budget
API p99 during warm-up              <= allowed degradation cap
Stale data violations               = 0 per domain (if required)
Cache load/decode errors            <= threshold
```

Numbers are **illustrative SLO templates**, not universal defaults.

### 21.1. A Recent Snapshot Does Not Always Improve RTO

If an RDB exists yet Redis takes minutes parsing and loading a massive dataset, Redis returning to service may be slower than starting empty and warming up gradually under control.

Measure **time to ready** and **time to useful hit rate**, rather than equating "having persistence files" with "fast recovery."

### 21.2. Tighter Cache RPO Is Not Automatically Better

Persisting every final cache update can burn more fsync I/O than it saves. When the origin is authoritative, the practical question is: "**which extra recovered cache entries actually save meaningful post-incident load?**"

Losing a few recent cold keys near a crash rarely matters. Losing hot keys causes stampedes. Tailor policies to **serving utility**, not raw persisted Redis command counts.

## 22. Controlled Crash/Restart and Failover Tests

Never read `redis.conf` and assume a strategy works. Test in staging under production-like workloads.

### 22.1. Test A — No Persistence, Full Deployment Restart

```text
1. Confirm all tested keys are rebuildable cache data.
2. Configure Redis with save "" and appendonly no.
3. Warm hot set within budget; record baseline hit rate and origin QPS.
4. Simulate loss of all Redis nodes/cluster in test env.
5. Restart cold according to topology.
6. Measure Redis ready, L2 hit rate, origin RPC/s, API p95/p99.
7. Verify single-flight, limiters, fallbacks, and freshness.
```

**PASS:** zero business data loss, origin budget unbroken, overload behavior honors contracts, cache re-warms within bounds, and no unauthorized stale reads occur.

### 22.2. Test B — Stale RDB Snapshot

```text
1. Populate cache from sourceVersion v41.
2. Trigger RDB snapshot in test env.
3. Database commits v42; emit invalidation event into pipeline.
4. Take Redis offline and restart from the old RDB per scenario.
5. Measure remaining-TTL vs. expired keys and recovered hit rate.
6. Verify readers never serve v41 against contract.
7. Measure RDB load duration and remaining origin burst.
```

**PASS:** RDB restores useful keys where valid, while expired/stale entries are never treated as valid solely because they existed in the snapshot.

### 22.3. Test C — AOF `everysec` and Storage Failures

```text
1. Enable AOF in staging with realistic disks/quotas.
2. Run production-like SET/DEL/expiry workload.
3. Measure Redis write p95/p99, disk IOPS, fsync delays, and AOF growth.
4. Simulate crashes/restarts at various points.
5. Verify recovered key count and load duration.
6. Trigger AOF rewrite under heavy writes; watch fork/CoW/RSS.
7. Test disk-full/storage errors in a test env with rollback procedures.
```

**PASS:** writes, replays, rewrites, and failure handling stay within budget; code treats cache misses/errors safely without corrupting business data.

### 22.4. Test D — Failover with Lagging Replica

```text
1. Run primary and replica Redis in test topology.
2. Drive cache SETs fast enough to induce observable lag.
3. Simulate primary failure so replica promotes.
4. Inspect which keys were lost or restored differently.
5. Verify application enforces sourceVersion/TTL properly.
6. Measure API errors, L2 miss burst, origin QPS, and recovery time.
```

**PASS:** failover is never assumed to preserve every ACKed write, and origin fallbacks stay bounded.

## 23. Incident and Correctness Test Matrix

| Incident / Test | What Must Be Verified |
| --- | --- |
| Redis restart with no persistence | Cache may start empty; app falls back safely |
| Redis restart from RDB snapshot | Keys/TTLs load accurately without resetting hard freshness |
| RDB misses last writes | Misses or older values handled per version/SLA |
| AOF replay after crash | Never assume replay preserves every final write |
| AOF rewrite under write-heavy load | Disk/CoW and p99 stay within thresholds |
| Disk full with persistence enabled | Redis errors/stop-writes alerted and handled |
| RDB BGSAVE failure | Cache-only failure policy behaves cleanly; business data unmasked |
| Both primary and replicas restart | Origin absorbs cold cache under rate limits |
| Failover under replica lag | Redis L2 miss/stale contracts honored |
| DB commits during Redis downtime | Stale values not served past SLA after recovery |
| TTL expires while Redis offline | Expired values never counted as valid hits |
| Negative `NOT_FOUND` marker restored | CREATE/RESTORE invalidations operate properly |
| Cached price copied L2→L1 | L1 does not extend remaining hard freshness |
| Prewarm 50,000 keys | Origin quota honored; interactive traffic unblocked |
| 500 concurrent requests miss hot key | Single-flight deduplicates loads within supported scope |
| Many keys miss simultaneously | Global rate/concurrency limiter holds origin budget |
| Caffeine pods hold data while Redis empty | L1 hits and Redis L2 misses measured separately |
| One Redis Cluster shard cold | Local fallback handles affected keys/slots cleanly |
| Serializer/key schema changes on deploy | Recovery does not misread legacy payloads |
| Cache holds PII and RDB/AOF writes disk | Access/retention/security policies enforced |
| No persistence while instance holds idempotency state | Design flaw caught and blocked from deployment |
| Insufficient samples post-restart | Never report 100% hit rate when denominator is zero |

## 24. Security, Backups, and Retention When Cache Writes to Disk

Caches can hold product prices, user sessions, profiles, permissions, or personal info. With persistence enabled:

- RDB/AOF creates on-disk byte copies of cached data.
- Backup files can outlive **Redis entry TTLs** when retention policies differ.
- Values `DEL`eted from Redis can persist inside older snapshots or pre-rewrite AOF segments.
- Backup/recovery can resurrect sensitive or stale data if left unchecked.

Therefore:

1. Classify data sensitivity and on-disk storage requirements.
2. Enforce storage/backup encryption, access control, in-transit encryption, and key management.
3. Define retention and purge/rotation schedules for business/regulatory compliance.
4. Avoid putting raw tokens/secrets/PII in Redis keys.
5. Audit file permissions for RDB/AOF and managed-service snapshots.
6. During recovery, verify origin freshness, tenant/permission scope, and deletion policies.

**Disabling RDB/AOF reduces long-lived disk copies**, yet does not eliminate all exposure: replication, swap/core dumps, logs, OS/managed-service snapshots, or external backups can still retain data. Assess your exact threat model and platform.

## 25. Decision Matrix for Cache-Only Redis

| System Condition | Option to Test First | Rationale |
| --- | --- | --- |
| Very short-lived cache, origin handles cold starts | **No persistence** | Eliminates disk I/O and operational complexity |
| Large hot set, restarts overload origin | **RDB** or bounded prewarming | Retains many useful keys across restarts |
| Sparse snapshots miss hot set; ample I/O budget | **AOF everysec** for comparison | Recovers more near-crash cache writes |
| Extreme write churn, seconds-long TTLs | **No persistence / cautious RDB** | AOF writes vast amounts of soon-to-expire entries |
| Hard-quota origin, cold misses intolerable | **Validate RDB/AOF + limiters + HA** | Persistence alone is insufficient |
| Sensitive values unwanted long-term on disk | **Isolate deployment, evaluate no persistence** | Shrinks stored footprint alongside other security controls |
| Non-rebuildable queues/idempotency/sessions | **Separate durable store**, do not treat as cache-only | Architectural bug if state loss harms business |
| Multi-AZ Redis Cluster, frequent failovers | **Measure replication + per-shard persistence** | Topology/lag matter more than one config flag |
| Managed Redis restricts modes | **Follow verified provider policies** | Never assume unrestricted config edits |

### 25.1. Simple Decision Equation

Never treat persistence as an end in itself. Frame it as:

```text
Recovery benefit value
  ≈ (avoided post-restart origin workload)
   + (avoided user latency/SLO violations)
   + (shortened warm-up duration)

Persistence cost
  ≈ disk + CPU + CoW memory headroom
   + write latency/tail impacts
   + startup/rewrite/ops/security complexity
```

These terms lack identical units; translate them via **cost budgets, incident frequency, SLAs, and risk appetite**. Never invent arbitrary "scores" and treat them as mathematical proof.

### 25.2. Rare Incidents Can Still Carry Huge Costs

If full Redis restarts happen once a quarter yet overload the database for 30 minutes each time, RDB/AOF or solid warm-up tooling may pay off. If Redis restarts frequently during deploys, fixing **operational deployment practices** beats cranking up fsync.

Separate **reducing incident probability** from **mitigating incident blast radius**.

## 26. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "Redis is a cache, so always disable persistence" | Origin might not survive cold starts | Evaluate recoverability and SLOs |
| "Enabling AOF keeps cache always fresh" | AOF logs Redis commands, not DB commits | Need dedicated TTL, invalidation, and sourceVersion |
| "RDB saves every write up to crash time" | Point-in-time snapshot | Gap exists for post-snapshot changes |
| "AOF everysec loses at most exactly 1 second" | Fsync, OS, storage, rewrites, and failure modes | No absolute guarantee |
| "AOF always replays millions of old commands" | Rewrites/multi-part AOF and base preambles exist | Inspect actual version/layout |
| "Disabling both leaves cache always empty on failover" | Live replicas can preserve state | Separate node failover from full restarts |
| "Having replicas means no cold-cache testing needed" | Replicas/clusters can still all drop or lag | Test full restarts and failovers |
| "RDB/AOF snapshots are origin DB backups" | Stores only Redis cache state | Back up the authoritative database |
| "Loading RDB resets TTLs on all keys" | Redis persists expiry metadata | Never grant full fresh lifetime after load |
| "Key still has TTL means origin is unchanged" | Origin can change while Redis is offline | Enforce sourceVersion/invalidation/reconciliation |
| "Snapshot fork needs zero extra RAM" | Copy-on-write can consume substantial memory | Reserve headroom and measure CoW |
| "AOF rewrite uses negligible I/O" | Rewrite generates new files/segments | Monitor disk, CPU, forks |
| "maxmemory = container RAM is safe" | Ignores fragmentation, buffers, CoW, OS | Leave headroom outside maxmemory |
| "stop-writes-on-bgsave-error failure means Redis crashed" | Writes reject depending on config | Classify cache errors, manage disk health |
| "Every cache miss equals one DB RPC" | Single-flight and retries alter call counts | Measure actual origin RPCs |
| "Spring @Cacheable self-recovers across tiers" | CacheManagers/providers differ | Build explicit L1/L2 adapters |
| "Restored cache always beats empty cache" | Restored values can be stale | Validate freshness/epochs |
| "Persistence suffices to prevent stampedes" | Misses, expirations, and invalidations still happen | Use single-flight + limiters |
| "RDB/AOF only affect runtime, not security" | Files retain bytes past TTLs | Enforce storage/backup retention controls |
| "Redis INFO reports catalog-specific hit rate" | Server aggregates multiple workloads | Instrument app Redis adapters |
| "Every shard having RDB/AOF forms a global snapshot" | Persisted per node, not cross-cluster atomic | Design per-slot consistency |

## 27. Checklist Before Changing Persistence on a Redis Deployment

1. **Classify all Redis keys:** is every key truly rebuildable from an origin?
2. **Identify ownership:** which services read/write, tenants/domains, and TTLs/codecs.
3. **Analyze origin capacity:** origin QPS/connections/CPU, retries, and quotas.
4. **Capture baselines:** Redis hot hit rate, origin QPS, API mean/p95/p99, write QPS.
5. **Define recovery SLOs:** Redis ready time and hit-rate recovery targets.
6. **Define correctness contracts:** sourceVersion, hard freshness, invalidation lag, and read-after-write.
7. **Inspect topology:** standalone, primary/replica, Sentinel, Cluster, managed service.
8. **Inspect live config:** `save`, `appendonly`, `appendfsync`, `maxmemory`, and provider defaults.
9. **Measure persistence resources:** fork/CoW, disk, fsync, rewrites, startup load times.
10. **Audit disk/backup retention:** especially for PII/sessions/sensitive data.
11. **Test no-persistence in staging:** full restart, L2 cold misses, origin overload.
12. **Test RDB:** how many recovered hot keys remain valid post-recovery?
13. **Test AOF:** does rewrite/fsync pressure justify the added cache hits?
14. **Test failover:** replica lag, partial shard outages, and cache invalidation.
15. **Add origin protection:** single-flight, limiters, bounded queues, breakers, and backoff.
16. **Implement controlled prewarming:** never starve interactive traffic.
17. **Write rollback runbooks:** for full disks, corrupt AOF, slow loads, or origin overload.
18. **Decide by SLOs and cost:** never out of blind faith that "more persistence is better."

## 28. Scenario Exercise

A catalog platform runs 8 Java pods, each with **Caffeine L1**, sharing a **Redis L2** primary/replica setup. The catalog database is the **source of truth**. Redis currently stores roughly 4 million DTO/query keys with TTLs from 30 seconds to 30 minutes, including several extremely hot keys. When Redis is healthy, pods send **10,000 L2 lookups/second** total at a 90% L2 hit rate. After a cold Redis restart, hit rate drops to 10% for the first two minutes.

The team is choosing among three options:

```text
A. save "" + appendonly no
B. RDB every few minutes with workload-appropriate thresholds
C. AOF appendfsync everysec, with AOF rewrite
```

Additionally, Redis currently stores **payment idempotency keys**, several products change prices while Redis is offline, and the infrastructure enforces hard container memory limits.

**Questions:**

1. If Redis starts empty, does the database lose business data? What impacts still occur?
2. Why cannot persistence be turned off for the **entire deployment** if payment idempotency state is the sole protection against duplicate processing?
3. How does RDB soften cold starts? Which writes might be absent from the snapshot?
4. How does AOF differ from RDB in storage method? Does `everysec` guarantee losing at most one exact second?
5. If 4 million keys have very short TTLs and are rarely re-read, could RDB/AOF cost heavily while adding little hit rate?
6. Given `Q=10,000/s`, `hWarm=90%`, `hCold=10%`, and `T=120s`, compute extra origin-path lookups under the simple model.
7. Why might the number in Question 6 differ from actual database RPCs?
8. If RDB restores the hot set and lifts `hCold=75%`, how many origin-path lookups over 120 seconds are avoided vs. empty Redis at 10%?
9. Why can restoring cache v41 from RDB after DB committed v42 be dangerous even though the key has not expired?
10. Do TTLs that expired while Redis was offline reset to full duration on startup?
11. During BGSAVE/AOF rewrite, what problems can `fork` and CoW cause for container memory?
12. Why can `maxmemory=100% container RAM` trigger Redis OOM despite cache eviction being enabled?
13. If AOF hits disk full, what metrics and remediation steps should be checked?
14. With live replicas, does Option A always preserve data across all failovers/restarts?
15. How does Caffeine across pods help during Redis restarts? Why can simultaneous rolling deploys worsen things?
16. Pick an initial policy to trial for the cache-only workload after **moving idempotency state** to an appropriate store, and state what would reverse your decision.
17. Propose six metrics and four fault-injection tests to validate SLOs, correctness, and cost.

### Reference Answers

1. No, if the database is authoritative; however, hit rates, p99 latency, and origin QPS can degrade sharply.
2. Losing idempotency keys can trigger duplicate payment charges; separate it and enforce durable/transactional guarantees.
3. RDB loads a point-in-time state snapshot and may lack writes after the most recent snapshot.
4. AOF logs Redis mutation operations with fsync policies; `everysec` never strictly guarantees at most 1 second lost across all failure modes.
5. Yes. Keys that expire or go unused after restart yield very little recovery benefit.
6. `10,000 × (0.90 - 0.10) × 120 = 960,000` extra origin-path lookups in the model.
7. Single-flight coalesces misses, limiters block/queue, retries/prewarming add calls, and traffic patterns shift.
8. `10,000 × (0.75 - 0.10) × 120 = 780,000` origin-path lookups avoided under assumptions.
9. Persistence does not sync origin state; version/invalidation/reconciliation/hard TTL guards are needed.
10. No: Redis retains expiration metadata, so expired keys are invalid hits; unexpired TTL still does not prove origin freshness.
11. Fork can pause briefly; heavy post-fork writes trigger CoW, spiking RSS and OOM risk.
12. Redis needs headroom for CoW, buffers, fragmentation, OS, and native memory.
13. Inspect free disk/IOPS, `INFO persistence`, fsync delays, rewrite/BGSAVE status, and Redis write errors; follow fallback/rollback runbooks.
14. No. Replication lags, failover drops writes, and full deployment restarts still go cold.
15. Unexpired L1 reduces L2 traffic; restarting all pods together wipes L1s and spikes origin load.
16. Once critical state is separated, **A (no persistence)** is the first candidate to test if origin budgets and warm-up SLOs allow. If not, trial **B (RDB)**, then consider **C (AOF)** only if retained cache value outweighs disk/CPU overhead.
17. Metrics could include post-restart L2 hit rate, origin QPS, API p99, Redis load time, snapshot/rewrite time, CoW memory, disk/fsync latency, and stale served; tests cover full restart, stale RDB + DB updates, AOF rewrite/disk full, and failover under replica lag.

## Key Takeaways

**When Redis holds strictly rebuildable cache data, RDB and AOF are operational choices to lower cache recovery cost, not mechanisms to protect business source data.** Disabling persistence cuts disk I/O, fork/CoW, and complexity at the cost of cold caches after restarts; RDB gives periodic snapshot warm-starts; AOF retains fresher pre-crash changes via logging and fsync at the price of disk/CPU/rewrite overhead. **Neither RDB nor AOF guarantees restored cache data is fresh relative to the origin database**: TTLs, sourceVersions, invalidation, and reconciliation remain mandatory per contract. In distributed Redis, replication/failover differ from persistence and never replace origin protection. Choose based on **rebuildability, cold-cache origin QPS surges, RTO/SLOs, p95/p99, memory/disk headroom, file security, and stale violations**, then verify with fault injection before configuring production.
