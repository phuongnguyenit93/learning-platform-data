# Top-K: Tracking Frequently Occurring Elements in Redis

## 1. Goals and the Problem to Solve

In e-commerce, application monitoring, or log analytics, a common question is: **"Which K elements appear most frequently in an event stream?"**. For instance:

- The five most-viewed product SKUs during a promotion.
- The ten most-searched keywords over a time period.
- Hashtags trending continuously on social media.
- IPs or endpoints receiving abnormally high request spikes.
- The most frequent error codes across millions of log lines.

Storing exact counters for **every** element forces the application to maintain a table growing with distinct element count. At high volume, many elements appear only once or twice yet still require per-counter memory allocation.

**Redis Top-K** is a **probabilistic data structure** for tracking frequent elements (*heavy hitters*) in bounded memory. Instead of retaining all elements and exact counts, it estimates and maintains a list of at most **K high-frequency candidates**.

Within the **Specialized Data Types** chapter of the Redis module, this lesson covers:

1. Understanding Top-K and the HeavyKeeper algorithm at a level useful for system design.
2. Creating sketches with `TOPK.RESERVE` and ingesting data with `TOPK.ADD` or `TOPK.INCRBY`.
3. Querying candidates with `TOPK.LIST`, checking candidates with `TOPK.QUERY`, and reading parameters via `TOPK.INFO`.
4. Understanding why results are **not guaranteed to be exact top-K**, and why `TOPK.COUNT` is unsuitable for exact business metrics.
5. Selecting `k`, `width`, `depth`, and `decay` based on memory, accuracy, and performance trade-offs.
6. Integrating with Java, managing time windows, handling retries/idempotency, TTL, and Redis Cluster.

> **Prerequisite:** the Redis server must support Top-K probabilistic capabilities, provided by RedisBloom or a Redis distribution with the feature integrated. Not every minimal Redis server recognizes `TOPK.*` commands. Check version, enabled capabilities, and ACL permissions before running.

## 2. How Does Top-K Differ from an Exact Leaderboard?

Suppose a product event stream consists of:

```text
p101, p102, p101, p103, p101, p102, p104, p101, p102, p105
```

An **exact** count table recording all events would be:

| Product ID | Actual occurrences |
| --- | ---: |
| `p101` | 4 |
| `p102` | 3 |
| `p103` | 1 |
| `p104` | 1 |
| `p105` | 1 |

If you want the top two product IDs by true count, the exact answer is `p101` and `p102`. Yet in a stream of billions of events containing millions of one-off SKUs, storing every SKU may be impractical.

Top-K takes a different approach:

```text
                     Continuous event stream
 p101  p102  p101  p103  p101  p102  p104  p101 ...
                       |
                       v
                  Redis Top-K sketch
          +---------------------------------+
          | Bounded probabilistic counters  |
          | List of K prominent candidates  |
          +---------------------------------+
                       |
                       v
               TOPK.LIST key
              "p101", "p102", ...

 Does not store all (member -> exact_count).
 Tracked list can shift as new stream events arrive.
```

**Top-K answers frequency-trend questions**, not exact count reconciliation. That distinction dictates when to choose it.

### 2.1. What Does "Heavy Hitter" Mean?

A *heavy hitter* is an element whose occurrences or cumulative weight far exceed the rest of the stream. In click analytics, this might be a product viewed thousands of times while most products are viewed only a few times.

Redis Top-K uses ideas from the **HeavyKeeper** algorithm, combining hash-based counters with candidate eviction/promotion. Low-frequency items can be probabilistically decayed to make room for truly recurring items.

Do not read "K items" as "memory holds strictly K strings and nothing more." Internally the sketch still needs counter arrays and estimation metadata; memory depends on configuration.

### 2.2. Sketching Error Behavior

Suppose Top-K with `k = 3` processes a large stream:

```text
Actual full stream:
  A -> 100,000
  B ->  80,000
  C ->  30,000
  D ->  29,900
  E ->  12,000
  ...

Top-K sketch (illustrative example):
  A, B, D
```

This is only an **illustrative error model**, not a guaranteed Redis run output. When `C` and `D` have nearly identical frequencies, probabilistic ranking can differ from an exact count table.

If the application must prove "the third-ranked item is strictly C," or issue payouts tied to exact rank positions, Top-K alone is insufficient.

## 3. Comparing Top-K with Hash, Sorted Set, Count-Min Sketch, and HyperLogLog

| Structure | Question addressed | Nature of result | Keeps all elements? |
| --- | --- | --- | --- |
| Redis Hash + `HINCRBY` | **Exactly** how many times did each item appear? | Exact counters given valid ingest | Usually yes, one field per item |
| Redis Sorted Set + `ZINCRBY` | Who is on top and with what exact score? | Exact scores from accepted writes | Usually yes, one member per item |
| Redis Top-K | Which items are **likely** among the highest-frequency group? | Probabilistic candidate list/estimates | No, maintains only candidates and sketch |
| Count-Min Sketch | Estimated occurrences of a known item | Approximate count from hash table | Does not keep full item list |
| HyperLogLog | Roughly how many **distinct elements**? | Cardinality estimate | Does not keep items to list |
| Redis Set | Does this item belong to the set? | Exact membership given valid ops | Yes, keeps distinct members |

**Key distinction:** Count-Min Sketch fits when you already know which item to query for an estimated frequency; it does not produce a full heavy-hitters list unless you supply candidates. Top-K combines a **candidate list** with estimation to return prominent items directly.

### 3.1. When to Choose Sorted Set Instead of Top-K?

Choose Sorted Set when:

- You need **exact** results matching accepted increments.
- You need top N, ranks, exact scores, and deterministic member tie-breaking.
- You need score-range queries, item deletions, or decrements.
- Distinct item count is modest, or storing every member fits the memory budget.

Choose Top-K when:

- Distinct items are vast while only a **small group of most frequent items** matters.
- Estimation error and shifting top membership are acceptable.
- Bounded memory and high-rate stream updates take priority.
- You want fast trend detection for monitoring signals, recommendations, or preliminary analytics.

Many systems use **Top-K to surface candidates**, then check those candidates against exact counters when critical decisions depend on them.

## 4. Essential Redis Top-K Commands

| Command | Basic syntax | Function |
| --- | --- | --- |
| `TOPK.RESERVE` | `TOPK.RESERVE key k [width depth decay]` | Initialize Top-K sketch |
| `TOPK.ADD` | `TOPK.ADD key item [item ...]` | Record one occurrence per item |
| `TOPK.INCRBY` | `TOPK.INCRBY key item increment [item increment ...]` | Record integer-weighted occurrences |
| `TOPK.LIST` | `TOPK.LIST key [WITHCOUNT]` | List top K candidates, optionally with estimated counts |
| `TOPK.QUERY` | `TOPK.QUERY key item [item ...]` | Check if items are currently in the top-K candidate list |
| `TOPK.INFO` | `TOPK.INFO key` | Inspect `k`, `width`, `depth`, and `decay` |
| `TOPK.COUNT` | `TOPK.COUNT key item [item ...]` | Read approximate count; **marked deprecated** |

These commands operate on **a Top-K typed key**, not an ordinary Redis String/Hash/ZSET. Once `TOPK.RESERVE` succeeds, the remaining commands target that key.

## 5. TOPK.RESERVE: Creating a Sketch

### 5.1. Syntax

```redis
TOPK.RESERVE key topk [width depth decay]
```

Parameters:

| Parameter | Meaning | Main effect |
| --- | --- | --- |
| `key` | Key name storing the Top-K sketch | Namespace, TTL, hash slot location |
| `topk` or `k` | Number of prominent candidates to retain | Size of top group |
| `width` | Counter cells per hash row | Affects collisions and memory |
| `depth` | Number of hash rows | Affects update cost and estimation |
| `decay` | Probability decay factor in HeavyKeeper | Tunes how low-frequency items decay |

`k`, `width`, and `depth` must be positive integers within server-supported bounds. `decay` must be **greater than 0 and at most 1**.

Example creating a sketch tracking **five** products:

```redis
TOPK.RESERVE demo:topk:products 5 100 5 0.9
TOPK.INFO demo:topk:products
```

Successful `TOPK.RESERVE` returns `OK`. `TOPK.INFO` reports:

```text
k     = 5
width = 100
depth = 5
decay = 0.9
```

`TOPK.INFO` output format may be alternating key/value pairs in RESP2 or a map in RESP3; decimal `decay` may display floating-point representation precision.

### 5.2. Can `width`/`depth`/`decay` Be Omitted?

Yes:

```redis
TOPK.RESERVE demo:topk:default 5
TOPK.INFO demo:topk:default
```

Redis selects **default values** for omitted parameters. For reproducible benchmarks, specify `k width depth decay` **explicitly** because docs/clients across versions may present defaults differently. `TOPK.INFO` directly confirms which settings the running sketch actually uses.

Do not pass `width` without `depth` and `decay` when using the optional form: those three parameters are supplied **together**.

### 5.3. Why Can't K Be Increased Arbitrarily After Creation?

A Top-K sketch is initialized with fixed parameters. There is no command analogous to `ZINCRBY` to alter `k` or counter table width on the same key while preserving full history.

To change from top 5 to top 100 or adjust error settings, **create a new sketch** and replay the event stream or dual-ingest during transition. Never merely change config in Java assuming an old sketch reconfigured itself.

### 5.4. Do Not Overwrite Existing Keys

```redis
TOPK.RESERVE demo:topk:products 10
```

If `demo:topk:products` already exists, Redis returns `key already exists`. Never run `DEL` on a production key just to rerun reserve. All delete examples in this lesson stay confined to the `demo:topk:lab:` study namespace.

## 6. TOPK.ADD: Recording Occurrences

### 6.1. Syntax and Output

```redis
TOPK.ADD key item [item ...]
```

Each supplied item represents **one occurrence**. You can pass multiple items, including **repeated item names**, to simulate multiple events:

```redis
TOPK.ADD demo:topk:products p101 p102 p101 p103 p101 p102
```

Unlike `SADD`, this does not return a count of inserted items. It returns **one result element per input item**:

- `nil`/null when that update did not evict another item from the Top-K list.
- The evicted item's name if that update displaced it from the Top-K group.

Illustrative response:

```text
1) (nil)
2) (nil)
3) (nil)
4) (nil)
5) (nil)
6) (nil)
```

This is one **possible** outcome when candidates are not yet competing for eviction. Never assert in tests that every `TOPK.ADD` returns nil: once items compete for top slots, evicted item names appear.

### 6.2. Is an Evicted Item Deleted from Redis?

Do not confuse eviction output with `SPOP` or `ZREM`:

```text
TOPK.ADD key newItem
         |
         +-- newItem becomes a top-K candidate
         |
         +-- oldItem may be displaced from the top-K list
```

Top-K is a probabilistic sketch holding a **candidate list**. "Evicted" means no longer holding a spot in the tracked top list—not deleting a product record, deleting source events, or preventing that item from ever returning.

An evicted item can surge in frequency later and reclaim a top spot.

### 6.3. Top-K Is Not a Deduplication Mechanism

```redis
TOPK.ADD demo:topk:products p101 p101 p101
```

Three `p101` entries count as three occurrences rather than deduplicating like `SADD`. That fits view counting, yet is dangerous if a business event is **accidentally retried twice**.

In real applications, enforce event IDs, clean sources, and idempotency before feeding Top-K whenever double-counting matters.

## 7. TOPK.INCRBY: Adding Multiple Increments at Once

### 7.1. Syntax

```redis
TOPK.INCRBY key item increment [item increment ...]
```

Example:

```redis
TOPK.INCRBY demo:topk:products p101 10 p102 5 p103 2
```

Records weighted/batched occurrences for each item. It likewise returns an **array of evicted item names or nil** per input pair, not an array of updated counters.

### 7.2. Increment Limits

Per Redis documentation, `TOPK.INCRBY` enforces a maximum increment of **100,000** per pair in documented versions; to avoid errors or invalid behavior, pass **positive integers** within supported bounds, e.g., `1..100000`.

Examples not to run:

```redis
TOPK.INCRBY demo:topk:products p101 -10
TOPK.INCRBY demo:topk:products p101 1000000000
```

Top-K is not designed as a counter supporting arbitrary increments/decrements or negative adjustments. If a "view" event is canceled, there is no exact undo operation equivalent to `HINCRBY key field -1`.

### 7.3. Receiving Pre-Aggregated Event Counts

A Java pipeline may aggregate clicks over a short window:

```text
Window 1:
  p101 = 250 views
  p102 = 80 views
  p103 = 15 views
```

Instead of sending 345 repeated item arguments, the app can send:

```redis
TOPK.INCRBY demo:topk:products p101 250 p102 80 p103 15
```

This reduces network round trips, though you still must ensure **batches are never processed twice** on retries. For batches exceeding the increment limit, split into valid increments with tracked progress; never pass oversized numbers expecting Redis to truncate automatically.

### 7.4. `TOPK.INCRBY` Does Not Mean Exact Score Incrementing

Redis updates internal probabilistic counters, hash collisions, and the candidate list. Sending `TOPK.INCRBY key p101 250` does not guarantee `TOPK.COUNT key p101` returns `250` upon reading.

If accounting, billable purchases, or quotas depend on **exact integers**, maintain exact counters in an appropriate store.

## 8. TOPK.LIST: Viewing Top Candidates

### 8.1. Syntax

```redis
TOPK.LIST key [WITHCOUNT]
```

Example:

```redis
TOPK.LIST demo:topk:products
```

Returns **at most K items** currently held in the candidate group. Per specification, the list is ordered by **descending estimated count**.

### 8.2. What Numbers Does `WITHCOUNT` Provide?

```redis
TOPK.LIST demo:topk:products WITHCOUNT
```

A RESP2 reply might look like:

```text
1) "p101"
2) (integer) 15
3) "p102"
4) (integer) 7
5) "p103"
6) (integer) 3
```

This is an **illustrative example**, not guaranteed exact values after earlier commands. The numbers are **sketch-state estimates**, not an exact count ledger.

If the UI only needs to display "trending products," return candidate names without showing counts. If the UI displays exact views ("15 people viewed"), fetch real numbers from a data source providing exact guarantees.

### 8.3. Can Ranking Order Be Treated as Exact?

No. `TOPK.LIST` sorts by **estimates**. Two items with similar true frequencies can swap places due to probabilistic error, stream ordering, and sketch settings.

For tied or close items, never write tests asserting item A must always rank ahead of item B. If deterministic tie-breaking is required, take candidates from Top-K and evaluate exact scores in another structure.

## 9. TOPK.QUERY: Checking Whether an Item Is Currently in Top-K

### 9.1. Syntax

```redis
TOPK.QUERY key item [item ...]
```

Example:

```redis
TOPK.QUERY demo:topk:products p101 p102 missing-id
```

Returns one value per queried item. In RESP2 this is typically `1` (currently in Top-K) or `0` (not in Top-K). In RESP3 or mapped clients, it may be boolean.

### 9.2. What Does `QUERY = 0` Tell You?

Suppose:

```text
TOPK.QUERY key p500 -> 0
```

That **does not prove** `p500` never appeared in the stream. It means only that `p500` **is not in the current Top-K candidate list**.

An item may have appeared heavily in the past and later been overtaken, or dropped by probabilistic mechanics. Top-K **does not store full historical membership**.

### 9.3. Does `QUERY = 1` Prove the Item Belongs in True Top K?

No. It indicates the item is in the sketch's maintained candidate group, which can diverge from true global rankings. For absolute ranking proof, verify against exact counts.

## 10. TOPK.INFO and TOPK.COUNT: Observing the Right Data Type

### 10.1. TOPK.INFO

```redis
TOPK.INFO demo:topk:products
```

Returned details:

- `k`: target candidate count.
- `width`: counters per row.
- `depth`: row count.
- `decay`: decay parameter.

`TOPK.INFO` **does not return** an exact frequency table of all items. It inspects sketch configuration, useful when investigating why one environment behaves differently from another.

### 10.2. `TOPK.COUNT` Is Deprecated

```redis
TOPK.COUNT demo:topk:products p101 p102 p999
```

Redis documentation marks `TOPK.COUNT` **deprecated** and warns its returned count **does not accurately represent total item occurrences**, often undercounting true occurrences.

Therefore:

- Never use `TOPK.COUNT` for billing, quotas, transaction counts, or compliance reporting.
- Never write logic assuming "if COUNT = 0 then the item never appeared."
- Never design new features depending on `TOPK.COUNT` existing in future releases.
- If you only need candidates, use `TOPK.LIST`; if you need true numbers, maintain exact counters separately.

**Distinction:** `TOPK.LIST ... WITHCOUNT` also provides **sketch estimates**, not a substitute for exact counts.

## 11. Choosing K, Width, Depth, and Decay

### 11.1. K Is a Product Requirement, Not Total Item Count

If a dashboard shows top 10 endpoints, `k = 10` is a natural starting point. If you want top 100 candidates to feed an exact re-ranking step, `k = 100` may fit better.

**Too small K** risks dropping borderline items from the candidate list. **Too large K** increases memory and listing overhead, narrowing the advantage over full counters when distinct items are already limited.

### 11.2. Width: Affects Hash Collisions

`width` is the number of counter cells per internal row. For fixed `depth`, larger width generally lowers collision pressure across items at the expense of extra memory.

Do not assume a simple linear formula like "doubling width halves error" holds across all workloads. Results depend on frequency distribution, `decay`, and algorithm behavior.

### 11.3. Depth: Number of Tracked Rows

`depth` is the number of hash rows. Increasing depth alters estimation retention and CPU update cost. Too low hurts accuracy; too high increases CPU overhead.

### 11.4. Decay: Probabilistic Decay, Not Time TTL

`decay` affects the probability of decrementing counters under collisions/contention between items. It is part of the HeavyKeeper algorithm—**not** "reduce views by 10% every minute" and **not** Redis TTL.

For example, `decay = 0.9` does not automatically forget 10% of data after an hour. When no new events arrive and the key is not deleted, Redis runs no background timer multiplying counters by 0.9 over wall-clock time.

### 11.5. Sizing and Quality Must Be Measured on Real Data

Redis suggests sizing width/depth around `K log K` and `log K` as a starting point. Optimal values must be **benchmarked** on your actual workload:

| Parameter adjusted | Potential improvement | Cost |
| --- | --- | --- |
| Increase `k` | Retains more borderline candidates | Higher memory and list read cost |
| Increase `width` | Fewer collisions, potentially better quality | Higher memory |
| Increase `depth` | Changes/sometimes improves identification quality | Higher CPU and memory |
| Try another `decay` | Better fit for specific data distributions | Must re-test quality; no single universal optimum |

Because API docs may state different defaults, reproducible examples should pass all three optional parameters **explicitly** and log `TOPK.INFO` in reports.

## 12. Top-K Is a Probabilistic Sketch: Limits to Understand

### 12.1. No Absolute Guarantee on the Heavy Hitters Set

Top-K can miss an item belonging to the true top, especially when frequencies are close or the sketch is undersized. It can also keep an item an exact counter table would exclude.

Thus, from `TOPK.QUERY`/`TOPK.LIST` alone you cannot infer **complete history** or prove exact rankings.

### 12.2. Does Not Store Exact Occurrence Counts

The sketch does not keep an exact hash counter per item, so `WITHCOUNT`/`COUNT` values cannot serve as truth for clicks, transactions, or payouts.

### 12.3. No Command to Accurately Delete an Item from the Sketch

Top-K commands focus on recording occurrences, incrementing weights, listing, and querying membership. There is no `TOPK.REM` meaning "delete item and subtract all its historical influence" like `ZREM` or `HDEL`.

If you must retract a counted event or recompute accurate history:

1. Keep a replayable source data store/event log.
2. Rebuild the sketch under a new key from the corrected event set.
3. Or maintain separate exact counters if decrements/deletes are frequent requirements.

### 12.4. Does Not Mean "Frequency in the Last N Minutes"

Top-K accumulates information across received updates; `decay` is **not a time window**. If you need "top 10 trending products in the last 15 minutes," design explicit **windows** and sketch lifecycles rather than keeping a single permanent Top-K key forever.

## 13. Managing Time Windows: Minutes, Hours, Days

### 13.1. One Sketch per Time Bucket

Example namespaces:

```text
prod:shop:topk:products:hour:20261129T08
prod:shop:topk:products:hour:20261129T09
prod:shop:topk:products:day:20261129
```

Each key receives only events belonging to the application-determined bucket. When using UTC, format explicitly (e.g., `2026-11-29T01Z`) to prevent bucket drift across time zone changes.

### 13.2. Initialization and Setting TTL

Example on demo keys:

```redis
TOPK.RESERVE demo:topk:lab:hour:20261129T08 10 200 7 0.9
EXPIRE demo:topk:lab:hour:20261129T08 7200
TOPK.ADD demo:topk:lab:hour:20261129T08 p101 p102 p101
TTL demo:topk:lab:hour:20261129T08
```

`EXPIRE` sets TTL **on the whole Top-K key**. Normal `TOPK.ADD` calls do not auto-renew a 2-hour TTL; if sliding renewal is desired, implement it explicitly.

Once the key expires, sketch data **disappears**. If producers then send `TOPK.ADD` to the missing key, it does not auto-create a sketch; `TOPK.RESERVE` or proper initialization must run first.

### 13.3. Sketches Cannot Be Arbitrarily Merged into an Exact Multi-Bucket Top

If you have hourly sketches, you cannot simply take **each hour's top 10** and merge them into the **exact top 10 for the day**. An item ranking 11th in every hour can have a huge daily total while appearing in zero hourly top-10 lists.

For daily top items, maintain an **independently ingested daily sketch** or recompute from the source event log. Merging candidate lists is only a **heuristic** requiring quality evaluation without exact guarantees.

### 13.4. Late Events and Bucket Accuracy

An event generated in the previous hour (`eventTime`) may reach Redis in the current hour (`ingestTime`). Decide:

- Assign buckets by business time or ingest time?
- Allow updating older buckets before TTL expires?
- Once an old bucket expires, discard late events, route to a correction bucket, or recompute?
- Require exact sliding windows or bucketed approximations?

Never let bucket selection vary accidentally due to workers running in different local time zones.

## 14. Atomicity, Retries, and Duplicate Event Handling

### 14.1. An Update Command Is Atomic Inside Redis

`TOPK.ADD` and `TOPK.INCRBY` execute as single operations on the server. When multiple producers write to the same key, Redis serializes update execution.

That does **not** solve resend duplicates:

```text
Producer sends TOPK.ADD key p101
Redis executes successfully
Network drops response
Producer retries TOPK.ADD key p101
Redis counts p101 a second time
```

Top-K counts events sent to it; it **does not know** two requests originated from the same source event.

### 14.2. Idempotency When Each Event Must Count Once

To prevent retry inflation, an architecture may include:

- A unique `eventId` per event.
- A state store tracking processed events.
- Updating Top-K only if the event has not been seen before.
- Ensuring the "check unseen" and update steps respect atomicity requirements; splitting them into two uncoordinated Redis calls opens race conditions.
- Setting deduplication state TTL longer than meaningful retry windows.

Sometimes apps use Top-K solely for trend hints and tolerate slight retry noise. A simpler path can then be chosen intentionally, rather than **accidentally double-counting**.

### 14.3. Probabilistic Signals Do Not Replace Security Controls

In anomaly detection, Top-K can surface hot IPs/endpoints as a signal. It should not be the sole trigger to lock accounts or auto-ban IPs: NATs, proxies, legitimate bots, load tests, and sketch error can all trigger false alarms.

Combine additional context such as auth logs, rate limits, time baselines, and auditable response policies.

## 15. Redis CLI Practice: Creating Sketches and Observing Heavy Hitters

All lab commands use the prefix `demo:topk:lab:`. Run against a Top-K-enabled Redis and **delete only demo keys** to reset. Because the structure is probabilistic, **do not test outcomes by asserting one rigid hardcoded list in all situations**.

### Exercise 1. Initialize Sketch and Inspect Config

```redis
DEL demo:topk:lab:basic
TOPK.RESERVE demo:topk:lab:basic 3 100 5 0.9
TOPK.INFO demo:topk:lab:basic
TOPK.LIST demo:topk:lab:basic
```

**Expected:** reserve returns `OK`, info shows `k = 3`, `width = 100`, `depth = 5`, `decay = 0.9`. Initially the candidate list is empty or holds no meaningful items (per client formatting).

### Exercise 2. Ingest a Stream with Repeated Elements

```redis
TOPK.ADD demo:topk:lab:basic p101 p102 p101 p103 p101 p102 p104 p101
TOPK.LIST demo:topk:lab:basic
TOPK.QUERY demo:topk:lab:basic p101 p102 p999
```

**Expected:** `p101` has the highest true count in the sample stream. With a fairly wide test sketch and few items, it will very likely appear in the list; however, never make a fixed total order the oracle of a probabilistic test. `p999` never appeared and normally is not a top candidate.

### Exercise 3. Read Estimates Alongside the List

```redis
TOPK.LIST demo:topk:lab:basic WITHCOUNT
```

**Expected:** list of item/estimated-count pairs. Do not assert these numbers match exact counters from the eight `TOPK.ADD` items.

### Exercise 4. Batch Increment

```redis
TOPK.INCRBY demo:topk:lab:basic p102 20 p103 10
TOPK.LIST demo:topk:lab:basic WITHCOUNT
```

**Expected:** trends for `p102` and `p103` rise after the batch; candidate set and ordering may change. `TOPK.INCRBY` replies with evicted items or nil, **not new totals** per item.

### Exercise 5. Observe an Item Being Evicted from the List

```redis
TOPK.INCRBY demo:topk:lab:basic p200 100 p201 100 p202 100
TOPK.LIST demo:topk:lab:basic
TOPK.QUERY demo:topk:lab:basic p101 p200 p201 p202
```

**Expected:** as new items appear heavily, the top 3 shift and evicted item names may appear in replies. Losing a top spot does not mean an item never appeared.

### Exercise 6. Missing Key

```redis
DEL demo:topk:lab:missing
TOPK.LIST demo:topk:lab:missing
TOPK.ADD demo:topk:lab:missing x
```

**Expected:** commands return missing Top-K key errors. Do not confuse behavior with `SADD` or `HINCRBY`, which auto-create keys.

### Exercise 7. Wrong Key Type

```redis
SET demo:topk:lab:wrongtype "plain-string"
TOPK.QUERY demo:topk:lab:wrongtype x
```

**Expected:** wrong data type/invalid Top-K key error from server. Redis does not interpret a plain text String as a Top-K sketch.

### Exercise 8. TTL on Top-K

```redis
DEL demo:topk:lab:ttl
TOPK.RESERVE demo:topk:lab:ttl 5 100 5 0.9
EXPIRE demo:topk:lab:ttl 60
TOPK.ADD demo:topk:lab:ttl a b a
TTL demo:topk:lab:ttl
```

**Expected:** TTL is preserved and counts down with the clock; `TOPK.ADD` does not reset the 60-second TTL. Once expired, re-initialize a new key per policy.

### Exercise 9. Compare Top-K Against an Exact Counter Table

Create reference data in a **separate Hash**:

```redis
DEL demo:topk:lab:exact
HINCRBY demo:topk:lab:exact p101 4
HINCRBY demo:topk:lab:exact p102 3
HINCRBY demo:topk:lab:exact p103 1
HGETALL demo:topk:lab:exact
```

**Expected:** Hash returns exact numbers `4`, `3`, `1` matching those increments. This is an **illustrative reference counter**, not synced with Exercise 2's Top-K after Exercises 4 and 5 added further batches.

For a valid benchmark, both Hash and Top-K must receive **the exact same event sequence** from the same starting point.

## 16. Java with Jedis: Tracking Top-K Products

Many Jedis versions expose methods like `topkReserve`, `topkAdd`, `topkIncrBy`, `topkList`, `topkListWithCount`, `topkQuery`, and `topkInfo`. Signatures/return types can vary by Jedis version, so check your exact dependency.

The example below illustrates the workflow in a Java class:

```java
import java.util.List;
import java.util.Map;

import redis.clients.jedis.Jedis;

public final class TopKProductDemo {
    public static void main(String[] args) {
        String key = "demo:topk:java:products";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Run on practice Redis; never DEL production keys.
            jedis.del(key);

            // K=5, width=100, depth=5, decay=0.9.
            jedis.topkReserve(key, 5, 100, 5, 0.9);

            // Each item in the list represents one occurrence.
            List<String> evicted = jedis.topkAdd(
                key, "p101", "p102", "p101", "p103", "p101"
            );
            System.out.println("Items displaced: " + evicted);

            // A pre-aggregated batch of occurrences.
            Map<String, Long> batch = Map.of(
                "p101", 20L,
                "p102", 10L,
                "p104", 3L
            );
            jedis.topkIncrBy(key, batch);

            List<String> candidates = jedis.topkList(key);
            Map<String, Long> approximations = jedis.topkListWithCount(key);

            System.out.println("Top-K candidates: " + candidates);
            System.out.println("Sketch estimates: " + approximations);
            System.out.println("Sketch parameters: " + jedis.topkInfo(key));
        }
    }
}
```

This is a **synchronous Jedis** demo of Top-K APIs. In some Jedis versions, overloads of `topkReserve`, `topkAdd`, `topkIncrBy`, or return types differ slightly; check your library's exact signatures before compiling. A bare `Jedis("localhost",6379)` connection suits demos only; production requires authentication, TLS, connection pooling, timeouts, and cluster-aware clients where appropriate.

### 16.1. Do Not Treat Evicted Lists as "Error Events"

`topkAdd`/`topkIncrBy` responses list items displaced from the top group during processing. That is **trend churn information**, not proof an earlier event was rolled back.

If you want to trigger notifications like "product A just dropped out of top 5," you can inspect evicted items, though add hysteresis/state checks to avoid notification spam as borderline items bounce in and out.

### 16.2. Build DTOs That Reflect Approximation

Never name a DTO field `exactViewCount` when populated from Top-K:

```java
public record TrendingProduct(
    String productId,
    long estimatedFrequency,
    String sourceSketchKey,
    boolean approximate
) {}
```

When exact numbers are needed, populate `exactViewCount` solely from an independently managed exact counter. Numbers from `topkListWithCount` should be clearly named and documented as **estimates**, preventing downstream consumers from using them as transactional metrics.

### 16.3. Windowed Key Generation in Java

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class TopKKeyFactory {
    private static final DateTimeFormatter HOUR =
        DateTimeFormatter.ofPattern("yyyyMMdd'T'HH")
            .withZone(ZoneOffset.UTC);

    public static String hourKey(Instant occurredAt) {
        return "prod:shop:topk:products:hour:"
            + HOUR.format(occurredAt) + "Z";
    }
}
```

This method only **formats the key name**. Application provisioning must reserve the sketch with proper parameters and attach TTL when a new bucket appears; when multiple workers initialize concurrently, handle `TOPK.RESERVE` "key already exists" races gracefully. Never catch all exceptions pretending initialization succeeded: connection failures, wrong key types, and invalid arguments must be distinguished.

## 17. Performance Optimization and Memory Monitoring

### 17.1. Update Cost

Per Redis command documentation:

- `TOPK.RESERVE`: O(1) initialization complexity syntactically, though memory allocated scales with sketch parameters.
- `TOPK.ADD`: work scales with number of items passed and `depth`.
- `TOPK.INCRBY`: work also scales with increment size, so huge batch weights are not free.
- `TOPK.LIST`: returns at most K candidates; avoid polling huge lists on every HTTP request.
- `TOPK.QUERY`: cost scales with queried item count.
- `TOPK.INFO`: reads configuration, generally lightweight compared to scanning data.

Never infer "Top-K uses less memory" means **every config and workload is faster than Hash/ZSET**. On tiny keys with only dozens of items, exact counters can be simpler and plenty fast.

### 17.2. One Top-K Key Can Become a Hot Key

In Redis Cluster, a Top-K key sits on one hash slot. If every service updates `prod:shop:topk:all-products` at high throughput, the shard owning that key can become a hotspot.

Load-splitting strategies to consider:

- Partition by tenant, category, service, or time bucket.
- Aggregate bounded batches at the producer layer.
- Use pipelining to reduce network round trips while bounding commands per batch.
- Use streaming ingestion and limit retries.
- If a global top list is needed, design **recomputable** event sources and aggregators rather than expecting merged per-partition top lists to be exact.

### 17.3. Monitoring Keys

```redis
TOPK.INFO demo:topk:lab:basic
TOPK.LIST demo:topk:lab:basic
TTL demo:topk:lab:basic
MEMORY USAGE demo:topk:lab:basic
```

`TOPK.INFO` reports configuration; `TTL` checks key expiration; `MEMORY USAGE` estimates Redis memory for the key when supported and permitted by ACL. When benchmarking, compare on the same environment/version and event volume.

## 18. Evaluating Top-K Quality Against Ground Truth

A reliable benchmark does more than check that commands return `OK`. Take a **replayable sample event stream** and compute exact counts in parallel with a Hash or offline tool.

### 18.1. Building the Exact Reference Table

Suppose a test dataset has 10,000 events. For each event:

```text
event = productView(productId)

Exact counts:
    exact[productId] += 1

Sketch:
    TOPK.ADD sketchKey productId
```

After ingesting, sort `exact` descending to get the true top K. Compare the list from `TOPK.LIST` against that reference.

**Condition:** both branches must receive **every event exactly once**. If the Hash branch drops events or the sketch branch sees duplicate retries, you are no longer fairly measuring algorithmic error.

### 18.2. Precision@K and Recall@K

Let `E` be the true top-K set; let `A` be the candidate set returned by Top-K.

\[
\operatorname{Precision@K} =
\frac{|A \cap E|}{|A|}
\qquad
\operatorname{Recall@K} =
\frac{|A \cap E|}{|E|}
\]

If `A` always has K items and `E` has K items, the two metrics match. Early on when fewer items exist or ties occur, define ground-truth tie handling and actual set sizes carefully.

Example:

```text
Exact Top-5 = {A, B, C, D, E}
Sketch     = {A, B, C, D, X}
Overlap    = 4

Precision@5 = 4/5 = 0.8
Recall@5    = 4/5 = 0.8
```

### 18.3. Checking Estimate Error and Stability

If the UI renders `WITHCOUNT` values, measure deviation from true counts for each candidate. Because the sketch produces approximate counts, evaluate **candidate identification quality** separately from **count estimate accuracy**.

Test across multiple workloads:

- Uniform distributions (many items with nearly identical frequencies).
- Heavily skewed distributions (a few clear heavy hitters).
- Heavy hitters emerging late in the stream.
- Large streams dominated by one-off items.
- Weighted/`INCRBY` events.
- Concurrent producers and out-of-order batches.

Measure `MEMORY USAGE`, CPU, update latency, and accuracy together to select balanced parameters.

## 19. Application Scenario: Top Viewed Products Leaderboard

A `shop` service wants to display **"Top 10 products of interest in the current hour."** Events look like:

```json
{"eventId":"evt-001","productId":"p101","type":"product_view","occurredAt":"2026-11-29T01:10:00Z"}
```

Proposal:

1. Pick buckets by UTC `occurredAt`, e.g., `prod:shop:topk:views:hour:20261129T01Z`.
2. Initialize `TOPK.RESERVE key 10 200 7 0.9` on bucket creation; set `EXPIRE` longer than 1 hour to allow queries and late events.
3. For a valid view, call `TOPK.ADD key p101`; for controlled batches, use `TOPK.INCRBY`.
4. Call `TOPK.LIST key` for candidate IDs, then hydrate product metadata from the product service/cached catalog.
5. If **exact view counts** must be shown, supplement with exact counters or a reconciled analytics store.
6. Accept that when users request 10 products at the start of an hour with only 3 items seen so far, fewer than 10 items are returned.

### 19.1. Key Business Decisions

| Question | Decision to specify |
| --- | --- |
| Does one user refreshing 5 times count as 5 views? | Needs event definition and anti-bot logic, not just `TOPK.ADD` |
| Should retried events recount? | Idempotency by `eventId` |
| Which hour gets a late event? | Event time vs. ingestion time |
| Should bot/staff views count? | Filter before updating sketch |
| Need exact proof why `p101` ranked #1? | Use exact counts or verification outside Top-K |
| What if a product is deleted from catalog? | Filter when rendering; there is no exact `TOPK.REM` |
| When does a bucket disappear? | TTL and retention policy |

### 19.2. Never Use Sketches Directly for Monetary Rewards

Top-K excels as a **recommendation/trend signal**. If sellers earn cash bonuses for ranking #1 in purchases, use an auditable, duplicate-protected counting system. Sketch approximations or duplicate events are unsuitable as a settlement basis.

## 20. Common Design Mistakes

| Misconception | Consequence | Correct approach |
| --- | --- | --- |
| Treating `TOPK.LIST` as exact top K | Presents uncertain ranks as definitive | Label as approximate; verify with exact counts when critical |
| Treating `TOPK.LIST WITHCOUNT` as true view counts | Inaccurate reports | Use exact counters for financial data |
| Building new features on `TOPK.COUNT` | Depends on deprecated command and unrepresentative counts | Avoid it; keep exact counters if needed |
| `TOPK.QUERY = 0` means item never appeared | Misinterprets history | `QUERY` covers only the current candidate list |
| `TOPK.ADD` returning nil means write failed | Skips valid events | Nil merely means no candidate was displaced |
| `TOPK.ADD` returning a name means events were deleted | Confuses candidate churn with data deletion | Evicted means dropped from Top-K list |
| Using `TOPK.INCRBY` with negative values | Parameter errors; cannot undo events | Use exact counters or rebuild |
| Passing increments over 100,000 | Command fails/misbehaves | Cap/chunk batches and control retries |
| Thinking decay subtracts 10% every minute | Wrong time expectations | Decay is internal collision probability, not time |
| Using one eternal sketch for "last 15 minutes" | No true sliding window | Design buckets/windows and retention |
| Merging 24 hourly top-10 lists for exact daily top 10 | Misses items ranking #11 across many hours | Ingest daily sketch or recompute from logs |
| Producer retries same event | Double-counted occurrences | Idempotency before updating |
| Initializing Top-K when key exists | `TOPK.RESERVE` errors | Reserve once; handle races and deployment state |
| `TOPK.ADD` into expired TTL key | Unreserved key errors | Re-initialize per bucket lifecycle |
| Guessing K, width, depth | Bloated memory or poor accuracy | Benchmark against ground truth |
| Exposing raw user IDs/IPs on dashboards carelessly | Sensitive data leakage | ACLs, hashing/aggregation, and security policy |

## 21. Self-Assessment Questions

1. Why does Top-K typically use less memory than a Hash storing counters for **every** distinct element?
2. Does `TOPK.QUERY key p101` returning `1` prove `p101` is in the exact top K across all events?
3. Does `TOPK.ADD` returning `p200` mean Redis deleted a `p200` record from the system?
4. Does `TOPK.INCRBY key p101 1000` guarantee `TOPK.COUNT key p101` increases by exactly 1000?
5. Why should `TOPK.COUNT` never be used for revenue reporting?
6. How do you obtain the top 10 most-viewed products **in one hour**, rather than since server startup?
7. Does `decay = 0.9` mean counters automatically drop 10% every hour?
8. If an item ranks 11th every hour yet has a huge daily total, how can merging hourly top-10 lists lose it?
9. Compare Top-K with Sorted Set when item deletion or score subtraction is required.
10. When the same event is resent after a timeout, does Top-K automatically deduplicate it?
11. If changing `k` from 10 to 100, why is a re-initialization and data replay strategy needed?
12. Why must benchmarks evaluate both precision/recall and latency/memory?

## 22. Pre-Production Checklist for Redis Top-K

1. **Verified TOPK support?** Server supports Top-K/RedisBloom; client and ACL permit required commands.
2. **Defined "occurrence"?** Valid events, bot filtering, deduplication, timestamps, and tenant boundaries clarified.
3. **Picked K per requirements?** Neither unbounded nor too small when borderline candidates matter.
4. **Measured width/depth/decay?** Tested with real workload and ground truth; parameters documented in runbooks.
5. **Separated approximate from exact?** Never use sketch results for reconciliation, billing, or quotas.
6. **Understood all responses?** `ADD/INCRBY` return evicted items or nil; `LIST` is candidates; `QUERY` is current membership.
7. **No reliance on `TOPK.COUNT`?** Deprecated command whose count does not reflect true occurrences.
8. **Designed windows?** Defined event vs. ingest time, buckets, TTL, and late events.
9. **Handled key lifecycle?** Reserve cleanly, avoid races, re-initialize if TTL expires.
10. **Implemented idempotency?** Retries can double-update the sketch; handle deduplication explicitly.
11. **Planned parameter changes?** Create new sketch, dual-write/replay, and cut over cleanly.
12. **Accounted for hot keys/Cluster?** Partition suitably, bound batches, monitor overloaded shards.
13. **Controlled resources?** Monitor memory, CPU, latency, bucket key counts, and eviction policies.
14. **Protected sensitive data?** Guard item IDs, usernames, IPs, or sensitive info in outputs.
15. **Tested recovery?** Persistence, backup/restore, failover, and source event replay verified per product needs.

## 23. References

- Redis — [Top-K data type](https://redis.io/docs/latest/develop/data-types/probabilistic/top-k/): introduces HeavyKeeper, heavy-hitter scenarios, and parameter tuning.
- Redis — [TOPK.RESERVE](https://redis.io/docs/latest/commands/topk.reserve/): initialization syntax, `k`, `width`, `depth`, `decay`.
- Redis — [TOPK.ADD](https://redis.io/docs/latest/commands/topk.add/): stream updates and displaced items.
- Redis — [TOPK.INCRBY](https://redis.io/docs/latest/commands/topk.incrby/): weighted updates and increment limits.
- Redis — [TOPK.LIST](https://redis.io/docs/latest/commands/topk.list/), [TOPK.QUERY](https://redis.io/docs/latest/commands/topk.query/), [TOPK.INFO](https://redis.io/docs/latest/commands/topk.info/): reading candidates, current membership, and config.
- Redis — [TOPK.COUNT](https://redis.io/docs/latest/commands/topk.count/): deprecation warning and count accuracy limits.

**Conclusion:** Redis Top-K detects **frequently occurring elements** in event streams using a bounded probabilistic sketch. It shines for trend dashboards, traffic anomaly alerts, and surfacing prominent candidates when exact counters for every item consume too much memory. However, `TOPK.LIST` and accompanying counts are never proof of absolute rank or exact frequency; sound designs pair tuned parameters, clear time windows, idempotency, ground-truth testing, and exact counters whenever results directly drive business logic.
