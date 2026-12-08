# Choosing Policies by Access Ratio and Data Requirements in Redis

## 1. Problem: Evictable Cache vs. Business Data That Must Not Be Lost

Redis stores most String, Hash, Set, Sorted Set, and Stream structures in RAM. When data grows near the `maxmemory` limit, Redis can evict keys (*eviction*) to free memory or reject certain memory-increasing operations, depending on `maxmemory-policy`.

In an online learning system, keys have vastly different requirements:

| Data | Illustrative key | Access pattern | Safe to lose due to eviction? |
|---|---|---|---|
| Lesson content cache | `cache:lesson:101` | Read-heavy, has database source | Usually yes, if fallback exists |
| Search results cache | `cache:search:{qhash}` | Many read-once queries | Yes, needs TTL |
| Popular lessons list | `cache:popular:week42` | Repeated access, hot set | Yes, though misses can be costly |
| Login session | `session:user:42` | Has TTL yet important | May **not** tolerate early loss |
| Learning progress | `progress:course:42` | Critical state mutations | No if Redis is the sole source |
| Job Redis Stream | `stream:certificate-events` | Every event may require processing | No unless a recovery source exists |
| Lock/lease | `lock:issue:certificate:42` | TTL, concurrency requirement | Must not be arbitrarily lost |
| Leaderboard with source data | `rank:weekly:42` | Read/write heavy, recomputable | Depends on recovery cost |

If `allkeys-lru` is used for every key, **critical state can also be evicted**. If `volatile-lru` is used, Redis only evicts keys **with expiration set**, yet sessions or locks with TTL also fall into that group. No single policy automatically understands that one key holds higher business value than another.

This lesson belongs to the **Memory Management and Eviction** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` service: learning how to manage Redis across data types, TTL, persistence, replication, clustering, Java clients, and performance. The direct topic is **choosing policies based on access ratios and data requirements**, not merely memorizing policy names.

### Expected Outcomes

After this lesson, you will be able to:

1. Distinguish **eviction**, **expiration**, invalidation, and overwrite.
2. Understand 8 common policies: `noeviction`; the `allkeys-*` group; the `volatile-*` group.
3. Choose among LRU, LFU, random, and TTL based on temporal locality, access skew, lifetime, and cache miss cost.
4. Calculate hit/miss ratio and interpret `keyspace_hits`, `keyspace_misses`, and `evicted_keys`.
5. Identify when to **separate caches from sessions, counters, and Streams** rather than changing policies.
6. Distinguish `maxmemory` from RSS and physical container/host memory.
7. Evaluate impacts on p95/p99 latency, backend databases, replication, and AOF/RDB.
8. Design benchmark workloads featuring hot keys, one-hit queries, bursts, session churn, and mixed key sizes.
9. Apply policies per **Redis Cluster node** and identify slot/node hotspots.
10. Write a policy adjustment plan with rollback and Java/Jedis tests.

## 2. Eviction Differs from Expiration, Overwrite, and Invalidation

| Mechanism | Cause of key disappearance/value change | Governed by `maxmemory-policy`? |
|---|---|---|
| Eviction | Redis removes key when needing to free memory | **Yes** |
| Expiration | TTL or `EXPIREAT` deadline has passed | Not directly |
| Delete/invalidation | Application calls `DEL`/`UNLINK` or replaces cache | No |
| Overwrite | `SET` or equivalent command replaces data | Not eviction |
| Old restart/restore | Persistence/failover only retains state up to a point | Cannot blame every key miss on eviction |

### 2.1. TTL Is Not a Minimum Retention Time

~~~redis
SET cache:lesson:101 "cached" EX 3600
TTL cache:lesson:101
~~~

A one-hour TTL means the key expires at a time managed by Redis, **not a guarantee it survives a full hour**. Under an eviction policy able to select that key, Redis can evict it far sooner if RAM runs short.

This is especially important for sessions, locks with TTL, and idempotency keys. If a business contract requires "key survives until TTL expires unless explicitly deleted", do not place it in an easily evicted cache instance.

### 2.2. noeviction Still Allows Keys to Expire

`noeviction` only refuses to choose keys under memory pressure. Keys with TTL still expire normally. Therefore, `noeviction` neither makes every key permanent nor automatically guarantees room for new writes.

### 2.3. Eviction Is Reflected in Data State

An evicted key truly leaves the node's dataset. When replication/AOF is enabled, corresponding mutations are processed per Redis mechanics; **you have no right to expect evicted keys to reappear from RDB/AOF** after a restart.

If a cache has a database source of truth, a miss can reload it. If a Stream is the sole source of jobs, eviction can cause severe event loss.

## 3. maxmemory Is Not a Hard RAM Cap

### 3.1. Two Core Parameters

Example configuration:

~~~text
maxmemory 2gb
maxmemory-policy allkeys-lfu
~~~

- `maxmemory`: the threshold Redis uses to evaluate memory limits/eviction.
- `maxmemory-policy`: how keys are selected for removal or how certain write operations are rejected.

Read configuration and stats on an authorized Redis instance:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

These are **read** commands. Do not run `CONFIG SET` on production just to see which policy performs better; a policy change can affect non-TTL keys and cause data loss.

### 3.2. RSS Can Exceed maxmemory

Conceptual memory components:

~~~text
Container/host memory
  ├── Redis dataset and allocator metadata
  ├── Client input/output buffers
  ├── Replication, AOF, and related buffers
  ├── Fragmentation and allocator overhead
  ├── Copy-on-write during BGSAVE/BGREWRITEAOF
  └── Other parts of the Redis process, OS
~~~

Metrics to distinguish:

| Metric in `INFO memory` | Interpretation | Should not be misunderstood as |
|---|---|---|
| `used_memory` | Allocator memory reported by Redis | Total resident RAM |
| `used_memory_rss` | OS-reported RSS | Key data size alone |
| `used_memory_dataset` | Dataset estimate | All Redis memory |
| `used_memory_peak` | Peak allocator memory ever recorded | Future maximum ceiling |
| `mem_fragmentation_ratio` | Fragmentation/RSS correlation info | Sole root-cause diagnosis |
| `mem_not_counted_for_evict` | Memory excluded from eviction budget per Redis mechanics | Memory the OS does not need to allocate |
| `maxmemory` | Configured limit | Hard cap on process RSS |

Setting `maxmemory` equal to the container memory limit can cause the container to be killed by the OOM killer due to buffers, fragmentation, fork/COW, load spikes, and components outside eviction accounting.

### 3.3. Reserve Headroom Based on Measurement

A planning model:

\[
M_{\text{host}} \ge M_{\text{dataset/evict budget}} + M_{\text{buffers}} + M_{\text{fragmentation}} + M_{\text{COW}} + M_{\text{other}}.
\]

This is a **budgeting approach**, not Redis's exact internal formula. Use `used_memory_rss`, persistence state, client count, peak workload, and container limits to determine headroom, rather than picking a fixed percentage threshold for every system.

### 3.4. Cluster: Memory Is Managed Per Node

Redis Cluster distributes hash slots across primaries. `maxmemory`, eviction rate, and memory usage are **per-node** concerns, not a single cluster-wide shared RAM limit.

A large hash tag concentrating keys into one slot can starve that slot's primary of RAM while other primaries sit idle. Inspect key/slot distribution and hot shards, use topology-aware clients, and rebalance procedurally if needed.

## 4. Comparing Common Redis Policies

| Policy | Keys eligible to evict | Selection criterion | Common purpose |
|---|---|---|---|
| `noeviction` | Does not proactively pick keys | Rejects memory-increasing writes when insufficient | State that cannot tolerate eviction loss |
| `allkeys-lru` | All keys | Least recently accessed, **approximate** | Caches with temporal locality |
| `allkeys-lfu` | All keys | Estimated frequency, with decay | Caches with stable hot sets |
| `allkeys-random` | All keys | Random selection | Equivalent keys, near-uniform access |
| `volatile-lru` | **Only keys with expire/TTL** | Approximate recency | TTL caches where some non-TTL keys are retained |
| `volatile-lfu` | Only keys with expire/TTL | Approximate frequency | TTL caches with hot keys |
| `volatile-random` | Only keys with expire/TTL | Random | Equivalent-value TTL sets |
| `volatile-ttl` | Only keys with expire/TTL | Prioritizes shorter remaining TTL | Wanting to drop soon-to-expire keys first |

Policies and options can vary across Redis versions/distributions; check `CONFIG GET maxmemory-policy` and docs for your build. This table describes foundational common policies and does not claim every newest version has strictly 8 policies.

### 4.1. allkeys Does Not Understand Prefixes or Importance

With `allkeys-lru`, both `cache:lesson:101` and `progress:course:42` can be candidates, even if `progress` has no TTL. Redis does not automatically recognize the `progress:` prefix to protect it.

If the same instance holds must-keep data and evictable cache, the usual solution is **separating workloads** onto appropriate Redis deployments/instances, rather than hoping an `allkeys` policy picks only caches.

### 4.2. volatile Relies on Expire Metadata, Not Names

~~~redis
SET cache:lesson:101 abc EX 600
SET cache:lesson:102 xyz
SET session:user:42 token EX 1800
~~~

With `volatile-*`, lesson 101 and **`session:user:42`** are eligible, whereas lesson 102 without expire is not. Thus `volatile-lru` **does not** mean "only delete keys named cache".

If no eligible keys remain, a `volatile` policy can behave similarly to `noeviction` under RAM pressure, rejecting commands that require additional memory.

### 4.3. noeviction Prioritizes Retaining Data Yet Can Cause Write Errors

When exceeding the memory threshold without eviction, Redis may return:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Not every command necessarily fails identically; it depends on command/version/memory-growth potential. However, Java clients must handle OOM and degraded states rather than assuming Redis accepts infinite writes.

### 4.4. Short TTL Does Not Automatically Make volatile-ttl Optimal

`volatile-ttl` prioritizes keys with short remaining TTLs, **not** choosing by frequency or miss cost. A key accessed 10,000 times yet close to expiry can be evicted before a rarely accessed key with a longer TTL. Pick this policy only when expiration deadline is a good signal for retaining a key.

## 5. LRU: Prioritizing Recently Accessed Keys

### 5.1. Temporal Locality

If a learner just opened a lesson and tends to revisit the material several times within the same session, recently used keys typically have a high reuse probability. That is **temporal locality**, well suited to LRU (*Least Recently Used*).

~~~text
t1: lesson:A
t2: lesson:B
t3: lesson:C
t4: lesson:A
t5: lesson:D

LRU intuition: lesson:B may deserve eviction more than lesson:A.
~~~

### 5.2. Redis LRU Is Approximate, Not Guaranteed Exact Ordering

Redis uses metadata/sampling to select candidates, avoiding the cost of maintaining an exact LRU list across all keys. Consequently, a recently accessed key can **still be evicted** in a specific decision step.

The `maxmemory-samples` parameter can adjust approximation quality and CPU cost in applicable versions. Do not tune production directly without benchmarking.

### 5.3. Workloads Usually Suited to LRU

- Course content caches, detail pages, or metadata read repeatedly within a short session.
- Hot sets shifting quickly by hour/day of study, where recency is a strong signal.
- Data backed by a database where cache misses are acceptable.
- Accesses with locality that are not overly skewed toward long-term frequency.

### 5.4. Workloads That Can Degrade LRU

A **single-pass scan** across many keys can push hot keys out even though they will be read repeatedly afterward. If many unique queries are read only once, LRU can spend RAM on short-lived data instead of the hot group.

If cache hit ratio rises yet p99 or DB traffic stays poor, inspect **miss cost and key size**, not just whether the recency strategy is "right or wrong".

## 6. LFU: Prioritizing Frequently Accessed Keys

### 6.1. Frequency Differs from Recency

LFU (*Least Frequently Used*) aims to keep keys with high usage frequency. A popular key read frequently may deserve retention more than a key accessed only once very recently.

~~~text
lesson:popular:1 -> accessed 10,000 times in an hour
lesson:rare:9    -> accessed 1 time just now
~~~

LFU can shield the hot group from a burst of one-off accesses better than LRU in some workloads.

### 6.2. Redis LFU Is Also Approximate

Redis stores approximate frequency metadata with a probabilistic/logarithmic incrementing counter and reduces historical weight over time (*decay*) in supported versions. This counter is **not an exact access count**.

Commonly encountered parameters:

~~~redis
CONFIG GET lfu-log-factor
CONFIG GET lfu-decay-time
CONFIG GET maxmemory-samples
~~~

Meaning:

- `lfu-log-factor` influences how the counter increments and differentiates hot keys.
- `lfu-decay-time` influences how quickly hotness decays over time.
- `maxmemory-samples` relates to eviction candidate selection.

Do not assume "counter 200 = key read 200 times" or apply one parameter set to every traffic pattern.

### 6.3. When LFU Fits Well

- Heavily skewed access distribution: a small subset of lessons receives very high request shares.
- Many one-hit keys from search/crawlers.
- A relatively stable hot set across hours or days.
- Cache misses on the hot set impose heavy DB/network cost.

### 6.4. When to Consider LRU Instead of LFU

- Popularity shifts fast after new events, with hot keys changing constantly.
- Sequential reads of many new items outweigh repeated reads.
- Object sizes and miss costs vary too widely compared to frequency-only selection.
- LFU decay is not yet tuned to the real lifetime of demand.

Compare `allkeys-lru` and `allkeys-lfu` using **real traces that include hot-set transition phases**. A high hit ratio does not mean low total cost if a few cache misses are very expensive.

## 7. Random and volatile-ttl: Policies with Specific Scopes

### 7.1. Random Selection Within the Eligible Key Set

`allkeys-random` picks a random key from the entire keyspace, whereas `volatile-random` picks only among keys with expire/TTL.

Strengths:

- Simple and independent of recency/frequency estimation.
- If all keys have near-uniform access and similar miss cost, smarter algorithms may add little gain.
- Useful as a benchmark baseline to see how much value LRU/LFU actually delivers.

Weaknesses:

- Hot keys can still be picked just like barely accessed keys.
- Does not protect caches with keys that are very costly to rebuild.
- `volatile-random` still suffers from too small an eligible subset when many keys lack TTL.

An access pattern with hot keys usually does not suit random if the goal is cutting backend traffic.

### 7.2. volatile-ttl: Keys About to Expire Are Prioritized

`volatile-ttl` tends to prioritize keys with **shorter remaining TTL** within keys that already have expiration.

| Key | Remaining TTL | Accesses in 10 minutes |
|---|---:|---:|
| `cache:lesson:A` | 15 seconds | 5,000 times |
| `cache:lesson:B` | 2 hours | 2 times |
| `cache:lesson:C` | No expire | Unread |

Under `volatile-ttl`'s objective, A may be picked before B even though A is very hot. C is ineligible because it has no expiration.

This policy fits when remaining lifetime reflects **remaining value** of the cache. It is unsuitable when near-expiry keys still have high miss cost or when TTL means keeping a session/lock until an exact deadline.

### 7.3. Candidate Suggestion Table

| Workload symptom | Policy to test | Reason |
|---|---|---|
| Hot set shifts rapidly; frequent repeat reads within a session | `allkeys-lru` | Recency carries signal |
| Few keys read continuously, many read-once keys | `allkeys-lfu` | Frequency helps prevent scan pollution |
| Equivalent keys, near-uniform access | `allkeys-random` | Baseline comparison |
| Near-expiry TTLs carry little remaining value | `volatile-ttl` | Expiration deadline is a fitting signal |
| All keys are rebuildable caches | `allkeys-*` group | Does not depend on every key having TTL |
| Want to favor keeping non-expire keys | `volatile-*` group | Must verify TTL coverage |
| Data must not be lost under memory pressure | `noeviction` on separate deployment | Protects from eviction, at the cost of write OOM errors |

This table lists **candidates for benchmarking**, not claims that a single policy is always optimal in every case.

## 8. Classifying Data by Allowed Loss Conditions

### 8.1. Group A: Fully Rebuildable Cache

Examples: lesson caches, API metadata, search listings backed by PostgreSQL.

- Evicting a key does not lose source data.
- Application must handle cache misses with fallback.
- Can benchmark `allkeys-lru` and `allkeys-lfu` on dedicated cache Redis.
- Must control backend overload when hit ratio drops.

### 8.2. Group B: Data with TTL That Must Not Be Lost Early

Examples: sessions, one-time tokens, idempotency records, or locks with strict contracts.

- TTL is **not** a guarantee a key survives long enough if eligible for eviction.
- `volatile-lru` can evict a session because the session has a TTL.
- If early loss is unacceptable, separate workloads and consider `noeviction`, capacity planning, replication/persistence, and an appropriate authoritative source.
- For security-critical tokens/locks, also evaluate the impact of key loss on authorization and concurrent execution.

### 8.3. Group C: Hard-to-Recover Business State

Examples: Redis Streams holding unprocessed jobs, counters not yet persisted to DB, inventory, critical progress.

- Do not use `allkeys-*` to "free space" for them.
- Control size via designed retention/trimming, backups, and scaling.
- `noeviction` can shield against eviction yet new writes can still fail; requires backpressure, queues, and alerts.
- Persistence/replication do not replace idempotency or cross-store transactions.

### 8.4. Group D: Evictable Cache That Is Very Expensive to Rebuild

Examples: heavy aggregation reports, recommendation data with high compute cost.

- Correctness allows eviction, yet mass cache misses can overload the database.
- Monitor **miss cost**, key size, and hit ratio by tier.
- Consider isolating critical caches, prewarming, request coalescing, and application-side admission.
- LRU/LFU do not natively optimize "rebuild cost per byte".

### 8.5. Do Not Mix Cache with Non-Losable State in the Same Eviction Domain

~~~text
Dedicated cache Redis:
  maxmemory-policy allkeys-lfu
  cache:lesson:*
  cache:search:*
  cache:recommendation:*

Dedicated state Redis:
  maxmemory-policy noeviction
  session:*
  idempotency:*
  stream:certificate-events
  progress:*
~~~

This diagram suggests **instance/deployment** separation. Real systems may need dedicated session stores, databases, or brokers. The crux is that policies apply at the Redis server level, not per key prefix.

If non-TTL state occupies 75% of RAM and TTL cache occupies 25%, `volatile-lru` can only pick keys from that 25% slice. Once eligible keys run low, Redis can report OOM; switching to `allkeys-lru` puts critical state at risk of loss. **Neither fixes a mixed-data architecture**.

## 9. Hit Ratio: Measuring Over Windows, Per Cache Class

### 9.1. Basic Definition

\[
H = \frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}, \qquad
R_{\text{miss}} = 1-H.
\]

Example 10-minute window:

~~~text
Hits   = 90,000
Misses = 10,000
Hit/miss-evaluated requests = 100,000
Hit ratio = 90%
Miss ratio = 10%
~~~

Redis exposes counters via:

~~~redis
INFO stats
~~~

Typically including `keyspace_hits`, `keyspace_misses`, `evicted_keys`, and `expired_keys`. Counters are **cumulative** over Redis's tracking uptime, so measuring a window requires taking **deltas**.

### 9.2. 5-Minute Delta Calculation Example

| Counter | Time t0 | Time t1 | Delta |
|---|---:|---:|---:|
| `keyspace_hits` | 1,000,000 | 1,180,000 | 180,000 |
| `keyspace_misses` | 200,000 | 220,000 | 20,000 |
| `evicted_keys` | 8,000 | 12,000 | 4,000 |

Hit ratio:

\[
H_{5m}=\frac{180000}{180000+20000}=90\%.
\]

Eviction rate:

\[
E_{5m}=\frac{4000}{300}\approx13.3\ \text{keys/s}.
\]

If Redis restarts and resets counters, handle time-series resets properly; never compute negative deltas into bizarre hit ratios.

### 9.3. INFO stats Is Not the Application's "Useful Cache Hit"

Redis counters do not always equal each API's cache hit ratio:

- Some requests bypass the cache entirely.
- Redis also serves sessions/counters; those lookups mix with caches.
- A cache hit returning stale payloads or broken schemas still forces the app to reload.
- Different commands have different lookup semantics.
- A Cluster may have one super-hot shard and low-traffic shards, with overall averages masking local bottlenecks.

Track dedicated metrics like `cache_lookup_total{result=hit/miss,domain=lesson}` alongside backend latency, fallback counts, and errors/staleness via Java instrumentation.

### 9.4. Miss Cost Matters More Than Hit Ratio Alone

| Cache | Cost per miss (hypothetical) | Processing needed for 10,000 misses |
|---|---:|---:|
| Lesson metadata | 2 ms | 20 seconds total DB work |
| Aggregation report | 200 ms | 2,000 seconds total DB work |

This represents **cumulative total work**, not single-request latency. Two caches with the same 90% hit ratio can still pose vastly different backend overload risks.

When choosing a policy, also watch:

- p50/p95/p99 response latency.
- DB QPS, CPU, connection pool saturation.
- Bytes served from cache and payload size.
- Eviction rate, expiration rate, and warm-up time.
- 5xx/timeout rate from cache stampedes.
- Whether business data is allowed to be lost.

### 9.5. Byte Hit Ratio and Weighted Hit

If a cache stores objects of varying sizes, request-based hit ratio does not reflect saved network traffic. You can also track byte hit ratio or weighted miss cost in the application:

\[
H_{\text{bytes}} =
\frac{\text{bytes served by cache}}{\text{bytes of all requested data}}.
\]

The denominator definition must stay consistent with how the app measures payloads. Do not assume Redis precomputes this per cache namespace without instrumentation.

## 10. Process for Choosing a Policy by Access Pattern and Data Requirements

### 10.1. Ten Questions Before Enabling Eviction

1. **Does losing a key break a business invariant?** If yes, do not use `allkeys`/`volatile` on the same instance just for hit ratio.
2. **Is there a rebuild source?** If not, cache eviction equals real data loss.
3. **Is TTL a maximum lifetime limit or a rule that the key must not be lost early?** Redis only enforces expiration in the first sense, not keeping keys until TTL expiry.
4. **Do accesses exhibit high temporal locality?** If yes, benchmark LRU.
5. **Do a few keys account for most requests?** If yes, benchmark LFU.
6. **How fast does the hot set shift?** If very fast, LRU may adapt better than an LFU with untuned decay.
7. **Do cache miss costs and key sizes differ?** If yes, measure cost/byte and consider splitting caches.
8. **How much memory do keys with TTL occupy?** Volatile policies can run out of eligible keys.
9. **Are OOM write errors handled by the application?** `noeviction` requires backpressure/capacity and alerts.
10. **Does Cluster have dedicated shards/hot slots?** Policies act per node; there is no global RAM pool.

If data is missing for these questions, prioritize **inventory and load testing** before tweaking production.

### 10.2. Decision Matrix for Typical Redis Workloads

| Load type | Loss due to eviction | Access pattern | Candidate to test | Risk to control |
|---|---|---|---|---|
| Lesson content cache | Allowed | Clear recency, hot set shifts hourly | `allkeys-lru` | DB burst on miss |
| Stable hot-lesson cache | Allowed | High Zipf/skew, heavy one-hit traffic | `allkeys-lfu` | Decay lagging behind shifts |
| Uniform query cache | Allowed | Near-random, equivalent key value | `allkeys-random` | Unexpected hot-key eviction |
| Expiring cache, non-TTL keys to keep | Partially allowed | Sufficiently large TTL subset | `volatile-lru` or `volatile-lfu` | Critical TTL keys also get picked |
| Near-expiry TTL holds little value | Allowed | Remaining lifetime is a good signal | `volatile-ttl` | Hot keys expiring early |
| Login sessions | Per contract; usually no | TTL, many sessions rarely read | No eviction on separate store | Early eviction causing logouts |
| Rate limits, quotas | Must not reset arbitrarily | Hot counters, TTL | Separate store/design | Eviction bypassing limits |
| Idempotency keys | Must not be lost during retention | Written once, rarely read | `noeviction` / durable design | Eviction causing duplicates |
| Job Redis Streams | Must not lose events | Append/consume | `noeviction` on suitable store | Write OOM needs backpressure |
| Recomputable leaderboard | Possible, yet costly rebuild | Hot keys and heavy updates | Compare `allkeys-lru`/`lfu` | Rebuild cost, staleness |
| Mixed cache and critical state | Inconsistent | Mixed | **Separate instances/deployments** | No single policy protects by prefix |

This table provides **candidates to benchmark**, not an assertion that one optimal policy exists for all cases.

### 10.3. Three Selection Scenarios

**Scenario A — Lesson learning app:** 95% of keys are caches backed by PostgreSQL; learners re-read within 10–30 minute sessions. Start testing `allkeys-lru`, comparing against `allkeys-lfu` if many lessons stay stably hot. Measure per-lesson hit ratio, DB QPS, and p99.

**Scenario B — Search cache:** 80% of requests concentrate on popular queries, while the rest are novel one-hit queries. Test `allkeys-lfu` plus an application mechanism **blocking excessive one-hit queries from entering cache**. Note Redis LFU is not a complete backend-cost-aware admission policy.

**Scenario C — Redis holding sessions and Streams:** cannot tolerate early key loss. Do not use `allkeys-lru` just to raise hit ratio. Split caches to another deployment; give state `noeviction`, capacity alarms, persistence, replication, and proper backups. If separation is impossible, accept an explicit trade-off between data safety and availability rather than hiding behind a policy name.

## 11. Key Size: Choosing by Access Count Alone Is Not Enough

### 11.1. A Few Large Keys Can Consume Most of RAM

Suppose we have:

~~~text
10,000 small keys, 1 KiB payload/key
50 large keys, 1 MiB payload/key
~~~

Though there are only 50 large keys, their total payload far exceeds the small keys. Redis also uses memory overhead for key names, metadata, encodings, hash tables, allocator, and complex data structures.

LRU/LFU mainly rely on access signals; they **do not directly optimize miss cost per MiB** for product goals. If keeping one low-value large key forces evicting many small keys, total hit ratio can drop.

### 11.2. Observing Memory Usage of a Key

Only in authorized environments and on sampled keys:

~~~redis
MEMORY USAGE cache:lesson:101
TYPE cache:lesson:101
TTL cache:lesson:101
~~~

`MEMORY USAGE` estimates memory for the key/value as measured by Redis. Do not run millions of `MEMORY USAGE`/`TYPE` calls across the entire production keyspace just for reporting; scanning many keys creates heavy load. Use sampling or namespace-level telemetry.

### 11.3. A Cost-Based Evaluation Model

For key group $i$:

\[
C_i \approx P(\text{miss}_i)\times \text{cost of rebuilding}_i.
\]

This is an application-layer analytical tool, **not a score Redis feeds directly into `allkeys-lfu`/`lru`**. Also consider size, freshness, TTL, and backend capacity. For ultra-expensive caches, isolate a dedicated Redis instance or use business-driven warming rather than letting them compete blindly with bulk results.

### 11.4. Hot Keys and Hot Slots in Cluster

Key names like `cache:{giantTenant}:*` can funnel excessive data into a single slot. One shard can evict nonstop while other shards have spare RAM.

Do not try to solve every hotspot by swapping policies. Evaluate hash tags strictly for aggregates truly needing multi-key atomicity, load distribution, memory per primary, topology, and sharding/slot-rebalancing strategies. Never break same-slot transaction constraints arbitrarily.

## 12. TTL and Eviction Must Be Designed Together

### 12.1. Maximum TTL Differs from a Retention Guarantee

~~~redis
SET cache:lesson:101 "payload-v1" EX 300
GET cache:lesson:101
TTL cache:lesson:101
~~~

A key can vanish due to **TTL expiration** or **eviction before TTL**. Both must go through cache-miss fallback. Do not use TTL to promise users a session, lock, or idempotency record stays alive long enough if the policy allows evicting it.

### 12.2. Volatile Policies Depend on TTL Discipline

Compare:

~~~redis
SET cache:lesson:102 "payload" EX 300
SET cache:lesson:103 "payload"
~~~

With `volatile-lfu`, key 102 is eligible while key 103 is **not**. If cache-writing code forgets `EX`, many non-TTL keys can fill memory where the volatile policy cannot pick them, causing write errors.

### 12.3. SET Can Erase an Existing TTL

Standard Redis `SET key value` replaces the value and **drops the existing expiration** unless an appropriate TTL-preserving option is used.

~~~redis
SET lab:cache:item "one" EX 300
TTL lab:cache:item
SET lab:cache:item "two"
TTL lab:cache:item
~~~

After the second `SET`, `TTL` may return `-1`: the key no longer has expiration. Under a volatile policy, it just escaped the eligible set.

On Redis versions supporting `SET ... KEEPTTL`, applications can retain TTL per contract. Yet distinguish between **wanting to extend TTL** and **keeping the current expiration deadline**; they are not equivalent.

### 12.4. Overly Uniform TTLs Cause Stampedes

If tens of thousands of keys are created together with a 5-minute TTL, they can expire simultaneously, causing concurrent cache misses and saturating the database. Mass eviction of a hot set can likewise cause a thundering herd.

Application-side defenses:

- Controlled TTL jitter aligned with freshness SLAs.
- Per-cache-key single-flight/request coalescing.
- Cache warming for hot data.
- Backend rate limiting and circuit breakers.
- Soft TTL / stale-while-revalidate **only when stale data is acceptable**.
- Measuring DB query counts, p99, and duplicate backend reloads for the same key.

Never serve stale data for authorization, inventory/currency, or workflows needing strong freshness without dedicated correctness guarantees.

### 12.5. expired_keys Differs from evicted_keys

`INFO stats` can display:

- `expired_keys`: keys deleted by expiration.
- `evicted_keys`: keys reclaimed due to memory pressure per policy.

A `GET` returning nil **does not** prove eviction. Inspect counter deltas, TTL policies, application logs, and deployment/restore events.

## 13. Observing Memory and Execution Cost

### 13.1. Metric Table by Goal

| Metric group | Command or source | Used for |
|---|---|---|
| Configuration | `CONFIG GET maxmemory` | Verifying budget |
| Policy | `CONFIG GET maxmemory-policy` | Verifying policy |
| Allocator memory | `INFO memory` / `used_memory` | Tracking data growth |
| RSS / fragmentation | `used_memory_rss`, `mem_fragmentation_ratio` | Reserving headroom |
| Dataset/overhead | `used_memory_dataset` | Estimating memory profile |
| Uncounted eviction memory | `mem_not_counted_for_evict` | Understanding buffers and budget |
| Lookups | `keyspace_hits`, `keyspace_misses` | Computing delta hit ratio |
| Eviction | `evicted_keys` | Identifying pressure |
| Expiration | `expired_keys` | TTL churn |
| Write error rate | Application error metrics | Spotting noeviction/OOM |
| Latency | `SLOWLOG`, `LATENCY`, app p99 | Separating server vs. client |
| Backend load | DB QPS/CPU/pool wait | Cache miss cost |
| Cluster per-node | `INFO memory` per primary | Detecting hot shards |

### 13.2. Do Not Judge a Policy Wrong from One Metric Alone

**Rising `evicted_keys`** can be normal for a cache designed to run right up against its RAM budget. What matters is whether it lowers hit ratio, overloads the backend, raises latency, or drops critical data.

**Zero `evicted_keys`** does not automatically prove a healthy config: RAM might simply have slack, `noeviction` might be throwing OOM errors, or a volatile policy might find zero eligible keys.

**A 99% hit ratio** does not prove everything is fine: the 1% misses might be super expensive, sessions might be getting evicted early, or one hot shard might be spiking p99.

### 13.3. High RSS After Keys Are Deleted

The Redis allocator/OS may not return all allocated pages to the OS right after eviction or expiration. Thus `used_memory` dropping while `used_memory_rss` has not dropped correspondingly is an expected possibility.

Do not run `MEMORY PURGE`, restart, or change allocator settings in production without impact analysis; monitor fragmentation/allocator metrics, workload, and peak memory.

### 13.4. Cost of BGSAVE/BGREWRITEAOF

When Redis forks for persistence tasks such as `BGSAVE` or AOF rewrite, copy-on-write can raise RSS if data mutates heavily. A high-write-churn cache can exceed container memory even when `used_memory` sits validly near `maxmemory`.

Thus policy selection must combine **persistence and memory headroom**, not policy logic alone.

## 14. Designing Fair Experiments Between Policies

### 14.1. Do Not Benchmark One Policy in Production and Guess the Other

To compare `allkeys-lru` against `allkeys-lfu`, keep key variables **identical**:

- Same Redis version and hardware/container specs.
- Same `maxmemory`, connection count, and background load.
- Same key set, object size distribution, and TTLs.
- Same read/write request trace; same warm-up duration.
- Same CPU/RAM limits and AOF/RDB settings if enabled.
- Observe hit ratio, p95/p99, backend requests, eviction rate, and OOM errors.
- Repeat multiple runs to avoid concluding from a single short random run.

Evaluate **steady-state** and **workload-shift** phases separately. A policy strong in steady state can perform poorly during a burst of random queries or rapid hot-set shifts.

### 14.2. Building Realistic Workloads

Seven useful profiles:

| Profile | Assumed access | To test |
|---|---|---|
| Uniform | Nearly equal probability across keys | Random vs. LRU/LFU |
| Temporal locality | Users revisit recently opened keys | LRU |
| Heavy-tail/Zipf | 10–20% of keys receive most requests | LFU |
| Hot-set shift | Hot keys rotate every few minutes | Adaptability of LRU/LFU decay |
| One-hit scan | Many keys read strictly once | Cache pollution resistance |
| Mixed-size | A few huge keys alongside small keys | Memory efficiency |
| Expiration burst | Many TTL keys expire together | Stampede/DB capacity |

Percentages in this table are **scenario examples**, not Redis rules. Ideally capture anonymized traces from the real app and replay them in a lab using non-sensitive synthetic data.

### 14.3. Five-Phase Measurement Plan

1. **Baseline:** initialize an isolated lab Redis with the candidate policy, dataset, and fixed RAM budget.
2. **Warm-up:** drive traffic so the cache matures; exclude warm-up from steady-state metrics.
3. **Steady state:** run the main workload, collecting hits/misses, evictions, RSS, and latency.
4. **Stress/shift:** inject one-hit queries, shift the hot set, and trigger TTL expiration bursts to watch reactions.
5. **Recovery:** measure how fast hit ratio/responses, backend DB, and error rate recover after bursts.

Do not change policies mid-run and compare results as if they were two independent systems: existing cache metadata and surviving keys skew comparisons. Recreate the test environment identically for each run.

### 14.4. Memory Budget for Labs

On a **dedicated lab** Redis (containing zero user data), set a small limit to observe eviction:

~~~redis
CONFIG SET maxmemory 64mb
CONFIG SET maxmemory-policy allkeys-lru
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

In many workloads, if not enough data is loaded to hit the limit, `evicted_keys` will not rise. That **does not mean the policy is better**, only that memory pressure has not started yet.

### 14.5. Hypothetical Evaluation Results Table

| Policy | Hit ratio | App p99 | Evictions/s | DB QPS | Notes |
|---|---:|---:|---:|---:|---|
| allkeys-lru | 91% | 120 ms | 40 | 900 | Hot set shifts quickly |
| allkeys-lfu | 94% | 180 ms | 35 | 600 | Some high-cost misses |
| allkeys-random | 80% | 240 ms | 45 | 1,800 | Poor hot-key retention |

**All figures are hypothetical illustrations**, not real Redis benchmarks. Here LFU has a higher hit ratio yet **worse p99 than LRU**; investigate why, e.g., LFU kept small hot keys while evicting costly objects. Do not blindly pick LFU just because 94% > 91%.

### 14.6. An Experiment Can Fail Even When Hit Ratio Rises

If a policy increases cache hits yet causes:

- Higher Redis CPU, leading to queueing latency;
- RSS hitting the container limit due to memory overhead;
- Backend reloading rare yet very expensive data;
- Early session eviction;
- One primary shard overloading;
- Data loss in Redis Streams/locks;

then that policy **fails overall requirements**. "Optimal" must be judged against concrete business and operational goals.

## 15. Java/Jedis: Designing Cache Misses and Protecting the Backend

### 15.1. Basic Cache-Aside Pattern

Redis serves as cache, database as source of truth:

~~~mermaid
flowchart TD
    A["API GET lesson"] --> B["Redis GET cache key"]
    B --> C{"Valid payload present?"}
    C -- "Yes" --> D["Return response from cache"]
    C -- "No" --> E["Read source database"]
    E --> F{"Data found?"}
    F -- "No" --> G["Return not found per policy"]
    F -- "Yes" --> H["SET cache with TTL"]
    H --> I["Return response from database"]
~~~

This ensures eviction does not lose the data source. Yet if Redis fails with OOM/timeout, the application must explicitly choose fallback or fail, and prevent database overload.

### 15.2. Illustrative Jedis Example

Example service reading a lesson with fallback from a hypothetical data source. Exact APIs may vary by Jedis version, though the cache-aside flow is library-independent:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public final class LessonCache {
    private static final int TTL_SECONDS = 300;

    private final Jedis jedis;

    public LessonCache(Jedis jedis) {
        this.jedis = jedis;
    }

    public String getLesson(String lessonId) {
        // lessonId must be a validated internal ID.
        String key = "cache:lesson:" + lessonId;

        String cached = jedis.get(key);
        if (cached != null && isValidPayload(cached)) {
            return cached;
        }

        String fromDb = loadLessonFromAuthoritativeDatabase(lessonId);
        if (fromDb == null) {
            return null;
        }

        // Production requires wrapping Redis errors and explicit fallback policy.
        jedis.set(key, fromDb, SetParams.setParams().ex(TTL_SECONDS));
        return fromDb;
    }

    private boolean isValidPayload(String payload) {
        return payload != null && !payload.isEmpty();
    }

    private String loadLessonFromAuthoritativeDatabase(String lessonId) {
        // Illustrative only: integrate real repository/service here.
        return "{lessonId:" + lessonId + "}";
    }
}
~~~

**Limitations of the example:**

- A `Jedis` connection should not be shared concurrently across threads. Production should use an appropriate thread-safe pool/client.
- `loadLessonFromAuthoritativeDatabase` is merely an illustrative placeholder, **not a real database query**.
- Catch exceptions and govern timeouts/fallbacks per SLA; do not block APIs indefinitely.
- `isValidPayload` here is overly simplistic; production needs schema versions and data validation.
- To prevent stampedes, use per-key single-flight or stale-while-revalidate if business rules allow.
- Do not cache negative results infinitely; if using negative caching, apply a separate TTL to avoid prolonged stale data.
- `SetParams` overloads should be verified against your project's Jedis version.

### 15.3. Handling OOM Errors by Data Class

For caches backed by a source of truth, if a cache `SET` is rejected due to `noeviction`/OOM:

- Distinguish **database read succeeded** from **cache write failed**.
- Still return the valid DB data if product SLO allows.
- Emit a cache write failure metric so SRE knows caching is degraded.
- Rate-limit requests to the database to avoid stampedes.

For critical business mutations, such as updating learning progress stored solely in Redis:

- Never return "save succeeded" if the Redis write failed.
- Return a clear error or write to another transactional source by design.
- Never switch policy to `allkeys` to force writes at the expense of losing other data.

### 15.4. Avoiding Blind Write Retries

If Java sends `INCR` and loses the reply, the client is unsure whether the server executed it. Retrying without idempotency can increment twice.

Key misses from eviction **are not** a mechanism for confirming whether a request ID was processed. When business requires exactly-once, keep idempotency records in a durable/non-evictable store with a clear retention contract.

### 15.5. Which Metrics Should Be Instrumented?

A cache-aside API should emit:

~~~text
cache_read_total{domain="lesson",outcome="hit"}
cache_read_total{domain="lesson",outcome="miss"}
cache_write_total{domain="lesson",outcome="success"}
cache_write_total{domain="lesson",outcome="failure"}
cache_load_seconds{domain="lesson"}
cache_payload_bytes{domain="lesson"}
backend_query_total{domain="lesson"}
backend_query_errors_total{domain="lesson"}
~~~

Metric names are suggestions, not built-in Redis/Jedis fields. Never place user IDs or lesson payloads into high-cardinality metric labels.

## 16. Redis Cluster and Replication: Eviction Is Not Shared System-Wide

### 16.1. Each Primary Has Its Own Threshold and Hotspots

Suppose:

~~~text
Primary A: 1.9 / 2.0 GiB, evictions rising
Primary B: 0.7 / 2.0 GiB, evictions 0
Primary C: 1.1 / 2.0 GiB, evictions 0
~~~

Numbers are illustrative; Redis never borrows spare RAM from B/C for A. In a Cluster, examine memory/eviction **per primary**, slot distribution, hot keys, and rebalancing cost.

### 16.2. Replicas Do Not Shield Evicted Data

Primary evicting a key means that key is removed from the logical dataset per Redis rules. Replicas replicate mutations from the primary; never expect a replica to retain a "backup" of a key just evicted on the primary.

Replication is typically asynchronous, so failover windows also risk losing recent writes. RDB/AOF and backups do not turn `allkeys` eviction into lossless data storage.

### 16.3. Node Policies Must Align with Operational Intent

In Cluster, when slots migrate from A to B, those keys experience the target node's pressure and policy. If A uses a cache-only policy while B uses `noeviction` and is nearly full, writes can fail with OOM after resharding even though they worked previously.

Ensure aligned policy/memory budgets across nodes serving the same data domain and test before topology changes. Never conclude health solely because `CLUSTER INFO` reports `cluster_state:ok`.

### 16.4. TTL Data in Cluster

A cache key can expire or get evicted before migration/resharding completes. If the application sees `GET` return nil after `MOVED`/`ASK`, do not rush to blame Redis for mis-migrating data; check TTL, eviction metrics on the target node, and slot ownership state.

### 16.5. When to Add RAM, Add Shards, or Redesign Keys?

| Symptom | What to consider |
|---|---|
| All primaries approach memory budget | Add RAM or capacity, adjust retention |
| One primary hot, other nodes idle | Hot slots, key placement, rebalancing |
| One single key is huge | Data modeling, sensible chunking/splitting |
| High eviction yet good hit ratio, stable backend | May be a cache running properly within budget |
| Frequent OOM on `noeviction` nodes | Add capacity, trim data safely, backpressure |
| Sessions/Streams getting evicted | Wrong failure domain/policy; isolate critical state |
| RSS exceeds limit while `used_memory` below `maxmemory` | Buffers, fragmentation, persistence COW, headroom |

Switching `allkeys-lru` to `allkeys-lfu` **will not** solve every capacity issue, especially an oversized keyspace or skewed slot distribution.

## 17. Runbook When OOM or an Eviction Storm Occurs

### 17.1. What to Verify Before Intervening

1. **Which Redis node is affected?** In Cluster, pinpoint the exact primary/shard.
2. **Is eviction actually happening?** Check deltas of `evicted_keys`, `expired_keys`, and app OOM errors.
3. **What is the current policy?** `CONFIG GET maxmemory-policy`; cross-check configuration management.
4. **Which keys are eligible?** Use TTL coverage inventory and data classes; avoid load-inducing full scans.
5. **Does the dataset hold critical state?** Never switch to `allkeys` before confirming.
6. **Does RSS/container have headroom?** Inspect `used_memory_rss`, buffers, and forks.
7. **How are cache miss rates and backend load?** Check DB QPS, p99, and errors.
8. **Is there a TTL expiration/warm-up spike?** Separate expired from evicted.
9. **Was there a reshard/failover/deploy?** Newly moved slots can fill the destination node.
10. **Is there a rollback path?** Config backups, test plan, and stop criteria.

### 17.2. Interventions Matched to the Right Problem Layer

| Root cause | Appropriate mitigation | What not to do |
|---|---|---|
| Cache-only, poor policy hit ratio | Benchmark another policy, tune TTL/samples | Edit production directly without measuring |
| Cache misses overloading DB | Single-flight, rate limiting, warming | Increase retries infinitely |
| Volatile policy out of eligible keys | Fix TTL coverage, isolate cache/instances | Only raise `maxmemory-samples` |
| Critical state getting evicted | Isolate state, redesign store, restore/reconcile if needed | Use LRU/LFU hoping keys survive |
| OOM on `noeviction` | Scale capacity, backpressure, controlled retention | Switch to `allkeys` and delete state |
| Excessively high RSS | Check buffers, fragmentation, COW, host limits | Set `maxmemory` equal to hard memory limit |
| One hot shard | Analyze keys/slots, reshard per runbook | Add RAM to unpressured shards |
| Event stream growing steadily | Business-approved retention/trimming | Let eviction drop streams arbitrarily |

### 17.3. Steps for Rolling Out a New Policy

**Prepare:** inventory key classes, data owners, critical state classification, TTLs, and RPO needs. Capture a sufficiently long baseline.

**Lab:** replay anonymized data/traces, benchmark policies under identical `maxmemory` and workload; measure hit ratio, miss cost, p99, DB QPS, and pressure.

**Canary:** if architecture allows, test on one rebuildable cache instance/small traffic slice. Never expose non-losable state to canary eviction.

**Monitor:** track before/after metrics and abort thresholds: rising OOMs, abnormal session misses, DB overload, p99 regression, corrupted data.

**Rollback:** restore previous policy/config and traffic, while assessing evicted keys. **Rolling back config does not resurrect deleted keys**; rebuild from source and reconcile.

### 17.4. Do Not Use CONFIG SET as an Unplanned Firefighting Tool

`CONFIG SET maxmemory-policy allkeys-lru` can make Redis start evicting keys from every namespace as soon as memory is needed. It impacts not only new requests but also the existing dataset on the node. One instant command can cause data loss unrecoverable from Redis.

If critical state exists, **never** switch policy to `allkeys` just to silence OOM errors without a data decision and recovery plan.

## 18. Hands-On Exercises: Choosing Policies with Evidence

**Scope:** all configuration-changing operations must run on a **dedicated lab/staging** Redis. Never run `CONFIG SET maxmemory`, switch policies, run `FLUSHALL`, or trigger eviction storms on user-facing instances. All data/TTL/key paths are illustrative; for important data maintain backups and isolated test environments.

### Exercise 1 — Classify Data Tiers

Given 8 key groups: lesson cache, search cache, session, one-time token, rate limit, leaderboard, Stream job, and progress counter.

**Requirement:** mark which keys can be evicted early; which have rebuild sources; which must survive until TTL expiry; which require durable state. Choose one or two suitable Redis deployments and explain why one global prefix-based policy does not work.

### Exercise 2 — Compare Expiration and Eviction

On a lab Redis:

~~~redis
SET lab:temp:1 value EX 3
TTL lab:temp:1
~~~

After waiting appropriately, check `GET`/`TTL`. Read `INFO stats` before and after to observe expiration; then in another test, generate enough pressure with cache data to measure eviction.

**Requirement:** distinguish `expired_keys` and `evicted_keys`; explain why a key with TTL can be evicted before its expiration time.

### Exercise 3 — TTL Coverage and Volatile Policies

~~~redis
SET lab:cache:with-ttl a EX 600
SET lab:cache:no-ttl b
SET lab:session:u42 active EX 1800
TTL lab:cache:with-ttl
TTL lab:cache:no-ttl
TTL lab:session:u42
~~~

**Requirement:** determine which keys are eligible under `volatile-lru`/`volatile-lfu`/`volatile-ttl`. Why is the session with TTL **not protected** merely by its `session:` prefix?

### Exercise 4 — SET and KEEPTTL

~~~redis
SET lab:cache:keep one EX 300
TTL lab:cache:keep
SET lab:cache:keep two
TTL lab:cache:keep
~~~

**Requirement:** explain why the second `SET` command clears the TTL. Redesign the update using `SET ... KEEPTTL` if supported by your Redis version, or use expire options fitting your contract.

### Exercise 5 — Calculate Hit Ratio from Deltas

Given metrics:

~~~text
t0: hits=500,000, misses=100,000, evicted=2,000
t1: hits=680,000, misses=120,000, evicted=6,500
Measurement window: 10 minutes
~~~

**Requirement:** compute windowed hit ratio, miss ratio, and evictions/s; contrast with cumulative hit ratio since Redis startup. Recalculate if `keyspace_hits` reset due to a Redis restart and state how to detect resets.

### Exercise 6 — Temporal Locality and LRU

Create an access trace in the lab with `lesson:A–D`: learners re-read A/B repeatedly in a session, then iterate new data.

**Requirement:** predict when `allkeys-lru` helps; test under memory pressure, observing `evicted_keys` and hit ratio. Why can you not predict the exact evicted key every time due to approximate LRU?

### Exercise 7 — LFU and One-Hit Scans

Create a trace with 100 hot keys repeated many times plus 10,000 random keys read once. Compare `allkeys-lru` and `allkeys-lfu` on lab Redis under identical memory/configs.

**Requirement:** measure hit ratio after warm-up, during the scan, and after the scan ends. Explain LFU decay and why LFU counters are not treated as true access counts.

### Exercise 8 — Fast-Shifting Hot Sets

In phase 1, keys in group A are accessed repeatedly; in phase 2, group B becomes the hot set while A stops being read.

**Requirement:** compare adaptation speed of LRU vs. LFU across different decay settings. Which policy recovers hit ratio faster in your trace? Do not answer from an algorithm name alone without measuring.

### Exercise 9 — Random and volatile-ttl

Suppose three keys have remaining TTLs of 10 seconds, 30 minutes, and no TTL; the 10-second key is the hottest.

**Requirement:** compare eligible key sets and possible selection orders under `volatile-ttl`, `volatile-random`, and `allkeys-random`. Why does `volatile-ttl` not directly optimize hit ratio?

### Exercise 10 — noeviction and OOM

On an isolated lab Redis configured with a small budget and `noeviction`, write cache data with test payloads until crossing the limit. Observe responses and client logs.

**Requirement:** distinguish an OOM write error from eviction data loss; design a Java API's reaction when the source database has data yet Redis cache writes fail. Why does `noeviction` not mean Redis writes always succeed?

### Exercise 11 — Memory Overhead and RSS

Read:

~~~redis
INFO memory
CONFIG GET maxmemory
INFO stats
~~~

**Requirement:** distinguish `used_memory`, `used_memory_rss`, `mem_fragmentation_ratio`, and `mem_not_counted_for_evict`. Sketch a container memory budget and explain why `maxmemory` should not be set equal to the host limit.

### Exercise 12 — The Large Key Problem

There are 10,000 small 1 KiB keys and 50 large 1 MiB keys. Some large keys are read only once, whereas small data is read repeatedly.

**Requirement:** explain why request-based hit ratio and RAM cost do not always correlate. Propose sampled `MEMORY USAGE` checks, admission tuning, or cache splitting.

### Exercise 13 — Cluster with One Hot Shard

A Redis Cluster has three primaries at 95%, 35%, and 45% memory budget respectively; primary A evicts continuously while primaries B/C do not evict.

**Requirement:** measure `INFO memory` per node, inspect slot/key distribution, and explain why changing `maxmemory-policy` across the cluster may not resolve the hotspot. Propose rebalancing/redesigning hash tags.

### Exercise 14 — Sessions and Idempotency

A service stores sessions with a 30-minute TTL and idempotency records with a 24-hour TTL alongside TTL caches. Product requires no random logouts and no duplicate payment processing.

**Requirement:** why is `volatile-lru` still dangerous? Design failure-domain separation, `noeviction`/retention, and an authoritative transaction source. Contrast the impact of a cache miss vs. an idempotency record miss.

### Exercise 15 — Miss-Cost-Aware Benchmark

Given two workloads both at 90% hit ratio: cache A has 2 ms miss latency, cache B has 200 ms miss latency.

**Requirement:** compare backend cost, p99, and potential data source overload. Build a policy evaluation report including hit ratio, evictions/s, p95/p99, DB QPS, error rate, and memory headroom.

### Exercise 16 — Policy Rollback Drill

In a cache-only Redis lab, test switching policies after capturing a baseline; record configs, state, evicted keys, and backend metrics.

**Requirement:** when reverting to the old policy, do evicted keys automatically return? What needs cache rebuilding/warming and monitoring before declaring rollback successful?

## 19. Self-Check Questions

1. How does eviction differ from expiration?
2. Must a key with a 30-minute TTL survive a full 30 minutes if the policy permits eviction?
3. What does `noeviction` prevent and what does it not prevent?
4. Which policies evaluate all keys? Which evaluate only keys with expire?
5. Why does the `cache:` prefix not automatically make a key eligible for volatile eviction?
6. How do `allkeys-lru` and `allkeys-lfu` differ in their recency/frequency concepts?
7. Why can you not predict the exact key evicted by a Redis LRU pass?
8. Is Redis's LFU counter an exact access count?
9. Which LFU parameters govern frequency growth/decay?
10. Zipfian access and one-hit scans typically suggest which candidate?
11. When can hot sets shifting by the minute put LFU at a disadvantage?
12. Under which access patterns is `allkeys-random` appropriate?
13. Which criterion does `volatile-ttl` optimize? Does it directly maximize hit ratio?
14. If Redis has no keys with expiration, what can happen to `volatile-lru` when RAM fills up?
15. Why are sessions with TTL still prone to eviction under volatile policies?
16. Should `allkeys-lru` be used for Redis Streams holding unprocessed jobs?
17. What security/logic risks arise if rate-limit keys are evicted early?
18. How can Redis `SET key value` alter an existing expiration?
19. What is the hit ratio formula? Why must it be computed over deltas?
20. How can `keyspace_hits` and `keyspace_misses` differ from business cache hit ratio?
21. Which causes do `expired_keys` and `evicted_keys` distinguish?
22. Is a high eviction rate always a Redis cache bug?
23. Does flat `evicted_keys` prove there are no OOM/write failures?
24. Why can a higher cache hit ratio yield worse p99 and DB cost?
25. How do key sizes and overhead affect policy selection?
26. Does `used_memory` equal `used_memory_rss`?
27. Is `maxmemory` a hard RSS/container limit?
28. Why is headroom needed for replication/AOF buffers and fork COW?
29. Does each Redis Cluster primary have its own eviction budget, or does the cluster pool all RAM automatically?
30. How can a hot hash tag starve one shard of RAM while other shards have slack?
31. Is a Redis replica a backup for keys evicted on the primary?
32. What should Java cache-aside do if Redis `GET` misses while the database is healthy?
33. What should Java do when writing critical progress hits OOM?
34. Why can retrying `INCR` after a timeout be unsafe?
35. Which metrics besides hit ratio should policy benchmark conclusions rely on?
36. When changing a production policy, why does rolling back config not restore evicted keys?
37. What signs call for splitting caches and critical data into two deployments?
38. What kind of disaster do TTL jitter and request coalescing help mitigate when misses spike?
39. When should `noeviction` be chosen while still investing in backpressure and capacity alerts?
40. State a four-step procedure for evaluating a new policy before rollout.

## 20. Summary and Selection Checklist

| Practical question | Decision direction |
|---|---|
| Are all keys rebuildable caches? | Benchmark `allkeys-lru`/`allkeys-lfu` |
| Stable hot set, heavily skewed distribution? | Try `allkeys-lfu`, inspect decay |
| Users frequently revisit recently opened data? | Try `allkeys-lru` |
| Near-uniform access, equivalent key values? | Random can serve as a baseline |
| Enough evictable TTL keys? | Volatile group only when eligible set is understood |
| Does remaining TTL reflect cache value? | Consider `volatile-ttl` |
| Must sessions, locks, quotas, idempotency never be lost early? | Separate from cache eviction domain |
| Streams or hard-to-rebuild state? | `noeviction`/durable store + capacity/backpressure |
| One shard's memory growing very fast? | Inspect slot/key placement first |
| Hit ratio rising yet p99 degrading? | Measure miss cost, DB saturation, key sizes |
| RSS close to container limit? | Leave headroom and analyze buffers/fragmentation/COW |
| `noeviction` hitting OOM? | Do not blindly switch to `allkeys` and delete state |
| Volatile policy out of eligible keys? | Audit TTL coverage and data-separation architecture |
| Changing policies? | Have baseline, lab, canary, rollback, and data recovery |

### Operational Checklist for Redis Caches

- [ ] Confirmed Redis cache **does not hold the sole source of truth**.
- [ ] Have a reload source when keys are evicted/expired.
- [ ] Picked LRU/LFU from traces and benchmarks, not policy names alone.
- [ ] Report hit ratio by time window and cache tier.
- [ ] Measure p95/p99, DB QPS, backend errors, and miss cost.
- [ ] Set/preserve TTL properly when `SET` updates data.
- [ ] Verified the volatile eligible set; do not expect prefixes to protect keys.
- [ ] `maxmemory` sits below physical RAM budget after reserving headroom.
- [ ] Monitor `used_memory`, RSS, fragmentation, eviction, and expiration.
- [ ] Track Cluster shards independently.
- [ ] Handle sessions, rate limits, idempotency, and Streams per their own data requirements.
- [ ] Have OOM handling and backpressure in Java clients.
- [ ] Tested hot-set shifts, one-hit scans, and TTL bursts.
- [ ] Have rollback and cache rebuild procedures if keys are deleted.
- [ ] Never use eviction as a mechanism to recover data from backups.

**Remember:** choosing `maxmemory-policy` is a choice **about data risk and access economics**, not merely algorithms. `allkeys-lru` fits many caches with temporal locality; `allkeys-lfu` is worth testing when access frequencies skew sharply with hot keys; `volatile-*` policies select only keys with expiration rather than knowing which keys are critical sessions; `noeviction` protects keys from eviction yet can reject writes when the memory budget is exhausted. To choose well, **classify data → measure traces/hit ratio and miss cost → benchmark under realistic memory budgets → verify SLOs and recovery**. When critical data and caches have conflicting needs, separating deployments is usually safer than forcing one shared policy. Eviction, expiration, RSS, Redis Cluster hotspots, and persistence must be observed as related yet distinct concerns.
