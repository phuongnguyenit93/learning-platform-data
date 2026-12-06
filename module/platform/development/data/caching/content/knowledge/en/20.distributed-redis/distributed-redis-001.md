# Redis Replication and Replica Read Lag

> **Chapter:** Distributed Redis  
> **Module:** DATA_CACHING  
> **Focus:** Designing caches with Redis primary and replicas to improve fault tolerance or scale read throughput, while controlling replication lag, read routing, version consistency, origin load, and failover behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how **Redis replication** operates, distinguishing primary, replica, failover, and sharding.
2. Distinguish **update propagation time from Redis primary to replica** from **time from DB commit until the new value appears in Redis**.
3. Identify scenarios where a replica returns stale data, returns a miss/negative cache at the wrong time, or exhibits version regression after failover.
4. Choose read routing from primary, replica, or authoritative source according to eventual consistency, read-your-writes, and freshness contracts.
5. Understand the limits of `WAIT`, replication offset, TTL, and replica write-condition parameters; do not treat them as strong consistency protocols.
6. Apply these principles in Redis Cluster, Sentinel, Lettuce, Spring Data Redis, and Caffeine L1.
7. Estimate bandwidth/CPU/RAM, detect full resyncs, insufficient replication backlog, and bottlenecks on replicas.
8. Design metrics, alerts, benchmarks, fault injection, and runbooks to measure replica lag **on the actual read path**.

## 1. Why Does Redis Need Replicas?

A single Redis instance can serve heavy read traffic, yet remains a risk point if hardware, process, network, or deployment zone failures occur. Redis replication allows keeping copies of the primary's data on other Redis instances.

Two common goals:

- **High availability:** a replica can be promoted to primary via Sentinel/Redis Cluster or operational procedures, enabling recovery after a failure.
- **Read scaling:** some requests can read from replicas to reduce read load on the primary, when the application accepts that replicas may lag.

Other goals include isolating certain read workloads or establishing a foundation for cache data recovery. However, replication incurs network, memory, and CPU costs; a replica is not an authoritative business data source just because it holds a copy.

### Illustrative Architecture

```mermaid
flowchart LR
    API["API / Spring Boot"] --> L1["Caffeine L1"]
    L1 -->|Miss| Router["Redis-aware client"]
    Router -->|Read primary| P["Redis primary"]
    Router -->|Read replica when permitted| R1["Redis replica A"]
    Router -->|Read replica when permitted| R2["Redis replica B"]
    P -->|Async replication| R1
    P -->|Async replication| R2
    P -.-> DB["Origin DB on cache miss / refresh"]
```

The dashed arrow from Redis to DB in the diagram represents the **application's** behavior of going to the origin on a miss; Redis does not automatically call the DB to load data.

**Principle:** a replica is a copy **of the Redis primary**, not automatically a direct replica of PostgreSQL or an upstream API.

## 2. Three Concepts That Must Not Be Conflated

| Concept | Role | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Replication** | Transfers state/updates from primary to replica | Replicas are always caught up at read time |
| **Sharding / Redis Cluster slots** | Distributes keys across multiple primaries to spread capacity/load | A single key is split evenly across multiple primaries |
| **Failover** | Switches a replica's role to replace an unavailable primary | No loss of any cache write ACKed prior to failure |

A primary with two replicas still has **one logical dataset** for that shard, held across multiple copies; the logical dataset capacity does not triple. To increase logical data capacity, you usually must add **primaries/shards** and distribute keys appropriately.

An additional replica can take read traffic and improve redundancy, while simultaneously generating more replication traffic and increasing the number of data copies held in RAM.

## 3. Standard Redis Replication Is Asynchronous

In standard replication mode, upon receiving a valid write command, the primary executes it and responds according to the command's semantics. Data is propagated to replicas **asynchronously**, so at the time the caller receives the ACK, a replica may not yet have processed that update.

```mermaid
sequenceDiagram
    participant Writer as API writer
    participant P as Redis primary
    participant R as Redis replica
    participant Reader as API reader
    Writer->>P: SET K = revision 12
    P-->>Writer: OK
    Reader->>R: GET K
    R-->>Reader: revision 11 (not caught up)
    P-->>R: Replication stream containing SET revision 12
    Reader->>R: GET K on subsequent request
    R-->>Reader: revision 12
```

This is possible behavior even when all nodes are healthy. **Replication lag** is the delay before a replica applies state that the primary already has.

Important note: a `SET` command to the Redis primary may also be writing back data **loaded from the DB earlier**. Therefore, a replica being caught up with the primary does not mean Redis is caught up with the database.

## 4. What Stages Must an Origin Update Pass Through?

Assume PostgreSQL is the product source, Redis is L2 cache, and Caffeine is L1 in each JVM.

```text
t0: DB COMMIT revision 42
       |
       |  A. Event/outbox/consumer + cache publication
       v
t1: Redis primary stores revision 42
       |
       |  B. Redis async replication
       v
t2: Redis replica has applied revision 42
       |
       |  C. Caffeine L1 invalidate / refresh / version check
       v
t3: Readers in other JVMs stop receiving revision 41
```

There are at least three distinct sources of delay:

- **Publication lag:** `t1 - t0`, from DB commit to cache primary.
- **Replication lag:** `t2 - t1`, from primary to replica.
- **L1 propagation/stale lag:** `t3 - t2` in an L1-dependent path as illustrated.

Stages may overlap or have multiple branches; the timeline is not always a simple chain. An additive upper bound only makes sense **if each stage actually has an upper bound** and clear ordering/conditions:

\[
S_{\text{end-to-end}}\lesssim
S_{\text{publish}}+
S_{\text{replicate}}+
S_{\text{L1}}
\]

**Do not assume a finite upper bound:** if an event is lost, a Redis update fails, a replica disconnects, or an L1 misses invalidation, stale duration can exceed any expected cycle.

## 5. Slow Replica Reads Are a Consistency Property, Not Just Latency

The phrase "slow replica read" has two distinct meanings:

1. **High response latency:** `GET` at the replica takes many milliseconds due to CPU/network/queue.
2. **Replica lag:** the replica responds quickly, but the value is still an old revision.

These two metrics are **independent**. A Redis GET taking 0.5 ms can still return revision 19 when the primary already has revision 20. Conversely, a replica may already have revision 20 while the response takes 70 ms due to network or a big key.

| Scenario | GET Latency | Freshness | Conclusion |
| --- | --- | --- | --- |
| Healthy replica, caught up | Low | Sufficient | Usable according to read policy |
| Replica lagging 5 seconds | Low | Stale | Do not use for requests needing latest/min revision |
| Fresh replica, distant network | High | Sufficient | Correct data but fails latency SLO |
| Replica connection error | Timeout | Unknown | Must not infer key MISS |
| Stale Caffeine L1 | Very low | Stale | Redis replication catching up is still insufficient |

When investigating why users "still see old data," **do not just measure Redis command p99**. You must look at source revision, cache revision, and where the request actually stops.

## 6. Read States That Must Be Distinguished

A read coordinator should not rely solely on `value != null` to decide whether to return data.

| Result | Meaning | Usually Appropriate Response |
| --- | --- | --- |
| `VALID_HIT` | Value satisfies key/schema/revision/freshness | Return from the tier being read |
| `HIT_BUT_STALE` | Value exists but revision is lower than required | Skip replica/L1; try primary or source |
| `MISS` | Key absent/expired/evicted | Try next tier or load origin within budget |
| `NEGATIVE_HIT` | Source confirmed NOT_FOUND per cache policy | Return 404 only if negative entry is still valid |
| `REPLICA_UNAVAILABLE` | Cannot connect or timed out | Route/fallback per error policy |
| `UNKNOWN_AFTER_TIMEOUT` | Unknown whether write command executed | Do not blindly retry or assume state unchanged |
| `SCHEMA_MISMATCH` | Value incompatible with current code | Controlled bypass/invalidation |

**Specifically:** a lagging replica can return **MISS** for a newly created key on the primary; if the application treats that as proof the DB lacks the entity, it can return a false 404. Similarly, a replica may still hold a negative cache `NOT_FOUND` after an entity was just CREATED and the primary updated.

## 7. How Do Primary and Replica Read Paths Differ?

### 7.1. Reading Only Redis Primary

```text
API -> GET Redis primary -> HIT / MISS / ERROR
```

Advantages:

- No lag **between Redis primary and replica** in the read result.
- A read immediately following a successful `SET` on **the same primary without failover**, with proper routing and no concurrent writes, can see that write.
- Easier to enforce minimum revision in many cache use cases.

Limitations:

- Primary may be stale **compared to DB** due to publication lag.
- Primary can still be overwritten by an old loader if the application uses unconditional `SET`.
- Failover/partition can change the primary and lose some unreplicated cache writes.
- Hot keys and high read traffic share CPU/network with write/replication workloads.

**Do not describe "reading Redis primary" as a linearizable read with respect to DB transactions.**

### 7.2. Reading from Replicas

```text
API -> read routing -> Redis replica -> HIT / STALE / MISS / ERROR
```

Advantages:

- Can reduce read QPS on the primary.
- Leverages replicas at favorable network locations in certain topologies.
- Some display workloads allow eventual consistency.

Limitations:

- May return stale values or miss for recent writes.
- Multiple replicas have varying lag; two consecutive requests may observe revision **going backward**.
- Failover and resync can cause timeouts or topology churn.
- Reading from replicas is not free: CPU, RAM, bandwidth, and client connections increase.

**Recommendation:** only route read groups that tolerate staleness to replicas; keep a primary/authoritative fallback path when requests require a minimum version.

## 8. What Does Eventual Consistency Mean in Caching?

In the context of Redis replication, **eventual consistency** can be interpreted as: if the primary stops changing and connectivity/replication continue operating normally, replicas can gradually converge toward the primary's state.

It **does not** promise:

- Every read after a write ACK sees the new version.
- Every replica converges in exactly 50 ms or 5 seconds.
- Readers never see revisions regress when switching replicas.
- Every ACKed write before failover is preserved.
- Cache always equals PostgreSQL when the DB is updated outside the cache.

A system displaying recommended content may tolerate a few seconds of staleness. However, authorization, quota, order placement, or transaction confirmation flows generally must not use a stale replica cache as final proof.

Read contracts must be determined by business requirements; Redis replication itself does not decide them.

## 9. Read-Your-Writes: Reading Back After Just Writing

Suppose a user updates a product name:

```text
PUT /products/p17
  -> DB commit revision 51
  -> publish Redis primary revision 51
  -> HTTP 200 returns revision 51

GET /products/p17 immediately after
  -> Another API instance
  -> Redis replica revision 50
  -> returns old name if there is no read guard
```

This violates **read-your-writes**.

A solution pattern:

1. Source DB issues a **monotonically increasing revision** per resource/aggregate.
2. PUT returns the committed revision (e.g., 51).
3. Client/HTTP session carries `minimumRevision=51` on the next GET.
4. L1/Caffeine or Redis replica is only a valid hit if entry revision ≥ 51.
5. If replica is too old, try Redis primary.
6. If primary also does not reflect the DB commit yet, read authoritative source or wait within deadline.
7. Do not silently lower minimum revision on timeout.

```mermaid
flowchart TD
    A["GET key with minRevision=51"] --> B["Caffeine L1"]
    B --> C{"revision >= 51?"}
    C -- "Yes and valid" --> Z["Return result"]
    C -- "No" --> D["Redis replica / Redis L2"]
    D --> E{"revision >= 51?"}
    E -- "Yes and valid" --> Z
    E -- "No" --> F["Redis primary"]
    F --> G{"revision >= 51?"}
    G -- "Yes and valid" --> Z
    G -- "No / error" --> H["Read authoritative DB or fail per deadline"]
```

**Limitation:** min revision protects at least the version the client wrote; it does not prove another user hasn't written revision 52. For latest/linearizable requirements, a stronger read contract at the appropriate source must be used.

## 10. Monotonic Reads: Avoiding Revision Regression

Even when a user does not write, two consecutive reads may be routed across two different replicas:

```text
Request A -> Replica R1 -> revision 80
Request B -> Replica R2 -> revision 78
Request C -> Replica R1 -> revision 80
```

The user sees state go back in time. This can happen when R1 and R2 have different replication speeds.

To maintain **monotonic reads** for a session:

- Track the highest high-watermark revision the session has ever received.
- Every subsequent read carries that `minimumRevision`.
- Skip stale values at replica/L1; try primary/source or wait within deadline.
- If the source/resource is deleted/recreated, use a clear enough version/incarnation ID so revisions from different lifetimes are not compared.
- Do not use API clock timestamps as a revision in place of source-confirmed ordering.

This mechanism has metadata overhead and can reduce replica hit ratio, but provides a more consistent observation contract for users.

## 11. Redis Replication Operates via an Update Stream

A replica connects to the primary, synchronizes data, and continues receiving new changes.

At a conceptual level:

1. Replica connects and negotiates replication state.
2. If sufficient matching replication history exists, the process can do **partial resynchronization**.
3. If continuation is impossible, a **full synchronization** of the dataset is required.
4. Replica continuously applies the change stream while the connection is stable.
5. Lag can occur due to network, CPU, buffers, backpressure, or connection failures.

```mermaid
flowchart TD
    A["Replica reconnect"] --> B{"Can partial resync?"}
    B -- "Yes: matching offset/backlog" --> C["Receive missing stream segment"]
    B -- "No" --> D["Full resync: transfer snapshot and relevant changes"]
    C --> E["Apply replication stream"]
    D --> E
    E --> F["Replica catches up to primary given sufficient capacity"]
```

Actual mechanics depend on Redis version, configuration, and timing of changes; this is a conceptual diagram, not a detailed protocol trace.

## 12. PSYNC, Replication ID, Offset, and Backlog

Redis uses **replication ID** and **offset** information to identify replication stream history. A primary maintains a replication backlog (a region of replication history) so a briefly disconnected replica has a chance to resume from its previous position.

Key points:

- **Offset** represents a position in the replication stream, not directly a Unix timestamp.
- **Replication ID** identifies the stream history the offset belongs to; comparing bare offset numbers across unrelated histories can be misleading.
- **Backlog** must be large enough to retain the missed stream segment for partial resync to be possible.
- If a replica is offline too long or the backlog no longer retains the required segment, the replica may have to perform a full resync.
- A failover can change replication history and require replication ID-aware logic.

### Offset Gap Is Not Seconds of Lag

Suppose:

```text
Primary offset: 100,000,000
Replica offset:  88,000,000

Gap = 12,000,000 bytes in stream (simplified)
```

The difference is meaningful in terms of **bytes not yet caught up** within the same history, but cannot automatically be converted to "12 seconds of replica lag."

With a **steady** write rate of 6 MiB/s, a 12 MiB gap corresponds to roughly 2 seconds of data under an idealized model; however, with write bursts, compression/protocol overhead, stalled replicas, or failover, that conversion can be wildly inaccurate.

**Must measure concurrently:** offset gap, stream throughput, last I/O, reconnect/full sync, and ideally revision lag from write to replica visibility.

## 13. What Does a Full Resync Cost?

When partial resynchronization is insufficient, primary and replica may need to transfer an initial snapshot, then apply changes arriving during the sync.

Costs to budget for:

- CPU to create/transfer the snapshot according to Redis mechanics and persistence/diskless sync config.
- RAM, copy-on-write pressure, or temporary buffers when forking/snapshotting.
- Network bandwidth to transfer the dataset.
- CPU and RAM on the replica to receive/restore the data.
- Replication backlog and buffered writes during snapshot transfer.
- Duration while the replica is not ready to satisfy freshness read contracts.
- Impact on p95/p99 of Redis primary, app, and DB during fallback.

**Do not treat full resync as a free operation or a mere "file copy."** When datasets are large and write rates are high, syncing can trigger cascading effects.

### Headroom Calculation

A primary with a 20 GiB dataset in RAM and a newly joining replica can cause significant temporary network and memory spikes. Before adding a replica, check:

1. Primary node still has memory/CPU headroom.
2. Bandwidth to the replica accommodates existing traffic.
3. Replica has enough RAM for the dataset and overhead.
4. Persistence/replication buffer policies will not push nodes into OOM.
5. Ability to throttle/warm-up or pick a low-traffic window.
6. Alarms exist for sync progress, replication lag, and client errors.

## 14. Sizing the Backlog for Disconnection Windows

A rough estimation formula:

\[
B_{\text{needed}} \gtrsim
W_{\text{replication bytes/sec}}\times
T_{\text{disconnection}}
+\text{headroom}
\]

Suppose the replication stream writes an average of **4 MiB/s**, and you want to survive a **120-second** replica disconnect via partial resync under steady-rate assumptions:

\[
B_{\text{base}}=4\times120=480\text{ MiB}
\]

This is only an **estimated stream volume**. Actual backlog sizing must account for peak write bursts, multiple reconnects, safety margins, and resource limits. Replication byte volume does not necessarily equal logical value size in Redis.

### What If the Backlog Is Too Small?

1. Replica disconnects.
2. Primary keeps accepting writes and stream history advances.
3. By the time the replica returns, the missing stream segment is no longer in the backlog.
4. Replica must full sync instead of partial sync.
5. Snapshot transfer can spike CPU, RAM, and network on primary/replica.
6. During sync, read routing must avoid replicas that do not satisfy the freshness contract.

**Do not size backlog from a single average calculation** while ignoring headroom and actual peak bursts.

## 15. Redis Cluster: Replicas Attach to Shards, Not Replace Shards

In Redis Cluster, primaries own hash slots; replicas follow their respective primary. For example:

```text
Shard A: primary A -> replica A1, A2
Shard B: primary B -> replica B1, B2
Shard C: primary C -> replica C1, C2

16,384 slots are divided among primaries.
Replicas hold copies of the dataset of the primary they follow.
```

Adding replica A3 adds another copy of **shard A**; it does not automatically expand the logical keyspace into a new shard. When adding primary D and resharding slots from A/B/C, the data of slots moved to D must be migrated via cluster procedures; this is **resharding**, not just replication.

### Read Routing in Redis Cluster

By default, many cluster clients send reads to the primary. To use replicas for reads, you must configure **read preference/routing** and driver support; under the Redis Cluster protocol, a connection to a replica used for reading may require the `READONLY` command per cluster semantics.

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
INFO replication
```

These commands help observe topology/roles depending on Redis version; you should not manually parse an output and hardcode slot ownership in business code.

**Warning:** multi-key commands must obey slot rules; reading from replicas does not turn a cross-slot `MGET` into a valid transaction on Redis Cluster.

## 16. Redis Sentinel: Discovery and Failover Differ from Cluster Sharding

Redis Sentinel monitors primary/replicas and supports automatic discovery/failover in the appropriate model. Redis Cluster additionally provides hash-slot sharding and its own topology management mechanisms.

| Aspect | Sentinel + primary/replica | Redis Cluster |
| --- | --- | --- |
| Divides keyspace into 16,384 slots | Not a function of Sentinel | Yes |
| Monitors and fails over primary | Sentinel coordinates under its model | Cluster manages failover via its topology |
| Replica lag | Can occur | Can occur |
| Read routing to replicas | Requires client/app configuration | Requires client/app configuration |
| Guarantees synchronous replication by default | No | No |
| Reading from Redis guarantees exact DB commit | No | No |

**Do not lump Sentinel and Cluster into the same mental model as if both systems were completely equivalent in discovery, slot routing, or failover.** Choose based on actual topology and driver.

## 17. READONLY and Read Preference: Use Intentionally

In Redis Cluster, replicas can be used for read commands under the read-only protocol support. The `READONLY` command informs the node that the client accepts reading from a replica; it **does not** create a guarantee that "the replica is always fresh."

```redis
READONLY
GET product:t42:p17
READWRITE
```

This is a protocol description on an appropriate cluster connection, **not** an instruction to send directly to every Redis node in production. Cluster-aware drivers typically handle the necessary operations.

### Distinguish Two Modes

- **Replica-preferred:** prefers replicas, can fall back to primary per driver when no suitable replica is available.
- **Replica-only:** attempts to read replicas and may fail when replicas are unavailable.

Exact semantics depend on the library and read preference configuration. Choose the mode based on freshness/availability SLOs rather than defaulting to replica-preferred for every key.

### No Single Read Preference Fits All Endpoints

An API may have:

- GET catalog: replica-preferred when eventual consistency is allowed.
- GET after PUT: primary/source path with minimum revision.
- POST confirm order: authoritative source, never using stale replica cache for decisions.
- GET recommendation: replica or approved snapshot, with low-risk fallback.
- GET access permissions: fail-closed or check trusted source.

## 18. Lettuce: Illustrative Replica-Read Configuration

A Java API example following the Lettuce Redis Cluster model:

```java
import io.lettuce.core.ReadFrom;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import java.util.List;

// Seed nodes and specific URIs must configure TLS/ACL per environment.
RedisClusterClient client =
    RedisClusterClient.create("redis://redis-seed.internal:6379");

StatefulRedisClusterConnection<String, String> connection =
    client.connect();

// Apply only to workloads that tolerate replica lag.
connection.setReadFrom(ReadFrom.REPLICA_PREFERRED);

String value =
    connection.sync().get("product:t42:p17");

// Close at bean shutdown, not at the end of each request.
connection.close();
client.shutdown();
```

This is an **API-oriented** example, not a complete production configuration. You must verify read preference types, topology refresh, TLS, authentication, timeouts, and availability for the **Lettuce version in use**.

**Note:** `ReadFrom.REPLICA_PREFERRED` can send a GET to a replica and receive a stale revision even though the primary is already updated. Do not use the same policy for reads requiring a minimum version without validation/bypass logic.

### A Read Path with Minimum Revision

```java
public ProductSnapshot readWithFloor(ProductKey key, long minRevision) {
    ProductSnapshot local = l1.getIfPresent(key);
    if (acceptable(local, key, minRevision)) {
        return local;
    }

    ProductSnapshot replicaValue = readRedisReplica(key);
    if (acceptable(replicaValue, key, minRevision)) {
        return replicaValue;
    }

    ProductSnapshot primaryValue = readRedisPrimary(key);
    if (acceptable(primaryValue, key, minRevision)) {
        return primaryValue;
    }

    // Redis primary may not have been published from DB yet.
    return readAuthoritativeSourceAtLeast(key, minRevision);
}
```

The methods here are **application pseudocode**; timeouts, Redis error classification, authorization, negative cache, and source budgets are needed. It does not automatically enforce a consistency guarantee if `readAuthoritativeSourceAtLeast` merely queries a lagging PostgreSQL read replica.

## 19. Spring Data Redis: Configuring CacheManager Alone Is Not Enough

Spring Cache can abstract GET/PUT/EVICT, but it does not decide for the application whether a stale value is acceptable.

A configuration using Redis typically must answer:

1. Is `RedisConnectionFactory` using Lettuce or Jedis?
2. Is deployment standalone, Sentinel, or Cluster?
3. Does the client enable read-from-replica and at what scope?
4. What serializer and key prefix do RedisCacheManager/RedisTemplate use?
5. Where are TTL, cache key, projection version, and invalidation defined?
6. Does a `@Cacheable` method require read-your-writes or current revision?
7. When a replica lags, does the read path fall back to primary/source?
8. Is there a Caffeine L1, and can it remain stale after Redis catches up?

Annotation example:

```java
@Cacheable(
    cacheNames = "product-display",
    key = "#tenantId + ':' + #productId + ':' + #locale"
)
public ProductView readForDisplay(
        String tenantId,
        String productId,
        String locale) {
    return repository.loadDisplay(tenantId, productId, locale);
}
```

**This annotation alone does not prove** whether GET goes to primary or replica, compares source revision, or splits into two tiers. Those behaviors depend on CacheManager/provider and service design.

If request groups need different consistency contracts, use **dedicated read coordinators/facades** rather than applying a global replica preference to all cache names and hoping it is safe enough.

## 20. Caffeine L1 Plus Redis Replicas: Staleness Can Accumulate

Suppose Redis primary and replicas eventually catch up, yet one JVM still holds an old Caffeine entry.

```text
t=00s DB commit rev22
t=01s Redis primary publish rev22
t=03s Redis replica apply rev22
t=04s JVM A L1 still holds rev21, 40s TTL remaining
t=05s API reads at JVM A -> L1 HIT rev21
```

This is a failure **outside replication lag**: the application stops at L1 without ever contacting Redis. Adding another replica or making replication faster will not fix an L1 missed invalidation.

### Re-issuing Expiry Risk

```text
t=00 Redis replica has rev21, 2s TTL remaining
t=01 Caffeine L1 miss -> loads rev21 from replica
      application accidentally grants L1 a full 60s TTL
t=02 Redis key rev21 expires
t=40 L1 still returns rev21 if there is no other guard
```

**Redis remaining TTL does not prove freshness against DB**, yet passing a valid deadline/remaining TTL when populating L1 avoids extending an about-to-expire lifetime.

Mechanisms to combine:

- Source revision/generation inside the value.
- Event/outbox invalidation or resync across L1s.
- Per-tier TTL/expiry with conditions not to extend stale entries.
- Minimum revision on the read path when business logic requires it.
- Stale-served metrics at the API, not just `INFO replication`.

## 21. TTL and Replication: Understanding Domains of Responsibility

Redis manages key expiry by TTL/deadline. In a primary/replica topology, expiry and deletions must be coordinated through replication to avoid excessive divergence across copies; do not assume every replica runs a completely independent "private TTL countdown" like two isolated Redis instances.

For application caches, distinguish:

- **Expiry:** key is no longer served as a valid hit per Redis policy.
- **Replication delay:** replica has not yet applied updates/DELETEs from primary.
- **Source update:** database changed, possibly without Redis invalidation yet.
- **L1 expiry:** Caffeine has its own deadline reflecting only what it loaded.
- **Eviction:** key removed due to memory policy, potentially before TTL.

```redis
SET product:t42:p17 "serialized-revision-22" PX 60000
PTTL product:t42:p17
```

`PTTL` gives remaining time of the **Redis key on the node executing the command**, not proof that the source has not changed. In Redis Cluster and read-from-replica, pay attention to which node receives the command, read routing, replication lag, and value metadata.

### Negative Cache and DELETE

A replica may still hold a `NOT_FOUND` entry while the primary already received a CREATE, or hold a pre-DELETE value. Returning a negative hit from a replica right after source CREATE/DELETE without a revision/generation guard can expose users to 404s or deleted values.

**Do not cache timeouts as NOT_FOUND**; distinguish transport errors from authoritative confirmation that an entity does not exist at the source.

## 22. What Is WAIT and What Is It Not?

Redis provides the `WAIT` command to wait for a specified number of replicas to report receiving/processing replication up to the required offset for the client's writes per the command's semantics.

Example:

```redis
SET product:t42:p17 "revision-22" PX 60000
WAIT 1 200
```

Conceptual interpretation:

- `SET` was sent to the primary.
- `WAIT 1 200` asks to wait for **at least one replica** to acknowledge the required replication level or time out after 200 ms.
- The return value of `WAIT` is the **number of replicas that acknowledged** per the condition; the caller must check whether the desired threshold was reached.
- `WAIT` must be issued in the proper **client/connection context** tied to the writes being awaited; do not arbitrarily send it over another connection expecting it to wait on earlier writes.
- In Redis Cluster, scope is per relevant node/stream, not a cluster-wide or DB-wide barrier.

### What WAIT **Does Not** Guarantee

1. Does not turn Redis into a generally **strongly consistent** store.
2. Does not make DB transactions and Redis cache publication atomic.
3. Does not guarantee **all** replicas have caught up when waiting for just one replica.
4. Does not guarantee the next client is routed to **the exact replica** that ACKed.
5. Does not guarantee writes are durably fsynced to disk on all nodes.
6. Does not eliminate data loss possibilities across failover/partition scenarios.
7. Does not cause another Caffeine L1 to invalidate.
8. Does not provide read-your-writes for users if the read path still skips revision checks.

**Therefore:** `WAIT` can increase the likelihood that replicas received certain updates and help soft durability/visibility requirements, but it is **not** a substitute for version-aware reads or an authoritative source.

## 23. min-replicas-to-write Is Not a Per-Write Quorum Commit

Redis has options to restrict a primary from accepting writes when not enough replicas meet configured connection/lag thresholds, such as:

```text
min-replicas-to-write
min-replicas-max-lag
```

These options can help **reject writes when replication health is clearly degraded**, but they do not mean every write is ACKed by multiple replicas before the primary returns success.

Distinguish:

- **Health-based admission:** enough replicas are considered connected/caught up within a health window.
- **Per-write acknowledgment:** caller actively waits for a number of replicas to confirm the write's offset, e.g., via `WAIT`.
- **Durability:** data survives restarts/crashes via corresponding persistence mechanisms.
- **Business correctness:** Redis value must not regress behind the DB source revision.

Do not merge these four concepts under the word "quorum" and claim strong consistency.

## 24. Why Can a Replica Lose Updates on Failover?

A sequence of events:

```text
t0 Primary P has revision 30; replica R has revision 30
t1 Client SET revision 31 to P
t2 P ACKs client, R has not yet received revision 31
t3 P suffers an immediately unrecoverable failure
t4 System promotes R to primary
t5 Reader hitting new primary R sees revision 30
```

**Result:** Redis can lose cache updates recently ACKed on the old primary. This does not necessarily lose business data if the DB is the authoritative source; however, read-your-writes relying purely on Redis can be violated until the cache is repaired.

A proper cache system must:

- Not use Redis cache as the sole commit log for critical business state.
- Be able to rebuild from the database or authoritative source.
- Carry source revision/generation in the payload.
- Bypass/refresh from source when minimum source revision exceeds cached revision.
- Separate failover, replication lag, and publication lag errors in metrics.

**Do not infer that WAIT returning enough replicas at one point eliminates all possible loss in every failure topology.** Safety depends on failover paths, persistence, ACKs, and which node gets promoted.

## 25. Replica Reads Scale Reads, but Cost Resources

Suppose a primary receives 30,000 GET/s and many SET/s. Offloading 15,000 GET/s to two replicas can reduce read CPU/network on the primary. However:

- Primary still must send the replication stream to both replicas.
- Replicas bear the new read QPS plus the cost of applying replication.
- Connections/network to replicas may cross availability zones.
- Replicas can lag if CPU/network is overly consumed by read traffic.
- Client serialization/deserialization and memory/GC still occur in the application.
- Adding replicas increases the number of dataset copies and total fleet RAM.

### Estimating Replication Network

Suppose a primary generates roughly **20 MiB/s** of replication traffic per replica over a steady window. With two replicas:

\[
B_{\text{primary outgoing,replication}}\approx
2\times20 =40\ \text{MiB/s}
\]

This is simple **logical replication egress**, excluding protocol, resync, TLS, networking overhead, or other connections. If the primary/network is already near saturation, adding a replica can worsen lag itself.

**Do not use "more replicas" as the sole fix when a single hot key causes overload.** Caffeine L1, HTTP caching, or different traffic designs can reduce Redis QPS more effectively when data semantics permit.

## 26. Geographically Distant Replicas: Network vs. Freshness Trade-off

A replica in a distant network region can help local services reduce latency compared to calling a remote Redis primary, but:

- Replication streams over WAN have high RTT and variability.
- Network partitions can temporarily stop a replica from catching up.
- If the replica serves reads during a partition, it can become very stale.
- After reconnect, partial or full resync may be required.
- Low response latency from API to nearby replica **says nothing** about lag from the distant primary.
- Data residency/security policies may prohibit replicating across certain regions.

### Two Independent SLOs

For example:

- **GET latency SLO:** p99 Redis replica read under 10 ms.
- **Freshness SLO:** do not return revisions older than 5 seconds after DB commit on required API groups.

A replica near the API may satisfy the first SLO while failing the second. If strict freshness bounds are needed, use version validation, events, and authoritative sources rather than relying purely on network proximity.

## 27. Estimating Stale Windows by Update Frequency

A very simple model:

- A key is updated steadily by the source about once every **30 seconds**.
- Redis primary is assumed to be updated immediately.
- Replica always lags by exactly **2 seconds** per update.
- Requests are uniformly distributed in time with no L1.

In every 30-second cycle, nearly 2 seconds of requests can observe an old revision on the replica:

\[
P_{\text{stale,idealized}} \approx
\frac{2}{30}=6.67\%
\]

**This is not the stale probability measured in production.** In reality, lag is not constant, updates/reads are not uniform, keys differ in hotness, write bursts occur, and L1 caches add staleness. Stale rates must be measured on actual traffic/revisions instead of applying this idealized formula to SLOs.

**Academic takeaway:** an average 2-second replication lag can cause a significant stale rate if keys are updated frequently; do not evaluate based solely on a single p50 lag figure.

## 28. Observing Replication via Redis Commands

Useful commands for investigation:

```redis
INFO replication
ROLE
INFO stats
INFO memory
INFO clients
CLUSTER SHARDS
```

`CLUSTER SHARDS` applies when the topology is Redis Cluster and the version supports it; `INFO replication` and `ROLE` help inspect role/replication state on the relevant node.

### Some Common Fields

| Field / Metric | What It Helps Answer | Limitations |
| --- | --- | --- |
| `role` | Whether node is master/primary or slave/replica per output | Does not indicate how fresh the data is |
| `connected_slaves` on primary | How many replicas are connected | Connected does not mean caught up |
| `master_repl_offset` | Replication stream offset at primary | Not a DB commit timestamp |
| `slave_repl_offset`/replica offset | Position processed/recorded by replica per version | Must compare within same replication history |
| `master_link_status` on replica | Is the link to primary up/down? | Up does not prove replication lag = 0 |
| `master_last_io_seconds_ago` | How long since last I/O on the link | Not directly the stale age of a key |
| `master_sync_in_progress` | Whether replica is currently full syncing | Does not replace completion/availability metrics |
| Replication backlog size/active | Ability to partial resync | Does not replace measuring peak write bandwidth |
| `sync_full`/`sync_partial_*` | Frequency of full/partial syncs per available INFO fields | Must check version, counter deltas |
| Replica reconnect/error | Is the replication link stable? | Client-side reads can still fail separately |
| `used_memory`/RSS | Capacity pressure | Replication buffers/COW can exceed estimates |

**Do not infer:** `master_link_status:up` → "can read replicas with strong consistency." It is merely an operational signal.

### Application Metrics

Redis does not know which revision the DB source just committed. To measure source freshness, instrument the application:

- Source revision/commit event ID.
- Cache envelope revision at Redis primary.
- Observed revision at replica.
- Revision received by the user after Caffeine L1.
- Event publication/invalidation lag.
- Number of replica bypasses due to low revision.
- Number of fallbacks to primary/DB and corresponding cost.

## 29. Measuring Lag by Offset vs. Measuring Lag by Time

Three common measurements:

### A. Offset Gap

\[
\Delta_{\text{offset}}=
\text{primaryOffset}-\text{replicaOffset}
\]

Useful for finding replicas falling behind the stream, but must compare within the same replication ID/history and at aligned sampling times. Two non-simultaneous INFO calls can yield inaccurate real-time differences.

### B. Health/Last ACK

Based on link status and time since replica ACK/I/O. Useful for detecting disconnected/stalled replication, but **does not directly tell how old a key's value is relative to the DB**.

### C. End-to-End Version Visibility

1. Source or write path issues revision R and records commit timestamp.
2. Application publishes snapshot with revision R to Redis primary.
3. A probe reads the replica for the same key and checks revision R.
4. Measure time from primary publication to visibility at replica.
5. Measure separately from DB commit to visibility across the full read path, including Caffeine.

**Approach C is closest to correctness/freshness goals**, but probing must be safe, contain no sensitive data, and create negligible load.

### Clock Skew Warning

Comparing timestamps across nodes with skewed clocks can make `lag_ms` negative or inaccurate. Prefer reliable sequences/revisions for state checks; use timestamps from a sufficiently synchronized time domain when calculating explicit latency.

## 30. Handling Stale Replicas Without Causing a DB Avalanche

A system may define the rule:

```text
Valid L1 hit? -> return
L1 stale/miss -> read Redis replica
Replica >= minRevision? -> return
Replica < minRevision? -> try Redis primary
Primary >= minRevision? -> return
Else -> source DB within deadline and load budget
```

However, **do not neglect budgets**:

- Many requests simultaneously detecting a stale replica can flood the primary.
- During primary failover, many GET timeouts can simultaneously fall back to DB.
- Different keys becoming stale together create multi-key workload; per-key single-flight does not cap total QPS.
- Repeated replica/primary retries can hold threads/pending queues past deadlines.
- When L1 is invalidated en masse, DB load spikes even when Redis is healthy.

Required safeguards:

1. Shared request deadline.
2. Per-JVM and cluster-wide budgets for fallback to primary/DB.
3. Per-key coalescing where useful.
4. Circuit breakers for Redis and origin.
5. Rate limits, bounded queues, and load shedding.
6. Distinguish **permitted** stale payloads from sensitive data that must fail-closed.
7. Measure `replica_rejected_revision` rate to understand consistency cost.

## 31. Java Pseudocode: Versioned Envelope and Guarded Routing

An illustrative cache envelope:

```java
public record ProductCacheEnvelope(
        String tenantId,
        String productId,
        String projectionVersion,
        long sourceRevision,
        String name) {}
```

Read coordinator in pseudocode:

```java
public final class VersionAwareRedisReader {
    private final ProductLocalCache l1;
    private final RedisReplicaReader replica;
    private final RedisPrimaryReader primary;
    private final ProductRepository source;
    private final SourceLoadBudget budget;

    public ProductCacheEnvelope read(
            ProductKey key, long minimumRevision) {

        ProductCacheEnvelope value = l1.find(key);
        if (acceptable(value, key, minimumRevision)) {
            return value;
        }

        value = replica.findWithinDeadline(key);
        if (acceptable(value, key, minimumRevision)) {
            l1.putWithRemainingLifetime(key, value);
            return value;
        }

        value = primary.findWithinDeadline(key);
        if (acceptable(value, key, minimumRevision)) {
            l1.putWithRemainingLifetime(key, value);
            return value;
        }

        try (SourcePermit permit = budget.tryAcquireOrThrow()) {
            ProductSnapshot current =
                source.loadAtLeastRevision(key, minimumRevision);

            ProductCacheEnvelope result = toEnvelope(current);
            publishIfGenerationCurrent(key, result);
            return result;
        }
    }
}
```

This is **architectural pseudocode**; interfaces, methods, and classes must be implemented by the application. Things the example deliberately does not hide:

- Redis timeout must be a distinct error type, not converted to NOT_FOUND.
- Source budget/deadline must span across JVMs and multiple keys.
- `acceptable` checks tenant/schema/TTL/min revision, not just revision comparison.
- Negative caching needs its own result type and CREATE/DELETE invalidation.
- `publishIfGenerationCurrent` needs real conditional publication; blind `SET` can regress state.
- When cache entries are empty, generation markers/revision floors must be protected if strong guarantees are required.
- Caffeine L1 must not renew expired lifetime on payloads fetched from Redis.
- Repository methods must actually read a source meeting min revision, not simply query a lagging DB read replica.

## 32. Do Not Let Stale Cache Updates Regress the Primary and Replicate to Replicas

A race condition:

```mermaid
sequenceDiagram
    participant L as Cache loader A
    participant DB as DB
    participant W as Writer B
    participant P as Redis primary
    participant R as Redis replica
    L->>DB: Load revision 40
    W->>DB: COMMIT revision 41
    W->>P: Publish revision 41
    P-->>R: Replicate revision 41
    DB-->>L: Result revision 40 (late)
    L->>P: SET revision 40 (unconditional)
    P-->>R: Replicate revision 40
    Note over P,R: Both primary and replica can revert to the old version!
```

If you measure only replica offset lag, both nodes can be **completely caught up** yet both contain revision 40 — wrong relative to DB revision 41. This is a **publication correctness bug**, not replication lag.

Protections:

- Monotonically increasing source revision or generation.
- Atomic version-aware conditional put on Redis, alongside a source revision floor.
- Do not resurrect old versions when an entry was just deleted/evicted and lacks a revision marker.
- Invalidation events emitted after commit, using an outbox if reliability is required.
- Caffeine L1 and read path reject values below min revision.
- Test loaders finishing later than writers, including during Redis failover.

**Goal:** preserve business ordering, not just Redis command ordering.

## 33. Replica Lag with Negative Caching and Key Deletions

Two notable variants:

### Newly CREATED Entity

```text
Redis primary: product K = PRESENT revision 2
Redis replica: product K = NOT_FOUND revision 1
Client reads replica: false 404 without generation/min revision
```

### Newly DELETED Entity

```text
Redis primary: K invalidated or tombstone revision 9
Redis replica: K = PRESENT revision 8
Client reads replica: may return deleted entity
```

For low-risk data, applications can tolerate a bounded stale window. For authorization, restriction lists, or transactional data, reading a stale replica can be a critical bug.

**Tombstones and incarnation IDs** may be needed when an entity is deleted and recreated with the same ID, or when revisions reset across resource lifetimes. A plain `DEL` removes the cache entry without recording what minimum revision is acceptable afterward.

## 34. Testing Replication Lag with Controlled Fault Injection

Maintain a multi-level test suite:

| Scenario | How to Reproduce | What to Prove |
| --- | --- | --- |
| Replica catches up | Write revision R, read primary/replica | Values converge when link is healthy |
| Replica delayed | Use network delay or controlled pause in test env | Replica reads may be stale, but read guard never returns wrong data |
| Read-your-writes | PUT rev R then GET on another API instance | Never receives revision lower than R |
| Monotonic reads | R1 fresher than R2, route two requests | Session never sees revision regress |
| Primary cache unpublished | DB commits R, Redis primary still has R-1 | Falls back to authoritative source when required |
| Stale Caffeine | L1 holds R-1 while Redis replica has R | Invalidation/min revision protects read |
| Negative cache CREATE | Replica still has NOT_FOUND | Never returns false 404 for requests with min revision |
| DELETE/RECREATE | Replica holds prior-lifetime entity | Generation/tombstone suffices to block |
| Read replica timeout | Block connection to replica | Fallback honors deadline and budget |
| Full resync | Disconnect replica long enough to prevent partial resync in test | Monitor sync progress, avoid routing sensitive reads |
| Failover | Cut primary in staging with in-flight writes | Do not assume all ACKed data survives; repair from DB |
| WAIT timeout | Block replica ACK | Application inspects ACK count, never treats timeout as rollback |
| Heavy read on replica | Increase replica GET QPS under control | Replication lag, CPU/network, and p99 are measured |
| Cross-zone replica | Add network latency/jitter | Separate GET RTT from data staleness |
| DB loader race | Loader R-1 completes after commit R | Conditional publication does not regress |
| 10,000 keys stale together | Sudden traffic across many keys | Global source budget protects DB |

**Do not sever primary connections or trigger full resyncs in production just to test.** Use controlled staging/chaos environments with clear goals, representative workloads, and recovery procedures.

## 35. Writing Deterministic Tests Instead of Relying on Sleep

A reliable read-your-writes test should not merely do:

```text
SET K revision 10
sleep(50ms)
GET from replica
assert == 10
```

Because 50 ms is not a replication time contract. That test may pass locally and fail under CI/network congestion.

Instead try:

1. Set up primary and replica in a test environment.
2. Write revision R and **confirm the primary received it**.
3. Control network/proxy or a test seam so the replica intentionally remains at R-1.
4. Invoke the read coordinator with `minimumRevision=R`.
5. Assert the response **does not** return R-1, instead falling back to primary/source or failing cleanly.
6. Allow the replica to catch up, assert eventual convergence.
7. Set a short request deadline to verify behavior when the replica never catches up.

For loader/writer races, use `CountDownLatch`/controlled Futures in Java to hold loader R-1, commit R, then let loader R-1 finish; do not wait for races to happen by chance.

**Tests must verify behavior and invariants**, not just "replica eventually returns the same String."

## 36. How Should a Freshness SLO Be Expressed?

An example SLO **with clear conditions**:

> Within the specified catalog read API group, 99.9% of updates are reflected in responses within 10 seconds of DB commit; for requests requiring a minimum revision, versions lower than that floor are never returned, falling back or failing intentionally instead.

This SLO requires:

- Reliable DB commit/source revision timestamps.
- End-to-end visibility measurement to response, not just Redis replica offset.
- Enumerated scope of endpoints/keys/tenants.
- Handling when events/replicas disconnect or workers stop.
- Separation between stale-tolerant requests and min-revision requests.
- Error budgets and early alerting.

A metric of "replica offset gap p95 = 0" is insufficient to prove this SLO, because Redis primary and L1 can still be stale due to publication/invalidation paths.

### Two-Way Alerting

**Technical alerts:**

- Replica link down or repeated full resyncs.
- Offset gap continuously growing.
- Replica ACK/I/O age rising.
- Primary/replica p99 CPU/network/memory hitting thresholds.
- Increasing Redis command timeouts/reconnects.

**Business alerts:**

- Source commit→cache visibility lag exceeding budget.
- Spikes in `replica_rejected_revision_total`.
- `stale_served_total` exceeding permitted rate.
- Rising read-your-writes fallbacks/errors.
- Increasing DB QPS due to stale replicas and forced bypasses.

## 37. Calculating Read Scaling and Origin Fallback Budgets

A system has:

- 10 API replicas with Caffeine L1.
- 20,000 API requests/s.
- 75% of requests hit L1; 25% go to Redis L2.
- Of requests reaching L2, 80% are routed to Redis replicas; the remainder go to Redis primary.
- DB handles refills on either cache miss or revision rejection.
- During replica failure, the application plans to fall back to primary; primary only has 2,000 GET/s of spare headroom during that phase.

Normal traffic calculation:

\[
Q_{\text{L2}}=20{,}000\times0.25=5{,}000/s
\]

\[
Q_{\text{replica}}=5{,}000\times0.80=4{,}000/s
\]

\[
Q_{\text{primary normal}}=5{,}000\times0.20=1{,}000/s
\]

If replicas fail and all 4,000/s shift to primary, the primary may receive **an extra 4,000 GET/s**, double the budgeted 2,000/s headroom.

**Lesson:** reading replicas helps scale when healthy, but primary fallback needs **rate limiting/bulkheads**. If primary also fails or lacks the required revision, DB fallback needs an independent budget rather than forwarding all 4,000/s straight to the database.

## 38. Case Study: Authorization and Catalog Should Not Share a Read Policy

A system has Redis Cluster, one replica per primary, and Caffeine L1 across 12 JVMs. There are two groups:

### A. Catalog Display

- Staleness allowed up to a defined limit.
- High read QPS, infrequent updates.
- Values carry source revision/schema.
- Can consider `replica-preferred` to offload primary.
- Event invalidation and L1 TTL limit staleness, with bounded refresh.
- On replica timeout, serve valid L1 or bounded fallback.

### B. Access Control Decisions

- A revoked permission must take effect per security requirements.
- Must not authorize based on a replica cache that might not have received the revocation.
- Short TTLs or `WAIT` do not replace an authoritative decision source.
- Read paths may bypass cache or use a version/authorization service designed for the required consistency.
- When state cannot be verified, fail closed per safety contract.

**Case conclusion:** using one global Redis read preference so replicas serve **all data groups** is an anti-pattern. Policies must align with data characteristics and the consequences of staleness.

## 39. Runbook When the Application Reads Stale Data from Redis Replicas

### Step 1 — Identify "Where It Is Stale"

1. Retrieve key/cache group and current source revision using authorized access.
2. Read/observe revision at Redis primary.
3. Read/observe revision at the replica the request routed to.
4. Check Caffeine L1 on the API instance that actually handled the request.
5. Compare timelines of DB commit, Redis publish, replica apply, and L1 invalidate.

**Do not conclude "replica lag" before verifying whether Redis primary already has the new version.**

### Step 2 — Assess Replication Health

1. Inspect `INFO replication` and `ROLE` on relevant nodes.
2. Check link up/down, offset, backlog, and full/partial sync events.
3. Check primary/replica CPU, network, memory, and read workload.
4. Inspect reconnects, command timeouts, topology changes, and failovers.
5. Verify driver read preference: did requests actually go to replicas?

### Step 3 — Protect Correctness and Origin

1. For endpoints with min revision, temporarily route to primary/source within budget.
2. For sensitive data, avoid stale fallbacks that violate the contract.
3. Bound retries and requests shifted to primary/DB.
4. Do not wipe caches en masse without accounting for DB avalanches.
5. After failover, check source revisions and repair caches if writes were lost.

### Step 4 — Recovery and Post-Check

1. Wait for replicas to catch up; verify with revision probes and read path checks.
2. Keep replicas undergoing full sync or heavy lag out of sensitive read groups.
3. Measure source commit→API visibility after recovery.
4. Re-evaluate backlog/network/capacity and read preferences.
5. Add tests for lost events, full resyncs, failover, and monotonic reads.

**Do not recommend a manual "fix all replicas" command without verifying topology.** Running Redis admin commands can alter roles or drop availability; operational steps must be reviewed for the actual cluster.

## 40. Common Anti-Patterns

| Anti-Pattern | Risk | Alternative |
| --- | --- | --- |
| "Replica is latest because GET is fast" | Low latency can still be stale | Measure source revision and lag |
| "Primary ACK means replica wrote it" | Async replication | Choose an appropriate read contract |
| "WAIT 1 means all replicas are fresh" | Waits only for specific replica count/offset | Version-aware reads, route to right replica |
| "WAIT gives strong consistency with DB" | Redis and DB share no transaction | Source/version/invalidation |
| "min-replicas-to-write is per-write quorum" | Health admission is not commit ACK | Understand configuration scope |
| Using replicas for read-your-writes unguarded | Can return old revisions | Minimum revision + primary/source fallback |
| Switching replicas randomly across requests | Monotonic reads regress | Session revision watermark |
| Measuring only offset gap | Misses DB publication lag or L1 staleness | E2E freshness metrics |
| Comparing offsets from different histories | Wrong lag conclusion | Check replication ID/epoch |
| Adding replicas to increase logical storage | Dataset is duplicated, not sharded | Add primaries if capacity is needed |
| Enabling replica-read for all endpoints | Permissions/prices can be stale | Read routing by data contract |
| Routing sensitive reads during full resync | Replica lacks full state | Health gate and read fallback |
| Extending L1 TTL when fetched from old replica | Extends staleness window | Remaining deadline + source revision |
| Turning Redis timeout into 404 | Infrastructure error mistaken for absence | Separate MISS/ERROR classification |
| Bypassing full load to DB on replica failure | Cache outage takes down DB | Global load budget/bulkhead |
| Old loader puts to primary after commit | Both primary and replica go stale | Atomic revision/generation fencing |
| Trusting Redis failover to keep all ACKed writes | Unreplicated cache updates can be lost | Rebuild/repair from origin |
| Only adding more replicas when lagging | Adds replication/network/memory overhead | Analyze CPU/network/backlog and read load |

## 41. Checklist for Reading from Redis Replicas

- [ ] Identified Redis topology: standalone replication, Sentinel, or Cluster.
- [ ] Distinguished replicas from shards/primaries; know which primary each replica follows.
- [ ] Understood async replication semantics and limits of primary ACKs.
- [ ] Defined consistency/freshness contracts per cache group/endpoint.
- [ ] Do not use replicas for decisions requiring authoritative source just for latency.
- [ ] Implemented read-your-writes/minRevision and monotonic-read policies where needed.
- [ ] Caffeine L1 does not bypass source revision when requests demand fresh data.
- [ ] Redis primary and replicas carry consistent, valid schema/version keys.
- [ ] Read path distinguishes MISS, STALE, NEGATIVE_HIT, and ERROR.
- [ ] Timeout/attempt budgets and primary/source fallback operate within request deadlines.
- [ ] Bounded fallback protects primary and DB during replica outages.
- [ ] Do not confuse offset gap with seconds of source staleness.
- [ ] Replication health observed via link/offset/ACK/sync events.
- [ ] Network, memory, and CPU headroom budgeted for replicas and full resyncs.
- [ ] Backlog sized for peak write streams and expected disconnect durations.
- [ ] `WAIT` understood within client/offset scope, not treated as a DB transaction.
- [ ] `min-replicas` policy not mistaken for synchronous commit.
- [ ] TTL/invalidation/negative cache handle CREATE/DELETE and replica lag.
- [ ] Revision/generation fencing guards against late-completing cache loaders.
- [ ] Redis Cluster client handles replica read routing and topology/failover.
- [ ] Do not hardcode node addresses or bypass client slot map during resharding.
- [ ] Metrics cover source commit→Redis primary→replica→L1/read response.
- [ ] Alerts configured for stale-served, revision rejections, replica lag, failover, and DB QPS.
- [ ] Tested primary write ACK under slow replicas, full syncs, and failover.
- [ ] Tested read-your-writes, monotonic reads, negative caching, and loader races.
- [ ] Runbooks exist to throttle replica reads/fallbacks when health degrades.

## 42. Synthesis Exercise: Choosing Read Locations and Calculating Lag

Consider a system:

- PostgreSQL is the authoritative source.
- Redis Cluster has 3 primaries, each with 2 replicas.
- 10 JVMs run Caffeine L1.
- 15,000 API GET/s; 80% stop at L1, 20% reach Redis L2.
- 70% of Redis reads are routed to replicas for the catalog group.
- A key is updated steadily every 30 seconds; replicas apply updates ~2 seconds late in an idealized model.
- Primary generates a 5 MiB/s replication stream per replica; replicas may disconnect for 90 seconds.
- An endpoint after PUT must see at least sourceRevision 120.
- DB only has 500 additional reads/s of budget for cache fallbacks.

### Questions

1. How many GET/s reach Redis L2? How many of those go to replicas per config?
2. If all replicas fail and the app shifts all replica traffic to DB, does extra load exceed 500/s?
3. With a 5 MiB/s replication stream, what is the base backlog for a 90-second disconnect, before headroom?
4. A key updates every 30 seconds with a constant 2-second lag and uniform requests: roughly what fraction of reads fall into the idealized stale window?
5. If a replica GET takes 0.7 ms but returns revision 119, does it satisfy a request requiring minRevision 120?
6. If Redis primary already has rev120 while Caffeine L1 still holds rev119, should you fix Redis routing or the L1 read path?
7. If SET rev120 receives an ACK on the primary, can you assert all replicas have rev120?
8. What does `WAIT 1 200` help with? Does it guarantee a GET from an arbitrary replica sees rev120?
9. Why is offset gap = 0 insufficient to prove the cache reflects the DB commit?
10. Which metrics and fault tests must pass before enabling replica reads in production?

### Suggested Answers

**1. L2 and replica QPS:**

\[
Q_{\text{L2}}=15{,}000\times(1-0.80)=3{,}000/s
\]

\[
Q_{\text{replica}}=3{,}000\times0.70=2{,}100/s
\]

**2. Fallback:** 2,100 reads/s exceeds the 500/s budget by over 4x; primary/DB bulkheads, circuit breakers, load shedding, or bounded valid fallbacks are needed.

**3. Base backlog:**

\[
5\text{ MiB/s}\times90s=450\text{ MiB}
\]

Headroom for bursts and adequate resources are required; do not use 450 MiB as the final configured value.

**4. Idealized stale fraction:** `2/30 ≈ 6.67%` under the stated assumptions; production must measure actual distributions.

**5. Revision:** no; returning rev119 violates minRevision120 despite low latency. Try primary/source or fail cleanly.

**6. L1:** Redis replication may already be healthy; invalidation/version validation on the L1 read path is needed, not just changing replica routing.

**7. Primary ACK:** no; replication is async.

**8. WAIT:** waits for a number of replicas to confirm replication offset per semantics and timeout, returning the actual count. It does not guarantee all replicas, does not guarantee routing to the ACKed replica, and does not create an atomic DB transaction.

**9. Offset gap:** Redis primary might still be at rev119 because outbox/consumer hasn't published rev120 yet; replicas catching up to rev119 does not mean freshness relative to DB.

**10. Tests/metrics:** read-after-write min revision, monotonic read, replica slowdown/disconnect, full resync, failover, Caffeine stale, loader old-version race; measure read-path revisions, replication link/offset, source commit→primary→replica→API lag, Redis errors, DB QPS, and API p95/p99.

## Conclusion

**Redis replication improves fault tolerance and scales part of the read workload, but replicas are not instantaneously consistent with the primary by default, and even less so with the database.** A Redis GET from a replica can return very quickly yet still serve a stale revision; after failover, some ACKed cache writes may be absent from the new primary.

A solid DATA_CACHING design must **define read contracts per business requirement, measure publication lag and replication lag separately, route to replicas intentionally, enforce source revisions/minimum revisions when needed, protect Caffeine L1 from staleness, throttle primary/DB fallbacks, and test failover/full resyncs via fault injection**. Only then do Redis replicas help the system absorb higher load while keeping correctness, freshness, latency, and operational costs under control.
