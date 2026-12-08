# Handling Partial Failures Between Redis and Databases

## 1. Context: Two Independently Operating Systems

In Java services using Redis, business data is usually persisted durably in PostgreSQL or another database, while Redis acts as a cache, stores computed copies, ephemeral data, or fast-access structures. Redis provides Strings, Hashes, Sets, Sorted Sets, and Streams, along with TTL and RDB/AOF persistence. However, **a database transaction and a Redis command do not automatically form a single shared atomic transaction**.

Example: a user updates a product price. The database confirms `COMMIT` successfully, yet right as the application executes `DEL cache:product:42`, the Redis connection drops. The new price sits in the database while the old price may remain in Redis. If the application reads the cache before checking the source, users continue seeing the old price. This is called a **partial failure**: one step succeeded while another failed or its outcome is unknown.

This lesson belongs to the **Data Consistency** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. The goal is to identify the source of truth, specify permitted post-failure outcomes, structure cache-aside in the right order, repair divergence with an outbox and retries, control race conditions, and measure how long data can stay out of sync.

After this lesson, you can:

1. Distinguish Redis failures from database failures and uncertain command outcomes.
2. Build state tables for each cut point in the write/read workflow.
3. Design a write flow that updates the database first and invalidates the cache second, with recovery if invalidation fails.
4. Use a *transactional outbox* and idempotent consumers to reduce the risk of losing invalidation events.
5. Detect races where an old read request repopulates the cache after a newer update.
6. Choose solutions based on consistency needs, allowed freshness lag, latency, and source load capacity.
7. Test via fault injection and capture evidence distinguishing "already synced" from "will resync."

> **Primary assumption:** in the cache-aside examples, the database is the *system of record* and Redis is a regenerable cache layer. If Redis holds exclusive non-regenerable state—such as certain sessions, Streams events, or business counters—the problem has separate durability and recovery requirements; never mechanically apply "if Redis fails, ignore it."

## 2. Define the Consistency Contract Before Writing Code

Before choosing Redis commands, define **how much stale reading or delayed updating is acceptable**. Common tiers:

| Requirement | Example | Appropriate handling |
|---|---|---|
| Bounded staleness allowed | Product descriptions, reference data | Cache-aside, invalidation, TTL, lag monitoring |
| Need to see one's own just-written value | User edits profile and immediately views it | Read directly from write output/DB, temporarily bypass cache, or version check |
| Need freshest data inside a transaction | Checking balances, confirming stock, final price | Decide inside a transaction at the authoritative source |
| Must never lose business mutations | Order creation, payments, invoicing | Commit in database; outbox/queue for post-processing |
| Cache copy can be lost | Browsing catalogs, recommendations, regenerable top-N | Fallback path, load limits, and eviction policies |

Distinct concepts must not be conflated:

- **Atomicity inside one Redis instance:** a Redis command or Lua script can execute atomically on relevant Redis data. This **does not extend** to PostgreSQL transactions.
- **Database transactions:** guarantee updates across tables in the same database succeed or roll back together.
- **Eventual consistency:** after the database commits, Redis can remain stale briefly until invalidation/refresh completes.
- **Read-your-writes:** the writer must observe their own changes. Naive cache-aside does not guarantee this automatically.
- **Durability:** Redis having RDB/AOF or replication does not mean Redis and database operations commit together. Redis `WAIT` or `WAITAOF` also does not create a distributed transaction with a database.

For every flow, explicitly document: **authoritative source, TTL, staleness bound, post-write requirement, fallback path, and error-return rules**. If a critical decision requires exact truth, read/update at the appropriate transactional source rather than relying on an asynchronously invalidated cache.

## 3. Mapping Partial Failures on the Write Path

Consider renaming a product's display title. The typical cache-aside flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java Service
    participant D as Database
    participant R as Redis
    C->>A: PUT /products/42
    A->>D: BEGIN + UPDATE
    D-->>A: COMMIT succeeds
    A->>R: DEL cache:product:42
    alt Redis returns ACK
        R-->>A: Number of deleted keys
        A-->>C: Success
    else Redis timeout or connection lost
        R--xA: No reliable acknowledgement
        Note over A,D: DB still committed
        A-->>C: Handle per business contract
    end
```

Here, never assume a Redis command ran or did not run solely from a client timeout: the command may have reached Redis, executed, and lost its reply. The true state is **outcome unknown** until additional evidence is obtained.

### 3.1. Cut-Point Table During Updates

| Failure point | Database | Redis cache | Consequence | Proper handling |
|---|---|---|---|---|
| Before DB write | Old | May still be old | No committed change | Return error or retry DB operation per rules |
| DB rollback | Old | May still be old | No business update | Do not emit "updated" notification |
| DB commit succeeds, before `DEL` | **New** | May be **old** | Stale window | Invalidate after commit; have durable retry mechanism |
| `DEL` definitely failed | New | May be old | Cache still needs invalidation | Retry via outbox; TTL and monitoring as safety net |
| `DEL` succeeded, response lost | New | Deleted, though app doesn't know | Retries may occur | Repeated `DEL` is safe for deletion semantics |
| Redis deleted, next cache miss | New | Empty | Read path queries DB | Control stampede, populate new version when valid |
| Redis deleted, DB source subsequently fails | New pre-incident | Empty | Read misses may fail | Return truthful error or controlled stale-if-error |

**Why not delete the cache first and commit the database second?**

If you delete cache first, a reader can miss and fetch the **old** value from the database because the write transaction has not committed yet, caching the stale copy. Then the write commits with no trailing invalidation. If the database rolls back, deleting early causes no data corruption but creates unnecessary misses. Thus, the standard write order for cache-aside is **commit the source first, invalidate the cache second**.

However, **this order only eliminates one class of races, not all races**. A request that started reading the DB before commit can return and populate the cache after `DEL` completes. Section 8 analyzes this closely.

### 3.2. Why Is There No Natural "Single Cross-System Transaction"?

- Redis `MULTI`/`EXEC` only groups Redis-side commands; it does not join JDBC transactions.
- Spring's `@Transactional` applies to the configured transaction manager. A Redis call inside that method is not automatically rolled back or committed alongside the database.
- Two systems have two failure domains: separate networks, restarts, failovers, timeouts, and persistence models.
- Distributed transactions / 2PC are feasible only when participants and coordinators support an appropriate protocol; ordinary Redis caches cannot be assumed to act as XA resources participating automatically with JDBC.

The pragmatic solution is **recoverable asynchronous design**, idempotency, and explicit staleness policies—or moving decisions requiring strict consistency into the same transactional source.

## 4. Recommended Write Flow: Database Commit, Outbox Event, Invalidation

Simply calling `DEL` directly after `COMMIT` is not enough: if the Java process dies between those two steps, the delete is lost permanently until TTL expires or another job repairs it. To avoid "forgetting" invalidations, insert an **outbox event in the same transaction as the database mutation**.

```mermaid
flowchart TD
    A["Receive update request"] --> B["Database transaction"]
    B --> C["UPDATE business row and INSERT outbox event"]
    C --> D{"COMMIT succeeded?"}
    D -->|No| E["Roll back everything and report error"]
    D -->|Yes| F["Outbox relay reads unprocessed events"]
    F --> G["DEL cache or update version marker"]
    G --> H{"Redis ACK?"}
    H -->|No| I["Log failure/backoff, retry safely"]
    I --> F
    H -->|Yes| J["Mark outbox event processed"]
```

### 4.1. An Illustrative Outbox Schema

PostgreSQL example:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_outbox_unprocessed
    ON outbox_event (created_at)
    WHERE processed_at IS NULL;
```

An update session using optimistic locking and producing an outbox event **in the same transaction**:

```sql
BEGIN;

UPDATE product
SET title = :new_title,
    version = version + 1
WHERE id = :product_id
  AND version = :expected_version;

-- Must check affected rows = 1; if 0, roll back / handle conflict.
INSERT INTO outbox_event (
    id, aggregate_type, aggregate_id,
    aggregate_version, event_type
) VALUES (
    :event_uuid, 'product', :product_id,
    :expected_version + 1, 'PRODUCT_CHANGED'
);

COMMIT;
```

The SQL illustrates a **flow where the application checks row count**. If `UPDATE` did not affect exactly one row, the application must roll back and skip `INSERT`. Unique event IDs allow retries/deduplication; monotonic entity versions help detect stale events. If multiple writers touch the database, every writer of that entity must follow the same version/outbox contract so the outbox covers all updates.

### 4.2. Java Service Reports Success Only After Commit

A Spring service sketch:

```java
@Service
public class ProductService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public Product updateTitle(long id, long expectedVersion, String title) {
        Product updated = products.updateTitleIfVersionMatches(
                id, expectedVersion, title);
        if (updated == null) {
            throw new OptimisticLockingFailureException(
                    "Product was modified concurrently");
        }
        outbox.insertProductChanged(
                UUID.randomUUID(), id, updated.getVersion());
        return updated;
    }
}
```

These repository methods are illustrative interfaces to be implemented via JDBC/JPA. The transaction manager must target the right database. **Do not place Redis calls inside `@Transactional` treating them as atomic with it.** Once the transactional method commits cleanly, a separate relay performs invalidation; therefore DB success does not mean Redis is updated instantaneously.

If the API contract requires **immediate read-your-writes after editing**, return the committed data directly in the response or force subsequent requests from that client to read the source briefly / until reaching the required version. Never expect an asynchronous outbox alone to guarantee clients immediately see the new version.

### 4.3. Relay and Completion-Marking Rules

A background consumer/worker:

```text
loop:
  event = claim_next_unprocessed_event_from_db()
  if none: wait_for_next_poll()
  else:
    try:
      redis.DEL(cache_key_for(event.aggregate_id))
      mark_event_processed_in_db(event.id)
    catch timeout_or_connection_error:
      record_attempt_and_backoff(event.id)
      leave_event_pending_for_retry
```

This is **pseudocode**, not runnable production code. With multiple workers, selecting events requires locking/claiming/leases—such as `FOR UPDATE SKIP LOCKED` in short transactions or an appropriate claim mechanism—to avoid duplicate racing work. Avoid holding a DB transaction open across the network call to Redis whenever possible; claim/lease structures must survive dead workers and expired leases.

Mandatory principles:

- **Mark processed after Redis ACK**, never before sending.
- If Redis deleted the key yet the worker crashed before marking, the event replays. Running `DEL` on the same key repeatedly produces no wrong values, though it may cause extra misses.
- Use bounded retries with backoff/jitter and metrics; never tight-loop spin when Redis is down.
- With **at-least-once delivery**, deduplicate by event ID or entity/version in consumers that perform side effects. Do not call this end-to-end exactly-once.
- Alert on stuck events and route to dead-letter / manual investigation per policy; never silently drop after N retries.
- An outbox guarantees **a recovery path for committed events**, not simultaneous invalidation with DB commit.

Implementations can use polling outboxes or CDC (e.g., reading database change logs). With CDC, still account for commit visibility, duplicate events, schema evolution, and per-aggregate ordering. To lower typical staleness latency, you can add a **synchronous `DEL` after commit** as a fast path while keeping the outbox as the recovery path on Java crashes / Redis errors; the two invalidation paths may overlap and must be idempotent.

## 5. Read Path: Redis Errors Must Not Become Phantom Data

Cache-aside read flow:

```text
1. Attempt to read Redis.
2a. Valid HIT -> return value.
2b. MISS -> read authoritative source.
2c. Redis timeout/error -> decide whether to bypass to source per policy.
3. If source read succeeds -> optionally write cache best-effort with TTL.
4. If source also fails -> return error or explicitly allowed stale-if-error response.
```

Decision table:

| Redis | Database | Response to consider |
|---|---|---|
| Valid HIT | No call needed | Return cache if freshness and authorization checks pass |
| MISS | Readable | Read DB, repopulate cache if safe |
| MISS | Timeout / error | Return proper error; never cache an error response as "does not exist" |
| Timeout | Readable | Bypass to DB with concurrency limits and timeouts |
| Timeout | Timeout | Return error; serve stale only with dedicated mechanism and contract |
| HIT with corrupt payload / old schema | Readable | Mark cache invalid, read DB, and self-heal |
| HIT stale beyond threshold | Readable | Discard old copy, read DB; emit violation metric |
| MISS due to post-commit delete | Readable | Follow normal miss path while preventing stampedes |

**Distinguish source errors from non-existent results.** A database returning "record not found" may be a business result worth negative-caching with a short TTL; a database timeout must never quietly write `null`/404 into the cache. Otherwise, a transient source outage turns into prolonged data corruption.

### 5.1. Illustrative Java Cache-Aside with Fallback

```java
public ProductView getProduct(long id) {
    String key = "cache:product:v2:" + id;
    String json = null;

    try {
        json = redis.opsForValue().get(key);
    } catch (RedisConnectionFailureException |
             QueryTimeoutException ex) {
        metrics.cacheFailure("product", ex.getClass().getSimpleName());
        // May fall back to database if limiter allows.
    }

    if (json != null) {
        try {
            ProductView cached = deserializeAndValidate(json);
            if (cached != null) {
                metrics.cacheHit("product");
                return cached;
            }
        } catch (RuntimeException invalidPayload) {
            metrics.cacheInvalidPayload("product");
        }
    }

    metrics.cacheMissOrBypass("product");
    ProductView current = productRepository.readPublicView(id);

    if (current != null) {
        try {
            redis.opsForValue().set(
                    key, serialize(current), Duration.ofMinutes(3));
        } catch (RedisConnectionFailureException |
                 QueryTimeoutException ex) {
            metrics.cacheWriteFailure("product");
            // Cache write failure does not discard the result read from DB.
        }
    }
    return current;
}
```

This sketch outlines control flow. It **does not yet address stale refill races**, concurrent miss coalescing, source serialization errors, or negative caching. Production apps need tenant/role access checks, schema version validation, deadlines, circuit breakers, fallback caps, and HTTP-layer metrics. Cached copies must never replace authorization checks.

Never catch all exceptions and silently treat them as Redis misses: programming bugs, schema mismatches, or permission errors must be recorded separately so system bugs are not masked.

### 5.2. Limiting Load When Redis Fails

With a normal 98% cache hit ratio, an origin serving 2,000 requests/s sees only about 40 DB lookups/s. If Redis goes down, the origin suddenly receives 2,000 requests/s—a 50x spike compared to healthy cache operation under a 1-lookup/1-origin-read model.

Prepare:

- **Short timeouts and overall deadlines** so requests do not stall on Redis and then hang on the DB too long.
- **Circuit breakers** to stop hammering an unhealthy Redis; probe recovery periodically.
- **Bulkheads / semaphores** capping concurrent DB fallbacks.
- **Singleflight / request coalescing** for hot keys so thousands of misses do not build the same value simultaneously.
- **Rate limits and graceful degradation** by business priority, applying stale-if-error only within approved bounds.
- **Cold-start testing** and Redis timeout drills, rather than testing only with warm healthy caches.

If a flow requires accurate source data while the DB is failing, returning a controlled error is more trustworthy than fabricating success from stale data of unknown age.

## 6. Retries, Idempotency, and "Unknown" States

### 6.1. Timeouts Do Not Confirm Command Failure

When Redis times out after `DEL`, two possibilities exist:

1. Redis never executed the command, so the old cache remains.
2. Redis executed the command, yet the response did not reach the client.

Thus, when the goal is **invalidating a key**, retrying `DEL` is normally semantically safe: deleting a non-existent key creates no new data. `DEL` returns the count of deleted keys; returning `0` does not mean invalidation failed, as the key may already be absent.

For non-idempotent operations like `INCR`, `LPUSH`, `XADD`, or cumulative state updates, retrying after timeout can double the effect. When Redis holds critical data of that kind, operation IDs/deduplication and dedicated protocols are needed. Never treat all Redis commands as arbitrarily retryable.

### 6.2. Business Retries and Invalidation Retries Are Different Layers

Suppose the database committed a payment and then timed out before returning confirmation to the client. A client retrying the payment request can create a second transaction unless the source has an idempotency key. Making Redis invalidation events repeatable **does not solve** idempotency of the payment action.

Write APIs should include:

- Request IDs or idempotency keys tied to business intent.
- Unique constraints / transaction states in the database to prevent duplicate writes.
- Optimistic locking or row locks for concurrent updates.
- Distinct outbox event IDs for safe replay.
- API responses reflecting the committed DB outcome; if the DB outcome is uncertain, clients query a status endpoint using the idempotency key.

If the DB commit succeeded yet invalidation failed, should the API return 500? **There is no single universal answer.** In an eventual-consistency flow, returning 500 easily causes clients to retry an already-committed mutation, so returning business success while leaving invalidation pending in the outbox may be better. Under a contract forbidding stale cache reads after writes, succeed only once the condition is met or instruct clients to read the source; another transaction design may be needed. Keep **database success** separate from **cache-sync completion** in both API design and telemetry.

## 7. Update Strategies and Trade-Offs

| Strategy | Simple flow | Pros | Partial-failure risks |
|---|---|---|---|
| Cache-aside + invalidate | DB commit → `DEL` | Easy to implement; authoritative source | Stale window; lost invalidations on crash without outbox |
| Cache-aside + outbox | DB update + outbox commit → relay `DEL` | Retryable and auditable | Asynchronous sync; staleness window still exists |
| Write-through | App updates DB and cache in one flow | Cache stays close to new data | One succeeds while the other fails; no shared atomicity |
| Write-behind | Write Redis then flush to DB | Low write latency | Business data loss before flush; complex recovery |
| CDC-driven invalidation | DB commit → CDC event → Redis invalidate | Covers multiple DB writers | Lag, duplicate/out-of-order events, backpressure |
| Versioned cache / fencing | Each copy carries version, updated in order | Prevents certain stale events overwriting newer data | Needs trustworthy source versions, logic, and marker lifecycles |
| Strong read from DB | Read source directly on critical decisions | Eliminates stale-cache read risk | Higher latency and origin load |

These are **architectural patterns**, not one-size-fits-all formulas for every data type. Display caches may tolerate eventual consistency, whereas payments or resource allocation usually require transactions at the authoritative source.

### 7.1. When Does TTL Act as a Safety Net?

TTL limits how long a cached entry lives if an invalidation is missed, yet it is not proof data is always accurate. For example, a 5-minute TTL starts **when the entry is written**; if a request reads an old price and repopulates the cache after invalidation, the TTL restarts from that repopulation time. Failure chains, races, or buggy refreshes can keep stale data alive longer than expected.

Pair TTL with: invalidation events, durable retries, version/fencing when needed, staleness monitoring, and direct verification on critical endpoints. Redis eviction can also purge keys before TTL expiry, so every read path must tolerate cache misses.

## 8. Subtle Race Condition: Cache Repopulated with Stale Data

Stale data does not arise only when `DEL` fails. Consider two concurrent requests:

```text
t1  Reader A: GET Redis -> MISS
t2  Reader A: SELECT product v7 from DB (pre-update snapshot)
t3  Writer B: UPDATE product to v8; COMMIT
t4  Writer B: DEL cache:product:42 -> succeeds
t5  Reader A: SET cache:product:42 = v7, TTL 300 s
t6  Reader C: GET Redis -> HIT v7 (DB is now v8)
```

`DEL` returned success, yet **the old value reappeared**. This is a race between **cache fill** and **invalidation**. Simply following "DB commit first, DEL second" still leaves this window open. Outbox events help delete if the relay runs afterward, yet if the event fires once before step t5, the stale copy can live until TTL expiry.

### 8.1. Ways to Reduce the Risk

**Option A — Explicit, acceptable staleness bound:** short TTL, reliable invalidation, drift monitoring. Suits low-risk display data; do not claim linearizability.

**Option B — Version in payload checked before use:** every record carries `version` from the DB. Critical callers check source version or read the DB directly; if cache version is lower, ignore it. Adds version-check cost and requires an authoritative version provider.

**Option C — Monotonic version/fencing in Redis:** update events carry the new version; Redis keeps a **watermark** to reject fills with older versions. Properly designed, Reader A carrying v7 cannot write once watermark v8 is set. Redis Lua executes comparison + update atomically on a single key.

**Option D — Per-key serialization:** use locks or singleflight for fills/invalidations if load and hold times allow; account for crashes, lease expiry, fencing tokens, and avoiding lock bottlenecks. A simple Redis lock alone cannot guarantee consistency if leases expire mid-flight.

**Option E — Client-side read-your-writes:** after a write, return the committed value or bypass the cache for subsequent requests until observing a sufficiently new version. This is a client-scoped contract, not immediate visibility for every reader system-wide.

### 8.2. Example Version Guard Using Redis Hash and Lua

Suppose the DB has a monotonically increasing `product.version`. The cache uses a Hash with two fields: `version` and `payload`. When the DB commits a new version, an event goes to Redis to set the marker and delete the payload. When a reader fetches from the DB, it may write the cache only if its version is not older than the marker.

**Cache fill script** (illustrative code run via `EVAL` or managed via `SCRIPT LOAD`):

```lua
-- KEYS[1]: cache key
-- ARGV[1]: integer version from database
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL milliseconds
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'version') or '-1')

if current > incoming then
    return 0  -- Fetched source data is older than watermark
end

if current == incoming
   and redis.call('HEXISTS', KEYS[1], 'payload') == 1 then
    return 0  -- Same version already cached, no rewrite needed
end

redis.call('HSET', KEYS[1],
           'version', ARGV[1],
           'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ARGV[3])
return 1
```

**Version-aware invalidation script**:

```lua
-- KEYS[1]: cache key
-- ARGV[1]: new version committed in database
-- ARGV[2]: marker retention TTL milliseconds
local incoming = tonumber(ARGV[1])
local current = tonumber(redis.call('HGET', KEYS[1], 'version') or '-1')

if current > incoming then
    return 0  -- Stale event arrived late: ignore
end

redis.call('HSET', KEYS[1], 'version', ARGV[1])
redis.call('HDEL', KEYS[1], 'payload')
redis.call('PEXPIRE', KEYS[1], ARGV[2])
return 1
```

When a cache key holds `version` without `payload`, readers treat it as a **MISS** and query the source; readers must never treat a marker as valid data. Before serving cache hits, fetch both `version` and `payload` in one command or script to avoid mixing two states. Use `HMGET` for both fields and validate schema decoding; bypass if payload is absent.

This is a **conditional race-reduction technique**, not a strong consistency guarantee:

- Watermarks living in Redis can **be evicted, expire via TTL, vanish on restart/failover, or not yet arrive from the outbox relay**. If the marker vanishes, a stale reader can write v7 again.
- Marker TTL must exceed the longest possible in-flight stale DB read/fill including retries, while still accounting for relay lag, clock differences, and marker loss. No arbitrary finite TTL prevents races forever.
- Events must carry **committed** versions from the source; every write path must obey versioning.
- Redis Cluster requires keys in one Lua script to reside in the same hash slot; the example above uses **one key** for simplicity. With multiple related keys, consider hash tags and hotspot effects.
- `tonumber` in Lua uses floating point; 64-bit versions can exceed exact integer precision ($2^{53}$). For very large versions, use safe string/numeric representations and comparisons to avoid ordering errors.
- Scripts do not verify DB commits; they only enforce update ordering **inside Redis**. When guaranteed freshest reads are required, continue using the database or a protocol designed with corresponding guarantees.

For systems not needing this strictness, outbox + TTL + explicit staleness contracts may be simpler and more effective. Version/fencing complexity must be justified by risk level.

## 9. Out-of-Order Events and Duplicate Processing

With multiple writers or consumers, event `product v9` may be processed before `product v8`. If consumers blindly **`SET` payloads** from events without checking versions, late `v8` overwrites newer `v9`.

Rules:

1. Events must carry `aggregate_id`, `aggregate_version`, `event_id`, and timestamp/business type.
2. Consumers apply updates by **monotonic version**, ignoring versions lower than the observed watermark.
3. Events with the same ID may be redelivered; handling must be idempotent.
4. When using pure `DEL`, late stale events usually cause **extra misses** rather than inserting stale data directly; however, stale refills on read paths still need handling.
5. If strict per-aggregate ordering is needed, partition by aggregate ID or use appropriate synchronization; never assume queues preserve order across multiple partitions/workers.
6. When consumers trigger additional side effects (emails, payments, stream publishes), idempotent `DEL` does not automatically make those other side effects idempotent.

### 9.1. Why "Exactly Once" Is Usually Too Strong a Claim

A relay can publish to Redis successfully and crash before marking the outbox processed. Upon restart, it sends again. That is **at-least-once** delivery paired with deduplication/idempotency. Guaranteeing exactly-once business effects across multiple systems requires scoped definitions and explicit constraints; never infer it merely from using Redis Streams, queues, or an outbox.

**Redis Streams** can carry invalidation or business events, but consumer groups, pending entries, ACKs, and crash recovery must be designed properly. If a Stream exists only in Redis while Redis fails, it does not replace an **outbox committed inside the DB transaction**.

## 10. Do Redis Replication, Failover, and Durability Eliminate All Errors?

Redis provides replication, Sentinel, Cluster, and persistence. They improve availability or durability of **Redis**, not cross-system synchronization.

| Mechanism | What it helps with | What it does not solve alone |
|---|---|---|
| Redis RDB | Periodic snapshots for recovery | DB commit and Redis invalidation are not atomic |
| Redis AOF | Logs Redis commands per fsync config | DB outbox events are not committed atomically with AOF |
| Redis replication | Keeps copies for HA | Replicas can lag and lack the latest commands |
| Sentinel | Monitors and fails over non-Cluster Redis | Does not prove cache was invalidated across all readers |
| Redis Cluster | Partitions hash slots and scales load | Does not create atomic transactions with SQL databases |
| `WAIT` / `WAITAOF` | Can increase replication/persistence acknowledgements per command and version conditions | Does not make Redis a JDBC transaction participant |

If an application reads from Redis replicas, factor in **replication lag**: an invalidation or update on the primary does not appear instantly on replicas. For cache-aside, depending on the model, reading from primary avoids Redis-internal lag yet does not close the DB/Redis gap. For data requiring exact transactional decisions, use the authoritative source at an appropriate isolation/consistency level.

Keys disappearing due to eviction, TTL, or failover are normal cache behavior, so systems must regenerate safely without losing business data or equating `GET nil` with "record deleted from database."

## 11. Testing Partial Failures via Fault Injection

Happy-path tests prove only that things work when every service is healthy. To verify a design, intentionally inject faults at defined cut points in an isolated environment.

### 11.1. Test Matrix

| Fault-injection scenario | Injection point | Minimum expectation |
|---|---|---|
| Database rollback | Before commit | Outbox rolls back too; no success confirmation returned |
| Redis unreachable | After DB commit | DB keeps new data, outbox stays pending, relay retries |
| Java process crash | After commit, before `DEL` | Committed event is processed after restart |
| Redis runs `DEL` yet ACK lost | Before relay marks event | Relay repeats safely; event ends up processed |
| Out-of-order events | v9 before v8 | v9 is not overwritten by v8 payload |
| Reader A misses before writer B commits | Reader fills after invalidation | Race detected; version/fencing policies behave as expected |
| Redis read timeout | During `GET` | Bounded fallback; errors not equated with non-existence |
| Redis down + DB overloaded | During fallback | Request limiting, clear errors, prevent cascade |
| Redis Cluster failover | During invalidation | Pending events not lost; check lag and consistency |
| Malformed schema or corrupt payload | Returned on cache hit | Corrupt data never served; regenerated or clear error raised |
| Duplicate invalidations | Relay replays same event | No duplicate business side effects |
| TTL expires before relay runs | Normal cache miss | Re-reads DB accurately; outbox completes per policy |

Test in Docker/Testcontainers or staging by blocking networks, restarting services, stopping Redis, injecting timeouts, and pausing/resuming consumers. Stay strictly within authorized environments; never inject faults in production without formal governance.

### 11.2. Meaningful Assertions

In tests, assert **actual post-failure state**, not just HTTP status codes:

```text
Given:
  DB product id=42, version=7, price=100
  Redis caches v7
When:
  Update DB price=120, version=8
  Redis DEL fails with timeout
Then:
  DB returns version=8, price=120
  Outbox contains pending event v8
  API does not falsely claim DB rolled back when commit succeeded
When:
  Redis recovers and outbox relay retry succeeds
Then:
  Event is marked processed
  Subsequent reads do not return stale cache beyond contract bounds
  Invalidation lag metric reflects the delay
```

For eventual consistency, tests should wait up to a **bounded deadline** before concluding PASS/FAIL; never wait indefinitely for conditions to appear by luck. If a freshness SLO requires 99.9% of invalidations within 10 seconds, measure the wait-time distribution rather than confirming a single lucky pass.

### 11.3. A Reproducible Race Test

Use barriers/latches in service tests:

1. Reader A runs `GET` Redis and sees `MISS`; pause A right after reading DB version 7.
2. Writer B updates DB to version 8, commits, and runs invalidation successfully.
3. Release A to perform cache fill with version 7.
4. Reader C inspects Redis and the API output.
5. Run the exact same schedule with plain cache-aside and with version/fencing. Document why the first case goes stale.

This test is essential because races may occur rarely in production yet are very hard to diagnose after the fact.

## 12. Observability and Alerting to Detect Data Drift

Observe the entire pipeline **from DB commit to cache adjustment**, alongside source health and request metrics.

| Metric group | Examples | Meaning |
|---|---|---|
| DB write | `db_write_success_total`, `db_write_conflict_total` | Commits and conflicts at source |
| Outbox | `outbox_pending_events`, `outbox_oldest_age_seconds` | Backlogged events and waiting duration |
| Relay | `cache_invalidation_attempt_total`, `cache_invalidation_failure_total` | Retries and connection failures |
| Lag | `cache_invalidation_lag_seconds` histogram | Interval from DB commit to Redis ACK |
| Cache lookup | `cache_hit_total`, `cache_miss_total`, `cache_error_total` | Hit rates and bypasses |
| Freshness | `cache_stale_detected_total`, `cache_version_reject_total` | Stale observations and rejected old-version writes |
| API | p50/p95/p99, error/timeout, source fallback | Real user experience |
| Redis | `INFO stats`, `INFO memory`, `INFO persistence` | Cache health and behavior |
| Database | QPS, CPU, lock waits, pool saturation | Load surges when caching degrades |

Never put `product_id`, `user_id`, or raw Redis keys into metric labels due to cardinality and sensitive data risks. Use routes and cache families; record event IDs / aggregate IDs in access-controlled logs when tracing is needed.

Illustrative alert thresholds:

- Oldest unprocessed outbox event `> 30 seconds` when freshness target is 10 seconds.
- Invalidation failure rate spikes abnormally after a deployment.
- Stale cache detections rise while `DEL` successes remain high: suspect stale refills or lagging Redis replica reads.
- Cache hit ratio plummets and origin QPS/p99 surge: suspect Redis outage, evictions, mass TTL expiry, or invalidation storms.

**Note on metric meaning:** `cache_invalidation_lag_seconds` measures up to the relay's Redis ACK—it does not prove readers stopped seeing old values under races, replica lag, or app-local caches. To measure "user-visible freshness," sample/verify values at the read layer.

## 13. Runbook When Redis and Database Diverge

An incident procedure helps operators make decisions without damaging the source of truth.

### Step 1 — Identify the Authoritative Source

In cache-aside, the database is the source of truth. Inspect the actual record, committed transaction/version, and required freshness. If it is unclear whether a DB transaction committed, check idempotency keys or query business state before replaying requests.

### Step 2 — Confirm Failure Scope

Check whether Redis is reachable, which key/value versions exist, whether all app instances see the same symptom, whether local caches/CDNs sit in front, and whether Redis replicas are being read. Inspect outbox pending counts, consumer lag, and retrying events.

### Step 3 — Protect Access

If stale data poses risk, temporarily bypass caches or route critical endpoints to the source DB with load limits. If the database cannot handle full traffic, use feature flags to shed non-core features, rate limits, admission control, or controlled errors.

### Step 4 — Restore the Invalidation Mechanism

Fix Redis connectivity, ACL permissions, routing, failover, or broken consumers; drain pending outbox items with backoff. For specific keys once the DB is confirmed authoritative, re-invalidate after evaluating impact. Never run `FLUSHALL` in production "just to be sure": that can wipe non-cache state and trigger a severe cache stampede.

### Step 5 — Reconcile

Verify representative versions and payloads by cache family across DB, Redis, and API responses. If bugs dropped events, run a reconciliation job over mutated aggregate IDs or a bounded scan. Never run broad `KEYS *` in production Redis to take inventory.

### Step 6 — Close the Incident with Evidence

Record the timeline, pending event counts, max/p99 lag, observed stale rate, API latency, and configuration changes. Update fault-injection tests, TTLs, or outbox pipelines so similar failures surface earlier.

## 14. Common Pitfalls

| Pitfall | Why it is wrong | How to fix |
|---|---|---|
| Deleting Redis before DB commit | Readers can repopulate stale data before commit | Commit DB first, then invalidate |
| Believing `@Transactional` covers Redis | Transaction manager is not automatically atomic with Redis | Outbox/compensation and explicit consistency contracts |
| Calling `DEL` after commit without durable retries | Crashing between steps loses invalidation | Commit outbox event with DB |
| Treating `DEL` timeout as definitely unexecuted | ACK may drop after Redis processed it | Idempotent retries and verification |
| Marking outbox "processed" before calling Redis | Crashes can skip events forever | ACK only after operation succeeds |
| Letting consumer v8 overwrite v9 | Events can arrive out of order | Monotonic versions / fencing |
| Checking only that `DEL` succeeded | Old readers can re-cache v7 after `DEL` | Test stale refills and apply proper policy |
| Using TTL to promise no staleness | TTL starts on set; refreshes/races extend it | Track versions/freshness or bypass to DB |
| Returning 404 when Redis errors | Timeouts do not mean "does not exist" | Distinguish `MISS`, `ERROR`, and `NOT_FOUND` |
| Enabling unbounded fallback | DB crashes when cache goes down | Bulkheads, deadlines, circuit breakers |
| Retrying entire write requests on error responses | DB may have committed; business logic repeats | Idempotency keys and DB state checks |
| Treating replication/AOF as cross-system transactions | Protects only Redis to a bounded degree | Define DB/Redis consistency separately |
| Deleting all keys to fix async drift | Risks losing unrelated data and overloading origin | Scoped invalidation, reconciliation, and controlled recovery |

## 15. Hands-On Exercises

### Exercise A — Failure Matrix Analysis

A service writes product prices to PostgreSQL; Redis stores `cache:product:42` with a 10-minute TTL. At 10:00, the DB commits a new price. `DEL` times out; Redis keeps the old copy until 10:09. The system promises displayed data is at most 60 seconds stale.

Answer:

1. Must the database roll back because Redis timed out? Why or why not?
2. Was the freshness SLO met?
3. What evidence should be logged to distinguish a failed invalidation from a lost ACK?
4. Design an outbox record, retry/backoff, and alert when an event stays unprocessed over 60 seconds.
5. If this price is **used to charge checkout payments**, which read path must change?

### Exercise B — Concurrency Analysis

Three actors: Reader A, Writer B, and Reader C. Schedule:

```text
A: Redis miss -> DB read version 12
B: DB commit version 13 -> Redis DEL success
A: Redis SET version 12 with TTL 5 minutes
C: Redis hit version 12
```

Explain why "DB commit first, DEL second" is still insufficient. Draw a diagram or write a barrier/latch test reproducing the case. Compare at least two options: accepting bounded staleness vs. version watermark/fencing. Explain what happens if the watermark is evicted.

### Exercise C — Outbox Design in Java

Design an API updating product titles using database optimistic locking. In the same transaction, persist the product mutation and one unique outbox event. Build a consumer with claiming, retries, and marking processed after Redis ACK. Write tests for:

- Database rollback.
- Redis down for 5 minutes then recovering.
- Relay crashing after `DEL` before marking processed.
- Event version 15 arriving after version 16.

For each case, verify DB version, outbox pending state, cache value, HTTP status, and alert metrics.

### Exercise D — Read-Path Fault Tolerance

An app serves 3,000 requests/s with a 99% cache hit ratio; each miss reads the DB. Estimate normal DB QPS under 1 lookup = 1 DB read. When Redis goes down completely, how many QPS could hit the DB without fallback caps? If the DB's safe cap is 300 QPS, propose admission/rate-limiting mechanisms and responses for the remaining requests.

*Hint:* with healthy caching there are roughly 30 DB reads/s; during total cache outage, traffic can surge to 3,000 reads/s without shedding—10x over capacity.

## 16. Self-Check Questions

1. How does a partial failure between a DB and Redis differ from a database rollback?
2. Why do `MULTI`/`EXEC` and `@Transactional` not create a shared transaction?
3. DB committed, Redis `DEL` timed out: can you conclude Redis did not delete the key?
4. Why must cache invalidation occur after commit?
5. What does a transactional outbox guarantee, and what does it **not** guarantee?
6. Why are `DEL` retries relatively safe while `INCR` retries can be dangerous?
7. Can stale cache appear after `DEL` succeeds? Provide an event schedule.
8. What consequences can out-of-order invalidation events cause?
9. Does `TTL` replace a read-your-writes commitment?
10. When Redis is the sole store for sessions or business events, how do handling policies differ?
11. Is measuring outbox lag enough to confirm users no longer see stale data?
12. When Redis goes down, why must DB fallback have concurrency limits?
13. In Redis Cluster, what requirement must multi-key Lua scripts satisfy?
14. When must you bypass cache and read the authoritative database directly?

## References

- Redis, *Transactions*: https://redis.io/docs/latest/develop/using-commands/transactions/
- Redis, *Key expiration*: https://redis.io/docs/latest/commands/expire/
- Redis, *DEL*: https://redis.io/docs/latest/commands/del/
- Redis, *EVAL*: https://redis.io/docs/latest/commands/eval/
- Redis, *Persistence*: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Redis, *Replication*: https://redis.io/docs/latest/operate/oss_and_stack/management/replication/
- Redis, *Streams*: https://redis.io/docs/latest/develop/data-types/streams/
- PostgreSQL, *Transaction Isolation*: https://www.postgresql.org/docs/current/transaction-iso.html/
- Spring Framework, *Transaction Management*: https://docs.spring.io/spring-framework/reference/data-access/transaction.html/

> **Remember:** For caches backed by a database, business mutations are confirmed by the source's transaction. Redis can fail independently, requiring post-commit invalidation recovery, timeout/idempotency handling, safeguards against stale reader fills, and measurement of actual drift. When a decision cannot tolerate stale data, execute it at the authoritative source under an appropriate isolation level.
