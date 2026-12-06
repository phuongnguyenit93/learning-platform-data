# Redis Cluster Sharding and Hash Slot Mapping

When Redis becomes the shared cache layer across multiple API instances, a single node may no longer meet requirements for **RAM capacity, GET/SET throughput, bandwidth, or resilience**. Redis Cluster addresses part of this problem by **sharding the keyspace** across multiple primaries and allowing subsets of data to be moved between nodes. The central concept of this mechanism is the **hash slot**.

A catalog application may store millions of product entries. Not every key needs to live on the same Redis primary: Redis Cluster maps each key into **one of 16,384 slots**, then maps each slot to the primary currently owning it. Therefore, when adding Redis nodes, you can **migrate slots** without changing a node-count modulo hash formula in the application. In return, **multi-key** commands, atomic operations, routing, topology refresh, failover, and hot keys must be properly understood.

This lesson, **"Redis Cluster Sharding and Hash Slot Mapping,"** belongs to the **Distributed Redis** chapter of the **DATA_CACHING** module. Its goal is to master the principles for designing keys, choosing a Redis Cluster client, keeping cache keys/TTLs/invalidation correct, and measuring impacts on **latency, origin load, and capacity**. The material connects Redis Cluster with **Caffeine L1, Redis L2, Spring Cache, cache stampede prevention, version guards**, and essential operational tests.

## 1. Why Does Redis Need Sharding?

Suppose a service runs across 24 JVMs sharing Redis:

```text
24 API instances
    \   |   /
   [Single-node Redis]
          |
      PostgreSQL
```

Redis avoids repeated PostgreSQL reads, yet a single Redis primary still has limits:

- **RAM:** the working set no longer fits in the node's memory.
- **CPU:** command throughput rises; key/value processing and internal tasks create bottlenecks.
- **Network:** hot keys and large values can consume substantial bandwidth.
- **Availability:** a failing primary requires failover or bounded application fallback.
- **Operations:** a single large node can be hard to upgrade and scale flexibly.

**Sharding** partitions keys across multiple primaries to distribute load and capacity. Each primary does not need to store the entire working set; each primary holds the **key set managed by its assigned slots**. Replicas may exist for availability, yet replicas do not change the fact that a key has one primary owner by slot at any given time.

Sharding **does not mean** all Redis commands automatically execute in parallel across multiple primaries or a single hot key is automatically split into multiple smaller keys. You must know which loads are distributed and which remain concentrated.

## 2. Redis Cluster Has 16,384 Hash Slots

In Redis Cluster, the slot set has indices:

\[
\mathcal{S}=\{0,1,\ldots,16383\}
\]

Total count:

\[
|\mathcal{S}|=16{,}384
\]

Each Redis Cluster key resolves to **one slot**. Each slot is assigned to **one primary owner** in a steady partition state. One primary can own many slots, and those slots do not have to form a contiguous range.

```mermaid
flowchart TD
    K[Redis key] --> HASH[Compute CRC16 on key or hash tag]
    HASH --> MOD[slot = CRC16 mod 16384]
    MOD --> MAP[Slot ownership map]
    MAP --> A[Primary A]
    MAP --> B[Primary B]
    MAP --> C[Primary C]
    A --> RA[Replica A]
    B --> RB[Replica B]
    C --> RC[Replica C]
```

**Illustrative partitioning** with three primaries:

| Primary | Illustrative Slot Range | Slot Count |
| --- | --- | ---: |
| A | `0–5460` | 5,461 |
| B | `5461–10922` | 5,462 |
| C | `10923–16383` | 5,461 |
| **Total** | `0–16383` | **16,384** |

This is a **hypothetical slot assignment**, not a Redis rule forcing every three-primary cluster into those exact three ranges. Real clusters can hold multiple non-contiguous ranges and adjust them during rebalancing.

### Slots Differ from Primaries and Keys

- **Key:** a specific data identifier, e.g., `catalog:product:v3:t:A:id:p-42`.
- **Slot:** one of 16,384 routing buckets chosen by the hash function for a key.
- **Primary:** the Redis node currently owning the slot in the active topology.
- **Replica:** a node following a primary for availability/reads per config, not an independent slot holding new data.

Ten thousand keys can share one slot. One primary can own thousands of slots. **A slot is not a physical node**, so adding nodes does not increase the number of slots.

## 3. Formula for Mapping a Key to a Hash Slot

Redis Cluster computes CRC16 over a selected byte sequence from the key, then takes the remainder modulo 16,384:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(\operatorname{hashInput}(key))\bmod16384
\]

Specifically, Redis Cluster uses the **CRC16/XMODEM** variant per the rules defined in the Cluster protocol. The calculation operates on the **key's bytes**, not Java's `String.hashCode()` or an application-chosen random hash function.

Without a **valid hash tag**, `hashInput` is the **entire key**. For example:

```text
catalog:prod:product:v3:t:A:id:p-42
catalog:prod:product:v3:t:A:id:p-43
catalog:prod:product:v3:t:B:id:p-42
```

Similarly named keys can still **land in different slots**, because the full byte sequence is the hash input. Sharing a service/tenant prefix **does not automatically place them in the same slot**.

### Checking Slots with Redis

```bash
redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "catalog:prod:product:v3:t:A:id:p-42"

redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "catalog:prod:product:v3:t:A:id:p-43"
```

`CLUSTER KEYSLOT` returns the slot index per Redis Cluster's algorithm, helping verify key construction and hash tags. The endpoints above are hypothetical; **do not run commands against production without confirming infrastructure/connectivity and permissions**.

Regular applications should not implement CRC16 themselves for routing. A **Cluster-aware Redis client** already handles that and tracks slot ownership changes. Reimplementing the hash in business services only increases the risk of encoding or hash-tag bugs.

## 4. Hash Tags: Intentionally Placing a Group of Keys in the Same Slot

Redis Cluster has a **hash tag** rule: if a key contains a valid pair of curly braces with non-empty content, Redis hashes the content inside instead of hashing the entire key.

Example:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:revision
product:{t-A:p-42}:refresh-lock
```

All three keys share the segment `t-A:p-42` as the hash input. Hence:

\[
\operatorname{slot}(\text{product:\{t-A:p-42\}:value})
=
\operatorname{slot}(\text{product:\{t-A:p-42\}:revision})
\]

and it equals the slot of `product:{t-A:p-42}:refresh-lock`.

Verify using Redis:

```bash
redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "product:{t-A:p-42}:value"

redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "product:{t-A:p-42}:revision"
```

Both commands should return the **same slot number** if key names are sent as shown.

### Rules to Remember

1. A hash tag is determined by the **content inside the first valid `{...}` pair per Redis rules**.
2. If there is no valid tag, Redis hashes the **entire key**.
3. For `product:{}:value`, empty braces **do not force co-location using an empty tag**.
4. Two keys with the same tag land in the same slot, even with different prefixes or suffixes.
5. Hash tags **do not provide distributed locks, transactions, or consistency**; they only control key placement.
6. Do not put raw tokens, secrets, or PII into tags/keys unless genuinely necessary.

### Common Mistake: Overly Broad Tenant-Level Tags

```text
product:{tenant-A}:p-1
product:{tenant-A}:p-2
product:{tenant-A}:p-3
...
product:{tenant-A}:p-1_000_000
```

All `tenant-A` keys are forced into **one slot**. A high-traffic tenant becomes a **hot slot/hot primary**, preventing additional Redis nodes from spreading that tenant's key load.

**Scope tags to the unit requiring atomic operations**, such as a single product `{tenant-A:p-42}`, instead of lumping an entire tenant into one slot merely for naming convenience.

## 5. Routing Flow of a Redis Cluster Client

A Cluster-aware client typically performs these steps:

```text
1. Connect to one or more bootstrap nodes.
2. Fetch topology, learning which slot belongs to which primary.
3. For a key K:
       slot = CRC16(hashInput(K)) mod 16384
       owner = currentSlotMap[slot]
       send GET/SET to owner.
4. If owner changed:
       handle redirect / refresh topology within budget.
5. Return value/nil or classified error.
```

Diagram:

```mermaid
sequenceDiagram
    participant API as API
    participant C as Cluster-aware client
    participant A as Redis Primary A
    participant B as Redis Primary B
    API->>C: GET product:{t-A:p-42}:value
    Note over C: Hash key -> slot S
    Note over C: Current slot map: S -> A
    C->>A: GET key
    A-->>C: Value or nil
    C-->>API: Cache result
    Note over C,B: Topology may change in the future
```

**Bootstrap endpoints are not proxies for every slot**: after retrieving topology, clients may need to open connections to multiple nodes advertised by the cluster. Under Kubernetes/NAT, advertised addresses must be **reachable from the application**; otherwise, clients can bootstrap successfully yet fail to reach actual slot owners.

### Why Not Route with `hash(key) % nodeCount`?

A wrong approach in application code:

```java
int selected = Math.floorMod(key.hashCode(), redisNodes.size());
sendTo(redisNodes.get(selected), key);
```

When node count grows from three to four, a huge portion of keys can shift to different nodes under that modulo operation, and it **does not match Redis Cluster routing**. Redis Cluster keeps **16,384 slots** fixed and changes **slot ownership**, enabling controlled per-slot migration.

When using Redis Cluster, let the **Cluster-aware driver** perform the mapping rather than maintaining primary lists and picking nodes in business code.

## 6. Observing Actual Slots and Topology

Several Redis commands inspect Cluster status:

```bash
redis-cli -c -h redis-a.internal -p 6379 CLUSTER INFO

redis-cli -c -h redis-a.internal -p 6379 CLUSTER NODES

redis-cli -c -h redis-a.internal -p 6379 CLUSTER SLOTS

redis-cli -c -h redis-a.internal -p 6379 CLUSTER SHARDS
```

General meanings:

| Command | Information |
| --- | --- |
| `CLUSTER INFO` | Cluster health, total assigned/healthy slots, and message stats |
| `CLUSTER NODES` | Node IDs, roles, flags, primary/replica relationships, and slot info |
| `CLUSTER SLOTS` | Mapping of slot ranges to serving nodes, usable by many clients |
| `CLUSTER SHARDS` | Shard/slot and node structure via the interface supported in newer Redis versions |
| `CLUSTER KEYSLOT key` | Computed slot for a specific key |

**Not all Redis versions and managed services grant permissions for all commands.** `CLUSTER SHARDS` also depends on version. In managed/proxy environments, use provider-supported APIs or telemetry.

### What Output Matters?

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
```

These lines only **illustrate a favorable state**, not an assertion about your live cluster. `cluster_state:ok` does not prove every cache key holds the right revision, that the DB invalidated properly, or that every API can reach all node addresses. It primarily reflects Cluster operational state.

## 7. Adding a Primary Does Not Change Hash Slot Count

Suppose initially there are three primaries A/B/C. Later, D is added:

```text
Before:
    16,384 slots -> A, B, C

After:
    Still 16,384 slots -> A, B, C, D
```

For D to start holding data, the cluster must **migrate a subset of slots** and their corresponding keys from the old primaries to D. Once complete, a slot has a new owner. The slot calculation formula for each key **does not change**.

```mermaid
flowchart LR
    S[Slot S] -->|Before reshard| A[Primary A]
    S -->|After reshard| D[Primary D]
    K1[Key K1 in S] --> S
    K2[Key K2 in S] --> S
```

This provides three conceptual benefits:

- **Stable key identity:** the same key keeps the same slot if key bytes/hash tag do not change.
- **Independent topology changes:** operators change slot ownership without APIs changing key naming.
- **Scale by slot:** add primaries and redistribute slots to improve capacity/load.

However, **one slot is not split into two slots** merely by adding a node. A single key still routes to a single primary owner, so scaling out does not automatically spread GETs for one hot key across multiple primaries.

## 8. Resharding: Slot Migration Has Intermediate States

**Resharding** changes slot ownership. During migration, keys in a migrating slot may not all reside in the same place as when migration finishes.

Typical internal states involved:

- Source node is placed in **MIGRATING** state for the slot.
- Destination node is placed in **IMPORTING** state.
- Keys in the slot are transferred via mechanisms managed by Redis/tooling.
- Clients may receive **ASK** during the transfer.
- Once ownership completes, clients may receive **MOVED** if still targeting the old owner.

```mermaid
sequenceDiagram
    participant C as Cluster-aware client
    participant A as Source A
    participant D as Destination D
    Note over A,D: Slot S is migrating A -> D
    C->>A: GET key in slot S
    A-->>C: ASK slot S -> D when appropriate
    C->>D: ASKING; GET key on same connection
    D-->>C: Value or nil
    Note over A,D: Slot S officially belongs to D
    C->>A: GET key using stale map
    A-->>C: MOVED slot S -> D
    C->>D: GET key
    D-->>C: Value
```

These messages are an **example possible path**, not a rule that every GET hits ASK before MOVED. A key may still be at the source while a slot is migrating; outcomes depend on the key's state and migration progress.

### Should the App Run Reshard Commands Itself?

**Normally no.** Resharding is the responsibility of Redis Cluster tooling/operations. Business services need to:

- Use a Redis Cluster-aware client.
- Set proper timeout/redirect budgets.
- Tolerate temporarily slower commands or retryable errors.
- Avoid turning redirects into `NOT_FOUND` results.
- Apply backpressure when the cache is temporarily unresponsive.

Do not automatically run `redis-cli --cluster reshard` from an API upon seeing a key miss. Topology changes must follow controlled operational procedures with observability and rollback plans.

## 9. How Does `MOVED` Differ from `ASK`?

The two redirect responses carry different meanings:

| Redis Response | Meaning | Client Behavior |
| --- | --- | --- |
| `MOVED slot host:port` | Slot is now owned by another node | Route to new owner, update/refresh slot map |
| `ASK slot host:port` | During migration, this command should go temporarily to the target node | Send `ASKING` and the command on the **same connection** to target; do not treat as permanent ownership |

Example RESP error lines:

```text
-MOVED 12345 10.0.0.24:6379
-ASK 12345 10.0.0.24:6379
```

Slot `12345` and the endpoint are **illustrative** values unrelated to any specific key in this lesson.

### Do Not Classify Redirects as Cache Misses

Wrong:

```java
try {
    return redisGet(key);
} catch (Exception ex) {
    return null; // Business layer later treats this as product nonexistent
}
```

A `MOVED` occurs because the client has an outdated slot map; it **does not mean the key is missing**. If the application turns all exceptions into `null`, it conflates:

- Genuine Redis nil because the key does not exist.
- Redirects the client failed to handle.
- Connection timeouts.
- `CLUSTERDOWN`.
- Serializer errors.
- Origin business `NOT_FOUND`.

Instead, the adapter should distinguish **CACHE_HIT**, **CACHE_MISS**, and **CACHE_UNAVAILABLE/PROTOCOL_ERROR**, letting the business layer apply fallback policies independently.

### Why Bound Redirects?

A request can hit consecutive redirects if topology is shifting rapidly or a client holds a very stale map. Infinite loops cannot be permitted.

**Max redirects/retries and a total deadline** are required. A client may follow redirects automatically, yet still must know when to stop and report cache unavailable. A 100 ms HTTP request should not wait for Redis to retry ten times with a 200 ms timeout each.

## 10. `TRYAGAIN`, `CLUSTERDOWN`, and Other Errors

During slot migration or failover, besides `ASK/MOVED`, other errors can appear:

| Status | Common Meaning | Appropriate Response |
| --- | --- | --- |
| `TRYAGAIN` | Operation currently cannot execute due to transitional state or temporary condition | **Bounded** retry with backoff/jitter |
| `CLUSTERDOWN` | Cluster is unavailable to serve per cluster state/constraints | Degrade/cache unavailable; do not busy-loop |
| `READONLY` | Client attempted write to a node no longer primary/write-capable | Refresh topology, verify role |
| `CROSSSLOT` | Multi-key command violates same-hash-slot constraint | **Fix keys/command**; do not expect retries to cure it |
| `WRONGTYPE` | Command incompatible with the key's data type | Fix data/serializer contract |
| Connection reset/timeout | Network, restart, failover, or overloaded node | Write command outcome may be **uncertain** |
| Redis nil (GET) | Key absent when command completed validly | True cache miss |

**Only a valid Redis nil is a normal cache miss.** The remaining states belong to routing, availability, or contract errors, and must never be written into negative caches as `NOT_FOUND`.

When Redis Cluster fails, many instances falling back to PostgreSQL together can cause **cache-outage → database-outage**. Classify errors properly to trigger bulkheads, rate limits, timeouts, and degraded responses.

## 11. Multi-Key: Which Operations Are Constrained by Slots?

A Redis command touching **one key** is straightforward to route: the client computes the slot and sends it to the owner. However, some commands/transactions/scripts touch **multiple keys**.

Examples:

```redis
MGET product:42 product:43
MSET product:42 "A" product:43 "B"
RENAME product:42 product:42:old
```

In Redis Cluster, **multi-key operations requiring the same slot** generally cannot execute directly when keys belong to different slots. Some drivers may support **splitting requests** by slot for certain batch APIs, but executing multiple separate commands **provides no cluster-wide atomicity**.

Example:

```text
product:42 -> slot S
product:43 -> slot T
S != T

MGET product:42 product:43
    -> can return CROSSSLOT if sent as one direct command
```

Do not assume two keys sharing the `product:` prefix share a slot.

### How Can This Be Handled?

1. **Bounded parallel GETs** for independent keys.
2. **Batch by slot** if supported by the client with clear semantics.
3. **Use the same hash tag** if the keys genuinely form a unit requiring atomic operations.
4. **Bundle related data into one key** (envelope/hash) if compatible with update/read patterns.
5. Use **database transactions or business-layer distributed coordination** if atomicity across multiple objects/shards is required.

**Do not cram every key into one slot just for convenient `MGET`s.** Hot slots and lost distribution can cost far more than saving a few round-trips.

## 12. How Do Hash Tags Help Lua and Single-Object Transactions?

Suppose a product needs three pieces of state:

```text
catalog:prod:product:{t-A:p-42}:data
catalog:prod:product:{t-A:p-42}:revision-floor
catalog:prod:product:{t-A:p-42}:refresh-lock
```

These keys share tag `t-A:p-42`. Thus a Lua script can run across those related keys **satisfying Cluster's same-slot constraint**.

Pattern example:

```text
onCacheFill(candidate):
    atomic within one slot:
        check revision floor
        check current revision
        if candidate is older -> reject
        if fresh enough -> write value with TTL
```

This is **a guard against stale overwrites** when multiple loaders return out of order. However, a hash tag only ensures the script routes to **one primary**; it does not prove the revision matches PostgreSQL.

### Simple Lua Example with Same-Slot Keys

```lua
-- KEYS[1]: product:{...}:data
-- KEYS[2]: product:{...}:floor
-- ARGV[1]: candidate revision (integer within Lua safe range)
-- ARGV[2]: serialized candidate payload
-- ARGV[3]: TTL milliseconds > 0

local rev = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
local floorText = redis.call('GET', KEYS[2])
local floor = floorText and tonumber(floorText) or -1

if not rev or not ttl or ttl <= 0 or not floor then
    return redis.error_reply('INVALID_ARGUMENT')
end

if rev < floor then
    return 0  -- late version rejected
end

-- Example illustrates only a single floor tier. Write floor and value in one script.
redis.call('SET', KEYS[2], ARGV[1])
redis.call('SET', KEYS[1], ARGV[2], 'PX', ttl)
return 1
```

**Limitations of the example:**

- Revisions must be **monotonically increasing** and never mixed across different objects.
- Origin or invalidation pipelines must **raise the floor when new commits appear**; otherwise the script cannot know about unseen commits.
- A `floor` without a TTL consumes RAM indefinitely; deleting/evicting the floor too early can allow stale fills.
- Lua's `tonumber` has precision limits for exact integers; large 64-bit revisions need alternative safe encoding/comparison.
- Redis failover can lose unreplicated writes/floors; **cache does not become a durable transaction ledger**.
- To guard against **same revision with different payloads**, schema rules must add extra logic.
- DELETE, recreate/incarnation, and derived caches require separate design.

**Crucially:** this is *local atomicity within one slot*, not a replacement for DB transactions or distributed exactly-once guarantees.

## 13. No Atomic Redis Transactions Across Shards

Suppose an API needs to update simultaneously:

```text
stock:{t-A:p-42}:view       -> slot S
order:{t-A:o-99}:summary    -> slot T
S != T
```

A Redis transaction on the node owning S cannot atomically update the node owning T. Likewise, Lua executes on a single node and cannot arbitrarily mutate keys on another primary.

Distinguish:

- **Atomic on one node/same slot:** Redis executes commands/scripts per its semantics.
- **Atomic across shards:** requires a different, usually more complex mechanism.
- **Atomic with PostgreSQL:** Redis and PostgreSQL do not join a single DB transaction just because a service calls both.
- **Consistent across Caffeine L1s:** not guaranteed by Redis scripts.

In transactional workflows like **inventory holds, payments, or balance deductions**, let the **authoritative source** enforce conditions/transactions and use caches for reference reads or hints. Do not try turning cross-slot Redis Cluster into a transaction engine via a series of `MULTI`/`EXEC` calls across different nodes.

## 14. Redis Cluster Replication and Failover Differ from Sharding

**Sharding** partitions keys by slot across multiple primaries. **Replication** maintains copies of a primary's data on replicas to improve resilience/reads per configuration.

```mermaid
flowchart TD
    C[Client] --> MAP[Slot routing]
    MAP --> PA[(Primary A: slots A)]
    MAP --> PB[(Primary B: slots B)]
    MAP --> PC[(Primary C: slots C)]
    PA --> RA[(Replica A)]
    PB --> RB[(Replica B)]
    PC --> RC[(Replica C)]
```

In a typical configuration:

- Clients read/write to the primary owner by default unless a specific read-from-replica policy is enabled.
- Replicas sync from primaries **asynchronously**, so they may lack recent writes.
- When a primary fails, a replica may be promoted per cluster conditions/quorum and failover rules.
- Slots remain the same slots, but **node ownership/roles change**.
- Clients must refresh routing and reconnect.

### Failover Can Change Observed Cache State

```text
T0 Primary A receives SET product rev=18
T1 Connectivity or primary A is lost
T2 Replica A' is promoted
T3 A' may lack some writes near T0 (depending on replication/timing)
```

Redis cache may:

- Return misses for previously written keys.
- Hold older versions if an update/invalidation had not reached the replica.
- Experience temporary disruption while clients refresh topology.
- Increase origin load if many keys are lost.

**Do not assume an ACKed Redis write always survives all types of failover.** Redis cache does not replace an authoritative data source. This is especially critical for **invalidation markers, version floors, and distributed locks** if applications rely on them for consistency promises.

## 15. Redis Cluster Differs from Redis Sentinel and Standalone Redis

| Model | Primary Coordination | Sharded via 16,384 Slots? |
| --- | --- | --- |
| Redis standalone | Single endpoint; no Cluster sharding | **No** |
| Redis primary + replica via Sentinel | Monitors/discovers primary role, supports failover | **No**, unless built separately |
| Redis Cluster | Key → hash slot → owner, resharding, Cluster failover | **Yes** |
| External proxy/sharding layer | Per proxy routing | **System-dependent**, not automatically Redis Cluster |

A standalone Redis can act as a **shared remote cache** for 50 JVMs, yet that is not sharded Redis Cluster.

A Sentinel deployment can switch primaries after a failure, yet has **no Redis Cluster hash-slot algorithm** for its keys.

In managed services, users may see only a single endpoint/proxy. Confirm deployment docs/contracts: does the client need Cluster topology awareness, or does a proxy hide it completely? Never pick Cluster client vs. standalone client based purely on product branding.

## 16. Spring Boot and Lettuce: Using a Cluster-Aware Client

A Java application can use **Spring Data Redis** with **Lettuce** or another Cluster-capable driver. Configure bootstrap nodes, credentials, TLS, timeouts, max redirects, and topology refresh.

Conceptual example in Spring Boot:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      timeout: 300ms
```

This is an **example configuration**, not a copy-paste template for every environment. Property prefixes, TLS, username/password, and driver options depend on Spring Boot/Spring Data Redis versions, managed infrastructure, and secret management. Bootstrap endpoints must be **addresses actually reachable from the API**, not guessed node names from numbering.

### Configuring Topology Refresh for Lettuce

```java
import java.time.Duration;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

RedisClusterConfiguration cluster =
    new RedisClusterConfiguration(
        java.util.List.of("redis-a.internal:6379",
                          "redis-b.internal:6379",
                          "redis-c.internal:6379"));
cluster.setMaxRedirects(5);

ClusterTopologyRefreshOptions refresh =
    ClusterTopologyRefreshOptions.builder()
        .enablePeriodicRefresh(Duration.ofSeconds(30))
        .enableAllAdaptiveRefreshTriggers()
        .build();

ClusterClientOptions options = ClusterClientOptions.builder()
    .topologyRefreshOptions(refresh)
    .maxRedirects(5)
    .build();

LettuceClientConfiguration lettuce =
    LettuceClientConfiguration.builder()
        .clientOptions(options)
        .commandTimeout(Duration.ofMillis(300))
        .build();

RedisConnectionFactory factory =
    new LettuceConnectionFactory(cluster, lettuce);
```

This outlines **concepts that need configuration**, not a complete bean covering lifecycle, TLS, authentication, pooling, metrics, and version compatibility. Library versions may alter APIs/options; never copy code to production skipping integration tests.

### Why Enable Both Refresh Types?

- **Periodic topology refresh:** re-learns slot/role state on a schedule.
- **Adaptive refresh:** updates on redirect/role-change/connection signals supported by the driver.

Rate-limit refreshes to avoid control-plane storms when the cluster flaps. **Do not make every GET call `CLUSTER SLOTS`**: the local slot map is a critical optimization of Cluster clients.

## 17. Spring Cache Abstraction Does Not Automatically Understand All Sharding Effects

With `RedisCacheManager` and `@Cacheable`, applications can cache to Redis without manually calling `CLUSTER KEYSLOT`. When the connection factory uses a Cluster client, single-key routing is typically handled by the driver.

Example:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardV3",
    key = "#tenantId.toString() + ':' + #productId.toString()",
    unless = "#result == null"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

**Do not assume**:

- Spring `@Cacheable` creates cross-shard transactions.
- Spring manages version floors after DB commits.
- Any `@CacheEvict` propagates to all Caffeine JVMs.
- Two `CacheManager`s (Caffeine and Redis) automatically form an L1→L2 system.
- `sync=true` provides distributed single-flight when multiple JVMs miss together.
- `@Cacheable` enforces authorization when a method is bypassed by a cache hit.

### Watch Key Prefixes Carefully

Spring Redis Cache often prepends cache name/namespace prefixes per config. If you need a **hash tag** to co-locate two cache keys in the same slot, inspect the **final serialized key bytes**, not just the SpEL key in the annotation.

Conceptual example:

```text
regionA::product:{t-A:p-42}:data
regionB::product:{t-A:p-42}:floor
```

They share the tag if serializer and prefix preserve `{t-A:p-42}` intact. However, if a prefix accidentally contains an earlier valid hash tag, or the serializer encodes keys unexpectedly, slots may differ.

**Centralizing key/serializer design and checking with `CLUSTER KEYSLOT`** avoids bad assumptions during Spring upgrades.

## 18. Designing Cache Keys That Both Distribute Well and Match Business Scope

A product cache key needs every dimension affecting the value:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42:lang:vi
```

Components:

- **Service/domain** prevents collisions with other systems.
- **Environment** prevents dev/staging/prod from sharing data.
- **Schema/view version** supports rolling deployments.
- **Tenant** isolates tenant data.
- **ID, locale, filters, pagination** whenever they affect the output.

If atomicity between view and revision metadata is needed, design:

```text
catalog:prod:product:{tenant-A:p-42}:value:v3
catalog:prod:product:{tenant-A:p-42}:floor
```

Note that `{tenant-A:p-42}` forces **both value and floor of the same product** into one slot, which is intentional for CAS. Do not tag every key like this if operations are single-key reads, as tags can skew distribution in some models.

### Pagination and Query Keys

```text
catalog:prod:categoryPage:v2:t:A:c:c9:page:1:sort:popular:filterHash:xyz
```

Result pages can be cached independently. To invalidate an entire 100-page list across multiple slots atomically, Redis Cluster **does not provide a single cross-slot delete transaction**. Use generations/namespaces, event invalidation, and bounded staleness tolerance rather than stuffing all queries under one hot-slot hash tag.

**Never put raw bearer tokens/emails/PII in keys** if internal IDs, controlled hashes, or safe metadata suffice. Cache keys may appear in logs/traces; protecting data is a requirement from the start, not an afterthought.

## 19. Hash Slots and the "Hot Key" Problem

Suppose product `p-42` is read **12,000 times/second** across 24 API instances. Redis Cluster has 6 primaries, yet key `p-42` still belongs to **one slot, one primary owner**.

```text
Key p-42 -> Slot S -> Primary C
              |
         12,000 GET/s
```

Adding a 7th primary can offload other keys if slots are rebalanced, yet **will not split p-42's 12,000 GET/s into 6 parts**. If primary C becomes CPU/network-bound due to that key alone, other solutions are needed:

1. **Caffeine L1** in each JVM so most requests hit locally.
2. **Shrink payload size** via projections or separate read models.
3. **CDN/edge** for eligible content with clear auth/freshness contracts.
4. Replica reads only when **consistency permits**, understanding replication lag and driver routing.
5. Deliberately adjust data/partition modeling, without haphazardly duplicating keys and losing invalidation control.

### Distinguish Hot Key vs. Hot Slot

- **Hot key:** a single key accessed disproportionately often.
- **Hot slot:** a slot containing one or more keys generating high load.
- **Hot primary:** a primary overloaded by one/more slots or by memory/network/CPU.

A primary can run hot due to **a few huge keys** even at moderate QPS, or due to **one tiny key** read overwhelmingly often. Measure **GET/s, bytes/s, latency, and memory per node/slot**.

## 20. Sizing Memory by Primary, Not Cluster Average

Suppose Redis L2 must retain a valid **12 GiB** working set after payload + key overhead across 4 primaries.

If distribution were perfectly uniform:

\[
B_{\text{average primary}}=12/4=3\text{ GiB}
\]

But if the largest primary holds **1.5x the average**:

\[
B_{\text{hottest primary}}=3\times1.5=4.5\text{ GiB}
\]

Targeting at most 80% of cache budget for the working set on the hottest primary:

\[
B_{\text{cache budget}}\gtrsim4.5/0.8=5.625\text{ GiB}
\]

**This is an illustrative calculation**, not a hardcoded recommendation of 5.625 GiB per Redis node. It demonstrates why you should not set every primary to `maxmemory=3GiB` simply because 12/4 equals 3.

You must also add items **outside the logical cache budget**:

- Redis allocator/fragmentation and RSS.
- Client, replication, and AOF buffers.
- Persistence/fork/copy-on-write overhead if configured.
- Transient memory during migrations/reshards, warm-ups, and overlapping key versions.
- Reserve for failover and replica promotion roles.
- OS/container/sidecar memory.

A replica typically holds another **copy of the primary's data**; total physical cluster RAM is therefore larger than the total logical working set.

### Slots Do Not Guarantee Memory Balance

Redis distributes keys by hash slot, **not by byte count**. A slot with 100 huge values can consume more RAM than a slot with 100,000 tiny values. For effective rebalancing, measure **bytes/QPS per node**, not merely slot counts per node.

## 21. TTL and Eviction Operate Per Node/Shard

Redis keys take TTL via `EX`/`PX` or application policy:

```redis
SET "catalog:prod:product:{t-A:p-42}:value:v3" \
    "{\"revision\":18,\"name\":\"Balo\"}" EX 60

PTTL "catalog:prod:product:{t-A:p-42}:value:v3"

TTL "catalog:prod:product:{t-A:p-42}:value:v3"
```

In Redis Cluster, clients route `SET`/`PTTL`/`TTL` to the slot owner. When slots migrate via proper tooling, the goal is to transfer key state including remaining expiration; **do not treat resharding as an origin revalidation** or renew hard data deadlines.

### Two Causes of Entry Loss

1. **Expiration:** key reaches its TTL deadline.
2. **Eviction:** node runs low on memory budget per policy and evicts keys before TTL.

`maxmemory` and eviction policies are **per-Redis-node** configurations, not a cluster-wide self-balancing RAM pool. One primary can evict aggressively while another has spare RAM.

**`TTL=-1`** means the key exists with no expiration; **`TTL=-2`** means the key does not exist when the command runs. A `SET` path omitting expiration can accidentally strip TTL and retain data longer than contracted.

### Protecting Hard Freshness

A key freshly read from Redis after a reshard **does not mean the data was just verified in PostgreSQL**. With Caffeine L1, do not reset source age when copying:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 18,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": { "productId": "p-42", "name": "Balo" }
}
```

L1/L2 must preserve `hardExpiresAt` and enforce freshness SLOs. Physical TTL protects residency, yet **TTL alone never guarantees the source hasn't changed between checks**.

## 22. Post-Commit Invalidation in a Sharded Cluster

A writer updates the price of `p-42`:

```text
T0 PostgreSQL UPDATE product rev=18
T1 PostgreSQL COMMIT
T2 Consumer invalidates Redis key
T3 Reader cache miss -> reads appropriate origin version
```

If the Redis key maps to slot S on primary C, the Cluster client knows to send `DEL` to the primary owner, even after slot ownership changes.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant E as Invalidation consumer
    participant R as Redis Cluster
    participant API as Reader
    W->>DB: UPDATE rev17 -> rev18; COMMIT
    W->>E: Event ProductChanged rev18
    E->>R: DEL product key via Cluster client
    R-->>E: Deletion confirmed or key absent
    API->>R: GET product key
    R-->>API: MISS
    API->>DB: Load appropriate origin version
```

### Requirements Beyond Correct Routing

- **Post-commit events:** invalidating before commit can cause stale fills.
- **Proper retry/ack:** consumers hitting `MOVED`/`ASK`/transient failures must not drop events and ack success.
- **Caffeine L1:** deleting in Redis does not delete Caffeine entries across JVMs.
- **Derived keys:** product views, category lists, and search pages can span multiple keys across multiple slots.
- **Races:** an older reader may populate rev17 after the consumer deleted the key for rev18.
- **Replica lag:** reading from a DB replica might still lack rev18 even after Redis misses.
- **Freshness:** measure commit-to-visible; correct routing alone does not prove freshness.

If consistency requires blocking stale fills, add revision floors/generations and appropriate atomic write guards. If transactional invariants are required, verify at the authoritative source rather than relying on cache.

## 23. Caffeine L1 + Redis Cluster L2: Two Different Problems

A multi-tier architecture:

```mermaid
flowchart LR
    APP1[API A] --> L1A[Caffeine A]
    APP2[API B] --> L1B[Caffeine B]
    APP3[API C] --> L1C[Caffeine C]
    L1A -->|miss| RC[(Redis Cluster L2)]
    L1B -->|miss| RC
    L1C -->|miss| RC
    RC -->|miss handled by app| DB[(PostgreSQL)]
```

Redis Cluster **distributes L2 keys across multiple primaries**. Caffeine **avoids Redis round-trips** for hot keys per JVM. However:

- Redis Cluster **does not manage** L1 caches in JVMs.
- A Redis `DEL` **does not broadcast** invalidation to Caffeine.
- A Caffeine miss plus Redis L2 miss can cause **multiple JVMs to query the DB concurrently**.
- Redis Cluster resharding **does not require flushing all L1s**, because slot owner changes do not mean business data changed.
- During a Redis outage, valid L1 hits can still be served; L1 misses need bounded fallbacks.

### Spring Cache Does Not Automatically Chain Two Tiers

Configuring both `CaffeineCacheManager` and `RedisCacheManager` does not automatically build a "try Caffeine, on miss try Redis, then promote" pipeline. A multi-tier adapter must define explicitly:

```text
read:
    L1 hit still valid? -> return
    L2 hit still valid? -> maybe promote L1 -> return
    source load -> put L2 if eligible -> maybe put L1

invalidate:
    after DB commit -> L2 invalidation
    -> handle L1 copies via designed mechanism
```

These steps need proper **sourceRevision, hard deadlines, tenant scope, admission, and source load protection**. Redis Cluster only solves **L2 sharding/routing**, not the full caching strategy.

## 24. Cache Stampede When One Slot or Many Keys Miss Together

A hot key in Redis Cluster expiring can still trigger a stampede:

```text
24 JVMs simultaneously:
    Caffeine L1 miss
    Redis L2 miss
    -> 24 DB queries for the same product if each JVM only does local single-flight
```

Redis L2 is a **shared cache**, yet on a miss it **does not automatically coalesce 24 loaders into one**.

Options to consider:

1. `Caffeine.get(key, loader)` or `LoadingCache` to coalesce per key **within one JVM**.
2. **Redis distributed locks** or coordinators if origin loads are very expensive and cross-JVM duplicates exceed budgets.
3. **Version guards/fencing** so an older leader does not overwrite a newer leader's cache entry.
4. **Refresh-ahead** for hot keys, keeping hard deadlines.
5. **TTL jitter** so keys do not expire simultaneously.
6. **Bulkheads/rate limits** when Redis Cluster is unavailable and requests hit the origin.

### Co-locate Locks and Payloads When Needed

```text
catalog:product:{t-A:p-42}:data
catalog:product:{t-A:p-42}:load-lock
```

Using the same hash tag supports Lua/transactions per key when needed. However, **locks on Redis Cluster do not guarantee exactly-once**. Leases can expire, clients can lose ACKs, or primaries can fail over. Never use this lock in place of DB financial/inventory transactions.

### Distributed Coordination Does Not Cure Hot Cache Hits

If a Redis primary chokes on **12,000 hits/second** of one key, distributed locks on the miss path will not reduce GET volume. Prioritize **Caffeine L1, payload reduction, or valid read distribution** in that case.

## 25. When Topology Changes, What Must the Application Know?

Distinguish three events:

| Event | Redis Cluster Change | What the App Needs |
| --- | --- | --- |
| **Reshard** | Some slots move from primary A to D | Follow `ASK/MOVED`, refresh slot map |
| **Failover** | Replica promoted, owner/role changes | Reconnect, refresh topology, handle uncertain writes/TTLs |
| **Node/network unavailable** | Some slots or whole cluster unreachable | Timeouts, retry budgets, bounded fallbacks, no fake NOT_FOUND |

A read-path flow:

```mermaid
flowchart TD
    A[GET Redis key via Cluster-aware client] --> B{Result}
    B -->|Value| C[Check schema, revision, deadline]
    B -->|Nil| D[Cache MISS]
    B -->|Redirect/temporary| E[Driver routes/refreshes/retries within budget]
    E --> F{Valid result?}
    F -->|Yes| B
    F -->|Budget exhausted| G[CACHE_UNAVAILABLE]
    C -->|Valid| R[Return value]
    C -->|Not fresh enough| H[Load origin meeting consistency]
    D --> H
    G --> I{Fallback allowed?}
    I -->|Yes, source budget available| H
    I -->|No| J[Degraded response or error]
    H --> K[Version-aware cache fill if safe]
    K --> R
```

**A Redis timeout is not a Redis nil.** When cache is unavailable, the application should not write negative caches or return 404 just to mask errors. For data requiring transactional verification, if the origin also fails, fail closed per contract.

## 26. Quantifying Load Distribution

Suppose an API receives **60,000 requests/second**, with 90% Caffeine L1 hit rate:

\[
Q_{\text{L2}}=60{,}000\times(1-0.90)=6{,}000\ \text{GET/s}
\]

If Redis Cluster has 3 primaries and key traffic is uniformly distributed, each primary averages roughly:

\[
Q_{\text{average primary}}\approx6{,}000/3=2{,}000\ \text{GET/s}
\]

Yet that is only an average. If 60% of L2 GETs hit one key, the primary owning that key's slot takes alone:

\[
Q_{\text{hot-key}}=6{,}000\times0.60=3{,}600\ \text{GET/s}
\]

on top of all other keys in its slots. You cannot assert each primary gets exactly 2,000 GET/s.

Assuming an L2 hit rate **on L1 misses** of 97%, simplified origin load:

\[
Q_{\text{DB}}\approx6{,}000\times(1-0.97)=180\ \text{loads/s}
\]

This model ignores refreshes, retries, coalescing, multi-key requests, failovers, and evictions. **Do not add 90% + 97%**: the two hit rates have different denominators.

### Load Surge During Redis Outage

If Redis L2 is unavailable while L1 stays at 90% hits, roughly **6,000 req/s** may need fallback. If the DB only tolerates **500 source loads/s**, the application must apply **bulkheads, single-flight, timeouts, and degradation**; never let all traffic flood the DB.

Sharding helps Redis during normal operation; it **does not protect the origin during a cluster-wide outage**.

## 27. Observability: Measuring Slots, Nodes, Clients, and Business Metrics

| Layer | Metric/Signal | Question |
| --- | --- | --- |
| **Cluster** | `cluster_state`, slots assigned/ok/fail | Is the cluster ready per its own status? |
| **Cluster** | Slot ownership, migrating/importing | Which primary owns each slot, is resharding active? |
| **Node** | GET/SET QPS, network in/out | Which node/slot is running hot? |
| **Node** | `used_memory`, RSS, `evicted_keys` | Does the working set fit each primary? |
| **Node** | CPU, latency, blocked clients | Are there bottlenecks beyond RAM? |
| **Replication** | Replica lag, backlog, sync events | Does failover risk data loss or stale reads? |
| **Client** | `MOVED`/`ASK` rate | Is topology changing or slot map stale? |
| **Client** | Topology refresh success/failure | Are clients learning new owners? |
| **Client** | `TRYAGAIN`/`CLUSTERDOWN`/timeouts | Are there transient errors or unavailability? |
| **Client** | Retry/redirect counts, deadline exhaustion | Are there loops or oversized budgets? |
| **Cache** | L1 hit, L2 hit, miss, unavailable | Are sharding and L1 reducing origin load? |
| **Origin** | DB QPS, query p99, pool usage | Is there a miss storm after topology changes? |
| **Freshness** | Source revision gap, commit-to-visible | Are stale values served despite correct Redis routing? |
| **Security** | Cross-tenant validation failures | Are cache keys scoped incorrectly? |

Do not create metric labels per raw key or tenant ID, as cardinality can explode. Use cache region, node/slot summaries, and bounded top-K sampling, alongside protections for sensitive data.

### Also Measure Request Latency

A Redis `MOVED` can add a round-trip. During resharding, client topology refreshes and key migrations can raise **p95/p99**. Measure **end-to-end API latency**, not just Redis node `PING`, because user-facing p99 also includes queues, origin fallbacks, and serialization.

## 28. Runbook for Designing or Scaling Redis Cluster

### Before Deployment

1. **Group keys/regions:** single-key, multi-key, atomicity needs.
2. **Minimize hash tags:** co-locate only keys genuinely needing same-slot operations.
3. **Measure working set:** bytes/key, hot keys, expected QPS, TTL/eviction.
4. **Budget per primary/replica:** skew, headroom, failover, and reshard peaks.
5. **Verify Cluster-aware driver:** bootstrap, `MOVED/ASK`, topology refresh, TLS/ACL.
6. **Check networking:** all advertised node addresses reachable from applications.
7. **Check origin protection:** DB bulkheads, single-flight, and fallback budgets during Redis outages.
8. **Prepare canaries/tests:** scale-out, failover, restarts, key version rollouts.

### During Resharding or Topology Changes

- Monitor redirects, `TRYAGAIN`, timeouts, and p99.
- Do not flush all cache keys merely because some slots change owners.
- Do not treat `MOVED/ASK` as business misses.
- If multi-key commands hit `CROSSSLOT`, fix the design; do not retry endlessly.
- Do not open unbounded origin loads when Redis errors.
- Watch target nodes: memory/network/CPU can rise as they accept slots.
- For invalidation consumers, retain incomplete events until processed per contract.
- If rollback is required, coordinate with Cluster ops; **never move slots from business services**.

### After Completion

- Confirm all 16,384 slots are assigned/serving as expected.
- Confirm client slot maps updated and redirects returned to baseline.
- Measure per-primary memory/QPS, hotspots, TTLs, and evictions.
- Measure total DB QPS and cache hits as cold keys/shards warm up.
- Verify data is not stale beyond SLO; invalidation/revision guards still work.
- Re-measure autoscaling/cold starts and update runbooks with findings.

## 29. Engineering and Fault-Injection Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Two normal keys with similar names | Do not assume same slot; check `CLUSTER KEYSLOT` |
| Three keys sharing `{t-A:p-42}` | Same slot |
| Keys using empty `{}` | Do not assume empty tag applies |
| Keys for different tenants | Data/negative cache never mixes tenants |
| 100,000 keys with tenant tag | Detect hot slot and redesign scope |
| Add primary D | Total slots remain 16,384; slot ownership shifts |
| Slot S migrates from A to D | Client handles `ASK` properly during transfer |
| Client holds stale map after migration | `MOVED` leads to new owner/topology refresh |
| `TRYAGAIN` during migration | Bounded retry with backoff |
| Redis returns `CLUSTERDOWN` | Cache unavailable, not `NOT_FOUND` |
| New node advertises unreachable IP | Clear network error, alert triggered |
| Standalone client connects to a Cluster node | Test catches incomplete redirect handling |
| Cross-slot multi-key MGET | Rejected or client-split, never assumed cross-slot atomic |
| Lua value + floor in different slots | `CROSSSLOT`/appropriate error; fix key/tag |
| Lua value + floor in same slot | Single-slot atomicity verified |
| Redis failover after cache put ACK | Do not assume writes/floors are strictly durable |
| Delayed Redis replica reads | Stale data not served to requests requiring `minRevision` |
| Cache key TTL expires right after reshard | Valid miss; origin load stays controlled |
| Redis key evicted on one primary | Do not assume DB lost data; bounded reload |
| Caffeine L1 still has rev17 after L2 DEL | Freshness policy detects/bounds staleness |
| Loader rev17 finishes after rev18 invalidation | Version guard/floor blocks when required |
| 24 JVMs miss hot key together | Local coalescing and origin bulkheads protect |
| Cluster-wide Redis outage | DB not flooded; proper degraded responses |
| Multi-MiB value on hot shard | Evaluate projection/L1/CDN per auth rules |
| Rolling deploy changes key schema | Versioned keys/compatible serializers |
| `@Cacheable` runs on one JVM | Do not assume auto-invalidation to other JVMs |
| Metrics use raw keys as labels | Cardinality remains bounded |

Routing/failover cases should run against a **real test Redis Cluster or representative environment**. Mocking Redis strings in one JVM cannot reproduce `ASK/MOVED`, hash slot migration, node failover, or Cluster-advertised addresses.

## 30. Hands-On Exercise: Scaling from Three to Four Primaries

An e-commerce platform has:

```text
Spring Boot API: 24 JVMs
Caffeine L1: 10-second TTL
Redis Cluster L2: 3 primaries + 1 replica per primary
PostgreSQL: authoritative source

Traffic:
  Total 60,000 GET/s
  L1 hit = 90%
  Conditional L2 hit on L1 misses = 97%
  One product p-42 accounts for 60% of GETs reaching L2

Memory:
  Cluster-wide Redis L2 working set = 12 GiB
  Currently three primaries have skewed memory across keys/slots

Plan:
  Add primary D
  Migrate a subset of slots from A/B/C to D
  Invalidation events arrive right while p-42's slot is migrating

Constraints:
  Displayed product views must meet freshness SLO
  Checkout/inventory deduction must verify at origin
  Redis unavailability must not send over 500 loads/s to DB
```

### Questions

1. How many slots does Redis Cluster use before and after adding D?
2. What is the slot formula for a normal key? How does a hash tag change the hash input?
3. If A/B/C initially own the illustrative ranges 0–5460, 5461–10922, 10923–16383, what is the total slot count?
4. After adding D, does the hash slot of `product:p-42` change if **key bytes stay identical**?
5. If p-42's slot moves A → D, when might the cache client see `ASK` and `MOVED`?
6. Upon seeing `ASK`, why must the client send `ASKING` and not immediately update permanent ownership?
7. Do `product:{t-A:p-42}:value` and `product:{t-A:p-42}:floor` share a slot? Why?
8. If every key uses tag `{tenant-A}`, what happens when a tenant has 2 million keys and very high QPS?
9. With 60,000 GET/s and 90% L1 hit, roughly how many GET/s reach Redis L2?
10. If 60% of L2 GETs hit p-42, how many GET/s hit that key alone? Does adding a primary split that key automatically?
11. With 97% L2 hit on L1 misses, what is the simplified origin load in loads/s?
12. If Redis is unavailable while L1 stays at 90% hit, how do you stop 6,000 req/s from hitting a DB limited to 500 loads/s?
13. Writer commits rev18 then consumer `DEL` hits `MOVED`. May it ack the event and skip invalidation?
14. Reader rev17 read before commit and arrives late after `DEL`; what is the risk? Does correct hash slot routing prevent it?
15. If primary A fails over, why might a newly promoted replica lack recent writes/DELs?
16. Which metrics indicate whether adding D improved memory/QPS without hurting p99 or freshness?

### Calculation Notes

**Hash slots:** always **16,384 slots**. Adding a primary changes **owners**, not the slot function. The three illustrative ranges sum to \(5{,}461+5{,}462+5{,}461=16{,}384\) slots.

**Redis load:**

\[
Q_{L2}=60{,}000(1-0.90)=6{,}000\text{ GET/s}
\]

**Hot key p-42:**

\[
Q_{\text{p-42}}=6{,}000\times0.60=3{,}600\text{ GET/s}
\]

**Origin load:**

\[
Q_{\text{DB}}\approx6{,}000(1-0.97)=180\text{ loads/s}
\]

Calculations assume one lookup/load per request and omit retries, refreshes, multi-key batches, or errors.

**Outages:** during a Redis outage, 6,000 L2 lookups can turn into 6,000 fallback attempts. You must apply single-flight, DB load limits, timeouts/backoff, business prioritization, and degraded/error responses when budgets run out; **never leave origin queries unbounded**.

**Consistency:** `ASK/MOVED` are purely routing. `DEL` on the right node still requires post-commit invalidation, revisions/floors against stale fills, and managing Caffeine L1 across JVMs. Checkout/inventory transactions use the authoritative source.

### Redis Cluster Design Checklist

- [ ] Understand fixed 16,384 slots and key → slot → primary mapping.
- [ ] Know CRC16/XMODEM on full keys or hash tags.
- [ ] Use `CLUSTER KEYSLOT` to verify actual keys/tags.
- [ ] Do not lump whole tenants into one hash tag merely for easy MGETs.
- [ ] Intentionally co-locate via tags only keys requiring joint atomicity.
- [ ] Multi-key commands/Lua/transactions obey slot constraints.
- [ ] Cluster-aware Redis client with proper redirect/timeout/topology refresh settings.
- [ ] Advertised node endpoints reachable, TLS/ACL fully configured.
- [ ] Distinguish `MOVED`, `ASK`, `TRYAGAIN`, `CROSSSLOT`, nil, and unavailable.
- [ ] Plan resharding/failover and test on a real cluster.
- [ ] Size memory/QPS by hottest primary, not just average.
- [ ] Do not treat replicas and failover as strong consistency with the database.
- [ ] TTL, eviction, invalidation, and version guards designed alongside cache keys.
- [ ] Do not treat Caffeine L1 as self-synchronizing when Redis L2 changes.
- [ ] Single-flight/backpressure and Redis outage fallback budgets in place.
- [ ] Measure p95/p99, Redis/DB QPS, node memory, redirects, and commit-to-visible.
- [ ] Never use Redis cache as the final transactional decision source.

## Conclusion

**Redis Cluster shards caches by mapping each key into one of 16,384 hash slots, and mapping that slot to its owning primary.** The CRC16 formula and hash tag rules keep key placement stable as node counts change. To scale, the system **migrates slots across primaries** without changing slot counts; clients must understand topology and handle **`ASK`/`MOVED`** properly.

Hash tags are powerful for placing related keys in the **same slot** for multi-key operations or CAS, yet **overly broad tags** create hot slots and defeat sharding. An atomic command on one Redis primary does not mean cross-shard transactions or strong consistency with PostgreSQL. Thus, for distributed caching to genuinely deliver value, combine **Cluster-aware clients, key design, TTL/eviction, post-commit invalidation, source revisions, Caffeine L1, stampede protection, and bounded fallbacks**, then measure **per-primary memory/QPS, p95/p99, and data freshness**.
