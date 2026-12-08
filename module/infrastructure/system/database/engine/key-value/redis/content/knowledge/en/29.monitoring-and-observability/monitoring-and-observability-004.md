# Hit Rate, Miss Rate, Expired Keys, and Evicted Keys in Redis

An online learning platform uses Redis to cache course details, count visits, store TTL-backed sessions, and handle high-speed data. When APIs slow down or the backing database sees rising load, operators often ask: **Is Redis caching effectively? Are keys disappearing due to normal expiration or RAM shortage? How many real cache misses happened in the past five minutes?** These questions cannot be answered accurately by looking at the current key count alone or a single `used_memory` figure.

Redis exposes four crucial counters in `INFO stats`: **`keyspace_hits`, `keyspace_misses`, `expired_keys`, and `evicted_keys`**. The first two track how often Redis found or missed keys on server-counted lookup paths; the latter two explain **why keys were removed**: TTL expiration or eviction under memory management. Read properly, they reveal cache miss storms, poorly sized TTLs, cache-aside bugs, and `maxmemory` pressure.

This lesson belongs to the **Monitoring and Observability** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, connecting String, Hash, Set, Sorted Set, Streams, TTL, cache design, replication, Redis Cluster, and Java clients. It covers measuring, computing windowed rates, alerting, distinguishing Redis statistics from true application cache hit ratios, and practicing in an isolated Docker lab.

**Core takeaway:** a cumulative counter is **not** a per-second rate; `expired_keys` is **not** `evicted_keys`; and Redis `keyspace_hits` does **not** equal the proportion of HTTP requests served entirely from cache.

## 1. Four Counters Answering Four Different Questions

First command to inspect:

```redis
INFO stats
```

The output may include lines like:

```text
# Stats
keyspace_hits:120000
keyspace_misses:30000
expired_keys:1500
evicted_keys:140
```

These are **hypothetical numbers** for explanation, not measurements from a live instance.

| Counter | Nature | Question Answered | What It Cannot Conclude Alone |
| --- | --- | --- | --- |
| `keyspace_hits` | Cumulative counter of server-tracked key lookups that succeeded | How many times did tracked lookup paths find the key? | How many HTTP requests were served by cache |
| `keyspace_misses` | Cumulative counter of server-tracked key lookups that missed | Which lookups missed keys, found expired keys, or uncached entries? | Exact count of real SQL queries |
| `expired_keys` | Total keys removed by Redis expiration | How many keys were removed due to TTL since start/stats reset? | How many keys currently have TTL or will expire soon |
| `evicted_keys` | Total keys reclaimed by Redis memory eviction policy | Did eviction occur under memory pressure? | How many keys expired by TTL or how many bytes of RAM were freed |

**Key point:** these counters **accumulate since the Redis process started or stats were reset**. Seeing `keyspace_hits:120000` does not mean Redis is serving **120,000 hits/sec**. To measure recent rate and hit ratio, **compute the difference between two timestamps**.

## 2. Redis Hits and Misses Differ from Application Cache Hits

Consider:

```redis
SET edu:course:42:title "Redis Fundamentals"
GET edu:course:42:title
GET edu:course:404:title
```

The first `GET` normally returns a value; the second returns `nil` because the key does not exist. Such lookups update Redis's hit/miss statistics. However, **not every Redis command maps 1:1 to a single lookup**:

- A single `MGET` can look up multiple keys in one command.
- Multi-key `EXISTS`, Lua/Functions, or other data structures follow their own accounting paths.
- One HTTP request may issue multiple Redis commands, or zero Redis calls if served by a Java L1 cache.
- Finding a key does not guarantee the payload has the **latest version** or valid business semantics.
- A key miss can be **expected behavior**, such as looking up a nonexistent ID, rather than an incident.

### Two Different Cache Flows

```mermaid
flowchart TD
    A["HTTP request"] --> B{"In JVM L1 cache?"}
    B -->|"HIT"| C["Return response"]
    B -->|"MISS"| D{"Redis GET"}
    D -->|"HIT"| E["Populate L1, return response"]
    D -->|"MISS"| F["Database / source of truth"]
    F --> G["Populate Redis and L1 per policy"]
    G --> C
    E --> C
```

Redis **never sees requests absorbed by L1**. Therefore:

| Measurement | Source | Appropriate Denominator |
| --- | --- | --- |
| **Redis keyspace hit rate** | `INFO stats` | Server-recorded keyspace hits + misses |
| **L1 cache hit rate** | Caffeine / Java client | L1 lookups |
| **Application L2 Redis hit rate** | Cache-aside layer instrumentation | Requests reaching Redis per cache logic |
| **End-to-end cache effectiveness** | App metrics + database metrics | Cacheable requests / calls falling back to source |

Never claim "95% HTTP cache hit rate" solely because Redis reports a 95% keyspace hit rate.

## 3. Computing Hit Rate and Miss Rate from Counter Deltas

Over an observation interval with no Redis restart or stats reset:

\[
\Delta H = H_{t_1}-H_{t_0},\qquad
\Delta M = M_{t_1}-M_{t_0}
\]

\[
\mathrm{HitRate} = \frac{\Delta H}{\Delta H+\Delta M}\times100\%,\qquad
\mathrm{MissRate} = \frac{\Delta M}{\Delta H+\Delta M}\times100\%.
\]

When \(\Delta H+\Delta M=0\), **zero lookups occurred in the window**: display hit rate as **N/A or undefined**, never force 0% or 100%.

### Calculation Example Over a 60-Second Window

| Counter | At 10:00 | At 10:01 | Delta |
| --- | ---: | ---: | ---: |
| `keyspace_hits` | 120,000 | 123,600 | **3,600** |
| `keyspace_misses` | 30,000 | 30,400 | **400** |
| `expired_keys` | 1,500 | 1,550 | **50** |
| `evicted_keys` | 140 | 158 | **18** |

Calculation:

\[
\mathrm{HitRate}=\frac{3600}{3600+400}=90\%,\qquad
\mathrm{MissRate}=10\%.
\]

Rates:

\[
\begin{aligned}
\mathrm{Hit/s} &= 3600/60=60\\
\mathrm{Miss/s} &= 400/60\approx6.67\\
\mathrm{Expired/s} &= 50/60\approx0.83\\
\mathrm{Evicted/s} &= 18/60=0.30.
\end{aligned}
\]

**Correct reading:** 90% is the **hit ratio during that 60-second window**, not Redis's lifetime figure, and it does not mean the 10% misses caused exactly 400 SQL queries.

### Pre/Post-Deploy Deltas Are More Useful Than Lifetime Totals

```text
Pre-deploy : hit rate 96%, miss/s 8, DB qps stable
Post-deploy: hit rate 71%, miss/s 150, DB qps rising
```

This shift suggests changes in cache key format, TTL, warm-up, workload mix, or invalidation. To pinpoint root cause, check **which API, node, and key pattern** changed rather than blaming all misses on a cache outage.

## 4. Why Not Use Cumulative Lifetime Counter Ratios Directly?

If Redis has run for 30 days, lifetime hits and misses carry massive historical weight. A sudden drop over 5 minutes gets diluted:

```text
First 30 days: hits 9,900,000, misses 100,000 -> 99% lifetime
Next 5 mins  : hits 100, misses 900             -> 10% recent
```

Combined over the whole lifetime, the ratio still hovers near 99%, hiding that **the cache was nearly ineffective during the last 5 minutes**. Dashboards should therefore plot:

- Hit/s and miss/s over 1–5 minute windows.
- Hit rate and miss rate over 5–15 minute windows.
- Ratio of Java requests falling back to the database.
- Breakdown by shard, service, environment, and deployment markers.

### Counter Resets and Restarts

A Redis restart, failover, `CONFIG RESETSTAT`, or exporter target change can make counters **drop**. Naive subtraction yields negative deltas, which never mean "negative misses."

**Rule:** detect resets and start a new window; in Prometheus, `rate()` handles observed counter resets per Prometheus semantics. Never apply `max(t1 - t0, 0)` everywhere and claim accurate measurement across restarts, as it hides activity before/after the reset.

A node or pod label alone is **not enough** if an IP or endpoint is reused by a new process. Attach process uptime, role, and identity where possible.

## 5. expired_keys: Keys Removed Because Their TTL Elapsed

Redis supports key TTLs:

```redis
SET lab:obs:otp:123 "temporary" EX 30
TTL lab:obs:otp:123
PTTL lab:obs:otp:123
```

Once the deadline passes, the key is no longer valid. Redis removes expired keys via **lazy expiration** on access or **active expiration** during periodic sampling cycles. `expired_keys` increments when the server actually removes a key via expiration, **not necessarily at the exact instant the clock crosses TTL 0**.

| Command/Field | Meaning |
| --- | --- |
| `EXPIRE key seconds` | Set relative TTL in seconds |
| `PEXPIRE key ms` | Set relative TTL in milliseconds |
| `SET key value EX seconds` | Create/overwrite key with TTL |
| `TTL key` | Remaining TTL in seconds |
| `PTTL key` | Remaining TTL in milliseconds |
| `PERSIST key` | Remove expiration from an existing key |
| `INFO keyspace` | Total keys and keys with expiry per database |
| `INFO stats` `expired_keys` | Total keys actually expired/removed via expiration |

### Three Special Cases of TTL

```redis
TTL lab:obs:otp:123
```

- Returns `-2`: key does not exist (never existed or already removed).
- Returns `-1`: key exists but **has no expiration**.
- Returns a non-negative integer: remaining seconds (subject to rounding/granularity).

**Do not infer from `expired_keys` that exactly that many keys were assigned a TTL today.** It counts cumulative removals due to expiration, whereas `INFO keyspace` shows the current state at sample time.

## 6. Lazy Expiration and Active Expiration

Redis does not allocate a separate OS timer for every key with a TTL. It combines two main mechanisms:

**Lazy expiration:** when a command accesses an expired key, Redis checks the deadline and deletes the key rather than returning stale data.

**Active expiration:** Redis periodically samples keys with expirations and removes expired ones even if nobody reads them.

```mermaid
flowchart TD
    A["Key with TTL"] --> B{"Deadline reached?"}
    B -->|"No"| C["Still valid"]
    B -->|"Yes"| D{"Read request arrives?"}
    D -->|"Yes"| E["Lazy expire; key no longer valid"]
    D -->|"No"| F["Active expire detects in cycle"]
    E --> G["Increment expired_keys on removal"]
    F --> G
```

### Why Might the Counter Grow Slowly?

- No keys have actually reached their deadlines yet.
- Keys were removed by `DEL`, `UNLINK`, or overwritten without TTL before expiry.
- Active expiration has not yet scanned all expired keys.
- Redis just restarted and counters reset.
- You are reading the counter on a **different node** from the one holding the keys.

**Note on replication:** primary and replica expiration mechanisms serve replication consistency in distinct ways; do not sum `expired_keys` across primary and replicas and call it unique business keys expired system-wide.

### Keys with Expiry Are Not expired_keys

```redis
INFO keyspace
```

Example:

```text
# Keyspace
db0:keys=100000,expires=75000,avg_ttl=420000
```

`keys` is the current key count in that database, `expires` is the current count of keys with expirations, and `avg_ttl` is Redis's estimated average TTL (typically in milliseconds)—**not** the number of keys expiring per second. Output varies by Redis version and dataset.

## 7. Evicted Keys: Keys Reclaimed Due to Memory Pressure

**Eviction** occurs when Redis manages memory per `maxmemory` and `maxmemory-policy`, potentially removing keys **before their TTL finishes**, or even removing keys with no TTL if the policy allows.

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

Common policies:

| Policy | Candidate Keys | Semantics |
| --- | --- | --- |
| `noeviction` | None chosen automatically | Memory-allocating writes can return OOM |
| `allkeys-lru` | All keys | Approximate least recently used |
| `allkeys-lfu` | All keys | Approximate least frequently used |
| `allkeys-random` | All keys | Random selection |
| `volatile-lru` | Only keys with TTL | Approximate LRU among TTL keys |
| `volatile-lfu` | Only keys with TTL | Approximate LFU among TTL keys |
| `volatile-ttl` | Only keys with TTL | Prefer keys with nearest expiration |
| `volatile-random` | Only keys with TTL | Random among TTL keys |

`evicted_keys` counts **keys removed by the eviction policy**; it does **not** report bytes freed or keys deleted via `DEL`.

### Business Risk of Eviction

If Redis stores only cache data rebuildable from PostgreSQL, eviction causes cache misses and extra backend load. However, if Redis holds **critical sessions, locks, access permissions, business counters, or unprocessed Stream events**, automatic eviction can lose state or violate application invariants.

**Never switch `maxmemory-policy` to `allkeys-lru` in production just to stop OOM errors** when Redis holds data that must not be lost. When data classes have different durability requirements, **separate cache instances/clusters from stateful Redis**.

## 8. Expired, Evicted, Deleted, and Overwritten Differ

| Scenario | Increments `expired_keys`? | Increments `evicted_keys`? | Example |
| --- | --- | --- | --- |
| Key expires and Redis removes it via expiration | **Yes** | Not for eviction | `SET k v EX 1` then expires |
| Redis reclaims key under `maxmemory` policy | Not for TTL expiry | **Yes** | `allkeys-lru` exceeding budget |
| Application runs `DEL k` | No (not expiration) | No (not eviction) | Explicit delete |
| Application runs `UNLINK k` | No (not expiration) | No (not eviction) | Asynchronous memory free |
| `SET k newValue` replaces value | Not counted as expire | Not counted as evict | Overwrite (may also change TTL) |
| `PERSIST k` removes TTL | No | No | Key remains persistent |
| `FLUSHDB`/`FLUSHALL` | Direct wipe, not expiration | Not eviction | Dangerous admin action |

**A key can be evicted before its TTL expires.** It will not be double-counted later as "expired" just because it once had a TTL. Similarly, cache keys removed by application invalidation are not evidence that Redis is out of RAM.

### Key Eviction vs. Client Eviction

Newer Redis versions may expose metrics for **client eviction** when client memory limits are exceeded; that mechanism is distinct from **key eviction**. When building dashboards, verify field names and versions, and never merge disconnected clients into `evicted_keys`.

## 9. Both Counters Rising Together: Same Cause?

An instance with short TTLs and a tight `maxmemory` budget can see **both `expired_keys` and `evicted_keys` rise**:

```text
09:00  Cache keys populated, 10-minute TTL
09:05  Traffic spike + many new keys -> maxmemory pressure
09:06  Some keys evicted before TTL expires
09:10  Remaining keys reach deadline and expire
```

These are **two distinct key sets and removal reasons**, not Redis "removing the same key twice." Separate causes by analyzing TTL policies, new key creation rates, `used_memory`, `maxmemory`, and traffic timelines.

### Interpretation Matrix

| Hit Rate | Expired/s | Evicted/s | Initial Hypothesis |
| --- | --- | --- | --- |
| High | Normal | Near 0 | Cache may be healthy; still verify data freshness |
| Dropping | Spiking | Near 0 | TTL too short, synchronized batch expiry, workload shift |
| Dropping | Low | Spiking | Memory pressure, eviction policy, keyspace churn |
| Dropping | Low | Near 0 | Cold start, changed key format, nonexistent IDs, invalidation, `noeviction`/OOM |
| High | Spiking | Spiking | Cache still getting hits but high churn; check downstream & RAM |
| High | Near 0 | Near 0 | Cache may be stable **or** TTLs were forgotten on expiring data |

This is an **investigation guide**, not an automatic rule mapping four numbers to one root cause. Two identical ratios can reflect completely different workloads.

## 10. High Hit Rate Can Still Have Terrible Performance

Suppose Redis hit rate is 99%, yet an API still takes 300 ms:

```text
GET request -> Redis HIT
                 |
                 +--> 10 MiB JSON value
                 +--> Heavy network transfer
                 +--> Java deserialization / GC
                 +--> Large HTTP response
```

Or:

```text
Redis hit rate = 99%
100,000 Redis lookups/s
=> ~1,000 misses/s
=> if every miss triggers an expensive SQL query, PostgreSQL can still overload.
```

**A pretty percentage hides absolute miss volume.** Always measure together:

- Absolute `keyspace_hits/s` and `keyspace_misses/s`.
- Redis/client p50/p95/p99 latency and timeouts.
- Bytes in/out, payload sizes, command mix (`INFO commandstats`).
- Java pool wait, L1 cache hit/miss, deserialization.
- Database QPS, CPU, heavy queries, concurrency.
- Eviction/expiration rates, keyspace state, and memory.

If Redis serves stale cached data, a higher hit rate **can actually mask consistency bugs**. Cache effectiveness must always pair with **freshness and correctness**, never optimizing hit counts in isolation.

## 11. Low Hit Rate Is Not Always a Bug

In some workloads, misses are completely expected:

- APIs checking nonexistent course codes that routinely return 404.
- Event ingestion pipelines checking every new event ID on first arrival.
- Cache right after startup, before warm-up.
- Keys given very short TTLs due to strict freshness requirements.
- Write-heavy workloads (`SET`/`XADD`) with few tracked key lookups.
- Requests intercepted by an L1 cache so only hard/unseen keys reach Redis L2.

For example, if L1 achieves a 95% hit rate, Redis L2 only sees 5% of total traffic—often the long tail of unseen keys. **A low Redis keyspace hit rate does not by itself prove end-to-end caching failed**.

### Evaluating Properly

Set expectations per **data class and API**:

| Category | What Hit/Miss Means | Metrics to Compare Against |
| --- | --- | --- |
| Long-lived catalog cache | High hits expected after warm-up | DB fallback, TTL, version |
| Session store | Misses may mean expired or unauthenticated sessions | Logout rate, auth errors, SLA |
| Negative lookup | Misses on Redis might benefit from negative caching | Abuse prevention, short TTL, correctness |
| Write-heavy counters | Hit/miss may not reflect main throughput | `INCR` QPS, p99, replication |
| Queue/Stream | Hit rate is not a primary SLI | Stream lag, PEL, throughput, failures |

Never enforce a blanket "95% hit rate" rule across Redis instances serving different roles.

## 12. Cache-Aside: Connecting Redis Misses to Database Load

A standard cache-aside flow:

```mermaid
flowchart TD
    A["Java GET cache key"] --> B{"Key in Redis?"}
    B -->|"HIT"| C["Deserialize / return result"]
    B -->|"MISS"| D["Read PostgreSQL"]
    D --> E{"Data found?"}
    E -->|"Yes"| F["SET EX cache key, return data"]
    E -->|"No"| G["404 / controlled negative cache"]
```

One Redis keyspace miss does **not** necessarily produce one SQL query because:

1. Java may coalesce concurrent requests via single-flight.
2. Another cache layer or validation step may short-circuit before hitting the DB.
3. One miss may trigger multiple SQL queries rather than one.
4. Negative caching handles "not found" states separately.
5. One HTTP request may fetch multiple keys with a mix of hits and misses.

**Instrumenting the cache-aside layer** is the only accurate way to measure how much DB load Redis misses generate. Four Redis counters alone cannot deduce exact SQL fallback ratios.

### Cache Stampede

When an ultra-hot key's TTL expires, thousands of Java requests can miss simultaneously:

```text
Hot key TTL expires
    -> many concurrent Redis MISSES
    -> many concurrent reads to the same PostgreSQL row
    -> DB pool exhausted / latency spikes
```

Mitigations:

- **Single-flight / request coalescing** within the JVM or via appropriate coordination.
- **TTL jitter** so independent keys do not all expire at the exact same second.
- **Rate-limited pre-warming** for ultra-hot keys.
- **Stale-while-revalidate** when business logic permits brief stale responses.
- **Short-TTL negative caching** for missing keys, carefully respecting access permissions and source updates.
- Backpressure and circuit breakers when the DB is overloaded.

**Never extend TTLs indefinitely just to boost hit rate** when data must stay fresh.

## 13. TTL Jitter: Boosting Hit Rate Is Not the Only Goal

Suppose 50,000 keys are populated in one batch, each with an exact 600-second TTL. Ten minutes later, all expire together, causing a miss spike.

Adding TTL jitter:

```text
Nominal TTL = 600 s
Actual TTL  = 540..660 s, chosen appropriately per key/deployment
```

If business rules cap max TTL at **600 seconds**, do not extend it to 660 seconds; stay within the upper bound (e.g., 540..600 seconds). Jitter is valid only when it respects **freshness, SLAs, and security**.

```java
import java.util.concurrent.ThreadLocalRandom;

public class CacheTtlPolicy {
    // Actual TTL falls within [540, 600] seconds.
    public static long ttlSeconds() {
        return ThreadLocalRandom.current().nextLong(540, 601);
    }
}
```

This Java snippet only generates TTL values; **do not apply random jitter to sensitive sessions or tokens with fixed business lifetimes**, and do not use it as a replacement for invalidation. Before deploying, verify the cache layer/driver actually writes keys with the intended TTL.

## 14. Eviction Rate and Memory: Why More Metrics Are Needed

Rising `evicted_keys/s` is an important clue, but insufficient on its own:

```redis
INFO memory
INFO stats
INFO keyspace
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Related fields:

| Field | Question |
| --- | --- |
| `used_memory` | How many bytes is Redis's allocator managing? |
| `used_memory_rss` | How much resident RAM is the process holding? |
| `maxmemory` | What threshold triggers eviction? |
| `maxmemory_policy` | Which keys are eligible for eviction? |
| `mem_not_counted_for_evict` | Which buffers are excluded from eviction calculations? |
| `evicted_keys` | Cumulative evicted keys? |
| `evicted_clients` (if present) | How are client/buffer evictions behaving separately from keys? |
| `expired_keys` | Is expiration driving most key churn? |
| `INFO keyspace` | How many keys exist currently, and how many have TTL? |

**`maxmemory` is not a hard ceiling on total RSS**. Redis also uses memory for buffers, allocator fragmentation, replication, AOF/RDB fork copy-on-write (CoW), and OS/container overhead. Even with zero evictions, Redis can still get `OOMKilled` if host/cgroup limits are tight.

### The noeviction Case

With `maxmemory-policy noeviction` and managed memory exceeding the limit, `evicted_keys` stays flat because Redis **refuses to evict keys**. Instead, commands requiring new memory return OOM errors. Therefore:

> `evicted_keys/s = 0` does not guarantee "Redis has no RAM pressure."

Simultaneously track **write errors, application exceptions, memory headroom, replication buffers, cgroup usage, and latency**.

## 15. Tracking expired_keys to Diagnose TTLs and Growth

If `expired_keys/s` surges, possible reasons include:

1. A batch of keys with identical TTLs expired together.
2. Creation of TTL-backed keys increased with traffic.
3. TTLs were configured shorter than intended after a deploy.
4. Redis caught up on expired keys during an active expiration cycle.
5. The application changed key prefixes/formats, letting old keys expire naturally.

Not every spike is bad. An active TTL-based cache can generate **large daily `expired_keys`** while operating normally. What matters is **rising miss volume, database load, expiration CPU, and freshness guarantees**.

Some Redis versions also expose `expired_stale_perc`, `expired_time_cap_reached_count`, or `expire_cycle_cpu_milliseconds`. These help diagnose active expiration effort during mass expirations; **do not assume every version exposes them**, and never change `active-expire-effort` in production from a single isolated alert.

### Checking a Cache Key's Lifecycle

```redis
SET lab:obs:course:42 "Redis" EX 120
TTL lab:obs:course:42
PERSIST lab:obs:course:42
TTL lab:obs:course:42
EXPIRE lab:obs:course:42 60
TTL lab:obs:course:42
```

If `PERSIST` succeeds, the key remains without a TTL and `TTL` returns `-1`. After `EXPIRE`, `TTL` becomes positive again while the key exists. **Never run `PERSIST` on production cache/session keys unintentionally**, as it prevents them from expiring as designed.

## 16. Periodic Measurement: Metric Sources and Labels Map

An observability setup should collect:

| Source | Metrics | Labels to Keep |
| --- | --- | --- |
| `INFO stats` | hits, misses, expired, evicted, ops/s | Environment, node, role, timestamp |
| `INFO memory` | `used_memory`, RSS, `maxmemory`, buffers | Node/shard, host/container |
| `INFO keyspace` | keys, expires, `avg_ttl` per DB | DB, node |
| `INFO replication` | Primary/replica, offset, link | Role, primary, shard |
| Java cache layer | L1 hits/misses, L2 lookups, DB fallback | Service, API, cache name |
| Java Redis client | RTT, timeouts, pool wait, retries | Command, endpoint, outcome |
| PostgreSQL / source | Query rate, p99, connection usage | Service, DB, query family |

**Never emit individual Redis keys as time-series labels.** Millions of users or keys cause cardinality explosion and destabilize monitoring itself. Label by **key template**, cache name, or tenant cohort, and use controlled sampling when investigating specific hot keys.

### Scrape Interval and Rate Windows

For example, scrape every **15 seconds** and compute rates over a **5-minute** window. Too short a window fluctuates wildly under low traffic; too long a window hides spikes. Choose windows based on traffic and SLOs rather than assuming "5 minutes is always best."

If `INFO` fails on a node, record the metric as **missing/unknown** rather than setting hits/misses/expired/evicted to `0`.

## 17. Prometheus/Grafana: Formulas First, Metric Names Second

Different Redis exporters name metrics differently. The following are **illustrative names only**:

```text
redis_keyspace_hits_total
redis_keyspace_misses_total
redis_expired_keys_total
redis_evicted_keys_total
```

Never copy dashboards or PromQL verbatim if your exporter uses different names, prefixes, or scrapes replicas instead of primaries. Check actual `/metrics` names and labels first.

### Illustrative PromQL Expressions

Assuming those metric names exist in your environment:

```promql
sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
```

```promql
sum(rate(redis_keyspace_misses_total{role="primary"}[5m]))
```

5-minute hit rate:

```promql
sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
/
(
  sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
  +
  sum(rate(redis_keyspace_misses_total{role="primary"}[5m]))
)
```

If the denominator has zero lookups, the result is undefined; dashboards should show **N/A** rather than silently showing 100%. In multi-shard setups, preserve shard/cluster labels and **never merge staging with production**.

Expiration and eviction rates:

```promql
sum(rate(redis_expired_keys_total{role="primary"}[5m]))
```

```promql
sum(rate(redis_evicted_keys_total{role="primary"}[5m]))
```

**Why use `rate()`?** Counters increase monotonically and reset on restarts. `rate` computes the per-second average over the window while accounting for observed counter resets per Prometheus semantics. If a custom collector takes only two points across multiple unseen restarts, it cannot reconstruct missed reset events.

### Aggregating Correctly Across Multiple Nodes

To get the hit rate across **all lookup traffic hitting primaries**, divide **the sum of hit rates** by **the sum of hit + miss rates** (weighted ratio). **Never** take the unweighted arithmetic mean of per-primary percentages when QPS differs sharply.

## 18. Redis Cluster and Replicas: Avoiding Double-Counts and Node Confusion

In Redis Cluster, 16,384 hash slots span multiple primaries. Each primary tracks its own `INFO stats` counters. Clients configured for replica reads change lookup distributions relative to primary-only views.

```mermaid
flowchart LR
    C["Java Cluster client"] --> P1["Primary A: INFO stats"]
    C --> P2["Primary B: INFO stats"]
    C --> P3["Primary C: INFO stats"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
    C -.->|"If replica reads enabled"| R2
```

Common mistakes:

- Reading `INFO stats` from a single seed node and calling it "Redis Cluster hit rate."
- Summing primary and replica counters **without** clarifying which traffic each reflects and what is being measured.
- Averaging `(hit_rate_A + B + C) / 3` when primary A handles 100,000 lookups/s while B and C handle 100/s.
- Omitting role labels so post-failover data from a new node merges into the old timeline.
- Labeling only by static hostname without tracking restarts or slot ownership.

### Weighted Hit Rate Example

| Primary | Hits / 5 min | Misses / 5 min | Individual Hit Rate |
| --- | ---: | ---: | ---: |
| A | 90,000 | 10,000 | 90% |
| B | 9,900 | 100 | 99% |
| C | 100 | 0 | 100% |

The raw average of the three percentages is ~**96.33%**, whereas the weighted total is:

\[
\mathrm{HitRate}_{cluster}
=\frac{90000+9900+100}{90000+10000+9900+100+100}
=\frac{100000}{110100}
\approx90.83\%.
\]

In this example, node A carries the highest weight due to lookup volume; to reflect replica read traffic, redefine the measurement scope and group the relevant metrics explicitly.

### Replication Does Not Synchronize Lookup Counters

Replicas receive data mutations from primaries, but `keyspace_hits`/`keyspace_misses` measure lookup paths **within each measured Redis process**, not replicated business counters. Never expect primary and replica hit counts to match.

## 19. Java Jedis: Taking Two Snapshots, Computing Deltas, and Handling Resets

The Java 17+ example below reads `INFO stats` from **one specific Redis endpoint** and computes ratios across two points in time using Jedis's `info("stats")` API:

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public class RedisKeyspaceWindow {
    record Snapshot(long hits, long misses, long expired, long evicted) {}

    static Map<String, Long> parseInfo(String raw) {
        Map<String, Long> result = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            int split = line.indexOf(':');
            if (split <= 0) continue;
            String key = line.substring(0, split);
            String value = line.substring(split + 1).trim();
            try {
                result.put(key, Long.parseLong(value));
            } catch (NumberFormatException ignored) {
                // Non-numeric fields are not used in this example.
            }
        }
        return result;
    }

    static Snapshot snapshot(Jedis jedis) {
        Map<String, Long> metrics = parseInfo(jedis.info("stats"));
        // Do not default missing fields to 0, as that skews deltas.
        return new Snapshot(
            required(metrics, "keyspace_hits"),
            required(metrics, "keyspace_misses"),
            required(metrics, "expired_keys"),
            required(metrics, "evicted_keys"));
    }

    static long required(Map<String, Long> metrics, String key) {
        Long value = metrics.get(key);
        if (value == null) throw new IllegalStateException("Missing INFO: " + key);
        return value;
    }

    static void printWindow(Snapshot before, Snapshot after, double seconds) {
        long h = after.hits() - before.hits();
        long m = after.misses() - before.misses();
        long e = after.expired() - before.expired();
        long v = after.evicted() - before.evicted();

        if (h < 0 || m < 0 || e < 0 || v < 0) {
            System.out.println("Counter reset / node changed: window invalid");
            return;
        }
        long lookups = h + m;
        if (lookups == 0) {
            System.out.println("Hit rate: N/A (no observed lookup)");
        } else {
            System.out.printf("Hit rate: %.2f%%, miss rate: %.2f%%%n",
                100.0 * h / lookups, 100.0 * m / lookups);
        }
        System.out.printf("Miss/s: %.2f, expired/s: %.2f, evicted/s: %.2f%n",
            m / seconds, e / seconds, v / seconds);
    }

    public static void main(String[] args) throws InterruptedException {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Snapshot before = snapshot(jedis);
            long start = System.nanoTime();
            Thread.sleep(5_000); // Short window for demonstration.
            Snapshot after = snapshot(jedis);
            double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
            printWindow(before, after, seconds);
        }
    }
}
```

**Code limitations:** this demo reads **a single connection/node** over 5 seconds. It cannot detect cases where a node restarted and surpassed its previous counter value between samples; production should use a time-series collector tracking process identity, uptime, and reset handling. Auth, TLS, pooling, timeouts, Redis Cluster, and Jedis API differences must match your environment.

Never run `Thread.sleep` on an HTTP request thread; this snippet is strictly for an independent monitoring tool. Never emit sensitive keys or values into metrics or logs.

## 20. Alerting: Use Trends and Impact, Not Isolated Percentage Thresholds

A solid dashboard should include at least four time series and supporting metrics:

| Panel | Key Signals | Why Useful |
| --- | --- | --- |
| Redis hit/miss rate | Hit%, miss%, hit/s, miss/s | Shows shifts in both ratio and lookup volume |
| TTL lifecycle | Expired/s, keys with expires, `avg_ttl` | Diagnoses TTL waves or churn |
| Memory/eviction | Evicted/s, `used_memory`, `maxmemory`, RSS | Separates RAM shortage from TTL expiry |
| App/downstream | L1 cache, DB fallback/s, p99, SQL QPS | Reveals user and source-of-truth impact |

**Reference alert conditions** (tune to your SLAs):

- **Warning:** miss rate climbs persistently above the same-API/same-hour baseline alongside high miss/s.
- **Warning:** `expired/s` spikes immediately before a DB read spike; check batch TTLs.
- **Warning/Critical:** `evicted/s` climbs alongside cache misses, DB CPU, and memory near budget.
- **Critical:** Redis returns OOM/write failures even with `evicted/s = 0`, especially under `noeviction`.
- **Critical:** application p99 breaches SLO after deploy even if hit rate stays high.
- **Warning:** collector fails to scrape or role/instance changes are accidentally merged.

**Never apply "hit rate < 90%" as a generic alert across every cache**. A Redis session store has completely different normal miss patterns from a catalog cache, and a cold-started workload needs warm-up time before matching steady-state baselines.

### Ratios and Absolute Volumes Belong Together

```text
System A: 50% hit rate, 2 total lookups/s   -> 1 miss/s
System B: 99% hit rate, 1M total lookups/s  -> 10,000 misses/s
```

System B has a higher hit rate yet puts far heavier stress on the database if every miss queries the DB. Always account for cache fallback, coalescing, and per-miss cost.

## 21. Runbook: Investigating Falling Hit Rate or Rising Evictions

Low-risk investigation sequence:

1. **Define scope:** node/shard, service, time window, deploys, traffic volume, and DNS/routing changes.
2. **Read counters:** two `INFO stats` snapshots, compute deltas/rates, check for process resets.
3. **Check keyspace/TTL:** `INFO keyspace`, sample `TTL`s, confirm TTLs match configuration.
4. **Check memory:** `INFO memory`, `maxmemory-policy`, cgroup/RSS, replica buffers, and fork/CoW.
5. **Inspect cache paths:** changes in key format, invalidation, source-of-truth, cache fill, negative caching.
6. **Analyze workload:** hits/misses by API/tenant, hot keys, bursts, request concurrency.
7. **Compare backend:** DB QPS, p95/p99, connection pools, timeouts, and retries.
8. **Make one controlled change:** TTL jitter, single-flight, cache prewarm, smaller payloads, or right-sized capacity.
9. **Re-measure and verify:** hit/miss, expired/evicted, memory, p99, and correctness/freshness.

Non-mutating inspection commands:

```redis
INFO stats
INFO keyspace
INFO memory
INFO replication
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
TTL lab:obs:course:42
```

**Never run `FLUSHALL`, alter eviction policies, raise `maxmemory` past container limits, or mass-change TTLs as an "emergency fix"** without assessing data semantics and authorization. Such actions can turn a cache miss spike into lost state or a system-wide OOM.

## 22. Docker Lab: Observing Hit/Miss, Expiration, and Eviction

This lab uses **one dedicated Redis container** with no published ports and persistence disabled only for the lab. The commands below are instructions to run in Docker with adequate resources—**not outputs captured during lesson authoring**.

### Step A — Start a Memory-Limited Instance

In a POSIX/Bash shell:

```bash
docker pull redis:7.4
docker run --name redis-observability-lab --rm -d \
  --memory 384m redis:7.4 redis-server \
  --maxmemory 16mb --maxmemory-policy allkeys-lru \
  --appendonly no --save ""

docker exec redis-observability-lab redis-cli PING
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory-policy
```

`--memory 384m` caps container memory while `--maxmemory 16mb` sets a lower threshold to observe eviction with ample headroom. **This is strictly a demo setup**; production Redis requires proper memory sizing, auth/TLS, and persistence.

### Step B — Measure Simple Hits and Misses

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli SET lab:obs:known "Redis"
docker exec redis-observability-lab redis-cli GET lab:obs:known
docker exec redis-observability-lab redis-cli GET lab:obs:missing
docker exec redis-observability-lab redis-cli GET lab:obs:known
docker exec redis-observability-lab redis-cli INFO stats
```

Expected: `GET lab:obs:known` returns `"Redis"` and `GET lab:obs:missing` returns `nil`. Compare **delta `keyspace_hits`/`misses`** across the two `INFO stats` calls; in a lab with only these commands, the deltas reflect the corresponding hits and misses, though absolute starting counter values depend on server uptime.

### Step C — Observe expired_keys via TTL

```bash
docker exec redis-observability-lab redis-cli SET lab:obs:short "ttl" EX 2
docker exec redis-observability-lab redis-cli TTL lab:obs:short
sleep 3
docker exec redis-observability-lab redis-cli GET lab:obs:short
docker exec redis-observability-lab redis-cli TTL lab:obs:short
docker exec redis-observability-lab redis-cli INFO stats
```

Expected after expiration: `GET` returns `nil` and `TTL` returns `-2`. `expired_keys` may increase via active or lazy expiration. **Do not expect the counter to increment at exact second 2**; removal timing depends on expire cycles and server activity.

### Step D — Trigger Bounded Evictions, Lab Only

Inside the lab container, lower `maxmemory` from 16 MiB to **4 MiB**:

```bash
docker exec redis-observability-lab redis-cli CONFIG SET maxmemory 4mb
docker exec redis-observability-lab redis-cli INFO memory
docker exec redis-observability-lab redis-cli INFO stats
```

Run a **bounded request benchmark** with 2 KiB payloads:

```bash
docker exec redis-observability-lab redis-benchmark \
  -h 127.0.0.1 -p 6379 -t set \
  -n 10000 -r 20000 -d 2048 -c 2 -q
```

`redis-benchmark` uses its own keys (beyond the `lab:obs:` namespace), so **run it only inside an isolated lab container**. It can evict earlier lab keys under `allkeys-lru`, which is intentional. **Never run this benchmark against shared or production Redis**.

Afterward:

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli INFO memory
docker exec redis-observability-lab redis-cli INFO keyspace
docker stats --no-stream redis-observability-lab
```

Because random key distribution and overhead vary by environment, do not expect a fixed exact `evicted_keys` number. Once the dataset exceeds `maxmemory` and Redis evicts keys, the counter rises. If it does not rise, inspect remaining key count, memory, and policy before adjusting load; **never run an unbounded benchmark loop**.

### Step E — Compare Expiration and Eviction

Inspect again:

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory-policy
docker exec redis-observability-lab redis-cli INFO keyspace
```

Record observations in a table:

| Milestone | Hits | Misses | Expired | Evicted | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | From output | From output | From output | From output | Before creating keys |
| After GET | From output | From output | From output | From output | Sample hit/miss |
| After TTL | From output | From output | From output | From output | Key expiration |
| After benchmark | From output | From output | From output | From output | Memory-driven eviction |

**Do not copy the example numbers from Section 3 as your lab results.** Fill the table from your actual environment output.

### Step F — Clean Up the Lab Safely

```bash
docker stop redis-observability-lab
```

The container uses `--rm`, no volumes, and no published ports; stopping it removes lab data. **Stop only the container you created**; never run `FLUSHALL`/`FLUSHDB` or delete other data instances.

## 23. Real-World Data Analysis Scenarios

### Scenario A — Hit Rate Drops After Changing Key Prefix

Before deploy, Java read `edu:v1:course:42`; after deploy, it switched to `edu:v2:course:42`, while old keys remained in Redis unexpired.

**Symptoms:** `keyspace_misses/s` spikes, `expired_keys/s` stays flat, memory remains high. **Hypothesis:** key format change caused a cold cache, not TTL expiry. Handling: bounded backfill/warm-up, versioned migration, and tracking DB fallback.

### Scenario B — Expiration Spike Coincides with Class Enrollment Surge

A warm-up batch of 100,000 keys was written at the same time with a fixed 10-minute TTL. When they expire together, `expired/s` and `miss/s` surge, flooding the database.

**Handling:** verify TTL policy, add jitter within freshness bounds, use single-flight/prewarm, and protect DB concurrency. Never extend TTL beyond SLA just to raise hit rate.

### Scenario C — Eviction Spike Without Expiration Spike

Traffic grows, new keys arrive continuously, and `used_memory` hits `maxmemory` under `allkeys-lru`. `evicted_keys` surges and database load climbs.

**Handling:** measure memory and key churn, check capacity, shrink payloads, classify evictable keys, and add headroom; never apply cache eviction policies to Streams or locks holding critical state.

### Scenario D — evicted_keys Stays 0 While Write APIs Error

Redis uses `noeviction` near `maxmemory`. Java writes for new sessions fail with OOM; `evicted_keys` stays flat.

**Handling:** investigate write errors, `maxmemory`, RAM/cgroup, and dataset growth sources; address pressure, quotas/rate limits, and data lifecycle. `evicted_keys=0` does not mean everything is healthy.

### Scenario E — Low Redis Hit Rate Yet Fast API

Java Caffeine L1 achieves a 98% hit rate, so only uncached requests hit Redis. Redis `keyspace_hit_rate` looks low, yet DB QPS stays low and HTTP p99 meets target.

**Handling:** interpret Redis L2 metrics using the right denominator; measure end-to-end cache effectiveness rather than declaring failure from L2 ratio alone.

### Scenario F — Cluster Hit Rate Looks Good While One Shard Overloads

Primary A serves almost all traffic at an 85% hit rate; B and C see minimal traffic at 99%. An unweighted average dashboard displays ~94%, hiding the skew.

**Handling:** aggregate **weighted by lookup count** and track per-primary QPS, p99, and hot slots/keys. Adding more primaries will not split a single hot key; apply proper caching or repartitioning.

## 24. Troubleshooting and Verification

| Observation | Hypothesis | Next Check |
| --- | --- | --- |
| Hit rate drops, miss/s rises | TTL changed, key format changed, cold start | Deployments, `TTL`, app key builder |
| Expired/s rises | Batch TTL, active expire, many short-lived keys | `INFO keyspace`, TTL samples |
| Evicted/s rises | Memory pressure and eviction policy | `INFO memory`, `maxmemory-policy` |
| Evicted/s is 0, write OOM | `noeviction` or no `volatile-*` candidates | Config, Java exceptions, RAM |
| Expired/s is 0 despite TTL keys | Deadlines not reached, not reclaimed yet, reset | TTL, counter lifecycle, node |
| High hit rate yet high DB QPS | High absolute miss volume, multi-key requests | App fallback/s, total lookups |
| High hit rate yet stale data | Wrong TTL/invalidation | Version, stale L1, time-to-refresh |
| Low Redis hit rate yet good p99 | L1 handles majority or cache is optional | App L1 metrics, DB QPS |
| Counter drops abruptly | Restart/`RESETSTAT`, failover, endpoint switch | Uptime, process ID, role |
| Cluster % total looks skewed | Averaged percentages instead of weighted | Summed hits/misses per shard |
| Replica and primary counters differ | Different lookup traffic, role/failover | Node/source labels, read routing |
| High RSS yet low evictions | Buffers/CoW/fragmentation or `noeviction` | `INFO memory`, container memory |
| Misses spike when batch TTL ends | Cache stampede | Single-flight, TTL jitter, DB pool |
| Exporter stops reporting expired metric | Metric name/schema or scrape failure | Exporter version, Redis `INFO stats` |
| Ratio evaluates to 0/0 | Zero Redis keyspace lookups in window | Display N/A, check traffic |

## 25. Dashboard and Alerting Implementation Checklist

1. Read the four counters from `INFO stats`: `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`.
2. Use **windowed deltas/rates**; never confuse cumulative counters with current rates.
3. When zero lookups occur in a window, display **hit rate = N/A**, never force 100%.
4. Track **absolute miss/s** alongside miss rate.
5. Distinguish Java L1, Redis L2, and source-of-truth fallback metrics.
6. Correlate expirations with `TTL`, `INFO keyspace`, and key lifecycles.
7. Correlate evictions with `maxmemory`, `maxmemory-policy`, `used_memory`, RSS, and errors.
8. Distinguish `DEL`/`UNLINK`/overwrites from expiration and eviction.
9. Never enable eviction on critical state without understanding key-loss consequences.
10. Build alerts around **trends + p99/DB impact**, not blanket hit-rate thresholds.
11. For Redis Cluster, collect per **primary** and compute **lookup-weighted** totals.
12. Attach node, role, shard, environment, and process uptime; detect restarts, resets, and failovers.
13. Account for replica reads if the application intentionally reads from replicas; define ratio scope clearly.
14. Avoid per-key or per-user metric labels; use key templates, APIs, or tenant cohorts.
15. Test load, TTL waves, eviction, and OOM **in a dedicated lab**, never inject faults in production.
16. Measure before/after TTL/cache/prewarm changes under matching workloads and verify freshness.
17. Never treat a "green" dashboard as proof of data safety; monitor RPO/RTO, backups, and replication separately.

## 26. Self-Test Questions

1. What do `keyspace_hits` and `keyspace_misses` measure? Are they equal to HTTP request counts?
2. Why should you not use lifetime `keyspace_hits / (hits + misses)` to detect an incident in the last 5 minutes?
3. Given 3,600 hits and 400 misses in 60 seconds, calculate hit rate, miss rate, and miss/s.
4. When both hit and miss deltas equal 0, what should hit rate display?
5. If the hits counter drops after a failover, what may have happened?
6. Does `expired_keys` increment when a TTL is set or when Redis removes the key after expiration?
7. How do lazy expiration and active expiration differ?
8. What do `TTL` values `-1` and `-2` mean?
9. How does `INFO keyspace` `expires` differ from `expired_keys` in `INFO stats`?
10. When a key with a TTL is evicted before its deadline, is it counted twice in both expired and evicted?
11. Do `DEL`, `UNLINK`, and `FLUSHDB` increment `evicted_keys` like memory pressure?
12. Under `noeviction`, why can Redis return OOM even when `evicted/s = 0`?
13. Why should `maxmemory` not be treated as a hard ceiling on RSS/container RAM?
14. Why can a 99% hit rate still overload the backing database?
15. When Java uses an L1 cache, why can a low Redis L2 hit rate be completely normal?
16. Under what conditions does TTL jitter reduce cache stampedes, and what constraint must it respect?
17. What are the pros and cons of negative caching for an API looking up nonexistent courses?
18. In Redis Cluster, should you average each primary's hit ratio to get the cluster-wide hit rate?
19. Given A with 90k hits/10k misses, B with 9.9k hits/100 misses, and C with 100 hits/0 misses, what is the approximate cluster-wide hit rate?
20. Why should you not add primary and replica counters together and call them "unique business keys expired"?
21. Which labels must be attached to avoid confusing counters during Sentinel/Cluster failovers?
22. How does Prometheus `rate` handle counter resets, and what is its limitation if samples are missing during a restart?
23. If `expired/s` rises while database load stays flat and p99 remains healthy, is it necessarily an incident?
24. If `evicted/s` rises while hit rate remains high, what other signals should you check?
25. How should a Java hit-rate program handle missing fields, zero denominators, and node changes?
26. Propose four dashboard panels and three alerts combining hit/miss, TTL, eviction, and API quality.

**Key Takeaway:** Four Redis counters carry distinct meanings: **`keyspace_hits`/`keyspace_misses`** capture Redis-tracked key lookup outcomes; **`expired_keys`** counts keys removed by TTL; **`evicted_keys`** counts keys reclaimed under memory policy. Meaningful hit and miss rates require **windowed deltas**, handling restarts/resets, and avoiding division by zero. When tuning caches, measure **miss/s, DB fallback, Java L1, p99, freshness, `maxmemory`, and RSS**. In Redis Cluster, inspect per node and aggregate **weighted by lookups** rather than blindly averaging percentages. A good dashboard does not merely show how many hits Redis got—it explains **why requests slowed down, why keys vanished, and whether the system can sustain the load**.

### Official References

- [INFO — stats, keyspace, memory, and replication sections](https://redis.io/docs/latest/commands/info/).
- [Redis key eviction — `maxmemory` and eviction policies](https://redis.io/docs/latest/develop/reference/eviction/).
- [EXPIRE — TTL and key lifecycle](https://redis.io/docs/latest/commands/expire/).
- [TTL — return values, -1 and -2](https://redis.io/docs/latest/commands/ttl/).
- [Redis keyspace notifications — expired/evicted event types](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).
- [Redis latency optimization — investigating latency and memory pressure](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
- [Redis replication — how Redis handles key expiration on replicas](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis Cluster specification — hash slots and shards](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
