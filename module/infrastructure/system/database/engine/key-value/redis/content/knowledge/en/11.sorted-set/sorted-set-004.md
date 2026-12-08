# ZRANGE by Rank, Score, and Lexicographical Order

Redis **Sorted Set (ZSet)** stores **unique members**, each attached to a floating-point **score**. Redis sorts in ascending order by score; if multiple members share the same score, they are ordered by the **lexicographical order of the member bytes**. Therefore, Sorted Set fits leaderboards, score-range queries, chronological event lists, and ordered lists.

`ZRANGE` is the command for reading a range of elements from a Sorted Set. Crucially, starting with **Redis 6.2**, `ZRANGE` does not only read by **rank**, but also supports reading by **score range (BYSCORE)** and **lexicographical range (BYLEX)**. Combined with `REV`, `LIMIT`, and `WITHSCORES`, a single command handles many query patterns. However, confusing **rank with score**, reversing the bounds incorrectly with `REV`, or using `BYLEX` across different scores will produce unexpected results.

This lesson belongs to the **Sorted Set** chapter of module `DATABASE_ENGINE_KEY_VALUE_REDIS`. After this lesson, learners should choose the right `ZRANGE` mode, calculate inclusive/exclusive bounds, handle tied scores, paginate, and measure load. The examples support learning key design, TTL, caching, transactions, replication, Redis Cluster, and Java applications.

## 1. Data Model and How Redis Orders Members

Suppose a course has five students and their scores:

| Member | Score |
| --- | ---: |
| `anna` | 70 |
| `binh` | 90 |
| `chi` | 90 |
| `dung` | 95 |
| `ha` | 100 |

Create the data in Redis CLI on a dedicated practice environment:

```redis
DEL lab:zrange:course:42
ZADD lab:zrange:course:42 70 anna 90 binh 90 chi 95 dung 100 ha
ZCARD lab:zrange:course:42
ZRANGE lab:zrange:course:42 0 -1 WITHSCORES
```

`ZCARD` returns **5**. `ZRANGE 0 -1 WITHSCORES` returns in order: **anna (70), binh (90), chi (90), dung (95), ha (100)**.

```text
Ascending rank   0        1        2        3        4
Member         anna     binh     chi      dung     ha
Score           70       90       90       95      100
                         └── Two equal scores ───┘
                             binh comes before chi
```

Two members sharing score 90 are not ordered randomly: in byte lexicographical order, `binh` precedes `chi`. Redis distinguishes uppercase/lowercase and raw UTF-8 bytes; it does not apply Vietnamese language collation or application-specific accented alphabetical rules.

`ZADD` updates the score if the member already exists; **it does not create a second duplicate**. If two business records share the same name yet represent distinct entities, choose a **stable, unique ID** as the member rather than a display label.

## 2. ZRANGE Syntax and Modes

Since Redis 6.2, the general syntax is:

```text
ZRANGE key start stop [BYSCORE | BYLEX] [REV] [LIMIT offset count] [WITHSCORES]
```

Meaning of each component:

| Component | Function |
| --- | --- |
| `key` | Key holding the Sorted Set to read |
| `start`, `stop` | Range endpoints; meaning **depends on mode** |
| Without `BYSCORE`/`BYLEX` | Interprets `start` and `stop` as **rank indices** (default) |
| `BYSCORE` | Interprets endpoints as **min/max scores**, or reversed if `REV` is present |
| `BYLEX` | Interprets endpoints as **lexicographical member bounds**, or reversed if `REV` is present |
| `REV` | Reads in **descending order**, changing how the two endpoints are interpreted |
| `LIMIT offset count` | Skips `offset` elements and returns at most `count` elements in `BYSCORE` or `BYLEX` mode |
| `WITHSCORES` | Returns both members and their scores |

**Syntax restrictions to remember:**

- `BYSCORE` and `BYLEX` are **mutually exclusive**; one call cannot filter by both score and lexicographical bounds simultaneously.
- `LIMIT` works only with `BYSCORE` or `BYLEX`, **not with the default rank mode**. To paginate by rank, specify `start`/`stop` directly.
- `WITHSCORES` adds scores to the output, **without changing filtering or ordering**.
- On Redis **older than 6.2**, `ZRANGE key start stop` operates by rank; the `BYSCORE`/`BYLEX`/`REV` variants inside `ZRANGE` did not exist. Older versions used separate commands like `ZRANGEBYSCORE`, `ZRANGEBYLEX`, or `ZREVRANGE`.

You can inspect the server:

```redis
INFO server
COMMAND INFO ZRANGE
```

Check `redis_version` of the **server serving the application**, not just the local `redis-cli` version. When testing new modes on an older Redis, a recognized command like `ZRANGE` can still fail with a syntax error because the **options** are unsupported.

## 3. ZRANGE by Rank: Querying Positions on a Leaderboard

Without `BYSCORE`/`BYLEX`, `start` and `stop` are **0-based** positions in ascending score order. `stop` is **inclusive**, unlike many `substring(start, endExclusive)` functions in Java.

```redis
ZRANGE lab:zrange:course:42 0 2
ZRANGE lab:zrange:course:42 2 4 WITHSCORES
ZRANGE lab:zrange:course:42 0 -1
ZRANGE lab:zrange:course:42 -2 -1
ZRANGE lab:zrange:course:42 0 2 REV
ZRANGE lab:zrange:course:42 0 1 REV WITHSCORES
```

| Command | Returned Members in Order | Reason |
| --- | --- | --- |
| `ZRANGE k 0 2` | anna, binh, chi | First three ranks ascending |
| `ZRANGE k 2 4` | chi, dung, ha | Ranks 2 to 4, including rank 4 |
| `ZRANGE k 0 -1` | anna, binh, chi, dung, ha | `-1` is the last element |
| `ZRANGE k -2 -1` | dung, ha | Last two elements ascending |
| `ZRANGE k 0 2 REV` | ha, dung, chi | First three ranks **descending** |
| `ZRANGE k 0 1 REV` | ha, dung | Two highest-scoring members |

In the table, `k` is shorthand for `lab:zrange:course:42`; to run the commands, use the full key name as in the Redis CLI block above.

### Negative Indices

In rank mode, `-1` denotes the last element and `-2` the second-to-last. Redis handles out-of-bounds indices gracefully and can return an empty list if no elements fall in the range:

```redis
ZRANGE lab:zrange:course:42 100 120
ZRANGE lab:zrange:course:42 3 1
ZRANGE lab:zrange:course:42 -100 -1
```

The first two commands return empty results; the last returns all five members because a very negative start index clamps to the beginning of the list. Never build application logic assuming "out-of-range indices will throw an error".

### REV When Filtering by Rank

`REV` reverses the traversal order before applying rank indices:

```text
Ascending:   anna(0) binh(1) chi(2) dung(3) ha(4)
Descending:  ha(0) dung(1) chi(2) binh(3) anna(4)
```

Hence `ZRANGE key 0 2 REV` does **not** "take the lowest three elements and reverse them"; it selects the **top three highest elements** in descending order. On equal scores, lexicographical order is also reversed: at score 90, `chi` precedes `binh` under `REV`.

To find one member's rank, use `ZRANK` or `ZREVRANK`. These commands are also 0-based; if the member does not exist, they return nil/null.

```redis
ZRANK lab:zrange:course:42 chi
ZREVRANK lab:zrange:course:42 chi
ZSCORE lab:zrange:course:42 chi
```

In the example, `ZRANK chi` is 2, `ZREVRANK chi` is also 2, and `ZSCORE chi` is 90. Those two ranks being equal here is merely a property of a five-element set, not a general rule.

## 4. ZRANGE BYSCORE: Filtering by Score Range Instead of Position

With `BYSCORE`, the two arguments are no longer positional indices but **score bounds**. By default, Redis traverses from **low score to high score**:

```redis
ZRANGE lab:zrange:course:42 90 100 BYSCORE
ZRANGE lab:zrange:course:42 90 100 BYSCORE WITHSCORES
ZRANGE lab:zrange:course:42 91 99 BYSCORE
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE
```

| Score Range | Result | Interpretation |
| --- | --- | --- |
| `90 100` | binh, chi, dung, ha | Includes both 90 and 100 |
| `91 99` | dung | Only score 95 lies in range |
| `-inf +inf` | All members in ascending score order | Unbounded at both ends |

By default, both score bounds are **inclusive**. To **exclude** a bound, add `(` directly before the number, such as `(90` (with no space in between):

```redis
ZRANGE lab:zrange:course:42 (90 100 BYSCORE
ZRANGE lab:zrange:course:42 90 (100 BYSCORE
ZRANGE lab:zrange:course:42 (90 (100 BYSCORE
```

The respective results are:

1. `(90 100` → **dung, ha**: score must be greater than 90, and may equal 100.
2. `90 (100` → **binh, chi, dung**: allows 90 but must be less than 100.
3. `(90 (100` → **dung**: must be greater than 90 and less than 100.

### REV with BYSCORE: Swap the Order of the Two Bounds Too

**This is a frequent syntax/semantic mistake:** with `BYSCORE REV`, the first argument must be the **maximum score**, and the second argument must be the **minimum score**:

```redis
ZRANGE lab:zrange:course:42 100 90 BYSCORE REV
ZRANGE lab:zrange:course:42 100 (90 BYSCORE REV WITHSCORES
```

The first command returns **ha, dung, chi, binh**: scores 100 → 95 → 90, with the two score-90 members in descending lexicographical order. The second excludes score 90, leaving only **ha, dung**.

Do not pass `90 100 BYSCORE REV` expecting Redis to "flip the result automatically": under `REV`, the two endpoints are interpreted as **max → min**, so that input does not express the intended range.

### LIMIT: Fetching a Slice of a Score Range

`LIMIT offset count` skips `offset` elements **after applying the range and traversal direction** and returns at most `count` elements:

```redis
ZRANGE lab:zrange:course:42 90 100 BYSCORE LIMIT 0 2
ZRANGE lab:zrange:course:42 90 100 BYSCORE LIMIT 1 2
ZRANGE lab:zrange:course:42 100 90 BYSCORE REV LIMIT 1 2
```

- `LIMIT 0 2` → **binh, chi**.
- `LIMIT 1 2` → **chi, dung**.
- `BYSCORE REV LIMIT 1 2` → **dung, chi** (skipping ha in descending order).

Here `offset` is measured in **elements skipped**, not score; `count` is the number of members to return, not a stop index. A very large offset can force Redis to traverse many elements before reaching the desired page, so offset pagination is not always optimal on massive leaderboards.

## 5. ZRANGE BYLEX: Querying in Lexicographical Order

`BYLEX` selects a range based on **member bytes**, not scores. Crucial practical rule: **only rely on BYLEX ordering when all members in the Sorted Set share the same score**. If scores differ, the underlying ordering still depends on scores, so lexicographical filtering results **are not defined with the expected meaning**.

Create a **separate** Sorted Set to practice name prefixes, all with score 0:

```redis
DEL lab:zrange:lex:names
ZADD lab:zrange:lex:names 0 alice 0 anna 0 bob 0 brian 0 clara 0 dan
ZRANGE lab:zrange:lex:names 0 -1
ZRANGE lab:zrange:lex:names - + BYLEX
```

Both read commands return: **alice, anna, bob, brian, clara, dan**.

In `BYLEX` mode:

| Symbol | Meaning |
| --- | --- |
| `-` | Lowest possible lexicographical bound |
| `+` | Highest possible lexicographical bound |
| `[x` | Inclusive member bound `x` |
| `(x` | Exclusive member bound `x` |

The `[` or `(` prefix is **part of the argument** sent to Redis; do not omit it when specifying a concrete bound. The symbols `-` and `+` do not mean negative/positive infinity scores in this mode; they are lexicographical bounds.

```redis
ZRANGE lab:zrange:lex:names [b [d BYLEX
ZRANGE lab:zrange:lex:names (bob [d BYLEX
ZRANGE lab:zrange:lex:names - [bob BYLEX
ZRANGE lab:zrange:lex:names [d [b BYLEX REV
ZRANGE lab:zrange:lex:names - + BYLEX LIMIT 2 2
```

Explanation:

| Command | Expected Result |
| --- | --- |
| `[b [d BYLEX` | **bob, brian, clara**: bound `d` is smaller than `dan`, so dan is excluded |
| `(bob [d BYLEX` | **brian, clara**: excludes the exact member bob |
| `- [bob BYLEX` | **alice, anna, bob** |
| `[d [b BYLEX REV` | **clara, brian, bob**: reverses to **upper bound first, lower bound second** |
| `- + BYLEX LIMIT 2 2` | **bob, brian** |

Note: `[b` does not just match the exact member `b`, it is a **lexicographical bound**: names starting with b such as bob and brian come after b and before d. Against `[d`, the string `dan` is **greater than** `d` because it has additional bytes, so it is excluded in the example above.

### REV with BYLEX and Vietnamese Characters

Just like `BYSCORE`, when adding `REV`, the order of the two bounds must switch to **upper bound first, lower bound second**. To read everything in descending lexicographical order:

```redis
ZRANGE lab:zrange:lex:names + - BYLEX REV
```

The result is **dan, clara, brian, bob, anna, alice**.

Redis compares members by **raw binary bytes**, without applying locale-aware collation. Accented Vietnamese letters can have multiple Unicode representations, and UTF-8 byte order does not necessarily follow the Vietnamese alphabet. If an application needs accented text search, normalization, accent stripping, or locale sorting, consider storing a precomputed **sort key** or using a database/search engine with collation support.

## 6. Side-by-Side Comparison of the Three Modes

| Goal | Example Command | What Does the Start Bound Mean? |
| --- | --- | --- |
| Get 3 lowest-scoring players | `ZRANGE k 0 2` | Rank = 0 |
| Get 3 highest-scoring players | `ZRANGE k 0 2 REV` | Rank = 0 **in descending order** |
| Get players with scores 90 to 100 | `ZRANGE k 90 100 BYSCORE` | Score min = 90 |
| Get scores 100 down to 90 | `ZRANGE k 100 90 BYSCORE REV` | Score max = 100 |
| Get members from b to before d | `ZRANGE lex [b (d BYLEX` | Lexicographical member bound `b` |
| Get members from before d down to b | `ZRANGE lex (d [b BYLEX REV` | Lexicographical upper bound `d` |
| Get 2 members after skipping 1 in score range | `ZRANGE k 90 100 BYSCORE LIMIT 1 2` | Still score min; offset is skipped element count |

`k` stands for the Sorted Set with **varying scores** from Section 1; `lex` stands for the **equal-score** Sorted Set from Section 5. `[b (d` excludes bound `d`, though in the sample data no member equals `d` literally, so the output is still bob, brian, clara. In byte-range queries, exclusive bounds remain important whenever a member's name equals the boundary value.

```mermaid
flowchart TD
    A["Need to read members from Sorted Set"] --> B{"What is the filter?"}
    B -->|"Top N position / rank page"| R["ZRANGE start stop [REV]"]
    B -->|"Numeric / timestamp range"| S["ZRANGE min max BYSCORE [REV] [LIMIT]"]
    B -->|"Byte-level name range"| L["Do members share the same score?"]
    L -->|"Yes"| X["ZRANGE min max BYLEX [REV] [LIMIT]"]
    L -->|"No"| D["Change structure or build a separate index"]
    R --> T["Need scores? WITHSCORES"]
    S --> T
    X --> T
```

## 7. Scores, Tie Order, and Precision

Redis stores Sorted Set scores as **double** floating-point numbers. Points to consider:

1. **Equal scores:** ascending order compares members by ascending byte order; `REV` reverses it. Two players on a leaderboard with the same 90 points and different IDs still have a deterministic order, though that is not necessarily the business "tie-rank" rule.
2. **Floating point:** avoid putting financial logic requiring exact decimal precision directly into doubles without conversion rules. For cumulative points, store the **smallest integer unit** inside the safe range when possible.
3. **Timestamps:** using Unix timestamps as scores works well for time-range queries. However, if multiple events share the same timestamp, their order also depends on the member. If exact origination order must be preserved, use an appropriate ID or sequence instead of relying solely on timestamps.
4. **Unique members:** `ZADD key 95 student:7` when `student:7` already exists at 70 updates that member's score. To record multiple occurrences for the same student, use another model where the member is an event ID.

Example changing a score:

```redis
ZADD lab:zrange:course:42 98 anna
ZRANGE lab:zrange:course:42 0 -1 WITHSCORES
```

After the command, `anna` moves from the lowest rank up to the 98-score region. This is one reason **rank-based pagination on mutating data is not a fixed snapshot**.

If business logic treats tied scores as shared ranks, compute display ranks properly (such as competition rank with gaps, or dense rank). `ZRANK` only reports the **position in Sorted Set order**, not all tie-ranking schemes.

## 8. Pagination with Rank, Score, and Lex

### Paginating by Rank

```redis
ZRANGE lab:zrange:course:42 0 1 REV WITHSCORES
ZRANGE lab:zrange:course:42 2 3 REV WITHSCORES
```

This is index-based pagination: page 1 covers ranks 0–1, page 2 covers ranks 2–3 in descending order. It is straightforward and fits small leaderboards or cases where drift between reads is acceptable.

**Risk:** after page 1 is read, a new member may be added or a score updated. Members can shift ranks, causing page 2 to repeat or skip an element. Redis does not automatically hold a snapshot across multiple `ZRANGE` requests. If consistent point-in-time results are required, use a snapshot/version mechanism or suitable storage.

### Paginating by Score

```redis
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE LIMIT 0 2 WITHSCORES
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE LIMIT 2 2 WITHSCORES
```

`LIMIT` is easy to use for pagination; however, as offset grows large, Redis may still have to traverse many members to reach the requested position. For large datasets, consider a **score-and-member cursor** instead of deep offsets. Even then, score alone is insufficient as a cursor when **multiple members share the same score**: using `(lastScore` to skip already-read items would also skip remaining members tied at `lastScore`.

A reliable cursor design must explicitly handle **(score, member)**, traversal direction, and concurrent updates. Applications can use score bounds and filter tied members deterministically, but cost and complexity must be measured; do not assume adding `LIMIT` yields perfect pagination.

### Paginating Lexicographically

When all members share the same score, `BYLEX` ranges can be split by lexicographical bounds; as needed, the next page can use an **exclusive** bound based on the previous page's last member:

```redis
ZRANGE lab:zrange:lex:names - + BYLEX LIMIT 0 3
ZRANGE lab:zrange:lex:names (bob + BYLEX LIMIT 0 3
```

The first page returns **alice, anna, bob**; the next page returns **brian, clara, dan**. This avoids re-scanning from the start to resume right after a member, though it still does not create a snapshot if the list is concurrently modified.

## 9. Data Types, TTL, and Operational Costs

`ZRANGE` is a **read command**. It does not modify scores, add/remove members, or **extend the key's TTL**. `ZADD` on an existing Sorted Set normally **preserves TTL** without refreshing it. If the Sorted Set already expired and `ZADD` recreates the key, the new key does not inherit the old TTL.

```redis
DEL lab:zrange:ttl
ZADD lab:zrange:ttl 10 a 20 b
EXPIRE lab:zrange:ttl 120
TTL lab:zrange:ttl
ZRANGE lab:zrange:ttl 0 -1 WITHSCORES
TTL lab:zrange:ttl
ZADD lab:zrange:ttl 30 c
TTL lab:zrange:ttl
```

TTL continues counting down from 120 seconds. When a key is deleted, expired, or evicted, `ZRANGE` returns an empty result; from that result alone you cannot tell "missing key" apart from "key exists with no members in range". Check `EXISTS`, `TYPE`, `ZCARD`, and `TTL` when diagnosing.

**Limits and performance:**

- For `ZRANGE` returning M members, Redis typically describes complexity as roughly **O(log N + M)** for N members; total time also depends on returned bytes and network cost.
- `WITHSCORES` increases response payload size, so omit it when the API only needs members.
- `LIMIT` with very large offsets can still spend effort traversing many elements; benchmark with realistic data distributions.
- `ZRANGE ... 0 -1` or `BYSCORE -inf +inf` can return the **entire** Sorted Set. Do not pull millions of members into Java when only Top N or a small slice is needed.
- A massive/hot Sorted Set key still sits on **one hash slot** in Redis Cluster. Distributing reads across multiple Java instances does not automatically shard one key across primaries.
- Scores in Redis are not automatically linked to primary database records. If Redis acts as a leaderboard cache, maintain a rebuild/sync strategy when source data changes or Redis fails over.

Useful inspection commands on lab Redis:

```redis
TYPE lab:zrange:course:42
ZCARD lab:zrange:course:42
ZSCORE lab:zrange:course:42 anna
MEMORY USAGE lab:zrange:course:42
INFO memory
INFO stats
```

`MEMORY USAGE` estimates RAM used by the key; `INFO` provides server-wide metrics. Also measure p95/p99 latency and response sizes in the Java application. `SLOWLOG` helps locate slow server commands but does not measure full network time between Java and Redis.

## 10. Java Integration and API Design

For example, a Java API needs the Top 3 highest-scoring students. You can run:

```redis
ZRANGE lab:zrange:course:42 0 2 REV WITHSCORES
```

In Jedis or Lettuce, most modern libraries support rank-based Sorted Set operations; APIs for extended `ZRANGE` with `BYSCORE`/`BYLEX` may vary by SDK version. Before integrating, verify **Redis server ≥ 6.2** and check that your client version exposes matching methods rather than assuming Redis CLI syntax translates identically to Java method names.

Minimal Java example with **JedisPooled** for **rank** mode (the Jedis dependency must be compatible with the project's JDK):

```java
import java.util.List;
import redis.clients.jedis.JedisPooled;

public class SortedSetRankDemo {
    public static void main(String[] args) {
        String key = "lab:zrange:java:leaderboard";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.zadd(key, 70.0, "anna");
            redis.zadd(key, 90.0, "binh");
            redis.zadd(key, 95.0, "dung");

            List<String> ascending = redis.zrange(key, 0, 2);
            System.out.println(ascending);  // [anna, binh, dung]
            System.out.println(redis.zscore(key, "binh")); // 90.0
            System.out.println(redis.zcard(key));         // 3

            redis.del(key);
        }
    }
}
```

This code assumes a Jedis version where `zrange(String, long, long)` returns `List<String>`; signatures or return types in some older Jedis versions may differ, so adjust to your actual dependency. Newer commands can use dedicated APIs for score/lex range parameters if supported by your client version. Do not try to concatenate Redis CLI syntax into SQL-style strings or assume old `zrange` APIs accept `BYSCORE`/`BYLEX`.

### What Should a Top-N Endpoint Watch Out For?

- **Cap N:** accept `limit` from requests but enforce an upper bound, validate integers, and handle 0/negative values.
- **Fetch scores only when needed:** request `WITHSCORES` only if the API actually displays scores.
- **Member naming:** store stable IDs like `student:7` and batch-load profile details; never treat mutable display names as unique keys.
- **Tied ranks:** Redis orders tied scores by member bytes. If the UI requires "tied ranks", compute business rank rules explicitly.
- **Source of truth:** a Redis leaderboard may be rebuildable from a database; define sync and error-handling flows when updating scores.
- **Network failures and replicas:** data read from a replica may lag behind the primary; choosing read endpoints affects freshness.

## 11. Comprehensive ZRANGE Lab

Run only on a Redis instance **dedicated to practice**. If using Docker without exposing Redis to the host:

```bash
docker pull redis:7.4
docker run --name redis-zrange-lab --rm -d redis:7.4
docker exec redis-zrange-lab redis-cli PING
docker exec -it redis-zrange-lab redis-cli
```

Enter the `redis` blocks below in the interactive CLI session opened by the final command. Redis 7.4 supports the unified `ZRANGE` syntax; Java is not needed to complete the lab. If the container name conflicts, verify you are targeting your own lab container before stopping or modifying it. This example creates no persistent volumes; lab data is ephemeral.

### Exercise A — Initialize and Read by Rank

```redis
DEL lab:zrange:exercise:rank
ZADD lab:zrange:exercise:rank 60 student:2 90 student:7 90 student:8 100 student:9
ZRANGE lab:zrange:exercise:rank 0 -1 WITHSCORES
ZRANGE lab:zrange:exercise:rank 0 1
ZRANGE lab:zrange:exercise:rank 0 1 REV
ZRANGE lab:zrange:exercise:rank -2 -1
```

**Expected:** ascending order is `student:2` (60), `student:7` (90), `student:8` (90), `student:9` (100). `0 1` returns `student:2` and `student:7`; `0 1 REV` returns `student:9` and `student:8`; `-2 -1` returns `student:8` and `student:9`.

### Exercise B — Score Range and Exclusive Bounds

```redis
ZRANGE lab:zrange:exercise:rank 90 100 BYSCORE
ZRANGE lab:zrange:exercise:rank (90 100 BYSCORE
ZRANGE lab:zrange:exercise:rank 100 90 BYSCORE REV
ZRANGE lab:zrange:exercise:rank 90 100 BYSCORE LIMIT 1 2
```

**Expected:** respectively **[student:7, student:8, student:9]**, **[student:9]**, **[student:9, student:8, student:7]**, and **[student:8, student:9]**.

### Exercise C — Lexicographical Range on Equal-Score Data

```redis
DEL lab:zrange:exercise:lex
ZADD lab:zrange:exercise:lex 0 apple 0 apricot 0 banana 0 berry 0 cherry 0 date
ZRANGE lab:zrange:exercise:lex - + BYLEX
ZRANGE lab:zrange:exercise:lex [b [d BYLEX
ZRANGE lab:zrange:exercise:lex (banana [d BYLEX
ZRANGE lab:zrange:exercise:lex [d [b BYLEX REV
```

**Expected:** full list `apple, apricot, banana, berry, cherry, date`; `[b [d` returns `banana, berry, cherry`; excluding `banana` leaves `berry, cherry`; descending `[d [b REV` returns `cherry, berry, banana`.

### Exercise D — Comparing TTL and Non-Existent Keys

```redis
DEL lab:zrange:exercise:ttl
ZADD lab:zrange:exercise:ttl 10 a 20 b
EXPIRE lab:zrange:exercise:ttl 90
ZRANGE lab:zrange:exercise:ttl 0 -1 WITHSCORES
TTL lab:zrange:exercise:ttl
ZRANGE lab:zrange:exercise:missing 0 -1
TYPE lab:zrange:exercise:missing
```

`TTL` on the existing key counts down from near 90; querying the missing key returns an empty array and `TYPE` returns `none`. Do not mistake an empty result for an error or "zero scores".

### Scoped Lab Cleanup

```redis
UNLINK lab:zrange:course:42 lab:zrange:lex:names lab:zrange:ttl lab:zrange:java:leaderboard lab:zrange:exercise:rank lab:zrange:exercise:lex lab:zrange:exercise:ttl lab:zrange:exercise:missing
```

`UNLINK` removes only the listed keys; the return count may be smaller than the number of names if some keys are already missing or expired. Never run `FLUSHDB`/`FLUSHALL` on a shared Redis. Exit the CLI with `exit`, and if you started the lab Docker container, stop it with `docker stop redis-zrange-lab` on the host terminal.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Common Cause | Check and Fix |
| --- | --- | --- |
| `ZRANGE k 90 100` returns empty | Without `BYSCORE`, 90 and 100 are **ranks**, not scores | Add `BYSCORE` to filter by score |
| `BYSCORE REV` returns empty | Passed `min max` as ascending instead of `max min` | Swap the two bounds when using `REV` |
| `BYLEX` returns unexpected items | Members have different scores | Use BYLEX only on equal-score ZSets or change the data model |
| Drops tied members during pagination | Cursor saved only score and used an exclusive bound | Design cursor with **score + member** and test ties |
| `LIMIT` fails with error | Used in rank mode, or invalid offset/count | Use `start stop` for rank; `LIMIT` only with BYSCORE/BYLEX |
| `ZRANGE ... REV` fails with syntax error | Redis server older than 6.2 | Check `INFO server` and client version |
| Two players with same score have different ranks | Redis breaks ties using member bytes | Build business tie-ranking rules if needed |
| Vietnamese names do not sort as expected | UTF-8 byte comparison, not Vietnamese collation | Normalize/generate sort keys or use a collation-aware DB/search |
| Page 2 repeats or skips elements | Scores/ranks changed between requests | Use snapshots/versioning if consistency is required |
| Java API responds slowly | Fetching `0 -1`, huge offsets, or oversized payloads | Limit result sizes, measure memory and latency |
| Command returns `WRONGTYPE` | Key holds String/Hash/Set instead of Sorted Set | Run `TYPE key` and verify key naming conventions |
| Empty result right after an update | Key expired, evicted, lagging replica read, or wrong Redis instance | Check `EXISTS`, `TTL`, `INFO replication`, and endpoint |

## 13. Self-Check Questions

1. Why does `ZRANGE k 0 2` return three elements instead of two? How does it differ from Java's `subList(0, 2)`?
2. Does `ZRANGE k 0 2 REV` return the Top 3 highest scores or the 3 lowest scores reversed?
3. Given two members `binh` and `chi` both with score 90, how does their order differ between default `ZRANGE` and `REV`?
4. How do you query members with scores **greater than** 90 and **less than or equal to** 100?
5. Why is `ZRANGE k 90 100 BYSCORE REV` not equivalent to `ZRANGE k 100 90 BYSCORE REV`?
6. In `BYLEX`, what do `-`/`+` and `[b`/`(b` mean? Why must members share the same score?
7. A Sorted Set uses Unix timestamps as scores to store events. If two events share the same timestamp, how does Redis order them? What extra data is needed to guarantee business ordering?
8. What issues can `LIMIT 100000 10` face? Why is a score-only cursor insufficient when multiple members share the same score?
9. If Redis does not support `ZRANGE BYSCORE`, what version threshold should you check and what legacy commands can you consider?
10. When an API reads results from a Redis replica, what can happen right after a score is updated on the primary?

**Key takeaway:** `ZRANGE` has three reading modes: **rank** (default), **BYSCORE** (numeric), and **BYLEX** (by member, requiring equal-score data). In rank mode, `start/stop` are **0-based positions inclusive of stop**; in `BYSCORE` and `BYLEX`, they are **range bounds** supporting exclusion syntax. `REV` reverses order and also requires **upper bound first, lower bound second** for score/lex ranges. `LIMIT` applies only to score/lex modes, while `WITHSCORES` includes scores. Choosing the right mode and bounding response sizes are fundamental to building leaderboards, time-range queries, and stable Java applications.
