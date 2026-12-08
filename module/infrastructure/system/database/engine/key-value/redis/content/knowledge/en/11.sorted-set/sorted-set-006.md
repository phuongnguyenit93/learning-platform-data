# ZINCRBY and Concurrent Score Updates

In Redis, **Sorted Set** (often called ZSet) stores **unique members**, each paired with a floating-point **score**. Redis orders members by score, enabling applications to build leaderboards, point systems, priority lists, or datasets queried by score range. When scores change frequently—especially when multiple processes update concurrently—the **`ZINCRBY`** command is essential for incrementing or decrementing scores directly on the Redis server.

This command avoids a common bug: two clients both reading an old score and overwriting each other's result. However, **atomicity of a single Redis command does not guarantee that a business event is counted only once**. This lesson belongs to the *Sorted Set* chapter of the Redis module, focusing on command usage alongside concurrency, retries, numeric precision, TTL, and Java system design.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the member–score model and ordering mechanism of Redis Sorted Set.
- Use `ZINCRBY key increment member` to increase or decrease scores and read back the score.
- Understand behavior when the member/key does not exist, with negative increments, zero increments, and wrong key types.
- Demonstrate why `ZINCRBY` prevents **lost updates** from two clients incrementing concurrently, whereas separate `ZSCORE` + `ZADD` calls can lose updates.
- Distinguish command atomicity from **idempotency** when an application retries after a timeout or processes duplicate messages.
- Apply `WATCH`/`MULTI`/`EXEC`, Lua/Redis Functions, or request IDs when conditional updates are needed.
- Recognize issues with floating-point numbers, ranks, TTL, single-key load, and Redis Cluster limits.

## 2. Reviewing the Sorted Set Model

A ZSet consists of **one Redis key** and multiple *(member, score)* pairs. Members are unique within that ZSet; scores determine sort order.

```redis
ZADD demo:leaderboard 10 "alice" 7 "bob" 10 "carol"
ZRANGE demo:leaderboard 0 -1 WITHSCORES
```

If the key did not exist, `ZADD` adds three members. In **ascending score** order, the set is:

```text
Redis key: demo:leaderboard       Type: zset

Ascending SCORE
  7 ─── bob
 10 ─── alice
 10 ─── carol
```

| Property | Meaning |
| --- | --- |
| Redis key | `demo:leaderboard`: identifies the entire scoreboard |
| Member | `alice`, `bob`, `carol`: unique identifiers inside the ZSet |
| Score | `10`, `7`, `10`: numeric values used for sorting |
| Order | Ascending score by default; can query in reverse for high scores first |

Two members can share **the same score**. On tied scores, Redis orders by binary lexicographical comparison of the member; reverse queries invert that order. Do not treat this as "whoever was incremented first comes first".

Redis Sorted Set differs from Redis Set in that Set stores only members, whereas ZSet stores an **accompanying score** for ranking and score queries. Unlike List, ZSet does not keep insertion order and does not allow duplicate copies of the same member.

## 3. ZINCRBY: Syntax and Results

### 3.1. Syntax

```redis
ZINCRBY key increment member
```

Redis takes the current score of `member` in `key`, adds `increment`, and saves it back:

\[
\mathrm{newScore(member)} = \mathrm{oldScore(member)} + \mathrm{increment}
\]

If the member does not exist yet, its initial score is treated as **0**. If the key itself does not exist, Redis creates a new ZSet containing that member.

Example:

```redis
DEL demo:points
ZADD demo:points 10 alice 7 bob 10 carol
ZINCRBY demo:points 3 alice
ZSCORE demo:points alice
```

The result of `ZINCRBY` is the new score **13**; `ZSCORE` also returns 13. `ZINCRBY` does not return "number of updated members" or the old score: **it returns the score after incrementing/decrementing**.

The score reply is typically represented as a numeric string in RESP/`redis-cli` and mapped to `Double` by Java libraries. Do not assume scores are always integers merely because examples use integers.

### 3.2. Positive, Negative, and Zero Increments

```redis
ZINCRBY demo:points 5 bob
ZINCRBY demo:points -2 alice
ZINCRBY demo:points 0 carol
```

Starting from `alice=13`, `bob=7`, `carol=10`:

| Command | Score Before | Score After | Meaning |
| --- | ---: | ---: | --- |
| `ZINCRBY ... 5 bob` | 7 | 12 | Add 5 |
| `ZINCRBY ... -2 alice` | 13 | 11 | Subtract 2 |
| `ZINCRBY ... 0 carol` | 10 | 10 | Keep score unchanged, return current score |

Scores can be **negative**; Redis does not block scores below 0 by default. If a points system forbids negative balances, enforce that constraint in an appropriate server-side atomic operation rather than relying on `ZINCRBY` having a lower bound.

### 3.3. Non-Existent Member and Key

```redis
ZINCRBY demo:points 4 dave
ZSCORE demo:points dave

ZINCRBY demo:another-points 6 eve
TYPE demo:another-points
```

Absent member `dave` is added to `demo:points` with score 4. If `demo:another-points` does not exist, Redis creates a `zset` key with member `eve` at score 6.

**Incrementing an absent member by 0 can also create the member with score 0.** Therefore, never treat `ZINCRBY key 0 member` as a pure read; use `ZSCORE` for read-only lookups.

If `key` already exists with a different data type, such as String or Hash, Redis returns a `WRONGTYPE` error. `ZINCRBY` never converts an existing key's type.

### 3.4. Querying Results and Ranks

```redis
ZSCORE demo:points alice
ZCARD demo:points
ZRANGE demo:points 0 -1 WITHSCORES
ZRANGE demo:points 0 2 REV WITHSCORES
ZREVRANK demo:points alice
```

- `ZSCORE` returns one member's score, or nil if the member or key does not exist.
- `ZCARD` returns the member count, **not** the sum of scores.
- `ZRANGE ... WITHSCORES` returns members and scores in ascending score order.
- `ZRANGE ... REV WITHSCORES` returns them in descending score order, useful for leaderboards.
- `ZREVRANK` returns the 0-based rank from highest score first; ranks can change as other clients update scores.

`ZRANGE ... REV` is supported in modern Redis versions (Redis 6.2+); older versions typically used `ZREVRANGE`. Sending `ZSCORE` and `ZREVRANK` as two separate commands can observe snapshots at **two different points in time**.

## 4. Why Concurrent Score Updates Easily Go Wrong

Suppose player `alice` has 10 points and **two workers** receive two valid events concurrently:

- Worker A adds 5 points.
- Worker B adds 7 points.

The correct final score must be **22 points**.

### 4.1. Wrong Pattern: Read Score Then Write Absolute Value

An application might implement the logic like this:

```text
score = ZSCORE leaderboard alice
newScore = score + reward
ZADD leaderboard newScore alice
```

When executed concurrently:

```mermaid
sequenceDiagram
    participant A as Worker A (+5)
    participant R as Redis
    participant B as Worker B (+7)
    A->>R: ZSCORE alice
    R-->>A: 10
    B->>R: ZSCORE alice
    R-->>B: 10
    A->>R: ZADD alice 15
    R-->>A: OK
    B->>R: ZADD alice 17
    R-->>B: OK
    Note over R: Final score = 17, 5 points lost
```

Each individual `ZSCORE` and `ZADD` executes properly inside Redis. The bug lies in the **multi-command read–compute–write sequence**, allowing another process to alter the data between steps. This is a *lost update*.

**This bug cannot be fixed simply by speeding up the network, lowering timeouts, or adding a local thread lock** if multiple application instances still write to Redis concurrently.

### 4.2. Right Pattern for Independent Additions: ZINCRBY

```redis
ZADD demo:race 10 alice
ZINCRBY demo:race 5 alice
ZINCRBY demo:race 7 alice
ZSCORE demo:race alice
```

The final result is `22`, even if the two increments reach Redis in the opposite order. A single `ZINCRBY` command **reads the old score, adds the delta, and writes the new score as one atomic operation** relative to other Redis commands. Workers A and B cannot both read old score 10 and overwrite each other from separate calculations.

```mermaid
sequenceDiagram
    participant A as Worker A (+5)
    participant R as Redis
    participant B as Worker B (+7)
    A->>R: ZINCRBY leaderboard 5 alice
    R-->>A: 15
    B->>R: ZINCRBY leaderboard 7 alice
    R-->>B: 22
    Note over R: Final score = 22
```

If B arrives first, replies are 17 then 22, yet the **final score is still 22** when both increments run exactly once and no other operation interferes.

### 4.3. What Scope Does Atomicity Cover?

Redis executes mutating commands like `ZINCRBY` sequentially on the server. That protects **one score increment for one member**. It does not automatically guarantee:

- Multiple commands across multiple keys executing as a business transaction.
- Scores staying within a ceiling or non-negative floor.
- The member not being deleted or overwritten by another command between business steps.
- A retried event after a timeout not adding points a second time.
- Data surviving every Redis crash, replication lag, or failover.

Each of these requirements needs its own design mechanism.

## 5. ZINCRBY, ZADD, and Conditional Updates

### 5.1. When to Use ZADD vs. ZINCRBY?

| Need | Suitable Command | Example |
| --- | --- | --- |
| Set score to an absolute value | `ZADD` | Syncing authoritative score from primary DB |
| Add/subtract an independent delta | `ZINCRBY` | Adding 5 points per match win |
| Read current score | `ZSCORE` | Displaying points |
| Update score only when rules hold | Server-side condition or transaction | Prevent dropping below 0 |
| Update score and business state together | Lua/Function or appropriate transaction | Add points and record event marker |

Note: `ZADD key 100 alice` **sets the score to 100**, it does not add 100. Conversely, `ZINCRBY key 100 alice` **adds 100** to the existing score. Mixing up the two commands corrupts scoreboards during retries.

### 5.2. ZADD with the INCR Option

Redis provides the syntax:

```redis
ZADD key INCR increment member
```

With a single score–member pair, this behaves like an increment operation. `ZADD` also provides conditional options:

- `NX`: apply only if member **does not exist**.
- `XX`: apply only if member **already exists**.
- `GT`: update existing member only if new score is **greater than** old score.
- `LT`: update existing member only if new score is **less than** old score.

Example:

```redis
ZADD demo:conditional 10 alice
ZADD demo:conditional XX INCR 3 alice
ZADD demo:conditional XX INCR 3 missing-user
ZSCORE demo:conditional missing-user
```

`alice` increases by 3; `missing-user` stays absent because of `XX`. When a condition is not met, `ZADD` in `INCR` mode returns nil.

`GT`/`LT` options require a supporting Redis version (Redis 6.2+). In those versions, `NX`, `GT`, and `LT` are mutually exclusive; `XX` can be combined with update conditions. **Single-command score conditions do not replace complex business logic**, such as "only award points if the match is confirmed and points were never awarded for that match".

### 5.3. Does Member Creation Differ from Score Update?

`ZINCRBY` always allows creating a new member if absent. If business rules require **incrementing only already-registered members**, you need an existence check on the server. Using `ZADD key XX INCR increment member` is an option when the condition depends only on membership inside that same ZSet.

If multiple conditions must be checked—such as an active account in a separate Hash and an unused event ID—design an atomic operation using Lua/Functions or a transaction, while honoring same-hash-slot rules in Redis Cluster.

## 6. Retry Pitfalls: Atomic Commands Can Still Double-Count

A `ZINCRBY` command is **not idempotent** when the increment is non-zero. Replaying the same command applies the score change a second time.

Suppose an API receives event `match-901:win:alice`, adding 5 points per win:

```mermaid
sequenceDiagram
    participant App as Application
    participant R as Redis
    App->>R: ZINCRBY leaderboard 5 alice
    Note over R: Score 10 → 15
    R--xApp: Reply 15 is lost
    Note over App: Timeout, unsure whether command ran
    App->>R: ZINCRBY leaderboard 5 alice (retry)
    Note over R: Score 15 → 20
    R-->>App: 20
```

The application intended one win to add 5 points, yet Redis added 10. Both individual commands were atomic; the bug happened because **one business event was sent twice**.

Therefore, distinguish:

| Scenario | Does `ZINCRBY` Protect Against It? | How to Handle |
| --- | --- | --- |
| Two **different** events adding scores concurrently | Yes, prevents lost updates from read–write races | Send increments directly |
| One event **retried** after a lost reply | No, can add again | Stable request/event ID + deduplication |
| Two services writing absolute scores via `ZADD` from stale reads | No | Use increments or conditional updates |
| Score must stay non-negative, capped, or state-checked | Does not enforce rules automatically | Lua/Function or consistent transaction logic |
| Redis failover loses recent write | Does not guarantee absolute durability | Design authoritative store and reconciliation |

Reading `ZSCORE` after a timeout cannot prove whether **that specific event's** command executed: other events may concurrently add or subtract points for the same member.

### 6.1. Stable Request IDs

Every business event should carry a unique identifier that **remains identical across all retries**, for example:

```text
eventId = match:901:alice:win
member  = alice
delta   = 5
```

Never generate a new UUID for each Redis send attempt of the same event. If every retry gets a new event ID, deduplication treats them as separate events.

## 7. Preventing Double-Counting with a Lua Script

Suppose the season leaderboard is at `lb:{season26}:scores`. Each event gets a marker key, e.g., `lb:{season26}:event:match901-alice-win`. Both keys share the `{season26}` hash tag so they map to the same slot in Redis Cluster.

Goals of the script:

1. If the event ID was already seen, return the previously recorded score without adding again.
2. If the event ID has not been seen, add the score once and record the marker within a single Lua execution.
3. Attach a TTL to the marker so event IDs are not retained forever in Redis.

### 7.1. Illustrative Script

```lua
-- KEYS[1]: lb:{season26}:scores
-- KEYS[2]: lb:{season26}:event:match901-alice-win
-- ARGV[1]: member, e.g. "alice"
-- ARGV[2]: increment, e.g. "5"
-- ARGV[3]: marker ttlSeconds, e.g. "86400"

local ttl = tonumber(ARGV[3])
local delta = tonumber(ARGV[2])

if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('TTL must be a positive integer')
end

if not delta or delta ~= delta
   or delta == math.huge or delta == -math.huge then
    return redis.error_reply('increment must be finite')
end

if not ARGV[1] or ARGV[1] == '' then
    return redis.error_reply('member is required')
end

local previous = redis.call('GET', KEYS[2])
if previous then
    -- 0 = event was already recorded
    return {0, previous}
end

local updatedScore = redis.call(
    'ZINCRBY', KEYS[1], ARGV[2], ARGV[1])

redis.call('SET', KEYS[2], updatedScore, 'EX', ttl)

-- 1 = event applied for the first time
return {1, updatedScore}
```

For example, if `alice` has 10 points, the first call with `eventId=match901-alice-win` and `delta=5` sets score to 15 and saves marker `15`. If the client misses the reply and resends the **same event ID**, the script finds the marker and returns the score from the first execution without adding again.

Redis executes Lua scripts without interleaving other commands; hence two concurrent requests carrying the same event ID cannot both pass `GET` and add points. This is the key difference from calling `GET marker` and `ZINCRBY` as two separate client requests.

**This is an educational pattern, not a complete durable transaction mechanism.** Review these limitations carefully:

- Redis scripts are atomic **in execution isolation**, yet **have no rollback if an error happens after a write command**. If `ZINCRBY` succeeds and the subsequent `SET` fails, the score may have increased without the marker being saved. In production, validate types, inputs, score limits, and resource state before writing, and design reconciliation for unavoidable failures.
- If the marker is deleted, hits `TTL`, or gets evicted, the same event can be processed again. Pick TTL to exceed retry/replay windows; business rules requiring long-term deduplication usually store event IDs in durable storage.
- The marker stores only the score and **does not compare payloads**. Reusing an event ID accidentally for a different member/delta causes the script to skip the second event. Real implementations should store a fingerprint or full identifying attributes and reject mismatched payloads with duplicate IDs.
- Both keys in Redis Cluster must reside in the same hash slot. Never make a script access keys outside the `KEYS` array passed by the client.
- Replication is typically asynchronous; failover can lose part or all state requiring reconciliation. Scripts do not turn Redis into an absolutely durable source of truth for financially valuable points.

### 7.2. Why Separate SET NX Then ZINCRBY Is Not Enough

An error-prone implementation:

```text
SET event:match901-alice-win 1 NX EX 86400
if OK:
    ZINCRBY leaderboard 5 alice
```

If the application crashes **after creating the marker but before incrementing**, a retry sees the marker exists and skips incrementing: points are **lost**. Reversing the order to `ZINCRBY` first and `SET NX` second creates a **double-counting** window instead.

Checking, updating, and marking must execute within the same atomic scope, or rely on a durable source-of-truth/transaction model with appropriate replay and reconciliation.

## 8. Conditional Updates: Caps, Floors, and Versioning

### 8.1. Preventing Scores from Dropping Below 0

Suppose a member has 2 points and a command subtracts 5 points. `ZINCRBY key -5 member` returns **-3**, because Redis has no built-in "scores must be non-negative" rule.

A simple server-side solution can use Lua to read the score, compute the new score, check the condition, and write:

```lua
-- KEYS[1] = leaderboard
-- ARGV[1] = member
-- ARGV[2] = delta
local delta = tonumber(ARGV[2])
if not delta or delta ~= delta
   or delta == math.huge or delta == -math.huge then
    return redis.error_reply('invalid delta')
end

local current = tonumber(redis.call('ZSCORE', KEYS[1], ARGV[1]) or '0')
local updated = current + delta

if updated < 0 then
    return redis.error_reply('score cannot be negative')
end

return redis.call('ZADD', KEYS[1], tostring(updated), ARGV[1])
```

This script only illustrates **where the condition check must happen inside the same server-side operation**. Add checks for valid score inputs, overflow/NaN, authorization, absent-member behavior, and returning the score if needed. Note that `ZADD` returns **the number of newly added members**, not the new score; if an API needs the score, return `updated` after writing successfully.

If multiple conditions apply—such as remaining reward quota, account status, and event expiration—evaluate all rules together rather than chaining separate client calls assuming atomicity.

### 8.2. WATCH / MULTI / EXEC

Another option for updates conditioned on old values is optimistic locking:

```text
WATCH leaderboard
current = ZSCORE leaderboard alice
newScore = validateAndCompute(current)
MULTI
ZADD leaderboard newScore alice
EXEC
```

If the watched key changes before `EXEC`, the transaction aborts and the application must re-read, recompute, and retry **with a bound**. `WATCH` tracks at the Redis key level, so updates to other members on the same leaderboard also trigger conflicts. On a very hot key, Lua scripts or another design may fit better.

`WATCH` is tied to a connection; if the connection drops, watched state cannot continue seamlessly on another connection. Also, if the `EXEC` reply is lost after the transaction may have committed, the application still faces an **indeterminate** outcome and double-execution risk on non-idempotent retries.

### 8.3. Multi-Key Reads and Writes

Suppose awarding points must simultaneously update:

- Leaderboard ZSet;
- Win/loss statistics Hash;
- Processed event ID Set.

Those three structures do not stay consistent merely because one of the commands is `ZINCRBY`. Redis transactions/Lua can group operations where supported; Redis Cluster requires all involved keys to belong to the same hash slot. When data spans an external database as well, add transaction/outbox/idempotent consumer patterns or reconciliation against the source system.

## 9. Floating-Point Type and Score Precision

Redis uses **double-precision floating-point numbers** for ZSet scores. This affects arithmetic:

1. **Small integers** are generally represented exactly.
2. **Decimal fractions** such as 0.1 are not always exact in binary.
3. **Very large integers** can lose unit precision.
4. Very small additions to huge scores may leave the score unchanged.

### 9.1. Adding Fractional Scores

```redis
ZADD demo:fraction 0 alice
ZINCRBY demo:fraction 0.1 alice
ZINCRBY demo:fraction 0.1 alice
ZINCRBY demo:fraction 0.1 alice
ZSCORE demo:fraction alice
```

In some cases, internal representation or output may produce a value **close to 0.3**, rather than exact decimal arithmetic. Never rely on floating-point equality `score == 0.3` for critical financial checks without explicit precision design.

### 9.2. Exact Integer Limit

With IEEE 754 double, integers within roughly **±2^53** are represented exactly; beyond that range, not all consecutive integers can be distinguished.

For example, `2^53 = 9,007,199,254,740,992`. Once a score is that huge, adding `1` may no longer produce a distinct value as arbitrary-precision integers would. Therefore, never use ZSet scores as exact counters for IDs or monetary totals exceeding the representable integer range.

### 9.3. Money, Reward Points, and Rankings

If each reward is 0.01 currency units, you can store the **smallest unit** as an integer (e.g., 1 = one cent), while ensuring the cumulative total stays inside double's exact integer range. For financial transactions, use a source of truth with decimal types, ledgers, and proper business constraints; Redis ZSet can act as a derived leaderboard or cache.

Scores determine rank; two numbers rounding to the same score can change rankings compared to exact decimal arithmetic. For critical requirements, specify rounding and unit rules up front.

## 10. Complexity and Performance Impact

`ZINCRBY` has **O(log N)** complexity, where `N` is the number of members in the Sorted Set. Redis must maintain the ordered structure whenever a member's score changes. `ZSCORE` typically has average cost near **O(1)**; fetching ranks or member ranges depends on set size and result size.

| Operation | General Cost | Notes |
| --- | --- | --- |
| `ZINCRBY` | `O(log N)` | Updates score and sort position |
| `ZADD` | `O(log N)` per member | Writes absolute score |
| `ZSCORE` | Usually `O(1)` | Reads one score |
| `ZCARD` | `O(1)` | Counts members |
| `ZRANGE ... WITHSCORES` | Depends on locate cost and returned count | Avoid fetching entire large ZSets |

One Redis key belongs to **one hash slot** in Cluster; a single leaderboard can thus become a **hot key** if thousands of workers increment scores concurrently. `ZINCRBY` prevents lost updates, not single-node throughput bottlenecks.

Ways to reduce load depending on needs:

- Query only top-K with bounded ranges rather than fetching the whole leaderboard.
- Partition leaderboards by season, tenant, game, or event type when business logic permits.
- Batch or aggregate events in the application layer when latency allows and deduplication is in place.
- Monitor latency, QPS, memory, throughput, and Redis Cluster load balance.
- Never trade correctness for uncontrolled batching; totals need reconciliation if events can be dropped or replayed.

Note: **Pipelining only reduces round trips**; it does not combine multiple commands into an atomic transaction. A pipeline of `ZINCRBY` commands can still be partially re-sent if a response is lost; separate throughput optimizations from correctness guarantees.

## 11. TTL, Removing Members, and Rebuilding Leaderboards

Standard TTL applies to the **entire Redis key** holding the ZSet:

```redis
ZADD leaderboard:daily 10 alice
EXPIRE leaderboard:daily 86400
ZINCRBY leaderboard:daily 5 alice
TTL leaderboard:daily
```

`ZINCRBY` updating a member in an existing ZSet normally **preserves the key's TTL**. There is no per-member TTL simply from calling `ZINCRBY`. When the key expires, all members and scores disappear; a later `ZINCRBY` can create a brand-new ZSet starting from score 0.

This matters for daily leaderboards:

- Use dated keys such as `lb:daily:2026-11-29`; clarify business time zone and retention period.
- If scores must be kept long-term, do not let TTL expiration destroy the source of truth.
- If a member is removed with `ZREM` while another worker still sends point events, a later `ZINCRBY` can recreate the member; enforce account-state checks/locks accordingly.
- If TTL expired and an old event is retried, the old leaderboard could be recreated unexpectedly without event-timestamp/period checks.

Similarly, `DEL leaderboard` deletes the entire ZSet. When `ZREM` removes the final member, the ZSet key ceases to exist. Timing and rebuild policies must follow **business semantics**, not merely Redis's auto-creation behavior.

## 12. Java Example with Lettuce

This example uses Lettuce against a test Redis at `localhost:6379`. It demonstrates creating a scoreboard, incrementing scores, and reading top rankings:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public final class LeaderboardDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:java:leaderboard";

            redis.del(key); // Delete demo key only in test environment
            redis.zadd(key, 10.0, "alice");
            redis.zadd(key, 7.0, "bob");

            Double newScore = redis.zincrby(key, 5.0, "alice");
            Double currentScore = redis.zscore(key, "alice");
            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 9);

            System.out.println("New score: " + newScore);     // 15.0
            System.out.println("Current: " + currentScore);   // 15.0
            for (ScoredValue<String> entry : top) {
                System.out.println(entry.getValue()
                        + ": " + entry.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Key notes:

1. `zincrby` sends one server-side increment command; there is no need for `zscore` then `zadd` to add points.
2. `zscore` is read-only. If the member does not exist, the client returns null per its API contract.
3. `zrevrangeWithScores` reads high-to-low rankings; the example selects at most 10 members to avoid loading the whole ZSet.
4. `Double` reflects the floating-point nature of scores; exact monetary/point values require explicit arithmetic rules.
5. This snippet **is not idempotent**: calling `zincrby` again for the same event increases the score again.

In Spring applications, `StringRedisTemplate.opsForZSet().incrementScore(key, member, delta)` provides the corresponding operation. Method names, return types, and null/exception handling depend on library version; verify the exact API in use before deploying to production.

### 12.1. Multiple Threads Incrementing Concurrently

Suppose 100 valid events each add `1` to the same member. If every event **actually sends one `ZINCRBY` command that succeeds once** and no other command alters the score, the final score increases by 100. No shared `synchronized` lock across Java instances is needed just to protect that addition: Redis performs the addition server-side.

However, if a consumer receives an event twice or the client retries after a timeout, the score can rise past 100. If an event is dropped, the score can fall short of 100. Testing "exactly-once per event" requires testing **event IDs and processing lifecycle**, not merely spawning many threads.

## 13. Designing Correctness Tests

### 13.1. Basic Test

In an isolated Redis environment:

```redis
DEL test:zincrby
ZINCRBY test:zincrby 5 alice
ZINCRBY test:zincrby 7 alice
ZINCRBY test:zincrby -3 alice
ZSCORE test:zincrby alice
ZCARD test:zincrby
```

Final state must have `alice = 9` and one member in the set. This tests sequential arithmetic, not concurrency.

### 13.2. Multi-Worker Test

1. Create the ZSet with `alice=0`.
2. Create 100 **distinct** tasks, each sending `ZINCRBY ... 1 alice`.
3. Ensure all 100 tasks are confirmed sent successfully once.
4. Read `ZSCORE`; expect 100.
5. Repeat with mixed positive and negative deltas, comparing against the expected sum computed in the application.

During testing, if a task times out with unknown execution status, **do not assume it never ran**. To test pure command atomicity, control exact dispatch counts; to test a real system, simulate timeouts/retries and verify deduplication.

### 13.3. Lost-Reply Test

A scenario more important than simply stopping Redis before sending:

1. Event ID `event-1001` is sent to Redis.
2. Redis executes the score increment successfully, but the client misses the response.
3. The client or message broker resends the **same event ID**.
4. Verify the system does not add points a second time when idempotency is implemented.

This test can run in an isolated environment using a network proxy or fault injection without disturbing production Redis. Verify both the score and the event marker after retry/recovery.

### 13.4. Fractional Score Test

For non-integer scores, assert within an appropriate tolerance in tests rather than expecting exact equality on arbitrary floating-point additions. If business rules require exact decimal math, change the representation and test in matching integer units.

## 14. Monitoring and Diagnosing Score Update Bugs

When an incorrect score is detected, determine whether the root cause is **lost update**, **duplicate event processing**, **dropped event**, **floating-point precision**, or **recovery/failover**.

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Result lower than sum of valid deltas | `ZSCORE`/`ZADD` lost update; dropped events; key reset | Inspect command traces and event lifecycle |
| Result higher than expected | Retried `ZINCRBY`, redelivered event, unstable event ID | Count unique event IDs, dedupe hits, retries |
| Member "disappeared" or score reset | `ZREM`, `DEL`, TTL, eviction, key recreation | Inspect TTL/write commands, memory policy |
| Unexpected trailing decimals | Floating-point rounding drift | Check serialization rules, deltas, precision |
| Rank changed despite nearly unchanged score | Another member changed score or ties exist | Read rank/top-K with scores, check timestamps |
| High latency on one scoreboard | Hot key, heavy read/write volume | Latency, QPS, Redis Cluster slot, payloads |
| Score changed after failover | Write not replicated/persisted as required | Replication, persistence, failover logs, source reconciliation |

Attach **event ID**, **member**, **delta**, **processing outcome**, and timestamp to logs/traces under appropriate data-protection policies. Never put individual event IDs into metric labels, as unbounded cardinality will overload metrics backends. Useful metrics include retry counts, duplicate-event counts, rule rejections, latency, and reconciliation drift against the source of truth.

Do not leave `MONITOR` running continuously on production Redis to inspect commands: it adds heavy overhead and exposes sensitive payloads. Prefer controlled tracing and metrics.

## 15. Practice Scenarios

### Scenario A — Two Concurrent Match Wins

`alice`'s score is 20. One worker adds 10 points, another adds 15 points. Both execute concurrently.

**Question:** Why is `ZINCRBY` sufficient to avoid losing an addition? What is the final score when both commands succeed once?

**Answer:** Because each command updates the score directly inside Redis with no competing read–write pair. The final score is `45`, regardless of which increment arrives first.

### Scenario B — One Event Sent Twice

A win event adding 5 points ran, but the reply was lost. The client retries the same `ZINCRBY leaderboard 5 alice`.

**Question:** Can it increment a second time? What needs to be added?

**Answer:** Yes. `ZINCRBY` is atomic, not idempotent. You need a stable event ID, a deduplication marker, and atomic check-and-update/reconciliation.

### Scenario C — Score Must Not Go Negative

`bob` has 3 points. A request subtracting 5 points arrives concurrently with a request adding 2 points.

**Question:** Does calling `ZSCORE`, checking, and then calling `ZINCRBY` guarantee non-negativity?

**Answer:** No. The value can change between the check and the update. Condition checking and writing must happen in the same atomic execution scope, with clear ordering and insufficient-balance rules.

### Scenario D — Monetary Point Accumulation

A system wants to track reward balances in units of 0.01, which can grow very large.

**Question:** Should it use double scores directly with 0.01 increments as an authoritative balance?

**Answer:** No. Binary floating point has rounding error; store smallest integer units within safe bounds and manage financial transactions in a durable source of truth with appropriate data types and guarantees.

### Scenario E — Updating Score and Member Status Together

A service wants to add points only if the account is `active` in a Hash, while also recording the event ID marker.

**Question:** Why is a standalone `ZINCRBY` insufficient?

**Answer:** It only increments the score in the ZSet; it neither checks the Hash nor records the event ID. Combine checks and updates in an atomic operation and follow Redis Cluster rules for the involved keys.

### Scenario F — Daily Leaderboard Reset

Each day uses a new leaderboard key. A late event from yesterday arrives after yesterday's key expired via TTL.

**Question:** What happens if a worker still calls `ZINCRBY oldKey delta member`?

**Answer:** Redis can recreate the old ZSet containing just that member, corrupting historical data. Validate event period/timestamps, TTL policies, and late-event handling before updating.

## 16. Pre-Production Checklist for ZINCRBY

- [ ] Distinguished `ZADD` writing **absolute values** from `ZINCRBY` **adding deltas**.
- [ ] Confirmed members are unique per ZSet and scores can be negative or fractional.
- [ ] Used `ZINCRBY` to prevent lost updates on independent increments to the same member.
- [ ] Avoided separate `ZSCORE` + `ZADD` for concurrent point additions.
- [ ] Decided behavior when a member does not exist; considered `ZADD XX INCR` if updating existing members only.
- [ ] Defined score bounds, state-transition rules, and atomic checks where required.
- [ ] Established stable event/request IDs to prevent double-counting on timeouts, retries, or message redeliveries.
- [ ] Accounted for TTL, eviction, failover, and idempotency marker retention windows.
- [ ] Evaluated double rounding drift, currency/point units, and exact integer bounds.
- [ ] Handled contention among score increments, member deletions, leaderboard resets, and rank queries.
- [ ] Bounded hot-key load, `O(log N)` latency, and same-hash-slot requirements for multi-key Redis Cluster usage.
- [ ] Tested concurrency, lost responses, duplicate events, and reconciliation against the source of truth.

**Key takeaway:** **`ZINCRBY` adjusts a member's score by a delta in one atomic Redis command**, so concurrent valid increments do not suffer lost updates as manual read–write loops do. Yet that addition can still execute **multiple times** if the same event is retried. For reliable scoreboards, pair `ZINCRBY` with event identifiers, server-side business checks, sound numeric precision choices, durable persistence, and reconciliation.
