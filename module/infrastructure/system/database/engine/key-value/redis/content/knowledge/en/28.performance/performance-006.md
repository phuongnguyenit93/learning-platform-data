# Detecting Big Keys, Hot Keys, and Broad Queries in Redis

Redis typically replies to simple commands with low latency, yet that does not mean every key or every query is "lightweight". An online learning API can stall unexpectedly when a course Hash holds millions of fields, a metadata key is read tens of thousands of times per second, or an endpoint accidentally runs `HGETALL` when it only needed two fields. The symptoms look alike — rising CPU, high p99, Redis timeouts — yet **the root causes and fixes differ**.

This lesson belongs to the **Performance** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The module covers Redis from String, Hash, Set, Sorted Set, Streams, and TTL to caching, key design, replication, clustering, Java clients, and performance diagnosis. Here we focus on three problems:

- **Big key:** a key whose value is large in bytes, element count, or operation cost.
- **Hot key:** a key receiving disproportionate access frequency or workload volume.
- **Broad query:** a read/scan command returning or processing excessive data, even if the key is not the largest in the system.

**Key takeaway:** *Big* does not mean *hot*, *hot* does not mean *slow command*, and a command that executes fast inside Redis can still slow down a Java app due to network transfer, reply size, or deserialization.

## 1. Three Risk Types and a Realistic Example

Suppose an online learning platform has these keys:

```text
edu:course:42:metadata              -> Small JSON String, read 50,000 times/s
edu:course:42:progress-by-student   -> Hash with 600,000 fields
edu:course:42:leaderboard           -> ZSET with 200,000 members
edu:events:learning                 -> Stream with many millions of entries
edu:course:42:summary               -> 20-field Hash, API always calls HGETALL
```

| Symptom | Primary cause | Priority mitigation |
| --- | --- | --- |
| Small metadata read constantly | **Hot read key** | L1/HTTP cache, cut QPS, single-flight |
| Hash with hundreds of thousands of fields | **Big key by cardinality/memory** | Partition by entity, cap growth |
| Leaderboard returns all 200,000 members | **Broad query on a big key** | Bound range, paginate, cache top-N |
| Stream grows unboundedly | **Big key from retention** | Design trimming/consumers, monitor PEL and RPO |
| 20-field Hash queried thousands of times/s | **High total load from hot access** | Measure total QPS/response and optimize call pattern |

A key can be both *big* and *hot*. Conversely, a large archive key rarely read may pose RAM or RDB/AOF/replication risks, yet **may not** be causing current CPU or latency spikes.

```mermaid
flowchart TD
    A["Abnormal Redis p99/CPU/memory"] --> B{"Primary symptom?"}
    B -->|"One huge key"| C["Measure bytes, cardinality, and data type"]
    B -->|"One key called excessively"| D["Measure frequency per key/tenant/API"]
    B -->|"One request pulls too much data"| E["Check command, element count, reply bytes"]
    C --> F["Change data model / partition / retention"]
    D --> G["Cache / rate limit / split workload"]
    E --> H["Projection / COUNT limit / pagination"]
    F --> I["Benchmark and verify correctness"]
    G --> I
    H --> I
```

## 2. What Is a Big Key? There Is No Single Universal Number

A **big key** can be large along multiple dimensions:

1. **Value bytes:** a String holding a base64 image or JSON tens of MiB in size.
2. **Cardinality:** a Hash with many fields, Set with many members, ZSET with many elements, long List, or huge Stream.
3. **Access cost:** a command must scan/copy/serialize vast numbers of elements.
4. **Update/management cost:** a massive key makes deletion, replication, snapshots, AOF, slot migration, or network reads expensive.
5. **Skew:** a key consuming far more RAM or QPS than most other keys in **the same workload**.

For instance, a 4 MiB String may be "big" for an API targeting 5 ms responses, whereas a Hash with 10,000 short fields might still fit an infrequent batch job. **Decision thresholds must come from SLOs, RAM, bandwidth, and real command patterns**, not a blanket rule that every key above 1 MiB is wrong.

### Multi-Faceted Cost of Large Data

```text
Big key
  ├── RAM and allocator overhead
  ├── Reply bytes on GET / HGETALL / SMEMBERS ...
  ├── Network transfer and Java deserialization time
  ├── Impact on replication / AOF / RDB
  ├── Slowdown during migration / failover / backup
  └── Spike risk on deletion / expiration / eviction
```

Never assume that because `GET` has `O(1)` average **key lookup** complexity, sending a 10 MiB String over the network and allocating Java objects is also O(1) in bytes. Redis command complexity and **end-to-end cost** are not the same quantity.

## 3. Measuring by Bytes, Element Count, and Reply Size

A **read-only** command set commonly used to inspect a specific key:

```redis
TYPE edu:course:42:progress-by-student
MEMORY USAGE edu:course:42:progress-by-student
HLEN edu:course:42:progress-by-student
TTL edu:course:42:progress-by-student
```

Pick the counting command matching the key's type:

| Type | Measure value scale | Command risking full dump |
| --- | --- | --- |
| String | `STRLEN key` (bytes) | `GET key` |
| Hash | `HLEN key` | `HGETALL key`, `HKEYS key`, `HVALS key` |
| Set | `SCARD key` | `SMEMBERS key` |
| Sorted Set | `ZCARD key` | `ZRANGE key 0 -1 WITHSCORES` |
| List | `LLEN key` | `LRANGE key 0 -1` |
| Stream | `XLEN key` | `XRANGE key - +` |

Never run `HGETALL` just to see how many fields a Hash has: `HLEN` is much cheaper and avoids returning all the data. Likewise, never call `SMEMBERS` to count Set members: use `SCARD`.

### What Does MEMORY USAGE Measure?

`MEMORY USAGE key` returns an **estimate of RAM bytes associated with the key and its value inside Redis**, including data-structure overheads accounted by Redis. For nested multi-element types, Redis may sample elements to estimate:

```redis
MEMORY USAGE edu:course:42:progress-by-student
MEMORY USAGE edu:course:42:progress-by-student SAMPLES 5
```

`SAMPLES 0` checks all elements for greater accuracy per command behavior, yet **can be slow on huge keys**; avoid using it recklessly in production. `MEMORY USAGE` also does not equal the exact byte count the JVM receives in a reply or the size inside an AOF file on disk.

### Measuring Real Payloads

When investigating a Java endpoint, besides key memory, measure **reply bytes, returned field/member counts, deserialization time, and decoded object size**. A byte-small Hash called repeatedly can still generate massive aggregate bandwidth.

## 4. redis-cli --bigkeys: Finding Big Key Candidates Without KEYS *

Redis CLI includes a mode that **scans sequentially via SCAN** and reports notable keys per data type:

```bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
```

In a Docker lab:

```bash
docker exec redis-perf-lab redis-cli --bigkeys
```

**Key points to understand:**

- It traverses using a `SCAN`-style mechanism rather than asking Redis to return all keys at once via `KEYS *`.
- For Strings, it reports **byte length**; for Hash/List/Set/ZSET/Stream, it typically reports **field/member/entry counts**, not always RAM bytes.
- Results are a **runtime survey**, not a consistent point-in-time snapshot when keys are constantly created/deleted.
- Full-database SCAN still incurs CPU, network, and time cost; with tens of millions of keys, schedule and throttle it.
- The "Largest Hash" by `HLEN` **is not guaranteed** to be the Hash consuming the most RAM, since field/value lengths vary.

Some `redis-cli` builds allow `-i` to insert a pause interval during scanning:

```bash
redis-cli --bigkeys -i 0.05
```

`0.05` sets a 0.05-second sleep interval as implemented by the CLI; **verify `redis-cli --help` on your version**. It is not a hard CPU/QPS cap; never assume adding `-i` protects production without evaluating scan schedules and dataset size.

### Interpreting the Output

```text
Hypothetical example:
Largest hash: edu:course:42:progress-by-student (100000 fields)
Largest string: edu:catalog:snapshot (4194304 bytes)
```

This is an **example output**, not an actual command run. A 100,000-field Hash and 4 MiB String must be evaluated by **actual bytes, request patterns, TTLs, commands used, and SLOs** before deciding to split them.

## 5. redis-cli --memkeys: Viewing by RAM Consumption

Modern `redis-cli` versions include:

```bash
redis-cli --memkeys
```

In a Redis lab:

```bash
docker exec redis-perf-lab redis-cli --memkeys
```

`--memkeys` scans to find **keys consuming the most memory**, typically using `MEMORY USAGE`. This answers a different question than `--bigkeys`: a Hash with few fields but very long values can consume more RAM than a Hash with many tiny fields.

| Tool | Primary question | Limitation |
| --- | --- | --- |
| `--bigkeys` | Which keys are largest by String bytes or collection cardinality? | Does not equate to RAM usage |
| `--memkeys` | Which keys consume the most RAM per Redis's estimate? | Has scan/estimation cost; depends on CLI support |
| `MEMORY USAGE key` | Roughly how many bytes does one specific key use? | Uses sampling for nested aggregates |
| `INFO memory` | What is total node RAM/overhead/RSS? | Does not pinpoint specific hot keys |

If `--memkeys` is absent in your CLI, **do not assume the Redis server lacks `MEMORY USAGE`**. Check CLI/server versions and measure sampled keys from `SCAN` using a bounded script.

**Never run heavy inspection sweeps across all keys continuously.** Choose appropriate intervals, schedules, scopes, and observability budgets.

## 6. Hot Keys Are About Frequency and Cost, Not Size

A 200-byte String key can receive 50,000 `GET`s/sec. Each GET is fast, yet the sum:

```text
50,000 GET/s
  × lookup/key processing
  × TLS/network/serialization
  × client pooling + callbacks
= heavy load despite a tiny String.
```

**Hot read key**: read excessively. **Hot write key**: written frequently, e.g., `INCR global-counter` or `XADD` to one Stream. **Hot expensive key**: each access burns high CPU/bytes, even at lower call rates.

| Key | Size | Load pattern | Issue |
| --- | --- | --- | --- |
| `edu:catalog:popular-course` | 300 B | GET 80k/s | Hot read |
| `edu:metrics:global:views` | A few bytes | INCR 40k/s | Hot write |
| `edu:rank:global` | 1M members | Frequent ZRANGE 0 -1 | Big + broad query |
| `edu:archive:2024` | 40 MiB | Read once/week | Big, not daily-hot |

**Finding big keys does not mean you found hot keys.** `--bigkeys` measures structural size, not per-second access history.

## 7. LFU and redis-cli --hotkeys

Redis uses an **LFU (Least Frequently Used)** algorithm to estimate access frequency. When an instance uses a suitable LFU eviction policy, you can inspect approximate frequency counters:

```redis
CONFIG GET maxmemory-policy
OBJECT FREQ edu:catalog:popular-course
```

`OBJECT FREQ` **is only meaningful/available under LFU policies**. It is a **probabilistic counter with decay**, not an exact GET count or true QPS. Redis increments frequency probabilistically and decays it over time; two keys with identical QPS can show different FREQ values.

On CLIs supporting hot-key scanning:

```bash
redis-cli --hotkeys
```

**Important:** `--hotkeys` relies on LFU metadata; if Redis is not using an LFU eviction policy, the command may report it is inapplicable. **Never switch production's `maxmemory-policy` to `allkeys-lfu` solely to investigate**, because that changes eviction behavior and can impact business data.

### LFU vs. LRU When Measuring

| Mechanism | Reflects | Read tool |
| --- | --- | --- |
| LFU | Approximate access frequency with decay | `OBJECT FREQ key`, `--hotkeys` when supported |
| LRU | Idle time since last access | `OBJECT IDLETIME key` under matching policy |
| App request metrics | Actual requests by key/API/tenant | Client/middleware counting, sampling |
| Redis INFO stats | Total requests/commands | Does not identify individual keys |

In LFU mode, `OBJECT IDLETIME` may not be available in the same way as LRU mode. **Never treat `OBJECT FREQ` as a metric independent of `maxmemory-policy`.**

## 8. Without LFU: Finding Hot Keys via Bounded Observation

If using `noeviction` or LRU and you do not want to alter policies, collect signals from **the application layer and existing telemetry**:

1. Count requests by **API type, tenant, course ID, or key pattern** without storing every raw key name.
2. Sample GET/HGET/ZRANGE calls and their latency/response-byte distributions.
3. Log bounded top-N accessed keys over 1-minute windows.
4. In Java, time Redis calls and measure decoded byte counts at the serializer.
5. In Redis Cluster, compute the hot key's slot and correlate with the owning primary.
6. Compare before/after traffic shifts, deploys, TTL expiries, or cache misses.

### Why Avoid Using MONITOR by Default?

`MONITOR` streams commands in near real time and can impose heavy network/CPU overhead, especially on busy Redis servers. It also risks leaking sensitive key names or payloads. Never leave `MONITOR` running in production just to hunt hot keys. When investigation is needed, enforce narrow scope, time caps, and access controls, preferring application-side tracing/sampling.

### Avoid Cardinality Explosion in Monitoring Systems

If you attach a Prometheus label `redis_key="user:123456"` across millions of users, the monitoring system itself can overload. Group by **key template**, tenant, or controlled anonymized hashes, and use focused sampling when pinpointing individual keys.

## 9. SLOWLOG Measures Slow Redis Execution, Not All Latency

`SLOWLOG` records commands that took longer to **execute on the server** than a configured microsecond threshold. Network costs, Java queueing, serialization/deserialization, and activities outside server command execution **are not fully captured** in SLOWLOG.

Read commands:

```redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
```

| Option | Meaning |
| --- | --- |
| `slowlog-log-slower-than` | Microsecond threshold for logging commands; negative values like -1 disable logging |
| `slowlog-max-len` | Maximum entries retained in memory |
| `SLOWLOG GET N` | Retrieve the N newest entries |
| `SLOWLOG LEN` | Current count of stored entries |

For example, if the threshold is `10000` microseconds, commands exceeding ~**10 ms of Redis processing** appear. Supporting details and versions can affect interpretation, so check version-matched docs.

**A hot key receiving hundreds of thousands of fast GETs/sec may never appear in SLOWLOG.** Conversely, `HGETALL` on a large Hash can appear because the server traverses many fields. Combine **SLOWLOG + commandstats + app latency + response bytes**.

### Never Lower the Threshold to 0 Blindly in Production

`slowlog-log-slower-than 0` logs every command and can cause unwanted overhead and log churn. If detailed capture is needed over a brief window, plan carefully, evaluate impact, and restore the setting afterward.

## 10. INFO commandstats, Latency Monitor, and Client Latency

Additional monitoring commands:

```redis
INFO stats
INFO commandstats
INFO memory
INFO clients
LATENCY LATEST
LATENCY DOCTOR
```

Fields such as `cmdstat_get` and `cmdstat_hgetall` in `INFO commandstats` usually report call counts, total microseconds, and average cost per call, depending on version. **Low average GET time does not prove no single key is being hammered.**

| Source | Question answered | Limitation |
| --- | --- | --- |
| `INFO commandstats` | Which command types run often and burn CPU? | Aggregated per command, not per key |
| `SLOWLOG` | Which command executions exceeded the threshold? | Excludes full network/client wait |
| `LATENCY LATEST` / `DOCTOR` | Did Redis capture tracked latency event classes? | Depends on monitor config, not hot-key specific |
| `INFO stats` | Throughput, hits/misses, input/output bytes? | Node-wide totals |
| Java metrics | Which APIs are slow, response bytes, pool wait? | Requires consistent instrumentation |
| OS/container | Are CPU, network, disk, or RSS congested? | Does not pinpoint which key caused it |

Some latency monitor events require setting an appropriate threshold, such as `latency-monitor-threshold`. If `LATENCY LATEST` returns empty, **do not conclude Redis has zero latency**; the feature may be disabled or no events crossed the threshold.

### Layered Breakdown

```text
Java API p99 = 150 ms
Redis SLOWLOG = no commands > 5 ms

Check further:
  - connection pool wait / thread scheduling
  - TLS/network/round-trips
  - serialization and JSON mapping
  - response size / Java GC
  - pipelines, retries, and timeouts
```

Never blame all API latency on Redis command execution without evidence.

## 11. Broad Queries: Commands Processing or Returning Too Much

A **broad query** has a scope disproportionate to business needs—for example, an API needing 10 items fetches all 100,000 elements and slices them in Java.

| Potentially broad command | Problem | Better direction |
| --- | --- | --- |
| `KEYS *` on a large database | Synchronously scans full keyspace, stalling Redis | Cursor-based `SCAN`; better yet, business indexes |
| `HGETALL hugehash` | Returns all fields/values | `HGET`/`HMGET` needed fields; `HSCAN` when iterating |
| `SMEMBERS hugeset` | Returns all members | `SISMEMBER`/`SMISMEMBER` for checks; `SSCAN` to iterate |
| `LRANGE list 0 -1` | Returns whole List | Short-range `LRANGE`, business cursor/different design |
| `ZRANGE rank 0 -1 WITHSCORES` | Returns whole leaderboard | `ZRANGE rank 0 49`, pagination |
| `XRANGE stream - +` | Returns every entry | `XRANGE ... COUNT N` and continue by ID |
| `XREVRANGE stream + -` | Returns every entry in reverse | `XREVRANGE ... COUNT N` |
| `JSON.GET key $` on huge JSON | Can return whole doc/many matches | Narrow JSONPath projection, split docs if sensible |

**Simply changing "HGETALL to HSCAN" is not enough for every API.** `HSCAN` supports gradual iteration, whereas if a request only needs three fields, `HMGET` of three fields is far better. Scanning an entire Hash with HSCAN still transfers all data across multiple round trips.

### Misleading Complexity

- `HGETALL` and `SMEMBERS` iterate and build output scaling with element count, growing costly on large collections.
- `ZRANGE` seek may involve `log(N)`, while returning `M` members costs proportional to `M`.
- `XRANGE` incurs range lookup and returned-entry cost; omitting `COUNT` can produce massive replies.
- `KEYS` can block other commands while scanning a wide keyspace.

Even if an individual command takes only a few milliseconds on small data, as datasets grow or hundreds of clients call it concurrently, p99 latency can skyrocket.

## 12. SCAN Instead of KEYS: Safer Relatively, Still Not Free

`SCAN` iterates the keyspace **incrementally** via cursor:

```redis
SCAN 0 MATCH edu:course:* COUNT 100
```

Redis returns a **new cursor** and a batch of keys. Call again with the returned cursor until it returns **0**:

```text
cursor = 0
do {
    (cursor, keys) = SCAN(cursor, MATCH pattern, COUNT hint)
    process(keys)
} while (cursor != 0)
```

This is pseudocode, not Redis CLI syntax. Mandatory rules:

1. `COUNT` is only a **work/element hint**, never a guarantee of returning exactly N keys per call.
2. A `SCAN` call can return **0 keys with a non-zero cursor**. Do not treat that as finished.
3. During iteration, keys may **appear more than once**. Processing must be idempotent/deduplicated if business rules require it.
4. When the keyspace mutates, SCAN **does not provide a consistent snapshot**; results can shift.
5. A complete full pass still carries substantial total cost, even when individual calls are short.
6. In Redis Cluster, scan **each primary** to cover the whole cluster; connecting to one node does not scan all shards.

### Why Is SCAN Only for Diagnostics or Batch Work?

If an HTTP API scans millions of keys with `SCAN` on every request to search courses by name, the data model lacks a **business index**. Build a fitting Set/ZSET/index or use a dedicated search engine when querying is needed, instead of turning SCAN into an online query engine.

### Rate Limits and Permissions

Run SCAN jobs with timeouts, rate limits, quotas, and progress logging. Avoid running multiple full-database SCAN jobs concurrently. In multi-tenant setups, restrict keys to authorized namespaces and keep sensitive key names out of logs.

## 13. HSCAN, SSCAN, ZSCAN: Iterating Large Collections

Besides keyspace `SCAN`, Redis provides incremental collection iterators:

```redis
HSCAN edu:course:42:progress-by-student 0 COUNT 100
SSCAN edu:course:42:tags 0 COUNT 100
ZSCAN edu:course:42:leaderboard 0 COUNT 100
```

| Command | Iterates what? | Notes |
| --- | --- | --- |
| `HSCAN` | Hash fields and values | Not a snapshot; can duplicate fields under mutation |
| `SSCAN` | Set members | Does not replace `SISMEMBER` for existence checks |
| `ZSCAN` | ZSET members and scores | Does not guarantee score/rank order like `ZRANGE` |

Like `SCAN`, iteration ends when cursor returns 0. On small collections with compact encodings, one call may return more items than `COUNT` hints; **never treat COUNT as a strict cap on reply size**.

### Paginate by Rank, Score, or Cursor?

- If the UI needs **top 20 students**, use bounded `ZRANGE`/`ZREVRANGE`.
- If the job needs **every member regardless of order**, `ZSCAN` fits batching.
- If stable pagination over mutating data is required, offset pagination can **duplicate/skip entries**; use a snapshot contract or cursor/ID/score pagination with an explicit tie-breaker.

Never pretend `ZSCAN` returns a score-sorted leaderboard.

## 14. Type-Appropriate Pagination

### Hash: Fetch Needed Fields

Instead of:

```redis
HGETALL edu:course:42:metadata
```

if the screen only needs title and status:

```redis
HMGET edu:course:42:metadata title status
```

For large Hashes needing export, use `HSCAN` with bounded batches rather than dumping everything into one huge Java DTO.

### Sorted Set: Top-N and Bounded Ranges

```redis
ZREVRANGE edu:course:42:leaderboard 0 19 WITHSCORES
ZREVRANGE edu:course:42:leaderboard 20 39 WITHSCORES
```

These two pages illustrate rank-based pagination. Newer Redis releases unify modes under `ZRANGE`; check version/sort direction when swapping commands. On actively changing leaderboards, a member's rank can shift between requests.

### List: Short Ranges

```redis
LRANGE edu:course:42:announcements 0 19
LLEN edu:course:42:announcements
```

Never call `LRANGE 0 -1` just to display the 20 latest announcements. If the list grows long and middle offsets are read often, evaluate offset traversal cost.

### Stream: COUNT and Continue by ID

```redis
XRANGE edu:events:learning - + COUNT 20
```

Capture the last entry's ID and continue from **a strictly greater ID**. On Redis versions supporting exclusive start syntax, use:

```text
XRANGE edu:events:learning (<last-id> + COUNT 20
```

`<last-id>` is a placeholder. In practice, substitute a real ID like `1700000000000-0` so the token is `(1700000000000-0` (no space between `(` and ID). Never increment ID numbers manually without handling both millisecond and sequence parts properly. If Streams are continuously trimmed, apps must handle recovery when entries between reads are trimmed away.

### Set: Ordered or Unordered?

Sets have no stable rank or sort order. `SSCAN` iterates members, yet does not provide "page 2 of an ordered list" in a UI sense. If pagination by time or priority is needed, maintain a matching **ZSET/SQL index**.

## 15. Broad Queries in Redis Search/JSON

Redis Search/Query Engine and RedisJSON extend query power yet also introduce risks of **returning too many results** or scanning wide scopes.

Example using a Search index:

```text
FT.SEARCH idx:courses "*" LIMIT 0 10000
FT.AGGREGATE idx:learning "*" GROUPBY 0 REDUCE COUNT 0 AS total
```

Depending on index and version, broad wildcards, large limits, sorting/grouping, or loading many fields burn CPU/RAM. Even an aggregation returning one row may **process vast numbers of documents** server-side.

Ways to narrow scope:

- Push selective filters into indexed queries rather than fetching everything and filtering in Java.
- Project only needed fields instead of loading huge payloads.
- Cap `LIMIT`, use cursors/pagination where appropriate, and bound total items.
- Avoid unindexed full-dataset sorts; inspect execution profiles if supported by your version.
- Scope queries by tenant, status, and time window to reduce scanned data.

With RedisJSON, `JSON.GET key $` can return giant documents or many matches. If the app only needs small attributes, narrow the JSONPath or store hot fields in separate structures. **A Redis module does not automatically make broad queries cheap.**

## 16. Redis Cluster: Measure Each Primary and Distinguish Hot Slots

Redis Cluster partitions 16,384 hash slots across multiple primaries. One slot belongs to one primary at a time; if the entire system writes to one key, **adding primaries cannot split that key**.

```mermaid
flowchart TD
    J["Java Cluster client"] --> A["Primary A: slots 0..5460"]
    J --> B["Primary B: slots 5461..10922"]
    J --> C["Primary C: slots 10923..16383"]
    H["Hot key {course42}:views"] --> B
    B --> D["Primary B CPU/traffic rises"]
    A --> E["Primary A has spare headroom"]
    C --> F["Primary C has spare headroom"]
```

The diagram is illustrative; **it does not claim `{course42}` literally hashes to primary B**. Use `CLUSTER KEYSLOT` and current topology to verify:

```redis
CLUSTER KEYSLOT edu:course:{course42}:views
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
```

### Hot Key, Hot Slot, and Hot Node Are Distinct

| Type | Characteristic | Typically fitting fix |
| --- | --- | --- |
| Hot key | One key has disproportionate QPS/cost | Cache, redesign, stripe if semantics allow |
| Hot slot | Many keys share a hash tag, or one big key, piling into one slot | Narrow tag scope, split entities, limit co-location |
| Hot primary | Many independent slots combine to overload one node | Rebalance/reshard slots to nodes with headroom |

**Never run `--bigkeys` once against one entry node and conclude the whole Cluster has no big keys.** Survey all relevant primaries per node/shard and avoid non-cluster-aware tools accidentally scanning only one node's keyspace.

### Hash Tags Can Create Hot Slots

```text
edu:{tenant-huge}:course:1
edu:{tenant-huge}:course:2
edu:{tenant-huge}:course:3
...
```

Every key sharing `{tenant-huge}` maps to **the same hash slot**. If a tenant is huge, all its RAM and QPS pile onto one primary. Switch tags to course/order scope when atomicity allows; never rename keys without a migration and verification plan.

## 17. Fixing Big Keys: Shrink Size, Split Structures, Control Lifecycle

Remediation depends on key type:

| Big key type | Design direction | Tradeoff |
| --- | --- | --- |
| 15 MiB String JSON | Split frequently accessed parts; project or cache compact outputs | More keys and update consistency |
| Hash holding all progress for millions of students | Partition by course/cohort/user or bucket; read needed fields only | New index/transaction design |
| Giant Set | Partition into meaningful groups and dedicated membership | Harder cross-set queries |
| System-wide Sorted Set | Partition by time/tenant/cohort or materialize top-N | Harder global rank/top-k |
| Overly long List | Bound retention, pick proper queue design | Never drop unprocessed data |
| Unbounded Stream | Define retention, conditional `XTRIM`, protect consumer groups | Risk trimming events consumers still need |

### TTL and Retention

A key without a TTL is not automatically wrong, yet a cache key designed to expire whose `TTL` returns `-1` warrants investigation. `-2` means the key does not exist. Set TTLs to match business contracts; **never put arbitrary TTLs on authoritative source-of-truth data** just to save RAM.

### Deleting Big Keys

`DEL bigkey` can trigger substantial synchronous freeing overhead. `UNLINK bigkey` unlinks the key from the keyspace quickly and reclaims memory in the background, though RAM may not drop immediately:

```redis
UNLINK lab:perf:big:hash
```

**Delete only lab keys or production keys with explicit approval.** `UNLINK` does not fix the root cause creating unbounded data and is not a recovery tool if Redis holds critical data.

### Which Fix Does Not Work?

Adding Cluster primaries while keeping a single giant Hash/Stream **does not split that key**. Partition inside the data model or alter access patterns when the key itself is the bottleneck.

## 18. Fixing Hot Read and Hot Write Keys

### Hot Read Keys

Priority options:

1. L1 cache in Java with max-size, TTL, and proper invalidation.
2. Consider server-assisted client-side caching `CLIENT TRACKING` if driver and topology support it.
3. HTTP caching/CDN for versioned public catalogs.
4. Single-flight coalescing so 100 concurrent misses trigger only one fetch.
5. Replica reads if **business rules tolerate staleness** and replication lag is monitored.
6. Trim payloads/fields instead of returning giant objects on tiny requests.

**Risk:** if Redis mutates while Java misses invalidations due to disconnect, L1 becomes stale; reconnect logic must invalidate stale caches/tracking state before trusting local entries again.

### Hot Write Keys

One global counter taking 100,000 `INCR`/s remains **one key on one primary**. If business rules allow non-atomic aggregation across buckets, consider:

```text
edu:views:counter:bucket:00
edu:views:counter:bucket:01
...
edu:views:counter:bucket:15
```

Pick buckets uniformly and sum on read. **Do not apply the same hash tag to all buckets** if the goal is distributing write load across Cluster primaries.

**Never stripe blindly** for balances, last-remaining stock/seat, strict rate limits, or state needing linearizable atomicity. Independent buckets accepting writes concurrently can overshoot a global cap. Maintaining strict invariants requires a coordinator or a different model.

### Caching and Rate-Limiting Cannot Fix Everything

If a hot key stems from a producer firing infinite duplicate events, adding a cache won't cut write load. Inspect **event sources, idempotency, retry storms, and input limits**.

## 19. Java: Avoid Fetching Full Collections and Measure What Matters

Jedis example reading **only required fields**:

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public class CourseMetadataReader {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Return two fields instead of HGETALL on the whole Hash.
            List<String> fields = jedis.hmget(
                "lab:perf:course:42:meta", "title", "status");
            System.out.println(fields);
        }
    }
}
```

API syntax, return types, and pool/TLS/ACL setup vary by Jedis version. This focuses on access behavior, not a complete production project.

### Cursor-Based Hash Iteration: Pseudocode

```java
// Architectural pseudocode, not a verbatim compiling API.
String cursor = "0";
do {
    ScanPage page = redis.hscan(
        "lab:perf:big:hash", cursor, countHint(100));
    for (Entry e : page.entries()) {
        processIdempotently(e.field(), e.value());
    }
    cursor = page.nextCursor();
    applyRateLimitIfNeeded();
} while (!cursor.equals("0"));
```

Remember **SCAN can return duplicates**, data may mutate mid-iteration, and some pages may be empty while the cursor is non-zero. If consistent export is needed, pick a snapshot or versioned-lock approach at an appropriate data layer.

### Separate Java Measurements from Redis Measurements

A Java endpoint dashboard should show:

- Connection pool wait time.
- Redis round-trip latency and retry counts.
- Command/key template, requested field/member counts.
- Reply bytes and deserialization duration.
- L1 cache hit/miss, Redis key misses.
- p50/p95/p99 per endpoint; peak concurrency.
- Unknown-outcome retry side effects for `INCR`/`XADD`.

Keep sensitive key values out of public traces; for high-cardinality keys, sample and label by key pattern rather than per-user labels.

## 20. Controlled Production Diagnostic Workflow

Before altering a data model, gather evidence in sequence:

```mermaid
flowchart TD
    A["Abnormal P99/CPU/memory"] --> B["Identify node, timestamp, workload"]
    B --> C["INFO commandstats / stats / memory"]
    C --> D["SLOWLOG, LATENCY, OS/client metrics"]
    D --> E{"Hypothesis"}
    E -->|"Big"| F["SCAN sample / bigkeys / MEMORY USAGE"]
    E -->|"Hot"| G["Client tracing / LFU if already enabled"]
    E -->|"Broad"| H["Inspect payloads, COUNT, query plan"]
    F --> I["Small change, benchmark"]
    G --> I
    H --> I
    I --> J["Compare p99, CPU, bytes, correctness"]
```

**Recommended order:**

1. **Scope:** time window, Redis version, primary/shard, affected APIs, and matching deploy changes.
2. **Check resources:** CPU, RSS, network, disk/fork/AOF, output buffers; avoid blaming keys when disk or network is the culprit.
3. **Inspect command mix:** `INFO commandstats`, `SLOWLOG`, and latency monitor.
4. **Inspect sample keys:** `TYPE`, `MEMORY USAGE`, cardinality. If surveying many keys, run budgeted `--bigkeys`/`--memkeys`.
5. **Verify hot access:** sampled client tracing or existing LFU; never alter production eviction policies just to inspect.
6. **Audit queries:** are there unbounded `KEYS`, `HGETALL`, `SMEMBERS`, `XRANGE`, or `ZRANGE` calls?
7. **Turn hypothesis into one change:** e.g., switch `HGETALL` to `HMGET`.
8. **Verify:** lower p95/p99 and CPU/bytes, zero data loss, and no rise in errors/timeouts or out-of-SLO staleness.

### Never Run Destructive "Diagnostic Tricks"

- Never run `KEYS *` on a large production instance just to hunt big keys.
- Never leave `MONITOR` running for hours on a busy primary.
- Never call `MEMORY USAGE ... SAMPLES 0` consecutively across millions of huge collections.
- Never switch `maxmemory-policy` to LFU solely to run `--hotkeys`.
- Never run unbounded concurrency benchmarks against live nodes serving traffic.
- Never delete/trim critical data without retention/backup/reconciliation checks.

## 21. Docker Lab: Creating a Big Key, Hot Key, and Broad Query

This lab uses Redis **7.4** inside **an isolated container**, publishes no ports to the host, and sets `maxmemory` below the container limit to minimize host impact. Commands are instructions for learners to **run themselves** in a Docker setup with sufficient RAM; this text does not claim Redis was executed during authoring.

### Step A — Start a Lab-Only Redis

```bash
docker pull redis:7.4
docker run --name redis-perf-lab --rm -d --memory 384m \
  redis:7.4 redis-server \
  --maxmemory 128mb --maxmemory-policy allkeys-lfu \
  --appendonly no --save ""

docker exec redis-perf-lab redis-cli PING
docker exec redis-perf-lab redis-cli CONFIG GET maxmemory-policy
```

`allkeys-lfu` is **lab-only** to demonstrate `OBJECT FREQ`/`--hotkeys`. `--appendonly no --save ""` disables persistence **strictly for the lab**; never carry that into environments holding important data. The container uses `--rm`, mounts no volume, and **publishes no Redis port**.

### Step B — Create a Small Key, a 1 MiB String, and a 1,000-Field Hash

```bash
docker exec redis-perf-lab redis-cli SET lab:perf:hot:catalog "Redis course"
docker exec redis-perf-lab redis-cli SET lab:perf:course:42:meta "small"
docker exec redis-perf-lab redis-cli EVAL \
  "return redis.call('SET', KEYS[1], string.rep('x', 1024*1024))" \
  1 lab:perf:big:string

docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,1000 do redis.call('HSET',KEYS[1],'f'..i,string.rep('v',256)) end return redis.call('HLEN',KEYS[1])" \
  1 lab:perf:big:hash
```

Loops have **explicit bounds**: exactly 1 MiB String payload, and a 1,000-field Hash with 256-character values; no unbounded data generation. An `EVAL` executes synchronously on Redis and blocks other commands while running; **never copy bulk data-seeding scripts like this to production**.

Measure:

```bash
docker exec redis-perf-lab redis-cli STRLEN lab:perf:big:string
docker exec redis-perf-lab redis-cli HLEN lab:perf:big:hash
docker exec redis-perf-lab redis-cli MEMORY USAGE lab:perf:big:string
docker exec redis-perf-lab redis-cli MEMORY USAGE lab:perf:big:hash
docker exec redis-perf-lab redis-cli INFO memory
```

`STRLEN` is expected to return **1,048,576 bytes**, and `HLEN` **1,000** if commands succeed. `MEMORY USAGE` does not equal raw payload size due to internal overhead and sampling estimation.

### Step C — Find Big Keys and Mem Keys

```bash
docker exec redis-perf-lab redis-cli --bigkeys
docker exec redis-perf-lab redis-cli --memkeys
```

Compare:

- `--bigkeys` highlights the longest String and the Hash with the most fields.
- `--memkeys` focuses on estimated RAM.
- On a tiny idle dataset, this mainly verifies tool behavior and **does not** show production latency.

If a CLI flag is absent on your installed version, inspect `redis-cli --help` and use `TYPE`/`MEMORY USAGE`/`SCAN` on lab keys.

### Step D — Create a Bounded Hot Read Key

In the lab using `allkeys-lfu`:

```bash
docker exec redis-perf-lab redis-cli OBJECT FREQ lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,3000 do redis.call('GET',KEYS[1]) end return 3000" \
  1 lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli OBJECT FREQ lab:perf:hot:catalog
docker exec redis-perf-lab redis-cli --hotkeys
```

The 3,000-iteration loop is a **brief illustrative Lua workload**, not a QPS benchmark, and does not represent concurrent Java clients. `OBJECT FREQ` uses probabilistic LFU increments with decay; **do not expect it to increase by exactly 3,000**. `--hotkeys` reports top keys based on available LFU data.

### Step E — Observe Broad Queries vs. Narrow Projections

To demonstrate **only on the 1,000-field lab Hash**, compare:

```bash
docker exec redis-perf-lab redis-cli HLEN lab:perf:big:hash
docker exec redis-perf-lab redis-cli HGET lab:perf:big:hash f1
docker exec redis-perf-lab redis-cli HMGET lab:perf:big:hash f1 f2 f3
docker exec redis-perf-lab redis-cli HSCAN lab:perf:big:hash 0 COUNT 20
```

Avoid printing a 1,000-field `HGETALL` to the terminal unnecessarily; if verifying exact return volume, run once in the lab and pipe output into a local counter instead of flooding the console. **In real APIs**, request the exact three fields needed rather than fetching everything and trimming in Java.

### Step F — Inspect commandstats, slowlog, and latency

```bash
docker exec redis-perf-lab redis-cli INFO commandstats
docker exec redis-perf-lab redis-cli SLOWLOG GET 10
docker exec redis-perf-lab redis-cli LATENCY LATEST
docker exec redis-perf-lab redis-cli INFO stats
docker stats --no-stream redis-perf-lab
```

`INFO commandstats` shows aggregate workload per command, not hot key names. `SLOWLOG` may be empty if commands stayed below threshold, and `LATENCY LATEST` may be empty if monitoring is off or no events crossed threshold; that is not a lab failure.

### Step G — Scan, Inspect Cursors, and Clean Up Exact Lab Keys

```bash
docker exec redis-perf-lab redis-cli SCAN 0 MATCH 'lab:perf:*' COUNT 10
docker exec redis-perf-lab redis-cli --scan --pattern 'lab:perf:*'
docker exec redis-perf-lab redis-cli UNLINK \
  lab:perf:hot:catalog \
  lab:perf:course:42:meta \
  lab:perf:big:string \
  lab:perf:big:hash
docker stop redis-perf-lab
```

`SCAN` may return a non-zero cursor requiring iteration to finish; `redis-cli --scan` handles iteration per CLI mode. **Never run `FLUSHALL`/`FLUSHDB`** on shared Redis. Stop only the `redis-perf-lab` container you created after verifying ownership.

## 22. Case Studies: Three Incidents with Identical Symptoms

### Scenario A — "Redis Has a Big Key, So That Must Cause p99"

A 20 MiB archive String is read once per day. During a p99 spike, `INFO commandstats` shows mostly `GET` and traffic concentrated on a 200-byte String receiving 50,000 hits/sec.

**Analysis:** the archive is a big key needing retention/RAM management, yet the **tiny hot key** drives continuous load. Never delete archive data blindly to fix p99; offload the hot GET via caching and re-measure network/CPU.

### Scenario B — "GET Is Fast, Yet Java Takes 400 ms"

Redis SLOWLOG shows no slow commands. Java calls `HGETALL` on a 150,000-field Hash, creating huge Maps, GC pressure, and JSON serialization overhead.

**Analysis:** Redis server processing may stay under the SLOWLOG threshold, while response bytes, network transfer, and Java deserialization slow down end-to-end execution. Switch to `HMGET` for required fields or paginate; measure Java heap, GC, network, and p99 before/after.

### Scenario C — "Cluster Covers All 16,384 Slots, Why Is One Primary Hot?"

All event keys for a massive tenant use the `{tenant42}` tag. Millions of keys land in **one slot** on one primary; the other two primaries stay mostly idle.

**Analysis:** healthy slot coverage does not mean balanced load. Check hash tags and atomicity boundaries; re-key by course/partition if permitted. Moving a slot to another primary **does not split that single slot's load**.

### Scenario D — "Lower SLOWLOG Threshold to 0 and See Everything"

Ops sees Redis slowing down and enables logging every command on busy production. Slowlogs overflow continuously without lowering application latency.

**Analysis:** logging every command adds overhead without showing which keys consume bandwidth or cause Java pool waits. Use controlled scopes/thresholds, client instrumentation, and payload measurement.

### Scenario E — "SCAN Is Safe, So Call It on Every Request"

A course search API runs `SCAN MATCH edu:course:*` across multiple loops and filters in Java; once keys reach millions, p99 surges.

**Analysis:** SCAN spreads traversal cost across calls, **it does not make full-dataset search O(1)**. Build indexes by tenant/status/title or use a dedicated search engine; cache results and bound queries.

## 23. Troubleshooting: From Symptom to Verification

| Symptom | Candidate cause to investigate | Measure/fix |
| --- | --- | --- |
| Memory rises while QPS is normal | Big String/Hash/untrimmed Stream | `MEMORY USAGE`, `XLEN`, retention |
| `--bigkeys` flags largest Hash | High field count, not necessarily highest RAM | `HLEN` + `MEMORY USAGE` |
| High CPU with empty SLOWLOG | Many fast small commands or network/output overhead | `INFO commandstats`, QPS, bytes/s |
| High Java p99, low Redis execution | Pool wait, TLS, large replies, GC | Client tracing, reply size, heap |
| `OBJECT FREQ` does not run | Not using LFU policy | Never swap prod policy; use client-side sampling |
| `--hotkeys` lacks results | Unsupported CLI/policy or insufficient LFU stats | Check policy, CLI version, use tracing |
| `SCAN` returns empty batch with non-zero cursor | Normal hint and hash-table scan behavior | Continue until cursor 0 |
| SCAN export contains duplicates | No snapshot/uniqueness guarantee | Deduplicate/idempotency in job |
| Redis Cluster bigkeys scan "misses" keys | Scanned only one node | Scan each primary with node/slot context |
| `HGETALL` triggers Java API OOM | Massive DTO, object allocation/GC | Projection, bounds, streaming/batching |
| `XRANGE - +` times out | Returns too many Stream entries | `COUNT` and cursor ID |
| `ZSCAN` used for leaderboard gives wrong order | ZSCAN does not sort by score | Bounded `ZRANGE` by rank/score |
| One primary overloaded despite even slots | Hot slot/key, overly broad tag | Per-key/slot heatmap, caching/repartitioning |
| Evictions rise, backend DB slows | Cache miss stampede | TTL jitter, single-flight, adequate RAM |
| `UNLINK` completes yet RSS stays flat | Lazy freeing / allocator retention | Monitor `INFO memory`, OS/cgroup |

**Never conclude "it's a big key" from one tool alone.** Always correlate data type, memory bytes, command mix, access frequency, reply size, and CPU/network state.

## 24. Performance Implementation and Testing Checklist

1. Define SLOs for **p50/p95/p99**, throughput, cache hit/miss, and acceptable CPU/RAM/network budgets.
2. Define big-key thresholds **per data type and workload**, not a single arbitrary number for all.
3. On a single key, use `TYPE`, `MEMORY USAGE`, and `STRLEN`/`HLEN`/`SCARD`/`ZCARD`/`LLEN`/`XLEN` accordingly.
4. Run `--bigkeys`/`--memkeys` on budgeted scan schedules; never run `KEYS *`.
5. Detect hot keys via Java sampling or LFU if already chosen operationally; never change production eviction policies just to inspect.
6. Monitor `INFO commandstats`, `SLOWLOG`, `INFO stats`, latency, and client metrics over time.
7. Never call `HGETALL`/`SMEMBERS`/`LRANGE 0 -1`/`XRANGE - +`/`ZRANGE 0 -1` if the API needs only a slice.
8. Distinguish **SCAN cursors** from stable pagination: SCAN is not a snapshot and can emit duplicates.
9. Use bounded top-N for Sorted Sets; `COUNT` + next ID for Streams; needed fields for Hashes.
10. Measure **reply bytes and Java deserialization**, not just Redis execution time.
11. In Cluster, inspect every primary, hash slot, hash tag, and hot slot before rebalancing.
12. Consider L1 caches, consistency-aware replica reads, TTLs, and single-flight for hot reads.
13. Stripe hot write keys only when business contracts allow aggregating across buckets.
14. Never alter data models, delete big keys, swap eviction policies, or push production load without backups, bounded scope, and stop conditions.
15. Benchmark before/after on realistic workloads, verifying correctness, errors, and tail latency.

## 25. Self-Check Questions

1. How do big keys, hot keys, and broad queries differ? Can one key exhibit all three?
2. Why can `GET` on a 10 MiB String slow down a Java API even though Redis key lookup is fast?
3. Which command reports a Hash's field count without returning all fields and values?
4. What does `MEMORY USAGE` measure? Why does it differ from a String's payload length?
5. How do `--bigkeys` and `--memkeys` answer different questions?
6. Why should you not assume the "Hash with the most fields" is automatically the "Hash using the most RAM"?
7. Which policy does `redis-cli --hotkeys` depend on? Why should you not change production policy just to run it?
8. Does `OBJECT FREQ` equal the exact GET count over the past minute?
9. Which latency segment does SLOWLOG measure? Why might a hot GET never appear in it?
10. When an API takes 150 ms while Redis SLOWLOG is empty, which Java/network layers should be checked?
11. How do `KEYS *` and `SCAN` differ in their impact on a large keyspace?
12. Why does `COUNT 100` not guarantee `SCAN` always returns exactly 100 keys?
13. Why must a batch job using `SCAN` handle duplicate or disappearing/appearing keys?
14. For an API displaying only three fields, why is `HMGET` better than `HSCAN` over the whole Hash?
15. Does `ZSCAN` return members sorted by score for building a leaderboard page?
16. With Streams, how do you use `XRANGE` to avoid returning all entries?
17. How many slots does Redis Cluster have? Why does one hot key not split across multiple primaries?
18. How does an overly broad hash tag create a hot slot?
19. Why does an L1 cache for hot reads need invalidation/reconnect handling?
20. When striping a counter across multiple keys, why is the sum not an atomic snapshot?
21. When should `UNLINK` be used for big keys, and why does host RAM not drop immediately?
22. What risks arise from enabling `MONITOR` or slowlog threshold 0 on busy production?
23. If data is scanned via `SCAN` on every request, why should you design a business index instead?
24. Propose a dashboard capable of distinguishing big keys, hot keys, broad queries, and Redis memory pressure.
25. If a change raises throughput while also raising p99, errors, and stale data, can you declare the optimization successful?

**Key takeaway:** **Big keys** measure scale by bytes, cardinality, and management cost; **hot keys** measure concentration of access/CPU; **broad queries** fetch more data than needed. `redis-cli --bigkeys`, `--memkeys`, `MEMORY USAGE`, and cardinality commands help locate big keys; `--hotkeys`/`OBJECT FREQ` rely on LFU and are only estimates; `SLOWLOG` and `INFO commandstats` reveal command costs without automatically identifying every hot key. Avoid `KEYS *` on large datasets, use controlled `SCAN` for batch traversal, and use **projections/COUNT/top-N** for online APIs. In Redis Cluster, inspect every primary and hash tag. Good engineering means **measuring root cause → small change → verifying p99, RAM, network, and correctness**, never optimizing blindly for a single metric.

### Official References

- [Redis latency optimization — investigating latency sources](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
- [Redis CLI — bigkeys, memkeys, and hotkeys](https://redis.io/docs/latest/develop/tools/cli/).
- [MEMORY USAGE — measuring key memory](https://redis.io/docs/latest/commands/memory-usage/).
- [SCAN — cursor, COUNT, MATCH, and result guarantees](https://redis.io/docs/latest/commands/scan/).
- [SLOWLOG — tracking command processing duration](https://redis.io/docs/latest/commands/slowlog/).
- [INFO — commandstats, stats, memory](https://redis.io/docs/latest/commands/info/).
- [OBJECT FREQ — approximate LFU access frequency](https://redis.io/docs/latest/commands/object-freq/).
- [Redis Cluster specification — hash slots and hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
