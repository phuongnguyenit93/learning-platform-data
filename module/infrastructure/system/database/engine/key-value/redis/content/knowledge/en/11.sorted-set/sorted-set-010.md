# Score Precision and Tie-Breaking Rules in Redis Sorted Set

Redis **Sorted Set (ZSet)** stores unique **members**, each having a **score** for ordering. This structure fits leaderboards, scorecards, priority queues, task schedules, top-k queries, and score-range lookups. However, when an application requires fair ordering or high-precision scores, two core subtleties emerge:

- **Scores** are stored by Redis as **IEEE 754 binary64 (double)**. Not every decimal fraction or every 64-bit integer has an exact representation.
- When two members have **equal scores**, Redis **sorts by the binary lexicographical order of the member strings**, not by insertion order and not by Vietnamese dictionary collation.

This lesson belongs to the **Sorted Set** chapter of the Redis module. It guides score and tie-breaking design aligned with business rules, covering leaderboards and schedulers through Java clients, Redis Cluster, TTL, persistence, and performance diagnostics.

## 1. Data Model and How Redis Orders Elements

Common syntax:

~~~redis
ZADD key [NX|XX] [GT|LT] [CH] [INCR] score member [score member ...]
~~~

Example:

~~~bash
redis-cli DEL lab:zset:basic
redis-cli ZADD lab:zset:basic 250 alice 180 bob 250 carol 300 dave
redis-cli ZRANGE lab:zset:basic 0 -1 WITHSCORES
~~~

Ascending order by **(score, member)** pair:

~~~text
Member     Score
bob          180
alice        250
carol        250
dave         300
~~~

Key distinctions:

1. **Members are unique** inside a Sorted Set; re-adding the same member updates its score (unless restricted by options) rather than creating a duplicate.
2. **Scores are not unique**; multiple members can share the same score.
3. Primary sort key is the **numeric value of score**. Secondary sort key is the **member's byte sequence** on tied scores.
4. **ZRANGE** defaults to ascending order, while **ZRANGE ... REV** reverses both score and member order.
5. Score is not a timestamp or insertion sequence unless the application explicitly encodes such a value.

~~~mermaid
flowchart TD
    A["Compare two members A and B"] --> B{"Do scores differ?"}
    B -->|Yes| C["Compare floating-point scores"]
    B -->|No| D["Compare member bytes"]
    C --> E["Establish ascending or descending position"]
    D --> E
~~~

**Never confuse Sorted Set with an insertion-ordered list.** Even if alice is added after carol while both have 250 points, Redis still places alice before carol in ascending order.

## 2. Score Precision: IEEE 754 binary64

### 2.1. Decimal Numbers Do Not Always Have Exact Binary Representations

Binary64 has finite precision. Numbers like 0.5 or 0.25 are exact; **0.1** and **0.2** generally cannot be represented with complete exactness in finite binary.

A common pitfall:

~~~bash
redis-cli DEL lab:zset:decimal
redis-cli ZADD lab:zset:decimal 0.3 direct
redis-cli ZADD lab:zset:decimal 0 calculated
redis-cli ZINCRBY lab:zset:decimal 0.1 calculated
redis-cli ZINCRBY lab:zset:decimal 0.2 calculated
redis-cli ZSCORE lab:zset:decimal direct
redis-cli ZSCORE lab:zset:decimal calculated
redis-cli ZRANGE lab:zset:decimal 0 -1 WITHSCORES
~~~

The **calculated** score was summed from two floating-point values. In binary64, `0.1 + 0.2` is approximately **0.30000000000000004**, whereas the score entered directly as **0.3** has a different double representation. They may **fail to tie** in Redis even when the UI formats both as **0.30**.

~~~text
In decimal arithmetic: 0.1 + 0.2 = 0.3
In binary64:           0.1 + 0.2 ≈ 0.30000000000000004
~~~

Redis does not auto-round to two decimal places and applies no epsilon tolerance when comparing scores. Whenever two double values differ, they occupy distinct numeric values regardless of how tiny the difference is.

### 2.2. How Does That Affect Queries?

Suppose member A has the double representation of 0.3, while B has the double value near 0.30000000000000004. Calling:

~~~redis
ZRANGE key 0.3 0.3 BYSCORE
ZCOUNT key 0.3 0.3
~~~

Redis checks only members whose stored score **falls strictly inside the range**. It does not treat B as equal to 0.3 based on display rounding rules.

**Lesson:** when points require exactness to the smallest unit, normalize before writing (e.g., **1234** instead of **12.34 points**) rather than relying on formatted score display.

### 2.3. Special Values

Redis permits **+inf** and **-inf** scores in valid contexts. **NaN** is not a valid storable score; operations producing NaN raise errors.

~~~redis
ZADD lab:zset:infinity -inf lowest
ZADD lab:zset:infinity +inf highest
ZRANGE lab:zset:infinity -inf +inf BYSCORE
~~~

**-inf** and **+inf** are also commonly used as lowest/highest bounds in score-range queries. Avoid using infinity as a special business status code when clearer representations exist.

## 3. Exact Integer Domain and the 2^53 Limit

Binary64 has **53 bits of significand precision**. Redis can represent **every integer** in the closed interval:

\[
[-2^{53},\;2^{53}]
\]

where:

\[
2^{53}=9\,007\,199\,254\,740\,992
\]

Outside that range, some integer values still have exact representations, yet **consecutive integers are no longer guaranteed to remain distinct**.

~~~text
9007199254740992 = 2^53     -> exact representation
9007199254740993 = 2^53 + 1 -> cannot be represented distinctly in binary64
9007199254740994 = 2^53 + 2 -> representable exactly
~~~

Observe on local Redis:

~~~bash
redis-cli DEL lab:zset:limit53
redis-cli ZADD lab:zset:limit53 \
  9007199254740992 member-a \
  9007199254740993 member-b

redis-cli ZSCORE lab:zset:limit53 member-a
redis-cli ZSCORE lab:zset:limit53 member-b
redis-cli ZRANGE lab:zset:limit53 0 -1 WITHSCORES
~~~

Two distinct inputs can both be stored as **9007199254740992** after converting to binary64, causing Redis to sort **member-a** and **member-b** as tied scores.

Distinguish this from Redis **String + INCR**, where counter operations use 64-bit signed integers. The **Sorted Set score limit** is not the same as the **String INCR limit**.

### 3.1. Timestamps and Composite Scores

Current millisecond timestamps fall well within binary64's exact integer range. However, multiplying to pack a secondary factor can exceed the limit:

~~~text
compositeScore = timestampMilliseconds * 10000 + sequence
~~~

Time magnitude multiplied by 10000 can exceed 2^53, losing the ability to distinguish adjacent sequence numbers. Whenever designing a composite score formula, prove minimum/maximum bounds and precision across the **entire expected lifetime**, rather than testing only a few sample values.

## 4. Tied Elements: Binary Lexicographical Member Ordering

Redis compares members **byte-by-byte lexicographically**, without Java locale rules or Vietnamese collation.

~~~bash
redis-cli DEL lab:zset:ties

redis-cli ZADD lab:zset:ties \
  100 bob \
  100 Alice \
  100 alice \
  100 carol \
  90 Zoe

redis-cli ZRANGE lab:zset:ties 0 -1 WITHSCORES
~~~

Expected ascending order:

~~~text
Zoe       90
Alice    100
alice    100
bob      100
carol    100
~~~

Fetching in descending order:

~~~bash
redis-cli ZRANGE lab:zset:ties 0 -1 REV WITHSCORES
~~~

Result:

~~~text
carol    100
bob      100
alice    100
Alice    100
Zoe       90
~~~

**REV reverses the tie order too**, not only the score order.

### 4.1. Uppercase, Lowercase, and Digits in Member Names

- **Alice** and **alice** are two distinct members; the ASCII byte of **A** is smaller than **a**.
- **item10** comes before **item2** in byte comparison, even though numerically 2 is less than 10.
- Different Unicode normalization forms compare differently even when visually identical.
- Redis does not strip Vietnamese accents, fold case, or sort by Vietnamese dictionary order.

Therefore, if the goal is **linguistic sorting of display names**, apply proper collation in the application, database, or a normalized sort key. For internal leaderboards, prefer **stable IDs** as members.

### 4.2. No Automatic FIFO Rule

With equal scores, calling:

~~~text
ZADD key 10 carol
ZADD key 10 bob
ZADD key 10 alice
~~~

does not produce ascending order carol, bob, alice. Redis places **alice, bob, carol** by member bytes regardless of command order.

Updating a member from score 8 to 10 places it at `(10, member)` within the tied group, not at the end of the group by update time.

## 5. Redis Rank Differs from Business Tie-Ranking

The commands:

~~~redis
ZRANK key member
ZREVRANK key member
~~~

return **0-based** positions in ascending or descending order. Within a tied group, members are still separated by the tie-breaker, so **ZRANK/ZREVRANK do not return the same rank for all members sharing a score**.

Using the Section 4 example:

| Member | Score | ZRANK (asc) | ZREVRANK (desc) |
| --- | ---: | ---: | ---: |
| Zoe | 90 | 0 | 4 |
| Alice | 100 | 1 | 3 |
| alice | 100 | 2 | 2 |
| bob | 100 | 3 | 1 |
| carol | 100 | 4 | 0 |

### 5.1. Three Non-Equivalent "Rank" Conventions

Suppose four players have descending scores **100, 100, 100, 90**:

| Rule | Display Rank |
| --- | --- |
| **Redis positional rank** | 1, 2, 3, 4 (depends on member tie-break) |
| **Competition rank** | 1, 1, 1, 4 |
| **Dense rank** | 1, 1, 1, 2 |

Redis gives ordering and position, not competition or dense rank directly for UI display. When contest rules require equal scores to share a rank, the application must define the appropriate calculation.

Descending competition rank for score \(s\):

\[
\operatorname{rank}(s)=1+\#\{m:\operatorname{score}(m)>s\}
\]

Example:

~~~bash
redis-cli ZCOUNT lab:zset:ties '(100' +inf
# (integer) 0: nobody above 100 points

redis-cli ZCOUNT lab:zset:ties 100 100
# (integer) 4: four members equal to 100 points
~~~

Thus all four players at 100 points have competition rank **1**, and Zoe at 90 has rank **5**. Note that if scores update between reading ZSCORE and ZCOUNT, results may not reflect a consistent snapshot.

## 6. ZRANGE and ZCOUNT When Multiple Members Tie

### 6.1. Selecting by Position

~~~redis
ZRANGE key start stop [REV] [WITHSCORES]
~~~

Example:

~~~bash
redis-cli ZRANGE lab:zset:ties 0 2 WITHSCORES
# Zoe, Alice, alice

redis-cli ZRANGE lab:zset:ties 0 2 REV WITHSCORES
# carol, bob, alice
~~~

Both commands select the **first three positions** in their direction, not "all members up to the third score tier".

### 6.2. Selecting by Score

On Redis 6.2 and newer:

~~~redis
ZRANGE key min max BYSCORE [WITHSCORES]
ZRANGE key max min BYSCORE REV [WITHSCORES]
~~~

Example:

~~~bash
redis-cli ZRANGE lab:zset:ties 100 100 BYSCORE WITHSCORES
# Alice, alice, bob, carol; all with score 100

redis-cli ZCOUNT lab:zset:ties 100 100
# (integer) 4

redis-cli ZRANGE lab:zset:ties 90 100 BYSCORE WITHSCORES
# Zoe together with score 100 group
~~~

With **BYSCORE**, the two arguments are **score bounds**, no longer rank indices. Never confuse **ZRANGE key 0 10** with **ZRANGE key 0 10 BYSCORE**.

Redis supports exclusive bounds by prefixing **(** before the number:

~~~bash
redis-cli ZCOUNT lab:zset:ties '(90' 100
# 4: only scores greater than 90 and at most 100

redis-cli ZCOUNT lab:zset:ties 90 '(100'
# 1: scores from 90 up to strictly under 100
~~~

If the requirement is "equal to 2 decimal places", you cannot deduce that from **BYSCORE min=max** when scores suffered inconsistent binary rounding.

### 6.3. ZRANGE BYLEX and ZSCAN

For a Sorted Set where **all members share the same score**, you can query by byte range:

~~~bash
redis-cli DEL lab:zset:lex

redis-cli ZADD lab:zset:lex \
  0 000003:job-c \
  0 000001:job-a \
  0 000002:job-b

redis-cli ZRANGE lab:zset:lex - + BYLEX
# 000001:job-a, 000002:job-b, 000003:job-c
~~~

**BYLEX** is useful for member ranges under uniform scores. With varying scores, never interpret BYLEX as a global lexicographical index independent of scores.

**ZSCAN** scans a ZSet via cursor for batch processing, yet **gives no score/lex ordering guarantees**. For top-k or ranking, use ZRANGE or rank commands.

## 7. Updating Scores and Forming New Tied Groups

### 7.1. ZADD Modifies Existing Member Scores

~~~bash
redis-cli DEL lab:zset:update
redis-cli ZADD lab:zset:update 10 alice 10 bob
redis-cli ZADD lab:zset:update 15 alice
redis-cli ZRANGE lab:zset:update 0 -1 WITHSCORES
# bob 10, alice 15
~~~

Re-adding alice to the same Sorted Set **updates the score** rather than creating a second alice. Returning alice to score 10 restores the member tie-break ordering.

Normally ZADD returns the number of **newly added members**, not score-changed members. The **CH** option changes counting to include both added and score-updated members.

### 7.2. NX, XX, GT, and LT

| Option | Meaning |
| --- | --- |
| **NX** | Add new members only; do not update existing members |
| **XX** | Update existing members only |
| **GT** | Update existing member only when new score is greater than old score |
| **LT** | Update existing member only when new score is less than old score |
| **CH** | Return count of members added or score-changed under ZADD semantics |

**GT/LT** still add absent members; do not assume they restrict to updates only. These options also have combination rules in Redis syntax, so verify your server version.

~~~bash
redis-cli ZADD lab:zset:update GT 12 alice
# Does not lower alice from 15 to 12

redis-cli ZADD lab:zset:update GT 20 alice
# Updates alice to 20
~~~

### 7.3. ZINCRBY and Accumulated Precision Drift

~~~redis
ZINCRBY key increment member
~~~

This command adds a floating-point increment to the score, suited for cumulative scoring, while still using binary64.

~~~bash
redis-cli DEL lab:zset:incr
redis-cli ZADD lab:zset:incr 0.3 direct 0 calculated
redis-cli ZINCRBY lab:zset:incr 0.1 calculated
redis-cli ZINCRBY lab:zset:incr 0.2 calculated
redis-cli ZRANGE lab:zset:incr 0 -1 WITHSCORES
~~~

The result can leave two users both displaying **0.30 points** yet sitting in different score tiers. Never treat repeated floating-point additions in ZINCRBY as exact decimal arithmetic.

## 8. Designing Tie-Breakers for Business Requirements

### 8.1. Accepting the Default Ordering

For leaderboards without secondary tie rules, equal scores can display shared ranks in the UI while Redis uses member IDs internally. This is simple and deterministic for any given state.

### 8.2. When Earlier Achievers Must Rank Higher

Redis **does not automatically store when a member reached a score**. `ZADD` order never becomes a time tie-breaker.

Viable approaches:

1. Use **score as primary points**, and encode **secondary timestamp/sequence and ID** inside the member string using a comparable lexicographical format.
2. Keep member as user ID, store **achievement time** in a Hash/database, and sort by business rules outside ZSet or via a secondary index.
3. Pack both criteria into a **composite score** when the numeric domain is proven safe for precision and ordering.

Clarify whether **achievement time** means request arrival time, Redis `ZADD` execution time, or business confirmation time, as those timestamps can differ.

### 8.3. FIFO When Multiple Jobs Share Priority

Suppose lower score means higher priority and **ZPOPMIN** claims jobs. For FIFO among equal scores, encode members as:

~~~text
000000000001:job-A
000000000002:job-B
000000000003:job-C
~~~

If the sequence increases monotonically, is zero-padded to a fixed width, and is uniquely assigned, member lexicographical order matches sequence order:

~~~bash
redis-cli DEL lab:zset:fifo
redis-cli ZADD lab:zset:fifo \
  10 000000000003:job-C \
  10 000000000001:job-A \
  10 000000000002:job-B

redis-cli ZRANGE lab:zset:fifo 0 -1 WITHSCORES
# job-A, job-B, job-C ordered by prefix 000...001, 000...002, 000...003
~~~

If switching to **ZPOPMAX**, tied members are popped **in descending order**, meaning larger sequences pop first. Never reuse a FIFO encoding scheme without checking pop direction.

**Trade-off:** the member is no longer just the job ID. To cancel or update a job by its original ID, the application must know the full encoded member or maintain a lookup map. Two entries with different sequences for the same job ID become **two distinct members**, requiring idempotency if duplicate enqueues are disallowed.

## 9. Fixed-Point: Representing Fixed-Resolution Scores

For business scores with **two decimal places**, multiply by 100 and store **integers in the smallest unit**:

| Business Score | Redis Score |
| ---: | ---: |
| 12.34 | 1234 |
| 12.35 | 1235 |
| -0.25 | -25 |
| 100.00 | 10000 |

Rule:

\[
\mathrm{storedScore}=\mathrm{round}(\mathrm{businessValue}\times 10^p)
\]

where \(p\) is the fixed number of decimal places.

As long as the result falls in \([-2^{53}, 2^{53}]\), **all scaled integer values have exact representations** in double scores. Redis compares exact smallest units, avoiding states like 12.34 vs. 12.340000000000002 arising from different decimal addition paths.

~~~bash
redis-cli DEL lab:zset:fixed
redis-cli ZADD lab:zset:fixed 1234 Alice 1234 Bob 1235 Carol
redis-cli ZRANGE lab:zset:fixed 0 -1 WITHSCORES
~~~

However, fixed-point carries constraints:

- **Rounding mode** must match across all services: HALF_UP, HALF_EVEN, etc.
- **Scale** must be consistent. Scores of 12.34 at scale 100 cannot mix with 12.34 at scale 1000 in the same key.
- Check for overflow or exceeding 2^53 after scaling.
- When reading back, convert scores back to business units using the exact scale.

For monetary ledgers or audited transactional workflows, fixed-point in Redis Sorted Set **alone is insufficient** for durability, database atomicity, and exactly-once semantics. Choose a source of truth with suitable data types and transactions.

## 10. Composite Scores: Never Trade Correct Ordering for Convenience

A familiar formula:

~~~text
compositeScore = primary * SCALE + secondary
~~~

To keep ordering valid, you must ensure:

1. **secondary** stays strictly within its planned bounds; if SCALE = 1000, secondary must never overflow into neighboring primary buckets.
2. Composite score is finite and, if unit exactness is needed, remains inside binary64's exact 2^53 integer range.
3. Sort direction matches: ZRANGE/ZPOPMIN selects small scores; ZRANGE REV/ZPOPMAX selects large scores.
4. Negative values, signs, decoding, and versioning follow explicit rules.
5. No two distinct primary/secondary pairs collapse into the same double via rounding.

Example of a range bug:

~~~text
primary = 1, secondary = 1200, SCALE = 1000 -> 2200
primary = 2, secondary = 0,    SCALE = 1000 -> 2000
~~~

If smaller primary should come first, these two values invert the intended order. Thus composite scores must be **proven by mathematical bounds**, not merely spot-checked on a few samples.

## 11. Top-N and Tie-Expansion Rules

Leaderboard:

~~~bash
redis-cli DEL lab:zset:leaderboard
redis-cli ZADD lab:zset:leaderboard \
  150 alice 150 bob 150 carol 120 dave 100 erin
~~~

Top 2 by position:

~~~bash
redis-cli ZRANGE lab:zset:leaderboard 0 1 REV WITHSCORES
# carol 150, bob 150
~~~

**Alice** also has 150 points yet is omitted because ZRANGE returns **exactly two positions**.

If the rule is "top 2, including **everyone** tied with the second-place score", the application should:

1. Fetch top 2 and obtain the cutoff score from the second member.
2. Fetch all members with score **greater than or equal to the cutoff score**.
3. Display shared ranks or secondary order per business rules.

Example with cutoff 150:

~~~bash
redis-cli ZRANGE lab:zset:leaderboard +inf 150 BYSCORE REV WITHSCORES
# carol, bob, alice (all with score 150)
~~~

If millions of users share the cutoff score, "include everyone" can return an enormous result; set sensible limits and pagination policies.

**Consistency:** scores can change between the two reads. Member tie-breakers make ordering deterministic **for a fixed snapshot**, without freezing the leaderboard under concurrent writes. If consistent snapshots are needed, use a single server-side read with versioning/snapshot design.

## 12. Sorted Set as Priority Queue and Schedule

Example:

~~~text
Score  = dueTimestampMillis
Member = job ID
~~~

~~~bash
redis-cli DEL lab:zset:scheduler
redis-cli ZADD lab:zset:scheduler \
  1800000000000 job-B \
  1800000000000 job-A \
  1800000001000 job-C

redis-cli ZRANGE lab:zset:scheduler 0 -1 WITHSCORES
# job-A, job-B, job-C
~~~

Two jobs due at the exact same timestamp sort by **member**, not enqueue order. If FIFO is needed at identical timestamps, use a sequence prefix as in Section 8.3.

### 12.1. ZPOPMIN and ZPOPMAX

~~~redis
ZPOPMIN key [count]
ZPOPMAX key [count]
~~~

- **ZPOPMIN** pops the lowest-scoring element, tie-breaking by smallest member bytes.
- **ZPOPMAX** pops the highest-scoring element, tie-breaking by largest member bytes.
- Each pop is atomic in Redis, yet **has no job-completion ACK**.

If a worker pops and crashes, the item has left the Sorted Set; Redis will not re-insert unfinished work automatically. For critical jobs, build pending/processing tracking, acknowledgment, and requeuing, or consider Redis Streams and consumer groups.

### 12.2. Do Not Pop Future Jobs

When scores are **execution timestamps**, a plain ZPOPMIN pops the smallest element **even if it is not due yet**. Workers should compare the score against current time and remove/claim only due jobs.

When multiple workers run concurrently, **check-and-remove** must be atomic—such as a Lua script on that Sorted Set key. Two separate **ZRANGE → ZREM** commands introduce a race: multiple workers can observe the same job, or one worker can delete a job whose score just changed.

If the script needs additional sequence/state keys, in Redis Cluster all keys must map to the same hash slot. Also specify time units, clock sources, retries/idempotency, and durability.

## 13. Java/Spring Data Redis: Normalizing Before Writing Scores

### 13.1. Guarding the Exact Integer Range

Java 17+ example with **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class LeaderboardScoreService {
    private static final long MAX_EXACT = 9_007_199_254_740_992L;
    private final StringRedisTemplate redis;

    public LeaderboardScoreService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean addScaledScore(String key, String member, long scaledScore) {
        if (scaledScore < -MAX_EXACT || scaledScore > MAX_EXACT) {
            throw new IllegalArgumentException(
                "Score cannot represent every adjacent integer exactly"
            );
        }

        Boolean created =
            redis.opsForZSet().add(key, member, (double) scaledScore);

        // true here typically means a new member was added.
        // Do not treat false as meaning the score update failed.
        return Boolean.TRUE.equals(created);
    }
}
~~~

Compare directly against positive and negative bounds rather than calling **Math.abs(long)**, because `Math.abs(Long.MIN_VALUE)` cannot return a positive `long`.

### 13.2. Computing Decimal Scores with BigDecimal

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("12.345");
BigDecimal normalized =
    input.setScale(2, RoundingMode.HALF_UP);

long scaled = normalized
    .movePointRight(2)
    .longValueExact();

// input 12.345 -> normalized 12.35 -> scaled 1235
~~~

Then validate `scaled` within \([-2^{53}, 2^{53}]\) before writing as a double score. Converting **BigDecimal → double directly** does not preserve arbitrary decimal digits; BigDecimal helps only when the application performs decimal math and normalizes **before** converting to the score type.

### 13.3. Reading Top-k Without Confusing Ranks

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;

public final class LeaderboardQueryService {
    private final StringRedisTemplate redis;

    public LeaderboardQueryService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public record Entry(String member, double score) {}

    public List<Entry> top(String key, long limit) {
        if (limit <= 0) {
            return List.of();
        }

        Set<ZSetOperations.TypedTuple<String>> rows =
            redis.opsForZSet().reverseRangeWithScores(key, 0, limit - 1);

        if (rows == null) {
            return List.of();
        }

        List<Entry> result = new ArrayList<>();
        for (ZSetOperations.TypedTuple<String> row : rows) {
            if (row.getValue() != null && row.getScore() != null) {
                result.add(new Entry(row.getValue(), row.getScore()));
            }
        }
        return result;
    }
}
~~~

The range API returns rows in Redis's sort order. **Do not re-sort solely by score** if you want to preserve the default tie-breaker. If the leaderboard requires competition rank, add rank calculation using the score and the count of higher-scoring members; this top-k query does not do that automatically.

## 14. Redis Cluster, Durability, and Performance

### 14.1. Hash Slots

A Sorted Set key belongs to one hash slot in Redis Cluster; `ZADD`, `ZRANGE`, and `ZSCORE` normally target one key. A hot leaderboard concentrates load on one primary.

If a script must both **assign a sequence and enqueue a job**:

~~~text
queue:{tenant42}:seq
queue:{tenant42}:priority
~~~

Both keys use hash tag **{tenant42}** to share a slot. Never assign the same hash tag across all tenants if that creates a hot slot and prevents load distribution.

### 14.2. Replication and Persistence

Redis replication is typically asynchronous. A score update, sequence increment, or pop can be acknowledged by the primary before becoming durable on every replica. After failover, Sorted Set state can differ from what the application saw.

Therefore, critical scores need an authoritative source of truth, AOF/RDB configuration, backups, replication monitoring, and reconciliation. Atomicity of `ZADD`/`ZPOPMIN` **does not guarantee business exactly-once delivery** or full state survival across all failures.

### 14.3. TTL and Eviction

TTL applies to the **entire Sorted Set key**, not individually to members:

~~~bash
redis-cli EXPIRE lab:zset:leaderboard 3600
~~~

The whole key is deleted after 3600 seconds, not a single player. If individual entries must expire, store expiration timestamps as scores and run range cleanups or manage metadata rather than expecting Redis to expire individual members.

Under an **allkeys-lru** policy, a Sorted Set can be evicted even with no TTL. Never treat an evictable leaderboard/cache as the sole source of truth for long-lived accurate data.

### 14.4. Choosing the Right Command to Bound Load

| Need | Suitable Command | Note |
| --- | --- | --- |
| One member's score | **ZSCORE** | Avoids loading entire ZSet |
| Member count | **ZCARD** | Does not report number of distinct scores |
| Top N | **ZRANGE ... REV WITHSCORES** | May slice through a tied group |
| Count in score range | **ZCOUNT** | Verify open/closed bounds accurately |
| All tied members | **ZRANGE s s BYSCORE** | Can return very large sets |
| Batch iteration | **ZSCAN** | Gives no stable score ordering |
| Pop min/max job | **ZPOPMIN/ZPOPMAX** | No ACK and no due-time check |

Never return millions of members just to compute a count, and never rely on `ZSCAN` order to display rankings.

## 15. Diagnosing Typical Pitfalls

~~~bash
redis-cli TYPE lab:zset:ties
redis-cli ZCARD lab:zset:ties
redis-cli ZSCORE lab:zset:ties Alice
redis-cli ZRANGE lab:zset:ties 0 -1 WITHSCORES
redis-cli ZRANGE lab:zset:ties 0 -1 REV WITHSCORES
redis-cli ZRANK lab:zset:ties Alice
redis-cli ZREVRANK lab:zset:ties Alice
redis-cli ZCOUNT lab:zset:ties 100 100
redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Two scores display as 0.30 yet sort differently | Binary64 rounding drift | Inspect with `ZSCORE`, normalize via fixed-point |
| Two distinct large input scores become equal | Exceeded 2^53 exact integer range | Check double conversion and score bounds |
| Tied members not ordered by insertion time | Redis compares members byte-by-byte | Encode tie-breaker or metadata |
| Uppercase/lowercase sorts unexpectedly for users | No locale-aware collation | Normalize IDs or use a separate sort key |
| Tied players have different `ZREVRANK` | Rank is positional | Compute business competition/dense rank |
| Top N omits tied players at cutoff | Sliced by position, not score tier | Expand query using boundary score |
| `ZSCAN` returns unexpected order | `ZSCAN` makes no order guarantee | Use `ZRANGE` |
| `ZPOPMAX` pops newest-prefix job first | Tied members compare descending | Check pop direction or prefix encoding |
| Rank shifts between two reads | Concurrent score updates | Versioning/snapshot or eventual-consistency contract |
| Updates lost after failover | Insufficient replication/persistence | Reconcile with source of truth, evaluate durability |

## 16. Practice Exercises

Practice on local or staging Redis using prefix **lab:**. Never modify production data.

### Exercise 1 — Ascending/Descending Order on Ties

~~~bash
redis-cli DEL lab:zset:test-order
redis-cli ZADD lab:zset:test-order 5 delta 5 Beta 5 alpha 5 charlie
redis-cli ZRANGE lab:zset:test-order 0 -1 WITHSCORES
redis-cli ZRANGE lab:zset:test-order 0 -1 REV WITHSCORES
~~~

Predict the order of all four members in both directions, explaining the difference between **Beta** and **alpha**.

### Exercise 2 — 0.1 + 0.2 Drift

~~~bash
redis-cli DEL lab:zset:test-decimal
redis-cli ZADD lab:zset:test-decimal 0.3 direct 0 calculated
redis-cli ZINCRBY lab:zset:test-decimal 0.1 calculated
redis-cli ZINCRBY lab:zset:test-decimal 0.2 calculated
redis-cli ZSCORE lab:zset:test-decimal direct
redis-cli ZSCORE lab:zset:test-decimal calculated
redis-cli ZCOUNT lab:zset:test-decimal 0.3 0.3
~~~

Observe `ZSCORE` and explain why decimal scores displaying identically may not tie in Redis.

### Exercise 3 — The 2^53 Boundary

~~~bash
redis-cli DEL lab:zset:test-integers
redis-cli ZADD lab:zset:test-integers \
  9007199254740992 alpha \
  9007199254740993 beta
redis-cli ZSCORE lab:zset:test-integers alpha
redis-cli ZSCORE lab:zset:test-integers beta
~~~

Propose how to store exact 64-bit IDs without putting the entire value into a Sorted Set score.

### Exercise 4 — Tied Scores and FIFO

~~~bash
redis-cli DEL lab:zset:test-fifo
redis-cli ZADD lab:zset:test-fifo \
  10 000003:job-c \
  10 000001:job-a \
  10 000002:job-b

redis-cli ZRANGE lab:zset:test-fifo 0 -1
redis-cli ZPOPMIN lab:zset:test-fifo
~~~

Explain why job-a is chosen first, and what happens to tie order if switching to `ZPOPMAX`.

### Exercise 5 — Competition Ranking

~~~bash
redis-cli DEL lab:zset:test-ranks
redis-cli ZADD lab:zset:test-ranks 100 alice 100 bob 100 carol 90 dave
~~~

Compute **ZREVRANK** for each player, competition rank, dense rank, and top 2 including everyone tied with second place.

### Exercise 6 — Java Fixed-Point

An input score **12.345** needs HALF_UP rounding to **12.35**. Use `BigDecimal` to convert it to scaled integer **1235**, check the 2^53 boundary, store the score, and format it back to two decimal places accurately. Test an out-of-bounds input to verify the application throws an error instead of silently losing precision.

### Exercise 7 — Designing a Multi-Worker Schedule

Suppose jobs have millisecond timestamp scores, two jobs can share the same due time, and workers can crash after popping. Choose a FIFO member encoding, safe sequence generation, due-time check, pending/ACK/retry handling, and Redis Cluster/hash slot checks.

### Self-Assessment Questions

1. Why can Redis not store every decimal number accurately as a score?
2. Does 2^53 mean every larger integer loses precision, or only that not all consecutive integers stay distinct?
3. When scores are equal, what property of the member does Redis compare?
4. Why does member insertion order not guarantee FIFO in a Sorted Set?
5. Does `ZREVRANK` return the same rank for two tied players?
6. Distinguish Redis rank, competition rank, and dense rank.
7. How does **ZRANGE key 0 10** differ from **ZRANGE key 0 10 BYSCORE**?
8. Why can `ZSCAN` not power an ordered top-k API?
9. When is `BYLEX` suitable and when should it be avoided?
10. How can a secondary criterion be encoded inside a member?
11. Why does `ZPOPMAX` reverse tie order compared to `ZPOPMIN`?
12. What constraints must a composite score formula satisfy?
13. Which rounding error does fixed-point prevent, and which failures does it still not solve?
14. Why can top N omit tied players at the boundary?
15. Does `ZPOPMIN` acknowledge successful job completion?
16. What does Redis Cluster require when Lua accesses both a sequence key and a priority key?

**Key takeaway:** Sorted Set uses **binary64 scores** and **byte-ordered members** to break ties. To keep systems accurate, define score resolution and bounds, normalize decimals when required, never confuse **positional order** with **shared tie ranks**, and explicitly design tie-breakers whenever default lexicographical order is insufficient. When used in Java, priority queues, or Redis Cluster, pair these rules with idempotency, persistence, and proper recovery mechanisms.
