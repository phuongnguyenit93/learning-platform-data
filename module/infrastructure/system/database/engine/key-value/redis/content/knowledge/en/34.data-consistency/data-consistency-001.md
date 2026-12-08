# Identifying the Source of Truth and Redis's Role

## 1. Why Must You Identify the Source of Truth?

In a system that has both Redis and another database, the same data may appear in multiple places. For example, the price of product 42 is stored in PostgreSQL for order management and simultaneously stored in Redis to answer product-view requests quickly. When the two values differ, the system must have a clear rule to decide **which value is authoritative** and **which side must be corrected to match the other**.

That rule is the core of the concept of **source of truth (authoritative source)**. A source of truth does not necessarily have to be a single server, a single SQL table, or a single technology. It is **the component or process recognized by the system as having the authority to decide the correct state of a data type at a defined point in time**.

In the **DATABASE_ENGINE_KEY_VALUE_REDIS** module, Redis provides Strings, Hashes, Sets, Sorted Sets, and Streams; it has TTL, RDB/AOF, replication, clustering, and Java clients. These features are very useful, but they do not automatically decide whether Redis should be a cache or the primary system of record. The same Redis deployment can serve as a product cache, store sessions, manage quota counters, and transport event Streams. **The role of each key group must be defined separately**.

This lesson helps you:

1. Accurately name the source of truth for each piece of business data, even when multiple copies coexist.
2. Choose Redis as a cache, an ephemeral state store, a primary data store, or an event transport component under specific conditions.
3. Establish write paths, read paths, cache invalidation mechanisms, consistency levels, and acceptable data loss bounds.
4. Analyze partial failures across Redis, the database, workers, and the Java application.
5. Design a reconciliation, recovery, and evidence plan proving that data remains correct after an incident.

## 2. Distinguishing Commonly Confused Concepts

| Concept | Question to answer | Example |
|---|---|---|
| **Source of truth** | When a conflict occurs, which state is used as the authoritative baseline? | The price table in a relational DB with a business version |
| **System of record** | Which system records and preserves business state that must be persisted long-term? | The order DB updated via transactions |
| **Replica** | From which source does the copy receive changes, and how much lag does it have? | A Redis replica receiving data from a primary |
| **Cache** | Where can the data be discarded and regenerated from? | A key storing product description JSON in Redis |
| **Projection / read model** | From which events or records is the data computed? | A Sorted Set leaderboard derived from confirmed transactions |
| **Event source** | Which component stores the change history that needs to be replayed? | A durable event log or a Stream governed according to RPO |
| **Ephemeral state** | To what extent does losing or expiring the state affect the business? | Rate-limit tokens for a 60-second window |
| **Backup** | To what point in time can the state be restored? | A tested RDB/AOF backup that has been trial-restored |

**Source of truth is a data semantics role. Primary is a role in the Redis topology.** A Redis primary has the authority to accept writes within a replication group, but it is not automatically the source of truth for every key; if a key is copied from a business DB, the DB may still be the source of truth.

Nor can the source of truth be determined merely by asking "which copy has the latest timestamp?". Clocks across machines can drift; two update streams can carry different semantics. For balances or inventory, taking the last-written value by arrival time can lose valid transactions. Authority usually rests on transactions, business versions, event ordering, or a pre-designed conflict-resolution policy.

## 3. Source of Truth Is a Contract, Not Just a Label

To designate a component as the source of truth for data X, explicitly specify:

- **Who may write X?** A service, a DB transaction, a worker, or multiple writers?
- **When is a write acknowledged?** When Redis returns OK, when the DB commits, when a durable log accepts the event, or after both are updated?
- **Who may read X?** Read directly from the source of truth, read via Redis cache, read from a replica, or from a projection?
- **When two copies diverge, which one wins?** By version, by transaction order, by event log, or requiring operator intervention?
- **Where can X be regenerated from?** From the main table, a backup, an outbox, events, or is it non-regenerable?
- **Is losing X acceptable?** RPO, RTO, how long stale data is allowed to appear, and the impact on users.
- **How is write authority transferred?** During failover or migration, is there a fencing mechanism so that both sides do not simultaneously think they are the source of truth?

Minimal documentation template:

| Attribute | Example: product price |
|---|---|
| Entity | ProductPrice |
| Source of truth | Relational DB, `products` table |
| Write owner | CatalogService |
| Write constraint | DB transaction, monotonically increasing version |
| Redis | JSON String `catalog:product:42:v1`; read-serving projection |
| Read path | Redis hit; miss loads from DB |
| Cache update | Invalidation via outbox after DB commit |
| Staleness level | Separate bounded limit for UI; checkout step verifies price against transactional source |
| Recovery | Delete Redis key and reload from DB |
| Reconciliation | Compare DB records/versions against sampled cache keys |

When this contract is applied, engineering teams know when Redis and the DB disagree to fix the cache copy from the authoritative record rather than guessing which value is newest.

## 4. Roles Redis Can Assume

### 4.1. Redis as a Regenerable Cache

This is a common usage: Redis holds a fast-read copy, while the authoritative data resides in another database or service.

~~~mermaid
flowchart LR
    W[Write application] --> D[(Source DB: source of truth)]
    D --> E[Change events / outbox]
    E --> I[Invalidate or update cache]
    I --> R[(Redis: copy)]
    A[Read application] --> R
    A -->|Cache miss| D
~~~

Examples: product details, article lists, DB-managed configuration, reloadable profiles. If Redis loses all keys, the system can reload data from the source of truth, though increased load or cache stampede must be accounted for.

Design implications:

- Do not allow modifying data only in the cache and treating it as a business change.
- TTL, eviction, and cache flushes are acceptable if the source data remains intact and the system is prepared for misses.
- The Redis copy may become stale; you must define an acceptable staleness threshold, an update/invalidation path, and how to repair drift.
- Redis backups may speed up startup, **but they do not replace backups of the source of truth**.

### 4.2. Redis as an Authoritative Ephemeral State Store

Some state exists only in Redis. Within its validity window, Redis is the place that decides valid state; losing keys may cause acceptable or unacceptable behavioral changes depending on the business domain.

Examples:

- **Sessions** stored in Strings/Hashes with a TTL. Redis can be the source of truth for active sessions; if Redis loses sessions, users must log in again.
- **Rate limiters** counting requests in a time window. Redis decides whether short-term quota remains; losing counts may re-grant quota or cause rejections.
- **Presence** marking users online for a short duration. Data can be regenerated via heartbeats.
- **Distributed coordination** using TTL keys to represent locks or leases. Dependent clients must have appropriate timeouts and fencing, because losing or expiring a lease can create execution ownership conflicts.

Never assume "ephemeral" means "unimportant". Mass session loss impacts user experience; losing rate-limit counts can create a security/protection gap; an expired distributed lock whose old task is still running can corrupt downstream data correctness.

### 4.3. Redis as a Primary Data Store

Redis can also be designed as an **authoritative** store of application state: for example, a real-time game using Sorted Sets and Hashes as primary state, a counting system rebuildable within a bounded period, or a service whose data model fits Redis well.

This is reasonable when you have accepted and verified that:

- Redis operation and transaction semantics satisfy business invariants.
- RDB/AOF policies, replication/failover, and backup/restore match RPO/RTO.
- `maxmemory`, eviction, and TTL are controlled so they do not accidentally delete authoritative data.
- Procedures exist for upgrades, migrations, reconciliation, write acknowledgement tracking, and persistence monitoring.
- Every critical key has an owner, schema, version, and a way to handle failed operations or retries.

**Being a cluster primary or enabling AOF does not by itself prove that data cannot be lost.** Durability and consistency guarantees must be evaluated based on the specific configuration, how clients acknowledge writes, and concrete failover scenarios.

### 4.4. Redis as a Read Model / Materialized View

For example, a leaderboard in a Sorted Set computed from transaction events persisted elsewhere:

~~~redis
ZADD leaderboard:weekly 870 user:21 650 user:35 400 user:18
ZREVRANGE leaderboard:weekly 0 9 WITHSCORES
~~~

If the event source / transaction table is complete, the Sorted Set can be deleted and rebuilt. When drift occurs, the fix is to compare against the durable source and recompute. If only Redis stores the scores and no source data exists to recreate them, the leaderboard is no longer a pure projection: Redis is holding the source of truth for those scores.

### 4.5. Redis Streams as an Event Transport and Storage Mechanism

Streams have entry IDs, per-Stream ordering, consumer groups, and a Pending Entries List (PEL). However, three cases must be distinguished:

1. **Stream as a forwarding queue:** events are recorded by a DB/outbox first, and the Stream holds a copy for workers to process. The business source of truth remains the DB/outbox.
2. **Stream as an authoritative log:** the application considers an event accepted once it is written to the Stream under the specified durability level. You must account for RPO, retention, replica lag, backups, retry handling, and replay.
3. **Stream solely as a change signal:** if all state can be rebuilt from the DB, losing signals during a window and scanning to catch up may be acceptable, but a reconciliation path must be designed.

Redis **Pub/Sub** delivers messages to currently connected subscribers without providing a durable log that can be re-read like Streams; do not use Pub/Sub as a source of truth for events that must recover after disconnects.

## 5. Choosing the Source of Truth by Data Type

A system can have multiple sources of truth depending on the entity; what matters is not creating two places that both claim write authority for *the same entity* without a reconciliation protocol.

| Entity | Reasonable source of truth in an example design | Redis's role | Consequence if Redis is lost |
|---|---|---|---|
| Selling price at order confirmation | Product/order transactional DB | String/Hash cache for view pages | Can be reloaded, but DB load increases; price must be re-verified at checkout |
| Inventory guaranteed against overselling | Authoritative inventory reservation/transaction mechanism | Counter or projection for fast reads | Must not use a stale cached count to accept orders exceeding stock |
| Persisted shopping cart | DB keyed by user and cart version | Hash cache | Reload from DB; handle concurrent updates by version |
| Active session | Can be Redis if it is the primary session store | String/Hash with TTL | Users may have to log in again; impact must be accepted beforehand |
| API quota in a short window | Redis or a dedicated rate-limiting service | String/ZSet with TTL | Define fail-open/fail-closed behavior when Redis errors |
| Order-based leaderboard | Confirmed transaction log | Sorted Set projection | Rebuild from transactions |
| Statistics update queue | DB outbox or durable log | Stream for distribution, or primary log if explicitly chosen | If Stream is a copy, replay; if Stream is primary, data loss may mean lost events |
| Single-use promo code | DB/transaction or constrained redemption coordinator | Benefit cache, auxiliary counter | Cannot approve merely because a cache key says "unused" |
| Revoked tokens | Authoritative session/token manager, possibly Redis if design permits | Set/String with TTL | Losing revocation records can pose a security risk; must be evaluated separately |
| Data loadable from external APIs | External source service | Short-term cache | Temporarily unable to serve if external source fails; requires TTL and fallback |

The table above represents **conditional design choices**, not a universal rule forcing every system to use PostgreSQL as the source of truth. For instance, a game may choose Redis as the authoritative store for in-match scores and then persist the final result to a DB under an explicit authority-handoff protocol.

## 6. Define the Write Path Before Defining the Read Path

The source of truth is usually seen most clearly through the **acknowledged write path**.

~~~mermaid
flowchart TD
    A[Client sends mutation command] --> B{Who has decision authority?}
    B -->|Transactional DB| C[Commit DB and version]
    C --> D[ACK per DB contract]
    D --> E[Sync or invalidate Redis]
    B -->|Redis as primary store| F[Write Redis with chosen condition and durability]
    F --> G[ACK per Redis contract]
    G --> H[Backup / sync to other systems if needed]
    B -->|Authoritative event log| I[Write eventId to log]
    I --> J[ACK when log meets guarantee level]
    J --> K[Worker updates DB / projections]
~~~

Three misconceptions must be avoided:

1. **"Writing to Redis first" does not mean "Redis is the source of truth."** A write-behind application might accept writes in Redis before the DB, yet still designate a durable event log as the basis for replay. The eventual DB destination alone does not answer which copy is authoritative while waiting to flush.
2. **"The client received HTTP 200" does not prove all copies are updated.** You must explicitly state after which milestone the response is emitted: Redis OK, DB COMMIT, or durable event acceptance.
3. **"Writes succeeded in two systems" does not mean the write is atomic across them.** If one component fails between the two steps, there must be a mechanism to detect and repair it.

A good design rule is that each entity/aggregate has **one write path that decides the version or business order**, and other copies are updated from that path.

## 7. Cache-Aside and Read-Through When the DB Is the Source of Truth

### 7.1. Basic Read Flow

For product prices, the DB is the source of truth, yet most requests read from Redis:

~~~mermaid
sequenceDiagram
    participant U as Java API
    participant R as Redis cache
    participant D as Source DB
    U->>R: GET catalog:product:42:v1
    alt Cache hit
      R-->>U: Product version 17
    else Cache miss
      R-->>U: nil
      U->>D: SELECT product 42
      D-->>U: Product version 17
      U->>R: SET cache with TTL
    end
    U-->>U: Return data per freshness contract
~~~

If this logic lives in the service calling Redis, it is typically called **cache-aside**. If a unified cache layer takes responsibility for misses/loads and the application simply calls a read API, it is **read-through**. Both still require staleness rules.

Consistency here is usually **eventual consistency**: the cache may see changes with a delay. The actual staleness bound depends on TTL, invalidation, worker availability, and errors. You must not promise "data is at most 5 minutes stale" with a 5-minute TTL if the application can repeatedly extend an old entry or if a writer fails to emit invalidations.

### 7.2. Stale Fill Race After a New Write

Suppose:

1. Request A misses Redis and reads DB price 120,000, version 17.
2. Request B updates DB to 125,000, version 18; B deletes the cache.
3. A executes SET price 120,000 into Redis after B's delete command.
4. Subsequent requests read cached version 17 even though the DB already has version 18.

This is a **stale fill race**; deleting the key after an update is necessary but not sufficient.

Mitigations depending on the required guarantee:

- Accept a defined staleness window combined with a finite TTL for less sensitive data.
- Attach a version/epoch to the data and prevent a lower-version payload from overwriting a newer version.
- Coordinate loaders, invalidators, and writers around the same key/version; prevent a slow DB-loading request from overwriting an already-invalidated cache entry.
- For transactions requiring exact decisions, re-read the source of truth at the confirmation point rather than relying on the display cache.

**Reading the version with GET and then calling SET in two separate commands** still has a race. If you need to compare versions and update atomically on the Redis side, use Lua/Redis Functions or WATCH/MULTI/EXEC with retry handling and Redis Cluster constraint checks.

### 7.3. Negative Caching and the Meaning of "Does Not Exist"

When the DB does not have product 999, you can cache a "not found" marker briefly. However, "not found in Redis" has three distinct meanings:

- The cache key has not been populated yet.
- The key expired via TTL or was evicted.
- The entity genuinely does not exist in the DB.

Never treat **GET returning nil** as proof that a product does not exist in the source of truth. Use a marker with an explicit type/metadata, a TTL aligned with new-record creation frequency, and an invalidation mechanism when a new product is created.

## 8. Write-Through, Write-Behind, and Write Acknowledgement Authority

### 8.1. Write-Through: DB Commit Is on the Write Path

A common option when the DB is the source of truth:

~~~text
Client -> Java service -> DB transaction COMMIT
                         -> Redis cache SET/DEL
       <- ACK per defined contract
~~~

If the DB commit succeeds and then Redis times out, the DB still holds the new data. Rolling back an already-committed DB transaction merely because Redis failed to respond does not happen automatically. You can choose one of these contracts:

- **DB commit is the success milestone:** return the business success result while durably recording the cache-repair work.
- **Require handling the cache too before responding:** you must handle returning an error even though the DB committed and the client may retry; idempotency, transaction lookup, and a recovery policy are required.

To avoid losing the cache-repair work if the service crashes between DB COMMIT and sending an event, you can write a **transactional outbox record inside the same DB transaction**. A worker publishes invalidation/update events from the outbox after commit and retries if Redis is unavailable. In that case, the cache updates asynchronously; the allowed staleness bound must be documented.

### 8.2. Write-Behind: Who Is Authoritative at ACK Time?

If the application runs HSET for the new price in Redis, returns OK, and a worker writes to the DB later, you must define:

- Is the Redis payload or a **sufficiently durable event log** the acknowledgement that the operation was accepted?
- Is the un-updated origin DB allowed to return old results to clients?
- If the worker crashes after DB COMMIT but before XACK, how is the event reprocessed?
- If the Redis primary fails and the replica is missing an ACKed entry, what is the actual RPO?
- If the queue backlog grows long, do you stop accepting writes or keep promising that data is saved?

One valid model treats the **event log** as the source of truth for acknowledged operations; the Redis cache and DB are merely two projections at different points in time. Another model treats Redis as a temporary source of truth until flushed successfully. Whichever you choose, there must be **authority handoff and a flushed marker**. You must never simultaneously treat the old DB as authoritative while acknowledging new writes that exist only in Redis without explicit consistency clauses.

### 8.3. Comparing Common Approaches

| Approach | ACK milestone | Source of truth on conflict | Risk window |
|---|---|---|---|
| DB write + Redis invalidate | DB COMMIT per business contract | DB | Stale cache if invalidation fails or races |
| Read-through cache over DB | Does not define a write ACK milestone | DB | Stale cache, miss storm |
| Redis as primary store | Redis write per durability policy | Redis for that data type | Lost writes from persistence/failover if promises exceed actual capability |
| Redis write-behind without durable log | Redis accepts value | No durable source guaranteeing unflushed writes | Loss of data not yet written to DB on Redis failure |
| Durable event log + Redis/DB projections | Log confirms event per policy | Log + event application rules | Lagging projections, duplicate or out-of-order replay |

No single pattern automatically provides strong consistency across the entire system. Consistency is a **property of the operational protocol across the entire data flow**.

## 9. Java Example: DB as Source of Truth, Redis as Cache

Suppose `CatalogService` manages product data in a PostgreSQL DB (example only). Simple schema:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    price_minor BIGINT NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);
~~~

The service writes the DB and outbox in the **same transaction**, ensuring a committed change leaves an invalidation trail that a worker can retry:

~~~java
// Pseudocode intended to illustrate the protocol, not standalone runnable code.
@Transactional
public Product updatePrice(long id, long expectedVersion, long newPriceMinor) {
    Product committed = productRepository.updateIfVersionMatches(
        id, expectedVersion, newPriceMinor
    );
    if (committed == null) {
        throw new ConcurrentModificationException("Product version changed");
    }
    outboxRepository.insert(
        UUID.randomUUID(), "Product", id, committed.version(),
        "ProductPriceChanged"
    );
    return committed;
}
~~~

The query must perform optimistic locking; for example:

~~~sql
UPDATE products
SET price_minor = :newPriceMinor, version = version + 1
WHERE id = :id AND version = :expectedVersion
RETURNING id, name, price_minor, version;
~~~

If no row is returned, another writer changed the version or the ID does not exist: the client must handle the conflict rather than writing the cache with an old version. The **RETURNING** syntax is a PostgreSQL example; other DBs have corresponding syntax and mechanisms.

A worker reads the outbox after COMMIT and invalidates the cache:

~~~java
// Pseudocode: duplicate event processing is valid if delete is idempotent.
public void processOutbox(OutboxEvent event) {
    String key = "catalog:product:" + event.aggregateId() + ":v1";
    redis.del(key);
    outboxRepository.markProcessed(event.eventId());
}
~~~

This minimal worker still has a failure window: **DEL completes, then `markProcessed` fails**, causing DEL to run again; idempotent DEL usually handles that safely. Conversely, marking processed before DEL can lose an invalidation. Polling/retry procedures and outbox age monitoring are required.

However, **even having an outbox does not completely eliminate the stale fill race**: a loader may already be loading an old version and call SET after DEL. If the business requires stronger guarantees than TTL, cache version/fencing or reading the source of truth at the transaction point must be used.

### 9.1. Reading with a Versioned Cache

~~~java
// Pseudocode: RedisClient, CacheCodec, Repository are application-defined adapters.
public Product findProduct(long id) {
    String key = "catalog:product:" + id + ":v1";
    Product cached = cache.getProduct(key);
    if (cached != null) return cached;

    Product canonical = repository.findById(id);
    if (canonical == null) {
        cache.putNotFoundWithShortTtl(key);
        return null;
    }

    // This method must enforce atomic version rules and prevent
    // stale fills after invalidation if the contract requires that level.
    cache.putIfAllowedByVersion(key, canonical, Duration.ofMinutes(5));
    return canonical;
}
~~~

If a writer outside the application modifies the DB without emitting outbox/CDC events, the cache will remain stale until TTL expires or reconciliation repairs it. Therefore, identifying the source of truth must go hand in hand with **inventorying all write paths**, including operational scripts, batch jobs, and third-party systems.

### 9.2. Java Client Notes and Uncertain Failures

A timeout when sending a Redis command can occur **after Redis has executed the command but before Java receives the response**. Retrying may be safe for DEL, but it can write duplicates for INCR, LPUSH, or XADD without idempotency. An HTTP update retry can also re-run a DB transaction if the application does not attach an idempotency key.

Lettuce/Jedis/Spring Data Redis should have timeouts, pools, and retries configured according to command semantics. In Redis Cluster, MOVED/ASK/topology refresh must be supported; in Sentinel, primary failover must be tested. These client details do not replace explicitly defining which system has authority to acknowledge writes.

## 10. Redis as Source of Truth: Constraints That Must Be Designed

### 10.1. Atomicity in Redis Is Not Cross-System Transactions

Redis executes commands under its server model; many single operations such as INCR, HSET, and ZADD are atomic with respect to command execution on the relevant node. MULTI/EXEC guarantees that commands in the transaction run sequentially without interleaving commands from other clients, but **there is no automatic rollback for already-succeeded commands when a command fails at execution time**.

If you need to check conditions and update multiple structures, Lua/Redis Functions or WATCH/MULTI/EXEC can support atomic logic within the appropriate scope; data types, errors, and results must be handled. In Redis Cluster, keys used in a multi-key operation must reside in the same hash slot per that operation's rules.

Example of a per-minute quota counter using Redis as the authoritative decider within the window:

~~~redis
INCR rate:api:user:123:minute:202611291100
EXPIRE rate:api:user:123:minute:202611291100 60
~~~

Two separate commands create a failure window: if INCR succeeds but EXPIRE does not run, the key may live longer than designed. Key creation + TTL policy should be made atomic via a script/transaction, or the risk must be accepted and handled. Calling EXPIRE 60 seconds in the example on every request can also keep extending the TTL; typically, the expiration should align with a **fixed time window**, not refresh on every increment if a per-minute quota is required.

### 10.2. TTL and `maxmemory` When Redis Is the Source of Truth

A key deleted due to TTL or eviction **no longer exists in the Redis source of truth**. Therefore:

- Session keys have intentional TTLs; disappearing after expiration is right if the business permits it.
- Keys holding orders not stored elsewhere must not have short TTLs or be subject to eviction like a cache.
- `maxmemory` and eviction policy configurations must match the key's role. If an instance mixes disposable cache with critical state, analyze the impact of memory exhaustion and consider separating instances/clusters or applying distinct memory management policies.
- Do not use EXPIRE on data that must be retained long-term without an alternative storage mechanism.
- When restoring from an old backup, session/token keys may have already expired or revoked state may reappear; dedicated recovery rules are needed.

### 10.3. Persistence, Replication, and RPO

| Mechanism | Benefit | Important limitation |
|---|---|---|
| RDB snapshot | Recovers a logical point-in-time snapshot of data | Writes after the snapshot can be lost without another mechanism |
| AOF | Logs operations for recovery per append/fsync policy | Has a write-loss window depending on configuration and failure scenario |
| Redis replica | Scales reads and supports failover | Replication is typically asynchronous; replicas may not have received writes acknowledged by the primary |
| WAIT | Waits for a number of replicas to acknowledge receiving writes within command scope | Does not turn Redis into a strongly consistent system and does not mean replicas have persisted to disk |
| External backup | Recovers from operational or infrastructure failures | Requires testing restore, checking versions, and measuring the gap to current writes |

Example: the Redis primary acknowledges an INCR, the replica has not received it yet, the primary fails, and the replica is promoted. The increment that was just ACKed can be lost. If the business requires **RPO = 0 for every acknowledged command**, you must not infer that merely from enabling replicas and AOF; you must evaluate the entire ACK path, persistence, failover, and durability architecture.

RPO is the **acceptable data loss**; RTO is the **acceptable recovery time**. Set them separately for authoritative Redis data, regenerable cache, sessions, and Streams. An application may tolerate losing 30 seconds of view statistics, but not a confirmed payment update.

### 10.4. Streams Do Not Mean Exactly-Once

When Redis Streams receive events, a worker may:

1. Read an entry with XREADGROUP.
2. Write to the DB and COMMIT.
3. Crash before XACK.
4. After restarting, reprocess the pending entry.

Therefore, an **idempotency key/eventId** protected by DB constraints or business logic is required. The PEL indicates that an entry is unACKed; it does not prove side effects have not been committed. Events should not be marked processed before the DB commits.

If a Stream is the source of truth, retention/trimming must preserve the range of data needed for replay. **XACK only updates consumer-group state; it does not automatically delete the entry from the Stream**. Trimming too aggressively can destroy recovery capability while workers still need to re-read data.

## 11. Consistency When Multiple Copies Coexist

### 11.1. Commonly Used Guarantee Levels

| Level or property | Practical meaning | Example when Redis participates |
|---|---|---|
| Strong consistency within protocol scope | Reads after committed writes in order must observe the corresponding state | Read from DB primary after transaction; cache must be coordinated if participating in the guarantee |
| Read-after-write | A client that just updated successfully can read its own result | Client reads the authoritative DB or a cache with guaranteed session/version |
| Eventual consistency | Copies may temporarily diverge but converge if new writes stop and sync continues | Redis projection updated via outbox |
| Monotonic reads | Across a sequence of observations, a client does not see versions go backward | Avoid switching from a newer replica to a lagging replica |
| Bounded staleness | Data may be stale within a published bound | Cache TTL and invalidation pipeline with verifiable SLAs |
| At-least-once delivery | Events may be processed multiple times; should not be lost if the log preserves accepted entries | Stream consumer group with retries and idempotency |

The table only describes meanings. Do not infer that using Redis automatically achieves a particular consistency level: you must examine which commands, which instances, where reads go, whether failover can occur, and whether steps are synchronous.

### 11.2. Replicas Lagging Behind the Primary

If the application writes to a Redis primary and immediately reads from a replica, the replica may not have applied the new write yet due to asynchronous replication. This is **replica lag**, not a data-parsing bug.

For data requiring read-after-write, relevant reads can be routed to the primary per policy, or verified version/offset watermarks can be used. Adding more replicas does not eliminate synchronization latency.

With Redis Cluster, each shard's primary is authoritative for its slots. A client reading from a replica must know it is accepting potentially stale data. Data belonging to the same aggregate should be deliberately keyed and placed in the same hash slot if atomic multi-key operations are needed.

### 11.3. Two Concurrent Write Sources: Application-Layer Split-Brain

Suppose during a DB or Redis migration to a new environment, both endpoints receive writes because some Java instances still hold old connections. Two divergent update sequences can appear:

~~~text
Old DB/Redis: version 40 -> 41A -> 42A
New DB/Redis: version 40 -> 41B -> 42B
~~~

No "pick the largest timestamp" rule automatically preserves all transactions. This must be prevented by:

- Having one authoritative write source per epoch/phase.
- **Fencing** so old tasks or clients lose write authority after cutover.
- Draining connection pools, background workers, and schedulers before switching routes.
- Reconciling deltas before opening writes on the new source.
- If divergence has already occurred, halting writes and reconciling per authoritative transactions/events; never overwrite data blindly with a snapshot.

The authority handoff point must be verifiable, especially when both old and new data have been visible to users.

## 12. Conflict Scenarios Requiring Explicit Answers

### 12.1. Redis Has Price 120,000, DB Has Price 125,000

If the DB is the source of truth and the update committed, 125,000 is the data that must be reflected in Redis. The system must find the root cause: invalidation not emitted, worker failure, old request repopulating cache, or reading a lagging DB replica. Fixes may include DEL cache, version fencing, and auditing write paths.

Do not pick 125,000 *merely because it is larger*; the basis is **ownership and transaction version**. If the DB is a lagging replica while Redis is the primary source for that data, the resolution could go the opposite way.

### 12.2. Redis Loses All Session Keys After Failover

If Redis is designated as the source of truth for sessions and the business accepts losing sessions on failure, users log in again. If security policy requires preserving token revocation state, losing revocation keys can create risk; another durable store must be arranged or tokens invalidated reliably.

Source-of-truth evaluation must examine **the consequences of absent state**, not just whether data is present.

### 12.3. Redis Stream Has an Event, DB Lacks the Corresponding Record

If the Stream was chosen as the authoritative log and workers write to the DB asynchronously, the discrepancy may be normal within the flush SLA. But if the event has been waiting too long or was trimmed before commit, that is a severe incident.

If the DB/outbox is authoritative, missing events can be replayed from the outbox into the Stream; check `eventId` and progress state. In both cases, workers must be safe against duplicate retries.

### 12.4. DB Finished Writing, Redis Did Not Update Due to Network Timeout

If the DB is the source of truth, the new data is already confirmed in the DB. The Java service must clarify the outcome to the client: an HTTP timeout does not necessarily mean the transaction did not run. An idempotency key or request ID allows determining whether the prior operation completed. An outbox lets cache updates replay once Redis recovers.

### 12.5. Redis Is the Source of Truth but Experiences Eviction

If Redis deletes critical data due to memory policies, the source of truth has genuinely lost information. It cannot be recovered merely via a cache miss. You must inspect RDB/AOF/backups, restore the right version, identify the lost write window, and adjust configuration / isolate data so it does not recur. This demonstrates that choosing a source of truth is an **operational commitment**.

## 13. Reconciliation and Auditing: How to Prove the Source of Truth Was Respected

A sound strategy must define what data and evidence can be collected.

### 13.1. Reconciliation by Key Group

| Group | Reasonable reconciliation approach | When drift is detected |
|---|---|---|
| Product cache | Compare ID, version, and business fields against authoritative DB; sample hot keys and cover all critical keys | Controlled DEL/refresh, inspect invalidation |
| Cart cache | Compare version and field/values per user, accounting for concurrent updates | Reload from DB, alert on conflict |
| ZSet leaderboard | Compare members and scores against recomputed results from event source | Rebuild projection or replay missing events |
| Authoritative Redis sessions | Check TTL state, write errors, replication, session-loss frequency | Recover per session policy; do not arbitrarily restore expired tokens |
| Authoritative Redis rate limiters | Check counters, TTL, post-failover behavior, and fail-open/fail-closed policy | Fix scripts/routing, mitigate abuse impact |
| Authoritative Stream log | Check entry ID range, retention, consumer groups and PEL, backlog, backups | Stop trimming or writes if event loss threatens, recover/replay |
| Cache backed by DB replica | Check DB replica lag and version at load time | Avoid stale loads or route reads to primary as required |

**Equal `DBSIZE` does not prove two Redis instances hold the same data.** You must verify the key set, logical values, TTLs, and meaningful metadata. For Streams, equal `XLEN` does not prove entry IDs and consumer group states match.

`SCAN` helps iterate keys in batches, but does not produce a snapshot under concurrent writes. In Redis Cluster, you must iterate across all primaries/slots; running a single `SCAN` on one node does not scan the entire cluster. Deterministic reconciliation should use consistency checkpoints, versions, or verifiable change-compensation mechanisms.

### 13.2. Recording Operational Metrics

You can track:

- Cache hit/miss, cache fill failure rate, read p95/p99.
- Number of cache entries with stale versions or drifting from the source of truth, broken down by prefix.
- Outbox backlog and age of oldest unpublished event, retry count, and invalidation error rate.
- Write successes, timeouts with uncertain outcome, idempotency conflicts.
- Redis `INFO persistence`/`replication`, replica lag, failovers, `evicted_keys`, and `expired_keys`.
- Redis Streams consumer lag, pending entries, event retries, and replay capability.
- Actual recovery time and the latest recoverable data point from backups.

Set alerts based on **data impact level**. A session expiring at its TTL is normal behavior; an order key disappearing before the transaction is persisted may be a stop-the-line failure. Metrics must distinguish the two.

### 13.3. Data Ownership Record Template

~~~text
Data domain          : product-price
Authoritative source : PostgreSQL products table
Writer               : CatalogService
Write ordering       : optimistic locking, monotonically increasing version
ACK condition        : DB transaction committed
Redis role           : read cache, replaceable
Cache key            : catalog:product:{id}:v1
Invalidation         : transactional outbox + consumer
Allowed stale window : per agreed SLO; checkout reads authoritative source
Recovery             : invalidate and refill from DB
Owner                : Catalog team
Verification         : sample ID/version + update/failover test
~~~

This template is concrete enough for another team to know where to recover from when product price drift is discovered.

## 14. Evolving Redis's Role Over Time

Redis's role can evolve as the system grows. For example:

- Phase 1: Redis is purely a cache, DB is the source of truth for shopping carts.
- Phase 2: Redis accepts cart writes first to reduce latency, and workers flush to the DB later.
- Phase 3: Redis or an event log is designated as the new source of truth for active cart state, and the DB only stores periodic snapshots.

This is a **data-authority migration**, not merely changing cache-writing code. You must explicitly design:

1. An inventory of all writers, readers, keys, TTLs, versions, and sync flows.
2. When the new source of truth begins accepting write authority and how to fence the old source.
3. Snapshotting/reconciling data at a consistent point; handling writes occurring during the copy.
4. Updating ACK and read contracts; updating Java clients, jobs, consumers, and runbooks.
5. Monitoring drift, recovery, and rollback on failure; rolling back after the new source has accepted writes must preserve those writes.
6. Decommissioning the old source only after proving the new environment meets RPO/RTO and has trial-restored backups.

You cannot simply "roll back" by switching endpoints back if the new Redis has acknowledged additional data that the old endpoint lacks. In that case, you must replay/reconcile the new writes or choose a roll-forward fix.

## 15. Practical Scenario: Java E-Commerce Using Hybrid Redis

Suppose a retail system has four components:

- **CatalogService:** stores product prices and descriptions in PostgreSQL, with Redis String/Hash as a fast read cache.
- **CartService:** stores authoritative carts in the DB, with Redis Hashes accelerating queries.
- **SessionService:** Redis String with TTL is the primary session store; losing sessions requires re-login.
- **AnalyticsService:** receives product-view events via Redis Streams and writes summary tables in batches; source click data may be stored in another log if business requires replay.

Design questions:

**Case A — Price update race.** One request reads product version 6 from the DB; another request commits version 7 and deletes the cache; the first request then SETs version 6. You must identify the source of truth, the stale fill race, TTL, and version/fencing mechanisms. If checkout requires the exact price, the final decision must not use cached version 6.

**Case B — Session loss after failover.** Two Redis replicas are not fully synced, and the primary fails. Users are logged out or revocation state is lost. The team must set an RPO requirement for sessions distinct from cached product prices and describe how to recover/revoke tokens per policy.

**Case C — Stream event loss after ACK.** If only a Redis Stream exists and the primary acknowledges XADD before failing prior to replica sync, events can be lost. If the event represents revenue that must be kept, the ingestion mechanism or durability requirement must change; you cannot blindly treat XADD success as absolute durability.

**Case D — Two APIs writing carts via two paths.** WebApp updates the DB first, while the mobile API only runs HSET in Redis without a sync protocol. When the two values diverge, there is no right choice unless a write owner is defined. You must unify onto one write path, version it, and fix the divergent API.

### Classification Exercise

Build a table for the following data items: single-use promo codes, sessions, products, view counts, wallet balances, leaderboards, and pending tasks. For each type, record **source of truth, Redis role, ACK point, allowed staleness, RPO, TTL/eviction, and recovery method**. Then simulate a Redis timeout after INCR and a DB commit before Redis invalidation to see whether your retry policy causes drift or duplicate writes.

## 16. Common Thinking Traps

1. **"The data is in Redis, so Redis is the source of truth."** A cache copy and authoritative data can coexist; write/recovery authority determines the role.
2. **"The Redis primary is always the source of truth."** Primary is just the node accepting writes in a Redis replication topology.
3. **"Having AOF and replicas means RPO = 0."** ACK, fsync, replication, and failover must all be evaluated together.
4. **"Two places written concurrently will synchronize themselves."** Without a transactional/conflict mechanism, they will diverge on failure.
5. **"TTL can be used on every key."** TTL/eviction deletes data; fine for caches, dangerous for authoritative data that must persist long-term.
6. **"Deleting the cache after DB commit is always enough."** A stale fill race can bring old values back.
7. **"A newer timestamp means the data is right."** You must rely on versions, write authority, and mutation semantics; clocks can drift.
8. **"An outbox keeps Redis and the DB instantaneously in sync."** An outbox preserves emission intent alongside the DB transaction, but cache-updating workers are still asynchronous.
9. **"XACK means the DB never processed duplicate events."** A worker can commit and crash before XACK; idempotency must be enforced where side effects occur.
10. **"If Redis fails, just read the DB."** If Redis is the source of truth for sessions or unflushed writes, the DB may not have the needed data.
11. **"Rollback just means switching endpoints back."** Once the new source has accepted writes, you must preserve the delta or roll forward.
12. **"A good hit rate proves the source of truth is respected."** A cache can serve stale values very quickly.

## 17. Design Review Checklist

- [ ] Each data group has one clear source of truth at every operational phase.
- [ ] All components capable of writing—including batch jobs, workers, and operational scripts—have been inventoried.
- [ ] The ACK milestone and which copy wins on conflict are defined.
- [ ] Redis is classified as cache, ephemeral state, primary data, projection, or log for each key group.
- [ ] Required consistency/staleness bounds are documented for business read paths.
- [ ] When the DB is the source of truth, invalidation/update/repair and race controls are in place.
- [ ] When Redis is the source of truth, TTL, eviction, RDB/AOF, replica lag, backups, and RPO/RTO have been evaluated.
- [ ] Commands with side effects handle retries with idempotency or uncertain-outcome detection.
- [ ] If using Streams, event ownership, retention, XACK, PEL, retries, and replay conditions are defined.
- [ ] Reconciliation by key/version/value exists along with alerts for data drift.
- [ ] Redis restarts, failovers, DB errors, write timeouts, and fenced source migrations have been rehearsed.
- [ ] Documentation exists for the Java team covering routing, pools, timeouts, failovers, and repair procedures.

**Key takeaway:** The source of truth is a decision about authority to acknowledge, mutate, and recover data. Redis can be a fast-read cache, a time-bounded state store, a primary source, or an event transport Stream. Regardless of role, a system is only consistent when every write path, read path, retry, failover, and recovery follows one verifiable data-authority contract.
