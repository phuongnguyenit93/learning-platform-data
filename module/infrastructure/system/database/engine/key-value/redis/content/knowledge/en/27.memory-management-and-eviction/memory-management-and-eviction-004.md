# noeviction, allkeys, and volatile Policies in Redis Memory Management

Redis stores most of its actively used dataset in **RAM**. Therefore, when data, metadata, and runtime components grow near the memory limit, the system must decide: **keep all keys and reject operations requiring additional memory**, or **proactively remove certain keys** to make room for new data? Redis provides **eviction policies** to answer this question.

The three most important mental groups are:

- **`noeviction`:** does not automatically evict keys to free space under `maxmemory`; when out of memory, certain write operations may return OOM errors.
- **`allkeys-*`:** allows selecting **any key** as an eviction candidate, regardless of whether the key has a TTL expiration.
- **`volatile-*`:** only allows selecting **keys with expiration/TTL set** as eviction candidates; keys without TTL do not belong to this policy's candidate set.

After choosing the **candidate scope**, Redis must also choose the **algorithm**: LRU, LFU, random, or prioritizing the nearest TTL. Choosing the wrong policy can cause cache misses to spike suddenly, critical data to be lost, or Java applications to hit waves of `OOM command not allowed when used memory > 'maxmemory'` errors even though Redis still holds many keys.

This lesson belongs to the **Memory Management and Eviction** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Its content connects Redis Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, replication/Cluster, Java clients, and performance diagnostics. Config examples that alter memory settings are strictly for an **isolated Redis lab**, not for direct application to production.

**Learning objectives:**

1. Explain how `maxmemory`, dataset memory, RSS, and actual container/host RAM limits differ.
2. Name and compare all **8 eviction policies**: `noeviction`, the three `allkeys-*` policies, and the four `volatile-*` policies.
3. Understand that Redis's LRU/LFU are **approximate algorithms**, random is random selection, and `volatile-ttl` prioritizes keys expiring sooner within the candidate set.
4. Distinguish natural **expiration** when TTL is reached from **eviction** due to memory pressure.
5. Predict OOM errors when `noeviction` is used or `volatile-*` has no eligible keys to evict.
6. Choose policies for pure cache, cache mixed with critical data, sessions, locks, and Streams; do not rely on a single slogan.
7. Read `INFO memory`, `INFO stats`, and `MEMORY USAGE`; measure cache effectiveness and write Java code that handles out-of-memory conditions safely.

## 1. What Components Does Redis Use Memory For?

Redis is often described as an in-memory database, yet **the memory Redis consumes is not just String/Hash payloads**. A Redis process needs RAM for:

1. Data and key/value storage structures, object headers, TTL metadata, and index structures.
2. Memory for command execution, Lua/Functions, or intermediate structures.
3. Client input/output buffers, Pub/Sub connections, and pending replies.
4. Replication backlog/buffers and data waiting to sync to replicas.
5. Memory managed by the allocator, fragmentation, and internal caches.
6. Copy-on-write pages when forking to create RDB snapshots or AOF rewrites.
7. Modules, indexes, and auxiliary structures of the Redis distribution in use.

```mermaid
flowchart TD
    RAM["RAM/cgroup/host memory"] --> PROC["Redis process"]
    PROC --> DS["Dataset: keys, values, TTL"]
    PROC --> BUF["Client + replication buffers"]
    PROC --> AL["Allocator fragmentation/overhead"]
    PROC --> BG["Fork copy-on-write during persistence"]
    PROC --> EXT["Other modules/indexes if present"]
    DS --> E["Eviction policy adjusts part of dataset"]
    BUF -.-> N["Not all bytes are counted like keys for eviction"]
```

**Consequence:** setting `maxmemory 2gb` **does not mean** the Redis process will never use more than 2 GB RSS or be killed by the OOM killer. Headroom must be reserved for buffers, fragmentation, OS, and persistence workloads.

### 1.1. A 1 KB Payload Does Not Mean the Key Occupies Exactly 1 KB

```redis
SET cache:product:42 "hello"
```

Redis also must store the key name, metadata, hash table structures, and allocator overhead. With millions of tiny keys, **per-key overhead** can account for a significant share of RAM.

Measure actual memory:

```bash
redis-cli MEMORY USAGE cache:product:42
```

The result is an estimate of the memory Redis uses for the key under current conditions, **not the serialized JSON size** and not an exact byte-for-byte measurement of total RSS increase.

## 2. What Is maxmemory?

`maxmemory` is the **memory accounting** threshold configuration that lets Redis decide when it must perform eviction or reject certain commands that consume additional memory.

Example:

```conf
maxmemory 512mb
maxmemory-policy allkeys-lru
```

Without an appropriate finite `maxmemory` limit, Redis can continue growing dataset RAM until hitting the host, container, or OS limit. `maxmemory 0` on typical 64-bit Redis systems indicates **no Redis-level limit is set via this parameter**; it does not mean the machine has infinite RAM.

### 2.1. maxmemory Is Not a Hard RSS Boundary

Concepts to distinguish:

| Concept | What question does it answer? | What should not be inferred |
| --- | --- | --- |
| `maxmemory` | What threshold is Redis configured with to govern dataset/eviction? | The whole process can never exceed the threshold |
| `used_memory` | How much allocator-granted memory is Redis accounting for? | Equals exact OS RSS |
| `used_memory_rss` | How much RSS does the OS report the Redis process holds? | All RSS consists of evictable keys |
| `used_memory_dataset` | How much is used for the dataset per Redis stats? | Equals total payload bytes |
| `mem_not_counted_for_evict` | Internal memory not directly participating in eviction comparisons per Redis reporting | All of it can be ignored during capacity planning |
| Cgroup/container memory limit | RSS/memory limit enforced by the runtime environment | Redis will proactively handle every limit breach |

Exact values and presence of each field depend on the Redis version, allocator, and distribution.

### 2.2. Why Is Headroom Still Needed?

**Hypothetical** example: a container has a 1 GiB memory limit. If `maxmemory 1024mb` is set, RDB creation or large reply bursts can push RSS past the container limit even while eviction is active.

A sensible capacity plan must measure real workload, estimate overhead, replication, and persistence, and set `maxmemory` **lower than the total memory limit** with an appropriate safety margin. No single fixed headroom percentage fits every system.

## 3. Two Easily Confused Mechanisms: Expiration and Eviction

**Expiration** is when Redis considers a key expired according to its configured lifetime (TTL). **Eviction** is when Redis actively removes a key to reduce memory usage as required by the `maxmemory` policy.

```text
SET session:42 data EX 60
                 |
                 +--> TTL expires -> expiration
                 |
                 +--> maxmemory pressure + policy selects key -> eviction
```

A key with a 60-second TTL **can be evicted at second 5** if the policy allows it and memory pressure occurs. TTL is **a configured maximum lifetime limit**, not a guarantee that the data will always survive for 60 seconds.

Conversely, a key without a TTL can still be evicted when Redis uses an `allkeys-*` policy.

### 3.1. Reading TTL Correctly

```bash
redis-cli SET lab:mem:004:temp value EX 120
redis-cli TTL lab:mem:004:temp
redis-cli TTL lab:mem:004:missing
redis-cli PTTL lab:mem:004:temp
```

`TTL` typically returns:

- A non-negative number of seconds: remaining time, with unit rounding.
- `-1`: the key exists but **has no expiration**.
- `-2`: the key **does not exist**.

`PTTL` provides remaining time in milliseconds. **Do not treat `TTL=-2` as proof a key was evicted**: the key may never have been created, may have been `DEL`'d, or may have expired naturally.

### 3.2. Comparison Table

| Criterion | Expiration | Eviction |
| --- | --- | --- |
| Trigger | Key deadline has arrived | Memory pressure and policy |
| Requires `maxmemory`? | No | Typically tied to this threshold |
| Can delete keys without TTL? | No, barring other operations | **Yes** with `allkeys-*` |
| Unexpired TTL key still lost? | Not via expiration | **Possibly** via eviction |
| Counter to monitor | `expired_keys` | `evicted_keys` |
| Product meaning | End of time-based lifecycle | Loss of cache/dataset entries due to memory pressure |

## 4. Complete Overview of the Eight maxmemory-policy Options

Redis supports the following common policies:

| Policy | Candidate key set | Selection method | When not enough keys can be evicted |
| --- | --- | --- | --- |
| `noeviction` | **Selects no keys** for eviction | Rejects some writes when above threshold | May return OOM |
| `allkeys-lru` | All keys | Approximate Least Recently Used | May OOM if insufficient memory is freed |
| `allkeys-lfu` | All keys | Approximate Least Frequently Used | May OOM if insufficient memory is freed |
| `allkeys-random` | All keys | Random selection | May OOM if insufficient memory is freed |
| `volatile-lru` | Only keys **with TTL** | Approximate LRU | May OOM if short on eligible keys |
| `volatile-lfu` | Only keys **with TTL** | Approximate LFU | May OOM if short on eligible keys |
| `volatile-random` | Only keys **with TTL** | Random selection | May OOM if short on eligible keys |
| `volatile-ttl` | Only keys **with TTL** | Prioritizes keys with shorter remaining TTL among examined candidates | May OOM if short on eligible keys |

**There are 8 policies**, not 9: Redis has no standard policy named `allkeys-ttl`.

### 4.1. Two Questions for Quick Classification

1. **Is Redis allowed to delete keys without TTL?**
   - `allkeys-*`: yes.
   - `volatile-*`: no, only keys with expiration are eligible.
   - `noeviction`: selects no keys for eviction.
2. **Within the evictable set, which selection algorithm is used?**
   - `lru`: least recently accessed.
   - `lfu`: low estimated access frequency.
   - `random`: random.
   - `ttl`: shorter remaining lifetime, **available only with volatile-ttl**.

```mermaid
flowchart TD
    M["Memory pressure exceeds eviction threshold"] --> P{"maxmemory-policy"}
    P -->|"noeviction"| E["No victim chosen; writes needing memory may OOM"]
    P -->|"allkeys-*"| A["Candidates: all keys"]
    P -->|"volatile-*"| V["Candidates: keys with expiration"]
    A --> SEL["Select via LRU/LFU/random"]
    V --> Q{"Any eligible keys?"}
    Q -->|"Yes"| VS["Select via LRU/LFU/random/TTL"]
    Q -->|"No"| O["May return OOM"]
    SEL --> DEL["Evict eligible key"]
    VS --> DEL
    DEL --> RET["Attempt to satisfy memory need; more eviction may be needed"]
```

## 5. noeviction: Prioritizing Key Retention, Accepting Write Errors

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

When `maxmemory` is exceeded per Redis's accounting, `noeviction` **does not automatically choose keys to delete to make space**. Commands needing extra memory that Redis flags with OOM risk may be rejected, such as:

```text
OOM command not allowed when used memory > 'maxmemory'.
```

### 5.1. noeviction Does Not Mean All Commands Are Blocked

During memory pressure:

- `GET` on an existing key can usually still execute.
- `DEL` on a key can free memory.
- `EXPIRE` or natural expiration can still remove keys over time.
- Some mutating operations that do not increase memory can continue processing, depending on the Redis command and actual state.
- Write commands that may require additional memory can receive OOM.

Do not write tests assuming **every** write command fails immediately once `used_memory > maxmemory`. Memory-checking logic, command type, and actual overhead all matter.

### 5.2. When Should It Be Used?

`noeviction` is generally more appropriate than `allkeys-*` when Redis holds **state that cannot be arbitrarily lost**, such as business counters, coordination keys, or data that must not be dropped by Redis just because RAM is tight.

However, it **does not turn Redis into a strictly durable database**: crashes, persistence corruption, replication lag, or `DEL` calls can still lose data. And the system must plan for handling **write errors** alongside capacity alerting.

### 5.3. What Should an Application Do When Hitting OOM?

1. Record the **Redis command error** accurately, distinct from a network timeout.
2. Do not infinitely retry the same command when nothing has changed about memory.
3. Reduce/pause unnecessary data creation, inspect memory/traffic.
4. For critical data, report the write failure clearly or apply a fail-closed policy.
5. Consider adding RAM/scaling/reducing the dataset or redesigning TTLs after verification.

**Do not** switch a production policy to `allkeys-lru` to "fix OOM" when the dataset holds critical state that must not be deleted.

## 6. allkeys: Every Key Can Be a Victim

The `allkeys-*` group fits best when Redis serves as a **cache rebuildable** from another database/API/source of truth.

Example:

```redis
SET cache:product:42 "v1"
SET cache:product:43 "v1" EX 600
```

With `allkeys-lru`, `allkeys-lfu`, or `allkeys-random`, **both keys can be evicted**. The first key without a TTL **is not protected**.

### 6.1. allkeys-lru

```conf
maxmemory-policy allkeys-lru
```

Idea: keys **accessed less recently** are more likely to be picked than keys read recently. Fits workloads with **temporal locality**: users frequently repeat queries for an active group of products or sessions.

Redis uses **sampling/metadata-based approximate LRU**, rather than maintaining an exact textbook LRU list over all keys. Therefore, a recently accessed key can still be evicted under sampling conditions and shifting load.

### 6.2. allkeys-lfu

```conf
maxmemory-policy allkeys-lfu
```

Idea: keys with **low estimated access frequency** are more likely to be evicted than frequently used keys.

Fits workloads with a **stable hot set**, such as frequently accessed configs, catalogs, or product directories. Redis's LFU is also **approximate**, using an encoded counter with decay rather than counting every exact GET from day one.

### 6.3. allkeys-random

```conf
maxmemory-policy allkeys-random
```

Redis picks victims roughly at random across the entire keyset. It does not try to protect keys with high hit rates. This policy can fit nearly uniform key accesses or serve as a benchmark baseline, though for workloads with clear hot keys, LRU/LFU is usually worth evaluating.

### 6.4. "allkeys" Does Not Mean Eviction Always Succeeds

If only a few keys remain while a command tries to create a massive object, or if memory is dominated by buffers/overhead that eviction cannot sufficiently shrink, Redis **can still fail or return an OOM error**. Never treat `allkeys` as an absolute guarantee that every write will succeed.

## 7. volatile: Only Keys with TTL Are in the Candidate Set

The `volatile-*` group evicts **keys that have an expiration set**. The word "volatile" here **does not** refer to a volatile String type, un-fsynced data, or a separate Redis data type.

Example:

```redis
SET orders:processed:count 9421
SET cache:search:popular "..." EX 120
SET cache:product:42 "..." EX 600
```

If the policy is `volatile-lru`, the two `cache:*` keys with TTLs can be evicted under memory pressure; `orders:processed:count` **without a TTL** is outside the eviction candidate group.

**The actual condition is expiration metadata**, not a key name starting with `cache:`. A `cache:*` key without a TTL will **not be selected** by `volatile-*`; conversely, an `orders:*` key that happens to have a TTL **can be selected**.

### 7.1. volatile-lru

```conf
maxmemory-policy volatile-lru
```

Among keys with a TTL, Redis prioritizes relatively **least recently accessed** keys via approximate LRU.

### 7.2. volatile-lfu

```conf
maxmemory-policy volatile-lfu
```

Among keys with a TTL, Redis prioritizes keys with **low estimated usage frequency**. A non-TTL key with a very low hit rate still stays outside the candidate set.

### 7.3. volatile-random

```conf
maxmemory-policy volatile-random
```

Selects randomly among keys with expiration; ignores key popularity via LRU/LFU.

### 7.4. volatile-ttl

```conf
maxmemory-policy volatile-ttl
```

Prioritizes keys with **shorter remaining time until expiration** among keys with a TTL. Redis uses its own candidate selection mechanism and does not promise to always pick **the key with the globally smallest PTTL across the database** on every eviction.

**Key point:** `volatile-ttl` is not simply proactive expiration. A key with 30 seconds left on its TTL can be evicted immediately under memory pressure, even before its deadline arrives.

## 8. The Big Trap of volatile-*: Running Out of TTL Keys

Suppose Redis holds:

```text
permanent:inventory = 100 MB, no TTL
permanent:ranking   = 300 MB, no TTL
cache:temp           =  20 MB, TTL 600 seconds
maxmemory            = 350 MB
policy               = volatile-lru
```

When memory pressure occurs, Redis can evict `cache:temp` to free roughly 20 MB. Yet if **non-TTL keys already occupy more than the allowed limit**, then even after all TTL keys are deleted, Redis has no remaining candidates to free enough memory. Then a command needing new memory **can receive an OOM error**.

```mermaid
flowchart TD
    A["Memory pressure"] --> B{"volatile-* policy"}
    B --> C{"Any key with expiration?"}
    C -->|"Yes"| D["Pick victim via LRU/LFU/random/TTL"]
    D --> E["Evict then check if still short on memory?"]
    E -->|"Yes"| C
    E -->|"No"| F["Continue command per Redis semantics"]
    C -->|"No"| G["No candidates left; writes may OOM"]
```

**Therefore, `volatile-*` does not guarantee all important keys will write successfully.** It trades away write acceptance under tight RAM in exchange for protecting non-TTL keys from **maxmemory eviction**.

### 8.1. volatile Is Not a Free Solution for Mixed Data

Choose `volatile` when:

1. Keys that can be lost early **all have TTLs set** properly.
2. Non-TTL keys genuinely need protection from eviction.
3. There is a size cap and capacity plan for the non-TTL portion.
4. The application is prepared for OOM when no eligible keys remain.

If a team forgets to set TTLs on a fraction of cache keys, those keys become **ineligible for eviction** under `volatile` policies and can occupy memory long-term.

## 9. Lifetime and Policy Example: Same Keys, Two Conditions

Create the keys:

```redis
SET lab:mem:004:a valueA
SET lab:mem:004:b valueB EX 600
SET lab:mem:004:c valueC EX 60
```

| Policy | Key a (no TTL) | Key b (TTL 600) | Key c (TTL 60) |
| --- | --- | --- | --- |
| `noeviction` | Not evicted | Not evicted | Not evicted, yet can still **expire** |
| `allkeys-lru` | Candidate | Candidate | Candidate |
| `allkeys-lfu` | Candidate | Candidate | Candidate |
| `allkeys-random` | Candidate | Candidate | Candidate |
| `volatile-lru` | Not a candidate | Candidate | Candidate |
| `volatile-lfu` | Not a candidate | Candidate | Candidate |
| `volatile-random` | Not a candidate | Candidate | Candidate |
| `volatile-ttl` | Not a candidate | Candidate | Usually prioritized if examined in the same sample |

**This is a table of eligible candidates**, not a prediction of which key **will definitely be deleted first**. Outcomes depend on key size, usage state, TTL timing, key count, and sampling.

### 9.1. What Happens If the TTL Is Removed?

```redis
PERSIST lab:mem:004:b
TTL lab:mem:004:b
```

If `PERSIST` succeeds, key b no longer has an expiration. Under `volatile-*`, b **is no longer an eviction candidate**. Under `allkeys-*`, b remains a candidate.

### 9.2. TTL Added Later

```redis
EXPIRE lab:mem:004:a 300
```

Once expiration is successfully set, key a becomes **eligible** for `volatile-*`. No other "created as cache" metadata protects this key.

## 10. LRU: Recently Used Does Not Mean Living Forever

**Least Recently Used** is the idea that recently accessed data generally has a higher probability of being accessed again. Redis does not need to maintain an exact LRU linked list containing every key. It uses metadata and **sampling** to approximate LRU behavior while saving RAM/CPU.

```text
Key A: not accessed for a long time
Key B: just GET
Key C: just GET
maxmemory pressure

Ideal LRU: picks A
Redis approximation: usually prefers A, but with no absolute guarantee
```

### 10.1. Which Workloads Suit LRU?

- A set of products or news pages heavily read over a recent window.
- Search-session query caches where demand shifts quickly.
- Active objects accessed continuously while older objects are rarely read.

LRU can suffer from **single-pass scans across many keys**: objects read just once are still marked "recent", potentially pushing genuinely useful objects out of the cache.

### 10.2. maxmemory-samples

```bash
redis-cli CONFIG GET maxmemory-samples
```

`maxmemory-samples` adjusts how many samples Redis inspects when choosing a victim in sampling-based policies. Higher sample counts usually bring selection closer to the theoretical algorithm, at the cost of higher CPU/latency. This parameter must be **benchmarked** against your workload; there is no universal optimal number.

### 10.3. OBJECT IDLETIME

Under an applicable LRU configuration, `OBJECT IDLETIME key` can help inspect metadata on how long a key has gone unaccessed. Not every policy/mode keeps similar metadata; when using LFU, Redis may not support `OBJECT IDLETIME` in the same way.

```bash
redis-cli OBJECT IDLETIME cache:product:42
```

Do not treat it as an exact access-history profiler or run it on every production key every second.

## 11. LFU: Access Frequency with Decay

**Least Frequently Used** prioritizes keeping keys used frequently over time. Redis implements an **approximate access counter** and a mechanism to reduce the weight of older accesses (**decay**).

```text
Key A: 10,000 evenly spaced accesses
Key B: 1 access
Key C: very hot a month ago, rarely used recently

LFU uses decay to prevent C from staying protected forever solely due to old history
```

### 11.1. Two Related Configurations

```text
lfu-log-factor
lfu-decay-time
```

- `lfu-log-factor` affects how fast the frequency counter increments probabilistically.
- `lfu-decay-time` adjusts how quickly frequency metadata decays over time, in Redis-defined units/values.

Read configuration:

```bash
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
```

Do not blindly change both parameters just because cache hits dipped for an afternoon. You must know the **access frequency distribution**, seasonal traffic shifts, and how LFU metadata updates on your Redis version.

### 11.2. OBJECT FREQ

```bash
redis-cli OBJECT FREQ cache:product:42
```

In LFU mode, this command can display the **encoded/estimated frequency counter**. This is **not the exact GET request count** since the key was created. When the policy does not use LFU, the command may not return a result with that meaning.

### 11.3. When Is LFU Worth Trying Over LRU?

LFU is often worth benchmarking if:

- There is a very hot key set whose popularity is relatively stable.
- The workload has scans reading many new keys once.
- Frequently accessed keys need to survive even brief lulls in requests.

However, a rapidly shifting hot set can let LRU react faster. Decide using measured **hit ratio, latency, evictions, and recomputation cost**, not a slogan that "LFU is smarter than LRU".

## 12. volatile-ttl: Near Expiration Does Not Mean Low Value

The `volatile-ttl` policy prioritizes keys with shorter remaining TTL in the eligible set, on the intuition that a key about to expire would disappear soon anyway.

```text
A: TTL 5 seconds
B: TTL 500 seconds
C: no TTL

volatile-ttl:
  A/B are candidates
  C is not a candidate
  A is usually prioritized among examined candidates
```

However, TTL **does not reflect business value**:

- A session about to expire may still be mid-checkout.
- A cache entry near expiration may be very expensive to recompute.
- A key with a long TTL may never be read again.

Thus `volatile-ttl` fits better when **remaining lifetime** genuinely correlates with reuse likelihood, rather than being a good default choice.

### 12.1. Do Not Assume Redis Always Picks the Smallest TTL Across the Whole Keyspace

Redis uses performance-oriented structures and candidate selection, not a full sort of every key by `PTTL` on every eviction. Results across lab runs can vary.

## 13. Which Policy Should Be Chosen by Workload Type?

| Workload | Policy to consider | Why | Warning |
| --- | --- | --- | --- |
| Pure cache, every key rebuildable | `allkeys-lru` or `allkeys-lfu` | Lets the entire cache compete for memory | Any key can be lost, even without TTL |
| Cache with stable hot set | `allkeys-lfu` | Better at retaining frequently accessed keys | Decay tuning and pattern shifts |
| Cache where recency matters most | `allkeys-lru` | Responds to recency | Scan pollution |
| Relatively uniform key workload | `allkeys-random` (needs benchmark) | Simple, minimal need to distinguish heat | May unexpectedly evict hot keys |
| Redis holding critical non-TTL data + TTL cache | `volatile-lru` or `volatile-lfu` | Protects non-TTL keys from maxmemory eviction | Can OOM if TTL keys run out |
| TTL cache mainly indicating remaining usefulness | `volatile-ttl` | Pushes near-expiry keys out first | TTL may not match usage frequency |
| State systems where keys must not be auto-deleted | `noeviction` | Does not auto-evict keys | Must handle write OOM/capacity |
| Redis Streams holding events awaiting processing | Typically `noeviction`/separate instance | Do not want Redis auto-deleting the Stream key | Retention `XTRIM` and separate durable source |
| Rate limits/sessions/auth/locks | Depends on safety contract, usually **avoid arbitrary eviction** | Key loss can alter auth/business decisions | TTL does not replace correctness |

**No single policy is best for every system.** Sometimes the right choice is **splitting into two Redis deployments**: one using `allkeys-lfu` for cache, and one using `noeviction` for tightly controlled state.

## 14. Why Shouldn't Caches and Must-Keep Data Share the Same Instance?

Consider a system having:

```text
cache:product:*       rebuildable
inventory:sku:*       critical inventory state
orders:events         Redis Stream holding events for consumers
session:auth:*        sessions affecting access permissions
```

If `allkeys-lru` is set, **any key** can be deleted under memory pressure, including inventory, Stream keys, or sessions. This is very dangerous if the application was not designed for those keys to vanish.

If `volatile-lru` is set and a TTL is forgotten on cache entries, non-TTL caches can consume RAM until new writes fail.

If `noeviction` is set, caches are not reclaimed automatically, causing critical business writes to fail when RAM fills up.

### 14.1. Separating by Workload and Risk

```mermaid
flowchart LR
    APP["Java services"] --> C["Redis cache pool"]
    APP --> S["Redis state pool"]
    C --> CP["maxmemory + allkeys-lfu/lru"]
    S --> SP["capacity plan + noeviction"]
    C --> DB["DB/API as source of truth to rebuild"]
    S --> TR["Transactional/backup/reconciliation source"]
```

This is a design pattern, not a claim that every app needs two clusters. Separating workloads provides:

- Dedicated eviction policies.
- Distinct SLOs/RTOs with less blast radius.
- Independent RAM limits, monitoring, and ACLs.
- Ability to scale hot caches without risking state.

### 14.2. Redis DB Number Is Not a Way to Isolate maxmemory-policy

On standalone Redis, `SELECT 0` and `SELECT 1` are logical databases inside **the same process**. They **do not have separate per-DB `maxmemory-policy` settings**. In Redis Cluster, typically only database `0` is supported.

Do not "protect" state by putting it in DB1 and cache in DB0 with `allkeys-lru`: the eviction policy operates at the Redis instance scope.

## 15. noeviction and OOM Are Not the Same as Eviction Data Loss

On a Redis primary with `noeviction`, when writes return OOM:

```text
SET critical:counter 1  -> may OOM if extra memory is needed
GET critical:counter    -> can read previous value
DEL old:unused:key      -> can free memory
```

Crucially, the application **must not report success** when a write command was rejected by Redis.

### 15.1. Per-Command Errors in a Pipeline

```text
Pipeline:
  SET cache:k1 ...       -> success
  SET critical:k2 ...    -> OOM error
  GET cache:k1           -> success
```

A pipeline is not a transaction, so OOM on one command does not automatically roll back earlier commands. If the client disconnects mid-batch, unacknowledged writes have an **UNKNOWN** status, unlike an explicit Redis OOM error.

### 15.2. Errors Inside MULTI/EXEC and Lua

Do not assume Redis transactions/Lua automatically roll back all writes on out-of-memory. Redis does not provide SQL-style rollbacks for runtime errors inside transactions or scripts. You may need:

- Precondition checks before updating.
- Short scripts with bounded inputs.
- Idempotency and reconciliation mechanisms.
- A transactional source of truth for operations requiring strong guarantees.

**Eviction can create side effects on other keys** beyond the key currently being written. Do not assume a transaction writing one key affects only that key in a memory-pressured environment.

## 16. Redis Streams, Consumer Groups, and Evictions

Redis Streams can act as an event log/queue with entry IDs, consumer groups, and pending/ACK state. If an entire Stream key is evicted by `allkeys-*`:

- Entries in that Stream can disappear from the Redis dataset.
- Consumer group metadata attached to the key can also be lost.
- Workers cannot use `XREADGROUP` to replay entries deleted from the source.
- Producers/consumers may observe the key or group no longer existing as expected.

In workloads needing events preserved until processed, **do not rely on eviction policy for retention**.

Instead, design intentional retention:

```redis
XADD jobs:events MAXLEN ~ 100000 * type CREATED id 42
```

`MAXLEN ~` bounds approximate length to manage Stream size. However, **trimming can still delete entries a slow consumer has not processed yet**. Align retention, PEL, backlog, offline duration, and replay needs; if zero event loss is required, consider a durable broker/transactional outbox.

### 16.1. TTL on a Stream Makes It Eligible Under volatile-*

If you call:

```redis
EXPIRE jobs:events 3600
```

the Stream becomes a candidate for `volatile-*`. Redis can evict **the entire Stream key** before its TTL expires if RAM pressure arises. Do not attach a TTL to a critical Stream just for "auto-cleanup" without weighing the consequences.

## 17. Sessions, Rate Limits, Locks, and Correctness Under Eviction

A key is not always just a cache value; losing a key can alter **business decisions**.

| Usage pattern | When a key is unexpectedly evicted | What to consider |
| --- | --- | --- |
| Login session | User gets logged out early, or fallback logic misfires | Session constraints/fail-safe behavior |
| Rate-limit counter | Counter resets early, potentially bypassing quota | Do not rely on easily evicted keys for security limits |
| Idempotency marker | Old retries may re-execute | Sufficient marker retention, durable source |
| Lock key | Lock vanishes early, two workers may run concurrently | Need fencing/idempotency; never treat Redis locks as absolute |
| Inventory counter | Available count lost | Primary transactional source; avoid arbitrary `allkeys` |
| Config cache | Can be re-read from source | Generally suitable for cache eviction |

A valid TTL **does not** make a lock/idempotency marker safe for Redis to evict before TTL expiry. If correctness algorithms rely on a key surviving long enough, policy choice must reflect that constraint.

### 17.1. Fail-Open vs. Fail-Closed

For product caches, a Redis error can fall back to DB reads. For API-protecting rate limits or authorization, reading from the source or temporarily denying may be safer than **permitting unrestricted access**.

Fail-open/fail-closed policies must be decided by security contracts and product experience, not an arbitrary `catch (Exception) { return true; }` block.

## 18. Observing Memory Status with INFO memory

On an authorized Redis instance:

```bash
redis-cli INFO memory
```

Commonly useful fields:

| Field | How to interpret |
| --- | --- |
| `used_memory` | Memory accounted by the Redis allocator |
| `used_memory_human` | Human-readable formatted version |
| `used_memory_rss` | OS-reported RSS |
| `used_memory_peak` | Observed peak memory accounting |
| `used_memory_dataset` | Estimated dataset portion |
| `maxmemory` | Configured memory threshold |
| `maxmemory_policy` | Active policy |
| `mem_not_counted_for_evict` | Memory portion excluded directly from eviction decisions per stats |
| `allocator_frag_ratio` | Indicator of allocator fragmentation state |

**Do not look solely at `used_memory_human` and conclude things are safe.** A service can have dataset headroom while RSS or cgroup memory is near its limit due to buffers, fork, and fragmentation.

### 18.1. Reading Effective Configuration

```bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET maxmemory-samples
redis-cli CONFIG GET lfu-log-factor
redis-cli CONFIG GET lfu-decay-time
```

These commands can be restricted by ACLs/managed Redis. If you get `NOPERM`, use metrics from authorized monitoring tools/providers rather than escalating privileges.

### 18.2. MEMORY STATS and MEMORY USAGE

```bash
redis-cli MEMORY STATS
redis-cli MEMORY USAGE cache:product:42
```

`MEMORY STATS` provides additional version-dependent memory stats. `MEMORY USAGE` is a single-key diagnostic tool that can cost CPU on large objects; do not loop `MEMORY USAGE` across millions of production keys without bounds.

## 19. INFO stats: Distinguishing evicted_keys and expired_keys

```bash
redis-cli INFO stats
```

Read at minimum:

- `evicted_keys`: keys reclaimed by Redis due to memory eviction.
- `expired_keys`: keys removed due to expiration.
- `keyspace_hits` and `keyspace_misses`: key lookup hits/misses at Redis stats level.
- Request/error/rejected connection fields if supported by your version.

### 19.1. Hit Ratio and Interpretation Limits

A reference metric:

\[
\text{Redis keyspace hit ratio} =
\frac{\text{keyspace\_hits}}
{\text{keyspace\_hits}+\text{keyspace\_misses}}
\]

Computing over **deltas within an observation window** is generally more useful than reading cumulative counters since Redis startup. However, this **does not** automatically equate to business cache hit ratio:

- One request can issue multiple Redis commands.
- Some misses are normal, such as `SET NX` or idempotency checks.
- Client-side L1 caches can serve hits before reaching Redis.
- Redis keyspace stats are server-level metrics, not per-API cache outcomes.

### 19.2. Two Very Different Symptom Profiles

```text
allkeys-lru:
  evicted_keys rises sharply
  keyspace_misses rises
  Backend DB QPS rises

noeviction / volatile out of TTL keys:
  evicted_keys low or flat
  OOM errors rise
  writes fail
```

Do not alert only on high `evicted_keys`. With `noeviction`, an eviction counter of 0 **can accompany an OOM outage**.

## 20. Keyspace Notifications: Seeing Eviction, Without Replay

If monitoring key eviction events is required, Redis can emit **keyspace notifications** when configured.

In an **isolated lab** Redis:

```bash
redis-cli CONFIG SET notify-keyspace-events Ee
```

The `E` flag enables keyevent notifications, and `e` relates to evicted events. On a separate subscriber connection:

```bash
redis-cli SUBSCRIBE '__keyevent@0__:evicted'
```

When Redis evicts a key in DB0, an online subscriber can receive the key name. These notifications use the Pub/Sub mechanism:

- **Not persistent and no replay** for offline subscribers.
- Incur overhead; evaluate load and permissions before enabling.
- Not an audit log confirming which keys every consumer processed.
- In Redis Cluster, consider the corresponding node/DB0; do not assume a single subscription monitors all primaries.

If recovery history or auditing is needed, collect durable application metrics/logs rather than relying solely on notifications.

## 21. Redis Cluster and Replication: Per-Node Limits

In Redis Cluster, each primary owns specific hash slots and experiences **its own node-level** memory pressure. A Cluster with large total RAM can still suffer errors/evictions on **a single hot primary**.

```text
Primary A: many hot keys in concentrated slots -> near maxmemory
Primary B: plenty of free RAM
Primary C: plenty of free RAM
```

`allkeys-lru` will not move keys from primary A to B's RAM to dodge eviction. To change distribution, design hash tags properly and **reshard/scale** following proper procedures.

### 21.1. Eviction Affects Keys in the Slot

If a key belonging to a slot owned by primary A is evicted, that key disappears from primary A's dataset. The deletion state propagates via replication according to Redis mechanics; replicas are not a backup cache to restore keys just evicted.

Do not rely on Redis replicas as **an immutable backup of keys evicted by `allkeys-lru`**.

### 21.2. Replicas and maxmemory

Redis replicas can be configured to **not independently apply `maxmemory` eviction** like a primary while in replica mode; options such as `replica-ignore-maxmemory` must be understood per version and deployment.

The reason is to prevent replicas from independently deleting keys differently from the primary and causing dataset divergence. However, this also means **replicas can still consume substantial RAM/RSS** and must be capacity-planned and monitored independently. Never assume replicas have an absolute memory cap.

### 21.3. Failover Does Not Bring Back Evicted Data

If a cache key is evicted on the primary and the change has replicated, a promoted replica will not resurrect the key from the past. If failover causes some recent writes to go unsynchronized, datasets may differ due to replication lag; that is a separate **durability/consistency** issue, not an "eviction rollback".

### 21.4. Hash Tags and Hot Slots

If millions of cache keys share `{tenant-global}`, they concentrate into one slot/primary. Even with spare Cluster RAM, that primary endures evictions or OOM. Choose tags per reasonable aggregate and measure per-slot heat/load.

## 22. Persistence: Eviction Does Not Replace Retention or Backup

RDB and AOF exist to rebuild datasets to a saved state. If Redis evicts a key and the deletion is reflected in persistence, **you cannot expect a restart to bring that key back**.

### 22.1. Do RDB and AOF Eliminate All Key Loss Risks?

No. Persistence does not create an immutable historical copy:

- A new snapshot may omit already-evicted keys.
- AOF may record deletions or, after rewrite, represent the dataset without the key.
- Old backups may hold pre-eviction values, yet restoring the whole instance to an older point risks losing newer valid changes.

**Caches should have a rebuild path.** Business state needs appropriate backup/restore plans and an independent source of truth, rather than relying on eviction policies as durability guarantees.

### 22.2. Fork Copy-on-Write Needs Extra RAM

When Redis executes `BGSAVE` or `BGREWRITEAOF`, copy-on-write can increase RAM demand while the dataset mutates. `maxmemory` does not guarantee blocking OS page copies. If a container lacks headroom, the process can be killed by the OOM killer even though the policy is evicting keys.

Therefore monitor **`used_memory`, RSS, cgroup usage, fork/COW memory, and I/O** together.

## 23. Java/Spring Data Redis: Handling Cache Misses and OOM

Java applications typically access Redis via Lettuce, Jedis, or Spring Data Redis. For a **rebuildable** cache, code should treat cache misses as normal. Redis OOM **is not like a cache miss**: it is a Redis operational error that needs classification.

### 23.1. Example Product Cache with TTL

```java
import java.time.Duration;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> readCachedProduct(String productId) {
        String key = cacheKey(productId);
        return Optional.ofNullable(redis.opsForValue().get(key));
    }

    public boolean tryCacheProduct(String productId, String json) {
        try {
            redis.opsForValue().set(
                cacheKey(productId), json, Duration.ofMinutes(5));
            return true;
        } catch (DataAccessException ex) {
            // Cache write is an optimization: report metric/cache degraded;
            // DO NOT claim the business transaction failed just because cache write failed.
            return false;
        }
    }

    private String cacheKey(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        return "cache:product:" + id;
    }
}
```

**Limitations of the example:**

- It illustrates the case where cache is an optimization, not a source of truth. The service must load real values from DB/API on cache miss and define separate behavior when Redis reads error.
- `DataAccessException` can wrap Redis OOM, network errors, permission errors, or other issues; **do not lump them into a single cause in logs/metrics**.
- Do not log JSON payloads containing PII or exceptions containing credentials.
- Do not auto-retry infinitely when policy is `noeviction` and RAM remains full.
- A 5-minute TTL does not guarantee the key lives 5 minutes if `allkeys-*` or `volatile-*` is enabled.

### 23.2. For Critical Business Data, Do Not Swallow OOM

```java
// WRONG for critical data:
try {
    redis.opsForValue().set("inventory:sku9", "20");
} catch (DataAccessException ex) {
    // Swallow: API still returns SUCCESS even though Redis rejected the write.
}
```

If Redis serves as a critical state store, write errors must follow business policy: reject, reconcile, conditionally retry, or use a primary DB transaction. Memory errors must never be treated as cache misses to ignore.

### 23.3. Timeout Does Not Mean OOM

If Redis **returns an OOM Error Reply**, the application knows the command was rejected under command semantics. If the client **times out after sending the command**, the outcome can be **uncertain** even if Redis executed it. Classify separately:

```text
CONFIRMED_SUCCESS
CONFIRMED_OOM_ERROR
CONFIRMED_OTHER_REDIS_ERROR
UNKNOWN_NETWORK_OUTCOME
```

For `INCR`, `LPUSH`, or `XADD`, do not blindly retry on an UNKNOWN outcome; use idempotency/operation IDs.

## 24. Isolated Lab: Observing noeviction, allkeys, and volatile

The lab uses a dedicated Redis instance, **without needing to run scripts/Gradle/Python or create new project files**. Run only on an authorized machine with Docker and Redis CLI. Ports/container names are examples to avoid production confusion.

### 24.1. Start a Memory-Limited Test Redis

```bash
docker run -d --name redis-memory-lab \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --save "" \
    --appendonly no \
    --maxmemory 16mb \
    --maxmemory-policy allkeys-lru
```

The `redis:7.4` image is just an example of Redis 7.x, **not a claim of being the latest version**. The lab Redis disables RDB/AOF, so restarts can lose test data; completely unsuitable for critical production.

Verify:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 CONFIG GET maxmemory
redis-cli -p 16379 CONFIG GET maxmemory-policy
redis-cli -p 16379 INFO memory
```

### 24.2. Switch Policy in the Lab

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lru
redis-cli -p 16379 CONFIG GET maxmemory-policy
```

The `CONFIG SET` command here **is permitted only on an isolated lab Redis**. In production, changing the policy can cause **all caches or state to start getting evicted**, immediately impacting every service. Runtime changes also do not automatically persist across deployment restarts.

### 24.3. Load Many TTL Keys to Create Memory Pressure

Example using **Bash** on a lab machine (do not run inside the project):

```bash
payload=$(head -c 4096 /dev/zero | tr '\0' 'x')

for i in $(seq 1 5000); do
  redis-cli -p 16379 SET "lab:mem:004:cache:$i" "$payload" EX 600 > /dev/null
done

redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
```

Many keys of roughly 4 KB can exceed 16 MB when metadata is included, causing Redis to start evicting. **The surviving key count and victims are non-deterministic** due to approximate policies, overhead, client/Redis version, and runtime timing.

If the machine lacks Bash or `head`/`tr`, use a small Redis client app to generate payloads of equivalent size without modifying module files.

### 24.4. Comparing allkeys-lru and allkeys-lfu

In the lab, sequentially:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lru
redis-cli -p 16379 INFO stats
redis-cli -p 16379 CONFIG SET maxmemory-policy allkeys-lfu
redis-cli -p 16379 INFO stats
```

**For a meaningful comparison**, run the same read/write workload over **equivalent initial datasets**, measuring delta `evicted_keys`, keyspace hits/misses, latency, and DB fallback QPS. Simply switching policy mid-run on an already warmed dataset **is not a fair benchmark** because usage metadata/counters and cache state differ.

### 24.5. Proving volatile Only Selects Keys with TTL

On a clean or controlled-reset lab Redis, create a key without TTL:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy volatile-lru
redis-cli -p 16379 SET lab:mem:004:permanent important
redis-cli -p 16379 SET lab:mem:004:temporary temporary EX 600
redis-cli -p 16379 TTL lab:mem:004:permanent
redis-cli -p 16379 TTL lab:mem:004:temporary
```

Create memory pressure using many TTL keys as in Section 24.3. Absent other delete/expire operations, the `permanent` key **is not selected by volatile eviction**, whereas `temporary` keys with expiration are candidates.

To see the limit, you need a lab where **many non-TTL keys occupy most of `maxmemory`** and very few TTL keys exist. Once all evictable TTL keys are gone, a memory-consuming write can return OOM.

**Warning:** do not use this example to try to exhaust production Redis memory; run only in an isolated instance.

### 24.6. Observing OOM with noeviction

On an isolated test dataset, enable:

```bash
redis-cli -p 16379 CONFIG SET maxmemory-policy noeviction
redis-cli -p 16379 INFO memory
```

If already at the limit, try writing a sufficiently large key:

```bash
redis-cli -p 16379 SET lab:mem:004:new "$payload"
```

Redis can return `OOM command not allowed when used memory > 'maxmemory'`. If the dataset is not yet large enough, the command succeeds; that **is not a `noeviction` bug**. Do not drop `maxmemory` to a tiny value for testing on an instance shared with other apps.

### 24.7. Resetting Data Between Exercises

Because the lab runs with `--save ""` and `--appendonly no`, you can stop/restart the lab container to obtain a clean state **after verifying this container is an isolated test environment**:

```bash
docker restart redis-memory-lab
```

Do not infer that restarting production Redis deletes all data; here in the lab it happens because **persistence was intentionally disabled**. Never use `FLUSHALL`/`FLUSHDB` on a shared Redis to clean up.

### 24.8. Cleaning Up the Container

```bash
docker stop redis-memory-lab
docker rm redis-memory-lab
```

Only remove the container named `redis-memory-lab` that you created and verified serves no data outside lab scope.

## 25. Benchmark Design and Reading Results

A reliable benchmark should hold constant:

1. Redis version, allocator, `maxmemory` configuration, and cgroup limits.
2. Key count, value size distribution, and ratio of TTL/non-TTL keys.
3. Request distribution, e.g., uniform or Zipfian/hot set.
4. GET/SET/DEL/EXPIRE mix and reply sizes.
5. Client concurrency, network RTT, and read/write path.
6. Presence or absence of RDB/AOF background work, replication, Cluster.
7. Separate warmup period and measurement window.

### 25.1. Recording Table for Each Policy

| Metric | allkeys-lru | allkeys-lfu | volatile-lru | noeviction |
| --- | --- | --- | --- | --- |
| Memory used/RSS | Measure | Measure | Measure | Measure |
| Evicted keys/s | Measure | Measure | Measure | Expected 0 from maxmemory eviction |
| Expired keys/s | Measure | Measure | Measure | Measure |
| Redis keyspace hit ratio | Measure | Measure | Measure | Measure |
| Backend DB QPS | Measure | Measure | Measure | Measure |
| OOM errors/s | Measure | Measure | Measure | Measure |
| Request p95/p99 | Measure | Measure | Measure | Measure |
| CPU/cgroup memory | Measure | Measure | Measure | Measure |

Do not fill in hypothetical measurements and call them experimental results. With `noeviction`, throughput can look great for reads **until writes start failing**; measure error rates too.

### 25.2. Is a "High Eviction Rate" Always Bad?

Not necessarily. In a pure RAM-bounded cache, eviction is **intended behavior**. What matters is whether eviction pushes out **expensive-to-rebuild keys or hot keys** to the point that hit ratio and business latency violate SLOs.

Conversely, zero eviction on a `noeviction` instance can accompany severe OOM errors. Put metrics in context of the policy and Redis's intended role.

## 26. Runbook When Redis Memory Grows or Returns OOM

If a Java service starts encountering memory errors:

1. **Verify endpoint:** standalone Redis, primary/replica, or which Cluster shard? Could this be the wrong environment?
2. **Read policy and maxmemory:** `CONFIG GET maxmemory`, `CONFIG GET maxmemory-policy` using an authorized account.
3. **Measure real memory:** `INFO memory`, used vs. RSS, buffers, fragmentation, peak, container/host limits.
4. **Read stats:** deltas of `evicted_keys`, `expired_keys`, hits/misses, OOM command errors in logs/metrics.
5. **Assess eligible keys:** if `volatile-*`, is TTL coverage designed correctly? Are there forgotten non-TTL cache keys?
6. **Inspect workload:** very large values, rising key cardinality, pipeline output buffers, slow Pub/Sub clients, Streams/backlog, Lua, or module indexes.
7. **Check persistence:** is fork/COW raising RSS, concurrent AOF rewrite, or RDB snapshot?
8. **Evaluate data scope:** rebuildable cache or non-losable state? Do not change policy before answering.
9. **Shed load safely:** backpressure, concurrency limits, cache admission, TTLs, and agreed compaction/trimming.
10. **Capacity/architecture:** add RAM, spread hot keys, reshard, separate cache from state, or rebuild cache from source.
11. **Retest:** staging with the same traffic shape and memory cap, monitoring p95/p99, hit rate, and OOM rate.
12. **Document runbook:** root cause, start time, policy/capacity changes, and recovery path.

### 26.1. Do Not Cure OOM with FLUSHALL

`FLUSHALL` deletes all Redis data in command scope and can destroy business state. It is not the default mitigation for production OOM. Instead identify **evictable cache namespaces/keys**, TTL policies, and sources to rebuild from.

### 26.2. Do Not Raise maxmemory Equal to Host RAM

If the root cause is copy-on-write, client buffers, or fragmentation, raising `maxmemory` can push Redis closer to the cgroup/OS OOM killer. Measure and preserve headroom.

## 27. Common Misunderstandings

| Misconception | Accurate understanding |
| --- | --- |
| "`noeviction` means Redis never deletes keys." | TTL expiration, DEL, and other commands can still delete keys |
| "`noeviction` means every write always succeeds." | Some writes can be rejected with OOM |
| "`allkeys` only evicts keys with TTL." | `allkeys-*` can evict **any key** |
| "`volatile` means keys not yet fsynced." | `volatile-*` means keys **with expiration set** |
| "Keys starting with `cache:` are always eligible for volatile." | Key names do not decide; TTL is required |
| "Keys without TTL are never deleted." | `allkeys-*` can evict keys without TTL |
| "A 10-minute TTL means Redis must keep it at least 10 minutes." | Eviction can remove keys before deadline |
| "`volatile-lru` has plenty of candidates even if all keys lack TTL." | With no candidates, OOM can occur |
| "`volatile-ttl` always picks the lowest TTL key across the DB." | Selection uses sampling/practical constraints |
| "`allkeys-ttl` is Redis's default policy." | Not among the 8 standard policies |
| "Redis LRU is an exact LRU list." | Redis uses approximate LRU |
| "LFU stores exact total GET counts." | LFU uses approximate counters and decay |
| "LFU is always better than LRU." | Depends on workload distribution |
| "`maxmemory` is a hard RSS cap." | Buffers, fragmentation, and fork/COW can still push RSS higher |
| "`used_memory` and `used_memory_rss` must match." | They measure fundamentally different things |
| "`evicted_keys=0` proves there is no memory issue." | `noeviction` can produce waves of OOM errors |
| "`expired_keys` and `evicted_keys` are the same metric." | Expiration and eviction have different triggers |
| "Redis Cluster auto-moves keys from full shards to free shards." | Slots must be distributed/resharded by procedure |
| "Replicas are a backup for evicted keys." | Key deletions propagate via replication |
| "Enabling AOF prevents cache keys from being evicted." | Persistence does not disable eviction |
| "`XTRIM` fully replaces Stream processing guarantees." | Trimming can still drop unprocessed entries |
| "Cache OOM can be ignored even for inventory." | Must distinguish critical data from cache |
| "Catching every Redis exception and retrying INCR is safe." | Timeouts have UNKNOWN outcome; may double-increment |
| "Changing policy with `CONFIG SET` applies per logical DB." | Policy operates at the Redis instance scope |
| "Keyspace notifications are a durable audit log." | Pub/Sub does not replay |
| "Raising `maxmemory` right up to host RAM is always safe." | Headroom is needed for OS, buffers, and fork |

## 28. Self-Check Questions and Design Scenarios

1. What data groups does Redis hold in RAM besides String/Hash payloads?
2. How does `maxmemory` differ from RSS and container memory limit?
3. Distinguish expiration and eviction using two TTL examples.
4. Write out the full names of Redis's **8 policies**. Is there an `allkeys-ttl` policy?
5. What does `noeviction` do when memory is exceeded? Are reads/deletes necessarily blocked?
6. How do `allkeys-lru` and `volatile-lru` differ in their **candidate key sets**?
7. How does `allkeys-lfu` differ from `allkeys-lru` in its victim ranking idea?
8. Why are Redis LRU/LFU called approximate?
9. Does `allkeys-random` guarantee preserving hot keys?
10. Does `volatile-ttl` prioritize keys near expiration? Does it guarantee selecting the DB-wide minimum TTL?
11. Is a `cache:product:42` key without TTL eligible under `volatile-lfu`?
12. If `PERSIST` is called on a key with TTL, what changes under `volatile-*`?
13. Redis has 90% of RAM occupied by non-TTL keys under `volatile-random`: what happens once all TTL keys have been evicted?
14. When is `allkeys-lfu` more worth benchmarking than `allkeys-lru`?
15. How do `lfu-decay-time` and `lfu-log-factor` affect metadata?
16. How does `maxmemory-samples` relate to victim selection, and why must it be benchmarked?
17. Why does `OBJECT FREQ` not equal the exact GET count?
18. A Redis cache has high `evicted_keys`, yet p99 and DB QPS are stable: is it necessarily an incident?
19. A `noeviction` Redis has `evicted_keys=0` yet thousands of OOMs: what do you conclude?
20. Specify which fields to read from `INFO memory` and `INFO stats`.
21. Why can raising `maxmemory` right up to the Docker RAM limit cause the process to be killed by the OOM killer?
22. When Redis creates an RDB/AOF rewrite, how does copy-on-write affect headroom?
23. If a Stream key is evicted, are consumer group and pending states automatically recovered?
24. Are sessions and idempotency markers suitable as eviction-eligible keys before TTL expiration?
25. Why must inventory and auto-evicting caches not share an `allkeys-lru` instance if inventory is critical state?
26. Does placing cache in Redis DB0 and state in DB1 create separate `maxmemory-policy` behavior?
27. Describe a separation approach for a cache instance and a state instance with different SLOs.
28. In Java, why is Redis OOM different from a cache miss and from a network timeout?
29. Why can retrying `INCR` after a timeout cause duplicates even when policy is `noeviction`?
30. Redis Cluster has one primary with high RAM usage and another with spare RAM: does `allkeys-lru` automatically migrate keys?
31. How can `replica-ignore-maxmemory` affect a replica's memory behavior?
32. Why are Redis keyspace notifications not a durable audit source?
33. Design a lab proving a non-TTL key is not selected by `volatile-lru` yet can be selected by `allkeys-lru`.
34. Design a benchmark table comparing `allkeys-lru`, `allkeys-lfu`, `volatile-lfu`, and `noeviction` under the same traffic shape.
35. A team claims "raising maxmemory indefinitely will fix every OOM." List at least four risks.
36. Design a runbook when a Redis cache begins causing sudden DB fallback QPS spikes.
37. Under `volatile-ttl`, explain why an expensive-to-compute cache key can still be evicted before a less useful key.
38. For a login-protecting rate limiter, what risk occurs when counters are evicted early? Propose a safe policy/architecture.
39. Does an OOM inside a Redis transaction roll back all previously executed commands? Why is reconciliation needed?
40. Propose criteria for selecting eviction policies for a system with Redis Streams, product caches, and shopping cart state.

**Remember:** `maxmemory-policy` determines **whether** Redis selects keys to evict, **which set of keys** is eligible, and **how victims are prioritized**. `noeviction` protects keys from **maxmemory eviction** yet can cause writes to OOM; `allkeys-lru/lfu/random` allow evicting **any key**, including non-TTL keys; `volatile-lru/lfu/random/ttl` select only keys **with expiration set**, and if no candidates remain Redis can still return OOM. Redis LRU/LFU are **approximate**; TTL expiration differs from eviction and TTL does not guarantee keys live their full duration. Choose policies based on **data rebuildability and key-loss consequences**, measure `used_memory`/RSS, `evicted_keys`/`expired_keys`, hits/misses, OOM, and p95/p99. In Redis Cluster, consider memory **per primary/shard**; in Java, distinguish Redis OOM, cache misses, and timeout/UNKNOWN. If cache can be evicted while business data cannot be lost, **separating workloads/policies** is generally safer than trying to find one shared configuration for every key.
