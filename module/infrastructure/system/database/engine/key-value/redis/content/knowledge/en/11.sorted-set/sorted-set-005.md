# ZRANK, ZREVRANK, and Determining Position in Redis Sorted Set

## 1. Why Do We Need to Determine a Member's Position?

In Redis, **Sorted Set (ZSet)** stores unique elements (*members*), each attached to a numeric **score**. Redis maintains ordering by score, making this structure ideal for leaderboards, priority queues, chronological lists, ordinal percentile indices, or top-N datasets.

For example, a game system stores scores:

```text
Key: game:season:2026:leaderboard

member       score
alice        120
bob           90
carol        120
dave          75
```

A Java application can read `alice`'s score via `ZSCORE`. But when the UI asks "What place is Alice in?", we need the member's **position** in the Sorted Set order. Redis provides two direct commands:

- **`ZRANK key member`:** position in **ascending score** order.
- **`ZREVRANK key member`:** position in **descending score** order.

This lesson belongs to the **Sorted Set** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`, connecting key design, TTL, caching, transactions, Redis Cluster, and Java clients. After this lesson, you will know how to convert 0-based technical positions into business ranks, handle tied scores, display top-N, and avoid inconsistencies under concurrent updates.

### Objectives

1. Distinguish score, member, **rank**, and **reverse rank**.
2. Predict ordering when scores are equal, including member comparison rules.
3. Understand what commands return when the key/member does not exist or has the wrong data type.
4. Use `ZADD`, `ZSCORE`, `ZCARD`, `ZRANGE`, `ZRANK`, and `ZREVRANK` to build a leaderboard.
5. Distinguish unique positional rank from tied ranks on score ties.
6. Apply in Java with Lettuce, paying attention to atomicity, load limits, and scalability.

## 2. Sorted Set Structure: Score Is Not Rank

A Sorted Set holds `(member, score)` pairs. **Members are unique within a key**, while different members **can share the same score**. Calling `ZADD` for an existing member updates that member's score instead of adding a duplicate.

Example:

```redis
ZADD game:season:2026:leaderboard 120 alice 90 bob 120 carol 75 dave
```

Redis sorts ascending by **score**, and when multiple members have equal scores, sorts by **binary lexicographical order** of member bytes. Since `alice` comes before `carol` in byte comparison, the ascending order is:

| 0-based Index | Member | Score |
|---:|---|---:|
| 0 | `dave` | 75 |
| 1 | `bob` | 90 |
| 2 | `alice` | 120 |
| 3 | `carol` | 120 |

When reversing the entire set's order, Redis also reverses ties. The descending order is:

| 0-based Index | Member | Score |
|---:|---|---:|
| 0 | `carol` | 120 |
| 1 | `alice` | 120 |
| 2 | `bob` | 90 |
| 3 | `dave` | 75 |

**Position** here is the member's position in a **total ordering**, not merely its score. Even though `alice` and `carol` share the same score, each occupies a distinct position because Redis uses members to break ties.

### 2.1. Score, Position, and UI Rank

| Concept | Example `alice` | Explanation |
|---|---|---|
| Score | 120 | Numeric value stored alongside the member |
| `ZRANK` | 2 | Position in ascending score order, starting from 0 |
| `ZREVRANK` | 1 | Position in descending score order, starting from 0 |
| Descending UI position | 2 | `ZREVRANK + 1` |
| Tied rank (*competition rank*) | 1 | Shared rank for every member with score 120; must be computed separately |

A common mistake is thinking `ZREVRANK` automatically returns "first place = 1". In reality, **first place has reverse rank 0**. If a product displays 1-based ranks, the application must add 1 and only do so when the member exists.

## 3. Syntax and Return Values

### 3.1. ZRANK: Ascending Position

```text
ZRANK key member [WITHSCORE]
```

`ZRANK` returns an **integer** representing the member's index from lowest to highest score. The lowest-scoring member has rank `0`; the last member has rank `ZCARD(key) - 1` when the key is non-empty.

```redis
ZRANK game:season:2026:leaderboard dave
ZRANK game:season:2026:leaderboard bob
ZRANK game:season:2026:leaderboard alice
ZRANK game:season:2026:leaderboard carol
```

The results are `0`, `1`, `2`, `3`. If scores represent "completion time" where **lower is better**, `ZRANK` can be used directly to find who finished earliest in ascending order.

### 3.2. ZREVRANK: Descending Position

```text
ZREVRANK key member [WITHSCORE]
```

`ZREVRANK` returns the member's index when scanning the Sorted Set from **highest to lowest score**. With the same data:

```redis
ZREVRANK game:season:2026:leaderboard carol
ZREVRANK game:season:2026:leaderboard alice
ZREVRANK game:season:2026:leaderboard bob
ZREVRANK game:season:2026:leaderboard dave
```

The results are `0`, `1`, `2`, `3`. This is the standard choice when **higher score means better standing**.

**Do not confuse:** `REV` or `REVRANK` reverses the **entire ordering**, including member comparison on tied scores. It does not negate scores, nor does it preserve ascending name order within a tied group.

### 3.3. The WITHSCORE Option

Starting in **Redis 7.2**, `ZRANK` and `ZREVRANK` support `WITHSCORE` to return **both position and score** in one command:

```redis
ZRANK game:season:2026:leaderboard alice WITHSCORE
ZREVRANK game:season:2026:leaderboard alice WITHSCORE
```

Logically, the result is the pair `[rank, score]`; in the example, `[2, 120]` and `[1, 120]`, respectively. Exact wire representation (array, numeric type, score string, and Java type) depends on RESP2/RESP3 and the client, so use an API or parser that understands structured replies rather than splitting terminal text.

If your Redis server **does not support `WITHSCORE` yet**, the application can call `ZRANK`/`ZREVRANK` and `ZSCORE` separately. However, between the two commands, the score/rank may change if another client updates the set. When both results must come from the **same state**, upgrade to a supporting version or use a short Lua script/Redis Function on that key.

### 3.4. Complexity

Under Redis's data model, `ZRANK` and `ZREVRANK` have **O(log N)** time complexity, where `N` is the number of members in the Sorted Set. They locate position using the ordered internal structure without requiring `ZRANGE key 0 -1` followed by a scan in Java.

**O(log N)** does not imply constant latency regardless of environment. Response time still depends on network, CPU load, concurrent command volume, Redis Cluster topology, Java GC, and workload data sizes.

## 4. Non-Existent Member or Key: Null Differs from 0

Consider four cases:

| Redis State | `ZRANK key member` | `ZREVRANK key member` |
|---|---|---|
| Sorted Set contains the queried member | Non-negative integer | Non-negative integer |
| Sorted Set exists but **member is absent** | Null reply | Null reply |
| **Sorted Set key does not exist** | Null reply | Null reply |
| Key exists as String, List, Hash… | `WRONGTYPE` error | `WRONGTYPE` error |

Example:

```redis
ZRANK game:season:2026:leaderboard unknown-user
ZREVRANK game:season:2026:leaderboard unknown-user
ZRANK game:season:2026:missing alice
ZREVRANK game:season:2026:missing alice
```

All four replies are **null**, not `0`. A `0` means the member is at the front of the command's ordering. Redis does not use `-1` as a special missing code in these two commands; if a Java wrapper uses `-1` as a sentinel, that is an **application-specific convention**.

If you need to know whether "the key is missing" vs. "the key exists but the member is missing", you can run:

```redis
TYPE game:season:2026:leaderboard
EXISTS game:season:2026:leaderboard
ZCARD game:season:2026:leaderboard
ZSCORE game:season:2026:leaderboard unknown-user
```

Keep in mind:

- `TYPE` reports `zset` or `none`, or another type.
- `EXISTS` checks only the **key**, not the member.
- `ZCARD` returns `0` if the Sorted Set key does not exist, so it does not prove an empty ZSet is stored.
- `ZSCORE` returns null when either the member or key is missing, matching the rank commands in this regard.
- Separate commands may observe **different moments in time**; Redis does not treat this sequence of reads as an atomic snapshot.

Redis normally deletes the Sorted Set key when the last element is removed, so do not design business state around an "empty but existing zset key" via regular commands. If you need a marker for "leaderboard created with no players yet", use a separate metadata key or the primary database.

## 5. Reading Directly with redis-cli

For reproducible results, use the exercise-only namespace `lab:rank:`:

```bash
redis-cli DEL lab:rank:board
redis-cli ZADD lab:rank:board 120 alice 90 bob 120 carol 75 dave

redis-cli ZRANK lab:rank:board dave
redis-cli ZRANK lab:rank:board alice
redis-cli ZREVRANK lab:rank:board carol
redis-cli ZREVRANK lab:rank:board alice
redis-cli ZRANK lab:rank:board missing

redis-cli ZCARD lab:rank:board
redis-cli ZSCORE lab:rank:board alice
```

Expected results:

| Command | Result | Explanation |
|---|---|---|
| `ZRANK ... dave` | `0` | Lowest score |
| `ZRANK ... alice` | `2` | After dave and bob in ascending order |
| `ZREVRANK ... carol` | `0` | Highest score and after alice in ascending tie order |
| `ZREVRANK ... alice` | `1` | Second in descending member order |
| `ZRANK ... missing` | `(nil)` | Member does not exist |
| `ZCARD ...` | `4` | Four members |
| `ZSCORE ... alice` | score `120` | Score value, **not position** |

The `--no-raw` flag helps show reply types clearly when debugging in `redis-cli`:

```bash
redis-cli --no-raw ZRANK lab:rank:board alice
redis-cli --no-raw ZRANK lab:rank:board missing
```

Do not rely on whitespace or parentheses in CLI text output to infer data types when integrating via a client: RESP distinguishes Integer, Null, and Aggregate types.

## 6. Converting 0-Based Rank to 1-Based Display Rank

Suppose **higher score is better**. UI requirement: "What rank is Alice?"

\[
\text{displayPosition} =
\begin{cases}
\text{ZREVRANK}(key, member) + 1,&\text{if member exists}\\
\text{unranked},&\text{if null is returned}
\end{cases}
\]

For example, `ZREVRANK lab:rank:board alice` returns `1`, so the UI shows **position 2**. `ZREVRANK lab:rank:board missing` returns null, so the UI shows "Unranked", **not** "rank 1".

If **lower score is better**, such as race finish times in milliseconds, use:

\[
\text{displayPosition} = \text{ZRANK}(key, member) + 1
\]

for existing members. Display rank always depends on the **business rule for better/worse scores**; do not assume every ZSet uses `ZREVRANK`.

### 6.1. Defining Rank Semantics Clearly in Responses

An API might define:

```json
{
  "userId": "alice",
  "score": 120,
  "position": 2,
  "rankBasis": "score-desc-member-desc",
  "rankKind": "ordinal"
}
```

Specifying `rankKind: "ordinal"` indicates each member has **a unique position**, even on tied scores. Clear conventions prevent the frontend, database, and Java backend from interpreting two equal-score users as two first-place winners when Redis actually assigns distinct positions.

## 7. Equal Scores: What Is the Tie-Breaker Rule?

In a Redis Sorted Set, order when scores are equal is the **binary lexicographical order of members**:

- **Ascending** (`ZRANK`): the member with smaller byte values comes first.
- **Descending** (`ZREVRANK`): binary lexicographical order is reversed.

Example:

```redis
ZADD lab:rank:tie 100 user:a 100 user:b 100 user:c
ZRANGE lab:rank:tie 0 -1 WITHSCORES
ZRANGE lab:rank:tie 0 -1 REV WITHSCORES
```

With the same score 100:

```text
Ascending:  user:a, user:b, user:c
Descending: user:c, user:b, user:a
```

This comparison rule does not follow human languages or locale rules. Uppercase, lowercase, Vietnamese diacritics, and Unicode/UTF-8 bytes can sort differently from user expectations. Therefore:

1. Use **stable member IDs** rather than display names so ranks do not shift when a user renames themselves.
2. Standardize member serialization across services; do not let service A write one Unicode normalization form while service B reads another.
3. If ties must break by achievement time or a business priority rule, **do not rely implicitly** on user ID byte order.

### 7.1. Redis Rank Does Not Mean Shared Tied Ranks

In sports or scoreboards, when two players share 120 points, the product may want both at **rank 1**, and the next player at 90 points at **rank 3**. This is *competition ranking* (1, 1, 3), different from the 1, 2, 3, 4 sequence produced by `ZREVRANK + 1`.

With `alice=120`, `carol=120`, `bob=90`, `dave=75`:

| Member | Score | Ordinal Position via ZREVRANK + 1 | Competition Rank |
|---|---:|---:|---:|
| carol | 120 | 1 | 1 |
| alice | 120 | 2 | 1 |
| bob | 90 | 3 | 3 |
| dave | 75 | 4 | 4 |

Do not call `ZREVRANK` and merely "merge display ranks" by guessing from ordinal rank; if the product needs **shared ranks**, use a different calculation.

### 7.2. Computing Competition Rank from the Count of Higher Scores

When **higher score is better**, the formula is:

\[
\operatorname{competitionRank}(m)
= 1 + \#\{x: score(x) > score(m)\}
\]

In Redis, given `alice`'s score of 120:

```redis
ZCOUNT lab:rank:board (120 +inf
```

`(120` means **exclusive lower bound 120**; `+inf` is positive infinity. The result is the number of members with score **strictly greater than 120**, which is `0`, so both alice and carol get competition rank `1`.

For bob with score 90:

```redis
ZCOUNT lab:rank:board (90 +inf
```

The result is `2` because alice and carol scored higher than bob; bob gets competition rank `3`.

To apply this to any member:

1. Call `ZSCORE key member` to get the score, or check whether the member exists.
2. Count higher-scoring members with `ZCOUNT key (score +inf`.
3. Add 1 to obtain the business rank.

**Race condition note:** two separate calls `ZSCORE` and `ZCOUNT` can observe different states if clients are updating the board. When both reads must reflect the same point in time, use a short script on that Redis key or design a snapshot read.

### 7.3. Competition Rank, Dense Rank, and Ordinal Rank

Three common ranking styles:

| Style | Scores 120, 120, 90, 75 | Interpretation |
|---|---|---|
| **Ordinal / unique position** | 1, 2, 3, 4 | Breaks ties by member; matches `ZREVRANK + 1` |
| **Competition** | 1, 1, 3, 4 | Tied scores share a rank, next rank has a gap |
| **Dense** | 1, 1, 2, 3 | Tied scores share a rank, next rank has no gap |

Redis `ZRANK`/`ZREVRANK` return **ordinal position**, not dense rank directly. Computing dense rank requires knowing the number of **distinct score values** higher than the current score; Redis ZSet has no built-in `ZDENSERANK` command. You can maintain an auxiliary data structure or aggregate per workload, carefully keeping it synchronized when scores update or members are removed.

## 8. How ZRANK, ZREVRANK, ZRANGE, and ZCARD Work Together

| Need | Command | Important Note |
|---|---|---|
| Get a member's ascending position | `ZRANK key member` | 0-based, lowest first |
| Get a member's descending position | `ZREVRANK key member` | 0-based, highest first |
| Get a member's score | `ZSCORE key member` | Not rank |
| Count total members | `ZCARD key` | Returns 0 if key is absent |
| Get lowest group | `ZRANGE key 0 9 WITHSCORES` | Ranks 0 to 9 ascending |
| Get top 10 highest scores | `ZRANGE key 0 9 REV WITHSCORES` | Unified syntax since Redis 6.2 |
| Get members ranked 11 to 20 by high score | `ZRANGE key 10 19 REV WITHSCORES` | Indices remain 0-based |
| Count members with score higher than s | `ZCOUNT key (s +inf` | Exclusive lower bound; useful for competition rank |
| Count members with score lower than s | `ZCOUNT key -inf (s` | Used when smaller score is better |

### 8.1. Relating Both Positions When Data Does Not Change

Given `N = ZCARD(key)`, if the member exists and the set **does not change**:

\[
\operatorname{ZRANK}(m)
+ \operatorname{ZREVRANK}(m) = N - 1
\]

Or:

\[
\operatorname{ZREVRANK}(m) = N - 1 - \operatorname{ZRANK}(m)
\]

For instance, with `N = 4`, alice has `ZRANK = 2`, so `ZREVRANK = 4 - 1 - 2 = 1`.

This identity holds only for a **single fixed Sorted Set state**. If Java calls `ZCARD`, another client executes `ZADD` or `ZREM`, and then Java calls `ZRANK`, the formula may no longer hold because the two commands observed different states. Since `ZREVRANK` exists, prefer calling it **directly** rather than deriving it across multiple requests.

### 8.2. Getting Top-N

```bash
redis-cli ZRANGE lab:rank:board 0 2 REV WITHSCORES
```

With the four-player dataset, the logical output is:

```text
carol 120
alice 120
bob    90
```

`ZRANGE` returns a **list of members** (and scores if requested), without an explicit rank field per member. When displaying page 0–2, the application can assign display positions 1, 2, 3 sequentially. For a second page starting at offset `10`, display positions start at `11`. Still, that is ordinal rank; if tied ranks are required, compute them separately.

Legacy commands `ZREVRANGE` and `ZRANGEBYSCORE` still appear in older codebases, while from Redis 6.2 onward `ZRANGE` with `REV` and `BYSCORE` unifies many cases. On older servers, verify supported features for that release.

### 8.3. Getting Neighbors Around a User

For example, a user wants to see "two players immediately above and below me":

1. Call `ZREVRANK key alice` → position 1.
2. Compute bounds `start = max(0, rank - 2)`, `stop = rank + 2`.
3. Call `ZRANGE key start stop REV WITHSCORES`.
4. Convert indices to 1-based for display.

For small datasets, this is simple. However, **two separate commands** can race if scores update in between. If strict consistency of the neighbor window matters, use a short Lua script/Redis Function to fetch the rank and window in one execution, or explicitly treat the view as near-real-time.

## 9. How Do Ranks Change When Scores Change?

`ZADD` can update an existing member's score. `ZINCRBY` adds to the current score. Whenever a score changes, ordering updates inside the Sorted Set and ranks can shift even without adding or deleting members.

Suppose bob currently has 90 points, below alice/carol:

```redis
ZREVRANK lab:rank:board bob
ZADD lab:rank:board 150 bob
ZREVRANK lab:rank:board bob
ZSCORE lab:rank:board bob
```

Before the update, bob's reverse rank is `2` (display position 3). After reaching 150, bob moves to first place with reverse rank `0`; the new score is 150. **Other members' ranks** can also change even though their own scores stayed fixed.

With `ZINCRBY`:

```redis
ZINCRBY lab:rank:board 10 alice
ZREVRANK lab:rank:board alice
```

Since alice rises from 120 to 130, given bob 150, alice 130, carol 120, dave 75: alice's reverse rank becomes 1.

**Conclusion:** rank is a **derived property of the entire set** at query time, not a static field stored per player. If you cache ranks per user, plan invalidation carefully because another player's score update can invalidate this user's cached rank.

### 9.1. When Members Are Added or Removed

```redis
ZADD lab:rank:board 200 erin
ZREM lab:rank:board dave
ZCARD lab:rank:board
```

Adding a high-scoring player shifts descending ranks behind them down by one; deleting a member shifts others up. `ZREM` on a missing member returns 0; `ZREVRANK` for a deleted member returns null. When a ZSet has no members left, Redis removes the key; handle null accordingly.

## 10. Race Conditions and Atomicity of Rank Reads

Each `ZRANK`/`ZREVRANK` command executes atomically against the key's state when processed on the server. However, a sequence of multiple commands does not automatically form a snapshot:

```text
Time            Client A                         Client B
t1              ZREVRANK board alice -> 1
t2                                               ZADD board 300 zed
t3              ZCARD board -> 5
t4              Displays rank=1, N=5
```

By time t3, alice may have shifted from reverse rank 1 to 2, while A still holds the stale rank. This is not a Redis bug; the two observations occurred at two different times.

### 10.1. Choosing Handling by Requirement Level

| Requirement | Reasonable Approach |
|---|---|
| Near-real-time leaderboard where a few milliseconds of drift is fine | Separate commands, accepting changing results |
| Need **rank + score together** | `ZREVRANK key member WITHSCORE` if server supports it |
| Need **rank + neighbor window** on the same snapshot | Short script calling `ZREVRANK` and `ZRANGE REV` in one execution |
| Need historical results at a specific point in time | Create snapshots or versioned/period leaderboards |
| Need conditional score changes | Atomic commands, scripts, or optimistic transactions with idempotency |

### 10.2. Lua Example Reading Rank and Neighbor Window

This script returns a status code, 0-based rank, and the surrounding member/score list. It operates on **a single key**, which works in Redis Cluster since the key belongs to one primary:

```lua
-- KEYS[1] = Sorted Set key
-- ARGV[1] = target member
-- ARGV[2] = radius on each side, bounded from 0 to 10
local radius = tonumber(ARGV[2])
if not radius or radius < 0 or radius > 10 or radius % 1 ~= 0 then
    return redis.error_reply('invalid radius')
end

local rank = redis.call('ZREVRANK', KEYS[1], ARGV[1])
if rank == false then
    return {0}  -- Member absent; application result code
end

local startIndex = math.max(0, rank - radius)
local stopIndex = rank + radius
local members = redis.call(
    'ZRANGE', KEYS[1], startIndex, stopIndex, 'REV', 'WITHSCORES'
)

return {1, rank, members}
```

In Lua, `rank = 0` is **truthy**, so check specifically for the null reply represented in Redis Lua as `false`; never write `if not rank` out of habit from other languages and mistake 0 for absent. Returning `{0}` is an **application script convention**, not a native `ZREVRANK` reply.

Although the script does not write, it still occupies the Redis execution thread while running. Cap `radius <= 10` to avoid huge responses and never run full-ZSet scanning scripts on a loaded production server.

### 10.3. Consistent Competition Rank

When shared tie ranks are needed, combine `ZSCORE` and `ZCOUNT` in a single read script:

```lua
local score = redis.call('ZSCORE', KEYS[1], ARGV[1])
if score == false then
    return false
end
local higher = redis.call('ZCOUNT', KEYS[1], '(' .. score, '+inf')
return higher + 1
```

The script reads the score and counts higher-scoring members against **one consistent server state**, avoiding the gap between two requests. This pattern assumes ordinary finite scores whose `ZSCORE` string can serve as a bound; if infinite scores or special formats are allowed, test and handle them separately. If dense rank is required, this approach does **not** compute dense rank.

## 11. Using Sorted Set for Different Use Cases

### 11.1. Score-Based Leaderboard

```text
Key: leaderboard:{season-2026}:global
Member: stable userId
Score: cumulative points
Order: descending -> ZREVRANK
```

Design decisions to settle: how ties are displayed, whether scores can go negative, real-time vs. periodic updates, post-season key expiration, and authorization on score updates.

### 11.2. Time-Based Race Standings

```text
Key: race:2026-11-29:finish-time
Member: runnerId
Score: finish time in milliseconds
Order: ascending -> ZRANK
```

Lower time is better. If two runners finish in the exact same millisecond, Redis breaks ties by member, **not automatically** by who crossed the line first. If true finish order requires sub-millisecond timestamps or photo-finish data, store extra fields and implement explicit tie-breaking.

### 11.3. Priority or Deadline-Based Job Schedule

```text
Key: queue:due:jobs
Member: jobId
Score: deadline in epoch milliseconds
Order: ascending -> ZRANK / ZRANGE by score
```

`ZRANK` tells you where a job currently sits by deadline, but **is not a claim/ACK command** and does not replace durable queue semantics. When multiple workers process jobs, design atomic claiming, retries, timeouts, and idempotency. To fetch due jobs, querying by **score** is usually more relevant than rank alone.

## 12. Java Lettuce: Reading Rank with Proper Types and Null Handling

With Lettuce and `RedisCommands<String, String>`, the core methods are:

```java
Long lowToHigh = redis.zrank("lab:rank:board", "alice");
Long highToLow = redis.zrevrank("lab:rank:board", "alice");
Double score = redis.zscore("lab:rank:board", "alice");
Long total = redis.zcard("lab:rank:board");
```

Typically `zrank` and `zrevrank` return `Long` or `null`, so **never unbox to `long` before checking null**. `zscore` returns `Double` or null; keep in mind scores are floating-point values, not ranks.

### 12.1. Complete Runnable Java Example

This example assumes a compatible Lettuce dependency and Redis running at `127.0.0.1:6379`:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;
import io.lettuce.core.ScoredValue;

public class SortedSetRankDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:rank:board";

            redis.del(key);  // Delete lab data only!
            redis.zadd(key, 120.0, "alice");
            redis.zadd(key, 90.0, "bob");
            redis.zadd(key, 120.0, "carol");
            redis.zadd(key, 75.0, "dave");

            Long rank = redis.zrevrank(key, "alice");
            if (rank == null) {
                System.out.println("Alice is not on the leaderboard yet");
            } else {
                System.out.println("Alice position: " + (rank + 1L));
            }

            Long unknownRank = redis.zrank(key, "missing");
            System.out.println(unknownRank == null); // true

            Double aliceScore = redis.zscore(key, "alice");
            System.out.println(aliceScore); // 120.0

            List<ScoredValue<String>> top =
                    redis.zrevrangeWithScores(key, 0, 2);
            for (int i = 0; i < top.size(); i++) {
                ScoredValue<String> item = top.get(i);
                System.out.printf(
                    "Top %d: %s - %.1f%n",
                    i + 1, item.getValue(), item.getScore()
                );
            }
        } finally {
            client.shutdown();
        }
    }
}
```

With the inserted data, the top three in descending score order are carol, alice, bob. Client APIs like `zrevrangeWithScores` read top-N without manually parsing raw RESP; verify exact method names and return types against your project's Lettuce version.

### 12.2. Be Careful Turning Null into a Number

**Wrong:**

```java
long rank = redis.zrevrank(key, member); // NPE if Redis returns nil
return rank + 1;
```

**Better:**

```java
Long rank = redis.zrevrank(key, member);
return rank == null ? null : rank + 1L;
```

The second snippet uses `null` to signify "no position"; an external API may use a clearer representation such as `OptionalLong`, `RankResult(found, position, score)`, or HTTP 404 depending on requirements. Never collapse **Redis timeout/WRONGTYPE/ACL errors** into "unranked": those are infrastructure/schema failures, not missing members.

### 12.3. Score, Codec, and Precision

Redis Sorted Set stores scores as 64-bit floating-point numbers. Integers within **±2^53** can be represented exactly as scores; beyond that range, consecutive integers are not always distinguishable.

If using millisecond timestamps, verify range and clock synchronization across services; if using currency or data requiring exact decimals, do not assume `double` scores satisfy the requirement. For scores originating from Java APIs, reject NaN, validate bounds, and standardize normalization.

Do not store double quantities and compare them with arbitrary equality in the application. Redis orders by the stored score; rounding errors before sending can cause two members that ought to differ to tie or swap positions.

## 13. Designing Large Leaderboards: Cost, Hot Keys, and Redis Cluster

With millions of members, `ZRANK`/`ZREVRANK` is the right choice to look up one player's position: **O(log N)** complexity, instead of fetching the whole ZSet and scanning linearly in Java. Still, a large and heavily accessed leaderboard can become a **big key** or **hot key**.

### 13.1. Do Not Download the Whole Board Just to Find a Position

**Avoid:**

```redis
ZRANGE leaderboard:global 0 -1 REV WITHSCORES
```

With millions of members, a huge response drives up Redis CPU/network, client buffers, Java heap usage, and latency for other commands.

**Prefer:**

- Get one user's position with `ZREVRANK key userId`.
- Get top-N with `ZRANGE key 0 N-1 REV WITHSCORES`, keeping N bounded.
- Get a user's neighbor window by querying rank then `ZRANGE` over a small slice.
- Use `ZCARD` when you actually need total member count; do not load everything to count.
- Track response payload sizes and request rates per key; consider short-lived caching of top-N if staleness tolerance allows.

### 13.2. One Sorted Set Resides on One Hash Slot

Redis Cluster distributes **keys**, not individual elements of **one Sorted Set** across multiple primaries. All operations on a leaderboard key hit the single primary owning that key's hash slot. Adding cluster nodes does not automatically split one giant global leaderboard.

If distribution is needed, create leaderboards per region, tenant, season, or game mode:

```text
leaderboard:{season2026}:region:vn
leaderboard:{season2026}:region:sg
leaderboard:{season2026}:region:us
```

**Design warning:** the keys above share the same hash tag `{season2026}`, so they still land in the **same slot**. If the goal is to spread load across primaries, choose the hash tag to match your partitioning unit, such as:

```text
leaderboard:{season2026-vn}:global
leaderboard:{season2026-sg}:global
leaderboard:{season2026-us}:global
```

Partitioning by region makes per-region rank easy, whereas **global rank cannot be fetched via `ZREVRANK` on one shard**. Getting a global rank then requires aggregation or maintaining another index, along with synchronization and consistency costs. Do not split keys if the problem strictly requires a single instant global leaderboard without an alternative design.

### 13.3. Top-N and Pagination Under Concurrent Updates

Suppose the UI loads page 1 via `ZRANGE key 0 9 REV`, then page 2 via `ZRANGE key 10 19 REV`. If a player's score jumps sharply between requests, positions shift and members can be **duplicated or skipped** across pages.

This is an inherent limitation of **offset pagination on a dynamically ordered set**, not unique to Redis. If a stable experience is required, you can:

- Freeze leaderboard snapshots per round or version.
- Include an updated-at timestamp in the response and document eventual consistency.
- Use a score-and-member cursor with proper tie-break logic, not score alone when ties occur.
- Restrict deep pagination; monitor latency on large window queries.

Never assume `ZSCAN` returns entries in score order: `ZSCAN` is for cursor-based iteration, not rank pagination.

## 14. TTL and Leaderboard Lifecycle

Redis TTL normally applies at the **Sorted Set key level**, not individually per member. Example:

```redis
EXPIRE lab:rank:board 3600
TTL lab:rank:board
ZREVRANK lab:rank:board alice
```

When the TTL expires, the key is deleted and `ZREVRANK` returns null for every member. A normal `ZADD` updating a member **does not clear an existing TTL** on the key; however, if the key already expired before `ZADD` runs, Redis creates a new key that does not inherit the lost TTL.

For seasonal leaderboards:

1. Name keys with explicit versions/seasons, e.g. `leaderboard:season:2026`.
2. Define when **writes stop** and the board is finalized.
3. If post-season auditing or reconciliation is needed, avoid short TTLs that discard source data.
4. Choose persistence, backup/restore, and Redis replica strategy according to RPO/RTO.
5. Maintain a rebuild pipeline from a reliable event/score store if Redis is only a derived index.

**Rank does not guarantee data durability.** Redis returns ranks reflecting current in-memory state, which can change or be lost after failures if persistence/replication does not meet requirements.

## 15. Common Pitfalls When Using ZRANK and ZREVRANK

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Top scorer displays as "rank 0" | Using 0-based rank directly | Add 1 after checking non-null |
| Unranked user displays as "rank 1" | Coercing null to 0 then adding 1 | Distinguish missing from rank 0 |
| Two equal-score users show different positions | Redis breaks ties by member bytes | Define ordinal/competition/dense rank per business rules |
| Ties sort unexpectedly by upper/lowercase | Byte lexicographical order, not locale | Use stable member IDs; explicit tie-breakers |
| Score changed yet cached rank stayed stale | Other users' `ZADD` updates also affect this user's rank | Invalidate or TTL-bound rank cache; verify freshness SLO |
| `ZRANK` returns null though user exists in DB | Redis key not written, TTL expired, or user removed with `ZREM` | Inspect source data, key, and TTL |
| `WRONGTYPE` | Key holds String/Hash/List instead of Sorted Set | Inspect `TYPE`, namespace, and serializer |
| `ZCARD - 1 - ZRANK` gives wrong result | Set changed between commands | Call `ZREVRANK` directly or use a snapshot |
| `WITHSCORE` rejected | Redis version does not support option | Check Redis version; call `ZSCORE` separately or use a script |
| Paginated results duplicate/skip users | Offset pagination while board changes | Use snapshots or stable cursors |
| One leaderboard key overloads a primary | Big/hot key in Redis Cluster | Limit top-N, cache, measure load; partition when needed |
| Strange ranking on huge scores | Double score loses precision on large integers | Bound score range and normalize inputs |

### 15.1. Diagnostic Commands in the Lab

```bash
redis-cli TYPE lab:rank:board
redis-cli ZCARD lab:rank:board
redis-cli ZSCORE lab:rank:board alice
redis-cli ZRANK lab:rank:board alice
redis-cli ZREVRANK lab:rank:board alice
redis-cli ZRANGE lab:rank:board 0 9 REV WITHSCORES
redis-cli MEMORY USAGE lab:rank:board
redis-cli TTL lab:rank:board
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`INFO commandstats` and `SLOWLOG` reveal per-command costs and slow commands, yet a hot key receiving huge volumes of fast `ZREVRANK` calls may never appear in `SLOWLOG`. Combine them with Java/API metrics, Redis CPU, network, memory, p95/p99 latency, and load distribution across primaries.

## 16. Worked Practice Exercises

### Exercise 1 — Compute Ranks in Both Directions

Run:

```redis
DEL lab:rank:exercise
ZADD lab:rank:exercise 70 anna 100 binh 100 chi 50 dung
ZRANGE lab:rank:exercise 0 -1 WITHSCORES
ZRANGE lab:rank:exercise 0 -1 REV WITHSCORES
ZRANK lab:rank:exercise binh
ZREVRANK lab:rank:exercise binh
```

**Task:** make a table of score, ascending rank, descending rank, and 1-based display position for all four players.

**Answer:** ascending order is dung(50), anna(70), binh(100), chi(100); descending order is chi(100), binh(100), anna(70), dung(50). Thus binh has `ZRANK = 2`, `ZREVRANK = 1`, and descending UI position `2`.

### Exercise 2 — Distinguish Position 0 from Null

```redis
ZRANK lab:rank:exercise dung
ZRANK lab:rank:exercise nobody
ZREVRANK lab:rank:exercise chi
ZREVRANK lab:rank:exercise nobody
```

**Answer:** dung has ascending rank 0; chi has descending rank 0; nobody returns null in both directions. In Java, use `Long` rather than unboxing to `long` before checking null.

### Exercise 3 — Tied Scores and Competition Rank

With Exercise 1's table, compute competition rank when **higher score is better**:

```redis
ZCOUNT lab:rank:exercise (100 +inf
ZCOUNT lab:rank:exercise (70 +inf
ZCOUNT lab:rank:exercise (50 +inf
```

**Answer:** binh and chi tie for rank 1; anna is rank 3; dung is rank 4. Dense ranks are 1, 1, 2, 3. Explain why `ZREVRANK` for binh differs from chi despite having the same score.

### Exercise 4 — Updating Score and Position

```redis
ZADD lab:rank:exercise 130 anna
ZREVRANK lab:rank:exercise anna
ZREVRANK lab:rank:exercise chi
ZCARD lab:rank:exercise
```

**Answer:** anna becomes first place (reverse rank 0), chi has reverse rank 1, and total members stay 4 because `ZADD` updated an existing member. Why did chi's rank change even though chi's score stayed 100?

### Exercise 5 — Displaying Top 3 and User Neighbor Window

Get the top 3 after anna reaches 130 with:

```redis
ZRANGE lab:rank:exercise 0 2 REV WITHSCORES
```

Then find binh's position using `ZREVRANK` and fetch a slice around binh's position. State the risk if someone else is added or changes score between the two commands. When consistency is required, adapt the script in Section 10.2.

### Exercise 6 — Designing a Leaderboard REST API in Java

Design a response containing `userId`, `score`, `position`, `rankKind`, and updated timestamp. Requirements:

1. Unranked members have status "unranked", **not** position 1.
2. Include a flag selecting higher-is-better or lower-is-better scoring.
3. Return at most 20 entries per page; do not fetch the entire ZSet.
4. Specify how to handle Redis timeouts and invalid user IDs.
5. If the product requires shared ranks on ties, how does the calculation change?

**Guided answer:** use `ZRANK`/`ZREVRANK` per scoring rule, adding 1 when non-null; bounded `ZRANGE`; competition rank via `ZSCORE` + `ZCOUNT` or an atomic read script; separate Redis errors from missing members.

## 17. Knowledge Check

1. What direction do `ZRANK` and `ZREVRANK` sort in?
2. Why does the top-ranked member under `ZREVRANK` return 0 instead of 1?
3. If two members share the same score, how does Redis decide who comes first?
4. Does `ZREVRANK` return the same number for two tied members? If not, why?
5. When a member or Sorted Set key does not exist, what do both rank commands return?
6. What happens if you call `ZRANK` on a key of type Hash?
7. Which Redis version introduced the `WITHSCORE` option for rank commands?
8. Why can calling `ZRANK` and `ZSCORE` separately observe an inconsistent state?
9. What is the mathematical relationship between `ZRANK`, `ZREVRANK`, and `ZCARD` on an unchanging set?
10. When higher score is better, which command computes ordinal position?
11. When lower completion time is better, should you pick `ZRANK` or `ZREVRANK`?
12. How does competition rank differ from ordinal rank and dense rank?
13. Why is `ZCOUNT key (score +inf` useful for competition rank?
14. Why does a massive Sorted Set key not automatically spread across multiple Redis Cluster primaries?
15. Why can offset pagination duplicate or skip members while scores are being updated?
16. Describe how Java handles a null rank without throwing a `NullPointerException`.
17. What numeric type stores scores, and why must precision limits be considered?
18. When should you use a snapshot or a Lua script instead of multiple separate read commands?

## 18. Summary

| Need | Command / Formula | Key Note |
|---|---|---|
| Position with **lowest score first** | `ZRANK key member` | 0-based integer |
| Position with **highest score first** | `ZREVRANK key member` | 0-based integer |
| 1-based display rank | `rank + 1` | Add only when rank is non-null |
| Fetch both rank and score (Redis 7.2+) | `ZRANK/ZREVRANK ... WITHSCORE` | Check client/RESP and server version |
| Absent member or key | Null reply | Never equate null with rank 0 |
| Total member count | `ZCARD key` | Do not download whole ZSet |
| Top-N highest | `ZRANGE key 0 N-1 REV WITHSCORES` | Bound N |
| **Competition** tied rank | `1 + ZCOUNT key (score +inf` | Higher score better; snapshot if multi-command |
| Neighboring positions | `ZREVRANK` + `ZRANGE REV` | Can drift between two reads |
| Update score | `ZADD`/`ZINCRBY` | Other members' ranks can shift too |

**Final rule:** `ZRANK` and `ZREVRANK` return **a member's position in the ordering maintained by Redis**, not the score or a business-defined tied rank. Pick the right sort direction, distinguish null from 0, understand byte-level tie-breaking, and control concurrent mutations between reads. For large leaderboards, prefer direct position lookups and fetch only needed slices to keep latency and memory within limits.

### Redis References

- [ZRANK](https://redis.io/docs/latest/commands/zrank/) — ascending order and the `WITHSCORE` option.
- [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/) — descending order and missing member behavior.
- [ZRANGE](https://redis.io/docs/latest/commands/zrange/) — ordered range reads, `REV`, and `WITHSCORES`.
- [ZADD](https://redis.io/docs/latest/commands/zadd/) and [ZINCRBY](https://redis.io/docs/latest/commands/zincrby/) — updating scores.
- [ZSCORE](https://redis.io/docs/latest/commands/zscore/), [ZCARD](https://redis.io/docs/latest/commands/zcard/), and [ZCOUNT](https://redis.io/docs/latest/commands/zcount/) — scores, total cardinality, and score-range counts.
- [Redis Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — Sorted Set data model and use cases.
