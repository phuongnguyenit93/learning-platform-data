# Unique Elements, Scores, and Sort Order in Redis Sorted Set

## 1. What Problem Does Sorted Set Solve?

Redis is a key–value data system with String, Hash, Set, List, Sorted Set, and Streams types, used for caching, counters, leaderboards, event processing, and data with TTL. In problems that require both **no duplicate elements** and **querying in a specific order**, the **Sorted Set** type (also called `ZSET`) is often suitable.

For example, a game leaderboard may have multiple players with 100 points, but each player should have only **one current score record**. A scheduling system may have multiple jobs with the same execution time, but each job ID should not appear multiple times in the same pending list. If you use a List, the application must manage duplicates and find positions by scanning; if you use a plain Set, Redis does not maintain an order by score.

Sorted Set combines two properties:

1. **Unique members:** each member value appears at most once in a Sorted Set.
2. **Each member has an attached score:** Redis uses the score to sort, favoring smaller scores first; when scores are equal, Redis has a member comparison rule to decide the order.

After this lesson, learners can explain how Redis decides order, update the score for an existing member, read by rank or score range, distinguish score from rank, and apply Sorted Set to leaderboards, time indexes, or Java applications.

## 2. Data Model: One Key, Many Scored Members

Imagine a Sorted Set named `ranking:week:01`:

```text
Redis key: ranking:week:01     Data type: zset

Member       Score
---------------------
an            120
binh          300
chi           180
dung          180
```

When reading in the default ascending order:

```text
Position (rank)  Member       Score
     0           an           120
     1           chi          180
     2           dung         180
     3           binh         300
```

`chi` and `dung` both have 180 points. Redis still returns them in a deterministic order by comparing members, rather than storing them in insertion order.

Distinguish these concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Key** | Name of the entire Sorted Set in Redis. | `ranking:week:01` |
| **Member** | Unique identifier value inside a Sorted Set key. | `chi` |
| **Score** | Floating-point number attached to a member, used for sorting. | `180` |
| **Rank** | Position when members are sorted; starts at `0`. | `chi` has rank 1 in ascending order. |

One Redis instance can hold many Sorted Set keys. Member uniqueness is evaluated **within each key**, not across the whole server. Therefore, the same member `an` can have different scores in `ranking:week:01` and `ranking:week:02`.

A member value is essentially a byte string, which can be an ID, a name, or binary content. In real applications, prefer using a stable ID like `user:42` rather than a mutable display name.

## 3. Hands-On: Creating and Reading a Sorted Set

On a test Redis instance, use a key with the prefix `lab:`:

```redis
ZADD lab:rank:basic 120 an 300 binh 180 chi 180 dung
TYPE lab:rank:basic
ZCARD lab:rank:basic
ZRANGE lab:rank:basic 0 -1 WITHSCORES
```

`ZADD` takes one or more `score member` pairs. The first command returns `4` if none of the four members existed beforehand; `TYPE` returns `zset`, and `ZCARD` returns `4`. `ZRANGE 0 -1 WITHSCORES` returns all members in **ascending** score order, along with their scores. One way to present the result:

```text
an     120
chi    180
dung   180
binh   300
```

`ZRANGE` uses rank indices: `0` is the first element; `-1` is the last element. The index range of `ZRANGE` is **inclusive at both ends**. `WITHSCORES` only adds scores to the response and does not change the order.

Reading a single member or a small range:

```redis
ZSCORE lab:rank:basic chi
ZMSCORE lab:rank:basic chi an unknown
ZRANGE lab:rank:basic 0 1 WITHSCORES
ZRANGE lab:rank:basic 0 1 REV WITHSCORES
```

- `ZSCORE key member` returns the score of the member, or `nil` if the member does not exist.
- `ZMSCORE` returns scores in the order of the queried members; missing positions return `nil` (available since Redis 6.2).
- `ZRANGE ... REV` reverses the sort order: the element with the highest score comes first; when scores are equal, the member order is also reversed.

If you want the two highest-scoring members in the example, `ZRANGE lab:rank:basic 0 1 REV WITHSCORES` returns `binh 300` then `dung 180`. `chi` also has 180 points but comes after `dung` in reverse order.

## 4. Uniqueness: Duplicate Member Updates Instead of Adding a Copy

The core point is that **the member determines identity**; the score is a mutable attribute of that member.

Suppose:

```redis
ZADD lab:zset:unique 10 alice 20 bob
ZCARD lab:zset:unique
ZADD lab:zset:unique 40 alice
ZCARD lab:zset:unique
ZRANGE lab:zset:unique 0 -1 WITHSCORES
```

When the key is initially empty:

```text
ZADD call 1 -> 2   (adds alice and bob)
ZCARD       -> 2
ZADD call 2 -> 0   (alice already exists, only updates score)
ZCARD       -> 2   (does not create a duplicate of alice)
ZRANGE      -> bob 20, alice 40
```

Updating `alice`'s score from 10 to 40 automatically changes the sort order without calling a separate "sort" command. By default, `ZADD` reports **the number of newly added members**, not the number of records whose scores changed.

Several cases to distinguish:

- **Same member, different score:** updates the existing member's score; the member count does not increase.
- **Same score, different member:** two distinct members coexist; Redis uses member comparison as a tie-breaker.
- **Same member name in two keys:** completely independent; updating one key does not alter the other.
- **Removing and re-adding a member:** `ZREM` removes the member; a subsequent `ZADD` adds a new member with the specified score. The final order still depends on score and member, not insertion time.

Try:

```redis
ZREM lab:zset:unique alice
ZCARD lab:zset:unique
ZSCORE lab:zset:unique alice
ZADD lab:zset:unique 10 alice
```

`ZREM` returns the number of members actually removed; `ZSCORE` returns `nil` after the member is deleted. With Sorted Set, `ZADD` on an existing member is not an "append" operation.

## 5. Ordering Rules: Ascending Score First, Member Tie-Breaker

Redis maintains a Sorted Set by two criteria:

1. **Compare score numerically**, ascending in normal order.
2. If scores are equal, compare **members in binary lexicographical order**.

Example:

```redis
ZADD lab:zset:tie 100 amy 100 zoe 100 bob
ZRANGE lab:zset:tie 0 -1 WITHSCORES
ZRANGE lab:zset:tie 0 -1 REV WITHSCORES
```

Ascending order is `amy`, `bob`, `zoe`; reverse order is `zoe`, `bob`, `amy`. Even though `ZADD` writes `zoe` before `bob`, the returned order does not reflect write history.

### What Does Byte-Level Comparison Mean?

Redis does not automatically apply natural language rules to sort members. For example, `Alice` and `alice` are **two different byte strings**, so they can coexist; uppercase and lowercase letters have different positions in binary lexicographical order. For Vietnamese Unicode text, UTF-8 byte order can also differ from Vietnamese dictionary collation.

Therefore:

- When you need to avoid duplicate users, prefer **normalized unique IDs**; do not use display names as members.
- When you need to rank by a secondary criterion (such as who achieved the score earlier), do **not** rely on write order. Design the secondary criterion explicitly.
- If multiple members share the same score, `ZRANK` can still differ among them because Redis has a deterministic tie-breaker.

### Rank Is Not Score

Two members can have the same score yet different ranks. Conversely, when one member changes its score, its rank and other members' ranks can change without changing the element count.

```redis
ZRANK lab:zset:tie amy
ZRANK lab:zset:tie bob
ZREVRANK lab:zset:tie bob
ZSCORE lab:zset:tie bob
```

`ZRANK` returns the **0-based** position in ascending order; `ZREVRANK` does so in descending order. This is a positional technical rank. In a leaderboard, if business logic requires **tied ranks** for players with equal scores, you must apply the business tie-ranking rule; you cannot simply take `ZREVRANK + 1` and assume everyone with the same score shares the same rank.

## 6. Scores Are Floating-Point Numbers, Not Strings

Redis stores Sorted Set scores as **double-precision floating-point numbers (IEEE 754 double, 64-bit)**. This supports numerical ranking, including negative numbers and decimals, but comes with precision limits.

```redis
ZADD lab:zset:scores -2 debt 0 neutral 2.5 bonus 10 ten
ZRANGE lab:zset:scores 0 -1 WITHSCORES
```

The ascending score order is `debt (-2)`, `neutral (0)`, `bonus (2.5)`, `ten (10)`. If scores were treated as strings and sorted lexicographically, `"10"` could appear before `"2.5"`; Redis does **not** do that for scores.

### Exact Integers and Decimals

With doubles, integers in the range **-2^53 to +2^53** can be represented exactly. However, not every integer beyond that range has a distinct representation, and decimal fractions like `0.1` are generally not represented with absolute exactness in binary.

Design implications:

- Scores storing current **millisecond timestamps** usually fall within the exact integer range; however, avoid packing a large ID into the fractional part or repeatedly multiplying scores to build a secondary criterion without verifying precision.
- If ranking reward points or money requires exactness, consider representing values in **integer units** (e.g., cents or smallest point units) within the exact integer range of double, rather than relying on exact comparisons on decimals.
- Two decimal values that appear equal may be represented differently depending on prior arithmetic. When working with Java, define rounding and score normalization in the business layer.

`ZADD` does not accept `NaN` (not-a-number) as a score. The tokens `-inf` and `+inf` are commonly used as **bounds in score-range queries**; do not confuse them with members.

### Atomic Score Increment/Decrement with `ZINCRBY`

```redis
ZADD lab:zset:counter 5 player:42
ZINCRBY lab:zset:counter 3 player:42
ZSCORE lab:zset:counter player:42
ZINCRBY lab:zset:counter -2 player:42
```

After the increment, the score is 8; after the decrement, the score is 6. A single `ZINCRBY` command adjusts the score on the server as one operation, avoiding the race condition where a client calls `ZSCORE`, computes, and overwrites with `ZADD`. The command does not increase the member count when only modifying an existing member's score.

If the member does not exist yet, `ZINCRBY` can create the member with a score equal to the increment. When the requirement is "only add points if the player is already registered", use an appropriate conditional update check instead of calling `ZINCRBY` unconditionally.

## 7. `ZADD` Options Controlling When Writes Happen

Basic syntax:

```redis
ZADD key [NX | XX] [GT | LT] [CH] [INCR] score member [score member ...]
```

Not every combination of options is valid; for example, `NX` cannot be combined with `GT` or `LT`, and `INCR` accepts only **one** score/member pair.

| Option | Meaning | Example Use |
| --- | --- | --- |
| No option | Add if absent; update score if present. | Reloading an authoritative scoreboard. |
| `NX` | Only add members that do not exist yet; do not modify existing members. | Registering new entries without overwriting old ones. |
| `XX` | Only update existing members; do not add new members. | Modifying only already-registered records. |
| `GT` | Only update an existing member's score if the new score is **greater than** the current score; absent members can still be added. | Keeping a player's highest score. |
| `LT` | Only update if the new score is **less than** the current score; absent members can still be added. | Keeping the lowest completion time. |
| `CH` | Change the return value from "number of newly added members" to "number of members newly added **or whose score changed**". | Observing how many members actually changed. |
| `INCR` | Increment the current score by the passed score; only one member per command. | Adding points, similar to `ZINCRBY`. |

Illustrating conditional updates:

```redis
ZADD lab:zset:best 100 player:42
ZADD lab:zset:best GT 90 player:42
ZSCORE lab:zset:best player:42
ZADD lab:zset:best GT 130 player:42
ZSCORE lab:zset:best player:42
ZADD lab:zset:best NX 999 player:42
ZADD lab:zset:best XX 80 player:99
```

`player:42`'s final score is 130: `GT 90` does not lower the score; `GT 130` raises the score; `NX 999` does not modify the existing player. `player:99` is not created by `XX`. To guarantee an operation **only** updates an existing member and only raises the score, you can combine `XX GT`.

`CH` is useful when you want to know whether the command changed an existing member's score. Even with `CH`, do not interpret the returned number as the number of pairs sent in the command; some pairs may be skipped by conditions or have unchanged scores.

## 8. Reading by Rank and by Score Range

### By Rank Order

```redis
ZRANGE lab:rank:basic 0 2 WITHSCORES
ZRANGE lab:rank:basic 0 2 REV WITHSCORES
ZRANK lab:rank:basic chi
ZREVRANK lab:rank:basic chi
```

In Redis versions supporting the extended syntax, `ZRANGE ... REV` reads in descending order. On older servers, `ZREVRANGE` was used to read in descending order, so check the actual server version and client API. `ZRANGE` with `BYSCORE`, `BYLEX`, `REV`, and `LIMIT` was unified in Redis 6.2.

### By Score Range

To find members with scores from 100 to 200:

```redis
ZRANGE lab:rank:basic 100 200 BYSCORE WITHSCORES
```

With the sample data, the ascending result is `an 120`, `chi 180`, `dung 180`. Score ranges are **inclusive** by default. Prefix a bound with `(` to exclude that bound:

```redis
ZRANGE lab:rank:basic (120 200 BYSCORE WITHSCORES
ZRANGE lab:rank:basic -inf +inf BYSCORE LIMIT 0 2 WITHSCORES
```

The first command only retrieves scores strictly greater than 120 up to 200; the second retrieves at most the first two elements across all scores. `LIMIT offset count` applies only with `BYSCORE`/`BYLEX` queries; large offsets can still incur linear traversal cost before returning data. For descending order, combine `REV` and swap the two bounds (higher bound first):

```redis
ZRANGE lab:rank:basic +inf -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

This command is suitable for getting the three highest-scoring members within a broad score range. Score ranges can also be used with `ZCOUNT key min max` to count without transferring all members to Java.

### By Lexicographical Order

Redis also supports querying a range of members lexicographically, for example:

```redis
ZADD lab:zset:lex 0 amy 0 bob 0 zoe
ZRANGE lab:zset:lex [a [z BYLEX
```

When all scores are equal, a `BYLEX` query uses the lexicographical order of members. The syntax `[a` is an **inclusive** bound; `(a` is an **exclusive** bound. Running a lex query on a Sorted Set with varying scores is **not** a score-independent prefix/lexicographical search as users often expect. If pure text-based lookup is needed, design the Sorted Set with uniform scores and test byte-comparison rules.

## 9. Complexity Table and Internal Encoding

Sorted Set allows ordering without re-sorting the entire set on every update, thanks to data structures that support lookup by score and member.

| Command | Typical Complexity | Notes |
| --- | --- | --- |
| `ZADD` one member | `O(log N)` | Updates order when adding or changing score. |
| `ZSCORE` | `O(1)` | Looks up score by member. |
| `ZCARD` | `O(1)` | Member count is tracked directly. |
| `ZRANK`, `ZREVRANK` | `O(log N)` | Locates rank by member. |
| `ZRANGE` by rank | `O(log N + M)` | M is the number of returned members. |
| `ZCOUNT` | `O(log N)` | Counts members in a score range. |
| `ZREM` one member | `O(log N)` | Removes member and maintains order. |
| `ZREMRANGEBYSCORE` | `O(log N + M)` | M is the number of removed members. |
| `ZINCRBY` | `O(log N)` | Changes score and order. |

`N` is the number of members in the Sorted Set. Commands that process many members or return large responses also incur allocation, byte-string size, network, and client decoding costs.

### How Can Sorted Set Both Look Up Members and Maintain Order?

In modern Redis versions, small qualifying Sorted Sets are typically stored in a compact encoding such as `listpack`. Once larger than the thresholds, the encoding is usually `skiplist`, combining a **hash table** for direct member lookup and a **skip list** to maintain score order. This explains why `ZSCORE` is typically very fast and why rank access does not require re-sorting the entire structure each time.

```text
Large Sorted Set (logical model)

      Hash table                     Skip list (by score, member)
    member -> score                  120/an -> 180/chi -> 180/dung -> 300/binh
    an     -> 120                          |
    chi    -> 180                    navigates to rank/score range
    dung   -> 180
    binh   -> 300
```

To inspect:

```redis
OBJECT ENCODING lab:rank:basic
MEMORY USAGE lab:rank:basic
CONFIG GET zset-max-listpack-entries
CONFIG GET zset-max-listpack-value
```

Common configuration limits on Redis 7.x are `zset-max-listpack-entries` and `zset-max-listpack-value`; older versions used `zset-max-ziplist-*` thresholds and the earlier encoding mechanism. These limits relate to **member count** and **member byte size** allowed for compact encoding. Defaults, returned encodings, and `CONFIG` permissions depend on the version and managed Redis service.

Do not assume that every 4-member Sorted Set is definitely `listpack` or that deleting members will automatically revert the structure back to compact encoding. When memory optimization matters, measure `MEMORY USAGE`, member count, byte sizes, and the actual workload.

## 10. Real-World Scenario: Leaderboards

A weekly game leaderboard:

```redis
ZADD leaderboard:2026:w48 50 user:42 100 user:77 75 user:91
ZRANGE leaderboard:2026:w48 0 2 REV WITHSCORES
ZREVRANK leaderboard:2026:w48 user:91
ZSCORE leaderboard:2026:w48 user:91
```

If each player only keeps their **highest score** for the week, use:

```redis
ZADD leaderboard:2026:w48 GT 90 user:42
ZADD leaderboard:2026:w48 GT 60 user:77
```

`user:42`'s score increases from 50 to 90, while `user:77` remains 100 because 60 is lower. If the scoring rule is **cumulative total points**, use `ZINCRBY` instead of `GT`.

**Tie-ranking policy:** `ZREVRANK` always returns a unique position, even when two players have the same score. If the scoreboard needs to show "tied for 2nd", the application must define rank based on how many players have a higher score. For example, for a player with 100 points, the competition rank (1-based) equals the result of `ZCOUNT leaderboard:2026:w48 (100 +inf` plus 1: this expression counts members with a score **strictly greater than 100**. Do not confuse tie-broken member positions with tied scores.

**Identity management:** if a player changes their display name, the member `user:42` stays the same; display names should be stored in a Hash or another data source. This prevents two members `An` and `Nguyễn An` from representing the same person after a rename.

## 11. Real-World Scenario: Time-Based Index

Scores can be Unix timestamps, such as task creation time or a job deadline.

```redis
ZADD queue:due 1893456000 job:100 1893456060 job:101
ZRANGE queue:due -inf 1893456000 BYSCORE
```

`ZRANGE ... BYSCORE` can find jobs due at the specified time. **It only reads members** and does not automatically remove or mark jobs as claimed. Two workers reading concurrently can see the same job. If atomic claiming is required, add a mechanism such as a Lua script, transaction, state tracking, or an appropriate queue/Streams choice; do not treat Sorted Set queries as a queue with automatic acknowledgment.

For time-based data:

- Clearly choose **seconds** or **milliseconds**, and use it consistently across Java and Redis.
- Do not use timestamps as members if collisions are possible and job identity is needed; use the ID as the member and the timestamp as the score.
- If two jobs share the same timestamp, returned order follows the byte order of the ID, **not** necessarily creation order.
- `ZREMRANGEBYSCORE` can clean up old members by score, but the application/worker must actively invoke it; Redis does **not** expire individual members just because their score is a past timestamp.

## 12. TTL, Memory Limits, and Redis Cluster

### Key TTL Is Not Per-Member TTL

```redis
ZADD lab:zset:ttl 10 a 20 b
EXPIRE lab:zset:ttl 60
TTL lab:zset:ttl
```

`EXPIRE` sets an expiration on the **entire Sorted Set key**. When the key expires, all members vanish together. A score equal to a past timestamp does **not** make Redis automatically delete that member. If an application manages millions of members with time-based scores, it must clean them up according to an appropriate policy or partition keys by period to apply TTL to each group.

### A Sorted Set Can Be a Big Key or Hot Key

A Sorted Set with very many members or very long members can consume significant memory. Commands like `ZRANGE key 0 -1 WITHSCORES` on large keys also produce large responses, putting pressure on network bandwidth and the Java heap. Limit returned record counts and monitor `ZCARD`, `MEMORY USAGE`, `INFO memory`, and actual processing time.

### Cluster Distributes by Key, Not by Member

In Redis Cluster, a Sorted Set key belongs to **one hash slot** on one primary. Redis does not automatically shard members of a single leaderboard across multiple primaries. If all read/write traffic hits one very hot leaderboard, consider partitioning by season, region, or business group, along with data aggregation requirements.

Operations involving **multiple keys** (e.g., Sorted Set union/intersection) may be restricted to keys in the same hash slot in Cluster. You can purposefully use hash tags for keys that truly need to be accessed together in one command:

```text
rank:{season-48}:region-a
rank:{season-48}:region-b
```

Two keys with the same hash tag `{season-48}` map to the same slot. Do not put every key into the same tag unnecessarily, as that can funnel all load into a single slot.

## 13. Using Sorted Set in Java with Lettuce

Lettuce provides APIs for Sorted Set operations suitable for Java applications accessing Redis. The example below targets a test Redis instance and a Lettuce version with the corresponding methods:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class SortedSetRankingExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:ranking:java";

            redis.zadd(key, 120.0, "user:42");
            redis.zadd(key, 180.0, "user:77");
            redis.zadd(key, 180.0, "user:91");

            Double score = redis.zscore(key, "user:42");
            Long rank = redis.zrank(key, "user:77");
            List<ScoredValue<String>> top = redis.zrevrangeWithScores(key, 0, 2);

            System.out.println("score=" + score + ", rank=" + rank);
            for (ScoredValue<String> item : top) {
                System.out.println(item.getValue() + " : " + item.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

`zscore` and `zrank` can return `null` when the member does not exist; production code must explicitly handle that case. In the example, `user:77` and `user:91` both have 180 points; `zrevrangeWithScores` returns `user:91` before `user:77` because member tie-breaking order is reversed in a descending leaderboard.

In real environments, configure authentication/TLS, timeouts, connection pooling, result size limits, and a Redis Cluster client if running against a cluster. Fetch only `top-N` when the UI needs top-N, rather than loading the whole Sorted Set into Java to sort it again.

## 14. Concurrency, Pagination, and Limits to Remember

### Score Updates from Concurrent Requests

If two requests both execute `ZSCORE`, compute a new score, and call `ZADD`, the later write can overwrite the earlier request's result. When adding points, `ZINCRBY` is usually more appropriate. When keeping only the highest score, `ZADD GT` directly expresses the condition to preserve.

**Atomicity of a single Redis command** does not mean subsequent steps such as updating SQL, sending notifications, or writing logs happen in the same transaction. For multi-store operations, separate idempotency and state-confirmation mechanisms are required.

### First Pages and Deep Pages

```redis
ZRANGE lab:rank:basic 0 9 REV WITHSCORES
ZRANGE lab:rank:basic 10000 10009 REV WITHSCORES
```

Redis supports rank-based access more efficiently than List for many queries, but very deep offsets and large payloads still consume resources. In particular, when scores change between paginated requests, a member can jump positions, causing users to see duplicates or skipped entries. For rapidly changing lists, consider snapshots, leaderboard versioning, or score-and-member cursor pagination with clear continuation rules.

### When Is Sorted Set Not Enough?

| Need | Limitation or Alternative |
| --- | --- |
| Storing multiple content fields per user | Sorted Set only stores member and score; store detailed payloads in Hash/JSON or another source. |
| Reliable job processing with ack/retry | Sorted Set has no consumer groups/ack; Redis Streams is usually more suitable. |
| One member having multiple independent scores across dimensions | Each member in one Sorted Set has only **one score**; use multiple indexes or another data model. |
| Ranking with multiple secondary criteria and complex tie rules | Requires normalized score/tie-breaker design or tested combined logic. |
| Independent TTL per member | Standard Redis TTL attaches to the key, not individual members. |

## 15. Common Pitfalls and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ZADD` returns `0` even though the member's score changed. | Default return value counts only **newly added** members. | Use `CH` if you need to count score changes; verify with `ZSCORE`. |
| Two players share the same score but have different ranks. | Redis breaks ties by member order; rank is positional. | Implement tie-ranking rules in the business layer. |
| Members are not ordered by insertion time. | Sorted Set orders by score then member, not insertion time. | Set the score from a timestamp if chronological order is desired. |
| Accented/uppercase names sort unexpectedly. | Byte-level comparison, not Vietnamese collation. | Use normalized IDs or a separate lexicographical index as needed. |
| Adding score `0.1` repeatedly accumulates rounding error. | Double cannot represent every decimal fraction exactly. | Use integer units where needed, normalize, and verify precision. |
| `ZADD GT` does not update a member. | The new score is not greater than the current score. | Check GT/LT policy and read `ZSCORE`. |
| `ZADD XX` does not create a new member. | `XX` only updates existing members. | Use `NX` or standard `ZADD` when insertion is needed. |
| Score is a past timestamp yet the member remains. | Score is not TTL; Redis does not auto-delete expired scores. | Clean up with `ZREMRANGEBYSCORE`, or apply key TTL per business rules. |
| Calling `ZRANGE 0 -1` causes slowness/heap exhaustion. | Fetching an entire large Sorted Set to the client. | Limit result sizes, paginate, and monitor latency. |
| Cluster does not distribute a hot leaderboard. | All members of one Sorted Set reside on one hash slot. | Consider contextual partitioning with an aggregation plan. |

## 16. Practice Exercises

### Exercise A — Distinguishing Duplicate Members and Tied Scores

```redis
ZADD lab:exercise:rank 10 bob 20 alice 20 clara
ZCARD lab:exercise:rank
ZRANGE lab:exercise:rank 0 -1 WITHSCORES
ZADD lab:exercise:rank 30 bob
ZCARD lab:exercise:rank
ZRANGE lab:exercise:rank 0 -1 WITHSCORES
```

Explain why `ZCARD` does not change after the second write and why the member order changes. If `alice` and `clara` both have score 20, who comes first in ascending order and who comes first in descending order?

### Exercise B — Reading by Score and Rank

```redis
ZADD lab:exercise:time 100 task:a 110 task:b 110 task:c 130 task:d
ZRANGE lab:exercise:time 0 -1 WITHSCORES
ZRANGE lab:exercise:time 110 130 BYSCORE WITHSCORES
ZRANGE lab:exercise:time (110 130 BYSCORE WITHSCORES
ZCOUNT lab:exercise:time 110 130
ZREVRANK lab:exercise:time task:c
```

Predict each result, distinguish inclusive/exclusive bounds, and explain why `ZREVRANK` does not equal the score.

### Exercise C — Comparing Conditional Updates

```redis
ZADD lab:exercise:best 50 player:1
ZADD lab:exercise:best GT 40 player:1
ZADD lab:exercise:best GT 80 player:1
ZADD lab:exercise:best NX 100 player:1
ZSCORE lab:exercise:best player:1
ZADD lab:exercise:best XX 20 player:2
ZSCORE lab:exercise:best player:2
```

State the final score of both members and explain when to use `GT`, `NX`, or `XX`.

### Exercise D — System Design

A Java service stores a leaderboard of 2 million players. Each request needs the top 20, plus one user's score and rank; occasionally it needs to count how many players have a score above 500. Propose the appropriate Redis commands for each query, how to store player payloads, a seasonal refresh policy, how to avoid full scans, and how to handle the leaderboard becoming a hot key in Cluster.

### Self-Assessment Questions

1. Within one Sorted Set, can two different members share the same score? Can one member have two scores at the same time?
2. Why can calling `ZADD` on an existing member return `0` while still changing the ordering?
3. What is Redis's tie-breaker rule when two scores are equal? Does that order match Vietnamese collation?
4. What three kinds of information do `ZRANK`, `ZREVRANK`, and `ZSCORE` return?
5. When a scoreboard must only increase, why is `ZADD GT` better than combining `ZSCORE` and `ZADD` on the client?
6. Why should you consider integers within the 2^53 range when scores represent money or large numbers?
7. Can you use a timestamp as the score so Redis automatically deletes individual expired members?
8. Why can a very large Sorted Set still cause a bottleneck in Redis Cluster?
9. How does `ZRANGE ... BYSCORE` differ from reading by rank?
10. When a product requires tied ranks for equal scores, why is `ZREVRANK + 1` not enough?

## 17. Key Takeaways

**Sorted Set keeps each member unique and pairs it with a double-precision score.** Redis sorts by ascending score, then by byte-level member comparison on ties; `REV` reverses that order. Re-adding an existing member with `ZADD` updates its score and position without creating a duplicate. Rank is a 0-based positional index, distinct from score and from business tie-ranking concepts.

To implement leaderboards or time indexes in Java, use `ZADD`, `ZINCRBY`, `ZRANGE`, `ZCOUNT`, `ZSCORE`, and `ZRANK` with their exact semantics; manage data volume, double precision, TTL policies, and rank shifts during pagination. With Redis Cluster, remember that all members of a Sorted Set still belong to one key and one hash slot, so partitioning and load monitoring must be considered from design time.
