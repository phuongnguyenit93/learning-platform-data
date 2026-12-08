# Leaderboards, Task Schedulers, and Time Windows with Redis Sorted Set

Redis **Sorted Set** (also called ZSET) stores **unique members**, each paired with a floating-point **score**. Redis maintains order by score, making Sorted Set well suited for three very common use cases:

1. **Leaderboards:** score is a player's points or performance metric.
2. **Task schedulers:** score is the earliest timestamp when a task is allowed to execute.
3. **Sliding time windows:** score is an event timestamp for counting or purging events outside the window of interest.

The exact same data structure can serve very different queries. What makes a design right is **score semantics**, **member uniqueness**, **tie-breaking rules**, memory bounds, and how multiple workers update data concurrently.

This lesson belongs to the **Sorted Set** chapter in the Redis module, connecting knowledge of String/Hash/Set/List/Streams, TTL, key design, caching, transactions, replication, clustering, Java clients, and performance diagnostics. Examples use standalone Redis OSS for illustration; when moving to Redis Cluster, account for hash-slot scope per key and multi-key operations.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Explain members, scores, ranks, score ranges, and sorting rules in Redis Sorted Set.
- Build leaderboards using `ZADD`, `ZINCRBY`, `ZRANGE`, `ZREVRANK`, and `ZSCORE`.
- Design a task scheduler using timestamps and distinguish **due** from **lowest score**.
- Explain the risks when multiple workers pop tasks concurrently and how to combine check-and-claim into an atomic operation.
- Maintain sliding time window data with `ZADD`, `ZREMRANGEBYSCORE`, `ZCOUNT`, or `ZCARD`.
- Distinguish element count limits, key-level TTL, and per-member retention.
- Estimate O(log N) cost, response sizes, RAM pressure, and Redis Cluster constraints.
- Choose among Sorted Set, Set, List, Streams, or another database based on business requirements.

## 2. Core Model: Unique Members and Ordered Scores

A Sorted Set looks like:

```text
Key: leaderboard:weekly:shop42

Member       Score
------------------
alice         100
bob           160
linh          160
mai            90
an            120
```

**Member** is a unique identifier within a Sorted Set. Calling `ZADD` again with the same member normally **updates the existing score** without creating a duplicate record. Score is a comparable number stored as a double-precision float.

Ordering rules:

- By default Redis sorts **scores from low to high**.
- On tied scores, Redis uses **byte-level lexicographical order of the member**, not insertion time.
- Reversed order serves high-score-first leaderboards.
- **Rank starts at 0**; rank 0 in descending order means first place.

```mermaid
flowchart LR
    Input["ZADD member + score"] --> Zset["Sorted Set<br/>unique member / ordered score"]
    Zset --> Rank["Leaderboard<br/>rank by score"]
    Zset --> Schedule["Scheduler<br/>due time in score"]
    Zset --> Window["Time window<br/>filter by timestamp"]
```

An important point is that Sorted Set **has no schema for scores**. Redis does not know whether a number represents points, a Unix timestamp, or job priority; the application defines meaning and units.

### 2.1. Foundational Commands and Meanings

| Command | Effect | Result Scope |
| --- | --- | --- |
| `ZADD key score member` | Add member or update score | Count of newly added members |
| `ZINCRBY key increment member` | Add to score; create member if absent | New score |
| `ZSCORE key member` | Get one member's score | Score or nil |
| `ZRANGE key 0 9 REV WITHSCORES` | Get top 10 highest-scoring members | Members with scores |
| `ZRANK key member` | Rank in ascending score order | 0-based rank or nil |
| `ZREVRANK key member` | Rank in descending score order | 0-based rank or nil |
| `ZCARD key` | Count members | An integer |
| `ZCOUNT key min max` | Count members with scores in range | An integer |
| `ZREM key member` | Delete member | Count of removed members |
| `ZREMRANGEBYSCORE key min max` | Delete members within score range | Count of removed members |
| `ZPOPMIN key [count]` | Pop lowest-scoring members | Members and scores |
| `ZSCAN key cursor` | Incrementally scan members and scores | Cursor and member-score pairs |

The `ZRANGE ... REV` and `ZRANGE ... BYSCORE` syntax used here applies to Redis 6.2 and newer. Older versions have commands like `ZREVRANGE` or `ZRANGEBYSCORE`, so verify your actual server version before copying commands.

## 3. First Use Case: Leaderboards

### 3.1. Creating a Scoreboard and Reading Top N

On a dedicated practice Redis instance:

```bash
redis-cli ZADD demo:zset:leaderboard 100 alice 160 bob 160 linh 90 mai 120 an
redis-cli ZCARD demo:zset:leaderboard
redis-cli ZRANGE demo:zset:leaderboard 0 4 REV WITHSCORES
```

Assuming a fresh key, `ZADD` returns `5` and `ZCARD` is `5`. High-to-low order is:

```text
1. linh    160
2. bob     160
3. an      120
4. alice   100
5. mai      90
```

Notice `linh` and `bob` share the same score. In Redis's **ascending** order, `bob` precedes `linh` lexicographically; with `REV`, the tied pair flips to `linh` before `bob`. If the product requires true tied ranks, pure Redis ranks do not assign the same position to two equal-score members.

### 3.2. Updating Scores

```bash
redis-cli ZINCRBY demo:zset:leaderboard 70 alice
redis-cli ZSCORE demo:zset:leaderboard alice
redis-cli ZREVRANK demo:zset:leaderboard alice
redis-cli ZRANGE demo:zset:leaderboard 0 2 REV WITHSCORES
```

Since `alice` started at 100, after `ZINCRBY ... 70` her score becomes `170` and Alice takes first place (rank `0`). `ZINCRBY` updates the score in **one atomic command**, safer than calling `ZSCORE`, adding in the client, and calling `ZADD` across multiple clients.

`ZADD` can also directly set a recalculated authoritative score:

```bash
redis-cli ZADD demo:zset:leaderboard 175 alice
redis-cli ZSCORE demo:zset:leaderboard alice
```

If the member already exists, `ZADD` updates the score and **returns 0 by default** because no new member was added. Use `CH` when you want the count of members added **or score-changed**; `NX`, `XX`, `GT`, and `LT` control update conditions on supporting Redis versions.

### 3.3. Finding a Player's Position and Reading a Rank Slice

```bash
redis-cli ZREVRANK demo:zset:leaderboard bob
redis-cli ZRANK demo:zset:leaderboard bob
redis-cli ZSCORE demo:zset:leaderboard bob
redis-cli ZRANGE demo:zset:leaderboard 1 3 REV WITHSCORES
```

- `ZREVRANK`: 0-based position in **descending** score order.
- `ZRANK`: **ascending** position.
- `ZSCORE`: score value, or nil if absent.
- `ZRANGE ... REV WITHSCORES`: fetches a rank slice with scores.

For 1-based UI display, compute `displayRank = redisRank + 1`. For tied scores, define and implement an explicit **business ranking rule** (e.g., competition rank, dense rank, or explicit tie-breaker) rather than assuming raw Redis rank matches every prize rule.

### 3.4. Naming Keys by Period

A weekly leaderboard can use keys such as:

```text
leaderboard:weekly:2026-W48:shop42
leaderboard:weekly:2026-W49:shop42
leaderboard:monthly:2026-11:shop42
```

Each key represents **one period**, making it easy to freeze past periods without deleting live scores. Querying the current week's top players hits that period's key directly.

You can set a **key-level TTL** to auto-purge expired boards:

```bash
redis-cli EXPIRE demo:zset:leaderboard 604800
redis-cli TTL demo:zset:leaderboard
```

`EXPIRE` does not remove low-scoring members individually; it expires the entire key. Never set TTL equal to the period end time if users still need to view results after the period closes.

## 4. Common Pitfalls in Leaderboard Design

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Storing scores in a plain Set | Cannot sort by score | Use Sorted Set |
| Using `ZADD` instead of `ZINCRBY` for concurrent additions | Overwrites or lost updates via read–compute–write | Use `ZINCRBY` or atomic transaction/script |
| Treating `ZADD` returning 0 as failure | Misinterprets score updates | Default return counts **new** members only |
| Assuming tied members get equal Redis ranks | UI awards prizes incorrectly | Define tie-breaking/tied ranks in application |
| One key across all seasons | Old and new boards mix | Key per period with rollover workflow |
| `ZRANGE 0 -1` on a million-user board | Huge response, heavy RAM/network cost | Read only top N or needed rank slice |
| Using mutable display names as members | Loss of stable identity | Use immutable user IDs as members |
| Repeated floating-point additions for scores | Floating-point drift when exactness required | Use integer units (smallest unit) where suitable |
| Relying on Redis alone for legally binding results | Risk of data loss on failure/persistence gaps | Persist events/authoritative scores durably and support rebuilds |

### 4.1. Neighbor Rankings Around a Player

Given a player's rank `r`, fetch their surroundings via:

```text
ZRANGE leaderboard max(0, r-2) r+2 REV WITHSCORES
```

This formula is an **application-level calculation**, not literal Redis syntax. Convert `r` into two valid integer bounds before sending. Ranks can shift between `ZREVRANK` and `ZRANGE` if another player updates their score, so "around me" across two independent commands is not an atomic snapshot.

## 5. Second Use Case: Task Scheduler with Sorted Set

In a scheduler, **scores are no longer reward points**. Each member is a task ID, and the score is the **earliest execution time** (*due time*), typically a Unix timestamp in **milliseconds**.

```text
Key: sched:email:pending

member       score (Unix ms)      meaning
--------------------------------------------------------
task-101     1893456000000        due first
task-102     1893456060000        due 60 seconds later
task-103     1893456120000        due 120 seconds later
```

These timestamps merely illustrate a future schedule; real jobs must use business-specified clocks and timestamps. The **milliseconds** convention must match across Java, Redis, and every worker; confusing seconds with milliseconds causes jobs to fire wildly early or late.

### 5.1. Adding and Inspecting Scheduled Tasks

```bash
redis-cli ZADD demo:sched:pending 1893456000000 task-101
redis-cli ZADD demo:sched:pending 1893456060000 task-102
redis-cli ZADD demo:sched:pending 1893456120000 task-103

redis-cli ZRANGE demo:sched:pending 0 2 WITHSCORES
redis-cli ZSCORE demo:sched:pending task-102
redis-cli ZCARD demo:sched:pending
```

`ZRANGE 0 2 WITHSCORES` returns tasks in **ascending** score order, so earliest-due tasks appear first. Calling `ZADD` again for the same member **reschedules the task** instead of creating a duplicate, so explicitly decide whether rescheduling is allowed.

You can use `ZADD NX` to avoid overwriting an already scheduled task, or `ZADD XX` to update only existing ones; real update conditions must also consider pending/in-flight job states.

### 5.2. Fetching Only Due Tasks

Suppose the current timestamp passed into a worker is `1893456060000` milliseconds. Read up to 10 tasks whose due time does not exceed this timestamp:

```bash
redis-cli ZRANGE demo:sched:pending -inf 1893456060000 BYSCORE LIMIT 0 10 WITHSCORES
```

On the sample data, this returns `task-101` and `task-102`, **excluding** `task-103` which is still in the future. In `BYSCORE` mode, the two arguments after the key are **score bounds**, not rank indices. `-inf` means no lower bound; `LIMIT 0 10` caps returned members.

In production workers, the cutoff must be the **current time** from the application or a trusted clock source, not a hardcoded timestamp.

### 5.3. Why Not Just Call `ZPOPMIN` and Execute Immediately?

`ZPOPMIN` pops the lowest-scoring member **without checking whether score ≤ now**:

```bash
# Illustrates behavior on a lab key; this deletes the popped member.
redis-cli ZPOPMIN demo:sched:pending 1
```

If the earliest task is due **tomorrow**, `ZPOPMIN` still pops it immediately. Likewise, `BZPOPMIN` waits until the Sorted Set is non-empty and then pops the smallest element; it is **not** a timer waiting until the timestamp in the score arrives.

Therefore, "is there any task in the Set?" differs from "is there a task **due** to run?". A scheduler must verify due time before claiming.

## 6. Multiple Workers: Separate Read and Delete Causes Duplicate Execution

Wrong pattern:

```text
Worker A: ZRANGE pending -inf now BYSCORE LIMIT 0 1 -> task-101
Worker B: ZRANGE pending -inf now BYSCORE LIMIT 0 1 -> task-101
Worker A: ZREM pending task-101
Worker B: ZREM pending task-101
Worker A: calls email API
Worker B: calls email API
```

Each single Redis command is atomic at the command level, yet **read-then-delete** is not atomic across two separate requests. Worker B can read the task before A deletes it and then act on stale state.

An **atomic claim** must locate a due task and mark it claimed by the worker **within one Redis transaction/script**.

```mermaid
flowchart TD
    Pending["Sorted Set pending<br/>score = due timestamp"] --> Check["Find smallest task with due ≤ now"]
    Check --> Found{"Any task due?"}
    Found -->|"No"| Sleep["Sleep briefly / wake on new work"]
    Found -->|"Yes"| Claim["Atomic claim in Redis"]
    Claim --> Run["Worker executes business logic"]
    Run --> Result{"Succeeded?"}
    Result -->|"Yes"| Ack["ACK / complete job"]
    Result -->|"Error"| Retry["Schedule retry per policy"]
```

### 6.1. Illustrative Lua Script for Due-Time Claiming

This script uses **two Sorted Sets**:

- `KEYS[1]`: pending, score = due timestamp.
- `KEYS[2]`: processing, score = lease expiration time.
- `ARGV[1]`: current time in milliseconds.
- `ARGV[2]`: lease duration in milliseconds.

```lua
local now = tonumber(ARGV[1])
local leaseMs = tonumber(ARGV[2])

if not now or not leaseMs or leaseMs < 1 then
    return redis.error_reply("invalid now or lease")
end

local due = redis.call(
    "ZRANGE", KEYS[1], "-inf", now, "BYSCORE", "LIMIT", 0, 1
)

if #due == 0 then
    return nil
end

local taskId = due[1]
redis.call("ZREM", KEYS[1], taskId)
redis.call("ZADD", KEYS[2], now + leaseMs, taskId)
return taskId
```

Redis executes the script as an atomic unit, so two workers cannot claim `task-101` from pending **on the same claim attempt**. `processing` records that the task was taken and carries a deadline for retry recovery.

**This is a learning model, not a complete production job system.** You still need:

- **ACK on completion**: delete/mark the task finished only if the rightful worker/claim attempt holds ownership.
- **Reclaim on lease expiration**: move abandoned tasks back to pending or to a dead-letter queue based on retry count.
- **Ownership token / attempt ID / fencing**: prevent a slow worker whose lease expired from deleting a newer worker's claim.
- **Business idempotency**: if a worker sends an email and crashes before ACKing, a retry can resend; Redis does not guarantee external exactly-once effects.
- **Durable payload**: store task details in a Hash/String/DB; the ZSet member is only the task ID.
- **Monitoring**: pending/processing depth, overdue task age, retry counts, failures, and clock skew alerts.

If requirements call for queues with ACKs, consumer groups, redelivery, and delivery tracking, **Redis Streams** or a dedicated message broker is usually better than building a full scheduler solely on ZSETs.

### 6.2. Co-Locating Keys in Redis Cluster

A script touching both `pending` and `processing` must access keys in the **same hash slot** on Redis Cluster:

```text
sched:{email}:pending
sched:{email}:processing
sched:{email}:payload:task-101
```

The `{email}` hash tag maps related keys to the same slot. Never put **every job in the entire system** under one hash tag if that overloads a single primary. To scale out, tag by tenant, logical shard, or job class, and run workers across those partitions.

### 6.3. Keep Scripts Short Inside Redis

The script in Section 6 claims **one task** with a few Redis calls, keeping it brief. Never run long tasks, heavy loops, or external network calls inside Lua; slow scripts block other clients on that node.

To raise throughput, claim small batches while still bounding script duration, leases, memory, and concurrent worker count.

## 7. Timestamp Scores: Units, Precision, and Clocks

Sorted Set scores are stored by Redis as **IEEE 754 doubles**. Integers within double's exact representable range (magnitude up to roughly `2^53`) stay exact. Modern Unix millisecond timestamps are well below this ceiling.

Standardize **one unit everywhere**, usually milliseconds:

```text
Java System.currentTimeMillis()  -> milliseconds
Redis Sorted Set score           -> milliseconds
Window duration                  -> milliseconds
Lease duration                   -> milliseconds
```

Never mix second scores with millisecond cutoffs. Avoid accumulating floating-point offsets for event ordering when integer timestamps suffice. Where exact ordering is required among events sharing the same millisecond, use unique member IDs and explicit tie-breaking rules.

**Clock skew** is another risk: if workers have unsynchronized clocks, one worker may deem a task due while another does not. For critical schedules, synchronize clocks or use an agreed single clock source; do not assume Redis provides hard real-time millisecond scheduling.

Tasks can also be delayed by polling intervals, network latency, overloaded workers, failovers, recovery, and upstream processing time. Scores store **target deadlines**, not OS real-time interrupts.

## 8. Third Use Case: Sliding Time Windows

A **sliding time window** retains events within the most recent interval, such as a user's requests over the last 60 seconds. Use Sorted Set with:

- **Member:** **unique** request ID or event ID.
- **Score:** event timestamp in milliseconds.

Example:

```text
Key: requests:user:42

member            score
-------------------------------
req-101           1893456001000
req-102           1893456010000
req-103           1893456020000
req-104           1893456060000
```

Suppose the read time is `1893456060000` and the window is `60000ms`, making the lower bound `1893456000000`. Events with scores **below the lower bound** must be removed; an event right on the boundary can be retained if policy defines the window as **[now-window, now]**.

### 8.1. Adding Events and Pruning Old Data

In Redis lab:

```bash
redis-cli ZADD demo:window:requests:user42 1893456001000 req-101
redis-cli ZADD demo:window:requests:user42 1893456010000 req-102
redis-cli ZADD demo:window:requests:user42 1893456020000 req-103

redis-cli ZADD demo:window:requests:user42 1893456060000 req-104
redis-cli ZREMRANGEBYSCORE demo:window:requests:user42 -inf '(1893456000000'
redis-cli ZCOUNT demo:window:requests:user42 1893456000000 1893456060000
```

In Redis range syntax, `(1893456000000` means **exclusive upper bound**: it removes elements with scores **strictly less than 1893456000000**. In this example, all four events fall inside the kept window, so `ZCOUNT` returns `4`.

To observe pruning, add an older element and prune again:

```bash
redis-cli ZADD demo:window:requests:user42 1893455990000 req-old
redis-cli ZREMRANGEBYSCORE demo:window:requests:user42 -inf '(1893456000000'
redis-cli ZSCORE demo:window:requests:user42 req-old
redis-cli ZCARD demo:window:requests:user42
```

`ZREMRANGEBYSCORE` removes `req-old`; `ZSCORE` then returns nil; `ZCARD` returns `4` assuming no other writes.

### 8.2. Counting in a Range vs. Fetching All Events

```bash
redis-cli ZCOUNT demo:window:requests:user42 1893456000000 1893456060000
redis-cli ZRANGE demo:window:requests:user42 1893456000000 1893456060000 BYSCORE WITHSCORES
```

- `ZCOUNT` returns **only the count**, without sending every member.
- `ZRANGE ... BYSCORE` returns members in the window, useful when event details are genuinely needed.
- `ZCARD` returns total members in the key, which equals the in-window count only if pruning and source timestamps are strictly maintained.

**Never download all event IDs on every request just to count them**; under high throughput, saving network bytes and temporary Java objects matters.

### 8.3. Key TTL Does Not Replace Pruning Old Members

```bash
redis-cli PEXPIRE demo:window:requests:user42 60000
```

`PEXPIRE` sets a TTL on the **whole key**. When the key expires, every member vanishes at once. It does not selectively expire members older than 60 seconds while the key stays active.

Maintaining a sliding window requires two distinct mechanisms:

1. **Score pruning:** `ZREMRANGEBYSCORE` deletes events that fell out of the window.
2. **Key TTL:** lets Redis clean up the entire key once a user goes idle, preventing abandoned keys.

Normally, refresh the key TTL whenever adding a new event so active keys do not disappear prematurely. Also define policies for late-arriving client timestamps, clock skew, and out-of-order requests.

## 9. Sliding-Window Rate Limiter: Check and Add Must Be Atomic

Suppose an application enforces **3 requests per 60 seconds** per user. Wrong pattern under two concurrent workers:

```text
Worker A: ZREMRANGEBYSCORE -> ZCARD = 2
Worker B: ZREMRANGEBYSCORE -> ZCARD = 2
Worker A: ZADD new request
Worker B: ZADD new request
Result: 4 requests accepted, exceeding limit 3
```

Reason: **check count then write** across separate commands creates a race condition. In Redis, use Lua or Redis Functions to wrap all steps into **one atomic operation**.

### 9.1. Illustrative Lua Script for an Exact Count-Based Window Limiter

This script takes:

- `KEYS[1]`: Sorted Set key for one user.
- `ARGV[1]`: current timestamp (milliseconds) from an agreed clock source.
- `ARGV[2]`: window length (milliseconds).
- `ARGV[3]`: request limit within the window.
- `ARGV[4]`: unique request ID within the tracked interval.

```lua
local key = KEYS[1]
local now = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])
local maxCount = tonumber(ARGV[3])
local requestId = ARGV[4]

if not now or not windowMs or windowMs < 1
   or not maxCount or maxCount < 1 or requestId == "" then
    return redis.error_reply("invalid limiter arguments")
end

local cutoff = now - windowMs

-- Delete only events with score < cutoff.
redis.call("ZREMRANGEBYSCORE", key, "-inf", "(" .. cutoff)

local current = redis.call("ZCARD", key)

-- If requestId is already in the window, do not count it again.
if redis.call("ZSCORE", key, requestId) then
    return {1, current}
end

if current >= maxCount then
    return {0, current}
end

local added = redis.call("ZADD", key, "NX", now, requestId)
redis.call("PEXPIRE", key, windowMs)

return {1, current + added}
```

Return tuple `{allowed, count}`:

- `allowed = 1`: request accepted.
- `allowed = 0`: request exceeded limit, not added to the Set.
- `count`: number of members retained after checking or adding.

With `maxCount = 3`, three requests with distinct IDs are accepted; a fourth request within the window is rejected until an earlier entry expires out.

**Scope of guarantee:** the script prevents races on **one Redis primary** and one key. It does not by itself provide global accuracy when rate limiting spans multiple keys/regions, suffers clock skew, or loses state after failures. Production systems typically add rejection/retry headers, duplicate request ID policies, monotonic/trusted clocks, replication/failover handling, tiered quotas, and fail-open/fail-closed behavior when Redis is unavailable.

### 9.2. Member Uniqueness Is Critical

If you use the timestamp as the **member**:

```text
ZADD requests:user:42 1893456060000 1893456060000
```

Two requests arriving in the same millisecond share the same member, so the second write **does not increase cardinality**. That is a dangerous bug for a rate limiter.

Members must have unique identifiers, such as a UUID `requestId` or a code with a unique component. Put the timestamp in the **score**, not as the unique member. Conversely, if a client reuses an old request ID for genuinely different business requests, the limiter may undercount; input uniqueness must be guaranteed.

## 10. Leaderboards and Time Windows in Java with Lettuce

Minimal Java 17 example using Lettuce `lettuce-core` and local Redis:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;

public class SortedSetLeaderboardExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:zset:java:leaderboard";

            redis.zadd(key, 100, "alice");
            redis.zadd(key, 160, "bob");
            redis.zadd(key, 120, "linh");

            // Atomic score increment.
            Double newScore = redis.zincrby(key, 20, "alice");

            // Read top 3 in descending score order.
            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 2);

            System.out.println("Alice score = " + newScore);
            for (ScoredValue<String> item : top) {
                System.out.println(item.getValue() + ": " + item.getScore());
            }

            // Bob's 0-based rank in descending score order.
            Long bobRank = redis.zrevrank(key, "bob");
            System.out.println("Bob rank = " + bobRank);
        } finally {
            client.shutdown();
        }
    }
}
```

In some clients/versions, rank and range APIs have different names or return types; verify against the library used in your project. On the Redis side, the fundamentals remain unchanged: **unique members, ordered scores, 0-based ranks, and command-level atomic increments**.

When Java drives a scheduler or rate limiter, pass timestamps in **one unambiguous unit**, pass keys via `KEYS` in Lua, and pass non-key arguments via `ARGV`. Never interpolate unvalidated user IDs directly into Lua source strings. In Redis Cluster, all keys touched by a script must share the same hash slot, including processing/retry keys when multiple keys are used.

## 11. Algorithmic and Memory Cost

Let `N` be the number of members in the Sorted Set, and `M` be the number of members returned or removed depending on the command.

| Command | Typical Complexity | Use Case |
| --- | --- | --- |
| `ZADD` | O(log N) per member | Update score or schedule |
| `ZINCRBY` | O(log N) | Increment leaderboard score |
| `ZSCORE` | O(1) | Look up member's score/due time |
| `ZCARD` | O(1) | Count members |
| `ZRANK` / `ZREVRANK` | O(log N) | Find position |
| `ZRANGE` by rank/score | O(log N + M) in typical cases | Fetch top N, due tasks, in-window events |
| `ZCOUNT` | O(log N) | Count within score range |
| `ZREM` | O(M log N) for M requested members | Delete tasks/events |
| `ZREMRANGEBYSCORE` | O(log N + M) | Prune old events or score ranges |
| `ZPOPMIN` | O(log N × M) for M popped members | Pop lowest-scoring elements |

Actual cost also depends on **member byte length**, internal encoding, RAM pressure, network bandwidth, client contention, and persistence/replication overhead. A query returning 1 million members strains network and Java heap even if range lookup itself is fast.

### 11.1. Element Count Limits Do Not Equal Absolute RAM Bounds

In leaderboards, members may be long IDs; in sliding windows, event counts can surge when users send bursts of requests. For example, 10,000 users × 1,000 retained events per window equals **10 million members**, before overhead.

Therefore:

- Store only **short, stable IDs** and essential metadata; keep large payloads elsewhere by design.
- For time windows, prune expired members frequently and apply key TTLs for idle cleanup.
- For leaderboards, retain only active periods and periods needed for lookup.
- For schedulers, monitor pending/in-flight backlog and retry counts to prevent unbounded growth.
- Avoid `ZRANGE 0 -1` or full-set queries on hot paths.

### 11.2. Observation Commands

```bash
redis-cli TYPE demo:zset:leaderboard
redis-cli ZCARD demo:zset:leaderboard
redis-cli MEMORY USAGE demo:zset:leaderboard
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` records Redis server execution time only, excluding network round-trips and application processing. When evaluating a scheduler, also measure **lag from due time to worker start**, and for a rate limiter measure allow/reject ratios.

## 12. Sorted Set in Redis Cluster and Replication

One Sorted Set key belongs to **one hash slot** and is served by the primary owning that slot. Three consequences follow:

1. **Single-key** operations such as `ZADD leaderboard`, `ZRANGE leaderboard`, or `ZCOUNT requests:user:42` are routed to the right node by a cluster-aware client.
2. Scripts or transactions touching **multiple keys** (e.g., `sched:{email}:pending` and `sched:{email}:processing`) must satisfy the **same hash slot** constraint.
3. One giant shared leaderboard can become a **hot key**. Adding replicas does not turn writes to that key into parallel writes across primaries.

Across multiple tenants or product groups, shard keys by scope:

```text
leaderboard:weekly:{shop42}
leaderboard:weekly:{shop99}

sched:{tenant42}:pending
sched:{tenant42}:processing

requests:{user42}:window
requests:{user99}:window
```

Hash tags should be applied only to **keys that truly need to be accessed together**. Using the same tag `{global}` for every user forces all keys onto one slot and destroys horizontal scaling.

Standard Redis replication is asynchronous; a replica can return stale reads right after a `ZADD` on the primary. Leaderboards may tolerate slight lag depending on product needs; schedulers and rate limiters must carefully route reads/writes to the primary and plan for failover risks.

## 13. Choosing the Right Data Structure per Requirement

| Problem | Sorted Set | Other Structures Worth Considering |
| --- | --- | --- |
| Top N highest scores, player ranks | **Great fit** | SQL/materialized ranking for complex multi-filter queries |
| Task schedule by due timestamp | **Fits as a time-ordered index** | Streams/broker for delivery, ACK, and retries |
| Exact sliding-window event count in one key | **Fits**, paired with atomic Lua | Fixed-window counter when approximate accuracy is acceptable |
| Check whether a user belongs to a group | Works but overkill | Set + `SISMEMBER` is simpler |
| Keep latest 20 items in arrival order | Works with ordered scores | List + `LPUSH/LTRIM` is usually simpler |
| Need consumer groups, ACK, ID replay | Not built in | **Redis Streams** |
| Long-term data retention for auditing | Only one component, not sufficient | Durable source database, backups, and audit logs |
| Purge data by timestamp | **Fits** with `ZREMRANGEBYSCORE` | Stream retention or time-series database |

**One Sorted Set holds only one score per member.** If score stores **points**, you cannot simultaneously use that same score as a timestamp to age out entries. If you need a sliding-window leaderboard, typically you must store **timestamped score events** in a separate structure and maintain a derived aggregate board that adds/subtracts events as they enter and leave the window.

## 14. Common Implementation Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking `ZADD` returning `0` failed | Member already existed, score updated | Understand default return value; check `ZSCORE` or use `CH` |
| Two equal-score players have different ranks | Member byte tie-breaker, not business tie-ranking | Define UI prize/tie-ranking rules separately |
| Scheduler runs tomorrow's job right away | Called `ZPOPMIN` without checking `due <= now` | Filter by score cutoff and claim atomically |
| Two workers run the same task | Read and delete in two separate commands | Atomic Lua/transaction claim plus lease/ownership |
| Task disappears if worker crashes after claim | Removed from pending with no recovery | In-flight state, retry, ACK, idempotency; consider Streams |
| Deadlines off by 1000x | Mixed Unix seconds and milliseconds | Standardize units and validate values in tests |
| Using timestamp as rate-limiter member | Same-millisecond requests overwrite each other | Member must be a unique request ID |
| Setting `EXPIRE` thinking individual events expire | TTL applies to the whole key | Prune by score + TTL to clean up idle keys |
| Separate sliding-window check and `ZADD` | Concurrent requests exceed limit | Atomic server-side script in Redis |
| Calling `ZCARD` without pruning old items | Counts events outside the window | Prune by score or use `ZCOUNT` with bounds |
| Treating `ZRANGE` offset pagination as a snapshot | Ranks shift between reads | Use snapshots/versioning as needed |
| Updating scores via read–compute–write | Concurrent updates lose increments | Use `ZINCRBY` |
| One leaderboard across all tenants | Hot key / hot slot | Partition by tenant/period where business allows |
| Treating ZSET scheduler as an exactly-once queue | No built-in ACK/ownership/recovery | Design retries/idempotency or use a dedicated tool |
| Oversized `ZRANGE` responses | Fetching all members | Cap top N/batches and monitor RAM/network |

## 15. Comprehensive Practice Exercises

### Exercise A — Leaderboard

Create a new lab key and run:

```bash
redis-cli ZADD demo:exercise:rank 50 u1 100 u2 75 u3
redis-cli ZINCRBY demo:exercise:rank 30 u1
redis-cli ZRANGE demo:exercise:rank 0 2 REV WITHSCORES
redis-cli ZREVRANK demo:exercise:rank u1
```

**Answer:** after incrementing, `u1 = 80`; descending order is `u2:100`, `u1:80`, `u3:75`. `ZREVRANK ... u1` returns `1` (2nd place on display).

### Exercise B — Scheduler

Given:

```text
job-A due = 1000
job-B due = 2000
job-C due = 3000
current  = 2200
```

**Question:** Which jobs are due? Can you run `ZPOPMIN 3` to claim all due jobs?

**Answer:** Jobs A and B are due because score ≤ 2200; C is not due yet. `ZPOPMIN 3` would also pop C since the Set has three members, so it cannot be used to claim only due tasks. Filter by score and claim atomically.

### Exercise C — Time Window

Given a 60,000ms window, now = 200,000ms, and events with scores 139,999, 140,000, 160,000, 200,000.

**Answer:** if keeping the interval **[140,000, 200,000]**, event 139,999 is purged; the remaining three events stay in the window. The prune command uses an **exclusive** upper bound `(140000` to delete only scores strictly below 140,000.

### Exercise D — Concurrent Rate Limiting

Two requests arrive right when the window event count equals `limit - 1`. If both separately call `ZCARD` and then `ZADD`, what happens?

**Answer:** Both can observe room left and both add their entry, exceeding the limit. Combine **prune old → count → check limit → write** inside an atomic Lua/script/Redis Function.

### Exercise E — Which Structure Fits?

An application wants to show the top 10 highest-scoring players, process background jobs with ACK, and query event history over the last 1 minute.

**Answer:** Sorted Set for the leaderboard; Streams or an ACK/retry-capable queue/broker for jobs; timestamped Sorted Set for the event window. When combining structures, define the primary source of truth and synchronization policy to avoid state drift.

## 16. Implementation and Observability Checklist

Before shipping any of the three patterns in a Java application:

1. **Score definition:** points, Unix ms, or something else? Are units and precision standardized?
2. **Member definition:** user ID, task ID, or request ID; is it stable and unique?
3. **Sort direction:** ascending/descending; 0-based rank; how are ties handled?
4. **Query bounds:** only top N, due batches, or needed time ranges; avoid loading giant ZSETs whole.
5. **Atomicity:** are concurrent read–check–write sequences grouped atomically where needed?
6. **Data lifecycle:** score pruning, key-level TTL, periodic retention, or job retries.
7. **Resilience:** do you have a source of truth, AOF/RDB, backups, idempotency, and Redis unavailability policies?
8. **Redis Cluster:** single-key or multi-key operations? If a script uses multiple keys, do they share a hash slot?
9. **Performance:** measure cardinality, `MEMORY USAGE`, commandstats, CPU, p95/p99 latency, scheduler lag, and cache/rate-limit counters.
10. **Business edge cases:** clock skew, ties, late-arriving events, failover, duplicate requests, and retries after timeouts—are all handled?

## 17. Key Takeaways

- **Sorted Set = unique member + ordered score.** Score order and tie-breaking rules must be understood before use.
- **Leaderboards** use scores for points; `ZINCRBY` increments atomically, `ZRANGE ... REV` reads top entries, and `ZREVRANK` returns 0-based position.
- **Schedulers** use scores for due timestamps; `ZPOPMIN` does not wait until due time. Filter `score <= now`, claim atomically, and add retries/leases/ACK and idempotency.
- **Time windows** use scores for timestamps and unique IDs for members; `ZREMRANGEBYSCORE` prunes old events and `ZCOUNT` counts within ranges. TTL expires **the entire key**, not individual members.
- **Multiple separate Redis commands are not atomic together.** For rate limiting, prune–count–check–add must run in a single script or equivalent atomic mechanism.
- **Sorted Set does not solve every requirement.** Streams fits delivery/ACK better, and durable datastores are necessary for auditing and rebuildability.
- **Operational cost** depends on member count, response sizes, load distribution, and hash slots. Never let one huge key or slow script bottleneck Redis.

When score semantics and member lifecycles are chosen well, Sorted Set provides an effective foundation for leaderboards, time-based scheduling, and recent-event windows. In multi-client or multi-shard applications, design concurrency, durability, TTL, and performance monitoring from day one.
