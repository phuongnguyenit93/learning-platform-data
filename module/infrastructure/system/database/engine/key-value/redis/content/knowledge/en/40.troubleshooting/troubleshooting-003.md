# OOM, No Eligible Keys for Eviction, and Adding RAM

Redis can reject a write command for exceeding `maxmemory` even while the server is still running and answering read commands. It can also be terminated by the operating system or container runtime for exceeding actual memory limits. Both incidents are called OOM, yet they have different causes, symptoms, and recovery steps.

A common scenario is choosing an eviction policy that applies only to keys with TTLs, while most of the data has no TTL. Redis hits its limit yet lacks enough eligible data to evict. Adding RAM may be necessary, but it only helps when limits are set properly, headroom is reserved for overhead, and data growth rate is addressed.

This lesson uses Redis 7.2 as the baseline for concepts and policy names. When diagnosing a specific system, inspect the version, node role, persistence configuration, replication, and actual resource limits.

## 1. Distinguish Redis OOM from OS OOM

| Symptom | Common signs | What to check |
|---|---|---|
| Redis rejects per maxmemory | OOM error reply, some other commands still run | Maxmemory, eviction policy, keys eligible for eviction |
| Redis killed by OS/container | Process vanishes, clients lose connection, platform records OOM kill | RSS, memory limit, host/container pressure, and memory spikes |
| Allocation or fork failure | Allocation error logs, persistence errors, or inability to spawn background process | Available memory, system configuration, and load at that time |

An error reply may look like:

```text
OOM command not allowed when used memory > 'maxmemory'.
```

It does not by itself prove the host is out of RAM. This can be Redis proactively rejecting the operation according to its configured limit.

Conversely, when the kernel terminates Redis, the application usually sees socket errors or timeouts instead of receiving a clean OOM error reply. An exit code like 137 is a signal to investigate, not sole proof of OOM; cross-check container status, memory events, and kernel/platform logs.

Do not increase command timeouts to fix a command explicitly rejected by Redis due to memory. Longer timeouts do not create more evictable keys or add RAM.

## 2. Maxmemory Is Not a Hard Process RSS Cap

`maxmemory` is the limit Redis uses for memory management decisions and eviction according to the server's mechanism. It does not mean the process RSS will always remain strictly below that exact number.

Components to distinguish:

| Concept | Meaning |
|---|---|
| `used_memory` | Memory Redis reports as allocated according to its own tracking |
| `used_memory_rss` | Resident memory observed by the operating system for the process |
| Dataset and overhead | Data bytes plus management structures, not just payloads |
| Buffers | Client, replication, AOF, and related structures |
| Fragmentation/allocator | Difference between used bytes and pages retained by the allocator |
| Copy-on-write | Additional memory when background processes run and pages are modified |

Certain memory areas such as buffers related to replication/AOF receive special treatment when Redis evaluates eviction. `mem_not_counted_for_evict` helps observe the portion excluded from that calculation, preventing an eviction loop from generating even more replication data.

Therefore, do not look solely at `used_memory / maxmemory` and conclude the container definitely has enough capacity. RSS, background processes, and all memory accounted toward container limits all matter.

If `maxmemory` is 0 under the server's unlimited setting, that does not make physical memory infinite. Redis remains subject to host limits, cgroups, and actual allocation capacity.

## 3. Collect a Scoped Diagnostic Snapshot

An initial set of observation commands:

```redis
INFO memory
INFO stats
INFO errorstats
INFO keyspace
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Commands require appropriate permissions. On managed services, some configuration details may need to be viewed through the management plane rather than granting extra administrative permissions to the application.

Notable metrics:

- `used_memory`, `used_memory_rss`, `used_memory_peak`.
- `used_memory_dataset` and `used_memory_overhead` when provided.
- `maxmemory` and the active policy.
- `mem_not_counted_for_evict` and allocator details.
- `mem_fragmentation_ratio`, while also checking absolute byte difference.
- Key count and count of keys with TTL per database.
- Growth rate of `evicted_keys`, `expired_keys`, and OOM errors.
- Relevant client buffer, replication, persistence, and lazy-free metrics.

Many counters are cumulative since server startup. Compute deltas over a time window instead of seeing one large number and concluding the issue is surging right now.

Also record the primary/replica role and specific node. Free memory on another node does not automatically relieve a node hitting its limit.

## 4. Which Policy Is Allowed to Evict Which Keys?

| Policy group | Key set considered | Main consequence |
|---|---|---|
| `noeviction` | Does not proactively evict keys to make room under this policy | Commands requiring more memory may be rejected |
| `allkeys-lru`, `allkeys-lfu`, `allkeys-random` | Keys in the dataset per the policy | Keys without TTL can also be evicted |
| `volatile-lru`, `volatile-lfu`, `volatile-random` | Only keys with an appropriate expiration | Without enough TTL keys, sufficient space may not be freed |
| `volatile-ttl` | Keys with expiration, prioritizing shorter remaining time per policy mechanism | Having a TTL does not guarantee protection until expiration |

LRU/LFU in Redis use approximated selection mechanisms, not a promise to always pick the exact least-used key in strict total order.

TTL governs when a key is no longer valid by expiration. Eviction is Redis removing keys early to free memory per policy. A cache entry with a one-hour TTL can still be evicted before one hour if it belongs to the evictable set.

The unit of eviction is a key. If a very large Hash or Sorted Set has a TTL and gets chosen, that entire structure can disappear. Eviction does not merely drop one field or member that the application wanted to spare.

## 5. How Does "No Eligible Keys for Eviction" Happen?

Suppose:

```text
maxmemory = chosen limit
policy = volatile-lru
most data = keys without TTL
a small cache = keys with TTL
```

When memory is full, Redis can only consider the TTL key set per policy. Non-TTL keys, even if large or rarely used, stay outside the candidate set.

Two situations can occur:

1. There are no eligible keys at all.
2. There are eligible keys, but the amount of memory they can free is insufficient for current pressure.

Both can lead to write commands failing with OOM. Generic error messages do not always pinpoint the candidate set; combine the policy with TTL statistics, byte distribution, and workload.

A ratio such as "90% of keys have TTL" also does not prove sufficient eviction capacity. The 10% non-TTL keys could occupy nearly all memory, while the TTL keys hold tiny values.

Do not just count keys. Understand where bytes live and which data is allowed to disappear according to business rules.

## 6. Lost TTLs Can Cause Candidate Exhaustion

An application may initially write cache entries with a TTL, yet another update path uses a write command that unintentionally alters expiration. As a result, keys accumulate without TTLs and fall out of the volatile candidate set.

Checks to run in Java:

- Do all cache creation paths set TTL per contract?
- Do update paths preserve TTL or intentionally reset it?
- Do cache managers, templates, and scripts share the same expiration rules?
- Did a migration misinterpret `PTTL = -1` or `-2`?
- Is a new data type written via a path without TTL?

Commands on an authorized key:

```redis
TYPE cache:product:815
PTTL cache:product:815
MEMORY USAGE cache:product:815 SAMPLES 5
```

`PTTL = -1` means the key has no TTL; `-2` means it did not exist at check time. Do not treat these two cases identically.

Adding TTLs in bulk to all keys just to create eviction candidates can erase critical data. Fix the offending write path and apply expirations according to each data role.

## 7. Find Where Memory Lives Without Overloading the Server Further

You can sample inside a suspect namespace using SCAN, then check TYPE, size, and MEMORY USAGE on a bounded set of keys.

```redis
SCAN 0 MATCH cache:* COUNT 100
```

COUNT is a hint for scanning, not a hard limit guaranteed to return 100 keys. MATCH does not create an index to skip non-matching data for free. Do not run multiple full parallel scans while the server is already under pressure.

`MEMORY USAGE` with sampling for nested structures is an estimate per Redis's measurement method; inspecting a huge structure completely can be expensive. Balance accuracy against diagnostic load.

When investigating large keys, distinguish:

- Many elements, each small.
- Few elements, huge payloads.
- Many small keys with high total overhead.
- A few very large keys skewing shard distribution.

Tools reporting high element counts do not always point to the keys consuming the most bytes. Do not decide deletions based on a "big key" table without understanding how the tool measures.

## 8. Memory Can Reside Outside Business Payloads

If dataset size does not rise proportionally with used memory or RSS, examine other components.

### 8.1. Clients and Large Responses

Slow-reading clients can accumulate output buffers. A command returning large datasets, Pub/Sub, or excessive in-flight requests also grows buffers.

Client metrics or scoped CLIENT LIST during investigation can expose fields like `qbuf`, `omem`, and connection states. On servers with many clients, output can be large and contain operational data that must be protected.

Fix read speed, batch limits, in-flight caps, and appropriate buffer policies. Raising maxmemory does not fix a consumer continuously reading slower than producers write.

### 8.2. Replication and Persistence

Slow replicas, backlogs, and AOF buffers can create pressure. RDB snapshots or AOF rewrites also incur background process costs and copy-on-write when memory pages are modified.

Fork does not necessarily copy the entire dataset immediately. Additional memory depends on modified pages, write rate, and background job duration. Therefore, measure peaks under near-real load rather than applying a fixed multiplier everywhere.

### 8.3. Fragmentation and Allocator

RSS exceeding used memory does not automatically prove a dataset leak. The allocator may hold allocated pages or not return them immediately to the OS.

High fragmentation ratios on very small datasets can also mislead. Inspect absolute bytes, trends, and allocator metrics before concluding.

Mechanisms like active defragmentation or purging depend on the allocator, configuration, and carry cost. They do not replace reducing an overly large dataset and should not be enabled as a blanket reflex for every OOM.

## 9. Why Has RSS Not Dropped Immediately After DEL?

Deleting keys reduces the logical memory Redis uses for data, yet the OS does not necessarily observe RSS dropping by the same amount right afterward.

Several reasons:

- The allocator retains pages for reuse.
- Fragmentation prevents pages from being returned yet.
- Data is being freed asynchronously.
- Client or replication buffers remain under pressure.
- Background processes and copy-on-write have not finished.

`UNLINK` detaches keys from the keyspace quickly and frees the data portion in the background via lazy free. That avoids some latency spikes when deleting large structures, but it is not a promise that all bytes return immediately.

`DEL` on a large structure can keep the server busy during freeing. Choose an appropriate cleanup method and rate alongside clear key ownership.

Do not use slowly dropping RSS as a reason to keep deleting critical data. Observe used memory, lazy-free work, and actual container pressure.

## 10. Choose Mitigations by Data Type

| Data type | Mitigation direction to consider |
|---|---|
| Cache with source of truth | TTL, suitable eviction, payload reduction, and cache stampede protection |
| Session | Business lifetime, acceptable scope of session loss |
| Lock or idempotency marker | Do not let eviction break safety assumptions unless designed for it |
| Streams and incomplete jobs | Retention, backlog, consumers, and replay source |
| Primary data without backup copy | Capacity, durability, and write limits; do not delete like cache |

Switching from volatile to allkeys may help Redis find more candidates, yet it can also wipe locks, deduplication markers, Streams, or business data. Do not apply it merely because writes need OOM to stop.

If sharing a Redis instance for cache and data with stricter obligations, one instance-wide policy may fail to satisfy both. Separating instances or storage models can give each group suitable capacity and policy.

A TTL on a Stream deletes the entire key and associated state upon expiration. It does not replace entry-level retention designed around recovery needs.

## 11. Immediate Actions When Writes Are Being Rejected

A sequence can be:

1. Determine whether this is Redis OOM or an OS-killed process.
2. Record policy, limits, and major memory consumers.
3. Curb unnecessary growth: oversized batches, bulk commands, hot retries, or over-capacity producers.
4. Clean up only data within authorized, recoverable scope.
5. If real capacity and an appropriate decision exist, adjust limits/capacity via managed configuration.
6. Monitor write errors, memory, and fallback source load after intervention.

With `noeviction`, write rejection may be the intended behavior to avoid dropping critical data. The application must preserve write intent or return errors per contract rather than treating all cache/data writes as succeeded.

Do not retry the same OOM command continuously without the ability to free space. It only increases network load, logs, and client queues. Backoff, total time caps, and intake throttling belong in the application tier.

## 12. Impact on Java Applications

An OOM reply must be distinguished from an uncertain-outcome timeout. Still, with pipelines, transactions, or scripts, examine individual commands and prior effects; do not infer the entire workflow made no changes just because an OOM error occurred.

Common pitfalls:

- Cache put fails, yet code still records metrics as if cache was refreshed.
- Database commits, cache update fails, and caller retries duplicate business actions.
- Fallback dumps all requests onto the database, causing cascading overload.
- Future or retry queues grow inside the JVM as Redis rejects writes.
- Producers drop events because they lack an outbox or durable retry source.

For optional caches, a policy may ignore cache write errors and return the source result alongside metrics and load caps. For job data or critical state, preserve recovery responsibility; do not apply the same "ignore cache errors" policy to all Redis operations.

JVM memory and Redis memory are separate scopes. If both count toward a single platform limit, both must fit within the budget; increasing application heap can leave less room for the rest.

## 13. Adding RAM and Raising Maxmemory Are Two Different Changes

| Change | What it does | What it does not do automatically |
|---|---|---|
| Increase platform RAM/limit | Increases usable capacity per environment | Does not automatically change configured maxmemory |
| Increase maxmemory | Lets Redis use more up to policy limits | Does not create physical memory |
| Change eviction policy | Changes candidate set and eviction selection | Does not reduce load or guarantee all data is safe |
| Add replica | Adds copy and read/failover capacity per design | Does not shard the primary's dataset |
| Add shard | Can distribute dataset if keys/slots are rebalanced | Does not automatically fix hot keys or tags co-locating all data |

A machine given more RAM while Redis keeps its old maxmemory may continue returning the same OOM error per policy. Conversely, raising maxmemory close to the container limit can turn the incident from a controlled error reply into an OOM-killed process.

In container environments, resource requests influence scheduling while memory limits enforce another boundary. Understand the real platform mechanics instead of changing one manifest field and assuming capacity is guaranteed.

Runtime changes must also be reflected in persistent configuration or desired state of the management system. Changing a temporary value only for a restart to restore old config will cause the incident to recur.

## 14. Calculate Headroom Using Observed Peaks

An estimation framework:

```text
required limit
    >= peak RSS under normal workload
       + increase during fork/copy-on-write or burst load
       + other memory accounted in the same scope
       + chosen reserve
```

Do not double-count a buffer already included in measured RSS. Know which measurements are current, which are projected increases, and what scope the limit covers.

Illustrative example:

```text
container limit: 8 GiB
maxmemory: 6 GiB
RSS under normal load: 6.7 GiB
observed increase during rewrite and heavy writes: 1.5 GiB
```

Just RSS plus the increase already exceeds 8 GiB, before any reserve for other scenarios. Maxmemory being two GiB below the limit does not automatically prove sufficient safety.

There is no single maxmemory/RAM ratio valid for every Redis deployment. Payloads, allocators, write rates, client buffers, replication, and persistence all alter headroom needs.

When scaling capacity, re-measure both primary and replica. Replicas have maxmemory behavior per role/config plus sync demands; do not copy one number everywhere and ignore actual usage.

## 15. One Full Cluster Node Is Not Cluster-Wide RAM Exhaustion

One primary may fill up while other nodes still have plenty of space. Causes may include:

- Slots distributed unevenly by bytes.
- A few very large keys residing on the same node.
- Hash tags co-locating large volumes of data into one slot.
- One partition or tenant growing faster than the rest.
- Uneven workload and buffers across nodes.

`maxmemory` applies per node, not as a shared RAM pool where shards borrow free space from one another. Adding nodes without moving data or changing tagging models may not relieve pressure on the full node.

Resharding or migration also requires headroom and adds load. Prepare target capacity, throttle rates, and monitor during transfer instead of waiting until a node is near OOM before moving a massive dataset.

## 16. Diagnosing When Redis Was OOM-Killed

If the process was lost, gather platform evidence:

- Container termination reason or kernel/cgroup events.
- Memory usage and limit near termination time.
- RSS, buffers, persistence jobs, and write rate before the incident.
- Other processes sharing the same budget.
- Concurrent rollouts, resyncs, rewrites, or bulk loads.

A restarted process returning to low memory usage does not prove the cause is gone. Reloaded datasets, backlogs, and write patterns can drive it back to the same peak.

Recovery must also examine persistence and replication. If Redis holds cache, reloading can trigger a cache stampede. If it holds job data, reconcile replay sources and already-processed results. An OOM kill is not just a RAM-tuning problem; it is a data recovery and application-load event.

## 17. Post-Intervention Verification

Do not test just a single successful SET. Monitor across a window wide enough to encompass relevant fluctuations:

| Criterion | Evidence |
|---|---|
| Writes recover | OOM rate drops across the window, not masked by fallback |
| Enough eligible candidates | Policy and TTL/bytes align with design |
| Memory stabilizes | Used memory, RSS, and growth rate stay within budget |
| Persistence/replication healthy | No new spikes or failures when background jobs run |
| Data remains accurate | No critical keys lost from policy change or cleanup |
| Downstream withstands load | Cache misses and database load stay within capacity |
| Configuration persisted | Restarts/rollouts do not revert to prior faulty limits |

In a dedicated test environment, you can reproduce small maxmemory with a volatile policy and non-TTL data to verify the application handles OOM properly. Loaders must bound bytes, operations, and deadlines; do not run an infinite write loop on shared environments.

Another test can verify all cache write paths set proper TTLs, or test pressure when AOF rewrite runs alongside write load. These serve as evidence for specific causes, far more useful than raising RAM once and waiting to see if the incident returns.

## 18. Short Decision Workflow

When encountering OOM:

1. Determine whether the error comes from maxmemory or physical memory limits.
2. Inspect role, node, policy, and growing memory segments.
3. If using a volatile policy, verify reclaimable bytes and missing TTL paths.
4. If the dataset exceeds capacity, pick appropriate retention, payload, isolation, or capacity changes.
5. If RSS/buffers/fork are the issue, address the exact peak driver and maintain headroom.
6. If raising RAM or maxmemory, update all necessary limits in managed configuration.
7. Verify commands, data, fallback source load, and operational cycles after the change.

Good OOM resolution starts by identifying which memory is filling up and which data is eligible for eviction. Once policy, TTL, RSS, and headroom are clear, adding RAM becomes an evidence-backed capacity decision rather than a temporary disguise for growth rates or flawed data models.