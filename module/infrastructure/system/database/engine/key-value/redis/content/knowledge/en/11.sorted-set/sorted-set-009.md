# ZUNION, ZINTER, ZDIFF, and Weighted Set Combinations

## 1. When One Leaderboard Is No Longer Enough to Answer Business Questions

Redis **Sorted Set (ZSet)** is a collection of unique *members*, each attached to a **score**. Redis organizes members in ascending score order; if two scores are equal, Redis uses byte-level lexicographical member order to break ties. ZSet is especially well suited for leaderboards, activity scores, weighted object classification, priority schedules, and eligibility lists.

When an application maintains **multiple ZSets**, set operations unlock Redis's power without pulling all data into the Java application:

- **`ZUNION`**: gathers members appearing in *at least one* input set, combining scores for overlapping members.
- **`ZINTER`**: keeps only members appearing in *all* input sets, combining scores per the chosen rule.
- **`ZDIFF`**: keeps members in the **first** set that are absent from the remaining sets, keeping scores from the first set.
- **`WEIGHTS`** and **`AGGREGATE`**: specify how to scale and aggregate scores during union/intersection—for instance, making quiz scores worth twice project scores.

For example, an online learning system stores quiz and project scores:

~~~text
quiz-score    = {alice: 10, bob: 5, cara: 7}
project-score = {alice:  3, bob:12, diana:9}
~~~

Questions might include:

1. Who has a score in at least one activity and what is their **total score**?
2. Who participated in **both** activities?
3. Who has a quiz score but **no** project score yet?
4. If quiz weight is **2** and project weight is **3**, how does the leaderboard change?

Redis can answer all four questions via ZSet commands, rather than running `ZRANGE` on each set, merging in the JVM, and writing back.

### Learning Objectives

After this lesson, learners can:

1. Accurately explain the differences between union, intersection, and difference of ZSets.
2. Read and use the syntax of `ZUNION`, `ZINTER`, `ZDIFF`, and their three corresponding `*STORE` commands.
3. Manually compute scores under `WEIGHTS` and `AGGREGATE SUM/MIN/MAX`.
4. Distinguish *transient read* results from results written into a destination key.
5. Handle empty sets, duplicate members, type errors, and keys across different hash slots.
6. Apply them to weighted rankings, cohorts, candidate filtering, Java Lettuce, and performance diagnostics.

## 2. ZSet Review: Members Are Unique, Scores May Repeat

Create the ZSets used throughout:

~~~redis
ZADD lab:z:quiz 10 alice 5 bob 7 cara
ZADD lab:z:project 3 alice 12 bob 9 diana
~~~

Foundational commands:

~~~redis
ZCARD lab:z:quiz
# (integer) 3

ZSCORE lab:z:quiz alice
# "10"

ZSCORE lab:z:quiz diana
# (nil) - diana is not in quiz

ZMSCORE lab:z:quiz alice bob diana
# Returns scores 10, 5, and nil respectively

ZRANGE lab:z:quiz 0 -1 WITHSCORES
# bob 5, cara 7, alice 10 (displayed as member-score pairs)
~~~

For ZSets:

- Each member appears **at most once** per key. `ZADD` with an existing member and a new score normally updates the score without creating a duplicate.
- Two different members **may share the same score**. This is why scores alone should never be used as identifiers.
- Ranking order relies on **score** (and member on ties), not on `ZADD` call timing.
- `TYPE lab:z:quiz` returns `zset`. If a key holds String/Hash/List, ZSet-only commands return `WRONGTYPE`.
- Redis stores scores as **double** floating-point numbers; not every decimal fraction has an exact binary representation.

### Member Ordering and Set Operations Are Distinct Concepts

To know whether a member belongs to a result, check set membership. To know how results are ranked, check the score **after aggregation**. For example, `bob` has the lowest quiz score yet the highest project score; in a weighted union, `bob`'s position can change completely.

## 3. Common Syntax: numkeys, Keys, and Options

Direct-return commands (supported since Redis 6.2):

~~~text
ZUNION numkeys key [key ...] [WEIGHTS weight [weight ...]]
       [AGGREGATE SUM|MIN|MAX] [WITHSCORES]

ZINTER numkeys key [key ...] [WEIGHTS weight [weight ...]]
       [AGGREGATE SUM|MIN|MAX] [WITHSCORES]

ZDIFF numkeys key [key ...] [WITHSCORES]
~~~

`numkeys` is the count of input keys that follow. Example:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WITHSCORES
~~~

`2` tells Redis there are **two input keys**. It does **not** mean take the first two members.

With a single input:

~~~redis
ZUNION 1 lab:z:quiz WITHSCORES
~~~

the result has the same membership and scores as that set. With three keys, pass `numkeys=3` followed by all three keys. When `WEIGHTS` is specified, provide **one weight per key**, in the exact order the keys appear.

### Do Not Conflate the Options

| Option | Used With | Effect |
|---|---|---|
| `WEIGHTS` | ZUNION, ZINTER, and STORE variants | Multiplies each input set's scores by its corresponding weight |
| `AGGREGATE SUM` | ZUNION, ZINTER, and STORE | Sums weighted scores; this is the default aggregation |
| `AGGREGATE MIN` | ZUNION, ZINTER, and STORE | Picks the **smallest** score among present contributions |
| `AGGREGATE MAX` | ZUNION, ZINTER, and STORE | Picks the **largest** score among present contributions |
| `WITHSCORES` | Direct-return ZUNION, ZINTER, ZDIFF | Includes scores alongside members |
| Without `WITHSCORES` | Corresponding read commands | Returns members only |

**`ZDIFF` does not support `WEIGHTS` or `AGGREGATE`.** Difference considers only membership of subtracted sets; remaining members keep their scores from the first key.

## 4. ZUNION: Combining Sets and Aggregating Scores

Union keeps every member present in at least one input:

~~~text
quiz    = {alice, bob, cara}
project = {alice, bob, diana}

union   = {alice, bob, cara, diana}
~~~

Run:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WITHSCORES
~~~

By default, Redis **sums** scores of the same member across sets:

| Member | Quiz | Project | Default Union Score |
|---|---:|---:|---:|
| alice | 10 | 3 | 13 |
| bob | 5 | 12 | 17 |
| cara | 7 | Absent | 7 |
| diana | Absent | 9 | 9 |

Result viewed in **ascending score order**:

~~~text
cara   7
diana  9
alice 13
bob   17
~~~

Members missing from one set are **not excluded** from union results. Under `AGGREGATE SUM`, only **actually present** contributions are summed; a member present in only one set takes its score from that input (scaled by weight if specified).

### Unioning More Than Two Sets

~~~redis
ZADD lab:z:bonus 2 alice 4 cara 6 erin
ZUNION 3 lab:z:quiz lab:z:project lab:z:bonus WITHSCORES
~~~

For example, `alice` receives `10 + 3 + 2 = 15`, `cara` receives `7 + 4 = 11`, and `erin` receives `6`. When combining multiple score sources, standardize **score units** first; never directly add "points out of 100" with "percentages" or "milliseconds" as if they were the same unit.

## 5. ZINTER: Intersecting Sets to Keep Common Members

Intersection keeps only members present in **all input keys**:

~~~text
quiz    = {alice, bob, cara}
project = {alice, bob, diana}

inter   = {alice, bob}
~~~

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WITHSCORES
~~~

With default `SUM` aggregation:

~~~text
alice 13   (10 + 3)
bob   17   ( 5 + 12)
~~~

`cara` is not in project and is **excluded**, despite scoring 7 in quiz. `diana` is absent from quiz and is also excluded. This is the fundamental difference from `ZUNION`.

### Example: Filtering Candidates Meeting Two Criteria

~~~text
skills:java         = {alice, bob, cara}
skills:redis        = {alice, bob, diana}
candidates knowing both = {alice, bob}
~~~

If scores in both sets represent proficiency, `ZINTER` both filters qualified candidates and computes combined scores. If sets merely represent yes/no membership, plain **Set** with `SINTER` can be lighter and clearer; do not force ZSet when scores are unneeded.

## 6. ZDIFF: Directional Difference Preserving First-Set Scores

Set difference is **not commutative**:

~~~text
A \ B = members in A but not in B
B \ A = members in B but not in A
~~~

With the sample data:

~~~redis
ZDIFF 2 lab:z:quiz lab:z:project WITHSCORES
# cara 7

ZDIFF 2 lab:z:project lab:z:quiz WITHSCORES
# diana 9
~~~

In the first expression, `cara` keeps score `7` from `lab:z:quiz`. `ZDIFF` does not add scores, apply weights to surviving elements, or accept `AGGREGATE MIN/MAX`.

### Difference with Multiple Sets

~~~redis
ZDIFF 3 lab:z:quiz lab:z:project lab:z:bonus WITHSCORES
~~~

Redis takes members from the **first set**, then removes any member present in **any** subsequent set. Above, `cara` is in bonus while `alice` and `bob` are in project, leaving an empty result.

Difference fits questions such as:

- Who completed the quiz but has not submitted any project yet?
- Which recommended items already appear in at least one "viewed/purchased" exclusion set?
- Which members belong to list A and not blocklist B?

If you want to **filter membership and compute weighted scores**, separate the two stages: member filtering and business score computation; do not pass `WEIGHTS` to `ZDIFF`, as it is unsupported.

## 7. WEIGHTS: Scaling Each Set's Contribution

`WEIGHTS` multiplies scores in **each source set** by a factor before applying `AGGREGATE`. Syntax:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 WITHSCORES
~~~

Here:

- Scores in `lab:z:quiz` are multiplied by **2**.
- Scores in `lab:z:project` are multiplied by **3**.
- Default aggregation is **SUM**.

Formula for member `m` in union:

\[
\operatorname{score}_{union}(m)
= \sum_{i:\,m\in K_i} w_i\,s_i(m)
\]

In intersection, the member must be in **every** set:

\[
\operatorname{score}_{inter}(m)
= \sum_{i=1}^{n} w_i\,s_i(m),
\qquad m\in\bigcap_{i=1}^{n} K_i
\]

With the sample data:

| Member | Quiz × 2 | Project × 3 | Weighted Union Score |
|---|---:|---:|---:|
| alice | 10 × 2 = 20 | 3 × 3 = 9 | **29** |
| bob | 5 × 2 = 10 | 12 × 3 = 36 | **46** |
| cara | 7 × 2 = 14 | Absent | **14** |
| diana | Absent | 9 × 3 = 27 | **27** |

`ZUNION ... WEIGHTS 2 3 WITHSCORES` sorted ascending:

~~~text
cara   14
diana  27
alice  29
bob    46
~~~

For intersection:

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 WITHSCORES
# alice 29
# bob   46
~~~

### Weights Do Not Have to Be Positive Integers

Redis uses double scores, so fractional or negative weights can be used when **business semantics require them**:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 0.4 0.6 WITHSCORES
~~~

For instance, `alice` receives `10 × 0.4 + 3 × 0.6 = 5.8`. With negative weights, a set's contribution is subtracted from the final score; useful for penalties when formulas are clearly specified.

Do not arbitrarily pick huge/tiny weights or sum many decimals expecting financial-ledger precision. Double scores can exhibit representation drift; integers above double's exact integer threshold also require special care.

## 8. AGGREGATE SUM, MIN, and MAX: Same Membership, Different Scores

After multiplying by weights, Redis offers three aggregation modes:

| Mode | Resulting Score for Multi-Source Members | Common Meaning |
|---|---|---|
| `SUM` (default) | Sum of weighted scores | Total points/contributions |
| `MIN` | Smallest among present contributions | "Weakest link" performance |
| `MAX` | Largest among present contributions | Best single evaluation |

### Comparing on the Same Dataset

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE SUM WITHSCORES
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MIN WITHSCORES
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MAX WITHSCORES
~~~

| Member | Quiz Contribution | Project Contribution | SUM | MIN | MAX |
|---|---:|---:|---:|---:|---:|
| alice | 20 | 9 | 29 | 9 | 20 |
| bob | 10 | 36 | 46 | 10 | 36 |
| cara | 14 | Absent | 14 | 14 | 14 |
| diana | Absent | 27 | 27 | 27 | 27 |

**Important:** `AGGREGATE MIN` on a **union** does not assign score `0` for an absent source. For `cara` (quiz only), project makes no contribution; the MIN result remains `14`, not `0`.

For **intersection**, only `alice` and `bob` remain:

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MIN WITHSCORES
# alice 9
# bob   10

ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MAX WITHSCORES
# alice 20
# bob   36
~~~

Resulting **membership does not change when switching SUM/MIN/MAX**; only the score values of retained members change.

### MIN/MAX Does Not Turn Scores into a Filter Condition

`AGGREGATE MIN` picks the smallest contribution among members **already in the result**, not "exclude members scoring below 5". If a threshold filter is needed, filter afterward with `ZRANGEBYSCORE`/`ZRANGE BYSCORE` or separate logic; never attribute an unimplemented filter rule to `MIN`.

## 9. Using Plain Sets as Inputs Correctly

`ZUNION` and `ZINTER` can accept **Sorted Sets or plain Sets** as input sets. When an input is a plain Set, Redis treats each member in that Set as having a **default score of 1** during aggregation.

For example, users eligible for a program:

~~~redis
SADD lab:z:eligible alice cara

ZINTER 2 lab:z:quiz lab:z:eligible WEIGHTS 1 100 AGGREGATE SUM WITHSCORES
~~~

For members present in both quiz and eligible:

~~~text
alice: 10 × 1 + 1 × 100 = 110
cara:   7 × 1 + 1 × 100 = 107
~~~

That calculation **actually adds 100 points** to each eligible user. If the goal is purely **filtering by membership**, use:

~~~redis
ZINTER 2 lab:z:quiz lab:z:eligible WEIGHTS 1 0 AGGREGATE SUM WITHSCORES
~~~

The result is `alice 10` and `cara 7`, because the Set's score is multiplied by `0`. This keeps the original ranking scores while using the second Set purely as a filter.

When you only need "is in the set?" **without scores**, `SINTER` across plain Sets can be clearer. When mixing Set/ZSet inputs, ensure your client and Redis version support the command and remember that Set members default to score `1`.

## 10. ZUNIONSTORE and ZINTERSTORE: Writing Results to a ZSet Key

`ZUNION`/`ZINTER` return results directly to the client **without creating a new key**. When you want to reuse results across subsequent requests, write them to a destination ZSet:

~~~text
ZUNIONSTORE destination numkeys key [key ...]
    [WEIGHTS weight [weight ...]] [AGGREGATE SUM|MIN|MAX]

ZINTERSTORE destination numkeys key [key ...]
    [WEIGHTS weight [weight ...]] [AGGREGATE SUM|MIN|MAX]
~~~

Example:

~~~redis
ZUNIONSTORE lab:z:result:total 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE SUM
# (integer) 4 - number of members written to destination

ZRANGE lab:z:result:total 0 -1 WITHSCORES
# cara 14, diana 27, alice 29, bob 46
~~~

Weighted intersection:

~~~redis
ZINTERSTORE lab:z:result:both 2 lab:z:quiz lab:z:project WEIGHTS 2 3
# (integer) 2

ZRANGE lab:z:result:both 0 -1 WITHSCORES
# alice 29, bob 46
~~~

### Key Differences Between Read Forms and STORE

| Aspect | `ZUNION` / `ZINTER` | `ZUNIONSTORE` / `ZINTERSTORE` |
|---|---|---|
| Return value | Returns members, optionally with scores | Returns **member count** in destination set |
| Destination key | Not created | **Creates or replaces** destination ZSet |
| `WITHSCORES` | Supported | Not supported; query destination key to view scores |
| Persisted for reuse | No, unless cached client-side | Yes, until overwritten, deleted, expired, or evicted |
| Memory risk | Primarily return payload/processing memory | Creates an additional ZSet that can be huge |
| Best fit | Ad-hoc queries with moderate results | Materialized views/intentional temporary rankings |

If destination already exists, `*STORE` commands **overwrite** destination's contents. Never point them at a primary source key unless replacement is intentional. The new destination value is a ZSet; any prior TTL on destination is not preserved by default on overwrite.

~~~redis
EXPIRE lab:z:result:total 300
TTL lab:z:result:total
# Near 300 seconds
~~~

Set an expiration on **cached result sets** when long retention is unnecessary. Notice `ZUNIONSTORE` and `EXPIRE` above are **two separate commands**; if the app crashes between them, the result key may remain without a TTL. For strict lifecycle guarantees, combine them appropriately via Lua/Redis Functions.

## 11. ZDIFFSTORE: Saving Set Difference

`ZDIFFSTORE` writes members belonging to the first set and absent from subsequent sets into a ZSet key:

~~~text
ZDIFFSTORE destination numkeys key [key ...]
~~~

Example:

~~~redis
ZDIFFSTORE lab:z:result:quiz-only 2 lab:z:quiz lab:z:project
# (integer) 1

ZRANGE lab:z:result:quiz-only 0 -1 WITHSCORES
# cara 7
~~~

Just like `ZUNIONSTORE`/`ZINTERSTORE`:

- The return value is the **count of stored members**, not scores.
- Destination is replaced with the computed result; use clear temporary key names.
- An empty result leaves no destination key stored; check `EXISTS` if needed.
- STORE variants add keys/memory and can add persistence/replication load.

`ZDIFFSTORE` does **not** accept `WEIGHTS`, `AGGREGATE`, or `WITHSCORES`. Surviving members retain scores from the first set.

## 12. Handling Empty Intersections, Empty Differences, and Missing Keys

### Two Disjoint Sets

~~~redis
ZADD lab:z:disjoint:a 1 x 2 y
ZADD lab:z:disjoint:b 3 z

ZINTER 2 lab:z:disjoint:a lab:z:disjoint:b WITHSCORES
# Empty result

ZUNION 2 lab:z:disjoint:a lab:z:disjoint:b WITHSCORES
# x 1, y 2, z 3 (ascending score)
~~~

### Non-Existent Input Key

In Redis set operations, a missing key is treated as an empty set:

~~~redis
ZUNION 2 lab:z:quiz lab:z:missing WITHSCORES
# Keeps quiz members/scores

ZINTER 2 lab:z:quiz lab:z:missing WITHSCORES
# Empty

ZDIFF 2 lab:z:quiz lab:z:missing WITHSCORES
# Keeps quiz members/scores

ZDIFF 2 lab:z:missing lab:z:quiz WITHSCORES
# Empty
~~~

If a `*STORE` command produces an empty result, Redis does not retain an empty ZSet as the destination key. Logic distinguishing "not yet computed", "computed empty", and "cache just expired" needs **separate metadata** if meaningful to the business.

### Wrong Data Type

~~~redis
SET lab:z:wrongtype "not-a-set"
ZINTER 2 lab:z:quiz lab:z:wrongtype
# WRONGTYPE
~~~

Valid inputs are ZSets or allowed plain Set types for the operation. A String does not become a ZSet merely because it holds a number.

## 13. Output Ordering, Tied Scores, and Top-N Queries

ZSet outputs are ranked by score, yet when **two members tie in score**, Redis applies byte-level lexicographical member order. Check ordering with a small dataset:

~~~redis
ZADD lab:z:tie 10 alice 10 bob 5 cara
ZRANGE lab:z:tie 0 -1 WITHSCORES
# cara 5, alice 10, bob 10

ZRANGE lab:z:tie 0 2 REV WITHSCORES
# bob 10, alice 10, cara 5
~~~

When aggregating scores, members that previously had different scores can become **tied**. If business rules require tie-breaking by "who finished earlier", store an extra field/index or encode an explicit secondary score rule; never treat member name order as completion order.

### Querying Top N

Direct-return commands can produce a **huge union/intersection output** before the client only keeps the top 10. If results are stored in a destination key:

~~~redis
ZRANGE lab:z:result:total 0 9 REV WITHSCORES
~~~

returns at most the 10 highest-scoring members in the result ZSet.

**Trade-off:** computing and storing via `ZUNIONSTORE` still processes all source sets and writes the result; `ZRANGE 0 9` only shrinks payload size during the **top-10 read step**, not the initial union cost. If top-N is queried constantly, consider maintaining rankings incrementally on updates instead of repeatedly unioning huge ZSets.

## 14. Score Aggregation Is Set Algebra, Not JSON Merging

Members are compared by their exact full byte values. If an application stores:

~~~text
user:42
42
{"userId":42}
~~~

Redis treats these as **three completely distinct members**. Hence union/intersection/difference results will be wrong for business logic if services do not standardize ID encoding.

Recommendations:

- Use stable IDs with consistent prefix and serialization conventions.
- Never use whole JSON blobs with changing fields as members.
- Verify UTF-8/byte codecs across Java clients.
- Define what scores measure: points, milliseconds, priority levels, or converted units.
- Apply weights only when scores are genuinely **comparable and combinable**.

For example, a 10-point quiz and a 100-point project weighted 2 and 3 are not normalized properly without rescaling. A leaderboard that is "valid Redis syntax" can still have a "broken data model".

## 15. Choosing Operations by Real-World Requirement

| Business Question | Recommended Operation | Resulting Score |
|---|---|---|
| Users appearing in **at least one** scoreboard | `ZUNION` | Combined score across sets containing the member |
| Users appearing in **all** scoreboards | `ZINTER` | Combined score across all sets |
| Users in A but **not in B/C** | `ZDIFF` | Score preserved from A |
| Weighted total score across multiple activities | `ZUNION ... WEIGHTS ... SUM` | Sum of weighted scores |
| Only users completing all activities, weighted total | `ZINTER ... WEIGHTS ... SUM` | Weighted sum of common members |
| Lowest performance per user across activities | `ZINTER ... AGGREGATE MIN` | Minimum across contributions |
| Best score per user across multiple sources | `ZUNION ... AGGREGATE MAX` | Maximum across sources containing the member |
| Keep combined board for repeated reads | `ZUNIONSTORE` or `ZINTERSTORE` | Saves destination ZSet |
| Save list of users only in A | `ZDIFFSTORE` | Saves difference ZSet |
| Only need **count** of common members | `ZINTERCARD` on supporting versions | Returns count, not members/scores |

Using `ZDIFF` to find users who "have not completed B" only shows **member absence from B at execution time**. It does not prove why they are absent: not started, sync lag, expired TTL, or cache eviction.

## 16. ZINTERCARD: Don't Download the Whole Intersection Just to Count

When you want to know "how many users are in both sets?" without needing members or scores, Redis provides `ZINTERCARD` (since Redis 7.0):

~~~text
ZINTERCARD numkeys key [key ...] [LIMIT limit]
~~~

Example:

~~~redis
ZINTERCARD 2 lab:z:quiz lab:z:project
# (integer) 2
~~~

The `LIMIT` argument **stops counting early** once the intersection reaches the specified threshold:

~~~redis
ZINTERCARD 2 lab:z:quiz lab:z:project LIMIT 1
# (integer) 1 - hit limit 1, not necessarily actual intersection total
~~~

`LIMIT 0` means no counting cap. Do not report a `LIMIT`-capped count as an exact total if the real intersection may exceed the limit; it is useful when the question is simply "are there at least N common users?".

On Redis versions prior to 7.0, check which commands are supported; never assume every newer ZSet API exists on older servers.

## 17. Complexity: Large Outputs and STORE Operations Can Be Heavy

Set operations must inspect **many or all input members** to compute new membership and scores. They are not O(1) like a single-member `ZADD` or `ZSCORE`.

| Operation | Notable Work | What to Measure |
|---|---|---|
| `ZUNION` | Union members, aggregate scores, sort output | Total source members, distinct output members |
| `ZINTER` | Find common members, aggregate scores | Smallest set size, number of inputs, intersection size |
| `ZDIFF` | Keep first-set members, exclude members in other sets | First-set size and excluded-set sizes |
| `*STORE` | Compute result then create/replace destination ZSet | Destination size, temporary RAM, persistence, replication |
| `... WITHSCORES` | Return both members and scores | Bytes transferred, Java response decoding |
| `ZRANGE dest 0 9 REV` | Read top 10 from stored result | Cost of building/refreshing dest still applies |

Redis optimizes internal cases, yet **big keys** can still cause latency spikes. With three ZSets of millions of members each, a full union or intersection can consume substantial CPU, RAM, and bandwidth on the shard.

Operational practices:

1. Measure `ZCARD` before running large-scale unions/intersections.
2. Decide whether you really need the **full result** or only top N / cardinality.
3. Enforce application limits to prevent dynamic queries from combining too many keys.
4. Avoid running large unions per web request when incremental updates are viable.
5. Monitor p95/p99 latency, `SLOWLOG`, RAM, and response sizes, not just commands/sec.

### Caution Running ZUNIONSTORE onto Source Data

Choose clear destination names like `ranking:combined:2026-W48`, never colliding with important source keys. Overwriting a destination with STORE can wipe data the application treats as primary source data; experiment on `lab:` keys or isolated result keys.

## 18. Redis Cluster: Same Hash Slot for Multi-Key Operations

`ZUNION`, `ZINTER`, `ZDIFF`, and `*STORE` variants can access **multiple keys**. In Redis Cluster, keys in a multi-key operation must normally belong to the **same hash slot**, including the destination key in `*STORE`.

Two key names like:

~~~text
ranking:quiz:42
ranking:project:42
~~~

do not map to the same slot automatically just because they share `42`.

One key-design technique to pin them to the same slot is **hash tags**:

~~~text
ranking:{course-42}:quiz
ranking:{course-42}:project
ranking:{course-42}:combined
~~~

Example:

~~~redis
ZUNIONSTORE ranking:{course-42}:combined 2 ranking:{course-42}:quiz ranking:{course-42}:project WEIGHTS 2 3
~~~

All three keys sharing `{course-42}` hash to the same slot, allowing the multi-key command to execute on the node owning that slot. If keys land in different slots, the client receives an error:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

### Trade-Offs of Co-Locating Keys in One Slot

- **Benefit:** enables atomic multi-key operations in Redis Cluster.
- **Cost:** all data sharing that tag funnels into one slot/shard. A massive course can create a **hot shard**.
- **Limitation:** hash tags do not replace ACL permissions, persistence, or transactions with external databases.

When aggregating across shards is necessary, perform aggregation in the application tier or a dedicated aggregator service with explicit consistency rules. Pulling ZSets from multiple shards into Java to merge incurs network and memory cost; never implicitly assume it is atomic like a single-slot command.

## 19. Command Atomicity and Race Conditions Under Concurrent Updates

A single `ZUNION` or `ZUNIONSTORE` command is processed by Redis as an atomic server operation: while executing, normal Redis commands from other clients do not interleave into **computing that command's result**.

However:

- Immediately after Redis returns the result, source ZSets may **change due to other producers**.
- `ZUNIONSTORE` produces a point-in-time snapshot; destination **does not auto-update** when sources change.
- `ZUNIONSTORE` and `EXPIRE destination 300` are two separate commands, leaving a gap unless combined.
- Reading `ZCARD` first and `ZUNION` second does not guarantee source counts stay identical between reads.
- Computations inside Redis do not automatically commit alongside relational databases, message brokers, or external stores.

Example:

~~~text
T0: ZUNIONSTORE ranking:combined ...       -> produces version A
T1: ZINCRBY ranking:quiz 5 alice            -> source changes
T2: ZRANGE ranking:combined 0 9 REV         -> still reads version A
~~~

This is not a Redis bug; it is a **cache/materialized-view synchronization problem**. To keep results fresh, recompute on events, maintain incremental totals, or accept refresh lag within your SLA.

### Conditional Recompute

If you need "recompute only while source version still equals V", two separate commands `GET version` then `ZUNIONSTORE` are insufficient. Consider `WATCH`/`MULTI`/`EXEC` or Lua/Redis Functions when data and conditions reside on the same server/slot, paired with bounded retries on conflicts.

Do not confuse single-command atomicity with **durability**: `ZUNIONSTORE` returning a member count does not prove AOF has fsynced or every replica has received the update.

## 20. TTL and Lifecycle of Result Keys

Source sets and destination sets are separate keys:

~~~redis
EXPIRE lab:z:quiz 3600
EXPIRE lab:z:project 1800

ZUNIONSTORE lab:z:result:temporary 2 lab:z:quiz lab:z:project
TTL lab:z:result:temporary
# (integer) -1 if result key exists with no TTL assigned
~~~

`ZUNIONSTORE` **does not derive destination TTL** from source sets. New destination keys have no expiry unless the application explicitly sets one.

~~~redis
EXPIRE lab:z:result:temporary 300
~~~

If `ZINTERSTORE` yields an empty result, no destination key exists to attach a TTL to, so `EXPIRE` returns `0`. When overwriting an existing destination that had a TTL, do not rely on the old TTL being preserved.

### When Is a Refresh Policy Needed?

For example, a combined ranking cache with a maximum staleness SLA of 5 minutes:

~~~text
Sources:
  score:{course-42}:quiz
  score:{course-42}:project

Destination:
  ranking:{course-42}:combined

On change events or schedule:
  ZUNIONSTORE -> EXPIRE (or update refresh state)
~~~

If Redis is only a cache, maintain a rebuild path after eviction or restart. If ZSets are the primary data store, evaluate RDB/AOF persistence, backups, and replication; TTL on a derived summary never substitutes for durable source persistence.

## 21. Security and Multi-Key Access Permissions

With Redis ACLs, an account running `ZUNION` needs permission for **the command and all input keys**. With `ZUNIONSTORE`, permission on the **destination** key also matters because the command overwrites it.

Distinguishing errors:

| Reply | Common Issue | What to Check |
|---|---|---|
| `NOAUTH` | Connection unauthenticated | AUTH/HELLO setup and credentials |
| `NOPERM` | Disallowed command or key access | ACL user, key patterns, read/write rights |
| `WRONGTYPE` | Input has incompatible type | `TYPE` of each key, naming conventions |
| `CROSSSLOT` | Keys span multiple slots in Cluster | Hash tags / slot layout |
| Empty result | Empty intersection/difference or missing key | `ZCARD`, `ZSCORE`, key names, TTL |
| Unexpected scores | Wrong WEIGHTS, AGGREGATE, or key order | Verify formula on a small table |

Never run `DEL`, `FLUSHDB`, or grant `+@all` as a quick workaround for type or ACL errors in production. That risks deleting data or over-privileging accounts.

## 22. Java Lettuce: Server-Side Score Aggregation in Redis

With Java, Lettuce supports ZSet commands and Redis Lua. The example below creates lab data, computes a **weighted union**, and reads sorted results. The script here invokes a single `ZUNIONSTORE` command to illustrate passing options independently of Lettuce builder versions. No Lua is needed if your client version directly supports `ZUNIONSTORE ... WEIGHTS/AGGREGATE`.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public class RedisWeightedSetsDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String quiz = "lab:java:zset:quiz";
            String project = "lab:java:zset:project";
            String combined = "lab:java:zset:combined";

            // Delete only lab keys owned by this example.
            redis.del(quiz, project, combined);
            redis.zadd(quiz, 10, "alice");
            redis.zadd(quiz, 5, "bob");
            redis.zadd(quiz, 7, "cara");

            redis.zadd(project, 3, "alice");
            redis.zadd(project, 12, "bob");
            redis.zadd(project, 9, "diana");

            String script =
                "return redis.call('ZUNIONSTORE', KEYS[1], 2, KEYS[2], KEYS[3], " +
                "'WEIGHTS', ARGV[1], ARGV[2], 'AGGREGATE', 'SUM')";

            Long members = redis.eval(
                script,
                ScriptOutputType.INTEGER,
                new String[] {combined, quiz, project},
                "2", "3"
            );
            redis.expire(combined, 300);

            System.out.println("Members in combined: " + members);
            List<ScoredValue<String>> ranking = redis.zrangeWithScores(combined, 0, -1);
            for (ScoredValue<String> entry : ranking) {
                System.out.println(entry.getValue() + " -> " + entry.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Expected:** `cara 14`, `diana 27`, `alice 29`, `bob 46` in ascending score order.

Design notes:

- The `eval` return value here is the **member count in destination**, not the list of scores.
- `redis.expire` after `eval` is still a second command; if TTL must be applied atomically, include `EXPIRE` inside the script after `ZUNIONSTORE` succeeds with a validated TTL argument.
- In Redis Cluster, `quiz`, `project`, and `combined` must share the same slot; the example targets standalone Redis.
- This script is illustrative; real applications need ACLs, TLS, timeouts, retry policies, metrics, and library version management.
- If your client directly supports typed `zunion`/`zinter` APIs with weight args, prefer typed APIs over wrapping a single command in Lua.

### Why Not Merge Using Java Streams?

The following pseudocode forces the application to download both full sets:

~~~text
ZRANGE quiz 0 -1 WITHSCORES
ZRANGE project 0 -1 WITHSCORES
deserialize all member-score pairs in JVM
group by member, sum weighted scores
sort everything in JVM
~~~

For a handful of elements, this may be fine; on large sets, it inflates network traffic, heap/GC pressure, and risks source state changing between reads. A single `ZUNION` or `ZUNIONSTORE` on Redis is both more concise and clearer in set/score semantics.

## 23. Practice Exercises with Answers

Run with `redis-cli` on a test instance using `lab:` keys only. Before running, verify your Redis version supports `ZUNION`/`ZINTER`/`ZDIFF`. `*STORE` commands overwrite destination keys, so never choose keys holding important data.

### Exercise A — Default Union and Intersection

~~~redis
ZADD lab:quiz:a 2 u1 4 u2 8 u3
ZADD lab:project:a 3 u1 5 u3 9 u4

ZUNION 2 lab:quiz:a lab:project:a WITHSCORES
ZINTER 2 lab:quiz:a lab:project:a WITHSCORES
~~~

**Answer:** union contains `u1=5`, `u2=4`, `u3=13`, `u4=9`; intersection contains only `u1=5` and `u3=13`. Sorted ascending by score, union order is `u2, u1, u4, u3`.

### Exercise B — Weighted Score Addition

Keep the two sets from Exercise A:

~~~redis
ZUNION 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE SUM WITHSCORES
~~~

**Answer:** `u1 = 2×3 + 3×2 = 12`, `u2 = 4×3 = 12`, `u3 = 8×3 + 5×2 = 34`, `u4 = 9×2 = 18`. `u1` and `u2` tie; their relative order is determined by member bytes, not insertion time.

### Exercise C — MIN and MAX

~~~redis
ZINTER 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE MIN WITHSCORES
ZINTER 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE MAX WITHSCORES
~~~

**Answer:** intersection holds only `u1` and `u3`. With MIN: `u1=6`, `u3=10`. With MAX: `u1=6`, `u3=24`. Intersection membership does not change when switching the aggregation function.

### Exercise D — Non-Commutative Difference

~~~redis
ZDIFF 2 lab:quiz:a lab:project:a WITHSCORES
ZDIFF 2 lab:project:a lab:quiz:a WITHSCORES
~~~

**Answer:** first result is `u2=4`; second result is `u4=9`. Do not pass `WEIGHTS` to `ZDIFF` because the syntax does not support it.

### Exercise E — Materialize Then Read Top

~~~redis
ZUNIONSTORE lab:ranking:a 2 lab:quiz:a lab:project:a WEIGHTS 3 2
ZRANGE lab:ranking:a 0 1 REV WITHSCORES
EXPIRE lab:ranking:a 60
~~~

**Answer:** `ZUNIONSTORE` returns `4` members. The top two by score are `u3=34` then `u4=18`. TTL belongs to the **result key** and must be managed separately.

### Exercise F — Intersecting with a Set Purely for Filtering

~~~redis
SADD lab:quiz:eligible u1 u3
ZINTER 2 lab:quiz:a lab:quiz:eligible WEIGHTS 1 0 WITHSCORES
~~~

**Answer:** `u1=2`, `u3=8`. Plain Set members carry default score 1, so multiplying by weight 0 lets membership act purely as a filter.

### Exercise G — Checking Empty Results and Missing Keys

~~~redis
ZADD lab:disjoint:left 1 aa
ZADD lab:disjoint:right 2 bb
ZINTERSTORE lab:disjoint:result 2 lab:disjoint:left lab:disjoint:right
EXISTS lab:disjoint:result
~~~

**Answer:** STORE returns `0`; no result key exists because there are no common members. If the system must distinguish computed-empty from not-yet-computed, store a separate status flag.

### Exercise H — Redis Cluster Design

Three keys:

~~~text
score:quiz:course42
score:project:course42
score:total:course42
~~~

How do you ensure `ZUNIONSTORE` works in Redis Cluster while storing the result in Redis?

**Suggested answer:** use keys sharing a hash tag, such as `score:{course42}:quiz`, `score:{course42}:project`, `score:{course42}:total`; monitor large datasets co-located on one shard.

### Exercise I — When ZDIFF Is Not Enough

An application wants to "keep users who only took the quiz and multiply quiz scores by 2". Can you run `ZDIFF ... WEIGHTS 2`?

**Answer:** No. `ZDIFF` does not support `WEIGHTS`. You can use `ZDIFFSTORE` to materialize the filtered set and then run single-input `ZUNION` with weight 2, or structure server/client logic accordingly while managing intermediate key cost and TTL.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "ZUNION only merges members without changing scores." | Overlapping members have **scores aggregated** via default SUM or MIN/MAX. |
| "ZINTER returns every member from at least one set." | ZINTER keeps only members present in **all** inputs. |
| "ZDIFF can subtract B's scores from A's." | ZDIFF subtracts **membership** of B; surviving scores come from A. |
| "ZDIFF does not depend on key order." | Difference is directional: A \ B usually differs from B \ A. |
| "WEIGHTS applies per member rather than per set." | Each weight corresponds positionally to an **input key**. |
| "AGGREGATE MIN on ZUNION treats absent members as score 0." | Absent members in a source make **no contribution** to MIN/MAX. |
| "AGGREGATE MAX picks the top 1 member." | It picks **each member's max score** across sources without limiting output count. |
| "ZUNIONSTORE returns a list of members." | STORE returns the **member count** in destination. |
| "WITHSCORES works with ZUNIONSTORE." | WITHSCORES is a read-command option; STORE writes a ZSet, then read with ZRANGE. |
| "STORE results auto-update when sources change." | STORE captures a **point-in-time result**, not a live view. |
| "STORE destination inherits TTL from sources." | Result key TTL must be managed independently. |
| "ZSet always returns members in insertion order." | Redis sorts by **score**, breaking ties by member bytes. |
| "One ZUNION can combine ZSets across any shards." | Redis Cluster requires **same hash slot** for multi-key commands. |
| "Pipelining eliminates multi-million-member union/intersection cost." | Pipelining only reduces round trips, not server CPU, memory, or response bytes. |
| "Success from Redis means durable on all replicas." | Atomicity differs from durability and asynchronous replication. |

## 25. Pre-Application Checklist for ZSet Operations

- [ ] Is the true requirement **union**, **intersection**, or **difference**?
- [ ] Are **key order** and `numkeys` specified accurately?
- [ ] Do scores across sources share the same unit or normalized scale?
- [ ] Does each `WEIGHTS` value match its corresponding input key positionally?
- [ ] Should scores be summed (`SUM`), minimized (`MIN`), or maximized (`MAX`)?
- [ ] With `ZDIFF`, have you accounted for scores not being aggregated or weighted?
- [ ] Do you actually need members/scores directly, or only **intersection cardinality**?
- [ ] Could the result grow too large to return in one piece to a Java client?
- [ ] Should results be materialized with `*STORE`, with what TTL, and how often refreshed?
- [ ] If the destination key already exists, is **overwriting** it acceptable?
- [ ] On empty results, can the application distinguish empty from uncomputed cache?
- [ ] Do source and destination keys share the same slot in Redis Cluster?
- [ ] Are ACL permissions enforced for both source and destination keys?
- [ ] Have timeouts, retries, replica lag, restarts/failovers, and concurrent source updates been handled?
- [ ] Have `ZCARD`, RAM footprint, network payload, p95/p99 latency, and aggregation frequency been measured?

## 26. Summary

`ZUNION`, `ZINTER`, and `ZDIFF` are three essential set operations on Redis Sorted Sets: **union**, **intersection**, and **directional difference**. `ZUNION`/`ZINTER` combine scores using **`WEIGHTS`** and **`AGGREGATE SUM/MIN/MAX`**, whereas `ZDIFF` filters membership and preserves scores from the first set. `ZUNIONSTORE`, `ZINTERSTORE`, and `ZDIFFSTORE` persist outputs into a new or overwritten ZSet key, making them useful for combined rankings and cached summaries.

In Java applications and multi-node Redis deployments, choosing the operation must go hand in hand with designing **score units, member IDs, dataset sizes, TTL, refresh policies, ACL permissions, atomicity, and hash slots**. Whether ZSets serve as caches or primary stores, distinguish command completion from replication, persistence, and recovery guarantees. Combining membership and scores properly enables Redis to compute weighted leaderboards far more efficiently than pulling entire sets to the client to aggregate manually.
