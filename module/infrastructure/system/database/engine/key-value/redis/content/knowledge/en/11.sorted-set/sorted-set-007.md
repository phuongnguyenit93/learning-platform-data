# ZREM and Range Removal Commands in Redis Sorted Set

## 1. Lesson Objectives

**Redis Sorted Set (ZSET)** stores **unique members**, each paired with a floating-point **score**. Redis maintains ascending order by score; when members share the same score, order is resolved lexicographically by the member's byte value. This makes Sorted Set suitable for leaderboards, score statistics, priority lists, and timestamped datasets.

In the **Sorted Set** chapter of the Redis module, beyond adding and querying data, applications need to **remove obsolete members**. Four commands are essential:

- `ZREM`: remove one or more exact members by **identifier**.
- `ZREMRANGEBYRANK`: remove members within a **rank range**.
- `ZREMRANGEBYSCORE`: remove members whose **score falls in a given range**.
- `ZREMRANGEBYLEX`: remove members whose **member values fall in a lexicographical range**, primarily when all members share the same score.

The goal of this lesson is to understand each range's semantics, count actually removed members, handle negative/positive bounds, recognize TTL and atomicity effects, and implement appropriate cleanup workflows in Java applications.

> The commands in this lesson **delete data**. Test them on keys prefixed with `demo:zset:` before running against real caches or leaderboards.

## 2. Reviewing How Redis Orders a Sorted Set

Initialize a practice score set:

```redis
ZADD demo:zset:players 10 alice 20 bob 30 carol 40 dave 50 emma
ZRANGE demo:zset:players 0 -1 WITHSCORES
ZCARD demo:zset:players
TYPE demo:zset:players
```

The set has five members. Viewed in ascending score order:

```text
Key: demo:zset:players                   Redis type: zset

Rank:      0          1          2          3          4
Member:  alice       bob       carol       dave       emma
Score:      10         20         30         40         50

Neg rank:  -5         -4         -3         -2         -1
            |                                        |
          lowest                                  highest
```

Concepts to distinguish:

| Concept | Example | Role |
| --- | --- | --- |
| **Member** | `bob` | Unique identifier within the ZSET |
| **Score** | `20` | Numeric value used for sorting |
| **Rank** | `1` | 0-based position in ascending score order |
| **Lexicographical order** | `alice` comes before `bob` on equal scores | Byte-level member comparison rule when scores tie |
| **Cardinality** | `ZCARD key = 5` | Total number of members in the ZSET |

For example, `ZADD` returns the number of newly added members, while `ZCARD` returns the current member count. `ZRANGE key 0 -1 WITHSCORES` lists entries in ascending score order; `-1` denotes the last element. To view from highest to lowest, use `ZRANGE key 0 -1 REV WITHSCORES` on Redis versions supporting `REV`, or `ZREVRANGE` on corresponding versions.

**Rank is a dynamic position**, not a fixed ID. When a member is removed, subsequent members are renumbered. Remaining members' scores do not change just because their ranks shifted.

## 3. Comparison Table of Removal Commands

| Command | Syntax | Selection Criterion | Return Value |
| --- | --- | --- | --- |
| `ZREM` | `ZREM key member [member ...]` | Specific member names | Number of members actually removed |
| `ZREMRANGEBYRANK` | `ZREMRANGEBYRANK key start stop` | Ascending rank positions, **both ends inclusive** | Number of members actually removed |
| `ZREMRANGEBYSCORE` | `ZREMRANGEBYSCORE key min max` | Scores in range, **both ends inclusive** by default | Number of members actually removed |
| `ZREMRANGEBYLEX` | `ZREMRANGEBYLEX key min max` | Member values in lexicographical range using special bound syntax | Number of members actually removed |

Nominal time complexity:

- `ZREM`: **O(M log N)** where N is the number of members in the ZSET and M is the number of requested removals.
- `ZREMRANGEBYRANK`, `ZREMRANGEBYSCORE`, `ZREMRANGEBYLEX`: typically **O(log N + M)** where M is the number of members actually removed.

These are algorithmic complexity descriptions; deleting hundreds of thousands of members in one command can still introduce significant latency. Redis executes each command atomically within its operation scope, so a huge range deletion can tie up server processing time.

## 4. ZREM: Removing Exact Members

### 4.1. Syntax

```redis
ZREM key member [member ...]
```

`ZREM` removes members matching the given arguments from the Sorted Set stored at `key`:

- Member exists → removed, counted in the return value.
- Member does not exist → ignored, not counted as removed.
- Key does not exist → returns `0`.
- Key exists with a non-ZSET type → `WRONGTYPE` error.

Example:

```redis
DEL demo:zset:zrem
ZADD demo:zset:zrem 10 alice 20 bob 30 carol 40 dave
ZREM demo:zset:zrem bob ghost
ZRANGE demo:zset:zrem 0 -1 WITHSCORES
ZCARD demo:zset:zrem
```

`ZREM` returns `1`: only `bob` existed and was removed; `ghost` was absent. Afterward, `alice`, `carol`, and `dave` remain with their original scores 10, 30, and 40. `ZCARD` is `3`.

### 4.2. Removing Multiple Members in One Command

```redis
ZREM demo:zset:zrem alice dave
```

The command returns `2` if both members were still present. Redis handles the entire request in one command, saving network round trips compared to sending separate `ZREM` calls.

**The return value is the count of removed members**, not the number of arguments passed. Passing non-existent names does not make the command fail. When deleting a specific member returns `0`, it is often simply a valid result of an idempotent/repeated deletion.

### 4.3. ZREM Operates by Member, Not by Score

Example with tied scores:

```redis
DEL demo:zset:zrem:ties
ZADD demo:zset:zrem:ties 100 alice 100 bob 100 carol
ZREM demo:zset:zrem:ties bob
ZRANGE demo:zset:zrem:ties 0 -1 WITHSCORES
```

`ZREM ... bob` removes only `bob`. It **does not remove** other members that also have score 100. This is a major difference from `ZREMRANGEBYSCORE key 100 100`, which removes every member with score 100.

### 4.4. Appropriate Use Cases

Use `ZREM` when you already know the **identifier of the item to remove**:

- A discontinued product leaving a scored recommendation list.
- A user withdrawing from a leaderboard and no longer eligible.
- A canceled job removed from a scheduled-execution set.
- An invalidated session ID removed from a time-indexed set.

If business logic must verify that a member belongs to the current tenant or that the caller is authorized, enforce those checks in the application or security layer before calling `ZREM`. The command itself knows only key and member.

## 5. ZREMRANGEBYRANK: Removing by Rank Range

### 5.1. Syntax and How Ranks Are Numbered

```redis
ZREMRANGEBYRANK key start stop
```

Ranks are indexed in **ascending score order**:

- Rank `0` is the member with the lowest score.
- Rank `1` is the second lowest.
- Rank `-1` is the last member, typically the highest score.
- Rank `-2` is the second-to-last member.
- **The range includes both `start` and `stop`**.

Example:

```redis
DEL demo:zset:rank
ZADD demo:zset:rank 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYRANK demo:zset:rank 0 1
ZRANGE demo:zset:rank 0 -1 WITHSCORES
```

`ZREMRANGEBYRANK ... 0 1` removes the two members at ranks 0 and 1, namely `alice` and `bob`. It returns `2`; `carol`, `dave`, and `emma` remain with new ranks 0, 1, and 2.

### 5.2. Negative Indices

Negative indices are convenient for trimming from the tail of the ordering:

```redis
DEL demo:zset:rank:negative
ZADD demo:zset:rank:negative 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYRANK demo:zset:rank:negative -2 -1
ZRANGE demo:zset:rank:negative 0 -1 WITHSCORES
```

The last two ranks are `dave` and `emma`, so the deletion count is `2` and `alice`, `bob`, `carol` remain.

Handy ranges to remember:

| Rank Range | Meaning |
| --- | --- |
| `0 0` | Only the lowest-ranked member |
| `0 2` | Three members at ranks 0, 1, and 2 |
| `-1 -1` | The final member (highest rank) |
| `-3 -1` | The last three members if at least three exist |
| `0 -1` | The entire Sorted Set |
| `0 -101` | Remove lowest scores to **retain at most the top 100 highest members** |

With `0 -101`, if the set has 100 or fewer members, nothing is removed; if it has 130 members, the first 30 are removed and the top 100 remain. Rank evaluation uses the Sorted Set state at execution time.

### 5.3. Example: Capping a Leaderboard at Top 100

If a ZSET holds user scores and the application wants to keep only the 100 highest-scoring members:

```redis
ZREMRANGEBYRANK prod:shop:ranking:weekly:2026w48 0 -101
```

This trims members with the **lowest scores**. When scores tie right at the top-100 boundary, member lexicographical order breaks the tie; thus "top 100 by rank" may drop some users tied at the cutoff score. If business rules require **keeping everyone tied at the boundary** or applying a secondary rule, determine the cutoff explicitly instead of slicing solely by rank.

If the application updates a score and trims to top 100 using **two separate commands**, another client can interleave between them. When the limit must hold immediately after every update, combine `ZADD` and `ZREMRANGEBYRANK` in a Lua script or appropriate transaction; see the atomicity section below.

### 5.4. Out-of-Range Ranks

Redis resolves out-of-bounds indices against the existing element count. If `start` exceeds the last index or the range contains no valid ranks, the command returns `0`. It neither creates a new key nor throws an error simply because ranks are out of bounds.

**Caution:** rank is a **position**. Deleting the lowest-ranked members renumbers remaining members. If an application reads `ZRANK`, waits, and then deletes by rank, concurrent updates may have shifted the members.

## 6. ZREMRANGEBYSCORE: Removing by Score Range

### 6.1. Syntax

```redis
ZREMRANGEBYSCORE key min max
```

The command selects members whose score lies between `min` and `max`. **By default, both ends are inclusive**:

```redis
DEL demo:zset:score
ZADD demo:zset:score 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYSCORE demo:zset:score 20 40
ZRANGE demo:zset:score 0 -1 WITHSCORES
```

Three members—`bob` (20), `carol` (30), and `dave` (40)—are removed. The command returns `3`; `alice` and `emma` remain.

### 6.2. Exclusive Bounds with Parentheses

Place `(` before a bound to **exclude** that exact boundary score:

```redis
DEL demo:zset:score:exclusive
ZADD demo:zset:score:exclusive 10 alice 20 bob 30 carol 40 dave 50 emma
ZREMRANGEBYSCORE demo:zset:score:exclusive (20 40
ZRANGE demo:zset:score:exclusive 0 -1 WITHSCORES
```

The range `(20 40` means **20 < score ≤ 40**. Hence `carol` and `dave` are removed; `bob` at score 20 stays, along with `alice` and `emma`. The command returns `2`.

Common patterns:

| Score Bounds | Meaning |
| --- | --- |
| `10 20` | \(10 \le s \le 20\) |
| `(10 20` | \(10 < s \le 20\) |
| `10 (20` | \(10 \le s < 20\) |
| `(10 (20` | \(10 < s < 20\) |
| `-inf 20` | All scores less than or equal to 20 |
| `-inf (20` | All scores **strictly less than** 20 |
| `30 +inf` | All scores greater than or equal to 30 |
| `-inf +inf` | All members |

In the table, `s` is an existing score. `-inf` and `+inf` are unbounded endpoints understood by Redis score-range syntax. If `min` is greater than `max`, no members match and the command typically returns `0`.

### 6.3. Removing Expired Data Using Timestamp Scores

A common Sorted Set pattern stores **expiration timestamps** as scores (Unix timestamps). For example:

```redis
DEL demo:zset:deadlines
ZADD demo:zset:deadlines 1000 task-A 2000 task-B 3000 task-C 4000 task-D
ZREMRANGEBYSCORE demo:zset:deadlines -inf 2500
ZRANGE demo:zset:deadlines 0 -1 WITHSCORES
```

Using illustrative numeric timestamps, the command purges all members with score **≤ 2500**, namely `task-A` and `task-B`; `task-C` and `task-D` remain.

For real data, the application must standardize **seconds or milliseconds** and obtain the current timestamp from a consistent clock source. When deadlines originate in local time zones, convert them accurately to Unix timestamps before writing scores.

Application logic example:

```text
score(member) = expiresAtEpochMillis
threshold     = currentEpochMillis
remove score <= threshold
```

This operation **removes expired members from the Sorted Set index**. It **does not automatically delete separate Redis keys** holding each member's payload. If a member ID points to another cache key, implement companion cleanup and handle worker contention.

### 6.4. Difference Between Removing by Rank and by Score

The two commands can behave very differently:

- `ZREMRANGEBYRANK key 0 9` removes up to 10 leading members by **position**, regardless of their scores.
- `ZREMRANGEBYSCORE key -inf 10` removes **every member with score ≤ 10**, whether that is 0, 1, or thousands of members.

Choose **rank** when the goal is keeping top K or dropping a fixed number of positions. Choose **score** when the goal is a score threshold, timestamp cutoff, or priority cutoff.

## 7. ZREMRANGEBYLEX: Removing by Lexicographical Range

### 7.1. When Is a Lexicographical Range Meaningful?

`ZREMRANGEBYLEX` deletes members based on **byte-wise member comparison**, typically used when **all members of the ZSET have the same score**. When scores are equal, the Sorted Set sorts lexicographically, giving a member range clear meaning.

> If members have **varying scores**, do not run `ZREMRANGEBYLEX` expecting Redis to ignore scores and scan globally in dictionary order. Results with non-uniform scores lack reliable lex-range semantics under the command contract. Normalize scores to be equal or use a different design.

### 7.2. Syntax and Bound Rules

```redis
ZREMRANGEBYLEX key min max
```

Unlike `ZREMRANGEBYSCORE`, lex bounds must use these markers:

| Bound Syntax | Meaning |
| --- | --- |
| `[value` | Inclusive of exact member `value` at the bound |
| `(value` | Exclusive of exact member `value` at the bound |
| `-` | Unbounded lower end |
| `+` | Unbounded upper end |

Specific bounds must generally start with `[` or `(` (except `-` and `+`). Here `[` is a **Redis syntax marker**, not part of the member string. Never interpret `[beta` as a member name containing a literal bracket.

### 7.3. Example: Removing a Range of Names

```redis
DEL demo:zset:lex
ZADD demo:zset:lex 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZRANGE demo:zset:lex 0 -1
ZREMRANGEBYLEX demo:zset:lex [beta [charlie
ZRANGE demo:zset:lex 0 -1
```

All members have score `0`. The command deletes lexicographically from `beta` to `charlie`, **inclusive at both ends**; removed members are `beta`, `bravo`, and `charlie`. Return value is `3`; `alpha` and `delta` remain.

Exclusive-bound example:

```redis
DEL demo:zset:lex:exclusive
ZADD demo:zset:lex:exclusive 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZREMRANGEBYLEX demo:zset:lex:exclusive (beta [charlie
ZRANGE demo:zset:lex:exclusive 0 -1
```

This range **excludes `beta`**, while including `bravo` and `charlie`. The command returns `2`, leaving `alpha`, `beta`, and `delta`.

### 7.4. Example: Removing by Prefix

A clear example has members with score `0` starting with lowercase `a`:

```redis
DEL demo:zset:lex:prefix
ZADD demo:zset:lex:prefix 0 apple 0 apricot 0 banana 0 blueberry
ZREMRANGEBYLEX demo:zset:lex:prefix [a (b
ZRANGE demo:zset:lex:prefix 0 -1
```

For this lowercase ASCII data, `[a (b` selects members from `a` (inclusive) up to before `b`; hence `apple` and `apricot` are deleted, while `banana` and `blueberry` remain.

Prefix techniques must account for **byte order**, case sensitivity, and encoding. Redis does not understand natural languages, Vietnamese diacritics, or locale collation rules. When identifiers contain Unicode or binary data, specify encoding and bound limits clearly before deploying.

### 7.5. Comparing Lex and Score

`ZREMRANGEBYLEX` evaluates **member values** within a byte range, assuming uniform scores; `ZREMRANGEBYSCORE` evaluates **score values**. Two members starting with `a` that have different scores do not form an intuitive contiguous lex region for deletion.

If you need prefix-based lookup/deletion alongside score ranking, maintain a **separate index** for lex queries or choose a more suitable structure. Avoid forcing one Sorted Set to act as both a scoreboard and a lex index without well-defined ordering.

## 8. Return Values and Edge Cases

All four deletion commands return the **number of members actually removed**. Returning `0` is not necessarily an error: the key may not exist, the target members may already be gone, or the range matched nothing.

| Input State | `ZREM` | Removal by Rank/Score/Lex |
| --- | --- | --- |
| Key does not exist | Returns `0` | Returns `0` |
| ZSET exists, no matching members/range | Returns `0` | Returns `0` |
| Some members match | Deletes listed members, returns count | Deletes members in range, returns count |
| All members of ZSET deleted | ZSET key is deleted | ZSET key is deleted |
| Key exists as `string`/`hash`/`list` | `WRONGTYPE` error | `WRONGTYPE` error |

For rank and score ranges, **start/stop bounds** must have valid syntax; invalid bounds raise errors rather than returning `0`. For lex ranges, omitting `[`/`(` on explicit bounds or passing malformed bounds also returns an error.

### 8.1. Removing the Last Member

```redis
DEL demo:zset:last
ZADD demo:zset:last 42 only
ZREM demo:zset:last only
ZCARD demo:zset:last
EXISTS demo:zset:last
TYPE demo:zset:last
```

After `ZREM`, the ZSET has no remaining members so the **key disappears**; `ZCARD` returns `0`, `EXISTS` returns `0`, and `TYPE` returns `none`. Redis does not keep an empty Sorted Set as a standalone key.

### 8.2. Member Names Differ from Ranks or Scores

Example:

```redis
DEL demo:zset:identity
ZADD demo:zset:identity 100 "100" 200 "200"
ZREM demo:zset:identity 100
ZRANGE demo:zset:identity 0 -1 WITHSCORES
```

`ZREM ... 100` removes the **member named `"100"`**, not every member with score 100. Numeric member names and numeric scores may look alike yet represent completely separate fields.

## 9. Impact on TTL and Sorted Set Lifecycle

Standard TTL applies to the **entire ZSET key**. `ZREM` and `ZREMRANGE...` only delete members; they never set or extend a key's TTL:

```redis
DEL demo:zset:ttl
ZADD demo:zset:ttl 10 alice 20 bob 30 carol
EXPIRE demo:zset:ttl 600
TTL demo:zset:ttl
ZREM demo:zset:ttl bob
TTL demo:zset:ttl
ZREMRANGEBYSCORE demo:zset:ttl -inf 10
TTL demo:zset:ttl
```

While `carol` remains in the ZSET, the TTL persists and keeps counting down. If `carol` is also removed:

```redis
ZREM demo:zset:ttl carol
EXISTS demo:zset:ttl
TTL demo:zset:ttl
ZADD demo:zset:ttl 40 dave
TTL demo:zset:ttl
```

`EXISTS` after removing the last element returns `0` and `TTL` returns `-2`. After `ZADD` recreates the key, without setting a new expiration `TTL` returns `-1`; **the old TTL is not restored**.

Do not confuse the two mechanisms:

- **Key TTL:** Redis automatically expires the entire key at its deadline.
- **Score-based member cleanup:** the application actively invokes `ZREMRANGEBYSCORE` at a chosen numeric threshold.

A ZSET used as a timestamp index may omit key-level TTL so valid members stay indefinitely. Conversely, if a key holds a weekly leaderboard, attaching a key TTL can auto-delete the entire board once that week is no longer needed. These two lifecycle tools operate at **different levels**.

## 10. Atomicity and Concurrent Updates

### 10.1. Single Removal Commands Are Atomic

Each `ZREM` or `ZREMRANGE...` command is a single Redis operation. When `ZREMRANGEBYRANK` deletes ranks 0 through 9, Redis identifies and removes them within that command's execution without letting another Redis command interleave inside it.

However, a **read-then-decide-delete** sequence is not atomic:

```text
Client A: ZRANGE board 0 9  -> gets 10 lowest members
Client B: ZADD board 999 user-X
Client A: ZREMRANGEBYRANK board 0 9
```

The final deletion evaluates ranks against the **new state**, which may differ from the list Client A read. If the goal is "delete the 10 lowest ranks as of execution time", call `ZREMRANGEBYRANK` directly. If the goal is "delete the exact IDs just read", use a concurrency-safe mechanism.

### 10.2. Updating Score and Keeping Top K Atomically

If a leaderboard must keep at most the top 100 highest-scoring members after each update, you can use a Lua script:

```lua
-- KEYS[1] : sorted-set key
-- ARGV[1] : new score
-- ARGV[2] : member
-- Redis Cluster: this script accesses one key, no cross-slot.

redis.call('ZADD', KEYS[1], ARGV[1], ARGV[2])
local removed = redis.call('ZREMRANGEBYRANK', KEYS[1], 0, -101)
return removed
```

The script updates the score and trims the lowest-scoring members **as one atomic operation**, since Redis executes the script on the server. When the ZSET has under 100 members, the trim returns 0. If the added member's score is too low, it may be trimmed immediately; thus a successful `ZADD` inside the script does not prove the member stays in the top 100 afterward.

**Note:** Lua scripts run inside Redis and block other commands while executing; never turn a leaderboard update into a massive operation. Running scripts on Cluster must follow key-declaration rules; the script above touches only `KEYS[1]`.

### 10.3. No Automatic Sync with Databases or Events

Suppose an application calls `ZREM` to remove an order ID and then deletes the database record. If the program fails at the database step, state diverges. Redis does not provide automatic distributed transactions with external stores. Define your source of truth, retry/idempotency strategy, and sync mechanism per business needs.

If a member is currently being processed by a consumer, deleting it from the ZSET only **removes it from the index**; it does not cancel work already in progress in another service.

## 11. Using with Java/Jedis

Jedis is a popular Redis client for Java. The example below connects to Redis at `localhost:6379` for a practice environment; real projects must configure compatible Jedis dependencies, authentication, TLS, and connection pooling.

```java
import redis.clients.jedis.Jedis;

public class RedisSortedSetRemovalDemo {
    public static void main(String[] args) {
        String byMember = "demo:zset:java:members";
        String byRank   = "demo:zset:java:ranks";
        String byScore  = "demo:zset:java:scores";
        String byLex    = "demo:zset:java:lex";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Prepare demo keys so the run is repeatable.
            jedis.del(byMember, byRank, byScore, byLex);

            jedis.zadd(byMember, 10.0, "alice");
            jedis.zadd(byMember, 20.0, "bob");
            jedis.zadd(byMember, 30.0, "carol");
            long memberRemoved = jedis.zrem(byMember, "bob", "missing");
            System.out.println("ZREM = " + memberRemoved); // 1

            jedis.zadd(byRank, 10.0, "alice");
            jedis.zadd(byRank, 20.0, "bob");
            jedis.zadd(byRank, 30.0, "carol");
            long rankRemoved = jedis.zremrangeByRank(byRank, 0, 1);
            System.out.println("ZREMRANGEBYRANK = " + rankRemoved); // 2

            jedis.zadd(byScore, 10.0, "alice");
            jedis.zadd(byScore, 20.0, "bob");
            jedis.zadd(byScore, 30.0, "carol");
            long scoreRemoved = jedis.zremrangeByScore(byScore, 10.0, 20.0);
            System.out.println("ZREMRANGEBYSCORE = " + scoreRemoved); // 2

            // Lex-range has clear semantics when all scores are equal.
            jedis.zadd(byLex, 0.0, "alpha");
            jedis.zadd(byLex, 0.0, "beta");
            jedis.zadd(byLex, 0.0, "bravo");
            jedis.zadd(byLex, 0.0, "charlie");
            long lexRemoved = jedis.zremrangeByLex(byLex, "[beta", "[charlie");
            System.out.println("ZREMRANGEBYLEX = " + lexRemoved); // 3

            System.out.println("Members left = " + jedis.zcard(byMember)); // 2
            System.out.println("Ranks left = " + jedis.zcard(byRank));     // 1
            System.out.println("Scores left = " + jedis.zcard(byScore));   // 1
            System.out.println("Lex left = " + jedis.zcard(byLex));       // 1
        }
    }
}
```

Jedis methods and overloads can vary across library versions; verify the API of your pinned version before deploying code. This example uses Java `double` score bounds for illustration; when passing `-inf`, `+inf`, or exclusive `(score` bounds, use overloads/argument types supporting Redis's string range syntax.

### 11.1. Using Return Values Properly

`ZREM` and `ZREMRANGE...` all return the count of members actually removed. If an API "removes a user from ranking" and returns 0, the member may already be absent or the delete call was retried; do not treat 0 as a system error. By contrast, connection failures or `WRONGTYPE` are real errors and must be handled separately.

### 11.2. Keeping the Java Layer Independent of Raw Key Syntax

Name keys by environment and domain, such as:

```text
prod:shop:ranking:weekly:2026w48
prod:shop:catalog:products:by-score
prod:shop:scheduler:jobs:by-deadline
```

Shared key-builder helpers reduce the risk of one service deleting another service's Sorted Set by mistake. Redis ACLs and application permissions still enforce write/delete rights; naming conventions alone are not a security boundary.

## 12. Redis Cluster, Performance, and Cleanup Patterns

### 12.1. One ZSET Is One Key

In Redis Cluster, one Sorted Set sits in **one hash slot**. All four commands in this lesson touch only one key, so they do not run into multi-key same-slot constraints. However, a leaderboard key with millions of members and heavy update/delete traffic can become a **hot key** on one shard.

Partitioning a leaderboard by week, region, or tenant across multiple keys introduces result-aggregation work in the application. Redis does not automatically distribute members of a single ZSET key across slots.

### 12.2. Deleting Large Volumes in One Command

Example:

```redis
ZREMRANGEBYSCORE prod:shop:scheduler:jobs:by-deadline -inf +inf
```

This syntax removes **all members** of a ZSET if the key exists. While valid, avoid running it indiscriminately in production. Bulk deletions require latency measurement and sensible batch/window sizing. If you truly want to discard the entire key, `DEL` or `UNLINK` may be preferable depending on operational policy; those drop the **whole key** rather than filtering members by range.

When keeping the top 100, `ZREMRANGEBYRANK key 0 -101` is normally simpler than pulling all members into Java and deleting one by one. When cleaning up to a deadline, `ZREMRANGEBYSCORE key -inf threshold` is preferable to iterating members with `ZRANGE` and calling `ZREM`.

### 12.3. Inspecting Before and After Cleanup

```redis
TYPE demo:zset:players
ZCARD demo:zset:players
ZRANGE demo:zset:players 0 9 WITHSCORES
TTL demo:zset:players
```

`TYPE` confirms type, `ZCARD` counts members, `ZRANGE` limits inspection to the first 10 members, and `TTL` checks key lifecycle. On large datasets, never call `ZRANGE key 0 -1` in requests just to count elements; use `ZCARD`.

For range-deletion jobs, monitor removed counts, remaining cardinality, and operation latency. Avoid logging full sensitive member contents solely for statistics.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `ZREM key 100` to delete all score-100 members | Deletes only the member named `"100"` | Use `ZREMRANGEBYSCORE key 100 100` to delete by score |
| Thinking `ZREMRANGEBYRANK 0 9` deletes 9 members | Both ends are inclusive, so up to 10 are deleted | Compute `stop - start + 1` for valid ranks |
| Confusing rank 0 with the highest score | Deletes top leaders or items meant to stay | Remember default ranks ascend by score |
| Calling `ZREMRANGEBYRANK key 0 -1` thinking "keep top 1" | Deletes the **entire** ZSET | Verify negative indices; use `0 -101` to keep top 100 |
| Passing `20 40` thinking bounds are exclusive | Deletes scores 20 and 40 too | Use `(20` / `(40` for open bounds |
| Passing millisecond timestamp to logic expecting seconds | Deletes far too many or too few members | Include units in variable names and standardize scores |
| Running `ZREMRANGEBYLEX` with varying scores | Results do not follow pure lexicographical order | Keep uniform scores or use a separate index |
| Passing lex bound `beta` instead of `[beta` | Invalid bound syntax error | Always use `[`/`(` or `-`/`+` |
| Expecting an empty key to remain after deleting all members | Key vanishes, TTL is lost | Design key recreation and re-apply expiration |
| Running `ZRANGE` then deleting by rank assuming no changes | Members may be added/deleted between commands | Execute atomically in one command or script |
| Deleting huge ranges during peak server load | Latency spike from CPU-heavy command | Batch deletions by threshold and monitor latency |
| Assuming deleting an index member deletes payloads in other keys | Actual payload data remains orphaned | Synchronize index cleanup with source data |

## 14. Practice Exercises with Expected Results

Use only a Redis instance dedicated to learning. Illustrative commands intentionally `DEL` keys prefixed with `demo:zset:lab:` to start from a predictable state.

### Exercise 1: ZREM Deletes Only Specified Members

```redis
DEL demo:zset:lab:members
ZADD demo:zset:lab:members 10 A 20 B 30 C
ZREM demo:zset:lab:members B X
ZRANGE demo:zset:lab:members 0 -1 WITHSCORES
ZCARD demo:zset:lab:members
```

**Expected:** `ZREM` returns `1`; remaining members are `A(10)` and `C(30)`; `ZCARD = 2`.

### Exercise 2: Removal by Rank

```redis
DEL demo:zset:lab:rank
ZADD demo:zset:lab:rank 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYRANK demo:zset:lab:rank 0 1
ZRANGE demo:zset:lab:rank 0 -1 WITHSCORES
```

**Expected:** deletes `A` and `B`, returns `2`; `C(30), D(40), E(50)` remain.

### Exercise 3: Negative Ranks

```redis
DEL demo:zset:lab:rank-negative
ZADD demo:zset:lab:rank-negative 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYRANK demo:zset:lab:rank-negative -2 -1
ZRANGE demo:zset:lab:rank-negative 0 -1 WITHSCORES
```

**Expected:** deletes `D` and `E`; `A`, `B`, and `C` remain.

### Exercise 4: Inclusive and Exclusive Score Bounds

```redis
DEL demo:zset:lab:score-in demo:zset:lab:score-ex
ZADD demo:zset:lab:score-in 10 A 20 B 30 C 40 D 50 E
ZADD demo:zset:lab:score-ex 10 A 20 B 30 C 40 D 50 E
ZREMRANGEBYSCORE demo:zset:lab:score-in 20 40
ZREMRANGEBYSCORE demo:zset:lab:score-ex (20 (40
ZRANGE demo:zset:lab:score-in 0 -1 WITHSCORES
ZRANGE demo:zset:lab:score-ex 0 -1 WITHSCORES
```

**Expected:** closed range deletes three members `B, C, D` and returns `3`; open range at both ends deletes only `C` and returns `1`.

### Exercise 5: Removal by Lex When Scores Are Equal

```redis
DEL demo:zset:lab:lex
ZADD demo:zset:lab:lex 0 alpha 0 beta 0 bravo 0 charlie 0 delta
ZREMRANGEBYLEX demo:zset:lab:lex [beta [charlie
ZRANGE demo:zset:lab:lex 0 -1
```

**Expected:** deletes `beta`, `bravo`, `charlie`, returns `3`; `alpha` and `delta` remain.

### Exercise 6: TTL When Deleting the Last Member

```redis
DEL demo:zset:lab:ttl
ZADD demo:zset:lab:ttl 1 only
EXPIRE demo:zset:lab:ttl 300
ZREM demo:zset:lab:ttl only
EXISTS demo:zset:lab:ttl
TTL demo:zset:lab:ttl
ZADD demo:zset:lab:ttl 2 new
TTL demo:zset:lab:ttl
```

**Expected:** `ZREM` returns `1`; then `EXISTS = 0` and `TTL = -2`; after `ZADD` recreates the key, `TTL = -1` because no new TTL was set.

### Exercise 7: Deletion on Missing Key and Wrong-Type Key

```redis
DEL demo:zset:lab:missing demo:zset:lab:wrong
ZREM demo:zset:lab:missing A
ZREMRANGEBYRANK demo:zset:lab:missing 0 1
SET demo:zset:lab:wrong "plain-string"
ZREMRANGEBYSCORE demo:zset:lab:wrong 0 100
```

**Expected:** the first two deletion commands return `0`; deleting by score on the String key returns a `WRONGTYPE` error.

## 15. Case Study: Keeping Top 100 and Purging Expired Jobs

A `shop` service maintains two Sorted Sets:

1. `prod:shop:ranking:weekly:2026w48` storing user scores to display the top 100 highest-scoring users.
2. `prod:shop:scheduler:jobs:by-deadline` storing job IDs as members and deadlines as millisecond Unix timestamps in scores.

Requirements:

- After every score write, the ranking must not exceed 100 members.
- A cleanup task purges only due jobs, i.e., `deadline ≤ nowEpochMillis`.
- Never confuse "removing from index" with "job processed successfully".

**Implementation hint:**

```redis
ZREMRANGEBYRANK prod:shop:ranking:weekly:2026w48 0 -101
```

This keeps at most the 100 highest-scoring members. To guarantee "update score then trim" has no race window, use Lua or an appropriate transaction as explained above.

For expired jobs, the application computes `nowEpochMillis` in Java and passes it into the command:

```text
ZREMRANGEBYSCORE prod:shop:scheduler:jobs:by-deadline -inf <nowEpochMillis>
```

This is an **illustrative syntax template**; replace `<nowEpochMillis>` with an actual integer before sending to Redis CLI. This command removes IDs from the Sorted Set without returning the deleted IDs. If you need to **claim jobs for execution and acknowledge completion**, do not replace a dispatch workflow with range deletion; track claimed items, in-flight states, and retries. Consider Redis Streams or an acknowledgment-capable queue when reliable processing guarantees are required.

### Self-Assessment Questions

1. To remove member `u42` from a ranking, do you choose `ZREM` or `ZREMRANGEBYSCORE`?
2. Why can `ZREMRANGEBYRANK key 0 9` delete 10 members?
3. To keep the 100 highest scores, why use `0 -101` instead of `-100 -1`?
4. When calling `ZREMRANGEBYSCORE key -inf (30`, is a member with score exactly 30 deleted?
5. Why should `ZREMRANGEBYLEX` be used with a ZSET whose members all share the same score?
6. Why does deleting the last member erase the TTL and make the key disappear?
7. Why does deleting from a timestamp index not prove that a job ran successfully?

## 16. Pre-Production Checklist

1. **Right deletion criterion chosen?** Member, rank, score, and lex mean different things; match actual business needs.
2. **Bounds understood?** Rank is inclusive at both ends; score is inclusive by default with `(` for open bounds; lex requires `[`/`(`.
3. **Sort direction verified?** Default ranks ascend from lowest score; ties order members by bytes.
4. **Score units standardized?** For timestamp scores, clearly choose seconds vs. milliseconds.
5. **Concurrent writers present?** Never assume separate read-then-delete calls are atomic; use a single command/script/transaction as needed.
6. **Risk of deleting too many members?** Measure cardinality and monitor impact when using `-inf +inf` or wide rank ranges.
7. **Tied scores at cutoffs considered?** Define tie handling before trimming top K.
8. **TTL still valid?** Deleting all members removes the key; recreating it does not preserve old TTLs.
9. **Where is the source data?** Removing an index member does not delete payloads in other keys or database rows.
10. **Operations and access control:** Use clear prefixes, restrict delete permissions, measure latency, and avoid heavy operations on hot keys.

**Key takeaway:** `ZREM` deletes by **member**, `ZREMRANGEBYRANK` deletes by **position**, `ZREMRANGEBYSCORE` deletes by **score value**, and `ZREMRANGEBYLEX` deletes by **member value range** when lexicographical order is meaningful. Knowing bounds, sort direction, atomicity, and key lifecycle enables safe use of Redis Sorted Sets for rankings, deadline tracking, and cleanup jobs in Java applications.
