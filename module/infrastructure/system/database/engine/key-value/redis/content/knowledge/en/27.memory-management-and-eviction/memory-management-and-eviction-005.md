# LRU, LFU, TTL, and Eviction Victim Selection Behavior in Redis

Redis serves data primarily in RAM. When multiple applications share Redis as a cache, memory is bounded and cannot keep every key forever. Redis provides **maxmemory** and **maxmemory-policy** to govern how it responds when memory needs to be freed: rejecting operations that increase memory or proactively **evicting** certain keys. Common policies are based on **LRU** (least recently used), **LFU** (least frequently used), **TTL** (remaining lifetime), or random selection.

The core point is that **TTL expiration and maxmemory eviction are two separate mechanisms**. A key with 15 minutes remaining on its TTL can still be evicted immediately if the policy permits and Redis lacks memory. Conversely, a key without a TTL can survive for a long time yet still be evicted under an **allkeys-** policy. In particular, Redis's LRU/LFU are implemented via **approximation and sampling**, not by maintaining an exact list of every key in access order.

This lesson belongs to the **Memory Management and Eviction** chapter of the Redis module. It connects Strings/Hashes/Sets/Sorted Sets/Streams, TTL design, caching from Java, Redis Cluster, replication, and persistence, while guiding policy selection by workload, inspecting **INFO memory/stats**, avoiding **`OOM command not allowed when used memory > 'maxmemory'`** errors, and safely testing eviction.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **key expiration**, **eviction**, **deletion**, and **persistence**.
2. Read **maxmemory**, **maxmemory-policy**, and **maxmemory-samples** values.
3. Explain the full set of **allkeys-**, **volatile-**, and **noeviction** policy groups.
4. Describe recency-based LRU and frequency-with-decay-based LFU.
5. Understand the **sampling approximation** mechanism without mistaking it for exact LRU/LFU across the entire keyspace.
6. Analyze why **volatile-ttl** can pick keys close to expiration without necessarily picking the globally lowest-TTL key.
7. Predict the impact of **EXPIRE**, **PERSIST**, **SET**, and **SET KEEPTTL** on the eviction-eligible key set.
8. Explain why **volatile-\*** can report OOM even while Redis holds many keys without TTLs.
9. Measure eviction, expiration, cache hit ratio, miss penalty, and related memory metrics.
10. Design Java caches with TTLs, cache-miss handling, and data-source protection during sudden eviction.
11. Understand `maxmemory` and eviction limits per Redis process/shard in Cluster.
12. Design a verification lab and runbook when memory fills up, cache hit rate drops, or Redis hits OOM.

## 2. Four Ways a Key Can Disappear

A key can cease to exist for several reasons:

| Cause | Condition | Example | Behavior |
| --- | --- | --- | --- |
| **Explicit Delete** | Application deletes | DEL, UNLINK | Key is deleted on request |
| **Expiration** | TTL/expiration deadline passed and Redis detects expiry | EXPIRE, SET EX | Redis removes key due to TTL |
| **Eviction** | Memory pressure and maxmemory-policy permits | allkeys-lru, volatile-lfu | Redis removes key to free RAM |
| **Mutation/Overwrite** | Command replaces value or key lifecycle | SET, RENAME, RESTORE | State/TTL may change |

Three easily confused events are:

~~~text
del       -> key deleted per command semantics
expired   -> key deleted by Redis due to expiration
evicted   -> key evicted by Redis per memory policy
~~~

To receive corresponding keyevent notifications, **notify-keyspace-events** must be configured with the proper flags. However, Pub/Sub notifications are **not durable, have no replay**, and cannot serve as a sole audit source.

### 2.1. Eviction Can Happen Before TTL

Suppose:

~~~bash
redis-cli SET cache:item:42 value EX 3600
~~~

One hour is a maximum lifetime imposed by TTL; it is **not a guarantee Redis will retain the key for a full hour**. When memory runs short, the key can still be evicted after seconds under policies that allow it.

### 2.2. Expiration Does Not Depend on maxmemory

Redis can still remove expired keys even when **maxmemory 0** (no Redis-imposed limit) or using **noeviction**. Expiration is a lifetime-management mechanism and does not require reaching `maxmemory`.

### 2.3. Delete Is Not an LRU/LFU Algorithmic Decision

If Java calls DEL or UNLINK, Redis does not need to compare key "hotness/coldness". Explicit deletion raises cache misses, yet **should not be counted as an eviction decision**.

## 3. Memory Check and Key Selection Flow

~~~mermaid
flowchart TD
    A["Redis receives command that may increase memory"] --> B{"Does maxmemory have a threshold?"}
    B -->|No| C["Handle per RAM and other mechanisms"]
    B -->|Yes| D{"Exceeding eviction threshold?"}
    D -->|No| E["Execute command normally"]
    D -->|Yes| F{"maxmemory-policy"}
    F -->|noeviction| G["May return OOM error for writes"]
    F -->|allkeys-*| H["Pick candidates across all keys"]
    F -->|volatile-*| I["Pick candidates across keys with TTL"]
    H --> J["Sample / rank per policy"]
    I --> J
    J --> K{"Candidate found and enough freed?"}
    K -->|Yes| L["Evict, then continue execution"]
    K -->|No| G
~~~

This diagram is conceptual. Redis's exact checking and eviction mechanics depend on version, command type, memory accounting, and write rate. Do not interpret this as saying eviction runs strictly once before every command or that Redis guarantees memory usage always stays below `maxmemory` after every operation.

### 3.1. maxmemory Is a Data Budget, Not an Absolute RSS Ceiling

Redis also has memory overhead from the allocator, buffers, replication, AOF, client connections, fragmentation, and fork/copy-on-write. Certain buffer types are excluded from the memory counted for eviction.

Therefore:

~~~text
maxmemory = 1 GiB
~~~

**does not mean the Redis process is guaranteed to occupy at most 1 GiB of physical RAM**. Monitor `used_memory_rss` and host/container headroom.

### 3.2. Eviction Frees Data, Yet Has a Cost

Evicting keys is not free: Redis must find candidates, delete data structures, update metadata, and potentially generate command propagation for replication/AOF. Although eviction helps avert OOM, excessive workload churn still raises CPU, p99 latency, and miss penalties.

## 4. Policy Groups Supported by Redis

Common policies:

| Policy | Eligible key set | Selection principle |
| --- | --- | --- |
| **noeviction** | Does not auto-evict | Rejects write operations that may increase memory when needed |
| **allkeys-lru** | All keys | Prioritizes least recently used keys |
| **allkeys-lfu** | All keys | Prioritizes least frequently used keys |
| **allkeys-random** | All keys | Selects randomly |
| **volatile-lru** | Only keys with TTL | Prioritizes least recently used |
| **volatile-lfu** | Only keys with TTL | Prioritizes least frequently used |
| **volatile-random** | Only keys with TTL | Selects randomly |
| **volatile-ttl** | Only keys with TTL | Prioritizes shorter remaining lifetime |

Read configuration:

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
~~~

### 4.1. allkeys Differs from volatile in the **Candidate Set**

**allkeys-** considers every key in the Redis instance's keyspace, including keys **without a TTL**.

**volatile-** considers only keys that currently have **expire metadata/TTL**. The name volatile does not mean Redis measures "mutable" data, SET frequency, or low-importance data.

### 4.2. volatile-ttl, Not allkeys-ttl

Redis commonly offers **volatile-ttl**, with no corresponding **allkeys-ttl** policy. Practical reason: keys without a TTL have no expiration timestamp to compare under this principle.

### 4.3. Not Every Application Should Use LRU

LRU/LFU usually fit caches capable of reloading data. When Redis serves as a source of truth holding jobs, critical sessions, inventory, or unprocessed Streams, auto-evicting under cache memory pressure can cause business data loss.

If key loss is unacceptable, **noeviction + capacity management + persistence/backups** may be more suitable, though you must be ready to handle write OOM and scale before memory fills.

## 5. LRU: Least Recently Used

**LRU** prioritizes removing keys **not accessed for a long time**, based on the assumption that recently used data has a higher likelihood of being used again.

Illustrative state example:

~~~text
key A: GET 1 second ago
key B: GET 10 minutes ago
key C: GET 2 minutes ago

Candidates under ideal LRU:
  B before C before A
~~~

### 5.1. Ideal LRU Differs from Redis LRU

An exact LRU structure might use a list updating order on every access, yet doing so for massive key counts carries significant memory/CPU overhead. Redis uses access metadata and **an approximate sampling eviction algorithm**, rather than maintaining an exact global list of every key.

Hence, in the example, Redis **may** pick B, yet offers no guarantee it always picks B if the sample did not include B.

### 5.2. Cases Where LRU Fits Well

- Caching API responses with temporal locality.
- Caching objects just accessed that are likely to be read again soon.
- Workloads where the hot-key set shifts over time.
- Redis serving mostly data rebuildable from a database.

### 5.3. LRU's Weakness Against Scans

Suppose 100 crucial keys are hot, and then a background job sequentially reads **one million keys only once**. That scan pass can make many unimportant keys look "recently accessed".

LRU can suffer **cache pollution**: once-accessed keys push useful older keys out of the cache. LFU can resist scan patterns better because it tracks longer-term frequency, though LFU has trade-offs when hot keys shift.

### 5.4. Recency Is Not TTL

A key just read via GET with only 1 second of TTL left can still be favored for retention by LRU because of recent access. Redis will still delete the key when its TTL expires, independent of its LRU score.

## 6. LFU: Least Frequently Used

**LFU** prioritizes removing keys with lower usage frequency, assuming frequently requested keys deserve to stay in cache.

~~~text
key A: 100 GETs in a usage window
key B:   2 GETs
key C:  40 GETs

In ideal LFU:
  B is a stronger eviction candidate than A or C
~~~

Redis does not keep an exact 64-bit counter on every key to implement LFU. Redis uses an **8-bit logarithmic probabilistic counter** combined with **decay** to keep counters from growing endlessly.

### 6.1. LFU Counter Does Not Equal GET Count

The value shown by **OBJECT FREQ** when an LFU policy is active is an encoded usage-frequency indicator—not total request count, not QPS, and not an exact hit counter.

Additional accesses may increment the counter less frequently due to the probabilistic mechanism. Do not see `OBJECT FREQ=20` and conclude there were exactly 20 GETs.

### 6.2. LFU Protects Long-Term Hot Keys

When a workload consists of a few very hot keys and many read-once keys, LFU can protect the hot keys better than LRU.

### 6.3. LFU Needs Decay to Adapt

A key that was hot weeks ago yet is no longer used should not be kept forever. Redis uses timing info and **lfu-decay-time** to let frequency decay over time.

Do not misunderstand LFU as a "non-decreasing counter of total history since key creation".

### 6.4. LFU Is Also Not an Exact Algorithm

Because it both uses probabilistic counters and selects candidates from samples, Redis LFU is **approximate**. Two keys with the same counter can have different true access frequencies; eviction order is not determined solely by `OBJECT FREQ`.

## 7. Redis Samples Candidates Rather Than Scanning Every Key

An important config command:

~~~bash
redis-cli CONFIG GET maxmemory-samples
~~~

Redis picks LRU/LFU candidates via **key sampling** and supporting pools holding good candidates. This reduces CPU cost compared to sorting the entire keyspace precisely whenever memory runs short.

### 7.1. Sample Levels and Trade-Offs

- Low sample count: faster decisions, may pick a less-than-ideal candidate.
- High sample count: more information about keys, eviction closer to ideal policy, yet costs more CPU.
- No sample value guarantees an exact algorithm every time.

Some Redis configs/versions use **5** as the default, yet always verify **CONFIG GET maxmemory-samples** on your actual system.

### 7.2. Sampling Example

Suppose ideal LRU wants to evict B because B has been idle for 600 seconds, yet Redis draws a sample containing A, C, D, and E. If C (idle 300 seconds) is the least recent candidate in the sample, C may be selected instead of B.

You cannot write unit tests asserting **the exact key name evicted** when Redis faces memory pressure, even if one key has the longest idle time in the entire keyspace.

### 7.3. Do Not Confuse Sampling with the RANDOM Policy

**allkeys-random/volatile-random** intentionally pick randomly within the eligible set. **allkeys-lru/allkeys-lfu** also involve sampling, yet rank by recency/frequency signals within the sample.

They differ in both objective and statistical behavior.

## 8. TTL: Time To Live and the Volatile Key Set

TTL attaches an expiration timestamp to a key. Common commands:

~~~redis
SET cache:user:42 value EX 300
TTL cache:user:42
PTTL cache:user:42
EXPIRE cache:user:42 600
PERSIST cache:user:42
~~~

Meaning:

- **SET ... EX 300**: creates value with a ~300-second lifetime.
- **TTL**: remaining seconds; negative values indicate missing key or no TTL per contract.
- **PTTL**: millisecond resolution.
- **EXPIRE**: sets or updates lifetime of an existing key.
- **PERSIST**: removes expiration so the key is no longer in the TTL key group.

### 8.1. TTL Is an Upper Bound, Not a Retention Guarantee

A key with a 300-second TTL can be evicted immediately per policy if Redis needs RAM. Having a positive TTL does not force Redis to retain data until expiration.

### 8.2. TTL Expiration Is a Separate Process

Redis has **lazy expiration** when accessing expired keys and **active expiration** to proactively clean up expired keys. Keys may be cleaned up slightly after their theoretical TTL deadline depending on load and Redis detection.

In applications, expired keys are treated as non-existent; **expired notifications** are not a precision timer for running deadline-critical workflows.

### 8.3. A Key with TTL Can Also Be Evicted by allkeys-LRU/LFU

The `allkeys` policies do not look only at TTL keys; keys with TTL and keys without TTL sit together in the candidate group.

Conversely, `volatile` policies look only at keys with TTL, even if a key without TTL is huge and rarely used.

## 9. volatile-ttl: Selecting Keys Closest to Expiration

**volatile-ttl** is a policy considering keys **currently having a TTL** and prioritizing keys with **shorter remaining lifetime**.

Example at a point in time:

~~~text
cache:A  5 seconds TTL left
cache:B  30 minutes TTL left
cache:C  2 hours TTL left
user:D   no TTL
~~~

Under memory pressure, in the ideal selection model, **cache:A** is the most logical candidate. **user:D** is ineligible for the `volatile-ttl` policy.

### 9.1. Why Not Keep Keys About to Expire?

If key A will self-expire very soon, evicting it first can reduce cache value loss compared to evicting B, which was just refreshed and will live longer.

However, this is not universally optimal for every workload. A key about to expire might be super hot or expensive to reload; `volatile-ttl` does not directly measure hit rate/miss penalty.

### 9.2. Does Not Guarantee Picking the Globally Lowest TTL in the Keyspace

Redis uses sampling/selection mechanisms suited to the policy. Thus **volatile-ttl prioritizes smaller TTLs among examined candidates**, rather than scanning the entire expiry dictionary to guarantee always picking the lowest-TTL key.

### 9.3. Without TTL, Cannot Be Selected

If all keys **lack a TTL**, `volatile-ttl` has no candidates to evict. Redis may return OOM on memory-allocating writes, even though the instance holds many keys.

This is a key difference between **volatile-ttl** and **allkeys-lru**.

## 10. volatile-lru and volatile-lfu: Considering Only Keys with TTL

Both policies combine **LRU/LFU selection** with **the candidate set having TTL**.

~~~text
volatile-lru:
  Candidates = keys with expire metadata
  Ranking    = recency, prioritizing less recently used keys

volatile-lfu:
  Candidates = keys with expire metadata
  Ranking    = frequency estimate, prioritizing less frequently used keys
~~~

| Key | TTL | Access | Eligible for volatile? |
| --- | --- | --- | --- |
| **cache:hot** | 10 minutes | 100 GET/min | Yes |
| **cache:cold** | 1 hour | 1 GET/hour | Yes |
| **config:permanent** | No TTL | Unread for 30 days | **No** |
| **user:session** | 5 minutes | 5 GET/min | Yes |

With `volatile-lru`, Redis tends to keep `cache:hot` over `cache:cold` if access history aligns and both appear in the sample. It **cannot select `config:permanent`**, even though that key is very cold and large.

### 10.1. Advantages

Can protect **non-TTL** keys from eviction within the same Redis instance while allowing TTL cache keys to compete for RAM.

### 10.2. Disadvantages

If most memory is held by keys without TTL, Redis can evict all TTL keys and then **have no candidates left**. Redis then returns OOM on writes needing memory, despite many non-TTL keys remaining.

### 10.3. TTL Does Not Automatically Prioritize Keys in volatile-lru/lfu

Under `volatile-lru`, a key with 1 second of TTL that was just read via GET can appear "fresher" than a key with 1 hour of TTL unread for 30 minutes. The policy evaluates recency, not TTL ranking.

Under `volatile-lfu`, a key with a short TTL yet high frequency can be retained if Redis prioritizes frequency over remaining lifetime.

### 10.4. When to Use?

When a Redis instance serves caches with TTL alongside a few critical non-TTL keys, `volatile-lru/lfu` can help. However, if critical data must not be lost, **separating caches from persistent state** is usually easier for risk management than sharing one instance.

## 11. SET, EXPIRE, PERSIST, and the Eligible Key Set

A key can **enter and leave** the `volatile` policy's candidate set via normal operations.

### 11.1. Default SET Usually Wipes Old TTL

~~~redis
SET lab:eviction:user:1 value EX 60
TTL lab:eviction:user:1
SET lab:eviction:user:1 updated
TTL lab:eviction:user:1
~~~

The second `SET` by default replaces the value and **removes the existing TTL**, unless a TTL-preserving option is chosen. `TTL` at the end typically returns **-1**, meaning the key exists without expiration.

Under **volatile-lru/lfu/ttl**, that key **is no longer an eviction candidate**.

### 11.2. SET KEEPTTL Preserves TTL

~~~redis
SET lab:eviction:user:2 value EX 60
SET lab:eviction:user:2 updated KEEPTTL
TTL lab:eviction:user:2
~~~

Redis preserves the original expiration per `KEEPTTL` semantics. Java applications must distinguish which cache refreshes want to extend TTL, preserve TTL, or clear TTL.

### 11.3. PERSIST Removes Key from the Volatile Set

~~~redis
SET lab:eviction:user:3 value EX 60
PERSIST lab:eviction:user:3
TTL lab:eviction:user:3
~~~

After `PERSIST`, the key has no TTL, yet can still be picked by `allkeys-lru/lfu`.

### 11.4. EXPIRE Brings Key Back to the Volatile Set

~~~redis
SET lab:eviction:user:4 value
EXPIRE lab:eviction:user:4 120
~~~

The key becomes **eligible** again in the volatile set if it exists and retains expire metadata.

### 11.5. Interpreting TTL

| TTL | Interpretation |
| --- | --- |
| **-2** | Key does not exist |
| **-1** | Key exists without TTL |
| **>= 0** | Remaining time, in seconds |

`PTTL` returns milliseconds. Checking TTL once does not guarantee key retention, because concurrent writers, expiration, and eviction can happen right afterward.

## 12. noeviction: Data Must Not Be Silently Lost Under Memory Pressure

With:

~~~conf
maxmemory-policy noeviction
~~~

Redis does not automatically remove keys solely to make space for writes. When counted memory exceeds `maxmemory`, commands that can increase memory typically hit errors like:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

### 12.1. OOM Does Not Mean Redis Crashed or Every Command Fails

Some read commands can still work, and memory-reducing commands like `DEL`/`UNLINK` can help free RAM. Rejection scope depends on command flags, server state, and version, so do not assume every write command behaves identically.

### 12.2. noeviction Suits Data Requiring Loss Control

- Unprocessed Streams/queues that must not be arbitrarily deleted.
- Counters/markers playing critical roles.
- Transaction session or inventory data where eviction is forbidden.
- Workloads wanting explicit write errors rather than silent key loss.

However, `noeviction` **does not add RAM**: alerts, capacity planning, and write-error handling logic are required.

### 12.3. noeviction Does Not Mean Data Durability

If Redis restarts without proper RDB/AOF/backups, data can still be lost. `noeviction` only governs memory pressure; it does not ensure fsync, replication, or exactly-once semantics.

## 13. The Random Policies

Redis also provides:

~~~text
allkeys-random
volatile-random
~~~

Unlike LRU/LFU, random does not rank by hotness, so it can evict very hot keys while keeping rarely used ones. Yet for nearly uniform or low-reuse workloads, random's overall performance may suffice.

### 13.1. When to Consider Random?

- Roughly uniform access probability.
- Similar miss penalties across keys.
- Cache entries replaced frequently where recency/frequency carry little signal.
- Empirically benchmarked on a representative workload.

### 13.2. volatile-random Still Picks Only Keys with TTL

The word `random` does not erase **volatile**. If no keys have TTL, Redis has no candidates to evict.

### 13.3. You Cannot Judge the Best Policy from ops/sec Alone

Compare hit ratio, bytes evicted, CPU, database refill QPS, and API p95/p99 as well. A policy that preserves important keys can be worth far more than a minor throughput edge.

## 14. LFU Tuning: lfu-log-factor and lfu-decay-time

Read configuration:

~~~bash
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
~~~

### 14.1. lfu-log-factor

Redis uses a probabilistic/logarithmic LFU counter. **lfu-log-factor** adjusts how fast the counter grows as accesses rise.

- Changing the factor alters frequency sensitivity.
- The counter does not grow linearly with request count.
- Exact GET count cannot be deduced from `OBJECT FREQ`.

### 14.2. lfu-decay-time

**lfu-decay-time** controls how quickly frequency decays over time, specified in minute intervals in Redis.

Decay lets a key that was once very hot yet is now rarely used gradually lose priority relative to newly frequently accessed keys.

### 14.3. Scenarios to Evaluate

| Workload | Option to test | Explanation |
| --- | --- | --- |
| Hot keys stable for days | LFU | Retains frequently requested keys |
| Hot set changes every minute | LRU or faster-decaying LFU | Prioritizes recency responsiveness |
| Scans of many keys only once | LFU | Can reduce cache pollution |
| Very little repeated access | Random/LRU/LFU all need benchmarks | Frequency/recency offer little signal |
| Very short TTL cache | Volatile-TTL or LRU/LFU depending on miss cost | TTL and eviction serve different goals |

### 14.4. After Changing Policy

LRU/LFU metadata have distinct encodings and interpretations. When switching between policies, do not assume historical counters accurately reflect the new workload; allow a warm-up phase and re-measure.

### 14.5. Do Not Apply Numbers from Old Blogs to Every Version

Eviction details, defaults, and memory metrics vary across Redis releases. Record version/config alongside benchmarks so you know which environment was evaluated.

## 15. OBJECT IDLETIME, OBJECT FREQ, and Key Hotness

Redis provides:

~~~bash
redis-cli OBJECT IDLETIME lab:eviction:sample
redis-cli OBJECT FREQ lab:eviction:sample
~~~

**Both are not necessarily meaningful under the same eviction policy**: Redis uses different key metadata for LRU and LFU.

| Command | Signal | Limitation |
| --- | --- | --- |
| **OBJECT IDLETIME** | How long a key has gone unaccessed under LRU/non-LFU policies | Unavailable in this form when using LFU |
| **OBJECT FREQ** | Estimated usage frequency under LFU policies | Not an exact hit count |
| **TTL/PTTL** | Remaining lifetime | Does not measure hotness |
| **MEMORY USAGE** | Estimated memory size of a key | Uses sampling on composite objects |
| **TYPE** | Data type | Measures neither recency nor frequency |

### 15.1. Example When Using allkeys-lru

~~~bash
redis-cli CONFIG GET maxmemory-policy
redis-cli OBJECT IDLETIME lab:eviction:sample
~~~

Measure idle time to gauge relatively how long a key has gone unused. Note that accessing a key with GET can update recency metadata; thus measurements in a live-traffic environment fluctuate.

### 15.2. Example When Using allkeys-lfu

~~~bash
redis-cli CONFIG GET maxmemory-policy
redis-cli OBJECT FREQ lab:eviction:sample
~~~

Do not convert `FREQ` values into GET counts or QPS. LFU uses a probabilistic counter with decay, suited for relative comparison rather than business counting.

### 15.3. Do Not Run OBJECT Across the Entire Production Keyspace

Scripts scanning millions of keys and calling `OBJECT` continuously can load Redis and skew observations. Use controlled sampling and application telemetry to measure workloads.

## 16. Memory Accounting: Why Does maxmemory Differ from RSS?

Observe on a test Redis instance:

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
redis-cli INFO clients
~~~

| Metric | Perspective |
| --- | --- |
| **used_memory** | Memory managed by the Redis allocator |
| **used_memory_rss** | Resident RAM recorded by the OS |
| **used_memory_peak** | Peak `used_memory` |
| **used_memory_dataset** | Dataset memory portion per stats |
| **mem_not_counted_for_evict** | Certain buffers excluded from eviction threshold |
| **mem_replication_backlog** | Replication backlog memory |
| **mem_total_replication_buffers** | Total replication buffers, if version supports |
| **mem_clients_normal** | Normal client connection memory |
| **mem_aof_buffer** | AOF buffer memory, if present |
| **maxmemory** | Redis configured limit |
| **maxmemory_policy** | Eviction policy |
| **mem_fragmentation_ratio** | RSS/allocator fragmentation indicator |

### 16.1. Buffers Excluded from Eviction Still Consume RAM

Certain replication/AOF buffers may be excluded from eviction checks to prevent eviction loops that amplify replication/AOF traffic and trigger more eviction.

Even so, buffers still **consume real RAM**. Setting `maxmemory` right against container limits easily triggers OOM-kill when buffering, fragmentation, or fork/COW rises.

### 16.2. RSS Does Not Necessarily Drop Right After Eviction

Eviction can lower **used_memory**, yet RSS can stay high because the allocator has not returned memory pages, due to fragmentation, or memory already allocated to the process. Do not conclude eviction is broken just because RSS does not drop proportionally on the spot.

### 16.3. Structured Data Has Overhead

A Hash, Sorted Set, or Stream incurs memory overhead for metadata, encoding, pointers, and indexes. Raw value size does not reflect full resource consumption.

~~~bash
redis-cli MEMORY USAGE lab:eviction:sample
redis-cli TYPE lab:eviction:sample
~~~

**MEMORY USAGE** helps estimate a key's memory; for composite objects, results may rely on element sampling. Do not scan the whole production keyspace just to measure every key.

### 16.4. System Headroom

Beyond the dataset, reserve RAM for client buffers, replication backlog, AOF/RDB, fork/COW, fragmentation, and sudden traffic spikes. In Kubernetes, the cgroup/container memory limit is the critical physical boundary, not just Redis `maxmemory`.

## 17. Observing Eviction, Expiration, and Cache Hit Rate

~~~bash
redis-cli INFO stats
redis-cli INFO keyspace
redis-cli INFO memory
~~~

| Counter | Meaning |
| --- | --- |
| **keyspace_hits** | Number of key lookups found |
| **keyspace_misses** | Number of key lookups not found |
| **evicted_keys** | Total keys evicted since counter started |
| **expired_keys** | Total keys cleaned up due to TTL |
| **total_commands_processed** | Total commands processed |
| **instantaneous_ops_per_sec** | Command rate at observation time |
| **db0:keys,expires,avg_ttl** | Key/TTL stats per DB if available |

### 17.1. Hit Ratio Over a Time Window

\[
\mathrm{hitRatio}=
\frac{\Delta\mathrm{keyspace\_hits}}
{\Delta\mathrm{keyspace\_hits}+\Delta\mathrm{keyspace\_misses}}
\]

If in 5 minutes there are **90,000 hits** and **10,000 misses**, the hit ratio is **90%**.

Always use **counter deltas** between two measurements, rather than taking cumulative ratios since Redis startup when evaluating a recent eviction policy change.

### 17.2. Why Does Redis Hit Ratio Differ from HTTP Cache Hit Ratio?

- One Redis command can look up multiple keys.
- Java client-side caches can return hits without calling Redis.
- Misses can occur because keys were never created, not because of eviction.
- TTLs and explicit DELs also cause misses.
- Application prefix or workload changes shift hit rate even without policy changes.

### 17.3. Miss Penalty Matters More Than Raw Hit Ratio

A key requiring a 500 ms SQL query to rebuild is far costlier than one recomputed in 1 ms. Thus optimize **refill cost, p95/p99 latency, database QPS**, and background load.

### 17.4. Distinguishing Eviction from Expiration

If misses rise while `evicted_keys` stays flat, inspect overly short TTLs, explicit deletes, key builder bugs, or new data. If `evicted_keys` climbs fast while `used_memory` hugs the threshold, revisit policy and capacity.

## 18. Choosing Policies for Real Workloads

### 18.1. Stable Hot Keys

~~~text
1% of keys receive 80% of GETs
99% of keys are rarely read
Hot set is stable for days
~~~

**allkeys-lfu** is worth benchmarking because it tends to retain frequently accessed keys. LRU can also work well if the hot set is read continuously; there is no guarantee LFU always wins.

### 18.2. Hot Keys Shifting Quickly by the Hour

~~~text
Morning: campaign A is hot
Noon: campaign B is hot
Afternoon: campaign C is hot
~~~

**allkeys-lru** can adapt quickly via recency. LFU uses decay, yet older hot keys can sometimes keep high frequency for a while.

### 18.3. Near-Expiry Yet Very Hot Keys

~~~text
key A: 3-second TTL, 100 GET/s
key B: 1-hour TTL, 1 GET/min
key C: 1-day TTL, rarely used
~~~

**volatile-ttl** may pick A first because its TTL is expiring soon; this can increase cache misses if A is costly to rebuild. **volatile-lfu** can retain A until its TTL actually expires.

### 18.4. A Job Scanning Many Keys Only Once

LRU can suffer cache pollution when a job reads huge volumes of rarely used keys, giving many "cold" keys fresh recency. LFU is often worth testing here, though separating batch workloads from interactive caches may be even better.

### 18.5. Policies Must Follow Data Loss Requirements

When Redis is strictly a rebuildable cache, eviction can be acceptable. When Redis holds business data that must not be lost, picking `allkeys-lru/lfu` merely for better throughput can violate product requirements.

## 19. Java/Spring Data Redis: Cache-Aside with TTL and Fallback

Java applications must tolerate keys disappearing at any time if Redis is configured with eviction, even while TTL remains positive.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.data.redis.core.StringRedisTemplate;

public final class UserProfileCache {
    private final StringRedisTemplate redis;

    public UserProfileCache(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public String getOrLoad(
            String userId,
            Supplier<String> databaseLookup) {

        if (userId == null
                || !userId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid userId");
        }

        String key = "cache:user:" + userId + ":profile";
        String cached = redis.opsForValue().get(key);

        if (cached != null) {
            return cached;
        }

        String loaded = Objects.requireNonNull(
            databaseLookup.get(), "Profile does not exist"
        );

        redis.opsForValue().set(
            key, loaded, Duration.ofMinutes(10)
        );

        return loaded;
    }
}
~~~

### 19.1. This Is a Demo, Not Protected Against Cache Stampede

If 500 requests miss together when a hot key is evicted, 500 concurrent database queries can fire. Production needs request coalescing, single-flight, concurrency limits, or locking with appropriate deadlines.

### 19.2. Successful SET Does Not Guarantee the Key Stays Forever

Right after `SET`, Redis can evict the key if short on memory. The next `GET` can still miss. Never treat a cache as a source of truth if losing the key loses business data.

### 19.3. TTL Jitter to Reduce Synchronized Expiration

Setting tens of thousands of keys with the exact same 600-second TTL at once can trigger a refill spike 600 seconds later.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

long ttlSeconds =
    540 + ThreadLocalRandom.current().nextLong(121);

redis.opsForValue().set(
    key, loaded, Duration.ofSeconds(ttlSeconds)
);
~~~

This example produces a TTL between **540–660 seconds**. Use jitter only within acceptable staleness limits; never extend caching windows for sensitive authorization data arbitrarily.

## 20. Java/Lettuce: Reading Eviction Metrics for Monitoring

Java example reading `INFO memory` and `INFO stats` with Lettuce from a local Redis:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisMemoryMonitor {

    public String info(String section) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            return commands.info(section);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Call `info("memory")` and `info("stats")` to fetch data for parsing. Code is illustrative, lacking TLS/ACL config and production `RedisClient` lifecycle management.

### 20.1. Parsing INFO by Field Name

Skip comments/blank lines, split on the first colon, handle missing fields as UNKNOWN, and watch out for counter resets from Redis restarts.

### 20.2. Do Not Create a New RedisClient Per Request in Production

Reuse `RedisClient`, configure appropriate timeouts, protect credentials, and monitor connection pools. If metric collection generates heavy load, it can degrade latency itself.

## 21. Redis Cluster, Replication, and Eviction

In Redis Cluster, **each Redis process/primary has its own `maxmemory` and memory pressure**. There is no single shared Cluster-wide `maxmemory` automatically balancing RAM across shards.

~~~mermaid
flowchart TD
    K["Redis keys → hash slots"] --> P1["Primary A: separate RAM"]
    K --> P2["Primary B: separate RAM"]
    K --> P3["Primary C: separate RAM"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
~~~

### 21.1. One Shard Can Fill Up While the Cluster Still Has Spare RAM

Primary A can evict many keys while primary B still has ample RAM. Cluster-wide average memory utilization does not reflect per-shard conditions.

### 21.2. Overly Broad Hash Tags Create Hot Slots

~~~text
tenant:{bigtenant}:user:1
tenant:{bigtenant}:user:2
tenant:{bigtenant}:user:3
...
~~~

All keys land in the same slot. The primary owning that slot can heat up in RAM/CPU; adding primaries will not split that slot automatically. Pick hash tags for aggregates needing atomicity, not entire giant tenants without good reason.

### 21.3. Replicas Also Need Memory Headroom

Replicas normally receive delete/eviction effects from the primary to keep datasets aligned. In common Redis versions/configs, replicas do not run eviction independently like the primary when `replica-ignore-maxmemory` is enabled, yet can still hit real OOM if short on RAM.

Do not use `maxmemory-policy` on replicas as a substitute for capacity planning. Monitor replication buffers, AOF/RDB, and failover promotion scenarios.

### 21.4. Failover Can Alter Behavior If Configs Are Inconsistent

A replica promoted to primary will accept writes and handle eviction under its own policy. Synchronize memory, TTL, persistence, and headroom configs across roles nodes may assume.

## 22. Eviction, Replication, and AOF/RDB: How Can Data Be Lost?

Eviction is a real state mutation in Redis. When a key is evicted by the primary, replicas must reflect the deletion so datasets stay consistent via replication. Persistent state can also reflect the key's removal.

### 22.1. Eviction Does Not Merely Clear Cache in One Connection

~~~text
Primary:
  cache:profile:42 exists
  Redis exceeds maxmemory
  Policy picks cache:profile:42
  Key is evicted

Replica:
  Receives corresponding state update from primary
  Key is no longer a readable long-term copy
~~~

Therefore **reading from a replica will not recover a key already evicted by the primary**. Replicas are not pre-eviction backups.

### 22.2. AOF/RDB Do Not Restore Evicted Keys on Demand

Redis persistence exists to recover server state, not to preserve every historical version of every key. Once a key is evicted and that state mutation is persisted, restarting is not an "undo eviction" button.

To recover accidentally deleted/evicted data, use backups/snapshots with retention, an external source of truth, or an external event log per business needs.

### 22.3. Using the Same Redis for Caches and Critical Queues Is Dangerous

Suppose one instance holds:

~~~text
cache:page:*           (cache, rebuildable)
stream:orders          (un-XACKed work)
payment:dedup:*        (idempotency markers)
~~~

Under **allkeys-lru/lfu**, even critical keys are eligible for eviction. Losing Stream keys or idempotency markers can cause lost jobs or duplicate processing, as policies cannot tell business meaning apart.

**The preferred solution is separating instances/clusters or tiering data**, rather than relying on key naming conventions to stop `allkeys` policies from picking critical data.

### 22.4. volatile Policies Also Do Not Guarantee Business Retention

If an idempotency marker has a 24-hour TTL yet shares an instance running `volatile-lru` with a cache, that marker is still eviction-eligible **before 24 hours elapse**. A 24-hour TTL is a maximum limit, not a minimum retention guarantee.

If the marker must survive a full 24 hours to prevent double charges, do not put it on a cache instance with uncontrolled eviction.

## 23. Choosing Policies for Real-World Usage Models

| System | Policy to evaluate | Conditions before choosing |
| --- | --- | --- |
| Redis holds only cache, every key rebuildable | **allkeys-lru** or **allkeys-lfu** | Track hit rate, miss penalty, database load |
| Cache with stable hot set | **allkeys-lfu** | Tune decay, verify p99 and hot frequency |
| Cache with rapidly shifting access trends | **allkeys-lru** | Inspect batch scan and burst effects |
| Most cache entries have TTL and similar value | **volatile-ttl** worth testing | Understand missing candidates can OOM |
| Cache plus some non-TTL keys | **volatile-lru/lfu** worth considering | Not a substitute for isolating critical data |
| Counters/Streams/queues that must not be dropped arbitrarily | **noeviction** usually needed | Ensure capacity, persistence, failover, and write OOM handling |
| Keys accessed fairly uniformly | **allkeys-random** worth testing | Test miss cost and uniform importance |
| Session tokens with strict security needs | Choose per freshness/security contract | Do not arbitrarily evict or extend TTL |

No table yields a production answer from workload name alone. Test with real data or close simulations.

### 23.1. Three Decision Questions

1. **Can an evicted key be rebuilt?** If not, separate it from cache eviction or change the architecture.
2. **Which keys are worth keeping?** If recency matters, evaluate LRU. If long-term hotness matters, evaluate LFU. If soon-to-expire keys carry less value, test `volatile-ttl`.
3. **Where are the RAM limits?** In Cluster, measure per shard. If memory sits in non-evictable keys, volatile policies may be useless.

### 23.2. Fair Experimentation

Comparing policies requires holding constant:

- Dataset and key/value size distribution.
- Workload QPS, key popularity, and traffic bursts.
- TTL distribution and ratio of non-TTL keys.
- `maxmemory`, samples, hardware, storage, and client concurrency.
- Warm-up window before measuring.
- Cache hits/misses, evictions, CPU, RSS, database refills, and p99 latency.
- Application retry and failure handling policies.

Do not compare `allkeys-lfu` after an hour of warm-up against `allkeys-lru` after just 10 seconds and declare LFU superior.

## 24. Runbook: Redis Reporting OOM or Abnormal Eviction Growth

### Step 1 — Check Policy and Thresholds

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli INFO memory
~~~

Verify:

- Is `maxmemory` configured properly?
- How does current memory compare to the threshold?
- Is the active policy `noeviction`, `allkeys`, or `volatile`?
- Are `mem_not_counted_for_evict` and RSS creating a headroom problem?

### Step 2 — Check Whether the Candidate Set Is Sufficient

If using a volatile policy, check the proportion of keys with TTL via **INFO keyspace** and sampling. A large share of non-TTL keys can tie up most RAM and starve Redis of candidates.

Do not use **KEYS \*** to scan the entire production keyspace. To investigate, use bounded `SCAN` or appropriate telemetry while accounting for overhead.

### Step 3 — Distinguish Eviction from Expiration

~~~bash
redis-cli INFO stats
redis-cli INFO keyspace
~~~

Measure `delta(evicted_keys)`, `delta(expired_keys)`, and `delta(keyspace_hits/misses)`. If expirations spike without evictions rising, inspect TTL synchronization or overly short lifetimes.

### Step 4 — Spot Hot Keys, Large Keys, and Leaks

- Has a Hash/Sorted Set/Stream grown abnormally large?
- Did a new key namespace accidentally drop TTLs via `SET`?
- Is key count climbing faster than expected?
- Are retries creating endless keys or is a key builder buggy?
- Is one shard taking overwhelming traffic/keys from overly broad hash tags?
- Are client/replication/AOF buffers growing?

Use **MEMORY USAGE** on sampled keys rather than running blocking scans across production.

### Step 5 — Determine If Redis Is Cache or System of Record

If cache, consider raising memory, shrinking entry sizes, tuning TTLs, switching LRU/LFU, or splitting workloads. If holding non-losable data, do not "fix" OOM by hastily turning on `allkeys-lru`.

### Step 6 — Investigate the Java Side

- Are API cache misses driving up database QPS?
- Are there cache stampedes and retry storms?
- Are GET/SETs hammering a hot key?
- Is Java calling `SET` and inadvertently wiping TTLs?
- Is a client local cache missing invalidations?
- Are API p99 latency and error rates shifting alongside evictions?

### Step 7 — Make Controlled Changes

Test on staging/canary first:

- New policy or new `maxmemory`.
- Appropriate `maxmemory-samples`.
- LFU log-factor/decay backed by data.
- TTL jitter or revised cache key design.
- Add RAM/reshard/increase shard capacity.
- Isolate critical data away from the cache instance.

Prepare a rollback, monitor memory and p99, and test data rebuild capability with an empty cache.

### Step 8 — Verify Results

A change is effective only when:

- Write OOMs drop to target.
- Eviction rate stabilizes without unbounded growth.
- Cache hit rate/miss penalty and database load improve.
- RSS/container memory retains headroom.
- P99 and error rates do not regress.
- No critical keys are lost outside their intended lifecycle.
- Cluster shards exhibit no new memory hotspots.

## 25. Case Study: volatile-lru Reports OOM Despite Many Remaining Keys

Suppose a Redis instance has:

~~~text
maxmemory:                 2 GiB
Non-TTL data:              1.65 GiB
TTL cache data:            0.25 GiB
Memory/buffers/overhead:   0.10 GiB (illustrative)
Policy:                    volatile-lru
Workload:                  Continuous writes of new cache keys
~~~

**These numbers are purely illustrative**, not meant to simulate Redis's exact buffer accounting.

### 25.1. Initially

Redis can evict cache keys with TTL. Yet once few volatile keys remain, memory is still dominated by 1.65 GiB of non-TTL keys plus overhead.

### 25.2. After Candidates Run Out

A new write needing additional RAM can be rejected with OOM, even though many non-TTL keys remain. That is the intended behavior of **volatile-lru**: it cannot pick keys lacking expire metadata.

### 25.3. Three Mitigation Options with Trade-Offs

**Option A — Increase maxmemory/RAM:** useful if non-TTL data has business reasons to stay; requires adequate RAM/container headroom.

**Option B — Move caches to an `allkeys-lru/lfu` instance:** both reduces conflict between data classes and lets caches evict freely under tight RAM.

**Option C — Audit non-TTL key lifecycles:** if many keys should have had `EXPIRE` yet plain `SET` dropped TTLs, fix code/key design and clean up under control.

**Do not recklessly pick `allkeys-lru`** on the shared instance if those 1.65 GiB of non-TTL keys contain critical non-losable data.

## 26. Hands-On Lab on an Isolated Redis Instance

Use a local/staging Redis **dedicated to lab work**; do not run on production or shared Redis instances. When configuring `maxmemory`, know that data in the test instance may be evicted.

### Exercise 1 — Read Current Policy

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli INFO memory
~~~

Record RAM limit, policy, and memory metrics. Explain the difference between `used_memory` and `used_memory_rss`.

### Exercise 2 — TTL and PERSIST

~~~bash
redis-cli SET lab:eviction:ttl value EX 120
redis-cli TTL lab:eviction:ttl
redis-cli PERSIST lab:eviction:ttl
redis-cli TTL lab:eviction:ttl
~~~

Explain how the key leaves the `volatile` candidate set after `PERSIST` yet remains eligible for `allkeys`.

### Exercise 3 — SET Removing TTL

~~~bash
redis-cli SET lab:eviction:keep value EX 120
redis-cli SET lab:eviction:keep updated
redis-cli TTL lab:eviction:keep
~~~

Then:

~~~bash
redis-cli SET lab:eviction:keep value EX 120
redis-cli SET lab:eviction:keep updated KEEPTTL
redis-cli TTL lab:eviction:keep
~~~

Record the difference and relate it to cache refresh code.

### Exercise 4 — LRU and Idle Time

On a lab Redis with an LRU policy and existing keys:

~~~bash
redis-cli OBJECT IDLETIME lab:eviction:sample
redis-cli GET lab:eviction:sample
redis-cli OBJECT IDLETIME lab:eviction:sample
~~~

Observe recency changing. Explain why you cannot rely on a single `IDLETIME` reading to predict which exact key will be evicted next.

### Exercise 5 — LFU and Probability

On an **isolated** lab Redis configured with `allkeys-lfu`:

~~~bash
redis-cli OBJECT FREQ lab:eviction:sample
redis-cli GET lab:eviction:sample
redis-cli OBJECT FREQ lab:eviction:sample
~~~

Run multiple `GET`s and watch the counter change. Why do two `GET`s not necessarily raise the counter by exactly 2?

### Exercise 6 — Observing maxmemory-samples

On staging, compare benchmark outcomes under different sample settings while holding workload and RAM constant. Record cache hits, misses, evictions, CPU, and p99 latency.

Do not expect a deterministic key name to be evicted after a specific `SET`.

### Exercise 7 — Volatile Policy with No Candidates

On a lab instance with bounded `maxmemory` and a volatile policy, create many **non-TTL** keys and issue enough writes to trigger pressure. Observe OOM once no eligible TTL keys remain.

Stop once observed; do not push all the way to an OS OOM-kill.

### Exercise 8 — Comparing allkeys-lru vs. volatile-lru

Use identical datasets: one group of keys with TTL and one without TTL. Compare eviction counts across both groups under identical workloads. Explain why only `allkeys` can select non-TTL keys.

### Exercise 9 — Volatile-ttl

Create three keys with 5, 50, and 500 second TTLs on test Redis. Under pressure, observe which keys disappear first via stats/sampling. Why can you not write an assertion that the 5-second TTL key **definitely** gets evicted first every single time?

### Exercise 10 — Key Size and Memory

~~~bash
redis-cli MEMORY USAGE lab:eviction:sample
redis-cli INFO memory
~~~

Compare a small String key with a multi-element Hash/Set on a test instance. Explain why comparing value payloads alone is insufficient for calculating RAM budgets.

### Exercise 11 — Evicted vs. Expired

On test Redis, enable appropriate keyevent notifications if authorized:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Ee
redis-cli SUBSCRIBE '__keyevent@0__:evicted'
~~~

Only on a test instance. Trigger memory pressure to receive **evicted**, then let a key expire by TTL and explain why **expired** is not published to this channel. To observe expired events, also enable flag **x** and subscribe to the corresponding channel.

### Exercise 12 — Java Cache Miss and Stampede

Use `UserProfileCache` from Section 19. Simulate multiple requests reading a key that just expired or was evicted. Measure calls to `databaseLookup` and design coalescing/bounded refill to prevent concurrent reloads.

### Exercise 13 — Windowed Metrics

Sample `INFO stats` 5 minutes apart, compute hit/miss/eviction/expiration deltas. Note whether Redis restarted and plot trends to distinguish cache miss causes.

### Exercise 14 — Redis Cluster

Suppose three primaries have memory levels of 95%, 55%, and 30% respectively. Explain why Cluster averages can mislead, locate the hot shard, and re-evaluate hash tags or aggregate-based sharding.

### Exercise 15 — Production Cache Design

A Java service has 1 million cache keys, 5% super hot, 200 ms SQL miss penalty, and a 50 ms API p99 target. Draft a proposal comparing LRU, LFU, and TTL, specifying maxmemory/headroom, cache stampede defense, fallback, and how to benchmark on representative data.

## 27. Self-Assessment Questions

1. On what trigger condition does eviction differ from expiration?
2. Can a key with a 1-hour TTL be evicted shortly after creation?
3. Under `noeviction`, does Redis still automatically remove expired TTL keys?
4. Is `maxmemory` a physical RSS RAM cap on the process?
5. How do `allkeys-lru` and `volatile-lru` differ in their eligible key sets?
6. How does `allkeys-lfu` differ from `volatile-lfu`?
7. Does Redis have `allkeys-ttl`?
8. What attribute does `volatile-ttl` prioritize?
9. Must `volatile-ttl` pick the key with the lowest TTL across the entire keyspace?
10. Why can a volatile policy report OOM when non-TTL keys occupy most of RAM?
11. How does `SET KEEPTTL` affect the volatile candidate group?
12. How does `PERSIST` alter a key's eviction eligibility?
13. Is Redis LRU an exact global LRU list?
14. What does `maxmemory-samples` affect?
15. Does the LFU counter measure exact GET counts?
16. How does `lfu-log-factor` affect the frequency mechanism?
17. What is the purpose of `lfu-decay-time`?
18. Can LFU outperform LRU on a single-pass scan workload?
19. When hot keys change by the hour, how should LRU and LFU be evaluated?
20. How does `OBJECT IDLETIME` differ from `OBJECT FREQ`?
21. Why are both `IDLETIME` and `FREQ` not necessarily usable under the same policy?
22. Does `MEMORY USAGE` reflect the full cost of composite data?
23. Why does `mem_not_counted_for_evict` still impact physical RAM?
24. Why can `used_memory` drop while RSS stays flat?
25. How is cache hit ratio computed from counter deltas?
26. Why does rising `keyspace_misses` not prove an eviction policy is poor?
27. How do you distinguish `evicted_keys` and `expired_keys` on dashboards?
28. How can eviction cause a cache stampede?
29. What problem does TTL jitter solve, and when can it violate freshness contracts?
30. Is `noeviction` enough to guarantee Streams messages are never lost?
31. Once a Redis primary evicts a key, can replicas still retain that key for reading?
32. Does each Redis Cluster shard have its own memory pressure?
33. Why can a tenant-wide hash tag cause a hot shard?
34. If memory hits OOM, should you immediately switch to `allkeys-lru` on a Redis holding payment markers?
35. When choosing an eviction policy, what metrics besides hit ratio should be measured?

## 28. Summary and Operational Checklist

A Redis cache with a safe eviction policy must answer seven questions:

1. **Is this data allowed to be lost?** If not, keep it out of eviction policy candidate sets.
2. **Which keys are eligible for eviction?** `allkeys` picks broadly, `volatile` picks only keys with TTL, `noeviction` refuses automatic eviction.
3. **How is hotness measured?** LRU measures approximate recency; LFU uses estimated frequency with decay; `volatile-ttl` inspects remaining lifetime.
4. **Is there enough RAM headroom?** `maxmemory` differs from RSS, not counting replication, AOF, clients, and fork/COW.
5. **Can the application tolerate cache misses?** Java must implement fallback, bounded refill, stampede protection, and never treat cache as source of truth.
6. **What benefit is the policy delivering?** Measure hits/misses, evictions/expirations, p99 latency, and miss penalty with real data.
7. **Is the Cluster balanced?** Each node has its own pressure; hot slots do not vanish just because total Cluster RAM has headroom.

**Key takeaway:** Redis chooses keys to evict according to **maxmemory-policy** and **sampled/approximate** signals. **LRU** prioritizes less recently used keys, **LFU** prioritizes keys with lower usage frequency via counters with decay, and **volatile-ttl** prioritizes shorter-TTL keys within the eligible subset. **TTL expiration operates independently**, and keys with TTL can still be evicted early. For Redis serving Java/caches, choose policies based on rebuildability, validate with `INFO` observations and benchmarks, always reserve RAM headroom, and never let critical business data be evicted unintentionally.

Official documentation references: [Redis key eviction](https://redis.io/docs/latest/develop/reference/eviction/), [EXPIRE](https://redis.io/docs/latest/commands/expire/), [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/), and [INFO](https://redis.io/docs/latest/commands/info/).
