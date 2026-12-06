# Distinguishing Cache Write Acknowledgement from Durable Data Guarantees

> **Module:** DATA_CACHING · **Chapter:** Write Strategies
>
> A successful Caffeine or Redis write command only proves the cache processed the operation under its contract at that moment. It does not prove a business transaction committed to the authoritative source, data was durably persisted to disk, or it will survive a restart/failover. This lesson explains the boundary between **cache write acknowledgement**, **data durability guarantees**, **freshness**, and **when an API may report success**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish acknowledgements from local cache, Redis primary, replicas, persistence, and DB commits.
2. Understand why a copy subject to TTL/eviction or living in RAM does not inherently have the durability of an authoritative source.
3. Compare cache-aside, write-through, write-around, write-behind, and their respective ACK points.
4. Identify failure windows: cache ACK then DB rollback, DB commit then invalidation failure, lost network ACKs, failovers, and races.
5. Design Spring Cache, Caffeine, and Redis write paths with explicit commit, outbox, idempotency, TTL, and operational measurement policies.

## 2. One Word “Success” Can Have Many Meanings

**ACK (acknowledgement)** is a signal that a component processed or accepted a request up to the level defined by that component itself. A cache ACK does not equal a DB ACK. **Durability** is the ability to preserve committed changes across defined failure classes. **Consistency** describes validity and coherence of observed data; **visibility** describes when readers observe a new copy.

| Milestone | What Is Known on Success | What Must Not Be Inferred |
| --- | --- | --- |
| Caffeine put completes | Value was placed in the process's cache per API contract | DB commit, disk persistence, sync to other JVMs, survival across restart or eviction |
| Redis SET returns OK | Redis instance replied that it applied the write to its dataset | Replicas received it, fsynced to disk, DB committed, or key will always remain |
| Redis replica acknowledgement | Some replicas caught up to the requested replication level | Every replica persisted to disk or failover can never lose the write |
| Redis persistence synced per config | Redis layer holds corresponding recovery guarantees | Business data in DB committed, or cached value is fresh or valid |
| DB transaction COMMIT succeeds | DB source recognizes the transaction per its storage policy | All caches invalidated, or read replicas caught up |
| HTTP 200/201 to client | Application declares success under the API contract | HTTP status creates durability if code only waited for a cache ACK |

A cached value can be **fresh yet non-durable**, or **persisted yet stale**. Business safeguards must address both axes. Component names do not replace contracts: Redis can be configured with or without persistence, and DBs also have their own transaction and replication policies.

## 3. Write Sequence When DB Is the Authoritative Source

Common case: transactional data is written to the DB; cache only holds copies to lower latency and source load. A typical cache-aside design writes the source first and invalidates old copies after commit.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant D as Database
    participant C as Cache
    U->>S: Update request
    S->>D: BEGIN / UPDATE / COMMIT
    D-->>S: Commit succeeded
    S->>C: Invalidate key after commit
    alt Cache responds
        C-->>S: ACK
    else Cache fails
        C-->>S: Timeout / error
        S->>S: Record and schedule reprocessing
    end
    S-->>U: Result per source commit and API contract
~~~

If the DB committed yet Redis times out deleting the key, the business write may still have succeeded. The risk is the cache holding an old value; you need TTLs bounding staleness, monitoring, retries/outbox, or source reads on operations requiring immediate commit visibility.

Conversely, writing to cache and reporting success **before DB commit** can make a false promise:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Service
    participant C as Cache
    participant D as Database
    U->>S: Create order
    S->>C: SET order = confirmed
    C-->>S: ACK
    S-->>U: 200 OK "Saved"
    S--xD: Crash before DB COMMIT
    Note over U,D: User sees success while DB has no order
~~~

For orders, balances, or inventory used to confirm transactions, completion responses must be anchored on the authoritative source and proper transaction conditions. Cache aids fast reads/display, never replacing decision-time checks.

## 4. Redis SET OK, Persistence, and Replication

Example Redis command:

~~~redis
SET catalog:product:982 "{\"title\":\"Notebook\",\"revision\":12}" EX 300
~~~

When Redis returns **OK**, the handling instance stored the value in its dataset. **EX 300** sets a 300-second TTL; that is a key-lifetime policy, not a disk persistence guarantee. Keys can still expire, be evicted, be actively deleted, or be lost in failures depending on Redis configuration.

### 4.1. Different Persistence Mechanisms

| Mechanism | Meaning | Failure Risk |
| --- | --- | --- |
| No persistence | Maintains dataset primarily in memory | Restart can lose all Redis data |
| RDB snapshot | Saves point-in-time snapshots per configured schedule | Writes after the latest snapshot can be lost |
| AOF | Append-only log of mutating operations, enabling configured recovery | Durability depends on sync policy and disk behavior |
| AOF appendfsync everysec | Typically fsyncs roughly once per second | Crash can lose recent writes; not a hard 1-second guarantee |
| AOF appendfsync always | Attempts fsync on every write | Usually more durable, yet incurs I/O cost and is not absolute against all hardware/topology failures |

Persistence recovers **bytes**, without making cached values match the DB. If Redis durably persists revision 11 while the DB committed revision 12, the result is still stale. Enabling AOF does not replace TTL/invalidation, properly scoped keys, transactions, or permission checks.

### 4.2. Replication ACK Does Not Equal Durability

Redis replication is asynchronous in many setups. The primary can return OK before replicas receive the command. If the primary fails right afterward, failover to a lagging replica can lose an already-ACKed write.

Replica-waiting commands like **WAIT** can reduce risk in some situations by awaiting replication progress. Still, replication ACKs do not guarantee every replica fsynced or that no failover scenario can lose writes. Inspect Redis version, persistence config, timeouts, replica count, and failover strategy.

### 4.3. Timeout Does Not Mean the Command Definitely Failed

~~~mermaid
sequenceDiagram
    participant S as Service
    participant R as Redis
    S->>R: SET key = value
    R->>R: Applied write
    R--xS: OK response lost on network
    Note over S,R: Caller cannot know write outcome for sure
~~~

On a connection timeout, the command may never have reached Redis **or may have executed while its ACK was lost**. Retrying operations with side effects—like incrementing counters, deducting quantities, or allocating IDs—must never be done blindly; use idempotency, operation IDs, or revision conditions.

## 5. Caffeine Put Inside a Single JVM

Caffeine usually holds object references directly in the JVM heap. Completing a put or loader fetch applies to the local cache scope and never promotes objects into durable source data.

~~~java
// ProductView is a hypothetical application DTO.
Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .build();

cache.put("tenant:42:product:982",
    new ProductView(982L, 12L, "Notebook"));
~~~

The example requires Caffeine, Duration, and DTO imports. JVM restarts wipe local cache; other instances hold separate caches; size limits, TTL, and eviction can drop values anytime per policy. For mutable objects, avoid letting callers mutate cached references directly. A fast local call does not prove the DB committed.

## 6. Comparing Write Strategies and ACK Timing

Common labels describe **data movement paths**, not durability on their own. When reviewing a design, ask: **After which step does the application report success, and which system guarantees that step?**

| Strategy | Typical Write Flow | Point Eligible to Return Business Completion ACK | Key Risks |
| --- | --- | --- | --- |
| **Cache-aside / write-invalidate** | Write DB → commit → invalidate cache | After DB commit if contract only requires source durability | Failed/delayed invalidation; stale cache; races |
| **Write-around** | Write directly to source, do not put new value in cache | After source commit | Must handle old cache keys; subsequent reads may miss |
| **Write-through** | Synchronous write layer forwards change to cache and source | Only after authoritative source confirms required durability per contract | Two systems lack shared ACID transactions by default |
| **Write-behind / write-back** | Accept write in cache/queue → flush to source later | Before source commit, only an **accepted** ACK under defined intake guarantees | Crash before flush, backlog, lost ordering, duplicate writes |
| **Manual dual-write** | Write DB and cache via two independent calls | Depends on what is awaited; no default atomicity | Crash or timeout after one side succeeds |

**Write-through** does not inherently mean a distributed transaction. If an app writes Redis successfully and then DB rolls back, cache and source still diverge. Returning success after Redis ACK alone cannot make the name “write-through” fulfill a business promise.

### 6.1. Specific Risks of Write-Behind

Write-behind lowers synchronous write latency because it can buffer/batch updates. Yet if clients receive “permanently saved” while data resides only in RAM, crashes before flush lose updates.

**Hypothetical** example: a service handles 500 updates/sec and flushes every 20 seconds. An unflushed interval can hold roughly **10,000 updates**. Actual numbers depend on traffic, retries, and flush schedules; critically, those updates may not yet be committed at the source.

To use write-behind responsibly, specify:

1. Is ACK **accepted** or **committed**? If merely accepted asynchronously, consider returning HTTP 202 with an operation ID.
2. Is the queue/log **durable** across crashes or just a RAM buffer?
3. Are idempotency keys, per-aggregate ordering, versions, and bounded retries in place?
4. If a worker receives revision 13 before revision 12, can it overwrite newer data with older data?
5. Are there mechanisms to detect dead-letters, repeated failures, backlog, wait times, and notify users whether the task ultimately succeeded?

A durable queue makes accepted ACKs more trustworthy, yet **still does not mean the consumer has committed the business operation**. Never use write-behind to immediately “confirm” fund transfers or final inventory reservations without proper source transactions.

## 7. Failure Windows in DB and Cache Writes

### 7.1. Cache Written First, DB Written Afterward

~~~text
t0: Redis SET product:982 = revision 12  -> OK
t1: Service returns "Saved"              -> Client believes it succeeded
t2: DB UPDATE revision 12                -> Rollback/timeout
t3: DB remains revision 11; cache is revision 12
~~~

The cache exposes **data that was never committed**. Even a short TTL only bounds divergence duration without undoing the false API confirmation.

### 7.2. DB Commits First, Invalidation Fails

~~~text
t0: DB COMMIT revision 12                -> OK
t1: Redis DEL product:982                -> Timeout
t2: API returns DB commit result         -> Source persisted
t3: Request GET Redis                    -> May receive revision 11
~~~

Here, source durability and cache freshness are separate concerns. When cache is an optimization, keep the valid commit result while using invalidation retry/outbox or bounded stale TTL. Never automatically roll back an already-committed transaction solely because Redis errored, unless the architecture has an explicitly designed business compensation flow.

### 7.3. Reader Writes Old Data Back After Writer Invalidated

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant D as Database
    participant W as Writer
    participant C as Cache
    R->>C: GET K
    C-->>R: miss
    R->>D: SELECT
    D-->>R: revision 11
    W->>D: COMMIT revision 12
    W->>C: DEL K
    C-->>W: ACK
    R->>C: SET K = revision 11
    C-->>R: ACK
    Note over C: Cache holds old copy again
~~~

Even a post-commit DEL ACK does not eliminate every **stale-write race**. Strategies depend on required freshness:

- Finite TTL and measuring actual staleness if display content may lag.
- Versioned keys or trusted revision/epoch, avoiding keys from expired generations.
- Revision-conditional cache writes with **atomic** compare-and-write; when keys are deleted, comparing only against current cached values is insufficient since the revision baseline vanished. A separate revision fence/tombstone may be needed.
- Synchronize read/write flows as needed or bypass cache in transactional decisions requiring current state.

This is an **ordering and consistency** problem, not a question of whether Redis persists to disk.

## 8. Spring Cache: Annotations Do Not Create a Shared DB Transaction

Spring Cache provides `@Cacheable`, `@CachePut`, and `@CacheEvict`; they express cache operations through a `CacheManager` like Caffeine or Redis. They **do not open distributed transactions** between DB and cache. When combined with `@Transactional`, transaction/cache advice ordering, proxies, and commit timing must be checked; never assume `@CachePut` on a `@Transactional` method always runs after a successful commit.

### 8.1. Example of Post-Commit Event Invalidation

~~~java
// ProductChanged.java
public record ProductChanged(long tenantId, long productId, long revision) {}
~~~

~~~java
// ProductWriteService.java: illustrative; repository and publisher provided by application.
@Service
public class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductWriteService(ProductRepository repository,
                               ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public long rename(long tenantId, long productId, String title) {
        // Check permissions and business conditions at appropriate boundary.
        long revision = repository.renameAndIncrementRevision(
            tenantId, productId, title);
        publisher.publishEvent(new ProductChanged(tenantId, productId, revision));
        return revision;
    }
}
~~~

~~~java
// ProductCacheInvalidator.java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productViews");
        if (cache != null) {
            String key = event.tenantId() + ":" + event.productId();
            cache.evict(key);
        }
    }
}
~~~

This snippet requires Spring imports, enabled transaction management/caching, configured `CacheManager`, and a real repository. Public records and public classes belong in their own Java files. Deletion keys must match `@Cacheable` key rules, ideally via a shared key builder. With multi-instance Caffeine, evicting on one instance does not clear copies on other instances.

`@TransactionalEventListener` with phase **AFTER_COMMIT** avoids emitting invalidation when a transaction rolls back. Yet it remains an **in-process event**: the process can crash after DB commit before the listener completes. The Redis evict call can also time out; this listener does not guarantee end-to-end delivery and execution.

### 8.2. Transactional Outbox When Sync Intent Must Be Recoverable

A common pattern writes an **outbox event in the same transaction as the business change**:

~~~mermaid
flowchart LR
    A["DB Transaction: UPDATE + INSERT outbox"] --> B["COMMIT"]
    B --> C["Worker reads committed outbox"]
    C --> D["Send cache invalidation/refresh"]
    D --> E["Mark event completed"]
    D -. "Error: retry" .-> C
~~~

~~~sql
BEGIN;
UPDATE product
SET title = :new_title,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND id = :product_id;

-- Only create event if business UPDATE succeeded.
INSERT INTO outbox_event(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'ProductChanged', :product_id, :payload);
COMMIT;
~~~

The SQL is pseudocode: production implementations must check updated row counts, revision contention, transaction conditions, and exact schemas. The core principle is that **the business record and the invalidation intent commit together**. Workers can resume after crashes because the event remains in the DB.

An outbox does not create atomicity between DB and cache. Handle duplicate events idempotently, out-of-order events via revisions/sequences, retries with backoff, dead-letters, backlog alerts, and invalidation lag. The API may return success after DB commit **before** the cache converges; allowable stale duration must still be defined explicitly.

## 9. HTTP API Contract: Saved, Accepted, or Outcome Uncertain?

An HTTP status code does not create business guarantees by itself. Design response semantics around the **milestone genuinely completed**:

| Response | Appropriate Contract | What to Avoid |
| --- | --- | --- |
| **200 OK / 201 Created** for completed writes | Confirmed commit at authoritative source; business preconditions and concurrency errors fully checked | Returning success because Redis or Caffeine accepted the write |
| **202 Accepted** for async tasks | Request accepted per published queue/log durability level; returns operation ID and status lookup API | Returning Accepted while holding request only in volatile RAM yet promising guaranteed execution |
| **409 Conflict** | Version/business precondition conflict detected at source | Blind infinite retries overwriting another user's changes |
| **Timeout or 5xx error** | Caller may not know whether operation actually committed | Treating timeout as proof of no commit and blindly resending non-idempotent requests |

Example order creation: DB commit succeeds yet response is lost on the network. If the client resends without an idempotency key/operation ID tied to a durable record, the system can create a duplicate order. A temporary TTL marker in Redis is not a sufficient sole duplicate-order guard when the business source demands strong guarantees.

When the contract is **accepted**, clients must distinguish pending, committed, failed, and cancelled states. Storing acceptance in a durable queue still does not mean the worker completed the task; it is a traceable state transition.

### Illustrative Status Convention

~~~text
POST /orders
Idempotency-Key: request-45

Synchronous response:
  201 Created       -> order committed in DB

Or asynchronous response per contract:
  202 Accepted      -> operation ID persisted durably enough
  GET /operations/{id}
      PENDING       -> waiting to process
      SUCCEEDED     -> business transaction committed
      FAILED        -> incomplete with reason
~~~

Returning `SUCCEEDED` must depend on the business source, not the presence of a cache key. Durability of the queue, status store, and recovery capability must be evaluated accordingly.

## 10. Durable Commit Does Not Guarantee Immediate Fresh Reads

Consider state right after a writer commits:

~~~text
Primary DB: revision 25  (committed)
Redis L2:   revision 24  (not yet invalidated)
Caffeine L1 revision 23  (on instance A)
~~~

The user just edited a product name, yet a read hitting L1 can still observe revision 23. **DB durability and read-your-writes through cache are separate contracts.** Mitigations:

1. **Return fresh data directly in the write response** when appropriate, instead of re-reading cache.
2. **Bypass L1/L2 and read the right source post-commit** for reads needing read-your-writes.
3. **Multi-tier invalidation** post-commit; track whether other Caffeine instances, Redis, or HTTP/CDN hold copies.
4. **Trusted revision/epoch-keyed entries** or revisioned values to avoid returning stale copies past bounds.
5. **Monitor sync lag** and test across multiple instances, not just one local JVM.

Even when bypassing Redis/Caffeine, reading from a lagging **read replica**, asynchronously updated search index, or cached upstream API can still return stale data. “Force source read” must specify which source and consistency level. For strong transactional needs, a primary read still does not replace conditional checks inside an atomic write transaction.

### TTL, Eviction, and Persistence Serve Different Purposes

- **TTL** caps how long a cached copy may exist under policy; does not ensure immediate fresh data on expiration if the loading source lags.
- **Eviction** drops keys before TTL under memory pressure; the next read misses.
- **Invalidation** actively removes copies known to be stale after updates; requires handling races and multiple tiers.
- **Persistence** recovers Redis bytes per configuration; does not fix missing tenants, bad serializers, or stale caches.
- **Replication** adds Redis copies; does not by default share DB commit/durability boundaries.

For high-write-frequency data, measure both invalidation cost and post-update misses. When write frequency approaches read frequency, caching may add little value due to constant deletes or overwrites.

## 11. RPO, RTO, and Acceptable Loss Scope

To make “durable” measurable, define failure boundaries:

- **RPO (Recovery Point Objective):** target maximum acceptable data loss, often expressed in time or data volume.
- **RTO (Recovery Time Objective):** target time to recover to acceptable operational service.
- **Durable ACK boundary:** milestone after which the API may confirm completion of a business operation.
- **Staleness budget:** maximum acceptable lag of cache-served data relative to the authoritative source.

| Component | Is Loss on Restart Tolerable? | Design Direction |
| --- | --- | --- |
| Committed orders, payments, balances in DB | Normally no, per core business contract | Appropriate transactions, backups, durability/recovery, and testing |
| Redis storing regenerable projections | Usually tolerable to lose cache | Controlled cold-start, DB QPS limits, stampede protection |
| Caffeine inside a single JVM | Usually tolerable to lose cache on instance restart | Selective warmup, heap caps, max size, and TTL |
| Committed yet unemitted outbox events | May delay but must not silently lose processing intent | Retries, idempotency, backlog age monitoring |
| Write-behind queue awaiting DB commit | Depends on accepted/committed contract | Durable queue, status logs, and matching RPO |

A system may treat Redis as an authoritative source in a separately evaluated design, in which case Redis transactions, persistence, replication, backups, consistency, and RPO/RTO must be analyzed like a primary database. You cannot simply enable AOF and claim all guarantees of a transactional DB.

## 12. Testing Failures at Critical Windows

The happy path only shows operations work when every component is healthy. Durability guarantees must be tested by injecting failures at each boundary:

| Scenario | Expected Outcome to Verify When DB Is Source |
| --- | --- |
| Cache SET succeeds, DB rolls back | Never ACK durable success; never treat uncommitted data as persisted |
| DB commit succeeds, Redis DEL times out | DB remains authoritative; mechanism bounds and repairs stale cache |
| Crash post-commit before Spring `AFTER_COMMIT` listener | If invalidation cannot be lost, outbox/durable events process after restart |
| Redis SET applied, network ACK lost | Safe retry, no duplicate side effects |
| Redis primary fails before replica catches up | Analyze write loss per topology; business data does not depend on cache copy |
| RDB/AOF unsaved, Redis restarts | Cache may vanish; system reloads within load limits |
| Write-behind worker crashes after accepted, before DB commit | Recover from durable queue if execution was promised; never falsely report committed |
| Event revision 13 arrives before revision 12 | Prevent revision 12 from overwriting revision 13 when monotonicity is required |
| Reader loads old revision, writer commits + DELs, reader SETs back | TTL or version/fencing keeps within staleness budget |
| Caffeine instance A evicted, B has not | B serves old copy only within contract limits or via multi-node invalidation |
| Client times out post-DB commit and retries | Business operation not repeated thanks to source idempotency |
| Immediate post-commit read hits lagging replica | System routes to source guaranteeing read-your-writes when required |

During testing, collect timestamps for DB commits, cache ACKs, outbox states, revisions, HTTP responses, and fault-injection points. Observing only HTTP 200/500 hides how far a write actually progressed.

## 13. Measuring Effectiveness and Reliability of the Write Strategy

| Group | Recommended Metrics | Meaning |
| --- | --- | --- |
| Authoritative source | DB commit success/failure, rollbacks, transaction latency, version conflicts | Confirms business data actually persisted |
| Cache write | SET/PUT/DEL success/error, timeouts, p95/p99 write latency | Separates cache ACK from DB commit |
| Post-commit sync | Outbox pending count, oldest event age, retries, invalidation lag | Detects stuck events and convergence delay |
| Freshness | Revision gap, out-of-budget stale reads, read-your-writes violations | Checks correctness against contract |
| Recovery | Redis failover outcomes, cold-start miss bursts, source QPS, recovery time | Checks if cache loss triggers cascading failure |
| Efficiency | Hit rate, DB QPS, RAM, evictions, serialize/deserialize cost | Verifies cache still saves cost despite writes/invalidations |
| Write-behind | Queue lag, uncommitted writes, dead-letters, retry age | Prevents accepted ACKs from masking unfinished work |

Metric names must reflect the exact tier: e.g., **source_commit_success**, **cache_write_success**, **invalidation_processed**, **outbox_pending**. Never lump Redis SET and DB COMMIT under one generic “write_success” metric. Avoid placing full cache keys, tokens, or personal data in metric labels due to cardinality explosion and data exposure risks.

### Example Load Calculation on Total Cache Loss

Suppose an API handles 2,000 read requests/second at a 90% hit rate, with one source read per cache miss. Normally this path generates roughly **200 source reads/second**. If a Redis restart wipes every entry, many reads can miss concurrently and the source can face nearly **2,000 reads/second** until keys refill.

These are **illustrative figures**; actual load depends on hot keys, coalescing, TTL, and source caching. Accepting loss of Redis cache still demands single-flight, selective warmup, rate limits, timeouts, and concurrency caps to avoid cache stampedes during recovery.

## 14. Practice Scenarios

### A. Redis Returns OK Yet the Order Vanishes

An app writes order state to Redis, returns HTTP 200, and plans for a worker to write to the DB. The worker crashes before commit and Redis also restarts.

**Analysis:** The API used a cache ACK in place of a durable business commit. If the contract requires the order to exist reliably once confirmed, return completion only after source commit. If async writes are required, use a durable queue, operation IDs, and separate accepted from committed states.

### B. DB Commits Yet the Screen Still Shows the Old Price

DB commits new price revision 8, Redis DEL fails, and one Caffeine instance holds revision 7.

**Analysis:** DB durability succeeded while cache freshness failed. Add retries/outbox for invalidation, TTL, read-after-write protection, and revision tracking. Never roll back the DB simply because cache errored unless business compensation requires it.

### C. Enabling AOF Makes Redis a Transactional DB?

A team enables Redis AOF `appendfsync always`, assumes every SET OK equals a DB transaction guarantee, and removes source write controls.

**Analysis:** AOF affects byte recovery inside Redis; it does not automatically provide consistency, transaction semantics, replication/failover guarantees, authorization, concurrent write ordering, or backups. Use Redis as an authoritative source only when the architecture has been explicitly evaluated against all defined objectives.

### D. ACK Lost Yet Data Committed

A client sends a create-payment command. The DB commits yet the response drops; the client automatically retries.

**Analysis:** Timeouts create uncertainty at the client. You need an idempotency key/operation ID verified at a source with matching durability to retrieve the committed outcome. A short-lived cache marker is insufficient to prevent duplicate writes in all cases.

## 15. Write-Path Design Checklist

- [ ] Identified the authoritative data source and which data may be lost when cache is empty.
- [ ] Explicitly stated whether API ACK means **accepted**, **committed**, or merely **cache updated**.
- [ ] Avoided confusing Caffeine put / Redis SET OK with DB commit or persistence/replication.
- [ ] Chose cache-aside, write-around, write-through, or write-behind matching durability requirements.
- [ ] Defined step ordering, rollback handling, timeouts, mid-step crashes, and client retries.
- [ ] Enforced idempotency, revisions/epochs, and rules against regression on out-of-order events.
- [ ] Implemented post-commit invalidation, TTLs, evictions, and multi-tier cache handling.
- [ ] If using an outbox/queue, defined durability, retries, backlog limits, dead-letters, and completion status.
- [ ] Tested Redis loss, failovers, cold cache starts, read-after-write, and stale-write races.
- [ ] Defined RPO, RTO, and staleness bounds per business operation.
- [ ] Measured DB commits, cache ACKs, sync errors, freshness, capacity, and source load separately.

**Key takeaway:** **A cache ACK answers “to what extent did the cache process the write request?”; a durable commit answers “how is business data preserved per commitment during failures?”.** A successfully cached value can still expire by TTL, be evicted, vanish on failover, or never have committed at the DB. Anchor business confirmation at the authoritative source and treat cache synchronization as a separate flow to manage, monitor, and recover.
