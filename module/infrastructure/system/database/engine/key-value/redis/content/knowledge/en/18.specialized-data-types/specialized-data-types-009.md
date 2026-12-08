# t-digest: Estimating Quantiles of Numeric Streams

## 1. The Problem: p95 and p99 in Systems with Millions of Measurements

A Java application routinely tracks response times of HTTP APIs, database queries, background jobs, payload sizes, or event-processing durations. When an API serves millions of requests per day, storing every measurement and sorting to calculate exact percentiles consumes excessive RAM, CPU, bandwidth, and storage.

Suppose an application records these latencies:

~~~text
8, 9, 9, 10, 11, 11, 12, 15, 18, 120   (unit: ms)
~~~

The arithmetic mean is `22.3 ms`, yet 9 out of 10 requests finish in at most 18 ms. Looking only at averages masks the tail of the distribution, where the slowest requests heavily impact user experience.

Key operational questions include:

- **p50**: what is the typical latency around the middle of the distribution?
- **p90**: below what latency do roughly 90% of measurements lie?
- **p95** and **p99**: how severe is the slow tail of the system?
- Over an hour, roughly what fraction of requests completed under **200 ms**?
- Across 20 Java instances, how do you aggregate cluster-wide statistics **without shipping every raw sample**?

**t-digest** solves these questions with an **approximate statistical sketch**. It summarizes a numeric sample distribution into a compact structure supporting incremental sample additions and sketch merging. In Redis, the `TDIGEST.*` command family provides creation, updates, quantile estimation, CDF estimation, and windowed merging. <https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/>

### Lesson Objectives

After this lesson, learners can:

1. Explain percentiles/quantiles and why p95 differs from the mean.
2. Use `TDIGEST.CREATE`, `TDIGEST.ADD`, `TDIGEST.QUANTILE`, and `TDIGEST.CDF`.
3. Distinguish raw observations from **approximate** statistics, understanding `COMPRESSION` and error limits.
4. Use `TDIGEST.INFO`, `TDIGEST.MIN`, `TDIGEST.MAX`, and `TDIGEST.TRIMMED_MEAN`.
5. Use `TDIGEST.MERGE` with proper `OVERRIDE` semantics and avoid double-counting.
6. Design time buckets, retention, TTL, Redis Cluster placement, and ingestion flows from Java apps.
7. Decide when to use t-digest versus retaining raw data or another histogram.

## 2. What Are Quantiles? Distinguishing p50, p95, p99, and Mean

A **quantile q** is a value corresponding to position `q` in a distribution, where `q` ranges from `0` to `1`. A **percentile p** expresses the same concept as a percentage: p95 corresponds to quantile `0.95`.

| Metric | Query fraction | Helpful reading |
|---|---:|---|
| p50 | `0.50` | Median, or midpoint of distribution |
| p90 | `0.90` | Level below which ~90% of values lie |
| p95 | `0.95` | 95th percentile, often tracked for tail latency |
| p99 | `0.99` | 99th percentile, sensitive to slow requests |
| p99.9 | `0.999` | Far tail; needs many samples and confidence checks |

To compute an **exact** percentile, samples are typically sorted and selected or interpolated under a chosen convention. Statistical libraries vary in rank selection/interpolation rules, so two tools may report slightly different p95 values on small samples without error.

Example sorted samples:

~~~text
[10, 11, 12, 13, 14, 15, 16, 17, 18, 100]
~~~

Under simple nearest-rank rules, p50 is near `14`, p90 near `18`, and p95 may reach `100`. Under interpolation rules, values differ. **Do not use small examples to assert `TDIGEST.QUANTILE` always matches one exact textbook percentile convention.**

### Why Not Measure Average Alone?

~~~text
999 requests: 10 ms
  1 request: 5000 ms
~~~

The average is only ~15 ms, yet the slowest request took 5 seconds. p50/p95 can stay very low while p99.9 or max exposes the extreme tail. When defining SLOs, select percentiles and observation windows tailored to the user experience you protect; no single percentile fits every domain.

### Rates Are Not Request Counts

`p95 = 200 ms` does not mean **95 requests** or **95 ms**. It identifies a position in a distribution carrying the measurement unit—here, milliseconds. Saying "95% of requests are faster than 200 ms" is an intuitive summary; for approximate sketches, exact percentages can differ and values equal to the threshold require consistent handling.

## 3. Why Use a Sketch Instead of Storing Every Sample?

Computing exact p99 from `N` samples requires storing or indexing values to locate rank positions. A direct approach is:

~~~text
receive sample -> append to array -> sort -> pick position
~~~

With millions of samples per window, transferring everything to Java for sorting causes:

- High RAM/heap usage and GC pressure.
- Extra network bytes and serialization/deserialization CPU.
- Storage overhead for granular points dashboards do not need.
- Reliance on a single aggregator holding all raw data.
- Difficulty merging results across multiple instances or regions.

t-digest stores a summary of **observation clusters** (commonly called *centroids*), each representing a value region and the weight of summarized samples. Depending on distribution and compression settings, clusters can remain finer near the tails, where extreme high/low percentiles matter most.

~~~text
Raw observations:
  10, 10, 11, 11, 12, 12, 13, 14, ... 850, 1200
           |
           v
        t-digest
  [centroids and weights summarizing distribution]
           |
           +--> estimate p50 / p95 / p99
           +--> estimate CDF at a threshold
           +--> merge with other sketches
~~~

**Trade-off:** the model keeps summary clusters instead of individual events. It saves resources on massive streams, yet **cannot reconstruct the exact sample list**, identify which producer sent a sample, or retrieve a specific event from a t-digest.

## 4. Distinguishing t-digest from Other Redis Data Types

| Structure | Best suited question | Preserves original values? |
|---|---|---|
| Redis String counter | Total events, total bytes, request count | No, only aggregated counter |
| List/Stream | Replay individual events in arrival order | Yes, subject to retention |
| Sorted Set | Members with scores, exact rank/order queries | Keeps each written member |
| HyperLogLog | Roughly how many distinct values? | No; distinct estimate |
| Count-min sketch | Estimated frequency of an item? | No; frequency estimate |
| Top-K | Which items appear most frequently? | Only approximate top-item stats |
| **t-digest** | What is p95/p99 or fraction below a threshold? | **No; numeric distribution estimate** |

Never use HyperLogLog `PFCOUNT` to estimate p95. Never use `TDIGEST.QUANTILE` to ask how many unique user IDs appeared. Probabilistic structures solve **different classes of statistics**.

Among specialized Redis features, t-digest serves observability/analytics, whereas Streams can supply the durable event source for generating digests and retaining events for required windows.

## 5. Prerequisites: Redis Supporting `TDIGEST.*`

t-digest commands belong to Redis probabilistic data types; Redis documentation notes `TDIGEST.*` support starting in **RedisBloom 2.4.0** and compatible Redis products. Packaging varies across Redis Open Source, Redis Stack, Redis Software, and Redis Cloud. <https://redis.io/docs/latest/commands/tdigest.create/>

On an authorized test instance:

~~~redis
PING
COMMAND INFO TDIGEST.CREATE
COMMAND INFO TDIGEST.QUANTILE
~~~

If `TDIGEST.CREATE` returns `unknown command`, the server or deployment lacks the feature. In Redis builds with multiple integrated capabilities, `MODULE LIST` does not necessarily list everything; check supported commands on the live server.

Never modify production Redis just to test modules. Examples below use the `lab:td:` prefix and assume an instance with t-digest commands, adequate RAM, and appropriate `@tdigest` ACL permissions.

## 6. TDIGEST.CREATE: Create a Sketch Before Adding Samples

Syntax:

~~~text
TDIGEST.CREATE key [COMPRESSION compression]
~~~

Example:

~~~redis
TDIGEST.CREATE lab:td:api:latency COMPRESSION 100
# OK
~~~

Creates an empty sketch for API latency. `COMPRESSION` is a positive integer controlling the **accuracy-vs-memory** trade-off. Default is typically `100`; larger values like `1000` can improve accuracy at the cost of more RAM.

### Why Must You Call CREATE?

Unlike structures auto-created on first write, **`TDIGEST.ADD` does not create a sketch if the key does not exist**. Thus, the proper sequence is:

~~~redis
TDIGEST.CREATE lab:td:new COMPRESSION 100
TDIGEST.ADD lab:td:new 10 20 30
~~~

Calling `TDIGEST.ADD lab:td:missing 10` before creating errors instead of silently initializing a sketch. Applications must manage one-time initialization, concurrent creation races, and key ownership.

### CREATE Does Not Reset Existing Data

If a key already exists, do not call `TDIGEST.CREATE` assuming it safely resets or updates structure. To clear all observations in an existing sketch, use `TDIGEST.RESET`; to change compression/schema, pick a new key and transition writers cleanly. Never delete business data with `DEL` merely to "fix key exists errors."

## 7. TDIGEST.ADD: Feeding Numeric Values into a Sketch

Syntax:

~~~text
TDIGEST.ADD key value [value ...]
~~~

Example on a created key:

~~~redis
TDIGEST.ADD lab:td:api:latency 10 11 10 15 12 9 11 13 20 45
# OK

TDIGEST.ADD lab:td:api:latency 8.5 19.7 200.2
# OK
~~~

Each argument is **one numeric observation**. If two requests each took 10 ms, pass `10` **twice**; t-digest is not a Set that deduplicates identical values.

### ADD Does Not Return Sample Count

`TDIGEST.ADD` returns a status reply like `OK` when valid, not sample lists or updated percentiles. Use `TDIGEST.INFO` for structural details and `TDIGEST.QUANTILE` for quantile estimates.

### Keep Measured Quantities Consistent

~~~text
latency_ms:
  10, 20, 50, 200

payload_bytes:
  1024, 4096, 8192
~~~

**Never mix different units into the same digest.** A digest holding `10` cannot tell 10 ms apart from 10 bytes or 10 requests; semantics must be enforced by key naming, metric schemas, and producer code.

## 8. TDIGEST.QUANTILE: Estimating p50, p95, p99

Syntax:

~~~text
TDIGEST.QUANTILE key quantile [quantile ...]
~~~

Quantiles are **fractions from 0 to 1**:

~~~redis
TDIGEST.QUANTILE lab:td:api:latency 0.50 0.90 0.95 0.99
~~~

Redis returns **one estimated value per fraction** in argument order:

~~~text
Result 1 -> approximate p50
Result 2 -> approximate p90
Result 3 -> approximate p95
Result 4 -> approximate p99
~~~

Avoid hardcoding exact expected outputs for small sample sets in tests unless tying assertions to one specific algorithm, interpolation rule, and t-digest version.

### Common Mistake: Passing 95 Instead of 0.95

~~~redis
TDIGEST.QUANTILE lab:td:api:latency 95
~~~

This is **not** how you ask for p95; the argument must be `0.95`. When a UI passes percentiles from `0` to `100`, Java must convert:

\[
q=\frac{p}{100}.
\]

For instance, `p = 99` becomes `q = 0.99`. Validate inputs before sending commands rather than silently clamping values outside `[0,1]`.

### Estimation Is Not an Absolute Guarantee

A digest may estimate p99 very closely on one distribution yet deviate further on another or when sample counts are small. Redis documents t-digest as an **estimation** structure; benchmark error on representative data if used for critical SLOs.

## 9. TDIGEST.CDF: Asking Where a Threshold Sits in the Distribution

`QUANTILE` takes a **fraction** and returns a **value**. `CDF` takes a **value** and returns an **estimated fraction**.

~~~text
TDIGEST.CDF key value [value ...]
~~~

Example:

~~~redis
TDIGEST.CDF lab:td:api:latency 50 100 200
~~~

Returns three fractions in `0..1`:

~~~text
CDF at 50 ms
CDF at 100 ms
CDF at 200 ms
~~~

If estimated CDF at `200` is `0.97`, the 200 ms threshold sits near the 97th percentile per the sketch's CDF rule. Be sure to understand **how values equal to the threshold are treated**.

### Redis CDF Is Not Simply Counting All Values `<= X`

Per Redis's definition, the CDF at threshold `x` estimates:

\[
\operatorname{CDF}(x)
\approx
\frac{\#\{v<x\}+\frac{1}{2}\#\{v=x\}}{N}.
\]

Meaning:

- Observations **strictly less than x** count in full.
- Observations **equal to x** count with **half weight**.
- The total is divided by observation count `N`.

Example with repeated values:

~~~text
10, 10, 10, 20
~~~

By the formula above, CDF at 10 yields `(0 + 0.5 × 3)/4 = 0.375` under the midpoint convention, rather than `3/4 = 0.75`. Depending on how t-digest clusters centroids, the output is an **approximation** of this rule, not an exact event-by-event raw count.

Therefore, if an SLO strictly states "requests with `latency <= 200ms` divided by total requests," a dedicated exact counter for that condition may be better than reading an approximate CDF at a threshold with many tied values.

## 10. Reading the Right Query Direction: QUANTILE vs. CDF

| Question | Command | Input argument | Result |
|---|---|---|---|
| Roughly how many ms is p95? | `TDIGEST.QUANTILE` | `0.95` | Estimated value in ms |
| Roughly what fraction is below 200 ms? | `TDIGEST.CDF` | `200` | Estimated fraction `0..1` |
| Minimum/maximum recorded? | `TDIGEST.MIN` / `TDIGEST.MAX` | None | Exact observed min/max |
| Value at rank k? | `TDIGEST.BYRANK` | Rank k | Estimated value |
| Approximate rank of value x? | `TDIGEST.RANK` | Value x | Estimated rank |

**CDF and QUANTILE are not exact mathematical inverses** on all inputs due to discrete samples, duplicate values, half-tie rules, and sketch approximation. Do not expect `CDF(QUANTILE(0.95)) == 0.95` to the last decimal digit.

## 11. TDIGEST.RANK, REVRANK, BYRANK, and BYREVRANK

Redis also supports rank-oriented queries:

~~~text
TDIGEST.RANK key value [value ...]
TDIGEST.REVRANK key value [value ...]
TDIGEST.BYRANK key rank [rank ...]
TDIGEST.BYREVRANK key reverse_rank [reverse_rank ...]
~~~

Example:

~~~redis
TDIGEST.RANK lab:td:api:latency 10 50 200
TDIGEST.REVRANK lab:td:api:latency 10 50 200
TDIGEST.BYRANK lab:td:api:latency 0 1 2
TDIGEST.BYREVRANK lab:td:api:latency 0 1 2
~~~

### Rank vs. Percentile

- `TDIGEST.RANK` estimates the position of a **value**, counting tied observations with the half-tie rule.
- `TDIGEST.REVRANK` estimates position ordered **from largest to smallest**.
- `TDIGEST.BYRANK` takes a rank index and estimates the **value** there.
- `TDIGEST.BYREVRANK` works similarly from the high end downward.

Ranks are typically zero-based; verify out-of-range rank and empty-sketch behavior in your server docs. Never turn approximate ranks into exact identifiers for events or users.

### When Use RANK Instead of CDF?

A visualization API asking "roughly what position is 150 ms out of 10 million observations?" can use `RANK`. If you only want "roughly what fraction of measurements fall under 150 ms?", use `CDF`.

Conversions like `rank / N` are only rough interpretations; inspect exact tie, rank, and observation-count definitions of the sketch.

## 12. TDIGEST.MIN and TDIGEST.MAX: Two Key Complementary Metrics

Syntax:

~~~redis
TDIGEST.MIN lab:td:api:latency
TDIGEST.MAX lab:td:api:latency
~~~

Redis t-digest tracks **exact minimum and maximum values observed**, unlike estimated percentiles. On an empty sketch, `MIN` and `MAX` may return `nan`; handle this in client code.

### Why Track Max When You Already Have p99?

In one second, 99% of requests may finish under 50 ms while 1% stall for several seconds. p99 and max answer **two different questions**:

- p99: tail threshold below which ~99% of measurements fall.
- max: single highest measurement recorded in the window, potentially an extreme outlier.

Max is easily skewed by a single outlier; p99 stabilizes better once sample size is sufficient. Depending on goals, dashboards should display count, error rate, mean, percentiles, and max rather than collapsing everything into one number.

## 13. TDIGEST.TRIMMED_MEAN: Mean After Trimming Tails

Arithmetic mean is sensitive to outliers. **Trimmed mean** averages only the central portion of the distribution, excluding low and high tail fractions:

~~~text
TDIGEST.TRIMMED_MEAN key low_quantile high_quantile
~~~

Example:

~~~redis
TDIGEST.TRIMMED_MEAN lab:td:api:latency 0.10 0.90
~~~

This estimates the **mean between p10 and p90** of the distribution—neither p50 nor the exact mean of all observations. For latency data with extreme outliers, trimmed mean offers a steadier summary view.

Input requirements: both quantiles within valid bounds and `low < high`. Never pass `10 90` instead of `0.10 0.90`. Redis t-digest does not replace raw data when financial or audit reports require exact sample-level calculations.

## 14. TDIGEST.INFO: Inspecting Sketch State

~~~redis
TDIGEST.INFO lab:td:api:latency
~~~

Returns deployment details and statistics such as:

- **Compression**: active compression setting.
- **Capacity** and centroid/buffer sizing details.
- **Merged/Unmerged nodes**: counts of merged vs. buffered centroids.
- **Merged/Unmerged weight**: total observation weights held.
- **Observations**: total added observations tracked by the structure.
- **Total compressions**: internal compression/merge count.
- **Memory usage**: estimated sketch memory.

Exact field names and formatting vary across Redis/Bloom versions. Never parse `TDIGEST.INFO` assuming "line 5 is always observations"; match field names with tested parsers.

### Checking Sample Count and Statistical Confidence

A p99 computed from 12 observations **does not carry the same statistical weight** as a p99 from 12 million observations. Before trusting a p99 figure, verify:

- How many observations entered the window?
- Were any samples lost to log/stream drops or update failures?
- Do all samples share consistent units, definitions, and filter conditions?
- Does the distribution have many repeated values or distant outlier clusters?
- What compression setting does the digest use?

Maintain an explicit counter or inspect observations to enforce a **minimum sample count** before trusting p99 on short windows.

## 15. COMPRESSION: Trading RAM and CPU for Accuracy

`COMPRESSION` is neither a byte compression ratio like gzip nor an error percentage. It is a **structural parameter of t-digest** controlling centroid granularity/count.

Example:

~~~redis
TDIGEST.CREATE lab:td:low-compression COMPRESSION 50
TDIGEST.CREATE lab:td:normal COMPRESSION 100
TDIGEST.CREATE lab:td:high-compression COMPRESSION 1000
~~~

Given the same large sample set and insertion order, compare:

~~~redis
TDIGEST.QUANTILE lab:td:low-compression 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:normal 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:high-compression 0.5 0.95 0.99
TDIGEST.INFO lab:td:normal
~~~

Do not run those queries until all three sketches are loaded with identical data; this is an experiment template.

### How to Choose Compression?

| Goal | Guidance |
|---|---|
| General dashboards, many keys/windows | Start with default and measure error |
| Tracking p99 on outlier-heavy distributions | Try higher compression and test on real data |
| Thousands of tenants × many windows | Budget total RAM; avoid raising compression everywhere blindly |
| Exact sample-level percentiles needed | Use exact statistics or retain raw data |
| Very sparse samples in window | Higher compression cannot fix missing sample volume |

No universal rule says "compression 1000 guarantees p99 error below 1%" for every distribution. To state error bounds, benchmark **value error**, **rank error**, or SLO-relevant error on representative data.

## 16. Percentile Error: Rank Error Differs from Value Error

Suppose exact p99 is 200 ms while the sketch reports 205 ms:

\[
\operatorname{valueError}=205-200=5\text{ ms}.
\]

Yet in a steep distribution near p99, a tiny rank error can turn into a huge latency jump:

~~~text
99.0% of requests: <= 200 ms
 0.9% of requests: 200..300 ms
 0.1% of requests: 10,000 ms
~~~

A slight shift in quantile rank near the tail boundary causes the estimated value to spike dramatically. Dashboards should therefore show **sample count**, window, and low-sample warnings.

### Measuring Quality on Real Data

An accuracy evaluation experiment:

1. Collect a representative sample set in the lab.
2. Compute exact percentiles by sorting per a fixed convention.
3. Feed the same samples into t-digest across several compression values.
4. Compare p50, p90, p95, p99, and p99.9 by value and rank.
5. Repeat for uniform, skewed, heavy-tailed, many-ties, and outlier-rich distributions.
6. Measure RAM/CPU/update/merge cost and query latency.

This is an **accuracy benchmark**, distinct from functional readback smoke tests; never claim benchmarks were run unless actually executed.

## 17. TDIGEST.MERGE: Combining Distributions Across Sketches

In multi-instance deployments, each instance/window updates its own digest and then merges:

~~~text
api-instance-1 -- t-digest A --\
api-instance-2 -- t-digest B ----+--> merged t-digest -> p50/p95/p99
api-instance-3 -- t-digest C --/
~~~

Syntax:

~~~text
TDIGEST.MERGE destination-key numkeys source-key [source-key ...]
              [COMPRESSION compression] [OVERRIDE]
~~~

Full example:

~~~redis
TDIGEST.CREATE lab:td:node-a COMPRESSION 100
TDIGEST.CREATE lab:td:node-b COMPRESSION 100
TDIGEST.ADD lab:td:node-a 10 20 30 40 50
TDIGEST.ADD lab:td:node-b 15 25 35 45 55

TDIGEST.MERGE lab:td:combined 2 lab:td:node-a lab:td:node-b
# OK

TDIGEST.QUANTILE lab:td:combined 0.5 0.9 0.99
~~~

The resulting sketch represents the **combined distribution of observations**, not the average of the two input percentiles.

### Never Average Two p95 Values!

Suppose:

~~~text
Group A: 1,000 requests, all 10 ms
Group B:   100 requests, all 1,000 ms
~~~

The average of the two groups' p95s is:

\[
(10+1000)/2=505\text{ ms}.
\]

Yet the combined distribution has 1,100 requests, of which **100/1,100 ≈ 9.1%** sit at 1,000 ms. Thus, the combined p95 lies around **1,000 ms** under standard rank definitions, not 505 ms.

**To get cluster-wide p95, merge the distributions/sketches (or raw data)—never average p95s.** Weighting p95 by request count is still generally wrong.

## 18. Merging into an Existing Destination: Without OVERRIDE, It Accumulates

Very easy-to-miss semantics:

- If `destination-key` **does not exist**, `TDIGEST.MERGE` creates a new sketch from the sources.
- If destination **already exists**, `TDIGEST.MERGE` by default **adds** the sources into the destination's existing data.
- To **replace** the entire destination contents with the new merge result, pass `OVERRIDE`.

Example:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b OVERRIDE
# OK
~~~

If a periodic job repeatedly calls:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b
~~~

the second call **re-adds** observations already merged on the first call. This is a severe statistical bug even though every command returns `OK`.

### Rules for Choosing Merge Mode

| Scenario | Approach |
|---|---|
| Creating a fresh result in a non-existent key | `TDIGEST.MERGE dest 2 sourceA sourceB` |
| Recomputing a dashboard from the same buckets on every refresh | `TDIGEST.MERGE dest 2 sourceA sourceB OVERRIDE` |
| Intentionally adding a batch of **never-before-merged** samples | Merging into an existing destination can work, provided idempotency is tracked |
| Merging across sources during event replay | Avoid duplicate merges; track metadata/version or rebuild with `OVERRIDE` |

### COMPRESSION During Merge

If `COMPRESSION` is omitted:

- Destination **absent** or **`OVERRIDE`** passed: compression defaults to the **maximum among sources**.
- Destination **exists** and **without** `OVERRIDE`: the destination's existing compression remains unchanged.

You can specify it explicitly:

~~~redis
TDIGEST.MERGE lab:td:dashboard 2 lab:td:node-a lab:td:node-b COMPRESSION 200 OVERRIDE
~~~

Select output compression based on target accuracy and RAM budget, not purely from whatever source keys happen to exist.

## 19. Merging and Redis Cluster: Keys Must Share a Hash Slot

`TDIGEST.MERGE` is a **multi-key** command. In Redis Cluster, keys must reside in the same hash slot for multi-key commands; otherwise you get `CROSSSLOT`. **Single-key** commands such as `TDIGEST.ADD` or `TDIGEST.QUANTILE` route by that single key's slot.

Cluster-compatible merge key layout:

~~~text
metrics:{api-latency:2026-11-29T10}:node-a
metrics:{api-latency:2026-11-29T10}:node-b
metrics:{api-latency:2026-11-29T10}:combined
~~~

All three keys share the same hash tag:

~~~redis
TDIGEST.MERGE metrics:{api-latency:2026-11-29T10}:combined 2 metrics:{api-latency:2026-11-29T10}:node-a metrics:{api-latency:2026-11-29T10}:node-b OVERRIDE
~~~

**Trade-off:** shared hash tags enable merging yet concentrate that group onto **one shard**. Putting all tenants under one tag creates a hot shard. In distributed setups, consider merging in Java/collectors, using a dedicated aggregator shard, or choosing an external telemetry backend. Never assume a Redis command can merge arbitrarily across two hash slots.

## 20. No Command Exists to Exactly Remove One Observation from a t-digest

A t-digest is built to **add** observations and **estimate distributions**, not act as an addressable row table.

Once you add:

~~~redis
TDIGEST.ADD lab:td:api:latency 100
~~~

there is no corresponding command like:

~~~text
TDIGEST.REMOVE key 100   (not a standard Redis t-digest API)
~~~

to subtract **one exact** 100 ms sample. To fix or remove bad samples:

- Rebuild the digest from retained source events.
- Use bucket architecture to drop an entire flawed window and merge remaining valid buckets.
- Store an editable per-event structure if business rules demand single-item mutation.

"Adding a negative sample to cancel a positive sample" **does not subtract weight**—it adds a negative measurement to the distribution and corrupts statistics.

## 21. TDIGEST.RESET and DEL: Key Lifecycle Differences

To clear all observations inside an **existing** sketch:

~~~redis
TDIGEST.RESET lab:td:api:latency
# OK
~~~

`TDIGEST.RESET` empties and re-initializes the sketch. Never run it if older statistics are still needed for windowed p95 calculations.

To remove the entire Redis key:

~~~redis
DEL lab:td:api:latency
~~~

`DEL` removes the t-digest key completely, affecting retention and recomputation. Afterward, writing new samples to the same key requires a fresh `TDIGEST.CREATE`, since `TDIGEST.ADD` does not auto-create keys.

In real apps, **never** call `RESET` or `DEL` to "retry" after transient errors. To retire time periods, name keys by bucket/time window with intentional expiration policies.

## 22. Designing Time Windows: t-digest Has No Built-In "Last 5 Minutes"

t-digest does not store per-observation timestamps for windowed queries. If an application pushes months of latencies into one digest:

~~~text
metrics:latency:all-time
~~~

`TDIGEST.QUANTILE key 0.95` estimates p95 over **every observation ever added**, not "p95 of the last 5 minutes" regardless of what the dashboard title says.

### Minute Buckets

Design:

~~~text
metrics:latency:2026-11-29T10:00
metrics:latency:2026-11-29T10:01
metrics:latency:2026-11-29T10:02
...
~~~

Each bucket holds measurements for its minute. To compute p95 for the past 5 minutes, merge the **five relevant buckets** into a result digest:

~~~text
T0   T1   T2   T3   T4
 |    |    |    |    |
 +----+----+----+----+--> TDIGEST.MERGE rolling
                                |
                                +--> TDIGEST.QUANTILE rolling 0.95
~~~

### Why Are Buckets Useful?

- You can **drop an old bucket** from the window simply by omitting it from the next merge.
- No need to "remove" individual samples from a t-digest.
- Supports multiple rollups (5-minute/1-hour/1-day) when metadata suffices.
- Easy to attach TTL or purge expired keys per retention.

**Never take the previous merge result and simply add newer buckets on top** for sliding windows; use `OVERRIDE` or a fresh destination per refresh to avoid double-counting.

## 23. Sliding Windows and Time-Boundary Precision

With 1-minute buckets, a query for "last 5 minutes up to the current second" typically has **1-minute boundary granularity**, not exact second precision. For 10:03:42 to 10:08:42, merging five or six 1-minute buckets either includes or omits edge observations.

Options:

| Requirement | Design direction |
|---|---|
| Per-minute dashboard tolerating ~1-minute boundary drift | 1-minute buckets |
| 5-minute SLO needing finer time alignment | Smaller buckets, e.g., 10 seconds; weigh key cost |
| End-of-day reports | Hourly/daily buckets or merge closed buckets |
| Exact quantiles over arbitrary custom ranges | Retain raw data in an appropriate time-series/analytics engine |

Tiny buckets create **many keys** and heavy merge traffic; huge buckets degrade window-aging precision. Balance against traffic, series count (route × method × tenant × status), and RAM budget.

### Late-Arriving Events

If a measurement generated at 10:01 arrives at the collector at 10:04, you can either:

- Write to the 10:01 **event-time** bucket (if not yet expired).
- Write to the 10:04 **ingest-time** bucket and accept that definition.

Both produce different window outputs. Align on one definition with dashboards and lateness policies. Once the 10:01 bucket expires via TTL, define a backfill path or an explicit late-drop policy.

## 24. TTL, Eviction, and Sketch Persistence

TTL applies to **the t-digest key**, not individual observations:

~~~redis
TDIGEST.CREATE lab:td:minute:demo COMPRESSION 100
EXPIRE lab:td:minute:demo 86400
~~~

When the key expires, **the entire sketch** vanishes. Redis does not age out individual samples inside a live digest. Reusing an expired key name requires calling `TDIGEST.CREATE` before `TDIGEST.ADD`.

### Create and Set TTL Are Two Operations

~~~redis
TDIGEST.CREATE lab:td:minute:demo2 COMPRESSION 100
EXPIRE lab:td:minute:demo2 3600
~~~

If a client crashes between the two commands, the key can persist without a TTL. When all buckets must auto-expire, initialize atomically on Redis (suitable transaction/script with error handling), or run a sweeper auditing keys missing TTLs.

### Can Redis Lose Added Data?

`TDIGEST.ADD` returning `OK` confirms the server executed the command, **not** that AOF fsynced, replicas received it, or a backup captured it. On failover, recent samples may be lost depending on persistence/replication settings. For critical stats, keep events in Streams/databases with appropriate retention so digests can be rebuilt.

Eviction can also drop keys before TTL under memory pressure. For metrics systems, detect missing buckets rather than assuming "missing digest means zero requests."

## 25. Java Client: Example with Jedis t-digest APIs

Redis documents **Jedis** support for t-digest commands via methods like `tdigestCreate`, `tdigestAdd`, `tdigestQuantile`, and `tdigestMerge`. The example below uses common Java client syntax in versions supporting Probabilistic Data Types:

~~~java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisTDigestLatencyDemo {
    public static void main(String[] args) {
        String a = "lab:td:java:instance-a";
        String b = "lab:td:java:instance-b";
        String combined = "lab:td:java:combined";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Lab only: create fresh keys or clean up
            // keys owned by this exercise before running.
            jedis.del(a, b, combined);

            jedis.tdigestCreate(a);
            jedis.tdigestCreate(b);

            jedis.tdigestAdd(a, 11.0, 12.0, 13.0, 35.0, 120.0);
            jedis.tdigestAdd(b, 10.0, 15.0, 18.0, 20.0, 90.0);

            List<Double> p = jedis.tdigestQuantile(a, 0.50, 0.95, 0.99);
            System.out.println("Instance A p50/p95/p99 ~= " + p);

            jedis.tdigestMerge(combined, a, b);
            System.out.println("Combined p95 ~= " +
                jedis.tdigestQuantile(combined, 0.95));

            // Do not repeat tdigestMerge(combined, a, b) unless
            // you intentionally want to re-add all source weights!
        }
    }
}
~~~

**Run prerequisites:** Redis supports `TDIGEST.*`, Jedis dependency includes t-digest methods, and network/ACL allow access. If client APIs vary across versions, check your dependency's Javadoc. Never hardcode credentials in production source; use externalized config, ACL/TLS, and secret management.

This demo uses `Jedis` to avoid implementing binary protocols manually per command. Apps using Lettuce can leverage a t-digest extension or **custom command dispatch**; avoid mixing two clients in production when one suffices.

### About Repeated Merges

Here, `combined` is freshly created on the first merge. Running the exact same merge a second time onto an **existing destination** without `OVERRIDE` adds observations from `a` and `b` all over again. For dashboard refresh jobs, issue `TDIGEST.MERGE ... OVERRIDE` via a supporting client or build into a fresh key and swap/rename in a controlled step.

## 26. Java: Guardrailed Latency Instrumentation

Never feed arbitrary request numbers into latency tracking without validation. Below is pseudocode showing a collector's flow:

~~~java
void recordLatency(String route, long durationNanos, Instant eventTime) {
    // route must come from a stable allowlist/route template,
    // never raw paths holding user/order IDs that explode keyspace.
    String routeKey = normalizeRouteTemplate(route);
    double millis = durationNanos / 1_000_000.0;

    if (!Double.isFinite(millis) || millis < 0 || millis > 300_000) {
        recordInvalidSample();
        return;
    }

    String bucket = eventTime.truncatedTo(ChronoUnit.MINUTES).toString();
    String key = "metrics:latency:" + routeKey + ":" + bucket;

    ensureDigestInitializedWithTtl(key); // handles concurrency, ACL, errors, TTL
    tdigestAdd(key, millis);              // TDIGEST.ADD
}
~~~

This is **pseudocode**: `normalizeRouteTemplate`, `ensureDigestInitializedWithTtl`, and `tdigestAdd` are application-level helpers to implement, not built-in Jedis/Lettuce methods.

### Avoiding Cardinality Explosion

Never key by raw URLs:

~~~text
metrics:latency:/orders/1001
metrics:latency:/orders/1002
metrics:latency:/orders/1003
~~~

Use **route templates** instead:

~~~text
metrics:latency:/orders/{id}
~~~

Combining route, tenant, status code, HTTP method, data center, and time multiplies key counts by the **product of all dimensions**. Because every digest incurs memory and metadata overhead, key explosion is often a larger operational risk than per-key sample volume.

## 27. Concurrent Sketch Initialization: Two Workers Calling CREATE Simultaneously

In multi-instance Java systems, two workers can receive the first sample of a bucket at the same time:

~~~text
Worker A: checks EXISTS bucket = 0
Worker B: checks EXISTS bucket = 0
Worker A: TDIGEST.CREATE bucket
Worker B: TDIGEST.CREATE bucket -> key already exists
~~~

Separate `EXISTS` followed by `CREATE` is not atomic. Never treat Worker B's "key already exists" error as a reason to delete Worker A's key.

Design options:

1. A **single collector** owns bucket creation per series partition.
2. Use conditional initialization via suitable transactions/scripts with type checks and race handling.
3. Intentionally tolerate **already exists** errors, verify the key is a valid t-digest matching schema, and proceed to `ADD`.
4. Pre-create buckets on schedule, guaranteeing TTL and ownership before ingest starts.

Never run `DEL bucket` to "retry CREATE" on a race: you risk wiping observations another worker just wrote.

## 28. Connecting t-digest with Redis Streams and Event Processing

Java services can write latency events into a Stream while a collector consumes them to update digests:

~~~text
Java service
    |
    | XADD metrics:latency:events * route ... durationMs ...
    v
Redis Stream (bounded retention)
    |
    | XREADGROUP / consumer group
    v
Metrics collector
    |
    | TDIGEST.ADD bucket <durationMs>
    v
t-digest bucket -> TDIGEST.MERGE -> p95/p99 dashboard
~~~

This architecture helps **rebuild** sketches and decouples telemetry ingestion from main request threads. Yet there is an important caveat:

~~~text
collector: TDIGEST.ADD succeeds
collector: crashes before XACK
consumer group: redelivers event
new collector: TDIGEST.ADD adds the same sample again
~~~

Every command succeeded, yet the digest **double-counted** an observation. `TDIGEST.ADD` has no event-ID deduplication. Evaluate:

- Dedicating a single consumer per time/shard partition.
- Event-ID deduplication/idempotency with bounded retention.
- Combining digest updates and ack tracking atomically **when residing on the same Redis node/slot and designed compatibly**.
- Rebuilding sketches from the event source upon drift.
- Accepting best-effort telemetry when exactly-once cost outweighs monitoring value.

Never claim **exactly-once** just because `XREADGROUP` and `TDIGEST.ADD` are both Redis commands. They address separate application steps.

## 29. Exact Counters and t-digest Complement Each Other

A production metrics suite can maintain both side by side:

~~~text
requests_total                    -> Exact counter per write convention
requests_errors_total             -> Error counter
latency_sum_ms                    -> Total latency
latency_tdigest                   -> Estimated distribution
latency_max_ms                    -> Max value
~~~

With complete ingestion, you get mean via `sum/count` and quantiles via digest. Note that if updates happen in **separate commands**, counters and digests can drift slightly across failures or failovers. Align retry/idempotency contracts and tolerate telemetry noise accordingly.

### Fixed-Threshold SLOs

Suppose an SLO states "99% of requests under 200 ms." Alongside estimated p99, keep two counters:

~~~text
requests_total
requests_at_or_below_200ms
~~~

The ratio `good / total` counts cleanly against the threshold without `TDIGEST.CDF`'s half-tie convention at the boundary. This often works better for hard threshold SLOs, while t-digest reveals the full distribution shape and ad-hoc percentiles.

## 30. Complexity, Memory, and Server Impact

t-digest is far more compact than storing millions of raw observations for percentile tracking, yet **not free**:

| Operation | Resource notes |
|---|---|
| `TDIGEST.CREATE` | Allocates initial structure based on compression |
| `TDIGEST.ADD` | Processes incoming samples and updates/merges centroids |
| `TDIGEST.QUANTILE` | Reads summary data to estimate requested quantiles |
| `TDIGEST.CDF` | Estimates cumulative fractions from summary |
| `TDIGEST.MERGE` | Reads and merges multiple sketches; can be CPU/memory heavy |
| `TDIGEST.INFO` | Returns compression, sample, and memory metadata |
| `TDIGEST.RESET` | Clears all observations in the key |

Per Redis docs, `TDIGEST.ADD` cost scales with **number of samples passed in the command**, while `MERGE` scales with centroid and source counts. Never assume "passing a million values to one ADD is O(1)" or "merging thousands of keys is free."

### Production Monitoring

~~~redis
TDIGEST.INFO metrics:latency:some-bucket
MEMORY USAGE metrics:latency:some-bucket
INFO memory
INFO stats
SLOWLOG GET 10
~~~

Note `MEMORY USAGE` measures **key** memory allocation as Redis reports it, while `TDIGEST.INFO` reflects internal sketch stats. `SLOWLOG` tracks server-side command execution time above threshold, excluding network and Java-side latency.

Never run `KEYS metrics:*` routinely on instances with large keyspaces. For diagnostics, iterate via `SCAN` keeping in mind SCAN does not give an atomic point-in-time snapshot.

## 31. Input Data Quality: Wrong Units, NaN, and Outliers

Bad measurements skew an entire window's sketch. Common faults:

| Mistake | Example | Consequence |
|---|---|---|
| Wrong unit | Sending `5_000_000` nanoseconds as 5,000,000 ms | Tail skyrockets falsely |
| Invalid negatives | HTTP latency = `-3` | Semantically invalid data |
| NaN/Infinity | Division-by-zero metric bug | Redis may reject or cause parse issues |
| Heavy rounding ties | Latencies rounded to `100` ms | CDF at 100 ms impacted by half-tie rule |
| Clock/time mismatch | Old events land in fresh buckets | Skewed window percentiles |
| Duplicate events | Retried `TDIGEST.ADD` of same sample | Inflates sample weight |
| Missing samples | Collector network outage without backfill | Biased distribution |

Latencies normally require `duration >= 0`, consistent units, and sanity bounds. Still, **never arbitrarily drop extreme outliers** just to make p99 look pretty: 30-second requests might be the very outage you need to catch. If clamping is required, set explicit rules, count clamped samples, and retain diagnostic sources.

### Splitting by Status

If an API fails with HTTP 500 in 10 ms while successful requests take 100 ms, decide whether p95 covers **all requests** or only **successful requests**. Two dashboards can both be correct under different definitions yet be incomparable. Series names, labels, and SLO docs must state scope explicitly.

## 32. One System-Wide Digest Can Hide Per-Tenant Problems

Suppose:

~~~text
tenant A: 1,000,000 requests, p95 ~ 20 ms
tenant B:     1,000 requests, p95 ~ 900 ms
~~~

Global p95 stays near Group A because A dominates sample volume, masking severe pain for Tenant B. When tenant isolation matters, keep digests **per meaningful group** or supplementary metrics.

Do not partition infinitely by individual user/session: sketch count explodes across label combinations and risks exhausting Redis RAM. Instead:

- Pick low/bounded-cardinality labels.
- Enforce quotas on time buckets and series counts.
- Isolate key tenants or managed cohorts.
- Consider specialized telemetry systems when dimensions and series grow huge.

### Privacy and Personal Data

t-digest does not retain raw event payloads, yet a sketch for a group with **very few samples** can still leak approximate values of an individual or single request. Never treat sketches as proven anonymization; apply ACLs, retention, minimum aggregation thresholds, and dashboard permissions matching data sensitivity.

## 33. When Not to Use t-digest?

Unsuitable when requirements demand:

1. **Exact percentiles** with zero error for settlement, audits, or sample-level verification.
2. **Deleting/editing individual observations** after ingestion.
3. **Retrieving original events** and associated metadata per value.
4. **Millisecond-exact arbitrary window quantiles** without raw data or ultra-fine buckets.
5. **Tiny datasets** where storing and sorting directly is simpler.
6. **Counting distinct IDs**, checking membership, or ranking popular items.
7. **Strict exactly-once** guarantees when the ingestion pipeline lacks deduplication/retry safety.

In those cases, consider Sorted Sets for moderate exact-rank sets, Streams/databases/time-series for raw events, fixed-bucket histograms, or a dedicated analytics platform.

## 34. Case Study: 5-Minute Rolling API p95/p99

Requirements:

~~~text
Service: checkout-api
Endpoint: POST /checkout
Units: milliseconds
Window: 5 minutes
Metrics: p50, p95, p99, sample count
Update frequency: every minute
Retention buckets: 2 hours
~~~

### Proposed Design

1. Every Java instance measures latency using a monotonic clock (`System.nanoTime()`) converted to ms.
2. Routes normalize to templates like `POST:/checkout`, avoiding per-order-ID keys.
3. Collectors select the minute bucket from the defined event timestamp.
4. Each bucket owns a digest created with benchmarked compression, e.g., `100`.
5. `TDIGEST.ADD` inserts validated values into the bucket.
6. Every minute, the dashboard merges the five needed buckets using `OVERRIDE` into a dedicated window destination.
7. Query `TDIGEST.QUANTILE dest 0.5 0.95 0.99` and `TDIGEST.INFO dest`.
8. Display results alongside sample count, window bounds, data source, and calculation timestamp.
9. Buckets expire after retention; merged destinations carry shorter TTLs than source buckets.

### Diagram

~~~mermaid
flowchart LR
    A["Java API instance 1"] --> C["Collector / event stream"]
    B["Java API instance 2"] --> C
    C --> D["Digest bucket minute T-4"]
    C --> E["Digest bucket minute T-3"]
    C --> F["Digest bucket minute T-2"]
    C --> G["Digest bucket minute T-1"]
    C --> H["Digest bucket minute T"]
    D --> I["TDIGEST.MERGE OVERRIDE"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["TDIGEST.QUANTILE 0.5 0.95 0.99"]
    J --> K["Dashboard + count + timestamp"]
~~~

### Risks and Mitigations

| Risk | Control |
|---|---|
| Missing bucket | Safe initialization; distinguish missing key from zero samples |
| Merge job reruns | Use `OVERRIDE` to prevent double-counting |
| Bucket TTL expires too early | Keep retention longer than max expected data lag |
| One instance emits microseconds | Validate units and schema at ingestion |
| Too few samples for p99 | Show sample count and low-sample warnings |
| Cluster cross-slot merge | Plan hash tags or merge in collector layer |
| Reader replays duplicate events | Idempotency/dedup or rebuild from event source |
| Primary/replica Redis failure | Appropriate backups/persistence and recovery path |

## 35. Exercise A — Creating a Sketch and Loading Samples

On a t-digest-enabled lab Redis:

~~~redis
TDIGEST.CREATE lab:td:exercise:a COMPRESSION 100
TDIGEST.ADD lab:td:exercise:a 10 20 30 40 50 60 70 80 90 100
TDIGEST.INFO lab:td:exercise:a
~~~

**Question:** what is the observation count? **Expected:** 10 samples loaded. Never infer "10 samples means 10 bytes"; memory depends on internal structures and compression.

**Controlled failure test:** run `TDIGEST.ADD lab:td:exercise:missing 42` before `CREATE`. Observe the error message; explain why pipelines must manage sketch initialization.

## 36. Exercise B — QUANTILE and Passing Percentages

Keep Exercise A's sketch:

~~~redis
TDIGEST.QUANTILE lab:td:exercise:a 0.5 0.9 0.95 0.99
~~~

**Question:** how many replies are returned? Why not pass `50 90 95 99`?

**Expected:** four estimated values, one per quantile. Redis expects fractions in `0..1`. Do not demand every value match a strict nearest-rank calculation on 10 samples.

## 37. Exercise C — CDF and Duplicate Values

~~~redis
TDIGEST.CREATE lab:td:exercise:c
TDIGEST.ADD lab:td:exercise:c 10 10 10 20
TDIGEST.CDF lab:td:exercise:c 10 15 20
~~~

**Question:** why must CDF at 10 not be interpreted simply as "3/4 of samples `<= 10`"?

**Answer:** Redis's CDF definition combines observations strictly below the threshold plus **half** of observations equal to the threshold. Returned values remain sketch approximations; distinguish this from exact `<=` counting.

## 38. Exercise D — MIN, MAX, and Trimmed Mean

~~~redis
TDIGEST.CREATE lab:td:exercise:d
TDIGEST.ADD lab:td:exercise:d 10 11 12 13 14 1000
TDIGEST.MIN lab:td:exercise:d
TDIGEST.MAX lab:td:exercise:d
TDIGEST.TRIMMED_MEAN lab:td:exercise:d 0.1 0.9
~~~

**Expected:** `MIN` is 10, `MAX` is 1000, while trimmed mean estimates the region between p10 and p90. Discuss why trimmed mean is not the arithmetic mean of all 6 samples.

## 39. Exercise E — Merge and Double-Counting Risk

~~~redis
TDIGEST.CREATE lab:td:exercise:e:a
TDIGEST.CREATE lab:td:exercise:e:b
TDIGEST.ADD lab:td:exercise:e:a 1 2 3 4 5
TDIGEST.ADD lab:td:exercise:e:b 6 7 8 9 10

TDIGEST.MERGE lab:td:exercise:e:merged 2 lab:td:exercise:e:a lab:td:exercise:e:b
TDIGEST.INFO lab:td:exercise:e:merged

TDIGEST.MERGE lab:td:exercise:e:merged 2 lab:td:exercise:e:a lab:td:exercise:e:b OVERRIDE
TDIGEST.INFO lab:td:exercise:e:merged
~~~

**Expected:** both the initial merge and the `OVERRIDE` merge represent 10 total observations. Running the merge **without `OVERRIDE`** again would inflate destination observations because sources are re-added.

**Explanation:** when refreshing a materialized digest from the same sources, `OVERRIDE` means "recompute and replace" instead of "accumulate."

## 40. Exercise F — Comparing Compression

Create three sketches:

~~~redis
TDIGEST.CREATE lab:td:exercise:f:50 COMPRESSION 50
TDIGEST.CREATE lab:td:exercise:f:100 COMPRESSION 100
TDIGEST.CREATE lab:td:exercise:f:500 COMPRESSION 500
~~~

Load **the same large sample set** (e.g., generated by your own benchmark script) into all three, then run:

~~~redis
TDIGEST.QUANTILE lab:td:exercise:f:50 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:exercise:f:100 0.5 0.95 0.99
TDIGEST.QUANTILE lab:td:exercise:f:500 0.5 0.95 0.99
TDIGEST.INFO lab:td:exercise:f:50
TDIGEST.INFO lab:td:exercise:f:500
~~~

**Task:** compare estimates, memory, and update cost. Avoid assuming higher is always better under all conditions; pick based on tolerable error and resource budget.

## 41. Exercise G — Designing Windows with Buckets

Given three minute buckets:

~~~text
10:00 -> latency 10 10 20
10:01 -> latency 20 30 40
10:02 -> latency 50 60 70
~~~

Write the command sequence to:

1. Create one digest per minute.
2. Add samples to the right buckets.
3. Merge all three into `lab:td:window:3min`.
4. Query p50/p95 of the window.
5. When advancing to window 10:01..10:03, how do you drop bucket 10:00 without `TDIGEST.REMOVE`?

**Idea answer:** create bucket 10:03 and rerun `TDIGEST.MERGE` over 10:01, 10:02, and 10:03 into the destination with `OVERRIDE`. Never merge onto the old window digest cumulatively, because 10:00's samples remain inside and would be double-counted.

## 42. Exercise H — SLOs and Exact Counting

A service handles 1,000 requests, of which 980 have latency `<= 200 ms` and 20 are slower.

**Questions:**

1. What is the exact SLO attainment rate?
2. Should you rely solely on `TDIGEST.CDF key 200` to report the exact number of requests `<= 200`?
3. If all 980 requests took exactly 200 ms, how does threshold-equality handling affect results?

**Answer:** exact attainment is `980/1000 = 98%`. CDF is approximate and applies the half-tie rule for values equal to the threshold; a separate counter for threshold-passing requests is better when an SLO demands exact classification.

## 43. Exercise I — Never Average Two Group p95s

~~~text
Group A: 1,000 requests at 10 ms
Group B: 100 requests at 1,000 ms
~~~

**Question:** can you take `(p95_A + p95_B) / 2`? Does weighting by request count guarantee correctness?

**Answer:** no; percentiles are **not linear** like sums/averages. Merge the two distributions/sketches or compute over raw samples. The 100 slow requests represent ~9.1% of the total, so combined p95 sits in the slow group, nowhere near 505 ms.

## 44. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "`TDIGEST.QUANTILE` takes 95 for p95." | Pass `0.95`, because quantiles are fractions in `0..1`. |
| "`TDIGEST.ADD` auto-creates keys if missing." | Must call `TDIGEST.CREATE` before `ADD`. |
| "`TDIGEST.ADD` deduplicates values like Set." | Every added value is an observation, even duplicates. |
| "p99 is the average of the slowest 1% of requests." | p99 is a **quantile**, not an average of a slice. |
| "Sketch p95 is always 100% exact." | t-digest gives an **estimate**; accuracy depends on data and config. |
| "CDF(x) counts exact samples `<= x`." | CDF estimates a fraction applying **half weight** to values equal to x. |
| "CDF and QUANTILE are exact inverses." | Approximation, ties, and quantile rules cause slight differences. |
| "Compression 100 guarantees error under 1%." | Compression is not directly an error percentage; measure empirically. |
| "Higher compression is free." | Increases RAM and compute cost. |
| "Merge p95 by averaging host p95s." | Must merge **sketches/distributions**, never average percentiles. |
| "`MERGE` into an existing destination overwrites data." | Accumulates by default; pass `OVERRIDE` to replace. |
| "Re-running `MERGE` over the same sources is idempotent." | Without `OVERRIDE`, observations are double-counted. |
| "t-digest expires samples automatically after 5 minutes." | No per-sample expiry; design buckets/windows/retention. |
| "`RESET` deletes one bad sample." | `RESET` wipes **all observations** in the sketch. |
| "The sketch retains enough detail to find a specific request." | Cannot reconstruct original events from summaries. |
| "One digest in Cluster spreads across all shards." | One key lives on one slot/node; multi-key merges obey slot rules. |
| "`XREADGROUP` + `ADD` guarantees exactly-once." | Retries can double-add without idempotency/coordination. |
| "Tiny sample counts still yield reliable p99." | Check sample count and percentile uncertainty. |
| "`TDIGEST.MIN/MAX` are estimates like p99." | Redis tracks **exact min/max** of samples in the sketch. |
| "Redis returning OK means data is durable across replicas." | Command success differs from fsync/replication/failover guarantees. |

## 45. Checklist for Safe t-digest Deployment

- [ ] Confirmed Redis supports `TDIGEST.*` in the target environment?
- [ ] Each digest measures **one metric and one consistent unit**?
- [ ] Reporting quantiles (p50/p95/p99) vs. a fixed SLO threshold?
- [ ] Passing quantiles like `0.95` instead of `95`?
- [ ] Understood CDF's half-tie rule for values equal to the threshold?
- [ ] Validating NaN/Infinity, negatives, outliers, and input units?
- [ ] Tracking sample counts and alerting on low-sample windows?
- [ ] Benchmarked compression for accuracy, memory, and latency?
- [ ] Bounded key cardinality across route/tenant/status/time?
- [ ] Creating keys cleanly before `ADD`, without using `DELETE` to resolve `CREATE` races?
- [ ] Configured bucket TTLs and handling expired/evicted sketches?
- [ ] Defined event time vs. ingest time, resolution, and late events for windows?
- [ ] Using `OVERRIDE` on `MERGE` when refreshing from identical sources?
- [ ] Distinguished cluster-wide quantiles from averaged per-host percentiles?
- [ ] Planned hash slots or external aggregators for multi-key `MERGE` on Redis Cluster?
- [ ] Handled duplicates, checkpoints, and idempotency during event replay?
- [ ] Prepared backfill from source data when rebuilding/fixing digests?
- [ ] Verified persistence/replication/backup match critical analytics needs?
- [ ] Dashboard displays window, sample count, calculation time, and approximate status?
- [ ] Enforced ACL/TLS and evaluated small-cohort data disclosure risks?
- [ ] Compared t-digest against histograms, Sorted Sets, raw events, and dedicated telemetry backends?

## 46. Summary

**t-digest** is a specialized Redis data structure for **estimating quantiles of numeric streams** without storing and sorting every observation. `TDIGEST.CREATE` initializes a sketch, `TDIGEST.ADD` ingests samples, `TDIGEST.QUANTILE` estimates p50/p95/p99, and `TDIGEST.CDF` estimates the fraction below a threshold using **half weight for values equal to the threshold**. `TDIGEST.INFO`, `MIN`, `MAX`, and `TRIMMED_MEAN` expose additional distribution insights.

For multi-instance Java systems, `TDIGEST.MERGE` builds cluster-wide statistics from distributed sketches. Remember that **merging into an existing destination accumulates by default**, so refresh jobs reading the same sources need `OVERRIDE` or a fresh key to prevent double-counting. t-digest neither deletes single samples nor provides automatic rolling windows; to track 5-minute p95, maintain **time buckets with retention**, merge active buckets periodically, and manage TTLs.

t-digest excels for observability, latency analysis, and approximate distribution analytics on high-volume streams. Deploy safely by combining **unit validation, cardinality caps, sample counting, error benchmarking, retry/idempotency handling, Redis Cluster awareness, replication/persistence, and replayable event sources**. Whenever exact percentiles or per-sample traceability are required, choose a storage model capable of retaining and processing raw data instead of expecting sketches to replace full history.

## References

- [Redis — t-digest overview](https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/) — structural characteristics, quantiles, CDF, rank, and merge.
- [Redis — TDIGEST.CREATE](https://redis.io/docs/latest/commands/tdigest.create/) — initialization, compression parameter, and memory considerations.
- [Redis — TDIGEST.ADD](https://redis.io/docs/latest/commands/tdigest.add/) — ingesting numeric observations into an existing sketch.
- [Redis — TDIGEST.QUANTILE](https://redis.io/docs/latest/commands/tdigest.quantile/) — estimating values at target quantiles.
- [Redis — TDIGEST.CDF](https://redis.io/docs/latest/commands/tdigest.cdf/) — estimating cumulative fraction at a threshold.
- [Redis — TDIGEST.MERGE](https://redis.io/docs/latest/commands/tdigest.merge/) — merging sketches and OVERRIDE semantics.
- [Redis — TDIGEST.INFO](https://redis.io/docs/latest/commands/tdigest.info/) — compression, observations, and memory.
- [Redis — Probabilistic data types with Jedis](https://redis.io/docs/latest/develop/clients/jedis/prob/) — using t-digest with the Java client.
