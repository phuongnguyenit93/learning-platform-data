# Durability, Failover, and the Impact of Total Cache Cluster Data Loss

## 1. Introduction: Is Losing the Cache the Same as Losing Data?

An e-commerce application uses a **NoSQL database** as its primary data source and **Redis** as a cache for product information:

~~~text
Client -> Product API -> Redis cache
                         |
                         | cache miss
                         v
                     NoSQL database
~~~

On a normal day, 97% of requests are served from the cache. At 10:00, the entire Redis cluster loses all data due to an infrastructure incident. The API is still running, and the database still holds all product data.

One might quickly say: "No problem, if the cache is lost, just fetch from the database." Regarding **durability of the source data**, that may be true. However, regarding **service availability**, it can become a major incident:

- The 97% of queries that normally never reach the database suddenly become cache misses all at once.
- Hot keys cause thousands of requests to read the same record simultaneously.
- Connection pools and shards of the NoSQL database become overloaded.
- Clients time out and retry, further multiplying the load.
- The system loses the ability to repopulate the cache because the database cannot handle both real traffic and warm-up traffic.
- If Redis also stores sessions, distributed locks, idempotency keys, or job queues as the **sole copy**, the incident is no longer just "loss of regenerable cache."

This lesson belongs to the **Data Caching** chapter of the **Database No SQL** module, focusing on **durability, failover, and the impact when a cache cluster loses all its data**.

The central question is not merely "Does Redis have snapshots?", but rather:

**If every key in the cache disappears at the worst possible moment, which data is truly lost, is the system still functionally correct, how many misses can the source database withstand, and how is the recovery path controlled?**

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **derived data caches** from **state with unique business value**.
2. Explain why RAM, TTL, eviction, RDB snapshots, AOF, and replication do not provide the same guarantee.
3. Analyze Redis Sentinel/Cluster failover and the window of writes that can be lost.
4. State the limits of ACK, replica acknowledgment, and persistence for caches that accept writes.
5. Build a quantitative model of NoSQL load amplification when the hit ratio drops to 0.
6. Design cache-aside, read-through, write-through, and write-behind patterns with proper recovery.
7. Use admission control, single-flight, TTL jitter, stale-while-revalidate, and warm-up to prevent cache stampedes.
8. Identify the impact of losing sessions, tokens, rate-limit counters, locks, idempotency ledgers, or queues.
9. Implement a Java cache-aside service with a fallback path and miss rate limiting.
10. Write runbooks, dashboards, fault-injection tests, and recovery criteria after total cache loss.

---

## 2. Is the Cache an Optimization or a Source of Truth?

Before discussing failover, you must define the **role of each key**.

| Type of data in cache | Example | If total cache loss occurs | Risk level |
|---|---|---|---|
| **Derived, regenerable** | Product detail from MongoDB | Reload from source | Mainly performance/availability |
| **Read copy with TTL** | User profile cache | Re-read DB, may increase latency | Performance and consistency |
| **Expensively computed data** | Recommendation list | Recompute or provide fallback | Can significantly affect cost |
| **Cache-only session** | Login session with no other store | Users are logged out / lose session | Can be business state loss |
| **Cache-only idempotency ledger** | Key for a checkout request | May re-process the same operation | Risk of duplicate side effects |
| **Quota/rate-limit counters** | Remaining requests in window | Counters reset or cannot be checked | Security/fairness/abuse |
| **Distributed locks/leases** | Right to run a job | Old and new owners may run concurrently | Violation of exclusive ownership |
| **RAM-only job queue** | Task to submit payment | Tasks may disappear | Loss of business work |
| **Unflushed write-behind buffer** | Updates written only to cache | Unpersisted writes may be lost | Actual data loss |
| **Revocation/denylist** | Revoked token | May allow invalid tokens | Severe security risk |

### 2.1. Derived Cache

If every cached value can be accurately reconstructed from a **durable authoritative database/source**, cache loss may not cause loss of source data.

For example:

~~~text
MongoDB Orders collection  [authoritative]
          |
          v
Redis order-summary cache [derived]
~~~

If Redis disappears, the Orders remain in MongoDB. However, correctness still depends on the **reconstruction process**: versions, TTL, permissions, tenant filtering, key formats, and business rules.

### 2.2. Cache Acting as Source of Truth

If the application writes a value only to the cache and returns `200 OK` without any other durable source, that cache **is no longer just an optimization cache**.

~~~text
Client -> Cache-only write -> ACK
                           |
                           X never written to a durable DB/broker
~~~

After total loss, there is nowhere to automatically recover that write from.

### 2.3. Classify by *Key and Workflow*, Not by Product Name

Saying "Redis is just a cache" is not enough. A single Redis cluster may simultaneously hold:

~~~text
product:*      -> derived cache
session:*      -> session store
ratelimit:*    -> admission state
lock:*         -> coordination
queue:*        -> work backlog
idempotency:*  -> deduplication
~~~

Each namespace has a different **RPO, RTO, safety level, and recovery plan**. You cannot apply a generic "flush and reload" runbook without knowing what they do.

---

## 3. Five Concepts That Must Not Be Equated

| Concept | Question | Example |
|---|---|---|
| **TTL / expiry** | Until when is the value valid? | Key expires after 60 seconds |
| **Eviction** | Under memory pressure, which key is removed? | Cache removes least-used key |
| **Persistence / durability** | Does data survive a restart/crash? | AOF/RDB |
| **Replication** | Is the value copied to another node? | Primary -> replica |
| **Failover** | Which node takes over serving when the current node loses authority? | Replica is promoted |
| **Recovery** | How does the system restore features, state, and capacity? | Reload cache, reconcile |

### 3.1. TTL Is Not Backup

A key with a 24-hour TTL does not mean it is preserved for 24 hours. TTL only describes the **maximum lifetime policy** while the cache remains operational.

### 3.2. Replication Does Not Equal Durable Writes

A replica may hold a value in RAM without fsyncing, may lag behind, or may not have received the write yet. If the primary ACKs before replication completes, failover can lose the most recent writes.

### 3.3. Having Persistence Does Not Mean Total Loss Is Impossible

Conditions that can still cause total state loss:

- All replicas and snapshots are deleted or corrupted together.
- Ephemeral storage configuration.
- Cluster is recreated without restoring.
- Disaster affects the same failure domain.
- Wrong or overly stale snapshot is restored.
- Decryption secrets/keys are no longer available.
- App uses the wrong namespace or a new key prefix and **appears as an empty cache**.
- Data expires via TTL during downtime.

### 3.4. Good Failover Does Not Automatically Fix Logical Corruption

If the application accidentally writes `price=0` and that value replicates to all replicas, failover will not restore the correct price. Replication can **propagate errors as well**; you still need an authoritative source and recovery logic.

---

## 4. Durability Must Be Measured by RPO and RTO

### 4.1. Recovery Point Objective (RPO)

**RPO** is the organization's acceptable limit on data loss / data rollback when recovering from a specific incident.

For example:

~~~text
Cache derived from database: business source RPO ≈ DB RPO.
Redis as the sole session store: session RPO follows Redis policy.
Write-behind cache: unflushed writes must be counted in RPO.
~~~

Never say "cache RPO=0" just because replicas exist. Especially never apply one shared RPO number across all namespaces if they hold different types of state.

### 4.2. Recovery Time Objective (RTO)

**RTO** is the acceptable duration for the required service/capability to recover after an incident.

An application might bring the Redis process back up in 2 minutes but need 30 minutes to regain a 90% cache hit rate and pre-incident API p99 latency.

Therefore, measure at least:

1. Time until the cache endpoint is ready.
2. Time until the application routes to the new owner.
3. Time until the source database returns to safe latency/throughput.
4. Time until cache warming reaches its target.
5. Time until critical state is reconciled.

### 4.3. RPO and RTO Do Not Replace Business Invariants

Even if the cache service recovers in 1 minute, if `idempotency:payment` keys are lost and a payment is charged twice, the incident is not resolved.

### 4.4. Failure Models Must Be Documented Clearly

Example contract:

~~~text
Loss of one cache primary:
  can failover to a replica.

Loss of the entire cache cluster while the source database survives:
  derived cache is regenerated, no business records lost.

Loss of both source database and cache:
  recovery depends on database backup/replication, not the cache.

Loss of cache-only idempotency ledger:
  another mechanism is needed to prevent duplicate payments.
~~~

---

## 5. Failure Domains Diagram: One Replica Does Not Equal Disaster Tolerance

~~~mermaid
flowchart TD
    API["Java API"] --> P["Cache primary - Zone A"]
    P --> R["Cache replica - Zone B"]
    API --> DB["Authoritative NoSQL DB"]
    P -. "Primary failure" .-> F["Promote replica"]
    R -. "Zone/region failure" .-> L["Cache data unavailable"]
    L --> DB
    DB --> W["Controlled cache rebuild"]
~~~

In a real design, there are also topology discovery, quorum/election, routing, load balancers, and storage layers. The diagram only illustrates the two paths: **partial failover** and **recovery after cache loss**.

### 5.1. Node Failure

Only one node is lost: remaining replicas may continue serving depending on topology and consistency semantics, though some writes may not yet have replicated.

### 5.2. Zone Failure

If primary and replica depend on the same zone, a single zone outage can take out both. Replicas must be placed according to an appropriate failure-domain policy.

### 5.3. Region Failure

Cross-region replication can aid DR, but you must evaluate latency, in-flight un-replicated data, network partitions, and rules for selecting the authoritative region.

### 5.4. Logical Deletion

An operator runs `FLUSHALL`, deletes a cluster, or the application uses the wrong prefix. Replication can spread destructive deletes; immutable backups and access control are separate concerns from high availability.

### 5.5. Restore Is Not Failover

**Failover** switches operations to an available replica. **Restore** reconstructs state from snapshots/logs/another source. Restore may yield older data or require replay; the two operations do not share the same RTO/RPO.

---

## 6. Redis: RAM Data, RDB, AOF, and Their Actual Meaning

Redis is commonly used as an in-memory cache, but it offers multiple persistence options. Do not infer guarantees from the name "Redis" alone; check the actual mode, configuration, deployment, and Redis version.

### 6.1. Persistence Disabled

If the process restarts without snapshots/AOF or another recovery source, cached data can be lost.

For a **purely derived** cache, this may be intentional: reducing I/O and choosing a refill-from-database strategy.

For a cache holding **unique state**, that policy may be unacceptable.

### 6.2. RDB Snapshots

RDB saves point-in-time snapshots of state based on triggers/configuration.

Logical example:

~~~text
10:00 RDB snapshot succeeds.
10:04 1,000 more keys are added.
10:05 Redis crashes.
10:06 restore from 10:00 RDB.
~~~

Changes after the snapshot may be absent from the restored copy. RDB is useful for recovery/bootstrapping, but **it does not mean every ACK before the crash is inside the snapshot**.

### 6.3. AOF — Append Only File

AOF logs mutations according to Redis's mechanism so state can be recovered after a restart.

Common fsync policies have different properties:

| AOF policy | Idea | Trade-off |
|---|---|---|
| `appendfsync always` | Requests frequent syncing, nearly every change per policy | Higher I/O latency/throughput cost; does not replace cluster consensus |
| `appendfsync everysec` | Syncs roughly once per second | Has a window where recent data may be lost; not an exact one-second guarantee |
| `appendfsync no` | Relies on OS flush behavior | Data loss window can be harder to predict |

Crash recovery details, filesystem behavior, AOF rewrites, disk errors, and server version all affect actual guarantees.

### 6.4. AOF Rewrite Is Not Arbitrary "History Deletion"

Redis provides a rewrite mechanism to compact the AOF down to the current state. Operations must monitor disk headroom, rewrite failures, and fsync latency; never delete the AOF file manually just because it looks large.

### 6.5. Combined Persistence Still Requires Backups

RDB and AOF can be configured to match needs. An AOF sitting on the same deleted volume as the instance cannot survive a total volume loss.

Backup/restore procedures, encryption, version compatibility, and tested restores matter more than simply toggling one parameter.

---

## 7. Redis Replication and Failover: ACK Does Not Always Mean the Write Is Retained

Consider primary A and replica B:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Redis primary A
    participant B as Replica B
    C->>A: SET cache:order:9001 value
    A-->>C: OK
    Note over A: Write ACKed on A
    A--xB: Replication delayed
    Note over A: Primary A fails
    Note over B: B is promoted
    C->>B: GET cache:order:9001
    B-->>C: NIL
~~~

This is a **realistic scenario** under asynchronous replication. Redis Sentinel/Cluster failover cannot be treated as a guarantee that every write ACKed by the old primary exists on the new primary.

### 7.1. Sentinel

Redis Sentinel monitors primary health and can orchestrate failover in an appropriate deployment model. It helps availability/routing, but **it does not turn asynchronous replication into synchronous consensus replication**.

### 7.2. Redis Cluster

Redis Cluster distributes hash slots across nodes/masters; replicas can be promoted during failover. Keys belonging to slots on a failed node may become temporarily unavailable, experience redirects/topology refreshes, and risk losing writes that had not reached the elected replica.

### 7.3. `WAIT`

Redis `WAIT` can block until a specified number of replicas acknowledge receipt of writes from the connection according to the command's semantics.

This can narrow the replica lag risk window, **but it does not by itself guarantee**:

- That writes have been fsynced on all replicas.
- That a replica holding the write is guaranteed to be the one promoted.
- Absence of split-brain or protocol-external failover races.
- That all cross-region copies have received the write.
- That the outcome is committed under a Raft-equivalent consensus contract.

### 7.4. `WAITAOF` and Stronger Persistence Acknowledgments

Some versions/deployments may provide mechanisms to wait for AOF persistence on the respective nodes. You must verify **official support, configuration, and semantics** before relying on them. Waiting for persistence also does not make transactions across multiple external systems atomic.

### 7.5. Minimum-Replica Configurations Also Have Limits

Settings that restrict accepting writes when replicas do not meet certain conditions can **reduce the risk window**, but they should not be described as strong guarantees equivalent to synchronous consensus with a durable quorum commit.

### 7.6. For Derived Caches, Accepting Loss Is a Valid Decision

If a cache entry is merely a product copy and the source database is accurate, you may prioritize availability/cost and accept staleness/loss in the cache. However, calculating **cold miss load** and defining fallback paths remain mandatory.

---

## 8. How Do Memcached, Local Caches, and Managed Caches Differ?

### 8.1. Memcached

Memcached is typically used as a distributed in-memory cache with client-side key distribution. The common model **lacks persistence/replication like a durable database**; keys can be lost on node restarts or evictions.

Organizations requiring full durability generally do not treat Memcached as a sole state store.

### 8.2. Local In-Process Caches — Caffeine/Guava

~~~text
Java instance A -> local Caffeine cache A
Java instance B -> local Caffeine cache B
Java instance C -> local Caffeine cache C
~~~

If one instance restarts, its local cache is empty. If all JVMs rolling-restart simultaneously, **all local caches can go cold at once** even without Redis.

The advantages are speed, simplicity, and reduced network calls; the trade-offs are per-instance state divergence, difficult invalidation sync, and loss of local data on process exit.

### 8.3. Managed Redis-Compatible Caches

Managed services may offer Multi-AZ failover, snapshot backups, automatic node replacement, or different tier/persistence options. **Do not assume** every tier has persistence, every region has DR, or backups automatically include every key.

Consult the documentation and configuration of your **specific service/engine version/tier**.

### 8.4. Two-Tier Near Cache

~~~text
Java L1 local cache
      |
      v
Redis L2 distributed cache
      |
      v
NoSQL source of truth
~~~

If L2 loses everything while L1 still holds data:

- L1 can help cushion the initial wave of cold misses.
- L1 may hold stale data.
- Invalidation messages via Redis pub/sub may have been missed.
- Instances restarted at different times will have different hit rates.

An L1 hit does not prove the data satisfies freshness or security contracts.

### 8.5. In-Memory Data Grids

Hazelcast/Ignite or similar systems may support replication, partition ownership, and persistence/backup depending on configuration. Never assume properties of one system apply to another in-memory cache; read the **durability contract** of your actual deployment.

---

## 9. Four Read/Write Patterns and the Impact of Cache Loss

| Pattern | Core mechanism | Total cache loss leads to |
|---|---|---|
| Cache-aside / lazy loading | App reads cache; on miss, reads DB then populates | Many cold misses, origin overload |
| Read-through | Cache layer loads from DB itself | Similar, but load logic lives in cache/provider |
| Write-through | Writes to source and cache per protocol | Cache can recover from source if source commit is durable |
| Write-around | Writes to source without proactively filling cache | Higher miss rate for newly written data |
| Write-behind / write-back | Writes to cache first, flushes to source later | **Loss of unflushed changes** unless backed by another durable log |

### 9.1. Cache-Aside

~~~mermaid
flowchart TD
    R["GET product"] --> C{"Cache hit?"}
    C -- "Yes" --> H["Return cached value"]
    C -- "No" --> G["Read authoritative NoSQL DB"]
    G --> P["Best-effort cache put"]
    P --> U["Return source value"]
~~~

Cache loss primarily increases latency and source load, provided the source still holds the data and the app does not serve stale/corrupt data during refill.

### 9.2. Read-Through

The app does not perform miss loading directly; the cache/provider executes the loader logic. Even so, if the provider loses data, it still needs DB capacity to rebuild. The label "read-through" **does not create extra origin throughput**.

### 9.3. Write-Through

A design may write to the DB and update the cache:

~~~text
1. Update authoritative DB.
2. Update/invalidate cache.
3. Return outcome according to contract.
~~~

If the cache update fails, the committed DB write may still be valid; you must define what response the API returns and how stale cache data is prevented.

**Never call two independent writes to a DB and Redis "atomic" just because they run inside the same Java method.**

### 9.4. Write-Behind

~~~text
Client -> Redis accepts write -> ACK
                    |
                 pending buffer
                    |
                    v
               NoSQL database
~~~

If the cache is lost before flushing, ACKed writes may vanish. If a workflow requires strong durability, you must:

- Have a durable write-ahead log/queue/outbox as the source.
- Or avoid ACKing as completed until the source durably commits.
- Or accept and document the write-behind RPO.
- And implement idempotent replay/reconciliation.

### 9.5. Cache Warming Must Not Overwrite Newer Data

A loader reads DB version 7; while it is filling the cache, an update to version 8 commits. If the loader writes version 7 into the cache **after** version 8 was invalidated, the cache reverts to stale data. You need version-aware cache entries / conditional sets or an appropriate cache invalidation protocol.

---

## 10. How Much Load Amplification Does Total Cache Loss Cause?

Let:

- \(Q\): total logical read requests/second entering the API.
- \(h\): cache hit ratio (0 to 1).
- \(m=1-h\): miss ratio.
- \(Q_{DB}\): requests/second reaching the database solely from cache lookup paths, ignoring fan-out and extra calls.

A simple model:

\[
Q_{DB,\;normal}=Q(1-h).
\]

If the cache is completely empty and has not refilled yet:

\[
Q_{DB,\;cold}\approx Q.
\]

Initial amplification factor:

\[
A=\frac{Q_{DB,\;cold}}{Q_{DB,\;normal}}
 =\frac{1}{1-h}.
\]

### 10.1. Numerical Example

With \(Q=10\,000\) reads/s and \(h=0.97\):

\[
Q_{DB,\;normal}=10\,000\times0.03=300\text{ reads/s}.
\]

Immediately after total loss:

\[
Q_{DB,\;cold}\approx10\,000\text{ reads/s}.
\]

Factor:

\[
A=\frac{10\,000}{300}\approx33.3.
\]

**With the same 10,000 users/requests, the database can see more than a 33x jump in reads.**

### 10.2. Sensitivity Table by Hit Ratio

| Pre-incident cache hit ratio | Normal miss ratio | DB load multiplier when completely cold |
|---:|---:|---:|
| 50% | 50% | 2× |
| 80% | 20% | 5× |
| 90% | 10% | 10× |
| 95% | 5% | 20× |
| 97% | 3% | 33.3× |
| 98% | 2% | 50× |
| 99% | 1% | 100× |

This calculation **assumes one cache read maps to at most one origin read on miss**. In practice, fan-out, quorums, retries, negative caching, tiered caches, and coalescing can change these numbers.

### 10.3. High Hit Ratios Are Both a Benefit and a Recovery Risk

A 99% hit rate saves substantial DB load, which often means the DB is **no longer provisioned for a 100% miss workload**. When the cache disappears, you cannot expect the system to absorb the full traffic unchanged without graceful degradation.

### 10.4. Metrics Must Be Sliced by Key/Class

Some endpoints may achieve 99% hits while others get 40%. If the product catalog drives most reads, it can dictate origin overload. Break down separately by:

~~~text
endpoint
tenant
key range / shard
region
cache layer
read/write request class
```

A cluster-wide average hit rate can mask a hot partition experiencing 0% hits.

---

## 11. Origin Capacity: Losing the Cache Can Take Down the Source Database

Suppose the NoSQL database can sustainably serve an extra **1,000 origin reads/s** within a safe p99 latency, while a cold cache generates **10,000 misses/s**.

Incoming load exceeds capacity by roughly 10x. If the app queues everything:

~~~text
9,000 requests/s backlog
      |
      v
connection wait + request queue
      |
      v
long latency + timeouts
      |
      v
client retries
      |
      v
even more DB attempts
~~~

### 11.1. Never Use Unbounded Queues as Your Primary "Buffer"

An unbounded queue merely converts immediate `503` errors into response timeouts, heap pressure, GC pauses, and retry storms.

### 11.2. Implement Admission Control

A recovery mode can cap:

- Global origin reads/s.
- In-flight origin reads.
- Per-partition/per-tenant concurrency.
- Background warm-up rate.
- Retry attempts/s.
- Database connection acquisition queues.
- Low-priority search/analytics workloads.

### 11.3. Fail Fast When Requests Cannot Be Served

If no valid stale value exists and origin capacity is exhausted, the API can return a temporary `503` or appropriate typed error with a budgeted retry hint. That is often **far better** than accepting 10,000 requests and letting all of them time out.

### 11.4. Autoscaling Is Not Instant

Adding database nodes may require bootstrapping/rebalancing, warming indexes/page caches, and heavy network bandwidth. During that window, admission control and workload shedding are still essential.

---

## 12. Cache Stampede: Many Clients Reloading the Same Key Simultaneously

Suppose key `product:hot-1` receives 4,000 reads/s. When the cache is empty:

~~~text
Client 1 --> MISS --> DB read hot-1
Client 2 --> MISS --> DB read hot-1
Client 3 --> MISS --> DB read hot-1
...
Client 4000 --> MISS --> DB read hot-1
~~~

Yet only one result is needed to populate the cache.

### 12.1. Local Single-Flight / Request Coalescing

A process can let concurrent requests for the same key share a single in-flight load:

~~~text
100 requests for key K
        |
        v
1 in-flight loader for K
        |
        v
NoSQL read once
        |
        v
Fan out result to 100 waiting callers
~~~

Java Caffeine's `Cache.get(key, mappingFunction)` can synchronize computation per key according to the cache's semantics. `AsyncLoadingCache` helps share an in-flight future within a single process.

### 12.2. Local Single-Flight Is Not Enough Cluster-Wide

With 50 app instances, even if each coalesces locally, NoSQL can still receive **50 reads for the same key**. Shared coordination or another strategy may be needed for ultra-hot keys.

### 12.3. Using Distributed Locks to Warm Caches Also Carries Risks

A Redis-based mutex residing on the same failing cache cluster can be lost alongside the keys. After failover, both the old and new owners might run the loader.

If loading is purely an **idempotent read** from the DB, duplicate loads may be acceptable as long as rate limits exist. If the loader triggers business side effects, you need a different authority/fencing mechanism; never treat a cache lock as proof of exclusive mutation rights.

### 12.4. Do Not Let Everyone Wait Indefinitely on One Loader

Single-flight needs bounded waits/deadlines. If a loader stalls, waiting requests must time out or fall back; a failure on one key must not lock up the entire service.

---

## 13. TTL Jitter: Avoiding Simultaneous Key Expiration

A common strategy is adding jitter around the TTL:

~~~text
Base TTL: 60 seconds
Actual TTL: random 50-70 seconds
~~~

This prevents keys created in a batch from expiring at the exact same timestamp.

### 13.1. Java Example

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtl {

    public static Duration productTtl() {
        int seconds = ThreadLocalRandom.current()
            .nextInt(50, 71);
        return Duration.ofSeconds(seconds);
    }
}
~~~

### 13.2. Jitter Does Not Save You from Instant Total Loss

If the whole cluster is wiped out, **every key misses at once**, regardless of prior TTL spread. TTL jitter helps reduce synchronized expiration after refilling, but it must be paired with admission control, coalescing, and warm-up to handle total loss.

### 13.3. Never Blindly Extend TTL on Sensitive Data

A permission, price, or token state with a strict freshness contract may prohibit extending TTL solely to cut load. Classify policies per cache namespace.

### 13.4. Eviction and TTL Are Two Different Conditions

A key with a 1-hour TTL can still be evicted earlier under memory pressure. SLOs must never assume "setting a 1-hour TTL guarantees hits for a full hour."

---

## 14. Stale-While-Revalidate and Stale-If-Error

A recovery strategy can serve slightly stale values to reduce origin load during background refreshes:

~~~text
Fresh:           return immediately
Stale allowable: return stale + trigger bounded refresh
Too old:         must read authoritative source or report unavailable
~~~

### 14.1. Do Not Apply Indiscriminately

Often suitable for:

- Product names and images.
- Frequently read catalogs.
- Recommendations or articles.
- Metadata with tolerable lag.

Potentially dangerous for:

- Exact inventory counts checked during purchase confirmation.
- Final transaction prices.
- Revoked access permissions.
- Account balances.
- Anti-fraud checks.
- Token/session revocation.

### 14.2. Stale-If-Error Requires an Explicit Contract

If Redis L2 is lost and NoSQL is overloaded, an L1 local cache holding 2-minute-old data might help render catalog pages. Still, the API must define **which fields are allowed to be stale and for how long**.

### 14.3. Never Turn a Stale Read into an Authoritative Write Decision

You may display "in stock" from the cache, but placing an order requires an atomic reservation or conditional write on authoritative storage. Cache availability does not grant allocation authority.

### 14.4. Staleness Must Carry Metadata

A cache entry can store:

~~~json
{
  "value": {
    "productId": "prd-42",
    "displayName": "Camera"
  },
  "sourceVersion": 128,
  "refreshedAt": "2026-11-14T08:00:00Z"
}
~~~

If refresh logic relies on freshness checks, do not strip metadata just to shrink serialization if doing so breaks protection against stale overwrites.

---

## 15. Negative Caching: Avoiding Repeated DB Hits for Non-Existent Keys

A cache that only stores found records can face this pattern:

~~~text
GET /products/non-existing-id 2,000 times/s
Every call -> Redis NIL -> NoSQL 404
~~~

**Negative caching** stores the "does not exist" outcome for a short interval.

### 15.1. Benefits

Reduces origin load from invalid IDs, broken links, bots, and hot misses.

### 15.2. Risks

- Newly created products may briefly still appear non-existent.
- If a stale replica read returns 404, negative caching can hide newly committed data.
- Never negative-cache permission errors as 404 without understanding security semantics.
- Cache keys must include tenant/auth scope when needed to avoid leaking resource existence.

### 15.3. Short TTL and Version-Aware Invalidation

Negative TTLs usually need to differ from positive TTLs. A create event can invalidate a negative entry, though the system must handle lost or out-of-order events after failover.

### 15.4. Avoid Caching All Error Codes

A `503` or DB timeout is **not** a "record does not exist" result. Caching those as negative entries lets a brief outage cause prolonged incorrect responses.

---

## 16. Warm-Up After Cache Loss: Prioritize Hot Keys, Do Not Load Everything at Once

A strategy that "reads the entire database to warm the cache" can itself become the wave of load that kills the DB a second time.

Instead:

1. Identify **hot keys** from sufficiently reliable statistics.
2. Separately cap origin reads and warm-up reads.
3. Prioritize keys serving critical endpoints.
4. Use batching/pagination with efficient queries and indexes.
5. Reserve an IOPS/network/CPU budget for live traffic.
6. Warm in waves with checkpoints and stop conditions.
7. Record hit ratio, DB latency, and evictions between waves.
8. Pause or throttle warm-up when the source starts throttling.
9. Preserve TTL jitter and version correctness.
10. Exit recovery mode only once SLOs stabilize.

### 16.1. Illustrative Recovery Schedule

~~~text
Phase A: Cache endpoint/cluster healthy, not yet taking full traffic.
Phase B: Allow 10% traffic + bounded origin reads.
Phase C: Load hot product keys under background budget.
Phase D: Ramp gradually 25% -> 50% -> 100%.
Phase E: Monitor p99, hit ratio, and origin throttling.
Phase F: Complete after reconciling critical state.
~~~

Percentages are illustrative; gating criteria should rely on measured metrics rather than fixed timers.

### 16.2. Do Not Warm Invalid Data

Warming from an old snapshot can overwrite the cache with outdated state. Choose an authoritative source and appropriate version cutoffs while respecting deletions and revocations.

### 16.3. Account for Memory Overhead

Caching 2 million keys at ~1.2 KiB per payload has a logical payload total of about:

\[
2\,000\,000\times1.2\text{ KiB}
\approx2.29\text{ GiB}.
\]

That excludes key bytes, allocator overhead, object/Redis overhead, replicas, fragmentation, metadata, and eviction headroom. Never provision exactly 2.29 GiB of RAM and expect zero evictions.

### 16.4. Cache Warming Can Compete for I/O with Backup/Repair

The NoSQL source may be repairing itself after the same zone incident. Aggressive warm-up increases compaction, disk pressure, and replication lag. Coordinate warming with database recovery.

---

## 17. Load Shedding and Graceful Degradation

When the cache is lost, not every feature must continue running at full fidelity.

A tiered decision table:

| Feature | During cache loss | Reasonable product-specific policy |
|---|---|---|
| Product detail | Origin reads spike | Allow partial reads, rate limit, stale-safe |
| Search recommendations | Expensive compute | Fall back to static suggestions or disable |
| Analytics dashboard | Broad queries | Defer/batch and notify of delay |
| Checkout inventory | Must be accurate | Protect origin capacity and conditional transactions |
| Authentication | State-dependent | Fail-safe per security contract |
| Admin exports | Non-urgent | Defer during recovery window |
| Background cache warmer | Adds extra load | Keep low budget, pause when DB slows |
| Payment confirmation | Very high correctness | Query authoritative source, never infer from cache |

### 17.1. Load Shedding Can Improve Overall Experience

If the origin only has capacity for 1,000 req/s, fast-rejecting 9,000 req/s keeps critical transactions within SLO instead of accepting all 10,000 and letting everything time out.

### 17.2. Some Errors Must Never "Degrade to Success"

If you cannot verify access permissions or authoritative payment status, returning unsafe data just to hit 200 OK is wrong.

### 17.3. Separate Read and Write Budgets

Critical writes may need dedicated reserved capacity. Do not let cache warming or read traffic starve connections/CPU so the source cannot commit transactions.

### 17.4. User-Visible Behavior

Return `503 Service Unavailable`, `429 Too Many Requests`, a `Retry-After` header, or a clearly labeled read-only experience depending on your API contract. Never let frontends retry infinitely on the same key.

---

## 18. Java: Cache-Aside with Fail-Open Cache and Origin Admission Control

The following example illustrates a **derived-only cache**: when the cache fails, the service bypasses it to read the NoSQL source, while always bounding concurrent in-flight origin reads.

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.Semaphore;

public final class ProductService {

    public record Product(
        String id,
        String displayName,
        long priceMinor,
        long version
    ) {}

    public interface ProductStore {
        Optional<Product> findById(String productId);
    }

    public interface ProductCache {
        Optional<Product> get(String productId);
        void put(Product product);
        void invalidate(String productId);
    }

    public static final class OriginOverloadedException
            extends RuntimeException {
        public OriginOverloadedException() {
            super("Origin capacity exhausted");
        }
    }

    private final ProductStore source;
    private final ProductCache cache;
    private final Semaphore originPermits;

    public ProductService(
            ProductStore source,
            ProductCache cache,
            int maxConcurrentOriginReads) {

        this.source = Objects.requireNonNull(source);
        this.cache = Objects.requireNonNull(cache);

        if (maxConcurrentOriginReads < 1) {
            throw new IllegalArgumentException(
                "maxConcurrentOriginReads must be positive"
            );
        }

        this.originPermits =
            new Semaphore(maxConcurrentOriginReads);
    }

    public Optional<Product> get(String productId) {
        Objects.requireNonNull(productId);

        // Cache errors are treated as a miss; never treat
        // a data source error as a cache miss.
        try {
            Optional<Product> cached = cache.get(productId);
            if (cached.isPresent()) {
                return cached;
            }
        } catch (RuntimeException cacheFailure) {
            recordCacheFailure(cacheFailure);
        }

        if (!originPermits.tryAcquire()) {
            throw new OriginOverloadedException();
        }

        try {
            // The source remains authoritative. If the source fails,
            // propagate the error instead of returning "not found".
            Optional<Product> found =
                source.findById(productId);

            found.ifPresent(product -> {
                try {
                    cache.put(product);
                } catch (RuntimeException cacheFailure) {
                    recordCacheFailure(cacheFailure);
                }
            });

            return found;
        } finally {
            originPermits.release();
        }
    }

    private void recordCacheFailure(RuntimeException failure) {
        // In production: metrics/tracing, rate-limited logging.
        // Never log secrets/PII or cause a log storm.
    }
}
~~~

### 18.1. Safety Highlights of This Example

- A cache failure **is not treated as missing data**.
- The origin read remains authoritative.
- Origin concurrency is bounded by a semaphore.
- A failed cache fill does not discard data freshly read from the DB.
- `finally` guarantees permit release even if the origin throws.
- No unbounded queue is created inside the service.

### 18.2. Production Features Still Needed

This example does not automatically handle:

- Per-tenant/per-key fairness.
- Hot-key single-flight coalescing.
- TTL and negative caching.
- Consistency/version-aware cache sets.
- Authorization and tenant-scoped cache keys.
- Deadlines/timeouts in the DB driver.
- Distributed rate limiting across all instances.
- Retry budgets/circuit breakers.
- Stale-if-error or cache fallback policies.
- Monitoring and graceful shutdown.

### 18.3. Fail-Open on Cache Does Not Mean Fail-Open on Security

Bypassing a **product cache** error to read the **authoritative DB** can be safe. However, if a cache holds a denylist/revocation set or acts as the sole authorization store, failing open can break access control. **Fallback policies must follow data classification.**

### 18.4. `Optional.empty()` Is Not Automatically Negative-Cached

The service above only calls `put` when the source returns a Product. Repeated lookups for a missing key will keep hitting the DB; adding negative caching requires separate TTL and semantics.

---

## 19. Java + Caffeine: Reducing Local Stampedes

A Java example using Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;

public final class LocalProductCache {

    private final ProductRepository source;

    private final Cache<String, Optional<Product>> cache =
        Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(60))
            .build();

    public LocalProductCache(ProductRepository source) {
        this.source = source;
    }

    public Optional<Product> get(String id) {
        return cache.get(id, key -> source.findById(key));
    }

    public void invalidate(String id) {
        cache.invalidate(id);
    }

    public interface ProductRepository {
        Optional<Product> findById(String id);
    }

    public record Product(
        String id,
        String name,
        long version
    ) {}
}
~~~

### 19.1. Why Is `Cache.get(key, mappingFunction)` Useful?

Caffeine provides atomic per-key loading semantics within **the same cache instance**, reducing concurrent loaders when multiple callers miss on the same key.

### 19.2. Limitations

- It is a **local** cache; 20 Java instances can still load the same hot key concurrently.
- An active loader can block caller threads; if the source slows down, deadlines/admission control are needed.
- `expireAfterWrite` defines expiration, **not** persistence across JVM restarts.
- `Optional.empty()` shares the general TTL in this example; real applications may need shorter TTLs for negative results.
- The cache key lacks tenant context if IDs are not globally unique.
- `invalidate()` on one instance does not invalidate across the cluster.
- If the source changes while the loader runs, stale overwrites must be addressed by design.

### 19.3. Caffeine Does Not Need Persistence to Fulfill a Derived Cache Role

When a Java process restarts, the local cache can be completely wiped. That is acceptable when the **source is durable, miss loading is controlled, and user-facing SLOs permit it**.

---

## 20. Java + Spring Data Redis: Cache and Source Errors Must Be Classified

In Spring projects, `StringRedisTemplate` is often used for cached strings; a mapper can encode/decode JSON and retain `version` metadata.

A logical structure:

~~~java
public Optional<Product> getProduct(String productId) {
    try {
        String encoded =
            redisTemplate.opsForValue().get(cacheKey(productId));

        if (encoded != null) {
            return Optional.of(decodeAndValidate(encoded));
        }
    } catch (RedisConnectionFailureException cacheFailure) {
        metrics.incrementCacheUnavailable();
        // Cache-only failure -> bypass.
    }

    Product authoritative = productRepository
        .findById(productId)
        .orElse(null);

    if (authoritative == null) {
        return Optional.empty();
    }

    try {
        redisTemplate.opsForValue().set(
            cacheKey(productId),
            encode(authoritative),
            Duration.ofSeconds(60)
        );
    } catch (RedisConnectionFailureException cacheFailure) {
        metrics.incrementCacheWriteFailure();
    }

    return Optional.of(authoritative);
}
~~~

This is **Java pseudocode inside a service**: `Product`, repository, `encode`, `decodeAndValidate`, `metrics`, `cacheKey`, and imports are assumed to exist. A production implementation must distinguish cache timeouts, invalid payloads, authentication errors, source failures, TTLs, idempotency, and stampede protection for the source.

### 20.1. Never `catch (Exception) -> Optional.empty()`

If Redis fails and then the database also fails, returning `Optional.empty()` turns an infrastructure outage into a business "product not found," which could then be wrongly negative-cached.

### 20.2. Redis Cache Put Is Best-Effort in This Model

Once the DB returns the Product, if Redis `SET` fails, the service still returns the authoritative result. However, a **write path** needs different invalidation rules so it does not serve stale data after updates.

### 20.3. Version-Aware Cache Entries

Including `sourceVersion` inside a cache entry helps block backward overwrites during races. Comparing and updating the version must be atomic on the cache side when multiple writers/loaders run concurrently; checking the version in Java and sending a separate `SET` is insufficient across multiple processes.

### 20.4. Client Timeouts and Pool Configuration

A failing cache dependency should fail fast instead of stalling every request for 3 seconds on Redis before falling back. Cache timeouts must fit within the **end-to-end deadline** so the cache does not become a bottleneck when unavailable.

---

## 21. Race Condition: DB Changes While Cache Gets Overwritten Backward

Consider cache-aside with two concurrent requests:

~~~text
T0 Cache has no entry for product:42.
T1 Reader R starts reading DB version 7.
T2 Writer W commits DB version 8.
T3 Writer W invalidates cache key.
T4 Reader R receives DB version 7 in the application.
T5 Reader R puts version 7 into the cache.
```

The cache now holds an **older** value after the writer already invalidated it.

### 21.1. Why Is "Invalidate After Write" Alone Not Enough?

Because an in-flight reader can load an older version and re-populate the cache after the invalidation occurred.

### 21.2. Mitigations Depending on Requirements

- Short enough TTL for fields where bounded staleness is acceptable.
- Versioned cache values with conditional puts rejecting older versions.
- Generation/namespace versioning in cache keys.
- Reading the source with appropriate consistency.
- Versioned invalidation and handling late events.
- Caching immutable data whenever possible.
- Bypassing cache or using session-aware reads immediately after critical updates.
- Never relying on stale cache data for security/business invariants.

### 21.3. Versions Must Be Authoritative

A version generated by DB mutations/transactions is far safer than client-side `System.currentTimeMillis()` when clocks skew. Per-key versions also do not automatically establish a cluster-wide total order.

### 21.4. TTL Does Not Replace a Consistency Contract

If money, pricing, or revocation data demands immediate updates, "stale for at most 60 seconds" may still be wrong; an authoritative read path is required.

---

## 22. Lost Invalidations During Failover

A cache invalidation system might use pub/sub:

~~~text
DB write -> publish invalidate(product:42)
                      |
                      v
             Java instances clear L1 caches
~~~

If the primary Redis broker fails over, some subscribers may miss messages. L1 caches continue serving old values.

### 22.1. Pub/Sub Is Not a Durable Invalidation Log

Under a non-persistent pub/sub mechanism, offline subscribers can miss events. If correctness requires **never missing an invalidation**, use a durable stream/outbox/CDC or another reconciliation/version-check mechanism.

### 22.2. Do Not Check Only "Is Redis Back Up?"

After Redis L2 recovers, Java L1 caches might not have been cleared. The runbook should verify:

- New cache namespace/epoch.
- Consumer offsets/watermarks.
- Last seen source version.
- Re-established subscriptions.
- Whether any invalidation backlog can be replayed.
- Maximum TTL of local entries.

### 22.3. Invalidation Generation Epochs

A strategy can rotate `cacheGeneration` after total loss or migration, forcing old L1 keys to become invalid. Manage the generation value from an **authoritative store that survives crashes**, not solely inside the Redis cluster that just lost its state.

---

## 23. Session Cache Loss: Users Can Be Logged Out En Masse

Many systems store web session state in Redis for TTL support and sharing across app instances.

### 23.1. If Sessions Exist Only in Redis

Total loss can make every active session vanish:

~~~text
Browser sends session cookie
      |
      v
App reads session ID in Redis
      |
      v
NIL -> user must reauthenticate
~~~

No "product source" database can rebuild old session state if it lived exclusively in the cache.

### 23.2. Possible Recovery Approaches

Depending on architecture:

- Accept forced logout per risk/SLO.
- Use a durable session store.
- Use self-contained signed tokens with signature verification, if the security model permits.
- Use session backup/replication with a defined RPO.
- Separate critical session state from ephemeral caches.
- Design graceful reauthentication to prevent login service overload.

### 23.3. JWT Does Not Solve Everything Automatically

Self-contained JWTs reduce session-lookup dependencies, but revocation, rotation, device logout, and token theft still demand state or strict expiration policies. Losing a revocation cache can be dangerous.

### 23.4. Authentication Storm

If 100,000 users are logged out simultaneously, login/identity providers can face a huge burst. Plan rate limits, sign-in queues, and user messaging for DR scenarios.

---

## 24. Rate Limit Counter Loss: Fail-Open or Fail-Closed?

An API uses Redis to store:

~~~text
ratelimit:tenant-7:window-2026-11-14T08:00Z = 499
```

If the cache loses all data, counters reset to 0, effectively giving tenants a "fresh" request quota within the same window.

### 24.1. Fail-Open

Allows requests through when the rate-limit backend is unavailable.

Pros: lowers the risk of falsely blocking legitimate users.

Risks: abuse, credential stuffing, quota/cost overruns, backend overload.

### 24.2. Fail-Closed

Rejects requests when the budget cannot be verified.

Pros: protects sensitive endpoints.

Risks: causes widespread denial of service for legitimate customers.

### 24.3. Per-Endpoint Policy

| Endpoint | When Redis rate limiter is lost | Considerations |
|---|---|---|
| Product catalog GET | May fail-open with local limits | Protect origin via other admission controls |
| Login/password reset | May need fail-closed / alternate brute-force defense | Security impact |
| Payment/withdrawal | Needs reliable controls | Financial fraud limits |
| Low-risk health check | Likely needs no Redis check | Avoid unnecessary dependencies |
| Expensive report | May reject/defer | Protect DB |
| Admin API | Strict policy | Permissions and auditing |

There is no single fail-open/fail-closed answer valid for all endpoints. Conduct a security review and maintain an **independent fallback limiter** for critical functionality.

### 24.4. Local Fallback Counters Are Not Fully Equivalent

A per-instance limiter caps each JVM, but 20 instances multiply the total limit. You must know whether a limit is local or cluster-wide.

---

## 25. Distributed Lock Loss: Never Rely on Cache as Absolute Authority

Suppose only one worker may run a job at a time:

~~~text
Worker A gets lock in Redis.
A starts long-running export.
Redis cluster loses all keys.
Worker B gets new lock.
A is still running.
~~~

Both A and B may execute the export or produce side effects.

### 25.1. TTL/Locks Do Not Automatically Halt Old Workers

A paused worker can wake up after lease expiration or cache failover. It has no automatic knowledge that all locks were lost.

### 25.2. Fencing Tokens

If a task modifies an important resource, issue a monotonically increasing generation token from a safe allocator and require **the destination applying side effects** to reject stale tokens:

~~~text
B obtains token 52.
Destination accepts writes only from token >= 52.

A still holds token 51.
A's later write -> rejected.
~~~

A generation token issued solely inside a Redis instance that just lost all data can reset or collide; it is not reliable fencing if monotonicity must hold across disasters.

### 25.3. Locks Differ from Idempotency

Even if only one worker runs at a time, a worker crashing after sending a payment but before ACKing can trigger a retry. You still need provider idempotency and reconciliation.

### 25.4. Design Choices

Do not use an ephemeral cache as the **sole source of write authority** for high-safety operations. Use database transactions/CAS, durable coordinators, fenced leases, or domain-specific unique constraints.

---

## 26. Idempotency Key Loss: Retries Can Cause Duplicate Writes

A checkout API uses:

~~~text
Idempotency-Key: checkout-9001
```

If "already processed `checkout-9001`" lives only in Redis, total loss can make a retry look like a brand-new request.

### 26.1. Dangerous Timeline

~~~text
T1: Request K succeeds in charging payment.
T2: Redis stores K=SUCCESS.
T3: Response to client is lost.
T4: Cache cluster loses all data.
T5: Client retries K.
T6: API sees K does not exist -> charges again.
~~~

Adding Redis replicas does not fix this if retention or failover policies can still lose the key.

### 26.2. Proper Protections

- Durable business request ledger in authoritative storage.
- Unique request ID/transaction constraints.
- Stable provider idempotency keys.
- Reading authoritative results before retrying.
- Atomicity between business updates and idempotency records whenever possible.
- Retention covering the full retry/callback/replay horizon.
- Reconciliation when outcomes are unknown.

### 26.3. Cache Can Still Speed Up Idempotency Lookups

You can cache completed request results for fast responses. However, on a cache miss, the API must **check the durable ledger** instead of immediately triggering a new side effect.

### 26.4. TTL Is Not a Simple Business Expiration

If provider callbacks can arrive 30 days later, a 24-hour cache TTL will not protect deduplication across the callback window. Never pick a single retention period without checking provider and business contracts.

---

## 27. Queues or Streams in Cache: Risk of Losing Work

An application may use Redis Streams, lists, or broker-like structures to hold jobs.

### 27.1. In-RAM Redis Lists

If a queue exists only in RAM without persistence or another durable source, restarts or total loss can wipe out unprocessed jobs.

### 27.2. Redis Streams

Redis Streams provide consumer groups and pending entries per Redis semantics; however, stream data durability still depends on persistence, replication, and topology—it does not automatically become a durable log like a dedicated broker with its own durability contract.

### 27.3. Pub/Sub

Redis Pub/Sub is not a durable work queue for offline subscribers in common deployments. Losing a subscriber or cluster can cause messages to be missed.

### 27.4. Job Acceptance Contract

If an HTTP API returns:

~~~text
202 Accepted
jobId=job-42
~~~

then callers need clarity on **how durably the job intent has been saved**, how to check its state/status, and when it will execute. Enqueuing only into RAM before returning 202 may be unsuitable if the business promises zero lost jobs.

### 27.5. Recovery

- If a durable job source exists: replay from checkpoints with idempotency.
- If RAM-only: lost jobs may be unrecoverable.
- If some jobs already produced side effects: reconcile to avoid duplicate processing.
- If consumers ACK before DB commit: risk of losing business work.
- If DB commits before ACK: risk of redelivery, requiring idempotency.

---

## 28. Security and Access Control When the Cache Is Wiped

A cache may store:

~~~text
permission:user-42 -> canView=TRUE
revokedToken:abc -> TRUE
acl:resource-17 -> [...]
```

### 28.1. Permission Caching

On a cache miss, verify against an appropriate authoritative ACL/policy source. Never default "missing permission data -> allow."

### 28.2. Revocation State

If denylist/revocation entries exist only in cache, cache loss can allow previously revoked tokens to be accepted again as long as their cryptographic signatures remain valid.

### 28.3. Failover Can Cause Stale-Positive Access

Even without total loss, a promoted replica might lack the latest invalidation, resurrecting revoked access. Thus, authorization cannot rely solely on asynchronous cache replication when the threat model demands immediate revocation.

### 28.4. Cleanup and PII

Warm-up must not restore policy-deleted profiles from old snapshots. Replay deletion events, tombstones, and consent states while enforcing retention rules.

### 28.5. Cache Keys Themselves Can Leak Information

Avoid placing raw emails, tokens, or sensitive fields directly into keys, logs, or metrics unless required. Cache disaster recovery logs must also avoid printing PII payloads.

---

## 29. Distinguishing Cache Loss from Stale Data After Failover

Two distinct scenarios:

### A. Total Loss

~~~text
Redis GET returns NIL for all keys.
App reloads from authoritative DB.
~~~

Main risk: cold misses and loss of non-regenerable state.

### B. Stale Replica Promoted

~~~text
Primary had version 12.
Replica had version 11.
Failover promotes replica.
Cache now returns version 11.
~~~

Main risk: data **exists, yet is outdated**. The API may not notice because it counts as a cache hit.

### 29.1. A Cache Hit Is Not Proof of Freshness

If version 11 is unacceptable after transaction version 12 committed and was ACKed to the client, a version-11 cache hit must be bypassed/invalidated or explicitly allowed as stale under contract.

### 29.2. Caching Source Version

A key can store `{value, sourceVersion, refreshedAt}`. However, you still need a verification check or source watermark to tell whether a cached version remains valid. Storing a version without ever comparing or invalidating it does not automatically detect staleness.

### 29.3. Correctness-Critical Reads

Checkout, permissions, and account balances may require authoritative reads/transactions. Never treat a cache response as the sole basis for allocating inventory or approving transactions when invariants require fresh data.

---

## 30. Multi-Region Caching: Lower Latency, More Divergence Points

Diagram:

~~~text
Region A: API A -> Redis A -> NoSQL source
Region B: API B -> Redis B -> NoSQL source/replica
```

### 30.1. Region-Local Caches Can Diverge

When A caches a new value, B may not see it immediately. TTL, invalidation, and CDC govern update lag by design.

### 30.2. Cross-Region Failover

If traffic shifts from A to B while Redis B is still cold, DB B/source can suffer a cold miss storm even though Redis A is still full.

### 30.3. Avoid Blindly Replicating Mutable Caches Across Regions

Replication can spread stale values or conflicts. If multiple regions write to the cache, you need conflict semantics, source versions, and ownership rules.

### 30.4. DR Drills Must Shift Real Traffic in Staging

Testing only a single Redis instance restart in the same AZ does not represent full region failover, DNS/routing TTLs, cold target-region caches, or cross-region origin capacity.

### 30.5. Data Residency

Warming from a source in another region can violate data residency rules or drive up egress costs. Recovery plans must respect access boundaries, regional policies, and bandwidth.

---

## 31. Restoring Cache from Backup: Benefits and Limits

### 31.1. Restoring Snapshots Can Shorten Warm-Up

If a cache holds millions of expensively computed keys, snapshots can restore partial state faster than querying the entire NoSQL source.

### 31.2. Snapshots Can Be Stale

A snapshot taken at 09:00 and restored at 10:00 may contain:

- Outdated prices.
- Users whose permissions were revoked.
- Deleted products.
- Expired or misaligned TTLs.
- Logged-out sessions.
- Expired reservations.
- Old key prefixes/schema versions.

### 31.3. Restoring Derived Caches Requires Validation

Options include:

- Restoring only safe namespaces.
- Using a new namespace generation.
- Clearing or migrating sensitive keys.
- Replaying invalidation/change logs from a checkpoint.
- Cross-checking `sourceVersion` when required.
- Letting TTLs bound staleness.

### 31.4. Having Backups Does Not Replace Restore Drills

Having a snapshot file does not prove you can restore within RTO, with enough CPU/RAM, matching encryption keys, and a compatible application decoder.

### 31.5. Cache Backups May Contain Personal Data

If backups hold PII or sessions, backup/restore pipelines must enforce the same access control, encryption, and retention policies as the underlying data sources.

---

## 32. Recovery Does Not Mean Refilling the Cache as Fast as Possible

A recovery controller can rely on signals:

~~~text
if DB p99 high:
    pause warm-up and reduce miss admission

if DB healthy and cache hit improving:
    slowly increase warm-up concurrency

if Redis evictions high:
    stop bulk loading; revisit memory sizing

if source replica lag high:
    avoid loading from stale replica when correctness requires fresh
```

### 32.1. Headroom

Reserve part of origin capacity for business writes, recovery/repair, and critical user-facing reads.

### 32.2. Prioritize Actually Hot Keys

Use historical request counts, sampling, existing access logs/metrics, or precomputed hot sets. Avoid scanning the entire source just to discover every key.

### 32.3. Batched Warm-Up

Batch sizes and concurrency must be bounded. Oversized batches trigger network bursts or memory pressure.

### 32.4. Stop on Error Signals

Pause warm-up when:
- The DB throttles requests.
- Redis memory evictions climb.
- API p99 breaches SLO.
- Retry amplification rises.
- Replication/repair lag climbs.
- A partition or key turns into a hotspot.

### 32.5. Do Not Warm Sensitive Data by Default

Namespaces holding revocation or security state require authoritative handling—never bulk-fill them from old snapshots.

---

## 33. TTL, LRU/LFU Eviction, and Cache Memory Exhaustion

### 33.1. TTL

Keys expire based on elapsed time, regardless of available memory.

### 33.2. Eviction

Under memory pressure, Redis or caching libraries may evict keys using policies such as LRU/LFU/TTL-aware, or reject writes, depending on configuration.

### 33.3. Eviction Policies Affect Workloads

When the cache is full:

- Hot keys may survive if the policy fits the access pattern.
- New keys may be rejected or trigger eviction.
- Refilling can cause constant **churn**: loading key A evicts B, requesting B reloads B and evicts A.

### 33.4. Do Not Use `noeviction` as a Default Correctness Fix

If `noeviction` causes cache writes to be rejected, the app must know whether the write is an optional cache fill or a durable business operation. Never fail a business call just because a best-effort cache fill failed when the source succeeded, yet never swallow errors if the cache is the sole store.

### 33.5. Provision Memory Headroom

Memory is needed for keys, values, allocator fragmentation, replication buffers, persistence rewrites, connections, command buffers, and workload spikes. Never multiply JSON payload size by key count and assume that equals peak RSS.

---

## 34. Cache Key Design Affects the Recovery Path

A key should generally specify:

~~~text
app:env:tenant:entity:identifier:schemaVersion
```

Example:

~~~text
shop:prod:tenant-7:product:prd-42:v3
```

### 34.1. Key Versioning

When changing payload schemas, use a new key namespace/version so older app instances do not mis-decode entries.

### 34.2. Tenant Isolation

Never share `product:42` across tenants if `42` is only unique per tenant. Losing and refilling the cache must never mix tenant data.

### 34.3. Exclude Secrets

Avoid raw access tokens or email addresses in keys when hashed or opaque identifiers work instead.

### 34.4. Key Cardinality

Keys parameterized by request ID or fine-grained timestamps can create millions of rarely reused entries, evicting hot keys. Warm-up plans should target useful keys rather than blindly copying an entire namespace.

### 34.5. Schema Migration and Fallback

If v2 and v3 apps run concurrently, versioned keys isolate serializers, but each version incurs separate cold misses. Account for memory and origin load during rolling deployments.

---

## 35. Keep the Origin Database Healthy While the Cache Recovers

A minimal architecture:

~~~text
User traffic -> API admission
                  |
                  v
             cache GET
              /     \
           hit       miss
           |          |
         return    origin gate
                      |
               +------+------+
               |             |
             permit        reject
               |             |
             DB read       503/429
               |
            cache fill
               |
             return
~~~

### 35.1. Place the Origin Gate Before the Query

Put the semaphore/bulkhead directly in front of the DB call—not after allocating thousands of futures/subscriptions.

### 35.2. Per-Key Single-Flight Before or Inside the Origin Gate

Prevents the same key from consuming multiple origin permits within one process.

### 35.3. Deadlines

If a request has already spent 400 ms out of a 500 ms HTTP deadline, starting a 300 ms DB read may accomplish nothing. Do not send expired requests to the origin solely to fill the cache.

### 35.4. Cache Circuit Breaker

When the cache is unavailable, briefly halting cache calls in a controlled manner reduces timeout overhead. Still, the DB fallback must enforce its own limiter.

### 35.5. DB Circuit Breaker and Fallback

When the source is overloaded, do not blindly redirect all reads onto a weaker secondary and knock over the remaining region. Any fallback must have adequate capacity and an explicit consistency contract.

---

## 36. Metrics: Monitor Both Cache and Origin Together

| Group | Metric | Why it matters |
|---|---|---|
| Cache availability | Node health, failover events | Know whether cache endpoints are up |
| Cache hit/miss | Hit ratio by namespace, tenant, endpoint | Measure cold start |
| Cache payload | Key count, memory, bytes/key | Estimate warm-up footprint |
| Cache eviction | Evictions, expirations | Distinguish memory shortage from TTL |
| Replication | Replica lag, sync status | Estimate promotion risk |
| Persistence | Last snapshot, AOF fsync latency/failures | Durability/recovery |
| Failover | Primary changes, routing redirects | Identify topology incidents |
| Origin | Reads/s, writes/s, per-shard load | Protect the database |
| Origin latency | p95/p99, connection wait | Detect overload from cold misses |
| Stampede | Concurrent loads/key, coalescing ratio | Detect hot-key herds |
| Admission | Accepted/rejected/bulkhead utilization | Confirm load shedding works |
| Retry | Attempts per logical request | Detect amplification |
| Warm-up | Keys/s, success, remaining hot set | Track progress |
| Staleness | Version mismatch, stale reads | Look beyond hit rate alone |
| Business | Double charges, duplicate orders, invalid auth | Catch critical state loss |
| Sessions | Authentication errors, forced logout rate | User impact |
| Security | Rate-limit bypasses, revocation misses | Impact of lost cache state |
| Recovery | Time to stable p99/hit-rate | Actual RTO |

### 36.1. Never Rely on Hit Ratio Alone

A cache may show a 95% overall hit rate while all 5% of misses hammer one hot shard into overload. Watch **per-key/per-shard origin load** and p99 latency.

### 36.2. Misses vs. Intentional Bypasses

When a circuit breaker bypasses Redis, the app stops calling cache GET; cache miss metrics derived from Redis responses no longer capture total origin demand. Track `cache_bypass_total` and `origin_read_attempts_total`.

### 36.3. Successful Warm-Up Alongside High Evictions

If warming loads 100,000 keys/s while evictions climb at the same pace, the hit rate may never improve. Monitor memory pressure and working-set size.

### 36.4. Critical SLOs

A green cache dashboard while the Redis primary looks healthy is meaningless if checkout double-charges customers due to a lost ledger. **Business correctness must be measured independently.**

---

## 37. Matrix of Cache Loss Scenarios

| ID | Scenario | Data potentially lost | What to verify |
|---|---|---|---|
| F01 | Restart one derived-only cache node | Local entries | Proper read fallback, zero source data loss |
| F02 | Primary failover before writes reach replica | Recent cache writes | Stale/miss behavior matches contract |
| F03 | Full cluster empty | All derived keys | DB survives cold misses |
| F04 | Full cluster empty at peak traffic | Hot keys | Admission/coalescing engaged |
| F05 | RDB restores stale snapshot | Post-snapshot entries | Staleness and invalidations handled properly |
| F06 | Corrupted AOF in test | Unpersisted entries | Restore plan/RPO evidence |
| F07 | Cache unavailable for 10 minutes | Cache service | Graceful degradation |
| F08 | L1 still warm, L2 wiped | L1 may be stale | Namespace versioning/invalidation |
| F09 | Session-only Redis lost | Active sessions | Auth re-login impact/SLO |
| F10 | Rate-limit keys lost | Counters | Security fallback works |
| F11 | Revocation keys lost | Revocation data | Invalid tokens remain rejected |
| F12 | Lock keys lost | Ownership metadata | Stale worker causes no side effects |
| F13 | Idempotency keys lost | Dedup metadata | No double charges/orders |
| F14 | Write-behind buffer lost | Unflushed writes | RPO or durable replay |
| F15 | Redis-only job queue lost | Pending jobs | Reconciliation/job recovery |
| F16 | Cache recovers while DB stays slow | Origin capacity | Warm-up throttling |
| F17 | Hot key expires under heavy concurrency | Cache entry | Single-flight/coalescing |
| F18 | Continuous cache evictions | Hot working set | Memory sizing / anti-churn |
| F19 | Out-of-order invalidations after failover | Version freshness | No stale overwrites |
| F20 | Cross-region traffic shift | Region B cold cache | DR admission/latency |
| F21 | Backup restores deleted PII | Old keys | Deletion security invariant |
| F22 | Cache response timeout after write | Unknown outcome | Stable ID/reconciliation |
| F23 | Schema version changes during restore | Serialized payload | Versioned keys/decoder |
| F24 | Client retries GET after cache failure | Extra attempts | Retry budget |
| F25 | All app JVM local caches restart | L1 cache entries | Origin surge prevention |
| F26 | CDN/L1 + Redis L2 fail together | Multiple cache tiers | Origin capacity across tiers |
| F27 | Cache warmed from stale read replica | Old values | Source/version validation |
| F28 | Warm-up tool scans all records | Source I/O pressure | Pause/recovery SLO |
| F29 | Restored backup contains expired TTL keys | Old cache state | Correct expiry handling |
| F30 | Network partition splits cache cluster | Inconsistent routing | No unsafe writes/authority |

Not every test should run in production. Destructive fault injections like `FLUSHALL`, network partitions, and disk corruption **must run only in approved environments**.

---

## 38. Writing Scenario F03: Total Cache Loss While DB Survives

### Setup

~~~text
3 Java API instances.
1 derived Redis cache cluster.
Intact NoSQL source.
Product read workload 2,000 logical req/s.
Pre-failure cache hit ratio: 95%.
~~~

### Steps

1. Measure baseline origin requests/s and API p99.
2. Induce controlled full cache loss in the test environment.
3. Verify cache miss/bypass counters rise.
4. Verify origin limiter and fast rejection.
5. Verify hot-key single-flight behavior.
6. Restore the cache cluster endpoint.
7. Warm in waves within the DB capacity budget.
8. Monitor hit ratio, queue waits, retries, and evictions.
9. Compare sampled keys against the authoritative source.
10. Return traffic to normal once SLOs recover.

### Oracle

- Zero lost Product records in the source.
- Zero cross-tenant leaks or stale values beyond policy.
- Origin QPS/in-flight stays within expected bounds.
- No unbounded queues or OOMs.
- Rejected requests produce typed outcomes.
- Recovery finishes within target RTO.
- Warm-up does not trigger a secondary DB outage.

### Insufficient Pass Criteria

Merely seeing "Redis ping PONG" and "API server still up" does not prove successful recovery.

---

## 39. Writing Scenario F02: Failover Loses Latest Cache Write

### Setup

~~~text
A: cache primary
B: cache replica
Source DB: authoritative Product version 12
Cache on A: version 12
B temporarily: version 11
~~~

### Steps

1. Introduce controlled replication lag in staging.
2. Update source and cache per policy.
3. Fail primary A before B receives the cache update.
4. Promote B per engine protocol.
5. Client reads cache from B.
6. Compare cached value/version against source.
7. Test invalidation/fallback protocol.
8. Measure time to resolve stale state.

### Oracle

- If policy permits staleness for X seconds, the test measures actual duration.
- If policy forbids staleness, critical read paths bypass cache or verify the source.
- Cached version 11 never overwrites source version 12.
- Client drivers handle topology refresh/redirects cleanly.
- Writes acknowledged under the business contract are never re-interpreted solely from cache.

---

## 40. Writing Scenario F13: Idempotency Cache Loss

### Setup

~~~text
Payment provider chargeId=P123 was successful.
Order source has orderId=O99.
Redis idempotency key K=checkout-99.
~~~

### Steps

1. Client submits checkout K.
2. Wait until the provider records the charge per contract.
3. Simulate lost response.
4. Wipe the entire **test cache**.
5. Retry with the same K.
6. Reconcile against the authoritative transaction ledger.
7. Check provider charge count and order records.
8. Inspect status returned to the client.

### Oracle

- At most one charge for the same business intent per provider contract.
- At most one confirmed Order per invariant.
- If outcome is unclear, system preserves `UNKNOWN/PENDING` and reconciles.
- Never generate a new ID simply because Redis lost the key.

### Key Takeaway

A lost Redis cache **must never erase proof** of completed business operations when that proof prevents double-charging.

---

## 41. Writing Scenario F12: Lock Lost While Stale Worker Continues Running

### Setup

~~~text
Worker A obtains job lock, ownerGeneration=41.
Cache cluster loses lock keys.
Worker B starts same job, generation=42 from safe authority.
Worker A resumes after a pause.
~~~

### Oracle

- Destination rejects writes with generation 41 once 42 holds authority.
- Job output is not overwritten by the stale worker.
- External side effects remain guarded against duplicates via idempotency.
- Audit logs clearly distinguish both workers.

### Testing Trap

If the generation counter itself lived in the wiped Redis cluster, it could reset to 1. Tests must verify tokens are issued by an authority guaranteeing monotonic ordering **across disasters**.

---

## 42. Writing Scenario F21: Old Snapshot Restores Deleted Data

### Setup

~~~text
T0: Cache snapshot includes user profile P.
T1: User data is deleted per policy.
T2: Cache cluster is lost.
T3: Snapshot T0 is restored.
~~~

### Oracle

- Data P must never be served again in violation of policy.
- Cache removes or ignores invalid entries.
- Revalidation workflow checks source/deletion logs/consent state.
- Backup/restore access is audited.
- Revoked permissions or logged-out tokens are never resurrected.

### Lesson

**A technically successful restore can still be a compliance failure** if an old snapshot contradicts current deletions or revocations.

---

## 43. Cold-Start Capacity Exercise with Little's Law

Suppose:

~~~text
Traffic:            6,000 reads/s
Cache hit normal:   95%
DB read time mean:  30 ms
Cold read mean:     150 ms under load
~~~

### 43.1. Baseline Origin Load

\[
Q_{DB}=6000(1-0.95)=300\text{ reads/s}.
\]

Average in-flight origin requests in steady state:

\[
L=300\times0.03=9.
\]

### 43.2. Cache Lost, Assuming DB Can Still Complete 6,000/s

When mean response time rises to 150 ms:

\[
L=6000\times0.15=900.
\]

However, the assumption **"the DB can still complete 6,000 reads/s" may be false**. If true capacity is only 800/s, an offered load of 6,000/s drives unbounded backlog growth; do not apply steady-state formulas assuming demand automatically equals achievable throughput.

### 43.3. Budgeting Is Required

If the origin sustainably handles 800/s, you must:

- Admit only a fraction of traffic.
- Serve stale-safe responses/fallbacks where permitted.
- Reject/defer the remainder.
- Use single-flight to collapse hot-key origin reads.
- Warm gradually using spare database headroom.
- Prevent immediate retries across all 5,200/s rejected requests.

### 43.4. Do Not Equate `DB max connections` with Throughput

Connection count is only one resource. Throughput also depends on CPU, I/O, indexes, quorums, hot partitions, and per-request cost.

---

## 44. Runbook for Total Cache Cluster Loss

### Phase 1 — Confirm Incident Type

- Is the cache endpoint unreachable, or were all keys actually wiped?
- Is the cluster currently failing over?
- Do L1 caches still hold data?
- Are cache persistence, replicas, or backups available?
- Which namespaces hold derived state vs. business state?
- Are there signs of deletion, corruption, or a security incident?

### Phase 2 — Protect the Source Database Immediately

- Throttle or disable warm-up jobs.
- Cap origin reads/s and in-flight requests.
- Prioritize authentication, checkout, and critical reads per policy.
- Defer analytics, reporting, and exports.
- Cut retries and enforce jitter/deadlines.
- Check origin per-shard capacity.
- Avoid unbounded queues.

### Phase 3 — Assess Loss of Non-Regenerable Data

Check:

~~~text
sessions
idempotency ledger
rate limiting
revocation
locks/leases
pending jobs
write-behind buffers
temporary upload state
outbox/callback cursors
```

If these namespaces hold unique state, declare a correctness/security incident rather than merely running a product refill script.

### Phase 4 — Restore Cache Infrastructure

- Use official engine failover/restore procedures.
- Verify topology, routing, auth/TLS, and DNS/driver discovery.
- Verify memory/headroom, persistence, and replication.
- Never manually perform destructive operations on backups/AOF just to "start faster."
- Do not route apps to instances that have not met safety checks.

### Phase 5 — Decide Between Restore and Rebuild

**Restore** when state is valuable, snapshots are valid, and reconciliation is feasible.

**Rebuild from source** when the source is durable, the cache is strictly derived, and a restore would be too stale or not worth the risk.

**Manual reconciliation** when business state or callbacks have ambiguous outcomes.

### Phase 6 — Budgeted Warm-Up

- Target hot keys.
- Bounded batch sizes and concurrency.
- TTL jitter.
- Version validation.
- Per-tenant fairness.
- Pause when DB p99 or throttling degrades.
- Monitor cache hit ratio and evictions.

### Phase 7 — Ramp Traffic Gradually

- Incrementally open read traffic.
- Protect critical write capacity.
- Measure errors, origin QPS, queue waits, and p99.
- Check invalidations and near-cache freshness.
- Do not close the incident while cache ping succeeds if the API is still timing out.

### Phase 8 — Reconcile Business Correctness

- Any duplicate payments/orders?
- Session/login impact?
- Rate-limit/security failures?
- Stale lock owners?
- Lost queue jobs?
- Resurrected PII?
- Source/cache version mismatches?
- Outbox/CDC lag?

### Phase 9 — Post-Incident Follow-Up

Document timeline, configuration, failure domains, actual RPO/RTO, peak origin amplification, warm-up duration, lost critical state, required architectural changes, and new tests to add.

**Never proactively run `FLUSHALL`, destroy replicas, or delete snapshots in production to "test recovery" without formal procedures and approval.**

---

## 45. Common Misconceptions

| Misconception | Why it is wrong | How to handle it |
|---|---|---|
| "Cache loss doesn't matter because we always have the DB." | Origin may not survive 100% cold misses | Capacity model + admission |
| "A 99% cache hit rate makes us safer." | Cold amplification can hit 100× | DR load testing |
| "A 1-day TTL guarantees keys live 1 day." | Eviction/crashes still remove them earlier | Understand expiry vs durability |
| "Redis with replicas means every ACK is durable." | Replication can be async | Pick proper RPO/contract |
| "Sentinel provides synchronous consensus." | Failover doesn't change write semantics | Evaluate replication windows |
| "Redis WAIT guarantees writes survive any failover." | Not a general durable consensus commit | Don't store sole business state |
| "AOF everysec loses at most 1 second in every failure." | Crash/storage/network modes vary | Verify failure model |
| "RDB backs up every latest write." | Snapshots reflect older checkpoints | RPO and restore drills |
| "Managed caches automatically include full DR." | Tiers and configs differ | Verify service contract |
| "Memcached is as durable as a DB." | Typically ephemeral | Store derived values only |
| "Caffeine local caches are replicated." | Each JVM holds independent state | L1 invalidation strategy |
| "If Redis L2 is lost, L1 must still be right." | Invalidations may have been missed | Version/epoch/freshness |
| "Write-through is atomic across DB+cache." | Independent systems have failure windows | Transactions/outbox/invalidation |
| "Write-behind ACK guarantees DB durability." | Unflushed buffers can be lost | Durable log/source |
| "A cache GET miss means the record doesn't exist." | Cache error/TTL/eviction | Read authoritative source |
| "Negative caching every 404/timeout is good." | Timeouts are not not-found | Typed classification |
| "Local single-flight protects the entire cluster." | Each JVM still loads once | Per-key/global budget |
| "TTL jitter fixes full cache outages." | All keys vanish together | Admission + warm-up |
| "Faster warm-up is always better." | Can crash origin and trigger eviction churn | Throttle by p99 |
| "Stale cache data is always acceptable." | Auth/money/inventory have strict invariants | Policies per data class |
| "Cache lock TTL guarantees exclusive writes." | Stale workers can keep running | Fencing + business idempotency |
| "If rate limiter fails, let everything through." | Opens the door to abuse | Per-endpoint fallbacks |
| "Losing session cache only slows logins." | Can trigger mass logouts | Session RPO/UX plan |
| "Redis alone is enough for idempotency keys." | Cache loss enables duplicate side effects | Durable ledger |
| "Every Redis stream is a durable broker." | Persistence/replication still govern guarantees | Review message contract |
| "Restoring an old snapshot is always good." | Can resurrect stale data or deleted PII | Validate/reconcile |
| "Healthy cache means the incident is over." | Origin/business anomalies may remain | End-to-end SLO + correctness |
| "Switching regions gives you a warm cache." | Target region may be cold | DR capacity plan |
| "Just increase the connection pool." | Hot shards/CPU/IOPS still cap throughput | Bounded load + data model |
| "3 retries always help recovery." | Retry amplification during weak origin state | Budgets/backoff/jitter |

---

## 46. Exercise 1: Classifying Keys After Total Loss

A Redis cluster holds:

~~~text
product:42                  -> product detail from MongoDB
session:user-99             -> logged-in session
ratelimit:ip-10             -> login attempt count
revoked:token-123           -> token revoked
lock:invoice-runner         -> exclusive job lock
idempotency:checkout-9001   -> dedup result
queue:send-receipts         -> pending jobs
recommendations:tenant-7    -> derived expensive computation
```

Answer:

1. Which keys are **derived** data, and which may be **authoritative state**?
2. Which keys can be automatically rebuilt from the database?
3. Which keys carry security implications?
4. Which keys require a durable request ledger?
5. Which keys require fencing tokens outside the cache?
6. If the queue is lost, can jobs be recovered from source events?
7. Which endpoints should fail-open vs. fail-closed?
8. Design a per-namespace RPO/RTO table.

---

## 47. Exercise 2: Calculating Source Load Amplification

Given:

~~~text
API GET traffic: 12,000 requests/s
Cache hit ratio: 98%
Origin sustainable capacity under SLO: 1,200 reads/s
```

1. Calculate normal origin reads/s.
2. Calculate origin reads/s immediately when cache hit drops to 0%.
3. Calculate the amplification factor.
4. Without single-flight/admission control, by how much do reads/s exceed capacity?
5. If 70% of traffic queries 50 hot keys, how much can single-flight help?
6. Why is a global origin reads/s cap still necessary?
7. Draft a recovery plan that keeps p99 within the given capacity limit.

**Hint:** baseline \(12\,000\times0.02=240\) reads/s. Cold demand is 12,000/s, which is **50×** baseline and 10× origin capacity.

---

## 48. Exercise 3: RDB, AOF, and Failover

A Redis deployment has:

~~~text
RDB snapshot on configured intervals.
AOF appendfsync everysec.
Primary A, replica B.
Async replication.
```

1. What data can be missing when restoring an RDB snapshot?
2. What loss window does AOF help narrow?
3. Can strict RPO=0 be promised?
4. If A ACKs a write before B receives it and B is promoted, what can happen?
5. What does `WAIT` help with, and what does it fail to guarantee?
6. If A, B, and backups sit in the same failure domain, what is the risk?
7. If the cache only stores product details, does it need database-grade persistence?
8. How does your answer change if the cache holds job queues and session state?

---

## 49. Exercise 4: Cache-Aside and Stale Races

Given timeline:

~~~text
R reads Product version 5 from source.
W commits Product version 6.
W invalidates cache.
R caches version 5 after invalidation.
```

1. Why is invalidating after DB commit insufficient?
2. Does a short TTL immediately satisfy strict freshness requirements?
3. Design a version-aware cache value.
4. Where is atomic compare-and-set needed on the cache side?
5. If an invalidation event is lost during failover, how do you recover?
6. For a product display name, might 30 seconds of staleness be acceptable?
7. For a current price used to finalize payment, how must the policy differ?

---

## 50. Exercise 5: Building an Origin-Protecting Java Service

Building on the `ProductService` example, add:

1. Cache get/put latency metrics.
2. A cache circuit breaker to fail fast during Redis outages.
3. Local per-key single-flight coalescing.
4. Per-tenant origin permits.
5. Deadline propagation.
6. Bounded retries for transient origin failures.
7. Short-TTL negative caching.
8. Cache entries carrying `sourceVersion`.
9. Source failure propagation instead of mapping errors to not-found.
10. A test simulating a cache outage under 1,000 concurrent reads of one hot key.
11. A test verifying `finally` releases permits even when the source throws.
12. A test where the source DB returns old/new versions during invalidation.

Note: operations modifying business state must rely on the **authoritative source**, never on ProductCache.

---

## 51. Exercise 6: Designing a DR Drill for Full Cache Loss

A system has:

~~~text
20 app instances
1 Redis Cluster
MongoDB sharded source
3 regions of user traffic
Cache hit ratio=96%
Login sessions also in Redis
Inventory checkout is critical
Hourly analytics export
```

Requirements:

- Classify Redis namespaces.
- Calculate cold miss amplification.
- Determine per-shard origin capacity.
- Set per-tenant/global admission limits.
- Prioritize inventory writes.
- Model a login storm after session loss.
- Define fallbacks for analytics/recommendations.
- Design a hot-key warm-up method.
- Document Redis topology/persistence/restore plans.
- Define p95/p99, retries, DB throttling, and cache eviction metrics.
- Validate recovery completion using business correctness.
- Document timeline/runbook/postmortem.

Never destroy cache data in production without formal approval.

---

## 52. Exercise 7: Testing Distributed Locks and Payment Retries

A worker uses a Redis lock to execute payment settlement:

~~~text
A gets lock.
A calls provider and payment is captured.
Redis loses lock key.
B gets lock and calls provider.
A resumes.
```

Design:

1. How should fencing tokens be issued so they do not reset across a Redis disaster?
2. How should provider idempotency keys be preserved?
3. Where should the durable ledger record payment outcomes?
4. If the provider times out after capture, what is the recorded outcome?
5. If A and B both trigger callbacks, how do you prevent double settlement?
6. If the job queue is lost along with Redis, is there a recovery source?
7. What tests prove side effects are never duplicated?
8. When is manual reconciliation needed?

---

## 53. Exercise 8: Comparing Restore vs. Rebuild

A Redis snapshot was taken 30 minutes before failure. During those 30 minutes:

~~~text
Product price changed.
100 accounts logged out.
50 tokens were revoked.
20,000 new product cache entries were created.
A batch of recommendation scores was recomputed.
```

1. Which namespaces are safe to restore verbatim?
2. Which namespaces must be revalidated against the source?
3. Upon restore, which TTL keys might already be expired?
4. How do you avoid restoring revoked authorization state against policy?
5. If a CDC invalidation log exists, which checkpoint should you use?
6. If the cache is solely a derived product cache, what advantages does rebuilding offer?
7. If the origin is recovering from DR, how should warm-up be throttled?

---

## 54. Checklist Before Treating a Cache as Failure-Resilient

- [ ] Every cache namespace is classified as derived vs. authoritative.
- [ ] The authoritative source for every field/key is identified.
- [ ] RPO/RTO are defined per failure model rather than inferred from replica counts.
- [ ] TTL, eviction, persistence, replication, and failover are clearly distinguished.
- [ ] Redis RDB/AOF/fsync settings have an owner and runbook.
- [ ] Backups/restores are rehearsed with failure-domain separation.
- [ ] Potential loss of ACKed cache writes under replica lag is accounted for.
- [ ] Redis `WAIT` is not treated as a general durable consensus guarantee.
- [ ] Write-behind uses a durable log or an explicitly accepted RPO.
- [ ] Session/login loss has an operational plan.
- [ ] Idempotency/payment ledgers do not rely solely on ephemeral cache.
- [ ] Security revocation and rate limiting have fail-safe policies.
- [ ] Distributed locks use fencing for critical side effects.
- [ ] Cache-backed queues define explicit persistence and replay semantics.
- [ ] Near-cache L1 defines invalidation/epoch and staleness policies.
- [ ] Cache-aside fills cannot overwrite newer source versions.
- [ ] Missing keys are distinguished from cache errors and source not-found results.
- [ ] Origin capacity is sized using cache hit ratio models.
- [ ] Global, per-tenant, and per-shard origin admission limits exist.
- [ ] Single-flight, TTL jitter, and bounded retries are implemented.
- [ ] Warm-up stays within headroom and can be paused.
- [ ] Critical business writes take priority over warm-up reads.
- [ ] SLOs track p99/goodput, not merely Redis ping.
- [ ] Metrics cover evictions, replica lag, persistence, and origin load.
- [ ] Restores never resurrect deleted data or PII.
- [ ] DR drills include full-cluster cold starts, failover, and cross-region traffic shifts.
- [ ] Incidents close only after business correctness reconciliation.

---

## 55. Summary

**Cache durability and failover cannot be evaluated merely by counting replicas or checking whether AOF is enabled.** You must examine whether the cache holds **regenerable copies** or **unique business-critical state**, and whether the system remains safe if the cache vanishes completely.

Core takeaways:

1. **Derived data can be lost without losing source records**, yet it can still severely overload APIs and the NoSQL database.
2. **TTL/eviction, persistence, replication, failover, and backups are distinct mechanisms**. Never infer one mechanism's guarantees from another.
3. **Redis primary–replica setups typically replicate asynchronously**; a write ACKed on the primary may not exist on the promoted replica.
4. **RDB/AOF aid recovery within their configured bounds**, but do not deliver absolute durability across all failure modes or replace transactions and business ledgers.
5. **Total cache loss drops hit ratios near 0**, pushing traffic to the origin; at a 98% hit ratio, initial origin load can jump roughly **50×** under a simple model.
6. **Origin protection is mandatory**: admission control, bounded concurrency, single-flight, TTL jitter, retry budgets, and load shedding.
7. **Warm-up must be budgeted** and prioritize hot keys; loading every key immediately can trigger a second database outage.
8. **Losing sessions, idempotency, revocations, locks, or queues is not an "ordinary cache miss."** That state requires authoritative/durable stores, security policies, and reconciliation.
9. **Restores can resurrect stale data**; validate versions, invalidations, TTLs, and deletion/PII contracts.
10. **Recovery is complete only when both availability and correctness are restored**, not simply when Redis responds `PONG`.

**Key sentence to remember: "A cache should make your system faster while it is up, never silently become the sole guardian of system correctness. Design so that losing the entire cache still leaves you knowing which data survives, which source can absorb the load, who holds write authority, and how to recover without introducing new business errors."**
