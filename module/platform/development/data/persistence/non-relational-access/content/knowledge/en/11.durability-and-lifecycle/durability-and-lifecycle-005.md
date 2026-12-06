# Distinguishing Expiration, Explicit Deletion, and Memory-Pressure Eviction

## 1. Why Are Three Types of "Disappearing Data" Not the Same?

In a Java application accessing NoSQL stores, sometimes a Redis key, MongoDB document, Cassandra row, or Neo4j node no longer appears on a read. It is tempting to conclude generally that "the data was deleted," yet in reality at least three very different mechanisms exist:

1. **Expiration:** data has a validity/existence deadline; once expired, the system or application no longer considers it valid. Physical cleanup may happen later.
2. **Explicit deletion:** an application, user, administrator, or scheduled task intentionally issues a command to delete or invalidate an object.
3. **Memory-pressure eviction:** the system automatically selects data to discard to free resources when reaching thresholds or memory-management limits. Evicted items **have not necessarily expired** and may not have any business deletion request.

For example: a Redis cache key `product:P-101` is created with a 15-minute TTL. It may vanish from Redis via normal expiration logic; yet it may also be evicted after just 20 seconds when the server runs low on memory. Conversely, an administrator might edit the product in MongoDB and explicitly call `DEL` to invalidate the cache immediately, even with 14 minutes of TTL remaining.

This lesson belongs to the **Durability and Lifecycle** chapter of module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, using Java with MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph). The focus is **data lifecycle semantics**, not just deletion syntax.

After this lesson, you can:

- Distinguish triggers, guarantees, and purposes of expiration, explicit deletion, and eviction.
- Understand Redis TTL, MongoDB TTL indexes, Cassandra TTL/tombstones, and how node/relationship lifecycles are modeled in Neo4j.
- Design expiration timing, physical cleanup, cache invalidation, and retention without conflating them.
- Handle cache misses, timeouts, stale data, multi-store sync failures, and verifiable deletion requests.
- Configure, observe, and test each mechanism properly in Java applications.

## 2. Quick Distinction Table Across the Three Mechanisms

| Mechanism | Who/what triggers it? | Why does it happen? | Read guarantee | Is it physically deleted immediately? |
| --- | --- | --- | --- | --- |
| **Expiration** | Deadline/TTL elapsed | Data is no longer valid over time | Depending on the system, lookups may treat expired records as absent | **Not necessarily**; may be cleaned in background |
| **Explicit deletion** | `DEL`, `DELETE`, node deletion, or business workflow | Intentional revocation/removal of the object | Once completed per store semantics, matching read paths no longer see the object | **Not necessarily** wiped from disk, replicas, or backups immediately |
| **Eviction** | Memory/cache management policy upon hitting thresholds | Free space to continue operating | Lookup returns cache miss even before TTL expires | Usually removes key from serving dataset; memory reclamation can be asynchronous |

**Key point:** "Not found on read" is an **observed symptom**, not proof distinguishing the cause. A cache miss could result from never being written, having expired, having been explicitly deleted, having been evicted, failover routing to different data, or a wrong key namespace.

### 2.1. Timeline Illustration

```mermaid
flowchart TB
    Create["T0: write cache with 15-min TTL"] --> Branch{"Which happens first?"}
    Branch -->|T1: user edits source| Del["Explicit DEL: invalidate cache"]
    Branch -->|T2: Redis hits maxmemory| Evict["Eviction: pick key per policy"]
    Branch -->|T15: TTL elapses| Expire["Expiration: key expires"]
    Del --> Miss["Next read: cache miss"]
    Evict --> Miss
    Expire --> Miss
    Miss --> Origin["Read authoritative source if needed"]
```

All three branches can lead to a cache miss, yet they differ in **intent**, **predictability**, **configuration**, **remediation**, and **what needs monitoring**.

## 3. Separating "Logical Expiry" from "Physical Cleanup"

A value can pass through multiple states:

```text
CREATED -> VALID -> EXPIRED_LOGICALLY -> PURGED_PHYSICALLY
              \-> REVOKED/DELETED_LOGICALLY -> PURGED_PHYSICALLY
              \-> EVICTED_FROM_CACHE
```

Not every store maintains internal states matching this diagram. It is a useful **business/observability model** for application design.

- **Logical expiry:** at the current timestamp, the application must not use the value. It may still reside in memory or storage files awaiting cleanup.
- **Logical delete (soft delete):** sets `deletedAt`/`status=DELETED`; read paths filter it out while records remain for audit or recovery per policy.
- **Removed from online dataset:** delete succeeded per the store's commitment; does not mean all backups and copies were physically wiped.
- **Space reclamation:** allocators, compaction, or garbage collectors reuse memory/disk areas after data has expired or been deleted.

Therefore **TTL is not a mechanism proving timely erasure of personal data** when requirements include replicas, backups, projections, and long-term archives. A compliance process must define full scope and provide verifiable execution evidence.

### 3.1. Expiration Time vs. Cleanup Execution Time

Suppose a contract states a login session must not be accepted after 12:00:00 UTC. Two separate tasks exist:

1. **Check validity on every use:** reject the session if `now >= expiresAt`.
2. **Clean up old data:** delete the session record from the store when appropriate.

Relying solely on a cleanup job running every 5 minutes allows a session expired at 12:00 to still be accepted until 12:05 if code checks only record existence without checking `expiresAt`.

With Redis `GET` on a TTL key, Redis handles expiration upon access; however, if sessions span multiple stores, self-contained tokens, or projections, **every authorization checkpoint** must still enforce the validity contract.

## 4. Two Main Ways to Express TTL

### 4.1. Relative TTL

`TTL = 300 seconds` means the value expires 300 seconds after a reference point, typically when the server executes the write or TTL command.

```text
set at server time T
TTL = 300 seconds
expiration deadline = T + 300 seconds
```

If a client reads after 100 seconds and carelessly runs `SET` with a new value and TTL 300 seconds, the deadline shifts forward by another 300 seconds. That is a **TTL refresh**, even if the business only intended to update the payload.

### 4.2. Absolute Expiration Timestamp

For example, storing `expiresAt = 2026-12-01T00:00:00Z`. The benefit is all consumers agree on the exact target timestamp, suited for sessions, retention, or event contracts.

Still, agree on:

- Using `Instant`/UTC in Java, never local date-time strings without timezone offsets.
- Which clock acts as the time authority: store server or application clock?
- Clock skew and precision (seconds, milliseconds).
- Whether the deadline is mutable or immutable?
- When a late event arrives, should a full TTL be initialized or must the **original deadline** be preserved?

Example `Instant expiresAt` usable when Java checks validity:

```java
public record ExpiringValue<T>(
    T value,
    Instant expiresAt
) {
    public boolean isExpired(Clock clock) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

`Clock` can be injected to test without `Thread.sleep`. The expression **`now >= expiresAt`** defines expiration. Where deadlines govern security, consider clock reliability across systems.

## 5. Redis: Key Expiration

Redis supports key expiry via relative TTL or absolute timestamps. With Lettuce Sync API, for example:

```java
RedisCommands<String, String> redis =
    redisConnection.sync();

// Write cache for 5 minutes:
redis.setex("product:P-101", 300, productJson);

// Remaining TTL in seconds:
Long seconds = redis.ttl("product:P-101");

// Change TTL on an existing key:
Boolean changed = redis.expire("product:P-101", 120);

// Explicit delete:
Long removed = redis.del("product:P-101");
```

This snippet assumes `redisConnection` is configured, shared, and lifecycle-managed in infrastructure; `productJson` is serialized per application contract.

### 5.1. Interpreting `TTL` Return Values

With Redis `TTL key`:

| Result | Meaning |
| ---: | --- |
| Non-negative integer | Remaining TTL in seconds, subject to resolution |
| `-1` | Key exists yet **has no expiration time** |
| `-2` | Key does not exist at the time the command ran |

`-2` cannot tell you *why* the key is missing. It may never have existed, just expired, been `DEL`eted, or been evicted. Never build logic saying "`TTL == -2` means evicted" or "`TTL == -2` means a personal data deletion request completed."

When millisecond precision is needed, Redis offers `PTTL`; do not rely on second-level TTL to guarantee millisecond-exact workflow timeouts.

### 5.2. Redis Expires Keys in Two Ways

Redis removes expired keys via a combination of:

- **Lazy/passive expiration:** when accessing a key past its deadline, the server detects and handles its expiration.
- **Active expiration:** the server periodically samples and removes expired keys to reclaim memory even without reads.

Consequently, an expired key **may not have its memory physically reclaimed at the exact TTL instant**. Do not measure occupied memory solely from business-valid key counts. Background sweep frequency and load affect actual reclamation timing.

### 5.3. `SET` Can Alter TTL

A frequent bug:

```java
redis.setex("session:S-7", 600, sessionJson); // TTL 600 s
redis.set("session:S-7", updatedJson);        // Plain SET
```

A value-overwriting `SET` normally **clears existing TTL**, unless a TTL-preserving option supported by Redis/client (such as `KEEPTTL`) is supplied. A login session meant to live 10 minutes can thus become a **non-expiring** key.

Conversely, calling `SETEX` on every read/write cycle can **extend a session** when policy demands a fixed absolute limit. For sessions:

- **Absolute expiration:** expiration time does not shift despite activity.
- **Idle expiration / sliding TTL:** each valid activity extends the inactivity timeout.
- **Combined limits:** idle TTL must not exceed the absolute deadline; enforce both.

Setting TTL is part of the storage contract, never left to casual `SET` habits across adapters.

### 5.4. `EXPIRE` and `PEXPIREAT`

Redis allows setting or updating key deadlines using relative or absolute times. Conditional `EXPIRE` flags on supporting Redis versions can set TTL only if absent or adjust strictly upward/downward; verify the exact Lettuce API and Redis version in use.

If a business deadline is already recorded as `expiresAt`, one option is setting an absolute expiry to avoid resetting TTL on late messages. Even then, handle clock skew, failover, and key/slot constraints.

## 6. Redis: Explicit Deletion with `DEL` and `UNLINK`

`DEL` removes keys synchronously on demand. `UNLINK` unlinks keys from the keyspace and reclaims memory asynchronously in the background where supported by Redis, helpful for large values.

```java
// Invalidate cache after a product is updated:
long deletedCount = redis.del("product:P-101");

// Remove large key from keyspace; memory reclamation can be async:
long unlinkedCount = redis.unlink("report:large:P-101");
```

Returned counts reflect keys removed/unlinked at execution time; they do not certify data vanished from every replica or backup. When `DEL` returns `0`, the key may already have been deleted, expired naturally, never existed, or been misspelled.

### 6.1. Invalidation vs. Eviction

- **Cache invalidation:** the application knows a cached value is stale and intentionally deletes or updates it.
- **Eviction:** Redis drops keys on its own to satisfy memory policies, **unaware of whether source data changed**.

For instance, when the application updates product price in MongoDB:

```java
productRepository.updatePriceIfVersionMatches(...);
// After source commits, invalidate cache via an appropriate mechanism.
redis.del("product:P-101");
```

These are **two operations on two separate systems**, not an atomic transaction. If MongoDB commits yet Redis `DEL` fails, the cache stays stale. For higher reliability, use an outbox/event pattern to drive invalidation with retries and reconciliation; for critical data, read the authoritative source for final verification.

### 6.2. Invalidating Keys Does Not Prevent All Races

```text
T0: Reader R starts reading product version 7 from MongoDB
T1: Writer W commits version 8
T2: W successfully calls Redis DEL
T3: R finishes stale read and calls Redis SET version 7
```

The cache was just deleted yet ends up holding the stale version. TTL bounds how long stale values linger; for stronger guarantees, use version checks, conditional CAS writes in Redis, proper invalidation ordering, or bypass cache for critical decisions.

Never equate "called DEL" with "every subsequent read sees the new version," especially across concurrent threads and replicas.

## 7. Redis: Eviction Under Memory Pressure

Redis provides `maxmemory` and `maxmemory-policy` (version/config dependent). When dataset memory hits the threshold and a command needs space, Redis can **evict one or more keys** per policy to keep operating.

This differs from expiration because an evicted key **may still have a long TTL remaining or no TTL at all**.

### 7.1. Common Policy Groups

| Policy group | Eligible key set | Approximate selection / meaning |
| --- | --- | --- |
| `noeviction` | Does not proactively evict keys to accept new writes | Commands requiring more memory may be rejected once over limit |
| `allkeys-lru` | All keys | Prefers least recently used keys per LRU approximation |
| `allkeys-lfu` | All keys | Prefers least frequently used keys per LFU approximation |
| `allkeys-random` | All keys | Picks randomly |
| `volatile-lru`, `volatile-lfu` | Keys **with an expiry set** | Picks by approximated LRU/LFU among eligible keys |
| `volatile-ttl` | Keys **with an expiry set** | Prefers shortest remaining TTL |
| `volatile-random` | Keys **with an expiry set** | Picks randomly among eligible keys |

This list covers common Redis policies; verify exact policy names and options for your deployed version. Redis LRU/LFU algorithms use statistical approximations, **not guaranteed exact global eviction of the single least-accessed key in every case**.

### 7.2. Crucial Implication of `volatile-*`

Under `volatile-*` policies, only keys with an expiration are candidates. If no eligible keys remain while memory stays over threshold, memory-allocating commands **can still fail**, even if Redis holds many non-TTL keys.

Never assume `volatile-lru` means "Redis will always free enough room automatically."

### 7.3. `noeviction` Does Not Stop Data from Expiring

Even with `noeviction`, keys with TTL **still expire and get deleted via expiration**. `noeviction` governs only automatic key removal **to reclaim memory**.

Write failures like `SET` failing under memory pressure must be classified as infrastructure/capacity errors, never treated as cache misses or voluntary deletes.

### 7.4. Should Every Key Be Evictable?

This question directly shapes architecture:

- Redis holding **product cache**: eviction is generally fine when MongoDB can serve fallback reads.
- Redis holding **login sessions**: premature eviction logs users out unexpectedly; evaluate session SLAs and choose appropriate storage/policies.
- Redis holding **the sole state of an unpersisted transaction**: eviction can lose business data; do not treat it like a disposable cache.
- Redis holding **rate-limit counters**: early eviction resets counters and weakens abuse protection; decide the required enforcement guarantee.

Do not blindly apply `allkeys-lru` to every Redis instance if one instance mixes data classes with differing loss tolerances. Separate workloads/instances or design keyspaces and persistence appropriately.

### 7.5. Eviction in Redis Cluster

In Redis Cluster, memory and keysets follow hash slot and node distribution. Never sum cluster RAM and assume every key shares a single memory pool freely. One hot shard can hit eviction pressure well before others.

Monitor per node: memory, fragmentation, eviction rate, hit rate, keyspace, and write errors. Sizing `maxmemory` must account for host/container RAM, background overhead, replication buffers, and traffic spikes—not merely raw key payload sizes.

## 8. Expiration, Eviction, and Durability Are Three Separate Axes

**Durability** asks whether data survives a failure and recovery. That differs from "how long data is permitted to live" and "whether low RAM can discard it early."

| Property | Question | Example |
| --- | --- | --- |
| TTL / expiration | Is the data still valid past a timestamp? | 5-minute cache |
| Eviction policy | When memory runs low, may unexpired data be dropped? | `allkeys-lfu` |
| Persistence | Is data written to durable storage mechanisms? | Redis AOF/RDB, disk mechanisms of other DBs |
| Replication | Did copies receive the change? | Replica updates after primary |
| Backup/restore | Can data at a protected point be restored? | Restore from snapshot |
| Retention policy | How long minimum/maximum must info be kept? | Transaction logs under retention rules |

For example, a Redis cache may persist via AOF or RDB yet still evict keys when `maxmemory` is exceeded. Conversely, Redis data without TTL and without eviction is not guaranteed to survive crashes if persistence/durability settings are inadequate.

**TTL does not make data durable; persistence does not prevent eviction; replication does not replace retention policies.**

## 9. MongoDB: TTL Index Is Not a Cache Eviction Selector

MongoDB provides **TTL indexes** to automatically delete documents based on a date field or expiration time—for example temporary sessions or short-lived telemetry.

### 9.1. Storing the Deadline and Creating a TTL Index

Illustrative document:

```json
{
  "_id": "session-S7",
  "userId": "U-15",
  "createdAt": {"$date":"2026-11-29T08:00:00Z"},
  "expiresAt": {"$date":"2026-11-29T09:00:00Z"}
}
```

Create a TTL index expiring at the timestamp in `expiresAt`:

```javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
)
```

`expiresAt` must be stored as a proper **BSON Date**, not an arbitrary ISO string. If the field is missing or typed wrong, documents may not be selected by the TTL monitor as intended.

Here `expireAfterSeconds: 0` uses the stored date field itself as the deadline. Using `createdAt` with `expireAfterSeconds: 3600` expires each record roughly 1 hour after the indexed date value.

### 9.2. Java MongoDB Sync Driver

```java
MongoCollection<Document> sessions = mongoClient
    .getDatabase("shop")
    .getCollection("sessions");

sessions.createIndex(
    Indexes.ascending("expiresAt"),
    new IndexOptions().expireAfter(0L, TimeUnit.SECONDS)
);

Instant expiresAt = Instant.now().plus(Duration.ofHours(1));

sessions.insertOne(
    new Document("_id", "session-S7")
        .append("userId", "U-15")
        .append("expiresAt", Date.from(expiresAt))
);
```

In production, indexes are schema/config managed in migrations or deployments, **not recreated on every request**. The snippet uses simple document names to focus on TTL semantics.

### 9.3. The TTL Monitor Does Not Delete Instantly at the Deadline

MongoDB performs TTL cleanup using a background thread. Documents **can remain in the collection for some time past their deadline**, especially with large expired batches or heavy database load.

Consequently, when expiration is a **security or business requirement**, the read path must check the timestamp itself:

```java
Instant now = clock.instant();

Document usable = sessions.find(
    Filters.and(
        Filters.eq("_id", "session-S7"),
        Filters.gt("expiresAt", Date.from(now))
    )
).first();
```

This filter prevents returning a session with `expiresAt <= now` even while the TTL monitor has not yet swept it. Across multi-node systems, keep clock sources and precision consistent; this query checks validity at read time and does not guarantee the session stays valid **indefinitely after** the response returns.

### 9.4. Explicit Deletion in MongoDB

```java
DeleteResult result = sessions.deleteOne(
    Filters.eq("_id", "session-S7")
);

long deleted = result.getDeletedCount();
```

`deleted == 0` does not distinguish "already deleted by TTL," "explicitly deleted earlier," or "never existed." For important business deletions, maintain an explicit operation record or audit log; do not rely on `deletedCount` to certify the cause.

### 9.5. TTL Index vs. Eviction

MongoDB's TTL index deletes documents based on **time conditions**; it does not evict "least recently used" documents when RAM fills up like a Redis cache. MongoDB has internal memory, cache, and disk storage engines, yet you must not treat a TTL index like `maxmemory-policy` for documents.

MongoDB TTL indexes also are not a solution guaranteeing second-exact deletion for legal compliance; account for async cleanup, replicas, backups, and verification.

## 10. Cassandra: TTL Expires Values and Creates Tombstones

Cassandra is a distributed wide-column store. TTL can be attached when writing data, typically to cells/columns per CQL semantics. Once TTL elapses, data ceases to be considered live on reads, yet space reclamation does not mean instant byte deletion at that boundary.

### 10.1. CQL and Java Examples

```sql
CREATE TABLE temporary_tokens_by_id (
    token_id text PRIMARY KEY,
    payload text
);
```

Writing with a 3,600-second TTL:

```sql
INSERT INTO temporary_tokens_by_id (token_id, payload)
VALUES ('T-701', '...') USING TTL 3600;
```

Using Cassandra Java Driver 4.x:

```java
PreparedStatement insert = cqlSession.prepare(
    "INSERT INTO temporary_tokens_by_id " +
    "(token_id, payload) VALUES (?, ?) USING TTL ?"
);

BoundStatement statement = insert.bind(
    tokenId,
    payload,
    3600
);

cqlSession.execute(statement);
```

`CqlSession` is initialized and reused long-term. TTL is in seconds; do not assume Cassandra supports units or precision like Redis `PEXPIRE`.

### 10.2. Cassandra TTL Is Not Simple Physical Row Deletion

Once TTL expires, data becomes invalid and is managed via **tombstones**. Expired records/values may remain represented in storage structures until compaction and tombstone collection conditions allow reclamation.

Key points:

- TTL can apply per **cell/column**; do not assume an entire row disappears simultaneously if fields were written at different times or with different TTLs.
- Updating one field can alter that field's lifetime, affecting uniform readability across columns.
- Expiring massive amounts of data at once can create **many tombstones**, degrading queries and compaction.
- Account for `gc_grace_seconds`, repair, replica health, and deletion/tombstone policies to avoid risks like deleted data reappearing under certain failure configs.
- Tombstone cleanup and disk reclamation are **operational processes** tied to SSTables/compaction and cluster state, not instant byte zeroing.

### 10.3. Explicit Deletion in Cassandra

```sql
DELETE FROM temporary_tokens_by_id
WHERE token_id = 'T-701';
```

`DELETE` writes deletion state propagated via Cassandra mechanisms, typically involving tombstones and eventual cleanup. It **is not** immediate physical erasure on every replica.

For data requiring strict compliance erasure, implement a verifiable workflow spanning replicas, repairs, backups, and retention; never just run CQL `DELETE` and claim all bytes disappeared.

### 10.4. Cassandra Has No Cache-Style Eviction Replacing Retention

Cassandra manages internal caches/memory yet has no model where "primary table data is evicted when RAM fills up and lost from the database" like Redis `allkeys-lru`. Values are stored via Cassandra's durable storage engine; memory pressure triggers tuning, backpressure, or resource errors—**not voluntarily deleting valid rows to make room like a cache**.

Therefore, never confuse "data no longer in internal cache" with "Cassandra deleted the record."

## 11. Neo4j: Deadlines Are an Application Contract and Cleanup Process

Neo4j stores nodes, relationships, and properties. Never assume Neo4j provides Redis-like key TTL or MongoDB-like automatic TTL indexes across all configurations.

A common approach: store a deadline field and implement **read-time checks + scheduled cleanup tasks**.

### 11.1. Storing Expiration Timestamps

```cypher
MERGE (s:TemporarySession {id: $id})
SET s.userId = $userId,
    s.expiresAtEpochMs = $expiresAtEpochMs
```

The Java app passes `expiresAtEpochMs` as UTC epoch milliseconds from `Instant`; naming the unit explicitly avoids mixing seconds and milliseconds.

On read:

```cypher
MATCH (s:TemporarySession {id: $id})
WHERE s.expiresAtEpochMs > $nowEpochMs
RETURN s.id AS id, s.userId AS userId
```

The read checks validity at query time. Even if cleanup has not run, expired nodes are not treated as valid sessions.

### 11.2. Job-Based Deletion

```cypher
MATCH (s:TemporarySession)
WHERE s.expiresAtEpochMs <= $nowEpochMs
WITH s LIMIT $batchSize
DETACH DELETE s
```

This example uses `DETACH DELETE` to remove both the node and attached relationships. **That is a strong choice**: if relationships still carry business meaning or audit obligations, design differently. At scale, run bounded batches and measure transaction duration, locks, relationship counts, and database load; never delete millions of nodes in a single transaction just because a deadline passed.

A suitable index on `expiresAtEpochMs` helps cleanup locate expired nodes; check execution plans on your running Neo4j version. Cleanup may be driven by an app scheduler, job platform, or compatible extension; never rely on the mere presence of `expiresAtEpochMs` to remove nodes automatically.

### 11.3. Cleanup Example in Java

```java
long nowEpochMs = clock.instant().toEpochMilli();

try (Session session = driver.session()) {
    int removed = session.executeWrite(tx -> {
        Result result = tx.run(
            """
            MATCH (s:TemporarySession)
            WHERE s.expiresAtEpochMs <= $now
            WITH s LIMIT $limit
            DETACH DELETE s
            RETURN count(*) AS deleted
            """,
            Map.of("now", nowEpochMs, "limit", 100)
        );
        return result.single().get("deleted").asInt();
    });
    // Record removed count; if equal to 100, job can iterate next batch.
}
```

This is an **illustrative pattern**; verify query execution on your Neo4j version and confirm `count(*)` reflects deleted rows properly. If no relationships exist, use `DELETE`; if relationships exist, evaluate the impact and cost of `DETACH DELETE`.

A custom cleanup job must be safe to re-run, avoid collisions when multiple scheduler instances start concurrently, and bound batch size/runtime to avoid starving business workloads.

## 12. Comparing MongoDB, Redis, Cassandra, and Neo4j

| Mechanism | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Automatic expiration** | Key-level TTL/expiry, lazy + active | TTL index, background monitor deletes documents | Write-time TTL expires cells; tombstones | Typically requires app deadline checks and cleanup jobs, or verified extensions |
| **Explicit deletion** | `DEL`/`UNLINK` | `deleteOne`/`deleteMany` | CQL `DELETE`, tombstones | Cypher `DELETE`/`DETACH DELETE` |
| **RAM eviction** | Has `maxmemory-policy` for keys | No equivalent business key eviction | Never deletes durable rows due to RAM cache pressure | Does not evict dataset nodes when RAM is low |
| **Delayed physical deletion** | Active/lazy expiry; `UNLINK` async free | TTL monitor; storage/backups separate | Compaction, tombstones, repair | Post-deadline cleanup job; separate DB/backups |
| **Time units / anchors** | Seconds/ms TTL, absolute expiry per command | BSON Date and `expireAfterSeconds` | Seconds TTL at write time | Property types and clocks defined by design |
| **Primary risks** | Unexpected cache misses, OOM, accidental TTL reset, failover | Cleanup lag, expired data visible if checking existence only | Heavy tombstones, repair/compaction, differing cell TTLs | Stalled job, accidental relationship deletion, oversized cleanup queries |

**Never apply one store's policies to another just because all four are NoSQL.** Do not look for `volatile-lru` in MongoDB; do not design Cassandra TTL assuming expired rows vanish instantly; do not leave Neo4j sessions solely up to cleanup jobs.

## 13. Designing Java Ports Around Lifecycle Semantics

An overly generic `delete(key)` abstraction hides deletion **intent**. Separate ports and behaviors in the application:

```java
public interface ExpiringCache {
    Optional<String> get(String key);

    void put(
        String key,
        String payload,
        Duration ttl
    );

    void invalidate(String key);
}

public interface OwnedRecordStore {
    Optional<OwnedRecord> findActive(String id, Instant now);

    void markDeleted(
        String id,
        String operationId,
        Instant deletedAt
    );
}

public record OwnedRecord(
    String id,
    String payload,
    Instant expiresAt
) {}
```

- `ExpiringCache` can be backed by a Redis adapter. `invalidate` is an **explicit request**, not eviction.
- `OwnedRecordStore` manages authoritative data with deletion states and business auditing.
- `findActive` guarantees returning only records valid under contract, regardless of whether physical cleanup ran yet.

### 13.1. Do Not Try to Reverse-Engineer the Cause from a Cache Miss

```java
Optional<String> cached = cache.get(key);
if (cached.isEmpty()) {
    // CANNOT know whether it was:
    // TTL expired, explicit invalidation,
    // eviction, never cached, or wrong key.
    return source.findById(id);
}
```

If the business truly needs the **deletion reason**, record it at the **decision point** or via events/audit logs:

```java
public enum DeletionReason {
    USER_REQUEST,
    BUSINESS_REVOKE,
    RETENTION_EXPIRED
}
```

Do not try to reconstruct full causal history from a Redis `null`. Eviction is normally tracked via metrics/policies, not as a business transaction with a request ID.

### 13.2. When Is an Application-Level Tombstone Needed?

An **application tombstone** can be a record with `deleted=true` or `deletedAt` signifying an entity previously existed and is now deleted. It keeps consumers from recreating deleted records when stale events arrive and aids reconciliation.

Application tombstones **differ** from Cassandra internal tombstones. One is a **business data contract**, the other a **storage and replication mechanism**.

Example:

```json
{
  "id": "P-101",
  "version": 15,
  "deleted": true,
  "deletedAt": "2026-11-29T09:00:00Z"
}
```

If a consumer receives an update event for version 14 after a delete event for version 15, it must not recreate the product due to the late update.

## 14. Source Data, Caches, and Projections: Who Owns Deletion Authority?

Example Java architecture:

- **MongoDB:** authoritative product and account data.
- **Redis:** product cache and some sessions.
- **Cassandra:** time-ordered activity logs.
- **Neo4j:** product/user relationship graph projection.

When a user requests account deletion, deleting a Redis key **is not enough**. Define who owns primary state, where related data lives, and under what contract copies must be deleted or hidden.

```mermaid
sequenceDiagram
    participant API as Account API
    participant DB as MongoDB source
    participant OUT as Outbox / broker
    participant R as Redis consumer
    participant C as Cassandra consumer
    participant G as Neo4j consumer

    API->>DB: Mark deleted + version 21 + outbox
    DB-->>API: Source committed
    DB->>OUT: Publish AccountDeleted(eventId, version=21)
    OUT-->>R: Invalidate cache/session
    OUT-->>C: Apply retention/delete workflow
    OUT-->>G: Remove/anonymize graph projection
    R-->>OUT: Ack with idempotency
    C-->>OUT: Ack with idempotency
    G-->>OUT: Ack with idempotency
```

In this diagram, "source committed" **does not mean every store has finished deleting**. The API must clarify when the request is accepted, when processing completes, and when deletion evidence covers the promised scope.

### 14.1. Deletion in Distributed Systems Is a Workflow

A reliable workflow needs:

1. **Durable deletion request ID** so retries do not create distinct requests.
2. **Version/tombstone** at the source to stop stale events from recreating data.
3. **Outbox or durable queue** so deletion intent is not lost if a process dies mid-flight.
4. **Idempotent consumers** per store; deleting an already-absent key should succeed where appropriate.
5. **Per-target status tracking** to know whether Redis, MongoDB, Cassandra, and Neo4j completed.
6. **Reconciliation and replay** when consumers fail, schemas evolve, or events arrive out of order.
7. **Backup and retention handling** per legal/business policy; never declare complete erasure based solely on online stores.

If a deletion event is dropped and cache TTL merely expires, remaining projections can still hold the data. Hence expiration and explicit deletion are complementary mechanisms, not substitutes.

## 15. Expired Data Can Reappear Under Poor Design

Common causes include:

### 15.1. Rebuilding Cache from Source Without Checking Deadlines

```text
T0: session cache expires
T1: read hits cache -> miss
T2: service reads stale session record still sitting in MongoDB
T3: service runs Redis SET with 10-minute TTL
```

If MongoDB's TTL monitor has not swept the record yet and the service uses plain `findById`, the expired session is **resurrected**.

Proper approach: source/app checks `expiresAt > now` before rebuilding; if expired, deny access and optionally clean up per policy.

### 15.2. Late Events Resetting TTL

```text
Session S has absolute expiry 12:00
11:59: consumer pauses
12:03: consumer receives old event
12:03: consumer runs SETEX S 600 -> session lives until 12:13
```

If an event carries an absolute deadline, the consumer must compute remaining time and **skip creating the key** once already past expiry. Never take the original full duration and reset it when a delayed message arrives.

### 15.3. Concurrent Reads Re-Populating Stale Cache

A read loading v7 finishes slower than a write updating the source to v8 and invalidating cache. After invalidation, the slow read calls `SET` v7 in Redis. Use version-aware cache writes, proper invalidation ordering, or bypass cache for decisions needing latest reads.

### 15.4. Restoring Old Backups

Restoring backups can resurrect previously deleted records unless tombstones/events are replayed or post-restore retention/reconciliation rules apply. That is why retaining **business tombstones or deletion ledgers** long enough matters more than relying solely on TTL inside running stores.

## 16. Relationship to Durability, Retention, and Privacy

A "retain logs for 30 days" policy does not equal "30-day TTL across every system." Define:

- **Start anchor:** event time, ingest time, or write time into each store?
- **Targets to erase:** source data, replicas, indexes, caches, graphs, events, app logs, backups.
- **Exceptions extending retention:** legal obligations, investigations, audits, or valid holds.
- **Completion evidence:** records with request ID, per-target reconciliation, timestamps, and overdue alerts.
- **Recovery rules:** backups may contain deleted data; after restore, reapply deletions or enforce policy handling.
- **Cleanup lag:** TTL monitors, compaction, jobs, and replication can lag; never promise physical erasure deadlines the system cannot meet.

### 16.1. Never Use TTL as the Sole Authorization Mechanism

For security tokens or sessions, alongside TTL, address:

- Explicit deletion/revocation on logout, password change, or account lock.
- Checking latest permission state when required by business rules.
- Self-contained tokens carrying their own expiry; deleting a Redis session does not automatically invalidate issued tokens if verifiers skip checking the source.
- Treating premature eviction and Redis failover as failure paths—never assuming "key present means authorized, key missing means successfully revoked."

Data protection and access control require layered policies, not a single TTL setting.

## 17. Error Handling and Retries for Delete Commands

Like writes, a delete command can **be applied while its response is lost**:

```text
Client sends DEL key
Redis executes DEL
Network drops ACK
Client times out
```

The client does not know whether the delete applied, yet key-based `DEL` is usually **safe to retry with respect to target state**: if already gone, deleting again yields the same absent state. However:

- Never treat **deletedCount=0** on retry as proof "the first attempt didn't delete" or "no side effects occurred."
- If the key can be recreated between two deletes, blind `DEL` retries can wipe **a valid new value**. Use versions/generations or conditions if races exist.
- If deletion emits events, charges fees, or logs audits, make those side effects **idempotent by operation ID**.
- On Cassandra/Neo4j, deletes affect tombstones/relationships and carry different costs than Redis; never assume retries have zero infrastructure impact.

### 17.1. Error Distinction Table

| Situation | How to interpret | What to avoid |
| --- | --- | --- |
| Cache GET returns nil | Cache miss, cause unknown | Assuming it was definitely eviction |
| Redis `TTL=-1` | Key exists without expiry | Thinking the key already expired |
| Redis `maxmemory` fails SET | Resource/policy pressure | Recording it as `NOT_FOUND` |
| MongoDB record expired yet physically present | TTL monitor hasn't run or data doesn't match index | Authorizing access just because document exists |
| Cassandra TTL invalidated data | Logical expiry; tombstone/compaction separate | Claiming disk space was freed immediately |
| Neo4j cleanup job failed | Expired nodes may persist | Treating failed job as data remaining valid |
| Delete command timed out | Outcome unknown to client | Concluding delete definitely did not happen |
| Duplicate delete event | Same intent re-delivered | Creating duplicate audits or side effects |

## 18. Monitoring: Knowing Why Data Disappeared and When to Act

### 18.1. Redis

Useful signals:

- `expired_keys`: keys expired and processed by Redis.
- `evicted_keys`: keys evicted under memory policies.
- `keyspace_hits` and `keyspace_misses`: hit/miss trends; **does not classify per-miss cause**.
- `used_memory`, `maxmemory`, fragmentation/RSS, write errors, replication lag.
- Counts of keys with vs. without TTL by namespace if sampled/inventoried at reasonable cost.

If `evicted_keys` spikes alongside cache misses and MongoDB load, the cache likely lacks capacity or uses an ill-suited policy. If `expired_keys` rises steadily matching TTL windows while hit rate holds, that may be expected behavior.

**Note:** Redis keyspace notifications can aid observability for expired/evicted/deleted events when configured, yet **must not be treated as a durable audit log or exactly-once trigger for side effects**. When a subscriber disconnects, notifications are lost.

### 18.2. MongoDB, Cassandra, Neo4j

| System | Signals to measure | Typical alerts |
| --- | --- | --- |
| MongoDB | TTL monitor progress, uncollected expired doc counts, delete throughput, query latency | Growing expired backlog, queries missing deadline filters |
| Cassandra | Tombstone/read warnings, SSTable/compaction backlog, disk usage, repair status, read latency | TTL causing excessive tombstones, read timeouts, lagging repairs |
| Neo4j | Age of uncollected expired nodes, batch delete counts, lock/tx times, graph query load | Stalled cleanup job or deleting excessive relationships |
| Cross-store | Event/deletion backlog, projection lag, per-target deletion completion rate, replay errors | One target failing deletion despite source confirmation |

Metric/field names vary by driver/server version; never hardcode operational checks without verifying the deployed product/version.

### 18.3. Illustrative Capacity Model

Suppose a cache service inserts an average of **5,000 keys/sec** with a 300-second TTL, no overwrites, no early eviction, at steady state. Approximate live keys:

\[
N \approx 5000 \times 300 = 1\,500\,000\ \text{keys}
\]

If **each value** averages 1 KiB, payload alone takes roughly 1.43 GiB. **Actual RAM is significantly higher** due to keys, metadata, allocator overhead, hash tables, fragmentation, connection buffers, and more.

This formula **does not predict exact RAM**; it demonstrates how long TTLs and write rates directly drive footprint. Eviction, repeated key updates, or long-lived non-TTL keys change the assumptions.

## 19. Data Lifecycle Testing Strategy

### 19.1. Testing TTL and Invalidation

| Test | Expectation |
| --- | --- |
| Redis key with 2s TTL, read immediately | Value returned before deadline unless deleted/evicted |
| Expired Redis key, read past deadline | Does not return stale value under lookup semantics |
| `SET` overwriting a TTL key | Verify TTL follows intended options; never extended infinitely by mistake |
| `DEL` on a non-existent key | Not treated as failure if delete contract is idempotent |
| `maxmemory` with `noeviction` | Writes may error when memory is full; TTL keys still expire |
| `allkeys-*` under memory pressure | Keys can disappear before TTL; app falls back to source |
| Mongo TTL index with expired documents | Data may persist physically until monitor sweeps |
| Mongo query filtering `expiresAt > now` | Never returns expired sessions even before monitor runs |
| Cassandra TTL expiration | Values cease to be valid; inspect tombstones/compaction separately |
| Neo4j cleanup job disabled | Business queries still filter deadlines |
| Delete event delivered twice | Consumer does not duplicate business side effects |
| Stale event arrives after new delete event | Does not recreate deleted data |
| Restore from old snapshot | Reapplies deletion ledger/tombstones per policy |

### 19.2. Avoid Brittle Time-Dependent Tests

A test sleeping `Thread.sleep(2000)` and asserting a MongoDB document was deleted by the TTL monitor violates the contract: background cleanup never promises finishing at exact second two.

Categorize tests:

- **Deadline unit tests:** inject `Clock.fixed`, test boundary `now == expiresAt` as expired.
- **Redis integration tests:** use short TTLs, poll within a generous bounded deadline, verify semantics without relying on exact scheduling.
- **MongoDB integration tests:** verify queries exclude expired data even before TTL cleanup; test cleanup separately with appropriate tolerances.
- **Cassandra integration tests:** verify post-TTL read semantics; treat compaction/tombstone metrics as operational tests.
- **Neo4j integration tests:** test deadline filters separately from scheduler/delete jobs.

### 19.3. Java Unit Test with Mocked Clock

```java
@Test
void expiresExactlyAtDeadline() {
    Instant deadline = Instant.parse("2026-12-01T00:00:00Z");
    ExpiringValue<String> token =
        new ExpiringValue<>("token", deadline);

    Clock before = Clock.fixed(
        deadline.minusMillis(1), ZoneOffset.UTC
    );
    Clock at = Clock.fixed(
        deadline, ZoneOffset.UTC
    );

    assertFalse(token.isExpired(before));
    assertTrue(token.isExpired(at));
}
```

This test proves **application rules**, not that Redis/MongoDB/Cassandra reclaimed bytes at the exact deadline.

## 20. Applied Exercises

### Exercise A: TTL Not Elapsed Yet Cache Is Missing

Redis has key `product:P-77` with a 900-second TTL. After 20 seconds, Java `GET` returns nil. A user asks "was TTL misconfigured?".

**Task:** list at least four possible causes and metrics to inspect.

**Hint:** key deleted by invalidation, evicted under `maxmemory`, never written successfully, failover/reading a different environment, or wrong key namespace logic. `TTL=-2` only proves the key was absent at query time. Check `evicted_keys`, `expired_keys`, hit/miss ratios, OOMs, invalidation logs, routing/cluster state, and write ACKs.

### Exercise B: Expired MongoDB Session Still in Collection

A document `expiresAt=12:00:00Z` still exists at 12:00:30Z. The system grants access because `findById` returned the document.

**Question:** is the bug in MongoDB or in the session read contract? How do you fix it?

**Hint:** the TTL monitor does not guarantee instant physical deletion. The service must filter `expiresAt > now` or check the authoritative deadline, while running the TTL index/cleanup job and monitoring backlog. Document presence must never equal validity.

### Exercise C: Choosing Eviction Policy for Two Data Types

A Redis instance holds:

- Product cache rebuildable from MongoDB.
- Rate-limit counters enforcing abuse protection.

**Task:** explain the risk of `allkeys-lru`, and propose workload isolation or suitable storage models.

**Hint:** evicting counters resets limits prematurely. Split instances/clusters or design rate limiting with fitting semantics, memory bounds, and policies per data-loss tolerance. Never pick an eviction policy solely for cache hit rate.

### Exercise D: Cassandra TTL Generating Heavy Tombstones

An event table with a short TTL writes tens of thousands of rows per second. After several days, queries slow down and tombstone warnings appear.

**Task:** explain the interplay of TTL, tombstones, compaction, partition size, and repair; suggest metrics to monitor.

**Hint:** TTL creates expired data and tombstones that must be processed. Review partition design/time buckets, TTL alignment, compaction strategy, repair cadence, `gc_grace_seconds`, and read patterns. Never "fix" by arbitrarily lowering `gc_grace_seconds` before understanding data resurrection risks.

### Exercise E: Deleting an Account Across Multiple Stores

MongoDB recorded `AccountDeleted(version=21)`. Redis cleared cache, the Neo4j consumer disconnected for 2 hours, and Cassandra retains event history under its own policy.

**Task:** define when to report "accepted," when to report "completed," and how to prove deletion across the required scope.

**Hint:** report "accepted/source-confirmed" once the source transaction and outbox commit per contract; report "completed" only when required targets have processed and reconciled. Track per-target status, retry with the same event ID, prevent resurrection on replay, and govern backups and retention exceptions per policy. Never equate Redis deletion with system-wide deletion.

## 21. Data Lifecycle Design Checklist in Java/NoSQL

Before implementing, answer:

1. **Who is the source of truth?** Can data be lost before TTL due to eviction?
2. **What triggers deletion?** Deadline, user request, business event, or memory pressure?
3. **Who governs timestamps?** Relative TTL or absolute `expiresAt`, UTC/clock, precision?
4. **Is expiration checked on reads?** If cleanup jobs lag, could invalid data leak?
5. **Do updates reset TTL?** Could Redis `SET` or late consumer events extend deadlines improperly?
6. **When does physical cleanup run?** Redis active expiration, Mongo TTL monitor, Cassandra compaction, Neo4j scheduler?
7. **What is the eviction policy?** `maxmemory`, eligible key scope, write failures, per-shard pressure?
8. **Are explicit deletes idempotent?** Timeouts, retries, key recreation, operation IDs?
9. **Which copies hold data?** Caches, projections, events, search indexes, replicas, backups?
10. **Can out-of-order events resurrect data?** Are versions, tombstones, and ordering policies clear?
11. **What is the proof of deletion?** Source confirmation, consumer status, reconciliation, retention/backups?
12. **What is monitored?** Expired/evicted counts, OOMs, backlogs, tombstones, compaction, cleanup lag?
13. **Are time boundaries testable?** Mock clocks, integration tests, failover, and timeouts?
14. **Does it satisfy security and compliance?** Never use TTL as sole proof of revocation or complete deletion.

## 22. Key Takeaways

- **Expiration** is time-based invalidity; **explicit deletion** is intentional removal; **eviction** is automatic removal under resource pressure. The three are not synonymous.
- **A cache miss does not reveal its cause.** Redis `TTL=-2` only shows the key is absent at inspection time—it does not distinguish expired, deleted, or evicted.
- **Redis TTL and eviction are independent.** `noeviction` does not stop TTL; `allkeys-*` can drop unexpired keys; `volatile-*` considers only keys with expiry per policy.
- **MongoDB TTL indexes clean asynchronously.** When deadlines gate access, filter `expiresAt` on reads instead of waiting for the monitor.
- **Cassandra TTL involves tombstones and compaction.** Expiration does not mean disks/replicas were physically cleared; manage repair, partitioning, and retention.
- **Neo4j usually needs explicit deadline rules and cleanup.** Use read filters, bounded batch cleanup jobs, and consider the impact of relationship deletion.
- **Durability differs from lifecycle.** Persistence, replication, backups, retention, expiration, and eviction each require dedicated design.
- **Cross-store deletion is a reconcilable workflow.** Define source ownership, operation IDs, versions/tombstones, outbox, idempotent consumers, replay, and backup policies.
- **Guarantees must be stated at use-case level:** expired data must not be used; explicitly deleted data must not be resurrected by stale events; authoritative data must not be lost simply because cache ran low on RAM.
