# ZSCORE, ZMSCORE, ZCARD, and ZCOUNT in Redis Sorted Set

## 1. Problem and Objectives

Redis **Sorted Set** (often called *ZSet*) stores **unique members** and attaches a **floating-point score** to each member. Redis uses the score to sort in ascending order; if two members have the same score, their order is determined by the lexicographical order of the member bytes. Thus, a single data structure can serve leaderboards, priority queues, time indexes, and range queries.

For example, a game system has a scoreboard:

| Member | Score |
|---|---:|
| `player:lan` | 120 |
| `player:an` | 90 |
| `player:binh` | 120 |
| `player:chi` | 75 |

The application needs to answer four questions:

- "What is `player:lan`'s score?" → `ZSCORE`.
- "What are the scores of `player:lan`, `player:chi`, and a player who does not exist?" → `ZMSCORE`.
- "How many players are on the leaderboard?" → `ZCARD`.
- "How many players have scores from 90 to 120?" → `ZCOUNT`.

All four commands **read** data and do not modify scores or members. They differ in target, result semantics, complexity, and how missing cases are handled.

After this lesson, you will be able to:

1. Use the correct syntax and interpret responses for `ZSCORE`, `ZMSCORE`, `ZCARD`, and `ZCOUNT`.
2. Distinguish an absent member, an empty set, a score of `0`, and a count of `0`.
3. Interpret **closed/open bounds**, `-inf`, and `+inf` in score-range queries.
4. Estimate the complexity of each command and know when to use other query commands.
5. Write a Java client using Jedis, handling nullable values, TTL, floating-point scores, and Redis Cluster.
6. Apply them to leaderboards, time-based schedules, priorities, and performance measurement problems.

## 2. Background: Member, Score, and Cardinality

A Sorted Set is **one Redis key** holding many `member → score` pairs. Members do not duplicate within the same key: calling `ZADD` again for the same member updates its score instead of creating a second copy.

~~~text
Key: app:lab:leaderboard:season-1
Type: zset

  "player:chi"  ->  75
  "player:an"   ->  90
  "player:binh" -> 120
  "player:lan"  -> 120
~~~

**Score** determines ordering, while members still need stable IDs. Redis does not inherently understand that `player:an` means "An" in a Java model, nor whether `120` is money, reward points, or a timestamp. Measurement units, business meaning, and write permissions are part of the data contract defined by the application.

| Term | Explanation | Example |
|---|---|---|
| Key | Name of the Sorted Set | `app:lab:leaderboard:season-1` |
| Member | Unique identifier within the ZSet | `player:lan` |
| Score | Floating-point value attached to the member | `120` |
| Cardinality | Number of distinct members in the ZSet | `4` |
| Rank | 0-based position in Sorted Set order | Readable via `ZRANK`, outside the main scope of this lesson |
| Score range | Interval of scores used to filter or count | From 90 to 120 |

One member can appear in multiple different ZSets, such as `season-1` and `season-2`. Uniqueness applies only within a single key.

### 2.1. Initializing Practice Data

Use only a Redis instance dedicated to learning. Choose keys prefixed with `app:lab:` to avoid affecting application data:

~~~redis
DEL app:lab:leaderboard:season-1
ZADD app:lab:leaderboard:season-1 120 player:lan 90 player:an 120 player:binh 75 player:chi
TYPE app:lab:leaderboard:season-1
ZCARD app:lab:leaderboard:season-1
~~~

Expected output:

~~~text
(integer) 4                 # ZADD result if key was absent initially
zset                        # TYPE result
(integer) 4                 # ZCARD result
~~~

In practice `redis-cli` prints each command's output separately, and formatting may vary. The result of `DEL` is 0 or 1 depending on whether the key existed before the run.

Updating the score of an existing member:

~~~redis
ZADD app:lab:leaderboard:season-1 125 player:lan
ZCARD app:lab:leaderboard:season-1
~~~

`ZCARD` still returns `4`. By default, `ZADD` returns **the number of newly added members**, so updating `player:lan`'s score can return `0`, even though the score changed to `125`. This is the difference between "number of added members" and "number of modified members".

To keep subsequent examples consistent, reset the score back to 120:

~~~redis
ZADD app:lab:leaderboard:season-1 120 player:lan
~~~

## 3. ZSCORE — Reading One Member's Score

### 3.1. Syntax

~~~redis
ZSCORE key member
~~~

`ZSCORE` returns the **score of a single member** in the Sorted Set. This is a fast lookup when the application already knows the member ID and only needs its score, without loading the whole ZSet.

~~~redis
ZSCORE app:lab:leaderboard:season-1 player:lan
ZSCORE app:lab:leaderboard:season-1 player:chi
ZSCORE app:lab:leaderboard:season-1 player:unknown
~~~

Corresponding results:

~~~text
"120"
"75"
(nil)
~~~

Tools and protocols may display `120` as a string or another RESP-compatible representation. Distinguish the logical value **numeric score** from the wire reply representation.

If the member **is absent** or the ZSet key **does not exist**, `ZSCORE` returns **nil/null**. It does not return `0` to represent a missing member.

### 3.2. Score 0 Differs from a Non-Existent Member

~~~redis
ZADD app:lab:leaderboard:season-1 0 player:new
ZSCORE app:lab:leaderboard:season-1 player:new
ZSCORE app:lab:leaderboard:season-1 player:missing
~~~

`player:new` genuinely has a score of 0, whereas `player:missing` does not exist. If Java code writes:

~~~java
double score = jedis.zscore(key, member); // Unsafe when null is returned.
~~~

it can throw a `NullPointerException` due to auto-unboxing `Double`. Receive a nullable `Double` and explicitly handle the missing-score state:

~~~java
Double score = jedis.zscore(key, member);
if (score == null) {
    // Member does not exist yet or ZSet key does not exist yet.
} else {
    // score may be 0.0; this is still an existing member.
}
~~~

If business logic must distinguish "ZSet not created yet" from "member absent in an existing ZSet", check `EXISTS key` or separate metadata. Do not infer that `nil` always means "this player was deleted from the system".

### 3.3. ZSCORE Does Not Return Rank

A score of 120 and a leaderboard rank are not the same quantity. Two players can share the same score, yet Redis still maintains a deterministic member order.

- `ZSCORE key member` returns the **score**.
- `ZRANK key member` returns the **rank in ascending score order** (if present).
- `ZREVRANK key member` returns the rank in descending score order.
- `ZRANGE` or `ZREVRANGE` retrieves a list of members in order, optionally with scores depending on syntax.

If the question is "what place are they in?", use the appropriate rank command rather than guessing rank from `ZSCORE`.

## 4. ZMSCORE — Reading Multiple Members' Scores in One Call

### 4.1. Syntax and Version

~~~redis
ZMSCORE key member [member ...]
~~~

`ZMSCORE` was introduced in **Redis 6.2.0**. It avoids multiple network round trips when one request needs scores for several members belonging to the **same ZSet**.

~~~redis
ZMSCORE app:lab:leaderboard:season-1 player:lan player:unknown player:an player:lan
~~~

Logical result in argument order:

~~~text
1) "120"   # player:lan
2) (nil)   # player:unknown
3) "90"    # player:an
4) "120"   # player:lan queried again
~~~

**Preserves both the order and positional count of the input member list.** Querying four members produces four positions in the reply, even when two arguments repeat or a member is missing. The value at index `i` corresponds to the `i`-th member in the request.

This is an important distinction from `ZCARD` or member-list commands: `ZMSCORE` does not return member IDs alongside each score, so the application must keep the original ID list to map values accurately.

### 4.2. Duplicate Members in the Request Do Not Duplicate ZSet Entries

If the input is:

~~~text
["player:an", "player:an", "player:chi"]
~~~

`ZMSCORE` returns three scores across three positions:

~~~text
["90", "90", "75"]
~~~

The Sorted Set still holds only **one** `player:an` member. The duplication is in the **query arguments**, not in Redis storage. If duplicate positions do not need to be preserved, the application may deduplicate before sending, while keeping a mapping back to the original request if needed.

### 4.3. When to Use ZMSCORE Instead of Multiple ZSCORE Calls?

| Situation | Recommendation |
|---|---|
| Need one member's score | `ZSCORE` is sufficient |
| Need 5–50 scores from the same ZSet in one request | `ZMSCORE` is usually convenient and saves round trips |
| Need scores of members in different ZSets | Each `ZMSCORE` reads only **one** key; design multiple calls or a pipeline |
| Need all members with scores in order | `ZRANGE ... WITHSCORES` or appropriate range command |
| Only need to count members without scores | `ZCARD` or `ZCOUNT` |

`ZMSCORE` saves round trips, but is not free if a request passes hundreds of thousands of members. Huge argument lists enlarge request and response payloads, consume client memory, and can lengthen single-command execution time. Bound batch sizes according to your SLA.

### 4.4. ZMSCORE Returns Null Per Position

A missing key can cause all score positions in the reply to be nil. If the ZSet exists while some members are absent, only those corresponding positions are nil.

Do not turn nil into score 0 when business logic distinguishes "has not participated" from "currently has 0 points". For example, a leaderboard might display:

~~~text
player:an      -> 90 points
player:unknown -> not participated
player:new     -> 0 points
~~~

When the UI or API needs to distinguish these states, expose a `present` field or return a nullable score.

## 5. ZCARD — Counting All Members of a Sorted Set

### 5.1. Syntax

~~~redis
ZCARD key
~~~

`ZCARD` returns **cardinality**: the number of unique members currently in the ZSet, without reading all members or scores.

~~~redis
ZCARD app:lab:leaderboard:season-1
~~~

Following the earlier examples, the ZSet contains 5 members, including `player:new`:

~~~text
(integer) 5
~~~

`ZCARD` is **not** the sum of scores, not the number of times `ZADD` was called, and not the number of users who ever appeared historically. It is the count of members currently present in that **ZSet key**.

### 5.2. ZCARD Returns 0 When the Key Does Not Exist

~~~redis
ZCARD app:lab:leaderboard:missing-season
~~~

The result is `0` because the key does not exist. Redis does not retain an empty ZSet key as a persistent object: once the last element is removed, the ZSet key ceases to exist. Therefore, `ZCARD = 0` alone cannot distinguish:

1. The season leaderboard has not been created yet.
2. The leaderboard was created and currently has no members left.
3. The leaderboard's TTL expired or it was deleted.

When business logic needs to separate these states, use a separate metadata key or an independent source of truth, for example:

~~~text
app:season:2026:meta        -> Hash {status="OPEN", start_at="..."}
app:season:2026:leaderboard -> Sorted Set, may not exist
~~~

### 5.3. How Do ZCARD and ZCOUNT Differ?

- `ZCARD` counts **every member** in the ZSet, regardless of score.
- `ZCOUNT` counts **members whose score lies within a specified range**.

Both values match when the range covers all existing scores, for example:

~~~redis
ZCARD app:lab:leaderboard:season-1
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
~~~

When the key is valid and the dataset does not change between the two commands, the two results are equal. However, two separate calls do not form a single snapshot: if another client modifies the ZSet between calls, the numbers can differ.

## 6. ZCOUNT — Counting Members with Scores in a Range

### 6.1. Syntax and Default Bounds

~~~redis
ZCOUNT key min max
~~~

`ZCOUNT` returns the number of members whose **score falls between `min` and `max`**. By default, both bounds are **inclusive**.

With the lesson data:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 90 120
~~~

Scores in the range:

| Member | Score | Included in [90, 120]? |
|---|---:|---|
| `player:new` | 0 | No |
| `player:chi` | 75 | No |
| `player:an` | 90 | Yes |
| `player:binh` | 120 | Yes |
| `player:lan` | 120 | Yes |

The result of `ZCOUNT ... 90 120` is `3`.

**ZCOUNT counts members, not distinct scores.** Two members both having score 120 still count as two members. Thus `player:binh` and `player:lan` contribute 2 to the total count, not 1.

### 6.2. Closed and Open Bounds

To **exclude** a bound (exclusive), place `(` immediately before the number in `min` or `max`:

| Command | Mathematical Interval | Member Count on Sample Data |
|---|---|---:|
| `ZCOUNT key 90 120` | [90, 120] | 3 |
| `ZCOUNT key (90 120` | (90, 120] | 2 |
| `ZCOUNT key 90 (120` | [90, 120) | 1 |
| `ZCOUNT key (90 (120` | (90, 120) | 0 |

Note: `(` **is part of the Redis argument**, not an opening parenthesis that needs a closing one. In interactive `redis-cli`, you can run:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 (90 120
ZCOUNT app:lab:leaderboard:season-1 90 (120
ZCOUNT app:lab:leaderboard:season-1 (90 (120
~~~

In shells like bash or PowerShell, parentheses may be interpreted by shell syntax. When invoking from a terminal, quote arguments containing exclusive bounds, e.g.:

~~~bash
redis-cli ZCOUNT app:lab:leaderboard:season-1 "(90" "120"
~~~

For negative numbers, the parenthesis still goes **before** the minus sign, e.g., `(-5` means "greater than -5".

### 6.3. Unbounded Intervals with -inf and +inf

Redis accepts `-inf` and `+inf` as negative/positive infinity bounds to express unbounded intervals:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
ZCOUNT app:lab:leaderboard:season-1 -inf 90
ZCOUNT app:lab:leaderboard:season-1 120 +inf
ZCOUNT app:lab:leaderboard:season-1 (120 +inf
~~~

For a ZSet with scores 0, 75, 90, 120, 120, the results are:

| Range | Result | Interpretation |
|---|---:|---|
| `-inf +inf` | 5 | All members |
| `-inf 90` | 3 | Scores less than or equal to 90 |
| `120 +inf` | 2 | Scores greater than or equal to 120 |
| `(120 +inf` | 0 | Scores strictly greater than 120 |

A common mistake is writing `inf` or using locale-specific separators like `1,5`; follow the exact numeric syntax accepted by Redis. Score bounds must be passed in a format Redis can parse, typically using a dot for decimals.

### 6.4. Counting Invalid Ranges or Ranges with No Matching Members

If the interval cannot contain any score (e.g., `min` is greater than `max`), `ZCOUNT` returns 0 for the empty range:

~~~redis
ZCOUNT app:lab:leaderboard:season-1 200 100
ZCOUNT app:lab:leaderboard:season-1 121 130
~~~

Both return 0 on the lesson data. Yet their meanings differ: the first has inverted bounds; the second is a valid range containing no members. **Validate `min <= max` in the application** if an inverted range represents a business error, rather than silently treating it as "no results".

For a missing ZSet key, `ZCOUNT` returns 0. For a key holding another data type such as String or Hash, Redis returns a `WRONGTYPE` error, not `0`.

### 6.5. ZCOUNT Does Not Return the Member List

`ZCOUNT` returns only the **count**, not which members fall in the range. If you need the matching members, use a score-range query supported by your Redis version, such as:

~~~redis
ZRANGE app:lab:leaderboard:season-1 90 120 BYSCORE WITHSCORES
~~~

`ZRANGE ... BYSCORE` is supported under the unified syntax on newer Redis versions (Redis 6.2+); older systems may use `ZRANGEBYSCORE`. On large sets, add `LIMIT` per command syntax to cap response size.

Do not call `ZRANGE` to load all members just to count them in Java when Redis can count efficiently with `ZCOUNT`.

## 7. Quick Comparison of the Four Commands

| Command | Primary Input | Returns | When Absent | Typical Complexity |
|---|---|---|---|---|
| `ZSCORE` | One member | Member's score | `nil` | O(1) |
| `ZMSCORE` | List of M members | M scores in request order | `nil` at missing positions | O(M) |
| `ZCARD` | ZSet key | Total member count | `0` | O(1) |
| `ZCOUNT` | Min and max score | Member count in range | `0` | O(log N) |

In the table, `N` is the number of members in the ZSet, and `M` is the number of members queried in one `ZMSCORE` call. Complexities follow standard Redis command documentation; actual cost also includes network, encoding/decoding, response size, and server load.

`ZCOUNT` generally avoids scanning all N members the way calling `ZRANGE` and counting in the application would. Still, issuing thousands of different range queries per second generates significant total load.

A decision flowchart:

~~~mermaid
flowchart TD
    A["What do you need from Sorted Set?"] --> B{"Know the member(s) and want score?"}
    B -- "Yes" --> C{"One or multiple members?"}
    C -- "One" --> D["ZSCORE"]
    C -- "Multiple" --> E["ZMSCORE"]
    B -- "No" --> F{"Count all members?"}
    F -- "Yes" --> G["ZCARD"]
    F -- "No, count in score range" --> H["ZCOUNT"]
    F -- "Need list/rank" --> I["Appropriate ZRANGE / ZRANK"]
~~~

## 8. Scores Are Floating-Point: Precision and Boundary Comparisons

### 8.1. Scores Use Floating-Point Numbers

Sorted Set scores are represented by Redis as floating-point numbers with finite precision. Integer values inside the exact representable range behave more predictably. Decimal numbers such as `0.1` do not necessarily have an exact binary representation.

Example:

~~~redis
ZADD app:lab:measurements 0.1 sensor:a 0.2 sensor:b 0.3 sensor:c
ZSCORE app:lab:measurements sensor:a
ZCOUNT app:lab:measurements 0.1 0.3
~~~

When both stored values and query bounds are parsed by Redis under the same rules, results usually match intent. However, do not build business logic requiring **exact decimal addition** solely on floating-point arithmetic.

Redis `ZADD` with `INCR` and `ZINCRBY` update scores additively; across many floating-point additions, account for rounding drift and rules. `ZCOUNT` compares against the **actually stored score**, not an "ideal decimal score" expected by the application.

### 8.2. Distinguish Score = 0 from Absent Score

A member with score 0 is still counted by `ZCOUNT key 0 0`. `ZSCORE` for that member returns score 0, whereas `ZSCORE` for a missing member returns nil. Never use `0` as a sentinel for "not found".

### 8.3. Smallest-Unit Integers for Exact Business Logic

If a score represents "money" or "points with three decimal places", you can convert it to an integer **in the smallest unit** before storing the score, provided values remain within the exact integer range of floating point (such as binary64's well-known safe integer bounds from `-2^53` to `2^53`).

Example measurement scaled by 1,000:

~~~text
Business value 12.345
→ Multiply by 1,000 in application layer using exact decimal arithmetic
→ Redis score = 12345
→ On display: 12345 / 1,000 = 12.345
~~~

Do not automatically assume ZSet scores replace financial records requiring transactions, auditing, and multi-record invariants. Redis is suitable for rankings or secondary indexes; durability and exactness must be evaluated against the system's source of truth.

### 8.4. Using Timestamps as Scores

Sorted Set can act as a time index:

~~~redis
ZADD app:lab:jobs:scheduled 1735689600000 job:a
ZADD app:lab:jobs:scheduled 1735689660000 job:b
ZCOUNT app:lab:jobs:scheduled -inf 1735689600000
~~~

Here the score is a **Unix timestamp in milliseconds**, stored as a number. Millisecond timestamps for current years stay below binary64's exact integer limit. If an application uses microsecond or nanosecond timestamps over large ranges, re-evaluate precision.

`ZCOUNT` only **counts** due jobs; it neither fetches nor marks jobs as processed. If multiple workers must claim jobs safely, use an atomic fetch/delete operation and proper acknowledgment rather than calling `ZCOUNT` then `ZRANGE` assuming no contention.

## 9. TTL and Data Lifecycle

Standard Redis TTL is set **on the Sorted Set key**, not independently on each member. Example:

~~~redis
EXPIRE app:lab:leaderboard:season-1 600
TTL app:lab:leaderboard:season-1
ZSCORE app:lab:leaderboard:season-1 player:lan
ZCOUNT app:lab:leaderboard:season-1 -inf +inf
TTL app:lab:leaderboard:season-1
~~~

The four commands studied here are read commands, so by themselves they **do not extend TTL** and do not create new keys.

`ZADD` updating an existing ZSet normally preserves the key's TTL. However, if the key has already expired, a new `ZADD` can create a new ZSet key **with no TTL**; the application must apply expiration per policy.

| Key State | ZSCORE | ZMSCORE | ZCARD | ZCOUNT |
|---|---|---|---|---|
| Key exists and member matches | Returns score | Returns each score | Total members | Members in range |
| Key exists but member is absent | nil | nil at missing positions | Still counts other members | Depends on other members' scores |
| Key absent or expired | nil | All positions nil | 0 | 0 |
| Key exists as String/Hash, not ZSet | WRONGTYPE | WRONGTYPE | WRONGTYPE | WRONGTYPE |

For seasonal leaderboards, plan data retention and post-season archiving. If the ZSet is a cache rebuildable from a database, TTL can be appropriate; if it is the sole source of scores, TTL expiration can cause business data loss.

## 10. Atomicity and Consistency Perspective

Each `ZSCORE`, `ZMSCORE`, `ZCARD`, and `ZCOUNT` command is processed by Redis as an individual read operation. However, **four separate calls do not necessarily observe the exact same state** if other clients are writing.

Example:

~~~text
T1: Client A calls ZCARD → 100
T2: Client B calls ZADD for a new player → 101
T3: Client A calls ZCOUNT -inf +inf → 101
~~~

There is no contradiction: `ZCARD` and `ZCOUNT` ran at **two different points in time**.

If an API needs both "total players and players with at least 90 points" from the same snapshot, a read transaction or a short server-side script may be needed to group the queries. If consistency with an external database is required, the solution must also coordinate with the authoritative data source.

`ZMSCORE` fetches multiple scores **in one command**, so the score list is read at a single observation point in Redis for that command. Even so, calling `ZRANK` separately afterward may observe changed ranks.

## 11. Java/Jedis: Reading Scores, Totals, and Range Counts

### 11.1. Direct Example with Jedis

The following example uses Jedis against a practice Redis at `127.0.0.1:6379`. It assumes the project declares a compatible Jedis dependency and Redis permits the connection and commands.

~~~java
import redis.clients.jedis.Jedis;

public class SortedSetReadDemo {
    private static final String KEY = "app:lab:zset:java-demo";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.del(KEY);
            jedis.zadd(KEY, 75.0, "player:chi");
            jedis.zadd(KEY, 90.0, "player:an");
            jedis.zadd(KEY, 120.0, "player:lan");
            jedis.zadd(KEY, 120.0, "player:binh");

            Double score = jedis.zscore(KEY, "player:lan");
            Double missing = jedis.zscore(KEY, "player:unknown");

            Long total = jedis.zcard(KEY);
            Long inRange = jedis.zcount(KEY, 90.0, 120.0);

            System.out.println("Lan score: " + score);  // 120.0
            System.out.println("Missing: " + missing);   // null
            System.out.println("Total: " + total);       // 4
            System.out.println("90..120: " + inRange);   // 3

            jedis.del(KEY);
        }
    }
}
~~~

Different Jedis versions have minor differences in return types or overloads. Verify the API of the library version used by your project. `zcount(key, double, double)` expresses a **closed (inclusive) interval**; to use open bounds like `(90`, use the string-parameter overload or equivalent method supported by your client version, or dispatch the command via the appropriate API.

### 11.2. Handling Null Properly

In Java:

~~~java
Double score = jedis.zscore(KEY, "player:unknown");
if (score == null) {
    System.out.println("Member is absent");
} else if (score == 0.0) {
    System.out.println("Member exists and has zero score");
} else {
    System.out.println("Member score: " + score);
}
~~~

When distinguishing an absent member from a score of 0, use nullable wrapper types or `Optional` rather than coercing null to primitive `double`. Do not serialize a missing score into JSON as 0 merely because a mapper defaults `double` fields.

### 11.3. Reading Multiple Scores in One Request

When your Jedis version supports `zmscore`, the usage pattern is:

~~~text
inputMembers = ["player:lan", "player:unknown", "player:an"]
scores       = ZMSCORE(KEY, inputMembers)
             = [120, null, 90]

map:
  player:lan     -> 120
  player:unknown -> null
  player:an      -> 90
~~~

This is **pseudocode illustrating order and pairing**, not compilable Java code. Be sure to handle `null` positionally and retain the original member list; do not filter nulls out of the result before pairing, as that shifts indices.

If the library does not support `ZMSCORE` yet, upgrade the client when appropriate or pipeline multiple `ZSCORE` calls to reduce round trips (noting that pipelining alone does not guarantee an atomic snapshot). Avoid crafting raw RESP commands manually unless actually implementing a Redis client.

## 12. With Redis Cluster and Multiple Nodes

All four commands—`ZSCORE`, `ZMSCORE`, `ZCARD`, and `ZCOUNT`—operate on **one Redis key per call**. In Redis Cluster, a cluster-aware client routes the request to the node holding that key's hash slot. There is no multi-key same-slot requirement within any of these four commands themselves.

However:

- If a feature reads multiple distinct leaderboards, each key may sit on a different slot/node; a single `ZMSCORE` **cannot** read across multiple keys.
- If merging data across ZSets is needed, appropriate multi-key commands exist, subject to Cluster hash-slot constraints.
- A very hot ZSet key still maps to a single slot, so packing millions of members into one key does not distribute load evenly across shards.
- When multiple leaderboards are needed, design clear namespaces such as `game:season:2026:region:vn:leaderboard` and consider business-aligned partitioning.

**Performance note:** `ZCARD` is small and fast, yet an extremely high call rate can still create a hotspot. `ZMSCORE` reduces round trips when reading multiple members **in the same ZSet**, not by sharding one key across nodes.

## 13. Memory, Performance, and High-Load Conditions

### 13.1. Complexity vs. Application Response Time

Even though `ZSCORE` and `ZCARD` are O(1), total latency observed from Java includes:

~~~text
Waiting for a connection from the pool
+ sending request over the network
+ waiting for Redis to finish queued commands ahead
+ command execution time
+ receiving the response
+ decoding and processing in the application
~~~

A `ZSCORE` taking 200 ms in the application does not necessarily mean Redis spent 200 ms executing it. The connection pool may be saturated, Redis may be blocked by an expensive command, the network may be unstable, or response handling may be delayed.

### 13.2. Useful Observation Commands

~~~redis
TYPE app:lab:leaderboard:season-1
ZCARD app:lab:leaderboard:season-1
MEMORY USAGE app:lab:leaderboard:season-1
INFO commandstats
INFO clients
SLOWLOG GET 10
~~~

- `TYPE` confirms the key is `zset`.
- `ZCARD` gives the member count.
- `MEMORY USAGE` estimates Redis RAM used by the key and its structure, not just member name lengths.
- `INFO commandstats` aggregates call counts and execution time by command type.
- `SLOWLOG` records commands exceeding the server execution-time threshold, excluding network time.

Appropriate ACL permissions are required for `INFO`, `SLOWLOG`, or `MEMORY USAGE`. Do not call full `ZRANGE` or repeated `ZSCAN` just to "inspect data" on huge ZSets; if scanning is necessary, iterate with `ZSCAN` using cursors while accepting possible duplicates and non-snapshot behavior during concurrent writes.

### 13.3. When Counting Results Mislead

| Symptom | Common Cause | What to Check |
|---|---|---|
| `ZSCORE` returns nil though score existed | Member removed, wrong ID/key, TTL expired, or read wrong node | `TYPE`, `TTL`, namespace, normalized ID |
| `ZMSCORE` returns fewer "real" scores than requested | Null positions from missing members | Pair by index, do not drop nulls |
| `ZCARD` did not increase after `ZADD` | `ZADD` only updated an existing member's score | Check member ID, `ZSCORE` |
| `ZCOUNT 90 120` equals 3 despite only two score values 90 and 120 | Counts **members**, not distinct scores | Inspect members sharing the same score |
| `ZCOUNT 90 (120` is lower than expected | Bound 120 is excluded | Check `(` in arguments |
| `ZCOUNT -inf +inf` differs from `ZCARD` across two calls | Concurrent writer or expiration between calls | Read in a single snapshot if consistency is needed |
| `ZCOUNT` returns 0 despite recent data | Wrong score unit, inverted bounds, wrong key, TTL | Check score units, sample `ZSCORE`, `ZCARD` |
| `WRONGTYPE` | Key holds String, Set, or Hash | `TYPE key`, schema version |

## 14. Real-World Design Scenarios

### 14.1. Tournament Leaderboard

A game stores `season:2026:rank` with player IDs as members and total points as scores. When a user opens their profile:

- `ZSCORE` fetches the player's score.
- `ZMSCORE` fetches scores for the group of friends shown on screen.
- `ZCARD` shows total tournament participants.
- `ZCOUNT 1000 +inf` shows how many players have 1,000 points or more.

To display the **top 10**, use `ZREVRANGE` or `ZRANGE ... REV` with an appropriate range, not `ZCOUNT` or `ZSCORE`. When multiple users tie in score, define business ranking rules clearly; Redis's lexicographical member order is not necessarily the product's "tie-rank" rule.

### 14.2. Time-Based Job Index

A system maintains `jobs:scheduled` with scores as run times in epoch milliseconds. It can run:

~~~redis
ZCOUNT jobs:scheduled -inf 1735689600000
~~~

to see how many jobs are due at a check point. To run jobs, workers must claim them safely, because two workers checking `ZCOUNT` see the same count without reserving any job.

### 14.3. Tiering Users by Score Range

A loyalty service stores current points as scores:

~~~redis
ZCOUNT loyalty:members 0 99
ZCOUNT loyalty:members 100 499
ZCOUNT loyalty:members 500 +inf
~~~

If the tiers are `[0,99]`, `[100,499]`, and `[500,+inf]`, the ranges do not overlap for **integer scores**. However, if fractional points exist, values like 99.5 fall between 99 and 100 and belong to no tier. In that case, define half-open bounds `[0,100)`, `[100,500)`, `[500,+inf)` to cover the full domain per policy.

Corresponding commands:

~~~redis
ZCOUNT loyalty:members 0 (100
ZCOUNT loyalty:members 100 (500
ZCOUNT loyalty:members 500 +inf
~~~

If negative scores or unbounded values can occur in the data domain, define explicit policies; do not assume all scores are non-negative if the application can deduct points.

### 14.4. Tracking "Seen" Items Without Ordering

If business logic only checks set membership without needing a score or ordering, a Redis **Set** with `SISMEMBER`/`SCARD` is usually simpler. Sorted Set is appropriate when scores carry real meaning like timestamps or ranking points; adding dummy scores just to use `ZCARD` introduces unnecessary complexity.

## 15. Step-by-Step Practice Exercises

The following exercises assume practice data is cleared before initialization; run on a dedicated Redis instance. Prefix keys with `app:lab:`.

### Exercise 1 — Single Score, Multiple Scores, Absent Member

~~~redis
DEL app:lab:zset:exercise
ZADD app:lab:zset:exercise 10 alice 20 bob 20 carol 0 dave
ZSCORE app:lab:zset:exercise alice
ZSCORE app:lab:zset:exercise dave
ZSCORE app:lab:zset:exercise missing
ZMSCORE app:lab:zset:exercise bob missing alice bob
~~~

Task: explain why `dave` has score 0 while `missing` returns nil; write out the `ZMSCORE` result list positionally and explain why `bob` appears twice in the result even though there is only one `bob` member in the ZSet.

### Exercise 2 — Total Count and Range Count

~~~redis
ZCARD app:lab:zset:exercise
ZCOUNT app:lab:zset:exercise 10 20
ZCOUNT app:lab:zset:exercise (10 20
ZCOUNT app:lab:zset:exercise 10 (20
ZCOUNT app:lab:zset:exercise -inf +inf
~~~

Expected with Exercise 1 data:

| Command | Result |
|---|---:|
| `ZCARD` | 4 |
| `ZCOUNT 10 20` | 3 |
| `ZCOUNT (10 20` | 2 |
| `ZCOUNT 10 (20` | 1 |
| `ZCOUNT -inf +inf` | 4 |

Explain the effect of `bob` and `carol` sharing score 20. Why does `ZCOUNT` not count "distinct score levels"?

### Exercise 3 — Updating Score Does Not Add a Member

~~~redis
ZADD app:lab:zset:exercise 25 alice
ZCARD app:lab:zset:exercise
ZSCORE app:lab:zset:exercise alice
ZCOUNT app:lab:zset:exercise 20 +inf
~~~

Task: explain why `ZCARD` remains unchanged after updating `alice`; distinguish member count from number of score updates.

### Exercise 4 — Open Bounds and Floating Point

~~~redis
DEL app:lab:zset:decimal
ZADD app:lab:zset:decimal 0.1 a 0.2 b 0.3 c
ZCOUNT app:lab:zset:decimal 0.1 0.3
ZCOUNT app:lab:zset:decimal (0.1 (0.3
ZCOUNT app:lab:zset:decimal 0.2 +inf
~~~

Task: explain the results based on bounds. Then assume scores were computed through repeated floating-point additions; state why you must inspect actual `ZSCORE` values and control rounding units before relying on a boundary like `0.3`.

### Exercise 5 — Java and Null Members

Use `SortedSetReadDemo` from Section 11. Change `player:lan` to `player:unknown` and observe how Java `Double` returns null; test a member with score exactly 0. Write checks that handle both states properly instead of converting null to 0.

### Exercise 6 — Statistics API Design

An API returns:

~~~json
{
  "totalPlayers": 10500,
  "playersAtLeast1000": 2300,
  "friendScores": {
    "u1": 1200,
    "u2": null,
    "u3": 850
  }
}
~~~

Select the Redis command for each field and explain when a consistent snapshot is required so `totalPlayers` and `playersAtLeast1000` are not computed at two different points in time. Propose how to limit the number of queried friends so requests do not grow too large.

## 16. Self-Check Questions

1. What does `ZSCORE` return when a member does not exist? Why is that different from a score of 0?
2. Does `ZMSCORE` preserve input order and positional count in its reply?
3. If a `ZMSCORE` request lists the same member twice, does the ZSet create a duplicate of that member?
4. Does `ZCARD` measure the number of members or the sum of scores?
5. Why can `ZCARD` return 0 when a key was deleted or its TTL expired?
6. Does `ZCOUNT key 90 120` include members with score exactly 90 and 120?
7. What syntax expresses the interval `(90, 120]`? What syntax expresses `[90, 120)`?
8. How does `ZCOUNT key -inf +inf` relate to `ZCARD key` when data does not change?
9. Does `ZCOUNT` count distinct scores or members in the range?
10. Which command is appropriate to find the top 10? Why not use `ZCOUNT`?
11. Why can floating-point scores prevent boundary conditions from matching an "ideal" decimal value?
12. If `ZCARD` and `ZCOUNT` over the full range return different counts, what might have happened between the two commands?
13. Do these commands in Redis Cluster require multiple keys in the same hash slot? When do multi-ZSet problems introduce that constraint?
14. Name a scenario where Redis Set is more appropriate than Sorted Set.

**Key takeaway:** `ZSCORE` reads **one** member's score; `ZMSCORE` reads **multiple** members' scores in request order; `ZCARD` counts **all** members; `ZCOUNT` counts members **within a score range** using explicit closed/open bounds. When designing APIs on Redis Sorted Set, distinguish score 0 from nil, cardinality from scores, floating-point precision from business expectations, and individual reads from a consistent snapshot.
