# Concurrent Access, Duplicate Updates, and Stale Cache Data

> **Chapter:** Cache and Redis  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI test suite.

## Learning objectives

After this lesson, you will be able to:

1. Explain causes and consequences of **cache stampede**, **lost update**, **duplicate command**, **stale read**, and **stale repopulation** in multi-request/multi-instance systems.
2. Distinguish **PostgreSQL as the source of truth** from **Redis as a read acceleration tier**; understand why TTL and invalidation do not guarantee absolute consistency.
3. Design **cache-aside**, stampede protection, duplicate-request control using business keys and database transactions, and write-after-invalidate race mitigation via **generation/version fencing** where appropriate.
4. Evaluate **SET NX PX**, token locks, Lua compare-and-delete, single-flight, optimistic locking, DB unique constraints, and post-commit transactions, along with their limits.
5. Write integration tests with **JUnit Jupiter, Spring TestContext, Testcontainers PostgreSQL/Redis, JdbcTemplate, and StringRedisTemplate** to verify real state, TTL, cache hit/miss, concurrency bugs, and cleanup.
6. Identify limits of single-instance tests, coordinate interleavings with latches/barriers instead of sleeps, and run hard-to-reproduce scenarios reliably in CI.

## 1. An API returning right data does not prove the cache is right

Suppose Inventory Service provides:

~~~http
GET /v1/stock/SKU-42
POST /v1/reservations
Content-Type: application/json

{"orderId":"ORD-42","sku":"SKU-42","quantity":2}
~~~

**GET** is accelerated by Redis. **POST** uses a PostgreSQL transaction to decrement available stock and insert a reservation. Under manual testing, everything may appear to work:

1. Stock has **available=3**.
2. First GET returns 3 and warms the cache.
3. POST reserves 2; PostgreSQL updates stock to 1.
4. Service deletes the cache key.
5. Next GET returns 1.

In real traffic, however, many requests run concurrently. What can go wrong:

- Two reservation requests with the same **orderId** create duplicate records or decrement stock twice.
- Two requests with different **orderId**s both see available=1 and both deduct stock if read-check-write is non-atomic.
- A hundred GETs hit a Redis miss together and query PostgreSQL simultaneously, causing a **cache stampede**.
- A GET reads an **old value from DB** and stalls before writing cache; POST commits and deletes cache; the old GET then **SETs the stale data back**.
- A Kafka invalidation message lags or gets lost; instances keep serving stale cached data.
- A write commits to DB successfully while Redis temporarily disconnects, leaving cache stale until TTL.
- Two value-update events arrive out of order, and the older event overwrites the newer state.

These bugs are **related yet distinct**. Distinguish mechanisms, transaction boundaries, and required test evidence before choosing a fix.

## 2. Responsibility map across PostgreSQL, Redis, and the application

~~~mermaid
flowchart LR
    U[Concurrent HTTP clients] --> C[Inventory API]
    C --> Q[Stock Query Service]
    C --> W[Reservation Command Service]
    Q --> R[(Redis cache)]
    Q --> P[(PostgreSQL source of truth)]
    W --> P
    W -. Invalidate after commit .-> R
    W -. Outbox/event if needed .-> K[(Kafka)]
    K -. Consumer updates cache/projection .-> R
~~~

| Component | Responsibility | Does NOT guarantee |
|---|---|---|
| **HTTP/controller** | Receives requests, validates, returns status and error codes | Does not stop races merely because a request passed validation |
| **Application service** | Coordinates business logic, cache policy, commands/idempotency | Cannot commit PostgreSQL and Redis in one local ACID transaction |
| **PostgreSQL** | Transactions, UNIQUE/CHECK/FK, atomic conditional UPDATE, locks | Does not automatically invalidate Redis cache |
| **Redis** | Ephemeral storage, TTL, atomic primitives on a Redis instance/primary | Does not automatically know the latest PostgreSQL row |
| **Kafka/outbox** | Propagates events and asynchronous work when designed | Does not give exactly-once side effects at destination DB by default |
| **Spring TestContext** | Bootstraps/caches test ApplicationContext, manages test infrastructure | Does not automatically clean up DB, Redis, or broker state |
| **Testcontainers** | Runs real dependencies in a controlled setup | Does not automatically create races between two sequential requests |

**Priority principle:** for stock reservations, deciding whether stock may be deducted and inserting a valid reservation must be governed by **PostgreSQL transactions/constraints**, never by `available` read from Redis. Redis can serve **reference** reads for GET; if GET needs strong consistency, read paths must define exact guarantees.

## 3. Concurrency failure modes named accurately

### 3.1. Duplicate command: one business intent sent multiple times

A client sends a reservation POST, the server commits, and the response is lost. The client retries with the same **orderId**. If code blindly reads stock and decrements every time:

~~~text
POST(orderId=ORD-42, quantity=2)
  → PostgreSQL commits reservation and decrements stock
  → HTTP response lost
POST(orderId=ORD-42, quantity=2) second attempt
  → code decrements stock again without idempotency
~~~

This is a **duplicate command**, not a cache stampede. It requires a **business idempotency key**, a DB unique constraint, a transaction, and a policy returning results for matching key/payload—not increasing Redis TTL or adding `@Cacheable`.

### 3.2. Lost update or oversell: two distinct intents competing for the same resource

~~~text
Stock.available = 1

Request A: READ available=1
Request B: READ available=1
Request A: UPDATE available=0
Request B: UPDATE available=0

Both requests believe they reserved one unit.
~~~

If code reads an entity, checks in Java, and writes back without locking/versioning/conditional updates, updates get lost or inventory oversells. Proper fixes normally use **atomic conditional SQL updates**, optimistic locking, or pessimistic locking inside a DB transaction.

### 3.3. Cache stampede: many readers recomputing one key together

~~~text
Redis GET stock:SKU-42 → MISS
Redis GET stock:SKU-42 → MISS
Redis GET stock:SKU-42 → MISS
                ↓
  100 simultaneous queries to PostgreSQL
                ↓
  Connection pool exhausted, latency spikes
~~~

When a hot key expires or is invalidated, simultaneous readers rush the DB. Redis itself works normally; the flaw is in **cache-miss handling**.

### 3.4. Stale read: returning old values after the database advanced

For instance, DB committed `available=1` while Redis still holds `available=3`. A GET reads cache and returns **3**. That is a **stale read**.

Staleness may be acceptable for low-risk product descriptions, yet must never silently govern **payments, reservations, credit limits, or permissions**. Tolerance depends on the business contract.

### 3.5. Stale repopulation: reader writes old data back after invalidation

~~~mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Redis
    participant DB as PostgreSQL
    participant W as Writer W
    R->>C: GET stock:SKU-42 → MISS
    R->>DB: SELECT available → 3
    Note over R: Reader stalls before SET
    W->>DB: UPDATE available=1, COMMIT
    W->>C: DEL stock:SKU-42
    R->>C: SET stock:SKU-42 = 3
    Note over C: Redis holds the OLD value again
~~~

This is a **read-before / write-after** race, also known as **stale cache fill after invalidation**. Many developers assume "write DB then DEL cache" prevents all stale reads, yet a slow in-flight reader **can still SET after the DEL**.

### 3.6. Out-of-order events: old notification arrives after new notification

When caches update via Kafka:

~~~text
Event E1: stock.available=3, version=7
Event E2: stock.available=1, version=8

Consumer observes E2 before E1 due to topology/processing layout.
If SET blindly: Redis 1 → Redis 3 (wrong).
~~~

Do not assume Kafka scrambles records **within one partition**; Kafka preserves order within a properly consumed partition. However, multiple topics/partitions, retries, parallel consumer processing, or multiple event sources can cause **application to cache** out of business-version order. Always inspect the real topology.

## 4. Cache-aside: starting point and limits

### 4.1. Basic read and write flows

With **cache-aside** (lazy loading):

~~~text
READ(key):
  value = Redis.GET(key)
  if value exists:
      return value
  value = PostgreSQL.SELECT(key)
  Redis.SET(key, value, ttl)
  return value

WRITE(command):
  BEGIN PostgreSQL transaction
  validate + UPDATE/INSERT
  COMMIT PostgreSQL transaction
  Redis.DEL(key)
~~~

**Benefits:** simple, keeps Redis out of SQL transactions, caches only requested keys. **Risks:** miss stampedes, reader stale fills, post-commit invalidation failures, cross-node/consumer timing divergence.

### 4.2. Never call Redis DEL before commit as a default rule

Suppose a transaction updates stock from 3 to 1 (**uncommitted**) and deletes Redis immediately. Another reader misses, queries PostgreSQL under normal isolation, still sees **3**, and SETs 3. Then the writer commits 1 **without invalidating again** → stale cache.

Hence standard cache-aside **commits DB first, then invalidates cache**. In Spring, use after-commit callbacks or `AFTER_COMMIT` event listeners, while still handling crashes or Redis outages **between commit and DEL**.

### 4.3. AFTER_COMMIT still does not give ACID across PostgreSQL and Redis

~~~text
PostgreSQL COMMIT succeeds
       ↓
Process crash / Redis timeout
       ↓
Cache key remains undeleted
~~~

Here DB is right while cache stays stale until TTL, retry/reconciliation, or another invalidation. Post-commit callbacks enforce **intentional ordering**, not a distributed transaction across both stores.

For high-reliability mutations, write a **transactional outbox** in the DB transaction and let a publisher send invalidation events with retries; consumers must be idempotent and block older events from overwriting newer ones. **TTL remains a fallback cap**, never an immediate update guarantee.

### 4.4. TTL limits only one kind of staleness

~~~text
SET stock:SKU-42 {"available":3} EX 30
~~~

A 30-second TTL limits how long a key persists if untouched. However:

- Readers refilling old values and resetting TTL can prolong staleness.
- Consumers reapplying old state keep cache wrong despite key TTLs.
- TTL never prevents double reservations or lost updates in DB.
- Many keys sharing an identical TTL can expire together → stampede.
- Redis manages expiration on its own engine; never treat millisecond key deletion as a business clock.

**TTL is a freshness/performance policy**, never a substitute for transactions and concurrency control.

## 5. Preventing duplicate updates: solve at the database before reaching for Redis locks

### 5.1. Never use Redis GET to decide whether a command was processed

Wrong pattern:

~~~text
if Redis.GET("processed:ORD-42") == null:
    UPDATE stock
    INSERT reservation
    Redis.SET("processed:ORD-42", "done")
~~~

Two concurrent requests can both see null on GET. Or PostgreSQL commits while Redis SET fails and the client retries. Conversely, Redis SET before DB commit followed by DB rollback makes the system falsely assume the command completed.

Redis offers atomic primitives, yet a lone **SET NX** lock **never guarantees transactional safety with PostgreSQL**. Commit order, mid-step failures, and lock expiry must each be handled explicitly.

### 5.2. Unique business keys and a single transaction are the primary defense

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('RESERVED'))
);
~~~

**UNIQUE(order_id)** protects business keys under concurrency, **CHECK(available>=0)** guards DB invariants, and **FK(sku)** blocks reservations for nonexistent SKUs. Depending on business contracts, an order may span multiple lines/SKUs; define the matching idempotency key—e.g., **UNIQUE(order_id, line_id)**—rather than blindly copying `UNIQUE(order_id)`.

### 5.3. Atomic conditional UPDATE against overselling

~~~sql
UPDATE stock
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

This is **a single conditional UPDATE running inside PostgreSQL**. For concurrent transactions updating the same row, the database serializes row locks and checks predicates per isolation rules—never two requests reading Redis snapshots and decrementing naively.

If **zero rows update**, either the SKU is absent or stock is insufficient. The service must distinguish/map per contract instead of returning one generic status. If a subsequent `INSERT reservation` fails inside the transaction, the earlier `UPDATE` **must roll back in the same transaction**.

### 5.4. A testable command flow

~~~text
reserve(orderId, sku, quantity):
  BEGIN PostgreSQL TRANSACTION
    validate quantity
    INSERT reservation marker with UNIQUE(order_id)
      ON CONFLICT(order_id) DO NOTHING
    if marker was not inserted:
        load existing reservation
        if same request payload: return existing result
        else: idempotency conflict
    UPDATE stock ... WHERE available >= quantity
    if zero rows updated: throw → roll back marker too
  COMMIT
  invalidate cache after commit
  return reservation result
~~~

**This is a reference algorithm**, not copy-paste SQL. A real implementation must handle missing SKUs (FK/404), roll back on errors, verify payload equivalence, and avoid catching unique-constraint exceptions inside a PostgreSQL transaction marked aborted and continuing queries carelessly.

Two distinct requirements need two distinct tests:

| Scenario | Business key | Contention source | Expected outcome |
|---|---|---|---|
| **Retry same command** | Same `orderId`, same payload | Duplicate request or event | One reservation, stock reduced once, response per idempotency contract |
| **Two customers compete for last unit** | Two distinct `orderId`s, same SKU | Same stock row | Only one request succeeds when `available=1` |

Do not test only "send POST twice sequentially" and claim concurrent writes are safe.

### 5.5. Difference between Redis locks and PostgreSQL constraints

A Redis lock can reduce concurrent contention **on the same business key**, yet should be treated as a **coordination optimization**, never the sole arbiter of correctness. Redis locks can expire before slow DB transactions finish; processes can crash or hit network partitions.

**DB UNIQUE constraints and atomic conditional UPDATEs** remain necessary whenever data accuracy matters. If a system relies on distributed locks for stronger correctness, it requires **fencing tokens** enforced at the protected resource plus failover/clock/lease/DB analysis; a timed Redis lock alone is insufficient.

## 6. Cache stampede and reducing load when many GETs miss simultaneously

### 6.1. In-process single-flight

One technique lets **a single request load data** for a key while concurrent callers await its result, e.g., via a map of **`CompletableFuture`s** per key:

~~~text
GET key:
  if cache HIT: return
  if inFlight[key] exists: wait on same future
  else:
      create inFlight[key]
      load DB once
      populate cache
      complete future
      remove inFlight[key]
~~~

This is **single-flight**: effective at deduplicating loads within one JVM. Yet if Inventory Service runs five pods, each pod has its own map and can still miss concurrently—allowing up to one load per pod. Single-flight **is not a distributed lock** and does not resolve stale-fill races during concurrent writer invalidation.

In Spring Cache, **`@Cacheable(sync=true)`** hints at synchronized cache loading; actual support, synchronization scope, and semantics depend on the **Cache implementation**. Never assume it provides a multi-pod distributed mutex or cross-system PostgreSQL/Redis atomicity.

### 6.2. Cache-fill lock with SET NX PX

Redis offers commands like:

~~~redis
SET lock:stock:SKU-42 token-unique NX PX 5000
~~~

If it returns **OK**, the caller holds a server-timed lease for up to ~5 seconds. If the lock already exists (no OK), other callers can:

- Poll the cache with **bounded backoff and timeout**.
- Fall back to reading the DB directly past a controlled deadline if cache remains cold.
- Return a deliberate error/retry-after if the system cannot absorb the load.

**Never** let all waiters spin at 1 ms and simultaneously query DB at the exact same deadline; that merely turns an immediate stampede into a delayed stampede.

### 6.3. Tokens prevent accidentally deleting someone else's lock

Unsafe release:

~~~text
Client A acquires lock, lease expires
Client B acquires new lock
Client A finishes → DEL lock (accidentally deletes B's lock)
~~~

To release a lease safely, **compare token and delete atomically**. Illustrative Redis Lua script:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = caller's held token
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

With Redis Cluster, all keys in a Lua script must map to the same **hash slot** when touching multiple keys. Since this script touches one key, cross-slot issues do not arise.

**Important:** Compare-and-delete avoids deleting B's lock, yet **does not halt A's execution** when its lease expires. A can still write stale results to cache or DB. Thus cache-fill locks should pair with **version/generation validation**, and never replace DB correctness.

### 6.4. TTL jitter, negative caching, and stale-while-revalidate

Other mitigations:

| Technique | Benefit | Limits / what to test |
|---|---|---|
| **TTL jitter** | Spreads key expirations over time | Does not prevent simultaneous misses caused by invalidation |
| **Single-flight** | Coalesces same-key loads per process | Does not coordinate across pods |
| **SET NX PX cache-fill lock** | Reduces loaders across instances when lease holds | Lease expiry, failover, stale loaders, waiter timeouts |
| **Negative caching** | Caches "not found" briefly to reduce DB penetration | Newly created SKUs may get stale 404 until invalidation/TTL |
| **Stale-while-revalidate** | Serves bounded stale per policy while refreshing async | Unsuitable for data requiring immediate accuracy |
| **Rate limit / concurrency cap** | Caps concurrent DB queries | Can add latency or shed/reject requests |
| **Hot-key prewarm** | Reduces cold misses after deploy or TTL | Can warm stale values if invalidation/ordering is broken |

Never claim **stale-while-revalidate** is safe for deciding stock availability on reservations. It may fit product recommendations or catalog listings, whereas reservation commands must rely on PostgreSQL atomic updates.

### 6.5. Bounding resources when stampedes still occur

Even with locks, monitor:

- Redis GET/SET latency, hit/miss ratios, and hot keys.
- Active loaders and waiters per key.
- HikariCP active connections and waiting threads.
- PostgreSQL query durations and slow queries.
- Lease timeouts, lock contention, and DB fallback counts.

If a lock holder fails before SETting cache, waiters need **deadlines**; unbounded waits turn cache misses into hung requests. When falling back to DB reads, cap concurrency to avoid overload.

## 7. Invalidation race: why DEL after COMMIT is still not enough

### 7.1. An interleaving that resurrects old cache

Suppose DB stock is 3 and cache misses:

| Step | Reader R | Writer W | PostgreSQL | Redis |
|---|---|---|---|---|
| T1 | GET miss | | available=3 | Key absent |
| T2 | SELECT → 3 | | available=3 | Key absent |
| T3 | Pauses before SET | UPDATE available=1; COMMIT | available=1 | Key absent |
| T4 | Still paused | DEL cache key | available=1 | Key absent |
| T5 | SET cache=3 | | available=1 | **Cache=3 stale** |
| T6 | Another GET HIT=3 | | available=1 | Stale until invalidation/TTL |

Sequential tests running **GET then POST** never encounter this race. That is why happy-path integration tests alone are insufficient.

### 7.2. Reordering DEL and UPDATE does not solve it on its own

**DEL before commit:** readers can miss, read uncommitted/old DB, and SET stale state.

**DEL after commit:** an older reader that executed SELECT before commit can still SET after DEL.

**DEL before and after commit:** shrinks some windows yet still fails against a slow reader spanning both DELs; adds no atomicity and retains crash/failure gaps. Delayed double deletes with fixed sleeps are hard to prove universally and prone to flakiness.

Strong consistency requires defining an explicit **linearization point** or routing reads/writes through the authoritative source; you cannot get strong consistency for free from uncoordinated cache-aside.

### 7.3. Using generation/epoch fencing to stop stale readers from SETting

One way to **suppress stale repopulation** tracks a per-SKU generation in Redis:

~~~text
stock:data:{SKU-42}   → JSON cached value
stock:epoch:{SKU-42}  → 7
~~~

Rules:

1. Reader misses, reads **epoch=e** before querying PostgreSQL.
2. Reader queries DB and builds the payload.
3. Reader SETs cache **only if epoch is still e**, checking and setting inside **one atomic Lua script**.
4. Writer commits DB, then **INCRs epoch and DELs cache** inside **one atomic Lua script**.
5. If a writer bumped epoch while the reader queried DB, the stale reader **is blocked from SETting**; it retries within bounds or falls back to DB per policy.

**Why must the script be atomic?** If Java calls **GET epoch** and **SET data** in two separate commands, a writer can INCR/DEL in between. Lua scripts execute atomically within that Redis server/primary.

~~~lua
-- CACHE_FILL_IF_EPOCH_MATCH
-- KEYS[1] = data key, KEYS[2] = epoch key
-- ARGV[1] = JSON payload, ARGV[2] = observed epoch, ARGV[3] = TTL milliseconds
local current = redis.call('GET', KEYS[2])
if current == false then current = '0' end
if current ~= ARGV[2] then
    return 0
end
redis.call('PSETEX', KEYS[1], tonumber(ARGV[3]), ARGV[1])
return 1
~~~

~~~lua
-- INVALIDATE_AND_BUMP_EPOCH
-- KEYS[1] = epoch key, KEYS[2] = data key
redis.call('INCR', KEYS[1])
redis.call('DEL', KEYS[2])
return 1
~~~

In **Redis Cluster**, both keys in a script must share the **same hash slot**. Key pairs sharing the **hash tag {SKU-42}** as shown guarantee co-location. If using other prefix/key builders, verify both keys share the exact Redis Cluster hash tag.

### 7.4. Limits of generation fencing

This design **prevents a specific class of races** while the Redis epoch persists and writers bump it:

- Reader observes e=7, writer bumps to 8, reader's later SET with e=7 is rejected.
- If reader SET before writer bumped, writer's DEL removes it during invalidation.

Remaining boundaries:

- **Gap between PostgreSQL COMMIT and Redis bump**: readers can observe stale cache. That is the cross-system consistency window.
- **Redis outage after COMMIT**: bump/invalidation fails and epoch lags; needs TTL, durable outbox/retry, or DB fallback.
- **Epoch key expired, evicted, or reset**: generation can revert to 0, letting an old reader slip past the check. Never put arbitrary short TTLs on epochs while in-flight readers exist, and plan memory/cleanup for growing key counts.
- **Redis failover and replication/persistence**: writes acknowledged before an async failover may vanish, weakening fencing. Never claim Redis scripts create durable distributed transactions with PostgreSQL.
- **Readers that already received stale payloads before invalidation**: fencing guards SET only; it cannot retroactively fix already-sent responses.

Data correctness still relies on **monotonically increasing database versions** and DB transactions. For commands needing strong consistency, bypass cache or use a formally analyzed coordination protocol.

### 7.5. Comparing versions inside payloads also helps

A cached payload can include:

~~~json
{
  "sku": "SKU-42",
  "available": 1,
  "version": 8
}
~~~

When events arrive out of order, update cache only if **`incomingVersion >= currentVersion`** (or strictly `>`) per rules. Checking and updating must be atomic in Redis via Lua or matching primitives.

**Caution:** if payload version 8 is deleted and event version 7 arrives later, "SET if key absent" would still write version 7. Keep a **high-watermark/tombstone** storing the latest known version even after data deletion, similar to generation fencing. Never rely solely on in-payload version checks when payloads can be deleted or expire.

## 8. Spring Boot example: reading stock via Redis while keeping PostgreSQL authoritative

### 8.1. Contract and consistency limits

Let us build an illustrative application:

~~~http
GET /v1/stock/{sku}
POST /v1/reservations
~~~

**GET /v1/stock/{sku}** serves informational stock with **bounded staleness** per cache/TTL and invalidation policy. Response:

~~~json
{"sku":"SKU-42","available":3,"version":7}
~~~

**POST /v1/reservations** executes transactions inside PostgreSQL; Redis is never used to decide stock sufficiency. Once POST succeeds, DB increments version and triggers post-commit invalidation.

In projects needing **strong read-after-write** even right after Redis disconnects, GET must not promise "always latest" via cache-aside alone. Critical reads can bypass Redis or use an explicitly specified consistency scheme. This lesson focuses on **reducing staleness and testing exact bounds**, never claiming linearizability across both stores.

### 8.2. Database schema and fixture

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status = 'RESERVED')
);
~~~

This schema is assumed to be created by **real Flyway/Liquibase migrations**, not created ad-hoc by JUnit before each method. In real systems, reservations may span multiple order lines and distinct business keys; adapt unique constraints accordingly.

### 8.3. Key namespace and payload

~~~text
stock:data:{SKU-42}   → {"sku":"SKU-42","available":3,"version":7}
stock:epoch:{SKU-42}  → "11"
~~~

In Redis Cluster, both keys share the hash tag **{SKU-42}** so Lua scripts touch one slot. Outside Cluster, the convention still keeps naming and cleanup clean.

**Never store the entire catalog under one giant key like "stock"** if any single SKU update invalidates a huge payload. Key granularity should match invalidation units, key counts, memory budgets, and query patterns.

### 8.4. Record and read-through cache with generation checking

The Java example below uses **Spring Boot 3.x, Spring Data Redis, Spring JDBC, and Jackson**. Configure the required starters, Redis connection, and PostgreSQL datasource, placing classes in valid project packages.

~~~java
import java.util.List;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

record StockSnapshot(String sku, int available, long version) {}

@Service
class StockReadCache {
    private static final String FILL_IF_EPOCH_MATCH = """
        local current = redis.call('GET', KEYS[2])
        if current == false then current = '0' end
        if current ~= ARGV[2] then return 0 end
        redis.call('PSETEX', KEYS[1], tonumber(ARGV[3]), ARGV[1])
        return 1
        """;

    private static final String INVALIDATE_AND_BUMP = """
        redis.call('INCR', KEYS[1])
        redis.call('DEL', KEYS[2])
        return 1
        """;

    private static final DefaultRedisScript<Long> FILL_SCRIPT =
        new DefaultRedisScript<>(FILL_IF_EPOCH_MATCH, Long.class);

    private static final DefaultRedisScript<Long> INVALIDATE_SCRIPT =
        new DefaultRedisScript<>(INVALIDATE_AND_BUMP, Long.class);

    private static final long CACHE_TTL_MILLIS = 30_000;

    private final StringRedisTemplate redis;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    StockReadCache(StringRedisTemplate redis,
                   JdbcTemplate jdbc,
                   ObjectMapper json) {
        this.redis = redis;
        this.jdbc = jdbc;
        this.json = json;
    }

    static String dataKey(String sku) {
        return "stock:data:{" + sku + "}";
    }

    static String epochKey(String sku) {
        return "stock:epoch:{" + sku + "}";
    }

    StockSnapshot loadFromDb(String sku) {
        var rows = jdbc.query(
            """
            SELECT sku, available, version
            FROM stock
            WHERE sku = ?
            """,
            (rs, index) -> new StockSnapshot(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getLong("version")
            ),
            sku
        );
        return rows.stream().findFirst().orElseThrow(() ->
            new ResponseStatusException(
                HttpStatus.NOT_FOUND, "SKU not found"
            )
        );
    }

    StockSnapshot find(String sku) {
        for (int attempt = 0; attempt < 3; attempt++) {
            String hit = redis.opsForValue().get(dataKey(sku));
            if (hit != null) {
                return decode(hit);
            }

            String observedEpoch =
                redis.opsForValue().get(epochKey(sku));
            if (observedEpoch == null) {
                observedEpoch = "0";
            }

            StockSnapshot fromDb = loadFromDb(sku);
            if (installIfEpochMatches(sku, observedEpoch, fromDb)) {
                return fromDb;
            }
            // Writer changed generation: do not SET old snapshot.
            // Retry within bound then fall back to DB.
        }

        return loadFromDb(sku);
    }

    // Package-private so integration tests build deterministic interleavings.
    boolean installIfEpochMatches(String sku,
                                  String observedEpoch,
                                  StockSnapshot view) {
        Long installed = redis.execute(
            FILL_SCRIPT,
            List.of(dataKey(sku), epochKey(sku)),
            encode(view),
            observedEpoch,
            String.valueOf(CACHE_TTL_MILLIS)
        );
        return Long.valueOf(1).equals(installed);
    }

    void invalidateAfterCommit(String sku) {
        Long result = redis.execute(
            INVALIDATE_SCRIPT,
            List.of(epochKey(sku), dataKey(sku))
        );
        if (!Long.valueOf(1).equals(result)) {
            throw new IllegalStateException(
                "Redis invalidation not confirmed for " + sku
            );
        }
    }

    private String encode(StockSnapshot view) {
        try {
            return json.writeValueAsString(view);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize stock snapshot", e
            );
        }
    }

    private StockSnapshot decode(String value) {
        try {
            return json.readValue(value, StockSnapshot.class);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Invalid cached stock snapshot", e
            );
        }
    }
}
~~~

**Part-by-part explanation:**

1. **`dataKey`** stores the payload with TTL. **`epochKey`** holds the generation counter used to detect invalidations occurring while a reader loads DB.
2. Reader misses, reads generation, loads DB, and runs Lua to **verify generation and SET** in one atomic Redis call.
3. After committing, writer runs Lua to **INCR generation and DEL payload** in one atomic Redis call.
4. If a writer overtook the reader, **`FILL_SCRIPT`** returns **0**; reader retries bounded times without SETting the stale snapshot.
5. After three failed installs, this example **reads DB directly** to avoid infinite loops. That is an illustrative policy; production systems may add circuit breakers/backpressure.

**Do not misinterpret:** this service **does not** guarantee every GET immediately after DB commit sees the new version. The pre-invalidation gap, Redis outages, and Redis failover issues remain. **Redis GET errors** or **corrupt cached JSON** throw exceptions in this example; production must decide explicitly between fail-open (bypass cache to DB) or fail-closed, plus logging/circuit breakers, retries, and safe corrupt-entry handling per business rules.

### 8.5. Controller only returns snapshots, never writes cache directly

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/stock")
class StockController {
    private final StockReadCache cache;

    StockController(StockReadCache cache) {
        this.cache = cache;
    }

    @GetMapping("/{sku}")
    StockSnapshot find(@PathVariable String sku) {
        return cache.find(sku);
    }
}
~~~

The controller exercises the real HTTP path while **`StockReadCache`** centralizes cache-aside policy. Never scatter **`RedisTemplate`** directly across dozens of controllers; centralizing the cache boundary lets you test TTLs, stale fills, and invalidation uniformly.

### 8.6. Cache invalidation after PostgreSQL commit

The minimal writer below performs only an **atomic decrement** and cache invalidation without inserting a reservation. It illustrates the transaction boundary; a complete reservation command must include **INSERT reservation** and unique/idempotency handling as in section 5 within the same transaction.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}

@Service
class StockCommandService {
    private final JdbcTemplate jdbc;
    private final StockReadCache cache;

    StockCommandService(JdbcTemplate jdbc, StockReadCache cache) {
        this.jdbc = jdbc;
        this.cache = cache;
    }

    @Transactional
    public StockSnapshot reserveAvailable(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        var rows = jdbc.query(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            RETURNING sku, available, version
            """,
            (rs, i) -> new StockSnapshot(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getLong("version")
            ),
            quantity, sku, quantity
        );

        if (rows.isEmpty()) {
            throw new OutOfStockException(sku);
        }

        if (!TransactionSynchronizationManager
                .isSynchronizationActive()) {
            throw new IllegalStateException(
                "A managed transaction is required"
            );
        }

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cache.invalidateAfterCommit(sku);
                }
            }
        );

        return rows.get(0);
    }
}
~~~

The code uses **`JdbcTemplate`** and a matching JDBC transaction manager. **`@Transactional`** must execute via a Spring-managed proxy; self-invocation bypasses transaction advice. **`JdbcTemplate.query(sql, rowMapper, args...)`** reads the row returned by PostgreSQL **`UPDATE ... RETURNING`**.

**Critical warning:** this example's `afterCommit` callback lets Redis errors propagate; PostgreSQL already committed, so a Redis exception can mislead callers into thinking the command failed. Production must **record invalidation failures, retry reliably**, or better yet use a **transactional outbox** so invalidation intent survives crashes. Never catch and ignore errors without TTL/alerting/recovery policies.

### 8.7. Transactional outbox improves invalidation reliability

~~~text
BEGIN PostgreSQL TRANSACTION
  UPDATE stock
  INSERT reservation
  INSERT outbox_event(
      event_id, sku, stock_version, type='STOCK_CHANGED'
  )
COMMIT

Outbox publisher reads committed event
    → publishes to Kafka or invokes invalidation worker
    → worker bumps epoch + DELs Redis
    → marks outbox delivered once confirmed
~~~

With an outbox, an event can be published more than once; workers must be **idempotent** and handle older events by version. Repeating **`INCR epoch`** for the same event does not corrupt data, though it causes extra misses; when using explicit versions, track a monotonic watermark and ignore stale events.

**Outbox lowers the risk of lost post-commit invalidation, yet does not eliminate eventual consistency lag.** If GET demands strict consistency, pick a different read strategy rather than betting on fast consumer turnaround.

## 9. JUnit integration test with real PostgreSQL and Redis

### 9.1. Test objectives

This is a real **cache-aside and DB mutation integration test** without mocking Redis or DB. Goals:

1. PostgreSQL Testcontainers holds real stock rows.
2. Redis Testcontainers holds real cache keys.
3. Send GET through **MockMvc/Spring MVC** and confirm cache populates on first read.
4. Invoke real writer through Spring proxy, verify SQL commit and Redis key invalidation.
5. Verify stale snapshots cannot SET after epoch advances.
6. Have two writers compete for one SKU with `available=1` and confirm DB stays non-negative and only one succeeds.

We verify **HTTP → cache service → Redis/PostgreSQL** and **command service → PostgreSQL transaction → Redis invalidation**. Since section 8's writer lacks reservation inserts, this suite does not prove POST idempotency—dedicated tests for duplicate `orderId` appear in section 10.

### 9.2. Spring Boot and Testcontainers setup

Assumes Spring Boot 3.x with **`spring-boot-starter-web`**, **`spring-boot-starter-jdbc`**, **`spring-boot-starter-data-redis`**, **`spring-boot-starter-test`**, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL, Jackson, and migrations creating `stock`/`reservations`.

~~~java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class RedisStockIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> redisServer =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void connections(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add("spring.data.redis.host", redisServer::getHost);
        registry.add(
            "spring.data.redis.port",
            () -> redisServer.getMappedPort(6379)
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redis;
    @Autowired StockReadCache cache;
    @Autowired StockCommandService commands;

    private final String sku =
        "SKU-IT-" + UUID.randomUUID();

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, 3, 0)
            """,
            sku
        );
    }

    @AfterEach
    void clean() {
        redis.delete(List.of(
            StockReadCache.dataKey(sku),
            StockReadCache.epochKey(sku)
        ));
        jdbc.update("DELETE FROM stock WHERE sku = ?", sku);
    }

    private int databaseAvailable() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private long databaseVersion() {
        return jdbc.queryForObject(
            "SELECT version FROM stock WHERE sku = ?",
            Long.class, sku
        );
    }

    @Test
    void cacheIsFilledAndInvalidatedAfterDbCommit()
            throws Exception {
        mvc.perform(get("/v1/stock/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.available").value(3))
            .andExpect(jsonPath("$.version").value(0));

        assertTrue(
            redis.hasKey(StockReadCache.dataKey(sku))
        );

        StockSnapshot changed = commands.reserveAvailable(sku, 2);
        assertEquals(1, changed.available());
        assertEquals(1, databaseAvailable());
        assertEquals(1, databaseVersion());

        assertFalse(
            redis.hasKey(StockReadCache.dataKey(sku))
        );
        assertEquals(
            "1",
            redis.opsForValue().get(StockReadCache.epochKey(sku))
        );

        mvc.perform(get("/v1/stock/{sku}", sku))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.available").value(1))
            .andExpect(jsonPath("$.version").value(1));
    }

    @Test
    void staleReaderCannotFillAfterEpochChanged() {
        // Start with cache miss and DB available=3, version=0.
        String observedEpoch = redis.opsForValue().get(
            StockReadCache.epochKey(sku)
        );
        if (observedEpoch == null) observedEpoch = "0";
        StockSnapshot oldView = cache.loadFromDb(sku);

        // Writer commits available=1, version=1 and bumps epoch.
        commands.reserveAvailable(sku, 2);
        assertEquals(1, databaseAvailable());

        // Simulate exact slow reader stalled before SET.
        boolean accepted = cache.installIfEpochMatches(
            sku, observedEpoch, oldView
        );

        assertFalse(accepted);
        assertNull(
            redis.opsForValue().get(StockReadCache.dataKey(sku))
        );

        StockSnapshot newView = cache.find(sku);
        assertEquals(1, newView.available());
        assertEquals(1, newView.version());
    }

    @Test
    void twoWritersCannotBothReserveLastUnit() throws Exception {
        // Reset stock to exactly one unit before concurrent scenario.
        jdbc.update(
            "UPDATE stock SET available = 1 WHERE sku = ?",
            sku
        );

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start barrier timed out");
            }
            try {
                commands.reserveAvailable(sku, 1);
                return true;
            } catch (OutOfStockException expected) {
                return false;
            }
        };

        try {
            Future<Boolean> a = workers.submit(attempt);
            Future<Boolean> b = workers.submit(attempt);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            int successes =
                (a.get(15, TimeUnit.SECONDS) ? 1 : 0)
                + (b.get(15, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successes);
            assertEquals(0, databaseAvailable());
        } finally {
            start.countDown();
            workers.shutdownNow();
        }
    }
}
~~~

### 9.3. What do the results mean?

| Test | Real evidence | Not proven |
|---|---|---|
| **cacheIsFilledAndInvalidatedAfterDbCommit** | Redis keys, DB commit, epoch, and HTTP responses match along sequential path | No crash between commit/invalidation in production |
| **staleReaderCannotFillAfterEpochChanged** | Lua conditional SET rejects snapshot loaded before invalidation | All GETs are linearizable or Redis never loses epoch on failover |
| **twoWritersCannotBothReserveLastUnit** | PostgreSQL atomic UPDATE allows only one success across two concurrent calls | All reservation/idempotency algorithms are bug-free |

**Why avoid `Thread.sleep`?** The stale-fill test splits the protocol into controllable steps and asserts deterministically. The concurrent test uses barriers so both workers start together; however, a pre-method barrier **does not guarantee** both SQL statements physically overlap at the exact same instant. To prove fine-grained lock contention, add transaction-level hooks or PostgreSQL lock instrumentation with timeouts and `finally` cleanup.

**Practical note:** invoking a **`@Transactional`** bean from multiple threads through a Spring proxy gives each thread its own transaction context. Never annotate the JUnit test method itself with **`@Transactional`** expecting worker threads to share it.

### 9.4. Why not use sleep to test TTL?

Tests should avoid:

~~~java
Thread.sleep(30_000);
assertNull(redis.opsForValue().get(key));
~~~

That slows CI, introduces flakiness, and checks expiration at only one arbitrary instant. For TTL checks, inspect remaining TTL:

~~~java
Long ttlMillis = redis.getExpire(
    StockReadCache.dataKey(sku),
    TimeUnit.MILLISECONDS
);
assertTrue(ttlMillis != null && ttlMillis > 0);
assertTrue(ttlMillis <= 30_000);
~~~

This assumes the key was just cached, **`TimeUnit`** is imported, and Redis still holds the key. It confirms TTL configuration, though **not** exact millisecond deletion timing. To verify actual expiration, use a dedicated short test TTL, bounded polling, and tolerance for scheduling jitter.

### 9.5. Never FLUSHALL a shared Redis

During teardown, delete only test-owned keys, e.g.:

~~~text
stock:data:{SKU-IT-unique}
stock:epoch:{SKU-IT-unique}
~~~

Never call **`FLUSHALL`** or **`KEYS *`** on a Redis instance shared across tests or pods. `FLUSHALL` wipes the entire instance; **`KEYS`** scans the full keyspace and degrades large servers. With a dedicated Redis per CI job, tearing down the container resets cleanly; within one suite, still scope keys by test namespace to avoid cross-test interference.

## 10. Idempotency example: same orderId must never deduct stock twice

### 10.1. Why cache tests alone are not enough

In section 9, **`reserveAvailable(sku, quantity)`** only runs `UPDATE stock`. It proves conditional SQL updates yet stores no business key to identify client retries. With 5 units in stock, calling **`reserveAvailable(sku, 1)`** twice legitimately succeeds twice under that simple API.

To talk about **"duplicate updates"**, we need an **identifiable business intent**, such as **`orderId`** or **`idempotencyKey`**. Two requests with the same intent must never produce two side effects, even concurrently.

### 10.2. Compare payload too, not just key

~~~text
Request A: orderId=ORD-42, sku=SKU-1, quantity=2
Request B: orderId=ORD-42, sku=SKU-1, quantity=2
  → Equivalent retry: return stored result per contract.

Request C: orderId=ORD-42, sku=SKU-1, quantity=10
  → Same key, different payload: return conflict per contract.
~~~

If the server checks only key existence and ignores payload differences, a client could think it reserved **10** units when the original reservation held **2**. Define canonical payload normalization, compared fields, and retention rules for idempotency state.

### 10.3. Service using a real SQL transaction

Extending section 8's schema inside the same Spring Boot app:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

record ReservationReceipt(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity
) {}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("Order ID already used with different payload: " + orderId);
    }
}

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;
    private final StockReadCache cache;

    ReservationCommandService(
            JdbcTemplate jdbc, StockReadCache cache) {
        this.jdbc = jdbc;
        this.cache = cache;
    }

    @Transactional
    public ReservationReceipt reserve(
            String orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, order_id, sku, quantity, status
            )
            VALUES (?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """,
            reservationId, orderId, sku, quantity
        );

        if (inserted == 0) {
            List<ReservationReceipt> existing = jdbc.query(
                """
                SELECT reservation_id, order_id, sku, quantity
                FROM reservations
                WHERE order_id = ?
                """,
                (rs, i) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity")
                ),
                orderId
            );

            ReservationReceipt prior = existing.stream()
                .findFirst()
                .orElseThrow(() ->
                    new IllegalStateException(
                        "Duplicate key exists but row was not found"
                    )
                );

            if (!prior.sku().equals(sku)
                    || prior.quantity() != quantity) {
                throw new IdempotencyConflictException(orderId);
            }
            return prior; // Do not decrement stock a second time.
        }

        int updated = jdbc.update(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            """,
            quantity, sku, quantity
        );
        if (updated != 1) {
            // RuntimeException rolls back the inserted marker too.
            throw new OutOfStockException(sku);
        }

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    cache.invalidateAfterCommit(sku);
                }
            }
        );
        return new ReservationReceipt(
            reservationId, orderId, sku, quantity
        );
    }
}
~~~

This illustrates **INSERT marker with UNIQUE first, conditional UPDATE stock second**, all inside **one PostgreSQL transaction**. When two requests with the same `orderId` arrive concurrently, PostgreSQL's UNIQUE index/transaction coordinates the conflict; the second request skips deducting stock once the marker exists with a matching payload.

If `UPDATE stock` fails due to insufficient inventory, **`RuntimeException` rolls back the marker INSERT**, preventing an orphaned `"RESERVED"` row without a stock deduction.

Limits to state explicitly:

- **Nonexistent SKU** can trigger an FK violation on INSERT before distinguishing `SKU_NOT_FOUND` from `OUT_OF_STOCK`. Returning HTTP 404 requires validation/exception mapping while preserving rollback.
- On PostgreSQL timeouts, deadlocks, or disconnects, handle SQL exceptions/transaction outcomes explicitly rather than treating every error as out-of-stock.
- Duplicate **`orderId`** with a differing payload throws **`IdempotencyConflictException`**. Mapping it to HTTP 409 belongs in a controller/advice; this service snippet does not create HTTP responses.
- **Post-commit cache invalidation** can still fail after DB succeeds; pair with outbox/retries for durable intent.
- Retaining markers per order needs a long-term cleanup/retention policy; purging markers prematurely allows old retries to create fresh side effects.

### 10.4. Concurrency test for duplicate commands

Inside the same PostgreSQL/Redis Testcontainers test class from section 9, inject **`ReservationCommandService`** and run:

~~~java
@Autowired ReservationCommandService reservations;

@Test
void simultaneousDuplicateCommandsOnlyDecreaseStockOnce()
        throws Exception {
    String orderId = "ORD-IT-" + UUID.randomUUID();
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<ReservationReceipt> call = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timed out");
        }
        return reservations.reserve(orderId, sku, 1);
    };

    try {
        Future<ReservationReceipt> a = pool.submit(call);
        Future<ReservationReceipt> b = pool.submit(call);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        ReservationReceipt first = a.get(15, TimeUnit.SECONDS);
        ReservationReceipt second = b.get(15, TimeUnit.SECONDS);

        assertEquals(first.reservationId(), second.reservationId());
        assertEquals(2, databaseAvailable()); // Started at 3.
        Integer rows = jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
        assertEquals(1, rows);
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        // Clean up scenario row before @AfterEach deletes stock, per FK.
        jdbc.update(
            "DELETE FROM reservations WHERE order_id = ?", orderId
        );
    }
}
~~~

This is an **additional method** inside section 9's test class (which already defines **`sku`**, **`jdbc`**, **`databaseAvailable()`**, and concurrency imports). Add the injection and keep it in the same package as production classes so it compiles. Cleanup in `finally` ensures the reservation row is deleted **before `@AfterEach` deletes stock**, respecting foreign keys.

The test uses two real threads and real PostgreSQL without mocking repositories. Still, a barrier before the service call **does not force both INSERTs to collide at the exact microsecond**. To exercise deeper lock/commit interleavings, coordinate at finer transaction boundaries via hooks or test transaction controllers. If a worker fails to exit before cleanup after a severe timeout, isolate/destroy the test DB rather than deleting fixtures out from under active threads.

### 10.5. When do you need a separate idempotency table?

In our example, `orderId` lives directly on `reservations` as a unique key. For more complex APIs:

- One request creates multiple reservations.
- Exact responses must be replayed verbatim.
- Commands track states **`IN_PROGRESS`**, **`SUCCEEDED`**, **`FAILED_RETRYABLE`**.
- Keys have business-defined TTL/retention windows.
- Commands span DB writes, outbound HTTP, outboxes, and multi-step async flows.

In those cases, a dedicated **`idempotency_records`** table with unique keys, request fingerprints, statuses, and stored responses fits better. It still requires transactional design and concurrency tests; never treat a 10-minute Redis cache key as sufficient idempotency protection for critical financial side effects.

## 11. Redis cache and transactions across multiple services or Kafka consumers

### 11.1. Events can repeat, arrive late, or apply out of order

Suppose Order Service emits a reservation event, Inventory Service commits DB, and emits **`StockChanged`** so a cache projector updates Redis:

~~~text
Order Service → Kafka reservation.requested
Inventory Consumer → PostgreSQL COMMIT
  → outbox stock.changed (sku, dbVersion)
  → Kafka stock.changed
  → Cache Projector → Redis
~~~

Per SKU key, design the event:

~~~json
{
  "eventId": "EVT-42",
  "sku": "SKU-42",
  "available": 1,
  "version": 8
}
~~~

**Never** assume consumers receive every event exactly once. Consumers restart, retry after ack failures, and see duplicates or replays. Although Kafka preserves order within a single partition, parallel processing, multiple event streams, or projector restarts can cause state to be **applied** out of business-version order.

### 11.2. Invalidation-only vs. write-through from events

| Policy | Event handling | Benefit | Risk |
|---|---|---|---|
| **Invalidate-only** | Bump generation and delete data key | Next readers reload from PostgreSQL | Post-event miss spikes; DB→Redis remains eventual |
| **Update cache payload** | SET JSON directly from event | Readers hit immediately on arrival | Late older event overwrites newer payload |
| **Version-aware update** | SET only if `incomingVersion` beats watermark | Prevents out-of-order overwrites | Needs durable/consistent high-watermark; failover/expiry issues remain |
| **Rebuild projection** | Fetch authoritative data by event key | Does not trust stale event payloads | Extra DB/API load; needs coordination under bursts |

**Never run unconditional Redis SET** for events that may apply out of order. Also never cancel a subscription/consumer after one event and claim idempotency is proven: verify subsequent deliveries were genuinely handled or safely ignored.

### 11.3. Transactional outbox does not automatically provide read-after-write

Outbox ensures business writes and event intent commit in the same PostgreSQL transaction, yet publisher/consumer lag remains:

~~~text
T1: DB commits version 8
T2: Client GETs immediately, Redis still holds version 7
T3: Outbox worker publishes
T4: Redis invalidation applies
T5: Next GET reads version 8
~~~

This is the **eventual consistency window**. If an API contract demands fresh results immediately after a command, return the **committed state in the POST response**, route specific GETs to bypass cache by request context, or adopt a stronger consistency design. Never promise zero lag solely because an outbox exists.

### 11.4. Never ack Kafka right after subscribe() without waiting for completion

In a Reactor consumer:

~~~java
void onMessage(StockChanged event) {
    updateRedis(event).subscribe();
    acknowledge(); // Can ACK before Redis update finishes!
}
~~~

This is an anti-pattern unless explicitly supported by the framework: **`subscribe()`** starts async work without waiting for success. If the consumer acks before Redis finishes and then crashes, the event is lost.

Use the **async completion/ack hooks** supported by your Kafka framework, logging failures and applying retries or DLQs per policy rather than calling **`block()`** on the event loop. Since Redis is derived data, missed invalidations still need TTL/reconciliation or durable retry policies.

### 11.5. Testing only Redis/PostgreSQL does not prove Kafka

Tests wiring `StockReadCache + JDBC` **have not** exercised a real Kafka broker or consumer. To verify the end-to-end flow:

1. Start matching PostgreSQL, Redis, and Kafka Testcontainers.
2. Seed stock, reservation, and outbox/inbox fixtures per Given.
3. Publish **an event with unique `eventId`/version** and wait for projector/consumer processing.
4. Replay the same event and deliver an older event after a newer one where test topology allows.
5. Poll boundedly for final state; assert Redis never regresses to older versions and DB holds no duplicate side effects.
6. Verify message-processing completion signals rather than merely seeing a key in Redis.

Tests should isolate group IDs/topics/namespaces for parallel safety and wait for consumers/cleanup to finish before deleting fixtures.

## 12. Failure modes: what happens when Redis, PostgreSQL, or the network fails?

### 12.1. Redis unavailable on cache read

For informational stock displays, **fail-open** can work: Redis timeout → bypass cache → query PostgreSQL. Ensure:

- Bounded Redis wait times; never hang forever.
- Circuit breakers/backoff and **concurrency caps on DB fallback**, protecting PostgreSQL from full traffic floods during Redis outages.
- Metrics for **`cache_unavailable`**, **`db_fallback`**, request latency, and error rates.
- If PostgreSQL also fails, return an explicit error status rather than fabricating stock numbers.

For **authorization**, **risk controls**, **rate limits**, or token revocation, fail-open opens vulnerabilities; many cases must fail-closed. Base policies on domain risk, not latency optimization alone.

### 12.2. Redis unavailable after PostgreSQL COMMIT

Hard scenario:

~~~text
POST reserve
  PostgreSQL UPDATE + INSERT succeed
  COMMIT
  Redis DEL fails
~~~

Here you **must not attempt fake DB rollbacks** by firing random compensating writes when transaction outcomes are uncertain. Proper approach:

1. Record the committed transaction result.
2. Persist pending invalidation via reliable mechanisms (in-transaction outbox or matching recovery policy).
3. Retry invalidation idempotently with version/epoch control.
4. Use TTL as an auxiliary staleness cap.
5. Avoid returning "reservation failed" in ways that cause clients to retry and create duplicate side effects; guard commands with idempotency.

An `afterCommit` exception signals a **cache sync failure**, not a PostgreSQL rollback.

### 12.3. PostgreSQL unavailable while Redis still has data

If GET allows staleness within bounds, you can serve cached values with age/staleness metadata or fallback rules. Yet if exact availability is required to accept a reservation, **never accept orders based on cached `available`** while DB cannot run atomic transactions.

POST must fail cleanly or queue per explicit architecture—never report a reservation "succeeded" merely because Redis claimed stock existed.

### 12.4. Redis eviction and memory pressure

TTL is not the only way keys vanish. Redis can evict data keys via **`maxmemory-policy`**, or restart/fail over.

For generation fencing:

- Losing a data key → cache miss, safely refillable.
- **Losing an epoch key** → old readers may fall back to generation 0, weakening fencing.
- If epoch keys **lack TTLs**, per-SKU keys can grow unboundedly, demanding memory budgets, lifecycle rules, and safe cleanup.
- Sharing one Redis instance with `allkeys` eviction exposes epoch keys to eviction too.

Hence section 8's epoch design is a **teaching pattern for preventing stale-fill races**, not a catch-all guarantee under arbitrary eviction/failover. Strong guarantees require more durable watermarks, controlled Redis persistence/eviction, or direct DB version checks.

### 12.5. Redis lock expires while worker is still running

~~~text
Client A: SET lock NX PX 5000 → acquired
Client A: PostgreSQL query or downstream stalls 8 seconds
Redis: A's lease expires after 5 seconds
Client B: acquires new lock, starts loading
Client A: resumes and wants to SET cache
~~~

Token compare-and-delete stops A from deleting B's lock, **yet does not stop A from SETting its payload**. For cache fills requiring correctness, A must validate **epoch/version** before SET; for business mutations, enforce **DB constraints/transactions/fencing** at the target resource.

Extending leases to minutes without bounding worst-case latency merely makes races rarer—it never proves correctness.

### 12.6. Redis replication and failover

On a Redis primary, Lua scripts execute atomically across targeted keys. However, replication can be asynchronous and failover/persistence alter durability. Never assume **one atomic Redis script** makes **DB + Redis + Kafka a linearizable distributed transaction**.

For money, stock, or permissions, document consistency tiers and measure failover recovery. Whenever stronger guarantees are missing, route critical reads/writes directly to authoritative PostgreSQL.

## 13. Testing strategy: correctness, concurrency, resilience, and performance

### 13.1. Risk-based test matrix

| Risk | Given | When | Then to verify | Tools |
|---|---|---|---|---|
| Initial cache miss | DB stock=3; Redis key absent | GET | HTTP 200; Redis holds snapshot=3 | MockMvc/WebTestClient + real PostgreSQL/Redis |
| Cache hit | Redis has snapshot, DB has data | Second GET | Accurate response; DB load reduced per suitable probe | Metrics/query counter or test hook, never timing alone |
| TTL | Key just saved | Inspect TTL | Positive TTL within configured range | `StringRedisTemplate` |
| Post-commit invalidation | Cache=3; DB stock=3 | Reserve 2 | DB=1; data key invalidated; next GET sees 1 | Spring transaction + real Redis/PostgreSQL |
| Rollback | `available=1` | Reserve 2 triggers error | DB unchanged, no half-baked reservation | JDBC transaction test |
| Stale-fill race | Reader loaded old version, not SET yet | Writer commits + bumps, reader SETs | FILL rejected, DB stays authoritative | Lua script + interleaving test |
| Two writers compete for stock | DB `available=1` | Two orders both reserve 1 | One succeeds; `available=0` | Barrier + real PostgreSQL |
| Duplicate `orderId` | DB `available=3` | Two requests same `orderId`/payload | One reservation, stock deducted once | Unique constraint + real transaction |
| Same key, different payload | Existing `orderId` | Send different quantity | Conflict, no extra side effects | PostgreSQL + application service |
| Lock lease expiry | A holds lease, B acquires post-expiry | A releases | A does not delete B's lock | Redis token Lua |
| Hot-key stampede | N concurrent cold GETs | Concurrent load | DB loads bounded per policy | Load test + DB metrics |
| Post-commit Redis error | DB update committed | Invalidation fails | Idempotency/outbox/recovery work | Fault injection + DB/Redis |
| Event replay/out-of-order | versions 7 and 8 | Deliver per test schedule | Redis never regresses to 7 | Kafka + Redis + watermark |
| Concurrent tests | Many tests share DB/Redis | Run in parallel | No accidental fixture/key deletion | Test namespaces and cleanup |

From this table, separate at least **four categories of evidence**:

1. **Functional correctness:** right final responses and business data.
2. **Concurrency correctness:** targeted interleavings preserve invariants.
3. **Resilience correctness:** Redis/DB/messaging faults never corrupt outcomes or duplicate side effects.
4. **Performance:** latency/throughput/hit rates under defined workloads.

A passing functional test never automatically proves HA, performance, or safety under every concurrency interleaving.

### 13.2. Use deterministic coordination instead of random sleeps

For concurrency, insert a **test hook** at an exact seam (present only in test harnesses) to enforce ordering:

~~~text
Reader:
  GET Redis → MISS
  SELECT PostgreSQL → stock=3
  [HOOK: pause before SET]

Writer:
  UPDATE PostgreSQL → stock=1
  COMMIT + Redis invalidate

Test:
  [HOOK: release Reader]
  Assert reader fails to SET stock=3
~~~

In section 9, we split steps via package-private **`installIfEpochMatches(...)`** to drive deterministic interleavings. Real multi-threaded tests use **`CountDownLatch`**, **`CyclicBarrier`**, or **`Phaser`** at hooks—always with deadlines and **`finally`** blocks to release workers if assertions fail.

Never add **`Thread.sleep(100)`** inside production methods to induce races: it alters behavior under test, slows CI, and fails to guarantee ordering on other machines.

### 13.3. Rollback tests must check all involved tables

A thorough business test:

~~~text
Given:
  stock.available = 1
  no reservation for ORD-FAIL

When:
  reserve quantity=2

Then:
  response is OUT_OF_STOCK or contract error
  stock.available stays 1
  reservations(orderId=ORD-FAIL) = 0
  Redis was never consulted to decide stock sufficiency
~~~

If the service INSERTs a reservation marker before UPDATE stock (section 10), failing the UPDATE must roll back the marker in the same DB transaction. Asserting only the exception without re-querying DB misses misconfigured transaction boundaries.

### 13.4. Test cache stampedes using metrics, not wall clocks alone

To prove single-flight reduces DB loads:

- Attach a **query counter** on the service's cache-miss path or inspect database query metrics.
- Seed a key, clear cache, and release N concurrent GETs through a barrier.
- Assert DB load counts match expectations of the active single-flight/lock mechanism.
- Measure hit/miss ratio, concurrency, connection pool utilization, and overall latency.
- For multi-pod claims, run **multiple app instances** instead of extrapolating distributed locks from one JVM.

With a hot key on one pod, JVM single-flight yields one DB query. Across five pods, local single-flight yields up to one loader per pod; never assert "one query system-wide" unless the implementation actually enforces distributed locking.

### 13.5. Fault-injection tests after commit

A valuable scenario:

~~~gherkin
Scenario: Redis invalidation fails after reservation commits
  Given stock available = 3
  And Redis holds stock snapshot = 3
  And a Redis fault is injected right after PostgreSQL COMMIT
  When placing reservation quantity = 2, orderId = ORD-X
  Then PostgreSQL holds exactly one reservation ORD-X
  And stock available = 1
  And invalidation intent persists for retry or TTL policy applies
  And retrying the same orderId never deducts stock twice
~~~

**Never** claim an outbox mechanism works merely because a mocked `RedisTemplate` threw an exception. To prove durable outboxes, query **real outbox rows**, run real publishers/workers within scope, recover Redis, and assert eventual invalidation. Mocked fault injection helps hit exact error branches without replacing real recovery dependencies.

### 13.6. Never assert overly tight latency SLAs in shared CI

A JUnit assertion like "100 GETs must finish within 50 ms" flakes due to Docker startup, CPU contention, GC, I/O, and runner scheduling. Correctness/concurrency tests should set **timeouts generous enough to catch deadlocks/hangs**, not per-request timing gates.

Run performance benchmarks in **dedicated controlled experiments** documenting pod counts, Redis topology, PostgreSQL pool sizes, dataset cardinality, hit ratios, p95/p99 latencies, throughput, and error rates—rather than one brittle millisecond threshold.

## 14. Spring Cache abstraction, transactions, and multi-instance challenges

### 14.1. @Cacheable cuts boilerplate without erasing consistency boundaries

Common Spring Cache annotations:

~~~java
@Cacheable(cacheNames = "stockBySku", key = "#sku")
public StockSnapshot find(String sku) {
    return loadFromDatabase(sku);
}

@CacheEvict(cacheNames = "stockBySku", key = "#sku")
public void evict(String sku) {
    // Evicts through Spring Cache abstraction when invoked via proxy.
}
~~~

This illustrates AOP/cache advice mechanics—**not a drop-in replacement** for section 8's generation-fenced `StockReadCache`. Spring Cache eliminates manual GET/PUT/EVICT boilerplate, yet whether you achieve:

- Atomic check-and-fill in Redis,
- Distributed single-flight across pods,
- **Post-commit** invalidation for the right DB transaction,
- Version-aware guards against late stale events,
- Durable recovery during Redis outages,

still depends on the cache provider, annotation usage, transactions, key serializers, and supporting components.

**`@Cacheable(sync=true)`** is not automatically a distributed Redis lock across all Spring Boot versions/providers. **`@CacheEvict`** runs according to advice precedence and proxy rules; never assume it always executes after DB COMMIT. On **`@Transactional`** methods, verify interceptor ordering and transaction outcomes with real tests.

### 14.2. AOP self-invocation can bypass cache annotations

~~~java
class StockService {
    public StockSnapshot getStock(String sku) {
        return cachedStock(sku); // Internal call inside the same bean.
    }

    @Cacheable(cacheNames = "stock", key = "#sku")
    public StockSnapshot cachedStock(String sku) {
        return readDb(sku);
    }
}
~~~

Under proxy-based Spring AOP, calling **`this.cachedStock(...)`** internally normally **bypasses the cache proxy**, just like `@Transactional` self-invocation. Tests must invoke beans through proxies like production or split responsibilities across beans—never call a method directly and assume annotations fired.

### 14.3. Cache keys require namespaces and ownership

If a multi-tenant app uses:

~~~text
stock:data:{SKU-42}
~~~

across all tenants, one tenant can read another's snapshot. Unless SKUs are globally unique, keys must include the authenticated tenant identity:

~~~text
stock:data:{tenant-A:SKU-42}
stock:epoch:{tenant-A:SKU-42}
~~~

Rules:

- Tenant identity must come from a **trusted security context**, not raw client-supplied headers.
- Cache keys include every parameter affecting output (tenant, locale, currency, permissions where relevant).
- Never cache sensitive data under unowned shared keys.
- Cleanup deletes only owned namespaces/test keys.
- When authorization policies change, define invalidation strategies for cached authorization decisions.

Wrong key namespaces cause **data leaks**, not merely staleness or performance bugs. Never try to fix missing tenant boundaries by shortening TTL.

### 14.4. Spring TestContext cache and Redis containers do not share lifecycles

When Spring TestContext caches a test class's `ApplicationContext`, the Redis connection factory, serializers, and `DataSource` inside are reused too. If class-scoped **`@Container static`** Redis/PostgreSQL containers stop while the cached `ApplicationContext` gets reused by another class, connections fail against stopped containers.

Never confuse **ApplicationContext cache** with **Redis cache**:

| Cache | Stores | Cleared by | Managed by |
|---|---|---|---|
| **Spring TestContext cache** | Bootstrapped `ApplicationContext` | Context eviction / `@DirtiesContext`, new JVM | Spring TestContext |
| **Redis data cache** | Business payloads, TTLs, epoch keys | DEL/expiry/eviction/Redis restart | App / Redis |
| **Hibernate first-level cache** | Managed entities per persistence context | Clear/close/session lifecycle | JPA/Hibernate |
| **Local single-flight map** | In-flight futures by key in JVM | Request completion / restart | Application code |

**`@DirtiesContext` does not delete Redis keys.** **`Redis FLUSHALL` does not reinitialize Spring contexts.** **`EntityManager.clear()` does not invalidate Redis.** Clean up each resource at its own scope.

### 14.5. Choose the right Redis deployment model in tests

A standalone **`redis:7-alpine` `GenericContainer`** provides solid evidence for Redis commands, Lua, TTLs, and Spring connectivity. It does not simulate:

- Redis Sentinel failover.
- Multi-node/multi-slot Redis Cluster and `MOVED`/`ASK` redirects.
- Replication lag or lost acknowledged writes after failover.
- Network partitions between app pods and Redis.
- Production `maxmemory`/eviction pressure.

Whenever those phenomena pose major risks, run **resilience/system integration** suites matching that topology or dedicated staging environments. Never treat a passing standalone Redis test as proof of failover safety.

## 15. Diagnosing stale caches and duplicate writes via logs and metrics

### 15.1. Key observability signals

| Metric/log field | Question answered |
|---|---|
| **cache hit/miss ratio** per endpoint and key class | Is caching effective or always missing? |
| **cache fill rejected due to epoch change** | Are stale-fill races occurring? |
| **cache invalidation failures/retries** | Did Redis lag or fail after PostgreSQL commit? |
| **cache entry age/version** | Which snapshot version do clients see relative to DB? |
| **hot-key load count / waiters** | Are key-level stampedes occurring? |
| **Redis latency/timeouts/evictions/memory** | Is Redis under pressure or disconnected? |
| **PostgreSQL active connections/lock waits** | Are races or stampedes exhausting pools/locks? |
| **unique conflict by business key** | Are retries or duplicate commands arriving? |
| **`reservation_id`/`order_id`/`event_id`** | Is correlation sufficient to trace idempotency? |
| **outbox lag / Kafka consumer lag** | Are invalidation events delayed? |

In production, **never log sensitive payloads** solely for debugging. Use synthetic IDs or safe correlation IDs with proper retention and access controls.

### 15.2. Investigating a concrete incident

**Symptom:** POST returns 201 and DB `available=1`, yet an immediate GET returns `available=3`.

Investigate in order:

1. **Verify source of truth:** query PostgreSQL via a reliable connection—is `available=1`/new version really committed?
2. **Verify cache key:** do GET and invalidation share exact tenant/SKU/namespace, or did a serializer mismatch read another key?
3. **Verify COMMIT/invalidation order:** did `DEL` run after commit, or was a Redis exception swallowed?
4. **Inspect epoch/watermark and payload version:** what epoch and payload version sit in Redis?
5. **Check for stale reader SETs:** did a cache fill start before commit and finish after invalidation?
6. **Check outbox/Kafka:** if event-driven, was the event written, published, and consumed?
7. **Check TTL and eviction policies:** was an old version re-SET and extending TTL?
8. **Write an interleaving test** reproducing the bug, asserting DB and Redis before picking a fix.

**Do not** randomly increase TTLs or Redis connection pools to mask this symptom. If DB is right and Redis is wrong, focus on cache sync, ordering, and error handling; if DB is wrong, focus on transactions, conditional updates, and idempotency.

### 15.3. Distinguishing "stale GET" from "duplicate write"

| Symptom | DB evidence | Redis evidence | Preliminary diagnosis |
|---|---|---|---|
| GET returns `available=3`, DB=1 | DB holds new version | Cache payload holds old version | Stale cache/read/invalidation |
| Retry POST creates two reservations | DB has 2 rows/side effects | Cache may look right or wrong | Duplicate command / broken idempotency |
| Two orders succeed with only 1 stock left | DB invariant violated / bogus records | Cache may have shown 1 | Concurrency/transaction/locking failure |
| 200 concurrent GETs cause DB pool timeout | DB query count spikes | Mass cache misses | Cache stampede / missing load coordination |
| App fails to boot after previous test class | JDBC/Redis connection refused | Redis container stopped | TestContext + container lifecycle mismatch |
| Version 7 event overwrites version 8 | DB stays right | Redis regresses to 7 | Out-of-order cache update |

Systems can suffer both flaws simultaneously (e.g., stale cache and duplicate business writes). Fixing Redis without enforcing DB uniqueness and atomicity leaves real data corruption behind.

## 16. Hands-on exercises

### Exercise A — Analyzing post-invalidation races

Given:

~~~text
DB available=3, Redis miss
Reader R SELECT DB=3
Writer W UPDATE DB=1, COMMIT
Writer W DEL Redis key
Reader R SET Redis=3
~~~

Tasks:

1. Name the bug accurately and explain why **DEL after COMMIT** is still insufficient.
2. Draw a sequence diagram showing every DB/Redis operation.
3. Propose a generation/epoch protocol where readers SET only if epoch is unchanged.
4. Write a controllable interleaving test: observe old epoch, writer commits+bumps, then attempt conditional SET.
5. List at least two cases where that protocol still does not guarantee strong read-after-write (e.g., commit→invalidation gap and Redis outage).

**Passing criteria:** never insert a `Thread.sleep` between DEL and SET and claim the race disappeared.

### Exercise B — Duplicate orderId and data invariants

Stock `available=3`; a client sends two identical requests reserving **`quantity=2`** with the same **`orderId=ORD-A`** due to a dropped HTTP response.

Describe:

- Which constraint must the database enforce?
- Which tables must the transaction update?
- Should an identical-payload retry return the previous result or a different status per contract?
- How should same `orderId` with `quantity=3` be handled?
- What should integration tests assert for reservation count, final `available`, `reservationId`, and HTTP response?
- If Redis invalidation fails after commit, what stops retries from deducting stock twice?

**Expected answer:** exactly one reservation, stock reduced once, never rely solely on Redis locks for correctness.

### Exercise C — Two customers competing for the last unit

Given stock `available=1`, with no reservations for **`ORD-A`** or **`ORD-B`**. When two requests with distinct `orderId`s concurrently reserve `quantity=1`.

Design the test:

1. Both requests run over **two real PostgreSQL transactions/connections**.
2. Use a barrier for near-simultaneous dispatch, plus hooks if forcing SQL overlap.
3. Wait for both with a bounded timeout.
4. Assert **one** request succeeds, **`available=0`**, and **one** reservation commits.
5. For the failed request, assert no leftover reservation marker remains.

Explain why **two sequential calls** fail to verify concurrency control.

### Exercise D — Hot-key stampede

A key **`catalog:product-1`** receives 1,000 GETs/sec with a 30-second TTL. Upon expiry, PostgreSQL sees a sudden burst of 200 simultaneous queries.

Propose two solutions—such as **in-pod single-flight** and **Redis cache-fill lock**—and compare:

- Load counts on one pod vs. across five pods.
- Lease expiry, token release, and holder crash behavior.
- TTL jitter and negative caching.
- Required metrics and tracing.
- Why lower DB load alone does not prove zero stale data.

### Exercise E — Old event arriving after newer event

A Kafka projector receives:

~~~json
{"sku":"SKU-1","available":1,"version":8}
{"sku":"SKU-1","available":3,"version":7}
~~~

Design an atomic Redis update allowing only versions newer than the watermark, even when the data key was deleted. Describe how to test with real Redis and the risks if the watermark key is evicted or reset.

**Hint:** comparing only against the existing payload's version fails once the payload is absent from Redis.

### Exercise F — Redis outage right after DB commit

A reservation committed in PostgreSQL and inserted an outbox row; Redis refuses connections during invalidation. Design:

1. How invalidation intent is recorded and recovered.
2. Retry policy and event projector idempotency.
3. Acceptable stale-read duration on GET and when to bypass cache.
4. Tests using real Redis/PostgreSQL with fault injection at the boundary.
5. Why an `afterCommit` callback throwing an exception does not prove the DB transaction rolled back.

### Exercise G — Reviewing a broken design

Given pseudocode:

~~~java
if (redis.opsForValue().get("stock:" + sku) > quantity) {
    redis.opsForValue().decrement("stock:" + sku, quantity);
    repository.save(new Reservation(orderId, sku, quantity));
    return CREATED;
}
return CONFLICT;
~~~

Identify at least six flaws: non-authoritative cache, non-atomic check/decrement, race/oversell, Redis/DB not in one transaction, missing idempotency/UNIQUE, cache miss/eviction behavior, unclear Redis value types, missing rollback/side-effect handling, and missing business key isolation. Rewrite algorithmically using **PostgreSQL transactions, atomic conditional updates, reservation unique keys**, and post-commit cache invalidation.

## 17. Checklist for reviewing concurrency, Redis caching, and CI

- [ ] **PostgreSQL is authoritative** for reservations; stock availability in Redis never approves reservations.
- [ ] Duplicate commands, lost updates/oversells, cache stampedes, stale reads, and stale repopulation are clearly distinguished.
- [ ] API enforces an explicit business idempotency key, matching unique constraints, and payload equivalence checks.
- [ ] Retrying the same key creates no extra reservations and deducts stock at most once.
- [ ] Competing orders use atomic conditional `UPDATE` or proper locking/optimistic versioning.
- [ ] Post-rollback state is verified across **all affected tables**, not just exception assertions.
- [ ] Cache-aside specifies TTL, invalidation strategy, and consistency windows clearly.
- [ ] Invalidation runs intentionally after DB commit, acknowledging non-atomicity between PostgreSQL and Redis.
- [ ] Recovery policy exists for Redis outages or crashes between commit and invalidation.
- [ ] With outbox/Kafka, `eventId`, version, retry/idempotency, and application ordering are tested.
- [ ] Stale-fill races have deterministic interleaving tests: reader loads old, writer bumps, reader blocked from writing stale cache.
- [ ] Generation/epoch stored and invalidated atomically via Lua where needed; multi-key script keys share Redis Cluster hash slots.
- [ ] Redis key eviction, persistence/failover, epoch lifespans, and memory limits assessed.
- [ ] With Redis locks, leases have timeouts, unique tokens, atomic compare-and-delete, and waiter deadlines.
- [ ] Short lock leases are never treated as correctness guarantees for long transactions without resource fencing.
- [ ] Stampede mitigation tracks loader/waiter metrics; local single-flight is never mislabeled as a distributed lock.
- [ ] Redis serializers/namespaces/tenant identities are right; tenants never share unauthorized cache keys.
- [ ] Redis unavailability enforces contract fail-open/fail-closed rules, circuit breakers, and DB fallback concurrency caps.
- [ ] Never misinterpret **`@Cacheable(sync=true)`** or **`@CacheEvict`** as unverified transaction/cluster guarantees.
- [ ] Spring TestContext cache and Testcontainers lifecycles align across classes without pointing at stopped containers.
- [ ] PostgreSQL and Redis fixtures use unique keys, clean up in FK order, and avoid `FLUSHALL` on shared instances.
- [ ] Concurrent JUnit tests use barriers/hooks, timeouts, and `finally` blocks—never fixed sleeps for races.
- [ ] Tests match their stated scope: MockMvc + real Redis/PostgreSQL does not prove Kafka topology or Redis failover.
- [ ] Metrics cover hits/misses, invalidation failures, version skew, DB pools, Redis latency, hot-key loads, and outbox lag.
- [ ] CI uses authorized test DBs/containers, dynamic ports, proper Gradle/JUnit tasks, and sanitized reports/logs.
- [ ] Conclusions clearly distinguish **correctness**, **resilience**, **performance**, and actual proven consistency tiers.

**Key takeaway:** **Redis is not the source of truth for business mutations requiring strict accuracy**. Concurrent systems need **transactions, atomic SQL, and unique/idempotency constraints in PostgreSQL**, paired with cache-aside TTL/invalidation, stampede protection, and post-invalidation stale-fill guards where required. Use **JUnit, Spring TestContext, Testcontainers, isolated fixtures, controlled interleavings, and real DB/Redis state** to prove every invariant while clearly documenting limits across Redis failover, network faults, and asynchronous Kafka processing in CI.
