# Sharding Planning to Avoid Load Skew and Hot Keys in Redis Cluster

Redis Cluster splits data across multiple primaries to scale **storage capacity and aggregate throughput**. Yet a three-primary cluster with nearly equal hash slot counts can still see one node pinned at 95% CPU while the other two sit mostly idle. The root cause is usually not slot counts, but **access patterns**: one key read hundreds of thousands of times per second, one tenant dominating traffic, one Stream funneling every event, or a hash tag forcing an entire domain into one slot.

**Sharding planning** is more than "enabling Redis Cluster and letting it split keys." Designers must understand **which slot each key maps to**, which keys business logic requires **co-located in the same slot**, the real CPU/bandwidth/memory footprint of each key group, and how to shift or redesign data when hotspots emerge.

This lesson belongs to the **Redis Cluster** chapter in module `DATABASE_ENGINE_KEY_VALUE_REDIS`. We build a methodology to analyze key distribution, QPS, hot keys/hot slots, hash tag design, hot counters/Streams/Sorted Sets, topology/capacity sizing, resharding/rebalancing plans, cluster-aware Java clients, and a six-node Redis Cluster lab.

**Goal:** after this lesson, you can explain why **balanced slot counts do not guarantee balanced load**, diagnose load skew before adding primaries, design keys that avoid hotspots while preserving required atomicity boundaries, and build a scaling plan with verifiable acceptance criteria.

## 1. Redis Cluster Shards Data Across 16,384 Hash Slots

Redis Cluster has **16,384 hash slots**, numbered **0 to 16,383**. For an ordinary key, the slot is determined by:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(key)\bmod 16384
\]

Each hash slot belongs to **one primary at a time** in steady configuration. Many slots sit on the same primary. Replicas receive data from their primary for replication/failover, not as independent write partitions.

```text
                        16,384 hash slots
          ┌───────────────────────────────────────┐
          │ 0       5460 5461     10922     16383│
          └──────┬─────────┬─────────┬────────────┘
                 │         │         │
              Primary A  Primary B  Primary C
                 │         │         │
              Replica A  Replica B  Replica C

Ranges above illustrate an even slot split, not a permanent
order or layout forced by Redis.
```

If divided evenly by count:

| Primary | Illustrative slots | Slot count |
| --- | --- | ---: |
| A | 0–5460 | 5,461 |
| B | 5461–10922 | 5,462 |
| C | 10923–16383 | 5,461 |
| **Total** | **0–16383** | **16,384** |

When scaling out primaries, Redis can **move slot ownership** and contained keys to another node. However, **one slot still cannot be split concurrently across two primaries to share writes on one key**. This is a critical constraint when facing hot keys.

### Implications for Multi-Key Commands

Commands like multi-key `MGET`/`MSET`, multi-key `MULTI/EXEC`, or a Lua script touching multiple keys generally require involved keys to sit in the **same slot** in Redis Cluster. Otherwise, Redis returns `CROSSSLOT` or the client must restructure the operation.

Never treat succeeding single-key commands across multiple primaries as an atomic cluster-wide transaction.

## 2. Hash Tags: Intentionally Placing Multiple Keys in One Slot

Redis Cluster supports **hash tags**: with valid curly-brace syntax `{...}`, only the inner substring determines the slot rather than the full key name. Example:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c7}:members
edu:v1:course:{t42:c7}:stats
```

All three keys share hash tag `{t42:c7}` and therefore land in the **same slot**. Conversely:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c8}:seats
edu:v1:course:{t43:c7}:seats
```

They carry **different tags** and can land in different slots, though hash collisions can still happen.

### When Should Hash Tags Be Used?

When business logic needs **atomic operations across a tightly bounded key group**, such as:

- `seats` and `members` of the same course during a check-then-reserve operation.
- Cart state and total amount of one order, when using suitable transactions/Lua.
- Metadata and counter keys of a small entity that must update together.

### When Do Hash Tags Create Hotspots?

If all keys are structured as:

```text
edu:v1:{all}:course:1
edu:v1:{all}:course:2
edu:v1:{all}:course:3
edu:v1:{all}:user:1000000
```

then **everything** lands in **one hash slot** regardless of primary count. Likewise, using `{tenant42}` across every key of a massive tenant funnels millions of keys and most traffic into one slot.

**Rule:** anchor hash tags to the **smallest boundary requiring atomicity** (such as one course or order), never to an oversized group just to keep "all tenant data nearby."

## 3. Do Not Confuse Balanced Slots, Keys, RAM, and Real Load

A Redis cluster can look balanced on one metric while severely skewed on another:

| Metric | Unit | Reflects | Does not reflect |
| --- | --- | --- | --- |
| Slots/primary | Slot | Hash space partitioning | Actual CPU/QPS cost |
| Keys/primary | Key | Existing key count | Average payload size, access rate |
| Data size | Byte | Object memory and overhead | QPS and CPU-heavy commands |
| Ops/s | Commands per second | Volume of executed commands | Per-command cost, reply size |
| Network in/out | Bytes per second | Consumed bandwidth | Data consistency or app latency |
| CPU utilization | % / core-seconds | CPU pressure | Exact hotspot culprit |
| p95/p99 latency | Milliseconds | Workload tail latency | Per-key distribution |
| Replication lag | Bytes/sec ACK | Replica sync health | Whether writes are fsynced |

Suppose three primaries A/B/C each hold ~1/3 of hash slots, yet:

| Node | Keys | Data RAM | Illustrative req/s | Illustrative CPU |
| --- | ---: | ---: | ---: | ---: |
| A | 1 million | 5 GiB | 95,000 | 95% |
| B | 1 million | 5 GiB | 12,000 | 25% |
| C | 1 million | 5 GiB | 11,000 | 23% |

Here **RAM and key counts are nearly equal**, yet A is saturated because traffic concentrates on specific keys/slots. Moving random slots from A to B barely helps if **the slot holding the hottest key is untouched**, or worse, simply shifts the hotspot from A to B.

### Mandatory Question Before Scaling

**Is the bottleneck CPU, RAM, network, expensive commands, connections, or one heavily accessed key?** Each cause needs a different remedy. Redis Cluster does not optimize all of them automatically.

## 4. Design Sharding from Access Patterns, Not Just Entities

Before picking key formats, build an **access pattern table**:

| Workflow | Primary commands | Key scope | Expected req/s | Needs multi-key atomicity? |
| --- | --- | --- | --- | --- |
| View course metadata | `GET` / `HGET` | One course | High for popular courses | Usually no |
| Reserve course seat | `GET` + `DECR`/Lua + `SADD` | Seats and members of one course | Can burst | **Yes**, if kept in Redis |
| Count views | `INCR` | One counter/course | Very high on hot courses | Doesn't need multiple same-slot keys |
| Record learning events | `XADD` | Partitioned Stream | High and steady | Depends on ordering needs |
| Leaderboard | `ZADD` / `ZREVRANGE` | ZSET per leaderboard scope | High on global boards | Must define global semantics |
| Dashboard | `MGET` / pipelined `GET` | Multiple courses/tenants | Moderate | Usually no strong snapshot needed |

Then answer:

1. Is the **unit of load** a course, tenant, user, class, or event partition?
2. Which commands must execute atomically in the **same slot**?
3. Which keys can be read independently via cluster-aware clients/pipelines?
4. How large can one key or hash/list/stream grow?
5. Do a handful of tenants/courses generate most traffic?
6. What are growth projections, staleness tolerances, and latency limits per data type?

Shard around **real access patterns**, not pretty key templates and balanced object counts on paper.

## 5. Key Naming and Hash Tag Boundaries

Illustrative naming convention for a training platform:

```text
edu:v1:tenant:t42:course:{t42:c7}:seats
edu:v1:tenant:t42:course:{t42:c7}:members
edu:v1:tenant:t42:course:{t42:c7}:metadata

edu:v1:tenant:t42:course:{t42:c8}:seats
edu:v1:tenant:t43:course:{t43:c7}:seats
```

| Segment | Role |
| --- | --- |
| `edu:v1` | Namespace + schema/key version |
| `tenant:t42` | Tenant separation in logical path, preventing mix-ups |
| `course:{t42:c7}` | Hash tag co-locating key group for one course in a tenant |
| `seats` / `members` / `metadata` | Data type/purpose |

**There is no need to force all keys of tenant t42 under one `{t42}` tag.** The layout above lets courses of the same tenant scatter across slots while allowing small per-course transactions.

### Command to Check Actual Placement

```redis
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c7}:seats
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c7}:members
CLUSTER KEYSLOT edu:v1:tenant:t42:course:{t42:c8}:seats
```

The first two commands **must return the same slot number** when key syntax matches the pattern. The third can yield another slot; **never guess slot numbers** without querying Redis.

### Hash Tags Have Syntax Traps

`{...}` is recognized by Redis via specific rules: a valid brace pair with **non-empty content** positioned per tag selection rules. An empty `{}` pair is not a meaningful tag for pinning slots.

Avoid key builders that concatenate arbitrary segments containing `{`/`}`, as stray braces can cause Redis to hash **a different tag than expected**. Run `CLUSTER KEYSLOT` on Java-generated keys instead of eyeballing them.

## 6. Anti-Patterns Causing Load Skew

### 6.1. One Hash Tag for an Entire Huge Tenant

```text
edu:{tenant-huge}:user:1
edu:{tenant-huge}:user:2
edu:{tenant-huge}:event:1
edu:{tenant-huge}:event:9999999
```

Upside: many keys share a slot. Downside: the whole tenant cannot spread across primaries; one node absorbs too much RAM/QPS and becomes a single hot shard.

### 6.2. One Global Counter for All Activity

```text
edu:v1:global:view-count
```

If every request `INCR`s one key, **adding primaries cannot split that key's write load**. You may need striped counters or relaxed update semantics.

### 6.3. One Stream for All Tenants

```text
edu:v1:events:all
```

One Stream concentrates writes and reads onto a single node. Consumer groups split work **across consumers**, not across multiple Redis primaries for a single Stream key.

### 6.4. One Giant Hash or ZSET

```text
edu:v1:all-courses:hash
edu:v1:global-leaderboard
```

Huge Hashes or ZSETs inflate object memory and turn full scans or wide range reads into hotspots. `HGETALL` and broad `ZRANGE` queries can spike CPU/bandwidth even at modest request rates.

### 6.5. Synchronized TTL Expirations Causing Burst Load

If hundreds of thousands of keys expire simultaneously, cache misses stampede upstream sources. Consider **TTL jitter, bounded pre-warming, and single-flight** in cache-aside applications.

## 7. Hot Read Keys: Reduce Queries Before Adding Shards

A viral course can drive 80% of read traffic:

```text
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
GET edu:v1:tenant:t42:course:{t42:c7}:metadata
... tens of thousands of requests ...
```

Mitigations:

1. **L1 cache in Java** (Caffeine/Map with max size, TTL, and invalidation policy).
2. **Server-assisted client-side caching** via `CLIENT TRACKING` if SDK and topology support it; handle disconnects/reconnects.
3. **CDN/HTTP caching** for public, slowly changing data when appropriate.
4. Read from **replicas** under an agreed freshness policy, remembering async replication can serve stale data.
5. Coalesce concurrent identical key misses via **single-flight** to prevent cache stampedes.
6. Split oversized payloads into independent keys/parts if read patterns allow.

**Never duplicate the same data across multiple keys and read randomly** without a strict update/invalidation design: multiple copies easily return inconsistent values after a single write.

| Approach | Reduces what? | Trade-off |
| --- | --- | --- |
| L1/HTTP cache | Redis GET volume | Staleness and invalidation |
| Replica reads | Primary read load | Replication lag and routing |
| Smaller objects | Reply bytes and deserialization cost | Extra metadata/keys and merge logic |
| Adding primaries | Aggregate load across many independent keys | **Does not split one single key across nodes** |

## 8. Hot Write Keys: Stripe Counters When Semantics Allow

A global counter:

```redis
INCR edu:v1:global:views
```

runs on **one primary** because it is one key. If business logic **allows asynchronous aggregation** or reading totals does not require an instant atomic snapshot, stripe the counter:

```text
edu:v1:global:views:bucket:00
edu:v1:global:views:bucket:01
edu:v1:global:views:bucket:02
...
edu:v1:global:views:bucket:15
```

Each request picks a bucket evenly (e.g., via stable hash of request ID/actor ID for distribution) and runs `INCR` on that bucket. Buckets are **separate keys** able to land in different slots; the application reads and **sums** them when needed.

### What Must Be Proven Before Applying This

- What is the total at **one exact instant**? Reading multiple buckets has no cross-slot atomic snapshot.
- Can an event retry and increment twice? Needs **idempotency** if double counting is unacceptable.
- Does losing a bucket or resetting TTL corrupt the sum?
- Can one bucket still get too hot? Increase bucket count or rethink semantics.
- Did key naming accidentally share a **common hash tag** across all buckets? If so, logical striping **does not distribute physical load**.

**Never apply striping to strict semaphores/inventory/rate-limits merely by "summing later."** When enforcing "at most N/sec" or "only 1 seat left," independent buckets can simultaneously admit requests past the global limit without proper coordination.

## 9. Hot Key vs. Hot Slot

A **hot key** has abnormally high access frequency or cost. A **hot slot** has high aggregate load (possibly across **many keys**), and a **hot primary** holds slots whose combined load is high.

```text
Hot key:
  one key "global:views" -> slot 4000 -> Primary A hot

Hot slot:
  10,000 keys sharing {tenant-huge} -> all in slot 4000
  no single key is very hot, yet total load is high

Hot primary:
  Primary A holds many popular slots or huge objects
  each slot is moderate, yet combined CPU/RAM/network breaches limits
```

Remedies differ:

| Diagnosis | Usually helps | Usually fails |
| --- | --- | --- |
| One hot read key | L1 cache, replicas, payload tuning | Resharding the slot elsewhere without cutting QPS |
| One hot write key | Split/stripe per semantics, redesign | Adding primaries while hitting one key |
| One hot slot of same-tag keys | Narrow/change hash tag scope, gradual migration | Rebalancing while keeping whole tenant in one slot |
| One primary with many independent hot slots | Rebalance slots to other nodes | Adding RAM only when CPU is the bottleneck |
| One primary full of RAM from cold keys | Split keys/slots, capacity planning | Java L1 cache does not free Redis memory |

**Pinpoint the root cause before changing topology.** Moving a hot slot to an idle node helps if the target has spare headroom, yet **never removes the single-slot throughput ceiling**.

## 10. Streams, Sorted Sets, and Aggregated Data

### Streams: Partition Meaningfully

One `events:all` Stream funnels every `XADD` and consumer-group metadata into one slot. Partition as:

```text
edu:v1:events:partition:00
edu:v1:events:partition:01
...
edu:v1:events:partition:31
```

Pick the partition using a stable hash of the **ordering entity** (e.g., `courseId` or `userId`)—never randomly if events for the same entity require strict ordering.

Trade-offs:

- **Ordering** holds within one Stream/partition, with no natural total order across all Streams.
- Consumer groups and PELs are **per Stream/group**, never merged automatically across partitions.
- Retries, idempotency, trimming, dead-letter queues, and lag monitoring must run per partition.
- Partitions may still skew: one hot entity can still heat one partition. Evaluate ordering constraints before splitting finer.

### Sorted Sets: Global Leaderboards

One global ZSET for `ZADD` + `ZREVRANGE` concentrates reads and writes. Scope leaderboards by season, tenant, game mode, or cohort whenever UI permits:

```text
edu:v1:leaderboard:{t42:season26}:scores
edu:v1:leaderboard:{t43:season26}:scores
```

If the product **strictly requires instant system-wide ranking**, splitting ZSETs complicates global rank/top-k queries. You may need multi-shard aggregation, a materialized view, or a dedicated ranking/analytics engine; never promise cross-slot `ZUNION` runs atomically in Cluster.

### Hashes and Sets

Instead of one giant Hash, use per-entity/small-group Hashes. For Set membership, watch multi-key `SINTER`/`SUNION`: if Sets reside in different slots, they cannot run directly as in standalone Redis. Query design must align with sharding design.

## 11. Atomicity Constrains How You Shard

For example, "reserve a seat if available and record the member ID" touches two keys:

```text
edu:v1:course:{t42:c7}:seats
edu:v1:course:{t42:c7}:members
```

When both share a slot, a Lua script can check the counter and update the Set in one server-side execution, subject to version/client rules. If they sit in different slots, Redis Cluster forbids a single script from atomically touching keys across two primaries.

Illustrative Lua pattern (**validate before side effects**):

```lua
-- KEYS[1]: seats, KEYS[2]: members (same hash slot)
-- ARGV[1]: userId
local raw = redis.call('GET', KEYS[1])
local seats = tonumber(raw or '0')
if not seats or seats <= 0 or seats ~= math.floor(seats) then
    return 0
end
if redis.call('TYPE', KEYS[2]).ok ~= 'none' and
   redis.call('TYPE', KEYS[2]).ok ~= 'set' then
    return redis.error_reply('ERR expected Set')
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return 2  -- Already a member, do not decrement again
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1  -- Reservation succeeded
```

This is a **directional example**—it omits non-integer String edge cases, ACL checks, Redis OOM after writes, database consistency, and runtime error recovery. Redis scripts **do not roll back** if a subsequent write fails. The point is showing **same-slot hash tags enable co-located execution on one node**, not guaranteeing external business transactions.

### Techniques to Avoid Hotspots When Atomicity Is Required

- Put **only keys that truly must commit together** under a narrow hash tag.
- Partition business workflows by entity/cohort into many independent groups.
- If a single group exceeds one node's capacity, **change the contract**, introduce a coordinator/queue, or split business domains—no Cluster switch splits one multi-key transaction across primaries while keeping Redis atomicity.

## 12. Capacity Planning: How Many Primaries, Replicas, and Headroom?

Plans should budget **memory, CPU, network, and failure headroom** rather than just key counts.

### Memory

Actual footprint includes:

```text
Key payloads + object metadata/encoding + allocator fragmentation
+ connection buffers + replication buffers/backlog
+ AOF/RDB fork copy-on-write and background workload
+ headroom for peer failure and slot migration
```

Never multiply "1 million keys × 1 KiB = 1 GiB" as Redis's true RAM usage. Every key adds overhead, data types govern encoding, and memory fragments. Measure with `INFO memory`, controlled `MEMORY USAGE` sampling, OS/cgroup metrics, and realistic datasets.

### CPU and Operations

```text
Total ops/s = aggregate command count
      DOES NOT mean every command costs the same.
```

`GET` on a small String, `HGETALL` on a huge Hash, `ZRANGE` returning hundreds of thousands of members, and looping Lua scripts vary wildly in cost. Benchmark the **real command/payload mix**, including replication, TLS, client concurrency, and rebalancing.

### Replicas and Failover Headroom

Three primaries + three replicas is a common lab topology, yet production must size replicas per primary, host/zone anti-affinity, and **capacity to absorb primary failover**. A promoted replica inherits its old primary's full write load; if already overloaded serving reads, failover becomes unstable.

| Component | Needs headroom for |
| --- | --- |
| Node RAM | Dataset, fragmentation, buffers, fork COW, migration |
| Node CPU | Peak traffic, expensive commands, failover/promotion |
| Network | Payloads, replication stream, resharding |
| Disk/AOF | Durability, fsync, and rewrites if enabled |
| Client pool | MOVED/ASK, reconnects, and topology updates |
| Slot distribution | Avoid moving hot slots onto low-headroom nodes |

### Illustrative Estimate

If three primaries handle **120,000 ops/s** peak evenly, each carries ~40,000 ops/s. If one hot course takes 70,000 ops/s on **one key**, adding two primaries still sends most of those 70,000 ops/s to **one node**. Actual node ops/s limits must be measured on real workloads, never extrapolated from examples.

## 13. Initial Load Balance and Adding Primaries Later

At cluster creation, tools often spread slot counts nearly evenly across primaries. Yet **key and traffic distributions shift over time**:

- New tenants arrive with wildly different QPS.
- One course becomes massively popular.
- Data retention or TTLs alter slot sizes.
- A Stream accumulates entries and pending lists.
- Tagged keys grow unevenly.

When adding a primary, two distinct actions apply:

1. **Reshard/rebalance slots:** transfer ownership and keys of separable slots off overloaded nodes.
2. **Redesign data model/key scheme:** when **one key or one slot** is overloaded, moving the whole slot cannot fix the root bottleneck.

### Intervention Ladder, Least to Most Invasive

| Level | Example | Cost/risk |
| --- | --- | --- |
| 1. Reduce reads | L1 cache, TTL, single-flight | Cache staleness, invalidation |
| 2. Optimize commands | Avoid huge `HGETALL`, bound ranges | Query changes needed |
| 3. Optimize local keys | Split payloads, stripe counters if allowed | Changes semantics |
| 4. Rebalance slots | Move independent slots to idle primaries | Migration I/O, redirects, latency |
| 5. Change hash tags/partitions | Split tenant/course/Stream | Dual-read/write, migration, routing |
| 6. Add primaries / split architecture | Add nodes or split domains | Operational and data complexity |

Never jump to Level 6 when the issue is simply **one hot read key cacheable in Java**.

## 14. Resharding and Rebalancing: Never "Free" Operations

Redis Cluster moves slots online. This requires **migrating keys**, updating slot owners, and handling client `MOVED`/`ASK` redirections.

Safer read-only inspection commands:

```redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
CLUSTER KEYSLOT edu:v1:course:{t42:c7}:seats
```

Older Redis versions use `CLUSTER SLOTS` instead of `CLUSTER SHARDS`. In Redis 7+, `CLUSTER SHARDS` offers modern structured topology discovery.

### Before Moving Slots

1. Identify which node/slot actually drives CPU, network, or RAM pressure.
2. Measure the load **of candidate slots**, not just key counts.
3. Confirm the target primary has **RAM, CPU, replication, and bandwidth headroom**.
4. Inspect large keys, Streams/ZSETs, TTLs, and migration latency.
5. Prepare for `MOVED`/`ASK` and client slot-map refreshes.
6. Define stop conditions, backups/rollback, and observability plans.
7. Test in small batches on lab/staging before production.

### MOVED vs. ASK

- **`MOVED`:** signals the slot is now managed on another node; client updates routing.
- **`ASK`:** temporary redirect during migration; client sends `ASKING` before the command to the target when required, instead of treating it as a permanent owner switch.

Cluster-aware Java clients like JedisCluster/Lettuce Cluster handle redirects, yet **do not automatically make side-effecting commands safe to retry after timeouts across all versions**. Test network errors and migrations explicitly.

**Never run `redis-cli --cluster rebalance` in production just to test the tool**. It mutates topology and moves data, requiring approval and test plans; even `--cluster check` must target the verified address.

## 15. Monitoring: Detecting Skew and Pinpointing Culprits

A solid dashboard tracks **each primary and key/slot group**, not just cluster-wide totals:

| Metric/observation | Suggested source | Interpretation |
| --- | --- | --- |
| Slot ownership | `CLUSTER SHARDS`/`NODES` | Who owns which slots? |
| Key count | Per-node `DBSIZE`; sampling | Key count skew |
| RAM | `INFO memory`, OS/cgroup | Footprint + fragmentation |
| Command throughput | `INFO stats`, per-command stats | Which node receives the most commands? |
| Command cost | `INFO commandstats` | Which commands consume CPU/time |
| Slow commands | `SLOWLOG GET` | Commands slow inside Redis |
| Latency anomalies | `LATENCY LATEST` and app p95/p99 | Spikes from CPU/network/forks? |
| Network input/output | `INFO stats` + OS NIC | Large replies or replication |
| Replication backlog/lag | `INFO replication` | Are replicas keeping up with hot nodes? |
| Evictions/keyspace | `INFO stats`, `INFO keyspace` | RAM pressure and TTLs |
| Hot key candidates | App access sampling, per-entity metrics | Identify high-QPS keys |

Read-only diagnostic commands in permitted environments:

```redis
CLUSTER INFO
CLUSTER SHARDS
INFO memory
INFO stats
INFO commandstats
INFO replication
SLOWLOG GET 10
LATENCY LATEST
```

### Don't Look Only at SLOWLOG

`SLOWLOG` mainly catches **slow individual executions** in Redis; a fast `GET` called 100,000 times/sec will not stand out in SLOWLOG. Conversely, an `HGETALL` returning huge payloads causes network/heap pressure that CPU metrics alone might miss.

### Hot-Key Discovery Tools

Some `redis-cli` versions offer `--hotkeys`, which usually requires Redis to use an **LFU maxmemory policy** for frequency counters. Never flip `allkeys-lfu` on production just to run a command; changing eviction policies alters retention correctness.

`redis-cli --bigkeys` inspects oversized keys, **which is not the same as hot keys**. `MONITOR` adds heavy overhead and exposes command payloads; avoid sustained use in production. To build heatmaps, prefer Java-side metrics, sampled tracing, API/tenant stats, and approved monitoring tools.

## 16. Imbalance Metrics: Meaningful Gauges

For positive metrics like ops/s, memory, or CPU, track the **max/average ratio**:

\[
\text{skew ratio}(m)
= \frac{\max_i(m_i)}{\operatorname{avg}_i(m_i)}
\]

For example, three primaries receiving **90,000, 15,000, 15,000 ops/s**:

\[
\text{average}=40,000,\qquad
\text{skew ratio}=\frac{90,000}{40,000}=2.25
\]

A 2.25 ratio shows uneven traffic, **without proving the 90,000 ops/s node is out of capacity**. Pair it with real node limits and p99 latency. Conversely, if all three nodes sit at 95% CPU, skew ratio is near 1 yet the cluster is nearly saturated.

### Inspecting Key and Workload Concentration

| Signal | Example | Meaning |
| --- | --- | --- |
| Top-1 key share | One key drives 40% of Redis reads | Hot read key |
| Top-10 slot share | 10 slots drive 65% of estimated CPU | Slot skew |
| Largest tenant share | One tenant creates 70% of writes | Review tenant boundary design |
| Memory max/avg | Node A 18 GiB, B/C 8 GiB | Data/overhead skew |
| CPU max/avg | 90%, 30%, 20% | Skewed workload or command cost |

Redis does not expose "per-slot CPU" universally. To build a per-slot heatmap, **sample QPS/bytes/latency by key or tag on the client, compute slots, and aggregate**, taking care to sample safely without logging sensitive values.

## 17. Designing Cluster-Aware Java Clients

In Java, **never pick nodes manually via modulo over primary count** and send `GET` to a chosen host. Redis Cluster has **dynamic slot maps**, `MOVED`/`ASK`, and topology shifts during failover/resharding.

Simple Jedis Cluster example (check constructor against your exact library version):

```java
import redis.clients.jedis.JedisCluster;
import redis.clients.jedis.HostAndPort;

public class RedisClusterReadDemo {
    public static void main(String[] args) throws Exception {
        // Host/port of a Cluster entry node, not localhost outside Docker
        // if the cluster does not expose it.
        try (JedisCluster cluster =
                 new JedisCluster(new HostAndPort("redis-cluster-entry.internal", 6379))) {
            String key = "edu:v1:tenant:t42:course:{t42:c7}:metadata";
            cluster.set(key, "Redis Cluster");
            System.out.println(cluster.get(key));
        }
    }
}
```

Hostnames above are **internal placeholders**. Production needs passwords/ACLs, TLS, connection timeouts, pooling, and endpoints reachable from the app. Exact constructors/APIs vary across Jedis versions.

### Key Builders Must Be Consistent App-Wide

```java
public final class CourseKeys {
    private CourseKeys() {}

    // tenantId/courseId must be safely normalized/encoded before entering
    // keys; e.g., disallow curly brace characters.
    public static String tag(String tenantId, String courseId) {
        return "{" + tenantId + ":c" + courseId + "}";
    }

    public static String seats(String tenantId, String courseId) {
        return "edu:v1:course:" + tag(tenantId, courseId) + ":seats";
    }

    public static String members(String tenantId, String courseId) {
        return "edu:v1:course:" + tag(tenantId, courseId) + ":members";
    }
}
```

This illustrates centralizing key formats, **not complete input validation/encoding**. For HTTP-sourced IDs, validate/escape `{`, `}`, and delimiters, prevent name collisions, and enforce tenant isolation. **Same-tag keys** must be verified via `CLUSTER KEYSLOT` in automated tests.

### What Java Must Do When Slots Move

1. Use a **cluster-aware driver** and monitor `MOVED`/`ASK`/timeout counts.
2. Reuse SDK connection pools instead of creating connections per request.
3. Never blindly retry `INCR`, `XADD`, or side-effecting calls after ambiguous timeouts.
4. For multi-slot batches/pipelines, verify how your SDK splits by node and aligns replies.
5. With local caching, manage invalidation and topology; failover/resharding can leave L1 caches stale.
6. Never replace multi-key commands with separate GET/SET calls assuming atomicity remains.

## 18. Migration Plan When Changing Hash Tags or Striping

**Changing a key scheme** changes both data and code—it is not a cross-slot `RENAME`. In Redis Cluster, `RENAME` enforces slot constraints, so old/new keys in different slots cannot be renamed directly as on standalone Redis.

Sample plan:

| Step | Activity | Gate to proceed |
| --- | --- | --- |
| 1. Standardize design | Define new keys, slots, atomicity scope | Key builder and `KEYSLOT` tests pass |
| 2. Measure baseline | Peak QPS/CPU/RAM/p99 per primary and key/tag | Pre-change metrics captured |
| 3. Bounded backfill | Copy/migrate data in throttled batches | Within capacity headroom |
| 4. Controlled dual-read | Read new key, fall back to old key mid-migration | Avoid infinite stale reads |
| 5. Sync writes | Pick authoritative source/ordering; avoid unguarded dual-writes | No lost/duplicate side effects |
| 6. Cutover | Switch write path and monitor | Errors/latency within budget |
| 7. Decommission old keys | Delete only after reconciliation/backup window | Verified data completeness |

**Never blindly dual-write counters/events** without idempotency/versioning. A timeout between two writes causes divergence; use event logs, replay, reconciliation, and failure-aware cutover plans.

### Resharding vs. Rekeying

- **Reshard:** keys **keep their names/slots**, while slots move to other nodes.
- **Rekey/repartition:** changes key/tag grouping, so **key slots change** and the app must adopt new names/read paths.

If one hash tag accounts for 70% of traffic, resharding merely moves that 70% to another primary; **repartitioning** or cutting QPS fixes the root cause.

## 19. Docker Lab: Observing Slots and Controlled Skew

**Run only in a personal lab; never publish Redis ports externally.** Examples use Redis 7.4 on an isolated Docker network with six nodes: **3 primaries + 3 replicas**. All run on one Docker host, so **this does not prove failure-domain HA**.

### Step A — Create Network and Six Nodes

In a Bash/POSIX shell with Docker:

```bash
docker pull redis:7.4
docker network create redis-sharding-lab-net

for n in 1 2 3 4 5 6; do
  docker run --name "redis-sharding-lab-$n" --rm \
    --network redis-sharding-lab-net \
    -d redis:7.4 redis-server \
    --cluster-enabled yes \
    --cluster-config-file nodes.conf \
    --cluster-node-timeout 5000 \
    --appendonly no --save "" \
    --protected-mode no
done
```

`--protected-mode no` lets containers **within the isolated lab Docker network** talk to each other; never use in production or public networks. `--appendonly no --save ""` disables persistence intentionally since this exercise tests slots and routing, not durable data.

Redis Cluster uses both service ports and **cluster bus** ports (service port + 10000 by default); containers on the same Docker network communicate over internal ports. If Docker network policies restrict ports, verify inter-node reachability.

### Step B — Create Cluster: 3 Primaries, 1 Replica Each

From the first container:

```bash
docker exec redis-sharding-lab-1 redis-cli --cluster create \
  redis-sharding-lab-1:6379 redis-sharding-lab-2:6379 \
  redis-sharding-lab-3:6379 redis-sharding-lab-4:6379 \
  redis-sharding-lab-5:6379 redis-sharding-lab-6:6379 \
  --cluster-replicas 1 --cluster-yes
```

If another CLI version rejects `--cluster-yes`, run interactively and confirm **only after verifying all six lab nodes**. Never paste production node lists into `--cluster create`.

Verify:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER INFO
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER SHARDS
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER NODES
docker exec redis-sharding-lab-1 redis-cli --cluster check redis-sharding-lab-1:6379
```

**Expected:** `cluster_state:ok` and 16,384 slots distributed across three primaries with zero missing slots. While topology settles initially, wait or inspect nodes/logs before loading data.

### Step C — Check How Keys Map to Slots

`redis-cli -c` understands Cluster redirects. Run:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:seats'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:members'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c8}:seats'
```

The first two keys **must share a slot**; the last key uses a different hash tag and need not share it. Try writing:

```bash
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c7}:seats' 5
docker exec redis-sharding-lab-1 redis-cli -c SADD 'edu:v1:course:{t42:c7}:members' student7
docker exec redis-sharding-lab-1 redis-cli -c GET 'edu:v1:course:{t42:c7}:seats'
```

Then inspect `CLUSTER NODES` or `CLUSTER SHARDS` to locate the **primary actually owning the slot**, rather than guessing from key counts.

### Step D — Demonstrate CROSSSLOT

```bash
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c7}:metadata' course7
docker exec redis-sharding-lab-1 redis-cli -c SET 'edu:v1:course:{t42:c8}:metadata' course8
docker exec redis-sharding-lab-1 redis-cli -c MGET 'edu:v1:course:{t42:c7}:metadata' 'edu:v1:course:{t42:c8}:metadata'
```

**Expected if the two tags land in different slots:** `MGET` returns `CROSSSLOT`. If they happen to collide into the same slot, pick two tags verified to differ via `CLUSTER KEYSLOT` first; multi-key errors stem from **different slots**, not merely different tag strings.

To read two cross-slot keys, a cluster-aware client sends **two independent GETs** or an SDK-supported pipeline. Still, that is not an atomic cross-node snapshot.

### Step E — Demonstrate a Hotspot from a Hash Tag

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:course:1'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:course:999'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:{all}:user:100'
```

**All three must return the identical slot** due to shared tag `{all}`. That proves **physical co-location**, not node saturation yet; producing real hotspot load requires controlled traffic volume/concurrency with before/after metrics.

Compare with:

```bash
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c7}:views'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t42:c8}:views'
docker exec redis-sharding-lab-1 redis-cli -c CLUSTER KEYSLOT 'edu:v1:course:{t43:c7}:views'
```

Courses with independent tags can spread across slots and primaries. Never demand that three sample keys must hit three distinct primaries; hash slots provide probabilistic spread across large sets, not guarantees for tiny samples.

### Step F — Inspect RAM/QPS and Improvement Options

Query each primary holding master role (identified via `CLUSTER NODES`):

```redis
INFO memory
INFO stats
INFO commandstats
SLOWLOG GET 10
CLUSTER SHARDS
```

With only a handful of lab keys, **do not expect visible CPU skew**. For load testing, run bounded benchmark scripts in an isolated environment comparing **one hot key** vs. **many same-tag keys** vs. **scattered keys** at equal request rates and payloads. Never run infinite loops that exhaust CPU/RAM on a shared workstation.

### Step G — Clean Up Keys and All Lab Containers

Remove only created keys:

```bash
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:seats'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:members'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c7}:metadata'
docker exec redis-sharding-lab-1 redis-cli -c UNLINK 'edu:v1:course:{t42:c8}:metadata'

for n in 1 2 3 4 5 6; do
  docker stop "redis-sharding-lab-$n"
done
docker network rm redis-sharding-lab-net
```

Never run `FLUSHDB`/`FLUSHALL`. Containers used `--rm` without volumes, so lab data clears when containers stop. **Stop only containers/networks you created**, never unverified resources sharing similar names.

## 20. Benchmarking and Acceptance Criteria for Sharding Plans

To prove a new design improves performance, run identical before/after workloads in a similarly sized staging environment:

| Test | Data to collect | Acceptance criteria |
| --- | --- | --- |
| Hash distribution | Slots of sample keys and full-dataset spread | No unintended giant tag groups |
| Memory skew | RAM max/avg, fragmentation, key counts | Headroom when adding data/replicas |
| Write hotspots | QPS per entity/tag, node CPU | No single key/slot exceeding capacity |
| Read hotspots | L1 hit rate, GET QPS, p95/p99 | Lower real GET load, not fake cache hits |
| Multi-key correctness | `MGET`, Lua, transactions share slot | Zero `CROSSSLOT` on atomic flows |
| Reshard behavior | MOVED/ASK, latency, timeouts, errors | Clients converge, no bad side-effect retries |
| Failure | Primary down, replica promotion | Post-failover capacity holds, RPO met |
| Data integrity | Counter sums/Stream IDs, dedup counts | Zero lost/duplicated data during migration |

**Never use "cluster_state:ok" as the sole acceptance gate.** A cluster can report OK with full slots and replicas while one primary burns hot or multi-key flows throw CROSSSLOT.

### How to Run Fair Benchmarks

1. Use **realistic access distributions** or deliberate Zipfian/hot-key profiles.
2. Hold total requests, payload sizes, client connections, network, and Redis versions constant.
3. Benchmark with replicas, persistence, and representative background traffic active.
4. Record **both throughput and p95/p99** plus errors/timeouts—not just ops/s.
5. Exercise peaks/bursts, full syncs, and migration windows if applicable.
6. Abort early if memory/latency/availability thresholds breach.

Uniformly distributed random-key benchmarks **do not represent** workloads with one viral course. Traffic skew is an essential part of sharding design.

## 21. Scenario Analysis: Choosing Solutions by Root Cause

### Scenario A — One Course Gets 90% of Views

Almost all requests GET one course's metadata, driving QPS up on that slot's primary; data is small and rarely changes.

**Preferred path:** L1/HTTP caching, single-flight, and invalidation. If staleness is acceptable, read from replicas. **Adding primaries** will not split one key across nodes.

### Scenario B — A Global Counter Receives Continuous INCRs

`INCR` spikes make the primary write-hot; the dashboard only needs per-minute totals, not instant linearizable values.

**Preferred path:** striped bucket counters aggregated in the read path/materialized view, with event idempotency. Verify via `CLUSTER KEYSLOT` that buckets sit in distinct slots. If business logic needs strict immediate caps at write time, do not use uncoordinated striping.

### Scenario C — Large Tenant Tags All Keys with `{tenant-42}`

The entire tenant piles onto one slot; other primaries sit idle. Rebalancing only moves **that whole slot** to another node.

**Preferred path:** split tags by course/order/user and co-locate only what needs atomicity. Plan versioned rekeying with migration and dual-read/reconciliation rather than changing key names raw in production.

### Scenario D — Three Primaries Balanced in RAM Yet One Node Hits 95% CPU

That node serves frequent `HGETALL` calls on large Hashes and wide `ZRANGE` scans.

**Preferred path:** optimize queries, cap returned elements, cache, and reshape data models. Resharding unrelated slots to idle nodes helps only if movable load—not a single hot key—drives the CPU.

### Scenario E — Scaling from 3 to 6 Primaries

Dataset keeps growing across many independent key groups and nodes approach RAM limits, with no single dominant hot key.

**Preferred path:** capacity planning + add primaries + batch reshard/rebalance, monitoring migration latency, replication, and client redirects. Budget failure headroom; never dump hot slots hastily onto a newly added node without checking limits.

## 22. Pre-Production Sharding Design Checklist

1. Define **source of truth**, RPO/RTO, latency SLAs, and staleness tolerances.
2. Build an **access pattern** matrix by tenant/entity/API/command, including peaks and bursts.
3. Verify hash tags with `CLUSTER KEYSLOT`, never by guessing key names.
4. Co-locate only keys needing atomicity; avoid broad `{all}` or `{tenant}` tags.
5. Evaluate **slot count, key count, RAM, CPU, network, p95/p99** separately.
6. Hunt **hot keys** via sampled tracing/metrics and **hot slots** via per-tag/slot QPS aggregation.
7. For read hotspots, try caching, single-flight, and payload trimming before adding primaries.
8. For write hotspots, check whether business rules allow **striping/partitioning** or require single-key atomicity.
9. For large Streams/ZSETs, define ordering guarantees, global rank needs, and cross-partition query costs.
10. Never run cross-slot multi-key transactions/Lua; co-design keys and commands.
11. Budget headroom for failovers, replica lag, AOF rewrites, COW, and migrations.
12. Use a Java cluster-aware client handling `MOVED`/`ASK` and unknown-outcome timeouts.
13. Key schema migrations must cover backfill, reconciliation, rollback/halt gates, and idempotency.
14. Validate with realistic skewed workloads, not just `cluster_state:ok` or equal slot counts.
15. Maintain per-primary/per-tenant dashboards tracking trends, not only point snapshots.

## 23. Self-Check Questions

1. How many hash slots does Redis Cluster have? How are ordinary keys mapped to slots?
2. Why does dividing slot counts evenly across three primaries **not guarantee** equal CPU or RAM?
3. Which portion of keys tagged `{t42:c7}` determines their slot?
4. Why does placing all keys in `{all}` negate multi-primary scaling?
5. For a massive tenant, when is a **course**-level hash tag better than a **tenant**-level tag?
6. Why **can** two different tags still land in the same slot?
7. Which Redis Cluster command checks a key's slot without computing CRC16 yourself?
8. What are hot keys, hot slots, and hot primaries? Which fix suits each?
9. Why doesn't SLOWLOG necessarily highlight a fast GET called 100,000 times/sec?
10. When should L1 client-side caching or replicas handle hot read keys? What is the staleness risk?
11. When striping a counter into 16 buckets, how is the total computed and why is there no cross-slot atomic snapshot?
12. Why is uncoordinated striping unsuitable for enforcing "only one seat left"?
13. Why can a Stream with many consumer groups still create a hot key on one primary?
14. How does splitting a global leaderboard across multiple ZSETs affect global top-k queries?
15. When does Redis Cluster return `CROSSSLOT`? How do hash tags enable Lua/MULTI?
16. How do resharding and rekeying differ? Why doesn't moving a hot slot eliminate a hotspot?
17. How do `MOVED` and `ASK` differ when a Java client is redirected mid-migration?
18. Which dashboard metrics separate RAM skew from CPU skew?
19. With three primaries at 90k/15k/15k ops/s, what is the max/avg skew ratio? Does it prove the first node is saturated?
20. When adding a primary, what memory overheads exist beyond raw key/value sizes?
21. Why shouldn't Java select nodes via hash modulo primary count?
22. How can a new key format changing slots be migrated without losing or duplicating side effects?
23. Why isn't "cluster_state:ok" proof that sharding design succeeded?

**Key takeaway:** Redis Cluster partitions data across **16,384 hash slots**. **Hash tags** keep co-dependent keys in the same slot, yet overly broad tags funnel traffic into a hot slot. **Balanced slot distribution does not equal balanced CPU, RAM, network, or QPS**. When one key runs hot, adding primaries cannot split that key; reduce reads, optimize commands/data models, or stripe data **when business semantics permit**. For multiple independent hot slots, resharding/rebalancing and adding primaries help, provided you preserve headroom and test redirects/migrations. Sound design starts from **access patterns, atomicity boundaries, per-node/key metrics, and RPO/RTO**, and only then selects key tags and topology.

### Official References

- [Redis Cluster specification — hash slots, hash tags, MOVED, and ASK](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
- [Scale with Redis Cluster — creating and operating clusters](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).
- [CLUSTER KEYSLOT — determining a key's slot](https://redis.io/docs/latest/commands/cluster-keyslot/).
- [CLUSTER SHARDS — shard and node structure](https://redis.io/docs/latest/commands/cluster-shards/).
- [CLUSTER NODES — topology and slot ownership](https://redis.io/docs/latest/commands/cluster-nodes/).
- [Redis memory optimization — data sizes and overhead](https://redis.io/docs/latest/operate/oss_and_stack/management/memory-optimization/).
- [Redis pipelining — batching and atomicity limits](https://redis.io/docs/latest/develop/using-commands/pipelining/).
