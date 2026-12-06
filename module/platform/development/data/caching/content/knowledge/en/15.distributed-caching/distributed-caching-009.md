# Atomicity Boundaries by Node or Shard

## Learning objectives

After this lesson, you will be able to:

- Accurately explain **atomicity** in a Redis command, a Lua script, or `MULTI/EXEC`, while distinguishing atomicity from **isolation, durability, replication**, and business correctness.
- Distinguish operations on a **single Redis instance**, operations on **one Redis Cluster hash slot**, and operations **spanning multiple shards/nodes**.
- Predict when `MGET`, `MSET`, `MULTI/EXEC`, `WATCH`, or Lua scripts hit restrictions because keys do not share a slot.
- Design cache keys/hash tags deliberately without funneling all traffic onto one hot shard.
- Keep invariants **involving multiple entities or data sources** inside database transactions instead of assuming Redis cache is the transactional source of truth.
- Apply version/CAS checks, idempotency, outboxes, generations, and retry caps when coordinating distributed caches.
- Analyze failover, replica lag, resharding, ambiguous timeouts, multi-instance Caffeine, and Spring Cache abstractions.
- Build tests and metrics to detect partial execution, version rollbacks, cache stampedes, and shard overloads.

## 1. An operation can be atomic at A yet non-atomic across the system

In the **DATA_CACHING** module, caching aims to reduce latency and data-source load while controlling **correctness, freshness, and capacity**. When an app scales from one Redis instance to a multi-shard Redis Cluster, it is easy to jump from "a single Redis command is atomic" to the false conclusion "all cache operations across shards form one transaction."

Consider reducing sellable stock concurrently across two warehouses:

```text
Warehouse A: stock:{warehouse-A}:sku-42 = 10
Warehouse B: stock:{warehouse-B}:sku-42 = 20

Business rule:
  - Decrement Warehouse A by 3.
  - Decrement Warehouse B by 2.
  - Succeed ONLY if BOTH operations succeed together.
```

If both keys sit in different hash slots, the app sends `DECRBY` to shard A and then `DECRBY` to shard B. Each command may **execute atomically on its own shard**, yet:

1. Shard A decrements successfully.
2. Shard B disconnects or rejects the operation.
3. The system now has one applied change and one unapplied change.

**There is no cross-shard atomicity** just because both commands are individual Redis commands. If this is a strict invariant (such as never overselling), it must be enforced at the **authoritative Inventory source**, not across two separate cache copies.

```mermaid
flowchart LR
    A[Application] --> S1[Shard 1: stock A]
    A --> S2[Shard 2: stock B]
    S1 --> R1[DECRBY succeeded]
    S2 --> R2[Timeout / error]
    R1 --> X{Did business op complete atomically?}
    R2 --> X
    X --> N[No: state partially modified]
```

The core takeaway of this lesson: **atomicity only has meaning when you state the exact resource boundary protected**. "Atomic per key," "atomic within one Redis server," "atomic within one hash slot," and "atomic for a business transaction" are distinct claims.

## 2. First, align on four distinct properties

| Concept | Question | Example / limitation |
| --- | --- | --- |
| **Atomicity** | Within what scope are side effects treated as a single indivisible operation? | `INCR` on one key executes as one indivisible step on a Redis primary |
| **Isolation / ordering** | How can other clients observe interleaved operations? | A Lua script runs without other commands interleaving on that Redis server |
| **Durability** | Do acknowledged changes survive crashes/failovers? | Depends on persistence/replication and system configuration |
| **Business consistency** | Are application invariants like "no negative stock" or "accurate checkout price" preserved? | Requires rules at the authoritative source; cache atomicity alone is insufficient |

An `INCR cache:views:42` command may be atomic on the Redis instance holding the key, yet **does not prove** the view count survives every failure or that users won't read an older count from a replica.

A Redis script may run atomically in the sense of **preventing other Redis commands from interleaving while running**, yet Redis **does not automatically roll back earlier writes made by the script if a runtime error occurs later in the script**. Do not assume Lua scripts have SQL-style transaction rollback semantics.

### Boundary summary table

| Operation | Typical effective boundary | Does NOT guarantee |
| --- | --- | --- |
| Single-key command on Redis primary | That key on its owning node | Transactional sync with SQL database |
| Multiple commands in a Lua script on one Redis node | Keys validly accessible on that node/script, un-interleaved during execution | SQL-style rollback or cross-shard atomicity |
| `MULTI/EXEC` on one Redis instance | Command sequence inside that Redis transaction | Rolling back prior commands on runtime error |
| Multiple keys in one Redis Cluster slot | That hash slot and the node owning it at execution time | Simultaneous atomicity across other slots |
| Two Redis commands across two shards | Two independent execution points | "All-or-nothing" |
| Database `@Transactional` over one compatible datasource | DB resources coordinated by the transaction manager | Redis/Caffeine committing/rolling back in lockstep |
| Caffeine `compute` in one JVM | Entry/map in that process | Protecting copies in other JVMs |

## 3. On a single Redis instance: atomic commands, scripts, and transactions

Redis generally executes commands sequentially on its main command thread. Single commands on one instance, for example:

```redis
INCR rate-limit:tenant-9:count
SET cache:product:42 "<serialized-value>" EX 120
SET lock:product:42 "<owner-token>" NX PX 5000
```

Each command has its own server-side atomic semantics. `SET ... NX PX` can **set value and expiry** as a single command, avoiding separate `SETNX` + `EXPIRE` calls where a process crash in between could leave a lock without a TTL.

### 3.1. Why aren't two back-to-back commands enough?

Suppose an application wants to "increment counter only if below 100":

```text
current = GET counter
if current < 100:
    INCR counter
```

Two requests can both see 99 and both increment to 101. `INCR` by itself is still atomic; **the GET–check–INCR sequence is not atomic**.

You can solve this using a Lua script or a `WATCH`/retry transaction **within the same Redis instance/hash slot**:

```lua
-- KEYS[1] = counter
-- ARGV[1] = limit, e.g. 100
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local limit = tonumber(ARGV[1])
if not limit or limit < 0 then
    return redis.error_reply("INVALID_LIMIT")
end
if current >= limit then
    return 0
end
return redis.call("INCR", KEYS[1])
```

Within a single Redis server permitted to touch that key, the script **reads, checks, and increments** without other clients interleaving commands. Still, return values and durability depend on Redis config and failover scenarios. If the counter enforces a critical business invariant, consider the proper authoritative source.

### 3.2. `MULTI/EXEC` is not a SQL transaction

```redis
MULTI
SET product:42:summary "<new-summary>"
SET product:42:version "18"
EXEC
```

On one Redis instance, `MULTI/EXEC` executes queued commands sequentially without other clients interleaving. However, if **one command fails at runtime**, Redis does not provide automatic SQL-style rollback for earlier commands that succeeded in the same transaction. Inspect each command's result and design so partial failure does not corrupt business state.

`WATCH` provides **optimistic concurrency**: if a watched key changes before `EXEC`, the transaction aborts; the client must handle conflicts and perform bounded retries. `WATCH` **does not turn operations into transactions across multiple Redis shards**.

### 3.3. Lua scripts and Redis Functions also have boundaries

Lua/Redis Functions group check-and-write logic on the server, yet:

- Never expect a script on node A to read/modify a key living on node B in Redis Cluster.
- Long-running scripts block other commands on that node during execution; bound CPU time and key counts.
- Runtime errors must not be assumed to roll back prior writes automatically.
- A client timeout calling a script **does not prove the script didn't run**; if retrying, operations must be idempotent or carry operation IDs/versions.

## 4. Redis Cluster shards by hash slot

Redis Cluster maps keys into **16,384 hash slots**. Each slot has an owning node at a given moment; slots are distributed across primaries. Clients normally route commands by key slot. When a cluster has multiple shards, two similarly named keys **do not necessarily share a slot**.

Example:

```redis
CLUSTER KEYSLOT price:t9:42
CLUSTER KEYSLOT product:t9:42
```

These commands inspect assigned slots. **Never assume** two keys share a slot just because they share a tenant or product ID.

### Hash tags group related keys intentionally

Redis Cluster uses the substring between valid curly braces `{...}` as input to slot hashing when a key carries a hash tag:

```text
price:{t9:product42}:value
price:{t9:product42}:version
price:{t9:product42}:lock
```

These keys share tag `t9:product42`, so they map to **the same hash slot**.

```redis
CLUSTER KEYSLOT price:{t9:product42}:value
CLUSTER KEYSLOT price:{t9:product42}:version
CLUSTER KEYSLOT price:{t9:product42}:lock
```

This is a key technique when performing **multi-key** operations such as Lua scripts or `MULTI/EXEC` in Redis Cluster. Never confuse "same name prefix" with "same slot."

### Same node and same slot are not the same concept

Two different slots can temporarily live on **the same Redis primary**. Nevertheless, in Redis Cluster, multi-key commands enforce **same-slot** routing/validation rules—not "both slots happen to be on the same node today." Designs relying on current node co-location will break when the cluster rebalances.

Hence **the hash slot is the critical unit for atomic multi-key operations in cluster mode**, not a node's IP address.

## 5. Multi-key command limits in Redis Cluster

| Command group / mechanism | Example | Condition in Redis Cluster |
| --- | --- | --- |
| Single key | `GET k`, `SET k v`, `INCR k` | Routes to node owning `k`'s slot |
| Multi-key command | `MGET k1 k2`, `MSET k1 v1 k2 v2` | Keys must share **the same slot** for supported atomic multi-key commands |
| Redis transaction | `MULTI ... EXEC` over multiple keys | Participating keys must follow **same-slot** rules |
| Lua script / Function | Read version and write value | Access only keys valid within slot/node scope; **no cross-shard scripts** |
| Multi-key `WATCH` | Check changes then `EXEC` | Limited to compatible keys/slots, not a cross-shard commit |
| App-issued separate commands | `SET kA` then `SET kB` on different shards | Can partially succeed; application must handle |

The error **`CROSSSLOT Keys in request don't hash to the same slot`** signals that a client passed incompatible keys to a multi-key operation. Never "fix" it by splitting into **two separate commands** and still claiming the result is atomic.

Some clients automatically split `MGET` into per-shard commands and merge results. That improves convenience, yet **does not create an atomic snapshot across all keys**. If an update happens between two GETs, the combined response can mix versions from different points in time.

## 6. An atomic script for value + version when both keys share a slot

Suppose a product projection has:

```text
catalog:{t9:product42}:version    -> "18"
catalog:{t9:product42}:payload    -> "<serialized value v18>"
```

We want to write the payload only if `incomingVersion` is not lower than the **version floor** held in Redis. Both keys share a hash tag, and the script runs on the shard owning that slot.

```lua
-- KEYS[1] = catalog:{t9:product42}:version
-- KEYS[2] = catalog:{t9:product42}:payload
-- ARGV[1] = incoming sourceVersion (integer string)
-- ARGV[2] = serialized payload, same version
-- ARGV[3] = payload TTL milliseconds

local incoming = tonumber(ARGV[1])
local ttlMs = tonumber(ARGV[3])
if not incoming or not ttlMs or ttlMs <= 0 then
    return redis.error_reply("INVALID_ARGUMENT")
end

local stored = redis.call("GET", KEYS[1])
if not stored then
    -- Do not treat a missing version floor as version 0:
    -- recover trusted baseline from source / outbox.
    return -2
end

local minimum = tonumber(stored)
if not minimum then
    return redis.error_reply("INVALID_VERSION_FLOOR")
end
if incoming < minimum then
    return 0  -- stale candidate
end

-- Assumes one version uniquely identifies one valid payload
-- and arguments passed type/TTL validation beforehand.
redis.call("SET", KEYS[2], ARGV[2], "PX", ttlMs)
redis.call("SET", KEYS[1], ARGV[1])
return 1
```

**Practical meaning:**

- When the version floor is 19, a slow loader carrying v18 is **rejected**.
- A retry with the same version and equivalent payload can be accepted under idempotency assumptions.
- `GET floor → compare → write payload and floor` executes within one script without other Redis commands interleaving on that shard.
- The script does not ask the database whether version 19 actually committed. **Publishing version floors from the authoritative source** requires a separate mechanism.
- If the marker was lost to eviction, failover, or restore while an old payload remained, treating a missing marker as version 0 is dangerous; the example **rejects when the floor is missing**.

This Lua snippet is an **illustrative Redis-scoped atomicity pattern**, not a complete production solution. The `version` marker has no TTL in this example; you need retention, cleanup, and recovery policies protecting against delayed writers. Infinite marker lifetimes can cause unbounded cardinality. Expiring markers sooner than stale workers can still write lets stale values return. Marker lifecycle management must be part of the design, not an afterthought.

**Critical limitation:** even a correct script on a Redis primary **does not form an atomic transaction with the origin database**, and Redis replication/failover can lose recently written state depending on configuration. Reconcile against the authoritative source per consistency requirements.

### Why not compare versions in Java and then `SET`?

```text
GET version -> returns 18
If incoming >= 18:
    SET payload
    SET version
```

Another worker can raise the version to 19 **between the first worker's commands**. The final state can become v18 payload with marker 18 or a mixed state. To enforce versioned check-and-write, the check must run **atomically at the write target**, not via an `if` in the client.

## 7. When keys span two slots: the trap of "splitting it so it runs"

Suppose a shopping cart projection holds:

```text
cart:{tenant9:cart77}:items
inventory:{tenant9:sku42}:available
```

Two different hash tags. Business rule: allow adding an item to the cart only if stock remains, and decrement available stock.

If the application:

1. Sends `DECR inventory...` to the Inventory shard.
2. Sends `HSET cart...` to the Cart shard.
3. Replies success.

then step 1 can succeed while step 2 times out. Putting both keys in one Lua script **is impossible** across slots; splitting into two Lua scripts still yields two independent side effects.

**This is not just a Redis performance issue:** it is a business invariant. Cart caches are usually copies; inventory reservation must be coordinated by **authoritative Inventory** or an explicit saga/reservation model.

```mermaid
sequenceDiagram
    participant A as Checkout service
    participant S1 as Redis shard Inventory
    participant S2 as Redis shard Cart
    participant DB as Inventory source
    A->>S1: DECRBY stock key
    S1-->>A: OK
    A->>S2: Update cart key
    Note over S2: Timeout
    A-->>A: Two shards do not roll back together
    A->>DB: Verify / execute business rule at origin
```

### Beware of "compensations"

One workaround is sending `INCR` to restore stock if the cart update fails. Yet the compensation **can also fail or be retried repeatedly**, and another worker can interleave. Writing manual rollback code does not equal an atomic transaction.

If using a **saga**, you need operation IDs, per-step state, timeouts, idempotent retries, compensation handling, and reconciliation. For real inventory, using reservations/transactions at the origin is usually far better than treating Redis cache as the main inventory ledger.

## 8. Hash tags solve one scope, while creating partitioning trade-offs

One way to run multiple keys in one script is forcing them into one tag:

```text
product:{t9:42}:detail
product:{t9:42}:price
product:{t9:42}:version
```

This makes sense when **the related key group is small, per-group ops are bounded, and multi-key atomicity is genuinely needed**.

**Avoid** putting an entire tenant under one shared tag like:

```text
product:{tenant-9}:42
product:{tenant-9}:43
product:{tenant-9}:44
... millions of products in same tenant
```

All keys with tag `tenant-9` then land in **a single slot**, which can cause:

- One shard overloading on CPU/network/memory.
- Inability to use multiple shards to serve a large tenant.
- Painful rebalancing when moving a giant slot.
- Zero distribution benefit when hot keys/queries concentrate in one slot.

**Rule:** co-locate only keys that truly need joint operations; tag by **entity or small partition unit** instead of cramming an entire app into one slot. Adding tags does not make Redis Cluster support transactions across different tags.

### When co-location is not possible

If an invariant spans thousands of keys across products/tenants, forcing everything into one hash tag is rarely a good design. Instead:

1. Move the invariant into **an appropriately scoped origin aggregate/transaction**.
2. Treat the cache as an asynchronously updated versioned **projection**, not a commit store.
3. For consistent multi-key reads, use an origin-issued **snapshot/version token** or consistent materialized view.
4. If business workflows genuinely span multiple authoritative sources, design business-layer sagas/protocols instead of chaining cache commands.

## 9. Slot ownership changes, MOVED/ASK, and retries

Redis Cluster can **reshard/rebalance**: a slot moves from one primary to another. Cluster-aware clients handle routing directives like `MOVED` and `ASK` per protocol.

Things to watch:

- A command may need re-sending/re-routing as topology shifts.
- A multi-key operation can hit transient errors while keys/slots migrate; never assume every retry had zero prior effect.
- **Ambiguous timeouts:** Redis may have executed the command while the client lost the ACK. Retrying `INCR` can increment twice.
- When operations have non-idempotent business side effects, use an **idempotency key or version** at the write target.
- Circuit breakers, retry budgets, backoff, and concurrency caps must protect shards during topology shifts.

**Never lose semantics through blind retries.** Pure `GET`s are easier to retry; for `DECRBY`, `INCR`, value updates, or job completion flags, you must determine whether the operation already ran.

## 10. Redis replication and failover: atomic does not mean durable

Even for **one key in one slot**, a Redis Cluster primary can acknowledge a write before replicas catch up. Standard Redis replication is **asynchronous**; failover can promote a replica missing recently ACKed writes.

Example:

```text
T1: primary P writes version floor 19, returns OK
T2: replica R still has floor 18
T3: P fails before R receives write 19
T4: R becomes primary
T5: old worker v18 may be accepted if floor 19 was lost
```

Thus a Lua script properly checking `incomingVersion >= floor` on P **does not prove the floor survives all failovers**. Guarantees to examine include:

- Persistence (RDB/AOF and fsync config), replication, and primary election/promotion rules.
- Potential loss of recently ACKed writes under your failure model.
- Location of the **authoritative source** and how floors/generations recover after Redis data loss.
- How to **fail closed or bypass cache** when fresh version proof is missing.

Redis has `WAIT` to wait for replica acknowledgments per command semantics, yet **it does not turn the system into a linearizable, crash-proof store or an atomic SQL transaction**. Before relying on any replication acknowledgment for business correctness, verify the configuration's actual guarantees and durability needs.

### Reading from replicas also has limits

If the app reads Redis replicas to offload primaries, replicas can lag behind primary writes. One request can see v19 on the primary, then v18 on a replica. To enforce **monotonic reads/read-your-writes**, use minimum version/snapshot tokens, pick fresh-enough sources, or use controlled fallbacks; **an atomic primary write does not make all replicas immediately up to date**.

## 11. Distributed locks do not turn multi-shard work into a transaction

A distributed lock like:

```redis
SET lock:{t9:sku42} "<random-owner>" NX PX 5000
```

can limit competing workers on one resource. However:

- **TTL expiration does not kill an old worker** stuck in a GC pause; it can keep writing.
- A lock on one shard **does not force commands on other shards into one transaction**.
- Failover/replication of the lock store can affect ownership guarantees.
- Checking `GET lock` in Java and then writing DB/Redis still races between check and use.
- Locks cut duplicate work on cache misses, without protecting data versions by themselves.

To stop **stale writers**, use source versions/CAS or **ordered fencing tokens checked atomically at the side-effect target**. A random owner token only makes lock release safe—it cannot order holders.

Distributed locks aid coordination, not proof that "all shards committed or rolled back together."

## 12. Local Caffeine and Spring Cache: app-tier atomicity also has boundaries

### 12.1. Caffeine inside each JVM

Caffeine supports thread-safe operations within a process. Updating via `cache.asMap().compute(key, ...)` can coordinate contention on **the entry inside that JVM**. Yet if an API has three instances A, B, and C:

```text
A: Caffeine product42 = v19
B: Caffeine product42 = v18
C: Caffeine product42 = v19
Redis L2: product42 = v19
```

An atomic `compute` on B **neither reads nor locks** caches on A, C, or Redis. Deleting Redis L2 does not auto-delete B's Caffeine L1. Multi-instance consistency requires contractual **invalidation, versions/generations, TTLs, and reconciliation**.

### 12.2. Spring Cache annotations

```java
@Cacheable(
    cacheNames = "productDetail",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView findProduct(String tenantId, long productId) {
    return repository.findProduct(tenantId, productId);
}
```

In Spring, `sync = true` asks the provider to synchronize value computation for concurrent calls **on the same key within the cache provider's capability**. It **does not guarantee cluster-wide single-flight across Redis Cluster or multiple JVMs**, nor does it create an atomic transaction across keys, caches, or databases.

Likewise, `@CachePut`, `@CacheEvict`, and `@Transactional` do not turn **SQL commit + Redis + Caffeine** into a cross-system transaction. Advice ordering, transaction synchronization, and post-commit emission must be verified against the app's configuration.

If the app uses Redis Cluster with Spring Data Redis, hash slots, connections, serializers, replica lag, and retries all still apply; the abstraction simplifies API calls **without expanding the provider's atomicity**.

## 13. Database transaction boundaries and post-commit cache updates

In most business services, **a database or dedicated domain service** is the source of truth for products, prices, inventory, or permissions. Caches are rebuildable copies.

Practical pattern:

```mermaid
sequenceDiagram
    participant W as Write API
    participant DB as Origin DB + outbox
    participant P as Publisher
    participant C as Consumer
    participant R as Redis Cluster
    participant L as Caffeine instances
    W->>DB: BEGIN; UPDATE + INSERT outbox
    DB-->>W: COMMIT succeeded
    P->>DB: Fetch committed outbox
    P->>C: Publish ProductChanged(version=19)
    C->>R: Evict / update cache per key-slot
    C->>L: Notify / reconcile L1
```

**Why use an outbox?**

If the DB commits and the app crashes before emitting invalidation, an in-memory callback is lost. Writing event intent to an outbox **inside the same origin transaction** lets publishers resume after restarts.

Still:

1. Outbox durably records **notification intent**; it does not make every Redis shard update at the exact commit instant.
2. Events can arrive duplicated or out of order; consumers need idempotency or version guards.
3. One event affecting keys across **multiple slots** can still apply **partially**.
4. Caffeine L1 can miss notifications; keep TTLs, reconnect reconciliation, or version/generation sources.
5. Readers loading old values can `PUT` after eviction; guard against **stale refill races**.

If a copy may be stale by at most N seconds, measure **commit → read-path invalidation lag**, not merely published outbox counts. For decisions forbidding staleness, **read/write the authoritative source with guarantees**.

## 14. Cross-shard business invariants: three design directions

| Approach | When suitable | Limits to know |
| --- | --- | --- |
| **Put operation in one origin aggregate/transaction** | Inventory, balances, checkout prices, strict quotas | Origin load/locking may be high; design transactions and scaling properly |
| **Co-locate a small key group into one Redis slot** | Auxiliary cache state with multi-key logic allowed on one slot | Can create hotspots; still not transactional with origin |
| **Saga/reservation + compensation + reconciliation** | Workflows genuinely spanning services with no shared DB transaction | Intermediate states exist; compensation and retries are not instant |

### 14.1. Database transactions / conditional updates

For example, inventory decrement must verify remaining stock:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :quantity;
```

This conditional update runs inside the **Inventory database** transaction under actual isolation/locking semantics; inspect affected row count to confirm reservation succeeded. If business rules must reserve across **multiple warehouses in one transaction**, put required updates into an appropriate origin transaction or build an explicit reservation workflow. Never use two Redis counters on two shards as proof of a committed inventory transaction.

### 14.2. Placing multiple keys in the same slot

When keeping **two fields of one projection cache** aligned, a per-product hash tag can fit:

```text
product:{t9:42}:summary
product:{t9:42}:metadata
product:{t9:42}:version
```

Same-slot Lua/scripts can then manage logical updates inside Redis. Yet pricing updates in the database still face a **window between origin commit and Redis update**, and local L1 keys can still be stale.

### 14.3. Sagas for multi-system workflows

Sagas can use **reserve → confirm → release on failure** with operation IDs and durable state. You must accept **intermediate states**, longer recovery, and accurately executed compensations; a saga itself **is not an instant atomic commit** across shards.

## 15. Handling cache keys, versions, and generations in distributed systems

To avoid races when the origin changes:

```text
cacheKey:
  product:v3:tenant9:locale-vi:id-42:g19

cacheEnvelope:
  value
  sourceVersion = 18
  sourceLoadedAt
  hardExpiresAt
  schemaVersion
  namespaceGeneration
```

Three version types have distinct meanings:

- **SourceVersion:** version of committed data, typically incremented per aggregate.
- **NamespaceGeneration:** key generation used by readers, switched when retiring a group of copies.
- **SchemaVersion:** key/value format, supporting deployment compatibility.

A `sourceVersion` of 18 does not imply generation 19; never mix numbers from separate domains to infer freshness. When Redis Cluster handles multi-key updates, version floors and payloads updated together in a script must **co-locate** in the same slot, while the origin version still requires an **authoritative owner**.

### Stale refills still happen even after a proper DEL

```text
Reader R: reads source v18 --------> pauses before SET
Writer W:                 COMMIT v19 -> DEL cache key
Reader R:                                     SET v18
```

Solutions by guarantee level include version floors/tombstones, generation keys, conditional CAS, or appropriate origin checks. **Comparing only against the current value** fails once the key has been deleted and no version remains to compare against.

## 16. Resilience when only a single shard fails

Redis Cluster distributes data and load, yet can suffer localized failures:

| Scenario | What can happen | Application policy |
| --- | --- | --- |
| Shard holding key A times out | A fails to read/write while key B on another shard works | Bounded fallback; never assume whole system committed |
| Two commands sent to two shards, second fails | First command may have applied | Track per-step state, idempotent retries/reconciliation |
| Redis failover loses latest version floor | A stale writer may get accepted | Recover floor from origin; fail closed if unverifiable |
| Replica lag | Reader gets older version than previously seen | Version watermarks, read fresh-enough primary/origin if needed |
| Resharding, `MOVED`/`ASK` | Client must re-route; requests may retry | Cluster-aware client, backoff, handle ambiguous outcomes |
| One hot slot | p99 climbs while other slots sit idle | Analyze hash tags, L1 near-caches, load distribution, key design |
| Redis out of memory | Keys evicted, writes may fail per policy | TTL, eviction, admission, backpressure; never treat Redis as a ledger |
| One JVM has stale Caffeine | L1 hits despite fresh Redis | Invalidation fan-out, TTL, version/generation, reconciliation |

When Redis is unavailable, the app can bypass cache to read the origin **only if the contract allows** and with concurrency limits. For permissions, inventory, and transactions, never use an unverified copy to mask an origin failure.

## 17. Spring/Java example invoking a same-slot script

The snippet below shows how an app sends **two keys sharing a hash tag** to a Redis script. Domain/repository classes, serializers, and origin-based version floor initialization are omitted; the example focuses on **how slot scope is constrained**.

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class VersionedCacheWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    public VersionedCacheWriter(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setResultType(Long.class);
        this.script.setScriptText("""
            local incoming = tonumber(ARGV[1])
            local ttl = tonumber(ARGV[3])
            if not incoming or not ttl or ttl <= 0 then
                return redis.error_reply('INVALID_ARGUMENT')
            end
            local stored = redis.call('GET', KEYS[1])
            if not stored then return -2 end
            local floor = tonumber(stored)
            if not floor then
                return redis.error_reply('INVALID_FLOOR')
            end
            if incoming < floor then return 0 end
            redis.call('SET', KEYS[2], ARGV[2], 'PX', ttl)
            redis.call('SET', KEYS[1], ARGV[1])
            return 1
            """);
    }

    // serializedPayload has been produced consistently by the app's serializer.
    public long putIfNotOlder(
            String tenantId, long productId,
            long sourceVersion, String serializedPayload,
            long ttlMillis) {
        if (sourceVersion < 0 || ttlMillis <= 0) {
            throw new IllegalArgumentException("Bad version or TTL");
        }
        String tag = "{" + tenantId + ":product" + productId + "}";
        String prefix = "catalog:" + tag + ":";

        Long result = redis.execute(
            script,
            List.of(prefix + "version", prefix + "payload"),
            Long.toString(sourceVersion),
            serializedPayload,
            Long.toString(ttlMillis));

        if (result == null) {
            throw new IllegalStateException("Unknown Redis result");
        }
        return result; // 1: written; 0: stale; -2: missing version floor
    }
}
```

**Limitations of this snippet:**

1. `StringRedisTemplate` assumes payloads are **serialized strings**; production must ensure proper encoding/escaping and schema versioning. Never put sensitive data in keys.
2. `tenantId` must be validated/canonicalized so clients cannot craft arbitrary keys/hash tags that mix tenants or skew slots.
3. The script operates on **two same-slot Redis keys** only; it does not update the database or Caffeine L1 in the same transaction.
4. The `version` marker **must be initialized/recovered from the authoritative source**; when missing, the code returns `-2` instead of writing blindly. Initial marker creation must also handle races.
5. Allowing writes of the same version works only if a version uniquely determines **the same valid content**. If payloads can differ under the same version, stricter rules are needed.
6. A client timeout does not mean the script didn't run; retry via versions/idempotency and reconcile when necessary.
7. In Redis Cluster, never expand `List.of(...)` to keys with different hash tags expecting the script to work.
8. If the origin committed v19 while the outbox has not updated Redis's floor yet, the script can still accept v18 during the lag window; use freshness contracts or origin reads for critical decisions.

This is a lesson on **atomicity boundaries**, not a default recommendation to use Redis scripts to maintain price/inventory invariants.

## 18. Testing the exact atomicity boundaries

Never test only when all keys sit on one node with zero errors. A valuable test suite covers:

| Test | Setup | What to verify |
| --- | --- | --- |
| **Single-key atomic** | Concurrent clients `INCR` same key | No lost updates on a healthy Redis instance |
| **GET + INCR race** | Two workers both read counter 99 | Two separate client commands can exceed quota |
| **Lua same slot** | Version and payload share `{t9:42}` | Script compares version and writes without interleaving on shard |
| **CROSSSLOT** | `MGET` or script uses two different hash tags | Does not silently fabricate cross-shard transactions |
| **MULTI runtime error** | One command inside `EXEC` errors at runtime | Never assumes prior commands rolled back |
| **Split two shards** | Command A succeeds, command B times out | Partial state occurs; repair policy is explicit |
| **Resharding** | Move slot under client load | Clients handle redirects/retries without duplicating side effects |
| **Replica lag** | Primary has v19, replica still v18 | High-version read path rejects v18 |
| **Failover** | Primary ACKs floor 19 then fails over to older replica | Floor detected/recovered; old writers rejected |
| **Stale refill** | R loads v18, W commits v19/evicts, R puts v18 | Version/generation guard enforces contract |
| **Multi-instance Caffeine** | A v19, B v18, Redis v19 | Never conflate local atomicity with cluster consistency |
| **Business invariant** | Two warehouses on two shards, step 2 fails | Origin preserves invariant without relying on cache |
| **Retry timeout** | Script executed, yet client lost reply | Retries do not re-apply side effects uncontrollably |
| **Hot hash tag** | Many tenant keys share one tag | Detects skewed shard CPU/QPS/latency |
| **Cache pressure** | Marker/version or payload evicted | Does not accept stale writes because floor vanished |
| **Cache stampede** | 2,000 concurrent misses on shard failover | Origin load/workers and p99 stay within budget |

### Timeline test for backward writes

```text
Given:
    Redis version floor = 18
    payload = data v18
    Reader R starts loading v18 and pauses before put
When:
    Writer W commits source v19
    Invalidation consumer publishes version floor = 19
    Reader R resumes and calls versioned PUT v18
Then:
    Redis script must return 0 (stale)
    v18 payload is not resurrected as fresh
    consumer/read path has recovery policy if floor is lost
```

Another test must deliberately split two keys onto **two different slots**: verify the implementation does not silently degrade from an atomic script into two separate `SET`s while still reporting "transaction succeeded."

## 19. Per-shard metrics and alerts

| Metric | What to observe |
| --- | --- |
| `redis_commands_by_node` / `qps_by_shard` | Which shard is taking the bulk of load? |
| `redis_command_latency_p95/p99` per node | Are Lua scripts/hot slots raising tail latency? |
| `cluster_slot_migration_events` | Does resharding correlate with errors/retries? |
| `moved_ask_redirect_rate` | Are clients using stale topology or hitting migrations? |
| `crossslot_rejections` | Is the app issuing multi-key commands across mismatched slots? |
| `script_failures_by_reason` | Invalid keys/TTL/schema/Redis errors? |
| `redis_timeout_unknown_result` | Commands with ambiguous outcomes needing reconciliation? |
| `version_floor_missing/recovered` | Markers lost/evicted or needing recovery? |
| `stale_write_rejected_total` | How many stale candidates are guards blocking? |
| `stale_write_committed_total` via audit/sampling | Did any backward writes slip through? |
| `replica_offset_lag` / `replica_read_staleness` | Are replica reads causing version regressions? |
| `redis_evicted_keys`, `memory_used_by_node` | Per-shard capacity and eviction impact |
| `outbox_backlog_age` / `invalidation_lag` | How long from origin commit until copies converge? |
| `l1_l2_version_mismatch` | Are local Caffeine and shared Redis diverging? |
| `origin_qps` / `api_latency_p95/p99` | Are Redis errors/retries pushing load to origin and slowing clients? |

**Never judge by a single metric.** A very fast script response does not mean it guarantees cross-node transactions. A high cache hit ratio does not prove returned versions are right. A low `evicted_keys` counter does not prove version markers survived failover.

Per-node/shard metrics should use bounded-cardinality labels—never put **unbounded cache keys, `productId`, or `tenantId`** as labels. When investigating individual keys, use sampled traces/logs while protecting sensitive data.

## 20. Practice exercise: migrating a system to Redis Cluster

A Product API previously used a single Redis instance and is migrating to a **3-primary** Redis Cluster with replicas. The API runs **6 Spring instances**, each with Caffeine L1. Redis L2 caches product summaries, display prices, cache refresh tokens, and version metadata. The Catalog/Pricing DB is the source of truth.

After migration:

- Team A uses `MGET` to fetch `product:t9:42` and `price:t9:42`.
- Team B uses Lua to read `version` and write `payload` for the same product.
- Team C uses `@Transactional` to update the DB and then calls `@CacheEvict`.
- A periodic job computes total cart value across multiple products on multiple shards.
- Redis Cluster occasionally reshards, and one replica lags behind its primary.

**Tasks:**

1. Explain why `MGET product:t9:42 price:t9:42` can hit `CROSSSLOT`. Rename keys for **the same product** to share a hash tag, and explain the risk of using one tag for an **entire tenant**.
2. Write a `CLUSTER KEYSLOT` example proving both keys share a slot. Contrast **same hash slot** with **same Redis node at one point in time**.
3. For Team B's Lua script, state the requirement for atomic version check and payload update **on the shard**. Why isn't `GET` in Java followed by `SET` enough?
4. If the version floor is lost after failover while an old payload remains, should the floor default to 0? Propose recovery from the authoritative source.
5. With `@Transactional` on the DB and `@CacheEvict` on Redis, which commit/rollback is protected? Why is outbox/CDC needed when lost invalidations are unacceptable?
6. If Team C updates 4 keys across **3 shards**, and the outbox event succeeds on shard 1 while shard 2 fails, what state must be recorded/retried? Is there a default Redis Cluster transaction spanning all three shards?
7. For the cart-total job, why doesn't reading multiple keys across shards **create a consistent price snapshot**? Propose pricing quote/snapshot tokens or computing at the authoritative source.
8. If a client times out after Redis `INCR` when Redis already ran it, what is the retry risk? Propose operation idempotency where needed.
9. When a read replica returns v18 after a client already saw v19, what guarantee is broken? How should `minimumVersion` or read routing work?
10. Design tests and metrics for `CROSSSLOT`, redirects/retries, shard hotspots, script errors, missing floors, stale refills, outbox lag, and p99.
11. With 6 Caffeine instances, is Redis invalidating v18 enough to make all L1s stop serving v18? Describe fan-out or version/generation reconciliation.

**Hint:** Never solve an operation requiring multi-shard atomicity with two independent Redis commands and call it a "transaction." Co-locating small key groups needing joint operations can help, yet checkout prices, inventory, and multi-product consistency must rely on the origin or contract-compliant snapshots.

## 21. Pre-deployment checklist

- [ ] Stated the exact **unit of atomicity**: single key, one Redis instance, hash slot, database transaction, or business workflow.
- [ ] Never confuse atomicity with durability, replication, freshness, or linearizability.
- [ ] Keys in Lua/`MULTI`/`MGET` follow Redis Cluster **same-slot** rules.
- [ ] Scoped hash tags to small groups; never crammed an entire tenant/app into one slot.
- [ ] Never treated two cross-shard commands as a "transaction" merely because they passed in tests.
- [ ] Scripts explicitly handle outcomes/errors; never assume runtime errors roll back like SQL.
- [ ] Cluster-aware client handles redirects, retry budgets, and ambiguous timeouts.
- [ ] Identified authoritative data sources for multi-key business invariants.
- [ ] Cache copies never serve as the commit source for checkout prices, inventory, balances, or critical permissions.
- [ ] Version markers/generations have a reliable recovery source; never reset backward on Redis failover/eviction.
- [ ] Event/loader cache writes use proper version/CAS; read-fill races after invalidation are tested.
- [ ] Outbox/CDC and idempotent consumer retries are designed if post-commit intent cannot be lost.
- [ ] Multi-instance Caffeine L1 and Redis L2 have separate invalidation/version strategies.
- [ ] Enforced per-node memory caps, TTL/eviction/admission, and cache-stampede protection.
- [ ] Tested `CROSSSLOT`, resharding, replica lag, failover, partial updates, script runtime errors, and client timeouts.
- [ ] Monitored per-node QPS/p99, redirects, script rejections, version mismatches, origin QPS, and invalidation lag.

## Conclusion

**Atomicity in distributed caching always has a boundary.** A command, script, or Redis transaction can execute safely within a single Redis instance or matching **hash slot**, yet never automatically forms an atomic transaction across multiple shards, multiple Caffeine JVMs, or between Redis and a database. Redis Cluster distributes keys by slot; hash tags let you co-locate keys that must operate together at the cost of hotspot and scaling trade-offs. Replication, failover, and timeouts further introduce durability, versioning, and retry challenges. To cut latency and origin load with caches without breaking business invariants, keep critical transactions at the **authoritative source**, use versions/CAS/outboxes and reconciliation for copies, and test failures per shard while measuring both correctness and performance.
