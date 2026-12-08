# ZADD with Update Conditions and Returning Change Counts

## 1. Problem: Adding Members, Updating Scores, and Knowing What Changed

Redis is an in-memory key–value data system supporting String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, and clustering. Among these structures, **Sorted Set (ZSet)** stores **unique members** paired with a numeric **score**, and orders members by score. It is useful for leaderboards, time-based task schedules, priority scores, score statistics, and range-queryable lists.

A ranking set can be pictured as follows:

~~~text
Key: game:season:2026:leaderboard      (Sorted Set)

Member       Score
alice        120
bob          85
carol        100

Ascending order by score: bob (85), carol (100), alice (120).
~~~

The **ZADD** command adds new members or updates scores of existing members. In a leaderboard with multiple workers, an application often needs conditions: add only unranked players, update only existing players, accept only higher scores, or accept only smaller times. Redis provides **NX**, **XX**, **GT**, and **LT** options for these needs. The **CH** option makes the command return the **number of changed members** instead of only newly added members, while **INCR** turns ZADD into an increment operation with a different response.

Three questions must be kept distinct:

1. **Is adding/updating allowed?** Controlled by NX, XX, GT, and LT.
2. **How many new members were added?** Default ZADD returns the number of newly added members.
3. **How many members actually changed?** ZADD CH counts both new members and existing members whose scores changed; ZADD INCR returns the new score rather than a count.

After this lesson, you will be able to write valid option combinations, explain every 0/null response, design atomic score updates, use redis-cli and Java Lettuce, and spot pitfalls around TTL, numeric types, and Redis Cluster.

## 2. ZADD Command Structure and Default Return Value

### 2.1. Full Syntax

Common form on modern Redis:

~~~text
ZADD key [NX | XX] [GT | LT] [CH] [INCR] score member [score member ...]
~~~

Meaning of each component:

| Component | Meaning | Notes |
| --- | --- | --- |
| **key** | Redis key name holding the Sorted Set | If the key does not exist, Redis can create the ZSet when insertion is allowed |
| **score** | Number used to sort the member | Uses double-precision floating point; avoid NaN and rounding errors |
| **member** | Unique member value in the ZSet | Same member does not create a duplicate; score can change |
| **NX** | Only add members that **do not exist yet** | Does not update scores of existing members |
| **XX** | Only update members that **already exist** | Does not add new members |
| **GT** | For existing members, only update when **new score is greater than** old score | New members are still added unless XX is present |
| **LT** | For existing members, only update when **new score is less than** old score | New members are still added unless XX is present |
| **CH** | Return **count of new members or members with changed scores** | Default counts only new members |
| **INCR** | Treat score as an **increment**, similar to ZINCRBY | Only **one score/member pair** allowed; returns new score or null |

**Valid combinations:** NX and XX are mutually exclusive; GT and LT are mutually exclusive; **NX cannot be combined with GT/LT**. **XX** can be paired with GT or LT, such as **ZADD key XX GT CH 120 alice**. CH can be combined with conditions. When INCR is present, ZADD processes a single member and **no longer returns a change count**.

**Version note:** NX, XX, CH, and INCR existed in older Redis versions; **GT/LT were added in Redis 6.2**. If running an older server or managed service, check the documentation for that exact version before using these options in an application.

### 2.2. Members Are Unique, Scores May Repeat

Redis guarantees each member appears at most once in **one Sorted Set key**. Two different members can share the same score. If an existing member's score is updated, Redis adjusts its sort position as needed without creating a second entry for that member.

~~~bash
redis-cli -p 6379 ZADD lab:zadd:basic 20 alice 10 bob
redis-cli -p 6379 ZADD lab:zadd:basic 35 alice
redis-cli -p 6379 ZCARD lab:zadd:basic
redis-cli -p 6379 ZRANGE lab:zadd:basic 0 -1 WITHSCORES
~~~

Starting from an empty key, the first ZADD returns **2** because alice and bob are added. The second ZADD typically returns **0** even though alice's score changes from 20 to 35: the command adds no new member. **ZCARD** stays 2. ZRANGE shows bob (10), alice (35) in ascending score order.

### 2.3. Why Does ZADD Return 0 by Default Even When Score Changes?

In default mode, Redis returns **Integer = number of new members added to the ZSet**. All of the following scenarios can return 0:

- The member already exists and its score **was updated**.
- The member already exists and the new score **equals** the old score.
- NX blocks the write because the member already exists.
- XX blocks insertion because the member does not exist yet.
- GT/LT blocks the update because the comparison condition is not met.

Therefore, **never interpret a ZADD return of 0 as a command failure or proof that nothing changed**. To know how many members actually had their scores changed, use **CH** or read/compare state according to your business logic.

## 3. NX and XX: Controlling Insertion vs. Update

### 3.1. NX: Write Only Absent Members

~~~bash
redis-cli -p 6379 DEL lab:zadd:nx
redis-cli -p 6379 ZADD lab:zadd:nx NX 100 alice
redis-cli -p 6379 ZADD lab:zadd:nx NX 150 alice
redis-cli -p 6379 ZADD lab:zadd:nx NX 80 bob
redis-cli -p 6379 ZRANGE lab:zadd:nx 0 -1 WITHSCORES
~~~

Expected results:

| Command | Integer Reply | State |
| --- | --- | --- |
| ZADD ... NX 100 alice | **1** | Creates alice with score 100 |
| ZADD ... NX 150 alice | **0** | Does not change alice's score |
| ZADD ... NX 80 bob | **1** | Adds bob with score 80 |
| ZRANGE ... WITHSCORES | List | bob (80), alice (100) |

NX checks the **member inside the Sorted Set**, not the existence of the **key**. If the ZSet already exists without bob, **ZADD ... NX 80 bob still succeeds**. This differs from **SET key value NX** on Strings, which checks the existence of the entire Redis key.

NX fits when the first value is treated as an initial value that later workers must not overwrite, such as an initial score or the timestamp when a request was first recorded. If scores should be allowed to improve afterward, NX may be too restrictive; GT may be more suitable.

### 3.2. XX: Modify Only Existing Members

~~~bash
redis-cli -p 6379 DEL lab:zadd:xx
redis-cli -p 6379 ZADD lab:zadd:xx XX 100 alice
redis-cli -p 6379 ZCARD lab:zadd:xx
redis-cli -p 6379 ZADD lab:zadd:xx 100 alice
redis-cli -p 6379 ZADD lab:zadd:xx XX 120 alice
redis-cli -p 6379 ZADD lab:zadd:xx XX 90 bob
redis-cli -p 6379 ZSCORE lab:zadd:xx alice
redis-cli -p 6379 ZSCORE lab:zadd:xx bob
~~~

On an initially absent key, **ZADD ... XX 100 alice** returns 0 and creates no member; ZCARD returns 0. The unconditional insert of alice returns 1. Then **ZADD ... XX 120 alice** updates alice's score to 120 but **still returns 0 by default**. ZADD XX 90 bob does not create bob.

XX does not verify that the client is updating a specific **version** of the score or owns the member. Two writers updating alice with XX can both succeed, and the later writer determines the final score; if only higher scores should be accepted, use **GT**, or if you need to compare against a specific expected score, use an appropriate CAS mechanism.

### 3.3. Multiple Members in One ZADD

~~~bash
redis-cli -p 6379 DEL lab:zadd:batch
redis-cli -p 6379 ZADD lab:zadd:batch NX 10 alice 20 bob 30 carol
redis-cli -p 6379 ZADD lab:zadd:batch NX 40 alice 50 dave
redis-cli -p 6379 ZRANGE lab:zadd:batch 0 -1 WITHSCORES
~~~

The first command returns **3** if all three members were absent. The second returns **1** because only dave is added while alice already exists. In a multi-pair ZADD, Redis applies the condition **per member**, and the return value is the total number of members satisfying the counting rule.

Avoid passing the same member multiple times in one batch from the application: the final result can depend on pair processing order, making change counts harder to reason about. It is best to deduplicate inputs by unique member and decide the final score before sending.

## 4. GT and LT: Accept Only Better Scores in the Desired Direction

**GT (greater than)** and **LT (less than)** compare the **proposed score** against the **current score of that same member**. Redis does not compare the new score against other members' scores on the leaderboard.

### 4.1. GT: Only Raise Existing Scores

~~~bash
redis-cli -p 6379 DEL lab:zadd:gt
redis-cli -p 6379 ZADD lab:zadd:gt 100 alice
redis-cli -p 6379 ZADD lab:zadd:gt GT 90 alice
redis-cli -p 6379 ZADD lab:zadd:gt GT CH 120 alice
redis-cli -p 6379 ZSCORE lab:zadd:gt alice
~~~

**GT 90 alice** does not lower the score from 100 to 90, so it returns 0. **GT CH 120 alice** raises the score from 100 to 120 and returns **1** because CH counts one member with a changed score.

GT is useful for **high-score records**: multiple workers can concurrently propose different scores, yet each member's score only increases (unless another command bypasses the rule).

### 4.2. LT: Only Lower Existing Scores

~~~bash
redis-cli -p 6379 DEL lab:zadd:lt
redis-cli -p 6379 ZADD lab:zadd:lt 250 job-A
redis-cli -p 6379 ZADD lab:zadd:lt LT 280 job-A
redis-cli -p 6379 ZADD lab:zadd:lt LT CH 200 job-A
redis-cli -p 6379 ZSCORE lab:zadd:lt job-A
~~~

LT 280 leaves score 250 unchanged. LT CH 200 lowers the score from 250 to 200 and returns 1. LT is useful when **a smaller score is better**, such as best completion time or a deadline allowed to move earlier.

### 4.3. GT/LT Still Add New Members Unless XX Is Used

This is a common point of confusion:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:gt GT 5 newcomer
redis-cli -p 6379 ZADD lab:zadd:gt XX GT 6 another-newcomer
~~~

**GT 5 newcomer** still adds newcomer, even though score 5 is lower than other scores in the set. GT only compares when **the member already exists**. **XX GT 6 another-newcomer** does not add the absent member because XX forbids insertions.

| Goal | Combination to Use |
| --- | --- |
| Add new members, never modify existing ones | **NX** |
| Modify existing members only, regardless of score direction | **XX** |
| Add new members and only raise existing scores | **GT** |
| Add new members and only lower existing scores | **LT** |
| Do not add new members, only raise existing scores | **XX GT** |
| Do not add new members, only lower existing scores | **XX LT** |

You cannot combine **NX GT** or **NX LT** in the same ZADD. Those two intents are clearly expressed with NX if you only want creation, or with GT/LT if you want creation **and** directional updates for existing scores.

## 5. CH: Count Actual Changes Instead of Only New Members

### 5.1. Difference Between Default ZADD and ZADD CH

~~~bash
redis-cli -p 6379 DEL lab:zadd:ch
redis-cli -p 6379 ZADD lab:zadd:ch 10 alice 20 bob
redis-cli -p 6379 ZADD lab:zadd:ch 15 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 18 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 18 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 25 bob 30 carol
~~~

Assuming the key did not exist, the results are:

| Command | Returned Integer | Explanation |
| --- | --- | --- |
| ZADD 10 alice 20 bob | **2** | Two new members added |
| ZADD 15 alice | **0** | alice changes from 10 to 15, but default mode does not count updates |
| ZADD CH 18 alice | **1** | alice's score actually changes from 15 to 18 |
| ZADD CH 18 alice | **0** | alice's score is already 18, unchanged |
| ZADD CH 25 bob 30 carol | **2** | bob changes 20 → 25; carol is a new member |

**CH = changed**, counting new members **or** existing members whose score changed. CH **does not count changed bytes**, does not return the new rank, and does not assert that an overall business condition succeeded. CH returns 0 when the command makes no changes under this criterion.

### 5.2. CH with NX, XX, GT, and LT

~~~text
ZADD key NX CH 10 member     -> 1 if added, 0 if member already existed.
ZADD key XX CH 20 member     -> 1 if existing member's score changed, 0 otherwise.
ZADD key GT CH 30 member     -> 1 if added or score raised successfully.
ZADD key XX LT CH 10 member  -> 1 if existing member's score lowered successfully.
~~~

With multiple members, the result can exceed 1. With XX and **without CH**, the count of new members is always **0** even when hundreds of existing members' scores are updated; do not use that value as an "updated rows" metric.

### 5.3. Distinguishing "Processed" from "Changed"

A command can be processed completely by Redis and return 0 because all scores already matched or conditions were not met. For example, a worker re-submitting a high score of 120 via **ZADD GT CH 120 alice** when the current score is already 120 returns 0 because nothing changed, not because the server failed.

In pipelines or transactions, read **each command's individual result**. A Redis Error reply such as WRONGTYPE is fundamentally different from Integer 0. If Java maps CH to Long, 0 is a normal data result; do not throw an exception solely because the value is 0.

## 6. INCR: Incrementing Score and Changing the Reply Type

### 6.1. How INCR Differs from CH Counting

When **INCR** is added, the score argument is interpreted as an **increment** rather than an absolute score. Redis behaves like **ZINCRBY** and accepts only **one amount/member pair** in that command.

~~~bash
redis-cli -p 6379 DEL lab:zadd:incr
redis-cli -p 6379 ZADD lab:zadd:incr 10 alice
redis-cli -p 6379 ZADD lab:zadd:incr INCR 5 alice
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
~~~

ZADD INCR 5 alice returns the **new score 15** (represented over the protocol as an appropriate numeric string), not Integer 0 or 1 like ZADD without INCR.

If the member does not exist and XX is absent, **ZADD ... INCR amount new-member** can create the member with an initial score of amount. If NX/XX/GT/LT blocks the operation, it replies with **null** instead of a change count.

### 6.2. Combining INCR with Conditions

~~~bash
redis-cli -p 6379 ZADD lab:zadd:incr XX INCR 3 alice
redis-cli -p 6379 ZADD lab:zadd:incr XX INCR 3 missing
redis-cli -p 6379 ZADD lab:zadd:incr NX INCR 7 alice
redis-cli -p 6379 ZADD lab:zadd:incr NX INCR 7 bob
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
redis-cli -p 6379 ZSCORE lab:zadd:incr bob
~~~

After alice is 15, XX INCR 3 alice becomes **18** and returns the new score 18. XX INCR 3 missing does not create a member and returns null. NX INCR 7 alice leaves alice unchanged and returns null; NX INCR 7 bob creates bob with score 7 and returns 7.

When **GT/LT is combined with INCR**, the condition compares the **resulting score after addition**, not the increment argument itself:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:incr GT INCR -2 alice
redis-cli -p 6379 ZADD lab:zadd:incr LT INCR -2 alice
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
~~~

Alice is currently 18. GT INCR -2 is blocked because the resulting score 16 is not greater than 18, returning null. LT INCR -2 succeeds, returning the new score 16. This illustrates comparing the post-increment score, though in applications you should clarify what the score represents to choose GT/LT sensibly.

### 6.3. When to Use ZINCRBY Instead of ZADD INCR?

If you simply want to **add a delta** to a member and do not need ZADD's conditional options, **ZINCRBY key increment member** states the intent more clearly. If you also need **XX**, **NX**, **GT**, or **LT**, ZADD INCR supports conditional checks.

Never infer that a return value of 15 from ZADD INCR means "15 members modified": it is the **new score of a single member**. If your application needs the number of modified members, do not treat INCR as a CH count.

## 7. ZADD Condition Matrix and Reading Replies

Before implementing, distinguish **default reply**, **CH reply**, and **INCR reply** across member states.

Suppose the ZSet key already contains **alice=100**, and **bob** does not exist. All rows below are **independent scenarios**, each starting from that same assumed state.

| Test Command | Condition Met? | Actual Change | Expected Result |
| --- | --- | --- | --- |
| **ZADD key 120 alice** | No condition | alice: 100 → 120 | **0** (no new member) |
| **ZADD key CH 120 alice** | No condition | alice: 100 → 120 | **1** (one member changed score) |
| **ZADD key CH 100 alice** | No condition | Unchanged | **0** |
| **ZADD key NX 120 alice** | No (alice exists) | Unchanged | **0** |
| **ZADD key NX 80 bob** | Yes (bob absent) | Adds bob=80 | **1** |
| **ZADD key XX 120 alice** | Yes (alice exists) | alice: 100 → 120 | **0** (default count) |
| **ZADD key XX CH 120 alice** | Yes | alice: 100 → 120 | **1** |
| **ZADD key XX CH 80 bob** | No (bob absent) | Unchanged | **0** |
| **ZADD key GT CH 120 alice** | Yes (120 > 100) | alice: 100 → 120 | **1** |
| **ZADD key GT CH 90 alice** | No (90 is not > 100) | Unchanged | **0** |
| **ZADD key LT CH 90 alice** | Yes (90 < 100) | alice: 100 → 90 | **1** |
| **ZADD key LT CH 120 alice** | No (120 is not < 100) | Unchanged | **0** |
| **ZADD key GT CH 80 bob** | Yes (bob is new) | Adds bob=80 | **1** |
| **ZADD key XX GT CH 80 bob** | No (bob is new, blocked by XX) | Unchanged | **0** |
| **ZADD key INCR 5 alice** | Yes | alice: 100 → 105 | **new score 105** |
| **ZADD key XX INCR 5 bob** | No (bob is new) | Unchanged | **null** |

**How to read the table:** an Integer 0 reply from ZADD usually only says **no new member was added** (or with CH, no member changed); it does not represent an error. With INCR, the reply is **the resulting score or null**, so clients must not coerce it into the same count type.

### 7.1. Adding Multiple Score/Member Pairs in One Command

Suppose a batch update:

~~~text
Before: alice=100, bob=80, carol absent.
Command: ZADD leaderboard GT CH 110 alice 70 bob 90 carol
After:  alice=110, bob=80, carol=90.
Result: 2.
~~~

Alice increases in score and carol is newly added, so CH returns 2. Bob is not lowered because GT forbids it, so bob does not contribute to the count. Without CH, the command returns **1** because only carol is a new member.

From this, you can design metrics:

- **added_count:** call ZADD without CH if only counting newly added members.
- **changed_count:** call ZADD CH to count newly added members **and** members whose score actually changed.
- **accepted_candidate_count:** not identical to either metric above; requires additional application logic, because a candidate keeping the same score may be considered valid yet produce no change.

### 7.2. Same Score Is Not a Change

Suppose alice has score 100. **ZADD key CH 100 alice** returns 0. Even if Java formats 100.0 instead of 100, Redis compares the stored numeric score; an equal numeric value does not count as a member with a new score.

Do not use CH to count **successfully processed requests**: one valid request may write the same score and return 0, while a single multi-member ZADD request can return greater than 1.

## 8. Scores, Ranks, and Numeric Values Requiring Care

### 8.1. Score Is Numeric, Member Is Identity Data

Sorted Set maintains order **by ascending score**; many commands can query in reverse to get high scores first.

~~~bash
redis-cli -p 6379 DEL lab:zadd:rank
redis-cli -p 6379 ZADD lab:zadd:rank 100 alice 100 bob 90 carol
redis-cli -p 6379 ZRANGE lab:zadd:rank 0 -1 WITHSCORES
redis-cli -p 6379 ZRANGE lab:zadd:rank 0 -1 REV WITHSCORES
redis-cli -p 6379 ZRANK lab:zadd:rank alice
redis-cli -p 6379 ZREVRANK lab:zadd:rank alice
~~~

**ZRANGE** retrieves members in score order; **REV** reverses direction (ZRANGE with REV syntax is supported on modern Redis). **ZRANK** is the 0-based position in ascending order; **ZREVRANK** is the position in descending order. Ranks can change when another member's score is updated, even if the observed member's own score does not change.

When **two members have the same score**, Redis uses a deterministic order based on lexicographical byte order of the member strings. Thus equal scores do not mean completely random ranking, but if business logic wants tie-breaking by time or a custom rule, you must design it explicitly; do not assume ZADD always preserves insertion order.

### 8.2. Double Precision of Scores

Redis stores scores as **floating-point double** (IEEE 754). Consequences:

- Integer scores within double's exact range (such as integers whose magnitude does not exceed **2^53**) are more reliable for exact score calculations.
- Decimal numbers like 0.1 do not have an exact binary representation; repeated additions can introduce rounding differences.
- If using time as score, standardize **seconds/milliseconds** or another unit and check the exact representable range. Standard millisecond Unix timestamps lie within double's exact integer range, whereas current nanosecond timestamps can exceed it.
- Do not use double scores to replace financial models requiring exact decimal arithmetic. When possible, use integers representing the smallest unit, and control value bounds and conversions.
- **NaN** is not a valid score for ZADD; clients must reject invalid inputs, especially results from division by zero or abnormal calculations.

GT/LT compares the **double value accepted/stored by Redis**, not the raw text string submitted by a user. Nearly equal scores can become equal after rounding, causing **ZADD GT CH** not to update even though the two original decimal strings looked different.

### 8.3. Tied Scores and Rank Stability Requirements

A leaderboard may require "for equal scores, whoever achieved the score earlier ranks higher". Redis **does not automatically record when each member reached a score**. If a secondary criterion is needed, you can:

1. Store timestamps in a separate key/data structure and merge at the application layer.
2. Design a composite score encoding two criteria within double's exact range, with clear bounds and concurrency tests.
3. Use a different data system if queries require more complex multi-field sorting and pagination.

Avoid unverified "add a tiny decimal fraction to tie-break" formulas: double rounding can wipe out that fraction or invert order as numbers grow.

### 8.4. TTL Attaches to the Sorted Set Key

By default **EXPIRE/TTL** applies to the **entire ZSet key**, not individual members. Updating or adding members in an existing key with ZADD normally **does not remove the key's TTL**. When the ZSet expires or is deleted/evicted, all members disappear; a subsequent ZADD without XX can create a new ZSet.

~~~bash
redis-cli -p 6379 DEL lab:zadd:ttl
redis-cli -p 6379 ZADD lab:zadd:ttl 10 alice
redis-cli -p 6379 EXPIRE lab:zadd:ttl 120
redis-cli -p 6379 ZADD lab:zadd:ttl GT CH 20 alice
redis-cli -p 6379 TTL lab:zadd:ttl
~~~

The TTL continues counting down if the key has not expired. If creating a new key with ZADD requires an immediate TTL, use an appropriate atomic initialization and expiration strategy to avoid a crash window between **ZADD** and **EXPIRE** when TTL is mandatory.

## 9. Contention Between Clients and Limits of ZADD Conditions

### 9.1. GT Preserves the Highest Score on a Single Primary

Suppose alice currently has score 100; two workers propose 110 and 130:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis primary
    participant B as Worker B
    A->>R: ZADD board GT CH 110 alice
    R-->>A: 1
    B->>R: ZADD board GT CH 130 alice
    R-->>B: 1
    Note over R: Final score = 130
~~~

If the two commands run in the opposite order, worker B writes 130 first; the later GT 110 does not write and returns 0. In both orders, the final score is **130** on that primary, provided all writers follow the GT rule and no deletions, expirations, or overwrites occur from another path.

**The check and write of a single ZADD are processed atomically by Redis at the single-command level.** You do not need a ZSCORE → compare in Java → ZADD sequence to keep a high score; that sequence has a race condition between read and write.

### 9.2. LT Keeps the Best Mark When Smaller Is Better

Suppose scores store **completion time in milliseconds**, where less is better. Two workers produce 190 and 175 for the same member:

~~~text
ZADD best-times LT 190 alice
ZADD best-times LT 175 alice
~~~

LT allows creating a new member and lowers the score only when the new time is shorter. The final result is **175** if no other operation breaks the rule. If participants must be pre-registered, use **XX LT** and handle missing members as a separate business error.

### 9.3. Updating Only If the Old Score Equals a Specific Value

GT/LT only compare the **direction of change** of the score; they do not verify that **the score still equals the exact value the client read**. For example, a workflow moving a status from "scheduled at 10:00" to "11:00" only if another worker has not altered the schedule cannot be protected by XX/GT/LT alone.

In that case, consider **WATCH/MULTI/EXEC** or a Lua script that executes ZSCORE, compares against expected, and then calls ZADD in one atomic operation. For instance, the script below updates the member only if the old score matches the **normalized numeric string** returned by Redis:

~~~lua
-- KEYS[1]: Sorted Set key
-- ARGV[1]: member
-- ARGV[2]: expected score previously read from ZSCORE
-- ARGV[3]: valid new score
local old = redis.call('ZSCORE', KEYS[1], ARGV[1])
if not old then return 0 end
if old ~= ARGV[2] then return 0 end
redis.call('ZADD', KEYS[1], ARGV[3], ARGV[1])
return 1
~~~

This is only a CAS illustration. In production, validate that **new score is a valid number** before writing, normalize expected score representation or use a numeric comparison policy with a clear domain, verify key type, and decide whether a missing member may be created. A script runs atomically relative to other commands on the same instance, but if a complex operation fails after already writing, Redis does not automatically roll back earlier writes in the script.

### 9.4. Why Conditional ZADD Alone Does Not Guarantee Durable Updates

GT, LT, NX, and XX enforce conditions **on a single Redis primary at the moment the command executes**. Redis replication is normally asynchronous; a command acknowledged by the primary may not yet have reached a replica before a failover. TTL, eviction, or DEL can remove the key; when the key is recreated, old score history is no longer there for comparison.

If the application uses Sorted Set as a **leaderboard cache** backed by a source database, this risk can be handled by rebuilding. If Redis is the sole source of truth for a critical event, evaluate persistence, backups, acknowledgments, RPO/RTO, and business replayability. A ZADD GT option alone does not create immutable history or durable commits.

## 10. Business Examples: Choosing the Right Option Set

| Need | Usage | Reason |
| --- | --- | --- |
| Register initial score without overwriting | **ZADD rank NX initial member** | Adds only new members |
| Reload scores for registered members | **ZADD rank XX score member** | Does not create unlisted members |
| Keep highest score | **ZADD rank GT CH score member** | Adds new members, existing only increase; CH reports changes |
| Raise score for existing players only | **ZADD rank XX GT CH score member** | XX blocks unregistered players |
| Keep best (smallest) time | **ZADD times LT CH duration member** | Lowers score only when better |
| Move deadline earlier without adding jobs | **ZADD schedule XX LT CH deadline jobId** | Prevents late updates from creating new jobs |
| Count newly added members in batch | **ZADD rank NX ...** | Default reply is count of new members |
| Count members with changed scores in batch | **ZADD rank CH ...** | Reply includes new and score-changed members |
| Add bonus points to a member | **ZINCRBY** or **ZADD INCR** | Avoids read-score-add-write in Java |
| Add points only if member already exists | **ZADD rank XX INCR delta member** | Returns new score or null |

### 10.1. Task Schedules: Why GT vs. LT Depends on Convention

A scheduling Sorted Set often stores scores as **Unix timestamps**: smaller scores represent earlier times. If a job may only be pulled **earlier**, use **LT**. If it may only be pushed **later**, use **GT**. If business rules allow moving in both directions, use **XX** without GT/LT.

A scheduled timestamp stored as a score does not prove the job has executed. Having a consumer claim and remove the job from the ZSet, record execution state, or handle retries is a separate protocol; do not assume ZADD XX updating a deadline provides exactly-once semantics for workers.

### 10.2. High-Score vs. Fastest-Time Leaderboards

A highest-score leaderboard should use the same GT convention across all writers. A "fastest time" board uses LT. If you try to share one Sorted Set for both goals with one writer using GT and another using LT, scores can oscillate and lose monotonicity.

Name keys and define domains clearly:

~~~text
game:season:2026:highest-score   -> GT
race:2026:fastest-time-ms        -> LT
jobs:reminder:due-at-ms          -> XX/GT/LT depending on rescheduling rules
~~~

For scores that require deductions or reversals, **GT** may be unsuitable because it blocks decreases. In that case, compute exact scores in an authoritative data store and use plain ZADD or CAS instead of forcing the logic through GT.

## 11. Java Lettuce: Reading the Right Return Type When Updating Scores

Java applications should use a Redis client that supports Sorted Sets and the options of the deployed Redis version. The example below uses **Lettuce**, connecting to a lab Redis at **127.0.0.1:6379**, demonstrating **ZAddArgs** and the difference between **member count** and **score**. Declare the matching Lettuce dependency in your project; when using GT/LT, the server must support those options.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ZAddArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ConditionalZAddDemo {
    private ConditionalZAddDemo() {}

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String key = "lab:java:zadd:leaders";

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            redis.del(key);

            // NX: add alice only if absent.
            Long created = redis.zadd(
                    key, ZAddArgs.Builder.nx(), 100.0, "alice");

            // Does not modify existing alice: returns 0.
            Long blocked = redis.zadd(
                    key, ZAddArgs.Builder.nx(), 150.0, "alice");

            // XX + CH: update existing member score and count changes.
            Long updated = redis.zadd(
                    key, ZAddArgs.Builder.xx().ch(), 120.0, "alice");

            // GT + CH: raise score only when proposed score is higher.
            Long improved = redis.zadd(
                    key, ZAddArgs.Builder.gt().ch(), 130.0, "alice");
            Long notImproved = redis.zadd(
                    key, ZAddArgs.Builder.gt().ch(), 125.0, "alice");

            // ZINCRBY returns the new score, not the changed member count.
            Double afterBonus = redis.zincrby(key, 5.0, "alice");
            Double current = redis.zscore(key, "alice");

            System.out.println("created = " + created);       // 1
            System.out.println("blocked = " + blocked);       // 0
            System.out.println("updated = " + updated);       // 1
            System.out.println("improved = " + improved);     // 1
            System.out.println("notImproved = " + notImproved);// 0
            System.out.println("afterBonus = " + afterBonus); // 135.0
            System.out.println("current = " + current);       // 135.0

            redis.del(key); // Clean up key only in lab environment.
        } finally {
            client.shutdown();
        }
    }
}
~~~

Key distinctions in Java:

| API | Typical Return Type | Interpretation |
| --- | --- | --- |
| **zadd(key, score, member)** | Long | Number of new members, 0 if only existing member score updated |
| **zadd(key, args, score, member)** | Long | Number of new members, or changed members if args contains CH |
| **zscore(key, member)** | Double or null | Member's score, null when absent |
| **zincrby(key, delta, member)** | Double | New score after incrementing |
| **zcard(key)** | Long | Total number of existing members |
| **zrank(key, member)** | Long or null | 0-based position in ascending score order |

In the example, **created/updated/improved** are ZADD reply counters, while **afterBonus/current** are scores. If using **ZADD INCR** via the corresponding Lettuce API in your version, expect **the new score or null**, and do not coerce it to Long just because other ZADD calls return Long.

Lettuce overloads and builder names can change across major versions. When integrating into a real project, check the API/JavaDoc of your pinned dependency version, especially if using an older client version that does not yet support GT/LT.

### 11.1. Distinguishing Valid Nulls from Exceptions

**ZSCORE returning null** indicates an absent member. **ZADD INCR with an unmet condition can also return null**, meaning no score update occurred. By contrast, Redis key type mismatches, unsupported commands, denied permissions, or timeouts surface as client exceptions.

Never write code like "if return value equals 0 then throw RedisException". ZADD CH returning 0 is normal when a score does not increase, and may be the exact intended behavior of a high-score algorithm.

### 11.2. When Multiple Java Workers Update the Same Member

If all workers use **ZADD GT**, Redis ensures a member's score never decreases **on the current primary**. Clients do not need a lock inside Java solely to compare increasing scores. However, surrounding business actions such as logging events, updating a source database, or sending a "new personal best" notification still need proper idempotency/transaction design.

For instance, CH returning 1 for a successful update does not mean an external event will be processed exactly once. A timeout can occur after ZADD executed, and a retry can return 0 because the new score was already saved. If logic sends a notification only when CH=1, a lost reply can drop the notification. Use event recording or synchronization with an authoritative source when such notifications are critical.

## 12. Hands-On Verification of NX, XX, GT, LT, CH, and INCR

Run the steps below on a **lab Redis** at port **6379**, touching only keys prefixed with **lab:zadd:**. Execute them sequentially on a learning Redis instance. Some options such as GT/LT or ZRANGE REV require a sufficiently recent Redis version.

### Step 1 — Verify Score and Order

~~~bash
redis-cli -p 6379 DEL lab:zadd:lesson
redis-cli -p 6379 ZADD lab:zadd:lesson 70 alice 90 bob
redis-cli -p 6379 ZCARD lab:zadd:lesson
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

Expect ZADD to return **2** and ZCARD to return **2**. ZRANGE returns alice with score 70 then bob with score 90. Display formatting in redis-cli may vary between raw and RESP modes, but the score order remains the same.

### Step 2 — NX and XX

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson NX 100 alice
redis-cli -p 6379 ZADD lab:zadd:lesson NX 50 carol
redis-cli -p 6379 ZADD lab:zadd:lesson XX 110 bob
redis-cli -p 6379 ZADD lab:zadd:lesson XX 40 dave
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

Expected:

- NX 100 alice → **0**; alice stays 70.
- NX 50 carol → **1**; adds carol.
- XX 110 bob → **0**; bob updates to 110, but no new member is added.
- XX 40 dave → **0**; dave is not added.
- ZRANGE in ascending order: carol 50, alice 70, bob 110.

### Step 3 — CH Exposes Updated Member Counts

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson CH 80 alice
redis-cli -p 6379 ZADD lab:zadd:lesson CH 80 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX CH 120 bob
redis-cli -p 6379 ZSCORE lab:zadd:lesson bob
~~~

The first call returns **1** because alice changes 70 → 80. The second returns **0** because alice is already 80. XX CH 120 bob returns **1** because bob changes 110 → 120; ZSCORE bob returns **120**.

### Step 4 — GT and LT Block Wrong-Direction Updates

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 60 alice
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 100 alice
redis-cli -p 6379 ZADD lab:zadd:lesson LT CH 110 alice
redis-cli -p 6379 ZADD lab:zadd:lesson LT CH 75 alice
redis-cli -p 6379 ZSCORE lab:zadd:lesson alice
~~~

Alice starts this step at 80:

1. GT 60 → **0**; score 80 remains.
2. GT 100 → **1**; score becomes 100.
3. LT 110 → **0**; score 100 remains.
4. LT 75 → **1**; score becomes 75.
5. ZSCORE confirms the final score is **75**.

### Step 5 — GT with New Members and XX GT

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 1 erin
redis-cli -p 6379 ZADD lab:zadd:lesson XX GT CH 2 frank
redis-cli -p 6379 ZSCORE lab:zadd:lesson erin
redis-cli -p 6379 ZSCORE lab:zadd:lesson frank
~~~

Erin is a new member, so GT CH adds erin with score **1**, returning 1. Frank is also absent, but XX forbids insertion, so XX GT CH returns 0 and ZSCORE frank is null. GT does not compare erin's score against other members.

### Step 6 — INCR Returns Score Instead of Count

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson INCR 5 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX INCR 3 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX INCR 3 missing
redis-cli -p 6379 ZADD lab:zadd:lesson NX INCR 3 alice
redis-cli -p 6379 ZSCORE lab:zadd:lesson alice
~~~

Alice starts this step at 75. INCR 5 returns **80**; XX INCR 3 returns **83**. XX INCR missing and NX INCR alice both return null because their conditions fail. Final ZSCORE alice is **83**.

### Step 7 — Multi-Member Command and Change Count

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 100 alice 130 bob 25 george
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

At the end of step 6, alice=83 and bob=120. The GT CH command updates alice to 100, bob to 130, and adds george=25: **three members changed**, so the reply is **3**. Omitting CH in an equivalent example would return only **1** because george is the only new member.

### Step 8 — Invalid Option Errors

On the same lab Redis, try:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson NX XX 10 alice
redis-cli -p 6379 ZADD lab:zadd:lesson GT LT 10 alice
redis-cli -p 6379 ZADD lab:zadd:lesson NX GT 10 alice
~~~

These three combinations are **invalid**; Redis must reject them rather than treating the command as a valid update returning 0. A syntax error and an unmet condition are two distinct cases.

### Step 9 — Clean Up Lesson Data

~~~bash
redis-cli -p 6379 DEL lab:zadd:lesson lab:zadd:basic lab:zadd:nx lab:zadd:xx
redis-cli -p 6379 DEL lab:zadd:batch lab:zadd:gt lab:zadd:lt lab:zadd:ch
redis-cli -p 6379 DEL lab:zadd:incr lab:zadd:rank lab:zadd:ttl
~~~

DEL returns the number of keys actually deleted. Delete only lab keys you created; do not use FLUSHDB or FLUSHALL to clean up an exercise.

## 13. Common Errors, Complexity, and Redis Cluster Impact

### 13.1. Distinguishing 0/Null Results from Redis Errors

| Result or Situation | Nature | Appropriate Handling |
| --- | --- | --- |
| **ZADD without CH returns 0** | No new member added | An existing member's score may have changed; do not treat as error |
| **ZADD CH returns 0** | No new member or score change | May be equal score or blocked by condition; valid result |
| **ZADD INCR returns null** | Condition blocked the increment | No update occurred; distinguish from valid score 0 |
| **ZSCORE returns null** | Member/key absent | Normal data branch |
| **ERR syntax error** | Invalid NX/XX/GT/LT combination or bad syntax | Fix code and check Redis version; do not blindly retry |
| **ERR wrong number of arguments** | Missing score/member pair or INCR given more than one pair | Fix request |
| **ERR value is not a valid float** | Unparseable score or invalid NaN value | Validate input, units, and calculation results |
| **WRONGTYPE** | Key currently holds String/Hash/List instead of Sorted Set | Fix schema/naming, do not overwrite arbitrarily |
| **NOAUTH / NOPERM** | Unauthenticated connection or insufficient ACL | Check user/permissions, avoid over-granting |
| **OOM** | Redis rejected write due to memory policy/state | Check maxmemory, eviction, and data size |
| **READONLY** | Writing to a read-only replica | Reconnect to the appropriate primary/master |
| **MOVED / ASK** | Cluster requires slot redirection | Use a cluster-aware client to update routing |
| **Timeout / connection lost** | Complete reply not received | Command may have run; check idempotency before retrying |

Sending ZADD on a key previously holding a String causes Redis to return **WRONGTYPE**, rather than converting the key into a Sorted Set. If the key **does not exist**, ZADD can automatically create a new Sorted Set when allowed by the condition; this distinction must be accounted for in key design.

### 13.2. Retry After Timeout: Difference Between GT and INCR

Suppose a client sends:

~~~text
ZADD board GT CH 120 alice
~~~

The command succeeds, but the reply is lost. When retrying with the same **absolute score 120**:

- If alice already reached 120 and nothing violated the rule, the second GT CH returns **0** without adding another 120 points. The score-update effect is safe to repeat in this situation.
- If business logic relies on **CH=1 to emit an event**, the retry returning CH=0 may cause the application to miss notifying that the score rose on the first attempt.

With:

~~~text
ZADD board INCR 5 alice
~~~

a retry can **add 5 a second time**, corrupting the score. When an increment represents a business event, the application needs a **request ID**, a processed-events table, or an equivalent confirmation mechanism. Atomic server-side increment alone does not provide exactly-once guarantees for requests from external systems.

Even with **ZADD XX score member**, retrying an absolute score can overwrite a newer update from another client, and with GT/LT a stale proposed score may be blocked by a newer score. Choose retry strategies based on how scores are defined, not merely on the command name ZADD.

### 13.3. Complexity and Large Datasets

ZADD typically costs around **O(log N) per member**, where N is the number of members in the Sorted Set; updating M members in one command can cost around **O(M log N)**. A very large batch increases single-call CPU time and can affect p95/p99 latency for other clients.

Practical guidelines:

- Bound batches by member count and total bytes sent; use pipelining/batching sensibly when many small commands are needed.
- Do not use one giant ZSet as a shared structure across all tenants when some tenants receive heavy traffic; one Redis key belongs to one master in Cluster.
- **ZRANGE** can return huge payloads if fetching everything with **0 -1 WITHSCORES**. In paginated apps, use bounded rank/score ranges while understanding that ranks can shift as scores update.
- **ZSCAN** can scan large sets in chunks; it does not provide rank-ordered results or an immutable snapshot while data is being modified.
- Measure **ZCARD**, **MEMORY USAGE**, **INFO commandstats**, **SLOWLOG**, and Java-side latency under realistic load; member count alone does not reflect value sizes or key hotness.

### 13.4. Redis Cluster Routes by Sorted Set Key

A **ZADD** command targets **one Redis key**, so members within the same ZSet do not have separate hash slots. All members of a leaderboard such as **game:season:2026:leaders** reside on the same master owning that key's slot. Hash tags like **game:{season-2026}:leaders** are useful when a transaction or script must touch other related keys in the same slot.

~~~text
game:{season-2026}:leaders  -> one ZSet on one slot
game:{season-2026}:meta     -> another key, same slot via hash tag
game:{season-2027}:leaders  -> may be on another slot/master
~~~

Cluster-aware clients must handle topology and MOVED/ASK when slot ownership changes. **ZADD GT/LT is not a cross-shard consensus protocol**, and an extremely hot ZSet will not automatically split across masters simply by adding nodes. To distribute load for a massive leaderboard, design multiple partitions along business boundaries and merge results with explicit ordering and atomicity trade-offs.

Because ZADD takes **one Redis key**, it does not trigger **CROSSSLOT** merely by updating multiple members in one command. However, when a transaction or Lua script touches **additional keys**, those keys must satisfy Redis Cluster's same-slot requirement. In Java Lettuce, connecting to Cluster requires **RedisClusterClient** to discover topology and route commands; the standalone RedisClient example earlier is only for a single lab Redis instance.

## 14. ZADD Selection Checklist and Self-Check

### 14.1. Before Implementing

| Question | Decision Rule |
| --- | --- |
| Should new members be added? | Use **XX** to allow modifying existing only; **NX** to create only |
| May scores rise and fall freely? | Use plain ZADD when both directions are allowed |
| Should only the highest score be kept? | Use **GT**, or **XX GT** if new members must not be added |
| Should only the lowest score be kept? | Use **LT**, or **XX LT** if new members must not be added |
| Need to count **new** members? | Default reply of ZADD without INCR |
| Need to count members whose **score actually changed**? | **ZADD CH** |
| Need the new score after adding a delta? | **ZADD INCR** or **ZINCRBY** |
| Need to compare against expected score/version before writing? | WATCH/MULTI/EXEC or Lua CAS, not NX/XX/GT/LT alone |
| Need a TTL? | Set expiration on the **key** per lifecycle policy |
| Might retries happen after timeout? | Distinguish absolute scores from INCR deltas; define idempotency |
| Running Redis Cluster? | Use a cluster-aware client; one ZSet stays on one slot |
| Are there numeric/precision limits on scores? | Control doubles, NaN, decimals, and integer bounds |

### 14.2. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "ZADD returning 0 means no update occurred." | By default ZADD counts only new members; existing members' scores may have changed. |
| "CH returns the number of commands that succeeded." | CH returns the number of new or score-changed members, not request count. |
| "NX checks whether the Redis key does not exist." | ZADD's NX checks whether the **member** is absent from the Sorted Set. |
| "XX GT allows adding new players with high scores." | XX blocks new members; GT only constrains score direction for existing members. |
| "GT adds only if the score is higher than all other members." | GT compares against **that same member's old score**. |
| "GT/LT never add new members." | They add new members unless XX is also specified. |
| "NX GT both creates new and raises scores." | NX and GT cannot be combined. GT already allows insertion when XX is omitted. |
| "INCR returns an Integer count of changed members." | INCR returns the new score, or null if the condition was not met. |
| "Equal scores mean member order is random." | Redis uses deterministic member ordering when scores are tied. |
| "A ZSet in Cluster distributes members across nodes." | One Redis key belongs to one hash slot; members do not have separate slots. |
| "ZADD GT prevents all data loss on failover." | Replication is usually asynchronous; the latest write can still be lost. |

### 14.3. Self-Check Questions

1. A ZSet contains alice=10. What number does **ZADD board 20 alice** return and what is alice's score afterward?
2. Switching to **ZADD board CH 20 alice**, how does the result change?
3. Does **ZADD board NX 15 alice** write if alice already exists? How does this condition differ from **SET key value NX**?
4. Does **ZADD board XX 5 bob** create bob if bob does not exist yet?
5. If alice=100, how do **ZADD board GT CH 90 alice** and **ZADD board LT CH 90 alice** differ?
6. Does **ZADD board GT 5 carol** add carol when the highest score in the ZSet is already 100?
7. How do **ZADD board XX GT CH 120 alice** and **ZADD board XX GT 120 alice** differ in **return value** when alice goes from 100 to 120?
8. With alice=10, does **ZADD board INCR 5 alice** return 1, 0, or score 15?
9. Why should you not unconditionally retry **ZADD INCR** after a timeout?
10. What does a batch where alice increases score and bob is newly added return with CH? And without CH?
11. Why should double scores not be used for monetary calculations needing precision to the smallest unit without a conversion rule?
12. Does Redis Cluster automatically split a Sorted Set into multiple shards when a leaderboard grows too large?

**Hints:** (1) returns 0, score becomes 20; (2) CH returns 1; (3) no, ZADD NX checks member while SET NX checks key; (4) no; (5) GT blocks, LT updates and CH returns 1; (6) yes, because carol is new; (7) with CH returns 1, without CH returns 0; (8) returns score 15; (9) delta could be added twice; (10) CH returns 2, default returns 1; (11) floating-point rounding/precision limits; (12) no, one key belongs to one slot.

Mastering ZADD means distinguishing **write rules** from **result-counting rules**. NX/XX control member presence; GT/LT control score change direction; CH reports how many members were actually added or had scores changed; INCR returns the post-increment score. When using Sorted Sets in multi-worker Java applications, combine these options with numeric type controls, TTL, timeout/retry handling, and Redis load monitoring to preserve accurate business semantics.
