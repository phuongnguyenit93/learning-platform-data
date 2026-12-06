# Impact of Node Addition, Removal, and Rebalancing

> **Chapter:** Distributed Caching  
> **Module:** DATA_CACHING  
> **Focus:** Understand what happens when cache topology changes—from key mapping, data movement, network traffic, hit rate, and memory to availability and freshness; design safe scale-out/scale-in with Redis Cluster, sharded caches, and Caffeine L1.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **node addition**, **node removal**, **failover**, **resharding**, and **rebalancing** in a distributed cache system.
2. Explain why modulo-based key distribution remaps massively when node counts change, and how consistent hashing/rendezvous hashing can reduce the number of keys changing owners.
3. Distinguish **physical data movement** in Redis Cluster from **key-routing changes** in self-sharded applications, which can create cold caches.
4. Plan primary and replica additions/removals, budgeting for migration traffic, capacity headroom, hot keys, and p95/p99 impact.
5. Handle slot map updates, `MOVED`/`ASK` redirects, bounded retries, and uncertain states during rebalancing.
6. Protect read/write paths, Caffeine L1, TTL, invalidation, and revision/generation so stale data is not served and the origin is not overloaded.
7. Design tests and runbooks with stop criteria when changing topology on a real system.

## 1. Why must a distributed cache change topology?

A centralized cache on a single server is usually bounded by RAM, CPU, network, fault tolerance, and key-processing load. As the working set grows, the system needs more resources. Adding nodes is a way to **scale out**; removing nodes may be done to cut costs, replace hardware, or restructure the cluster.

In practice, "adding a node" can mean several different things:

- **Adding a primary/shard:** increases the number of nodes responsible for storing key partitions; usually requires moving some keys or updating mappings.
- **Adding a replica:** increases copies of a shard or redundancy/read capacity, without automatically increasing the shard's logical data capacity.
- **Adding an API instance with Caffeine L1:** increases local cache copies and clients hitting Redis; does not make Redis re-split keys automatically.
- **Adding a proxy/router:** changes the request path to the cache; does not necessarily change where data is stored.
- **Replacing a failed node:** may involve replication/failover before rebalancing.

**Starting point:** before asking "how many nodes?", ask **whether a node is a primary, replica, client, or local cache**, and who owns which keys.

### Illustrative topology diagram

```mermaid
flowchart TD
    U["Multiple API requests"] --> A["API A + Caffeine L1"]
    U --> B["API B + Caffeine L1"]
    A --> R["Redis Cluster routing"]
    B --> R
    R --> S1["Shard 1 primary"]
    R --> S2["Shard 2 primary"]
    R --> S3["Shard 3 primary"]
    S1 -. "Replication" .-> P1["Replica 1"]
    S2 -. "Replication" .-> P2["Replica 2"]
    S3 -. "Replication" .-> P3["Replica 3"]
    S1 --> D["DB / upstream on miss"]
    S2 --> D
    S3 --> D
```

The diagram shows logical flows only; in Redis Cluster, a capable client can connect directly to nodes and track the slot map—there is not necessarily a single physical router.

## 2. Foundational terminology

| Term | Meaning | Do not confuse with |
| --- | --- | --- |
| **Shard/partition** | A portion of the keyspace assigned to a resource group | A replica holding the same data |
| **Primary** | Node owning/handling write operations for specific partitions per topology | A node serving read-only replicas |
| **Replica** | Data copy of a primary, typically for redundancy/failover | Increasing logical partition count |
| **Scale out** | Increasing resources by adding nodes or shards | Adding RAM to one node |
| **Scale in** | Reducing resources by removing nodes/shards | Shutting down a node immediately without moving data |
| **Resharding** | Changing partition/key assignments across shards | Simply adding a replica |
| **Rebalancing** | Redistributing responsibility/data/load to meet balance goals | Guaranteeing every node has identical QPS |
| **Failover** | Switching roles so a replica replaces a failed primary | Planned scale out |
| **Hot key** | A key receiving a very high share of accesses or operations | A node with many keys |
| **Cold cache** | Requested key has no data yet where the request is looking | Business-expired key |

A cluster can be balanced in **partition count** while still imbalanced in **bytes, QPS, or CPU**. Therefore, rebalancing goals must be defined by workload, not just shard count.

## 3. Two key-distribution models to distinguish

### 3.1. Client/application self-sharding

The application chooses a shard using a function such as:

```text
node = nodes[hash(cacheKey) mod nodeCount]
```

For example, `cacheKey=product:t42:p17` is sent to Redis node B. If `nodeCount` changes, the application recomputes the result; a key that lived on B may now be queried from C even though C does not have the data yet.

This is a **key-mapping change**. Without a data-migration mechanism or controlled reads from the old location, the application will see heavy cache misses and reload from the DB. Old entries may continue occupying memory on old nodes until TTL/cleanup.

### 3.2. Redis Cluster managing hash slots

Redis Cluster has **16,384 hash slots**. Keys map to slots; topology specifies which primary currently owns each slot. When resharding, the cluster/orchestrator **moves keys of the transferred slots** to the destination primary, updates slot states, and updates routing.

This is not simply "changing a hash formula and accepting mass cache misses." When key transfer runs cleanly, cached data can stay present on the new shard, albeit with redirects, higher latency, or some requests retrying during transfer.

**Conclusion:** adding a node to a Redis Cluster with resharding **does not automatically mean 25% of data is lost**. Conversely, changing the node list in a homegrown sharding client without migration can trigger massive cold misses.

## 4. Why does modulo cause widespread remapping?

Suppose there are three nodes:

```text
A, B, C

owner(key) = hash(key) mod 3
```

When adding node D:

```text
A, B, C, D

owner(key) = hash(key) mod 4
```

With uniformly distributed hashes, many keys change owners even though we only wanted to offload roughly a quarter of the data to D. In a simple modulo model keeping the same node array order and hash function, the fraction of keys keeping their owner is roughly one quarter; about **75% of keys can change location** when scaling from three to four nodes.

The 75% figure is an observation for an **idealized 3 → 4 modulo model**; changing node array order, weights, hash function, or key distribution alters the outcome. It is not an official metric for Redis Cluster.

### Consequences without migration

- Requests look up a key on the newly computed node, while the value still sits on the old node.
- Cache misses spike suddenly and DB/upstream load surges.
- Stale keys remain on old nodes, wasting RAM.
- Two copies of the same key may exist in two places with different revisions.
- Rolling back to the old layout must be planned ahead so expired copies are not served.

Merely changing `nodes.length` in config and deploying all API instances simultaneously is a scale-out pattern prone to outages.

## 5. Consistent hashing reduces keys changing owners

A common technique is **consistent hashing**: mapping both nodes and keys onto a circular hash space. Each key selects the next eligible node according to the ring's rule.

```text
                  0
            .-----------.
        A  /             \   B
          |   hash ring   |
        D  \             /   C
            '-----------'
       (logical illustration, not to scale)
```

When adding D, ideally only keys in one newly assigned region need to move to D. With `N` uniform nodes, adding one node typically reassigns roughly `1/(N+1)` of the keyspace **if distribution is balanced**.

For example, adding a fourth node to three nodes: in an ideal model, roughly **25% of keys** change owners instead of modulo's 75%. This lowers migration cost or miss counts when topology changes.

### Virtual nodes and weights

Real hash spaces can be uneven if each physical node occupies only one point. Some systems use multiple **virtual nodes** per physical node:

- Smooths out data distribution.
- Allows stronger machines to own a larger share of the space.
- Supports migrating small chunks instead of one huge range.

However, virtual nodes also increase metadata, mapping computation, and coordination work. Measure actual bytes/QPS; many virtual nodes do not turn one hot key into multiple keys.

### Rendezvous hashing

Another option is **rendezvous hashing (highest-random-weight hashing)**: compute a deterministic score for each `(key, node)` pair and pick the node with the highest score. When adding/removing a node, only keys selecting the new node or previously owned by the removed node change owners, under the algorithm's rules and distribution.

Its advantage is not needing to manage a ring in the traditional way, though it requires a **stable, well-distributed** hash function, plus agreement on the node list, weights, and algorithm version across all clients. Do not use `String.hashCode()` or environment-dependent hashes as an unverified portable partitioning spec across polyglot services.

**Remember:** Redis Cluster uses *fixed hash slots and a slot→primary mapping*, not arbitrary per-client consistent-hash rings to pick Redis owners.

## 6. Calculation example: from three shards to four shards

Suppose a Redis Cluster has three primaries, each with one replica. Slot distribution before change:

| Primary | Owned slots (approx.) | Keyspace share |
| --- | ---: | ---: |
| A | 5,461 | 33.3% |
| B | 5,461 | 33.3% |
| C | 5,462 | 33.3% |
| **Total** | **16,384** | **100%** |

If adding primary D and balancing slots evenly across four primaries:

\[
16{,}384 / 4 = 4{,}096\ \text{slots/primary}
\]

D needs to receive about **4,096 slots**, or 25% of total slots. Under a roughly uniform key-to-slot distribution, moved keys may be near 25% of the keyset; if certain slots contain large values or hot keys, actual bytes and cost can deviate widely from that ratio.

### Data estimate

Suppose a cache holds 12 million keys with an average data footprint of 1.5 KiB/key:

\[
M_{\text{dataset}} \approx
12{,}000{,}000 \times 1.5\ \text{KiB}
\approx 17.17\ \text{GiB}
\]

In an ideal uniform distribution, each primary initially holds about 5.72 GiB of dataset; after scaling out, each primary holds about 4.29 GiB, excluding replication, fragmentation, and memory headroom.

Roughly 25% of logical data equals:

\[
M_{\text{moved}} \approx 17.17 \times 0.25
\approx 4.29\ \text{GiB}
\]

**Do not divide 4.29 GiB by NIC bandwidth to promise migration duration.** There are also protocol overhead, event-loop/locking overhead, key size effects, persistence, replication, CPU, live read/write traffic, hot-key updates, and deliberate throttling limits.

With one replica per primary, budget for replication impact, populating/catching up D's replica, and memory/resources across replicas; **logical key count does not equal total stored copies across the fleet**.

## 7. Adding a primary: what happens step by step?

A Redis Cluster scale-out plan typically follows conceptual stages:

1. **Capacity preflight:** measure memory, CPU, network, replication lag, evictions, and hot-key ratios on every shard.
2. **Prepare the new node:** proper security, network, persistence/replication, and monitoring configs; hold off on moving many slots yet.
3. **Join the node to the cluster:** cluster/clients recognize the topology according to provider capabilities.
4. **Select slots to move:** pull from multiple source primaries so data and load balance—not merely slot counts.
5. **Migrate slot keys:** coordinate migrating/importing states and copy/migrate keys using the cluster/resharding mechanism in use.
6. **Update ownership:** slot map changes; clients must find the new primary.
7. **Replica catch-up and observation:** inspect replication backlog, memory, P99, and origin QPS.
8. **Verify and close:** no slots stuck mid-transition, no looping redirect errors, valid data still reachable.

Do not treat **adding a process/node to the cluster** as synonymous with the dataset automatically balancing. Some systems require a separate resharding step; the new topology may exist while the new node owns no slots yet.

### Uneven distribution despite equal slot counts

Suppose one slot holds large keys for a tenant and receives 15% of read QPS. Moving that slot to D can overload D even though D owns only 25% of slots.

Consider at least **bytes, QPS/ops, CPU, key count, and operation types** when choosing slots to migrate.

## 8. Removing a primary: drain data first

For planned scale-in, do not shut down a primary while it still owns slots. A safe sequence:

1. Identify the node to remove and **the slots it owns**.
2. Verify remaining primaries have sufficient memory and throughput to absorb them.
3. Migrate subsets of slots/keys to destination primaries.
4. Wait for client routing to update, replicas to catch up, and metrics to stabilize.
5. Verify the departing node **no longer owns any slots to serve**.
6. Remove the node from topology per cluster/provider procedures; update service discovery and monitoring.
7. Monitor workload post-scale-in to ensure no eviction storm occurs.

### The reverse capacity math

If four primaries hold 17.17 GiB evenly, removing D forces the remaining three primaries to hold an average of 5.72 GiB—roughly a **33.3% dataset increase per primary** compared to before scale-in (assuming key count and distribution hold constant).

If each node is running near `maxmemory` with little headroom, scale-in can push Redis into eviction/`noeviction` before rebalancing finishes. Check process/container limits, replication buffers, fragmentation, and persistence overhead—not just payload size.

## 9. Planned scale-in differs from node-failure failover

**Planned scale-in** allows moving keys and shifting ownership before shutting down a node. **Failover** happens when a primary becomes unavailable and a replica is elected/promoted to primary by cluster mechanisms.

| Aspect | Planned scale-in | Primary failure/failover |
| --- | --- | --- |
| Goal | Reduce shard count or replace a node | Restore availability when a primary fails |
| Timing | Can be scheduled and throttled | Usually incident-driven |
| Data movement | Can reshard beforehand | Can promote an already-synced replica without moving the whole keyspace immediately |
| Client routing | Controlled updates | May hit timeouts/redirects during role change |
| Risk of lost updates | Depends on process and infrastructure | Asynchronous replication may miss recently ACKed writes before failure |
| DB origin | Minimal impact if migration preserves keys | Can see miss/fallback spikes before shard recovers |
| Completion condition | Departing node owns zero slots | Cluster restores valid owner and healthy replication |

**Warning:** standard Redis replication is asynchronous; failover can lose some of the latest cache writes. Because cache is a copy, the application needs an authoritative source and rebuild/repair mechanisms. Never use Redis Cluster failover as proof that business writes are durably committed.

A planned scale-out can also encounter a node failure mid-migration; runbooks must handle **failures overlapping with rebalancing**, rather than assuming the cluster always stays completely stable.

## 10. Redis Cluster: hash slots and client routing

Redis Cluster maps keys into 16,384 slots. Normally, the slot derives from the key's CRC16 modulo slot count; a **hash tag** inside curly braces can specify the substring used to compute the slot.

```text
slot = CRC16(key or valid-hash-tag) mod 16384
```

You can inspect a key's slot via Redis CLI:

```redis
CLUSTER KEYSLOT product:t42:p17
CLUSTER KEYSLOT cart:{t42:cart17}:summary
CLUSTER KEYSLOT cart:{t42:cart17}:items
```

Two keys sharing the valid hash tag `{t42:cart17}` map to the same slot per Redis Cluster rules. This is helpful for multi-key operations needing the same slot, but can also create a **hot slot** if the key group grows too large.

### Inspecting topology

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
CLUSTER INFO
```

Depending on version/client, APIs return shard/slot and node metadata in different formats. Applications should use a **cluster-aware client** to manage topology instead of parsing outputs manually and hardcoding owners in business logic.

**Do not** assume even slot distribution means even key counts, used memory, or QPS; slots are a logical partitioning layer.

## 11. Two crucial redirects: MOVED and ASK

In Redis Cluster, a client can receive a redirect when sending a request to the wrong node:

- **`MOVED`:** indicates the slot is currently owned by another node. A cluster-aware client should update or refresh its slot map and send the operation to the proper owner.
- **`ASK`:** a temporary redirect typically occurring during slot/key migration. The client sends the operation to the target node per protocol—usually preceded by `ASKING`—but **must not treat `ASK` as a reason to permanently update the slot owner**.

```text
Client has stale slot map
   |
   +-- sends GET(K) to node A
               |
               +-- MOVED(slot, B)
               |       -> refresh mapping, retry at B
               |
               +-- ASK(slot, B)
                       -> ASKING at B for this request
                       -> retry K at B, do not update mapping permanently
```

The diagram is conceptual; real Redis Cluster libraries handle redirect formatting and retry counts accordingly.

### Common mistakes when building custom clients

- Receiving `MOVED` and retrying endlessly against the old node.
- Receiving `ASK` and permanently updating the slot map before migration finishes.
- Leaving redirects/retries unbounded, causing long request hangs or load amplification.
- Treating every redirect as `CACHE_MISS` and calling the DB.
- Sending incompatible cross-slot pipelines/multi-key commands after topology changes.
- Failing to refresh cluster topology when DNS/node addresses change.

**Better approach:** use Lettuce/Jedis or a cluster-aware driver compatible with your stack; configure timeouts, redirect limits, and metrics instead of writing raw socket routing around a few sample responses.

## 12. During resharding, how are GET/SET requests affected?

Not all requests stall waiting for all data to move. While migrating a slot, Redis Cluster uses `MIGRATING` on the source and `IMPORTING` on the target. Depending on whether a key has moved yet, requests are served on the source or redirected to the target per protocol.

During that window:

1. Latency can rise due to redirects and key migration work.
2. Some requests may hit timeouts or retries if nodes are under heavy load.
3. Clients with stale topology may hit the wrong node until refreshed.
4. Migrating big/hot keys can cause CPU or network spikes.
5. Concurrent expirations, invalidations, and writes must follow provider semantics.
6. If migration fails, slots may remain in an incomplete state requiring recovery runbooks.

**Important distinction:** moving keys in Redis Cluster **normally preserves existing values**, rather than intentionally turning everything into misses to hit the DB. Still, overload or client errors during migration can increase misses/fallbacks and impact users.

### Avoid unnecessary "manual dual writes"

Applications using Redis Cluster should not decide "while slots are migrating, write to both node A and node B" over two plain connections. That easily breaks ownership protocols, creates duplicates/out-of-order writes, and complicates rollbacks. Let the cluster/driver handle routing and standard resharding flows.

## 13. The cold-data problem when changing mappings in self-sharding

With a system of **multiple independent Redis instances and an application-written router**, adding a node can route keys to a node that does not have values yet.

Example:

```text
Before:
K -> Redis B -> HIT revision 20

After client changes hash:
K -> Redis D -> MISS
                     -> DB LOAD revision 21
                     -> PUT Redis D revision 21

Redis B still has revision 20, while some older clients still read B.
```

This is a **dual mapping window**: different application versions can disagree on who owns a key. It is not the same as native Redis Cluster resharding.

### Migration approaches

1. **Cold migration:** switch router, accept misses and reload origin; simple, but risks a cache avalanche.
2. **Pre-copy/backfill:** populate keys on the new owner before shifting traffic; must handle concurrent updates during copy.
3. **Time-bounded dual read:** try new owner; on miss, try old owner and verify revision/expiry before repopulating.
4. **Controlled dual write:** only with version fencing, bounded duration, and per-target error handling; increases cost and is non-atomic.
5. **Generation routing:** attach version/generation to the mapping; advance phase pointers in a verified order.
6. **Adopt a cache with native sharding:** reduce custom migration logic if cost and operations justify it.

None of these make business data automatically consistent. When copying, guard against races with an origin that just committed a new revision.

## 14. Risks of dual reads during migration

A common trick:

```text
GET newOwner(K) -> MISS
GET oldOwner(K) -> HIT
PUT newOwner(K, oldValue)
RETURN oldValue
```

If the origin committed a new revision after `oldOwner` was populated, `oldValue` can be stale. Copying it to the new node with a fresh TTL extends how long stale data survives.

**A safer dual read needs:**

- Knowing the current routing generation and only falling back to `oldOwner` within an allowed window.
- Enforcing `minRevision` or source snapshot version when requests require freshness.
- Carrying over original remaining TTL/deadline; **never grant a fresh full TTL** to old data.
- Rejecting old payload schemas when projections/versions differ.
- A mechanism to stop fallback once old shards are retired.
- Monitoring `old-owner fallback` rates and stale-version mismatches.
- If an old value cannot be proven valid, **read the authoritative source or return an error**—never silently return stale cache.

### Example race to prevent

```mermaid
sequenceDiagram
    participant M as Migration job
    participant DB as Database
    participant W as Writer
    participant New as New shard
    M->>DB: Read revision 10
    W->>DB: COMMIT revision 11
    W->>New: Invalidate/publish revision 11
    DB-->>M: Revision 10 (finishes late)
    M->>New: Put revision 10
    Note over New: Blind put rolls back the newer version!
```

You need **version-aware publishing** at the receiving layer and generation fencing. Two separate commands (`GET revision` then `SET`) do not guarantee atomicity. If a key was deleted/evicted, comparing only against an existing entry lacks history: a generation/min-revision marker must live outside the entry when strict consistency is required.

## 15. TTL, expiry, and eviction during rebalancing

While transferring data between shards, entries do not stop expiring just because migration is running. TTL and eviction can change how many keys actually need moving or remain useful.

Things to make explicit:

- Already-expired entries do not need migrating as live entries.
- In Redis Cluster, proper key migration preserves expiry metadata; **migration must not be treated as an origin data refresh**.
- If an app copies from old owner to new owner via `GET + SET PX fullTtl`, it easily **extends lifetimes accidentally**.
- Replica lag and retries can cause clients to observe inconsistent states when reading from replicas.
- `maxmemory` evictions when a destination node lacks headroom can drop hot keys, increasing misses and DB QPS.
- TTL jitter spreads expiration timestamps, but does not fix mapping inconsistencies or stale data in dual reads.

### Measure both logical and physical state

In Redis, `PTTL`/`TTL` show a key's remaining lifetime, whereas `MEMORY USAGE` and `INFO memory` show footprint. `UNLINK` or migrating keys does not mean RSS drops immediately by payload bytes due to allocators and buffers.

If staleness **since DB commit** must be bounded, key TTL is not enough: you need invalidation or revision/generation checks against the authoritative source.

## 16. Caffeine L1 and Redis L2 when shards change

Suppose 20 API replicas each have Caffeine L1 backed by Redis Cluster L2. Adding a Redis primary and migrating slots mainly affects how **Redis clients find owners** and L2 serving capacity.

Things that **do not happen automatically**:

- Redis resharding **does not automatically evict** Caffeine entries inside JVMs.
- Caffeine L1 **is not** a Redis hash slot and is not redistributed across JVMs.
- Adding new API instances gives them cold L1s, without **necessarily** making Redis L2 cold.
- Changing Redis owners does not implicitly change business revisions; cache keys retain the same meaning if format and source are unchanged.

### Three cases when a request hits the API

| Case | Read path | What to check |
| --- | --- | --- |
| Valid L1 hit | Does not call Redis | Cache is still fresh per contract, not just TTL |
| L1 miss, L2 resharding | Cluster client follows redirects and gets HIT/MISS | Redirects/timeouts, retry limits, never convert errors into misses |
| L1 miss, L2 unavailable | May read origin with limits | Protect DB from avalanche when many API instances fall back together |

When invalidation events fire on DB updates, signals still need to reach all L1s or use resync/version checks. **Physical resharding** does not replace coherence between Caffeine and Redis.

### When scaling API instances

Adding API instances increases total L1 caches and can raise load on Redis/DB during warm-up. If each JVM holds 20,000 entries, adding 10 replicas can add up to 200,000 **locally cached** entries depending on key overlap and eviction. Budget heap and load limits even when the Redis slot map does not change.

## 17. Replicas, read routing, and freshness

Redis Cluster primary–replicas can improve resilience on node failures. However, reading from replicas carries constraints:

- Replication can lag behind the primary.
- Read-after-write may see stale data if the app reads an un-caught-up replica.
- During failover, nodes shift roles and clients must refresh topology.
- Some recently ACKed cache writes on the primary may not reach replicas before a crash; do not treat cache as durable business storage.
- If cache entries carry revisions, the read path can reject entries below `minRevision`, though knowing the current/latest revision still requires a trustworthy source.

**Do not infer:** "adding a replica = adding key storage capacity." Replicas hold duplicate copies, not distinct logical partitions across primaries. They also consume RAM, replication bandwidth, and sync resources.

For sensitive keys, prefer reading primary/verified cache or the DB source at decision points. Replica reads can be used for stale-tolerant content if the contract allows.

## 18. Multi-key operations and hash tags during resharding

Redis Cluster typically requires keys in certain multi-key commands/scripts to share the same hash slot. Example:

```text
cart:{t42:c17}:summary
cart:{t42:c17}:items
cart:{t42:c17}:price
```

These three keys share the hash tag `{t42:c17}` and land in the same slot, enabling same-slot operations.

However, putting every key of a tenant under `{t42}` can pin an entire large tenant onto one slot/hot shard. With skewed multi-tenant keyspaces, one hot tenant can exceed a single primary's CPU or network even when remaining slots look balanced.

### Limits to test

1. Multi-key Redis APIs can fail with `CROSSSLOT` if keys map to different slots.
2. Pipelining in cluster mode must be distributed/redirected per node by the driver; do not assume every command goes over one connection.
3. Scripts running inside Redis do not turn DB and Redis into an atomic transaction.
4. Moving a hot slot can spike p99; changing slot owner does not split **a single hot key**.
5. Changing hash-tag format in a new release moves slots for all keys; plan versioned rollouts.

Do not adopt broad hash tags merely for "easy multi-key operations" while ignoring load distribution consequences.

## 19. Hot keys, hot slots, and post-rebalance skew

Balancing 4,096 slots per primary does not guarantee balanced QPS.

For instance, a key `homepage:global` gets 80,000 GET/s while most keys get a few requests/second. All traffic for that key still hits **the same slot owner** under single-primary-per-key routing. Moving the slot containing that key only **moves the hotspot to another node**; it does not make one key get served by all four primaries.

Mitigations depending on the data:

- Use **Caffeine L1** to cut Redis QPS for hot keys, while controlling invalidation across all API instances.
- Use **read replicas** if lag is acceptable and the client/provider supports proper read routing.
- Use CDN/HTTP caching for public data with appropriate consistency policies.
- Split logical keys or redesign data models when business rules permit, avoiding broken atomicity and consistency.
- Isolate a noisy tenant/workload into its own pool if it degrades other tenants.
- Limit load when hot keys are evicted or invalidated.

### Measure what you are actually balancing

| Metric | Reflects |
| --- | --- |
| Slots/node | Logical partition allocation |
| Key count/node | Entry count |
| Used memory/node | Dataset size and overhead |
| Ops/s or GET/SET/s | Operation rate |
| CPU and event-loop latency | Processing pressure |
| Network throughput | Data and replication bandwidth |
| p95/p99 command latency | Cache operation experience |
| Big key/hot key sampling | Signs of intra-partition skew |
| Evictions/expirations per node | Capacity and lifecycle |
| Replication lag | Replica catch-up health |

A good rebalancing strategy does more than minimize keys moved; it also avoids **hot spots and headroom exhaustion**.

## 20. Bandwidth budgets and migration time

Suppose 4.29 GiB of logical data must move as in the earlier example. If we allocate only **20 MiB/s effective throughput** to migration so live traffic is unaffected, an idealized lower bound on copy time is:

\[
T_{\text{min}}\approx
\frac{4.29\times1024\text{ MiB}}{20\text{ MiB/s}}
\approx 220\text{ s}
\]

This is **not a production ETA**: real duration can be much longer due to command overhead, large keys, retries, concurrent writes, replication, reconfiguration, CPU/network contention, and deliberate throttling.

When choosing transfer speed:

- Source nodes must retain enough CPU/network to serve live requests.
- Destination nodes must have sufficient memory and bandwidth.
- Destination shard replicas must keep up during migration.
- RDB/AOF/replication buffers must retain headroom.
- The DB must withstand any induced misses/fallbacks without overloading.
- Longer migrations also prolong redirect windows and transient topology states.

### Units and estimate accuracy

Distinguish GB vs. GiB, payload size vs. Redis resident footprint, and NIC line rate vs. effective key-migration throughput. A 1 KiB value does not mean protocol, allocator, and replication overhead are also just 1 KiB.

## 21. Two milestones to track: topology converged and cache stabilized

After changing mappings, at least two kinds of "done" exist:

1. **Topology converged:** nodes/clients hold valid slot maps, migration state finishes, abnormal redirects stop.
2. **Cache service stabilized:** hit rate, p99 latency, DB QPS, memory, evictions, replica lag, and freshness return to acceptable levels.

In a successful Redis Cluster reshard, keys were moved so the cache can remain fairly warm once topology converges. With un-migrated custom sharding, topology may converge while **the new cache is still cold** and DB load stays elevated much longer.

Do not mark work "done" simply because the reshard command finished or the new node shows up on a dashboard. Verify end-to-end metrics under real traffic.

## 22. Spring Boot applications: use a cluster-aware client

With Spring Data Redis, let the client handle topology/redirects instead of connecting to a fixed node and computing owners with modulo.

Conceptual Java configuration example:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisNode;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Bean
LettuceConnectionFactory redisConnectionFactory() {
    RedisClusterConfiguration cluster =
        new RedisClusterConfiguration();

    cluster.setClusterNodes(List.of(
        new RedisNode("redis-seed-a", 6379),
        new RedisNode("redis-seed-b", 6379),
        new RedisNode("redis-seed-c", 6379)
    ));

    return new LettuceConnectionFactory(cluster);
}
```

**Implementation notes:**

- Hostnames are illustrative placeholders; production needs proper discovery, authentication/TLS, client options, and timeouts.
- Seed nodes are initial bootstrap points for cluster discovery; **they do not mean only these three nodes own all slots** after scale-out.
- Check periodic/adaptive topology refresh and redirect/retry settings for your Lettuce/Spring Data Redis version.
- `RedisTemplate`, `RedisCacheManager`, and serialization must be configured separately; this bean does not create a multi-level cache by itself.
- In containers/NAT, node addresses advertised by Redis must be reachable from clients. Discovering unreachable addresses causes failures even if seed connections succeed.

**Avoid** writing business code that fetches `CLUSTER NODES`, picks a node from a cached list, and pins it forever in a static map without refresh logic. Cluster-aware drivers are built to manage dynamic topology per their contracts.

## 23. Caffeine L1 does not auto-sync with resharding or origin updates

A service with:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, VersionedProduct> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

`ProductKey` and `VersionedProduct` are hypothetical types. This L1 is independent per JVM.

When Redis reshards:

- Valid L1 hits normally need not contact Redis, because Redis owner changes do not alter data identity.
- L1 misses call Redis via the cluster-aware driver; the driver refreshes topology as needed.
- Stale L1 hits from DB updates **are not fixed by resharding alone**; invalidation events/versioning are still required.
- Newly scaled-out instances start with cold L1s; warm-up must throttle origin load if many instances start at once.

If read-your-writes requires a minimum revision, L1 lookups must check the revision—not just TTL. If insufficient, fall back to L2 or a trusted origin.

## 24. Migration controller and stop conditions

A safe resharding orchestrator needs explicit states:

```mermaid
flowchart TD
    A["PREFLIGHT"] --> B{"Capacity/SLO/headroom met?"}
    B -- "No" --> X["BLOCK / fix conditions"]
    B -- "Yes" --> C["CANARY SLOT BATCH"]
    C --> D["OBSERVE"]
    D --> E{"Latency/errors/lag within limits?"}
    E -- "No" --> F["PAUSE / RECOVER"]
    E -- "Yes" --> G{"More slots to move?"}
    G -- "Yes" --> H["NEXT BATCH"]
    H --> D
    G -- "No" --> I["VERIFY TOPOLOGY + DATA"]
    I --> J{"End-to-end verification passes?"}
    J -- "No" --> F
    J -- "Yes" --> K["CLOSE CHANGE"]
```

Thresholds must come from real measurements, for example:

- Redis p99 command latency stays within the defined internal SLO.
- Redirect/timeout errors remain below alert thresholds.
- Replication lag stays within recovery budget.
- Destination nodes retain headroom after receiving a batch.
- DB refill QPS stays within safe thresholds.
- Slot/key transfer rates do not trigger mass evictions.
- No active failover is underway if the procedure assumes stable topology.

**Stop rule:** when a threshold is breached, halt advancing to the next batch and stabilize current state. "Pause" does not necessarily mean immediate rollback; mid-flight migration rollbacks also carry risk and require their own runbook.

## 25. Observing the cluster during and after changes

Useful Redis commands and metrics include:

```redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
INFO memory
INFO stats
INFO replication
INFO clients
```

Collect counter deltas over short windows alongside client and application metrics. Never run heavy full-keyspace scans like `KEYS *` in production merely to count keys to move.

| Group | Metric/observation point | Risk signal |
| --- | --- | --- |
| **Topology** | Slot owners, migrating/importing state, node health | Slots without valid owners, stuck migration |
| **Routing** | `MOVED`/`ASK` redirect rate, retry counts | Clients holding stale slot maps too long |
| **Read path** | L1/L2 hit/miss, origin fallbacks | Miss spikes from topology or outages |
| **Latency** | Redis p95/p99, API p95/p99 | Command latency rising during key transfers |
| **Capacity** | Used memory/RSS, headroom, evictions | Destination node filling up, hot keys evicted |
| **Traffic** | Ops/s, CPU, per-node network | Hot node/hot slot post-rebalance |
| **Replication** | Replica lag, link stability | Unsafe failover or slow recovery |
| **Consistency** | Revision mismatches, stale served, invalidation lag | Stale cache or backward-overwritten entries |
| **Source** | DB QPS, connection pool, timeouts | Cold-miss avalanche hitting origin |
| **Change control** | Slots moved, bytes moved, elapsed time, failed batches | Stuck jobs/endless retries |

**Break down metrics by node, shard, and cache group**, while avoiding raw keys/user IDs as high-cardinality metric labels. Some metrics like stale age must be instrumented in the application; Redis does not know the latest DB commit revision.

### Verifying from the user's perspective

Even when `CLUSTER INFO` reports healthy cluster status, a misconfigured Java client address can still time out. Run synthetic reads/writes and request traces through **the actual API path**, especially from newly added instances or different network locations.

## 26. Pre-production scenario testing

| Scenario | Setup | Expected outcome |
| --- | --- | --- |
| Add primary with reshard | 3 → 4 primaries, migrate slot batches | Keys resolve accurately post-migration; p99 within budget |
| Add replica | New replica syncs existing shard | Does not re-split the 16,384 slots; resources monitored |
| Planned scale-in | Migrate slots before removing primary | No lost owners, no target memory overflow |
| Failover mid-migration | Kill a primary while slots are moving | Recovery runbook works, bounded client retries |
| `MOVED` redirect | Client holds stale slot map | Refreshes mapping and routes correctly |
| `ASK` redirect | Slot is importing/migrating | Temporary protocol retry without corrupting permanent slot map |
| Unreachable node address | Redis advertises wrong host/port from container | Caught early with clear error reporting |
| Skewed data distribution | One slot holds many big keys | Equal slots insufficient; memory/latency skew detected |
| Single hot key | One key dominates QPS | Rebalancing does not split hotness; L1/read strategy handles it |
| Low remaining TTL on migrate | Key about to expire | Does not grant long fresh TTL or resurrect stale copy |
| Self-sharded modulo change | 3 → 4 nodes, no migration | Miss burst bounded and recovery controlled |
| Self-sharded dual-read | Old owner has rev 12, new owner rev 13 | Does not serve/put rev 12 when minRevision is 13 |
| Read replica lag | Primary cache newer than replica | Read-your-writes does not regress |
| Caffeine instance scale-out | Add 10 cold-L1 API replicas | Redis/DB absorb warm-up within budget |
| DB update during migration | Writer commits rev 14, copy job finishes rev 13 late | Version fencing protects cache |
| Redis unavailable | One shard stops serving | Bounded fallback, circuit breaker, DB survives |
| Cross-slot multi-key | Two keys in different slots in transaction/script | Errors properly or redesigned keys, no false assumptions |
| Deployment rollback | Old router client reappears | Controlled rollout prevents reading retired owners |
| Target node overload | Migrating beyond capacity | Job pauses, protecting keyspace and users |

When testing concurrency, use latches/barriers or fault injection to force exact event orderings. Do not rely on random concurrent requests happening to hit a race.

**Safety:** test in staging with representative workloads and bounded slots/QPS first. Never destroy a production primary merely to prove failover.

## 27. Calculation exercise: evaluating a scaling plan

A cache system has:

- Three Redis Cluster primaries, one replica each.
- 16,384 slots, roughly uniform by slot.
- 12 million keys, averaging 1.5 KiB dataset footprint by assumption.
- Each primary currently has memory limits sized for 8 GiB of dataset, with separate headroom for buffers and peaks.
- Goal: add a fourth primary and balance slots evenly.
- Effective network budget allocated to key migration is ~20 MiB/s.
- API has Caffeine L1 across 12 instances.
- DB can safely tolerate at most 2,000 extra refills/second when caches go cold.
- One ultra-hot key accounts for 12% of read QPS.

### Questions

1. How many slots per primary after balancing evenly? Roughly how many slots must move to D?
2. What is the total dataset footprint in GiB? Roughly how many GiB of logical data may move under uniform distribution?
3. Estimate the idealized lower bound on transfer time at 20 MiB/s; why must it not be used as an ETA?
4. Why may adding a primary fail to split the 12%-QPS hot key evenly?
5. If the application self-shards using modulo 3 → 4 **without migration**, roughly what remapping ratio occurs under uniform hashing? What is the DB impact?
6. With native Redis Cluster resharding, do the 25% of keys changing owners inevitably become cache misses?
7. Must Caffeine L1 across API instances be flushed entirely just because Redis slot owners changed?
8. Which metrics and stop conditions are required before running the second batch?
9. How can a delayed DB invalidation event during resharding affect correctness?
10. If a primary is later removed again, how does the memory budget change?

### Solution hints

**1. Slots:**

\[
16{,}384/4=4{,}096\ \text{slots/primary}
\]

Roughly 4,096 slots move to primary D when moving from three balanced primaries to four balanced primaries.

**2. Capacity:**

\[
12{,}000{,}000\times1.5\ \text{KiB}
\approx17.17\ \text{GiB}
\]

Roughly 25% equals ~**4.29 GiB** of logical dataset in a uniform model. Actual Redis memory/transferred bytes may differ.

**3. Idealized minimum time:** around `4.29 × 1024 / 20 ≈ 220 seconds`. This excludes protocol overhead, replication, background work, retries, and real throttling.

**4. Hot key:** one key remains pinned to one primary slot; moving the slot only relocates the hotspot. L1 and suitable read/partition strategies can reduce load.

**5. Modulo:** roughly 75% of keys change owners in an ideal 3→4 model, causing heavy cold misses if un-migrated; budget DB load and migration accordingly.

**6. Redis Cluster:** no. Resharding is designed to migrate keys, preserving lookup availability via slot migration/redirects, though transient errors or higher load can occur.

**7. L1:** no need to flush just because physical Redis owners changed. However, origin-update invalidations must still reach L1, and Redis clients must refresh topology on L1 misses.

**8. Metrics:** `MOVED`/`ASK`, API/Redis p99, L1/L2 hit/miss, DB QPS, memory/headroom, evictions, replication lag, failed batches, key/slot migration progress. Pause on SLO breach or destination near full.

**9. Consistency:** resharding does not prevent stale readers or late-finishing loaders; use outbox/events, revision/generation guards, and min-revision read paths.

**10. Scale-in:** data concentrates onto fewer primaries—for example, 4→3 raises average dataset per primary by ~33.3%; ensure memory/CPU/throughput headroom and drain slots before removing the node.

## 28. Runbook for node addition/removal and rebalancing

### A. Before the change

1. Define the operation type: adding primary, adding replica, scale-in, or failover/recovery.
2. Check topology, slot ownership, replication health, memory, hot keys, network, and Redis/client versions.
3. Confirm method: native Redis Cluster resharding vs. application self-sharding.
4. Estimate keys/slots/bytes moving, bandwidth, and headroom on **both source and destination**.
5. Check API SLOs, DB QPS ceilings, and shard-loss fallback limits.
6. Prepare canary plan, backup/restore policy, pause runbook, and operator permissions.
7. Verify clients handle `MOVED`/`ASK` and advertised node addresses are reachable.

### B. During the change

1. Execute a small initial slot/key batch.
2. Observe latency, redirects, timeouts, replication lag, and memory.
3. Tune migration rate limits; never expand batch size until metrics stabilize.
4. Watch origin QPS and L1/L2 misses, protecting DB with a load budget.
5. Verify writes/updates and invalidations preserve valid revisions.
6. Avoid running huge concurrent cleanup/warm-up jobs that add load.
7. If an unexpected failover or topology shift occurs, pause and reconcile migration state.

### C. After the change

1. Verify slot ownership, cluster health, and zero incomplete migrations.
2. Inspect memory/bytes/QPS distribution, not just slot counts.
3. Monitor p95/p99, Redis errors, DB QPS, hit rate, and stale-served over a sufficiently long window.
4. Check routing across all API instances, including new nodes and older app versions.
5. For scale-in, verify the departing node holds no needed data/slots before full removal.
6. Record bytes moved, costs, incidents, thresholds used, and improvements for next time.

**Never fix a stalled migration with ad-hoc manual commands without a runbook**; slot/source/destination state must be verified before resuming.

## 29. Common anti-patterns

| Anti-pattern | Why it is dangerous | Better approach |
| --- | --- | --- |
| Change `hash(key) % N` and deploy immediately without migration | Remaps most keys, DB miss storm | Consistent/rendezvous hashing or migration plan |
| Add a Redis node and assume data auto-balances | New node may own zero slots yet | Actively reshard/verify per provider |
| Remove a primary before draining slots | Keys lose valid owners or cluster destabilizes | Drain slots first, verify, then remove |
| Balance slot counts while ignoring big/hot keys | One shard still overloads | Balance by bytes/QPS/CPU and workload |
| Treat `MOVED`/`ASK` as misses | Shifts unnecessary traffic to DB | Cluster-aware client and proper redirect handling |
| Retry indefinitely during topology shifts | Amplifies load and prolongs timeouts | Deadline + retry budget + metrics |
| Dual-read old shard and reset full TTL | Extends lifetime of stale data | Carry remaining expiry/revision and bound fallback |
| Assume Redis reshard invalidates Caffeine L1 | L1 can hold stale DB copies | Independent L1 consistency mechanisms |
| Add replicas to "halve the dataset" | Replicas hold copies of the same shard | Add primaries/reshard for logical capacity |
| Put an entire tenant in one hash tag | Hot slot, prevents load spreading | Design slot locality considering cardinality |
| Monitor only `CLUSTER INFO` | Can miss API errors, DB overload, miss storms | End-to-end per-tier metrics |
| Let all requests bypass Redis on shard failure | DB cannot survive hot traffic | Bulkheads, bounded fallbacks, load shedding |
| Skip rollback testing while old clients run | Old routers may read retired owners | Generation-aware rollouts and compatibility windows |
| Treat cache write ACK as DB durability | Cache writes can be lost on failover | Authoritative business source, repair/rebuild |

## 30. Checklist before approving a rebalance

- [ ] Identified whether nodes are primaries, replicas, API L1, or routers.
- [ ] Distinguished native Redis Cluster resharding from application-level remapping.
- [ ] Planned key ownership, slot counts, and client discovery.
- [ ] Cluster-aware clients handle `MOVED`/`ASK`, timeouts, and bounded retries.
- [ ] Measured key counts, bytes, QPS, CPU, network, and hot keys per shard.
- [ ] Memory/replication/persistence headroom verified on source and target nodes.
- [ ] Estimated DB origin load if portions of cache go cold or unavailable.
- [ ] Planned canary/batch migration, rate limits, and pause conditions.
- [ ] Avoided custom dual-writes outside Redis Cluster protocol without proven justification.
- [ ] If using custom dual-read/migration, enforced generation, revision, and remaining TTL.
- [ ] Redis replica lag and failover tested against the real consistency model.
- [ ] Caffeine L1 stays isolated; invalidation/source revision has independent mechanics.
- [ ] Never grant full fresh TTL to old values when changing locations/tiers.
- [ ] Protected against late-finishing loaders and out-of-order update events.
- [ ] Tracked p95/p99, Redis errors, DB QPS, and stale-age SLOs throughout the change.
- [ ] Tested cross-slot, hash-tag hot spots, and post-failover topology refresh.
- [ ] Tested scale-in and verified departing nodes hold zero slot responsibilities.
- [ ] Defined both when topology has converged and when end-to-end cache is stabilized.
- [ ] Documented runbooks, permissions, stop points, and recovery plans.

## Conclusion

**Adding nodes, removing nodes, and rebalancing are not just changing a server count.** They alter where keys live, how clients route, CPU/network loads, memory headroom, latency, and the risk of traffic surging to the origin. Exact impact depends on how the system shards: Redis Cluster has slots and key-migration/redirect protocols, whereas custom sharding can trigger widespread cold caches when mappings shift.

A resilient DATA_CACHING design must **choose stable key distribution, plan bounded migrations, monitor hot keys and capacity, handle dynamic topology, protect read/write paths with version/TTL/invalidation, and measure the full path from Caffeine L1 through Redis L2 to the DB**. Rebalancing truly succeeds only when topology is right, requests receive valid results, p95/p99 stays within budget, and the data source is never overloaded.
