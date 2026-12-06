# Impact of Restarts, Recovery, and Replica Resynchronization

## 1. Redis Coming Back Online Does Not Mean the Cache Is Ready

A system using **distributed Redis** may consist of multiple Java applications, per-JVM Caffeine L1 caches, shared Redis L2, an origin database, and one or more Redis replicas. When Redis restarts, switches primary roles, recovers from RDB/AOF, or resynchronizes replicas, applications can observe very different effects:

- **Mass cache misses:** Redis runs fine, yet many keys are gone, forcing origin DB/API reloads.
- **Version regression:** a replica missing the latest writes is promoted, or restored data holds stale values.
- **Timeouts and connection errors:** clients hold connections to old nodes, are reconnecting, or lack updated topology.
- **Recovery load spikes:** full synchronization, AOF replay, warm-up, and live traffic compete for CPU, RAM, disk, and network.
- **L1/L2 divergence:** Caffeine in one pod still holds stale values even after the new Redis updates, or vice versa.

For instance, the database stores product `SKU-42` at `revision=43`. Redis primary held 43, while the replica only reached 42. If the primary fails and the replica takes over, requests can read `revision=42` from Redis post-failover. Without revision checks or reliable invalidation, that cache hit is wrong even though Redis reports "healthy."

This lesson belongs to the **Distributed Redis** chapter of the **DATA_CACHING** module. The module's aim is designing caches that lower latency and origin load while controlling correctness, freshness, and capacity—applying Caffeine, Redis, and Spring Cache, then measuring operational results. This lesson focuses on **behavior during outages and recovery**, not merely steady-state Redis config.

After this lesson, you should be able to:

1. Distinguish Redis **restarts**, **restarts with data loss**, **persistence restores**, **replica resynchronization**, and **failovers**.
2. Explain how **RDB, AOF, TTLs, and evictions** affect cached data after restarts.
3. Understand **asynchronous** replication, replication offsets, partial resyncs, and full resyncs.
4. Recognize risks of **losing ACKed writes**, stale replica reads, and L1/L2 consistency gaps.
5. Plan recovery with origin load budgets, readiness, warm-up, and fallbacks.
6. Track the right metrics and rehearse controlled restarts/failovers before production.

## 2. Data Model and Component Roles

```mermaid
flowchart LR
    U["Users"] --> LB["Load balancer"]
    LB --> A["App A / Caffeine L1"]
    LB --> B["App B / Caffeine L1"]
    A --> P["Redis primary / L2"]
    B --> P
    P -. "Asynchronous replication" .-> R["Redis replica"]
    A --> DB["Source-of-truth database"]
    B --> DB
    W["Writer / update API"] --> DB
    W -. "Post-commit invalidation" .-> P
```

Here:

- **Database** holds authoritative data; Redis is a **rebuildable** copy optimizing read paths.
- **Redis primary** serves cache writes; replicas receive the sync stream for redundancy or reads where permitted.
- **Caffeine L1** lives in each JVM's heap. Restarting Redis neither clears L1 nor informs L1 of newer revisions.
- **Clients** (e.g., Lettuce via Spring Data Redis) must resolve the right address/role after failover and manage timeouts and reconnects.

Not every setup has two cache tiers, Redis replicas, or a single database. When evaluating incidents, draw the **actual topology**: standalone, Sentinel, or Cluster; replica count; primary/replica read paths; and whether regions share one origin.

### 2.1. Distinguish Three Roles for Redis

| How Is Redis Used? | Key Loss Tolerance | What Must Be Controlled |
| --- | --- | --- |
| **Pure cache-aside** | Acceptable if origin can rebuild | Origin surviving misses, no stale reloads, hit-rate recovery |
| **Cache for expensive-to-compute data** | Key loss carries heavy recovery cost | Persistence/replicas, warm-up, sizing dependent CPU/IO/APIs |
| **Store for critical state** | Losing writes/keys breaks business logic | Durability, transactions/idempotency/HA analyzed as a **data store**, not mere "cache" |

A single system might use Redis for product caches **and** sessions/queues/counters. Never apply "losing all keys is fine" from product caches across every shared Redis namespace.

## 3. Four Disruptions Commonly Lumped Under "Redis Restart"

| Scenario | Redis State Afterward | Application Read Path | Primary Risk |
| --- | --- | --- | --- |
| **Process restart with valid persistence files** | Recovers from disk per configured mode | Reconnects; may see stale/expired-TTL values | Recovery latency, unpersisted tail writes, stale cache |
| **Process restart without persistence** | Keyspace may be empty if no in-memory source survives | Mass L2 misses | Cold-cache stampede onto DB/APIs |
| **Primary loss, replica promoted** | Depends on what replica had at role switch | Clients switch endpoints/roles, transient errors possible | Replica lag, loss of writes ACKed on old primary |
| **Replica reconnect and resync** | Replica catches up via partial or full sync | Primary keeps serving; replica reads may lag | Bandwidth/RAM/CPU overhead, staleness before catch-up |

Furthermore, a **network partition** does not mean the Redis process died: the primary may be running while applications cannot reach it. If clients bypass Redis to query the database without limits, a network glitch turns into a **database outage**.

### Example Timeline

```text
t0: Redis primary healthy; L2 hit rate 96%.
t1: Redis primary disconnects or restarts.
t2: Pods log timeouts; L1 still serves partial hits.
t3: Redis accepts connections again while restoring/having restored keyspace.
t4: L2 misses climb; database takes more loaders.
t5: Warm-up and lazy loads bring hot keys back.
t6: Hit rate, p95/p99, and origin load gradually return to targets.
```

Never equate **t3** with **t6**. Redis replying to `PING` confirms a server socket works; it **does not prove the cache is warm, replicas caught up, or data matches required revisions**.

## 4. Redis Keeps Data in RAM; Persistence Is Optional

Redis primarily serves data from memory. Persistence can be configured to write state to disk, commonly via:

- **RDB snapshots:** point-in-time dataset captures.
- **AOF (Append Only File):** logs data-modifying operations to rebuild state, using configured `fsync` and rewrite policies.
- **Combined RDB + AOF**, or disabled persistence when workloads allow key loss.

**No option is free:** greater durability costs disk/IO, recovery time, and operational effort. For strictly rebuildable caches, disabling persistence is sometimes intentional; yet when Redis loses all data, the origin must be capable of repopulating it.

| Policy | What Restart May Restore | Trade-Off |
| --- | --- | --- |
| No persistence | Server may start with an empty keyspace | Lighter startup without disk loading, yet cold cache and miss spikes |
| RDB | State at last successful snapshot | Misses post-snapshot updates, snapshot and copy-on-write overhead |
| AOF | Replays mutations persisted per policy | Disk writes/fsync, replay/recovery duration, possible tail loss |
| RDB + AOF | Recovery per files and configured modes | Extra overhead; must test exact version and failure cases |

For caches, "restoring from disk" is not always **strictly better** than "starting empty": files may hold stale snapshots, old key schemas, or business-expired data. Weigh **rebuildability and freshness** alongside recovery costs.

## 5. RDB Snapshots: Restoring a Point in Time, Not Every Write

RDB saves a point-in-time data snapshot. When Redis restarts and loads a valid RDB, changes made **after the last durable snapshot** may be missing from restored state.

```text
t0: RDB snapshot contains product:SKU-42 = revision 41.
t1: Redis receives SET product:SKU-42 revision 42.
t2: Redis process/disk crashes before the next RDB snapshot.
t3: Redis loads old RDB file on restart.

Restored state may be revision 41, even though before t2
clients had already read revision 42 from Redis.
```

This is a **possible scenario**, not a claim every failure loses writes. Impact depends on snapshot timing, files on disk, and configuration.

### 5.1. How RDB Affects Performance

During snapshotting, Redis normally forks a child process using **copy-on-write** on supported OSes. Under heavy updates, pages modified mid-snapshot raise RAM pressure; creating RDB also consumes disk IO and CPU.

For large caches, monitor:

- Duration and status of the most recent snapshot.
- Disk capacity and IO bandwidth.
- Peak memory during snapshots, especially on write-heavy workloads.
- RDB load time at startup.
- Whether RDB remains compatible with cache lifetimes and layouts.

**Never schedule dense snapshots just to "never lose cache"** without measuring Redis p95/p99, RAM, and IO impacts.

## 6. AOF: Shrinking the Write-Loss Window at the Cost of Disk Writes

AOF reconstructs Redis state from logged mutations. Record durability depends on **appendfsync** policies and storage health. Commonly referenced modes:

| Mode | Idea | Trade-Off |
| --- | --- | --- |
| `always` | Requests frequent sync writes alongside appropriate write commands | Increases latency and fsync counts; hardware/infra faults still matter |
| `everysec` | Typically syncs to disk roughly once per second | Balances speed/durability; can lose unsynced tail on crash |
| `no` | Lets OS schedule flushing | Less control over persistence timing; larger potential loss window |

Never interpret `everysec` as a **hard absolute 1-second SLA** in all conditions; schedulers, IO, OS/process faults, and exact config affect real outcomes.

### 6.1. AOF Rewrite Must Be Budgeted

As AOF grows, Redis can **rewrite** it into a more compact representation of current state. Rewrites shrink size and recovery cost in many cases, yet:

- Require CPU, RAM/copy-on-write, and disk resources.
- Can contend with user traffic and replica synchronization.
- Do not justify dropping cache keys or ignoring TTL control.
- Require alerts and runbooks if disks fill or rewrites fail; never assume Redis maintains desired durability automatically.

AOF mechanisms and file formats vary by Redis version. **Read and test the exact deployed configuration**; do not extrapolate from one standalone example to an entire cluster.

### 6.2. Persistence Does Not Verify Origin Versions

If the database holds `revision 43` while Redis recovers `revision 42`, successful AOF/RDB loading does not make 42 valid. Using Redis as a cache requires **TTLs, reliable invalidation, or version/generation checks** when contracts forbid stale hits.

## 7. TTL After Restart: Lifetimes Do Not Reset from Zero

For keys with expiration, Redis persists expiration timestamps rather than treating each restart like a fresh `SET EX`. Hence keys that passed their deadline while Redis was down are **no longer valid upon recovery**, even if present in persistence files.

```text
12:00:00  SET catalog:home V42 EX 60
12:00:15  Redis stops.
12:02:00  Redis restarts and recovers data.

Key passed its wall-clock expiration:
  it is NOT treated as having 45s TTL left just because the server ran only 15s.
```

### 7.1. Consequences When Many TTLs Expire Together

- Many restored entries are already expired → effectively cold cache.
- Mass request misses despite "RDB restore succeeded."
- Background expiration/cleanup and reloads spike CPU/IO.
- Cache regions with synchronized TTLs (no jitter) trigger an **expiration storm**.

When sizing recovery windows, compare **downtime length against keyspace TTL distributions**. A cache dominated by 30-second TTLs cannot stay warm across a 10-minute Redis outage regardless of persistence.

### 7.2. Clock Skew Is a Separate Risk

Expiration ties to time, so large system clock adjustments or skewed clocks across nodes can expire data early or late. Synchronize host/VM clocks and test restarts; never rely on restarts as a way to extend TTLs.

### 7.3. Eviction Differs from Expiration

An entry may disappear due to:

- TTL reaching deadline (`EXPIRED` semantically).
- Redis hitting `maxmemory` and evicting per policy.
- Application `DEL`/invalidation or namespace rotation.
- Redis restart failing to restore keys due to disabled persistence or lost tail writes.

**Never blame every post-restart cache miss on missing RDB/AOF.** Inspect TTLs, evictions, key namespaces, client routing, and replica states before deciding fixes.

## 8. Asynchronous Replication: Primary and Replicas Are Not Instantly Identical

Standard Redis replication streams changes **asynchronously** from **primary** to **replicas**. When a primary ACKs a write, replicas **may not have applied** it yet.

```mermaid
sequenceDiagram
    participant W as Writer
    participant P as Redis primary
    participant R as Redis replica
    participant C as Replica reader
    W->>P: SET product:SKU-42 = revision 43
    P-->>W: OK
    Note over P,R: Replication is lagging
    C->>R: GET product:SKU-42
    R-->>C: revision 42
    P-->>R: Replication stream containing revision 43
    C->>R: Subsequent GET
    R-->>C: revision 43
```

If applications permit replica reads, **stale reads** can occur even when the primary is healthy. Switching from a primary that returned 43 to a replica holding 42 violates **monotonic reads** unless a minimum version floor is enforced.

### 8.1. Key Terms to Know

| Term | Role |
| --- | --- |
| **Replication offset** | Position in the replication stream processed/recorded by a node per protocol |
| **Replication ID** | Identifier of replication history used to verify compatibility when resuming sync |
| **Replication backlog** | History buffer enabling briefly disconnected replicas to catch up partially |
| **PSYNC** | Protocol supporting partial synchronization when conditions hold |
| **Partial resynchronization** | Replica receives only missing stream bytes instead of reloading everything |
| **Full resynchronization** | Replica receives a full base dataset followed by buffered subsequent writes |

**Replication offset is not a product version.** It tracks replication stream progress; never compare raw offsets across unrelated replication histories, and never substitute offsets for database `dataRevision`.

## 9. When a Replica Reconnects: Partial Sync or Full Sync?

Suppose a replica briefly loses connection to its primary:

```mermaid
flowchart TD
    A["Replica reconnects"] --> B["PSYNC: sends known replication ID and offset"]
    B --> C{"Primary retains compatible history in backlog?"}
    C -->|Yes| D["Partial resync: stream missing delta"]
    C -->|No| E["Full resync: generate/transfer base snapshot"]
    D --> F["Replica catches up to current offset"]
    E --> G["Load dataset and apply subsequent write buffer"]
    G --> F
    F --> H["Monitor lag and replica read eligibility"]
```

### 9.1. Partial Resync: Usually Lighter

If the primary retains sufficient replication backlog and compatible ID/offset history, the replica fetches only missed mutations without transferring the whole keyspace. Network and CPU loads are typically lower than full sync, though accumulated write volume still matters.

**Size backlogs by mutation volume, not key count.** Rough estimate:

```text
requiredBacklogBytes ≈
    peakReplicationBytesPerSecond
    × expectedDisconnectionSeconds
    × safetyFactor
```

Illustrative example: primary generates 5 MiB/s of replication stream during busy periods, targeting resilience to 30-second replica disconnects with safety factor 2:

```text
5 MiB/s × 30 s × 2 = 300 MiB backlog (estimate)
```

This figure **does not guarantee partial resync**: backlog limits, write bursts, replication ID changes, node roles, and actual reconnect times all govern outcomes. Never use abstract Redis QPS in place of **replication stream bytes**.

### 9.2. Full Resync: Costly in Resources and Time

When backlog is insufficient or history mismatches, the replica requires full synchronization. Depending on Redis and config, this builds/transfers a base snapshot (possibly diskless sync) and applies writes buffered during transfer.

Impacted resources:

1. **Primary CPU/RAM:** snapshot generation can involve fork/copy-on-write plus ongoing write handling.
2. **Network bandwidth:** transfers most of the dataset, potentially multiple GiB.
3. **Replica CPU/RAM/IO:** loads the dataset and catches up on buffered deltas.
4. **Lag window:** replica is behind and unsuitable for fresh reads requiring primary parity.
5. **Application load:** if failover, reconfiguration, warm-up, and full sync coincide, p95/p99 degrades sharply.

Never treat "adding another replica" as free: each replica adds RAM, replication bandwidth, and primary strain during full syncs.

### 9.3. Measure Partial/Full Resyncs in Realistic Environments

The goal is not merely that a replica reconnects, but **how long** catch-up takes, whether the **primary holds SLO** during sync, and whether **cache reads stay accurate** while the replica catches up.

When multiple replicas share storage or network links, test **concurrent full resyncs**: aggregate bandwidth/IO can become the bottleneck rather than a single replica.

## 10. Failover: Previously ACKed Redis Writes Can Be Lost

This is the critical scenario if applications expect Redis replication to preserve every cache update:

```mermaid
sequenceDiagram
    participant C as Cache writer
    participant P as Redis primary
    participant R as Redis replica
    participant S as Failover controller
    C->>P: SET K = V43
    P-->>C: OK
    Note over P,R: Replica only holds V42
    P--xR: Link drops before streaming V43
    Note over P: Primary fails
    S->>R: Promote replica to new primary
    C->>R: GET K
    R-->>C: V42
    Note over C: V43 write ACKed on old primary is absent on new primary
```

This is a **possible failure case**, not a statement that all failovers drop writes. Asynchronous Redis replication does not guarantee system-wide linearizability/durability for every primary-ACKed write.

### 10.1. Losing a Cache Write Differs from Losing a Database Write

If `V43` is merely a **cached value**, the origin database committed revision 43 beforehand, and reloads are guarded, a cache miss reloads V43. Yet two hazards exist:

- The new primary still holds **V42** and serves a **stale cache hit**, not a miss.
- Caffeine L1 or DB replicas may hold older data; reloading might miss V43 without checking `minRevision`/an up-to-date source.

If Redis holds the sole copy of a business write, losing writes has far graver impact. Never say "Redis is a cache so everything in it is rebuildable" if important state actually lives there.

### 10.2. What Happens When the Old Primary Returns?

Under coordinated failover, the returning node is normally **reconfigured as a replica** of the new primary and synced to the new history. Never expect "V43 existing solely on the old primary" to merge cleanly into the new primary like a conflict-free transaction.

Applications must not keep writing to a hardcoded old primary address after failover. Connections must follow active roles/cluster topology; during split-brain/partitions, honor orchestration rules and restrict rogue writes.

## 11. `WAIT` and Limits of Replication Acknowledgments

Redis offers `WAIT` to wait for a target number of replicas to acknowledge replication progress for prior writes on the **same client connection** per command contract:

```redis
# Within one connection session to primary:
SET product:SKU-42 "{\"revision\":43}" EX 300
WAIT 1 200
```

`WAIT 1 200` waits up to 200 ms for at least one replica to confirm corresponding replication progress. **The return value is the actual count of acknowledging replicas**, which may be less than requested:

```text
SET ... -> OK
WAIT 1 200 -> 1    # met requested acknowledgment count

or

WAIT 1 200 -> 0    # did not meet count within wait window
```

Numbers are illustrative; without eligible replicas, the threshold may not be met. Applications **must inspect the return value** if relying on this threshold in policy.

### 11.1. Is `WAIT` a "Consensus Commit"?

**No.** `WAIT` raises confidence that data reached some replicas, yet does not automatically:

- Turn Redis into a linearizable consensus store.
- Guarantee the replica promoted on failover is one that ACKed the write.
- Guarantee writes are **durably fsynced** to every disk.
- Create an atomic transaction with PostgreSQL/MySQL.
- Guarantee a subsequent replica read sees the data across arbitrary client routing.

Redis adds features such as `WAITAOF` in supported versions to await AOF fsync confirmation within specific bounds. Even that **does not replace** external database commit protocols or make all post-failover reads linearizable. Verify Redis version, AOF config, and client contracts before relying on it.

### 11.2. Limiting Writes When Too Few Replicas Keep Up

Redis options like `min-replicas-to-write` and `min-replicas-max-lag` can make a primary **reject writes** when too few replicas satisfy lag thresholds. This lowers some unreplicated-write risks at the expense of **write availability** during network partitions.

They **do not** make replication synchronous or guarantee zero write loss on failover. Evaluate whether Redis serves **rebuildable cache** or high-durability data.

## 12. Sentinel Failover: Primary Address Is Mutable State

Redis Sentinel monitors primary/replicas and coordinates failover per config. Outline:

```text
1. Sentinels observe primary unresponsive within monitoring window.
2. Sentinels coordinate to confirm qualifying failure.
3. Select an eligible replica to promote to primary.
4. Reconfigure remaining replicas to follow new primary.
5. Clients must rediscover the primary and reconnect.
```

**Sentinel quorum governs failure detection and failover coordination, not per-SET quorum writes.** Never attribute consensus data store durability/linearizability to Redis Sentinel merely from the word "quorum."

### 12.1. Real Unavailability Windows

- Clients connected to the old primary hit timeouts or errors during failover.
- Connection pools may retain stale sockets or need time to refresh topology.
- Newly promoted replicas may miss final writes or be busy syncing configurations.
- Read requests can see stale data if replica reads are enabled.
- Retries across many pods hitting the new primary trigger **reconnect and cache-miss** spikes.

Hence "Sentinel has failover" does not mean "API always responds in 5 ms." Measure **detection + promotion + client reconnection + cache convergence time**.

### 12.2. Clients Must Use Proper Primary Discovery

With Spring Data Redis/Lettuce, use Sentinel-aware config with the logical master name when running Sentinel. Never hardcode "old Redis primary IP" expecting the driver to magically find the new node without Sentinel discovery enabled.

Illustrative Spring Boot config for Sentinel:

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - redis-sentinel-1.example.internal:26379
          - redis-sentinel-2.example.internal:26379
          - redis-sentinel-3.example.internal:26379
      timeout: 300ms
      connect-timeout: 300ms
```

Hostnames and timeouts here are **illustrative examples**, not production config; auth/ACL, TLS, pooling, and retries require separate settings. Property syntax depends on Spring Boot version; verify property binding and test failover on your exact version.

## 13. Redis Cluster Failover and Slot Movement

Redis Cluster partitions data by **hash slots**. Each master owns a subset of slots, optionally with replicas. On node/network failures:

- Affected slots may be temporarily unavailable until topology converges.
- An eligible replica can be promoted per cluster mechanics.
- Clients must handle **routing/redirects** like `MOVED`, `ASK` when slots/nodes shift, depending on state and commands.
- Other key ranges remain accessible while impacted slots recover.

**Never treat Redis Cluster as one single Redis with cross-shard transactions.** Multi-key commands/scripts requiring atomicity need keys in the same hash slot; one shard failing over does not give other shards a shared commit history.

### 13.1. Cache Keys and Hash Tags

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:floor
```

Two keys sharing a hash tag land in the same slot so version/floor scripts can check and write atomically within Redis constraints. Yet tagging **all** products with `{all-products}` funnels traffic into one hot slot. Pick minimal atomic boundaries preserving distribution.

### 13.2. Right After Cluster Recovery

Never stop at checking `"cluster_state:ok"`. Verify:

- Clients recognize all new slots and nodes.
- Requests to every critical cache region succeed.
- Ongoing replication/failover is not still causing lag.
- L2 hit rate, evictions, timeouts, and latency returned to baseline.
- L1 caches are not serving wrong revisions for slots that switched roles.

"Cluster back up" is an **infrastructure** milestone; "read paths meet SLO and correctness" is an **application** milestone.

## 14. Reading from Replicas: Offloads Primary, Raises Staleness Risk

Many systems read from replicas to boost throughput, relieve primaries, or cut regional latency. Under async replication, this trades off **freshness**.

| Read Path | Potential Benefit | Risk During Restarts/Resyncs |
| --- | --- | --- |
| **Primary only** | Generally tracks current Redis primary state at execution time | Primary failover can drop writes; Redis may still lag origin DB |
| **Replica-preferred** | Distributes reads, lowers primary load | Replica lag; routing may hit un-caught-up nodes |
| **Geo-local replica** | Lowers network RTT for distant apps | Partitions increase staleness and cross-region divergence |
| **Caffeine L1 before Redis** | Fastest for local hits | Per-pod L1 can miss invalidations from both primary and replicas |

Example:

```text
Request 1: GET K via primary -> revision 43
Request 2: GET K via replica -> revision 42

User experienced version regression.
```

If an API needs **monotonic reads**, Request 2 can carry `minRevision=43`; when the replica returns 42, the app must reject it and read a fresher source or fail cleanly within deadline.

### 14.1. Match Replica Reads to Data Types

- **Slow-changing public content:** short replica lag may be acceptable with TTLs and bounded staleness.
- **Display prices vs. checkout prices:** display may allow brief staleness per policy, yet checkout must verify at transaction time.
- **Recently revoked permissions, balances, committed stock:** never trust lagging replicas as sole decision source.
- **Read-your-writes:** carry write watermarks in session/request context and route to sources meeting the floor.

Never assume reading from Redis primary is **linearizable with the origin database**. If the DB just committed while Redis invalidation/updates haven't arrived, the Redis primary itself holds old data.

### 14.2. Replica Reconnect Does Not Instantly Purge Stale Data from L1

A replica may have caught up to the primary while Caffeine L1 in one pod still holds an old revision. Successful replica sync **only updates Redis replica state**; it does not magically clear JVM objects. Region/generation invalidation, reliable event listeners, or read-time threshold checks are still required.

## 15. Two-Tier Caching During Failover: Look Beyond Redis

With Caffeine L1 + Redis L2, multiple states can coexist:

```text
Database:                  SKU-42 revision 43
New Redis primary:         SKU-42 revision 42
App A / Caffeine L1:       SKU-42 revision 43
App B / Caffeine L1:       SKU-42 revision 41
```

If App A fetches from the new Redis and unconditionally overwrites L1, it can **downgrade its revision from 43 to 42**. If App B hits L1 without version checks, it serves 41 despite the origin being at 43.

### 15.1. Use a Version Envelope for Cached Data

```json
{
  "schemaVersion": 2,
  "generation": 18,
  "dataRevision": 43,
  "loadedAt": "2026-12-05T03:00:00Z",
  "payload": {
    "sku": "SKU-42",
    "priceVnd": 1690000
  }
}
```

This is an illustrative structure, not a mandatory format. Three fields serve distinct goals:

- `dataRevision`: data version from the authoritative source.
- `schemaVersion`: payload and serializer interpretation.
- `generation`: cache/namespace generation valid to read after cutovers.

**`loadedAt` does not replace data revision.** Node clocks can skew, and values loaded from a lagging DB replica carry a "fresh" load timestamp alongside a stale data revision.

### 15.2. Minimum-Version Read Rule

```text
read(K, requiredSchema, activeGeneration, minRevision):
    l1 = Caffeine.getIfPresent(K)
    if l1 matches schema/generation and l1.revision >= minRevision:
        return l1.value

    l2 = Redis.get(K)
    if l2 matches schema/generation and l2.revision >= minRevision:
        promoteToL1WithoutDowngradingRevision(l2)
        return l2.value

    source = readAuthoritativeSource(K, minRevision, withinDeadline)
    if source cannot satisfy minRevision:
        return RETRY_OR_CONSISTENCY_UNAVAILABLE

    publishOnlyIfVersionAndGenerationStillValid(source)
    return source.value
```

This is **pseudocode**, not built-in Caffeine/Redis behavior. If a client doesn't know revision 43 exists yet, `minRevision=0` does not prove 42 is latest; stronger contracts may mandate origin reads on specific business paths.

**Never take `max` across revisions of unrelated records** if the origin versions records independently. Watermarks must match exact keys/scopes; multi-key bundle consistency needs a meaningful business snapshot ID.

### 15.3. Mutable Reference Bugs Persist in L1

Caffeine typically holds Java object references. After Redis recovers, values deserialized from L2 into L1 could be DTOs holding mutable `ArrayList`s. A caller mutating that list modifies L1 **without any Redis write**. Use immutable snapshots or defensive copies at cache boundaries regardless of replication/failover plans.

## 16. Recovery Must Not Create New "Stale Fills"

While Redis was disconnected, loader A read an old value from a DB replica before failing to write L2. Writer B committed a new revision in the primary DB and emitted invalidation. When Redis reconnects, A retries `SET` with the old result:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant W as Writer B
    participant R as Recovered Redis
    A->>DB: SELECT K -> revision 42
    Note over A: Could not publish due to Redis outage
    W->>DB: COMMIT K revision 43
    W-->>R: Raise floor/generation, invalidate K
    A->>R: Retry SET K = revision 42
    Note over R: Unconditional SET causes stale fill!
```

**Restarts, reconnects, and full resyncs do not kill old loaders still running inside JVMs.** Invalidation may have completed cleanly only for a late loader to re-insert obsolete data with a brand-new TTL.

An anti-regression design:

```text
cacheEntry(K) = {payload, dataRevision, generation}
floorRevision(K) = minimum known revision post-commit

onCommittedUpdate(K, revision 43):
    publish durable invalidation intent
    atomically in Redis when reachable:
        floorRevision(K) = max(existingFloor, 43)
        delete entry if entry.revision < 43

onLateCacheFill(K, revision 42):
    atomically check:
        42 >= floorRevision(K)?
        42 >= cachedRevision(K)?
        generation still valid?
    if not => reject, do not PUT
```

A Redis Lua script or CAS mechanism can perform atomic compare-and-set within **the same Redis server/hash slot**. However:

1. Floors can be lost on non-persistent Redis restarts, evictions, or failover to a replica missing recent updates. **Never treat a non-durable Redis fence as permanent proof of DB commits.**
2. A window still exists between **DB commit and event/floor reaching Redis**.
3. If a pod misses the new generation due to a network partition, it can keep serving old L1.
4. Redis Lua never merges database and Redis into one atomic transaction.

For flows needing read-your-writes, propagate commit revisions to subsequent reads or hit authoritative sources to block stale versions even before Redis converges.

## 17. Calculating Database Load When Redis Loses Data

A cold cache can multiply **origin load many times over**.

Consider an API with illustrative figures:

```text
Peak API request rate Q = 2,000 requests/s
Normal L1 conditional hit rate = 60%
L2 hit rate on L1 misses = 90%
Single-flight ignored, every L2 miss loads once
Each loader executes 2 SQL queries against the database

When Redis is healthy:
  L1 misses = 2,000 × (1 - 0.60) = 800 requests/s
  L2 misses = 800 × (1 - 0.90)   = 80 loaders/s
  DB operations = 80 × 2         = 160 queries/s

When Redis L2 is empty while L1 stays warm:
  L1 misses = 800/s
  L2 misses can approach 800/s initially
  DB operations can approach 1,600 queries/s

When both L1 and L2 are cold:
  L1 misses ≈ 2,000/s
  Theoretical DB operations ≈ 4,000 queries/s

Initial DB load multiplier vs. normal:
  4,000 / 160 = 25x
```

This is a **hypothetical model**, not a benchmark. Real load may be lower via single-flight/batching/warm L1, or higher due to retries, replica lag, query fan-out, and multi-pod preloading.

### 17.1. Why Can't You Just "Grow the Connection Pool"?

If the database runs safely at 400 queries/s at target p99 while cold caches demand 4,000 queries/s, multiplying connections by ten **creates zero extra CPU/IO capacity**. Waiting queries pile up, raising memory/thread/lock contention and causing timeouts across transactions.

**Queues only shift load in time.** If arrival rate stays above processing capacity, queues grow unbounded without admission control or demand shedding.

### 17.2. Origin Load Budgeting

Suppose `Q_safe_DB=400` SQL queries/s measured via load tests at SLO:

| Workload Group | Illustrative Budget |
| --- | ---: |
| Critical non-cached transactions and operations | 150 queries/s |
| Live-request cache misses | 170 queries/s |
| Background warm-up/refresh | 50 queries/s |
| Headroom | 30 queries/s |
| **Total** | **400 queries/s** |

Figures are illustrative. To enforce budgets, convert **loaders to SQL queries** and monitor traffic from all services. A 20-loader semaphore **per pod** does not keep 30 pods under 400 queries/s; cluster-wide quotas or origin-side throttling are required.

## 18. Single-Flight, Bounded Loaders, and Staged Warm-Up

When L2 goes cold, concurrent reads for a hot key can cause a **cache stampede**:

```text
10 pods × 100 requests for same K ≠ 1,000 mandatory loaders

Yet it also does not automatically equal 1 loader:
  Per-JVM single-flight caps to roughly 10 loaders at most,
  while distributed coordination and version checks govern further coalescing.
```

A practical strategy combines:

1. **Per-key single-flight** in each JVM to coalesce concurrent waiters for the same data.
2. **Bounded loader concurrency** to prevent opening unbounded queries/connections.
3. **Rate limits/QPS quotas** so fast loaders still cannot overwhelm the origin.
4. **Bounded queues and deadlines** to drop expired work.
5. **Hot-set warm-up** prioritizing keys with high read frequency/miss cost.
6. **Anti-regression via versions/fencing** across competing loaders and failovers.
7. **Backoff + jitter** for retries so pods don't refresh all keys simultaneously.

### 18.1. Warm-Up Must Separate Critical and Background Work

```mermaid
flowchart TD
    A["Redis reconnects / new namespace"] --> B["Verify role, topology, and load health"]
    B --> C["Load critical hot set within origin quota"]
    C --> D{"Met defined serving threshold?"}
    D -->|Yes| E["Open/ramp traffic in stages"]
    D -->|No| F["Stay degraded or unready per contract"]
    E --> G["Background warm-up with bounded concurrency/rate"]
    F --> G
    G --> H["Monitor hit rate, p99, and DB queries/s"]
    H --> I{"Origin headroom left?"}
    I -->|Yes| J["Gradually raise warm-up if needed"]
    I -->|No| K["Throttle down or pause background loads"]
```

If Redis is shared and still holds valid keys, **never blindly run `FLUSHALL` to re-warm**. Inspect required keys/namespaces and reload only missing or outdated-revision/generation items.

### 18.2. Priority Map

| Data Class | Action Right After Cache Recovers |
| --- | --- |
| Strict correctness-critical | Read/verify at authoritative source; fail closed if unverifiable |
| Rebuildable public hot keys | Preload within quota; live requests may use stale within approved hard limits |
| Infrequently accessed keys | Lazy-load on demand; skip bulk prewarming |
| Legacy schema/generation values | Never publish as fresh; clean up under control |
| Personal/tenant data | Enforce key scopes and auth; never warm into wrong shared partitions |

## 19. Readiness, Liveness, and "Recovered" Milestones

Applications do not necessarily have to wait for **100% warm caches** before serving. Clearly distinguish:

- **Liveness:** is the process alive? Never enter crash/restart loops merely because Redis is cold.
- **Readiness:** can the pod accept requests per contract? May require Redis reachable, critical keys warmed, or safe origin fallback.
- **Degraded readiness:** public browsing works while checkout/authorization stays restricted per policy.
- **Recovery complete:** not just socket connectivity, but meeting target p95/p99, error rates, data accuracy, and DB/Redis loads.

Example:

```text
Pod startup:
  1. Initialize app and verify configs.
  2. Check Redis client routes cleanly.
  3. If required, preload 100 critical keys with a 5-second timeout.
  4. Mark ready or degraded based on outcome.
  5. Warm remainder under origin quota without blocking forever.
```

This is a **policy example**, not standard settings. If Redis is purely a speed cache and the DB has ample headroom, apps may go ready even while Redis is briefly unreachable. If every request requires Redis for sessions/permissions, readiness rules differ completely.

## 20. Spring Data Redis and Lettuce: Reconnecting Is Not Consistency

In Java, clients like Lettuce (commonly used by Spring Data Redis) manage connections and topology discovery when properly configured. Yet applications must define **behavior on command errors, timeouts, or insufficient versions**.

### 20.1. Three Distinct Outcomes in `RedisTemplate`

1. `get` returns null because the key doesn't exist: valid cache miss.
2. `get` throws connection/timeout error: Redis unreachable or command outcome uncertain.
3. `get` returns a value with `revision 42` when request needs `revision 43`: key-level cache hit, **freshness-invalid**.

**Never collapse all three into "cache miss, so read DB without limits."** Case 2 demands circuit breakers/timeouts/quota fallbacks; Case 3 requires consistency handling; Case 1 is a normal lazy load.

### 20.2. Read Wrapper with Origin Load Budget

```java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.util.concurrent.Semaphore;

final class ProductCacheReader {
    private final Cache<String, VersionedProduct> l1;
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final Semaphore sourceSlots = new Semaphore(12);

    ProductCacheReader(
            Cache<String, VersionedProduct> l1,
            StringRedisTemplate redis,
            ProductRepository repository) {
        this.l1 = l1;
        this.redis = redis;
        this.repository = repository;
    }

    ProductView read(String sku, long minRevision) {
        // Example for public data; real keys also include tenant/schema.
        String key = "product:s2:g18:" + sku;
        VersionedProduct local = l1.getIfPresent(key);
        if (usable(local, minRevision)) {
            return local.value();
        }

        try {
            String json = redis.opsForValue().get(key);
            if (json != null) {
                VersionedProduct shared = decode(json); // separate domain mapper
                if (usable(shared, minRevision)) {
                    // Assume L1 publish code never downgrades versions.
                    promoteToL1IfNotOlder(key, shared);
                    return shared.value();
                }
            }
        } catch (DataAccessException redisFailure) {
            recordRedisUnavailable(redisFailure);
            // Redis error differs from absent key.
        }

        return loadSourceWithBudget(sku, minRevision);
    }

    private ProductView loadSourceWithBudget(String sku, long minRevision) {
        if (!sourceSlots.tryAcquire()) {
            throw new FallbackOverloadedException("No source capacity");
        }
        try {
            VersionedProduct fresh =
                repository.readAuthoritativeWithTimeout(sku);
            if (fresh.dataRevision() < minRevision) {
                throw new ConsistencyUnavailableException(
                    "Source behind required revision");
            }
            // Never SET Redis unconditionally post-failover:
            // Publish path needs dedicated version/generation fencing.
            return fresh.value();
        } finally {
            sourceSlots.release();
        }
    }

    private boolean usable(VersionedProduct v, long minRevision) {
        return v != null
            && v.schemaVersion() == 2
            && v.generation() == 18
            && v.dataRevision() >= minRevision;
    }
}
```

**This is an architectural example, not a standalone compilable class:** `VersionedProduct`, `ProductView`, `ProductRepository`, `decode`, `promoteToL1IfNotOlder`, `recordRedisUnavailable`, and exceptions are app-defined components. It illustrates **separating Redis failures from misses, enforcing origin quotas, and checking versions**.

Mandatory limitations to understand:

- `Semaphore(12)` caps loaders **within one JVM**. 20 pods still permit 240 concurrent loaders, excluding other services.
- `tryAcquire` fails immediately when slots are full; endpoints must map errors/fallbacks per SLO.
- Redis and JDBC/HTTP client timeouts must be set **at driver level**, not just HTTP request timeouts.
- Single-flight is omitted from this snippet; production can add per-key coalescing to curb duplicate loads.
- Do not cache origin results **after reading** without controlling stale fills and generations.
- If data/endpoints require strictly latest versions rather than just `minRevision`, select an appropriate trusted read path; this snippet does not provide linearizability.

### 20.3. Client Config by Topology

| Topology | Client Config to Understand |
| --- | --- |
| **Standalone** | Single Redis endpoint; reconnects to same host, with timeouts and pool/connection limits |
| **Sentinel** | Logical master name and Sentinel list; discovers new primary upon failover |
| **Cluster** | Cluster-aware client, updates slot map, handles redirects/topology |
| **Replica reads** | Read preferences and stale limits; never pick replicas merely for proximity if fresh revisions are required |

**Never configure standalone against one primary address** when infrastructure uses Sentinel/Cluster and switches nodes on failover. With Spring Cache `@Cacheable`, cache error policy depends on the cache manager and error handlers; the annotation **does not guarantee failover transparency, distributed single-flight, or version fences**.

## 21. Inspecting Redis State via Read-Only Commands

During an incident, begin with **observation commands** rather than mutating production topology/data before diagnosing root cause.

```redis
PING
ROLE
INFO server
INFO replication
INFO persistence
INFO stats
INFO memory
INFO clients
INFO commandstats
```

Commands must target the **right node/endpoint** per configuration. Not all commands are permitted by ACLs in every environment. Meanings:

| Command | What It Checks |
| --- | --- |
| `PING` | Whether the node replies to basic commands over the current connection |
| `ROLE` | Primary/replica role and basic replication details |
| `INFO replication` | Role, replica links, offsets/backlog, and sync progress |
| `INFO persistence` | Loading status, RDB/AOF health, persistence timings/statuses |
| `INFO stats` | Server-wide hits/misses, expired/evicted keys, commands, and errors by version |
| `INFO memory` | RAM, fragmentation, eviction pressure |
| `INFO clients` | Client count, blocked clients, connection limits |
| `INFO commandstats` | Counts/CPU time per command category where supported |

In Redis Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

With Sentinel, run observation commands against **Sentinel endpoints**, e.g.:

```redis
SENTINEL masters
SENTINEL replicas mymaster
```

Never fire sample commands blindly at random nodes without understanding topology; specifically, never use role-changing or data-clearing commands as "checks."

### 21.1. Fields to Understand, Not Memorize Rigidly

- `master_link_status`: whether the replica maintains contact with the primary.
- `master_sync_in_progress`: whether background sync is active per node state.
- `master_repl_offset` and replica offset: track progress within the same replication history.
- `repl_backlog_size`, `repl_backlog_active`: backlog size/activity for partial resyncs.
- `rdb_last_bgsave_status` and AOF status: persistence health per current INFO fields.
- `loading`, `used_memory`, `evicted_keys`, `expired_keys`: clues for restores and cold misses.

Exact field names/details vary by **Redis version and role**; some legacy names retain `slave`. Rely on live output and docs for your running version, and never compare raw offsets from **two primaries with different replication histories**.

### 21.2. Why `INFO keyspace_hits` Does Not Equal Application Hit Rate

Redis serves multiple cache regions and internal commands, while Caffeine L1 hits never reach Redis. Thus:

```text
App L1 hit:       generates zero Redis GETs
App L1 miss:
  Redis L2 hit:   may increment Redis keyspace_hits
  Redis L2 miss:  may increment Redis keyspace_misses
```

Redis hit rate does not replace **per-region/endpoint hit rates** or app-side origin load metrics. A freshly restored Redis can show 95% hits while still serving outdated revisions for sensitive keys.

## 22. Dashboards, Alerts, and Recovery Criteria

| Group | Suggested Metrics | Question |
| --- | --- | --- |
| Redis health | `redis_up`, reconnects, command errors | Are nodes and connections genuinely stable? |
| Recovery | `redis_loading`, RDB/AOF status, restore duration | Still loading data? Are disks failing/full? |
| Replication | link state, lag bytes/time, full/partial sync events | Are replicas keeping up, are full syncs recurring? |
| Failover | failover count/duration, role transitions | How long do clients lose service during role switches? |
| Cluster | slot coverage, redirect/error counts | Are critical key ranges reachable? |
| Cache L1/L2 | hit/miss per tier and region | Is it cold in JVMs, Redis, or both? |
| Origin | DB/API query rate, pool wait, p95/p99, errors | Is cache loss causing an origin outage? |
| Freshness | stale age, minRevision rejects, generation mismatches | Are stale or regressed values being served? |
| Fencing | stale fills rejected, floor/version mismatches | Are old loaders blocked properly? |
| Warm-up | hot keys loaded, queue depth, origin quota usage | Is recovery progressing or stuck? |
| User impact | API success/errors, p95/p99, degraded duration | How are users impacted? |

Metric names are **observability suggestions**; not every Redis/Caffeine/Spring Boot setup exports them out of the box. Never attach raw cache keys or user IDs to high-cardinality time-series labels; use cache region, tier, role, app version, and error state.

### 22.1. Three Recovery Durations to Measure Separately

1. **Redis service recovery time:** from failure until endpoints/roles/topology serve commands.
2. **Cache effectiveness recovery time:** from failure until L1/L2 hit rates and DB loads return to targets.
3. **Data correctness recovery time:** from failure until versions/generations/invalidations across tiers satisfy contracts.

These three intervals can diverge widely. An early `PING` success only solves part of the first one.

### 22.2. Cache RTO and RPO

- **RTO (Recovery Time Objective):** target time to restore function/performance after an outage.
- **RPO (Recovery Point Objective):** tolerable loss of written changes during recovery.

Pure caches can tolerate losing **all cache entries** (wide cache RPO) when backed by an origin database, yet still must protect **correctness** and **API RTO**. Never invoke wide cache RPO to excuse serving incorrect business data after failover.

For sessions, token revocations, or critical counters placed in Redis, RPO requirements are far stricter; never lump them under product-cache loss tolerance.

## 23. Safe Recovery Runbook

### Phase A — Confirm Status, Avoid Amplifying Failures

1. Determine whether it is a **Redis restart, lost keyspace, failover, replica resync, or network partition**.
2. Isolate scope: one node, one slot, full cluster, one region, or one client pool?
3. Inspect `ROLE`, `INFO replication/persistence`, client errors, and DB metrics before acting.
4. Shield the database with rate limits, concurrency limits, circuit breakers, and bounded queues.
5. Throttle/pause **background refresh/warm-up** if the origin approaches saturation.

### Phase B — Controlled Infrastructure Recovery

1. Follow topology-specific operational procedures for **standalone/Sentinel/Cluster**.
2. Confirm nodes hold expected roles, replicas are linked, and required slots route properly.
3. Watch RDB/AOF loading, disk IO, RAM, and full syncs before opening heavy traffic.
4. Verify clients reconnect/refresh topology properly and timeouts aren't piling up unbounded.
5. Avoid destructive actions like `FLUSHALL`, `FLUSHDB`, deleting persistence files, or forcing repeated failovers unless approved by runbook.

### Phase C — Cache Recovery and Freshness Control

1. Verify active schemas/generations and which cache regions remain valid.
2. Load the **critical hot set** within origin quotas rather than dumping the whole DB unnecessarily.
3. Verify critical endpoints from origin; never serve stale caches outside contract.
4. Replay/reconcile missed invalidations if using durable outboxes or event logs.
5. Enforce versions/fencing so stale loaders never overwrite fresher values.
6. Ramp traffic or background warming based on p99, remaining origin headroom, and miss ratios.

### Phase D — Confirm Genuine Recovery

1. Are Redis/replicas in the right roles, sync states, and within command error thresholds?
2. Are hot-key read paths serving valid schemas/revisions/generations?
3. Have per-tier hit rates, DB QPS, and API p95/p99 returned to SLO?
4. Have previously offline L1s caught up on invalidations/generations?
5. Are lingering origin loads, retry backlogs, or full syncs still spiking load?
6. Record actual RTO, peak origin load, and root cause for postmortem follow-up.

**A successful runbook ends with the application meeting its contract**, not just "Redis is up."

## 24. Controlled Drills: Restarts, Failover, Resync, Outages

Never test by breaking shared production Redis or wiping another service's data. Use **isolated environments or test namespaces**, traffic replay, and recoverable fault injection.

### 24.1. Restart Without Persistence

```text
Setup:
  Test Redis holds rebuildable cache data.
  Persistence disabled on test instance only.
  Test L1 and DB ready.

Action:
  Restart test Redis without retaining RAM state.

Assert:
  Redis returns with cold keyspace.
  Application separates cache MISS from connection error.
  Origin loaders stay bounded within quota.
  Hot set recovers and API honors degraded policies.
```

### 24.2. Restart with RDB/AOF and TTLs

```text
Setup:
  Key A has long TTL, key B has only 10s TTL.
  Create valid test persistence.

Action:
  Stop test Redis longer than 10 seconds; restart.

Assert:
  Do not expect key B to retain a fresh 10s TTL.
  Expired keys are never treated as valid hits.
  Surviving data matches expected namespace/schema/version.
  Measure restore duration, CPU/disk, and post-recovery misses.
```

### 24.3. Replica Disconnect: Partial and Full Resync

```text
Case partial:
  Briefly disconnect replica during moderate primary writes.
  Backlog configured sufficiently in test.
  Reconnect, observe partial resync and catch-up duration.

Case full:
  Disconnect long enough or create conditions exceeding backlog.
  Reconnect, observe full resync and resource peaks.

Assert:
  Observability distinguishes partial vs. full sync.
  Primary stays within defined SLO.
  Replica reads are never treated as fresh before meeting threshold.
```

Never assume full sync **definitely ran** merely after waiting a few seconds; inspect replication ID/offset/backlog and live topology.

### 24.4. Primary Failover Under Slow Replica

```text
Primary ACKed Redis cache write V43.
Replica hasn't received V43 (still holds V42).
Simulate primary loss and failover in test environment.

Assert:
  Clients recognize new role/topology.
  If cache reverts to V42, app never returns 42
  to requests requiring minRevision 43.
  Origin DB retains proper revision via transaction.
  Cache repairs via valid reload without regression.
```

This is a **fault test of a realistic risk**; never induce real data loss in shared environments or intentionally kill production primaries.

### 24.5. Concurrent Reconnect Across Many Pods

```text
20 pods lose Redis for 30 seconds.
Redis returns; pods begin retrying and warming.

Assert:
  Connection/retry storm stays within configured caps.
  Warm-up does not exhaust DB/API quotas.
  No unbounded queues; expired-deadline requests fail cleanly.
  L2 hit rate recovers and p99 converges.
```

### 24.6. Late Loader After Invalidation

```text
F1 reads DB revision 42, paused right before Redis SET.
Writer COMMITS revision 43 and bumps generation/floor.
Redis restarts/reconnects, F2 loads revision 43.
Resume F1.

Assert:
  F1 does not overwrite 43 with 42 within promised guarantees.
  Rejected late stale fill is recorded in metrics.
```

### 24.7. Caffeine L1 Diverges from Redis L2

```text
App A holds revision 43 in L1.
Post-failover Redis holds revision 42.
App B holds revision 41 in L1.

Assert:
  App A does not downgrade 43 to 42 when repairing L1.
  Requests with minRevision 43 to B never return 41/42.
  Invalidations and generations update/catch up.
```

## 25. Operational and Cost Trade-Offs

| Choice | Benefit | Trade-Off and What to Measure |
| --- | --- | --- |
| No persistence for rebuildable cache | Zero disk write overhead; simpler in some models | Full cold starts; DB/API need recovery capacity |
| RDB | Restores many keys from snapshot | Snapshot may be stale; fork/COW, disk, startup load |
| AOF | Can reduce lost tail changes depending on fsync | Write IO, replay/rewrite, and ops cost |
| Multiple replicas | HA/read throughput, resync/failover options | RAM/network, full syncs, replica lag, and limited write durability |
| Larger replication backlog | Higher chance of partial resync after network drops | Extra memory; size by bytes/s and downtime |
| Replica reads | Spreads read load | Stale reads, read regression; needs watermarks/policies |
| Caffeine L1 before Redis | Cuts network latency/Redis QPS | Per-pod copies, complex invalidation |
| Hot-set warming | Cuts cold misses faster | Recovery origin load; needs quotas and right keys |
| Origin fallback | Keeps partial API alive during Redis outages | Can take down DB if unbounded |
| Strong freshness checks | Blocks stale cache entries | Higher latency, extra validation hops, fail-closed cases |

### 25.1. Compare Beyond Redis RAM vs. Persistence Disk

A TCO evaluation should include:

```text
TotalCost ≈
    Redis compute + memory
  + replication network + disk persistence
  + Redis operations/monitoring
  + DB/API capacity reserve for cache loss
  + outage/recovery cost and SLO impact
```

If Redis restarts are rare yet each one overloads the DB and disrupts critical transactions, **reserve capacity and recovery costs** can outweigh enabling appropriate persistence/replicas. Conversely, heavy AOF for an easily rebuildable cache wastes IO without meaningfully improving service resilience.

## 26. Common Misconceptions

| Misconception | More Accurate Reality |
| --- | --- |
| "Redis responds to `PING`, so cache recovery is done." | Only proves endpoint responds; ignores keyspace, lag, hit rate, and freshness. |
| "Redis restarts always wipe all keys." | Depends on persistence and file state; stale keys or state may remain. |
| "Having RDB/AOF preserves every write." | Loss windows and IO/failure risks still exist per config. |
| "TTLs reset after restart." | Expiration tracks absolute deadline; keys can expire while down. |
| "Replicas always match primary on primary ACK." | Replication is normally async; replicas can lag. |
| "Failover never drops ACKed writes." | Promoted replica may miss final writes. |
| "`WAIT` is a strongly linearizable quorum commit." | Waits on replica stream ACKs; lacks consensus/DB transaction guarantees. |
| "Sentinel quorum means every SET is quorum-committed." | Sentinel quorum covers failure detection/failover coordination, not individual writes. |
| "Disconnected replicas always fetch just the delta on reconnect." | Insufficient backlog/history forces full resync. |
| "Full sync is free when adding a replica." | Consumes RAM, CPU, IO, and network. |
| "Once replica finishes syncing, all L1s become fresh." | Per-JVM Caffeine L1s are not auto-invalidated. |
| "Post-failover Redis always misses if a write was lost." | Can return a **stale cache hit**, often worse than a miss. |
| "Having `maxmemory` removes RAM concerns during recovery." | Restores, replication, and COW spike memory; evictions also drop entries. |
| "If Redis fails, just read from DB." | Cache outages can overload DB capacity and spark retry storms. |
| "Warming the entire database recovers fastest." | Overloads origin, inserts cold keys, and evicts hot keys. |
| "Switching Redis primary makes all requests right." | Requires client routing, version/invalidation, load caps, and app SLOs. |

## 27. Self-Check

**Question 1.** Redis runs without persistence and undergoes a full restart. Why is DB capacity planning needed even if Redis restarts in a second?

**Question 2.** A key with a 60-second TTL is written at 12:00, Redis stops at 12:00:15 and restarts at 12:02. Should the key retain 45 seconds of TTL?

**Question 3.** Redis primary ACKs `V43`, while the replica missed it and still holds `V42`. If the replica promotes after a failure, what might users observe?

**Question 4.** `WAIT 1 200` returns 0. Does this prove the preceding `SET` never ran or rolled back?

**Question 5.** A replica loses network for 30 seconds. What conditions let it partial resync instead of full resync? What units should size the backlog?

**Question 6.** A Redis replica caught up to 43, while App B's Caffeine L1 still holds 42. Does replica resync clear B's L1?

**Question 7.** Restored Redis holds cache key revision 42 while the origin DB is at 43. Does "restore succeeded" prove data correctness?

**Question 8.** With 2,000 requests/s, 60% L1 hit, 90% conditional L2 hit, and two SQL queries per L2 miss, what is normal theoretical DB QPS? What if both L1 and L2 go cold before coalescing?

**Question 9.** Why does a Redis L2 `GET` timeout differ from a successful `GET` returning null? Should both bypass to origin without limits?

**Question 10.** An old loader read revision 42 before a Redis outage. A writer committed revision 43, then the old loader reconnected and `SET` 42. How do you block this bug?

**Question 11.** Why shouldn't you look solely at Redis `keyspace_hits` to declare the application cache recovered?

**Question 12.** When a Redis Cluster shard fails over, what must clients do? Can all slots be assumed to share one atomic transaction?

**Question 13.** Redis reports healthy, yet DB queries/s stay 10x normal and API p99 violates SLO. Can you declare the incident resolved?

**Question 14.** If the origin handles at most 400 queries/s safely while cold caches demand 4,000 queries/s, will growing queues endlessly solve it?

### Suggested Answers

1. Redis can restart with an empty keyspace, sending all misses to origin; quotas, warm-up, fallbacks, and reserve capacity are needed.
2. **No.** The key passed its expiration timestamp while Redis was stopped; restarts do not reset TTL.
3. Users may see `V42` even though the old primary ACKed `V43`; version/freshness policies and origin repair are needed if Redis is a cache.
4. **No.** `SET` may have executed; `WAIT` merely did not reach the requested replica ACK count before timeout.
5. The primary must retain compatible replication ID/offset history and adequate backlog; size in **bytes/sec × outage duration** with headroom.
6. **No.** Each JVM's L1 requires its own invalidation/catch-up or version validation.
7. **No.** Persistence restores Redis file/stream state without verifying the latest database state.
8. Normal: `2,000 × 0.40 × 0.10 × 2 = 160 SQL/s`. Both tiers cold: `2,000 × 2 = 4,000 SQL/s` in an idealized model.
9. Timeouts are connection failures/unknown execution states; nulls are valid misses; both fallback paths need quotas and clear error policies.
10. Use revision/generation floors and atomic conditional publishing to block stale fills; not just `SET NX` or TTLs.
11. Redis misses Caffeine L1 hits, mixes namespaces, and hits never prove right revisions; measure per-tier, origin, API, and freshness metrics.
12. Use Cluster-aware clients updating topology/redirects; Redis Cluster never creates arbitrary atomic transactions across shards.
13. **No.** Application recovery requires meeting hit-rate, origin-load, p99/error, and consistency contracts.
14. **No.** Queues merely accumulate work when arrival rate exceeds service rate; admission/quotas, coalescing, fallbacks/degradation, or added capacity are required.

## 28. Pre-Production Checklist

- [ ] Identified whether Redis is a **rebuildable cache** or holds critical unrecoverable state.
- [ ] Know real topology: standalone, Sentinel, Cluster; primary/replicas and read routing.
- [ ] Selected RDB/AOF and fsync per RPO/RTO, IO/RAM costs, and origin rebuild capacity.
- [ ] Tested restarts with persistence on/off; verified TTLs and schemas/generations post-restore.
- [ ] Monitored offsets/backlogs, link status, full/partial resyncs, and replica lag.
- [ ] Never treated `WAIT`/replication ACKs as consensus transactions with the database.
- [ ] Clients resolve correct primaries/slots post-failover with bounded timeouts/retries.
- [ ] Caffeine L1 and Redis L2 enforce invalidation/version/catch-up policies.
- [ ] Critical requests enforce minRevision/authoritative reads where read-your-writes applies.
- [ ] Late-completing loaders after restarts cannot regress revisions/generations.
- [ ] Origin fallbacks enforce single-flight, concurrency/rate limits, bounded queues, and deadlines.
- [ ] Hot-set warm-up runs within quotas rather than loading indiscriminately.
- [ ] Readiness/liveness designed around SLOs and cache state; no infinite restart loops.
- [ ] Dashboards separate **service recovery**, **hit-rate recovery**, and **correctness recovery**.
- [ ] Rehearsed failover, replica lag, full syncs, network partitions, and concurrent reconnects.
- [ ] Runbooks avoid `FLUSHALL`/destructive production commands for diagnostics.
- [ ] Documented costs of replicas, persistence, DB reserves, and recovery times.

**Conclusion:** In **DATA_CACHING**, distributed Redis dramatically lowers latency and origin load, yet **restarts, restores, replica resynchronizations, and failovers carry distinct operational impacts**. RDB/AOF determine keyspace recovery and IO cost; PSYNC/backlogs govern partial vs. full syncs; async replication means replicas can lag and failovers can surface stale values. Thus a production strategy must pair **client topology awareness, sound TTL/invalidation, version/fencing, origin load caps, hot-set warm-ups, metrics, and failure drills**. Only when Redis is back *and* cached data honors its contract, APIs meet SLOs, and the database stays healthy can recovery truly be called complete.
