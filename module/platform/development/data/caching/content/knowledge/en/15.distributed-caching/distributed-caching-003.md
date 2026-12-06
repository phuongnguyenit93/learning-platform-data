# Key Distribution with Hashing and Consistent Hashing

> **Module:** DATA_CACHING · **Chapter:** Distributed Caching

When a single Redis instance or single-process cache runs out of memory and throughput, a system can **partition cache keys across multiple nodes**. Immediately, a question arises: which node should a request reading `course:735` go to? If the node count changes due to scaling, maintenance, or failures, how do we prevent most keys from changing locations and causing requests to cache-miss all at once?

Two common approaches are **hash-based partitioning** and **consistent hashing**. Both use a hash function to turn a key into a partitionable value; the crucial difference lies in **how hash values map to nodes** and **how many keys must change owners when the node set changes**.

In the **DATA_CACHING** module, the goal is to reduce latency and data-source load while controlling **correctness, freshness, and capacity**. Splitting a cache into multiple shards enables scale, but also brings challenges around cache keys, TTL, eviction, invalidation, replicas, node failures, cache stampedes, and operational observability. This lesson builds the model from scratch, illustrates it with hash rings and Java code, and connects it to Redis Cluster, Caffeine L1, and Spring Cache.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Explain hashing a **canonical cache key** to route to a shard.
2. Calculate and compare key movement for `hash(key) mod N` vs. consistent hashing when adding/removing nodes.
3. Describe the hash ring, token positions, the next clockwise node, and **virtual nodes**.
4. Distinguish **key distribution**, **replication**, **failover**, **quorum**, and **invalidation**.
5. Identify hot keys, skew, heterogeneous node capacities, topology changes, and resharding risks.
6. Understand that Redis Cluster uses **16,384 hash slots**, not a classic client-computed consistent hashing ring.
7. Design metrics and tests to verify key movement, load balance, correctness, and performance.

## 2. Why distribute a cache?

An application with 20 million cache keys, averaging 1 KiB per value, already needs roughly **19.1 GiB of raw value data**, excluding keys, indexes, TTL metadata, allocator overhead, replication, and fragmentation. If all keys sit on one node, that node may run out of RAM or network bandwidth. Introducing multiple shards lets us split the load:

~~~mermaid
flowchart LR
    C["API requests"] --> Router["Shard router"]
    Router -->|"Subset of keys"| A["Cache node A"]
    Router -->|"Subset of keys"| B["Cache node B"]
    Router -->|"Subset of keys"| D["Cache node C"]
    A --> Source["Data source"]
    B --> Source
    D --> Source
~~~

For example, `course-public:v3:t17:id735:vi` routes to node B; every request with the same cache key must resolve to **the same node B** while topology is unchanged. When B hits, no origin query is needed. When B misses, the loader reads the origin and puts the value into **the right shard**.

### 2.1. What needs to be ensured

- **Determinism:** the same key and shard configuration produce the same node choice.
- **Reasonably even distribution:** keys and traffic do not pile onto one node excessively.
- **Stability on topology changes:** adding/removing nodes does not relocate all keys.
- **Correctness:** cache hits never mix tenants, permissions, schemas, or stale versions.
- **Resilience:** failed nodes have a defined fallback/read path and recovery strategy.
- **Operational cost:** know how many keys must move, what happens during transfer, and how much origin load rises.

No hash function automatically guarantees all of the above. In particular, **a hash only picks where a key lives**—it does not determine whether a value is valid, within TTL, or shareable.

### 2.2. Three distinct concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Partitioning / sharding** | Which shard does the key belong to? | `course:735` belongs to shard B |
| **Replication** | How many copies of the shard/value exist? | B has a standby replica on C |
| **Cache hierarchy** | In what order do requests check L1/L2? | Local Caffeine before Redis shard B |

A multi-node cluster **does not implicitly have replicas**. A Redis primary–replica setup may have standby copies without **splitting keys** into multiple shards. An L1/L2 system may also combine both sharding and replication at L2.

## 3. Canonicalize keys before hashing

If two requests represent the same object differently, hashing will produce different locations. Therefore, **canonicalizing cache keys** is the first step.

Example:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

This key includes:

1. **Namespace/projection:** `course-public`, separating public DTOs from enrollment entitlements.
2. **Contract version:** `v3`, isolating cache value format and semantics.
3. **Tenant:** `tenant=17`, preventing data mixing across organizations.
4. **Locale:** `locale=vi`, separating content by language.
5. **Identifier:** `id=735`.

For query/filter caching, sort field names and normalize values consistently. For example:

~~~text
?category=42&sort=latest&page=0
?page=0&sort=latest&category=42
~~~

These two URLs may represent the same query and should not generate **two different keys** without reason. You can serialize parameters in a fixed order and hash long filter clauses before appending them to the key.

### 3.1. Routing hashes do not replace security

Hashing is not an authorization check and **does not make sensitive data safe**. Requests with the same `courseId` but different tenants, pricing tiers, or authorization scopes may need distinct keys. Never include raw access tokens in keys/metrics/logs. Never use a hash value as proof that a user is authorized to read cached data.

### 3.2. What clients must agree on

- UTF-8 encoding rules, case sensitivity, and normalization if needed.
- Formatting of numbers, dates, locales, delimiters, and escaping.
- Hash algorithm name and version.
- Node/token list and topology version.
- Collision handling, wrap-around, and cases where a key belongs to no valid partition.

Two applications reading the same distributed cache with different algorithms or key encodings will miss constantly or write to unintended shards.

## 4. The simple approach: hash(key) mod N

Suppose there are `N` nodes numbered `0` through `N-1`:

~~~text
hashValue = H(canonicalKey)
shardId = hashValue mod N
~~~

With four shards and a hash result `H(key)=18`:

~~~text
18 mod 4 = 2  => route key to shard 2
~~~

This is easy to implement when the shard count is **fixed** and all clients use the same node order. However, when `N` increases, modulo results change even for keys completely unrelated to the new node.

### 4.1. Example: four shards to five shards

| H(key) value | With 4 shards: `H mod 4` | With 5 shards: `H mod 5` | Shard changed? |
| ---: | ---: | ---: | --- |
| 5 | 1 | 0 | Yes |
| 6 | 2 | 1 | Yes |
| 7 | 3 | 2 | Yes |
| 8 | 0 | 3 | Yes |
| 9 | 1 | 4 | Yes |
| 10 | 2 | 0 | Yes |
| 11 | 3 | 1 | Yes |
| 12 | 0 | 2 | Yes |

The table intentionally picks consecutive hash values to show the effect. With a uniform hash moving from `N` to `N+1`, **roughly `N/(N+1)` of keys change shard ID** when keeping the modulo node list order. Moving from 4 to 5 shards, about **80%** of keys can relocate. This ratio depends on the node-identification method and uniformity assumptions; it is not an exact mandatory figure for all datasets.

### 4.2. Consequences for cache-aside

If a system already holds 10 million entries and changes modulo from 4 to 5:

~~~text
Before: key K lives on shard A
After:  key K routes to shard B
~~~

Without **data migration** or a controlled fallback read from the old location during transition, B will miss even though A still holds K's bytes. Mass misses can trigger a **cache cold-start storm** on the database. Meanwhile, stale keys occupy RAM on the old shard until TTL/eviction.

### 4.3. When is modulo still appropriate?

- The number of **logical partitions is fixed**, while the physical node list can change independently.
- The keyspace is small or reloading the cache is cheap.
- The system uses a `logicalPartition → physicalNode` mapping layer so replacing nodes does not force changing `N`.
- Frequent shard-count scaling is not needed.

For instance, fixing 1,024 logical buckets and moving buckets between nodes when scaling is much more stable than directly changing `hash(key) mod physicalNodeCount`. This is a step closer to **hash slots**.

## 5. Consistent hashing: moving fewer keys when nodes change

**Consistent hashing** maps both **nodes** and **cache keys** onto a circular hash space. Each node has one or more token positions. A key is assigned to **the first node whose token follows the key clockwise**; if past the last token, it wraps around to the first token.

Suppose an illustrative hash space spans 0 to 99:

~~~text
                 0 / 100
                  |
           A@10   |                  B@35
                 ( token ring )
           D@90                      C@70

Rule: move in ascending order: 0 -> 10 -> 35 -> 70 -> 90 -> 0.
Key at H=20  -> B@35.
Key at H=55  -> C@70.
Key at H=95  -> A@10 (wrap-around).
~~~

This is a simplified hand-calculable example. Real systems use large hash spaces (such as 64-bit, 128-bit, or wider depending on the algorithm), not just 100 positions.

### 5.1. Concrete mapping table

| Key | H(key), illustrative | Walk clockwise to | Owner node |
| --- | ---: | --- | --- |
| K1 | 5 | 10 | A |
| K2 | 20 | 35 | B |
| K3 | 55 | 70 | C |
| K4 | 80 | 90 | D |
| K5 | 95 | Past 99 then to 10 | A |

Each node owns **the key range immediately preceding its token** on the ring. For instance, B@35 owns hashes in **(10,35]**, and C@70 owns **(35,70]**.

### 5.2. Adding node E at position 50

~~~text
Before: A@10 -> B@35 -> C@70 -> D@90 -> (wrap to A)
After:  A@10 -> B@35 -> E@50 -> C@70 -> D@90 -> (wrap to A)
~~~

Before adding E, range **(35,70]** was owned by C. After adding E:

- Range **(35,50]** moves from C to E.
- Range **(50,70]** stays with C.
- Ranges of A, B, and D do not change.

K1 (H=5), K2 (20), K3 (55), K4 (80), and K5 (95) in the table above all keep their previous owners; only a key K6 with H=45 moves from C to E. The key property is that **only a slice of the hash space is affected**, rather than most keys changing shard IDs.

### 5.3. Removing node C from the ring

If C@70 drops off the ring:

~~~text
... B@35 -> E@50 -> C@70 -> D@90 -> ...
~~~

Range **(50,70]**, previously owned by C, is reassigned to the next node, D@90. Other ranges do not change owners. Keep in mind: **changing logical ownership does not mean data automatically moved**. If C fails completely without a replica, C's cached data cannot be read from D merely because the algorithm points to D; D must reload from the origin or be restored from a copy.

## 6. How many keys actually move?

With equal-capacity nodes, well-distributed hash positions, and many virtual nodes, scaling from `N` to `N+1` nodes shifts an **expected `1/(N+1)`** of keys to the new node. When removing one of `N` nodes, roughly `1/N` of keys are redistributed.

| Change | Modulo by physical node count | Well-balanced consistent hashing |
| --- | --- | --- |
| 4 → 5 nodes | ~80% of keys change shard ID | ~20% of keys change owner |
| 9 → 10 nodes | ~90% of keys change shard ID | ~10% of keys change owner |
| 10 → 9 nodes | Most keys may change shard ID | ~10% of keys previously on removed node |

These ratios are **ideal expectations**, not guarantees for every ring. A ring with few tokens can be heavily skewed and cause a new node to receive much more or less than expected.

### 6.1. Why is consistent hashing useful for caching?

When adding a node, most cache keys continue to be read from their old nodes, **preserving hit rate**. Keys that changed owners can miss and reload from the origin (or have bytes transferred before cutover). Compared to modulo with changing `N`, topology-induced misses are usually much lower if the algorithm and migration process are right.

### 6.2. Separate "key movement" from "data movement"

- **Key movement:** the routing decision for key K changes from A to B.
- **Data movement:** K's value/TTL/version is actually copied to or reloaded at B.
- **Ownership cutover:** clients begin sending GET/SET for K to B.

If you only update the membership ring and direct requests to B, keys that changed owners will miss. For purely rebuildable caches, **accepting misses** can be a reasonable strategy. For large working sets and expensive origins, controlled **warm migration/rebalancing** is needed.

## 7. Virtual nodes: making the hash ring more balanced

If each physical node has only **one token**, the sizes of owned intervals can vary wildly. For example, A holds 5% of the space while B holds 45%; key counts and memory become imbalanced even with a good hash function.

**Virtual nodes** (*vnodes*) solve this by creating multiple tokens per physical node:

~~~text
node A -> H("A#0"), H("A#1"), H("A#2"), ...
node B -> H("B#0"), H("B#1"), H("B#2"), ...
node C -> H("C#0"), H("C#1"), H("C#2"), ...
~~~

When routing a key, find the next clockwise token and return the **physical node** that owns it. Spreading many tokens around the ring gives each node many small segments instead of one huge segment.

~~~mermaid
flowchart LR
    K["Hash cache key"] --> T["Find token >= H(key)"]
    T --> V["Virtual token B#17"]
    V --> P["Physical cache node B"]
    P --> R["GET/SET with TTL and sourceVersion"]
~~~

### 7.1. There is no single "right default" vnode count

Values like 16, 64, or 128 vnodes/node are only examples. More tokens usually yield a more uniform distribution, but increase ring table entries, token management overhead, and rebalancing complexity. Test against **real data and key popularity** rather than picking a number just because it is common.

### 7.2. Heterogeneous node capacities

If A has twice as much RAM as B, you may want A to take more keys. One approach is **weighted vnode allocation**: A gets more tokens than B proportional to capacity weight. However, a hash ring that balances **key count and hash space** does not automatically balance CPU, memory bytes, or QPS. A few keys with large payloads or heavy traffic can still cause skew.

### 7.3. Tokens must be stable

Base tokens on a **durable node identity** or persist tokens in topology metadata. Do not seed from ephemeral ports, mutable IP addresses, or unstable node list ordering without a migration plan. If an instance restarts with a different token identity, the system can mistakenly treat it as a new node and relocate huge batches of keys.

## 8. Hash-ring routing pseudocode

~~~text
buildRing(physicalNodes, vnodesPerNode):
    ring = sortedMap()  # token -> physicalNode
    for each node in physicalNodes:
        for i from 0 to vnodesPerNode - 1:
            token = H("node:" + stableNodeId(node) + ":" + i)
            ring.insertUnique(token, node)
    return ring

owner(cacheKey, ring):
    if ring is empty:
        return NO_AVAILABLE_SHARDS
    keyHash = H("key:" + canonicalCacheKey(cacheKey))
    token = ring.ceilingKey(keyHash)
    if token does not exist:
        token = ring.firstKey()   # wrap-around
    return ring[token]
~~~

In a real system, the router also needs a topology version, health status, retry/failover policy, and a distinction between *owner mapping* and *available replica mapping*. Avoid letting different clients use uncoordinated rings.

### 8.1. Java illustration of the algorithm

The snippet below demonstrates **deterministic routing**, not a production-ready distributed cache. It truncates SHA-256 to 128 bits for token positions and uses a `TreeMap` to find the next token:

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public final class ConsistentHashRing {
    private final NavigableMap<BigInteger, String> tokens = new TreeMap<>();

    public void addNode(String stableNodeId, int virtualNodes) {
        if (virtualNodes <= 0) {
            throw new IllegalArgumentException("virtualNodes must be positive");
        }
        for (int i = 0; i < virtualNodes; i++) {
            BigInteger position = hash128("node:" + stableNodeId + ":" + i);
            String old = tokens.putIfAbsent(position, stableNodeId);
            if (old != null) {
                throw new IllegalStateException("Token collision or duplicate node");
            }
        }
    }

    public String owner(String canonicalKey) {
        if (tokens.isEmpty()) {
            throw new IllegalStateException("No cache nodes configured");
        }
        BigInteger position = hash128("key:" + canonicalKey);
        Map.Entry<BigInteger, String> next = tokens.ceilingEntry(position);
        return (next != null ? next : tokens.firstEntry()).getValue();
    }

    private static BigInteger hash128(String input) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(input.getBytes(StandardCharsets.UTF_8));
            return new BigInteger(1, Arrays.copyOf(digest, 16));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~

Usage example:

~~~java
ConsistentHashRing ring = new ConsistentHashRing();
ring.addNode("redis-a", 64);
ring.addNode("redis-b", 64);
ring.addNode("redis-c", 64);

String key = "course-public:v3:tenant=17:locale=vi:id=735";
String nodeId = ring.owner(key);
// Dispatch GET/SET to the client/connection for physical nodeId.
~~~

**Important limitations of this example:**

- `addNode` must not be called concurrently with `owner` on the same `TreeMap` without publishing an immutable snapshot or proper synchronization. Build the complete ring and **atomically swap the topology snapshot**.
- A 128-bit hash collision is very unlikely, yet cannot be assumed impossible; the example explicitly fails instead of silently overwriting a token.
- Clients must use the **exact same token list and `stableNodeId`s**; if clients build different rings, GET and SET can hit different nodes.
- `owner` only selects a logical node; connect/retry, node failures, timeouts, replication, TTL, CAS/invalidation, migration, and metrics are not implemented.
- In practice, a fast non-cryptographic hash with proven distribution quality can be used; SHA-256 here is easy to explain, though not necessarily optimal for CPU.

### 8.2. Why avoid hashes with varying seeds?

Some runtimes use hashes with randomized seeds or encodings that vary across versions/languages. If apps A and B differ in `H`, the same key routes to **two different shards**. Lock down the algorithm/seed/encoding and put hash changes through a versioned migration process; do not treat changing the hash function as a data-neutral internal refactor.

## 9. A hash ring does not solve replication or failover

The hash ring assigns an **owner** to a key; surviving a node failure requires deciding on **replicas** or a strategy to reload from the origin.

### 9.1. Options when an owner node fails

| Design | When shard owner dies | Trade-off |
| --- | --- | --- |
| **No replica, rebuildable cache** | Keys on that shard miss; router/orchestrator selects reload target per new topology | Simpler, but incurs cold misses and higher origin load |
| **Maintained replicas** | Can read/route to replica if consistency policy permits | Costs RAM/bandwidth; must handle replication lag and failover |
| **Shared durable source as fallback** | When cache is unavailable, read database/service | Risk of DB overload if multiple shards drop together |
| **Time-bounded stale fallback** | Serve old copy if business allows and hard cutoff has not passed | Never use for permissions/sensitive state |

Do not write "when node A dies, just read the next node on the ring" as a guarantee that data remains intact. The next node only **inherits logical ownership**; whether it has the value depends on prior successful replication/migration.

### 9.2. Replication factor differs from virtual node count

`128 vnodes/node` does not mean a key has 128 replicas. Vnodes are **routing positions** of one physical node. Replication factor `RF=2` means each key has **two physical copies** under the chosen policy. If picking successor tokens to place copies, **skip other tokens belonging to the same physical node**; never store two replicas of a key on the same machine and consider it fault-tolerant to node loss.

### 9.3. Quorum/consistency does not come from hashing

Some datastores use read/write quorums, version vectors, leader election, or other consistency protocols. Those are **replication and read/write coordination policies**, not built-in properties of consistent hashing. With Redis used as cache-aside, explicitly define primary/replica topology, read preferences, and invalidation; do not infer from a hash ring alone that reads will always return the latest copy.

## 10. Adding nodes: rebalancing and cutover

Suppose a cluster currently has A/B/C/D and is about to add E. Keys assigned to E by the new ring previously lived on the old nodes. A relatively safe process for a rebuildable cache:

1. **Freeze current topology:** all routers know ring version `g19`.
2. **Compute target topology:** add E's tokens to produce ring `g20`, estimate the key range changing owners.
3. **Choose transfer mode:** let moved keys miss and reload, or prewarm/migrate bytes for still-valid keys/versions.
4. **Guard concurrent writes:** use generation/epoch or dual-write/conditional-put rules if using a transition phase.
5. **Controlled cutover:** routers adopt the new topology; monitor how many clients remain on g19.
6. **Monitor and clean up:** check hit/miss, origin load, Redis memory, and old data; clean up old-generation keys per TTL/plan.
7. **Contractual rollback:** if E fails mid-cutover, know whether to revert to the old ring or continue on g20 and reload onto the replacement node.

### 10.1. Two transition strategies

| Strategy | How it works | Suitable for | Risks |
| --- | --- | --- | --- |
| **Lazy refill** | Switch routing; keys moving to E miss and load | Rebuildable caches with strong origin | Cold-miss burst, higher DB QPS |
| **Eager migration/prewarm** | Copy value/TTL/version from old owner to E before cutover | Hot working sets, expensive origins | Copy cost, races with updates, risk of copying stale entries |

Migrating a value must **never reset freshness**. If an entry only has 10 seconds left until its hard cutoff, moving it from A to E must not make it "fresh for 5 minutes" just because E just `SET` the key.

### 10.2. Topology versions prevent two rings from writing chaotically

If API A uses ring `g19` while API B uses `g20`, the same `course:735` could be written in two places during transition. For rebuildable caches, a brief miss window may be acceptable, but you must avoid **reading back very old entries** or overwriting in the new namespace.

You can attach `topologyGeneration` to routing/sessions or key namespaces, along with TTL cleanup of old data. However, topology generation alone does not prove the source record is fresh; if a loader reads a lagging replica, it can still write a stale value to the new shard. Independently enforce `sourceVersion`/commit watermarks.

### 10.3. Adding a node should not trigger a cluster-wide cache stampede

Even if only 20% of keys change owners, 20% of 10 million keys is still **2 million keys** at risk of cold misses. Enforce source concurrency limits, prioritize prewarming hot keys, ramp traffic, monitor the origin, and ensure circuit breakers/fallbacks. An algorithm that moves fewer keys **reduces risk**, rather than eliminating it.

## 11. Node failures: membership and network state

If cache node B suddenly stops responding, routers must decide:

- Mark B **unavailable** immediately and use fallback mapping?
- Is there a replica fresh enough to return a result?
- If no replica exists, do requests read the origin or return an error?
- How long until declaring B dead rather than transiently congested?
- When B returns, may old bytes still on B be served?

### 11.1. Avoid flapping ownership back and forth

A node oscillating between healthy and unhealthy can cause topology to thrash, keys to bounce back and forth, and hit rates to collapse. Use failure detectors, hysteresis/debounce, timeouts, and rejoin/resync procedures. A returning node should not resume ownership with **unreconciled stale values** after another node wrote newer values.

### 11.2. Network partitions and split brain

If two groups of clients believe different topologies, the same key can exist on two shards. Consistent hashing does not merge them. For rebuildable cache data, you can fail closed/bypass to origin or use fencing/versioning to avoid serving wrong copies. For critical origin data, consistency must be decided by the actual datastore, not the hash ring.

## 12. Hot keys and skew: even key distribution does not guarantee even load

A good hash function spreads **key counts** fairly evenly. Yet traffic is rarely uniform:

~~~text
Shard A: 25% of keys, 65% of QPS because it holds one hot key
Shard B: 25% of keys, 12% of QPS
Shard C: 25% of keys, 11% of QPS
Shard D: 25% of keys, 12% of QPS
~~~

A single key `course:735` receiving 20,000 requests/second still has **one owner on the ring**, regardless of virtual node count. Increasing vnodes does not spread requests for **one key** across multiple nodes.

### 12.1. Mitigations for hot keys

- Use **Caffeine L1** on API instances so most requests hit locally, reducing QPS to the owning shard.
- For eligible data, use replicas/near-caches with valid read policies to distribute read traffic.
- Split cache keys/values for genuinely different workloads, but do not arbitrarily duplicate a key for random reads without proper invalidation.
- Refresh-ahead/SWR with hard cutoffs helps avoid sudden miss spikes for public data.
- Coalesce loaders per key to avoid stampedes when a shard misses.
- When a node overloads, consider adjusting weights/tokens or isolating hot keys under dedicated versioned routing with controlled migration.

**Do not treat replication as magic:** if every replica must sync writes, or stale reads are disallowed, adding replicas can raise consistency costs. Measure p95/p99, QPS, network, memory, and freshness.

### 12.2. Skew by value size

1 million small-payload keys are completely different from 1 million 1 MiB blobs. Balancing by key count is only a first indicator; inspect **bytes used, eviction rate, CPU, network, and read/write QPS** per node. A node with fewer keys but many large blobs can run out of RAM before others.

## 13. Redis Cluster: hash slots, not a self-managed hash ring

Redis Cluster divides the keyspace into **16,384 hash slots**, numbered 0 to 16,383. Conceptually:

~~~text
slot = CRC16(key) mod 16384
      = CRC16(key) & 16383
~~~

Each slot is then assigned to a Redis primary in the cluster. When adding nodes, Redis can **reshard by moving a subset of slots** between primaries without changing the `CRC16(key) mod 16384` formula. This is **sharding via a fixed set of logical slots**, not the classic client-built consistent-hash ring from Section 8.

~~~mermaid
flowchart LR
    K["Cache key"] --> H["CRC16 / hash tag -> slot 0..16383"]
    H --> M["Cluster slot map"]
    M --> A["Primary Redis A"]
    M --> B["Primary Redis B"]
    M --> C["Primary Redis C"]
~~~

### 13.1. Slot example and scaling

~~~text
Slots 0..5000        -> Redis A
Slots 5001..10000    -> Redis B
Slots 10001..16383   -> Redis C
~~~

When adding Redis D, the operator/cluster manager transfers some slots from A/B/C to D. **Keys do not change slots**, but **slots get a new owner**. Redis Cluster clients must understand the updated slot map to route to the right node, rather than applying `hash(key) mod redisNodeCount`.

### 13.2. Hash tags put multiple keys into the same slot

Redis Cluster supports hash tags via the substring inside valid curly braces. For example:

~~~text
cart:{user-991}:summary
cart:{user-991}:items
~~~

Both keys share the tag `user-991` and map to the same hash slot. This helps when certain multi-key operations must execute within the **same slot**.

**Caution:** Hash tags do not mean keys share a TTL, system-wide transactions, or automatic co-invalidation. Do not put every key into a common tag like `{all}`: they will all pile into one slot and create a **hot slot**, defeating distribution.

### 13.3. MOVED, ASK, and multi-key operations

- Cluster-aware clients use the slot map and may receive a `MOVED` redirect when slot ownership changes.
- During resharding/migration, `ASK` can occur as part of slot transfer mechanics.
- Certain multi-key operations or transactions/scripts are restricted to the same hash slot; never assume atomic execution across keys scattered over multiple slots.
- Never permanently hardcode `slot → server` mappings; clients/drivers must refresh topology and enforce bounded timeouts/retries.

With Spring Data Redis and Redis Cluster, configure a cluster-aware client properly. When implementing cache-aside, applications typically let the Redis client manage slot routing instead of maintaining their own hash ring over Redis primaries.

### 13.4. Sentinel and Cluster differ

| Component | Focus | Splits keys across multiple shards? |
| --- | --- | --- |
| **Redis standalone** | Single server or cache endpoint | No |
| **Redis Sentinel + primary/replica** | Monitoring, failure detection, and failover for that deployment | Does not automatically shard keys |
| **Redis Cluster** | Sharding via 16,384 slots, with cluster topology/failover | Yes |
| **Client-side consistent hash over independent Redis nodes** | App/proxy picks shard | Yes, but you own topology/migration/failover |

Do not confuse "Redis with replicas" with "sharded Redis Cluster." And do not layer a custom consistent-hash router on top of a Cluster client without clear justification: two routing layers complicate operations without adding benefit.

## 14. Caffeine L1, Redis L2, and the data source

A practical architecture:

~~~text
API instance A -> Caffeine L1 A -+
                                 +-> Redis Cluster (hash slots) -> Source DB
API instance B -> Caffeine L1 B -+
~~~

Here:

- **Caffeine L1** does not choose a Redis shard; it simply checks keys in its own JVM heap.
- **The Redis Cluster client** computes slots and locates the owning node on an L1 miss.
- **Database/source** is read only when both L1 and L2 miss or a request needs freshness verification.
- A source update may require invalidating the Redis slot key and all affected Caffeine L1s.

### 14.1. Where is the hash ring used?

If a project runs **multiple independent standalone Redis instances** (not Redis Cluster), consistent hashing can be used in the application or a proxy to pick shards. If using **Redis Cluster**, prefer client slot routing. If using a specialized cache service, partitioning semantics may differ completely; read the exact contract of the system in use.

### 14.2. Spring Cache does not automatically provide tiering

`@Cacheable` invokes a `Cache` provided by a `CacheManager`. If the manager provides a Redis Cache, it uses Redis; if it provides a Caffeine Cache, it uses local cache. **`CompositeCacheManager` usually picks the first manager that has a cache with that name**, rather than automatically executing `L1 miss → L2 hit → fill L1`.

To get true L1/L2 behavior, use a decorator/custom Cache or service with explicit rules for:

- `get` L1 then L2, then source.
- `put` writing to both tiers when appropriate, with version/deadline.
- `evict` and fan-out invalidation.
- Preserving TTL/freshness without resetting when copying L2 → L1.
- Redis failures, cache miss storms, and multi-instance concurrency.

## 15. TTL, invalidation, and concurrent topology changes

An entry on Redis shard C may look like:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:03:00Z",
  "value": {
    "title": "Cache Design"
  }
}
~~~

### 15.1. Do not reset TTL when moving shards

Suppose the key was loaded at 09:00 with a hard cutoff at 09:03. If resharded at 09:02:50, the value on the new node **has only 10 seconds left to be served**, not three fresh minutes just because of a new copy.

In Redis Cluster, reshard/migration commands use Redis mechanisms to transfer keys while the application can store a separate logical deadline. With a custom client-side ring, preserve or recompute **remaining TTL** rather than applying the default TTL as if it were a fresh origin load.

### 15.2. Invalidation with multiple copies

If the source commits version 43:

~~~text
Primary DB commits v43
  -> Invalidate Redis cache entry on current slot/shard
  -> Fan-out invalidation to Caffeine L1 A/B/...
  -> Prevent old loaders from writing v42 onto new owner
~~~

If a mutation affects queries/pages/counts, invalidate all **dependent entries**, not just the object key. If an instance misses a pub/sub message, local TTL/generation checks/resync must guard freshness per contract. Distributed hashing **does not automatically broadcast invalidations**.

### 15.3. Stale fill during resharding

~~~text
Loader R starts reading source version 42 under ring g19.
Writer commits version 43, invalidates key, and bumps group generation.
Router shifts some keys to ring g20.
Loader R finishes late and attempts to SET version 42 on the new node.
~~~

Without conditional puts/fencing, version 42 can land on the new shard with a fresh TTL. Solutions must verify **topology generation, `sourceVersion`, and key scope** at publish time. A CAS that only compares against an existing value **is insufficient** to catch an old version when the target shard is empty.

### 15.4. Redis outages and the database source

When a Redis shard fails, all keys on that shard can miss simultaneously. If every API instance bypasses straight to the database, the origin can get swamped. Enforce short bounded Redis timeouts, circuit breakers, per-key single-flight, bulkheads/origin concurrency limits, and optional post-recovery prewarming. Never turn cache unavailability into `NOT_FOUND`.

## 16. Comparison with rendezvous hashing

Besides a consistent-hash ring, there is **rendezvous hashing** (*highest-random-weight hashing, HRW*). For each key, it computes a score for **every node**, then selects the node with the highest score:

~~~text
owner(key, nodes):
    return argmax_node H(key, stableNodeId(node))
~~~

When node E is added, only keys where E scores higher than all old nodes change owners—achieving minimal key movement similar to consistent hashing. Rendezvous hashing does not need a successor lookup on a ring, though a basic router computes scores across nodes per lookup (optimized variants exist).

| Criterion | Consistent hash ring | Rendezvous hashing |
| --- | --- | --- |
| Principle | Hash key and find next clockwise token on ring | Pick node with highest hash score for key |
| Balance | Uses many vnodes/weighted tokens | Can use weighted HRW with an appropriate formula |
| Routing cost | Lookup token in a sorted table | Score node list in the basic form |
| Node changes | Moves keys in affected token intervals | Moves keys where added/removed node changes the winner |
| Fits with Redis Cluster | Does not replace slot routing | Also does not replace slot routing |

This lesson focuses on consistent hashing, though knowing HRW exists helps you pick the right algorithm when building a custom router. Neither needs to be implemented manually if Redis Cluster or a managed cache already provides stable partitioning and migration.

## 17. Observing load balance and routing stability

To evaluate whether hashing is effective, do not just count keys.

| Logical metric | Unit/breakdown | Question |
| --- | --- | --- |
| `cache_keys_per_shard` | Keys / physical node | Is key distribution overly skewed? |
| `cache_bytes_per_shard` | Bytes / node | Is a node near RAM limit despite few keys? |
| `cache_requests_per_shard` | GET/SET QPS | Is there a hot shard? |
| `cache_latency_per_shard` | p50/p95/p99 | Is a node slow due to network/CPU? |
| `cache_hit_ratio_per_shard` | Hit/miss | Did topology changes cause cold misses? |
| `evictions_per_shard` | Count / reason | Which shard is short on RAM? |
| `topology_version_distribution` | Routers per ring/slot map version | Are any clients still on old topology? |
| `reshard_keys_moved_total` | Keys/bytes moved | Is rebalancing within budget? |
| `slot_migration_duration_seconds` | Slot transfer duration | Is any migration stuck? |
| `route_redirects_total` | `MOVED`/`ASK` or equivalent redirects | Are client slot maps stale? |
| `source_reads_after_rebalance` | DB reads/s | Did resharding trigger a miss storm? |
| `stale_fill_rejected_total` | Blocked puts | Are old loaders trying to write to new owners? |
| `invalidation_lag_seconds` | Commit → cache invalidation | Which copies stay stale too long? |
| `hot_key_topk_requests` | Top keys via safe sampling | Is load skew due to key popularity or hashing? |

These are suggested metric names; map them to Micrometer, OpenTelemetry, Prometheus, and your Redis Cluster metrics. Never put full keys, user IDs, or tokens into high-cardinality **metric labels**; investigate hot keys via sampled tracing/logging with masking and proper access controls.

### 17.1. Measuring key movement on topology change

With a representative sample of 100,000 canonical keys, you can measure:

~~~text
before[k] = owner(k, ringOld)
after[k]  = owner(k, ringNew)

movedKeys = count(k where before[k] != after[k])
movementRatio = movedKeys / totalSampledKeys
~~~

Check **per-shard distributions** before/after and estimated bytes/QPS moved, not just `movementRatio`. A key sample may look balanced by hash yet be heavily skewed by request rate. Use real traffic or workload simulations with realistic hot-key distributions.

## 18. Testing the algorithm and migrations

### 18.1. Properties to verify with tests

1. **Determinism:** the same key and topology always pick the same owner.
2. **Wrap-around:** a key whose hash exceeds the last token wraps to the first token.
3. **Keyspace balance:** with a sufficiently wide key distribution, equal-weight nodes receive reasonable shares.
4. **Minimal movement:** adding/removing a node only moves keys affected according to the algorithm.
5. **Virtual-node ownership:** multiple tokens of the same physical node still map to the same physical owner.
6. **Capacity weight:** higher-weight nodes receive key shares close to target when using weighted vnodes.
7. **Stable topology:** all clients use the same algorithm, seed, and membership version.
8. **Collision handling:** tokens are not silently lost on hash collisions.

### 18.2. Failure-mode matrix

| Case | Setup | What to prove |
| --- | --- | --- |
| Modulo 4 → 5 | Fixed key sample | Most keys change shards as predicted |
| Ring 4 → 5 | Add node with stable tokens | Much lower movement; adequate balance |
| Remove node | Remove one owner | Only keys of that owner are logically remapped |
| Ring wrap-around | Key hash greater than last token | First token selected properly |
| Physical node with many vnodes | Ring with 64 tokens/node | Computes physical owner and avoids confusing with replica count |
| Weighted nodes | A has double B's capacity | Key/byte split approaches weights under test conditions |
| Skewed router topology | API A on g19, API B on g20 | Cutover policy prevents misreading/overwriting old data |
| Node dies mid-migration | E loses connection | Fallback/retries do not loop or cause origin storm |
| Old loader arrives late | R loads v42, writer commits v43, owner moves | Does not overwrite cache v43 |
| Redis Cluster reshard | Slots move from A to D | Client updates slot map and handles redirects |
| Cross-slot multi-key | Two keys in different slots | API errors/routes properly without assuming atomicity |
| Hot hash tag | Many keys share one tag | Hot-slot/QPS skew alert fires |
| Stale Caffeine L1 | Redis L2 already evicted | Authorization/freshness is not bypassed |
| Origin replica lag | Primary at v43, replica at v42 | Does not publish v42 for requests needing v43 |
| Cache outage | Many keys miss together | DB stays within origin concurrency budget |
| Tenant isolation | Two tenants with same ID | No data mixing and no improper loader coalescing |
| Negative cache after create | Sentinel existed before CREATE | Does not return false 404 past SLO |

### 18.3. Controlled node-change test

~~~text
T0: Generate 100,000 fixed canonical keys; compute owners on ring g19.
T1: Add node E to metadata, build ring g20.
T2: Recompute owners for all 100,000 keys, measure movementRatio.
T3: Estimate key bytes/QPS moving to E.
T4: Prewarm a set of hot keys or enable rate-limited lazy refill.
T5: Cut over routers to g20 safely; measure redirects/misses/DB QPS.
T6: Use a barrier so a g19 loader finishes late after cutover.
ASSERT:
  - No stale version written into new namespace violating SLO.
  - No requests hang indefinitely when a shard is unavailable.
  - Hit ratio, p95/p99, RAM, and origin stay within budget.
  - System has a rollback/reconciliation path if cutover fails.
~~~

With a real Redis Cluster, test migrations using an integration/staging cluster; do not project custom token-ring assumptions onto Redis slot management. Never intentionally break production to prove an algorithm.

## 19. Case study exercise

An online learning platform has 12 million cache keys for courses and query results, running 8 Spring Boot instances. Redis L2 currently has **4 independent shards**, routed by a custom gateway using `hash(key) mod 4`; each JVM has a Caffeine L1 with a 15-second TTL. A PostgreSQL primary takes writes, and a read replica serves cache misses. Next month a 5th shard is needed, while an "active class view" feature has a few hot keys receiving up to 15,000 GET/s.

The engineering team proposes:

- Immediately change `hash(key) mod 4` to `mod 5` across all APIs.
- Do not migrate old data since the cache can reload from the DB.
- Add 64 vnodes/shard while keeping modulo to "reduce movement."
- When a shard fails, forward GETs to the next numerically indexed node and treat it as a replica.
- Monitor only Redis hits/misses, without measuring per-shard QPS or source versions.

**Questions:**

1. Why could changing `mod 4` to `mod 5` cause most keys to cache-miss?
2. With 12 million keys, roughly how many keys change owners under modulo vs. balanced consistent hashing? Is this the number of key bytes that must be copied?
3. Do virtual nodes help if routing still uses `hash(key) mod 5` instead of actually finding the successor on a token ring?
4. Why doesn't the "next" shard automatically have a replica when an owner fails?
5. Propose how to construct stable keys, ring/token metadata, and virtual node selection for the cluster.
6. How do you prewarm a set of hot keys without causing a database stampede?
7. Will a 15,000 GET/s hot key automatically be split evenly by increasing virtual nodes?
8. If a loader reads a lagging replica after a DB commit and writes to a new shard, how do you prevent it?
9. If migrating from 4 standalone Redis instances to Redis Cluster, how does routing differ?
10. Pick at least six metrics and five test cases proving movement, load, freshness, and resilience.

### 19.1. Solution hints

**1.** Changing the modulo divisor changes the shard index for most hashes; old keys remain on old nodes so GETs to the new owner miss unless migrated.

**2.** Under uniform distribution assumptions: modulo 4 → 5 changes roughly **80%**, or 9.6 million keys. Balanced consistent hashing moves roughly **20%**, or 2.4 million keys. These are estimates of **keys changing routes**, not mandatory value copies of 9.6 or 2.4 million items: rebuildable caches can use lazy refill, prewarm, or migration depending on origin budget.

**3.** No. If the routing path is still `hash(key) mod 5`, building an unused token/vnode table changes **nothing** about movement. Virtual nodes only work when routing actually traverses the token ring.

**4.** Changing logical ownership does not create data on the next node. Surviving failures requires maintained replicas, or origin fallback/reloading with load limits and consistency policies.

**5.** Canonical keys with tenant/locale/projection/schema; `stableNodeId` and fixed hash algorithm/seed; build a ring with well-distributed tokens and versioned metadata, testing balance before cutover.

**6.** Identify top hot keys by traffic, prewarm in batches with rate limits/bulkheads, prefer sufficiently fresh origins, and preserve TTL/`sourceVersion`; coalesce duplicate loads across instances if needed.

**7.** No. A specific key still has a single logical owner; use Caffeine L1, eligible read-replica caching, or specialized hot-key architectures if needed—do not expect more vnodes to spread single-key QPS.

**8.** Use `sourceVersion`/commit watermarks or the primary for freshness-sensitive paths, topology generation, and conditional puts/fencing; do not load stale snapshots into new keys merely on cache misses.

**9.** Redis Cluster uses `CRC16 → 16,384 slots → slot owner` and reassigns slots when scaling; do not impose a custom consistent-hashing ring over Redis primaries. Cluster-aware clients must handle `MOVED/ASK`.

**10.** Measure keys/bytes/QPS/hit/evictions per shard, movement ratio, topology version, redirects, post-reshard DB QPS, `sourceVersion` mismatches, stale-fill rejects, API p95/p99, Redis latency, and invalidation lag. Test adding/removing nodes, wrap-around, owner crashes, g19/g20 clients, stale loaders, hot keys, negative caches, and Redis Cluster slot migrations.

## 20. Key distribution design checklist

~~~text
Are cache keys canonical (tenant, locale, filter, schema/permission scope)?
Are hash algorithm, seed, encoding, and version consistent across clients?
Are we using direct modulo, logical buckets, consistent ring, or Redis slots?
If node count changes, what is the actual key movement ratio?
Do virtual nodes actually participate in routing, or just sit in metadata?
Are token/node IDs stable across restarts, failovers, and IP changes?
How is the ring/slot map published, versioned, and cut over consistently?
Do nodes with different capacities need weighted tokens/weighted routing?
Have we measured key, byte, QPS, and hot-key distributions—not just key counts?
Does physical replica placement avoid shared failure domains?
Does a dead node genuinely have a replica, or only logical owner reassignment?
Does the router handle unavailable nodes, timeouts, retries, and hysteresis?
Does migration preserve loadedAt, hard cutoff, sourceVersion, and TTL?
Can an old loader SET after a DB commit/reshard?
Does fencing/CAS handle empty keys after invalidation too?
Is the origin a primary or a lagging replica? How is minVersion checked?
Do queries/pages/counts have dependency invalidation on the right shards?
Can L1 Caffeine hold stale values after a Redis shard evicts?
Does Spring Cache have a custom multilevel Cache or just CompositeCacheManager?
Does the Redis Cluster client support 16,384 slots and MOVED/ASK?
Do hash tags accidentally funnel all keys into a single hot slot?
Are multi-key operations placed in the same slot when required?
Can resharding trigger a cold-miss storm exceeding origin capacity?
Are prewarm/bulkhead/ramp and topology rollback planned?
Do dashboards separate per-shard QPS, bytes, hit ratio, and origin QPS?
Have we tested add/remove node, crash, network partition, hot key, and tenant scope?
Are freshness SLOs and authorization policies independent of hash routing?
~~~

**Takeaway:** **Hash partitioning** chooses where a cache key lives; **consistent hashing** lets the node count change while reassigning only a relatively small fraction of the keyspace. **Virtual nodes** smooth distribution on the ring, yet do not automatically solve hot keys, replication, or authorization. In **Redis Cluster**, actual routing is based on **16,384 hash slots** and slot resharding—not an application-built hash ring. When designing a distributed cache, you must simultaneously manage **key placement, source freshness, invalidation, topology changes, cache stampedes, capacity, and performance** to scale without sacrificing correctness.
