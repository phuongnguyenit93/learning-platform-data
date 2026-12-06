# Redis as a Data Store and the Boundary with Caching

## 1. Problem Statement: Is Redis Only a Cache?

Redis is often introduced as a high-speed key–value system that primarily stores data in memory. Because of this, many people assume Redis is **just a cache**. That conclusion is incomplete: Redis also provides data structures, atomic update operations, TTL, persistence, replication, Streams, and cluster-based scaling. Redis can serve as the **primary state store** for certain business capabilities if the contract for data loss, durability, consistency, and recoverability allows it.

The distinction to make is not "whether data resides in RAM or on disk," but **who holds the authority to decide the true value** and **what happens when Redis no longer has the data**.

Consider two features of a Java e-commerce application:

- **Order detail cache:** MongoDB stores order `O-108` with status `PAID`. Redis holds a JSON copy to speed up `GET /orders/O-108`. If Redis loses the key, the application can read from MongoDB again.
- **User online status:** Redis stores a heartbeat with a TTL. If it expires and no new heartbeat arrives, the product may treat the user as *having no recent activity signal*. There does not necessarily have to be a MongoDB record holding the exact same online state.

In the first example, Redis is a **derived cache**, not an authoritative data source. In the second example, Redis can be the **source of ephemeral online state**, provided the product accepts uncertainty when heartbeats are lost, networks fail, or failovers occur.

This lesson belongs to the **Redis Storage** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines how Java applications access NoSQL document, key–value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, including driver selection, reads/writes, indexing, consistency, transactions, scaling, and failures. This lesson helps you:

1. Distinguish whether Redis is a **source of truth**, a **cache**, a **projection**, or an **ephemeral coordination layer**.
2. Design contracts for TTL, eviction, persistence, replication, failover, and acceptable data loss.
3. Choose the right Redis String, Hash, Set, Sorted Set, List, or Stream for each access pattern instead of forcing everything into a JSON string.
4. Practice in Java with Jedis: storing state with TTL, reading cache-aside from MongoDB, and handling cache failures.
5. Understand the atomicity of single commands, `MULTI/EXEC`, Lua scripts, and the limits when operations span multiple data stores.
6. Test scenarios involving lost cache, source data changes, Redis failover, TTL expiration, and full memory.

> **Foundational principle:** If Redis disappears, the first question is not "how fast can we restore Redis?" but **"which business capability loses truth, and which one merely slows down to rebuild a copy?"**

## 2. What Is Redis in the Data Access Model?

Redis is a **richly typed key–value** storage system that executes commands on the server and offers persistence/replication options. A key in Redis can hold a String, Hash, List, Set, Sorted Set, or other structure; Redis is not a BSON document database like MongoDB.

~~~mermaid
flowchart TD
    API["Java Application"]
    R["Redis\nkey → typed value"]
    M["MongoDB\ndocument source"]
    C["Cassandra\nwide-column projection"]
    G["Neo4j\ngraph projection"]
    API -->|"GET/SET/HGET/ZADD/..."| R
    API -->|"Document read/write"| M
    API -->|"CQL query"| C
    API -->|"Cypher query"| G
    M -.->|"Can produce cache / events"| R
~~~

Redis solves many different problems:

| Case | What data does Redis hold? | Appropriate role | Further questions to ask |
|---|---|---|---|
| Order cache | Copy of state from MongoDB | Derived cache | TTL, invalidation, stale read, rebuild |
| Online presence | Expiring heartbeat | Ephemeral state that can be authoritative | If key/network is lost, can the user be considered definitely offline? |
| Rate limiter | Time-window counter | Ephemeral coordination state | Fail-open/fail-closed, what is the risk of losing counters? |
| Daily leaderboard | Sorted Set of current scores | Primary store or projection, depending on score source | Can scores be recomputed from events? |
| Active shopping cart | Session-scoped Hash/JSON/String | Can be primary source **if durability contract is accepted** | How do data loss or delayed writes affect revenue? |
| Payment status | Copy for display | Usually **should not** be the sole arbiter | Who confirms money moved? Which ledger/transaction is needed? |
| Message delivery | Pub/Sub or Streams | Ephemeral fan-out or retained log | Are retention, ack, replay, dedup, and failover preservation needed? |

It is the **business contract**, not the name "Redis," that determines a key's role.

## 3. Boundaries Between Three Concepts: Authoritative, Cache, Projection

### 3.1. Authoritative Store

A store is **authoritative** when the application treats the state in that store as the valid deciding basis for the business logic. For example, if an endpoint's quota counter is stored only in Redis and cannot be accurately reconstructed from other data, Redis is the source of truth for that quota, even if the quota has a short TTL.

When Redis is authoritative, you must have answers for:

- After a successful write response, how many changes can be lost when a node crashes or fails over?
- Must a Redis failure halt the business operation or switch to another safe mechanism?
- Do replicas and persistence meet RPO/RTO?
- Are there backups, recovery, integrity checks, and reconciliation procedures?
- If a key is deleted, expires, or is evicted, is that **valid business behavior** or **unintended data loss**?

An authoritative key with a valid lifetime can still expire by TTL according to design. "Authoritative" **does not mean it must exist forever**; it means the state and its expiration behavior are treated as the truth for a specific feature.

### 3.2. Derived Cache

A cache holds data that can be **reconstructed from another authoritative source**. For example, the Redis key `order-summary:v2:TENANT-A:O-108` can be recreated by querying `commerce.orders` in MongoDB.

For a cache:

- A **cache miss** is normal, not missing business data.
- Deleting or evicting cache entries can be acceptable, as long as the system still retrieves the correct data from the source.
- The cache may lag; you must define when stale data is acceptable.
- A cache failure should not be treated as proof that the source data does not exist.
- Data correctness is still decided by MongoDB or another source store, not by the Redis copy.

### 3.3. Projection or Materialized View

A projection is a form of derived data **organized for a specific query pattern**. Examples include total orders per customer, daily ranking scores, or lists of recent orders. Redis can hold a projection using Sorted Sets/Hashes. If the projection is built from MongoDB events, operational requirements typically include checkpoints, idempotency, lag tracking, and rebuild capability.

**Cache and projection are not completely synonymous:** a cache usually holds read results that can expire flexibly; a projection can be a query structure actively maintained by an event consumer. Both can be non-authoritative.

### 3.4. Quick Decision Table

| Question | If answered "yes" | Design direction |
|---|---|---|
| If all Redis keys are lost, can everything be rebuilt from MongoDB/Cassandra/Neo4j or an event log? | Yes | Redis is most likely a cache/projection |
| Is Redis the only place recording a business decision? | Yes | Treat as authoritative store; design durability/backup/failure handling |
| Is the data valid for only seconds/minutes and is data loss acceptable? | Yes | Ephemeral authoritative Redis may be suitable |
| Does losing an acknowledged write cause double charging, lost orders, or wrong permissions? | Yes | Do not rely solely on default Redis; stronger guarantees are required |
| Do you need to query exact history months later? | Yes | Do not rely on short-TTL keys; design separate history/archival storage |
| Can the system keep working when Redis is temporarily unavailable? | Yes | Define fallback, load on source, and stale conditions |

## 4. How Redis Stores Data: Structure Determines the Access Pattern

Redis does not force you to store everything as a JSON String. Data types come with operations that execute directly on the server.

| Type | Representative commands | Suitable use cases | Risks to control |
|---|---|---|---|
| **String** | `GET`, `SET`, `INCR` | JSON cache, reference tokens, counters | Large strings, wrong type, non-idempotent counters |
| **Hash** | `HGET`, `HSET`, `HGETALL` | Small attributes of a cart/state | Unbounded hash, fragmented updates |
| **Set** | `SADD`, `SISMEMBER`, `SREM` | Membership, unordered ID sets | Overly large sets, scanning cost |
| **Sorted Set** | `ZADD`, `ZINCRBY`, `ZRANGE` | Leaderboards, score-based ranking | Floating-point scores, tie-breaking order, duplicate increments |
| **List** | `LPUSH`, `LPOP`, `LRANGE` | Simple queues/lists | No built-in durable ack/replay |
| **Stream** | `XADD`, `XREADGROUP`, `XACK` | Event streams, consumer groups | Requires retention, pending recovery, dedup, persistence |
| **Bitmap/HyperLogLog and specialized structures** | Type-dependent | Set tracking, cardinality estimation | Different accuracy and memory limits |

### 4.1. String: Cache or Numeric State

~~~redis
SET order-summary:v2:TENANT-A:O-108 "{\"status\":\"PAID\",\"version\":8}" EX 300
GET order-summary:v2:TENANT-A:O-108
TTL order-summary:v2:TENANT-A:O-108
~~~

`EX 300` sets a 300-second TTL for the **entire key**. It does not track older versions of the document. When source data is updated, the cache must be invalidated or adjusted according to the chosen consistency mechanism.

Counter example:

~~~redis
INCR rate:v1:TENANT-A:U-19:20261129
EXPIRE rate:v1:TENANT-A:U-19:20261129 86400
~~~

Two separate commands are not a single atomic unit: if the process dies after `INCR` but before `EXPIRE`, the key may lack the intended TTL. When an invariant requires "increment and set expiry" together, use an appropriate transaction/Lua script. Moreover, retrying `INCR` can increment twice; you must determine whether that is two valid attempts or a replayed request.

### 4.2. Hash: Storing Independently Editable Attributes

~~~redis
HSET cart:v1:TENANT-A:U-19 BOOK-01 2 PEN-02 1
HGET cart:v1:TENANT-A:U-19 BOOK-01
HGETALL cart:v1:TENANT-A:U-19
EXPIRE cart:v1:TENANT-A:U-19 604800
~~~

Hash is convenient for updating a single item without rewriting the entire JSON. However, `HGETALL` on a huge hash can return a very large amount of data; bound the item count, payload size, and numeric types in the service. The key's TTL applies to **the whole hash**. If the business requires per-item TTL, you must choose another model or a specialized feature verified for your Redis version.

### 4.3. Sorted Set: Score-Based Ranking

~~~redis
ZADD leaderboard:2026-11 10 user:19 20 user:21
ZINCRBY leaderboard:2026-11 5 user:19
ZREVRANGE leaderboard:2026-11 0 9 WITHSCORES
~~~

Redis maintains order by score for a Sorted Set. This is an example where Redis adds value beyond traditional caching: it performs ranking computation right inside the data model. However, `ZINCRBY` is not idempotent: a consumer receiving a duplicate "add 5 points" event may add it twice. If scores carry important business value, you need event IDs/dedup or a projection rebuildable from the source.

### 4.4. Streams Are Not Like Pub/Sub

**Pub/Sub** delivers messages to currently connected subscribers; it is not a durable queue for offline subscribers to come back and read every missed message.

**Redis Streams** store entries under a stream key, supporting replay from an ID and consumer groups/pending entries per Redis mechanics. Example:

~~~redis
XADD audit:short-lived * type LOGIN userId U-19
XGROUP CREATE audit:short-lived login-consumers 0 MKSTREAM
XREADGROUP GROUP login-consumers worker-1 COUNT 10 STREAMS audit:short-lived >
~~~

These are illustrative commands; `XGROUP CREATE` only needs to run once per group, and an already-existing group must be handled. Consumers must handle retries/pending entries, call `XACK` after performing the required side effects, and deduplicate by event ID. If a stream is trimmed with `XTRIM` or the key expires, deleted data cannot automatically be replayed. Streams remain subject to the configured Redis persistence, replication, and failover model.

## 5. TTL, Expiration, and Eviction: Same Key Loss, Different Reasons

### 5.1. TTL Is Part of the Lifecycle Contract

Redis supports key expiration via `EXPIRE`/`PEXPIRE` or expiry options on writes. Look at:

~~~redis
SET session:v1:U-19:SID-81 active EX 1800
TTL session:v1:U-19:SID-81
PTTL session:v1:U-19:SID-81
EXISTS session:v1:U-19:SID-81
~~~

Common return values of `TTL`:

| Value | Meaning |
|---|---|
| Non-negative integer | Remaining seconds as measured by the command |
| `-1` | Key exists but has no TTL |
| `-2` | Key does not exist |

With `PTTL`, the unit is milliseconds. Do not treat `TTL=-2` as proof that "the user explicitly logged out"; the key could have legitimately expired, been deleted, been evicted, not yet replicated to the node being read, or Redis may be experiencing an error/outage. You need a meaningful state contract, such as **active within the last N seconds**, rather than "definitely online."

### 5.2. Commands That Can Alter TTL

Several things to note:

- A plain `SET key value` **replaces the value and removes any existing TTL** unless preserving the TTL or setting a new expiry is explicitly requested. Use the appropriate options if needed.
- `INCR`/`HSET` updating the content of an existing key normally **does not reset the key's TTL**; if the key does not yet exist, neither automatically adds the desired expiry.
- `PERSIST key` removes the expiration time.
- The TTL of a Hash/List/Sorted Set fundamentally attaches to **the key**, not by default as separate per-element TTLs.

Expiration tests must examine exactly how keys are created, refreshed, and overwritten. For sessions/heartbeats, lock down whether the rule is **sliding expiration** or **absolute expiration**. Intentionally keeping "expires at most at 18:00" differs from extending by 30 minutes on every request.

### 5.3. Eviction Is Not Expiration

**Expiration** occurs because a key reached its configured expiration time. **Eviction** occurs when the `maxmemory-policy` and memory pressure allow Redis to remove keys to free RAM.

| Policy (examples) | Idea | Consequence |
|---|---|---|
| `noeviction` | Does not proactively evict due to memory when reaching the limit | Write commands may be rejected due to memory; does not mean storage is unlimited |
| `allkeys-lru` | May evict keys using approximate LRU across the entire keyspace | Keys without TTL can still be lost due to eviction |
| `allkeys-lfu` | May evict keys based on approximate access frequency | Requires understanding hot/cold workloads |
| `volatile-lru` | Chooses among keys that have an expiry | Keys without TTL are less subject to eviction under this policy, though writes can fail |
| `volatile-ttl` | Prioritizes keys with shorter remaining time among keys with an expiry | Does not guarantee removing specific keys according to business priority |

Specific policies depend on the Redis version/configuration. **If Redis stores a business truth that must not disappear, do not choose a policy that can evict that key** and then treat a cache miss as a valid result. Separate cache and authoritative workloads into distinct instances/clusters, or at minimum separate namespaces/quotas and operational strategies; a `maxmemory-policy` applies at instance scope, not as per-prefix protection by default.

## 6. Persistence: Redis Can Write to Disk, but "OK" Does Not Automatically Mean a Durable Commit

### 6.1. RDB Snapshot

Redis can write an **RDB snapshot** to save state at a point in time and recover on startup. Relying solely on snapshots means changes after the last snapshot may not have been written to a durable file when Redis crashes.

RDB is often suitable for point-in-time snapshots, backups, and relatively fast recovery proportional to data size, though potential data loss depends on snapshot schedules, copy mechanisms, I/O failures, and backup validity. Never deduce RPO from "RDB is enabled" without testing.

### 6.2. AOF Append-Only File

Redis supports **AOF** to record state-changing operations to a durable log according to a disk synchronization policy. Commonly cited settings:

| `appendfsync` | Idea | Trade-offs to understand |
|---|---|---|
| `always` | Requests fsync per policy closely aligned with each write command | Reduces certain data-loss windows but increases I/O and latency cost |
| `everysec` | Typically requests fsync on an approximately one-second cycle | Can lose the most recent changes on crash; not an exact one-second loss SLA under all failures |
| `no` | Lets the operating system decide when to sync | Less predictable data-loss window |

AOF rewrite reorganizes the log/persistence using Redis's mechanism; it does not replace verifying backups and restore capability. Both RDB and AOF require managing disk space, file permissions, appropriate encryption/backups, and error checks.

### 6.3. Replication and Failover

A Redis primary can send changes to replicas **asynchronously**. When the primary replies `OK`, a replica may not have received the latest command yet. If the primary fails and fails over to a lagging replica, a write acknowledged to the client **may no longer exist** on the new primary.

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant P as Redis primary
    participant R as Redis replica
    A->>P: SET cart:U-19 ...
    P-->>A: OK
    Note over P,R: Replica has not yet received the last write
    P-xR: Primary fails before replication completes
    Note over R: Replica is promoted
    A->>R: GET cart:U-19
    R-->>A: nil or stale version
~~~

The `WAIT` command can wait for a number of replicas to acknowledge receipt of prior writes, helping mitigate certain data-loss scenarios. However, **`WAIT` does not turn Redis into a consensus commit system with absolute linearizability/durability guarantees across every failover**. You must inspect persistence policies, topology, Redis Sentinel/Cluster, partition scenarios, and the product's RPO requirements.

### 6.4. RPO/RTO and Recovery Plan

If Redis is authoritative, explicitly define:

- **RPO:** maximum acceptable data loss during an incident.
- **RTO:** target time to restore service.
- **Backup/restore:** which datasets are backed up, restore testing schedule, and decryption capability.
- **Degraded mode:** reject writes, switch to read-only mode, or continue with explicitly accepted risk.
- **Reconciliation:** after failover/recovery, must state be recomputed from other events or verified against an external transaction log outside Redis?

An entertainment leaderboard feature may tolerate rebuilding a few minutes of scores from source events. A payment ledger must not accept losing a transaction just because Redis is fast.

## 7. Redis as Primary Source: Ephemeral Online Status Example

### 7.1. Define the Contract Instead of Overpromising

Suppose the product displays a "recently active" dot. The application receives periodic heartbeats and stores a key with a 60-second TTL. Redis can serve as the live source for the **presence signal**, under these assumptions:

1. The status is defined as **a heartbeat was received within a 60-second window**, not "the device is definitely connected right now."
2. Missing heartbeats due to network errors may mark an active user as inactive; the UI accepts temporary inaccuracy.
3. Losing Redis may briefly lose presence state; clients will send heartbeats again.
4. Do not use this presence signal as security evidence, for payment processing, or to confirm that a user logged out.

Commands:

~~~redis
SET presence:v1:TENANT-A:U-19 active EX 60
GET presence:v1:TENANT-A:U-19
TTL presence:v1:TENANT-A:U-19
~~~

A single `SET ... EX` sets both value and expiry in one operation. If multiple sessions for a user need independence, you need a **per-session key** model or an aggregate with separate heartbeat/expiry handling; a simple shared key does not distinguish devices.

### 7.2. Java Jedis: Heartbeat with TTL

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.SetParams;

import java.util.Objects;
import java.util.regex.Pattern;

public final class PresenceStore {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private final JedisPool pool;

    public PresenceStore(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean heartbeat(String tenantId, String userId) {
        if (tenantId == null || userId == null
                || !ID.matcher(tenantId).matches()
                || !ID.matcher(userId).matches()) {
            throw new IllegalArgumentException("invalid identity scope");
        }
        String key = "presence:v1:" + tenantId + ":" + userId;
        try (Jedis redis = pool.getResource()) {
            return "OK".equals(redis.set(
                    key, "active",
                    SetParams.setParams().ex(60)));
        }
    }

    public boolean hasRecentHeartbeat(
            String tenantId, String userId
    ) {
        if (tenantId == null || userId == null
                || !ID.matcher(tenantId).matches()
                || !ID.matcher(userId).matches()) {
            throw new IllegalArgumentException("invalid identity scope");
        }
        String key = "presence:v1:" + tenantId + ":" + userId;
        try (Jedis redis = pool.getResource()) {
            return redis.exists(key);
        }
    }
}
~~~

**Scope of the example:** `tenantId` and `userId` are used for key naming, yet **must still be authenticated/authorized before calling the method**; regex only checks syntax, not authorization. `JedisPool` is created once and lifecycle-managed at the application level; a `Jedis` instance borrowed from the pool must be closed/returned after each operation. With Redis Cluster, use the appropriate driver/topology rather than assuming a single-node `JedisPool` automatically routes across all shards.

`hasRecentHeartbeat` returns `false` when the key is absent; **if Redis is unreachable, the driver throws an exception**, and the API must distinguish `UNKNOWN`/unavailable from `OFFLINE` per contract. Do not swallow Redis errors and then declare the user definitely offline.

### 7.3. When Should Redis Not Be the Sole Source?

For example, an important shopping cart may need to recover confirmed changes after an incident. If stored only in Redis without proper backups/persistence, primary loss, eviction, or TTL expiration can lose the cart. You must explicitly decide **whether cart loss is acceptable**. If not, you can use MongoDB as the source and Redis as a cache, or design an authoritative Redis setup with stricter, verified operations and guarantees. There is no single right answer for every cart.

## 8. Redis as a Cache for MongoDB: Cache-Aside

### 8.1. Cache-Aside Flow

MongoDB stores the canonical order document. Redis only keeps a summary to accelerate reads.

~~~mermaid
flowchart TD
    A["GET /orders/O-108"]
    B["Redis GET order-summary:v2:tenant:order"]
    C{"Cache hit and valid?"}
    D["Return cached data"]
    E["MongoDB findById with tenant scope"]
    F{"Source data found?"}
    G["Encode summary + SET EX"]
    H["Return source data"]
    I["Return not found per authorization/contract"]
    A --> B --> C
    C -->|"Yes"| D
    C -->|"No"| E --> F
    F -->|"Yes"| G --> H
    F -->|"No"| I
~~~

**Read path:** read cache first; on a cache miss, read MongoDB, return the result, and repopulate the cache.

**Write path:** update/commit the MongoDB source first, then invalidate or publish a cache-update event per policy. The cache must never "beat" MongoDB if the two disagree.

### 8.2. Java Illustration of Cache-Aside with Fallback

Assume two application-owned interfaces:

~~~java
import java.util.Optional;

record OrderSummary(
        String orderId,
        String status,
        long version
) {}

interface OrderSource {
    Optional<OrderSummary> read(
            String authenticatedTenantId, String orderId);
}

interface OrderSummaryCodec {
    String encode(OrderSummary value);
    OrderSummary decode(String serialized);
}
~~~

Repository/cache service:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.exceptions.JedisException;

import java.util.Objects;
import java.util.Optional;

public final class CachedOrderReader {
    private final JedisPool pool;
    private final OrderSource source;
    private final OrderSummaryCodec codec;

    public CachedOrderReader(
            JedisPool pool,
            OrderSource source,
            OrderSummaryCodec codec
    ) {
        this.pool = Objects.requireNonNull(pool);
        this.source = Objects.requireNonNull(source);
        this.codec = Objects.requireNonNull(codec);
    }

    public Optional<OrderSummary> read(
            String authenticatedTenantId, String orderId
    ) {
        // Caller already validated IDs and checked authorization; key namespace
        // must disallow delimiters/lengths outside the contract.
        String key = "order-summary:v2:"
                + authenticatedTenantId + ":" + orderId;

        try (Jedis redis = pool.getResource()) {
            String cached = redis.get(key);
            if (cached != null) {
                try {
                    return Optional.of(codec.decode(cached));
                } catch (RuntimeException malformedCache) {
                    // Malformed cached data must never become a source of truth.
                    redis.del(key);
                }
            }
        } catch (JedisException unavailableCache) {
            // Metrics/tracing here: cache failure does not corrupt source data.
        }

        Optional<OrderSummary> fresh = source.read(
                authenticatedTenantId, orderId);
        fresh.ifPresent(value -> {
            try (Jedis redis = pool.getResource()) {
                redis.setex(key, 60, codec.encode(value));
            } catch (JedisException unavailableCache) {
                // Best-effort cache; do not turn a failed cache write
                // into a failure for an already succeeded MongoDB read.
            }
        });
        return fresh;
    }
}
~~~

This is a **best-effort cache-aside** example, not a complete production implementation: you must use a safe DTO/codec, authenticate the tenant, bound byte sizes, add tracing, timeouts, a circuit breaker, a negative cache policy, and handling for wrong-version cache reads. If `codec.decode` fails, `DEL` might also fail, though it is still caught in the Redis branch. Errors from MongoDB **must not be swallowed** to return `Optional.empty()`, because "unable to read source" is different from "source has no order."

**In particular:** this example can return **stale cache** when Redis holds an older version. If the endpoint promises read-your-writes/monotonic reads, you must add a `minimumVersion` or appropriate read barrier, not just a 60-second TTL.

### 8.3. Cache-Aside, Write-Through, Write-Behind

| Model | How it works | Pros | Hazards |
|---|---|---|---|
| **Cache-aside** | App reads Redis; miss reads source and populates cache; write writes source then invalidates | Simple, independent cache | Stale fill race, stampede, failed invalidation |
| **Read-through** | Cache layer/library is responsible for reading source on miss | Centralized source-loading logic | Requires understanding the cache layer's read path and error semantics |
| **Write-through** | Writes pass through a layer ensuring source write and maintaining cache per contract | Cache stays closer to source | No natural distributed atomic commit across Redis and MongoDB |
| **Write-behind/write-back** | Accepts write into cache/queue first, syncs to source later | Low write latency, can batch | Data loss between ack and flush, hard reconciliation; Redis temporarily becomes authoritative |

Pattern names do not replace commit design. If an API returns `201 Created` after **writing only to Redis** and scheduling a MongoDB write later, during the un-flushed window Redis holds authoritative data. Therefore you must design RPO, retries, durable log/outbox, and recovery accordingly; you cannot call it "pure cache" and ignore data loss.

## 9. Cache Invalidation Is Harder Than `DEL key`

### 9.1. Race When Refilling an Older Version

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant M as MongoDB
    participant W as Writer B
    participant R as Redis
    A->>R: GET order (miss)
    A->>M: Read order version=7
    W->>M: Commit order version=8
    W->>R: DEL order cache
    A->>R: SET order version=7 EX 60
    Note over R: Cache holds stale version again after invalidation
~~~

Simply calling `DEL` after each write does not stop a loader that read an older version from refilling the cache **after** invalidation. Mitigation depends on the consistency promise:

1. **Tolerate bounded staleness:** short TTL + metrics, if the endpoint allows eventual consistency.
2. **Read barrier after write:** API returns the new version; on reads, compare cached version against the version watermark and reject lower versions.
3. **Version-aware cache fill:** write to cache only if the new version is not lower than the stored version, using appropriate CAS/Lua.
4. **Ordered invalidation:** use events/outbox and a version/epoch management strategy; races between refill and invalidate must still be resolved.
5. **Bypass cache for critical operations:** after payment, read directly from the source for status that must be exact.

### 9.2. Lua Script Blocking Stale Version Overwrites While the Key Exists

~~~lua
-- KEYS[1] = validated cache key
-- ARGV[1] = newVersion (monotonically increasing integer per entity)
-- ARGV[2] = encoded and byte-bounded serialized payload
-- ARGV[3] = TTL in seconds > 0
local version = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not version or version < 0 or version % 1 ~= 0
   or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid version/ttl")
end

local oldVersion = tonumber(redis.call("HGET", KEYS[1], "version"))
if oldVersion and oldVersion > version then
    return 0  -- prevent stale version from replacing newer cached version
end

redis.call("HSET", KEYS[1],
    "version", tostring(version),
    "payload", ARGV[2])
redis.call("EXPIRE", KEYS[1], ttl)
return 1
~~~

This script assumes the key uses a Redis Hash, not the JSON String from the `CachedOrderReader` example. These strategies are **alternatives**, and you cannot mix two different Redis types under the same key namespace; you must design the corresponding cache schema/reader and bump the key version when migrating.

**Important limitation:** if the key has already been deleted by `DEL` or evicted/expired, a late `version=7` write can still refill the cache because no `version=8` watermark remains to compare against. Strictly guaranteeing read-your-writes still requires a confirmed watermark in the session/source or a fencing/version record maintained under an appropriate contract. The Lua script above only prevents **regression at a key currently holding a newer version**; it does not make Redis and MongoDB commit together.

## 10. Atomicity and Transactions in Redis

### 10.1. Single Commands and Command Sequences Are Not the Same

`INCR counter`, `SADD key member`, or `SET key value NX EX ...` execute atomically within the operation scope of the Redis server handling the key. However:

~~~text
GET available
if available >= quantity:
    DECRBY available quantity
~~~

consists of **two client-side steps**; between `GET` and `DECRBY`, another worker can change the value.

For a conditional "check-then-update" pattern, you need an atomic primitive such as a Lua script or a `WATCH` + `MULTI/EXEC` protocol with proper retries. Multiple independent commands should not be called a transaction.

### 10.2. `MULTI/EXEC`, `WATCH`, and Lua

| Mechanism | What does it support? | Things to remember |
|---|---|---|
| `MULTI/EXEC` | Queues commands and executes them sequentially as a group without other client commands interleaving | **Not** like SQL transactions that roll back all prior changes when a command fails at runtime |
| `WATCH` + `MULTI/EXEC` | Optimistic concurrency: aborts the transaction if a watched key changes before commit | Bounded retries, handle contention, ensure correct keys and scope |
| Lua script / Redis Functions | Multi-step logic runs atomically with respect to interleaved commands on the applicable server | Scripts must not be too heavy; runtime errors after writes may not roll back prior writes |
| `SET ... NX` | Writes only if the key does not exist yet | Lease/TTL/failover are separate concerns; does not commit outside Redis |

In Redis Cluster, multi-key operations via transactions/scripts generally must share the same hash slot. Hash tag example:

~~~redis
SET cart:{TENANT-A:U-19}:state active
SET cart:{TENANT-A:U-19}:version 8
~~~

Both keys use the part inside `{...}` to map to the same hash slot, though a very hot user will concentrate load onto that slot. Do not confuse Redis Cluster with distributed transactions across all shards.

### 10.3. Retries, Idempotency, and Authoritative Sources

If a client calls `INCR` and times out, Redis may have incremented successfully while the response was lost. Retrying `INCR` can increment a second time. For important counters, you need a stable request/event ID and a way to record processed status **atomically within the same scope as the effect** if Redis is the source.

If Redis only holds cache, `SET`/`DEL` calls can be retried per an appropriate strategy as long as they cause no other business side effects. However, retrying MongoDB updates, sending payments, or publishing messages requires a separate idempotency contract. **A Redis `SET NX` lock is not enough** to protect a MongoDB operation if a worker dies between setting the flag and committing MongoDB.

## 11. Redis as a Rate Limiter: Ephemeral Data with Business Consequences

An API limits requests to at most 100 per window. Redis can hold counters that are allowed to be lost when the window ends; yet if Redis fails, the application must still decide:

- **Fail-open:** continue allowing requests when Redis is unavailable, preserving availability but potentially exceeding quota.
- **Fail-closed:** reject/block some requests when quota cannot be evaluated, increasing protection but impacting legitimate users.
- **Custom fallback:** use a bounded local limit or another supporting system, with clearly defined semantics.

A simple script to check and increment **within a single key**:

~~~lua
-- KEYS[1]: window quota key computed on the server
-- ARGV[1]: positive integer limit
-- ARGV[2]: positive integer TTL (seconds)
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or limit % 1 ~= 0
   or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid quota policy")
end

local count = tonumber(redis.call("GET", KEYS[1]) or "0")
if not count then
    return redis.error_reply("invalid counter state")
end
if count >= limit then
    return {0, count}  -- rejected, not incremented
end

local nextCount = redis.call("INCR", KEYS[1])
if nextCount == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return {1, nextCount}
~~~

**This is a limiter based on "TTL from the key's first request,"** not automatically equivalent to a clock-aligned fixed window. For a per-minute fixed window, the application must compute the bucket/time boundary and the corresponding remaining TTL. If a key was pre-created without a TTL, this script also will not automatically add a TTL once `count` is already positive; state/configuration must be controlled and anomalous pre-existing data tested. The script does not prevent **replays of the exact same request** from being counted twice; deduplication requires integrating a request ID in a separate atomic model.

Choose your quota model and fail-open/closed policy based on business risk; do not accidentally treat default Redis replication as proof that a legal/financial limit can never be exceeded.

## 12. Memory Capacity, Key Policy, and Operational Protection

### 12.1. "Small in JSON" Does Not Mean Small in Redis RAM

Redis stores metadata for keys, data structures, and allocator overhead. One million keys each carrying a few dozen bytes of value can consume **much more** than the sum of payload bytes due to per-key overhead and internal structures.

When estimating capacity, account for:

~~~text
RAM ≈ total payloads + key/encoding overhead
    + replication/client buffers
    + fragmentation and headroom
~~~

This is a conceptual formula, **not an exact predictor**. Benchmark on your actual Redis configuration, dataset, value types, and key distribution. Also account for temporary memory used during fork/persistence and backlogs/buffers under high load.

### 12.2. Scoped and Versioned Key Naming

Examples:

~~~text
order-summary:v2:TENANT-A:O-108
presence:v1:TENANT-A:U-19
rate:v1:TENANT-A:U-19:20261129T10
leaderboard:v1:TENANT-A:2026-11
idem:v1:TENANT-A:reserve-stock:request-K1
~~~

Key names should reflect the domain, serialization version, tenant, and identifier. **Never** embed access tokens, passwords, sensitive PII, or raw JSON payloads into key names, because key names can appear in monitoring/logs. Bound lengths/characters and validate the tenant. When migrating schemas, change the key version or have a compatible read/old-key expiration strategy.

### 12.3. Avoid Scanning the Entire Keyspace

~~~redis
KEYS order-summary:*
~~~

`KEYS` can cause severe load/latency on a large keyspace and should be avoided in serving production endpoints. `SCAN` iterates incrementally and is useful for controlled operational/cleanup tasks, though it does not provide a consistent snapshot; it can return duplicates, which must be handled while continuing until the cursor completes. In Redis Cluster, scanning must account for each relevant shard/node per client/topology.

Do not rely on "listing all keys by prefix" as the primary business query path of a system with millions of keys. Design an appropriate Set/Sorted Set/secondary index or use another query store, and manage that index's consistency.

## 13. Combining Redis with MongoDB, Cassandra, and Neo4j

An illustrative architecture:

~~~mermaid
flowchart LR
    API["Java API"]
    M["MongoDB\nsource orders"]
    R["Redis\norder cache + ephemeral quota"]
    O["Outbox / event stream"]
    C["Cassandra\norders_by_customer"]
    N["Neo4j\ncustomer-product graph"]
    API -->|"Write order"| M
    API -->|"Read cache"| R
    M --> O
    O -->|"Idempotent consumer"| C
    O -->|"Idempotent consumer"| N
    M -.->|"Invalidate / refresh"| R
~~~

Each system's role can be defined:

| Invariant / decision | Authoritative place in example | What does Redis hold? |
|---|---|---|
| Was order `O-108` paid? | MongoDB/orders or determined payment/ledger system | Summary that may lag, not the arbiter |
| Does the user have a recent heartbeat? | Redis presence per business definition | TTL key, ephemeral authoritative |
| Customer's order list for the month | Source MongoDB + Cassandra projection | Can cache query pages if staleness is accepted |
| Customer–product relationship | Source events + Neo4j projection | Can hold counters/temporary lookups; does not create graph truth |
| Has a request reserved stock before? | Idempotency ledger in the same commit unit as inventory | Redis can only block temporary contention; does not replace ledger |

There is no automatic transaction spanning MongoDB + Redis + Cassandra + Neo4j. For derived data, use events/outbox, idempotent consumers, checkpoints/reconciliation, and read barriers when the API needs read-your-writes guarantees. When authoritative state resides in Redis, explicitly recognize that Redis durability cannot be inferred from MongoDB transactions.

### 13.1. A Cache Miss Is Not Proof That Data Was Deleted

When `GET order-summary` returns `nil`:

1. It may never have been cached.
2. The key may have expired by TTL or been evicted.
3. The cache entry may have been invalidated after a write.
4. Redis may currently lack state after a failover.
5. The resource in MongoDB may still exist.

Therefore, **do not** return `404 Order not found` solely because Redis missed; look up the authoritative source subject to the caller's access permissions. If caching negative results (non-existence), use short TTLs, versioning, and a policy to avoid hiding newly created resources.

### 13.2. Cache Stampede and Hotspots

If 10,000 requests simultaneously cache-miss a popular order, all of them may hit MongoDB at once. Mitigation strategies include TTL jitter, bounded request coalescing/single-flight, prewarming, stale-while-revalidate where permitted, and concurrency limits toward the source.

Do not use a Redis distributed lock and assume it is completely safe: the lock can expire when a worker stalls, causing multiple loaders to run concurrently. For **cache refill**, duplicate loading is usually a performance issue; for **inventory deduction**, you cannot rely on the same simple lock solution to ensure correctness.

## 14. Common Errors and How to Classify Them

| Situation | If Redis is a cache | If Redis is authoritative |
|---|---|---|
| Redis timeout on GET | Read source if deadline budget remains, record cache failure metric | State result may be **UNKNOWN**; do not guess non-existence |
| Redis timeout after SET/INCR | Cache refill can safely retry by version; `INCR` must examine semantics | Write may have applied; check request ID or reconcile, do not blindly increment |
| Key TTL expired | Cache miss and refill | Valid only if expiration is a business rule |
| Eviction due to maxmemory | Reduces cache hit rate, increases source load | Can be unintended data loss, must be prevented |
| Failover lost latest write | Cache rebuilds from source | Violates RPO if disallowed; requires recovery/compensation |
| Wrong schema in value | Invalidate then load source | Do not silently delete truth; requires migration/incident handling |
| `WRONGTYPE` error | Mixed key/schema namespaces, fix and rebuild | Data model bug requiring conservative handling |
| Connection pool exhausted | Bypass/fail fast per SLA, shed load | May have to reject operations to protect correctness |
| Cache holds stale version | Version/read barrier or stale per policy | If it is the source, investigate why competing writers exist |
| MongoDB write succeeded but Redis `DEL` failed | Retry invalidation, event/outbox, read barrier | No automatic fix via Redis transaction |

Applications must distinguish:

- **Cache miss:** key does not exist, a normal outcome.
- **Backend unavailable:** cannot confirm whether the key exists or not.
- **Corrupted/unsupported value:** data exists but cannot be read under the schema.
- **Stale data:** value exists but does not meet the required version/freshness.
- **Unknown write outcome:** unclear whether a state-changing command was applied.

Do not collapse every case into `null` and let business logic "guess" from there.

## 15. Testing the Boundary Between Cache and Data Source

### 15.1. Test Matrix

| Scenario | Correct outcome to verify |
|---|---|
| Cache miss, MongoDB has order | API returns order from MongoDB; Redis is best-effort refilled |
| Cache miss, MongoDB lacks order | Return not found per permissions; do not fabricate data |
| Redis unreachable, MongoDB healthy | Cache-aside endpoint can fall back within deadline |
| MongoDB unreachable, Redis miss | Return source error, **not** not found |
| Redis stores malformed JSON | Invalidate/fix cache without corrupting source document |
| MongoDB version 8, Redis version 7 | Endpoint requiring RYW must not return version 7 |
| Loader reads version 7, writer commits 8 + invalidates | Do not promise correctness with `DEL` alone; test read barrier/version |
| Redis key expires between requests | System preserves role: cache refills or presence expires per policy |
| Maxmemory eviction | Cache may be evicted; authoritative store must not silently lose keys |
| AOF/RDB + crash | Verify RPO/RTO on actual Redis configuration, do not speculate |
| Failover right after acknowledged write | Reconcile write outcomes and check whether loss is within threshold |
| `INCR` timeout, client retries | Do not double-count if idempotent contract; or explicitly accept each attempt counts |
| Client sends key belonging to another tenant | Authorization blocks it; namespace does not grant access |
| Redis Cluster multi-key script | Keys share slot or appropriate coordination design is used |
| Stream consumer crashes before ACK | Event is safely reprocessed with idempotency |

### 15.2. Testing TTL Logic Without Long Sleeps

Application-owned window and expiry calculation logic should abstract the clock using Java `Clock`, for example:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant expiresAt(Duration ttl) {
        if (ttl == null || ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        return Instant.now(clock).plus(ttl);
    }
}
~~~

In unit tests, use `Clock.fixed(...)` to verify expiration timestamps. **Java's clock does not directly control expiration inside Redis**, so TTL/eviction/replication still require integration tests against real Redis or a dedicated test environment. Never make unit tests sleep for 60 seconds just to verify time calculations.

### 15.3. Operational Metrics

Monitor at least:

- Cache hits/misses, negative hits, stale hits, and source fallback counts.
- Redis memory used, fragmentation, evicted keys, expired keys, and writes rejected by memory policy.
- Redis command p50/p95/p99 latency, connection pool waits, timeouts, reconnects, and `WRONGTYPE` errors.
- Replication lag, persistence/fsync errors, AOF rewrite/RDB save status, and restore test results.
- MongoDB load following cache misses/stampedes, refill duration, and cache invalidation lag.
- Stream pending/reclaimed event counts, duplicate deliveries, and checkpoint lag.
- For authoritative state: writes lost after failover, measured RPO/RTO, and reconciliation counts.

Never put raw keys containing PII or tokens into high-cardinality metric labels; record only workload groups, command types, tenant scopes anonymized per policy, and appropriate correlation IDs.

## 16. Case Exercises and Guided Answers

### Exercise 1 — Redis Loses Order Cache

MongoDB holds `O-108=PAID`, Redis holds `order-summary:O-108` with a 60-second TTL. Redis restarts and the key is lost. Was the order deleted?

**Answer:** No. Redis is a cache here; the authoritative order remains in MongoDB. The API reads the source on a cache miss and can refill Redis. If MongoDB is also unavailable, return an unknown/unavailable error per contract—do not assert `404` just because the cache missed.

### Exercise 2 — Leaderboard Stored Only in Redis

An application only writes scores with `ZINCRBY` to Redis. After a failover, the last 5 writes are lost. Can we say "Redis is just a cache, so it's fine"?

**Answer:** No. If there is no other event/score source to reconstruct them, Redis is the authoritative store for the scores. Data loss must be evaluated against the contract and RPO; if unacceptable, you need source events/a ledger or a different configuration/architecture.

### Exercise 3 — `maxmemory-policy=allkeys-lru`

A single instance holds both product cache and sessions used for temporary authorization checks. When RAM fills up, Redis evicts a session key. Can the system treat `nil` as proof that the user actively logged out?

**Answer:** No. The key may have been lost due to eviction. Workloads must be separated and an appropriate memory policy selected; in authentication systems, design token/session checks and failure policies per security requirements rather than equating eviction with user action.

### Exercise 4 — `INCR` and `EXPIRE`

A worker calls `INCR quota:K` and crashes before `EXPIRE quota:K 60`. What can happen?

**Answer:** The key may exist without a TTL and retain the counter longer than intended. Use a Lua script or appropriate atomic primitive to ensure increment + expiry per the window model, handle anomalous states, and support idempotent retries if needed.

### Exercise 5 — Cache Invalidation Race

Reader A reads MongoDB version 7, Writer B commits version 8 and executes `DEL` on the cache, then A executes `SET` on the cache with version 7. Does `TTL=30` seconds guarantee user B always sees version 8?

**Answer:** No. TTL only bounds how long the stale copy can live per policy; it does not prevent the race. You need a version/read barrier or source-routing for RYW cases; a Lua conditional cache fill alone does not solve this once the key has been deleted and its version lost.

### Exercise 6 — Does Pub/Sub Replace Streams?

A consumer receiving "payment succeeded" notifications is offline for 10 minutes. If the producer uses Redis Pub/Sub, will the returning consumer automatically read all missed messages?

**Answer:** No. Pub/Sub is not a log capable of replaying to offline subscribers. Redis Streams supports retention and consumer groups, though you must design retention, pending processing, ack, dedup, and durability; for critical transactions consider a transactional outbox and an authoritative data store.

### Exercise 7 — Retrying `SET NX` Before Calling MongoDB

An application runs `SET idem:K PROCESSING NX EX 30`, then deducts inventory in MongoDB. MongoDB commits, but the worker dies before updating Redis to `DONE`. TTL expires, and the request retries. Can inventory be deducted again?

**Answer:** Yes, if Redis is only a temporary marker and the MongoDB layer has no idempotency ledger/constraint. You must record the request marker and side effect within the same commit boundary at the source, or have a reconciliation process that prevents re-application.

### Exercise 8 — Is Caching Suitable for Every Kind of Data?

An analytics screen tolerates data delayed by 60 seconds; a payment screen must read the just-committed status. Should both use the same 60-second TTL cache policy and treat every response as equally valid?

**Answer:** No. The dashboard can accept eventual consistency/staleness per policy; the payment screen needs an authoritative read path or barrier/version to satisfy RYW and avoid returning stale status.

## 17. Checklist Before Choosing Redis as a Data Store

1. **Role:** is this key truth, derived cache, projection, or ephemeral state? Who decides when two stores disagree?
2. **Key loss:** if Redis is flushed/evicted/expired/restarted, where does the business recover from? Is data loss allowed?
3. **TTL:** is it a business lifetime or just cache freshness? Do `SET`/`INCR`/`HSET` preserve TTL as expected?
4. **Memory:** does the instance have the right `noeviction` or `allkeys-*` policy? Is authoritative data separated from evictable cache?
5. **Durability:** do RDB/AOF, fsync, replication, failover, backups, and restore tests meet your RPO/RTO?
6. **Consistency:** are primary/replica reads, stale cache, read-your-writes, cache invalidation, and versioning clearly defined?
7. **Atomicity:** do multi-command operations use Lua/`MULTI/EXEC`/CAS within the proper scope? Are failures and retries/timeouts understood?
8. **Cross-store:** do Redis and MongoDB/Cassandra/Neo4j share a transaction? If not, where are reconciliation/outbox handled?
9. **Data model:** did you pick String/Hash/Set/Sorted Set/Stream for the query pattern, and bound key/value sizes and cardinality?
10. **Key design:** are prefixes, versions, tenant scoping, hash slots, and format validation safe?
11. **Failure paths:** are cache miss, unavailable, malformed value, stale data, and unknown write outcome distinguished?
12. **Operations:** are you monitoring hit/miss, eviction, latency, persistence, failover, memory, source fallback, and real restore drills?

**Conclusion:** Redis can be an **authoritative data store** for certain ephemeral states, counters, rankings, or data with an appropriate durability contract; at the same time, it is a **highly effective cache** for MongoDB, Cassandra, or Neo4j. The boundary lies in **whether data can be reconstructed, who has the authority to decide the true state, and the consequences of losing writes/keys**. TTL, eviction, persistence, replication, Lua, and the Jedis driver are all tools; no single tool automatically turns a cache into a safe data source for every business need. The best design defines each key's role first, and only then selects the data structure, memory policy, durability, read/write protocol, and recovery plan.
