# Redis Cluster, Hot Keys, and Key Distribution Design on Alibaba Cloud

## 1. Context: Multi-Shard Cluster Still Runs Slow

The Orders platform runs multiple microservices on ECS/ACK and uses a Redis-compatible cache for product details, carts, sessions, rate-limit counters, and frequent lookups. A flash-sale campaign drives hundreds of thousands of requests to the same product. Monitoring shows one data shard hitting near CPU/network limits while the other three shards sit idle. The operations team adds more shards, yet latency does not drop as expected.

The root cause is not necessarily total capacity: **a specific Redis key belongs to exactly one hash slot and is served by one shard at any given time**. If nearly all traffic hits `product:42`, raising the shard count never splits that single key across shards. Conversely, a Hash key holding millions of fields can grow huge and skew memory even under light traffic.

In the **Caching and NoSQL Databases** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson uses Alibaba Cloud **Tair (Redis OSS-compatible)** (including compatible Redis Open-Source Edition and relevant Tair Enterprise capabilities) to cover Redis Cluster mechanics, identifying hot/big keys, key naming, hash tag selection, read/write distribution design, protecting source RDS/PolarDB, and balancing performance with cost.

After studying, learners can:

1. Distinguish **standard**, **cluster**, **proxy mode**, **direct connection mode**, master/replica, and read/write splitting.
2. Explain **16,384 hash slots**, `CRC16`, hash tag rules `{...}`, `MOVED`/`ASK`, and `CROSSSLOT`.
3. Design key namespaces with versions, tenants, entity IDs, and sensible TTLs to distribute traffic.
4. Distinguish **hot keys**, **big keys**, **data skew**, and cache stampede/penetration/avalanche.
5. Use metrics, **Top Key Statistics**, `CLUSTER KEYSLOT`, `INFO KEY`, and low-risk read commands to isolate incidents.
6. Choose read-hot mitigations such as local L1, proxy query cache, read replicas, or controlled replica keys, understanding stale-data trade-offs.
7. Handle write-hot counters/inventory via atomicity, serialization, batching, or controlled bucketing without sacrificing correctness.
8. Configure VPC, authentication/TLS, client pooling, fallbacks, failure recovery, alerts, and cluster cost estimation.
9. Run a lab verifying slot distribution, simulating hot/big keys, diagnosing skew, and measuring load reduction.

**Core mindset:** Redis is a high-speed cache/data layer, not a replacement for authoritative RDS/PolarDB transactions, backups, or business invariant enforcement. "Adding shards" solves only one dimension of limits.

## 2. Redis-Compatible Architecture on Alibaba Cloud: Standard, Cluster, and Proxy

Per **Tair (Redis OSS-compatible)** documentation updated August 2026, the service offers two primary architectures: **Standard** (unsharded data) and **Cluster** (multiple shards). Each shard typically contains a master node and one or more replica nodes depending on configuration, edition, and HA mode.

```mermaid
flowchart TD
    API["Orders API / ACK Pods"] --> MODE{"Connection mode"}
    MODE --> PROXY["Tair Proxy endpoint"]
    MODE --> DIRECT["Redis Cluster-aware client"]
    PROXY --> S1["Shard 1 — Master + replica"]
    PROXY --> S2["Shard 2 — Master + replica"]
    PROXY --> S3["Shard 3 — Master + replica"]
    DIRECT --> S1
    DIRECT --> S2
    DIRECT --> S3
    S1 --> K1["Subset of 16,384 slots"]
    S2 --> K2["Subset of 16,384 slots"]
    S3 --> K3["Subset of 16,384 slots"]
```

**This diagram is a logical model**: connection modes depend on the instance and are not necessarily active simultaneously. Certain cloud-native clusters pick **one** mode at creation and cannot switch directly on a running instance.

| Option | How It Works | Best For | What to Check |
| --- | --- | --- | --- |
| **Standard instance** | Single data shard; master + replica with HA | Small datasets, steady traffic, simpler ops/cost | Entire keyspace on one shard; no slot scale-out |
| **Cluster – proxy mode** | Tair Proxy routes keys to shards; clients connect like single-endpoint Redis | Legacy apps wanting simple topology and failover | Proxy capabilities differ from native Redis; extra hop/limits |
| **Cluster – direct mode** | Client speaks Redis Cluster protocol, routing slots directly to data shards | Lowering proxy hops with cluster-aware clients | `MOVED`/`ASK`, multi-node connections, routing, and network |
| **Read/write splitting** | Allows read-only nodes to serve part of reads per policy | Read-heavy workloads tolerating replication lag | Read-after-write can be stale; does not fix write-hot |
| **Tair Enterprise** | Edition adding proxy cache and specialized data structures per series | Hot reads, specialized data structures | Features and parameters tied to exact edition/series/minor version |

### 2.1. Shards, Masters, and Replicas

A **shard** stores the data serving a subset of hash slots. The **master** handles writes and reads requiring primary routing, while **replicas** provide HA and may serve reads if read/write splitting is configured. Some replicas act purely as standbys and **do not automatically serve read traffic**; never count every replica toward app read capacity.

HA failover can promote a replica to master. Even when logical endpoints stay stable, open client sockets may reset; in-flight commands have uncertain outcomes when connections drop. For counters/inventory, enforce operation idempotency or reconcile against the source transaction before retrying.

### 2.2. How Proxy Mode Differs from Native Redis Cluster

In **proxy mode**, clients typically talk to a single endpoint while the proxy routes commands. Tair 2026 docs state the proxy supports **certain cross-slot multi-key commands** such as `MGET`, `MSET`, `DEL`, `EXISTS`, and `UNLINK`; exact scope and atomicity must be verified per command. **Do not infer that multi-key transactions/Lua across slots become atomic** because of the proxy.

In **direct mode**, clients must be Redis Cluster-aware, handling `MOVED` or `ASK` when slot owners change. `SELECT db1` is unsupported in native Redis Cluster: it defaults to database `0`. Tair proxy mode may support multiple logical DBs depending on version, yet **never rely on logical DBs to isolate tenants or sensitive data**.

For **cloud-native cluster instances**, Alibaba Cloud documentation (March 2026) notes only **one** of proxy/direct mode is active and cannot be switched in-place on a running instance: you must restore a backup to a new instance with the target mode and update app connections. **Classic clusters** have separate direct-endpoint procedures and limits; check the exact instance type before making changes.

### 2.3. Distinguishing Aggregate Scaling from Single-Shard Limits

```text
Total QPS of N shards ≠ any single key can handle N × QPS of 1 shard.

Case A: 100,000 evenly distributed keys -> multiple shards process in parallel.
Case B: 1 key at 30,000 GET/s -> traffic concentrates on 1 shard.
Case C: 1 key with 1,000,000 members -> RAM/network/command latency skews.
```

Numbers are illustrative only. Actual performance also depends on command complexity, payloads, bandwidth, client networking, and edition/quotas.

## 3. Hash Slots: From Key Name to Shard

Redis Cluster partitions the keyspace into **16,384 slots**, numbered `0` to `16383`. For keys without hash tags, the slot is computed as:

```text
slot = CRC16(key_bytes) mod 16384

Key -> hash slot -> slot owner node -> master/replica per routing
```

Example **three shards evenly splitting slot counts**:

| Hypothetical Shard | Slot Range | Slot Count |
| --- | --- | --- |
| A | 0–5460 | 5,461 |
| B | 5461–10922 | 5,462 |
| C | 10923–16383 | 5,461 |

This is an **illustrative mapping**, not a fixed slot assignment for every Alibaba Cloud cluster. During scale-in/scale-out or resharding, slot ownership shifts while **a key's slot ID stays constant** as long as its key bytes/hash tag do not change.

### 3.1. Hash Tag `{...}`: Hashing Only Part of the Key

Redis Cluster extracts the first valid curly-brace pair with **non-empty** content as the **hash tag**. When present, only the substring inside `{...}` is hashed:

```text
cart:{tenant42:cart567}:items    -> hashes "tenant42:cart567"
cart:{tenant42:cart567}:total    -> hashes "tenant42:cart567"
cart:{tenant42:cart568}:items    -> hashes "tenant42:cart568"

orders:tenant42:order1001        -> hashes entire key
orders:tenant42:order1002        -> hashes entire key
```

`cart:{tenant42:cart567}:items` and `cart:{tenant42:cart567}:total` share the **same slot**, enabling same-slot multi-key operations when supported by drivers/commands. However, tagging `{tenant42}` across **all keys of tenant 42** puts the entire tenant onto one slot: high-volume tenants cause hotspots.

### 3.2. When Should Keys Intentionally Share a Slot?

- A Lua script/transaction needs to touch multiple keys in the same slot.
- Atomic `MSET`/`MGET` or multi-key commands are required under native Redis Cluster semantics.
- A small group of keys belongs to the **same aggregate** (e.g., one cart's items + totals) with tight business bounds.

**Never** apply hash tags across the whole system `{orders}`, an entire tenant `{tenant42}`, or a date `{2026-11-29}` under heavy traffic; that destroys uniform slot distribution.

### 3.3. Checking Target Slots and Nodes

```bash
# Run only with authorized lab endpoints/credentials.
# In direct connection mode, use redis-cli -c to follow redirects.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{tenant42:cart567}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{tenant42:cart567}:total'

# In Tair proxy mode (only if supported by instance):
redis-cli -h REDIS_PROXY_HOST -p 6379 \
  INFO KEY 'cart:{tenant42:cart567}:items'
```

The first two `CLUSTER KEYSLOT` commands must return the **exact same slot number**. `INFO KEY` is a Tair Proxy extension returning `slot` and `node_index`. Supply credentials via a secret store or protected environment variables; **never put passwords in command lines, logs, or submissions**. With TLS, apply endpoint-appropriate flags and certificates.

## 4. Key Naming Design: Namespace, Cardinality, and Lifecycle

A sound key schema supports **business queries**, **load distribution**, **memory efficiency**, **TTL management**, and **migrations**. Suggested format:

```text
<service>:<env>:<tenant>:<entity-type>:<entity-id>:<schema-version>
```

Examples:

| Key | Value | TTL | Purpose |
| --- | --- | --- | --- |
| `catalog:prod:t42:product:1001:v3` | Small JSON or MessagePack | 10 min ± jitter | Product detail cache |
| `orders:prod:t42:order:5001:v1` | Summary DTO | 30 seconds | Order read cache (RDS is authoritative) |
| `cart:prod:{t42:cart321}:items` | Hash for cart321 | 2 hours sliding activity | Atomic updates on same aggregate |
| `cart:prod:{t42:cart321}:total` | Amount summary | 2 hours | Same slot as items |
| `session:prod:t42:user:901` | Session token hash/opaque data | Per session policy | Session lookup |
| `ratelimit:prod:t42:user901:window202611290930` | Small counter | End of window | Distributed by user/time |
| `stats:prod:sku1001:stripe:05` | Counter shard 05 | Per retention | Distributed writes if eventual totals suffice |

**Use `{...}` deliberately.** Storing an entire cart in one large key raises big-key risks; splitting by cart ID helps, yet abnormal carts must still cap item counts.

### 4.1. Key Names Are Contracts

Before shipping a key schema change from v1 to v2:

1. Document producer components, consumers, TTL, owner, and sensitivity level.
2. Include **namespace/version** so old and new app versions never collide on different schemas under the same key.
3. Choose a migration strategy: dual-read with fallback, controlled dual-write, or v2 warm-up.
4. Estimate extra DB load from cache misses during rollout.
5. Do not delete v1 prematurely while old Pods are running; clean up per plan/quotas.

**Avoid PII in keys** (emails, phone numbers, raw tokens) since key names appear in logs, metrics, and Top Key diagnostics; use surrogate IDs or HMACs instead.

### 4.2. Cardinality and Data Skew

Suppose `tenantId` has 10 tenants where the largest tenant accounts for 90% of traffic. Hashing by tenant sends 90% of load to one slot/shard. Hashing by a **high-cardinality entity ID** (millions of product/order/user IDs) spreads traffic much more evenly. Even then, a trending `product:1001` can still become hot while all other product IDs spread evenly.

| Key Pattern | Distribution Potential | Risk |
| --- | --- | --- |
| `order:<unique-order-id>` | Good if order IDs are diverse | One ultra-hot order still concentrates |
| `product:<product-id>` | Good overall; hot SKU hits single shard | Hot-key read QPS |
| `{tenant42}:order:<id>` | **Poor**: entire tenant in one slot | Large tenant overloads one shard |
| `cart:{tenant42:cart321}:items` | Per cart; related keys share slot | Huge single cart still a big key |
| `rate:<tenant>:<user>:<window>` | Per user/window | One hyperactive user creates hot counter |
| `rate:<tenant>:<global-window>` | One key per window | All traffic hits one counter and slot |

## 5. How Hot Keys, Big Keys, Data Skew, and Cache Stampedes Differ

| Issue | Definition | Symptoms | Example |
| --- | --- | --- | --- |
| **Hot key** | One key receives excessive read/write requests or byte traffic | Shard QPS/CPU/bandwidth imbalance | `product:1001` read 20,000 times/s |
| **Big key** | A key's value or collection holds excessive RAM/bytes/members | Memory skew, slow `HGETALL`, network spikes | User Hash containing millions of order IDs |
| **Data skew** | Uneven key/memory/traffic distribution across shards | Shard A at 90% RAM, B/C at 30% | Overly broad hash tags or a few big keys |
| **Cache penetration** | Repeated queries for nonexistent keys bypass cache to DB | High miss rate on unknown IDs | Bots querying `product:-999` |
| **Cache breakdown/stampede** | Popular key's TTL expires, many callers rebuild concurrently | Sudden DB QPS spike upon expiry | Hot product cache expires |
| **Cache avalanche** | Massive keys expire together or cache service drops | Multi-key DB miss burst | Prewarmed keys share flat 10-min TTL |

There is no single universal "big key" threshold across all data types and instances. 2026 Top Key Statistics docs for certain Tair memory-optimized minor versions set default thresholds such as **500 MB total memory** or **1 MB average per field**, and a default hot-key threshold of **5,000 QPS** where supported. These are **tool defaults**, not universal safety limits; a small 3,000 QPS key can still saturate a small instance.

### 5.1. Why Big Keys Are Dangerous Even When Rarely Accessed

- `HGETALL`, `SMEMBERS`, or `LRANGE 0 -1` on giant collections produce massive payloads and block the shard.
- Large keys push one shard's RAM far past peers, triggering eviction or OOM despite cluster-wide headroom.
- Migration/resharding and serialization consume heavy CPU/bandwidth; a single key is the smallest migration unit.
- `DEL` on a huge key causes latency spikes; use `UNLINK` where supported to free memory asynchronously.
- Logs/traces printing huge raw values bloat spend and leak data.

### 5.2. Why Adding Shards Does Not Distribute a Single Hot Key

In Redis Cluster, one key belongs to **one hash slot**, and one slot has **one master owner at a time**. Resharding can **move** the hot slot to another shard, but cannot **split a single key** across shards to divide read requests. Adding nodes scales diverse keyspaces; it does not cure a single key whose traffic exceeds one shard's limits.

## 6. Diagnosing Hot/Big Keys in the Alibaba Cloud Console

Per August 2026 Tair docs, prefer **Top Key Statistics** over running full keyspace scans in production. Workflow:

1. Open **Tair (Redis OSS-compatible) Console → Instances**, select Region and instance ID.
2. Open **CloudDBA → Top Key Statistics** (newer UIs may show Real-time Key Analysis); inspect hot keys by **QPS** or **traffic**, and big keys by **memory** or **member count**.
3. Inspect history around the incident window, choose the target data node/shard, and record timestamps, top key hashes, CPU, network, connections, and latency.
4. Use **Performance Monitoring** to compare CPU/memory/read QPS/write QPS/bandwidth **across shards**. Check if one shard exceeds 90% while peers sit low.
5. If memory skews while key counts are even, suspect **big keys**; if key counts also skew, suspect **key naming/hash tags or partitioning**.
6. Inspect **Slow Logs**, command stats, and app traces to spot `HGETALL`, `KEYS`, heavy scripts, or tiny `GET`s repeated massively.
7. Test mitigations in lab/canary and re-measure on the same workload before resizing production specs.

### 6.1. Limitations of Top Key Tools

- Tracks only **recently client-accessed** keys, not an inventory of every key in the DB.
- On some editions, displays the top **50 hot keys** by QPS and top big keys by type/threshold; older versions show fewer.
- Docs state history is retained for roughly **4 days**; restarts/failovers can reset stats.
- **Offline Full Key Analysis** parses RDB backups, is not real-time, incurs delay, and is unsupported on some disk-based instances.
- High-traffic detection, Hot Key cache, or hotkey thresholds depend on Redis OSS/Tair Enterprise, series, and engine minor version.

Never declare "no hot keys exist" solely because the Top Key table is empty: keys might be unaccessed, below threshold, or unsupported by the edition.

### 6.2. Read-Only Commands and Execution Risks

```bash
# Supply credentials via REDISCLI_AUTH from a secret manager; never expose in logs.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 INFO
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER INFO
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER SLOTS
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 CLUSTER KEYSLOT 'product:1001'

# On verified lab keys only:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 TYPE 'catalog:lab:product:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 TTL 'catalog:lab:product:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 STRLEN 'catalog:lab:product:1001'
```

`CLUSTER *` and `INFO KEY` may be restricted depending on proxy/engine/version and ACLs. `STRLEN` works on `string` only; for `hash/list/set/zset/stream`, use `HLEN/LLEN/SCARD/ZCARD/XLEN` to count elements.

```bash
# Run only in lab or an approved maintenance window:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --bigkeys
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --memkeys
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 --hotkeys
```

`--bigkeys/--memkeys/--hotkeys` scan the keyspace and can consume significant resources or yield approximate results depending on Redis version and tracking settings. Avoid `KEYS *`, prolonged `MONITOR`, `DEBUG OBJECT`, or `MEMORY USAGE` on huge production collections. When scanning is mandatory, run rate-limited incremental `SCAN` per shard in direct cluster mode.

## 7. Mitigating Read-Hot Keys: App-Local Cache, Key Copies, and Proxy Query Cache

Suppose a hot product receives 20,000 `GET product:1001` per second at 4 KiB per reply. Payload alone approaches **78 MiB/s** from that shard (20,000 × 4 KiB) before protocol overhead. Because most replies don't change between requests, **cutting calls reaching the shard** outperforms adding shards.

### 7.1. Choosing Mitigations by Freshness Needs

| Mitigation | Impact | Data Freshness | Complexity |
| --- | --- | --- | --- |
| **Local L1 cache** per API Pod | Many GETs resolve in-process, slashing Redis QPS | Stale window bounded by TTL/invalidation | Medium; must coordinate across Pods |
| **Tair Proxy Query Cache** | Proxy caches hot request replies, offloading shards | Stale during proxy cache window | Low–medium if edition supports it |
| **Read/write splitting** | Offloads reads to read-only shard replicas | Dependent on replica lag and routing | Medium; verify consistency |
| **Controlled replica keys** | Multiple copies of same content across distinct slots | Stale if copies sync unevenly | High; requires app code/versioning |
| **CDN/HTTP cache** | Pushes public/cacheable reads closer to clients | Cache headers/TTL | Suits public catalogs; never for private data |
| **Rate limiting/queueing** | Caps excessive traffic, protects DB/cache | Can return 429/degrade | Must communicate limits and UX |

### 7.2. L1 Cache Inside ACK Pods

```text
API request -> Caffeine/L1 cache (e.g., 200–500 ms TTL)
                  |
                  +-- hit -> serve directly from Pod
                  |
                  +-- miss -> Redis/Tair Cluster
                                   |
                                   +-- hit -> return and warm L1
                                   +-- miss -> RDS/PolarDB source -> fill cache
```

**Pros:** each Pod absorbs repeated reads over short bursts. **Cons:** Pods hold diverging copies, event-driven invalidation lags, JVM heap grows, and HPA scale-out creates cold caches.

For rarely changing product details, a 300 ms–few-second TTL can be a sensible trade-off. For inventory or payment balances, never trust eventual L1 caches to decide **stock availability, funds, or charging**.

To prevent concurrent rebuilds: apply **per-Pod** singleflight on the same key (one loader runs, others wait) and add L1 TTL jitter. Cap L1 size and alert on heap pressure if millions of keys exist.

### 7.3. Tair Proxy Query Cache

Per **Tair Proxy features** docs (April 2026), supported Tair Enterprise memory-optimized / persistent-memory-optimized proxy modes can enable **`query_cache_enabled`**. The proxy caches **requests and replies** rather than copying entire keys. On supported setups, `query_cache_expire` ranges roughly **100–60,000 ms** (default 1,000 ms); disabled by default.

**Consistency warning:** when backend values mutate, proxy-cached responses **do not update immediately**; requests within the TTL receive stale replies. Never enable it for stock, limits, payments, or user privileges needing strong read consistency. Check edition/engine version and per-thread memory caps before enabling:

```text
query_cache_enabled: 1          # Tair Proxy parameter, ILLUSTRATIVE ONLY
query_cache_expire: 300         # 300 ms (not supported on all instances)
query_cache_mode: 0             # cache only shard-detected hotkeys
```

This is **not directly applyable YAML**. Change settings via the instance's parameter console under change management. Where supported, Tair-specific `QUERYCACHE INFO`/`QUERYCACHE KEYS` inspect activity; unavailable on Redis OSS/direct mode.

### 7.4. Replicating Hot Keys Across Multiple Slots (Only If Staleness Is Acceptable)

Instead of one `catalog:product:1001`, maintain N copies:

```text
catalog:product:1001:replica:0
catalog:product:1001:replica:1
catalog:product:1001:replica:2
catalog:product:1001:replica:3
```

Because these omit shared hash tags, they **can** land on different slots/shards; verify via `CLUSTER KEYSLOT`, since distinct names don't guarantee distinct shards. Clients pick a replica via `hash(userId) % 4` or coordinated selection—never let all clients hit `replica:0`.

**Hardest challenge is consistency:** price updates must update/invalidate all 4 copies. A cleaner variant in some systems writes **immutable versioned keys** behind a short-TTL `currentVersion` pointer—though the pointer itself can turn hot. If strict accuracy is mandatory, avoid replica keys for final prices/stock and query the transactional source.

### 7.5. Action Matrix by Read-Hot Workload

| Workload | Prefer | Avoid |
| --- | --- | --- |
| Trending public catalog/products | CDN/HTTP, short L1 TTL, conditional Tair query cache | Funneling every request onto one shard |
| Session lookup | Keyed by session ID; ultra-short L1 only if policy permits | Long L1 breaking logout/revocation |
| Stock display | Cached hint reads, re-verified via source transaction at checkout | Overselling from stale cache |
| Config flags | Versioned L1 + invalidation | Serving stale cache for strict access controls |
| Global leaderboard | Paginated/top-N and precomputed snapshots | Repeated `ZRANGE 0 -1` on giant sorted sets |

## 8. Write-Hot Workloads: Counters, Inventory, and Atomicity

**Write-hot differs from read-hot.** Adding L1 caches does not eliminate real `INCR` mutations. If every purchase of product 1001 executes `DECR stock:1001`, one key and one shard absorb all write traffic.

### 8.1. Rate-Limit Counters Distributed by User/Window

Replace `rate:global:202611290930` with:

```text
rate:api:prod:t42:user901:202611290930
rate:api:prod:t42:user902:202611290930
rate:api:prod:t42:user903:202611290930
```

Each user/window gets its own key, distributing load naturally. However, a **strict global rate limit across an entire tenant** cannot be enforced reliably by counting disjoint keys and summing asynchronously if hard caps are required. Use edge/gateway token buckets, hierarchical quotas, or consistency-defined rate-limiting services.

### 8.2. Striped Counters for Non-Instant Analytics

A `views:sku1001` key incremented 50,000 times/s can be split into `views:sku1001:stripe:0..15` and summed on read:

```text
write event -> stripeIndex = stableHash(eventId) % 16
           -> INCR views:sku1001:stripe:<index>

read approximate total:
           -> sum(GET all stripe keys)
```

Omit any shared `{sku1001}` hash tag if the goal is spreading across slots! Cross-slot `MGET` fails with `CROSSSLOT` in native Redis Cluster; pipeline individual GETs per slot/node or check Tair Proxy multi-key support. Summing across slots is **not an atomic snapshot**: writers keep incrementing during reads; suitable only for telemetry/view counts with defined error/delay tolerance.

### 8.3. Flash-Sale Inventory Requires High Accuracy

A stock counter cannot simply split into 16 stripes and read `SUM` to check availability: two concurrent buyers can both see stock and cause **overselling**.

Practical options:

1. **Authoritative RDS/PolarDB transaction:** row locks or conditional updates enforcing `stock >= qty`; Redis serves only as a display hint.
2. **Single-shard atomic decrement:** conditional Lua/single-key atomic ops; works while within one shard's throughput, paired with idempotent request IDs.
3. **Preallocated stock buckets:** partition stock into buckets/partitions summing to no more than real stock and route requests per bucket; requires careful quota allocation/reconciliation and adds complexity.
4. **Queue serialization:** gateway routes events into SKU-partitioned MNS/RocketMQ consumers where one or few workers process authoritative stock sequentially; raises latency while strictly preventing overselling.

**Never rely on bare Redis `DECR` to charge/place an order once.** If the client times out after `DECR` succeeds, retrying `DECR` deducts stock twice. Maintain an idempotency ledger/request ID and source transactions; in Lua, all referenced keys must share a Redis Cluster slot, and scripts still do not replace RDS/payment ACID.

### 8.4. Same-Slot Lua Constraint Example

```lua
-- Lua pseudocode illustrating an atomic single-shard stock guard only.
-- KEYS[1] = stock count, KEYS[2] = request marker (same hash tag).
-- ARGV[1] = quantity, ARGV[2] = marker TTL seconds.
if redis.call('EXISTS', KEYS[2]) == 1 then
    return 'DUPLICATE'
end
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
local qty = tonumber(ARGV[1])
if not qty or qty <= 0 then return 'INVALID' end
if stock < qty then return 'SOLD_OUT' end
redis.call('DECRBY', KEYS[1], qty)
redis.call('SET', KEYS[2], 'RESERVED', 'EX', tonumber(ARGV[2]))
return 'RESERVED'
```

Both keys must share a tag, e.g., `stock:{tenant42:sku1001}:available` and `stock:{tenant42:sku1001}:req:<requestId>`, co-locating them on one slot. **This is logic demo only, not production-ready**: you need proper TTLs, validation, durable ledgers, timeout handling post-script, restock/cancel/reconcile flows, and never treat Redis as the sole financial or stock record.

## 9. Splitting Big Keys, Bounding Collections, and Offloading Data

**Big keys are structural and capacity issues on a single key**, distinct from tiny hot keys. Mitigations:

| Type | Anti-Pattern | Improvement |
| --- | --- | --- |
| String | Storing large images/PDFs/documents | Move payloads to OSS; keep only object ID and small metadata in Redis |
| Hash | `user:42:all-orders` holding millions of fields | Split by user+month, buckets/scope; store full history in DB |
| List | Queue growing unbounded when consumers fail | Use MNS/RocketMQ; cap queue length and checkpoint |
| Set | One Set holding every active user on the site | Partition by tenant/time and batch-clean |
| Sorted Set | Giant leaderboard calling `ZRANGE 0 -1` every read | Paginate/top-N, shard by league/region/window |
| Stream | `XADD` growing forever without trimming | Retention/consumer groups, controlled `MAXLEN` |

### 9.1. Sharding a Large Hash Across Multiple Keys

```text
BAD:
  orders:all:2026         -> Hash with millions of fields

BETTER:
  orders:t42:2026-11:bucket:00
  orders:t42:2026-11:bucket:01
  ...
  orders:t42:2026-11:bucket:31
```

Bucket indexing by `hash(orderId)` prevents cramming everything into one slot. **Do not place `{t42:2026-11}` on every bucket**, or all 32 buckets land on the same slot. Splitting changes listing, sorting, and range queries; if SQL `WHERE` queries are needed, keep full datasets in RDS/PolarDB and cache individual records in Redis.

### 9.2. Avoid Scanning/Blocking Commands in Production

```text
Avoid:  KEYS *, HGETALL huge-hash, SMEMBERS huge-set, LRANGE 0 -1
Prefer: SCAN, HSCAN, SSCAN, ZSCAN with bounded COUNT;
        pagination, smaller values, TTLs, and UNLINK where supported.
```

`SCAN` does not guarantee a consistent snapshot while keys mutate, and may return duplicates or skip entries. If using `SCAN` for migrations/cleanup, implement idempotency and checkpoints. `UNLINK` lowers blocking during deletion, yet is irreversible and drops cached data—run only on approved keys.

### 9.3. Compression and Schema Tightening

A 50 KiB JSON object can shrink via minimal schemas, Protobuf/MessagePack, or compression; however, serialization/decompression CPU, network, and fragmentation still matter. Benchmark end-to-end p95 latency before rolling out compression broadly—never look solely at bytes saved.

## 10. Cache Penetration, Breakdown, and Avalanche: Three Distinct Miss Patterns

### 10.1. Cache Penetration: Nonexistent Keys

Bots repeatedly request `GET /products/invalid-id`. Cache misses → RDS returns 404 → next request misses again → unnecessary RDS load.

Mitigations: **input validation**, short-TTL negative caching (e.g., `NOT_FOUND` marker for 15–60 s), Bloom filters if the keyspace is stable and updated cleanly, and gateway rate limiting. **Bloom filters have false positives** (occasionally passing nonexistent IDs) and require deletion/update strategies; never use them as authorization sources.

### 10.2. Cache Breakdown/Stampede: Hot Key Expiration

```text
T0: hot product:1001 cache TTL expires
T1: 5,000 concurrent GETs -> cache miss
T2: 5,000 callers all SELECT RDS product:1001
T3: DB connection pool saturates, latency spikes
```

Mitigations:

- Per-Pod **singleflight** and/or a bounded-TTL distributed rebuild lease.
- **Stale-while-revalidate** for staleness-tolerant data with explicit hard deadlines and stale rules.
- **Cache warming** before flash sales without assigning identical TTLs.
- **Rate limits/backpressure** on DB fallbacks and circuit breakers when sources overload.
- **TTL jitter** and logical expiration to prevent concurrent rebuilds.

### 10.3. Cache Avalanche: Massive Simultaneous Expirations

Suppose a warmup job inserts 100,000 product keys at 09:00, all `EX 600`. At 09:10 they expire simultaneously → DB floods. Fix with per-key TTL jitter, staggered warm-ups, DB-capacity-capped app fallbacks, top-product prefetching, and chaos testing for cache outages.

**Never set "infinite TTL" on everything to cure avalanches:** data goes stale, misses invalidation, and balloons memory; classify freshness and failure handling instead.

### 10.4. Distributed Rebuild Lock: Clear Limits

```text
SET cache:rebuild:product1001 <random-token> NX PX 3000
```

Only one builder receives `OK`; other callers wait with timeouts or serve stale. On release, **verify token ownership and delete atomically** via Lua/supported primitives; never `DEL` another worker's lock if your lease expired. For RDS side effects or inventory, a TTL-based Redis lock **does not replace** authoritative DB transactions/idempotency/fencing.

## 11. TTL, Eviction, and Key Lifecycle Directly Shape Load Distribution

### 11.1. TTL by Business Requirement

| Data | Illustrative TTL | Determined By |
| --- | --- | --- |
| Public product catalog | 5–20 min, jittered | Price/description churn and invalidation |
| Stock display hint | Few seconds or push invalidation | Never used as checkout decision source |
| Order summary | 10–60 seconds | Read-after-write and session consistency |
| Session | Idle/hard timeouts per security policy | Logout/revocation, expiration |
| User rate-limit window | Until window ends + buffer | Never retain counters infinitely |
| Negative cache | 15–60 seconds | Acceptable delay for newly created IDs |
| Leaderboard | Update cycle | Freshness/compute trade-off |

These durations are **test examples**, not Alibaba Cloud defaults. Every key needs an owner, a TTL or cleanup policy, invalidation triggers, and cache-loss handling.

### 11.2. Spreading TTLs with Jitter

```text
TTL_base = 600 seconds
Jitter   = random integer in [0, 120]
TTL_real = 600 + Jitter
```

Randomness avoids expiring in the exact same second. For strict token/session deadlines, **never extend random TTLs past security limits**; use `TTL_base - jitter` or authoritative expiration timestamps.

### 11.3. Expiration vs. Eviction

**Expiration:** key hits its TTL deadline. **Eviction:** Redis/Tair drops keys near memory limits per `maxmemory-policy` or service rules. With `allkeys-lru`, hot keys stay while cold keys get evicted; with `volatile-ttl`, only TTL-bearing keys are eligible; each choice affects miss rates and durability.

If caches store rate-limit counters or important session state, eviction is not harmless. Avoid mixing evictable LRU caches with unrecoverable queues/locks/sessions in one instance.

### 11.4. Do Not Bundle Unrelated Keys Under One TTL and Hash Tag

Naming keys `{2026-11-29}:product:<id>` for "easy cleanup" forces **every product onto one slot**. TTL/jitter spreads expiry timing—it **never fixes skewed hash slots**. Use prefixes/namespaces for tooling discovery rather than one global hash tag just to bulk-delete a day's keys.

## 12. Read/Write Splitting and Consistency with Cluster Replicas

Enabling **read/write splitting** lets Tair route reads to read-only replicas to raise shard read QPS. However, asynchronous replication lags; during heavy writes or failovers, replica reads can return stale data.

| Query | Desired Behavior | Solution |
| --- | --- | --- |
| GET public catalog | Tolerates few seconds staleness | Read replica / L1 / TTL-bounded proxy query cache |
| GET session post-logout | Must reflect revocation promptly | Never serve stale replicas for permissions without invalidation |
| GET inventory pre-checkout | Zero overselling | Recheck stock in authoritative RDS/transaction |
| INCR rate counter | Per-user/window capping | Ensure writes hit master only, with retry/dedup policies |
| Multi-key Lua script | Single-shard atomicity | Properly scoped hash tags and verified script support |

**Do not confuse per-shard read replicas with adding shards.** Replicas scale reads over existing data; shards partition the keyspace—the two solve different bottlenecks. Hot **writes** still hit one shard's master and are not helped by read replicas.

### 12.1. Multi-Key Commands and Atomicity

| Operation | Native Direct Redis Cluster | Tair Proxy Mode |
| --- | --- | --- |
| `GET key` | Routed by slot | Proxy-routed |
| `MGET k1 k2` across slots | `CROSSSLOT` | Some modes/versions support cross-slot `MGET` |
| `MULTI/EXEC` across slots | Invalid | Never treat proxy as distributed atomic transactions |
| Lua `EVAL` across slots | Invalid | Depends on support; never rely on cross-slot atomicity |
| `CLUSTER KEYSLOT` | Inspect slot | Depends on command support |
| `INFO KEY` | Not native Redis | Tair Proxy-specific |

**A proxy splitting requests across shards does not create an atomic cross-shard snapshot or transaction.** When business logic needs multi-record consistency, co-locate a **bounded** aggregate in one slot or use a transactional database.

## 13. Scaling, Resharding, and Migration: Do Not Guess Hot-Key Fixes

### 13.1. When to Add Shards?

Adding shards helps when **many distinct keys** grow in size, CPU, and QPS, most shards approach capacity, and key cardinality is high. If one shard is hot due to a single hot key, adding shards won't reduce that key's QPS.

```text
Before: 4 shards × 4 GiB, healthy slot distribution
Scale to 8 shards:
  -> a portion of hash slots migrates to new shards
  -> diverse keys distribute more evenly
  -> key product:1001 still belongs to a single slot
```

### 13.2. Resharding Carries Operational Risk

Depending on edition/architecture, Alibaba Cloud provides **Change Configuration / Add Shards**. During migration, direct clients may see `MOVED`, `ASK`, `TRYAGAIN`, connection resets, or latency spikes; proxy mode hides some topology churn yet doesn't remove O&M risks.

Procedure:

1. Capture baselines for per-shard CPU, memory, QPS, bandwidth, p95/p99 latency, and errors.
2. Audit big/hot keys, as moving a big key or spiking traffic mid-reshard can drag out migrations.
3. Verify edition/Region, quotas, worker/client topology, mode, and change window.
4. Test Redis Cluster-aware clients in Staging for `MOVED`/`ASK`, reconnects/backoff/jitter.
5. Scale via Console, watching migration events and application health.
6. Verify slot coverage, memory balance, and endpoint/connection behavior.
7. Prepare load-shedding or topology rollback options per product capabilities; never assume an instant zero-impact rollback button exists.

For **cloud-native clusters**, 2026 docs state proxy/direct modes cannot switch in place on running instances; plan a restore to a new instance. Never switch client libraries to direct mode against a proxy endpoint without verifying protocol support.

### 13.3. Multi-Key Compatibility During Migration

Legacy apps on Standard Redis may use cross-slot `MGET` or `SELECT 1`. Moving to native direct Redis Cluster breaks those commands. **Run a compatibility inventory** before migrating: commands, Lua scripts, data types, default DB index, pipelining, transactions, and library versions. If relying on proxy compatibility, check the exact Tair features purchased rather than assuming all multi-key ops are atomic.

## 14. High Availability and Durability: Caches Have Failure Modes Too

Tair clusters with master/replica provide intra-shard HA depending on deployment mode. When a master fails, an eligible replica promotes. However:

- Connections can drop, latency spikes, and unreplicated writes can be lost.
- Clients retrying state-changing commands face **ambiguous outcomes** (e.g., `INCR` succeeded before reply dropped).
- Direct clients must refresh `MOVED`/`ASK` slot ownership; proxy clients must reconnect pools.
- AZ/Region failure tolerance depends on single/multi-zone layout and DR plans, not replica count alone.
- Edition-dependent Tair persistence/backups do not replace RDS/PolarDB or business backups when holding critical state.

### 14.1. Cache Misses When the Cluster Is Unavailable

```mermaid
flowchart TD
    REQ["Orders API request"] --> REDIS{"Tair available?"}
    REDIS -->|Hit| HIT["Return cached result"]
    REDIS -->|Miss / timeout| LIMIT["Circuit breaker + request budget"]
    LIMIT --> DB{"RDS/PolarDB healthy?"}
    DB -->|Yes| SOURCE["Read source, return result; best-effort refill"]
    DB -->|No| SAFE["Controlled degradation / 503 / stale if allowed"]
```

**Never let Redis timeouts push 100% of QPS directly onto the DB.** Guard fallbacks with concurrency caps, safe stale responses, rate limits, and bulkheads so a cache outage never topples the database.

### 14.2. Data That Must Not Be Lost

**Carts/sessions/stock/rate-limits** differ from pure product caches. If the cart lives solely in Redis, failover/eviction loss impacts users directly. Consider durable DBs, write-through/outbox, persistence, and backups matched to RPO/RTO. For checkout/payments, authoritative transactions belong in systems with tested consistency and recovery.

## 15. VPC, Authentication, TLS, RAM, and Redis Permissions Design

### 15.1. Private Connection Flow on Alibaba Cloud

```mermaid
flowchart LR
    CLIENT["Public client"] --> ALB["ALB / API Gateway"]
    ALB --> ACK["Orders API — ACK/ECS in VPC"]
    ACK --> TAIR["Tair private endpoint\nproxy/direct per config"]
    ACK --> DB["RDS/PolarDB authoritative"]
    TAIR --> SHARD["Master/replica shards"]
```

Normally, **only backend services** reach Tair via private VPC endpoints—never expose Redis directly to browsers or the Internet. Verify Region, VPC/vSwitch, Security Groups/ACLs, IP whitelists, DNS, and actual ports. In **direct mode**, clients may connect to **multiple shard VIPs/hosts** discovered via topology; allowing only one VIP/endpoint in firewall rules will break direct connections.

### 15.2. Cloud Permissions vs. Redis Command Permissions

| Layer | Protects | Common Mistake |
| --- | --- | --- |
| **RAM** | Who creates/deletes instances, edits configs, endpoints, backups, whitelists | Giving runtime apps Tair API admin rights |
| **Network/IP whitelist** | Allowed client source IPs or SGs reaching endpoint | Opening `0.0.0.0/0` to silence timeouts |
| **Redis auth/ACL** | Users/passwords and permitted commands/key patterns per version | Sharing one admin user across all microservices |
| **TLS** | Encrypts client–service traffic if mode supports it | Falling back to plain TCP on cert errors |
| **Application auth** | Which user can view a product/cart/tenant | Treating Redis key namespaces as tenant security |
| **Audit/logging** | Config changes and sensitive commands per service features | Printing raw keys/tokens/passwords in logs |

ACL command/key pattern rules vary by Redis version and edition. Check `AUTH`/`ACL`, engine version, and account type before applying vanilla Redis OSS syntax. Never put AccessKeys or Redis passwords in Docker images, public Helm charts, `redis-cli -a...` history, or source code.

### 15.3. TLS and Direct Mode

For **classic cluster direct endpoints**, August 2026 docs state prerequisites include **TLS disabled**. That is a constraint of that **specific legacy feature path**, not an excuse to waive encryption organization-wide. If policy mandates TLS, select a proxy/edition/connection architecture that supports it and check current docs rather than forcing direct mode for a few milliseconds.

For other modes, verify ports, CA certificates, TLS modes, and client compatibility beforehand. Even private VPC networks frequently require TLS per internal security policies.

### 15.4. Multi-Tenant Isolation

Prefixing keys with `tenantId` provides **namespace organization**, not isolation against a buggy app accepting arbitrary user-supplied keys. Always validate tenant identity in the API rather than trusting unauthenticated inputs; for strict isolation, separate Redis accounts/instances, encryption, and per-account access policies.

## 16. Spring Boot / Lettuce Client: Proxy and Direct Require Different Configs

### 16.1. Match Connection Mode to Instance

With Spring Boot 3 + Spring Data Redis/Lettuce, **proxy mode** uses a single endpoint:

```yaml
# application-proxy.yaml (illustrative, not a real endpoint)
spring:
  data:
    redis:
      host: ${TAIR_PROXY_HOST}
      port: ${TAIR_PROXY_PORT:6379}
      username: ${TAIR_USERNAME}
      password: ${TAIR_PASSWORD}
      timeout: 2s
      connect-timeout: 2s
      ssl:
        enabled: true
      lettuce:
        pool:
          max-active: 16
          max-idle: 8
          min-idle: 2
```

`ssl.enabled: true` only works when the target endpoint/port actually **enables TLS**. Configure TLS properly per allowed mode and security policy rather than blindly copying YAML. Inject variables from a secure secret/config system; never grant apps admin credentials.

With **direct mode**, the client must discover cluster topology:

```yaml
# application-direct.yaml (illustrative cluster-aware config only)
spring:
  data:
    redis:
      cluster:
        nodes:
          - ${TAIR_CLUSTER_SEED_HOST}:${TAIR_CLUSTER_PORT:6379}
        max-redirects: 5
      username: ${TAIR_USERNAME}
      password: ${TAIR_PASSWORD}
      timeout: 2s
```

The seed endpoint must return topology addresses **reachable by Lettuce**. In direct mode, the app opens connections to multiple shard VIPs/hosts, follows `MOVED`/`ASK`, and must refresh cluster topology periodically on resharding/failover. Never configure cluster-aware settings against proxy mode without checking Alibaba Cloud guidance for that instance.

**Config note:** These two YAML files are **mutually exclusive alternatives**—never mix `host` and `cluster.nodes` in one profile expecting Spring Boot to guess right. Verify Spring Boot, Lettuce, and TLS/ACL properties against your exact library versions.

### 16.2. Pipelining, Pooling, and Timeouts

| Component | Recommendation |
| --- | --- |
| Connections | Reuse connections with max/idle caps; never open TCP/TLS per GET |
| Command timeout | Shorter than HTTP request deadline; separate connect vs. command timeouts |
| Retries | Bounded exponential backoff + jitter; never blindly retry `INCR/DECR` on ambiguous outcomes |
| Pipelining | Batch commands to cut RTTs, splitting by node/slot in direct mode; not atomic |
| Multi-key | `MGET/MSET` need same slot in direct mode; proxy support varies by version |
| Serialization | Versioned JSON/MessagePack/Protobuf schemas, max value size, no unbounded object graphs |
| HPA scaling | Max Pod replicas × max connections must stay within proxy/data-node limits |
| Health checks | Don't tie minor Redis blips to Pod liveness probes causing mass restarts |

### 16.3. Cache-Aside with TTL Jitter (Java Pseudocode)

```java
// Java pseudocode assuming app-defined redis and productRepository abstractions.
ProductDto getProduct(String tenantId, long productId) {
    String key = "catalog:prod:" + tenantId + ":product:" + productId + ":v3";

    try {
        String cached = redis.get(key);
        if (cached != null) {
            if (cached.equals("__NOT_FOUND__")) return null;
            return decodeAndValidate(cached);
        }
    } catch (RedisTimeoutException err) {
        // Never push unbounded traffic to DB;
        // enforce circuit breaker / concurrency limiter at repository tier.
        metrics.increment("cache_timeout");
    }

    // Per-Pod singleflight or leased rebuild tier.
    return singleflight.run(key, () -> {
        ProductDto product = productRepository.findOne(tenantId, productId);
        if (product == null) {
            safeCacheWrite(key, "__NOT_FOUND__", 20); // seconds, illustrative
            return null;
        }
        int ttlSeconds = 600 + secureRandom.nextInt(121);
        safeCacheWrite(key, encode(product), ttlSeconds);
        return product;
    });
}
```

This is **illustrative pseudocode**, not ready-to-compile Java: `singleflight`, `safeCacheWrite`, and `RedisTimeoutException` depend on your libraries. Whenever L1/Tair Proxy/read replicas may serve stale data, TTL jitter cannot enforce read-after-write; use explicit invalidation/revisions per business rules.

### 16.4. Key Invalidation on Order Status Transitions

Rather than letting `orders:prod:t42:order:5001` stay stale for 10 minutes after `PAID`, emit **event invalidation** after RDS/PolarDB commits, protected by retries/outbox. For critical views, fetch authoritative status from the DB or verify revisions. A lost invalidation still falls back to TTL as a staleness cap, not an instant guarantee.

## 17. Benchmarking Workflow: Measure per Key, Shard, and End-to-End Latency

### 17.1. Test Both Workload Shapes

1. **Uniform workload:** e.g., 100,000 product keys accessed evenly to measure aggregate cluster throughput.
2. **Skewed workload:** 90% GETs on one product key, 10% across others, simulating viral/flash-sale traffic.

Compare **requests/s**, p50/p95/p99 latency, errors, per-shard CPU/bandwidth, connections, evictions, DB fallbacks, and hit rates. Never look only at total cluster QPS, as one hot shard can time out while peers sit idle.

### 17.2. Bounded Lab Load Generation

```text
prepare:
  create 10,000 small keys (100–500 bytes each) with varied TTLs
  record CLUSTER KEYSLOT of representative keys
  verify shard distribution and zero production data

uniform:
  20 clients × 1,000 requests each, random keys
  collect p50/p95/p99 + shard CPU/traffic

skewed:
  20 clients × 1,000 requests each
  90% GET same product key; 10% random keys
  collect p50/p95/p99 + hottest shard stats

mitigated:
  enable application L1 singleflight (within controlled TTL)
  repeat identical skewed workload
  compare Redis request count, data freshness, and p95/p99
```

Never run load tests without approved quotas and budget. These figures are **small lab suggestions**, not guaranteed benchmarks; load-generator hardware and network paths also skew measurements. When using `redis-benchmark`, verify direct/proxy compatibility, key generation, and randomization; **never** run a single-key benchmark and report it as uniform cluster capacity.

### 17.3. Verifying Hash Tags and Key Distribution

```bash
# In a cluster lab with sample keys; replace HOST/PORT and supply secure auth.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart321}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart321}:total'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'cart:{t42:cart322}:items'

# Avoid tenant-wide fixed hash tags:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'orders:{t42}:order:1001'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'orders:{t42}:order:1002'
```

Both keys for `cart321` must output the same slot. `cart322` uses a distinct tag and **normally** lands on a different slot; if a rare hash collision matches them, pick another ID and retest. In direct Redis Cluster, `MGET` across the two `cart321` keys succeeds in one slot; `MGET` across different carts throws `CROSSSLOT`.

### 17.4. Testing Multi-Key and CROSSSLOT in Direct Mode

```bash
# Lab only:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  MGET 'cart:{t42:cart321}:items' 'cart:{t42:cart321}:total'

# On native direct cluster, keys in distinct slots normally return CROSSSLOT:
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  MGET 'catalog:lab:product:1001' 'cart:{t42:cart321}:items'
```

The demo may return nil if keys aren't set yet, while still proving slot validation. **Never run the "CROSSSLOT must fail" test against proxy mode and misinterpret the result:** Tair proxy can handle cross-slot `MGET` differently.

## 18. Observability and Alerting: From Shard CPU to Business Errors

### 18.1. Metrics to Collect

| Metric | Source | Signal |
| --- | --- | --- |
| CPU utilization per shard | Tair Performance Monitoring / CloudMonitor | One shard hot while peers idle |
| Memory used/max per shard | Data node metrics | Big keys, missing TTLs, eviction pressure |
| Key count per shard | Key statistics/INFO | Uneven key-naming distribution |
| Read/write QPS per shard | Tair metrics | Read-hot vs. write-hot, spikes |
| Inbound/outbound bandwidth | Instance/shard/network | Large payloads/big keys or traffic amplification |
| Connected clients/proxy connections | Proxy/data node metrics | App HPA scaling or connection leaks |
| Evicted/expired keys | Redis INFO/metrics | Memory policy pressure and synchronized TTLs |
| Slowlog/blocking commands | CloudDBA/Slow Log | `HGETALL`, heavy Lua scripts, `KEYS` stalls |
| Hot key QPS/top keys | Top Key Statistics | Identifies exact hot keys and operations |
| Cache hit/miss rate | App metrics | Breakdown/penetration/avalanche |
| RDS QPS/connection pool | RDS/PolarDB monitoring | Cache miss storms hitting DB |
| Application p95/p99 latency/5xx | ALB/APM/SLS | Actual end-user impact |
| Failover/reconnects/redirects | Tair events and client logs | Slot migrations, connection resilience |

### 18.2. Thresholds and SLOs

A tool flagging hot keys at **5,000 QPS** by default does not mean you only alert at 5,000 QPS. Tune SLOs and thresholds to instance size, command mix, and read/write ratio. **Illustrative starting examples (must calibrate):**

- Single-shard CPU stays above 70–80% for several minutes and far exceeds the shard median.
- API read p99 breaches SLO despite low aggregate instance CPU.
- `evicted_keys` jumps, hit ratio drops, and DB fallback queries rise together.
- One key dominates a shard's QPS/traffic even below 5,000 QPS.
- Spikes in `CROSSSLOT`, `MOVED`, timeouts, or reconnects after deploys/migrations.

Inspect **CPU, network, memory, and app requests over the same timeline** to avoid misdiagnosis. High shard CPU might stem from an O(N) Lua script rather than hot GETs.

### 18.3. Sensitive Data in Logs

Keys may contain customer IDs, session identifiers, or product info. When exporting Top Key / Slow Logs, hash/mask sensitive identifiers and never dump raw values or JWTs/tokens into SLS or incident tickets. Enforce log retention, auditor permissions, and isolated backup buckets.

## 19. FinOps: Bigger Clusters Do Not Mean Optimal Cost

Alibaba Cloud Tair/Redis-compatible pricing varies by Region, edition, node/shard spec, cloud-native/classic deployment, HA mode, billing method, and add-on features:

| Cost Category | Driver | Optimization |
| --- | --- | --- |
| Shards/master/replica nodes | Node counts and RAM/compute per shard | Measure per-shard distribution before scaling |
| Read/write splitting | Read-only nodes/proxy resources per config | Enable only for genuinely read-heavy loads |
| Tair Enterprise features | Specialized structures, proxy cache/edition fees | Weigh benefits vs. edition upgrade cost |
| Memory/disk storage | Keys/values/overhead, fragmentation/persistence | TTLs, cap collection sizes, offload BLOBs → OSS |
| Traffic/bandwidth | Key payloads, cross-AZ/Region paths, egress | Cut repeated reads via L1/CDN; test compression |
| Observability | CloudMonitor/SLS/DAS, log retention | Sampling, avoid logging raw keys/values |
| Backup/DR | Snapshots, cross-region copies, restore tests | Match retention to RPO/RTO |
| Source database | DB miss storms during cache outages | Singleflight, rate limits, warmed caches |
| Application operations | Incident response, data migrations, testing | Standardize key naming, runbooks, alerts |

### 19.1. Preliminary Cost Formula

```text
Monthly_cluster_cost ≈
   sum(shard_node_hours × price_by_spec)
 + sum(replica_or_readonly_node_hours × applicable_price)
 + supported_proxy/edition charges
 + storage/backup/network/logging

End_to_end_cost = Monthly_cluster_cost + RDS/PolarDB fallback load
                + ECS/ACK app resources + operations
```

Example: four shards average 25% CPU while one key sends 90% of traffic to Shard A. Scaling to eight shards **raises cost** while the hot shard stays overloaded. If L1 cuts 80% of Redis GETs for that key (hypothetical lab figure), SLO improves without adding shards. Compare bills **after measuring**, rather than applying a uniform USD price across Regions.

### 19.2. Memory Impact of Key Replication

Copying a 128 KiB value across 16 replica keys grows raw value memory alone from 128 KiB to 2 MiB (excluding metadata/fragmentation). Writes must update 16 keys and risk slow invalidation. For large values, favor L1/proxy caching or shrink payloads before creating numerous key replicas.

## 20. Incident Runbook: One Hot Redis Shard Causes Orders API Timeouts

### Phase A — Isolate and Protect Safety

1. Record **Region, instance ID, architecture, mode (proxy/direct), edition, shard count**, and incident start time.
2. Identify business impact: slow catalog, failed checkouts, misbehaving rate limiters, or full Redis outage.
3. Capture aligned dashboard snapshots: **per-shard CPU, memory, QPS, bandwidth, connections**, app p99/5xx, and RDS QPS.
4. If bots/flash-sale surges drive traffic, apply ALB/API Gateway rate limits and circuit breakers rather than immediately deleting keys or adding shards.
5. If overselling is possible, **never bypass RDS/PolarDB stock checks** just because Redis is overloaded; throttle checkout per business policy instead.
6. Freeze unrelated Redis key schema/TTL or node config changes during triage.

### Phase B — Identify Skew Type

| Observation | Likely Bottleneck | Next Step |
| --- | --- | --- |
| One shard high CPU/read QPS, normal memory | **Read-hot key** | Top Key Statistics, L1/proxy cache, read splitting |
| One shard high CPU/write QPS | **Write-hot key** | INCR/DECR/Lua frequency, limit serial writes |
| One shard high RAM, normal key count | **Big key** or many large values | Offline key analysis, Top Big Keys, HLEN/ZCARD |
| One shard far higher key count | **Key distribution/tag skew** | `CLUSTER KEYSLOT`, audit tags and app key builders |
| All shards spike QPS simultaneously alongside DB QPS | **Cache avalanche / traffic surge** | TTL jitter, fallback caps, rate limits |
| Redis QPS drops while RDS QPS & misses climb | **Cache breakdown/penetration** | Singleflight, negative caching, input validation |
| `MOVED`/timeouts jump after resharding | **Topology/client mismatch** | Client cluster refresh, endpoint mode, ACL/VPC |
| High CPU/latency with no standout hot key | **Slow command/script** | Slow Log, O(N) commands, huge response payloads |

### Phase C — Controlled Mitigation

**Read-hot:** enable short-lived app L1 cache, trim response payloads, leverage CDN for public content, or evaluate Tair proxy query cache / read replicas if **data staleness lag** is acceptable.

**Write-hot:** rate-limit inputs, partition by user/entity or batch where semantics permit; move stock to queues/source transactions. Never clone stock keys arbitrarily and break atomicity.

**Big key:** replace full-collection fetches with pagination/SCAN, cap cardinality, offload large BLOBs to OSS, and clean up via checkpointed migrations. Never run `DEL`/`HGETALL` on giant production keys as a quick check.

**Hash-tag skew:** fix the key builder in a new release under a v2 namespace, warm/migrate cleanly, and expire old keys via TTL. Never flip hash tags wholesale during peak load without measuring the resulting DB miss spike.

### Phase D — Verify and Decide on Scaling

1. Compare before/after p95/p99, 5xx, timeouts, **hot-shard** CPU/bandwidth, hit/miss ratios, and RDS load.
2. Verify correctness: pricing, session/logout, stock, duplicate orders, and rate-limit enforcement.
3. Only if load is evenly distributed and all shards approach limits should you propose adding shards/specs or read-only nodes.
4. During resharding, watch `MOVED`/`ASK`/`TRYAGAIN`, client/endpoint modes, slot coverage, and app errors.
5. Document timeline, changes made, staleness risks, rollback plan, and preventive action owners.

### Phase E — Prevention

Standardize key ownership, schema versions, TTL+jitter, per-shard monitoring, hot/big key alerts, skewed-load testing, and DR drills. Add pre-merge checks or architecture reviews to catch misplaced `{tenant}`/`{global}` tags.

## 21. Hands-On Lab: Hash-Slot Distribution and Measured Hot-Key Mitigation

### 21.1. Lab Prerequisites

Use a **dedicated lab Tair/Redis OSS-compatible cluster** with at least **three shards** if quotas/budget permit, connected via proxy or direct mode as appropriate. Run from an ECS/ACK Pod in the same VPC using scoped Redis credentials from a secret manager.

**Never run traffic generators in Production, never run prolonged `MONITOR`, never run `FLUSHDB`/`FLUSHALL`, and never delete keys outside the lab prefix.** Hosts, users, and passwords in examples are placeholders. Without a live cluster/permissions, complete the design + expected-results analysis without claiming real benchmarks were executed.

### 21.2. Task A — Survey the Cluster

1. Record Region, edition (Redis OSS/Tair Enterprise), architecture, shard count, HA mode, proxy/direct mode, and endpoint.
2. Run `INFO`, `CLUSTER INFO`, and `CLUSTER SLOTS` if supported; record `slot coverage`.
3. Inspect **Performance Monitoring** for per-shard CPU/QPS/memory/traffic baselines.
4. Confirm direct-mode clients handle `MOVED`/`ASK`; draw a key → slot → shard map.
5. Audit IP whitelists, TLS, ACLs, TTL policies, and quotas/pricing before generating data.

### 21.3. Task B — Prove Hash Tag Behavior

Create a few small keys under `lab:` (short TTL, synthetic data only):

```bash
# Use the lab endpoint and secure credentials; never put passwords in argv.
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart321}:items' '2-products' EX 600
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart321}:total' '150000' EX 600
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  SET 'lab:cart:{t42:cart322}:items' '1-product' EX 600

redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart321}:items'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart321}:total'
redis-cli -c -h REDIS_CLUSTER_HOST -p 6379 \
  CLUSTER KEYSLOT 'lab:cart:{t42:cart322}:items'
```

Expected conclusion: both `cart321` keys share the exact same slot. `cart322` uses a different tag and **usually** maps elsewhere; if a hash collision occurs, swap the cart ID and retest. On direct Redis Cluster, `MGET` on the two `cart321` keys works in one slot, while cross-cart `MGET` fails with `CROSSSLOT`.

### 21.4. Task C — Simulate Skewed Distribution

Create two key groups:

```text
Group GOOD:
  lab:order:100001, lab:order:100002, ... lab:order:110000
  -> many unique keys, no shared hash tag

Group BAD:
  lab:{tenant42}:order:100001, lab:{tenant42}:order:100002, ...
  -> all keys share one hash tag, single slot
```

Generate a **small count** well within lab quotas with 300–900 s TTL using a concurrency-limited script/client. Count slot distribution with `CLUSTER KEYSLOT` and inspect data-node metrics.

**To prove:** Group BAD piles into one slot; Group GOOD spreads across many slots. You do not need a million keys to verify this. Static tagged keys won't spike CPU at idle, yet demonstrate the structural risk when one tenant gets busy.

### 21.5. Task D — Hot-Key Reads and Mitigation

1. Seed a small `lab:catalog:product:1001` with enough TTL to outlast the run.
2. Generate two workloads: uniform (across many product IDs) and skewed (90% GET on the single key); **rate-limit the generator** and abort if p99 or CPU breaches lab thresholds.
3. Inspect Top Key Statistics / per-shard CPU to confirm whether the key tops QPS.
4. Enable **short-TTL L1 cache and singleflight in the test app** and re-run the exact same load profile.
5. If Tair Enterprise proxy query cache is available and permitted, measure an additional run and record its stale window.
6. Compare Redis GET counts, hottest-shard CPU, app p95/p99 latency, cache freshness, and DB load.

**Never push traffic just to cross the 5,000 QPS threshold** if quotas don't permit; 100–500 QPS suffices to measure client-side and aggregate skew. Never use cache-miss benchmarks to report cache-hit performance.

### 21.6. Task E — Big Key Inspection and Safe Cleanup

1. Create **one small Hash** of 100–1,000 fields under the lab prefix—never create multi-hundred-MB keys.
2. Check `HLEN`, `TYPE`, and `TTL`; compare `HGET field` with paginated `HSCAN`.
3. Explain why `HGETALL` on a real Hash with millions of fields risks blocking and massive payloads.
4. Propose `lab:orders:<month>:bucket:<N>` instead of `lab:all-orders`.
5. Delete **only verified lab keys** with `UNLINK` if supported; verify remaining TTL/keys.

### 21.7. Task F — Cache Stampede and Failure Modes

1. Seed a hot key, shorten lab TTL, and let concurrent callers hit it upon expiration.
2. Count RDS/mock backend reads per simultaneous miss.
3. Add **singleflight**, TTL jitter, and negative caching for unknown products, then re-measure.
4. Simulate a Tair timeout in **mock/staging** and verify circuit breakers prevent DB fallback storms.
5. Document staleness risks if read replicas/proxy cache serve old product data; never test against live payments.

### 21.8. Acceptance Matrix

| Test | Scenario | Passing Criteria |
| --- | --- | --- |
| T01 | Cluster inventory | Mode, edition, 3+ shards (if quota allows), and baseline recorded |
| T02 | Hash slots | 16,384 slots and key mapping explained accurately |
| T03 | Same-cart hash tag | `items` and `total` share one slot |
| T04 | Tenant-wide hash tag | Multiple order keys collapse onto one slot; anti-pattern documented |
| T05 | Direct multi-key | Cross-slot `MGET` errors per native protocol |
| T06 | Proxy capability | Cross-slot differences documented per Tair edition/mode |
| T07 | Uniform workload | Per-shard metrics balanced alongside app QPS |
| T08 | Hot-key workload | Hot key/slot/node identified or simulated with evidence |
| T09 | L1/proxy mitigation | Redis requests/shard load drops and freshness measured |
| T10 | Read-only replicas | Explains replication lag and zero write-hot relief |
| T11 | Write-hot inventory | Idempotency/transactions or queues prevent overselling |
| T12 | Big-key analysis | Uses `HLEN`/`SCAN`, avoids giant `HGETALL` |
| T13 | Cache breakdown | Singleflight/negative caching cuts backend fan-out |
| T14 | Redis unavailable | Circuit breaker and bounded fallback active |
| T15 | Security | Private endpoint, ACL/TLS per mode, zero leaked credentials |
| T16 | FinOps | Evaluates shards/nodes, RAM, TTL, and scaling cost |
| T17 | Cleanup | Removes only lab keys, leaves zero resources past retention |

**Evidence to submit:** cluster and slot diagrams, key schema and hash tags, bounded load scripts, Top Key/per-shard metrics, before/after latency, consistency/stock notes, diagnostic commands, security checklist, and cost estimate. Where a live environment wasn't available, label outputs as **expected results** rather than executed Alibaba Cloud benchmarks.

## 22. Production Design Checklist

- [ ] Chosen Standard vs. Cluster based on cardinality, data size, QPS, and read/write mix—not just total RAM.
- [ ] Verified proxy/direct mode, feature limits, and client handling of `MOVED/ASK/CROSSSLOT`.
- [ ] Avoided mixing direct/proxy client configs or planning mode switches on cloud-native without migration plans.
- [ ] Key schema encodes service/env/tenant/entity ID/version and omits raw secrets/PII.
- [ ] Avoided tenant-wide/global hash tags collapsing keys onto one slot.
- [ ] Used same-slot hash tags strictly for bounded groups truly needing atomic multi-key ops.
- [ ] Verified sufficient key cardinality, reviewed hot-SKU/user cases, and bounded collection sizes.
- [ ] Assigned owners for TTL/expiration/invalidation, policy-aligned jitter, and negative caching where appropriate.
- [ ] Implemented stampede/penetration/avalanche protections and bounded DB fallbacks.
- [ ] Addressed hot reads with L1/proxy query cache/read replicas where staleness tolerance allows.
- [ ] Protected hot writes and inventory via idempotency and authoritative DB/queues/transactions.
- [ ] Never equated proxy multi-key support with cross-shard distributed atomicity.
- [ ] Avoided big keys, `HGETALL`, or `KEYS *` in Production; migrations use safe `SCAN`/`UNLINK`.
- [ ] Configured Top Key Statistics/per-shard metrics and alerts before shards saturate.
- [ ] Tracked app p95/p99 latency, Redis shard CPU, DB fallbacks, and error rates together.
- [ ] Configured HA master-replica, VPC/TLS, ACLs, client reconnects, and failover drills.
- [ ] Ensured Redis cache never holds the sole copy of critical transactions without matching durability/DR.
- [ ] Separated RAM and Redis permissions; apps hold only needed commands and key patterns.
- [ ] Documented runbooks for resharding, topology changes, credential rotation, and controlled cleanup.
- [ ] Modeled FinOps across shards/replicas/edition/network/backups/logging and downstream DB fallback costs.
- [ ] Load-tested both **uniform and skewed key distributions**, not just aggregate throughput.

## 23. Alibaba Cloud and Redis Reference Documentation

Verify against official **Tair (Redis OSS-compatible)** documentation for your exact Region, edition, instance architecture, and minor version. Limits stated reflect docs published through **11/2026** and may evolve across upgrades:

- [Tair — Service architectures](https://www.alibabacloud.com/help/en/redis/product-overview/product-architecture) — standard/cluster, master/replica, read/write split (08/2026).
- [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances) — proxy/direct modes and cluster HA (08/2026).
- [Tair — Core terms](https://www.alibabacloud.com/help/en/redis/product-overview/terms) — 16,384 slots, shard counts, and node definitions.
- [Tair — Handle data skew](https://www.alibabacloud.com/help/en/redis/user-guide/deal-with-data-skew-issues) — causes of uneven memory/key counts and hash tags.
- [Tair — Query slot or node for a key](https://www.alibabacloud.com/help/en/redis/support/query-the-data-node-and-slot-of-a-key) — `CLUSTER KEYSLOT` and `INFO KEY` (08/2026).
- [Tair — Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) — hot/big key QPS/memory thresholds and history (08/2026).
- [Tair — Identify and handle large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — diagnostics, splitting keys, replica keys, and avoiding O(N).
- [DAS — Top Key Analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis) — hot/big key analytics for Redis/Tair.
- [Tair — Proxy features](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes) — cross-slot commands, proxy query cache, and stale responses (04/2026).
- [Tair — Direct connection mode](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) — cluster-aware clients, routing, MOVED/ASK (02/2026).
- [Tair — Manage direct endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/manage-direct-address/) — classic mode TLS/upgrade/zone limits (08/2026).
- [Tair — Cloud-native proxy/direct switching](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — requires restore to new instance (03/2026).
- [Tair — Change architecture](https://www.alibabacloud.com/help/en/redis/user-guide/change-the-architecture-of-an-instance) — standard↔cluster migration limits (08/2026).
- [Tair — High CPU troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) — per-shard CPU and hotkeys (08/2026).
- [Tair — High traffic troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance) — key skew, slow O(N)-style commands, and QPS throttling (2026).
- [Tair — High memory troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — TTL, memory pressure, and evictions (2026).
- [Tair — Common connection errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting) — CROSSSLOT, READONLY, DNS/whitelist, and TLS (2026).
- [Redis documentation — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — key hash slots, hash tags, MOVED/ASK, and topology.
- [Redis documentation — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) — TTL and maxmemory policies.

**Lab note:** Redis key names, endpoints, traffic profiles, TTLs, QPS, and threshold figures here are illustrative only; run mutating commands strictly on lab resources. Business outcomes remain anchored by RDS/PolarDB or an appropriately durable transactional system. **Good key design distributes load, yet cannot eliminate hot keys when one entity gets massive traffic; combine observability, sensible caching, rate limiting, and proper consistency design.**
