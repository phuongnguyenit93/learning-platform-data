# maxmemory and Memory Outside the Data Budget

## 1. Why Can Redis Still OOM with a 1 GiB maxmemory?

Redis serves caches, sessions, Strings, Hashes, Sets, Sorted Sets, Streams, and counters in RAM. An operator sets:

~~~conf
maxmemory 1gb
maxmemory-policy allkeys-lru
~~~

Yet afterward, the Redis container is still terminated by the operating system for running out of memory. This is not necessarily because Redis ignored the configuration. You must distinguish between **the threshold used to decide key eviction**, **memory allocated by Redis**, **resident memory of the process**, and **the host or container memory limit**.

Items outside key/value payloads can include metadata, client buffers, replication/AOF buffers, allocator fragmentation, copy-on-write (CoW) during BGSAVE or AOF rewrite, kernel buffers, and other applications/sidecars.

### Learning Objectives

After this lesson, you will be able to:

1. Read and explain `maxmemory`, `used_memory`, `used_memory_dataset`, `used_memory_rss`, and `mem_not_counted_for_evict`.
2. Distinguish Redis's eviction budget from the actual RAM accounted by the OS/cgroup.
3. Understand why replication, AOF, client output buffers, fork/CoW, and allocator fragmentation require separate headroom.
4. Choose an appropriate `maxmemory-policy` for caches/business data and understand the `OOM command not allowed` error.
5. Read `INFO memory`, `MEMORY STATS`, `CLIENT LIST`, and host metrics to locate the cause of memory pressure.
6. Estimate RAM for standalone, primary/replica, Redis Cluster, and container deployments.
7. Design Java Lettuce clients with bounded pipelines, TTL/value limits, and controlled retries.
8. Practice measuring memory in a lab without modifying production Redis configurations.

## 2. Two Different Limits: Eviction and OS OOM

**Question A:** Does Redis need to evict keys before allowing new operations? This is the role of `maxmemory` together with `maxmemory-policy`.

**Question B:** Can Linux OOM-kill the Redis process? This is a question of total actual RAM: RSS, memory accounted by the cgroup, CoW, page cache, kernel, and other components.

A hypothetical example:

~~~text
Configured maxmemory = 1.00 GiB
Redis is evicting keys when near the threshold.
Redis process RSS   = 1.35 GiB
Container RAM limit = 1.20 GiB

=> Container can still be OOM-killed.
~~~

These numbers are purely illustrative; do not infer from the difference between RSS and maxmemory that all of it is AOF/replication. Actual memory accounting must be analyzed.

## 3. What Does maxmemory Actually Control?

~~~conf
maxmemory 1073741824
~~~

The value above equals:

\[
1\,073\,741\,824\ \mathrm{bytes}=1\ \mathrm{GiB}.
\]

When making eviction decisions, Redis uses a memory level adjusted for excluded items. Approximate explanatory model:

\[
M_{\mathrm{eviction}}
\approx
\texttt{used_memory}
-
\texttt{mem_not_counted_for_evict}.
\]

Comparing this level against `maxmemory` helps Redis decide whether to evict keys or reject certain operations. This is **not a strict inequality bounding RSS byte-for-byte at every instant**. Operations create temporary allocations, buffer bursts, excluded items, and in-flight changes during processing.

### Do Not Equate maxmemory with "Value Size"

- Key names, object headers, hash tables, data structure encodings, and TTL metadata consume RAM.
- Redis also holds client state and many other internal structures.
- Certain replication/AOF buffers are excluded from the budget to prevent a feedback loop triggering more eviction.
- `maxmemory 0` on typical 64-bit Redis means no Redis-level eviction limit is set, **not infinite RAM**; managed environments may enforce their own policies.

## 4. INFO memory and Fields to Read

On a Redis instance with observation permissions:

~~~redis
INFO memory
~~~

| Field | Practical meaning |
|---|---|
| `used_memory` | Bytes allocated by Redis via the allocator for data and various overheads |
| `used_memory_human` | Human-readable display of used_memory |
| `used_memory_dataset` | Portion classified by Redis as dataset after subtracting internal overhead |
| `used_memory_overhead` | Portion of internal metadata/system costs according to Redis |
| `used_memory_peak` | Peak `used_memory` ever recorded |
| `used_memory_rss` | Resident memory reported by the OS for the process |
| `maxmemory` | Configured threshold for eviction |
| `maxmemory_policy` | Policy for selecting keys/rejecting operations under memory pressure |
| `mem_not_counted_for_evict` | Bytes excluded from eviction accounting |
| `mem_fragmentation_ratio` | A ratio for observing fragmentation/overhead, not a complete diagnosis |

Fields and detailed semantics may vary by Redis version, allocator, and distribution. Do not sum fields as strictly independent items because some fields are totals and others are components.

### used_memory_dataset Is Not the Wire Payload

A Hash with many small fields carries encoding overhead. `used_memory_dataset` does not equal total JSON length or `HGETALL` reply bytes, nor does it guarantee all those bytes can be reclaimed arbitrarily when constrained by TTL/eviction policies.

## 5. used_memory_rss and Why RSS Can Exceed used_memory

~~~text
used_memory     = 820 MiB
used_memory_rss = 1100 MiB
difference      = 280 MiB
~~~

The difference may relate to allocator fragmentation, allocated pages not yet returned to the OS, code/stack, or other RSS components outside the same accounting method. `used_memory` can drop after deleting keys in bulk while RSS does not drop proportionally, because the allocator reuses pages rather than freeing them immediately.

**Do not conclude a memory leak solely from RSS > used_memory.** Check absolute byte counts, trends over time, heap/allocator stats, write/delete workload, and cgroup headroom.

## 6. Diagram of RAM Consumption Layers

~~~mermaid
flowchart TB
    H["Host / container memory limit"] --> P["Redis process + runtime"]
    H --> X["Fork child/CoW, OS, page cache, sidecars"]
    P --> A["used_memory - allocator accounting"]
    P --> R["RSS overhead / fragmentation / other"]
    A --> D["Dataset keys, values, metadata"]
    A --> B["Clients, replication, AOF and internal buffers"]
    B --> N["mem_not_counted_for_evict: selected exclusions"]
~~~

Arrows indicate conceptual relationships, not exact addition. Shared/private pages may be accounted under different rules across process, cgroup, and host.

Redis eviction attempts to protect part of memory, while the operating system looks at **the total system-wide charge**. To avoid OOM, you must design space between these two layers.

## 7. mem_not_counted_for_evict: Why Is Some Memory Subtracted When Calculating Eviction?

In `INFO memory`:

~~~text
mem_not_counted_for_evict:...
~~~

Redis may exclude certain buffers related to **replication and AOF** from the comparison used to evict keys. Reason: removing keys itself generates changes that must be replicated or written to AOF. If all related buffers pushed Redis to keep evicting more keys, the system could enter a feedback loop causing memory pressure.

~~~text
Memory near threshold
   -> Evict key
   -> More change info sent to replica/AOF
   -> Related buffers may grow
   -> If all counted toward threshold, could trigger further eviction
~~~

Excluding certain items helps curb the feedback loop; **it does not make physical RAM disappear**.

### Limitations of This Field

- `mem_not_counted_for_evict` reflects real memory that still must be factored into RAM headroom.
- Do not assume every client buffer, all module memory, or all fragmentation is included here.
- Exact composition can vary by Redis version and buffer accounting method.
- When this field grows, reducing key count may not fix a root cause of slow replica/network/disk.

## 8. Sizing Formula Requires Space Outside maxmemory

A conceptual budget checklist:

\[
\begin{aligned}
M_{\mathrm{RAMLimit}}\gtrsim&
\ M_{\mathrm{maxmemory}}\\
&+M_{\mathrm{buffers\ excluded}}\\
&+M_{\mathrm{RSS\ overhead/fragmentation}}\\
&+M_{\mathrm{fork/CoW\ headroom}}\\
&+M_{\mathrm{OS/other}}+M_{\mathrm{safety}}.
\end{aligned}
\]

This is **not a formal accounting equality**, because several metrics can overlap and sit at different measurement layers. The goal is not to forget the remaining items when choosing `maxmemory`.

For example, a container with a 4 GiB RAM limit and `maxmemory` set to 3.7 GiB: nominal headroom is under 0.3 GiB, which may not survive write-heavy BGSAVE or client response bursts. A better approach is:

1. Measure `used_memory` and `mem_not_counted_for_evict` under realistic load.
2. Measure RSS/cgroup memory charge during normal operation and during BGSAVE/AOF rewrite.
3. Measure replication reconnects, slow clients, and traffic spikes.
4. Reserve headroom accounting for observed peaks plus a safety margin.
5. Re-benchmark after growing the dataset, upgrading Redis version, or changing persistence.

Do not turn a ratio like "always leave 20%" into an absolute rule: workloads with large datasets and high CoW may need larger headroom; small read-heavy caches may have a different profile.

## 9. Replication Backlog and Slow Replication Clients

The primary writes data continuously; replicas receive the replication stream. When a replica is slow or the network has issues, replication-related buffers/queues and backlog can consume RAM:

~~~text
Java writes -> Primary
                  +--> Replica A (keeping up)
                  +--> Replica B (slow)
                  +--> Replication backlog (to support PSYNC)
~~~

Redis enforces limits and policies for clients/replicas that fall behind; **there is no guarantee of retaining buffers indefinitely**.

~~~conf
repl-backlog-size 64mb
~~~

A larger backlog improves the chance of **partial synchronization** after a link drop, at a RAM cost. Redis 7+ introduced changes to how replication buffers are used/shared; avoid double-counting backlog memory into fields that already include it.

### Example Based on Replication Rate

If the stream averages 20 MiB/s, a replica disconnected for 10 seconds has a gap of roughly 200 MiB of streamed content. That **does not mean Redis necessarily holds 200 MiB in a single output buffer**; it is a rough figure for evaluating backlog, PSYNC, link bandwidth, and headroom.

## 10. AOF Buffers and Slow fsync

~~~conf
appendonly yes
appendfsync everysec
~~~

AOF logs operations to recover the dataset. Data path:

~~~text
Redis AOF buffers -> filesystem/OS page cache -> storage/fsync
~~~

If disk is slow, or fsync or rewrite is delayed, I/O and memory pressure can rise. Some AOF-related buffers lie outside eviction accounting; kernel page cache memory does not necessarily appear in Redis's `used_memory`.

### Distinguishing Risks

- `appendfsync everysec` is a durability/I/O trade-off choice, not a hard guarantee that strictly one second of buffer is ever held.
- `BGREWRITEAOF` can spawn a child process, copy-on-write, and heavy I/O.
- Rising `mem_not_counted_for_evict` does not prove it is all due to AOF; inspect replication and related memory fields.
- `INFO persistence`, fsync latency, and disk metrics help diagnose the cause.

Do not solve disk saturation with unbounded retries from Java or by merely raising `maxmemory`.

## 11. Client Output Buffers Can Also Be Large

A Java application sends a pipeline:

~~~text
1000 GETs, each key returning 64 KiB
~~~

Reply payload alone:

\[
1000\times64\ \mathrm{KiB}=62.5\ \mathrm{MiB}.
\]

If Java receives/decodes slowly, Redis may have to hold replies in client output buffers. Similarly, a producer sending faster than Redis processes can build up input/query buffers and client-side queues.

Involved components:

- Redis query/input buffers and output buffers.
- Netty/TCP send-receive buffers in the Java client.
- Futures, decoded Strings/byte[]s, and parsed JSON/DTOs in the JVM.
- Pub/Sub fan-out to many slow-reading subscribers.

**Do not assume all client buffers are excluded from eviction accounting.** Check the accounting scope and limits of your Redis version, and apply backpressure in the application.

## 12. CLIENT LIST and INFO clients Help Find Pressuring Clients

~~~redis
CLIENT LIST
INFO clients
~~~

| Common field | Diagnostic hint |
|---|---|
| `omem` | Client's output buffer memory |
| `obl` | Output buffer length as tracked by Redis |
| `oll` | Number of output buffer list entries in applicable versions |
| `qbuf` | Query/input buffer memory |
| `age` | Age of the connection |
| `idle` | Idle duration |
| `cmd` | Recent command |
| `name` | Connection name if set |

A client with abnormally growing `omem` could be a slow Pub/Sub subscriber, a GET pipeline returning large payloads, or a connection hitting network backpressure. Do not rush to conclude increasing `maxmemory` will fix it.

When capturing `CLIENT LIST` in production, restrict sharing IPs/hostnames or sensitive metadata. Some introspection commands may be restricted by ACLs/managed services.

## 13. Limiting Client Buffers and Client Memory

Redis provides resource protection mechanisms for connections:

~~~redis
CONFIG GET client-output-buffer-limit
CONFIG GET maxmemory-clients
~~~

Depending on version, `client-output-buffer-limit` allows configuring hard/soft output buffer limits per client class. When a client is too slow and exceeds the applicable threshold, Redis can **close the connection** to relieve RAM pressure.

Redis versions supporting `maxmemory-clients` also have a mechanism to control **total memory allocated to client connections**; if exceeded, Redis can perform *client eviction*, disconnecting clients according to policy. This is not cache key eviction.

| Mechanism | Affected target | Goal |
|---|---|---|
| `maxmemory` + policy | Eligible keys or rejecting RAM-increasing commands | Redis eviction budget |
| `client-output-buffer-limit` | Connections with oversized output buffers | Protecting RAM from slow readers |
| `maxmemory-clients` | Client connections | Capping client memory in supported versions |
| Cgroup/host OOM | Process/container | Protecting overall OS memory |

**Do not turn output buffer limits into your only backpressure mechanism**: mass disconnections can trigger application retries, raising load and creating unknown outcomes. Applications must bound in-flight commands and returned bytes at the source.

## 14. BGSAVE and BGREWRITEAOF Cause Copy-on-Write (CoW)

When Redis forks a child to produce an RDB snapshot or AOF rewrite, the OS can share memory pages between parent and child via CoW. The parent still accepts writes; pages it modifies while the child needs the old state may be copied, increasing physical RAM.

~~~mermaid
flowchart TD
  A["Redis parent: data in RAM"] --> F["fork child"]
  F --> B["RDB snapshot / AOF rewrite"]
  A --> W["Writes continue"]
  W --> C["Copy-on-write: private pages grow"]
  C --> M["RAM/cgroup pressure"]
  B --> D["Disk I/O"]
~~~

That is why `maxmemory` **does not directly control RAM growth caused by CoW**. A system with fairly stable `used_memory` can still hit the cgroup limit when snapshot/write load spikes.

Monitor:

~~~redis
INFO persistence
~~~

Versions may report `rdb_last_cow_size`, `aof_last_cow_size`, or `current_cow_size`. Not all fields necessarily appear in a given environment.

## 15. CoW Does Not Automatically Double the Whole Dataset on Fork

Example 5 GiB dataset:

~~~text
BGSAVE starts.
Parent is mostly read-only -> CoW can be small.
Parent updates many RAM regions -> CoW can surge sharply.
~~~

CoW depends on write rate, modified memory pages, allocator, database size, child lifetime, and OS mechanisms. Do not estimate CoW by multiplying modified key count by value length: a tiny update can still cause an entire memory page to be copied.

In a capacity test, measure **peak RAM charge during BGSAVE/BGREWRITEAOF under write-heavy load**, not just `used_memory` without a fork.

## 16. Allocator Fragmentation Makes RSS Hard to Drop Immediately

Redis typically uses a memory allocator like jemalloc, depending on build and OS. Creating/deleting many objects of varying sizes can leave memory regions not immediately returned to the OS, even though Redis can reuse them.

~~~text
Create 1 million keys of varying sizes.
Delete an interleaved subset of keys.
used_memory drops.
used_memory_rss drops little or slowly.
~~~

Check:

~~~redis
INFO memory
MEMORY STATS
~~~

Metrics may include `allocator_frag_ratio`, `allocator_rss_ratio`, `mem_fragmentation_ratio`, and `rss_overhead_ratio`.

### Do Not Read Ratios Mechanically

When a dataset is very small, a few MiB of fixed overhead can produce a high fragmentation ratio that is not a problem. Conversely, a few GiB gap between RSS and `used_memory` can be very concerning even before a generic ratio threshold triggers.

Evaluate **absolute bytes + trend + memory limit + workload**, not just a single ratio.

## 17. Active Defragmentation and MEMORY PURGE

Depending on Redis build/version and allocator, some systems support active defragmentation:

~~~redis
CONFIG GET activedefrag
MEMORY DOCTOR
~~~

With a supported allocator, `MEMORY PURGE` can ask the allocator to try to return unused memory to the OS:

~~~redis
MEMORY PURGE
~~~

However:

- There is no guarantee `MEMORY PURGE` will reduce RSS by a specific amount.
- Active defrag consumes CPU and can affect latency.
- These operations do not fix excessive CoW, growing client output buffers, stalled disk fsync, or a dataset that is genuinely too large.
- Do not enable/increase defrag settings or run memory-reclamation commands in production without understanding version, allocator, and load.

## 18. Kernel, Page Cache, and Other Processes

Beyond the Redis allocator and RSS, a server can consume RAM due to:

- Linux kernel networking buffers.
- Filesystem page cache when reading/writing AOF/RDB.
- OS/kernel overhead, cgroup bookkeeping.
- Log collectors, metrics exporters, sidecars, agents.
- Other processes on the host.

Do not blindly sum all RSS/cache fields as completely independent items: shared pages and reclaimable cache follow separate accounting rules. Yet when sizing, monitor memory pressure at **container and host levels**, not just `INFO memory`.

### Redis Eviction Does Not Replace OS OOM Protection

~~~text
Redis maxmemory/eviction
     |
     +-- client buffer limits + application backpressure
     |
     +-- headroom for fragmentation/CoW/page cache
     |
     +-- cgroup/host OOM: last-resort barrier, not primary throttling
~~~

If `maxmemory` is right up against the container RAM limit, Redis may be killed before eviction can stabilize the situation.

## 19. Redis Cluster: maxmemory Is a Per-Node Limit

With a three-primary Cluster:

~~~text
Primary A: maxmemory 2 GiB
Primary B: maxmemory 2 GiB
Primary C: maxmemory 2 GiB
~~~

This does not mean the cluster can safely store exactly 6 GiB of payload, because each node has its own data/overhead costs, primaries can have uneven key counts, hash tags cause hot slots, and each instance has an independent memory limit.

A primary exhausting its budget early while two other primaries have spare RAM will still evict **its own** keys or report OOM. Redis does not randomly move a key in a slot to another primary because A's RAM is full. To change load distribution, you must **reshard slots or change key schema** via a controlled procedure.

### Replicas Do Not Add Logical Data Capacity

Replicas hold a copy for HA, not an independent set of slots whose capacity adds to the primaries. Yet when sizing **hardware**, RAM for replicas, replication buffers, persistence, and headroom must be fully accounted for.

## 20. Replicas and maxmemory Need Separate Policy Review

In applicable Redis versions/configs:

~~~conf
replica-ignore-maxmemory yes
~~~

Replicas typically do not perform independent `maxmemory` eviction while following a primary, to avoid replica state diverging from the primary. That **does not protect** a replica from Linux OOM-kill when the dataset or full sync exceeds physical RAM.

Therefore:

- Provision replica RAM sufficient for a dataset equivalent to the primary, plus buffers, persistence, and sync.
- Monitor `INFO memory` / `INFO replication` on **each replica**.
- Avoid making replica memory limits too small merely because they do not directly receive API writes.
- Verify config behavior for your Redis version/managed service; do not assume every product enforces the same policy.

## 21. Near maxmemory, How Does Redis Handle Writes?

At a conceptual level:

~~~mermaid
flowchart TD
  A["Command that may increase memory"] --> B{"Eviction-accounted level near/above maxmemory?"}
  B -->|"No"| C["Execute normally"]
  B -->|"Yes"| D{"Does policy allow evicting eligible keys?"}
  D -->|"Yes"| E["Select and evict candidate"]
  E --> F{"Reclaimed enough per Redis handling?"}
  F -->|"Yes"| C
  F -->|"No"| G["Some writes may be rejected/OOM"]
  D -->|"No"| G
~~~

This is an educational model: Redis checks memory by timing/command type with many internal details. Not every command necessarily fails when memory is high: many reads or memory-reducing commands can still run; which commands are blocked depends on implementation/version and command flags.

### maxmemory Is Not a Per-Tenant Quota

If multiple tenants share Redis, one tenant writing heavily can cause another tenant's keys to be evicted under `allkeys-*` policies. `maxmemory` is **an instance-wide shared budget**, not an automatic protective quota per namespace.

## 22. Common maxmemory-policy Options

| Policy | Candidate key group | Approximate selection method |
|---|---|---|
| `noeviction` | Does not proactively evict to free RAM | Rejects certain operations needing additional memory |
| `allkeys-lru` | Any eligible key | Roughly prioritizes least recently used keys |
| `allkeys-lfu` | Any eligible key | Roughly prioritizes least frequently accessed keys |
| `allkeys-random` | All keys | Selects randomly |
| `volatile-lru` | Keys with TTL | Approximate LRU among keys with TTL |
| `volatile-lfu` | Keys with TTL | Approximate LFU among keys with TTL |
| `volatile-random` | Keys with TTL | Random selection among keys with TTL |
| `volatile-ttl` | Keys with TTL | Prioritizes keys with shorter remaining expiration time |

This list reflects common Redis policies; check `CONFIG GET maxmemory-policy` and docs for your version, as Redis can expand capabilities across releases.

**Eviction is not expiration.** `EXPIRE` determines when a key becomes invalid by deadline; eviction removes keys due to memory pressure even if TTL has not expired.

## 23. noeviction: Suitable When Silent Key Loss Is Unacceptable?

~~~conf
maxmemory 512mb
maxmemory-policy noeviction
~~~

When out of budget per memory accounting, Redis does not select keys to evict to make room for new writes; commands flagged as potentially needing extra memory may return an error like:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Actual error text depends on version and command.

### Advantages

- Does not silently remove still-valid keys to make RAM for other keys.
- Useful for states needing controlled write rejection rather than unexpected data loss.

### Limitations

- Does not guarantee Redis will not be OOM-killed by the OS, since RSS/CoW/buffers can still grow.
- Does not mean every command is rejected; reads and certain other operations may still run.
- Does not replace persistence, replication, or business transactions.
- When applications retry OOM errors infinitely, the system can suffer a request storm.

Good design reports the right error type and uses backpressure/circuit breakers, never treating `noeviction` as absolute insurance for critical data sources.

## 24. allkeys and volatile: Differing in Candidate Sets

~~~conf
maxmemory-policy allkeys-lru
~~~

With the `allkeys-*` group, Redis can pick from **all keys** within policy scope. If mixing rebuildable cache with business state that must not be lost, state keys are also at risk of eviction.

~~~conf
maxmemory-policy volatile-lru
~~~

With the `volatile-*` group, only keys **with a TTL** are candidates. Keys without a TTL may not be chosen by this policy, yet:

- If there are no eligible keys with TTL, Redis may fail to evict and return OOM for certain writes.
- A key with a 24-hour TTL can still be evicted **before 24 hours** under memory pressure.
- Having no TTL does not make a key durable against process/OS crashes.

### Design Trade-Off

A Redis instance mixing cache and critical state often struggles to find an eviction policy right for both. Consider separating Redis instances/clusters by data class and SLA instead of co-locating them and relying on key prefixes for "protection".

## 25. LRU and LFU in Redis Are Approximations, Not Exact Global Algorithms

Redis uses approximation/sampling mechanisms to select LRU/LFU candidates, rather than maintaining every key sorted in an exact cluster-wide list.

~~~conf
maxmemory-policy allkeys-lru
maxmemory-samples 5
~~~

Increasing `maxmemory-samples` can improve selection quality in some workloads, but also increases CPU work during eviction. Parameters and algorithms can vary by Redis version.

### LRU vs. LFU

- **LRU (Least Recently Used)** prioritizes keys accessed least recently; fits caches with temporal locality.
- **LFU (Least Frequently Used)** prioritizes keys with low access frequency via internal stats/decay; fits workloads with stable hot sets.
- **Random** has simple selection overhead but does not exploit access information.
- **volatile-ttl** focuses on remaining expiration time among keys with TTL, not business value.

LFU does not guarantee exact access counts for every key; Redis uses frequency approximations and decay to keep overhead low.

## 26. Expiration and Eviction Emit Different Events

Redis can remove a key because of:

1. **Expiration:** key passed its `EXPIRE`/`PEXPIRE`/`SET EX` deadline.
2. **Eviction:** Redis needs to free memory per `maxmemory-policy`.
3. **Application deletion:** `DEL`/`UNLINK` or another operation.

If appropriate keyspace notifications are enabled, each cause has its own event:

~~~text
expired -> Redis deleted key due to TTL
evicted -> Redis evicted key due to memory pressure
del     -> corresponding key deletion operation
~~~

A cache with a 10-minute TTL **does not promise** keys survive a full 10 minutes: under an eviction policy, a key can be evicted after just 2 seconds due to RAM pressure. Therefore, cache-aside code must always handle **cache misses**, never treating TTL as a guarantee of presence.

## 27. Eviction Creates Extra Load: Not Just Freeing RAM

When Redis selects a key to evict, it must process data removal. In workloads with persistence/replication, resulting keyspace changes can generate additional work for Redis. Redis may also emit `evicted` notifications if keyspace notifications are enabled accordingly.

Observable consequences:

- `evicted_keys` counter increases.
- Cache hit ratio drops; source database receives more cache misses.
- CPU increases due to allocation/deletion and key selection.
- Network/AOF/replication absorb additional mutations.
- If cache misses rapidly repopulate data, **cache churn** causes many keys to be added and promptly evicted again.

### The Cache Churn Loop

~~~text
Application load increases
    -> Redis nears maxmemory
    -> Hot/warm keys evicted
    -> Cache misses rise
    -> Clients query database and SET cache back
    -> Memory pressure continues
~~~

The fix is not necessarily switching `allkeys-lru` to `allkeys-lfu` right away. First measure hit rate, working set, payload size, TTL, hot keys, and total memory headroom.

## 28. MEMORY USAGE: One Key's Cost Does Not Equal Value Length

In a lab:

~~~redis
SET lab:mem:small abc
MEMORY USAGE lab:mem:small
STRLEN lab:mem:small
~~~

`STRLEN` reflects String value length in bytes; `MEMORY USAGE` estimates RAM bytes of **the key and its value/associated data structure** per Redis accounting. Results usually differ due to metadata, encoding, allocator, and object layout.

For larger structures:

~~~redis
HSET lab:mem:hash name An city Hue
MEMORY USAGE lab:mem:hash
OBJECT ENCODING lab:mem:hash
~~~

`MEMORY USAGE` has a `SAMPLES` parameter useful for nested structures:

~~~redis
MEMORY USAGE lab:mem:hash SAMPLES 0
~~~

On supported structural types, `SAMPLES 0` requests full sampling rather than a bounded sample; execution cost can be high for large keys. Do **not** run `MEMORY USAGE ... SAMPLES 0` on every online request in heavy production systems.

### Key Memory Can Change Non-Linearly

A Hash can switch internal encoding when exceeding size/field-length thresholds; a Set/Sorted Set also has varying encodings and overhead by scale. Hence do not calculate capacity by taking the exact byte size of one small sample key and multiplying endlessly.

## 29. MEMORY STATS, MEMORY DOCTOR, and Auxiliary Metrics

Besides `INFO memory`, Redis provides:

~~~redis
MEMORY STATS
MEMORY DOCTOR
~~~

`MEMORY STATS` provides finer breakdowns, which may relate to:

- Memory overhead by internal data structure.
- Client memory.
- Replication or AOF buffer memory.
- Dataset bytes, fragmentation, and allocator.
- Overhead for keyspace metadata.

`MEMORY DOCTOR` offers heuristic-based diagnostic commentary; it is **not a tool proving memory leaks or auto-fixing configuration**.

### Verifiable Reading Method

1. Record Redis version and allocator.
2. Take metric snapshots in steady state.
3. Capture again when memory grows or OOM occurs.
4. Compare changes over the same workload/time window.
5. Cross-check against RSS/cgroup, client buffers, CoW, and replication lag.

Do not sum every `MEMORY STATS` field assuming they are non-overlapping; some metrics are totals or subsets.

## 30. Example Layered RAM Budget for a Redis Instance

Suppose a Redis primary has an **8 GiB** container limit. Operations measured on a production-like workload:

| Item to budget | Hypothetical value |
|---|---:|
| Planned `maxmemory` | 5.0 GiB |
| Peak buffers outside eviction accounting | 0.5 GiB |
| RSS overhead/fragmentation over allocator | 0.7 GiB |
| Headroom for fork/CoW during BGSAVE | 1.0 GiB |
| Other container/host reserve | 0.5 GiB |
| Preliminary total budget | **7.7 GiB** |

Margin:

\[
8.0-7.7=0.3\text{ GiB}.
\]

This is a **simulated capacity exercise**, not a default configuration or measurements from a real Redis instance. Some measurements can overlap across time and accounting methods. The goal is to separate risks into **an inspectable budget** rather than setting `maxmemory 7.9gb` just because the container has 8 GiB.

### What If Workload Changes?

If write throughput triples, CoW and replication buffer peaks can change disproportionately to key count growth. If clients deploy large `GET` pipelines, output buffers can also spike suddenly. Therefore sizing must use **peaks and stress tests**, not just idle measurements.

## 31. Example: used_memory Below maxmemory Yet RSS Exceeds Limit

Suppose on an instance:

~~~text
maxmemory                 = 4,000 MiB
used_memory               = 3,600 MiB
mem_not_counted_for_evict =   300 MiB
used_memory_rss           = 4,700 MiB
container limit           = 4,500 MiB
~~~

Eviction memory per the approximate formula:

\[
3600-300=3300\text{ MiB}<4000\text{ MiB}.
\]

**Redis may not yet see a need to evict**, while RSS is already above the hypothetical container limit. Reasons may include fragmentation, other memory regions, or prior memory pressure; this example illustrates how different metrics behave.

### Investigation Path

1. Read `INFO memory` and `MEMORY STATS` to separate allocator/data/buffers.
2. Check `CLIENT LIST` to see if output buffers are growing.
3. Check `INFO persistence` for BGSAVE/AOF rewrite and CoW peaks.
4. Check `INFO replication` for replica link lag and backlog.
5. Inspect cgroup memory charge and OOM events.
6. Assess whether to lower `maxmemory`, tune buffers, optimize workload, or add RAM.

**Do not repeatedly lower `maxmemory` to force RSS down immediately**; doing so can trigger an eviction storm without resolving fragmentation or slow buffers.

## 32. Example: Exceeding maxmemory with No Keys to Evict

Suppose:

~~~conf
maxmemory 256mb
maxmemory-policy volatile-lru
~~~

The application only stores keys without TTL:

~~~redis
SET lab:mem:persistent:1 data
SET lab:mem:persistent:2 data
~~~

When memory exceeds the threshold, `volatile-lru` only considers keys **with a TTL**, so there are no valid candidates if none of the keys expire. Redis may reject write commands flagged as requiring additional RAM.

### Right Solution Depends on Business Needs

- Inherently evictable cache: add consistent TTLs or choose an `allkeys-*` policy if any key can be lost.
- Non-evictable data: separate instances, use `noeviction` with capacity/alerts, persistence/replication, and an authoritative source.
- Dataset genuinely too large: add RAM, reduce data, or fix the data model.

Do **not** put fake TTLs on data that needs durability just to give Redis eviction candidates.

## 33. Example: Redis Cluster maxmemory and Hot Slots

Suppose three primaries, 2 GiB each:

~~~text
Primary A: used_memory 1.95 GiB -> near maxmemory
Primary B: used_memory 0.60 GiB
Primary C: used_memory 0.55 GiB
~~~

If the application uses a hash tag:

~~~text
session:{all}:user1
session:{all}:user2
session:{all}:user3
~~~

then all keys sharing that tag can pile into one slot and one primary. Adding replicas does not distribute that slot's writes across other primaries.

### Way Out

- Change key naming/hashing per entity instead of a global tag if multi-key atomicity is not required.
- Reshard slots when key distribution is broad enough.
- Split oversized data, hot keys, or caches according to an appropriate application sharding model.
- Measure memory/CPU/ops **per primary**, not just Cluster totals.

An operation to "rebalance 16,384 slots evenly by count" does not guarantee balanced RAM if key sizes and hot slots are uneven.

## 34. Redis maxmemory and TTL: Each Mechanism Answers One Question

| Mechanism | Question | Guarantees key survives full TTL? |
|---|---|---|
| `EXPIRE key 600` | After what deadline does a key become invalid? | No, because it can be DEL'd/evicted earlier |
| `maxmemory` | Near the threshold, how does Redis handle memory pressure? | No |
| `maxmemory-policy allkeys-lru` | Which keys may be selected to evict? | No |
| `PERSIST key` | Removes TTL from a key | Does not protect against allkeys eviction or crashes |
| RDB/AOF | What data can Redis recover after restart? | Does not prevent runtime cache misses/eviction |
| Replication | Can replicas sync from primary? | Does not guarantee every latest write on failover |

A key with a long TTL can still be removed early if evicted by memory policy. A key without a TTL can still be removed under `allkeys-*` policies. And a non-evicted key can still be lost after a crash without proper persistence.

## 35. Choosing maxmemory-policy by Workload and SLA

### Cache-Aside Holding Only Rebuildable Data

`allkeys-lru` or `allkeys-lfu` are typically candidates to benchmark. On cache miss, the application reads the source and refills:

~~~text
GET cache:key
  -> miss
  -> read authoritative database
  -> SET cache:key EX ...
~~~

Need cache stampede protection, per-value byte limits, and hit rate measurement.

### Sessions, Rate Limiters, Idempotency Markers

These are state data despite living in Redis; early key loss can affect security, quotas, or duplicate handling. **Do not assume eviction is harmless**. Use separate Redis instances, policies, TTLs, and suitable business fallbacks.

### Queues, Streams, or State That Must Not Disappear Arbitrarily

Evicting Stream/List/Sorted Set keys under memory pressure can break queue semantics, especially when the app has no other source of truth. Consider `noeviction`, producer limits, persistence/durability, and storing critical state in an appropriately transactional system.

Do not solve everything with a single policy on a mixed Redis serving multiple workloads with different SLAs.

## 36. Observing Memory Pressure in Java Applications

A Java service can destabilize Redis by:

- Pipelining massive `GET` volumes without consuming responses promptly.
- Sending huge `SET` payloads or oversized JSON.
- Creating temporary keys without TTLs, causing unbounded dataset growth.
- Retrying `SET`/`INCR` when Redis returns OOM, creating a request storm.
- Using Pub/Sub with slow subscribers and unbounded queues.
- Opening a new Redis connection per HTTP request and never closing it.
- Running scripts that create many objects or return giant responses.

### Limit at the Source

1. Enforce key/value size quotas per schema.
2. Bound command counts, request/reply bytes, and in-flight batches.
3. Use bounded queues and backpressure.
4. Limit connections, timeouts, and retries.
5. Set intentional TTLs for caches; do not attach arbitrary TTLs to critical state.
6. Emit metrics for bytes/request, pending futures, cache hits/misses, and OOM replies.

Even a Redis provisioned with plenty of RAM can face uncontrolled pressure if the application generates data faster than it can be served.

## 37. Java Lettuce: Reading INFO memory for Analysis

Java 17+ example using Lettuce on a local lab Redis:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.Map;

public final class RedisMemoryInfoDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            Map<String, String> info = redis.info("memory")
                .lines()
                .filter(line -> line.contains(":"))
                .map(line -> line.split(":", 2))
                .collect(
                    java.util.stream.Collectors.toMap(
                        parts -> parts[0],
                        parts -> parts[1].trim(),
                        (first, second) -> first
                    )
                );

            String[] keys = {
                "maxmemory",
                "maxmemory_policy",
                "used_memory",
                "used_memory_rss",
                "used_memory_dataset",
                "mem_not_counted_for_evict"
            };

            for (String key : keys) {
                System.out.println(key + "=" +
                    info.getOrDefault(key, "not exposed"));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

This is an `INFO` text-parsing example for learning how to read metrics. In production, use a Redis exporter/telemetry library, verify versions, and avoid unnecessary text parsing on the hot path. Do not log fields with sensitive info into public logs.

### Recommended Analysis Approach

Capture three periods: **normal**, **peak traffic**, and **during BGSAVE/rewrite**. Compare `mem_not_counted_for_evict`, RSS/`used_memory`, and cgroup charge at the same timestamps. Do not rely on a single `INFO` snapshot to conclude the cause of OOM.

## 38. Java Lettuce: Cache-Aside with TTL and Size Guard

Small cache business data example:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.nio.charset.StandardCharsets;

public final class BoundedCacheWriteDemo {
    private static final int MAX_VALUE_BYTES = 16 * 1024;
    private static final int TTL_SECONDS = 300;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:cache:product:42";
            String json = "{\"name\":\"Bàn làm việc\",\"inStock\":true}";

            int bytes = json.getBytes(StandardCharsets.UTF_8).length;
            if (bytes > MAX_VALUE_BYTES) {
                throw new IllegalArgumentException("Value too large");
            }

            // Rebuildable cache only; EX controls TTL.
            String reply = redis.set(
                key, json, SetArgs.Builder.ex(TTL_SECONDS)
            );
            System.out.println(reply);

            String value = redis.get(key);
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Limitations of the Example

- Byte limits are checked at **this write layer**; ensure all writers follow the same schema.
- TTL does not prevent early eviction when `maxmemory-policy` permits it.
- A successful Redis `SET` does not automatically prove AOF fsync or replica durability.
- `SetArgs` API/syntax should be verified against your actual Lettuce version.
- Do not infinitely retry `SET` if the server returns OOM; record telemetry and fall back appropriately.
- The lab uses a small JSON String; production also needs key limits, compression/tracing, and authoritative data classification.

## 39. Java: Handling OOM Replies and Unknown Outcomes

Two cases must be distinguished:

**Redis returns an explicit OOM error:** the specific command was rejected under memory policy conditions. Java should classify the error and avoid continuous retries that add load.

**Java times out/loses connection:** the write outcome may be **unknown**. Redis may have partially or fully executed the command before the connection failed. Retrying `INCR`, `LPUSH`, `XADD *`, or non-idempotent scripts can cause duplicate side effects.

Pseudocode:

~~~text
try:
    write(requestId, payload)
catch Redis OOM response:
    record memory-pressure metric
    backpressure / reject / route fallback as business policy
catch network timeout:
    reconcile outcome by requestId
    retry only if operation is idempotent or deduplicated
~~~

This is not direct Lettuce API syntax; map it to your client's exception hierarchy. `maxmemory` is a capacity signal, **not** a substitute for idempotency and business correctness.

## 40. Measuring used_memory, RSS, and Container Memory Together

A solid benchmark has three viewpoints:

**At Redis:**

~~~redis
INFO memory
MEMORY STATS
INFO persistence
INFO replication
INFO stats
~~~

**At OS/container:** resident set size, cgroup memory usage/limit, OOM events, swap, page cache, memory pressure metrics.

**At Java:** requests/second, bytes/value, in-flight commands, pending futures, client timeouts, cache hit rate, and Redis OOM errors.

### Why Is Redis INFO Insufficient?

`INFO memory` does not replace cgroup/OS and child-process measurements; a BGSAVE can raise memory charge via CoW without showing a corresponding rise in the parent's `used_memory`.

### Why Is OS RSS Insufficient?

RSS does not say which keys take RAM or which buffers sit outside eviction. Cross-check Redis stats, object encodings, clients, and persistence state.

## 41. What Thresholds Should Alerts Target?

A useful set of metrics:

~~~text
redis_eviction_accounted_bytes ~= used_memory - mem_not_counted_for_evict
redis_maxmemory_bytes
redis_used_memory_bytes
redis_used_memory_rss_bytes
redis_mem_not_counted_for_evict_bytes
redis_allocator_fragmentation_bytes
redis_evicted_keys_total
redis_expired_keys_total
redis_rejected_write_errors_total
redis_connected_clients
redis_client_output_memory_bytes
redis_replication_backlog_bytes
redis_aof_delayed_fsync_total
redis_cow_memory_bytes
container_memory_usage_bytes
container_memory_limit_bytes
container_oom_events_total
~~~

Metric names are **suggestions**, not mandatory defaults of any Redis exporter. Set alerts on:

- Ratio of eviction-accounted memory to `maxmemory`.
- RSS/cgroup charge relative to hard limit.
- **Rate of growth** of `mem_not_counted_for_evict` and client output buffers.
- CoW peak during snapshot/rewrite.
- Rising eviction rate alongside cache misses.
- OOM errors or OOM kills.
- Replication lag/full resyncs and AOF fsync delays.

An alert based solely on `used_memory/maxmemory > 90%` can miss imminent RSS/cgroup exhaustion and also misfire when excluded memory grows.

## 42. Risk of Using Memory Percentage When maxmemory = 0

If `maxmemory=0`, computing:

~~~text
used_memory / maxmemory
~~~

makes no sense; dividing by 0 yields meaningless percentages or errors.

When Redis `maxmemory` is unset, operational thresholds must rely on **host/cgroup RAM** and real workload demands. Do not treat an unbounded-`maxmemory` Redis as safe simply because the host still happens to have a few GiB of free RAM at one point in time.

### Good Practice

Dashboards must indicate **whether a `maxmemory` limit is configured**, then choose appropriate calculations. When `maxmemory` is 0, alert on cgroup/RSS, growth forecasts, and related buffers; never display "0% Redis memory used" as if capacity were infinite.

## 43. Exercise A — Reading Memory State on Lab Redis

Run on a **test Redis**, without modifying production settings:

~~~redis
INFO memory
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

**Record:**

1. Is `maxmemory` equal to 0?
2. What is `maxmemory_policy`?
3. By how many bytes do `used_memory` and `used_memory_rss` differ?
4. Is `mem_not_counted_for_evict` reported by your Redis version?
5. Is a background save/AOF rewrite running?

**Answer:** depends on your actual lab machine. Never assign `mem_not_counted_for_evict=0` simply because the field is absent from output: verify version/metric schema. `maxmemory=0` on typical 64-bit Redis means no Redis eviction cap, yet host RAM remains finite.

## 44. Exercise B — Calculating Eviction-Accounted Memory

Assume:

~~~text
maxmemory                 = 1024 MiB
used_memory               = 1090 MiB
mem_not_counted_for_evict =  120 MiB
~~~

**Question:** approximately what is the eviction-accounted level?

\[
1090-120=970\text{ MiB}.
\]

Because `970 < 1024`, Redis may not need eviction yet under this accounting alone, even though `used_memory` exceeds `maxmemory`.

**Answer limitations:** this is an explanatory model. Do not infer RSS=1090 MiB, because `used_memory_rss` may differ. Whether Redis actually evicts at a specific moment also depends on execution details and version.

## 45. Exercise C — Calculating Container RAM Headroom

A container has a 2 GiB limit, with estimates:

~~~text
maxmemory               = 1.50 GiB
peak excluded buffers   = 0.18 GiB
allocator/RSS headroom  = 0.16 GiB
CoW headroom            = 0.25 GiB
other/safety            = 0.12 GiB
~~~

**Question:** does the preliminary total exceed 2 GiB?

\[
1.50+0.18+0.16+0.25+0.12=2.21\text{ GiB}.
\]

**Answer:** exceeds the limit by **0.21 GiB** under the assumptions. You must reduce the data budget, reduce buffer/CoW pressure, or provision more memory; do not rely on Redis evicting to solve everything outside `maxmemory`.

**Note:** measurements do not necessarily add linearly at every instant. Nevertheless, the exercise illustrates accounting for concurrent peaks and avoiding insufficient headroom.

## 46. Exercise D — volatile Policy When Keys Have No TTL

Scenario:

~~~conf
maxmemory 64mb
maxmemory-policy volatile-lru
~~~

The keyspace only has keys without TTL:

~~~redis
SET lab:mem:never:1 value
SET lab:mem:never:2 value
TTL lab:mem:never:1
~~~

**Question:** if memory pressure rises and there are no TTL keys, can `volatile-lru` evict the keys above?

**Answer:** no; keys without TTL are not in the candidate set of volatile policies. Some write commands may be rejected with OOM when enough memory cannot be reclaimed. Do not solve this by attaching fake TTLs to data that needs preservation.

If testing config changes on a real lab, check the baseline dataset and RAM before lowering `maxmemory`; do not run tests creating thousands of keys on a shared Redis instance.

## 47. Exercise E — Distinguishing TTL Expiration from Eviction

Suppose a cache key:

~~~redis
SET lab:cache:lesson:value hello EX 600
~~~

After 20 seconds, Redis runs low on RAM and the `allkeys-lru` policy decides to remove the key.

**Questions:**

1. Is the key guaranteed to survive 10 minutes?
2. Is the corresponding event `expired` or `evicted` if notifications are enabled?
3. What must a Java GET application do?

**Answer:** no; TTL is a maximum validity deadline, not a minimum retention period. Because the key was removed due to memory pressure, the event is `evicted`. A cache-aside application must handle the miss and reload from the authoritative source.

## 48. Exercise F — Why DEL of Many Keys Does Not Drop RSS Immediately

In a lab:

1. Capture `INFO memory` before adding sample data.
2. Add a set of keys prefixed with `lab:memory:temp:`.
3. Observe `used_memory` and `used_memory_rss`.
4. Delete **only the lab keys** via an explicit list/check.
5. Re-read `INFO memory`.

**Question:** if `used_memory` drops while RSS remains high, is Redis definitely leaking memory?

**Answer:** no. The allocator can retain pages for reuse, and fragmentation and OS accounting can cause RSS to drop slowly. Monitor over time, examine absolute bytes and allocator stats, and see if memory is reused by subsequent workloads.

Do **not** use `FLUSHALL` to clean up a lab on a Redis shared with others; only delete keys under the test prefix you own.

## 49. Exercise G — Identifying Rising Client Output Buffers

Scenario:

~~~text
Java sends 2000 GETs in one pipeline.
Each GET has a 64 KiB reply.
Java is busy with GC/parsing and reads slowly.
~~~

Expected reply payload:

\[
2000\times64\ \mathrm{KiB}=125\ \mathrm{MiB}.
\]

**Question:** why can Redis retain extra memory even though the key count hasn't changed?

**Answer:** response data can be held in output buffers/socket paths while the client is slow, plus buffers/futures on Java's side. Investigate `CLIENT LIST` `omem`, `INFO clients`, and client queues/in-flight requests; enforce limits on **reply bytes, count, and concurrency**, not just changing `maxmemory-policy`.

## 50. Exercise H — Slow Replica and mem_not_counted_for_evict

Hypothetical scenario:

~~~text
Primary Redis has 2 replicas.
Replica B experiences reduced bandwidth.
Write throughput spikes sharply.
mem_not_counted_for_evict increases over time.
~~~

**Questions:**

1. Can you conclude all increased bytes are caused by replica B?
2. Will lowering `maxmemory` necessarily fix the slow replica connection?
3. What should be measured?

**Answer:** you cannot conclude a single root cause from one field. Check `INFO replication`, `INFO memory`, `CLIENT LIST`, AOF/disk metrics, write throughput, and network. Lowering `maxmemory` can trigger eviction churn; the root fix may be increasing bandwidth, fixing the link/replica, throttling producers, or adjusting replication topology.

## 51. Exercise I — BGSAVE Increasing CoW

A Redis instance:

~~~text
Large dataset, write-heavy.
maxmemory = 3 GiB
container limit = 3.4 GiB
BGSAVE is triggered.
~~~

**Question:** why can using `used_memory` as the sole metric miss the danger?

**Answer:** the forked child and copy-on-write can increase physical RAM while the parent keeps writing. Measure peak memory in cgroup/host and CoW/persistence metrics, leave headroom, or adjust snapshot schedules/volume and capacity appropriately.

Do **not** run `kill -9` or induce OOM in production to prove this; the lab only needs controlled `BGSAVE` observation on a test instance.

## 52. Exercise J — Choosing an Eviction Policy for Three Data Types

| Workload | What happens when a key is evicted? |
|---|---|
| Rebuildable thumbnail image cache | Higher cache misses and source load |
| Duplicate-payment prevention marker | Can cause duplicate transaction processing |
| Unbacked Redis Streams queue | Can lose jobs |

**Question:** should all three be placed in one `allkeys-lru` Redis instance?

**Answer:** usually inappropriate if the latter two require strong guarantees. Separate workloads by SLA/durability, design authoritative data sources, `noeviction`/capacity, and backpressure where needed. The cache policy can be `allkeys-lru` or `allkeys-lfu` after benchmarking; switching policies does not solve durable business semantics.

## 53. Exercise K — Redis Cluster Hot Primary

Suppose:

~~~text
Primary A: used_memory = 1.9 GiB, maxmemory = 2.0 GiB
Primary B: used_memory = 0.6 GiB, maxmemory = 2.0 GiB
Primary C: used_memory = 0.5 GiB, maxmemory = 2.0 GiB
~~~

**Question:** can A borrow 1.4 GiB of headroom from B/C under default `maxmemory`?

**Answer:** no. `maxmemory` is per-instance. Redis Cluster partitions slots; if there is data skew/hot tags, you must change key schemas or reallocate slots under control, rather than assuming total RAM across three nodes forms a shared pool for every key.

## 54. Exercise L — Evaluating noeviction and OOM Errors

Given policy:

~~~conf
maxmemory-policy noeviction
~~~

The application continuously adds to a Sorted Set with:

~~~redis
ZADD lab:ranking 100 user:1
ZADD lab:ranking 200 user:2
~~~

**Question:** when crossing the threshold, does Redis automatically remove a user from the Sorted Set to accept a new user?

**Answer:** not via key eviction policy, because `noeviction` does not select keys to clear. Writes requiring additional memory may return errors that the application must handle. However, this policy does not prohibit TTL expiration or explicit deletion commands; nor does it promise every Redis operation shares identical OOM behavior.

## 55. Exercise M — Measuring Memory of a Hash

In a lab Redis instance:

~~~redis
HSET lab:mem:profile:42 name An city Hue role dev
MEMORY USAGE lab:mem:profile:42
OBJECT ENCODING lab:mem:profile:42
HLEN lab:mem:profile:42
~~~

**Question:** why does RAM not equal the sum of bytes of the three String values?

**Answer:** there are also the key name, field names, metadata, encoding, allocator overhead, and how elements are stored. If the Hash is large and `MEMORY USAGE ... SAMPLES 0` is used, diagnostic cost can be higher. Do not treat one small Hash as sufficiently representative of millions of Hashes at varying sizes.

## 56. Exercise N — Choosing Alerts When maxmemory = 0

Scenario:

~~~text
maxmemory = 0
used_memory = 2 GiB
RSS = 2.5 GiB
container limit = 3 GiB
~~~

**Question:** can you report "Redis is using 0% of maxmemory budget"?

**Answer:** no; percentage relative to `maxmemory` is undefined when the denominator is 0. Monitor RSS/cgroup headroom, data growth rate, CoW, and buffers; configure appropriate limits/throttling if workload can grow further.

## 57. Exercise O — Reading Metrics Before Lowering maxmemory

The application receives an OOM event from Kubernetes, yet Redis reports:

~~~text
used_memory = 2.0 GiB
maxmemory   = 2.5 GiB
RSS         = 3.0 GiB
container memory limit = 2.8 GiB
~~~

**Task:** propose at least five checks before deciding to change config.

**Suggested answers:**

1. Did the cgroup OOM event actually belong to Redis or a sidecar?
2. What do `mem_not_counted_for_evict` and `MEMORY STATS` show?
3. Are BGSAVE/BGREWRITEAOF and CoW peaks occurring?
4. Are client output buffers, Pub/Sub fan-out, or pending pipelines growing?
5. Are replication lag, backlog, AOF fsync, and disk health abnormal?
6. When did allocator fragmentation/RSS overhead start rising?
7. Were there recent changes to Redis build/OS/kernel or traffic/key schema?

**Do not** treat `used_memory < maxmemory` as proof there is no memory pressure; those are two different limit layers.

## 58. Runbook: Redis Memory Pressure or OOM

**Step 1 – Classify the incident.** Is Redis returning OOM command errors, disconnecting clients, or suffering a container/process OOM-kill? These are three different mechanisms.

**Step 2 – Preserve data and evidence.** Do not run `FLUSHALL`/`CONFIG RESETSTAT` indiscriminately. Preserve logs, metrics, and persistence/replication state.

**Step 3 – Read Redis metrics.**

~~~redis
INFO memory
MEMORY STATS
INFO clients
INFO persistence
INFO replication
INFO stats
~~~

**Step 4 – Inspect at the OS level.** RSS, cgroup memory usage/limit, OOM events, kernel logs, disk/page cache, child processes, and sidecars.

**Step 5 – Find spiking drivers.** New datasets, big keys, replica reconnects, AOF rewrites, slow clients, large `GET` pipelines, or hot hash tags.

**Step 6 – Shed load safely.** Apply producer backpressure, limit request/response bytes, stop retry storms, and scale resources if needed and permitted.

**Step 7 – Tune under control.** Adjust `maxmemory`/policy, memory limits, buffers, schemas, and replication/persistence scheduling according to root cause and RPO/RTO.

**Step 8 – Verify recovery.** `used_memory`, RSS/cgroup memory charge, eviction/OOM rates, and p95/p99 latency must improve; monitor for recurrence during peak hours.

**Step 9 – Postmortem.** Record timeline, peaks, data loss/cache misses, client impact, and missing alerts to add.

### When Cleaning Big Keys

Do not run `KEYS *` or unbounded bulk deletions in production. Use safe incremental tooling (`SCAN`, sampled `MEMORY USAGE`), identify key owners, and choose `UNLINK`/TTL or migration as appropriate. For keys with business meaning, every cleanup action must have owner approval.

## 59. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "`maxmemory = 1 GiB` means Redis RSS ≤ 1 GiB." | `maxmemory` is not an RSS/OS/cgroup limit. |
| "`used_memory` is only the sum of value bytes." | Includes metadata, structures, and various allocator overheads. |
| "`used_memory_dataset` is bytes returned via GET." | It is Redis's dataset statistic, distinct from wire payload. |
| "`mem_not_counted_for_evict` is free RAM." | Still consumes physical RAM; only excluded from eviction comparison. |
| "All client buffers are subtracted from maxmemory." | Accounting scope varies by buffer type/version. |
| "If Redis is evicting keys, the container cannot OOM-kill." | CoW, fragmentation, buffers, and OS memory can exceed limits. |
| "Once `DEL` succeeds, RSS drops immediately." | The allocator may retain pages for reuse. |
| "High fragmentation ratio definitely means a memory leak." | Must evaluate absolute bytes, baseline data, and trends. |
| "BGSAVE immediately doubles the whole dataset." | CoW depends on writes and modified memory pages. |
| "BGSAVE needs no RAM because it only writes to disk." | Fork/CoW can raise peak memory. |
| "`appendfsync everysec` prevents memory from growing." | AOF/fsync incurs buffer costs and disk delays. |
| "Replicas receive no API writes so they don't need much RAM." | They replicate the dataset and still incur sync/persistence overhead. |
| "Three primaries of 2 GiB each automatically share a 6 GiB pool." | `maxmemory` applies per instance, without auto-balancing data skew. |
| "`volatile-lru` can evict all keys." | Considers only keys with TTL. |
| "`allkeys-lru` guarantees the least used key is evicted accurately." | Redis LRU uses approximation/sampling. |
| "LFU counts every key access exactly." | LFU relies on statistical/frequency approximations and internal decay. |
| "`noeviction` guarantees data is never lost." | Redis can still crash, exhaust OS RAM, expire TTLs, or lose persistence. |
| "A 10-minute TTL guarantees the key lasts at least 10 minutes." | Eviction or DEL can remove it before the deadline. |
| "`evicted` and `expired` are the same event." | One is from memory pressure, the other from TTL. |
| "One policy fits every key in Redis." | Caches, rate limiters, sessions, and queues have different SLAs. |
| "Client output buffers only cost Java RAM." | Redis can also buffer replies for slow clients. |
| "Increasing `maxmemory` fixes every OOM." | Can worsen RSS/cgroup if buffers/fragmentation aren't addressed. |
| "`maxmemory-clients` equals key eviction." | It is a memory mechanism for client connections. |
| "`MEMORY PURGE` guarantees freeing all excess RSS." | No guarantee of reducing RSS by a fixed amount. |
| "`maxmemory=0` means Redis consumes 0% RAM." | No Redis eviction cap, yet host RAM remains finite. |

## 60. Deployment and Headroom Control Checklist

- [ ] Determined whether this Redis is a rebuildable cache or holds non-losable state?
- [ ] Selected `noeviction`, `allkeys-*`, or `volatile-*` matching the data?
- [ ] Understood `maxmemory` is not an RSS cap?
- [ ] Measured `used_memory`, `used_memory_rss`, and `mem_not_counted_for_evict`?
- [ ] Inspected `MEMORY STATS` for the actual Redis version/allocator?
- [ ] Set container/host memory limits with sufficient headroom outside `maxmemory`?
- [ ] Measured CoW peaks during BGSAVE/BGREWRITEAOF under write-heavy load?
- [ ] Monitored AOF fsync delays and replication backlog/lag?
- [ ] Checked `CLIENT LIST omem`, client count, and slow Pub/Sub subscribers?
- [ ] Considered `client-output-buffer-limit` and `maxmemory-clients` where supported?
- [ ] Limited value bytes, request/reply bytes, in-flight pipelines, and Java queues?
- [ ] Prevented retry storms after OOM errors or unknown-outcome timeouts?
- [ ] Defined sensible TTLs and cache miss handling?
- [ ] Understood `volatile-*` does not evict keys lacking TTL?
- [ ] Recognized eviction is not expiration, persistence, or durable business state?
- [ ] Measured hit rate and `evicted_keys` to detect cache churn?
- [ ] Used controlled `MEMORY USAGE`/`SCAN`, never scanning arbitrary keys in production?
- [ ] Distinguished RSS fragmentation from dataset growth?
- [ ] If using Redis Cluster, measured `maxmemory`/`used_memory` **per primary**?
- [ ] Provisioned replicas with adequate RAM, outside the same failure domain when HA is required?
- [ ] Categorized alerts for Redis OOM errors, client eviction, and cgroup OOM kills?
- [ ] Built dashboards across Redis, OS/container, and JVM?
- [ ] Stress-tested concurrent traffic, slow clients, and fork/rewrite?
- [ ] Established config change, rollback, backup, and post-change verification procedures?
- [ ] Maintained runbooks for disk I/O, memory fragmentation, full sync, and OOM incidents?

## 61. Summary

`maxmemory` lets Redis enforce a **memory budget for key eviction or operation rejection**; it is not an absolute physical RAM fence. Fields `used_memory`, `used_memory_rss`, `used_memory_dataset`, and `mem_not_counted_for_evict` answer different questions. Certain buffers related to **replication and AOF** are excluded from eviction accounting to prevent an eviction loop that adds further memory pressure, yet they still consume real RAM.

Even when Redis enforces the right `maxmemory-policy`, the process/container can still face pressure from **client output buffers, fragmentation, RDB/AOF fork/copy-on-write, OS page cache, and other components**. Redis Cluster also enforces `maxmemory` **per node**; one primary can hit its threshold while other primaries remain free.

To operate sustainably, **choose policies per data SLA, measure actual headroom under peak workloads, bound bytes/in-flight work in Java clients, monitor both Redis and cgroup/RSS, and verify CoW during persistence/rewrites**. For caches, eviction produces misses that the application must handle. For non-losable business state, do not rely solely on `noeviction` or TTL—require durability, replication, backups, and an authoritative data source as needed.

## References

- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) — maxmemory configuration, eviction policies, and memory excluded from thresholds.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — memory, clients, persistence, replication, and stats sections.
- [Redis — MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/) — detailed memory breakdown.
- [Redis — MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/) — key memory estimation, SAMPLES option.
- [Redis — MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/) — heuristic-based diagnostic aid.
- [Redis — CLIENT LIST](https://redis.io/docs/latest/commands/client-list/) — client state and output buffers.
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, fork, and copy-on-write.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — backlog and resynchronization.
- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — slot allocation, primary/replica, and multi-node management.
