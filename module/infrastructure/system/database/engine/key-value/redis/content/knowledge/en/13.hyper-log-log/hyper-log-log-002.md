# `PFADD`, `PFCOUNT`, and `PFMERGE` in Redis HyperLogLog

## 1. The Problem: Counting Distinct Elements Without Storing Every Element

In a learning platform or web service, we often need to know **how many unique users** visited today, how many distinct devices sent events, or how many distinct search queries occurred over a period of time. Counting **total events** is relatively easy: increment a counter with `INCR`. However, counting **distinct values** (*distinct count*, or *cardinality*) is harder because the same person can generate hundreds of events.

An exact approach is storing IDs in a Redis Set:

```redis
SADD lab:visitors:exact user:42 user:77 user:42
SCARD lab:visitors:exact
```

A Set removes duplicates and `SCARD` returns the exact count of present elements. The trade-off is that Redis must store information about **every member**: when unique IDs reach millions, memory usually grows with the data volume.

**HyperLogLog (HLL)** addresses a different need: *estimating distinct counts using small, nearly fixed memory*, while accepting statistical error. Redis provides three core commands:

- **`PFADD`**: feeds one or more values into the HLL estimator.
- **`PFCOUNT`**: retrieves the **estimated** distinct count of one HLL or the union of multiple HLLs.
- **`PFMERGE`**: merges estimators into a destination HLL that can be persisted and reused.

These three commands complement knowledge of Strings, Sets, Bitmaps, TTLs, Redis Cluster, and Java clients. HLL is very useful for **approximate analytics**, but cannot replace Set when business logic needs to verify whether a specific ID exists.

**Learning Objectives**

1. Distinguish total event counting, exact distinct value counting, and cardinality estimation.
2. Explain the parameters, return values, and properties of `PFADD`, `PFCOUNT`, and `PFMERGE`.
3. Understand the probabilistic sketch mechanism, error rate, and memory bounds.
4. Design unions of visits by day/group without double-counting users.
5. Recognize limitations: cannot list members, cannot delete a single member, and do not use HLL for security checks or exact billing.
6. Apply TTLs, namespaces, Redis Cluster, and Java Lettuce in real-world scenarios.

## 2. What Does HyperLogLog Store Internally?

HLL is **not** a set containing a list of input elements. It processes input values into summary data; from statistical properties of the hashed values, the algorithm estimates how many distinct values have been observed.

At a conceptual level:

```text
Application events
  user:42    user:77    user:42    user:91    user:77
     |          |          |          |          |
     v          v          v          v          v
  hash data and update registers
                       |
                       v
               Compact HLL sketch
                       |
                       v
                 PFCOUNT ~ 3
```

Because HLL does not keep an ID list, you cannot ask “Is `user:42` in the HLL yet?” or retrieve all users recorded in the sketch. Two distinct values can even affect the same part of the summary information; estimation relies solely on the sketch, not an exact member directory.

A standard Redis HLL has roughly **16,384 registers**. When using the *dense* representation, an HLL takes about **12 KiB for the register portion**, plus implementation metadata/overhead; when little data is present, the *sparse* representation can be smaller. Actual memory also depends on Redis version, contents, and memory allocator behavior. This is a very small memory footprint compared to holding millions of individual IDs.

The typical relative standard error of Redis HLL estimation is around **0.81%**. That does **not** mean results always fall within ±0.81% of the true count. It is a statistical error characteristic of the algorithm, not an absolute guarantee for every query.

For example, if true cardinality is 1,000,000, a 0.81% relative standard deviation corresponds to about 8,100 elements. Results can fluctuate; `PFCOUNT` should not be presented as an exact count in legal or financial settlement reports.

### Is HLL a Separate Redis Type?

Redis stores HLL inside a **String with a special internal format**. Therefore:

```redis
PFADD lab:hll:type user:42
TYPE lab:hll:type
MEMORY USAGE lab:hll:type
```

`TYPE` normally returns `string`, even though the key is manipulated via `PFADD`/`PFCOUNT`. However, **not every String is a valid HLL**. Overwriting an HLL key with `SET key "text"` can break the format; subsequent HLL commands may return an invalid HLL data error. Nor should you decode `GET` on an HLL as an ID list or text string.

## 3. `PFADD`: Recording Values into the Estimator

### Syntax

```redis
PFADD key element [element ...]
```

`key` is the Redis key name storing the sketch; `element` is the value fed into the HLL. Multiple elements can be sent in one command. When identifying a unique user, pass the **same normalized identifier** across every observation.

```redis
PFADD lab:hll:day1 user:42 user:77 user:42
PFCOUNT lab:hll:day1
PFADD lab:hll:day1 user:91
PFCOUNT lab:hll:day1
```

With a small set like this example, `PFCOUNT` typically returns near 2 and then near 3, and often matches those exact numbers. **Do not rely on small examples to conclude that `PFCOUNT` is always exact** when there are many elements.

### `PFADD` Return Value: An Easy-to-Misunderstand Point

`PFADD` returns:

- `1` if at least one internal register/structure of the HLL changed after the command, or a new sketch was created;
- `0` if no internal change was needed.

**This is not a Boolean meaning “a new member was added to a Set.”** A completely new element can still leave registers unchanged; in that case `PFADD` returns `0`. Conversely, `PFADD` does not return the count of new elements when you send multiple elements.

Do not write logic like:

```text
if (PFADD key userId == 1) {
    grantRewardForFirstVisit();
}
```

Reason: `1`/`0` reflects a **sketch change**, not an exact confirmation of a user's first visit. If business logic grants a one-time reward, bills by unique user count, or prevents token reuse, use a Set, transactional state, or another exact verification mechanism.

### Repeatedly Adding the Same Value

```redis
PFADD lab:hll:repeat user:42
PFADD lab:hll:repeat user:42
PFADD lab:hll:repeat user:42
PFCOUNT lab:hll:repeat
```

Conceptually, all three calls describe **one** distinct value; repeated submissions do not turn the sketch into an event counter. However, do not use the `PFADD` status alone to determine whether a request is the first observation.

### Execution Cost

`PFADD` processes one element with a small cost bounded by sketch size; when providing `M` elements, total work scales with `M` and hash input sizes. In practice, sending a batch of elements in one command can reduce round trips compared to individual commands, though you should avoid excessively large payloads that cause spikes in Redis request size or application memory.

## 4. `PFCOUNT`: Estimating Cardinality of One or More HLLs

### Single Key

```redis
PFCOUNT key
```

`PFCOUNT` returns an **estimated integer** for the number of distinct values fed into the HLL. If the key does not exist, the result is typically `0`; if the key exists but does not contain a valid HLL, Redis may raise an error.

Example:

```redis
PFADD lab:hll:week user:1 user:2 user:3 user:2
PFCOUNT lab:hll:week
```

We expect an estimate close to **3**, not close to 4. Duplicate input helps illustrate cardinality, not prove zero error in all cases.

Redis may cache the estimated result to avoid recomputation when the sketch has not changed; reading a single key is cheap, but one should not assume that millions of queries across millions of distinct keys are completely free of CPU, network, or permission overhead.

### Multiple Keys: Union Estimate, Not Sum

```redis
PFCOUNT key1 key2 [key3 ...]
```

When passing multiple HLLs, Redis estimates the **number of distinct values in the union of the keys**, rather than simply adding individual `PFCOUNT` results.

```redis
PFADD lab:hll:monday user:1 user:2 user:3
PFADD lab:hll:tuesday user:2 user:3 user:4
PFCOUNT lab:hll:monday
PFCOUNT lab:hll:tuesday
PFCOUNT lab:hll:monday lab:hll:tuesday
```

Interpretation:

```text
Monday:   {user:1, user:2, user:3}          -> ~3
Tuesday:  {user:2, user:3, user:4}          -> ~3
Union:    {user:1, user:2, user:3, user:4}  -> ~4

Wrong: 3 + 3 = 6 unique users over two days.
Right: use PFCOUNT across multiple HLLs to estimate the union ~4.
```

`PFCOUNT key1 key2` **does not create a new persisted HLL result**: Redis computes the combination temporarily to answer the count query at call time. If you need to save the sketch for the whole period to merge or count later, use `PFMERGE`.

The cost of multi-key `PFCOUNT` increases with the number of source HLLs and requires reading/processing each sketch. Therefore, avoid computing unions of thousands of HLLs on every hot-path request if you can maintain an aggregated sketch updated periodically.

## 5. `PFMERGE`: Merging HLLs into a Destination Sketch

### Syntax and Purpose

```redis
PFMERGE destkey sourcekey [sourcekey ...]
```

`PFMERGE` combines HLL information from the sources and stores the result in the **destination key**. The command returns `OK` on success, **not cardinality**. To get the estimated distinct element count, call `PFCOUNT destkey` afterward.

Example using a fresh destination key name in a test environment:

```redis
PFADD lab:hll:merge:day1 user:10 user:20 user:30
PFADD lab:hll:merge:day2 user:20 user:40
PFMERGE lab:hll:merge:both lab:hll:merge:day1 lab:hll:merge:day2
PFCOUNT lab:hll:merge:both
```

The `PFCOUNT` result is usually close to **4**, because `user:20` was observed on both days and counts as one distinct value in the union.

### Pre-Existing Destination HLL

An important operational detail: in Redis, **existing content of the destination HLL is also included when merging**. Thus, running `PFMERGE` repeatedly into a destination key that already holds data can cause the destination sketch to accumulate old observations. Do not assume this command means “completely replace with only the new source set” when the destination already exists.

Example:

```redis
PFADD lab:hll:accumulated user:old
PFMERGE lab:hll:accumulated lab:hll:merge:day1
PFCOUNT lab:hll:accumulated
```

The result can reflect both `user:old` and the IDs in `lab:hll:merge:day1`. If the goal is to produce an aggregate **only for a new window**, use a new destination key or a controlled replacement procedure; do not delete a reporting key currently read by other applications without a transition plan.

### Comparing Multi-Key `PFCOUNT` and `PFMERGE`

| Need | `PFCOUNT a b` | `PFMERGE dest a b` then `PFCOUNT dest` |
| --- | --- | --- |
| Want an immediate estimated number | Suitable. | Creates extra key write if only needed once. |
| Want to keep the union sketch for later | Does not create a destination sketch. | Creates/updates the destination sketch. |
| Want to `PFADD` further into the aggregate sketch | No result key. | Can `PFADD dest element` after merging. |
| Need to manage TTL of the result | No separately stored result. | Destination key has its own TTL/lifecycle to manage. |
| Multi-key scope in Cluster | Must satisfy same-hash-slot rule for multi-key commands. | Source and destination keys must reside in matching slots. |

Neither approach turns an estimate into an exact number. Both results still carry HLL's statistical error.

## 6. Complete Walkthrough of a Daily and Weekly Analytics Flow

**Problem:** A Java application needs to measure daily and weekly unique users. One user can generate many events in a day and appear across multiple days.

Suggested key naming:

```text
analytics:unique-users:daily:2026-11-27
analytics:unique-users:daily:2026-11-28
analytics:unique-users:daily:2026-11-29
analytics:unique-users:weekly:2026-w48
```

Upon ingesting validated events, the application determines a stable ID and writes it to the daily HLL:

```redis
PFADD analytics:unique-users:daily:2026-11-27 user:42 user:77
PFADD analytics:unique-users:daily:2026-11-28 user:42 user:91
PFADD analytics:unique-users:daily:2026-11-29 user:42 user:77 user:99
```

Count each day:

```redis
PFCOUNT analytics:unique-users:daily:2026-11-27
PFCOUNT analytics:unique-users:daily:2026-11-28
PFCOUNT analytics:unique-users:daily:2026-11-29
```

Count the union of three days directly:

```redis
PFCOUNT analytics:unique-users:daily:2026-11-27 analytics:unique-users:daily:2026-11-28 analytics:unique-users:daily:2026-11-29
```

Or create an aggregated sketch (using an appropriately prepared destination key):

```redis
PFMERGE analytics:unique-users:weekly:2026-w48 analytics:unique-users:daily:2026-11-27 analytics:unique-users:daily:2026-11-28 analytics:unique-users:daily:2026-11-29
PFCOUNT analytics:unique-users:weekly:2026-w48
```

The same `user:42` appears across multiple days yet contributes only **one** distinct value to the union. With the small numbers in this example, the aggregate is typically close to 4 IDs (`42`, `77`, `91`, `99`). In production, combine this with period-closing policies, *late events*, timezone rules, and report regeneration strategies. Repeatedly merging into an old destination key can prevent a “current week” report from shedding out-of-window data if destination keys are not properly designed.

**A business note:** counting “unique users” requires defining what constitutes one user. If one person logs in from multiple devices and systems send different identifiers, HLL may count them as multiple values. Error caused by misidentified users or missing pipeline events is **fundamentally different** from HLL's 0.81% statistical error.

## 7. Error: Think Statistically Instead of Treating It as Exact

### How Is the Error Normally Interpreted?

Redis HyperLogLog has a typical relative error of about 0.81%. For a true cardinality `N`, you can use roughly `0.0081 × N` to visualize the **standard deviation** of the estimate, not a guaranteed error interval.

| Hypothetical True Cardinality | 0.81% of N | Interpretation |
| ---: | ---: | --- |
| 1,000 | About 8 | Reference statistical fluctuation, not a guaranteed ±8. |
| 100,000 | About 810 | Does not guarantee results always fall between 99,190–100,810. |
| 1,000,000 | About 8,100 | Absolute error can be significant even though relative error is small. |
| 10,000,000 | About 81,000 | Unsuitable for requirements needing per-element settlement accuracy. |

For small cardinalities, the result may match the exact count due to algorithmic corrections; do not interpret that as a guaranteed property for all inputs. Merging multiple HLLs also preserves their approximate nature and does not “accumulate to increase accuracy” through simple arithmetic.

### No Member List to Verify or Individually Delete

HLL holds only aggregated information. It **does not support**:

- Listing all users who contributed to a sketch.
- Exactly checking whether user X is in the sketch.
- Deleting user X individually and immediately getting an estimate minus their contribution.
- Returning the exact count of overlapping users between two sketches.

Intersection size can be estimated via the set formula `|A ∩ B| = |A| + |B| - |A ∪ B|`, where all three terms are HLL estimates. However, error can be **severely amplified** when the intersection is small or the sets are nearly identical. This is not an exact intersection count command and must be statistically evaluated before being used as a KPI.

### When Approximate Error Is Not Good Enough

If absolute accuracy is required for account counts, invoices, quotas, reward recipients, or auditable data, use a Set or data with unique constraints and transactional control. HLL can be used alongside for fast dashboards, but the metric must be clearly labeled as an **estimate** with an exact reconciliation channel when needed.

## 8. Memory Design: Compared with Set and Bitmap

HLL is attractive because memory barely grows linearly with the number of distinct IDs. Conceptual comparison:

| Structure | Stores Element List? | Cardinality | Memory Grows With |
| --- | --- | --- | --- |
| Redis Set | Can retrieve members. | **Exact** via `SCARD`. | Number and size of members, internal structure. |
| Bitmap on String | Needs index ↔ ID mapping table to interpret. | **Exact** count of set bits via `BITCOUNT`. | Largest offset, not the count of 1 bits. |
| HyperLogLog | **No**. | **Estimated** via `PFCOUNT`. | Small, nearly fixed sketch, typically up to ~12 KiB dense data portion. |
| String Counter | No. | Counts total event occurrences if incremented properly. | Numeric value size, but does not deduplicate IDs. |

**Sizing example:** 10,000 HLL keys in dense representation, each with roughly 12 KiB of sketch data, already equal approximately 120 MiB of sketch payload; there is also per-key overhead, metadata, and allocator usage. Therefore, “each HLL is only ~12 KiB” does not mean creating millions of HLL keys is free.

To inspect:

```redis
TYPE lab:hll:week
MEMORY USAGE lab:hll:week
STRLEN lab:hll:week
INFO memory
```

`STRLEN` on an HLL key reports the **byte length of its String representation**, not the number of recorded users. `MEMORY USAGE` reflects estimated memory attached to the key and value; `INFO memory` helps evaluate the entire Redis instance. Exact numbers can vary between sparse and dense, across Redis versions, and across configurations.

HLL is not especially suitable when there are only a few IDs and you need to know exactly who they are. In that case, a small Set can be both simpler and sufficient for the business logic.

## 9. `PFADD`, `PFCOUNT`, and `PFMERGE` with TTL and Lifecycle

An HLL is a **Redis key**, so TTL is normally set at the **key level**, not per value inserted into the sketch:

```redis
PFADD lab:hll:ttl user:42
EXPIRE lab:hll:ttl 86400
TTL lab:hll:ttl
```

Once the key expires, the entire sketch disappears. There is no command to set an individual TTL for `user:42` inside an HLL. An event whose ID is in the sketch does not automatically expire when that event's own time window passes.

### Choosing Proper Retention

- **Daily:** create a separate key per day; expire it after the period is finalized while ensuring enough time is kept to process late-arriving data.
- **Weekly/monthly:** consider creating a separate aggregated sketch via `PFMERGE`, with a cutoff date, avoiding accumulation of out-of-window days.
- **Fixed-deadline data:** use `EXPIREAT`/absolute timestamps if the whole key must expire at the exact deadline calculated in the proper timezone.
- **Data with per-user retention or deletion requirements:** HLL does not support deleting a single element; choose an architecture capable of rebuilding sketches from filtered source data, or another data structure that meets compliance rules.

`PFADD` updates the sketch but must not be assumed to automatically renew the TTL of an existing key. If business logic needs a sliding TTL, design explicit TTL operations. When using `PFMERGE`, **the result key has its own lifecycle**; do not assume source TTLs are summed, inherited, or automatically applied to the destination. Check `TTL destkey` and set the destination TTL per policy after merging.

### When Should All Time Periods Not Be Merged into One HLL?

If all events year after year are `PFADD`ed into one key, HLL only estimates distinct IDs **all-time**. You cannot ask it to “subtract everyone who only appeared last month” to get the exact count for the **last 30 days**. You must design keys by time period and aggregate the exact reporting windows needed. Merging via `PFMERGE` is a union operation and does not support subtraction to remove the effect of an old source HLL.

## 10. Redis Cluster: Multi-Key Unions Must Match Hash Slots

Redis Cluster distributes keys by hash slot. One HLL is **one key**, living on one primary; sketch contents do not automatically span across multiple primaries.

- `PFADD key element` and `PFCOUNT key` operate on a single key, fitting cluster client key routing.
- `PFCOUNT key1 key2` is a multi-key command; to run directly in Redis Cluster, keys must belong to the **same hash slot**.
- `PFMERGE dest src1 src2` must likewise satisfy the same-slot condition across the destination key and source keys.

Example of intentional hash tags:

```text
analytics:{tenant42}:day:2026-11-28
analytics:{tenant42}:day:2026-11-29
analytics:{tenant42}:week:2026-w48
```

The identical `{tenant42}` part places the keys in the same slot, enabling direct merging for a single tenant's business logic. However, **all keys with the same hash tag concentrate in the same slot**, which can create a hot slot if one tenant is very large. Do not apply one system-wide hash tag just to avoid `CROSSSLOT`.

If source HLLs must reside in multiple slots to distribute load, you can design aggregation at the application layer or an aggregation service, with proper sketch transport and consistency controls. Do not simply sum individual `PFCOUNT` results and call it “cluster-wide unique users,” since users can appear across multiple sources.

## 11. Using in Java with Lettuce

The example below uses synchronous Lettuce against a standalone test Redis; data semantics are similar when connecting to Redis Cluster with an **appropriate client** and proper slot placement for multi-key commands.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public class HyperLogLogExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            String day1 = "lab:hll:java:day1";
            String day2 = "lab:hll:java:day2";
            String merged = "lab:hll:java:merged";

            // Each stable userId is a distinct value.
            redis.pfadd(day1, "user:42", "user:77", "user:42");
            redis.pfadd(day2, "user:42", "user:91");

            Long estimate1 = redis.pfcount(day1);
            Long estimate2 = redis.pfcount(day2);
            Long estimateUnion = redis.pfcount(day1, day2);

            // Use a new destination key in this example to avoid merging old data.
            redis.pfmerge(merged, day1, day2);
            Long persistedUnionEstimate = redis.pfcount(merged);

            System.out.println("day1~" + estimate1);
            System.out.println("day2~" + estimate2);
            System.out.println("union~" + estimateUnion);
            System.out.println("merged~" + persistedUnionEstimate);
        } finally {
            client.shutdown();
        }
    }
}
```

This example only demonstrates calling `pfadd`, `pfcount`, and `pfmerge` through a supported Lettuce API version. `estimateUnion` and `persistedUnionEstimate` are usually very close when both calculations use the same dataset; both remain estimates.

In real applications:

1. **Normalize IDs at ingestion:** the same user must always be sent with the same representation, such as `user:42`, without mixing `42`, `USER:42`, or mutable emails.
2. **Isolate tenants and metric scopes:** use keys with stable prefixes to avoid accidentally merging IDs from two differently defined systems.
3. **Establish a data retention policy:** create daily keys, set TTLs, and merge only sources belonging to the intended reporting window.
4. **Choose when to persist unions:** if dashboards repeatedly query the same stable union, maintain a controlled aggregated sketch; if queried occasionally, multi-source `PFCOUNT` may be simpler.
5. **Monitor errors and latency:** timeouts, reconnects, duplicate-write tolerance, and consistency with late events; HLL operations do not replace data pipeline reliability.
6. **Use complete security configurations:** TLS, ACLs, proper endpoint connections, timeouts, and input limits; avoid logging raw sensitive IDs.

## 12. Complexity and Performance Measurement Points

| Command | Primary Work | Cost Characteristics |
| --- | --- | --- |
| `PFADD key element` | Hashes element and updates sketch. | Small, near constant relative to HLL size per element; depends on input size. |
| `PFADD key e1 ... eM` | Processes `M` elements. | Grows with number of elements. |
| `PFCOUNT key` | Estimates cardinality of one HLL. | Sketch memory is small and bounded; Redis may leverage cached estimate. |
| `PFCOUNT key1 ... keyN` | Temporarily aggregates sketches from `N` sources to estimate union. | Grows with number of source sketches and internal data processed. |
| `PFMERGE dest src1 ... srcN` | Merges sketches and writes to destination key. | Grows with number of sources; adds destination write cost. |

Do not equate server-side command execution cost with end-to-end Java application latency: round trips, argument list lengths, Redis load, network, and client settings remain significant.

Inspect when needed:

```redis
INFO commandstats
INFO memory
MEMORY USAGE lab:hll:week
TTL lab:hll:week
```

`INFO commandstats` aggregates call counts and server execution times according to version/configuration; it does not automatically distinguish a single-key `PFCOUNT` from a multi-key call by business detail. For real evaluation, benchmark with production-like HLL counts, write rates, and merge source counts; observe p95/p99 latency alongside memory and CPU.

## 13. Common Mistakes and Diagnosis

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `PFADD` returns `0` so the app concludes the user already exists. | `0` only means the sketch did not change, not proof of duplicate membership. | Do not use `PFADD` in place of exact membership checking. |
| `PFADD` returns `1` but `PFCOUNT` does not increase by exactly one. | Return value is not new user count; estimate has error. | Distinguish register changes from estimated cardinality changes. |
| Three-day unique count is less than the sum of daily `PFCOUNT`s. | Some users appeared on multiple days. | Use multi-key `PFCOUNT` or `PFMERGE` to obtain the union. |
| Re-merging retains users from the previous period in the destination key. | Destination HLL already existed and its contents were merged. | Use per-period destination keys with a rebuild plan and TTL. |
| `TYPE` returns `string` instead of `hyperloglog`. | HLL is a special representation over Redis String. | This is normal behavior; do not overwrite with `SET`. |
| Redis reports invalid HLL data. | Key holds a normal String or contents were overwritten/corrupted. | Verify key type, writers, and isolate HLL namespaces. |
| HLL returns a different result from exact Set count. | Statistical error or identifier/pipeline discrepancy. | Compare identical input sets and uniqueness definitions; evaluate error. |
| Cannot check if user X exists or remove user X. | Sketch does not store a member list. | Use Set/source DB, or rebuild a filtered HLL when needed. |
| Multi-key `PFCOUNT` returns `CROSSSLOT`. | Source keys lie in different hash slots in Cluster. | Design hash tags or aggregate outside a single multi-key command. |
| HLL key does not vanish at midnight. | No TTL set; a date in the key name is not a TTL. | Set appropriate retention on the key. |
| Dashboard uses HLL counts as exact billing basis. | HLL is an estimate without absolute error guarantees. | Separate approximate analytics reports from settlement figures. |
| Having 100,000 small HLLs increases total memory significantly. | Each key has its own sketch and overhead. | Forecast total key count, size, and aggregation/retention strategy. |

## 14. Practice Lab on Test Redis

Run only against controlled `lab:` keys; avoid deleting keys serving other applications. Before practicing, keep in mind that HLL results may **not be strictly exact** compared to true counts.

### Exercise A — Distinguish `PFADD` from Distinct Counting

```redis
PFADD lab:practice:hll:a user:1 user:2 user:1
PFCOUNT lab:practice:hll:a
PFADD lab:practice:hll:a user:1
PFADD lab:practice:hll:a user:3
PFCOUNT lab:practice:hll:a
```

Answer: why can't the return value of `PFADD` be treated as the count of new users? Why does `PFCOUNT` usually return near 2 and then near 3, even though the `PFADD` commands received more total elements?

### Exercise B — Compare Daily `PFCOUNT` and Union

```redis
PFADD lab:practice:hll:day1 u:a u:b u:c
PFADD lab:practice:hll:day2 u:b u:c u:d
PFCOUNT lab:practice:hll:day1
PFCOUNT lab:practice:hll:day2
PFCOUNT lab:practice:hll:day1 lab:practice:hll:day2
```

Draw a Venn diagram for the two actual ID sets. What is the expected distinct count of the union? Explain why adding the two individual estimates is wrong when `u:b` and `u:c` appear on both days.

### Exercise C — Create an Aggregated Sketch with `PFMERGE`

```redis
PFMERGE lab:practice:hll:union lab:practice:hll:day1 lab:practice:hll:day2
PFCOUNT lab:practice:hll:union
TYPE lab:practice:hll:union
MEMORY USAGE lab:practice:hll:union
```

Compare the estimate of `lab:practice:hll:union` with `PFCOUNT` across the two source keys. Then try adding a new ID to the union key, check `PFCOUNT`, and explain why the union key can continue to be updated.

### Exercise D — Modeling for Large-Scale Data

A Java system has 40 million access events per day but only about 2 million unique users. A dashboard needs daily/weekly unique counts, while a reward system allows each user to claim a reward only once.

Propose:

1. The Redis structure used to estimate uniques for the dashboard.
2. The structure or database used to accurately decide who has already claimed a reward.
3. Daily key pattern, TTL policy, and how to combine them into weekly reports.
4. How to handle late-arriving data or a user appearing across multiple days.
5. Risks of using `PFADD` returning `1` as proof of “first time.”
6. If running Redis Cluster, how to place slots for merging and the load trade-off of a single hash tag.

### Self-Assessment Questions

1. Does `PFADD` returning `1` guarantee that a new ID was accurately detected?
2. Does `PFCOUNT a b` return the sum of two estimates or the estimate of their **union**?
3. Does `PFMERGE` return cardinality or a completion status? Which command must be called to get the destination's cardinality?
4. Why can `PFCOUNT` differ from `SCARD` on the same set of IDs?
5. Can HLL return the list of observed users or remove a single user?
6. Why might two users be counted as two values even if they are the same real person, regardless of HLL algorithm correctness?
7. Why can an HLL sketch have nearly fixed size when the number of uniques grows very large?
8. What problem can `PFMERGE` into a pre-existing destination key cause for 7-day window statistics?
9. If you need the union of two HLL keys in Redis Cluster, what is the hash slot requirement?
10. Why should HLL not be the sole source for billing obligations, quota limits, or access control?

## 15. Key Takeaways

**`PFADD` updates a sketch**, without confirming exact new members; **`PFCOUNT` returns the estimated distinct count** of one or more sketches; **`PFMERGE` saves the union of sketches into a destination key**. HLL uses small, nearly constant memory in exchange for statistical error and the lack of listing, membership checking, or individual element deletion.

When designing Redis for analytics in Java applications, normalize identifiers, isolate keys by period/tenant, understand key-level TTLs, and account for pre-existing merge destinations. With Redis Cluster, multi-key union commands require co-located hash slots or a separate aggregation strategy. **Use HyperLogLog for approximate metrics; use Set or an exact-uniqueness data store when business requirements demand absolute precision.**
