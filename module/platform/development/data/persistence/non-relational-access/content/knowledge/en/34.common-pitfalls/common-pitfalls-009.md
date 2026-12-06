# Using Redis as the System of Record Without Evaluating Durability and Eviction

## 1. Context and Nature of the Pitfall

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn how to read and write across MongoDB, Redis, Cassandra, and Neo4j while weighing consistency, indexes, transactions, scaling, and error handling. A tempting mistake is seeing Redis's ultra-low read/write latency, rich data structures, and optional persistence, and assuming every acknowledged write to Redis is durably stored as required by the business system.

For example, an ordering service writes directly to Redis:

~~~text
SET order:10042 {"customerId":"C17","amount":275000,"status":"PAID"}
→ OK
→ Return HTTP 201 Created
~~~

The application treats Redis as the **system of record**: if this key disappears, the order cannot be reconstructed from any independent source. This setup can run smoothly for months in testing. Yet if configured with memory-pressure key eviction, key expiration, persistence that misses acceptable data-loss bounds, or a primary failure before replication and durable writes complete, an order already confirmed to the user can vanish.

**Redis can be operated as a primary database in suitable scenarios**, but that decision requires an explicit contract for durability, capacity, recoverability, and acceptable data loss. The mistake to avoid is **failing to verify that contract before treating a successful write response as business completion**.

### Questions You Must Answer Before Making Redis the System of Record

| Question | Significance |
| --- | --- |
| If a key disappears completely, can it be rebuilt from another source? | Distinguishes regenerable caches from irreplaceable source data |
| When Redis acknowledges a write, where does the data live? | Primary RAM, AOF/RDB file, replica, or independent backup |
| How many recently acknowledged writes can be tolerated as lost? | **RPO** (*Recovery Point Objective*) |
| How long can the service stay down while recovering? | **RTO** (*Recovery Time Objective*) |
| What happens when RAM fills up or disk runs out? | Key eviction, failed writes, persistence errors, or service disruption |
| Are TTLs, key deletions, and failovers strictly controlled? | Prevents policy-driven data loss rather than single coding bugs |
| Have restores from backup actually been tested? | Having backups does not guarantee recoverability |

RPO and RTO must align with business needs. For product-page caches, losing every key may be acceptable. For payment history, orders, or account balances, losing even one acknowledged write can have severe consequences; the system needs matching guarantees, testing, and independent reconciliation.

## 2. Distinguishing TTL, Eviction, and Persistence

These three concepts address separate problems and are frequently conflated:

- **TTL/expiration:** a key carries a time-to-live; Redis can delete it upon expiration even with plenty of free RAM. This is a lifecycle rule set by application logic or operations.
- **Eviction:** when memory hits configured limits, Redis can proactively drop keys according to a policy to free space for new writes. Which keys get dropped depends on the policy, not directly on their business value.
- **Persistence:** the mechanism recording in-memory state to storage for reloading after restarts. It does not prevent keys from expiring by TTL, getting evicted, or being intentionally deleted prior to persistence snapshots.

Example:

~~~text
SET user:42 "..." EX 3600   # Key expires automatically after 3,600 seconds
SET user:43 "..."           # No TTL set by this write command
DEL user:43                 # Explicit deletion
~~~

Even with AOF and replicas enabled, `SET` with `EX` intentionally expires the key; deleting a key is also a state change recorded into recovery logs. Therefore, **enabling persistence does not make a TTL key permanent**.

### Common Eviction Policies

| Policy | Behavior at Memory Limit | Impact on Primary Data |
| --- | --- | --- |
| **noeviction** | Rejects writes requiring additional memory per Redis rules; other commands may proceed | Prevents eviction-driven key loss, yet forces handling write errors and memory pressure |
| **allkeys-lru / allkeys-lfu** | May evict any key via approximated LRU/LFU | Extremely dangerous if keys are the sole copy |
| **allkeys-random** | Evicts keys randomly | Unsuitable for data that must not be lost |
| **volatile-lru / volatile-lfu** | Picks only among keys with an expiration set | Business keys carrying TTLs can still disappear early |
| **volatile-ttl / volatile-random** | Picks among TTL keys per policy rules | Having a TTL does not guarantee survival until expiration |

Policy names and supported options vary across versions, deployment modes, and Redis-compatible services. In real systems, inspect the **live running configuration on every node** instead of trusting defaults from an online snippet.

**Easily missed detail:** `noeviction` guards against policy-based memory eviction, yet does not block `DEL`, `EXPIRE`, existing TTLs, persistence/failover loss, or rejected writes under out-of-memory conditions. Nor are `volatile-*` policies a shield for primary data: if too few TTL keys exist to free memory, writes still fail.

## 3. Redis Persistence: What Do RDB and AOF Actually Provide?

Redis typically holds and processes data in RAM; durable storage must be configured, monitored, and verified against recovery targets.

| Mechanism / Config | High-Level Behavior | Residual Risk |
| --- | --- | --- |
| **Persistence disabled** | After restart, no persisted dataset reloads | Total data loss for that process unless rebuilt elsewhere |
| **RDB snapshots** | Periodically saves point-in-time snapshots | Loses writes since the last snapshot; loss window depends on schedule and crash timing |
| **AOF, fsync everysec** | Logs mutations and requests disk sync roughly every second | Typically risks losing the last ~1s of writes on crashes; real window depends on OS, storage, and failure mode |
| **AOF, fsync always** | Requests durable sync more frequently | Higher latency and I/O cost; still requires evaluating hardware, OS crashes, failover, and backups |
| **AOF, fsync no** | Leaves flush timing to the OS | Harder-to-bound data-loss window |
| **RDB + AOF** | Combines snapshots and append log | Broadens recovery options; does not remove eviction, TTL, write-error, or failover risks |

**Note on acknowledgments:** receiving `OK` from `SET` must never be interpreted automatically as guaranteeing data sits safely on durable disk, reached replicas, and survives with RPO = 0. Actual guarantees depend on Redis version, fsync settings, storage hardware, replication mode, and application error handling. AOF rewrites and RDB snapshots also consume I/O and disk space; monitoring persistence success metrics is mandatory.

Sample configuration for **test-environment evaluation**:

~~~conf
# Purpose: exploring behavior, not a blanket production default.
appendonly yes
appendfsync everysec
maxmemory-policy noeviction
~~~

Here, AOF `everysec` does **not** guarantee zero write loss near crashes. `noeviction` does **not** guarantee every write succeeds. Decide whether to add RDB snapshots, size memory and disk budgets, pick off-node backup locations, and schedule restore drills against the real deployment.

If business rules mandate “zero loss of any confirmed transaction”, evaluate the entire commit-acknowledgment and recovery architecture rather than merely flipping `everysec` to `always`.

## 4. Replicas, Sentinel, and Cluster Do Not Replace Durability

Replication improves availability and enables failover, yet in many Redis modes, primary-to-replica replication is **asynchronous**. A write can be acknowledged to the Java client before every replica receives it. If the primary dies immediately afterward, the promoted replica may lack that write.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant P as Redis primary
    participant R as Redis replica
    J->>P: SET order:10042 ...
    P-->>J: OK
    Note over J: Application confirms order
    Note over P,R: Replica has not caught up yet
    Note over P: Primary fails
    R-->>J: Promoted to new primary
    Note over R: order:10042 may be missing
~~~

Distinguish clearly:

- **Replication** copies data across nodes; it does not implicitly flush to disk.
- **Sentinel** monitors and orchestrates failover in matching topologies; it does not provide a consensus commit guaranteeing zero write loss.
- **Redis Cluster** shards keys and supports failover, yet adding nodes does not eliminate data-loss windows during primary promotion.
- **`WAIT`** waits for a count of replicas to acknowledge receiving prior writes on the connection; receiving replication **does not** equal fsynced durability and does not turn the system into strongly consistent storage across all failures.
- Some versions offer AOF-ack options on involved nodes, yet you must still verify exact version semantics, command limits, failover behavior, and RPO in your real environment.

Never equate replica count with backup count. Replicas faithfully propagate accidental deletes, expired keys, and corrupted writes; independent backups retain multiple restore points and must undergo restore drills.

## 5. A Common Incident Chain in Java Applications

Suppose a Spring Boot ordering service uses Redis as its system of record:

1. Order `10042` is written via `SET` and the API returns HTTP 201.
2. Redis has a memory cap with `allkeys-lru`; under rising traffic, key `10042` gets evicted.
3. `GET` returns `nil`; the service interprets this as “order does not exist” and prompts the customer to re-order.
4. If payment or shipping events already fired from another service, the system suffers **cross-service drift** and duplicate orders.

Another chain occurs when a replica lags behind recent writes during failover. Even under `noeviction`, newly acknowledged writes can vanish if durability/recovery configurations fail to uphold the contract.

These failures rarely surface in single-threaded small-data tests. They require testing under memory pressure, node restarts, failovers, disk exhaustion, or network partitions between primary and replicas.

### Why Retries Do Not Always Fix It

When a Redis write times out, the app may not know whether the command executed. Blindly retrying `INCRBY` balance changes or side-effecting status updates can apply them twice. Business data needs **idempotency keys**, version checks or explicit update conditions, and reconciliation for uncertain outcomes.

When data was evicted, retrying `GET` cannot reconstruct lost data if no authoritative source exists elsewhere. Calling Redis again on `nil` is not a data recovery strategy.

## 6. Better Design When Redis Acts as Cache

For durable orders, a common architecture uses **MongoDB as system of record** and Redis as a **regenerable cache**. Cassandra or another database can also serve as the primary store when its data model, consistency, and durability fit requirements. Neo4j fits graph-centric data and queries; no single DBMS fits every domain.

~~~mermaid
flowchart LR
    A[Java Order Service] -->|Write confirmed order| B[(MongoDB system of record)]
    A -->|Preferential read| C[(Redis TTL cache)]
    C -->|Cache miss or error| A
    B -->|Fallback read on cache miss| A
    B -->|Outbox / CDC on updates| D[Cache invalidator]
    D -->|Delete stale cache| C
~~~

The critical operational rule is **return success only after the system of record meets required write acknowledgment**. Cache updates may fail while primary data stays safe. Updates need invalidation aligned with primary changes; best-effort cache deletes right after writes still leave race windows, so consider outbox/CDC, versioned keys, and bounded TTLs depending on read consistency goals.

### Java Example With MongoDB Sync Driver and Lettuce

This snippet illustrates **creating and reading an order**; updates, overwrite guards, and post-update cache sync require separate logic matching chosen consistency rules.

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import io.lettuce.core.api.sync.RedisCommands;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

public final class OrderStore {
    private final MongoCollection<Document> orders;
    private final RedisCommands<String, String> redis;

    public OrderStore(MongoDatabase db, RedisCommands<String, String> redis) {
        this.orders = db.getCollection("orders")
                .withWriteConcern(WriteConcern.MAJORITY.withJournal(true));
        this.redis = redis;
    }

    public void create(String orderId, String customerId, long amountCents) {
        Document order = new Document("_id", orderId)
                .append("customerId", customerId)
                .append("amountCents", amountCents)
                .append("status", "CREATED");

        // MongoDB is the system of record. If insert fails, do not
        // confirm order creation.
        orders.insertOne(order);

        // Cache write is an optimization; Redis errors do not lose the order.
        try {
            redis.setex("cache:order:" + orderId, 120, order.toJson());
        } catch (RuntimeException cacheError) {
            // Production: log with context and increment cache_write_failed metric.
            System.err.println("Cache write failed for order " + orderId);
        }
    }

    public Document findById(String orderId) {
        String cacheKey = "cache:order:" + orderId;
        try {
            String json = redis.get(cacheKey);
            if (json != null) {
                return Document.parse(json);
            }
        } catch (RuntimeException cacheError) {
            // Production: log and metric; fall back to system of record.
        }

        Document order = orders.find(eq("_id", orderId)).first();
        if (order == null) {
            return null;
        }

        try {
            redis.setex(cacheKey, 120, order.toJson());
        } catch (RuntimeException cacheError) {
            // Cache failure still lets us return MongoDB data.
        }
        return order;
    }
}
~~~

**Limitations of this example:** MongoDB majority write concern with journaling illustrates one step in a durability contract; you still need MongoDB replication, backups, operations, and failover/restore testing. Naive cache-aside can serve stale values under concurrent updates; workflows needing stronger consistency need source-of-truth reads, cache versioning, or durable invalidation. Do not use this snippet as-is for financial transactions without transactional guards, idempotency, and cross-service reconciliation.

## 7. If Redis Truly Is the System of Record

There are valid cases where Redis is the primary store by design: ultra-low-latency hot data, specialized state, or domains accepting bounded loss windows. In those cases, teams must **decide and verify** the following instead of relying on defaults:

| Aspect | Decision to Document |
| --- | --- |
| Data classification | Which keys are primary, which are regenerable, which allow TTLs |
| Eviction | Policy prohibiting primary-key eviction under RAM pressure; OOM write handling |
| Memory | Data budgets, overhead, fragmentation, client buffers, fork/rewrite headroom |
| Persistence | RDB/AOF/fsync settings, persistence failure alerts, crash/restart tests |
| HA and replication | Replica counts, topology, failover, catch-up windows, possible write loss |
| Backups | Isolated backups, versioning/retention, accidental-delete protection, restore tests |
| Recovery | Restore runbooks, RPO/RTO drills, reconciling missing post-failover writes |
| API | Handling timeouts, OOM errors, duplicates, idempotency; never acking early |
| Observability | Alerts on rising evictions, persistence failures, replication lag, high memory/disk, write errors |
| Config changes | Access control and auditing for TTL, maxmemory, eviction, AOF, backup, or topology edits |

**Isolate workloads:** whenever possible, run separate Redis deployments for primary data and caches. Inside a shared instance, an `allkeys` eviction policy can drop critical keys; key prefixes do not isolate memory pressure. In Redis Cluster, budget and monitor **every shard**, as individual shards can exhaust memory first.

**Capacity planning:** never allocate 100% of physical RAM to `maxmemory`. Persistence needs fork/copy-on-write and rewrite headroom; replica/client buffers, allocator fragmentation, and the OS also need room. Under `noeviction`, approaching capacity shifts Redis from “fast” to “rejecting writes”. Preventing silent eviction does not guarantee writes keep succeeding.

**Key protection:** keyspace rules must cleanly separate non-TTL primary keys from temporary TTL keys. Never wrap all writes in a blanket decorator/middleware applying `EXPIRE`. Audit `SET` TTL flags, `EXPIRE`, `DEL`, `RENAME`, `UNLINK`, and key-mutating Lua scripts.

## 8. Checking Configuration and Metrics Before Go-Live

In test environments or where authorized, inspect via `redis-cli`:

~~~sh
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET save

redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO stats

redis-cli TTL order:10042
redis-cli EXISTS order:10042
~~~

`CONFIG GET` may be restricted on managed Redis services; use the provider's config views and metrics instead. Never extrapolate production cluster behavior from a local development config.

| Signal Group | Example Redis Fields or App Metrics | What to Detect |
| --- | --- | --- |
| Memory | `used_memory`, `used_memory_peak`, `used_memory_rss`, `maxmemory`, allocator fragmentation | Approaching capacity, RSS exceeding budget |
| Eviction / TTL | `evicted_keys`, `expired_keys`, sample key TTLs | Keys vanishing due to memory pressure vs. TTL |
| Persistence | `aof_last_write_status`, `aof_last_bgrewrite_status`, `rdb_last_bgsave_status`, rewrite/save states | Persistence failing or stalled |
| Replication | `role`, `master_link_status`, `master_repl_offset`, replica lag | Replicas lagging behind or disconnected |
| App errors | Redis timeouts, OOM errors, cache miss rates, write errors | App falsely acking writes or retry storms |
| Business quality | Missing orders, mismatched records, compensating events | Whether data loss impacted users |

Counters like `evicted_keys` and `expired_keys` are **cumulative**; watch their rate of increase over time rather than raw totals alone. A spike in `expired_keys` is normal for caches yet alarming for primary data. `INFO` fields and metric names vary by Redis version, config, and cloud provider; verify actual fields on your target system.

Sample alerting policy: fire an alert if **`evicted_keys` increases** on any primary-data deployment, alert immediately on persistence errors, warn when memory/disk headroom crosses thresholds, and halt business confirmations if required write guarantees can no longer be met. Base thresholds on real load and SLOs, not arbitrary numbers.

## 9. Testing Failure, Recovery, and Reconciliation

Do not stop at `SET` then `GET`. Test in an isolated environment with synthetic data, monitoring, and reproducibility:

1. **Baseline:** write a set of identifiable, checksummed keys, recording when the app acknowledged success.
2. **Memory pressure:** drive load near memory limits across candidate eviction policies; observe lost keys, write errors, and Java client behavior.
3. **TTL:** create keys with and without expirations; verify `expired_keys` and confirm primary keys never receive unintended TTLs.
4. **Restart/crash:** kill processes at various points after writes; measure acknowledged writes missing after persistence recovery.
5. **Failover:** induce replication lag then promote a replica in test; count acknowledged writes absent on the new primary.
6. **Disk fault:** simulate full disks or persistence failures; verify the app does not hide errors if durability is mandatory.
7. **Backup/restore:** restore onto a clean cluster; measure duration, key counts, drift, and integrity, ensuring restores never overwrite healthy live data.
8. **Idempotency:** inject timeouts after Redis executes yet before Java receives replies; prevent duplicate mutations on retry.
9. **Reconciliation:** compare against independent event logs or ledgers where available, identifying records needing replay or manual repair.

To measure data loss, build a reference log of **writes acknowledged as successful by the application** and compare post-recovery state against it. Unacknowledged in-flight writes belong in an uncertain category tracked separately. Compare observed RPO and RTO against published targets per data class.

Never run destructive fault commands like `FLUSHALL`, `SHUTDOWN`, or network cuts in production merely to test. Conduct fault injection in isolated environments or approved game-day drills.

## 10. Misconceptions to Correct Immediately

| Misconception | Reality to Understand |
| --- | --- |
| Redis is fast, so it fits as sole storage for all data | Low latency does not prove durability or recoverability |
| `SET` returning `OK` means data sits safely on disk and replicas | Verify persistence settings, replication, and acknowledgment contracts |
| Having replicas prevents write loss | Replication can lag; failovers can promote replicas missing recent writes |
| Enabling AOF makes data loss impossible | Fsync policies, disk failures, recovery, and failovers still carry risk |
| `noeviction` eliminates memory errors | Writes still fail when memory runs out |
| Snapshots/backups preserve TTL-expired or deleted keys | Backups capture point-in-time state; understand key lifecycles |
| `volatile-lru` protects all non-TTL keys from any loss | Only narrows eviction candidates; does not stop crashes, persistence faults, or explicit deletes |
| Sharing one Redis instance for cache and primary data is safe with prefixes | Prefixes do not isolate memory eviction, performance, or node failures |
| Retrying every write error suffices | Timeouts yield uncertain states; non-idempotent commands duplicate effects |

## 11. Hands-On Exercise for Java and Redis

Design two variants of an order tracking service:

- **Variant A:** store orders solely in Redis; specify eviction policy, TTLs, persistence, replication, backups, OOM behavior, and RPO/RTO. Test restarts/failovers and report acknowledged writes lost after incidents.
- **Variant B:** use MongoDB as system of record and Redis as a 2-minute TTL cache; measure cache hit/miss rates, fallback reads, response times, and data quality when Redis stops. Add invalidation for order updates and state any remaining staleness window.

Submit a comparison table across: **data regenerability, RPO/RTO compliance, behavior when RAM fills, write errors, operational cost, latency, and restore verification**. Trigger at least one Java-visible failure (timeout or OOM) and one data loss failure (TTL/eviction or un-replicated write). Clearly distinguish permanent data loss from temporary availability degradation.

**Technical conclusion:** Redis does not become durable storage merely because it has write commands and persistence options. When choosing it as a system of record, prove data retention, memory-full handling, and real-fault recovery. When using it as a cache, always maintain a fallback read path from the system of record and manage cross-store consistency deliberately.
