# Counters, Activity Statistics, and Leaderboards with Redis

Applications often use Redis to count views, interactions, active sessions, per-minute/hour/day events, and build score-based leaderboards. These problems look simple thanks to `INCR` and Sorted Sets, yet when an application runs multiple instances and events can arrive late, be reprocessed, or be lost during failover, the critical question becomes: **what quantity is being measured, to what level of accuracy, and can the result be rebuilt?**

This lesson belongs to the **Application Patterns** chapter in the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Knowledge of Strings, Hashes, Sets, Sorted Sets, Streams, TTL, persistence, replication, clustering, and Java clients will be applied to build three feature groups: **counters**, **activity statistics**, and **leaderboards**. Redis can serve as a fast-query result store or part of an event-processing pipeline, but the authoritative data source must be clearly defined per business requirements.

After this lesson, learners will be able to:

- Choose suitable Redis data types for counters, time-based statistics, unique counts, and rankings.
- Use atomic increment/decrement commands and set TTLs properly under concurrent requests.
- Design time buckets, statistical windows, retention, and late-arriving event handling.
- Build leaderboards using Sorted Sets to query top N and a member's rank.
- Handle duplicate counting, late updates, hot keys, Redis Cluster, and replication limits.
- Write Java/Spring Data Redis code for common read/write paths and plan load and correctness testing.

## 1. Viewing the Problem from Business Requirements

"Counting" can mean different things. Counting total API calls differs from counting unique users; an all-time score leaderboard differs from a daily points-gained leaderboard. Before choosing keys, clearly define the **counting unit**, **time window**, **acceptable latency**, **duplication possibility**, and **data correction policy**.

| Requirement | Commonly Used Data Type/Command | Accurate Under What Conditions? | Issues to Address |
|---|---|---|---|
| Total page views | String + `INCR`/`INCRBY` | Each valid event is added the intended number of times and state is not lost | Duplicate retries, hot keys, lost updates during failover |
| Interactions by type | Hash + `HINCRBY` | Updates and event types are clearly defined | Large Hashes, unbounded number of fields |
| Total events per minute/hour/day | String/Hash keys per time bucket | Timestamps and event reception times follow a consistent convention | Late events, TTL, time zones, and boundaries |
| Unique users | Set + `SADD`/`SCARD` | Accurate within the added IDs while data remains intact | High memory usage when ID counts are large |
| Approximate unique visitors | HyperLogLog + `PFADD`/`PFCOUNT` | Result is an **estimate**, not an exact integer | Statistical error; not for financial settlement |
| Set of user IDs in a bounded group | Bitmap + `SETBIT`/`BITCOUNT` | When user ID → bit mapping is stable and unique | Sparse ID ranges create very large bitmaps |
| Top scores by member | Sorted Set + `ZINCRBY`, `ZRANGE ... REV` | Each score update occurs exactly once | Duplicate counting, wrong timing, floating-point scores |
| Recent activity | Sorted Set with timestamp as score | Only accurate when time and update policies are defined | Duplicate timestamps, clock skew, pruning old data |

For each metric, write an explicit contract. For example:

> `product_views_total` counts **the number of ViewAccepted events** that have passed deduplication for a product; it is not HTTP requests, not unique viewers, and not browser reloads.

Without such a contract, dashboards can display numbers that are "correct according to Redis" yet **wrong in business meaning**.

## 2. Key Design and Organizing Statistical Data

Key names should describe the domain, entity, and time interval. An example convention:

```text
metric:views:product:42:total
metric:views:product:42:minute:202611290940
metric:reactions:post:99:day:20261129
metric:active-users:day:20261129
leaderboard:campaign:summer:20261129
dedupe:views:product:42:event:evt-01J...
```

The timestamps above are in **UTC**, so analysis does not depend on the running JVM's time zone. If business needs require days in Vietnam time, define and document them as **days in Asia/Ho_Chi_Minh**. For multi-region requirements, always standardize the time zone and conversion rules before writing keys.

Do not automatically apply a shared hash tag like `{all-metrics}` in Redis Cluster. Hash tags place related keys in the same slot—useful for multi-key scripts—but can also funnel all traffic onto a single primary.

### 2.1. Choosing Granularity and Retention

Suppose the system needs a per-minute page-view chart for the last 24 hours. One approach is **one key per minute**, with a 26-hour TTL to leave margin for late events. If monthly statistics are needed, aggregate by day and retain daily buckets longer. There is no need to keep every minute bucket indefinitely when analytics do not require that granularity.

| Bucket Type | Example Key | Suitable For | Notes |
|---|---|---|---|
| Minute | `metric:req:minute:202611290940` | Real-time charts, spike detection | Many keys; higher write load and storage cost |
| Hour | `metric:req:hour:2026112909` | Operational aggregation over several weeks | Does not show exact per-minute distribution |
| Day | `metric:req:day:20261129` | Daily reports, daily rankings | Must define day start/end boundaries |
| Cumulative total | `metric:product:42:total` | Total views since measurement began | Easily becomes a hot key; needs a rebuild strategy |

**TTL is not a business boundary.** A daily bucket with an 8-day TTL can still receive a late event from 6 days ago while it exists; past the allowed cutoff, you must choose to **ignore it, record it for backfill, or fix it in a durable analytics system**. Never silently recreate an expired bucket and treat the result as the full data for that day.

## 3. Atomic Counters with String and Hash

Redis provides integer increment/decrement commands on a key:

```redis
INCR metric:views:product:42:total
INCRBY metric:views:product:42:total 5
DECR metric:available-seats:session:18
HINCRBY metric:reactions:post:99:day:20261129 like 1
HINCRBY metric:reactions:post:99:day:20261129 share 1
```

An `INCR` or `HINCRBY` command is **atomic on the Redis primary executing the command**. If 100 concurrent requests execute `INCR` on the same key and all 100 commands are applied, the counter increases by exactly 100 without lost updates from a `GET`-then-`SET` race.

However, "100 applied commands" is not the same as "100 unique business events." If a request was applied but the client timed out and retried, Redis can increment **twice**. Therefore, **command atomicity** and **event idempotency** are two distinct requirements.

### 3.1. Why Not Use GET Then SET?

```text
Initially counter = 10
A: GET -> 10
B: GET -> 10
A: SET 11
B: SET 11
Result = 11, even though there were two increments, expected = 12
```

`INCR` solves the race on **a single command**. When an operation requires multiple commands, such as "increment a counter and set expiry if the key was just created," you must ensure atomicity for **the entire group**.

### 3.2. Incrementing and Setting TTL in the Same Operation

`INCR` does not automatically set a TTL; on a key that already has a TTL, incrementing normally **preserves the expiration time**. Calling `INCR` followed by `EXPIRE` in two round trips leaves a failure window between the two commands. Use a short Lua script:

```lua
-- KEYS[1]: counter key in a time bucket
-- ARGV[1]: TTL in seconds, positive integer
local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return count
```

This simple example works when **the key is only created/updated by the script, the counter always starts at 0 and increases, and nothing else assigns another value**. If the application can decrement the counter back to 0 or another caller can clear the TTL, `count == 1` no longer reliably represents a "new key." When needed, check `EXISTS`/`TTL` first and update within **the same atomic script**, or use `EXPIRE ... NX` on Redis versions that support it.

If the `INCR` script succeeds but a replica has not received the command before failover, the counter can roll back. Redis replication is normally asynchronous: **atomic execution** does not mean **absolute durability after every failure**.

### 3.3. Numeric Limits and Size

`INCR`/`INCRBY` operate on **64-bit** signed integers; incrementing past the valid range returns an error. A Hash with millions of fields or a String counter read constantly can still create heavy load. Do not cram every user attribute into one giant Hash merely to reduce key count; measure size, latency, and query needs.

If a counter represents money, invoices, or assets requiring strict accuracy, Redis can serve display/query acceleration, while a source with proper transactions and durability should decide the business outcome.

## 4. Time-Based Activity Statistics

A **time bucket** groups events whose timestamps fall within the same time interval into one key. With a 60-second bucket size:

\[
\operatorname{bucketStart}(t)=\left\lfloor \frac{t}{60}\right\rfloor\times 60
\]

Here `t` is the Unix timestamp in seconds. The bucket covers **[start, start + 60)**; an event at exactly `09:41:00` belongs to bucket 09:41, no longer bucket 09:40.

### 4.1. Fixed Window, Rolling Window, and Cumulative Total

| Model | Example | Calculation | Trade-offs |
|---|---|---|---|
| Fixed window | Requests from 09:40:00 to before 09:41:00 | One counter per minute | Simple to compute; boundary spikes may be hidden |
| Approximate rolling window | Sum of the last 5 minute buckets | `MGET` then sum buckets | If exact 300 seconds up to any instant is required, bucket boundaries introduce inaccuracy |
| Event-exact rolling window | Events in the last 300 seconds | Store timestamps and event IDs, filter by time | More memory/commands; must prune old events |
| Cumulative total | Total since collection started | Total counter, or sum from event source | Requires adjustment during backfills/corrections |

For example, to get the **approximate** request count over the last 5 minutes, you can sum five closed/open minute buckets per an agreed rule. If a dashboard strictly requires "exact over the 300 seconds preceding the query time," summing whole buckets can over- or under-count at the boundaries; use smaller buckets or a structure storing events at the required resolution.

### 4.2. Late-Arriving Events and Reference Time

An event occurs at 09:40, but the queue delivers it to the consumer at 09:47. There are two different ways to measure:

- **Event time:** place the event in the 09:40 bucket based on a trusted source timestamp. Suitable for reporting "when activity actually happened."
- **Processing time:** place the event in the 09:47 bucket because that is when the consumer processed it. Suitable for monitoring "how many events the system is ingesting."

Do not mix both time bases in the same metric. Event time must be validated to prevent devices with badly skewed clocks or malicious payloads from creating keys arbitrarily far in the past or future. If backfills beyond the Redis retention window are allowed, use a durable store and a re-aggregation pipeline.

### 4.3. Java Example: Per-Minute View Statistics

Example with Java 17, Spring Boot 3.x, Spring Data Redis, and `StringRedisTemplate`. Each event is recorded in a UTC minute key; the script increments the counter and sets TTL on first creation. The event source or API layer must ensure already-processed events are not re-sent, or apply the deduplication mechanism in section 7.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class MinuteActivityCounter {
    private static final DateTimeFormatter MINUTE_FORMAT =
            DateTimeFormatter.ofPattern("yyyyMMddHHmm")
                    .withZone(ZoneOffset.UTC);

    private static final DefaultRedisScript<Long> INCREMENT =
            new DefaultRedisScript<>();

    static {
        INCREMENT.setResultType(Long.class);
        INCREMENT.setScriptText("""
            local ttl = tonumber(ARGV[1])
            if not ttl or ttl < 1 or ttl % 1 ~= 0 then
                return redis.error_reply("INVALID_TTL")
            end
            local count = redis.call('INCR', KEYS[1])
            if count == 1 then
                redis.call('EXPIRE', KEYS[1], ttl)
            end
            return count
            """);
    }

    private final StringRedisTemplate redis;

    public MinuteActivityCounter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long recordAcceptedView(long productId, Instant eventTime) {
        String bucket = MINUTE_FORMAT.format(eventTime);
        String key = "metric:views:product:" + productId + ":minute:" + bucket;
        Long result = redis.execute(
                INCREMENT, List.of(key),
                Long.toString(Duration.ofHours(26).toSeconds()));
        if (result == null) {
            throw new IllegalStateException("Redis did not return a count");
        }
        return result;
    }
}
```

This example only **increments the counter**; it does not yet deduplicate events or bound the allowed event-time range. In a real application, before calling it, check whether the event timestamp falls inside the late-arrival window and whether deduplication is needed. The 26-hour lifetime is illustrative and must match chart and retention requirements.

To read the sum of buckets over a range, use `MGET` with the list of keys for the determined minute marks. A `nil` bucket value is treated as 0 for best-effort reporting; however, if a key's **TTL has expired**, 0 does not mean no events occurred historically.

## 5. Counting Unique Users: Set, HyperLogLog, and Bitmap

**Total events** and **distinct users** are two independent metrics. One person viewing 100 times increases total views by 100, while unique visitors increases by 1 within the same defined window.

### 5.1. Set: Exact While the Key Exists

```redis
SADD metric:uv:set:day:20261129 user-1
SADD metric:uv:set:day:20261129 user-2
SADD metric:uv:set:day:20261129 user-1
SCARD metric:uv:set:day:20261129
```

`SCARD` returns 2. Calling `SADD` with the same member multiple times does not increase the element count. Sets are suitable when exactness is required and storing IDs or valid hashes is feasible. If user counts are very large, each element carries memory overhead; measure instead of assuming one million IDs take only one million bits.

When storing identifiers, consider access controls and personal data lifecycle. Keyed/salted hashes of IDs can reduce direct identifier exposure, but values may still be considered personal-related data; protection obligations do not vanish just because an ID was hashed.

### 5.2. HyperLogLog: Estimation with Small Memory

```redis
PFADD metric:uv:hll:day:20261129 user-1 user-2
PFADD metric:uv:hll:day:20261129 user-1
PFCOUNT metric:uv:hll:day:20261129
```

HyperLogLog returns an **approximate** count of distinct elements. In Redis, a typical dense structure uses up to about **12 KiB** per HyperLogLog with a theoretical standard error around **0.81%**. Never use `PFCOUNT` numbers as exact unique counts for financial settlements, reward payouts, or audits.

You can use `PFMERGE` to create a merged HLL across multiple days:

```redis
PFMERGE metric:uv:hll:week:2026w48 \
  metric:uv:hll:day:20261123 \
  metric:uv:hll:day:20261124 \
  metric:uv:hll:day:20261125
```

The day list in the example is not a full week: real aggregations must cover **the exact complete set of buckets** for the measured interval. Never sum daily `PFCOUNT` values directly to derive weekly uniques, because the same user can appear on multiple days.

### 5.3. Bitmap: Efficient When Offsets Are Reasonable

If each user has a non-negative integer ID, mapped consistently over a relatively dense range, bits can be used:

```redis
SETBIT metric:online:day:20261129 101 1
SETBIT metric:online:day:20261129 203 1
SETBIT metric:online:day:20261129 101 1
BITCOUNT metric:online:day:20261129
```

Bitmap is not a separate Redis data type; it is **bit-level manipulation on a String**. Very large offsets allocate large Strings even if only one bit is set, so never use UUIDs or arbitrary 64-bit IDs as bit offsets. If an ID → offset mapping is needed, the system must manage that mapping and guarantee uniqueness.

### 5.4. Which Structure to Choose?

| Criterion | Set | HyperLogLog | Bitmap |
|---|---|---|---|
| Distinct result | Exact for the stored set | Approximate | Exact when bit mapping is correct |
| Memory | Grows with number of IDs / member length | Small, nearly constant in dense mode | Depends on the largest offset |
| Can retrieve member list? | Yes (`SSCAN`/`SISMEMBER`) | No | Can scan bits; requires reverse mapping |
| Merge across intervals | `SUNION` or scan/aggregate | `PFMERGE` | `BITOP OR` with the same mapping |
| Best suited for | Small/medium groups, membership checks needed | High-traffic dashboards | Bounded, stable integer ID range |

Every distinct-count mechanism depends on the definition of "same person": account ID, device, browser, or session token. Counting by IP is not equivalent to counting users.

## 6. Leaderboards with Sorted Sets

A Redis **Sorted Set** (ZSet) stores each member once alongside a numeric score. It is a natural structure for leaderboards:

```redis
ZADD leaderboard:campaign:summer:20261129 120 user-11
ZADD leaderboard:campaign:summer:20261129 80 user-22
ZINCRBY leaderboard:campaign:summer:20261129 30 user-22

# Top 10 highest scores (Redis 6.2+).
ZRANGE leaderboard:campaign:summer:20261129 0 9 REV WITHSCORES

# 0-based rank when ordered by descending score.
ZREVRANK leaderboard:campaign:summer:20261129 user-11
ZSCORE leaderboard:campaign:summer:20261129 user-22
ZCARD leaderboard:campaign:summer:20261129
```

After `ZINCRBY`, `user-22` has 110 points. Since `user-11` has 120 points, `ZREVRANK ... user-11` returns 0, which means **1st place** if the application displays 1-based ranks. If a member does not exist, `ZREVRANK` returns nil; never default that to position 0.

### 6.1. Score and Ordering Semantics

- `ZINCRBY` fits when each event supplies a score **delta**, such as +10 points for a valid task. Retrying the same event will add points twice without idempotency.
- `ZADD` writes an **absolute score**, fitting when an authoritative source precomputes total scores. However, a stale snapshot arriving late can overwrite a newer score without a version guard.
- Sorted Sets use **floating-point scores** (double). For integers larger than roughly `2^53`, exact representation of every integer is no longer guaranteed; bound score ranges or keep exact values in another source when needed.
- When members have equal scores, Redis orders tied members lexicographically; the default order is not necessarily "whoever reached the score first ranks higher." If time-based tie-breaking is desired, design it explicitly and prove its correctness.

### 6.2. Top N, Personal Rank, and Pagination

| Feature | Command | Notes |
|---|---|---|
| Top 10 | `ZRANGE key 0 9 REV WITHSCORES` | `REV` reads descending scores; older Redis versions can use `ZREVRANGE`. |
| A user's rank | `ZREVRANK key member` | Returns 0-based index; nil when member is absent. |
| A user's score | `ZSCORE key member` | Returns number or nil; define rounding/formatting rules. |
| Ranks 101 to 120 | `ZRANGE key 100 119 REV WITHSCORES` | Large offsets cost traversal work; consider pagination/page-size limits. |
| How many users ≥ 100 points | `ZCOUNT key 100 +inf` | Includes 100. |
| Prune scores by threshold | `ZREMRANGEBYSCORE key -inf 0` | Only use if data rules allow removing members in that range. |

If a leaderboard must show **"my rank"** plus a few neighbors around it, fetch `ZREVRANK` first and then query a small index/score range around that position. Never load an entire board of millions of members into Java to sort it.

### 6.3. Daily, Weekly, or Seasonal Leaderboards

An example design:

```text
leaderboard:game:season:2026
leaderboard:game:day:20261129
leaderboard:game:week:2026-W48
```

A score event may update all three boards, but you must define:

1. **Scoring authority** deciding which events are valid, how many points to add/subtract, and which season they belong to.
2. If an event is reprocessed, all three boards must stay correspondingly consistent; you cannot deduplicate on only one board.
3. When scores need correction, you may need to **apply a reverse delta** or recompute scores from the authoritative source.
4. Daily board TTL differs from seasonal board TTL; a recently closed day may still have a grace window for late events.
5. Explicit rules for tied scores, disqualified users, fraud, and rank corrections after reward distribution.

If rankings determine monetary rewards, finalize the board with a versioned snapshot at cutoff time, verify correctness against the durable event source, and only then use Redis to serve the leaderboard UI.

## 7. Idempotency: Preventing Double-Counting During Event Processing

Applications often receive events from HTTP, message queues, or Redis Streams. If a consumer successfully executes `INCRBY` but loses connection before sending ACK, the broker can **redeliver the same event**. Then:

```text
Event ID = evt-1001, delta = 5
First attempt: ZINCRBY +5 (succeeds)
ACK is lost
Retry attempt: ZINCRBY +5 (succeeds again)
Result: +10 added for a single +5 event
```

A simple solution is storing a **dedupe marker** by event ID with `SET ... NX EX`, updating only when the marker is created. However, if the marker and counter are updated in **two independent commands**, execution can still fail in between. To mutate them together in Redis, use a short Lua script with keys in **the same slot when running Cluster**.

### 7.1. Illustrative Script: One Event Updating Counter and Leaderboard

For example, a campaign uses a single hash tag `{campaign:summer}` to keep the marker, counter, and leaderboard in one slot:

```text
dedupe:{campaign:summer}:event:evt-1001
metric:{campaign:summer}:accepted-events
leaderboard:{campaign:summer}:users
```

The script accepts `KEYS[1]` = dedupe key, `KEYS[2]` = counter key, `KEYS[3]` = leaderboard key; `ARGV[1]` = user ID, `ARGV[2]` = valid positive delta, `ARGV[3]` = dedupe marker retention (seconds). **Inputs must be pre-validated by the application**:

```lua
local userId = ARGV[1]
local delta = tonumber(ARGV[2])
local markerTtl = tonumber(ARGV[3])

if not userId or userId == "" or not delta
   or delta <= 0 or delta % 1 ~= 0
   or delta > 1000000 then
    return redis.error_reply("INVALID_EVENT")
end
if not markerTtl or markerTtl <= 0 or markerTtl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

-- Check schema before write commands to avoid common type errors.
local markerType = redis.call("TYPE", KEYS[1]).ok
local counterType = redis.call("TYPE", KEYS[2]).ok
local boardType = redis.call("TYPE", KEYS[3]).ok
if (markerType ~= "none" and markerType ~= "string")
   or (counterType ~= "none" and counterType ~= "string")
   or (boardType ~= "none" and boardType ~= "zset") then
    return redis.error_reply("INVALID_KEY_TYPE")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    return 0 -- Event already recorded.
end

local accepted = redis.call("SET", KEYS[1], "1", "NX", "EX", markerTtl)
if not accepted then
    return 0
end

redis.call("INCRBY", KEYS[2], delta)
redis.call("ZINCRBY", KEYS[3], delta, userId)
return 1
```

**Conditional guarantees of the example:** During a successful execution of the script on the primary, its Redis commands cannot be interleaved by other commands. While the marker exists, duplicates with the same event ID are detected. However:

- **Lua atomicity is not a rollback transaction:** if a command **after writing the marker** fails (for example, counter overflows 64-bit integer range), prior mutations may already have occurred. Validate schemas/numeric ranges, set business bounds, monitor errors, and support data reconciliation. Do not treat scripts as ACID transactions with automatic rollback.
- After failover, Redis may lose unreplicated writes; the system may lose both the marker and the counts or enter a state needing reconciliation.
- Once the marker's TTL expires, the same event ID can be counted again. **Dedupe retention** must exceed the source's possible redelivery/replay window, or use a durable ledger source to guarantee long-term deduplication.
- A shared hash tag concentrates a campaign's counters and leaderboard into one slot. That is an explicit trade-off; when a campaign gets too hot, redesign partitioning, aggregation stages, or load limits.
- The sample script only adds positive numbers. If refunds, point revocations, or metric corrections exist, design separate exclusion/adjustment events with versioning and explicit rules.

In Redis Cluster, multi-key scripts must pass **keys belonging to the same hash slot** via `KEYS`. Never hide dynamically generated key names inside scripts or expect atomic updates across multiple slots. If scores must update multiple leaderboards on different shards, use a durable event log with separate projections and track synchronization state instead of trying to build cross-shard transactions.

### 7.2. When the Source Is Redis Streams

Redis Streams supports consumer groups, pending entries, and reprocessing when a consumer dies. A consumer group can read via `XREADGROUP` and acknowledge via `XACK` after applying projections. However:

- `XREADGROUP`/`XACK` does not automatically provide exactly-once updates to counters in another system; after a crash, the same event can be processed again.
- When processing on the same Redis instance, scripting the score update and `XACK` in one operation can help for certain key layouts, but you must evaluate **same-slot placement in Cluster**, retries, event source, and recovery policies.
- If the Stream is the sole event source, define persistence, retention, replication, and recovery. Trimming the Stream can remove history needed to rebuild statistics.
- If a database is the business source of truth, **transactional outbox/CDC** can feed events into Redis/streams while retaining a durable source for rebuilds.

For metrics finalized at period close, a safer approach is maintaining **event IDs, revisions, and business outcomes in a suitably durable source**, then rebuilding Redis from confirmed data whenever needed.

## 8. Hot Keys and Scaling

A global counter updated tens of thousands of times per second still belongs to **one key, one slot**. Adding primaries to Redis Cluster does not automatically split load for that single key. Scaling options:

| Approach | How It Works | Trade-offs |
|---|---|---|
| **Sharded counters** | Split counter into `counter:part:0` ... `counter:part:N`, each event picks a part | Reading total requires summing parts; instantaneous consistency is harder |
| **Local aggregation** | Batch events in the consumer and call `INCRBY` once | Reduces Redis commands; batches can be lost if the process dies without checkpoints/replay source |
| **Top-N read cache** | Cache `ZRANGE ... REV` results in the JVM with a short TTL | Introduces staleness; requires an invalidation policy |
| **Materialized projection** | Consumers aggregate from a durable log and write to Redis periodically | Higher statistics latency; rebuildable |
| **Partitioned leaderboards** | Multiple group leaderboards, merging globally only when needed | Global ranking is expensive and requires sync rules |
| **Rate limiting/backpressure** | Limit incoming requests/events to the system | Can increase latency or reject events per policy |

Sharded counter example:

```text
metric:views:product:42:part:0
metric:views:product:42:part:1
metric:views:product:42:part:2
metric:views:product:42:part:3
```

Read the total by fetching and summing all parts. To **actually distribute** parts across Cluster, avoid using a shared hash tag that forces them onto the same slot. Every part must have consistent TTL and recovery policies; you cannot claim an exact point-in-time total if shards are read at different instants.

For leaderboards, every `ZINCRBY` on a member updates the Sorted Set structure. Sharding a leaderboard complicates finding the **global top N**: you can merge local top Ks if scores and members are properly partitioned, but if you need one user's exact rank across millions of others, merging only top Ks is insufficient to derive an absolute rank.

## 9. Durability, Consistency, and Correcting Metrics

Redis is a key-value data store with TTL, persistence, and replication, yet a command returning success **does not guarantee** an immutable result across every failover. AOF/RDB and replication have specific RPO characteristics depending on configuration, timing, failure mode, and recoverability.

Scenarios to design for:

1. **Client times out after Redis has processed the command.** Retrying `INCR` or `ZINCRBY` directly can double-count. Use event IDs and bounded idempotency or a durable ledger source.
2. **Redis primary fails before replicas receive all writes.** Counters/scores can regress even though the application received an ACK. Reconcile or rebuild from the authoritative source.
3. **Bucket or marker TTL expires before an event is replayed.** An event may be skipped or miscounted again. Document the late-arrival window, keep dedupe markers long enough, and provide a backfill mechanism.
4. **Consumer writes multiple projections and crashes mid-way.** Total views get updated while the leaderboard does not, or vice versa. Make updates atomic when same-slot and feasible, or record processing state, reconcile, and replay independently.
5. **Correcting historical events.** An event changing points from +5 to +3 should not simply emit `+3` if +5 was already applied. Emit a correction delta `-2` with a new event and audit trail, or recompute a versioned total snapshot.
6. **Out-of-scope data.** Deleted users, detected fraud, or scoring-rule changes require policies for member removal, recomputation, and publishing finalized leaderboards.

When exact numbers are required for financial settlement, prize awards, or regulatory reporting, anchor **accuracy contracts in a source with appropriate transactions/retention**, treating Redis as a projection or cache for fast queries. When very low latency is needed, accept near-real-time numbers with a defined reconciliation schedule.

### 9.1. "Exact" at Which Layer?

| Level | Example Commitment | Architecture |
|---|---|---|
| Best-effort | UI view counts may lag or differ slightly by a few seconds | `INCR`, TTL, batching, monitoring |
| Eventual accuracy | Once consumers catch up and reconcile, numbers match the source | Durable event log + idempotency + Redis projection |
| Exact snapshot | Final leaderboard locked at campaign end with verified results | Authoritative source, version cutoff, reconciliation, and published snapshot |

Avoid saying "real-time" without specifying the maximum expected latency, for example "p99 of events reflected on the leaderboard within 2 seconds under normal operation."

## 10. Java Example: Reading and Updating a Leaderboard

With Spring Boot 3.x and `spring-boot-starter-data-redis`, `StringRedisTemplate` exposes Sorted Set APIs. The example below demonstrates direct operations; **only call `addPoints` on events that have already passed idempotency**.

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;
import org.springframework.stereotype.Service;

@Service
public class LeaderboardService {
    private final StringRedisTemplate redis;

    public LeaderboardService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String keyForDay(LocalDate day) {
        return "leaderboard:game:day:"
                + day.format(DateTimeFormatter.BASIC_ISO_DATE);
    }

    public double addPoints(LocalDate day, String userId, long delta) {
        // Use only for events already deduplicated/validly recorded.
        Double score = redis.opsForZSet()
                .incrementScore(keyForDay(day), userId, delta);
        if (score == null) {
            throw new IllegalStateException("Missing Redis score");
        }
        return score;
    }

    public Set<ZSetOperations.TypedTuple<String>> topTen(LocalDate day) {
        return redis.opsForZSet().reverseRangeWithScores(
                keyForDay(day), 0, 9);
    }

    public Long oneBasedRank(LocalDate day, String userId) {
        Long zeroBasedRank = redis.opsForZSet()
                .reverseRank(keyForDay(day), userId);
        return zeroBasedRank == null ? null : zeroBasedRank + 1L;
    }
}
```

`LocalDate` in this example represents **the business day already resolved at the caller layer**. If the system tracks days in UTC, derive `LocalDate` from the event timestamp using `ZoneOffset.UTC`; if using a specific time zone, use the exact same time zone on both write and read paths. Never call `LocalDate.now()` independently across servers with inconsistent time zones.

Under heavy traffic, repeated top-N reads can be cached locally for a very short interval. When Redis Cluster fails over or reshards, the driver must support topology discovery/redirects. For sensitive leaderboards, restrict the number of entries per query and enforce access controls to avoid exposing unauthorized user data.

## 11. Testing from Correctness to Performance

A thorough test suite deliberately injects retries, concurrency, late events, and failures instead of merely verifying that a single `INCR` works.

| Scenario | How to Simulate | Expectation |
|---|---|---|
| Concurrent counters | 100 clients increment one key 1,000 times each, no duplicate retries | When all 100,000 commands succeed on a stable primary, counter increases by 100,000 |
| Event retry | Emit event `evt-1` twice | Dedupe script increments only once while the marker is valid |
| Mid-processing stop | Disconnect right after script succeeds, then replay | Retained state makes replay see a duplicate; test boundaries during failover |
| Bucket boundary | Events at 09:40:59.999 and 09:41:00.000 | Land in different buckets, consistent with `[start, end)` |
| Late event | Event timestamp 09:40 processed at 09:47 | Placed in event-time bucket if policy chooses event time; rule defined for closed buckets |
| Distinct | Same user appears 100 times | Set counts 1; HLL returns ~1, do not judge overall percentage error from tiny samples |
| Rank and tie | Two users tied on score, one loses points | Rank displayed per published rules; score reduction is not unexpectedly blocked |
| Hot key | 30,000 events/s hitting one campaign | Measure CPU/node QPS, p99, rejects/retries; test batching or sharding |
| Failover | Promote replica in staging while adding points | Measure actual RPO, replay/reconcile capability, and client recovery time |
| Recovery | Wipe Redis projections in a test environment | Rebuild counters and leaderboards from durable source and reconcile results |

### 11.1. Metrics to Monitor

- **Write path:** events received/sec, events accepted, duplicate/stale/rejected events, backlog, retries, and end-to-end reflection latency.
- **Redis:** ops/s per primary, `INFO commandstats`, p95/p99 latency, CPU, memory, network, evictions, replication lag, timeouts, and redirects.
- **Read path:** top-N/rank query rate, response times, cache hit rate, leaderboard size, and active bucket count.
- **Correctness:** discrepancy between Redis projections and the event source/database at finalized checkpoints, reconciliation count, late events processed.
- **Security/operations:** access permissions on keys containing IDs, statistical data retention, audit log completeness, and post-incident recovery.

Avoid turning every product ID or user ID into a Prometheus metric label: cardinality can explode rapidly. Use namespaces or product groups; identifying top hot keys should rely on bounded sampling/analysis with proper data protection.

## 12. System Design Exercise

An online learning platform has 200,000 users. Each user can view lessons, mark them complete, and earn points. Product wants:

1. View count per lesson over the last 24 hours, updating the UI in near real time.
2. Daily active unique learners.
3. Weekly top 20 learners by points for each course.
4. Completion counts used in month-end reports, which must reconcile exactly with the database.

The system runs Java/Spring Boot, Redis Cluster, a queue capable of redelivering events, and PostgreSQL for business data. Events carry `eventId`, `userId`, `courseId`, `lessonId`, `occurredAt`, and points are recorded after the source transaction commits.

**Design requirements:**

- Draw a diagram from database/outbox → queue/consumer → Redis projection → API; clearly identify where `eventId` is issued and where business truth lives.
- Choose data types for each metric. Explain why daily unique users can use a Set or HyperLogLog, whereas month-end reports need an exact source.
- Define key naming, UTC/business day, bucket granularity, TTL, and late-arrival window. Clearly compute how to serve "the last 24 hours."
- Design idempotency for redelivered events; if an event increments a view counter and a leaderboard in different slots, explain eventual synchronization and reconciliation.
- Propose how to handle hot keys in a popular course while preserving global top-N semantics.
- Rehearse 1,000 concurrent requests, failover, replaying old events, TTL expiration, correcting an event, and rebuilding all Redis projections.

A reasonable solution: views use **minute buckets** with the UI accepting approximate rolling aggregates and a short TTL; unique users use **HLL** for large dashboards or **Set** when exactness is needed within memory budgets; weekly top lists use **Sorted Sets** from deduplicated score events; month-end reports reconcile against PostgreSQL. Redis serves fast queries while outbox/queue enables replay; a rebuild workflow restores projections if data diverges.

**Acceptance criteria:** metrics have clear definitions; atomic commands are not confused with exactly-once; duplicate events do not double-add points within commitment bounds; rankings have tie-breaking policies; TTLs and late events do not silently erase historical data; after reconciliation, required metrics match the authoritative source.

## References

- [Redis — INCR](https://redis.io/docs/latest/commands/incr/), [INCRBY](https://redis.io/docs/latest/commands/incrby/), [HINCRBY](https://redis.io/docs/latest/commands/hincrby/): atomic counter increment commands.
- [Redis — Sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/): scores, ranks, and leaderboard queries.
- [Redis — ZRANGE](https://redis.io/docs/latest/commands/zrange/) and [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/): reading top N and positions.
- [Redis — HyperLogLog](https://redis.io/docs/latest/develop/data-types/hyperloglogs/): approximate cardinality statistics.
- [Redis — Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/): bit operations and offset limits.
- [Redis — EVAL and scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/): script atomicity and limits.
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): event streams, consumer groups, and replay.
- [Spring Data Redis — RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html): Redis APIs for Java applications.
