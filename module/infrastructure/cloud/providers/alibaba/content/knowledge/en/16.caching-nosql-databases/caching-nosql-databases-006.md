# Cache Failover, Persistence, and Data Durability Limits on Alibaba Cloud

> **Chapter:** Caching and NoSQL Databases  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud with VPC, ECS/ACK/SAE, RDS, OSS, Redis-compatible cache, observability, and cost control. This lesson focuses on **failover when cache nodes fail**, **persistence mechanisms**, and **data durability limits**.

## 1. The Real-World Problem: Cache Works Fine, Yet Newly Written Data Vanishes

An order system runs Spring Boot, Alibaba Cloud RDS for MySQL, and a **Tair/Redis-compatible managed cache**:

- RDS stores **orders, payments, and inventory**.
- The cache stores product listings, login sessions, rate-limit counters, and expensive query results.
- A primary cache node fails and is replaced; the replica is promoted to primary.
- The API resumes accessing the cache within seconds or longer depending on architecture/service.
- However, some keys written right before the failure are gone.
- Someone asks: "High availability and backups were enabled—why did we lose data?"

The critical answer: **availability does not equal durability**.

- **High availability (HA)** strives to maintain or restore service availability.
- **Replication** copies state to another node, often **asynchronously**.
- **Persistence** flushes in-memory state to storage on specific mechanisms and schedules.
- **Backup/restore** captures recoverable data images, typically with lag and separate restore workflows.
- **Business durability** demands never losing or duplicating confirmed transactions; in most designs, this requires durable storage systems and proper protocols—not cache alone.

**Learning outcomes:** After this lesson, you can:

1. Distinguish primary/replica, failover, cache miss, RPO, RTO, and potential loss of acknowledged writes.
2. Explain RDB snapshots, AOF, fsync, replication, backup, and restore in the Redis-compatible ecosystem.
3. Understand managed Tair/Redis limits on Alibaba Cloud: topology, version, edition, Region, persistence configs, and SLAs must be verified.
4. Classify which data can reside solely in cache vs. which data requires a durable source of truth.
5. Design Spring Boot cache-aside, TTL, invalidation, retries, timeouts, and safe RDS fallbacks.
6. Diagnose cache failover, replica lag, evictions, stale cache, and cache stampedes.
7. Design a lab testing **availability and data-loss windows** using synthetic sequential writes.
8. Coordinate security, observability, HA/DR, cost caps, and rollback procedures.

**Product boundaries:** Alibaba Cloud offers multiple cache/NoSQL lines, including **Tair** and Redis-compatible editions with distinct architectures/engines. Persistence features, RDB/AOF, backups, read replicas, multi-zone, failover, endpoints, command ACLs, read-only access, and actual durability **vary across editions, versions, and Regions**. Redis command examples here illustrate compatible engine semantics; never assume every command/setting is exposed on managed instances.

## 2. Six Concepts Often Conflated

| Concept | Question | Does Not Guarantee |
| --- | --- | --- |
| **Cache hit** | Is the key present for fast reading? | Whether the value is latest/business-accurate |
| **Replication** | Is a copy of state kept on another node? | Every ACKed write already reached the replica |
| **Failover** | Does another node take over when primary fails? | Zero byte loss or zero downtime |
| **Persistence** | When is state written to disk/durable media? | Every single ACKed write is durable |
| **Backup** | Is there a point-in-time image to restore from? | Instant recovery or RPO=0 |
| **Disaster recovery** | What recovers if an AZ/Region suffers a disaster? | Zero data loss or unchanged endpoints |

### 2.1. Availability and Durability Measure Different Things

- Availability: percentage of time defined operations succeed per SLO.
- Durability: preservation of data across process/node/disk/AZ/Region faults, measured from **when success was acknowledged**.
- Consistency/freshness: whether reads match the latest business state.
- Latency: response speed under normal conditions and during switchovers.
- RTO: elapsed time from failure until service recovers to defined criteria.
- RPO: maximum acceptable data loss window measured backward from recovery point.

A system can fail over very fast while losing the last few writes; or hold recent backups that take hours to restore.

### 2.2. Defining "Write Succeeded"

When a client receives `OK` from Redis `SET key value`, the node processed the command per its active semantics. It **does not automatically prove**:

- A replica received the update.
- A replica wrote it to persistence.
- The primary `fsync`ed it to storage media.
- The latest backup includes the key.
- A DR Region received the change.
- Any related RDS transaction committed.

To assess durability, always identify the exact **acknowledgement boundary** and **failure mode**.

## 3. Architectural Overview: Spring Boot, RDS, and Managed Cache

```mermaid
flowchart LR
    Client["Client"] --> API["Spring Boot API\nECS / ACK / SAE"]
    API --> RDS[("RDS: source of truth\norders/products")]
    API --> EP["Managed cache endpoint"]
    EP --> Primary["Primary / write node"]
    Primary -. "Potentially async replication" .-> Replica["Replica / standby"]
    Primary -. "Persistence if supported/enabled" .-> Disk["Durable medium / snapshots"]
    Replica -. "Edition-specific mechanism" .-> Disk
    CacheBackup["Managed backups\nwhen supported"] -. "Restore path" .-> EP
    API -. "Metrics/traces" .-> Obs["CloudMonitor / SLS / ARMS"]
    Primary -. "Cache metrics" .-> Obs
```

This diagram is a **conceptual model**—not a claim that every Tair edition has one primary, one replica, one disk, or one URL as drawn. Sharded clusters run multiple primaries for hash slots; proxies/endpoints and backups vary by service.

### 3.1. Foundational Architectural Rule

A simple yet effective rule:

> If wiping the cache prevents recovering business correctness from another system, the cache is holding **canonical data**, not merely a cache.

In most commercial applications:

- **RDS** holds orders, payment ledgers, inventory truth, and idempotency records.
- **OSS** holds receipts or long-term objects.
- **Tair/Redis** accelerates reads and manages transient data or distributed state with explicit risk tolerance.
- **Message queues/outboxes** hold events needing reliable redelivery.
- Never equate "stored in Redis with HA enabled" to an RDS transactional commit.

## 4. Cache Roles and Data Classification by Durability

| Data Type | Acceptable to Lose on Failover? | Recovery Source | Recommendation |
| --- | --- | --- | --- |
| Product page cache | Yes, if recomputable | RDS/OSS | TTL + cache-aside + fallback |
| Dashboard query results | Yes, if rebuildable | RDS/warehouse | TTL + stampede control |
| Temporary sessions | Depends on UX/security | Identity/session store | Assess logout/auth impact; don't assume harmless |
| Rate-limit counters | Losing them may permit quota bypass | Not always available | Define fail-open/fail-closed by risk |
| Shopping cart | Usually shouldn't drop if promised to persist | RDS/durable document store | Redis is working cache only |
| Available inventory | No | RDS ledger/transaction | Never use cache for final decision |
| Payment state | No | RDS/payment provider | Transactions + idempotency |
| OTP/one-time tokens | Loss/reset can pose security risks | Security workflow | Design expiry/reissue/fail policy |
| Distributed locks | Loss can cause concurrent execution | Lock protocol + fencing/DB | Never treat cache locks as absolute correctness |
| Unacked queue tasks | Domain-dependent, usually no | Durable broker/outbox | Redis Streams don't automatically replace durable brokers |
| Precomputed rankings | Yes, if pipeline recomputes | Source events/data lake | Rebuild/update post-failover |

**Mandatory question for every keyspace:** "If we lose the last 5 seconds of writes or the entire cache, will customers or the system lose money, duplicate transactions, bypass permissions, or breach contracts?"

If yes, Redis replication/failover alone is insufficient; build a durable source of truth and recovery workflow.

## 5. Redis-Compatible Managed Cache on Alibaba Cloud

In Alibaba Cloud docs, services may appear as **Tair**, **ApsaraDB for Redis**, or specific compatibility engine tiers. Verify exact details:

1. Product/edition, engine version, and deployment architecture.
2. Standard/primary-replica, cluster/proxy, read/write splitting, or other topology.
3. Multi-zone availability? Are replicas in the same or separate Zones?
4. Persistence support (RDB/AOF/engine-specific) and who controls policies?
5. Manual/automatic backup support? Schedules, retention, and restore targets?
6. Are `INFO`, `CONFIG GET`, `WAIT`, `ROLE`, or specialized commands allowed?
7. Automatic or manual failover? How do endpoints/DNS/proxies behave?
8. SLAs, key/value size caps, max clients, memory policies, and performance tiers?
9. Encryption at rest/in transit, VPC connectivity, PrivateLink, and ACL options?
10. How do multi-region/geo-replication features handle consistency and RPO?

**Never infer from "Redis-compatible" that managed editions allow `CONFIG SET appendonly yes`, `SAVE`, `BGSAVE`, or `DEBUG` like self-hosted Redis on ECS.** Providers restrict engine-mutating commands to protect stability.

### 5.1. Shared Responsibility Boundary

Alibaba Cloud manages nodes, replication/failover, hardware, and scheduled backups per plan. The application team still owns:

- Classifying data and choosing appropriate durability.
- Managing key naming, TTLs, and eviction risks.
- Configuring client timeouts, retries, and reconnects.
- Handling recent write loss and cache misses.
- Testing failovers, stale data, and consistency.
- Securing VPC, RAM, ACLs, auth, and TLS.
- Monitoring costs, quotas, memory growth, and incident response.

## 6. How Does Failover Work?

In a typical primary-replica setup:

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant P as Primary
    participant R as Replica
    participant Ctrl as HA controller
    App->>P: SET cart:t17:1 ...
    P-->>App: OK
    P-->>R: Replicate asynchronously
    Note over P,R: Replication lag may exist
    P-xP: Node/network failure
    Ctrl->>R: Promote eligible replica
    Ctrl-->>App: Routing/endpoint update
    App->>R: GET cart:t17:1
    R-->>App: Value, old value, or miss
```

A `SET` acknowledged by the primary may **not yet have been applied by the replica** when the primary fails. The newly promoted replica lacks that mutation even after client connections recover.

### 6.1. Failover Phases

1. **Failure detection:** system detects primary unresponsiveness or unhealthiness.
2. **Candidate evaluation:** selects an eligible replica, factoring in lag and constraints.
3. **Promotion:** promotes the replica to primary.
4. **Traffic redirection:** endpoint/proxy/cluster metadata steers write clients to the new primary.
5. **Client recovery:** reconnect, refresh topology, retry safe commands per semantics.
6. **Convergence:** old node returns/gets replaced; replication topology stabilizes.
7. **Data reconciliation:** app detects missing/stale keys and rebuilds from the durable source.

This is a logical model—do not assume fixed ordering or exact durations across every Tair/SAE/ACK/Redis-compatible instance.

### 6.2. Single-Zone vs. Multi-Zone

Multi-zone lowers outage risk when one Zone fails, provided components actually span separate AZs. However:

- Cross-zone replication latency can differ.
- Writes ACKed by primary prior to replica receipt can still be lost on failover.
- Apps/clients, NAT, endpoints, and RDS also need HA; multi-zone cache won't rescue a single-Zone API.
- Never confuse **Zone HA** with **Region DR** or independent backups.

## 7. Replication: Asynchronous Behavior and Data Gaps

Traditional Redis replication is normally **asynchronous**. The primary acknowledges writes before replicas finish applying them, creating **replication lag**.

### 7.1. Timeline of Losing an ACKed Write

```text
T0: Primary receives SET order-cache:42=v2
T1: Primary replies OK to app
T2: Primary fails before replica receives/applies v2
T3: Replica promotes to primary
T4: GET order-cache:42 -> v1 or nil
```

If `order-cache:42` is pure cache, the app falls back to RDS and refills v2. If it was the **sole payment ledger**, the design is fatally flawed: a transaction was ACKed without a durable source of truth.

### 7.2. Replica ACK Differs from Durable Disk ACK

Some Redis commands/mechanisms can wait for replicas to acknowledge a replication offset, such as `WAIT` on supported versions. However:

- Replication ACK does not automatically imply `fsync`/disk persistence.
- A replica receiving the write can still crash.
- Waiting commands have timeouts and may return fewer synced replicas than requested.
- Verify support/restrictions on your managed Tair edition.
- `WAIT` does not turn Redis into a consensus-quorum transactional database across all scenarios.

Certain Redis versions expose AOF waiting features (e.g., `WAITAOF` where supported). These are **not guaranteed on Alibaba Cloud managed instances** and never prove RPO=0 without full failure-domain analysis and official specifications.

### 7.3. Replication Does Not Replace Backups

Erroneous operations like `DEL`, `FLUSHDB`, bad overwrites, or mass deletes replicate cleanly to replicas. Healthy replicas cannot restore pre-deletion state without backups or a versioned source. **Logical corruption** and **infrastructure failure** are separate failure modes.

## 8. RDB Persistence: Point-in-Time Snapshots

In Redis OSS, **RDB (Redis Database snapshot)** captures a point-in-time dataset image onto storage, triggered by schedules/thresholds or explicit commands depending on version/mode.

### 8.1. Conceptual Mechanism

```text
12:00:00  Dataset in memory = state A
12:00:10  RDB snapshot starts
12:00:12  New writes B, C, D arrive
12:00:20  Snapshot finishes (reflects snapshot point)
12:01:00  Process/node crashes

RDB recovery capability:
  State near snapshot point
  Later writes not in snapshot can be lost
```

This is conceptual—do not assume exact snapshot capture semantics across all engines/editions. Standard Redis OSS RDB creation involves `fork` and copy-on-write; heavy write traffic during snapshots increases memory/I/O pressure.

### 8.2. Pros and Limits

| Pros | Limits |
| --- | --- |
| Compact image, convenient for recovery | Loses writes made after the last snapshot |
| Useful for backups/checkpoints | No guarantee every ACKed write is in the snapshot |
| Less continuous disk I/O than `appendfsync always` | Snapshot creation spikes CPU, COW memory, and I/O |
| Useful for verifying restore procedures | Does not replace replication or DR |

Never run `SAVE`/`BGSAVE`/`CONFIG SET save` on managed Alibaba Cloud production without documented support and approval. Use the managed backup/persistence features instead.

### 8.3. Restoring RDB Restores State, Not Business History

If a snapshot predates a new `session:123` or `cart:456`, the restored key is missing. Conversely, if a snapshot holds a key later deleted, restoring **resurrects stale data**. For security tokens, resurrecting revoked tokens creates severe vulnerabilities. Never treat snapshot restores as harmless for auth or rate-limiting state.

## 9. AOF Persistence: Append-Only Command Log

**Append Only File (AOF)** in Redis OSS logs mutating commands or representations to reconstruct the dataset. AOF can be rewritten to compact size; file layout and rewrite behavior vary by Redis version.

### 9.1. Comparing Fsync Policies in Redis OSS

| Policy | Mechanism | Trade-offs/Limits |
| --- | --- | --- |
| `appendfsync always` | Attempts to fsync AOF per write/batch | High latency/IO overhead; doesn't bypass storage/hardware guarantees |
| `appendfsync everysec` | Fsyncs roughly every second | Unflushed recent writes can still be lost on crash; timing is not a strict SLA |
| `appendfsync no` | Lets the OS decide flushing | Data-loss window can be much larger/unpredictable |

**Never assume "`everysec`" guarantees losing at most 1 second under every fault.** Scheduling, load, OS, filesystem, fsync stalls, and recovery complicate things. Even `always` does not cure incomplete replica promotions or logical corruption.

### 9.2. AOF Rewrite Risks

AOF rewrite compacts logs into a minimal representation. During rewrites, expect:

- Elevated memory/CPU/disk I/O.
- Extra disk space headroom needs.
- Slow rewrites on huge datasets or high write rates.
- Risks if disk fills up or persistence fails.
- AOF format differences across Redis versions.

Managed Tair instances may abstract storage/persistence entirely or use proprietary mechanisms; verify service specs instead of tuning AOF like self-managed Redis.

## 10. RDB, AOF, Replication, and Backups: Comparison Matrix

| Mechanism | Primary Purpose | Depends On | Key Limitations |
| --- | --- | --- | --- |
| Primary-replica replication | HA and optional read distribution | Network, replication stream, replica | Lag and loss during promotion |
| RDB snapshot | Point-in-time state recovery | Completed snapshot, durable file | Loses changes after snapshot |
| AOF | Replay logged writes per policy | Log writes and fsync/storage | Loses unflushed writes; IO overhead |
| Managed backup | Recovery from logic/infra faults per product | Schedule, retention, storage, restore support | RPO tied to backup point; RTO can be long |
| Cross-Zone HA | Shrink single-Zone blast radius | AZ topology, failover, endpoints | Does not guarantee zero data loss |
| Cross-Region DR | Recovery during Region outages | Replication/backups/network/plan | Lag, cost, and cutover complexity |
| RDS durable transaction | Authoritative business truth | Commit/durability engine, HA/backups | Requires proper RDS config and backups |
| Outbox + durable queue | Post-DB-commit event delivery | RDS transaction + delivery/retries | At-least-once; consumers must be idempotent |

**Key takeaway:** enabling persistence **does not automatically** make Redis keys unlosable. Any durability claim must specify exact config, ACK points, failure scenarios, and tested restore paths.

## 11. HA, Backups, and DR: Three Separate Recovery Problems

### 11.1. High Availability

Goal: when a primary/cache node fails, traffic shifts to a healthy standby. Track:

- Failure detection duration.
- Promotion and routing cutover time.
- Timeout/error rates during transition.
- Client reconnect and topology refresh behavior.
- Dataset consistency post-failover.

### 11.2. Backup and Restore

Goal: recover from accidental deletion, corruption, or total cache loss. Evaluate:

- Backup schedule and retention limits.
- Cross-Zone/Region/isolated backup storage?
- Encrypted backups and restricted access?
- Restore in-place vs. into a new instance?
- Does restore overwrite active serving data?
- Actual restore duration at production dataset size?
- Post-restore verification of checksums, key counts, and sample records?

### 11.3. Multi-Region Disaster Recovery

Surviving a Region failure requires the app, RDS, OSS, networking, identity, DNS, monitoring, and cache to work elsewhere. "Cache has a copy in Region B" won't recover the app if the canonical DB isn't synced there.

For rebuildable caches, **rebuilding cache from RDS/OSS in the DR Region** is often simpler and safer than demanding strongly durable cross-Region cache replication. Plan for warm-up traffic, DB capacity, and RTO.

## 12. RPO and RTO Are Not Single Universal Numbers

Suppose an order API tolerates cache misses yet cannot lose payment events:

| Component | RPO Requirement | RTO Requirement | How to Evaluate |
| --- | --- | --- | --- |
| Product cache | Fully rebuildable | Fast enough not to overload DB | Cache warm-up, fallback |
| Shopping cart | Per UX contract | Per login/cart SLO | Durable store or checkpoints |
| Rate limit | Counter loss acceptable? Depends on abuse risk | Restore access throttling | Fail-open/fail-closed by risk |
| Order row | Near-0 RPO per transactional design | Per order-processing SLO | RDS transactions, backups/HA |
| Payment ledger | Ultra-strict | Must pass reconciliation | Durable ledger, idempotency |

**How to measure RPO:** write monotonically increasing sequence numbers with timestamps while logging **evidence outside the cache** in a durable store; after failover/restore, inspect the highest surviving sequence number. Never judge RPO by "GETting one lucky surviving key."

**How to measure RTO:** measure from **when the system stops meeting service criteria** until **it meets full criteria again** (e.g., 99% GET/SET success, p95 below threshold)—not merely when the control plane marks failover complete.

## 13. Eviction and TTL Also Drop Data Without Any Outage

A Redis-compatible cache intentionally deletes keys due to:

- TTL expiration.
- Max memory + eviction policies (`allkeys-*` or `volatile-*` depending on engine).
- App/user calling `DEL`, `UNLINK`, `EXPIRE`, or overwriting.
- Cleanup/flushes, migrations, restores.
- Cluster resharding/races/misconfiguration causing unexpected state.
- Application-level namespace/tenant cleanup logic.

### 13.1. Eviction vs. Expiration

| Event | Trigger | What to Monitor |
| --- | --- | --- |
| Expiration | Key TTL | TTL design, cache miss rate |
| Eviction | Memory pressure + policy | `evicted_keys`, used memory, fragmentation |
| Deletion | App/ops action | Audit/application logs |
| Failover gap | Replication/persistence lag | Primary-replica logs/metrics, missing recent writes |
| Stale restore | Outdated backup | Snapshot timestamp, restore audits |
| Stale cache | Invalidation/race bugs | Version, `updated_at`, DB comparison |

If a cache stores non-rebuildable data, **having TTLs or eviction enabled** already proves the configuration is wrong even with strong persistence.

### 13.2. Never Let Memory Policies Decide Payment Correctness

Never use Redis keys like `payment:verified:...` as the sole record of a transaction, because keys can expire, evict, or roll back via restores. Always anchor state in durable transactions and ledgers; cache only speeds up reads when safely invalidatable/rebuildable.

## 14. Cache-Aside: Safe Architecture When Total Cache Loss Is Possible

**Cache-aside** checks cache first, reading RDS and repopulating on misses.

```mermaid
flowchart TD
    Request["GET /products/42"] --> ReadCache["GET cache key"]
    ReadCache --> Hit{"Cache hit?"}
    Hit -->|Yes| Return["Return cached projection"]
    Hit -->|No or cache unavailable| RDS["Query RDS source of truth"]
    RDS --> Found{"Found?"}
    Found -->|Yes| Put["Optional SET TTL\nbest-effort"]
    Put --> Return
    Found -->|No| Negative["Short negative cache\nif policy allows"]
    Negative --> NotFound["Return 404"]
```

### 14.1. Write Path

When updating a product:

1. Validate input and authorization.
2. Update RDS inside a transaction.
3. Post-commit, invalidate the cache key (or update versioned cache).
4. If invalidation fails, fall back on TTL/event reconciliation.
5. Subsequent reads reload cleanly from RDS once the key is gone.

**Never delete cache pre-commit assuming everything stays consistent**: concurrent readers can repopulate the old value before the transaction finishes.

### 14.2. Post-Commit Invalidation Is Not Absolute

Even `@TransactionalEventListener(phase=AFTER_COMMIT)` drops invalidations if the process crashes right after DB commit before the handler runs. If strict eventual invalidation is required, use a **transactional outbox** in RDS with idempotent consumers, or versioned keys, short TTLs, and reconciliation.

### 14.3. In-Flight Race

```text
T1 Reader A: cache miss; reads DB version=10
T2 Writer B: DB commits version=11; DEL cache
T3 Reader A: SETs cache value version=10
T4 Reader C: reads stale version=10
```

A post-commit `DEL` **cannot block** a slow earlier reader from writing stale data afterward. For high freshness, consider versioned compare-and-set, versioned key namespaces, ordered event invalidation, short TTLs, and DB version checks on sensitive reads. Never use cache for final payment/stock decisions.

## 15. Spring Boot Example Using RedisTemplate for Cache-Aside

This example emphasizes one principle: **cache is best-effort**, while truth lives in a durable repository. `ProductRepository`, `ProductRecord`, and `ProductDto` are app abstractions rather than a standalone buildable project.

```java
import java.time.Duration;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {

    private final StringRedisTemplate redis;
    private final ProductRepository products;
    private final ProductJsonCodec codec;

    public ProductCacheService(
            StringRedisTemplate redis,
            ProductRepository products,
            ProductJsonCodec codec) {
        this.redis = redis;
        this.products = products;
        this.codec = codec;
    }

    public Optional<ProductDto> getProduct(String tenantId, long productId) {
        // Key must derive from an authenticated/authorized tenant.
        String key = "shop:tenant:" + tenantId + ":product:" + productId;
        try {
            String cached = redis.opsForValue().get(key);
            if (cached != null) {
                return Optional.of(codec.decode(cached));
            }
        } catch (DataAccessException cacheUnavailable) {
            // Cache outage: fall through to RDS if SLO and capacity allow.
            // Emit rate-limited log/metric in observability tier.
        }

        Optional<ProductRecord> record = products
                .findVisibleByTenantAndId(tenantId, productId);

        if (record.isEmpty()) {
            return Optional.empty();
        }

        ProductDto dto = ProductDto.from(record.get());
        try {
            redis.opsForValue().set(
                    key,
                    codec.encode(dto),
                    Duration.ofMinutes(5));
        } catch (DataAccessException cacheUnavailable) {
            // Do not fail RDS response due to cache write error.
        }
        return Optional.of(dto);
    }
}
```

**Caveats to remember:**

- Basic **cache-aside** only; still subject to the section 14 race.
- Never trust client-supplied `tenantId` without verifying ownership.
- Never cache sensitive secrets/PII without encryption and access controls.
- `ProductJsonCodec` needs schema/version checks; cached entries may reflect prior releases.
- Never swallow exceptions silently in production: increment metrics, rate-limit structured logs, and alert.
- Timeout/network exception types vary by Redis client/driver/version; test adapters and fallbacks.
- Never return cached DTOs before **verifying authorization** per policy. This code assumes tenant context is verified and keys hold safe projections only.

### 15.1. Why Not Cache Directly in a Java Map?

An in-memory `Map` in one Spring Boot process vanishes on restart and isn't shared with peer replicas. It can serve as a short-lived L1 cache, provided you handle invalidation, memory bounds, and multi-instance sync across ECS/ACK/SAE. Never equate L1 cache with Tair/RDS.

## 16. Redis Client Behavior During Failover

Java Redis clients commonly use **Lettuce** (non-blocking core, Spring Data Redis default) or **Jedis**. When the primary switches, clients must:

- Reconnect per configuration.
- Refresh topology/cluster slots as needed.
- Stop pinning stale node addresses after role/endpoint changes.
- Enforce bounded timeouts and retry counts.
- Distinguish read-only replicas from writable primaries.
- Resolve ambiguous command outcomes cleanly in business logic.

### 16.1. Observable Errors

| Error/Symptom | Potential Cause | Response |
| --- | --- | --- |
| Connect timeout | Endpoint/DNS/VPC/SG or failover | Short timeouts, bounded retries, monitor |
| Connection reset | Node/proxy reset sockets | Reconnect; never blindly retry side effects |
| `READONLY` on write | Client hit a replica | Refresh routing/role |
| `MOVED`/`ASK` | Cluster slot migration/redirection | Cluster-aware client, topology refresh |
| Elevated latency | Failover, retry storms, saturation | Rate limits, circuit breakers |
| Key miss post-failover | Unreplicated or evicted/expired | Cache-aside rebuild from RDS |
| Stale key post-failover | Lagged replica / race / restore | Versioning/freshness policies |
| Auth failure | ACL/password/TLS rotation | Rotate credentials; never disable auth |

Exact error strings depend on Redis version, proxy, and driver. Managed Tair endpoints hide many routing internals; verify logs and client behavior on your target edition.

### 16.2. Timeouts and Retries in Spring Boot

Example Spring Boot **configuration skeleton** using Spring Data Redis:

```properties
spring.data.redis.host=${CACHE_HOST}
spring.data.redis.port=${CACHE_PORT:6379}
spring.data.redis.username=${CACHE_USERNAME:}
spring.data.redis.password=${CACHE_PASSWORD:}
spring.data.redis.timeout=2s
spring.data.redis.connect-timeout=2s

# Enable/configure TLS matching your endpoint and Spring Boot version.
# Verify exact property names with your Spring Boot/driver release:
spring.data.redis.ssl.enabled=true
```

**Important:**

- Property names and standalone/sentinel/cluster layouts vary across Spring Boot/driver versions.
- Never enable TLS against non-TLS endpoints or disable certificate checks "to connect faster."
- Never store passwords/tokens in source files, Dockerfiles, or logs.
- For cluster/proxy topologies, **do not** force cluster nodes into arbitrary standalone configs.
- The 2-second timeout is illustrative; tune based on internal RTT, SLOs, and failover tests.
- Lettuce/Jedis pooling and retries require driver-specific configuration for sync vs. reactive usage.

### 16.3. Retries Can Duplicate Side Effects

If a client sends `INCR quota:tenantA`, the primary executes it, and the connection drops before the reply arrives, the client **cannot tell** whether it ran. Retrying `INCR` can increment **twice**. Retrying `SET key value` with the exact same value is safer, though TTLs, concurrency, and conditional flags still matter.

This is an **ambiguous outcome**; never paper over it by setting "retry 3 times" everywhere. For critical side effects, use idempotency keys and durable transactions/ledgers—never rely solely on cache counters for accounting.

## 17. Spring Cache Abstraction and TTL

Spring Cache annotations (`@Cacheable`, `@CacheEvict`, `@CachePut`) **do not configure or guarantee**:

- Tair persistence policies.
- Failover RPO.
- Memory/eviction limits.
- TTLs unless explicitly set on the cache manager.
- Correctness across transaction–invalidation races.
- Tenant isolation.
- Fallbacks on Redis client errors.

### 17.1. Annotation Example

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId")
public ProductDto load(String tenantId, long productId) {
    return productRepository.loadAuthorized(tenantId, productId);
}

@CacheEvict(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId")
public void invalidate(String tenantId, long productId) {
    // Must be invoked after DB commit by design.
}
```

**Notes:**

- `@Cacheable` relies on Spring proxies; self-invocation skips interceptors.
- Keys must originate from a trusted tenant scope.
- These snippets are illustrative without full class/import/repository scaffolding.
- Configure TTLs on `RedisCacheManager` per Spring Data Redis version; annotations don't invent TTLs.
- Inside transactions, eviction can fire before commit depending on AOP ordering; never assume annotations synchronize RDS and Redis atomically.

### 17.2. TTLs and Jitter

If 100,000 keys expire together at 12:00, RDS suffers a **thundering herd**. Spread expirations via `baseTTL + random(0, jitter)` alongside throttled warm-ups/rate limits.

Example:

```text
Base TTL: 300 seconds
Jitter: 0..60 seconds
Effective TTL: 300..360 seconds
```

Illustrative only. Never apply positive jitter to security tokens if it extends validity past policy limits. For sensitive/auth data, enforce exact expiry and verify against durable state when needed.

## 18. Cache Stampede After Total Cache Loss on Failover

Suppose the cache loses 90% of keys while 5,000 requests/s continue hitting products. If every miss immediately queries RDS, **a cache outage becomes a database outage**.

### 18.1. Load-Shedding and Mitigation Techniques

1. **Request coalescing (singleflight)** per instance so one key triggers one concurrent query.
2. **Jittered TTLs** to avoid synchronized expiry.
3. **Concurrency caps** and bulkheads on DB fallbacks.
4. **Stale-while-revalidate** for staleness-tolerant data with clear TTL/business policies.
5. **Rate-limited prewarming** of hot keys after restore.
6. **Short negative caching** for missing keys to curb repeated misses.
7. **Circuit breakers** on cache: fail fast / bypass cleanly rather than blocking all threads.
8. **Intentional load shedding** when RDS nears saturation instead of firing millions of retries.
9. **Outbox/event rebuilds** for projections requiring tighter consistency.
10. **Fallback QPS dashboards** to spot RDS stress early.

### 18.2. Never Rely on Simple Distributed Locks for Absolute Mutual Exclusion

A Redis lock `SET lock:key token NX PX 30000` curbs duplicate cache rebuilds, yet if the TTL expires, failover drops the lock, or networks partition, **two workers can run concurrently**. When true mutual exclusion is mandatory, use monotonic fencing tokens checked by the resource owner or durable transactions/leases.

For idempotent cache warming, occasional duplicate rebuilds are often an acceptable trade-off. For money transfers, never treat a Redis lock as sole mutual-exclusion proof.

## 19. Redis Cluster, Sharding, and Per-Shard Failover

In clustered topologies, keys distribute across hash slots/shards. Failover can affect **one shard/primary** rather than the whole system.

### 19.1. What Clients Must Handle

- Cluster-aware clients handle `MOVED` and `ASK` redirections where applicable.
- Multi-key operations can carry same-slot restrictions.
- Hash tags like `{tenant-17}` pin related keys to one slot in Redis Cluster, though overuse creates **hot shards**.
- Resharding/rebalancing adds latency and moves data.
- Managed proxy vs. cluster modes behave differently; never assume every native Redis cluster command works identically.

### 19.2. Example Key Names

```text
product:42:v5
tenant:17:product:42:v5
session:opaque-session-id
rate:tenant:17:20261129T1200
cart:tenant:17:user:opaque-id
```

Never embed emails, phone numbers, tokens, or passwords in key names—keys appear in access logs, diagnostics, and snapshots. Tenant prefixes help analysis yet **do not replace authorization** or RAM/ACL controls. Document any hash tag's multi-key atomicity need and check slot distribution.

## 20. Consistency When Reading Replicas

Some managed caches support read replicas or read/write splitting. When reading replicas:

- Reading right after writing to primary can return stale data.
- A session does not automatically get **read-your-writes**.
- Replica lag widens under network/compute load.
- Failovers swap roles and update routing.
- TTL/expiration and replication semantics vary by engine/version.

If an API needs immediate visibility after updates, route reads to primary, check versions, or read the RDS source of truth. Never verify payment commits against a replica read.

## 21. Observability: Metrics and Signals to Track

| Signal | Meaning | Risk If Ignored |
| --- | --- | --- |
| Cache hit/miss ratio | Cache effectiveness | RDS overload from misses |
| Memory used/`maxmemory` | Storage pressure | Evictions/OOM command errors |
| Evicted keys | Policy dropping keys | Data vanishes before expected TTL |
| Expired keys | Keys hitting TTL | Must separate from failover loss |
| Connected clients | Active sockets | Connection storms post-failover |
| Client timeouts/errors | Service health | API latency/5xx |
| Primary/replica role | Topology and failover | Writes hitting read-only nodes |
| Replication lag/offset | Replica delay where exposed | Losing recent writes on promotion |
| Persistence last success | RDB/AOF job health where exposed | Stale recovery point |
| Backup last success | Managed backup freshness | Fails backup RPO |
| CPU/IOPS/network | Node saturation | Latency, lag, snapshot pressure |
| Big keys/hot keys | One key/slot dominating load/RAM | Fragmentation/hot shards |
| RDS fallback QPS | Miss impact | Cascading database failure |
| API p95/p99 and 5xx | User-facing SLO | Control plane green while users fail |
| Cost/storage growth | Memory, replicas, backups spend | Budget overruns |

### 21.1. Read-Only Redis Inspection Commands

In Redis OSS or compatible supported instances:

```bash
# Actual commands depend on permissions, version, CLI, and TLS.
# Never embed passwords in CLI commands/history.
redis-cli -h <approved-host> -p <approved-port> PING
redis-cli -h <approved-host> -p <approved-port> INFO replication
redis-cli -h <approved-host> -p <approved-port> INFO persistence
redis-cli -h <approved-host> -p <approved-port> INFO memory
redis-cli -h <approved-host> -p <approved-port> INFO stats
```

**Do not assume managed Tair exposes every `INFO` section or identical fields.** Where blocked, use CloudMonitor/Console/official APIs. With TLS, use a TLS-capable Redis CLI verifying certificates rather than disabling TLS or passing plaintext passwords on the command line.

### 21.2. Conceptual Counters

Redis OSS typically exposes fields like:

```text
role
connected_slaves / connected_replicas (name/version-dependent)
master_repl_offset
slave_repl_offset / replica offset (name/version-dependent)
rdb_last_bgsave_status
aof_last_write_status
used_memory
maxmemory
evicted_keys
expired_keys
keyspace_hits
keyspace_misses
```

This is a **reference list**, not guaranteed identical across managed Tair editions. Interpret offset deltas with topology and timing context—never convert byte offsets directly into "seconds of data loss" without a calibrated model.

## 22. Cache Alerts and SLOs

Maintain four alert groups:

**Availability:**
- Client timeouts/connection errors rising above baseline.
- Instance failover events; drop in healthy nodes.
- API 5xx and p95/p99 breaching SLO.
- Application circuit breakers bypassing cache.

**Freshness/durability:**
- Replica lag exceeding threshold.
- Latest backup/persistence job failed or stale.
- Post-failover synthetic test sequence missing entries.
- Cache staleness violations exceeding business version limits.

**Capacity:**
- Used memory nearing effective limit.
- Evicted keys climbing beyond normal expiration baseline.
- Surges in hot keys, large values, or connection counts.
- RDS fallback QPS and connection pool saturation.

**Security/cost:**
- ACL/auth failures, network policy drift.
- Backup encryption/retention drift.
- Memory/replica/storage tiers and monitoring spend exceeding budget.

Never rely on a `PING OK` alert to claim app SLA health; keys may be missing and APIs returning 500 while the cache endpoint still replies `PONG`.

## 23. Cache Failover Runbook

### 23.1. Detection

1. Record **UTC timestamp**, cache instance, edition, Region, topology, VPC endpoint, and app release.
2. Check managed service events/alarms: did the primary switch? Which shard?
3. Inspect API latency, 5xx, Redis timeouts, reconnect errors, and RDS load.
4. Scope the fault: reads only, writes only, or all commands?
5. Audit recent security changes, credential rotations, maintenance events, and network health.

### 23.2. Stabilize Traffic

- Enable RDS fallback **only within verified capacity**.
- Enforce bulkheads/rate limits/load shedding so cache misses never overwhelm the DB.
- Bound retries with exponential backoff and jitter.
- Separate idempotent cache reads/writes from side-effect commands (`INCR`, stream ack, locks).
- Temporarily pause non-critical rebuild/reporting jobs to reserve capacity for core APIs.
- Never open public endpoints or disable auth/TLS for "quick recovery."

### 23.3. Verify Data Integrity

- Sample non-PII keys and business IDs.
- Compare cached versions against RDS/source of truth.
- Calculate before/after cache miss ratios.
- For writes right before the failure, use durable operation logs/sequences to bound the **potential loss window**.
- Check whether security keys (revocations, rate limits, OTPs) need fail-closed handling or revalidation.
- Never restore stale backups that accidentally re-validate revoked tokens without review.

### 23.4. Long-Term Recovery

- Verify healthy topology, replica catch-up, and persistence/backup health.
- Prewarm hot keys at a controlled rate protecting RDS.
- Run synthetic GET/SET checks in a test namespace with TTLs to validate read/write paths.
- Remove incident-specific bypasses once metrics stabilize.
- Document observed RTO/RPO, lost/stale data, user impact, and follow-up actions.

## 24. Persistence or Backup Failure Runbook

Common symptoms:

- Latest managed backup failed or arrived late.
- Exposed engine persistence status reports errors.
- Disk/storage pressure breaks snapshots or AOF rewrites.
- Restore drills fail or yield corrupted/incorrect data.

Procedure:

1. Inspect control-plane events and metrics per granted permissions.
2. Check edition docs on persistence/backup job limits.
3. Evaluate dataset size, big keys, memory fragmentation, and network/IOPS.
4. Never blindly force `CONFIG SET appendfsync always` or `BGSAVE` in managed production.
5. When restoring, target a **separate new instance** if supported instead of overwriting live serving state.
6. Select the backup point carefully, weighing RPO, TTLs, tokens, and security implications.
7. Test connectivity, key sampling, metadata, and provenance.
8. For pure caches, consider rebuilding from RDS if old restores risk business errors.
9. Log exact snapshot timestamps, engine versions, key counts, and restore durations.
10. Update schedules, retention, alerts, and DR plans.

**Successful backup ≠ verified restore.** Periodic restore drills into isolated environments are essential whenever cache data isn't trivially rebuildable.

## 25. Failover Testing: Measuring RPO/RTO Without Breaking Production

**Run only in approved lab/staging environments.** Never kill processes, sever networks, trigger failovers, or run `FLUSHALL` in production for exercises. If edition/permissions restrict managed failover tests, simulate client-side connection faults or test restores without harming the managed instance.

### 25.1. Test Data Design

Use a dedicated namespace with sequential IDs:

```text
failover-lab:run-20261129:seq:000001
failover-lab:run-20261129:seq:000002
failover-lab:run-20261129:seq:000003
...
```

Persist an **external evidence log outside the cache** (lab RDS or durable log):

```text
run_id
sequence_number
write_started_at_utc
cache_ack_at_utc (null if unacknowledged)
write_result
cache_node_or_endpoint
read_after_recovery_result
note
```

Never log raw secrets; use synthetic IDs and dummy data only.

### 25.2. Measurement Flow

```mermaid
sequenceDiagram
    participant W as Synthetic writer
    participant C as Lab managed cache
    participant DB as RDS lab evidence
    participant R as Recovery observer
    loop Bounded test writes
      W->>C: SET seq key with TTL
      C-->>W: ACK or error
      W->>DB: Persist outcome, seq, timestamp
    end
    Note over C: Approved failover simulation/event
    R->>C: Reconnect + GET known keys
    C-->>R: Present or missing
    R->>DB: Record observations
    R->>R: Compute observed RTO and loss window
```

**Logging must distinguish ambiguous outcomes:** if `SET` ran yet the client timed out before receiving the reply, the write outcome is unknown—never classify it as "definitely not written." Stronger tests log the planned sequence first, ACK status second, and track missing ACKs separately.

### 25.3. Analytical Questions

- Did the latest **ACKed** sequences survive?
- Did any un-ACKed writes still appear afterward?
- Were keys lost to failover or simply TTL expiration during the test?
- Were any keys evicted due to hitting memory limits?
- By what criteria did observed RTO start and end?
- Did clients require manual endpoint/topology refreshes?
- How did API fallback affect RDS latency?
- Did retries create duplicate side effects?

### 25.4. Measurement Limits

One test run does not prove worst-case RPO/RTO across all failures. Planned maintenance failovers differ from storage corruption or Zone outages. Document the exact failure mode, topology, load, dataset size, and timestamps. Cross-check against edition SLAs—never promise "guaranteed max N ms loss" from a single small drill.

## 26. Lab 1: Cache-Aside and Rebuilding Keys from RDS

**Goal:** Prove the cache can lose 100% of its keys while the app retains complete order/product truth.

### 26.1. Preparation

- Lab RDS MySQL containing `products(id, tenant_id, name, price, version)` with dummy records.
- Managed Tair/Redis-compatible lab with least-privilege access—never production cache.
- Spring Boot demo with `spring-boot-starter-data-redis` and JDBC/JPA.
- App identities holding minimal permissions to RDS and cache.
- Endpoint/TLS/ACL settings injected via environment, never hardcoded secrets.

### 26.2. Test Cases

1. First product GET: cache miss, RDS query, best-effort cache fill.
2. Repeat GET: cache hit, fewer RDS queries.
3. Delete **one specific lab key**—never `FLUSHDB`/`FLUSHALL`.
4. Call GET: app falls back to RDS and rebuilds accurately.
5. Simulate cache outage via approved client adapter/network fault.
6. Confirm the API still returns accurate info while RDS has capacity.
7. Update RDS, invalidate post-commit; verify staleness stays within bounds.
8. Trigger two concurrent GETs during the race scenario, observe staleness, and mitigate via versioning/TTLs if needed.

### 26.3. Acceptance Matrix

| Test | Expected Result |
| --- | --- |
| Cache hit | Cuts RDS reads, accurate value |
| Cache miss | Reads durable source, repopulates cache |
| Cache unavailable | Bounded timeout; never hangs forever |
| Key expired | Business record preserved |
| Key evicted | App rebuilds cleanly |
| DB updated | Stale window controlled |
| Tenant boundary | Never reads another tenant's key/data |
| High traffic post-lab-flush | Fallback protected by bulkhead/limit |
| Observability | Emits hit/miss/error/fallback metrics |
| Old backup restore | Stale cache never overwrites business truth |

## 27. Lab 2: Persistence, Backups, and Verified Restores

Use only features **supported by your managed edition** in a lab environment:

1. Check actual persistence/backup settings in Console or read-only APIs.
2. Record backup schedule, last successful backup, retention, and restore options.
3. Write 50–100 **test keys with clear TTLs** alongside external sequence evidence.
4. Trigger a manual backup **if permitted and supported**, or wait for a scheduled backup.
5. Record the exact backup point timestamp.
6. Write additional keys after the backup timestamp.
7. Restore to a **separate lab target instance** if supported; never overwrite live sources.
8. Compare pre/post-backup keys, remaining TTLs, and test token behavior.
9. Verify whether missing keys were truly "post-snapshot" vs. already expired.
10. Record restore duration, preserved data, missing writes, and incurred costs.

**If your edition's backup features do not support this workflow, mark it "unsupported" rather than forcing unmanaged Redis OSS backup commands.**

## 28. Lab 3: Simulating Failover and Testing the Spring Boot Client

Safer client-side testing without killing managed nodes:

1. Use a lab proxy or approved fault injection to temporarily drop Redis client connections.
2. Test solely against the lab app, test RDS, and test Redis.
3. Run both cache-only GETs and cache-aside GETs to compare behavior.
4. Measure Redis timeouts, retry counts, p95 latency, circuit breakers, and RDS fallback QPS.
5. Verify clean client reconnection once the fault clears.
6. On a test Redis Cluster with permission, observe client reaction to topology updates without damaging the cluster.
7. Run a synthetic `INCR` across an uncertain connection drop to examine duplicate side effects.
8. Execute the synthetic sequence test across an **approved managed failover** only if your org has a dedicated environment and formal procedure.
9. Measure observed loss windows/RTO from test logs without guessing.
10. Clean up lab keys/instances per retention/approval to avoid stray charges.

### 28.1. Things to Avoid

- Never kill production Tair nodes.
- Never run `FLUSHALL`, `FLUSHDB`, or `KEYS *` in production.
- Never leave `MONITOR`/`DEBUG` running on managed instances where it degrades performance or violates permissions.
- Never alter persistence settings on shared staging instances used by others.
- Never disable TLS/passwords/ACLs just to "fix connection errors."
- Never use real payment records in write-loss tests.

## 29. Security Rules for Multi-Tenant Caches

Managed caches are data infrastructure, not public scratchpads.

- **Network:** VPC/private endpoints, tight security rules/allowlists. Never open public Redis ports without strict justification.
- **Authentication:** ACLs/users/passwords/credentials per edition, managed via secrets manager with rotation.
- **Encryption:** TLS in transit; encryption at rest/backups per supported options and data classification.
- **Tenant isolation:** derive key prefixes from trusted identity + app authorization; never treat prefixes as strong access control.
- **Sensitive data:** minimize PII, tokens, and payment payloads across keys, values, logs, snapshots, and backups.
- **Serialization:** version/validate cached schemas; never deserialize arbitrary Java native objects from untrusted sources.
- **Command restrictions:** apps shouldn't run `FLUSHALL`, `CONFIG`, arbitrary `EVAL`, or admin commands; verify actual ACL support.
- **Operational audit:** track endpoint/policy edits, scaling, failovers, backup/restore events, and privileged users.
- **Failover security semantics:** revocations/rate-limits/OTPs can vanish on failover or resurrect from restores; define fail-open/fail-closed behavior by risk.
- **DR privacy:** cross-Zone/Region backups and replication must comply with data residency and retention rules.

In particular, never treat a cache miss as automatic **permission** ("not found in blacklist means user is valid") if false allowance creates security risk. Verify against durable state or fail closed.

## 30. Cost, Capacity, and Architecture Choices

Budget items to account for:

| Component | Cost Impact |
| --- | --- |
| Memory capacity | Provisioned dataset space + headroom |
| Replicas/HA | Redundant nodes increase plan/resource spend |
| Multi-Zone | HA topology and cross-AZ networking per edition |
| Persistence/backups | Storage, snapshots, I/O, and retention policies |
| Cross-Region DR | Replication traffic, remote instances, restore resources |
| Shards/proxies | Throughput tiers, node counts, and management |
| App fallbacks | Higher RDS read QPS when cache is missing/down |
| SLS/CloudMonitor/ARMS | Logs, metrics, tracing, and alerts |
| VPC/egress | Routing/NAT/transfer depending on network layout |
| Upgrades/maintenance | Overprovisioning/headroom and cutover windows |

**Never assume one flat price table across all Tair/Redis-compatible editions.** Check current billing modes, Regions, instance specs, and rate cards.

### 30.1. Capacity Exceeds Sum of Value Sizes

```text
Memory need ≈
    sum(serialized key/value bytes)
  + key/Redis object metadata overhead
  + allocator fragmentation
  + replication/backlog/network buffers
  + client buffers
  + temporary rewrite/snapshot overhead if applicable
  + headroom for hot writes/scaling
```

Overhead varies by engine, key distribution, encoding, version, and workload. Never buy a `50 GB cache` just because `RDS has 50 GB`: cache only the active working set and measure serialized footprint plus overhead.

### 30.2. Recovery Costs After Cache Loss

After a failover or lab flush, falling hit ratios surge requests to RDS. Even if cache bills stay flat, **RDS CPU/IOPS, query latency, and log volume** can spike sharply. Set cost and health guardrails on warm-up so losing an acceleration tier never sinks the whole platform.

## 31. Common Misconceptions to Correct

1. **"Having replicas means acknowledged writes cannot be lost."** False: replication can be async; promotions can miss recent writes.
2. **"AOF `everysec` guarantees RPO of exactly 1 second in every failure."** No such guarantee exists without specifying failure modes and engine/storage internals.
3. **"RDB snapshots ensure every value is up to date."** Snapshots capture an earlier point in time.
4. **"Backups are HA."** Restores take time and aren't live serving paths.
5. **"HA equals multi-Region DR."** Zone and Region failure domains differ.
6. **"Redis `SET OK` means the order transaction committed."** Unrelated if RDS hasn't committed.
7. **"Losing cache loses orders."** Only true if misdesigned without a canonical source of truth.
8. **"TTL is just a memory optimization."** TTL is part of data-freshness semantics.
9. **"Once failover finishes, every client automatically uses the new primary."** Depends on endpoints, drivers, topology refresh, and retries.
10. **"Retrying any Redis command is safe."** Unsafe for ambiguous outcomes with side effects.
11. **"A Redis distributed lock guarantees exactly-once payment."** False.
12. **"RDS can always absorb full load if cache drops."** Must measure and cap fallback QPS.
13. **"Redis Streams guarantee zero message loss automatically."** Depends on persistence, replication, ACK semantics, and durable design.
14. **"Enabling backups completes DR."** You also need tested restores and runbooks.
15. **"Tair Redis-compatible means every Redis command works."** Depends on edition/ACLs/APIs.

## 32. Production Checklist for Cache HA and Durability

- [ ] Confirmed exact Alibaba Cloud cache product, edition, engine version, Region, and topology.
- [ ] Documented supported Redis-compatible commands, persistence, backup, and failover features.
- [ ] Assigned owner, source of truth, TTL, and acceptable loss tolerance for every keyspace.
- [ ] Verified payment/order/inventory correctness never depends solely on cache.
- [ ] Implemented RDS durable transactions, idempotency, and outboxes where needed.
- [ ] Evaluated HA topologies and failure domains (node, Zone, Region).
- [ ] Defined RPO/RTO for **business capabilities**, not just product labels.
- [ ] Verified backup schedules, retention, and isolated restore drills.
- [ ] Understood replication lag, ACK boundaries, and potential loss of ACKed writes.
- [ ] Matched memory/TTL/eviction policies to each key's criticality.
- [ ] Excluded security-critical state from being stored solely in expirable/evictable keys.
- [ ] Configured Spring Boot clients with proper timeouts, bounded retries, topology refresh, and circuit breakers.
- [ ] Prevented blind retries of `INCR`/stream side effects on ambiguous outcomes.
- [ ] Added cache-aside fallbacks plus RDS bulkheads/rate limits against stampedes.
- [ ] Configured post-DB-commit invalidation, versioning, or outboxes against stale races.
- [ ] Tracked cache hits/misses, evictions, memory, clients, latency, and errors.
- [ ] Monitored primary/replica roles, replication lag, failovers, and persistence/backup health where exposed.
- [ ] Alerted on elevated RDS load from cache misses/fallbacks.
- [ ] Enforced VPC/private endpoints, ACLs/TLS, least-privilege RAM/secrets, and encryption.
- [ ] Tested restores/failovers using synthetic data without disrupting production.
- [ ] Prepared runbooks for rollbacks, warm-up, security revalidation, and DR.
- [ ] Budgeted memory, replicas, backups, networking, and monitoring.
- [ ] Recorded observed loss/RTO from failover tests without claiming unproven guarantees.
- [ ] Re-tested reconnects, topology, persistence, and recovery after engine/edition/client upgrades.

## 33. Review Questions and Capstone Project

1. How does replication differ from persistence and backups?
2. Why can a primary return `OK` to `SET` yet failover still lose the key?
3. What role does replica lag play in RPO?
4. Why doesn't `WAIT` (where supported) automatically prove data was `fsync`ed?
5. What trade-offs distinguish RDB snapshots from AOF regarding data-loss windows and I/O?
6. Why doesn't `appendfsync everysec` guarantee losing at most exactly one second?
7. What causes key loss besides failover?
8. Why can cache TTL affect security, not just performance?
9. Why doesn't primary/replica HA protect against an accidental `DEL`?
10. When can restoring an old cache snapshot "resurrect" a revoked security token?
11. By what application criteria must RPO/RTO be measured?
12. Why must every cache key have either a rebuild source or an explicit durability contract?
13. How should cache-aside behave when the cache is unavailable?
14. Why can post-commit invalidation still be lost on a process crash?
15. How can a slow reader repopulate stale cache after invalidation?
16. When are versioned keys, outboxes, or short TTLs required?
17. Why can unbounded cache fallbacks crash RDS?
18. What distinguishes `expired_keys` from `evicted_keys`?
19. What must a Redis client do when the primary switches or cluster slots move?
20. Why can retrying `INCR` after a timeout cause a double increment?
21. How can hash tags in Redis Cluster create a hot shard?
22. Why can read replicas violate read-your-writes?
23. Why doesn't a successful backup prove recoverability?
24. When should you rebuild cache from RDS instead of restoring an old backup?
25. What cost risks arise right after cache recovery while hit ratios are low?
26. Why shouldn't `CONFIG SET`/`BGSAVE` be enabled arbitrarily on managed Tair production?
27. How should permissions, backups, and retention be separated between staging and prod?
28. What evidence proves the observed RTO/RPO of a failover event?
29. What is an ambiguous write outcome?
30. Why can a multi-zone cache still fail to serve users if RDS or SAE runs in a single Zone?

**Capstone Project:** An e-commerce platform on Alibaba Cloud runs Spring Boot on ACK/SAE, RDS for orders/inventory, OSS for invoices, and Tair/Redis-compatible cache for products, carts, and rate limiting. Assume 2,000 RPS normal, 8,000 RPS peak, 5-minute product TTL, 95% cache hit, and RDS can tolerate at most 400 extra fallback reads/second.

Design:

1. **Keyspace classification:** disposable vs. non-lossy, durable sources, TTLs, eviction policies.
2. **Topology:** primary/replica/shards/multi-Zone per real edition, endpoints, and client modes.
3. **Durability matrix:** possible write-loss windows across RDB/AOF/replication/backups, stating assumptions.
4. **Business RPO/RTO:** defined separately for cache vs. order API.
5. **Read/write architecture:** cache-aside, RDS commits, invalidation, stale races, and outboxes.
6. **Failure handling:** bounded retries, circuit breakers, RDS bulkheads, load shedding.
7. **Spring Boot client config:** Redis topology, TLS, timeouts, and auth secrets.
8. **Testing:** synthetic sequences, staging failover/restore drills, RTO/RPO, and request SLOs.
9. **Monitoring:** cache errors, replication lag, memory evictions, backup freshness, RDS fallback QPS.
10. **Cost/DR:** replicas, backups, warm-up, Region outages, budgets/cleanup.

**Load math hint:** 2,000 RPS at 95% hits yields ~100 cache-miss reads/s if each request does one cache lookup and every miss hits DB. During a full cache outage without bulkheads, up to ~2,000 fallback reads/s hit DB, **exceeding the 400 limit**. Therefore you need circuit breakers, concurrency caps, rate limits/safe stale responses, or alternative protections. This calculation excludes retries and secondary queries.

**Passing criteria:** Learners no longer equate HA with durability, measure failover impact quantitatively, classify data accurately, shield RDS during cache loss, and avoid promising guarantees stronger than the platform's actual backup/replication capabilities.

## 34. Official Documentation to Cross-Check

Before configuring production on Alibaba Cloud, verify official docs for your exact **product/edition/Region/engine version**:

- **Alibaba Cloud Tair / ApsaraDB for Redis overview:** instance architectures, managed cache types, compatibility, and feature matrices.
- **Alibaba Cloud cache high availability / automatic failover:** primary/replica, multi-zone, failover triggers, endpoint behavior, maintenance events.
- **Alibaba Cloud cache persistence / backup and restoration:** RDB/AOF or engine-specific persistence support, backup schedules, retention, restore targets, and limitations.
- **Alibaba Cloud Tair Redis Cluster / read-only replicas:** shards, proxy/cluster modes, redirect behavior, topology changes, and lag.
- **Alibaba Cloud CloudMonitor / SLS / ARMS:** metrics, alerts, instance events, and application tracing.
- **Alibaba Cloud VPC / Security Groups / RAM / KMS:** private connectivity, authentication, encryption, and least privilege.
- **Redis Documentation — Persistence:** RDB, AOF, fsync, rewrites, and trade-offs.
- **Redis Documentation — Replication / WAIT / cluster specification:** asynchronous replication, failover, hash slots, MOVED/ASK, and command compatibility.
- **Spring Data Redis / Lettuce / Jedis:** connection management, timeouts, cluster topology refresh, Spring Cache, and serialization.
- **Spring Boot / RDS / Messaging:** JDBC transactions, cache-aside, outboxes, idempotency, session design, and observability.

**Final principle:** **Failover prioritizes restoring service availability; replication and persistence reduce state loss within limits; backups/restores provide point-in-time recovery paths; business durability must start from the source of truth, transactions, and idempotency.** On Alibaba Cloud, design caches as gracefully degradable acceleration layers, measure RPO/RTO with real evidence, and prepare for scenarios where every cache key must be rebuilt.
