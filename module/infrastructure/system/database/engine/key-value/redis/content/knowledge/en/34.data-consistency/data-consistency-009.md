# Reconciliation, Cache Rebuilding, and Recovery After Data Loss

## 1. Objectives and Context

A system may use Redis to accelerate product reads, store login sessions with TTLs, compute leaderboards with Sorted Sets, or process work via Streams. After a Redis restart, full node/volume loss, accidental key deletion, data-structure changes, application deployments, or delayed sync events, operators must answer three questions:

1. **Where does Redis currently differ from the trustworthy data source?** This is the *reconciliation* problem.
2. **Can the lost or incorrect cache portion be regenerated while keeping the service running?** This is the *cache rebuild/repopulation* problem.
3. **If the data truly exists nowhere else, to what point in time can it be recovered and how much is lost?** This is the *recovery after data loss* problem.

This lesson belongs to the **Data Consistency** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. It draws on Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, RDB/AOF persistence, replication, Redis Cluster, cache-aside, Java clients, and monitoring. The emphasis is tying data correctness to evidence-backed operational procedures rather than blindly running a cache-filling script.

After this lesson, learners can:

- Classify Redis data by regenerability, identifying source of truth, RPO, RTO, and acceptable staleness.
- Design reconciliation checks detecting **missing keys, wrong values, stale versions, abnormal TTLs, orphan keys, drifted indexes, and incorrect Streams state**.
- Choose among sampling, full, event-driven, bucketed, and snapshot-based reconciliation suited to data volume.
- Rebuild caches using batching, snapshot/CDC, version checks, rate limiting, warmup, and key generation cutovers.
- Prevent stale readers or old events from overwriting new caches during a rebuild.
- Recover after Redis data loss via RDB/AOF, replicas, backups, and event-source replay when feasible; recognize unrecoverable limits.
- Write runbooks for verification, execution, validation, rollback, and handoff for Java systems using Redis.

## 2. First Identify What Role Redis Is Playing

**Not all data inside Redis is a cache.** Rebuildability depends on whether a more trustworthy data source exists elsewhere.

| Data category | Redis example | Authoritative source | Rebuildable? | On data loss |
|---|---|---|---|---|
| Read cache (derived cache) | `product:{42}:detail`, `user:{9}:profile` | Primary SQL/NoSQL, origin API | Usually yes | Delete/version-mark and reload while avoiding DB query storms |
| Derived indexes/aggregations | Category Sets, top-product Sorted Sets | DB + versioned computation rules | Yes if inputs are complete | Full or incremental recomputation; verify completeness |
| Negative cache | `NOT_FOUND` marker with TTL | DB with create/delete semantics | Yes | Never let stale markers mask new records |
| Local cache + Redis | JVM Caffeine/L1 + Redis/L2 | DB | Yes, across multiple tiers | Must update/invalidate **all** involved tiers |
| Sessions / tokens | Session String/Hash, TTL | Depends on auth architecture | Depends | May force re-login; never fabricate lost sessions |
| Rate limits / counters | `INCR`, TTL, sliding windows | Redis or event logs | Depends | Cannot reconstruct exact counts without reliable history |
| Streams / queues | `XADD`, consumer groups, pending | Streams may be the sole source | Depends | Can lose messages, ACK/pending state, and order; needs backups/external replay |
| Data where Redis is source of truth | Sorted Set/Hash with no DB counterpart | Redis + persistence/backups | Cannot auto-regenerate from DB | Must restore to a real recovery point or accept loss within RPO |

Define *source of truth* per **data unit**, not per technology. If `product:42` is derived from a SQL row, SQL is the source of truth. If a job was ever recorded only via `XADD` into Redis Streams and exists in no other log or outbox, Streams is authoritative for that job.

Never indiscriminately run "rebuild from DB" across every Redis namespace. Doing so can wipe consumer group states, reset rate limits, drop active sessions, or mask message-loss incidents.

### 2.1. Targets to Record Before an Incident

- **RTO (Recovery Time Objective)**: maximum time from service impact until stable service resumes.
- **RPO (Recovery Point Objective)**: acceptable data loss, measured in time or acknowledged records/events.
- **Staleness budget**: after DB commit, how long the cache may lag at most.
- **Coverage**: percentage of entities that must reside in cache—not necessarily 100% if cache-aside loads lazily.
- **Cache warmup SLO**: acceptable duration and load budget when prewarming popular keys.
- **Reconciliation confidence**: full audit vs. sampling; what conclusions the results support.

For example, product description caches can tolerate misses and tens of seconds to rewarm. However, inventory and payment amounts must be confirmed at the authoritative transactional system: a freshly rebuilt cache is not proof sufficient to confirm payment.

## 3. Reference Model and Pre-Incident State

Suppose `catalog-api` (Spring Boot + Lettuce) uses PostgreSQL as primary DB and Redis Cluster as cache, with table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    price NUMERIC(18, 2) NOT NULL,
    category_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

Application keys:

| Redis key | Type | Contents | Reconciliation source |
|---|---|---|---|
| `product:{42}:detail` | Hash | `version`, `payload`, 300-second TTL | `products.id=42` |
| `category:8:active-ids` | Set | Active product IDs in category 8 | DB query by category/active |
| `category:8:top-sales` | Sorted Set | Member IDs and sales scores | Aggregation table/pipeline with defined window |
| `product:{42}:not-found` | String | Not-found marker, 15-second TTL | Existence status in DB |
| `cache:product:active-generation` | String | Name of currently active data generation | Cutover runbook / application |
| `jobs:thumbnail` | Stream | Thumbnail creation events | Must check whether replay source exists outside Streams |

In this example, `product:detail` is a derived copy. Meanwhile `jobs:thumbnail` can be regenerated only if events are stored elsewhere; you cannot deduce full message order, ACK status, or pending entries from product rows.

### 3.1. Three Distinct States to Separate

1. **Cache missing keys while DB is accurate**: expected cache miss; reload in a controlled manner.
2. **Cache has keys holding wrong or stale data**: verify versions/values and selectively invalidate.
3. **Both Redis and source of truth lack data**: switch to recovery, locate backups or replay logs; you cannot "rebuild" accurately out of thin air.

For a key with a 60-second TTL, "absent in Redis" can be **compliant with cache policy**, not drift. For a Stream designed to retain messages for 7 days, losing unprocessed messages can be severe even if `XLEN` looks large.

## 4. Causes of Data Drift

They fall into five categories:

| Category | Scenario | Common symptoms |
|---|---|---|
| Missed invalidation | DB commits while Redis `DEL` times out, process crashes, outbox/CDC stalls | Cache version trails DB; event backlog |
| Stale overwrite | Cache-missing reader reads old DB, writer commits + DELs, reader SETs afterward | Redis gets stale copy even though invalidation ran |
| Asynchrony / ordering skew | DB read replica lag; update event v2 arrives after v3 | Out-of-order events, version regression if unguarded |
| Infrastructure failure | Redis restarts without persistence, disk error, failover loses unreplicated writes, AZ/volume loss | Mass key loss, RDB/AOF corruption, replication lag |
| Logic / deployment bug | Schema/serializer change, key-naming change, wrong TTL, `DEL` pattern bug, wrong shard write | Deserialization errors, orphan keys, unsynced indexes |

Another failure is **partial rebuild**: repopulation halts midway yet dashboards show only total key counts, creating an illusion of full recovery. Track progress by explicit data ranges and watermarks.

Another noteworthy bug is **split responsibility**: Java backend A updates Redis while batch job B mutates the DB directly, bypassing invalidation. Periodic reconciliation catches the symptoms, but the drifting writer must be fixed to prevent recurrence.

## 5. Reconciliation Depth: Presence, Version, Content, TTL, and Relationships

Checking `EXISTS product:42` only answers whether the key is there. It **does not prove** the cache matches the DB.

| Level | What to compare | Notes |
|---|---|---|
| Presence | Key present/absent vs. policy | TTL can make missing keys valid |
| Version | `cache.version` vs. `DB.version` | Versions must advance per DB rules, never reset arbitrarily |
| Value | Normalized fields/JSON, business fields, hashes/checksums | Avoid byte-for-byte comparison if serialization alters field order |
| TTL | Current TTL, properly expiring, negative markers | Soon-to-expire TTL is not necessarily wrong |
| Relationships | Set index holds valid IDs, Sorted Set scores accurate, cross-entity keys | Requires bidirectional checks, not just looking for missing IDs |
| Events / state | Stream entries, consumer groups, pending/ACK, event versions | Comparing entry counts alone never proves no jobs were lost |
| Point in time | DB snapshot/watermark vs. Redis state | Actively written systems naturally create transient divergence |

### 5.1. Canonicalizing Contents Before Comparing

JSON reconciliation should check only fields meaningful to the cache contract—e.g. `id, price, active, version`. Fields like serialization timestamp, key order, or tracing metadata may differ without indicating drift.

For Sorted Sets, scores may be computed per business rules; define **time windows, rounding, algorithm version**, and source inputs. For intentionally approximate metrics, small score deltas may be valid within approved tolerances.

### 5.2. Version Is Conditional Evidence

DB versions must increment inside **the transaction mutating the data itself**. If a batch job modifies rows without bumping `version`, the cache can match `DB.version` while holding stale fields. If an object is deleted and recreated with the same ID and version resetting to 1, naive version checks suffer ABA bugs; use generations, tombstones, or sequences monotonic across the ID's lifetime.

Do not rely solely on an application machine's `updated_at` as a version, since clocks drift across hosts and updates can share timestamps. DB version numbers, sequences, and log commit positions are far more reliable signals when designed properly.

## 6. Reconciling While the System Continues Receiving Writes

A **full DB scan** and a **full Redis scan** running at different instants do not automatically form a consistent snapshot.

Example:

```text
10:00:00 DB has product 42 version 7
10:00:01 Reconciliation job reads DB -> v7
10:00:02 API commits DB -> v8, invalidates Redis
10:00:03 Reconciliation job reads Redis -> MISS
```

You cannot conclude Redis was broken merely by comparing DB v7 from 10:00:01 against a Redis miss after the update. Define **what is permitted to change during the check window**.

Three approaches:

1. **Online sampling**: read a small batch of IDs and compare versions/values over a short interval; tolerate brief false positives from concurrent writes and re-verify after a short delay.
2. **Watermarked snapshot**: pin a consistent DB snapshot paired with a change feed carrying explicit starting offsets; evaluate cache state relative to that watermark rather than arbitrary wall-clock times.
3. **Quiesce or maintenance window**: pause a write/apply tier when business allows; audit fully on steady state and then resume.

In large continuously running systems, snapshot + CDC/outbox usually beats holding long-lived DB snapshot transactions or attempting an unplanned "stop the world."

### 6.1. Sample-Based Reconciliation

Sample randomly or stratified by tenant/category/hot keys, prioritizing:

- Keys with high hit rates or high business impact if wrong.
- Products recently updated, deleted, or created.
- Keys populated from DB replicas experiencing lag.
- Keys recently affected by Redis failover or eviction.
- Records using a new schema or serializer.

Workflow: read DB primary or defined snapshot, get version → read Redis → classify drift → re-verify if concurrent writers may have intervened → emit metrics/tickets. Every "mismatch" report should record a protected ID, versions, and comparison timestamp.

### 6.2. Full / Bucketed Reconciliation

When checking millions of keys, partition by ID range, tenant, or hash bucket. For each bucket, compute:

- Total DB entities **eligible for caching** (not necessarily equal to expected cache count in lazy cache-aside).
- Redis keys found, stale keys, and extra/invalid keys.
- Payload parse errors and TTL policy violations.
- Normalized checksums/hashes when both sides observe the exact same entity set and watermark.

A quick aggregate checksum flags suspect buckets, though it does not prove every individual object is right if collisions occur or key sets differ. Once divergence is flagged, **drill down** to specific IDs.

### 6.3. Do Not Use Redis `SCAN` as an Atomic Snapshot

Redis `SCAN` is an incremental iterator. As the keyspace mutates, a key can be returned multiple times; guarantees on what appears when keys are added/deleted concurrently are also bounded. `COUNT` is a hint, not an exact return size. Never run `KEYS *` on large production Redis for bulk reconciliation.

Illustrative example strictly for exploring a namespace in an authorized environment:

```bash
# Connect over protected TLS using a read-only identity.
redis-cli -h redis-a.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt --user audit_ro --askpass \
  --scan --pattern 'product:*'
```

`--scan` here iterates only the keyspace on the connected endpoint. In Redis Cluster, you must **scan every master/shard** to observe the full keyspace, handling duplicates, slot migrations/resharding, and mutations between scans. Never infer cluster-wide keys from one node.

Accurate large-scale reconciliation typically drives from the DB ID list or change log and looks up the corresponding Redis keys with bounded concurrency, paired with separate controlled scans for **orphan keys**.

## 7. Bidirectional Reconciliation: DB → Redis and Redis → DB

### 7.1. DB → Redis: Valid Cache Miss or Stale Data?

For each DB entity:

1. Determine whether it is **required** to be in Redis. In pure cache-aside, an absent key may be normal.
2. If present, compare version and normalized fields.
3. If cache has `version < DB.version`, record staleness. If Redis reports `version > DB.version`, investigate lagging DB replicas, DB rollbacks, wrong version sources, or erroneous write events.
4. Check TTL per cache type. Missing TTLs in a TTL-mandated namespace indicate memory leaks / prolonged staleness.
5. Do not auto-repair every mismatch inside the read-only audit job without a runbook, as that destroys evidence and can introduce extra races.

### 7.2. Redis → DB: Orphan Keys, Deleted Entities, Broken Indexes

Across the Redis key set:

- IDs in a Set already deleted from the DB or no longer belonging to that category.
- Sorted Sets holding stale scores or members no longer qualifying.
- Negative markers existing after the DB created the record.
- Values that parse yet use an outdated schema version.
- Keys from an older generation that should have expired.
- Keys containing another tenant's data due to missing tenant scope in key naming.

Extra keys whose TTL simply has not expired in a bounded-staleness namespace may be acceptable. When mandatory post-delete invalidation is specified, orphan keys are violations to remediate.

### 7.3. Reconciliation Outcomes Should Use Explicit Reason Codes

Example enum:

```text
MATCH
EXPECTED_MISS
MISSING_REQUIRED
STALE_VERSION
VALUE_MISMATCH
TTL_POLICY_VIOLATION
ORPHAN_KEY
INDEX_MEMBERSHIP_MISMATCH
SERIALIZATION_ERROR
INDETERMINATE_DUE_TO_CONCURRENT_WRITE
SOURCE_UNAVAILABLE
```

Use `INDETERMINATE` when concurrency prevents a conclusion instead of logging false-positive mismatches. Never lump DB-unreadable errors and cache-corruption errors into one number.

## 8. Planning a Safe Cache Rebuild

Before repopulating, answer precisely:

| Question | Action |
|---|---|
| Is a full rebuild necessary? | Reconcile to isolate broken keys, namespaces, partitions, or generations |
| How much extra QPS can the DB sustain? | Throttle batches/concurrency, monitor DB p99, protect the source of truth |
| Which subset needs warming first? | Prioritize hot keys, critical tenants, and strict-SLO APIs |
| Are writers/CDC actively updating? | Define versions, watermarks, and stale-event guards |
| Is RAM/disk sufficient? | Check `maxmemory`, eviction, fragmentation, and persistence rewrites |
| Do cache keys have TTLs? | Define TTL, jitter, negative TTL, and old-generation cleanup |
| Are multiple cache tiers present? | Inventory Redis, in-JVM caches, CDNs, and API gateways |
| Are rebuilds side-effect-free? | Restrict write permissions; never mutate DB unless business requires |
| What if it crashes mid-run? | Checkpoint cursor, enforce idempotency, support resume and abort |
| How to accept / sign off? | SLOs, sample checksums/versions, Redis health, DB load, and user errors |

**Prefer targeted repair** when only a subset of IDs is corrupted. A full rebuild can trigger millions of misses and flood the DB while most keys are already healthy.

### 8.1. Costs Go Beyond Key Count

A product detail might be 2 KiB yet come with multiple indexes and child objects. Holding two generations simultaneously requires memory headroom for **both old and new generations**, fragmentation, AOF rewrites, replication buffers, and snapshotting.

In Redis Cluster, keys distribute by hash slot; putting one fixed hash tag across **the entire dataset** creates a hot shard. Use entity-scoped hash tags only when grouping keys for **one** entity in the same slot—never put every product under `{all-products}`.

### 8.2. Idempotent Rebuilds

If a worker crashes after writing 40,000 of 100,000 IDs, restarting must not duplicate data or regress versions. Store checkpoints durably and enforce replay semantics:

- Detail cache: version-checked `SET/HSET` with TTL produces identical results on same-version retries.
- Set index: `SADD` is idempotent per member, **but never removes old members**; rebuild the full Set or apply matching remove events.
- Sorted Set: `ZADD` updates scores, yet removed members must be purged; track calculation epoch/version.
- Streams: `XADD` is **not idempotent** if auto-generating IDs; replay needs business event IDs/dedup and designed semantics.
- Counters: `INCR` adds again and is not idempotent; recompute from source or use deduplicated workflows.

## 9. Two Rebuild Strategies: On-Demand or Controlled Batch

### 9.1. On-Demand via Cache-Aside

Simple approach for derived caches:

```text
Redis miss
    |
    v
DB primary / trustworthy source -> payload + version
    |
    v
Populate cache (TTL, version check)
    |
    v
Return response
```

Pros: loads only keys users actually request; avoids scanning the whole DB. Cons: if vast numbers of keys vanish together, concurrent misses trigger a **cache stampede**, spiking API p99 or overloading the DB.

Combine per-key singleflight, concurrency caps, timeouts/backpressure, and proper fallbacks. TTL jitter prevents keys from expiring simultaneously; it does not prevent total cache loss after a failover.

### 9.2. Batch Warmup

Proactively preloads an anticipated set of keys:

1. Read IDs from DB via keyset pagination rather than unbounded high-`OFFSET` scans.
2. Fetch payloads and versions under rate limits; cap worker count and DB QPS.
3. Write to Redis via bounded pipelines with TTL/jitter and verify replies; **pipelines are not cross-DB/Redis transactions**.
4. Checkpoint cursor/processed count and log per-ID errors for retry.
5. Throttle or pause when DB latency, Redis memory, network, or error rates breach thresholds.
6. Prioritize hot keys or high-priority tenants before colder data.

Example keyset query:

```sql
SELECT id, name, price, category_id, active, version
FROM products
WHERE id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
```

If the DB keeps receiving updates or inserts, ID-based keyset scans **do not form a consistent snapshot**: rows below the cursor that get modified are not revisited, and newly inserted rows may or may not appear. Pair with a watermark + replay of in-flight changes, or adopt a measured eventual-consistency target.

On large systems, warmup queries should hit a dedicated readable resource with sufficient capacity, provided that resource meets freshness needs. If a read replica lags, warmup loads stale copies; consider version fences or primary verification.

## 10. Switching Cache Generations to Avoid Exposing Half-Built State

When changing serialization formats, key layouts, or indexes wholesale, build a **shadow generation** before routing user reads to it.

Example:

```text
Currently serving generation: gen17
    product:gen17:{42}:detail
    product:gen17:{43}:detail

Preparing generation: gen18
    product:gen18:{42}:detail
    product:gen18:{43}:detail

Read pointer:
    cache:product:active-generation = gen17
```

Flow:

```text
App GET active generation => gen17
             |
           Reads
             |
           gen17

Rebuild worker ---> DB snapshot --> batch write gen18
                           |
                     replay change events
                           |
                    reconcile gen18
                           |
                      GO/NO-GO
                           |
                SET active-generation gen18
                           |
             app reads gen18 (already warmed)
```

**Pros:** users never observe a half-populated namespace; flipping one pointer key in Redis is atomic **for that pointer key itself**. It also keeps the old generation around briefly for analysis or conditional recovery.

**Limitations to design for:**

- If each JVM caches the pointer too long, some clients read `gen17` while others read `gen18`. For fast cutover, push pointer updates explicitly, invalidate local caches, or use short pointer TTLs while measuring staleness.
- A pointer stored only in Redis can be lost or rolled back on failover due to async replication; store desired generation in a reliable configuration store and reconcile.
- Pointer switches are not atomic with SQL commits or CDC consumers. Reach the watermark/replay barrier before cutover, or accept a bounded stale window.
- Coexisting `gen17` and `gen18` nearly doubles memory for overlapping data; size eviction, AOF/RDB, and headroom beforehand.
- Never delete `gen17` instantly. Wait until all clients adopt the new pointer, in-flight requests finish, and follow safe TTL/garbage-collection policies.
- **Do not blindly roll back to `gen17`** if it holds stale data beyond contract or an incompatible schema. Rollbacks must assess replay and data correctness.

### 10.1. When Is Generation Switching Appropriate?

Use it when changing cache schemas, index-building logic, or reloading massive datasets where partial states are unacceptable. For cache-aside with just a few stale keys, targeted invalidation is simpler and far more memory-efficient.

Generations also do not replace version checks. While building `gen18`, stale readers/CDC could still write lower-version payloads into `gen18` unless writers enforce ordering rules.

## 11. Snapshot + CDC/Outbox: Rebuilding Without Dropping Changes

Suppose the DB takes writes throughout a 20-minute rebuild. Sequentially scanning every row and flipping the pointer leaves entries read in minute 1 stale by cutover.

A proper procedure aligns a **consistent point** between the snapshot and the change stream:

1. Configure snapshotting and change capture with **properly linked offsets/watermarks** per your DB/CDC tooling; never estimate using arbitrary timestamps.
2. Populate the new generation from the snapshot at that watermark.
3. Capture **every committed change** after the watermark—creates, updates, deletes, and secondary-index changes.
4. Replay into the new generation in defined order/version with deduplication, never letting old events overwrite newer ones.
5. Catch up event lag within threshold and run controlled reconciliation.
6. Cut over once acceptance gates pass; keep applying ongoing events to the newly active generation.
7. After cutover, watch event lag and verify fresh mutations invalidate/apply properly.

Illustrative architecture:

```text
           +--------------------+
           | DB primary         |
           +--------------------+
               |          |
        snapshot at S      | commit log / outbox / CDC
               |          |
               v          v
       Batch backfill   Durable change feed
               |          |
               v          v
       gen18 populate <- version-aware replay
               |
         validate at W
               |
        promote generation
               |
       application reads gen18
```

**The hardest requirement is zero gap** between the snapshot and where change-log reading begins. Manually reading tables at 10:00 and turning on CDC at 10:05 misses commits between 10:00 and 10:05, leaving `gen18` wrong. Use the connector's coordinated snapshot / incremental-snapshot offsets or a well-designed DB transaction/outbox protocol.

Long-running `REPEATABLE READ` DB snapshots can pin resources and disrupt DB maintenance; never assume they are universally safe. For large workloads, coordinate with DBAs and CDC architecture.

### 11.1. Stale Events and Deletes

`ProductChanged(id=42, version=20)` can arrive after version 21. If a consumer writes v20 into Redis without checking versions, the new generation regresses.

For deletes, represent **non-existence** (tombstones) with versions. Using only `DEL` discards the version, allowing stale events to resurrect deleted records.

Simple protocol:

- On UPSERT v21: write data and version 21 if not lower than existing version/fence.
- On DELETE v22: write tombstone or fence v22 to reject late UPSERT v21.
- On recreation: new version/generation must exceed v22; never reset IDs carelessly.
- Retain and garbage-collect tombstones according to **maximum replay duration**. Expiring too early lets stale events resurrect records.

### 11.2. Event Delivery Is Not Automatically Exactly-Once

Outbox/CDC and message brokers often redeliver. Consumers must be idempotent by event ID and version. Short-TTL Redis dedup keys are insufficient if messages replay after TTL expiry; retain dedup state or enforce meaningful business version checks longer.

Measure oldest pending event, CDC lag, retry rate, DLQ counts, and stale-version rejections. Without knowing applied offsets, you cannot claim `gen18` reflects all updates.

## 12. Safe Redis Updates Using Version Checks

A loader reading DB version 10 can finish slower than a loader reading version 11. Using raw `HSET`, the late v10 loader overwrites v11.

Per key, Lua can perform atomic version compare-and-set in Redis. Example for **a key on a single shard** with Lua-safe integer versions:

```lua
-- KEYS[1] = product:gen18:{42}:detail
-- ARGV[1] = loadedVersion
-- ARGV[2] = payload
-- ARGV[3] = ttlMilliseconds
local incoming = tonumber(ARGV[1])
local existing = redis.call('HGET', KEYS[1], 'version')

if existing and tonumber(existing) > incoming then
    return 0
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
```

This script prevents **a lower version from overwriting a higher version present in the same key**. It is **not enough** if an invalidation deleted the key after DB commit: a stale loader that read earlier can repopulate after deletion because Redis no longer holds a version to compare.

For stronger guarantees, use a separate **fence/tombstone key** storing the minimum published version apart from the cache value. Place `product:gen18:{42}:detail` and `product:gen18:{42}:fence` under the `{42}` hash tag if Lua touches both in Redis Cluster. After commit, writers publish the fence/version and invalidate in one script; loaders reject DB copies older than the fence. Note that a window still exists between DB commit and fence publication if events run asynchronously or fail.

**Technical caveats:**

- Lua numbers follow the runtime's numeric representation; for very large versions, use precision-safe comparisons rather than naive `tonumber`.
- Redis Lua scripts are atomic on the server/slot, **not** atomic with DB transactions.
- Never read a lagging DB replica assuming a Redis miss guarantees fresh DB data.
- If a Redis failover drops an unreplicated fence, replay/reconcile from durable storage; never rely solely on Redis replication to promise zero loss.

## 13. Rebuilding Data Types Beyond Strings and Hashes

### 13.1. Sets as Secondary Indexes

Suppose Redis Set `category:8:active-ids` holds all active product IDs in category 8.

Rebuilding by running `SADD` per ID only **adds** members and fails to purge deactivated IDs. Two options exist:

- **Rebuild the entire Set into a temp key / new generation**, then cut over under a unified protocol.
- **Incremental updates**, running `SREM` on 8 and `SADD` on 9 when a product moves categories, paired with event versions/ordering.

If a Set serves critical queries, verify both **missing members** and **extra members** against the DB snapshot at the same watermark.

### 13.2. Sorted Sets and Scores

For sales leaderboard `category:8:top-sales`, scores come from a calculation. Confirm:

- Is the score cumulative or a 7-day rolling window?
- Is the origin paid orders or click events?
- Can duplicate events double-count scores?
- How do refunds or canceled orders affect scores?
- Scores are floating-point; how are normalization, precision, and tie-breaking handled?

Never replay via `ZINCRBY` from scratch without deduplication; duplicate replays double totals. Safer choices compute scores at the source and issue `ZADD score member` by version/window, or keep an event ledger keyed by event ID.

### 13.3. Negative Caches and Tombstones

Negative caches use short TTLs to cut DB load for non-existent entities. Once new data is created, invalidate the marker and block stale readers from re-writing `NOT_FOUND`; use versions/generations where needed.

Tombstones serve to **prevent resurrecting deleted records**, a different purpose from plain negative caching. Never expire tombstones alongside cache values if older events can still replay.

### 13.4. Streams, Consumer Groups, and Pending Entries

Redis Streams combine `XADD` entry IDs, consumer groups, Pending Entries Lists (PEL), and ACKs. You cannot treat a Stream like an "event cache list," run `FLUSHDB`, recreate groups, and keep previous semantics.

When recovering Streams:

1. Determine whether events exist outside Redis: DB outbox, broker log, or audit ledger.
2. If so, identify event IDs, ordering, retention bounds, and durably stored consumer checkpoints.
3. If restoring from RDB/AOF, check entries, groups, consumers, PEL, and processed offsets; completeness depends **strictly on the backup and capture time**.
4. When replaying events from external sources, deduplicate by business event ID, since new Stream IDs do not match old work IDs.
5. Never auto-ACK messages merely because they appeared in a cache; confirm business outputs committed.
6. Process old consumer pending messages via claim/retry workflows matching worker idempotency.

**If events exist nowhere else and no backup holds them, Redis cannot recreate lost entries.** That is real data loss requiring impact and RPO assessment.

### 13.5. Sessions and Rate Limits

After losing Redis sessions, depending on architecture, you may force re-authentication, recover from a durable session store, or invalidate tokens. Never reconstruct sessions solely from user records, because sessions also hold expirations, logout states, and security metadata.

If rate-limit counters lack prior request logs, the exact counting window cannot be reconstructed. Apply an approved fail-open/fail-closed policy when Redis is unavailable; never reset counters and claim zero security impact.

## 14. Controlling Load and Cache Stampedes During Recovery

Losing millions of Redis keys can send every incoming request straight to the origin DB simultaneously.

```text
Redis loses cache
      |
      v
10,000 requests/sec -> MISS
      |
      +--> concurrently query DB for hot key
      |
      +--> DB CPU / connection pool saturates
      |
      +--> application timeouts
      |
      +--> unbounded retries -> amplify load further
```

Multi-layered mitigations:

| Technique | Benefit | Limitation |
|---|---|---|
| Per-key singleflight | Coalesces concurrent loads for a key inside one JVM | Does not coordinate across multiple Java instances |
| Per-key lease/lock | Limits loaders across processes | Lock TTL, crashes, stale holders; needs fencing where required |
| Warmup rate limiting | Protects DB/Redis within QPS budgets | Extends total warmup time |
| TTL jitter | Spreads expirations apart | Does not help when entire cache is lost |
| Stale-while-revalidate | Lowers p99 when stale copies remain usable | Business must permit serving stale data |
| Admission control | Caches only hot keys, avoids loading rarely used data | Requires accurate access-frequency signals |
| Bounded retry/backoff | Curbs retry storms on Redis/DB errors | Returns controlled errors instead of waiting forever |
| Circuit breaker / bulkhead | Isolates overloaded DB/cache | Needs accurate fallback policies |

With eviction-enabled `maxmemory-policy`, batch-loading too fast can continuously evict hot keys; you "load a lot" yet hit ratio never recovers. Pause or throttle when eviction spikes, Redis latency, or DB p99 cross defined thresholds.

### 14.1. Choosing Warmup Priority

Prioritize by tiers:

1. Keys serving API paths with strict SLOs and no viable fallback.
2. Hot keys identified from protected telemetry.
3. Keys for priority tenants or regions per SLA.
4. Remaining keys in throttled batches, or lazy-loaded via cache-aside on demand.

Avoid "loading 100% of the DB into Redis" if the original design only cached a working subset. Define a **warmup target** using hit ratio, covered request share, load duration, and origin load.

## 15. Recovery Plan When Redis Actually Loses Data

When Redis holds source-of-truth data or rebuilding from a DB does not suffice, switch to **data recovery**. Procedure:

1. **Contain the blast radius:** stop erroneous deletes or broken automation, identify affected clusters/namespaces, and preserve evidence from being overwritten if needed.
2. **Inventory recovery sources:** surviving nodes, replicas, RDB, AOF, off-cluster backups, storage snapshots, DB outboxes, external event logs.
3. **Pick a real recovery point:** backup/file timestamps, LSN/offsets, retention, ACKed-but-unpersisted writes; calculate achievable RPO.
4. **Trial-restore in an isolated environment:** keep original artifacts intact; check size/format, Redis version, file permissions, load state, representative key counts, TTLs, and business validity.
5. **Scope the restore:** entire instance, one shard, one namespace, or restoring snapshot into a new cluster; avoid overwriting newer valid data.
6. **Reintegrate deltas:** if replaying/backfilling events, handle duplicates, deletes, ordering, and versions.
7. **Shift traffic safely:** health checks, Java client reconnects / Cluster topology refresh, DB protection during cold cache.
8. **Measure outcomes:** actual RTO, actual RPO, missing keys, Streams state, impacted jobs, and escalation criteria for business owners.

### 15.1. RDB and AOF

- **RDB** contains a point-in-time data snapshot; changes after the snapshot may be absent from the backup file.
- **AOF** records write commands for recovery per `fsync` policy and file state; it can still lack unflushed/non-durable operations at crash time.
- **Replication** is typically asynchronous; replicas do not necessarily hold every write acknowledged by the primary.
- **Off-cluster backups** guard against correlated failure-domain loss or accidental deletions that replicated downstream.

Never claim AOF `appendfsync everysec` guarantees losing at most one second across **all** failure classes; real exposure depends on OS, filesystem, storage hardware, fsync timing, and recovery mechanics. Verify real RPO and check documentation for your Redis version.

### 15.2. Never Blindly Overwrite Newer Data During Restore

Suppose the DB reached product version 25 while the Redis backup holds cache version 20. Restoring the backup brings back stale caches and causes stale reads; for **derived caches**, the right move may be discarding/marking the old generation and reloading from the current DB. For a Redis Stream with no external source, the old-version backup may be the only surviving source.

Restoring a single Redis node into a live Cluster can conflict with node IDs, slot ownership, or replication state; use topology-supported procedures. Never copy an old node's `nodes.conf` onto a node in another role or arbitrarily attach an old AOF to a live cluster.

### 15.3. Measuring Actual RPO with Evidence

Record sequence or business event IDs in an external log outside Redis, then compare:

- The last write the application **received an ACK for** prior to the incident.
- The last write present in data after restore.
- Lost, duplicated, or incomplete IDs.

If the application retried a non-idempotent write after timeout, an event might have executed once on the server and been sent again. Miscounting from retries differs from persistence data loss; separate them clearly in reports.

## 16. Step-by-Step Runbook for Cache-Loss Incidents

Example scope: **product caches regenerable from PostgreSQL**, Redis Cluster running, yet many keys were lost after a failover.

### Phase A — Identify and Contain Impact

1. Log timestamp, service, AZ/shard, version, namespace, and anomalous key/metric counts.
2. Check Redis Cluster health, replication, memory, persistence, evictions, CPU, and network; check for lost slots or redirect errors.
3. Compare before/after metrics: hit ratio, DB QPS, API p99, error rate, evictions, estimated key count.
4. Confirm DB primary and source data remain intact; sample-read critical IDs.
5. Enable DB protections: warmup throttling, retry/concurrency caps, valid fallbacks.
6. Halt destructive actors if any—such as mis-scoped invalidation jobs or delete scripts.

### Phase B — Classify Failure and Decide

1. Did the cache actually lose keys, or did shard moves / seed nodes block Java client access?
2. Are missing keys consistent with TTL or eviction policies?
3. Is it a new serializer/schema bug, stale version, or DB replication lag?
4. Does any data live exclusively in Redis? If so, route that subset to dedicated recovery.
5. Choose targeted invalidation, on-demand fill, batch warmup, generation rebuild, or restore.

### Phase C — Rebuild

1. Capture aligned watermark/snapshot and change feed if data is actively mutating.
2. Create a new generation namespace if needed, persist config/cursor/checkpoints, and cap QPS.
3. Populate batches; use version-aware CAS/fencing if concurrent writers exist.
4. Apply post-watermark create/update/delete events; monitor backlog and retries.
5. Verify TTLs, negative caches, Set/Sorted Set indexes, and memory policies.
6. Validate sample keys, hot keys, error counts, and drift; cut over only once acceptance criteria pass.

### Phase D — Transition Back to Serving

1. Cut over the pointer or re-enable loaders per runbook.
2. Verify Java apps across instances/zones; confirm local cache tiers and Redis Cluster topology.
3. Monitor p99, cache hits, DB QPS, refill rates, and event lag post-cutover.
4. Retire old generation via approved TTL/GC to avoid memory exhaustion.
5. Document actual RTO, RPO (if any), unrecoverable data, root cause, and preventive actions.

**Stop gate:** if the DB is overloaded, Redis is missing slots, versions in the new generation trail the watermark, outbox backlogs remain high, or critical samples fail, do not cut over merely because key counts look "high enough."

## 17. Java Illustration: Rate-Limited Warmup and Versioned Writes

Near-production Java/Spring pseudocode showing orchestration structure. `putIfVersionNotOlder` is a gateway implemented via Lua/Redis CAS reviewed for your topology and schema.

```java
record ProductRow(
    long id, long version, String name,
    BigDecimal price, long categoryId, boolean active
) {}

record RebuildCursor(long lastId, String generation) {}

void warmupGeneration(String generation, long initialCursor, int pageSize) {
    long cursor = initialCursor;

    while (true) {
        // DB paging; requires snapshot + change-feed replay for completeness under concurrent writes.
        List<ProductRow> page =
            productRepository.fetchByIdAfter(cursor, pageSize);

        if (page.isEmpty()) {
            break;
        }

        for (ProductRow product : page) {
            String cacheKey = "product:" + generation
                    + ":{" + product.id() + "}:detail";

            // Gateway returns FALSE if a newer version already exists.
            boolean accepted = cacheGateway.putIfVersionNotOlder(
                cacheKey,
                product.version(),
                serializeProduct(product),
                ttlWithJitter(Duration.ofMinutes(5))
            );

            metrics.recordCacheWarmupResult(accepted);
            cursor = product.id();
        }

        checkpointStore.save(new RebuildCursor(cursor, generation));
        rateLimiter.acquireForNextBatch();
    }
}
```

**Production prerequisites:**

- Enforce concurrency limits, batch timeouts, cancellation, and retry/backoff for transient errors; log per-ID failures for retry.
- Avoid holding a long SQL transaction across the entire loop. For consistent snapshots, use coordinated snapshot + change-stream tooling; do not equate keyset pagination with snapshots.
- Gateways must compare versions and handle tombstones/invalidations properly; Section 12's Lua CAS addresses only one race class.
- Redis clients must support Cluster/Sentinel and TLS/ACL; keys sharing scripts must share hash tags.
- Persist checkpoints durably so resumes are safe and tied to generation + snapshot/watermark.
- For large records, stream/bound serialization; never pull the entire DB into Java worker RAM.

### 17.1. Handling Keys Being Read by Users During Warmup

If the app reads only `gen17` while workers load `gen18`, `gen18` receives no user read traffic during the build. Writers still mutate the DB, so CDC events must replay into `gen18`. After cutover, remaining misses populate under the new generation.

If the app keeps cache-aside writing `gen17` while workers build `gen18`, clearly specify which events apply to both generations. Never let late events or loaders overwrite v16 with v15 in `gen18`; apply ordering/versioning/fencing consistently.

### 17.2. Protecting Systems from Infinite Retries

Workers failing due to DB timeouts must never fire thousands of retries across instances. Use bounded retries, exponential backoff with jitter, small concurrency/queues, circuit breakers, and backlog alerts. For permanent errors like unparseable schemas or oversized keys, route to an error queue/ticket; infinite retries will not heal broken data.

## 18. Verification Before and After Cutover

A rebuild report should never say only "loaded 1,000,000 keys." Verify **right data, right version, right operational impact**.

| Area | Measures | What to check |
|---|---|---|
| Progress | Processed IDs, succeeded/failed, cursor, checkpoint age | No skipped ID ranges |
| Version correctness | Stale keys, version regressions, CAS rejections | No stale overwrites beyond contract |
| Content correctness | Payload mismatches across sampling / full audit | Business fields accurate, serializer valid |
| Keyspace | Unexpected orphans, missing required keys, negative markers | TTL/eviction and cache-aside semantics hold |
| Indexes | Set membership, Sorted Set scores/windows | No unexpected missing or extra items |
| CDC / outbox | Applied offset/watermark, lag, oldest pending, DLQ | No gap between snapshot and cutover |
| Redis | Used/peak memory, evictions, latency, replication lag | No overload or missing slots |
| DB | Incremental QPS, p95/p99, pool saturation, slow queries | Source of truth protected |
| Java API | Cache hit ratio, p99, error rate, timeouts, reconnects | Stable service from user perspective |
| Recovery | Restore verification, ACKed vs. recovered events, RPO/RTO | Data loss / disruption documented |

### 18.1. Concurrency Test Matrix

| Code | Scenario | Expectation |
|---|---|---|
| C1 | Loader reads DB v1, writer commits v2 and invalidates, loader tries to set v1 | Rejected by version fence or staleness within published budget |
| C2 | CDC event v3 arrives before v2 | v2 does not overwrite v3; v2 does not lower fence |
| C3 | Delete v4 arrives before UPSERT v3 | Tombstone prevents resurrecting v3 |
| C4 | Rebuild worker crashes after checkpoint | Resumes without skipping or duplicating into wrong state |
| C5 | DB replica lags during warmup | Stale replica data not treated as final when freshness needed |
| C6 | Redis failover right after writing fence/generation pointer | Reconcile pointer/fence from durable store and replay events |
| C7 | Cutover while app instance A still caches old generation pointer | Staleness obeys policy; refresh/invalidation catches up |
| C8 | Redis `maxmemory` near limit while old and new generations coexist | No eviction storm or OOM breach |
| C9 | Event and worker retries after timeout | No duplicate scores/messages beyond contract |
| C10 | Streams recovery from backup or replay | Deduplication and consumer checkpoints/pending evaluated explicitly |

Concurrency tests should use barriers/latches or fault injection for reproducible interleavings, not just firing threads and hoping races trigger. Staging with real DB/Redis verifies offsets, node failovers, serializers, and Java client reconnects.

### 18.2. Measuring Stale Windows via Version

Suppose DB `version=100` commits at `t_commit`, while the cache continues returning `version=99` until `t_last_stale_response`. The observed stale window is the interval between those timestamps per the measurement definition. Across hosts, account for clock skew and correlate trace IDs / single-process intervals wherever possible.

Never treat a cache miss as a stale read. Never classify a stale cache version as **lost data** in RPO terms if the DB still holds the authoritative record. Assign RPO loss only when acknowledged authoritative writes cannot be recovered.

## 19. GO / NO-GO Decisions and Rollback Plans

| Gate | Pass when | NO-GO when |
|---|---|---|
| G1 — Source of truth | Authoritative DB/ledger/backup confirmed per namespace | Unclear which data is regenerable |
| G2 — Blast radius | Full inventory of keys/tenants/types and dependencies | Risk of illegally deleting sessions/Streams/counters |
| G3 — Watermark | Snapshot/change stream has no gaps; offsets tracked | Rebuilding during writes with uncaptured change gaps |
| G4 — Version / order | No stale events overwriting newer data; tombstones/deletes handled | Deleted records can be resurrected |
| G5 — Load / capacity | DB/Redis within QPS, memory, disk, and p99 budgets | Warmup overloads source of truth |
| G6 — Reconciliation evidence | Critical sampling/coverage meets threshold; errors classified | Only key counts checked without verifying contents |
| G7 — Cutover | Java instances receive new generation/slot maps per contract | Subset of clients stuck on old generation beyond stale budget |
| G8 — Recovery | On real data loss, backups/replays tested; RPO/RTO stated | Recovery point unknown or data loss exceeds allowance |
| G9 — Monitoring / owner | Alerts, runbooks, rollback, and owners ready | Cannot detect post-cutover drift or CDC lag |

**Rollback** does not simply mean flipping the pointer back to the old generation. Confirm that generation still matches the schema, DB changes are synced, and staleness stays acceptable. Otherwise, rolling back to **controlled cache bypass / DB reads** may be safer. When Redis holds primary source data, rollback must tie to restore points and account for writes created after the snapshot.

## 20. Real-World Case: Rebuilding Cache After a Shard Loses Data

Suppose `catalog-api` uses Redis Cluster with 5-minute TTL `product detail` caches and category index Sets. The SQL DB remains healthy. One Redis shard loses its data after a storage failure; the API stays up, yet hit ratio drops and DB QPS spikes.

**Initial investigation:** the team sees misses surging on keys belonging to that shard while only some APIs suffer. `CLUSTER INFO` is stable; the Redis node serves slots, yet its keyspace is mostly empty. They verify specifically the keys hashed to the lost shard instead of assuming the whole Cluster is empty. Job Streams run in a separate Redis deployment and are out of scope for this rebuild.

**Decision:** since SQL is the product source of truth, the team runs targeted hot-key warmup first to calm p99, then builds a new generation for product details/indexes. They cap DB read QPS, use batch cursors + watermarked CDC, version checks, and tombstones for deleted products. Once CDC backlog drops within threshold, they verify sample versions, category Sets, and latency, then cut over.

**Where mistakes could happen:**

- Running `SCAN` on one node and drawing cluster-wide conclusions.
- Rebuilding Sets with `SADD` without removing deactivated members.
- Loading from a lagging DB replica, seeding the new cache with stale records.
- Deleting `gen17` early while some JVMs still hold `gen17` pointers.
- Checking only key counts and missing wrong prices/versions.
- Warming up too fast, overloading the DB and slowing APIs worse than when Redis was cold.
- Redis failover dropping a recent invalidation or pointer write with no reconciliation.
- Grouping job Streams with regenerable caches and deleting them by mistake.

**Evidence to archive:** before/after hit ratios, DB p99, API errors, version-reconciled key counts, watermark/outbox lag, memory/headroom, warmup duration, cutover timestamp, and remaining drifted keys post-recovery. Close the incident only once all business invariants hold and gates pass.

## 21. Suggested Hands-On Exercises

### Exercise A — Product Cache Reconciliation

Populate a DB with 10,000 products having versions and randomized valid cache TTLs. Deliberately inject: 100 stale-version keys, 50 orphan keys, 20 keys missing TTL, 10 corrupt payloads, and 30 keys missing that are **not mandatory** under cache-aside.

Write a job outputting `MATCH / EXPECTED_MISS / STALE_VERSION / ORPHAN_KEY / TTL_POLICY_VIOLATION / SERIALIZATION_ERROR`. Distinguish valid misses from missing required keys; report sample rates and bound false positives from concurrent writes.

### Exercise B — Building a New Generation

From a DB snapshot and watermarked event stream, populate `gen18` while the app still reads `gen17`. Ensure an update v3 arriving before v2 never gets overwritten. After reconciliation, flip the pointer to `gen18`; simulate one JVM holding the old pointer and record staleness until it refreshes.

### Exercise C — Cold Cache Recovery and DB Protection

Delete **only permitted cache namespaces in staging**, touching neither sessions nor Streams. Run concurrent load via the Java API and measure DB QPS and p99. Add singleflight, warmup rate limits, TTL jitter, and bounded retries. Compare load before and after.

### Exercise D — Recovery After Streams Data Loss

Create a test Stream and consumer group, storing business event IDs in an independent DB outbox. Snapshot Redis at T1, process more events at T2, simulate Redis loss, and restore the T1 snapshot in an isolated environment. Compare ACKed events, pending entries, and the outbox; replay with deduplication and list states that cannot be inferred from the Stream snapshot alone.

### Exercise E — Writing an Operational Runbook

Fill out gates G1–G9 for a scenario where the DB is healthy yet Redis lost part of its keys. Detail source-of-truth checks, shadow generation, watermarks, DB load, validation, cutover, rollback, and post-recovery observation. Explain what conditions force a NO-GO.

## 22. Self-Assessment Questions

1. Why can you never assume all data in Redis can be regenerated from a DB?
2. When cache-aside allows cache misses, why are fewer Redis keys than DB rows not necessarily a bug?
3. Why do `SCAN` and a SQL table scan not form two snapshots at the same point in time?
4. When a builder loads DB version 7 while a writer commits version 8, what stops the builder from writing stale data into the new generation?
5. Why must an outbox/CDC stream link to the snapshot watermark instead of starting some time after taking the snapshot?
6. Is a version field inside the cache sufficient to prevent stale overwrites after `DEL`, or is a fence/tombstone needed?
7. Why can `SADD`ing all DB IDs still leave a Set inaccurate after building?
8. Does restoring Streams from backup automatically recover all processed and ACKed events?
9. Do Redis replication and `appendfsync everysec` guarantee RPO = 0 across all failures?
10. When should you switch generations instead of using targeted invalidation? Why might a pointer leave JVMs reading two generations briefly?
11. Why can warming up too quickly degrade availability even as the cache fills?
12. Which evidence is needed before declaring recovery finished: key counts, versions, watermarks, API p99, RTO/RPO, or all of them within scope?

## 23. References for Implementation Verification

The following official sources are starting points. Before executing runbooks, verify exact Redis, DB, CDC, and Java client versions, since parameter names, default behaviors, and product features vary across releases.

- [Redis Keyspace / Scan](https://redis.io/docs/latest/commands/scan/) — `SCAN` semantics, batching, and limitations while the keyspace mutates.
- [Redis Expire](https://redis.io/docs/latest/commands/expire/) — TTL and key expiration.
- [Redis Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, and recovery.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — asynchrony, replication, and failover write-loss risk.
- [Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — shards/hash slots, status checks, and node recovery.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH`, and Redis atomicity scope.
- [Redis Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — Lua scripts and usage limits in Redis.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) — message IDs, consumer groups, and entry processing.
- [Redis Security](https://redis.io/docs/latest/management/security/) — ACLs, connection security, and safe maintenance configuration.

**Lesson completion standard:** learners can accurately classify which data requires recovery vs. rebuilding; choose reconciliation using watermarks and TTL semantics; rebuild caches without letting old events/loaders overwrite new data; protect the DB when caches are cold; measure RPO/RTO properly; and prove through testing that the Java application operates stably again.
