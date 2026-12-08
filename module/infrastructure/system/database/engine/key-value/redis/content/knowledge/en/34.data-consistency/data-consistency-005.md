# Data Versioning and Preventing Stale Overwrites in Redis

Redis executes commands very quickly, yet speed does not solve **arrival ordering of events**. In a Java system with multiple instances, cache-aside, message queues, replication, or retries on timeout, an older update can reach Redis **after** a newer update. If unconditional `SET` or `HSET` is used, the old update overwrites the new one, leaving the application reading stale state.

This lesson belongs to the **Data Consistency** chapter of the Redis module. Strings, Hashes, Sets, Sorted Sets, Streams, TTL, transactions, replication, and clustering can all participate in an update pipeline. The focus is on **attaching versions to state**, comparing versions via atomic operations, and identifying guarantee limits when Redis data or nodes disappear.

After this lesson, you can:

- Distinguish **lost updates**, out-of-order events, duplicate retries, and stale reads.
- Choose a source for generating monotonically increasing versions per business entity.
- Implement **version-based compare-and-set** in Redis using Lua and invoke it from Spring Data Redis.
- Handle equal versions, tombstone deletions, TTLs, cache misses, failovers, and Redis Cluster.
- Design tests that intentionally reorder updates to verify older updates cannot overwrite newer ones.

## 1. Why Does Redis Need Data Versioning?

Suppose the database holds product `product:42`. Its price changes sequentially from 100 → 120 → 150, corresponding to revisions 7, 8, and 9. An event pipeline uses two consumers:

```mermaid
sequenceDiagram
    participant DB as Database
    participant Q as Event Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant R as Redis
    DB->>Q: ProductUpdated v8, price=120
    DB->>Q: ProductUpdated v9, price=150
    Q->>C1: v8
    Q->>C2: v9
    C2->>R: HSET price=150, version=9
    Note over R: Latest state: v9
    C1->>R: HSET price=120, version=8
    Note over R: Bug: v8 overwrote v9!
```

Redis executes commands on **one primary in the order it receives them**, but does not inherently know which event was created earlier in the database. The order in which **commands arrive at Redis** may differ from the **business mutation** order. A rule is required:

> Only an update with a version **newer than** the stored version may replace the state; older updates must be rejected.

A version is a number or token expressing **meaningful order within a defined domain**. If two events belong to the same product, a per-product increasing revision works. If they belong to two different products, comparing their revisions is usually meaningless.

### 1.1. Three Commonly Confused Phenomena

| Phenomenon | Example | Required mitigation |
|---|---|---|
| **Lost update** | Two requests both read revision 4, then edit and overwrite each other in the database. | **Optimistic locking at the write source**: commit only if the expected revision still matches. |
| **Out-of-order update** | Event v6 arrives at Redis after event v7. | **Version guard in Redis**: ignore v6. |
| **Duplicate / retry** | Event v7 processes successfully, ACK is lost, broker redelivers v7. | **Idempotency**: same version and same content produce no extra mutation. |
| **Stale read** | Redis still holds v6 after database committed v7 because the event has not been processed yet. | TTL, event latency controls, version verification, or reading a source with required consistency. |

Blocking stale writes in Redis **does not automatically prevent lost updates in the database**, nor does it guarantee every read sees the latest version right after a database commit.

## 2. Version Rules to Define Before Writing Code

For each aggregate—such as each product or each shopping cart—define the invariant:

```text
incoming.version > stored.version
    → accept new state

incoming.version < stored.version
    → reject: stale update

incoming.version == stored.version and content + operation match
    → valid duplicate, do not modify TTL or state

incoming.version == stored.version but content or operation differs
    → conflict: bug in data or version-generation source
```

**Version comparison and state write must be atomic.** If Java calls `HGET version` and then a separate `HSET`, two requests can interleave:

```text
A reads version=10
B reads version=10
B writes version=12, state=B
A writes version=11, state=A    ← data regressed!
```

Available primitives are **Lua scripts**, **Redis Functions**, or `WATCH`/`MULTI`/`EXEC` transactions with contention retries. Separate commands—even when pipelined—**do not create an atomic compare-and-set**.

### 2.1. The Version Generator Must Be Trustworthy

Options:

| Version source | When appropriate | Notes |
|---|---|---|
| **Database-incremented revision** (per aggregate) | Database is the primary business data source. | Usually clear and strong, provided every commit updates revision properly. |
| **Sequence/LSN/offset ordered by event source** | CDC or a log with clear ordering contracts. | Comparison scope must be defined: per aggregate, partition, or stream. Never arbitrarily compare offsets across two partitions. |
| **Fencing token issued by a durable coordinator** | Need to block stale writers after lock/lease loss. | The write target must check the token; tokens only help if monotonically increasing and never rolled back. |
| **Timestamp** | Only with an explicit ordering contract and duplicate/clock-skew handling. | Clock drift, insufficient resolution, duplicate timestamps; never treat `System.currentTimeMillis()` across multiple machines as a revision. |
| **Random UUID** | Unique identification of requests/events. | Useful for deduplication, but does not indicate which event is newer. |

Example in **PostgreSQL** with optimistic locking. The application read revision 12 and wants to edit the product:

```sql
UPDATE products
SET price = 150,
    revision = revision + 1
WHERE id = 42
  AND revision = 12
RETURNING revision;
```

If one row is returned with revision 13, the update succeeded. If zero rows return, the request used an old revision: the application must return a conflict or re-read and reapply business rules—**never overwrite blindly**. When emitting Redis sync events, write to an **outbox in the same database transaction** as the product mutation, and have consumers deliver events to Redis. Writing the outbox in the same commit eliminates the gap of "database commits, then process crashes before publishing."

An event can carry:

```json
{
  "eventId": "0ab3e4f0-0bea-48f1-8186-d63d98428ddd",
  "productId": 42,
  "revision": 13,
  "operation": "PUT",
  "payload": "{\"id\":42,\"price\":150}"
}
```

`eventId` is for tracking/deduplication; `revision` decides **newer vs. older**. Every meaningful mutation of the same `productId` must have a higher revision than the previous one. If two writers produce revision 13 with different payloads, that is a bug in the write-source contract—not something Redis should resolve by picking one arbitrarily.

## 3. Model for Storing Versions Alongside Data in Redis

For product 42's cache, use **one Hash**:

| Key | Field | Value |
|---|---|---|
| `product:cache:{42}` | `version` | `13` |
| `product:cache:{42}` | `operation` | `PUT` |
| `product:cache:{42}` | `payload` | `{"id":42,"price":150}` |

On deletion, **do not delete the Hash immediately**: store a **tombstone** instead:

| Key | Field | Value |
|---|---|---|
| `product:cache:{42}` | `version` | `14` |
| `product:cache:{42}` | `operation` | `DELETE` |
| `product:cache:{42}` | `payload` | empty string |

The tombstone states that the product was deleted at revision 14. If `PUT revision=13` arrives late, the version guard rejects it and the product is not "resurrected." Using plain `DEL` loses the version along with the value; a trailing stale event would see an empty key and could recreate deleted data.

Choosing `product:cache:{42}` keeps both state and version in one Redis key. In Redis Cluster, a script modifying only this key executes on the node owning that slot with no cross-shard transactions. The hash tag `{42}` is helpful if additional related keys later need the same slot, though it does not automatically make multi-key updates atomic.

### 3.1. Do Not Mix Writers Following Different Rules

If consumers enforce the version guard yet another API runs:

```redis
HSET product:cache:{42} version 3 payload "{\"price\":100}"
```

that API **bypasses version protection**. All paths writing to the same cache key must obey **the same protocol** or use separate key namespaces. This includes cache warmers, miss refills, post-DB-write updates, consumers, and maintenance scripts.

Readers must also agree on semantics: `operation=DELETE` means **no product exists**, not an empty payload; an absent key means **cache miss**, not proof the record is gone from the database.

## 4. Conditional Updates via Lua: Check and Write in One Step

Redis executes a Lua script as **one atomic operation on the node running the script**: no other command interleaves between Redis calls made by the script. The example below supports `PUT` and `DELETE` with versions as **positive integers not exceeding $2^{53} - 1$** so they compare accurately as Lua numbers.

Parameters:

```text
KEYS[1]  = product:cache:{42}
ARGV[1]  = incoming version, positive integer string
ARGV[2]  = string payload (empty if DELETE)
ARGV[3]  = operation: PUT or DELETE
ARGV[4]  = TTL in milliseconds, positive integer
```

Script `apply-version.lua` (shown embedded in Java in the next section):

```lua
local key = KEYS[1]
local versionRaw = ARGV[1]
local payload = ARGV[2]
local operation = ARGV[3]
local ttlRaw = ARGV[4]

local incoming = tonumber(versionRaw)
local ttlMs = tonumber(ttlRaw)
local maxExact = 9007199254740991 -- 2^53 - 1

if not incoming or incoming <= 0 or incoming > maxExact
   or incoming % 1 ~= 0 then
    return redis.error_reply("INVALID_VERSION")
end
if not ttlMs or ttlMs <= 0 or ttlMs > maxExact
   or ttlMs % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end
if operation ~= "PUT" and operation ~= "DELETE" then
    return redis.error_reply("INVALID_OPERATION")
end
if operation == "DELETE" and payload ~= "" then
    return redis.error_reply("INVALID_DELETE_PAYLOAD")
end

local currentRaw = redis.call("HGET", key, "version")
if currentRaw then
    local current = tonumber(currentRaw)
    if not current then
        return redis.error_reply("INVALID_STORED_VERSION")
    end
    if incoming < current then
        return -1  -- STALE: old copy, ignore
    end
    if incoming == current then
        local currentOperation = redis.call("HGET", key, "operation")
        local currentPayload = redis.call("HGET", key, "payload")
        if currentOperation == operation and currentPayload == payload then
            return 0  -- DUPLICATE: leave data and TTL untouched
        end
        return -2     -- CONFLICT: same version, different content
    end
end

redis.call("HSET", key,
    "version", versionRaw,
    "operation", operation,
    "payload", payload)
redis.call("PEXPIRE", key, ttlMs)
return 1  -- APPLIED
```

Return codes and meanings:

| Result | Meaning | What should the consumer do? |
|---|---|---|
| `1` | Applied new version. | ACK the event; record successful update metric. |
| `0` | Exact duplicate version and payload/operation. | ACK safely; do not extend TTL merely because the event was redelivered. |
| `-1` | Event is older than current state. | Ignore, ACK with tracking; increment stale event metric. |
| `-2` | Same version with different data. | Alert on data conflict, investigate source; never pick one side arbitrarily. |
| Redis error | Invalid args, wrong key type, node failure, or script error. | Do not ACK as success; classify for retry or route to error handling. |

Note: the example assumes the key either **does not exist** or is a Hash with the expected schema. If `product:cache:{42}` was written as a String by another path, `HGET` returns `WRONGTYPE`. Data/schema migrations require dedicated procedures; never auto-delete wrong-type keys in production.

The script prevents **lower or equal** versions from overwriting while the current version is present. It creates no durability promise if Redis loses the key, evicts it, expires its TTL, or fails over without replicating recent writes. Those limitations must be handled at the architectural layer.

### 4.1. Why Not Just Use `WATCH`?

`WATCH` can also implement optimistic transactions:

```text
WATCH key
HGET key version
If incoming <= current: UNWATCH, ignore
If incoming > current:
    MULTI
    HSET key ...
    PEXPIRE key ...
    EXEC
If EXEC returns nil: concurrent modification occurred, re-read and retry boundedly
```

`WATCH` fits simple logic where the client easily manages transaction lifecycles, though it requires abort/retry logic, a single pinned connection, and timeout handling. Lua combines comparison and mutation into one call; keep scripts **short**, avoiding loops or heavy work that blocks Redis. In Redis Cluster, multi-key operations must honor same-hash-slot restrictions; there is no automatic atomic transaction across shards.

## 5. Invoking Lua from Java with Spring Data Redis

The example below fits a Spring Boot 3.x application using `spring-boot-starter-data-redis` and Java 17+. To keep the lesson self-contained, the script is embedded in a Java text block. In real projects, scripts can live in resource files and be tested separately, with script deployment versioning controlled.

```java
import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class ProductProjectionWriter {
    private static final long MAX_EXACT_VERSION = 9_007_199_254_740_991L;

    private static final DefaultRedisScript<Long> SCRIPT = new DefaultRedisScript<>();

    static {
        SCRIPT.setResultType(Long.class);
        SCRIPT.setScriptText("""
            local key = KEYS[1]
            local versionRaw = ARGV[1]
            local payload = ARGV[2]
            local operation = ARGV[3]
            local ttlMs = tonumber(ARGV[4])
            local version = tonumber(versionRaw)
            local maxExact = 9007199254740991

            if not version or version <= 0 or version > maxExact
               or version % 1 ~= 0 then
                return redis.error_reply("INVALID_VERSION")
            end
            if not ttlMs or ttlMs <= 0 or ttlMs > maxExact
               or ttlMs % 1 ~= 0 then
                return redis.error_reply("INVALID_TTL")
            end
            if operation ~= "PUT" and operation ~= "DELETE" then
                return redis.error_reply("INVALID_OPERATION")
            end
            if operation == "DELETE" and payload ~= "" then
                return redis.error_reply("INVALID_DELETE_PAYLOAD")
            end

            local currentRaw = redis.call("HGET", key, "version")
            if currentRaw then
                local current = tonumber(currentRaw)
                if not current then
                    return redis.error_reply("INVALID_STORED_VERSION")
                end
                if version < current then return -1 end
                if version == current then
                    if redis.call("HGET", key, "operation") == operation
                        and redis.call("HGET", key, "payload") == payload then
                        return 0
                    end
                    return -2
                end
            end

            redis.call("HSET", key, "version", versionRaw,
                       "operation", operation, "payload", payload)
            redis.call("PEXPIRE", key, ttlMs)
            return 1
            """);
    }

    private final StringRedisTemplate redis;

    public ProductProjectionWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public ApplyResult apply(ProductEvent event) {
        if (event.revision() <= 0 ||
            event.revision() > MAX_EXACT_VERSION) {
            throw new IllegalArgumentException("Invalid revision");
        }

        String operation = event.deleted() ? "DELETE" : "PUT";
        String payload = event.deleted() ? "" : event.payload();
        if (payload == null) {
            throw new IllegalArgumentException("Payload is required");
        }

        // Retain tombstone long enough to block old events within redelivery window.
        Duration ttl = event.deleted()
                ? Duration.ofDays(7)
                : Duration.ofMinutes(30);
        String key = "product:cache:{" + event.productId() + "}";

        Long result = redis.execute(
                SCRIPT, List.of(key),
                Long.toString(event.revision()),
                payload,
                operation,
                Long.toString(ttl.toMillis()));

        if (result == null) {
            throw new IllegalStateException("Missing Redis script result");
        }
        return switch (result.intValue()) {
            case 1 -> ApplyResult.APPLIED;
            case 0 -> ApplyResult.DUPLICATE;
            case -1 -> ApplyResult.STALE;
            case -2 -> ApplyResult.CONFLICT;
            default -> throw new IllegalStateException("Unexpected result: " + result);
        };
    }

    public record ProductEvent(
            long productId, long revision, boolean deleted, String payload) {}

    public enum ApplyResult { APPLIED, DUPLICATE, STALE, CONFLICT }
}
```

**Semantics to preserve at the consumer layer:**

1. Validate event structure, source, and version before calling Redis.
2. For `APPLIED`, `DUPLICATE`, and `STALE`, ACK after recording per business policy. For `CONFLICT`, alert and investigate the event's version generation; do not treat it as a normal retry.
3. If a timeout or disconnect leaves it **unknown whether the script applied**, safely retry **the exact same event** with unchanged version/payload. When Redis retains state, the script returns `DUPLICATE` (or `STALE` if a newer version arrived).
4. Apply **bounded retries with backoff and jitter** for transient errors; avoid overloading Redis and the consumer group. Do not ACK unprocessed events if the app must guarantee projection delivery to Redis.
5. If JSON serialization for the same version varies field ordering or number formatting, byte comparison of payloads can report `CONFLICT` even when logical data matches. **Canonicalize payloads** or use a fingerprint/content hash generated consistently at the source.

The example uses Redis as a database **projection/cache**. The 30-minute TTL and 7-day tombstone are illustrative; choose based on maximum event lag, replay capability, broker retention, and data retention/deletion policies. If the system requires **permanent tombstones**, a durable store must retain the high-water mark rather than expecting a Redis cache with eviction/TTL to hold it forever.

## 6. Controlling Version Lifecycles When Data Is Deleted or TTL Expires

This is what determines the true guarantee level of the design.

### 6.1. Why Deleting the Key Completely Easily Resurrects Stale Data

```text
v20: PUT  product=active     → Redis stores v20
v21: DELETE product          → DEL whole key
v19: PUT  product=old        → Redis no longer has version guard
                                  → bug: stale data is recreated
```

If tombstone `version=21, operation=DELETE` is stored, `v19` is ignored. Yet if the tombstone expires via TTL before v19 arrives, the bug still occurs.

### 6.2. Choosing Guarantee Levels

| Guarantee level | Design | Limitations |
|---|---|---|
| **Best-effort cache** | Keep version and payload in the same key, set short TTL, refill from DB on miss. | After a cache miss, old events can still become temporary contents unless consumers check the source. |
| **Bounded tombstone** | Store delete version with a TTL covering the late-event window. | Does not protect against old events outside the window, or when tombstones are evicted/lost on failover. |
| **Separate high-water mark** | Store highest revision ever seen; update state only when exceeding watermark. | If the high-water mark lives only in Redis, it can still be lost to failures/evictions; needs persistence and recovery policies. |
| **Durable version source** | Check revision against authoritative DB/log on cache miss or before recovery. | Costs extra I/O, but provides clearer guarantee boundaries. |

When a key is absent, never equate "never existed" with "deleted." Without a reliable version guard, a safe choice is to **refuse rebuilding state from unverified old events** and load the current snapshot from the source instead. Snapshot refills must also use a version guard, especially when multiple threads load and update concurrently.

For data subject to privacy deletion requirements, tombstones should store **only internal ID + revision + deleted status**, not the payload requested for deletion. Tombstone retention durations must be evaluated against data policies.

## 7. Other Limitations You Must Know

### 7.1. Redis Replication and Failover Do Not Mean Immutable Versions

Suppose primary A received `v25` while replica B only has `v24`. When A is lost before B receives all commands, B can be promoted with `v24`. Then:

- The maximum version **in Redis** rolled back from v25 to v24.
- A redelivered v24 event can be treated as a valid duplicate even though the sender previously saw v25 succeed.
- Redis CAS alone cannot restore lost version v25; replay/reconciliation from the database/outbox/durable log is needed.

`WAIT` can wait for a number of replicas to acknowledge receiving writes, but does not turn Redis into a consensus system or guarantee zero write loss across all failovers. If versions must strictly never regress, keep the **version authority in a system with matching durability and consistency**.

### 7.2. Redis Cluster and Multi-Key Operations

The example above uses **one key**, so the script runs on a single slot. If version lived at `product:version:42` and payload at `product:cache:42`, the two keys could map to different slots. Redis Cluster **does not run scripts atomically across multiple slots**. If multiple keys must be used in one atomic operation, place them under the same hash tag, e.g.:

```text
product:version:{42}
product:cache:{42}
```

Even when two keys share a slot, consistency goals must still be defined: a Redis script is atomic only for keys on that Redis node, not atomic with database commits or broker publishes. Redis Cluster can also migrate slots during resharding/failover; clients must handle `MOVED`/`ASK` and retry safely.

### 7.3. Composite Data and Other Redis Types

| Data type | Where stale writes arise | Control direction |
|---|---|---|
| **JSON String** | `SET` full document from an older event. | Store version inside envelope or version key; update via script. |
| **Hash** | Older consumer `HSET`s a field already replaced by a newer version. | Version **per aggregate** when updating the whole object; or per-field versions if fields have clearly defined independent update streams. |
| **Set** | Add/remove member events arrive out of order, yielding wrong membership. | Version relationships/memberships, or recompute the Set from the authoritative source; never assume `SADD`/`SREM` always commute. |
| **Sorted Set** | Old score via `ZADD` overwrites newer score. | Check per-member snapshot/version; `ZADD GT` only protects monotonically increasing scores—it does **not** prove an update is newer when scores can drop. |
| **Streams** | Consumer reprocesses or receives events out of business order. | Use per-aggregate revisions and idempotent consumers; Stream IDs do not replace external source business revisions. |
| **TTL** | Stale update refreshes expiration, prolonging stale state. | Set/update TTL only when the update is accepted; duplicates must not refresh TTL. |

Leaderboard example: a user's score changes `900 → 700` after a penalty. `ZADD GT` would reject the lower score even though it is the valid newer event. You must compare the **mutation's revision**, not use score value ordering as a proxy for time.

### 7.4. Never Confuse Business Versions with TTL Timers

TTL answers "how long is the cache valid to serve?"; revision answers "is this record newer than the stored record?". They are related, not interchangeable.

- Record v31 with a 1-second TTL is still **newer than** v30 with a 1-hour TTL.
- A late-arriving v30 event **must not** extend TTL to beat v31.
- Once a key expires, Redis no longer has a version guard; an authoritative source or watermark is needed if strict guarantees are required.
- When business expiration rules exist (e.g., access expires at 10:00 UTC), the application must check the **business expiration** explicitly rather than inferring it from event arrival time.

## 8. Actionable Race-Condition Tests

In staging, an isolated Redis instance can be tested using simulated events for the same `productId=42`. Observe `HGETALL product:cache:{42}` and Lua return codes.

| Step | Event / condition | Expectation |
|---|---|---|
| 1 | Receive PUT v10, payload A | `APPLIED`, Redis stores v10/A. |
| 2 | Receive PUT v12, payload C | `APPLIED`, Redis stores v12/C. |
| 3 | Receive PUT v11, payload B | `STALE`, Redis still holds v12/C. |
| 4 | Replay exact PUT v12, payload C | `DUPLICATE`, TTL unchanged. |
| 5 | PUT v12, payload different from C | `CONFLICT`, state remains v12/C. |
| 6 | DELETE v13 | `APPLIED`, Redis stores tombstone v13. |
| 7 | PUT v12, payload C after DELETE | `STALE`, tombstone is not replaced. |
| 8 | PUT v14, payload D | `APPLIED`, Redis stores v14/D if business allows recreation. |
| 9 | Simulate deleted/expired key then replay PUT v10 | Observe risk: script can accept v10 because guard is gone. Verify source refill/reconcile mechanism. |
| 10 | Connection drops after v15 script ran; retry same event v15 | While state is preserved, retry returns `DUPLICATE`; no double write occurs. |

### Testing with Multiple Consumers

1. Prepare a database/outbox with contiguous revisions v100–v130 for the same product.
2. Emit events in parallel, **deliberately reordering**, injecting duplicates, and disconnecting Redis mid-run.
3. Count `APPLIED`/`STALE`/`DUPLICATE`/`CONFLICT` events; `CONFLICT` on the same revision is an anomaly requiring investigation.
4. Wait for consumers to drain the backlog, then compare Redis against the authoritative database for matching product IDs/revisions.
5. Repeat during Redis failover and TTL/tombstone expiration, verifying **replay/rebuild** workflows rather than just script return values.

Recommended operational metrics: `redis_projection_applied_total`, `redis_projection_stale_total`, `redis_projection_duplicate_total`, `redis_projection_conflict_total`, event lag relative to commit time, per-aggregate revision lag, rebuild counts, and post-failover restores. Do not put raw product IDs directly into Prometheus labels if cardinality is huge; use bucketing, sampling, or bounded separate analysis.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using message arrival time as version | Late-arriving events look newer. | Revisions must be generated at a reliably ordered mutation source. |
| Separate `HGET` then `HSET` | Two consumers can interleave; stale version overwrites. | Lua/Functions or `WATCH` + proper retries. |
| Comparing only version without comparing payload on equality | Two different events with the same revision look like duplicates. | Compare both operation and payload/fingerprint; alert on conflict. |
| Deleting cache with `DEL` and forgetting version | Old events recreate deleted data. | Tombstones or durable watermarks; verify source on miss. |
| Allowing one cache write path to bypass the version guard | Protection is defeated. | Standardize every writer onto one contract. |
| Using infinite TTL on sensitive cached data | Stale/corrupted state persists indefinitely. | Choose TTL per data contract and monitor staleness. |
| Assuming Redis failover never loses ACKed revisions | Projections can roll back due to async replication. | Outbox replay + DB reconciliation; ensure durability at authoritative source. |
| Comparing versions via `tonumber` above $2^{53}$ | Incorrect comparison from Lua number precision limits. | Bound numeric domain or implement normalized integer-string comparison. |
| Using Redis `INCR` to issue fencing tokens assuming tokens never decrease | Redis can lose state on failover or reset/restore. | Issue tokens from a source with an appropriate monotonic contract. |

## 10. Applied Exercise

An e-commerce service uses a database as its primary data source. When products change price or are deleted, the app writes an outbox row and Java consumers update Redis Cluster. Occasionally the system receives duplicate events, event v52 arrives before v51, and a Redis request times out after writing. Redis cache has a 20-minute TTL; deleted products must not be resurrected by stale events.

Produce a design answering:

1. Where are revisions generated, do they increment **per product**, and are they recorded in the same transaction as the price update/delete?
2. Which schema does Redis use to store versions, payloads, and tombstones; how are keys/hash tags structured in Cluster?
3. How does the consumer handle v52 → v51 → v52 (retry)? How are events with the same version but different prices classified?
4. If tombstones expire after 7 days while a broker replays a 30-day-old event, how does the system prevent resurrection?
5. If a Redis primary failover rolls the projection back to v50 while the database has v52, how is this detected and rebuilt to the right point?
6. Which tests prove **compare + write is atomic** and that lost responses can be retried safely?

A sound solution: the database issues per-product increasing revisions; the outbox emits events with revision and canonicalized payload; the Redis script applies only higher versions; DELETE creates a tombstone; on cache miss or unreliable version guards, load the current snapshot from the database; controlled replay recovers Redis after failover. Retries of the same event are idempotent by content/version, while disagreements on the same version raise an error.

**Acceptance criteria:** Once all valid events are processed and reconciliation finishes, Redis holds the latest revision from the authoritative source or the corresponding tombstone; old events cannot overwrite while the version guard is active. The design must explicitly state limits when Redis loses guards/rolls back, stale-data persistence bounds, and detection/remediation procedures.

## References

- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/): atomic script semantics and execution limits.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): passing `KEYS`/`ARGV` and running scripts.
- [Redis — WATCH](https://redis.io/docs/latest/commands/watch/): optimistic locking with transactions.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): `MULTI`, `EXEC`, and contention notes.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): `DefaultRedisScript` and `RedisTemplate.execute`.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): asynchronous limitations and failover.
