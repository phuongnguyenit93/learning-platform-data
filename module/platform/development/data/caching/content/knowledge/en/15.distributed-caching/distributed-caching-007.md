# Replication, Failover, and Potential Cache Data Loss

## 1. The problem: adding replicas does not mean cache data cannot be lost

In the **Distributed Caching** chapter of the **DATA_CACHING** module, Redis often serves as a shared cache for multiple Java/Spring Boot instances. As scale increases, teams deploy replicas, automatic node failover (*failover*), and sometimes sharding with Redis Cluster. These features improve service continuity, yet raise an important question:

> When a Redis primary dies, what will the cache lose, can it return stale data, and how much load will the system take when reloading from the origin?

Suppose an application has 8 Spring Boot pods, each using Caffeine L1 and connecting to Redis L2. The Redis primary receives a `SET` command storing a product price snapshot at revision 21 and returns `OK`. The primary fails **before the replica receives the command**. The lagging replica is promoted to the new primary, still holding revision 20 or lacking the key. From the application's perspective, a write succeeded, yet that copy **is no longer in Redis after failover**.

Key distinctions:

- **Cache data** can be lost and typically needs to be rebuilt from the database or another source of truth.
- **Origin data** must never be lost just because the cache loses keys. If Redis holds unique data stored nowhere else, the system is no longer "just a cache" and has taken on durable storage responsibility.
- **Replicas** help restore serving capacity, but standard Redis replication is **asynchronous**, so it does not guarantee every ACKed write survives a failover.
- **Failover** replaces an unresponsive primary, yet involves failure detection time, election/role switching, topology updates, and client reconnects.
- **Having a key** does not guarantee **the right version**, whereas **losing a key** is not necessarily a correctness bug: a cache miss can recover from the origin if the loading path is protected.

In DATA_CACHING, the goal is to reduce latency and origin load **while still controlling correctness, freshness, and capacity**. Therefore, you must understand which data is **safe to lose**, recovery behavior during incidents, and the real limits of each Redis, Caffeine, and Spring Cache configuration.

### Learning objectives

After this lesson, you will be able to:

1. Explain the **primary–replica** mechanism, replication lag, promotion, and failover.
2. Distinguish **Redis Sentinel**, **Redis Cluster**, replication, and RDB/AOF persistence.
3. Describe scenarios of **losing ACKed writes, stale replica reads, short-lived split-brain, and lost invalidations**.
4. Design cache-aside to safely reload from the source of truth without triggering a post-failover cache stampede.
5. Control **versions, TTL, invalidation, and Caffeine L1** when L2 changes topology or loses data.
6. Understand the limits of `WAIT`, Redis leases/locks, consistency assumptions, and operational metrics.
7. Build fault-injection scenarios and runbooks for operating distributed caches.

## 2. Architectural picture: the source of truth sits outside the cache

A common setup:

~~~mermaid
flowchart TD
    U["Client / Load balancer"] --> A["Spring Boot pod A + Caffeine L1"]
    U --> B["Spring Boot pod B + Caffeine L1"]
    U --> C["Spring Boot pod C + Caffeine L1"]
    A --> P["Redis primary (L2 write)"]
    B --> P
    C --> P
    P -.->|asynchronous replication| R1["Redis replica 1"]
    P -.->|asynchronous replication| R2["Redis replica 2"]
    A --> D["Database: source of truth"]
    B --> D
    C --> D
~~~

With cache-aside design:

~~~text
read(K):
    if L1 has valid snapshot: return L1
    if L2 has valid snapshot: populate L1; return
    snapshot = load from source of truth
    publish to L2 and L1 if revision/freshness rules permit
    return snapshot

write(K):
    commit business change in source of truth
    invalidate or update affected cache entries with proper ordering
~~~

**The database remains the authority on business data.** Redis holds a rebuildable copy. Caffeine holds a copy closer to requests. If Redis loses all its contents, the system may slow down and consume origin resources during warm-up, yet must never automatically return wrong results or lose underlying transactions.

### 2.1. When is Redis more than just a cache?

Some data requires caution if placed in Redis:

| Data type | Can it be treated as loss-tolerant cache? | Consequences if lost |
| --- | --- | --- |
| Catalog snapshot rebuildable from DB | Usually yes, if source and loader are ready | Cold misses, higher DB QPS, higher p99 |
| Temporary search results | Usually yes | Re-query or recompute |
| Versioned config cache from durable source | Conditionally | Must verify revision/freshness before use |
| Sessions, refresh tokens, revocation state | **Cannot assume by default** | May cause logouts, lost state, or security risks depending on design |
| Rate-limit counters | **Cannot assume by default** | Lost counters can bypass quotas or mis-handle limits |
| Locks/leases, job ownership | **Cannot assume by default** | Two workers can both think they hold ownership |
| Balances, orders, financial records | Should not rely on Redis cache as sole copy | Business data loss, invariant violations |

If Redis holds non-rebuildable data, persistence, consistency, recovery, and auditing requirements **must be engineered as for a datastore**, not by copying cache settings.

## 3. What do primaries and replicas actually do?

In a standard Redis primary–replica deployment:

1. Clients write to the **primary**.
2. The primary processes commands and replies per protocol.
3. Changes stream to **replicas** via the replication stream.
4. Replicas apply changes at their actual receive and processing speeds.
5. When the primary becomes unavailable, management mechanisms can pick an eligible replica to **promote** to primary.

Redis replication is primarily **asynchronous**: the primary does not wait for all replicas to acknowledge a command before returning `OK` to the application by default.

### 3.1. Timeline of losing an acknowledged write

~~~mermaid
sequenceDiagram
    participant A as Spring Boot API
    participant P as Old Redis primary
    participant R as Redis replica
    participant M as Sentinel/Cluster manager
    A->>P: SET product:P123 = revision 21
    P-->>A: OK
    Note over P: Write v21 not yet replicated
    P--xP: Crash
    M->>R: Promote to new primary
    A->>R: GET product:P123
    R-->>A: revision 20 or nil
    Note over A: SET succeeded, yet L2 no longer has v21
~~~

That does not mean the database lost revision 21. If the DB already committed revision 21, the system must **prevent v20 from becoming the new valid copy** merely because Redis failed over.

### 3.2. Replication lag and version gap

**Replication lag** is the delta between primary and replica state during synchronization. You can inspect replication offsets/metrics and link health; however:

- An offset difference reflects stream progress, **not directly how many milliseconds stale an entity is**.
- A replica can lag due to network, CPU, disk/persistence, overload, or reconnects/full resyncs.
- Even when lag is normally low, **a badly timed failure** can still lose the latest write.
- A replica being eligible for promotion does not mean it received every ACK issued by the old primary.

Measure both replication health and **revision mismatches observed by the application**, not a single lag metric alone.

### 3.3. Replicas serving reads and stale reads

Some client configs or architectures send **reads** to replicas to offload the primary. This is a trade-off:

~~~text
DB/source revision: 21
Redis primary:      21
Redis replica:      20 (lagging)
Pod A's L1:         20 (populated from replica)
~~~

Reading from a replica can return an older version even after the primary has the new one. If Pod A loads v20 into Caffeine with a fresh TTL, staleness can even outlast the replica catching up. For caches allowing brief staleness, this may fit within budget; for data requiring the latest revision, read from a verified source/primary or enforce version checks.

**Reading the primary does not automatically mean strong source consistency either**, because the Redis primary is still a cache copy and may not yet have received invalidations from business transactions.

## 4. Redis Sentinel and Redis Cluster: different goals and scopes

**Sentinel** and **Redis Cluster** can both participate in failover, yet should not be used as interchangeable names.

| Capability | Redis Sentinel with primary–replica | Redis Cluster |
| --- | --- | --- |
| Primary purpose | Failure detection, monitoring, and failover for a primary–replica group | Partitioning keys by hash slot, routing requests, and per-slot primary failover |
| Key sharding | Does not automatically split keys into shards | Yes: hash slots are distributed across multiple primaries |
| Replication | Replicas follow one primary | Each primary can have its own replicas |
| When a primary fails | Sentinel quorum/election conditions orchestrate failover | Cluster elects/promotes a replica for the affected slot group |
| What clients need to know | Sentinel addresses/master name or discovery mechanism | Topology, hash slots, and redirect/refresh metadata |
| Effect on unreplicated writes | Can be lost after promotion | Can be lost after shard promotion |
| Data across multiple primaries | Not automatically split by Sentinel | Can scale throughput/capacity, but adds multi-shard complexity |

### 4.1. Redis Sentinel

A Sentinel group monitors primary/replica state and coordinates failover when quorum and election rules are met. **The quorum for failure detection is not the number of replica ACKs required per write.** Those are two separate mechanisms.

Clients must use Sentinel-aware discovery and reconnect to the new primary. Hardcoding the old primary's address leaves clients failing after the cluster switches roles. Test role transitions and connection errors in the application rather than assuming "zero-downtime" failover.

### 4.2. Redis Cluster

Redis Cluster divides the keyspace into **16,384 hash slots**; supported clients route commands to the right primary and refresh topology upon redirects.

~~~text
key A --slot 1240--> primary shard 1 (+ replica)
key B --slot 9321--> primary shard 2 (+ replica)
key C --slot 15820-> primary shard 3 (+ replica)
~~~

When a shard primary is lost, the cluster can promote a replica and redirect clients. However:

- Failover has a window of disruption/routing updates.
- One shard may have a more lagging replica than another shard.
- Multi-key commands, Lua scripts, transactions, and locks must obey **hash-slot scope**.
- During resharding, clients must handle redirects/topology changes per contract.
- Cluster does not turn multi-shard operations into a cluster-wide atomic transaction.

### 4.3. When to choose which model?

- Sentinel fits when high availability is needed for **a dataset not sharded at the Redis tier**, where one primary's capacity and throughput suffice.
- Cluster fits when you need to **scale data and throughput across multiple primaries**, accepting routing, sharding, and higher operational complexity.
- If the cache is small, brief downtime is acceptable, and the origin is strong, a simpler setup with a clear recovery plan sometimes has a **lower total operational cost** than a complex topology.

Do not infer node counts or standard SLAs from a model's name. Base the design on memory footprint, throughput, replication lag, recovery objectives, and client capabilities.

## 5. Failover is not an instantaneous event

A failover typically involves phases:

~~~text
T0  Primary stops serving / becomes unreachable.
T1  Monitoring nodes detect the anomaly.
T2  Failover conditions are met and a replica is selected.
T3  Replica transitions into the new primary.
T4  Routing/topology is published.
T5  Clients reconnect, refresh topology, and send commands to the new primary.
T6  Cache misses/refreshes/invalidations continue in the new state.
~~~

During T0–T5, applications may encounter connection resets, timeouts, read-only errors when writing to a replica, `MOVED`/`ASK` (Cluster), or conditional retries. **Client retries must not hide real operational errors** or generate load exceeding budgets.

### 5.1. State table from the application's perspective

| Phase | Cache GET | Cache SET/DEL | Consequence |
| --- | --- | --- | --- |
| Healthy primary | Normally succeeds per topology | Normally succeeds | Normal path |
| Primary down, not yet promoted | Timeouts/errors/unroutable | Timeouts/errors | Must have fallbacks and concurrency limits |
| Role transition underway | May read stale replica depending on config | Writes may fail or need reconnect | Do not assume prior request was or wasn't applied |
| New primary serving | Keys may be missing or stale | New writes proceed | Cache refill/revalidation |
| Old node returns | Must rejoin in proper role | Prevent out-of-protocol dual-primary | Watch for split-brain/failover recovery |

### 5.2. Client timeouts: write outcome can be unknown

The application sends `SET K v21`, and the socket times out before a response arrives. The command might have:

1. Never reached the server.
2. Been processed, while the ACK was lost in transit.
3. Been processed, then lost during primary switchover.

**Outcomes cannot be distinguished from a timeout alone.** For cache snapshots, retrying a write with the same revision can be made idempotent, yet must still block stale writers if a newer revision has appeared. For business transactions, rely on origin idempotency and dedicated protocols; cache retries do not prove whether a DB write committed.

### 5.3. Split-brain and isolated network segments

In some network failures, a client may still see the old primary responding while another part of the cluster elected a new primary. Quorum mechanisms, role transitions, and replication configs influence the window and write acceptance, yet one must never promise "two sides can never process writes" under all conditions simply because Sentinel/Cluster is enabled.

If the cache holds **locks/leases or owner state**, the risk is greater: two workers might both believe they hold the lock across topology states. A Redis lock is a load-optimization tool within understood guarantees; never rely on it as the sole guard for financial transactions or inventory invariants.

## 6. Replication differs from persistence: two dimensions of recovery

**Replication** creates copies on other nodes to support availability. **Persistence** writes state to storage to support recovery after restarts/crashes. They address different failures and do not replace each other.

| Mechanism | Goal | Trade-offs and limits |
| --- | --- | --- |
| **Replica** | Another node can serve/promote | Lag, loss of unreplicated writes, extra memory and network |
| **RDB snapshot** | Point-in-time state snapshot | Can lose changes made after the last snapshot |
| **AOF** | Operation log to reconstruct state | Durability depends on fsync policy, storage, and recovery; I/O cost |
| **AOF + RDB** | Combines recovery benefits in supported modes | Still requires I/O management, tuning, and restore testing |
| **Independent backup** | Recovery data outside the live cluster | Restore time/retention; does not mean data is always latest |

### 6.1. RDB and data loss after a checkpoint

If the last snapshot ran at 10:00, Redis receives new keys for 5 minutes, and then loses all memory before the next snapshot, restoring from RDB only recovers state as of the recorded snapshot. For a **rebuildable cache**, this may be acceptable; know the warm-up cost and origin load.

### 6.2. AOF and fsync configuration

AOF logs operations so the dataset can be reconstructed. Fsync policies trade latency/throughput against data-loss windows. For instance, `appendfsync everysec` aims to balance performance and durability, yet **does not** guarantee every newly ACKed write is durably persisted in every crash scenario.

Even when a node uses aggressive persistence, promoting a replica that **never received a write** still produces a new Redis state missing that write. **Local disk durability ≠ replicated commit durability.**

### 6.3. Should caches enable persistence?

If every entry is rebuildable from the database and cold starts fit within budget, you can treat Redis mainly as an ephemeral cache. Dropping persistence means failovers/restarts may require reloading many keys; test whether the origin survives that load.

If warm-up takes too long or the DB cannot rebuild the hot set under load, persistence/backups/prewarming can improve availability. Decisions must factor in **RTO, capacity, I/O, operational cost, and stale-data risk on restore**; do not enable persistence simply because "more copies are better."

## 7. Does `WAIT` prevent write loss on failover?

Redis provides the `WAIT` command so a client can wait for a number of replicas to acknowledge previous writes within that Redis connection/replication scope. Illustrative commands:

~~~redis
SET product:tenant:42:P123 "...revision21..." EX 120
WAIT 1 1000
~~~

The second command waits for **at least one replica** to acknowledge the replication stream up to a point, with a 1,000 ms timeout per Redis semantics. The return value is **the count of acknowledging replicas**, which may be lower than requested on timeout.

### 7.1. What `WAIT` can improve

- Gives the application a signal of how many replicas received the stream up to that point.
- Can shrink the window where a command has not yet reached any replica in suitable setups.
- Can be useful on select write paths aiming to boost copy survival probability while understanding its limits.

### 7.2. What `WAIT` does NOT guarantee

- Does not turn default Redis replication into a **consensus-based linearizable datastore**.
- Does not by default wait for data to be durably fsynced on replicas; replication ACK and durable persistence are separate things.
- Does not guarantee the replica **chosen for promotion** is the one that ACKed the write in all scenarios.
- Does not eliminate data loss during cluster-wide failures or complex failovers.
- Does not replace DB transactions, outboxes, or application-level revision checks.
- Do not assume two commands over **two different connections** share the same tracking semantics for prior writes.

If using `WAIT` in code, inspect the **actual count of acknowledging replicas** and how the client manages connections; an under-acknowledged call should not automatically be interpreted as "cache write failed completely," since the primary may have applied it.

For rebuildable caches, weigh **the extra round-trip and per-write latency** against real benefits; do not blindly apply `WAIT` to every hot-key fill.

## 8. Freshness and version regression after failover

A more dangerous failure than a cache miss is **the cache returning an old revision as if it were fresh**.

~~~text
10:00:00  Database commits P123 revision 21.
10:00:01  Redis primary SETs v21, returns OK.
10:00:02  Primary dies; new replica only has v20.
10:00:03  API GETs new Redis -> v20.
10:00:03  API puts v20 into Caffeine L1 with a fresh 30s TTL.
10:00:33  L1 finally expires; users saw v20 for an entire window.
~~~

If the business contract permits at most 5 seconds of staleness from commit, the system violated it. **A TTL measured from when v20 entered L1 does not make v20 fresh data.**

### 8.1. Revisions and absolute freshness deadlines

A cached snapshot should consider carrying:

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000
  }
}
~~~

When copying from Redis to Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0:
    treat as stale; revalidate or fail per policy
~~~

`sourceReadAt` and `freshUntil` must be computed from a trusted baseline, **never reset when crossing cache tiers or after failover**. Even if snapshot v20 has not hit its hard deadline yet while the business committed v21, v20 can still be **version-stale**; deadlines only bound age and do not replace event invalidation.

### 8.2. Minimum revisions and actions on stale copies

If a writer/consumer already knows `minimumRevision[P123]=21` from a trusted source, a reader seeing v20 should:

1. Reject v20 if the contract requires at least revision 21.
2. Read the origin or more accurate metadata to load v21.
3. Use conditional publishing so v20 never overwrites v21.
4. Record metric `cache_revision_behind_total` and trace replication/failover.

**Do not store the sole watermark in the same Redis at risk of rollback** if you rely on it to guard versions across failovers: both the value and the watermark can roll back together. When stronger guarantees are required, retrieve revisions from the source of truth or a metadata store with an appropriate consistency model.

### 8.3. "Data exists" does not mean "safe to serve"

Redis returning `GET` successfully is not enough. The application must also check:

- Cache key includes tenant, locale, currency, permission scope, and schema version.
- Snapshot is not past `freshUntil`.
- Revision is not lower than known/required revisions.
- If content governs permissions or checkout prices, the decision point still verifies against an authoritative source per business rules.

In a multi-tier system, correctness is an **end-to-end invariant**, not the outcome of a single `GET`.

## 9. Caffeine L1 and lost invalidation signals during failover

In a Java cluster, each pod's Caffeine keeps holding snapshots when Redis errors or switches primaries. That is both an opportunity to keep latency low and a staleness risk:

| State | Benefit | Risk |
| --- | --- | --- |
| Redis temporarily unavailable, L1 holds valid copy | Requests can keep hitting locally | Unaware of recent DB updates if events haven't arrived |
| Redis lost some keys, L1 keeps hot set | Curbs DB spikes after promotion | Snapshots fall out of sync on revision if L1 misses invalidations |
| Pub/Sub invalidation drops during Redis failover | L1 hits avoid Redis round trips | Offline/reconnecting pods miss non-replayed events |
| New pod boots with cold L1 | No stale copies in heap | Many pods may miss L2/DB together |

### 9.1. Redis Pub/Sub is not a durable event log

A `PUBLISH` to Redis Pub/Sub delivers to currently connected subscribers; a pod disconnected while the primary changes can miss messages. After reconnecting, Pub/Sub **does not replay** missed events.

Therefore, for L1 invalidation streams:

- Measure reconnect/subscription health.
- Enforce **bounded L1 TTLs** or shared revision checks/reconciliation upon reconnect.
- Consider clearing L1 after prolonged signal loss, while avoiding making all pods cold-miss at once.
- For stronger requirements, use durable domain events/outbox with a properly designed fan-out/replay mechanism.

### 9.2. Redis Streams and consumer groups

Redis Streams support logs/acks/replay within retention, yet a **work-sharing consumer group** delivers each entry to only one member—it **does not broadcast every message to every Caffeine pod**.

For every L1 to apply invalidations, you need proper broadcast topology (such as independent per-node subscriptions/cursors) or **revision validation** on read. Simply adopting Streams, Kafka, or a durable broker does not automatically solve "every JVM has dropped the old copy."

### 9.3. Do not mistake L2 eviction for business invalidation

Redis evicting a key due to `maxmemory` or TTL expiry does not mean the database just changed. If L1 holds a snapshot still valid under freshness policies, it can keep serving it. Conversely, a post-commit `ProductPriceChanged` event must trigger invalidation/version bumps across relevant tiers **even if Redis L2 is currently empty**.

Confusing capacity eviction with business mutations both creates unnecessary misses and masks synchronization bugs.

## 10. Consistency of writes, deletes, and refreshes

### 10.1. Cache-aside after DB commit

A cache-aside write path when durable event emission is required:

~~~text
DB transaction:
    1. UPDATE product, revision = 21
    2. INSERT outbox ProductChanged(revision=21)
    3. COMMIT both or ROLLBACK both

After COMMIT:
    4. Relay/CDC publishes committed event
    5. Consumer evicts or updates Redis L2
    6. Fan-out invalidation/revision to Caffeine L1
~~~

**Mandatory ordering:** the outbox record is written **before commit and inside the same transaction** as the origin update, never inserted in a separate post-commit transaction. A plain `AFTER_COMMIT` callback does not guarantee publishing if the process crashes right after the DB commits. Outbox/CDC preserves **publishing intent**, yet events can still arrive late or duplicated; the system needs idempotency and race handling.

### 10.2. Invalidation succeeds, yet a loader puts the old copy back

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache Redis/Caffeine
    participant D as Database
    participant W as Writer
    R->>C: GET K -> miss
    R->>D: Load K
    D-->>R: Snapshot revision 20
    W->>D: COMMIT revision 21
    W->>C: Invalidate K
    R->>C: PUT revision 20 (arrives late)
    Note over C: Cache may hold stale copy again
~~~

This is the **read–invalidate–put race**, which can happen even **without failover**. If a primary switches mid-flight, tracing it is even harder. You need revisions/epochs/watermarks at the write target with proper atomicity, or versioned keys keyed off a trusted current revision.

**Comparing revisions only against an existing cache entry is insufficient:** after `DEL`, expiration, or failover key loss, no old version remains to compare against; a loader carrying revision 20 would be accepted as the first value. If the contract forbids rollbacks, you need a minimum-revision source **that does not vanish with the entry** and atomic checks on publish, or origin verification at decision points.

### 10.3. Two writers on the same key after failover

Writer A holds snapshot v20 and pauses; Writer B publishes v21 to the new primary. When A resumes and issues an unconditional `SET v20`, the cache can revert to v20. **Network write completion order is not DB commit order.** Use conditional publishing keyed by source-of-truth revision, or cache-aside eviction + stale-fill protection protocols.

Never use `SET` ACKs or Redis replica offsets as substitutes for **business entity revisions**.

## 11. Redis locks and fencing: failover can break "only one owner"

Redis `SET ... NX PX` can create a per-key lease on the current primary:

~~~redis
SET lock:load:v1:tenant:42:product:P123 "random-owner-token" NX PX 3000
~~~

When the primary accepts the command and returns `OK`, Client A believes it holds permission under the lock protocol. But if the lock has not replicated before the primary dies:

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant P as Old primary
    participant R as Replica promoted to primary
    participant B as Loader B
    participant D as Source / Cache
    A->>P: SET lock tokenA NX PX 3000
    P-->>A: OK
    Note over P,R: tokenA not yet replicated
    P--xP: Crash
    B->>R: SET lock tokenB NX PX 3000
    R-->>B: OK
    A->>D: Proceeds to load and publish
    B->>D: Also loads and publishes
~~~

Now **two loaders** both believe they hold ownership because Redis state was lost in the role switch. For cache-stampede suppression merely reducing duplicate DB calls, this may be conditionally tolerable. For controlling hardware, money, or inventory, it fails strong mutual exclusion.

### 11.1. What bug does an owner token solve?

A unique owner token **per acquisition** allows safe release:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

The script prevents a former owner from deleting the new owner's lock after a lease expired and was re-acquired. However, it **does not stop the old owner from writing data after losing the lock**, nor does it fix replication lag or failover.

### 11.2. Fencing tokens and origin revisions

A **fencing token** is a monotonically increasing number/epoch issued per grant and checked by the **target resource** to reject stale-owner tasks. A random owner token has no such ordering relationship.

~~~text
Coordinator grants A fence=41; A pauses.
After A's lease expires, coordinator grants B fence=42.
B writes to target with fence=42 -> accepted.
A resumes with fence=41 -> rejected at protected resource.
~~~

Preconditions: the coordinator issues reliably ordered tokens, and checking + updating `lastFence` at the write target is **atomic**. Redis `INCR` on a primary with asynchronous replication does not automatically produce a failover-safe fencing token if the latest counter value can be lost.

If the protected resource is a database, prefer **DB transactions, optimistic versioning, atomic conditional updates, and idempotency** for business invariants. A Redis lease then acts as an optional load optimization, not the source of truth on who may commit.

## 12. Cache loss incidents: how to reload without creating a stampede?

A newly promoted Redis may miss many keys. When all pods hit it simultaneously:

~~~text
8 API pods × 500 hot keys
Redis L2 after failover misses 60% of hot set
→ thousands of L1 misses / Redis misses
→ if every request directly loads DB: DB QPS spikes suddenly
→ DB slows down, timeouts, retries pile up
~~~

It does not take many keys to cause trouble: losing **a single ultra-hot key** can trigger thousands of concurrent reloads.

### 12.1. Controlled recovery path

~~~mermaid
flowchart TD
    R["Request GET K"] --> L{"Caffeine L1 valid?"}
    L -->|Yes| H["Return local hit"]
    L -->|No| C{"Redis L2 has valid snapshot?"}
    C -->|Yes| P["Fill L1 with remaining TTL"]
    P --> H
    C -->|No| S{"Allowed to become loader?"}
    S -->|Yes| D["Double-check L2"]
    D --> W{"L2 populated?"}
    W -->|Yes| P
    W -->|Not yet| B["Call source with timeout + bulkhead"]
    B --> V["Check revision/freshness"]
    V --> Q["Conditional put L2/L1"]
    Q --> H
    S -->|No| J["Bounded wait + jitter, recheck L2"]
    J --> N{"Valid snapshot available?"}
    N -->|Yes| P
    N -->|Deadline reached| F["Fallback or error per contract"]
    N -->|No, budget left| J
~~~

This is a conceptual flow. Any key whose load fails needs a recovery path if the loader crashes or its lease expires. Do not let losers poll Redis forever, and do not let all losers bypass the lock and flood the DB.

### 12.2. Four lines of defense

1. **Caffeine local single-flight:** coalesces concurrent threads for the same key within one JVM.
2. **Shared Redis L2:** once present, all JVMs reuse the same snapshot.
3. **Coordination on L2 miss:** per-key leases can cut duplicate cross-JVM loads; understand leases are a performance optimization with failover caveats.
4. **Load and retry limits:** bulkheads, max concurrent loaders, deadlines, exponential backoff + jitter, and retry budgets to protect the database.

Never use **a single global distributed lock** for the entire catalog, as it causes head-of-line blocking. Scope locks to the exact unit of contention, including tenant/variants if data differs.

### 12.3. Post-failover retry storms

Suppose 500 requests miss the origin and each retries three more times:

\[
500 \times (1+3)=2{,}000\ \text{maximum source attempts}
\]

If the gateway, service, and DB client all retry, total load can **multiply across layers**. Retries do not create capacity. Designate a single retry-policy owner, dependency-level retry budgets, and concurrency caps.

**Jitter only spreads retry timestamps**; it does not cut maximum total attempts. Single-flight and budgets actually stop amplification.

## 13. Post-failover warm-up: load the right keys at the right pace

Reloading the entire cache right after failover can backfire. The system does not know which keys are still active; jobs preloading millions of keys can evict the real hot set due to memory exhaustion, saturate Redis bandwidth, and overload the DB.

### 13.1. Three strategies

| Strategy | Advantage | Risk |
| --- | --- | --- |
| **Lazy warm-up** on incoming requests | Loads only keys actually requested | Cold misses raise p99; hot keys may stampede |
| **Controlled hot-set prewarming** | Reduces misses for predictably high-traffic keys | Wrong predictions waste work; easy to spike origin |
| **Recovery from persistence** | Cuts how much data must be reloaded | Restored data may be stale vs. DB; still must validate TTL/revision |

A hybrid strategy: restore persisted state where valid, lazy-load long-tail keys, and prewarm a subset of hot keys with a **small concurrency budget** staggered across shards.

### 13.2. Estimating warm-up load

Suppose 30,000 hot entries are missing after failover, and each DB load averages 20 ms of origin CPU/IO. If a job reloads 30,000 keys in 30 seconds, that is **1,000 loads/second** on top of live user traffic. That can exceed origin capacity even if the DB looks healthy during normal operation.

Calculate:

~~~text
warmup_qps_budget =
  min(global_source_capacity - reserved_user_traffic,
      bulkhead_capacity / observed_load_latency)

warmup_duration ≈ missing_hot_keys / sustained_warmup_qps
~~~

These are planning approximations; variance comes from reuse, uneven throughput, CPU, connection pools, query hotspots, and retries. Never speed up warm-up by ignoring live traffic.

### 13.3. Never auto-extend the age of restored data

If Redis restores from an older snapshot, an entry might hold revision 20 while the DB is at 21. When prewarming or promoting to Caffeine, **assign a new TTL only after verifying the snapshot meets freshness**; never use Redis startup time to treat an old value as newly valid.

## 14. Spring Boot: connecting to failover-capable Redis

In Java systems, **Spring Data Redis** typically uses Lettuce or a compatible client. The client must understand topology; configs for a hardcoded standalone Redis differ from Sentinel or Cluster.

### 14.1. Sentinel configuration example in Spring Boot

~~~yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - redis-sentinel-1:26379
          - redis-sentinel-2:26379
          - redis-sentinel-3:26379
      connect-timeout: 2s
      timeout: 2s
~~~

This is an **illustrative example for Spring Boot versions using the `spring.data.redis` namespace and supporting those properties**. Verify your exact Spring Boot/Spring Data Redis release, TLS, authentication, topology, and secret management in your environment. Never embed passwords in documentation or source control.

With Sentinel, clients need the **master name** and Sentinel nodes to discover the new primary. A DNS service pointing only to the old primary without role updates does not handle failover.

### 14.2. Redis Cluster configuration example

~~~yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-shard-1:6379
          - redis-shard-2:6379
          - redis-shard-3:6379
        max-redirects: 5
      connect-timeout: 2s
      timeout: 2s
~~~

This is also a learning example. Applications need a topology-aware driver handling `MOVED`/`ASK` and proper topology refreshes. In Redis Cluster, multi-key commands/scripts can be restricted by hash slots; never assume `@CacheEvict(allEntries=true)` or bulk deletes run as a cluster-wide atomic transaction.

### 14.3. Do not equate timeouts with cache misses

~~~java
enum CacheLookupStatus {
    HIT, MISS, UNAVAILABLE
}

record CacheLookup<T>(
    CacheLookupStatus status,
    T value
) {}

// Service-layer concept, not a built-in Spring API:
CacheLookup<ProductSnapshot> lookupProduct(String key) {
    try {
        ProductSnapshot value = redisRead(key);
        return value == null
            ? new CacheLookup<>(CacheLookupStatus.MISS, null)
            : new CacheLookup<>(CacheLookupStatus.HIT, value);
    } catch (RedisConnectionFailureException ex) {
        return new CacheLookup<>(CacheLookupStatus.UNAVAILABLE, null);
    }
}
~~~

`ProductSnapshot`, `redisRead`, and imports like `RedisConnectionFailureException` must be declared by the application. This snippet only illustrates **result classification**, not full handling for timeouts/serialization/server errors, circuit breakers, or logging.

At the service layer:

- `HIT`: verify revision and TTL/freshness before returning.
- `MISS`: proceed through normal loader coordination.
- `UNAVAILABLE`: **do not** let all requests flood the DB unrestricted; apply bounded fallbacks, bulkheads, request deadlines, or errors per contract.

If Redis is unreachable during failover, watch how many retries the client library already performs internally so you do not stack uncontrolled retry layers.

### 14.4. Caffeine L1 supports availability, not correctness

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, VersionedSnapshot> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
~~~

`ProductKey` and `VersionedSnapshot` are application domain types. An L1 hit avoids a Redis round trip during primary transitions, yet the snapshot may be stale if an invalidation event was missed. Values need revision/absolute-deadline metadata when freshness policies require it, paired with fan-out, local watermarks, or origin checks proportional to risk.

`@Cacheable(sync=true)` can help coordinate same-key loaders **where supported and within provider scope**, yet does not provide distributed locks/fencing or handle Redis failover for the app. Two CacheManagers (Caffeine and Redis) also do not build a complete L1→L2 flow by themselves; design and test that flow explicitly.

## 15. Observing Redis replication, failover, and cache quality

Read-only diagnostic commands useful for observing Redis:

~~~redis
ROLE
INFO replication
INFO stats
INFO memory
INFO persistence
INFO clients
~~~

In Sentinel/Cluster setups, add topology-specific commands/APIs, for example:

~~~redis
SENTINEL masters
SENTINEL replicas mymaster
CLUSTER INFO
CLUSTER NODES
~~~

**Not every command works on the same node**: `SENTINEL` commands run against Sentinel endpoints, `CLUSTER` applies to Redis Cluster, while `ROLE`/`INFO` run on Redis data nodes. Managed deployments may restrict admin commands. These are observation commands requiring no configuration changes.

### 15.1. Metrics to include

| Group | Metric/signal | Operational question |
| --- | --- | --- |
| Availability | Primary role, connected replicas, failover count, reconnect duration | Is Redis flapping roles repeatedly? |
| Replication | Replication offsets/lag, link status, full vs. partial sync | Which replica lags, and how costly are resyncs? |
| Persistence | AOF/RDB health, last successful snapshot, fsync latency | On restart, what state can be recovered? |
| Memory | `used_memory`, `maxmemory`, fragmentation, eviction count | Is cache losing keys to capacity rather than failover? |
| Cache | Redis GET hits/misses, key count, p95/p99, timeout/error rate | How do hit ratio and latency shift post-promotion? |
| Java/L1 | Caffeine hits/misses, estimated size, heap/GC | Is L1 absorbing DB load during failover? |
| Origin | DB QPS, CPU, active connections, queuing, timeouts | Are refills causing a stampede beyond DB capacity? |
| Correctness | Revision mismatches, stale served age, rejected stale publishes | Are we serving cache older than the origin? |
| Invalidation | Outbox lag, event loss/replay, L1 subscriber reconnects | Did any pods miss events during topology switches? |
| Retries/load | Source attempts vs. original ops, retry budget, bulkhead rejects | Are client retries amplifying the incident? |

Never turn `productId`, tokens, user IDs, or raw cache keys into unbounded-cardinality metric labels. Group by cache region, shard, zone, dependency, operation, and status, and use controlled tracing to investigate individual keys.

### 15.2. SLO/RTO/RPO must target the right object

- **RTO (Recovery Time Objective):** target maximum time for the service/cache to recover functionality after an incident.
- **RPO (Recovery Point Objective):** acceptable data/change loss for the recovered component.
- **Freshness SLO:** requests must not be served stale copies past the defined limit.
- **Availability/latency SLO:** request success rate and p95/p99 across normal and failover periods.

For **rebuildable caches**, "RPO of losing some cache entries" may be acceptable, whereas warm-up RTO and p99 may not be. For **business data stored solely in Redis**, RPO must be taken as seriously as for a datastore; never use cache-aside assumptions to mask that risk.

## 16. Incident scenarios and response strategies

| Incident | Symptoms | Right direction |
| --- | --- | --- |
| Primary dies, replica missed last write | New Redis lacks key or has old version | Revalidate origin, check revision, bounded refill |
| Lagging replica used for reads | L1 receives snapshot older than primary | Proper read policy, revision/deadline checks, avoid extending old TTL |
| Prolonged Redis failover | GET/SET/DEL timeouts, reconnects | Breaker, bounded fallback, retry budget, track RTO |
| Entire Redis cluster loses dataset | Hit ratio near 0, DB QPS spikes | Single-flight, bulkheads, rate-limited warm-up, prioritize hot keys |
| AOF/RDB restores old snapshot | Redis returns low-revision keys | Validate source revision and absolute freshness before serving |
| Pub/Sub invalidation interrupted | Pods hold stale L1 | Reconnect policy, TTL, replay/reconciliation, or origin check |
| Redis lock write not replicated | Two loaders could both get leases | Use locks only as optimization if acceptable; fencing/DB guards for invariants |
| Sentinel/Cluster flapping roles | Connection churn, resyncs, p99 spikes | Inspect topology/CPU/network, check failover thresholds and root faults |
| Redis `maxmemory` too low | Continuous evictions unrelated to failover | Capacity sizing, workload isolation, value weights, eviction policy |
| Multi-layer retries | DB attempts spike, long tail | Single retry-policy owner, jitter, deadlines, shared budgets |

### 16.1. Priority runbook during a Redis failover

1. **Check source-of-truth health:** is the database healthy and holding accurate revisions?
2. **Check topology:** which primary is serving, which replicas are healthy, are any clients still pointing at the old address?
3. **Classify cache errors:** normal miss, unavailable, stale revision, or corruption; never collapse into one exception.
4. **Cap origin load:** enable/verify bulkheads, retry budgets, source timeouts, and circuit breakers; prevent cluster-wide DB fallbacks.
5. **Restore invalidation streams:** inspect outboxes, event consumers, Pub/Sub reconnects, and replay/reconcile missed intervals.
6. **Partial warm-up:** prioritize hot keys with rate limits; avoid mass flushes/refills.
7. **Verify data:** sample revisions, absolute deadlines, API p99, and DB QPS; never close an incident just because Redis `PING` succeeds.

These steps are an operational mental model, not production commands to execute blindly. Manual promotions/failovers/flushes must follow approved infrastructure runbooks with risk review.

## 17. Deterministic timeline-based fault testing

### 17.1. Test A — ACKed write not yet received by replica

~~~text
Given:
  Database has P123 revision 21.
  Redis primary holds revision 21; replica still has revision 20.
When:
  Primary crashes before replicating revision 21.
  Replica is promoted to new primary.
Then:
  Redis may return v20 or nil depending on state.
  Reader must not infer v20 is fresh just because GET succeeded.
  Revalidation/loader restores v21 per freshness policy.
~~~

This failure-mode test requires an environment with controllable replication timing or adapter-level simulation using verified data; do not expect real failovers to hit the exact race ordering on every run.

### 17.2. Test B — Redis unavailable for 5 seconds

~~~text
T0: Redis starts timing out.
T1: 1,000 requests arrive across 8 pods for the same hot key K.
T2: Breaker/circuit policy classifies Redis as unavailable.
T3: Origin loaders to DB are capped.
T4: Redis recovers; clients refresh topology.

Assert:
  No 1,000 unbounded DB fallbacks.
  Max attempts/deadlines/retry budgets respected.
  API does not hang forever and never caches timeouts as NotFound.
~~~

### 17.3. Test C — Pub/Sub drops an event during failover

~~~text
1. Pods A/B/C warm the same revision 20 in Caffeine.
2. Disconnect Pod C's Pub/Sub.
3. Writer commits revision 21; Redis L2 invalidated.
4. A/B receive event; C misses it.
5. C reconnects.
6. Assert:
   C clears/revalidates/replays or stops serving v20
   within the defined freshness contract.
~~~

### 17.4. Test D — Redis restore serves stale snapshot

~~~text
1. DB at revision 21; Redis backup snapshot holds revision 20.
2. Restore Redis from backup in test environment.
3. GET P123 returns revision 20.
4. Reader checks revision/`freshUntil`.
5. Prevent L1 from issuing a fresh TTL keeping v20 past hard deadline.
~~~

### 17.5. Test E — Old lock revives after failover

~~~text
1. Loader A acquires Redis lock tokenA, gets OK.
2. Primary crashes before replicating lock.
3. Loader B acquires tokenB on new primary.
4. B finishes snapshot revision 21.
5. A resumes with revision 20.
6. Resource-level version/fencing rejects A if contract forbids regression.
~~~

### 17.6. Test F — read–invalidate–put

~~~text
1. Reader A misses, loads revision 20, and pauses before put.
2. Writer commits DB revision 21, invalidates Redis/L1.
3. Release Reader A to put v20.
4. Assert: if contract forbids stale fills,
   watermark/versioned key/atomic publish blocks v20.
~~~

Never use random sleeps "hoping" a race triggers. Use latches/barriers, fault injection, or dependency mocks at I/O boundaries. Run integration tests against real Redis to evaluate routing/failovers/timeouts; mocks are only useful for unit logic.

## 18. Practice exercise: Redis L2 primary failover in a Spring Boot system

System assumptions:

- **8 Spring Boot pods**, each with Caffeine L1; shared Redis L2 with 1 primary and 2 replicas, with appropriate failover.
- PostgreSQL is the source of truth; catalog data is stored by tenant, currency, and revision.
- Redis currently holds ~100,000 cache entries; Caffeine per pod holds up to 20,000 entries.
- 500 hot keys generate 70% of traffic. On primary failure, roughly 30% of hot keys are missing on the new primary.
- Caffeine TTL 15s; Redis TTL 120s; product descriptions allow bounded staleness; checkout prices must be verified at the origin.

### Task 1 — identify what can be lost and what cannot

Fill in the table:

| Data | Source of truth | Tolerates Redis loss? | Recovery/freshness conditions |
| --- | --- | --- | --- |
| Product snapshot | PostgreSQL | Usually yes | Bounded loaders, revisions, and TTL |
| Search result cache | Search index/suitable source | Conditionally | Re-run queries, freshness budget |
| Session/token revocation | Per system auth architecture | Do not assume | Security contract and durable state |
| Rate-limit counters | Depends on quota mechanism | Do not assume | Must not bypass limits against policy |
| Order/stock/price confirmation | DB transaction | Never use Redis as sole copy | DB invariants and idempotency |

### Task 2 — draw the failover timeline

1. Redis primary SETs revision 21 and ACKs, before replica receives it.
2. Primary crashes; replica with revision 20 is promoted.
3. API reads L2, gets revision 20, and is about to put it into Caffeine.
4. An invalidation event might also have been missed by one pod.
5. Explain where revisions, `freshUntil`, reconnects, and origin checks are needed.

### Task 3 — design recovery without overloading the origin

- Allow at most one cluster-wide loader/key on L2 misses if beneficial.
- Caffeine coalesces loads per JVM; losers wait/recheck with deadlines and jitter.
- Rate-limit hot-set prewarming, reserving DB budget for live requests.
- Measure source timeouts, bulkheads, circuit breakers, and retry budgets.
- Never replace network errors with negative `NotFound` caching.

### Task 4 — compare configurations

| Option | What improves | Remaining limitations |
| --- | --- | --- |
| Single Redis primary, no persistence | Simple, potentially fast | Restart/failure can wipe entire dataset |
| Primary + replica with failover | Availability and role recovery | Replication lag, ACKed write loss |
| Primary + replica + persistence | Adds node restore path | Does not provide atomic commits across replicas |
| Multi-shard Redis Cluster + replicas | Scales data/throughput, per-shard failover | Routing, resharding, cross-slot, per-shard lag |
| Durable events + revisions + bounded refill | Improves correctness and recovery | Metadata/ops cost; origin still needs protection |

### Task 5 — measure real effectiveness

Build a per-minute dashboard tracking:

- Failover events, reconnect/topology-refresh durations, and Redis availability.
- Replication lag/offsets, AOF/RDB health, key counts, evictions, and Redis `used_memory`.
- L1/L2 cache hits/misses, origin load concurrency, DB QPS, timeouts, and p95/p99.
- Revision mismatches, stale response age, invalidation lag/replay backlogs.
- Retry attempts/original requests, rejected retry budgets, and bulkhead saturation.

Run controlled fault injection; compare before/during/after failover under identical workloads. Rising hit ratios or Redis returning `PING` **are not enough** to prove proper recovery.

### Self-check questions

1. Why can a Redis `SET` returning `OK` still vanish after primary failover?
2. How do replication and RDB/AOF persistence differ in responsibility?
3. Does Redis Sentinel shard keys automatically like Redis Cluster?
4. What does Redis Cluster use hash slots for? Does one shard failing over make all keys atomically consistent?
5. Why can replica reads leave Caffeine holding stale data longer than actual replication lag?
6. Why is `WAIT` insufficient to claim all cache writes became durable/linearizable?
7. If Redis loses 30% of hot keys, why can increasing DB retries worsen the outage?
8. Does Redis Pub/Sub replay invalidation events when a pod disconnects?
9. Does a consumer group on a stream automatically deliver every event to every JVM?
10. How do owner tokens and fencing tokens differ when a Redis lock is lost during failover?
11. Why can losing cache data be acceptable while losing permission revocation state cannot be assumed acceptable?
12. If Redis restores from an old snapshot, how do you prevent revision 20 from overwriting revision 21?
13. Why can granting a fresh L1 TTL from a nearly-expired L2 snapshot violate the hard freshness budget?
14. Which metrics prove the origin was not overloaded right after Redis switched roles?

**Completion criteria:** you can accurately explain **replication, primary failover, and how cache data can be lost**, distinguish durability from availability, choose Sentinel/Cluster based on needs, and design reload paths from the source of truth with revisions/freshness and concurrency caps. When implementing **DATA_CACHING** with Caffeine, Redis, and Spring Cache, you know how to test real failovers, handle missed invalidations, and measure DB QPS, p99, and cache hits/misses so the system recovers without trading correctness for speed.
