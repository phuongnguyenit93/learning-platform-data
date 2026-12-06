# Avoiding Coarse-Grained Locks and Single-Shard Hotspots

## 1. When scaling a distributed cache, bottlenecks can shift from the database to locks and shards

In the **DATA_CACHING** module, caching cuts latency, reduces origin load, and controls access costs. When deployed across multiple JVMs or servers using **Redis Cluster**, **Caffeine**, and **Spring Cache**, the system must also manage concurrency, freshness, capacity, TTL, eviction, and invalidation.

A design that runs smoothly on one Redis node can hit trouble once scaled:

- Every data-refresh request waits on **a single global lock**, even when each request handles a different product.
- One large tenant drives most traffic, yet all of that tenant's keys are pinned to **one hash slot** because of Redis hash tag usage.
- One ultra-hot key receives tens of thousands of `GET`s/second. Adding Redis nodes leaves the key in one slot, so one node handles most of the work.
- Cache-loading tasks across instances hold locks too long, stretching queues; when locks expire, multiple loaders still run and old results can overwrite new ones.
- Poor partitioning causes many scan tasks to hit one shard while other shards sit mostly idle.

**Two root causes to separate clearly:**

1. **Coarse-grained locking:** independent tasks cannot run concurrently because they share one synchronization resource.
2. **Single-shard hotspot (hot shard/hot slot):** key load, data volume, or task load concentrates on one shard or node, exceeding its capacity even while the overall cluster has spare resources.

They can occur together, yet are not the same ailment. **Switching to finer locks** boosts concurrency without moving a hot Redis key to another node. **Adding Redis nodes** expands cluster capacity without letting a global lock execute in parallel.

> Principle: define **the exact invariant the lock protects** and **the unit across which load must be distributed** before choosing lock granularity, hash tags, shard counts, or cluster scaling.

## 2. Distinguish keys, logical shards, hash slots, and physical nodes

In multi-tier systems, these terms are often confused:

| Concept | Example | Role | Do not infer |
| --- | --- | --- | --- |
| **Cache key** | `product:t7:42` | Identifies one entry | Each key gets its own server |
| **Logical shard** | Shard 07 of a warm-up job | Unit of work defined by the app | Always matches one Redis slot |
| **Redis hash slot** | One of **16,384 slots** in Redis Cluster | Unit of key distribution across cluster | One slot can be split across multiple masters concurrently |
| **Redis master/node** | Node owning many hash slots | Serves commands for slots it owns | Equal slot counts yield equal load |
| **Lock key** | `lock:product:t7:42` | Coordinates contending work | Matches the locked data's scope if named arbitrarily |
| **Authoritative source** | Database / product service | Determines authoritative value/version | Redis `SET` atomically syncs with origin |

In **Redis Cluster**, each key maps to a hash slot, and at any time each slot is owned by one master node per cluster state. Redis Cluster distributes **slots**, not automatically splitting a **hot key** across multiple masters to share writes to that key.

One application-defined **logical shard** may span many keys/slots; conversely, one Redis slot can hold many keys. Know whether you are optimizing the distribution of **workers**, **cache keys**, or **Redis commands** to avoid picking the wrong tool.

### Balanced key counts can still have imbalanced load

Suppose every node holds the same **200,000 keys**, yet node A holds one key queried **50,000 times/second** while keys on node B are rarely read. Both nodes hold equal key counts, yet **A can overload**.

Do not look solely at `DBSIZE`, slot counts, or total memory. Observe **request rate, bytes, latency, hot values, and expensive commands** per node/slot or key group.

## 3. What does a lock protect: business rules, cache ops, or load jobs?

Locks in distributed caching serve different goals, each with a different **critical section**:

1. **Anti-cache-stampede:** many callers miss one key together; only one loader should hit the origin briefly.
2. **Refresh/warm-up coordination:** prevent multiple workers from running the same dataset or shard twice.
3. **Protecting read-modify-write:** prevent concurrent updates on authoritative state.
4. **Background job coordination:** prevent two processes from cleaning or publishing the same data generation.
5. **Origin throttling:** cap concurrent requests—sometimes needing only a semaphore/rate limiter rather than strict mutual exclusion.

For goal (1), a per-**cache-key** lock usually fits: loading product 42 need not block product 43. For goal (2), a per-**dataset/version/shard** lock can fit since many keys belong to one work unit. For goal (3), when business correctness is strict, **transactions and conditional updates at the owning origin** matter far more than a Redis lease.

Never confuse a **mutex** with a **rate limit**. A lock allows one worker at a time, yet that single worker could still call the DB thousands of times/second. Conversely, a rate limiter allows multiple workers while capping total QPS, without ensuring one loader per key.

## 4. Races and queue bottlenecks from a single global lock

Suppose eight concurrent requests need eight different products. Illustrative code uses one shared lock:

~~~java
synchronized (globalCacheLoadLock) {
    ProductView value = cache.getIfPresent(key);
    if (value == null) {
        value = repository.load(key);
        cache.put(key, value);
    }
    return value;
}
~~~

Within **one JVM**, this monitor serializes unrelated keys. A request loading product A in 50 ms blocks B, C, D... even though they could hit completely separate database rows/partitions.

~~~mermaid
sequenceDiagram
    participant A as Request A / key 42
    participant B as Request B / key 43
    participant C as Request C / key 44
    participant G as Single global mutex
    participant D as DB
    A->>G: Acquire
    G-->>A: Granted
    A->>D: Load key 42 (50 ms)
    B->>G: Acquire -> WAIT
    C->>G: Acquire -> WAIT
    D-->>A: key 42
    A->>G: Release
    G-->>B: Granted
    B->>D: Load key 43
    Note over B,C: Unrelated keys blocked by shared lock
~~~

If the critical section takes **50 ms**, the idealized throughput of one serialized lock is only about:

\[
\frac{1}{0.05\ \mathrm{s}}=20\ \text{executions/second}
\]

for **operations that enter that section**, excluding overhead. An incoming rate of 200 requests/second cannot be served steadily by a single 50 ms serialized section if every request must hold the lock. Queues grow and p99 degrades.

**Important caveat:** this calculation applies only to a single serialized critical section model; do not apply it to total throughput when cache hits **skip the lock**, or when DB loads occur outside the critical section.

### Global distributed locks are even costlier

If `lock:cache-load` is **one shared Redis lock key across the whole cluster**, processes across all JVMs contend for the same lock, adding round trips, retries, and timeouts. Once that Redis lock key turns hot, **coarse locking** actively creates a **hot slot** too.

## 5. Choosing lock granularity: global, tenant, shard, or key?

| Granularity | Lock key example | Benefit | Drawback |
| --- | --- | --- | --- |
| System-wide | `lock:cache-refresh` | Simple, prevents global duplicate jobs | Blocks unrelated work; single hotspot |
| Per dataset/version | `lock:catalog:t7:v12` | Suits publishing one dataset | Large batches hold lock long; hot tenant delays others |
| Per tenant | `lock:tenant:t7` | Isolates other tenants | All keys inside that tenant still serialize |
| Per logical shard | `lock:warm:t7:v12:s07` | Loads multiple shards in parallel safely | Skewed shards; ownership/checkpoint management |
| Per cache key | `lock:product:t7:42` | Independent keys load concurrently | Many lock keys, retries, bookkeeping; hot keys still contend |
| Lock striping | `lock:bucket:07` | Caps lock object count | Two unrelated keys can collide on a bucket and false-wait |

**Choose the smallest unit that still protects the invariant.** If an operation must update two keys atomically together, two separate locks are rarely enough; use lock-ordering protocols or proper transactions/data modeling. If merely loading one key for display, locking the whole catalog is far too coarse.

Never create millions of `ReentrantLock` objects in an unbounded, uncleaned map just for local per-key locks. Inside one JVM, **Caffeine `Cache.get(key, loader)`** or single-flight coalesces same-key loaders without forcing the app to manage individual lock lifecycles. That scope remains strictly **local to one cache instance**.

## 6. Replacing global locks with per-key single-flight for single-key loads

A simple cache-aside flow prone to duplicate loads:

~~~java
ProductView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
return value;
~~~

Two threads can both see MISS. When coalescing loaders within **one JVM** suffices, use the atomic loading API:

~~~java
Cache<String, ProductView> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(60))
        .recordStats()
        .build();

ProductView get(String key) {
    return cache.get(key, repository::load);
}
~~~

Caffeine coordinates per-key loading within that cache instance per its API semantics. Independent keys progress concurrently compared to a custom global mutex.

Yet with **12 JVMs**, if each misses Redis L2, there can still be up to **12 DB loads** for the same key. That is the boundary between **local single-flight** and **distributed coordination**; cutting cross-JVM loads requires extra mechanisms if metrics show it is needed.

### Spring Cache does not create a cluster-wide lock

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView load(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

`sync = true` asks the backend to synchronize loading where supported; with in-JVM Caffeine, it can leverage atomic loading. Never **treat this as a distributed lock** across all Spring Boot instances or as cross-DB/cache correctness protection. Check your exact cache manager, provider/version, and actual semantics.

## 7. Redis Cluster: understand hash slots before picking keys

Redis Cluster uses **16,384 hash slots** to distribute keys. By default, Redis computes a slot from the key's CRC16 modulo slot count; keys spread across slots, and slots are assigned to master nodes.

Redis supports **hash tags**: when a key has valid curly braces enclosing a suitable non-empty substring, only the **inner** substring determines the slot. Thus, distinct keys can intentionally be placed **in the same slot** for multi-key commands or Lua scripts needing co-location.

Example:

~~~redis
CLUSTER KEYSLOT product:t7:42
CLUSTER KEYSLOT product:t7:43

CLUSTER KEYSLOT product:{t7}:42
CLUSTER KEYSLOT product:{t7}:43
~~~

The last two share hash tag `{t7}`, so they map to **the same slot** despite different product IDs. The first two **do not necessarily** share a slot. Braces affect routing only when following Redis Cluster's hash-tag rules; never guess slots from prefix names.

### Hash tags are a tool, not a good default for whole tenants

If an application stores all 500,000 products of tenant `t7` as:

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
product:{tenant:t7}:3
...
~~~

all keys carry hash tag `tenant:t7` and get pinned to **one slot**. One very large tenant can overload that slot/node while other nodes sit idle.

You may want shared slots to run a transaction or Lua script across related keys. That is an **intentional trade-off**, not a reason to co-locate an entire tenant's keys.

## 8. Hotspots at key, slot, node, and logical-shard levels: diagnose at the right layer

~~~mermaid
flowchart TD
    K1["One ultra-hot cache key"] --> S1["Hash slot S"]
    K2["Many keys sharing tenant hash tag"] --> S1
    S1 --> N1["Redis master A"]
    S2["Other slots"] --> N1
    S3["Other slots"] --> N2["Redis master B"]
    S4["Other slots"] --> N3["Redis master C"]
    N1 --> H["High CPU / latency / network"]
    N2 --> Q["Spare capacity"]
    N3 --> Q
~~~

Different kinds of skew:

1. **Hot key:** a single key receives the bulk of GET/SET traffic. Even in a slot with many keys, that single key creates the hotspot.
2. **Hot slot:** many keys are pinned to one slot (e.g., shared hash tag), raising aggregate slot load.
3. **Hot node:** a node owns several busy slots or has weaker hardware/network; no single slot is necessarily ultra-hot.
4. **Hot application shard:** a queue/worker partition takes too much work even when Redis keys are balanced.
5. **Hot lock:** many requests contend on one lock key, driving retries and waits—sometimes turning the lock itself into a Redis hotspot.

**Redis resharding** can move entire slots to other nodes to balance nodes, yet **cannot split one hot slot into two slots**, nor make writes to one key distributed. You must redesign keys/partitions or read/write architecture when the hotspot sits inside a single slot or key.

## 9. Why key-count balance is insufficient: measure load skew

Suppose a cluster has **4 masters** serving **80,000 GET/s** total. Evenly balanced, each master handles ~**20,000 GET/s**. In practice:

| Master | GET/s (illustrative) | Share of total load |
| --- | ---: | ---: |
| A | 56,000 | 70% |
| B | 10,000 | 12.5% |
| C | 8,000 | 10% |
| D | 6,000 | 7.5% |

We can define the **load skew factor**:

\[
\mathrm{Skew}=
\frac{\max_i(\text{measured load on node }i)}
{\operatorname{avg}_i(\text{measured load across nodes})}.
\]

With the illustrative numbers, \(\mathrm{Skew}=56{,}000/20{,}000=2.8\). Node A carries **2.8x** the average in GET/s. Even then, GET/s misses full cost: one 2 MB payload or heavy Lua script costs far more than many tiny GETs.

Analyze together:

- Redis commands/s per **node**, and with appropriate tools per **slot** or key fingerprint.
- CPU, p95/p99 latency, network in/out, bytes read/written, and node memory.
- Key-count distribution **and** request-count distribution; is the keyspace balanced?
- Command breakdown by type: `GET`, `MGET`, `SET`, Lua/`EVAL`, scans/batches.
- Load from lock acquisitions/retries, TTL expirations, evictions, and client reconnects.
- Traffic by tenant/product group, without logging raw sensitive IDs or exploding metric label cardinality.

Never enforce a single skew threshold across all clusters; tie limits to latency SLOs and per-node headroom.

## 10. Key design to split hot tenants without breaking semantics

If a large tenant is pinned to one slot by `{tenant:t7}`, one option is deterministic entity **bucketing**:

~~~text
bucket = stableHash(productId) mod 16

product:{t7:b00}:42
product:{t7:b07}:43
product:{t7:b11}:44
...
~~~

Here `b00`, `b07`, etc. are illustrative; real buckets come from a deterministic hash. Each `{t7:bXX}` hash tag can map to a different hash slot; **never assume 16 buckets automatically land on 16 distinct slots or 16 nodes**, since hashes can collide and clusters may have fewer nodes.

Constraints:

- Hash function, encoding, bucket count, and key version must remain **stable across JVMs and deployments**.
- Tenant/locale/schema still belong in the namespace whenever they affect values or access.
- Changing bucket count from 16 to 32 relocates many keys; plan **migration, dual-reads, or versioned namespaces** with TTL/cleanup.
- Operations requiring multiple keys in one slot may **no longer work in a single Lua/`MULTI`** if keys split across slots.
- When atomic multi-key updates are truly needed, consider **merging shared-invariant data into one entry** or co-locating narrowly rather than co-locating an entire tenant.

### Redis Cluster and multi-key operations

Certain multi-key operations require involved keys in the same slot; otherwise, client/server returns `CROSSSLOT` or fails expectations. Hence **wider key distribution** and **multi-key atomicity** trade off directly. Never "fix" `CROSSSLOT` by wrapping all keys in one global hash tag: that creates a massive hot slot.

## 11. Moving hash slots differs from changing logical partitions

Redis Cluster manages slot-to-node assignments and supports resharding. Moving slots helps when one master holds **more busy slots** than another while the cluster has spare capacity.

Yet when all tenant operations share hash tag `{tenant:t7}`, moving that slot merely **relocates the hotspot** to another node. It cannot spread that tenant's load across multiple masters.

If the app uses logical shards via `stableHash(key) mod N`, increasing N from 8 to 16 **changes ownership of many keys/tasks**; that is an application-layer migration, not Redis Cluster changing how it hashes keys.

Options and risks:

| Change | When helpful | Still unresolved |
| --- | --- | --- |
| Reshard Redis slots | Node A holds too many busy slots, node B is idle | Cannot split a single hot slot while keeping key names unchanged |
| Add Redis masters | Cluster lacks total CPU/memory/throughput | Single hot key/slot still sits on one master |
| Remove overly broad hash tags | Keys were needlessly co-located | Single hot keys and workflows needing cross-key atomicity |
| Bucket hash tags by entity | One tenant monopolized a slot | Migration, slot collisions, multi-key consistency |
| Shard jobs/workers | One queue worker overloaded | Hot Redis keys remain hot |
| L1 near callers | Repeated GETs on ultra-hot keys | Local invalidation, RAM, staleness |

Before changing key schemes, measure whether **cost sits in a key, a slot, a node, or job coordination**. Misdiagnosing can turn migration into pure miss churn and reload spikes.

## 12. Hot keys cannot be "hash-sharded" like independent keys

A hot key `product:t7:42` can dominate queries even when all other keys are evenly spread. Hashing still maps **one key** to **one slot**.

For **read-heavy, write-light** keys, consider:

- **Caffeine L1** per JVM to cut Redis GETs; requires TTL/versions and L1 invalidations.
- **Near-cache/local memoization** for public data or bounded-staleness data.
- Where Redis setup and consistency permit, **read replicas** can absorb read traffic; accept/control replication lag and route properly.
- **Versioned read-only copies** across different slots with fan-out/generation switching; more complex and must prove no stale reads.
- **Shrink payloads** or split giant fields; never blindly clone giant objects across slots.

For **write-heavy single keys**, multiplying copies makes correctness harder. For analytics counters **not needing instant precision**, split counters into buckets and sum them. However, **money quotas, inventory, or hard limits** must never be split into independent buckets without preserving the total invariant.

### Example with bucketed counters

~~~text
analytics:views:{campaign-42:b0}
analytics:views:{campaign-42:b1}
analytics:views:{campaign-42:b2}
analytics:views:{campaign-42:b3}
~~~

If buckets map to different slots, total views can be summed across reads, accepting non-simultaneous updates. This is an **eventual-consistency analytics** pattern, not a solution for exact checkout balances.

## 13. Per-key distributed locks: the right formula is incomplete without fencing

Redis can grant leases for cache loads or refreshes:

~~~redis
SET lock:product:t7:42 unique-token NX PX 3000
~~~

`NX` requires the lock not exist; `PX 3000` sets a 3-second expiry to recover if the owner crashes. This is a **lease**, not an eternal lock.

Minimum sound flow:

~~~text
1. GET cache key -> return on HIT.
2. On MISS, try acquiring lock for that exact cache key.
3. If acquired: re-check cache; if still MISS, load origin.
4. Write value with TTL, handling version if required.
5. Release lock via atomic compare-token-and-delete.
6. If not acquired: bounded backoff/wait, re-read cache,
   or return appropriate fallback instead of busy-spinning.
~~~

### Safe lock release

~~~lua
-- KEYS[1] = lock key; ARGV[1] = owner's unique token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Never `DEL` a lock key unconditionally. If Owner A's lease expired and B just acquired a new lease, late-finishing A would delete B's lock.

### Lease expires while owner is still running

~~~text
T1: A acquires 3s lock, reads v1, and pauses.
T2: DB commits v2; cache key invalidated.
T3: A's lease expires; B acquires lock, reads v2, SETs v2.
T4: A resumes, SETs v1 after B.
~~~

Token-safe unlock **does not stop** A from writing v1 after losing ownership. When version correctness matters, enforce **fencing tokens/monotonic generations at the write target**, conditional publishing, or guaranteed origin reads. A random owner token verifying lock release **is not a monotonically increasing fencing token**.

If Redis failover or network partitions let two workers both think they hold a lock, a single-instance lock **does not prove absolute mutual exclusion** under all faults. For strict business invariants, enforce transactions/constraints at the authoritative source rather than delegating authority to cache locks.

## 14. Do not create lock-contention loops that heat up the lock slot itself

A distributed-lock anti-pattern:

~~~text
while not acquireLock(K):
    retry immediately
~~~

With 1,000 requests contending on a hot key, each loops `SET NX`, slamming that lock key/slot with failed commands, spiking Redis CPU and network. The **stampede defense becomes the new load source**.

Better design:

- **Local single-flight first:** coalesce followers inside each JVM, cutting how many clients hit Redis.
- **Backoff + jitter:** bounded waits spreading retries; never busy-spin.
- **Re-read cache while waiting:** once the owner writes the value, followers need not acquire the lock at all.
- **Timeouts and fallbacks:** avoid infinite queues; serve stale copies only when business rules permit.
- **Cap waiters/concurrency** and protect DB if lock holders fail.
- **Isolate independent locks:** never share one lock across tenants/keys, yet avoid creating unbounded lock keys under abnormal traffic.

Track `lock_attempts`, `lock_failed`, `wait_duration`, `lease_expired`, and `source_load_count` separately. Low origin QPS paired with millions of lock retries/second can still destabilize Redis.

## 15. Java/Spring illustration: bounded per-key coordination

This snippet shows the **protocol shape**, not a full distributed-lock library:

~~~java
public final class RedisLoadCoordinator {
    private final StringRedisTemplate redis;

    public RedisLoadCoordinator(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean tryAcquire(String lockKey, String token) {
        return Boolean.TRUE.equals(
                redis.opsForValue().setIfAbsent(
                        lockKey, token, Duration.ofSeconds(3)));
    }

    public Long release(String lockKey, String token) {
        String lua = """
                if redis.call('GET', KEYS[1]) == ARGV[1] then
                    return redis.call('DEL', KEYS[1])
                end
                return 0
                """;
        DefaultRedisScript<Long> script =
                new DefaultRedisScript<>(lua, Long.class);
        return redis.execute(script, List.of(lockKey), token);
    }
}
~~~

Requires imports and matching `StringRedisTemplate`/serializer configs; the snippet shows the two coordination operations. In Redis Cluster, this script touches **one lock key**, so multi-key co-location is not needed; if extended to read/write the value key together, all touched keys must share **the same hash slot** per cluster rules.

Callers must still:

1. Build keys with full tenant/namespace scope; use a unique random token per acquisition.
2. Re-check cache after acquiring the lock.
3. Enforce loader timeouts; never assume loaders always finish under 3 seconds.
4. Catch origin errors, enforce bounded retries, and never turn timeouts into `NOT_FOUND`.
5. If a lease expires, do not publish stale results; use version/fencing checks if required.
6. When failing to acquire, use backoff and cap followers; never spin.
7. Set distinct TTLs for locks and values; value TTL depends on freshness budgets.
8. Measure contention and test pauses/crashes/failovers.

**Never widen a per-key lock into one lock covering all queries** merely for cleaner code; that can create a cluster bottleneck worse than the original duplicate loads.

## 16. When work genuinely spans many keys: coordinate by budgeted shards

Not every problem suits per-key locks. A job warming 200,000 catalog keys can split into **32 logical shards**, each an owned/checkpointed work unit, while allowing at most **4 active shards cluster-wide** to keep DB QPS bounded.

~~~text
dataset = popular-products
sourceVersion = 1843
shardCount = 32
shard(key) = stableHash(canonicalKey) mod 32

lock:warm:popular-products:v1843:s00
lock:warm:popular-products:v1843:s01
...
lock:warm:popular-products:v1843:s31
~~~

~~~mermaid
flowchart LR
    J["Warm-up generation v1843"] --> Q["32 shard jobs"]
    Q --> A["Worker A: shard 00"]
    Q --> B["Worker B: shard 01"]
    Q --> C["Worker C: shard 02"]
    A --> R[("Redis staging")]
    B --> R
    C --> R
    R --> V["Verify each shard"]
    V --> P["Publish when complete & version matches"]
~~~

One lock for the **entire dataset** serializes the job too long; one lock **per key** triggers hundreds of thousands of acquire/release round trips. **Shard-level leases** strike a balance when shards are cleanly retryable units.

Requirements:

- Shard set and hash function stay deterministic within a job version; never drop/duplicate keys across schema/worker changes.
- Each shard tracks `PENDING`, `RUNNING`, `DONE`, `FAILED`; checkpoints and retries are idempotent.
- Never publish an entire generation when only a few shards finished, unless contracts allow partials.
- Check origin snapshots/versions on long jobs; stage by generation so stale workers never overwrite live data.
- Cap **cluster-wide** concurrency and actual QPS, not merely per-shard locks.
- If tenant `t7` is unusually huge, give it **multiple shards** or balance by estimated size/load rather than raw key count.

Logical job shards may distribute differently from Redis hash slots. **Never confuse "32 work shards" with "32 Redis slots."**

## 17. Redis hash tags can make both locks and data hot together

If lock keys and value keys accidentally share **an overly broad hash tag**:

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
lock:refresh:{tenant:t7}:1
lock:refresh:{tenant:t7}:2
~~~

all of these keys land in the same Redis hash slot. Product `GET`/`SET`s and lock `SET NX`s hammer the same slot/node. **Even with logical per-product locks**, key hashing physically centralizes every command.

Locks and values do not always need the same slot. If locking touches only the lock key while caching reads/writes via separate commands, they can live in different slots. If you want **one Lua script to atomically check a lock token and write a value**, both keys must co-locate in Redis Cluster—keep that co-located group as small as possible.

Intentional layout example:

~~~text
product:{t7:product42}:value
lock:{t7:product42}:value
product:{t7:product43}:value
lock:{t7:product43}:value
~~~

Each product's pair shares a slot for optional two-key operations, while products 42 and 43 are not **deliberately** pinned together by a tenant-wide tag. Still, distinct tags **can collide** since there are only 16,384 slots.

## 18. Adding nodes, resharding, or adding Caffeine: choose by bottleneck source

Cross-check recommendations against data before changing architecture:

| Symptom | Direction to test | Common mistake |
| --- | --- | --- |
| Unrelated keys wait on one lock | Narrow lock granularity; per-key single-flight | Adding Redis nodes while keeping global lock logic |
| One large tenant shares a hash tag | Bucket keys by entity; evaluate multi-key atomicity | Moving slots thinking you split the tenant |
| One cache key has huge GETs | Caffeine L1/near-cache, read replicas per freshness | Adding slots while keeping the same key |
| One key has massive updates | Optimize data model; bucket if semantics allow | Sharding counters holding money/quota invariants without coordination |
| One master holds many busy slots, no single hot slot | Redis resharding or add capacity | Rewriting key schemes prematurely |
| Warm-up job piles onto one worker | Split logical shards, coordinator, rate limits | Letting every worker warm the whole dataset |
| Lock calls exceed origin loads | Local coalescing, backoff/jitter, waiter caps | Retrying `SET NX` immediately |
| High p99 from large payloads | Trim payloads/serialization, proper batching | Adding unrelated locks or replicas |
| DB overloaded on cache misses | Single-flight, TTL jitter, admission, bulkheads | Only enlarging the Redis cluster |

**Scalability and correctness always trade off.** Splitting keys spreads throughput while potentially sacrificing multi-key atomicity. Co-locating keys enables atomic operations while raising hot-slot risk. Decide from business invariants and SLO limits.

## 19. Preserving freshness while sharding and moving keys

Changing key schemes or nodes must never cause read paths to mix versions/tenants:

1. **Version namespaces** when changing key formats (e.g., `product:v2:...` → `product:v3:...`) so older readers never mis-decode new schemas.
2. **Staged migration:** canary, version-aware dual-reads, or controlled backfills; never write duplicates concurrently without clear source-selection rules.
3. **Complete invalidation:** writers must cover old/new keys, L1/L2, and derived list/aggregate views tied to modified data.
4. **Stale loaders:** requests reading pre-commit values and running `SET` after invalidation resurrect stale data; slot locks alone do not prevent this.
5. **Origin truth:** lagging read replicas can still serve stale values on cache misses; enforce business freshness.
6. **Distributed leases:** verify ownership and fencing at publish time—even across failovers—rather than checking a lock only at start.
7. **Never use cache for critical decisions:** checkout prices, balances, stock reservations, and revoked permissions must be checked/written at the authoritative source.

Splitting keys from one slot across many slots can also turn invalidations into multi-key/multi-node **fan-outs**. Measure message counts, retries, lag, and stale windows—not just post-migration `GET` throughput.

## 20. Observe accurately: contention and hotspots need separate metrics

A solid system exposes both **lock contention** and **load distribution**, since one issue can mask the other:

| Group | Metrics and signals | Question |
| --- | --- | --- |
| Lock | Attempts/s, acquire success/failure, wait p95/p99 | Are many followers waiting on the same lock? |
| Lease | Remaining TTL, expired-while-working, renew failures | Could old workers still write after losing ownership? |
| Cache loading | Concurrent loads per key/group, origin load amplification | Did duplicate loads actually drop? |
| Redis topology | Slot ownership, master CPU, commands/s, network | Is one node/slot overloaded while others sit idle? |
| Hot keys | Top key fingerprints/access groups, value sizes | Is one key or many keys driving load? |
| Load skew | Max/avg QPS across nodes, by command type | Did repartitioning actually reduce skew? |
| Memory | Used memory, evictions, TTL expirations, large values | Is byte footprint balanced? |
| Latency | Redis p95/p99, end-to-end API p95/p99 | Are users actually seeing faster responses? |
| Freshness | Source versions, stale-read counts, invalidation lag | Did throughput gains sacrifice correctness? |
| Shard jobs | Queue depth, active tasks, completed/failed per shard | Is one logical shard turning into a bottleneck? |
| Origin | DB QPS, connection pool, timeouts, p99 | Are hot caches harming the origin on misses? |

### Avoid turning observability into a hotspot

Never attach metric labels for **every Redis key** or **every user ID**. Extreme cardinality can crash monitoring. Use sampling, tenant/endpoint groupings, anonymized key hashes, and Redis diagnostics with proper log access controls.

Looking only at cluster-wide average Redis CPU can hide a pegged master behind a low cluster average. Build per-master/per-node dashboards and skew reports—not merely slot percentages.

## 21. Controlled tests: before/after fine-grained locks and repartitioning

### Scenario A — Global lock forces unrelated keys to wait

1. Generate 100 distinct keys with a fake repository taking ~30 ms per load.
2. Have concurrent threads call the API through one global lock.
3. Measure loads/s, lock-wait p99, and API p99.
4. Switch to atomic per-key loading in the same Caffeine instance.
5. Verify independent keys progress concurrently while origin load stays within concurrency budget.

### Scenario B — Ten JVMs miss the same key together

1. Start with an empty Redis key; have multiple instances request one hot key concurrently.
2. With local single-flight only, measure that each JVM may issue one origin load.
3. Test distributed per-key coordination with backoff.
4. Measure both DB QPS **and** `SET NX`/lock retries to ensure the bottleneck did not shift to the lock slot.

### Scenario C — Lease expiry and stale writes

1. A acquires lease, reads v1, and pauses longer than TTL.
2. Origin commits v2; B acquires new lease and writes v2.
3. Resume A so it tries writing v1.
4. Verify token-safe release does not delete B's lock, and **fencing/conditional publish** rejects old results if required by contract.

### Scenario D — Tenant hash tag creates a hot slot

1. Create many keys under `{tenant:t7}`, driving heavy traffic for `t7`.
2. Use diagnostic tools to inspect slot ownership and hot master load.
3. Bucket by entity under a new key version without breaking operations needing multi-key atomicity.
4. Measure commands/s/CPU/p99 per node and stale reads during migration.
5. Verify slot collisions and real bucket mappings instead of assuming uniform spread.

### Scenario E — One massive hot key

1. Drive very high GET/s to one single key.
2. Reshard the slot holding that key: verify resharding only **moves** the load, never splitting the key across slots.
3. Test L1 Caffeine for read-mostly workloads with proper TTL/invalidation.
4. Measure Redis QPS, JVM heap/GC, staleness, and API p99.

### Scenario F — Logical-shard batch warm-up

1. Run a 100,000-key warm-up job with one global lock; measure time to READY.
2. Split into 32 logical shards capped at 4 active workers cluster-wide.
3. Crash one worker and verify another picks up its shard after lease expiry.
4. Verify partial datasets are never published and newer generations are never overwritten.
5. Compare peak origin QPS and duration, checking for any hot shard.

Use barriers/latches, fake origins, and GET/SET/lock/publish hooks to trigger races deterministically. **Never merely fire random load hoping bugs show up.**

## 22. Capstone design scenario: one tenant drives 75% of traffic

A Redis Cluster has **4 masters** and Spring Boot services with Caffeine L1. Tenant `t7`'s products are stored under `product:{tenant:t7}:ID` because the team wanted convenient per-tenant group commands. Tenant `t7` generates 75% of traffic, and all cache refresh requests acquire `lock:tenant:t7`.

Observations:

- One master has high CPU/p99 while other masters sit idle.
- Hash tag `{tenant:t7}` puts all tenant products into one slot.
- The tenant-level lock forces refreshes for **different product IDs** to queue behind each other.
- Across multiple deployed instances, all JVMs contend on the same lock and reload from the origin.
- Different JVMs show differing staleness due to incomplete L1 invalidations.

A layered remediation plan:

1. **Separate root causes:** measure lock waits, per-node commands/s, hot keys, and origin loads. Never assume adding Redis nodes alone fixes it.
2. **Shrink locks:** individual product refreshes use per-key single-flight/local atomic loaders; reserve dataset/shard locks for genuine batch jobs.
3. **Redesign hash tags:** drop the tenant-wide tag on keys that do not need same-slot execution; bucket by product ID while auditing multi-key/Lua calls.
4. **Preserve invariants:** operations needing multi-key atomicity stay in small groups or move to the authoritative source with proper transactions.
5. **Protect hot keys:** use Caffeine L1 for read-heavy, infrequently updated products with clear TTL/invalidation.
6. **Coordinate warm-ups:** shard jobs deterministically with leases, rate limiters, and generations; stop every JVM from loading the whole tenant.
7. **Roll out safely:** versioned keys, canary, observe old/new namespaces, and let old keys expire by TTL.
8. **Verify post-rollout:** compare Redis master skew, p95/p99, lock attempts, DB QPS, evictions, and stale-read rates.

If hot traffic actually targets **a single product ID**, 16 entity buckets will not split that product's load. You need near-caches, appropriately guaranteed read replicas, or read-path changes rather than merely raising bucket counts.

## 23. Decision checklist and operational contract

An illustrative design-level specification, **not runnable YAML in Spring/Redis**:

~~~yaml
service: DATA_CACHING
topology:
  primaryCache: redis-cluster
  localCache: caffeine-per-jvm
  redisHashSlots: 16384
keyPolicy:
  dimensions: [schemaVersion, tenantId, entityId]
  hashTag: smallest-required-atomic-group
  hotTenant: bucket-by-entity-when-cross-key-atomicity-not-required
lockPolicy:
  cacheLoad: local-single-flight-first
  distributed: per-key-only-when-measured-necessary
  batchWarmup: per-logical-shard-lease
  leaseToken: unique-per-acquire
  release: atomic-compare-token-delete
  staleWriter: fenced-at-publish-when-required
  followerBehavior: bounded-backoff-and-reread
loadControl:
  sourceQpsBudget: explicit
  maxActiveWarmupShards: bounded
  lockRetryRate: bounded
consistency:
  authority: source-service
  invalidate: after-commit-with-cross-instance-policy
  criticalDecisions: authoritative-command
migration:
  keySchema: versioned
  rollout: canary-then-gradual
  oldNamespace: ttl-and-cleanup
observe:
  - lock-wait-p99
  - lease-expiration
  - per-node-qps-cpu-latency
  - hot-key-and-hot-slot-samples
  - source-load-amplification
  - api-p99
  - stale-read-rate
~~~

Before deploying, answer:

1. **Which critical section truly needs exclusivity?** One key, one key group, or the whole dataset?
2. **Is any lock blocking unrelated keys?** Measure wait p99 and requests actually blocked.
3. **Is the hotspot at a key, slot, node, or logical worker shard?** Do metrics match the right layer?
4. **Is a hash tag pinning an entire tenant onto one slot?** Which commands genuinely require co-location?
5. **Does splitting keys break multi-key atomicity?** Where are invariants enforced?
6. **What happens if a distributed lease expires?** Are token-safe release, fencing, and fallbacks in place?
7. **Did duplicate loads drop without driving excessive lock retries?** Measured both sides?
8. **Will adding nodes or resharding fix the real bottleneck?** Or will the hot key/slot remain intact?
9. **How long can TTL, invalidation, L1, and replicas serve stale data?** Within the freshness budget?
10. **Tested failure conditions?** Pauses, timeouts, failovers, key migrations, and rollouts?

## 24. Self-check questions

1. Why can wrapping `get → DB → put` in a single `synchronized` block spike p99 even when all keys are independent?
2. For single-key cache loading in one JVM, which Caffeine API beats a global mutex at preventing duplicate loads?
3. Why doesn't `@Cacheable(sync = true)` solve cross-JVM coordination by itself?
4. How many hash slots does Redis Cluster have? What determines the slot of a key carrying a hash tag?
5. Why are `product:{tenant:t7}:1` and `product:{tenant:t7}:2` pinned to the same slot?
6. Does adding masters split one hot key or one hot slot across multiple write targets?
7. What happens to multi-key atomicity if keys that used to share a slot are split across buckets?
8. When 1,000 requests contend on one lock key, what polling pattern worsens the hotspot?
9. Why doesn't a random owner token used for lock release prevent stale writers?
10. When can a counter be bucketed, and when can it not due to business invariants?
11. What are the limits of the max/avg GET/s skew factor when payloads or commands vary?
12. Which metrics must be watched together to distinguish lock contention from a hot Redis node?

## 25. Conclusion: distribute the right load and lock the right scope

**Coarser locks serialize unrelated work; skewed partitions overload one node while leaving others idle.** The two are related yet must be diagnosed separately via lock waits, origin loads, hot keys, hash slots, node CPU, and request p99.

In **DATA_CACHING**, use Caffeine atomic loading for per-key contention inside a JVM, Redis locks/leases scoped to the smallest work unit that protects the invariant, and Redis Cluster distribution based on requests/bytes/CPU rather than key counts alone. Hash tags are a helpful co-location tool for multi-key operations, yet can pin a whole tenant to one slot; Redis resharding never automatically splits one hot key into many.

Finally, **load synchronization does not replace correctness**: when leases expire, stale workers can still write; when keys scatter, multi-key atomicity vanishes; when L1/replicas lag, caches can return stale copies. Place fencing, version control, invalidation, and authoritative sources where needed. A sound design **scales concurrency safely, truly distributes load, preserves invariants, and proves results through testing and operational metrics**.
