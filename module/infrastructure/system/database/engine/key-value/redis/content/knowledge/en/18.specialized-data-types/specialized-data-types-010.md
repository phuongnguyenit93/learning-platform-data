# Error–Space Trade-Offs and Choosing the Right Structure in Redis

## 1. The Problem: Not Every Question Needs Absolute Exactness

A Java learning platform serves millions of visits. The product needs to answer diverse questions:

- How many **unique learners** visited today?
- Might a document **already have been viewed**, or is it definitely absent from the recorded set?
- Which search keywords **appear most often** in the query stream?
- **Exactly how many times** did User A visit Lesson X?
- What is the recent **p95/p99 API latency**?
- Have inventory, payment, or access permissions met conditions **or not**?

These questions tolerate very different levels of error. Redis provides both **exact** structures (String counters, Set, Hash, Sorted Set, Streams) and **probabilistic/approximate** structures such as HyperLogLog, Bloom filter, Cuckoo filter, Count-Min Sketch, Top-K, and t-digest.

A space-saving structure can answer statistical questions brilliantly, yet **must never serve as the sole decision authority** when the application guarantees user permissions, prevents double-granting rewards, or deducts money accurately.

This lesson belongs to the **Specialized Data Types** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module: understanding Redis as a key–value system with String, Hash, Set, Sorted Set, Streams, TTL, and persistence; practicing key design, caching, transactions, replication, clustering, Java clients, and performance diagnostics.

### Learning Objectives

After this lesson, you can:

1. Distinguish **exact results**, **cardinality estimates**, **false positives/false negatives**, **frequency estimates**, **heavy hitters**, and **quantile estimates**.
2. Compute preliminary byte costs for Bloom filters, HyperLogLog, and Count-Min Sketch.
3. Understand trade-offs across HyperLogLog, Bloom, Cuckoo, CMS, Top-K, t-digest, Set, Sorted Set, and String counters.
4. Choose data structures from a **business error contract**, not just RAM size.
5. Separate Redis core commands from commands depending on Redis Bloom/Query Engine capabilities per version/distribution.
6. Design a Java pipeline pairing **probabilistic filters** with **authoritative data sources** so false positives never become business bugs.
7. Set benchmark criteria for recall, false-positive rate, relative/absolute error, memory, p95/p99, TTL, and recoverability.

## 2. "Error" Must Be Broken Down into Specific Forms

There is no single universal `accuracy=99%` parameter shared across all structures.

| Question | Exact quantity to know | Error type to control |
|---|---|---|
| Counting unique users | `|unique(userId)|` | **Cardinality estimate** error |
| "Does ID belong to the set?" | Exact true/false | **False positives**, possible **false negatives** from operational/usage bugs |
| "How many hits for ID?" | Occurrence count | **Frequency estimate** error |
| "Top 10 highest-hit IDs?" | True heavy-hitters list | **Missed heavy hitters**, wrong top-K composition |
| "What is p99 latency?" | Value at 0.99 quantile | **Quantile/value** error depending on distribution |
| "Authorized to grant access?" | Exact business decision | False positives/negatives **must never rely on approximate filters** |

### 2.1. False Positives and False Negatives

Suppose a filter answers "might belong to the set":

| Reality | Filter reports "yes" | Filter reports "no" |
|---|---|---|
| Item was actually added | True positive | False negative |
| Item was never added | **False positive** | True negative |

In a standard Bloom filter, properly built and operated without losing state or clearing bits, **there are no false negatives for items successfully added**. False positives still occur: an unadded item may report "yes."

**Crucially:** that claim applies strictly to **the set written into the filter**. If the database has user X while the Bloom update event was dropped, Redis reports "no" even though the database actually contains X. That is an **index synchronization bug**, not a theoretical limit of Bloom filters. Real systems must control both layers of error.

### 2.2. Absolute, Relative, and Probabilistic Error

If true count is 100,000 and estimate is 101,000:

\[
\text{absoluteError}=|101000-100000|=1000
\]

\[
\text{relativeError}=\frac{1000}{100000}=1\%
\]

A structure having a **standard error** of 0.81% does not mean every estimate stays within ±0.81%. Standard error describes the dispersion of estimates under algorithmic assumptions; it is **not a 100%-guaranteed hard absolute error bound**.

With Count-Min Sketch, a parameter like `error=0.001` ties to total frequency `N`, **not** ensuring every item is counted within ±0.1% of that single item's count.

### 2.3. Memory Is More Than Raw Payload

Redis memory for a key comprises:

```text
Structure payload
  + Redis key/object metadata
  + internal arrays / counters / fingerprints
  + allocator overhead / fragmentation
  + secondary indexes, if any
  + system-level replication / client / persistence buffers
```

A theoretical bit formula is only a **starting estimate**, never a substitute for `MEMORY USAGE`, `INFO memory`, and workload benchmarks.

## 3. Redis Set: Exact Baseline for Membership and Unique Count

Before reaching for probabilistic structures, know what exact structures deliver:

```bash
redis-cli SADD lab:spec:users alice bob carol alice
redis-cli SCARD lab:spec:users
redis-cli SISMEMBER lab:spec:users alice
redis-cli SISMEMBER lab:spec:users dave
redis-cli SREM lab:spec:users bob
```

Meaning:

- `SADD` stores unique members; re-adding `alice` creates no duplicate.
- `SCARD` returns **exact** member count at query time.
- `SISMEMBER` tests **exact** membership per Redis state.
- `SREM` deletes an exact member.
- `SMEMBERS` lists IDs, though **avoid calling it on huge Sets** when only a count is needed.

In return, Set memory scales with member count and member length (plus metadata). With millions of UUID/string IDs, storing every ID verbatim costs far more than a compact sketch.

| Requirement | Redis Set |
|---|---|
| Exact unique count | Yes |
| Exact membership check | Yes |
| Enumerate IDs | Yes; avoid oversized responses |
| Delete one ID | Yes |
| Nearly constant memory as uniques grow | No |
| Algorithmic approximation error | None |

**Remember:** Redis Set is exact relative to state **currently in Redis**, yet still remains subject to TTL, eviction, persistence, failover, or sync bugs with external sources.

## 4. HyperLogLog: Counting Distinct Elements with Minimal RAM

HyperLogLog (HLL) answers: **"Roughly how many distinct values have been seen?"**, without returning the list of seen IDs.

Redis core commands:

```text
PFADD key element [element ...]
PFCOUNT key [key ...]
PFMERGE destkey sourcekey [sourcekey ...]
```

Example:

```bash
redis-cli PFADD lab:spec:hll:today alice bob carol alice
redis-cli PFCOUNT lab:spec:hll:today
redis-cli PFADD lab:spec:hll:today dave
redis-cli PFCOUNT lab:spec:hll:today
```

On tiny datasets, Redis often returns the exact unique count; **never use that tiny demo to conclude HLL is always exact**. HLL is an estimation algorithm.

### 4.1. Error and Memory

Per Redis documentation, HLL features:

- **Standard error around 0.81%** for cardinality estimates.
- Maximum size roughly **12 KiB** for dense HLL representation; small sets use an even smaller sparse representation.
- Memory remains **nearly constant regardless of how many distinct users are added**, unlike Set.

Intuitive scale at true cardinality `100000`:

\[
0.0081\times100000\approx810
\]

This is a **reference standard-deviation scale**, not a promise that every result stays inside `[99190,100810]`. On a marketing dashboard, differing by a few hundred at 100,000 uniques is acceptable; when awarding prizes to strictly the first 100,000 users, HLL cannot determine eligibility.

### 4.2. `PFADD` Does Not Reliably Report a "New ID"

`PFADD` returns `1` if the HLL internal registers changed and `0` if unchanged. It is **not** a reliable check for `item never seen before`. A brand-new item might not alter existing registers, and HLL offers no exact per-member lookup.

**Mistake to avoid:**

```text
if PFADD(hll, userId) == 1:
    issueOneTimeReward(userId)   // WRONG: HLL is not exact deduplication.
```

To award perks strictly once, use a database unique constraint, idempotency ledger, or Redis Set/`SADD` under appropriate durability guarantees.

### 4.3. Union Cardinality

```bash
redis-cli PFADD lab:spec:hll:mon alice bob carol
redis-cli PFADD lab:spec:hll:tue bob dave erin
redis-cli PFCOUNT lab:spec:hll:mon lab:spec:hll:tue
redis-cli PFMERGE lab:spec:hll:two-days lab:spec:hll:mon lab:spec:hll:tue
redis-cli PFCOUNT lab:spec:hll:two-days
```

Union counting avoids double-counting overlaps (`bob` visited both days). However, in Redis Cluster, **multi-key** operations must satisfy same-slot rules or use suitable aggregation.

Note a single-key `PFCOUNT` can update a cached cardinality field inside the HLL representation, so never assume it is **strictly byte-level read-only**. With replication/ACL/cluster, check exact Redis and client behavior.

### 4.4. What HLL Cannot Do

- Cannot store a user list for audit export.
- Cannot answer true/false `SISMEMBER` for an ID.
- Cannot remove a single user from an HLL via standard commands.
- Cannot report a single user's visit frequency.
- Unsuitable as an authority for access control or exact financial rewards.

An HLL can be **rebuilt** from the primary source if erroneous events must be purged, erasure requests fulfilled, or dates/partitions adjusted. Key by time windows like `hll:unique:2026-11-29` to manage lifecycle rather than accumulating endlessly into one eternal HLL.

## 5. Bloom Filter: Probabilistic Membership and Sizing Formulas

A Bloom filter answers: **"Was an item definitely never added, or might it have been added?"**. It uses a bit array and multiple hash functions to mark items.

Principle:

```text
            Item "alice"
                 |
       hash1, hash2, ..., hashk
         |       |         |
         v       v         v
bits:   0 1 0 1 1 0 ... 1 0 1
         ^   ^           ^

On check:
- Even one target bit = 0   -> DEFINITELY NOT added.
- All target bits = 1       -> MIGHT have been added.
```

Standard Bloom filters **do not support exact single-item deletion**: clearing an item's bits can erase another item's trace because items share bits.

### 5.1. Redis Bloom Commands

These commands require Redis with Bloom module/capability:

```bash
redis-cli BF.RESERVE lab:spec:bloom 0.01 10000
redis-cli BF.ADD lab:spec:bloom alice
redis-cli BF.ADD lab:spec:bloom bob
redis-cli BF.EXISTS lab:spec:bloom alice
redis-cli BF.EXISTS lab:spec:bloom unknown
redis-cli BF.INFO lab:spec:bloom
```

Meaning:

- `BF.RESERVE key error_rate capacity` creates a filter with target false-positive rate and expected item count.
- `BF.ADD` marks an item; its return value is not exact proof the item was absent beforehand.
- `BF.EXISTS` returns `0` for **definitely absent from a properly built filter**; `1` means **may exist**.
- `BF.INFO` reports filter stats, byte size, and recognized item counts per version capability.

If the filter key already exists, calling `BF.RESERVE` again errors; reserve during migration/configuration setup, **not** on every request.

### 5.2. Memory and Hash-Function Sizing Formulas

Given:

- `n`: expected number of items to add.
- `p`: target false-positive probability.
- `m`: required bits.
- `k`: number of hash functions.

Optimal estimates:

\[
m \approx -\frac{n\ln p}{(\ln2)^2}
\]

\[
k \approx \frac{m}{n}\ln2
\]

Redis docs list reference levels:

| Target FPR | Approx. bits/item | Approx. hash functions | Raw memory for 1,000,000 items |
|---|---:|---:|---:|
| 1% = `0.01` | 9.585 | 7 | ~1.20 MB |
| 0.1% = `0.001` | 14.378 | 10 | ~1.80 MB |
| 0.01% = `0.0001` | 19.170 | 14 | ~2.40 MB |

These are **theoretical figures for a properly sized filter**, excluding Redis objects, subfilters, fragmentation, or buffers. Exceeding capacity or scaling subfilters raises latency and memory cost.

### 5.3. FPR Does Not Mean "1% of Added Items Are Missed"

With `p=0.01` and one million queries for IDs **not present in the recorded set**, false positives are **expected around 10,000** under well-behaved hashes/workloads. Queries for successfully added items do not spontaneously suffer 1% false negatives.

When using Bloom as a database cache prefilter:

```text
BF.EXISTS(id) == 0  -> may skip DB lookup only if filter is complete & synced
BF.EXISTS(id) == 1  -> query DB to confirm real existence
```

That "complete & synced" precondition is vital. While backfill is incomplete or async updates lag, returning 404 from `0` causes **integration-level false negatives**.

### 5.4. Scaling, `NONSCALING`, and `EXPANSION`

Redis Bloom filters by default can append **subfilters** when reaching capacity:

```redis
BF.RESERVE lab:spec:bloom:grow 0.001 10000 EXPANSION 2
BF.RESERVE lab:spec:bloom:fixed 0.001 10000 NONSCALING
```

- `EXPANSION 2`: when needed, new subfilters scale capacity up; total memory/lookup CPU rises with subfilter count.
- `NONSCALING`: never grows capacity; inserts error when full. Handle those errors explicitly instead of pretending items were added.
- When `n` is known reasonably well, reserve full capacity upfront rather than stacking many subfilters.

Never assume a 1% FPR target holds **forever across unbounded growth**, scaling layers, heavy duplicate inserts, or shifting workloads. Measure empirical FPR and `BF.INFO`.

## 6. Cuckoo Filter: Probabilistic Membership with Deletion Support

Cuckoo filters store item **fingerprints** inside buckets. They support removing items by fingerprint, whereas standard Bloom filters cannot safely delete individual items.

Example:

```bash
redis-cli CF.RESERVE lab:spec:cuckoo 10000
redis-cli CF.ADD lab:spec:cuckoo alice
redis-cli CF.ADD lab:spec:cuckoo bob
redis-cli CF.EXISTS lab:spec:cuckoo alice
redis-cli CF.DEL lab:spec:cuckoo alice
redis-cli CF.EXISTS lab:spec:cuckoo alice
redis-cli CF.INFO lab:spec:cuckoo
```

**Do not confuse "has a DEL command" with "exact Set":**

- `CF.EXISTS` can produce **false positives** when distinct items collide on fingerprints.
- `CF.ADD` can insert **the same item multiple times**, raising occupancy; `CF.ADDNX` skips items the filter thinks exist, yet `ADDNX` also suffers false positives.
- `CF.DEL` removes by fingerprint. Attempting to delete an item never actually added that returned positive via collision risks deleting another item's fingerprint, causing **future false negatives**.
- Only delete items verified to have been added, and synchronize closely with the primary data source.

### 6.1. Capacity, Bucket Size, and Error Trade-Offs

Syntax:

```text
CF.RESERVE key capacity
  [BUCKETSIZE bucketSize]
  [MAXITERATIONS maxIterations]
  [EXPANSION expansion]
```

```bash
redis-cli CF.RESERVE lab:spec:cuckoo:tuned 10000 BUCKETSIZE 4 MAXITERATIONS 20 EXPANSION 2
```

Larger buckets improve **fill rate**, yet increase fingerprint collision probability. More relocation iterations improve insert success near full load at higher CPU cost. Multiple subfilters raise memory, lookup cost, and overall FPR.

Cuckoo filters can report full **before reaching exact declared capacity** due to fingerprint placement dynamics. Leave headroom during sizing and check write replies rather than relying purely on nominal limits.

### 6.2. Bloom or Cuckoo?

| Requirement | Bloom | Cuckoo |
|---|---|---|
| Approximate membership check | Yes | Yes |
| False positives | Yes | Yes |
| Standard single-item deletion | No | Yes, with collision/ownership controls |
| Easy sizing by target `error_rate` | Yes, `BF.RESERVE error_rate capacity` | Governed by bucket/fingerprint/capacity; benchmark needed |
| Duplicate additions | Indistinguishable internally | Repeated `CF.ADD` consumes extra slots |
| Read-heavy cache prefilter without deletes | Usually simpler | Requires extra care |
| Frequent deletes/reinserts | Rebuild or windowed filters | Supports `DEL`, yet never replaces exact data |

Never claim Cuckoo **always** uses less memory or yields lower FPR than Bloom. Results depend on parameters and insert/delete patterns.

## 7. Comparison Table: Exact Membership, Approximate Membership, and Cardinality

| Question? | Set | HyperLogLog | Bloom | Cuckoo |
|---|---|---|---|---|
| "Is ID X in the set?" | **Exact** | Unsupported | May exist / definitely not written | May exist / definitely not written under valid ops |
| "How many distinct IDs?" | **Exact** via `SCARD` | **Estimate** via `PFCOUNT` | Not an exact cardinality feature | Item count stats are not exact uniques |
| "List all IDs?" | Yes | No | No | No |
| "Delete an ID?" | Yes | Not directly | Not directly | Yes, with fingerprint/collision risk |
| Memory as uniques grow | Grows | Nearly constant | Depends on capacity/FPR; can scale | Depends on capacity/fingerprint/subfilters |
| Fit for financial idempotency | Can assist, still needs durability/transactions | **No** | **No** | **No** |

**Core principle:** whenever authentication, permissions, per-item exactness, unique constraints, or reconciliation lists are required, use an **authoritative exact state source**. Approximate structures serve optimization or statistical analytics where bounded error is accepted.

## 8. Count-Min Sketch: Estimating Per-Item Occurrence Counts

HyperLogLog answers **how many distinct values**. Count-Min Sketch (CMS) answers **roughly how many times a value occurred** in a stream.

Example search stream:

```text
redis
java
redis
redis
python
java

True frequencies: redis=3, java=2, python=1.
```

CMS keeps multiple counter rows with distinct hashes. Adding an item increments one counter per row. Querying returns the minimum across rows to reduce collision inflation.

### 8.1. Redis CMS Commands

These commands require Redis Bloom / Count-Min Sketch capability:

```bash
redis-cli CMS.INITBYPROB lab:spec:cms:search 0.001 0.01
redis-cli CMS.INCRBY lab:spec:cms:search redis 3 java 2 python 1
redis-cli CMS.QUERY lab:spec:cms:search redis java python unknown
redis-cli CMS.INFO lab:spec:cms:search
```

`CMS.INITBYPROB key error probability`:

- `error` is estimation tolerance **relative to total event count**, not relative error per individual item.
- `probability` governs the chance of exceeding the error threshold.
- Smaller `error` or `probability` increases width/depth, consuming more RAM and CPU.

Additional commands:

```text
CMS.INITBYDIM key width depth
CMS.INCRBY key item increment [item increment ...]
CMS.QUERY key item [item ...]
CMS.INFO key
CMS.MERGE destination numKeys source [source ...]
```

On tiny datasets, outputs typically match true counts. On large datasets with collisions, CMS tends to **overestimate** true frequencies.

### 8.2. Why Does CMS Usually Not Undercount?

With **non-negative** updates, every event for item X increments X's counters. Other items can collide and raise those same counters, never lowering X's count. Taking the min across rows satisfies:

\[
\widehat{f}(x)\ge f(x)
\]

in the standard CMS model, assuming no counter overflow, erroneous deletes, or dropped updates.

This differs from Bloom filters:

- CMS does not give a reliable boolean membership answer; it returns an **estimated count**.
- Estimate > 0 **does not prove** the item appeared: collisions can yield positive counts.
- Estimate = 0 strongly hints the item was not recorded in the sketch, yet if ingestion dropped events, you cannot prove the primary dataset lacks it.

### 8.3. CMS Error–Memory Formulas

Notation:

- `N`: total increment weight across all items.
- `\varepsilon`: error ratio relative to total `N`.
- `\delta`: probability of exceeding the error bound (under hash assumptions).

Standard sizing:

\[
\text{width}\approx\left\lceil\frac{e}{\varepsilon}\right\rceil
\]

\[
\text{depth}\approx\left\lceil\ln\frac{1}{\delta}\right\rceil
\]

Assuming no overflow and independent hashes, theoretical bound:

\[
P\bigl[\widehat f(x)\le f(x)+\varepsilon N\bigr]
\ge1-\delta
\]

Example `\varepsilon=0.001`, `\delta=0.01`:

```text
width ≈ ceil(e / 0.001) = 2719
depth ≈ ceil(ln(100)) = 5
counter memory ≈ 2719 × 5 × 4 = 54,380 bytes ≈ 53.1 KiB
```

Redis CMS uses finite-width counters (commonly 32-bit in RedisBloom builds), requiring overflow/saturation checks; the formula covers raw counter payload only, excluding metadata/allocator overhead.

If total N=1,000,000, `\varepsilon N=1000`. An item with only 20 real hits **can** be estimated far higher than 20 while remaining within bound. Thus, CMS fits identifying **heavy hitters** and relative volume, not exact per-user billing ledgers.

### 8.4. CMS Does Not Automatically Discover Top-K Items

`CMS.QUERY key item` requires **already knowing the item** to query. CMS does not retain a full list of items to enumerate, so it cannot spontaneously answer "top 10 keywords" across an unknown vocabulary.

To find heavy hitters from an unbounded stream without storing every name, use a **Top-K sketch** or another aggregator. You can pair CMS to estimate counts of Top-K candidates, recognizing each brings its own approximation error.

### 8.5. Avoid Negative Operations, Deletions, or Replays

CMS targets **non-negative insert/increment streams**. Never treat it as an arbitrary add/subtract database counter expecting error bounds to hold. Fixing bad events, rollbacks, or replays typically requires rebuilding the sketch from reliable source logs.

An event processed twice increments CMS twice. **Probabilistic algorithms do not make retries idempotent.** If counts must reflect unique events rather than processing attempts, deduplicate upstream.

## 9. Top-K: Most Frequent Items, Approximately

Top-K answers: **"Which items appear most frequently in the stream?"**. Unlike CMS, Top-K actively tracks a **list of heavy-hitter candidates**.

Example:

```bash
redis-cli TOPK.RESERVE lab:spec:topk:queries 3 100 5 0.9
redis-cli TOPK.ADD lab:spec:topk:queries redis java redis python redis java redis
redis-cli TOPK.LIST lab:spec:topk:queries WITHCOUNT
redis-cli TOPK.INFO lab:spec:topk:queries
```

`TOPK.RESERVE key topk [width depth decay]` initializes a sketch:

- `topk`: number of popular items to retain.
- `width/depth`: counter table dimensions for estimation.
- `decay`: controls replacement/heavy-hitter focus mechanics.

`TOPK.LIST ... WITHCOUNT` returns an **estimated** list ordered by descending estimated frequency; it does not guarantee exact parity with a database `GROUP BY item ORDER BY count DESC LIMIT K` query.

### 9.1. Two Error Modes of Top-K

1. **Wrong top-K membership:** a true top-K item may be omitted, especially when frequencies are tight or distributions are challenging.
2. **Inaccurate count estimates:** numbers paired with items may diverge from true counts.

On Zipfian streams where a few items dominate, Top-K performs well. When thousands of items tie closely, an "exact top 10" is harder and requires benchmarking.

### 9.2. Why Not Always Use ZSet Exact Counters?

You could use a Redis Sorted Set:

```redis
ZINCRBY lab:spec:exact-frequencies 1 redis
ZINCRBY lab:spec:exact-frequencies 1 java
ZINCRBY lab:spec:exact-frequencies 1 redis
ZREVRANGE lab:spec:exact-frequencies 0 9 WITHSCORES
```

This is an **exact per-member counter** in ZSet, great for exact top-N. Yet memory scales with **distinct item count**. If every request invents a long-tail keyword, the ZSet balloons quickly and becomes a hot key.

Top-K sketches keep memory bounded/compact while accepting uncertainty around borderline ranks.

### 9.3. Suitable and Unsuitable Cases for Top-K

| Scenario | Top-K |
|---|---|
| "Recent trending keywords" dashboard tolerating minor drift | Suitable |
| Trend suggestions, traffic telemetry, log categories | Suitable |
| Awarding cash prizes strictly to the top 10 highest scorers | Unsuitable |
| Certifying the #1 user's exact point total | Needs exact source |
| Surfacing heavy hitters for risk triage and further investigation | Suitable as a signal |

**Do not equate** Top-K with "always K items." Before enough distinct items arrive, fewer than K appear; with ties or update churn, sketch rankings shift per estimates.

## 10. t-digest: Estimating Quantiles (p50, p95, p99)

t-digest answers questions about the **distribution** of numeric measurements:

- p50: approximate median.
- p95: value below which ~95% of samples fall, per specific quantile rules.
- p99: near the slowest 1% tail.
- CDF: fraction of samples below a threshold.

When API latency contains high outliers, averages hide real user pain. p95/p99 expose tail latency.

### 10.1. t-digest Commands

```bash
redis-cli TDIGEST.CREATE lab:spec:latency COMPRESSION 100
redis-cli TDIGEST.ADD lab:spec:latency 10 12 13 14 15 20 21 25 120 200
redis-cli TDIGEST.QUANTILE lab:spec:latency 0.5 0.95 0.99
redis-cli TDIGEST.CDF lab:spec:latency 20 100
redis-cli TDIGEST.INFO lab:spec:latency
```

`TDIGEST.QUANTILE key quantile [quantile...]` takes fractions in **[0,1]**:

| Percentile | Proper argument |
|---|---:|
| p50 | `0.50` |
| p90 | `0.90` |
| p95 | `0.95` |
| p99 | `0.99` |
| p99.9 | `0.999` |

**Never pass `99` to ask for p99**: the command expects fractions between 0 and 1. Returned values are **estimates**, especially at low sample counts and extreme tails; never hardcode exact figures as guaranteed assertions.

### 10.2. COMPRESSION Trades Memory for Accuracy

`TDIGEST.CREATE key [COMPRESSION compression]` sets compression. Per Redis docs, the default is typically `100`; larger values like `1000` can sharpen accuracy in parts of the distribution **at higher memory cost**.

It does **not** mean "100× byte compression" or "absolute error = 1/100." How t-digest merges centroids and where error lands depend on the **data distribution**, especially in the tails. To know how many milliseconds p99 drifts on your workload, benchmark against **exact percentiles from raw samples**.

### 10.3. t-digest Is Neither TimeSeries Nor a Log Store

If you need to inspect individual requests taking 200 ms, t-digest cannot return raw event IDs, nor store per-sample timestamps to delete single samples. For monitoring:

```text
Raw latency events ---> retained store/logs/metrics
          |
          +----> t-digest per 1-minute/5-minute window
                        |
                        +----> read p95/p99 for dashboards
```

Use time-windowed keys:

```text
td:latency:{api-a}:2026-11-29T08:00
td:latency:{api-a}:2026-11-29T08:05
```

For t-digest, **TTL applies to the window's key**, not individual samples. Writing every latency into one eternal key makes p99 reflect **all recorded history**, not automatically "the last 5 minutes."

### 10.4. Difference Between p99 and SLOs

If an SLO specifies "99% of requests under 150 ms," t-digest p99 serves **near-real-time monitoring**, whereas contractual/penalty decisions must inspect measurement methodology, sample size, timestamps, sampling, error bounds, and data integrity. An estimated quantile alone does not verify every request met the SLO.

Dashboards should display p99 alongside sample count, window, and data lag so viewers never mistake a single number for absolute exactness.

## 11. Other Exact Structures: Bitmap, String Counters, Hash, and Sorted Set

Saving memory does not always mean reaching for probabilistic structures. Data with **dense, bounded integer domains** fits compact exact types well:

### 11.1. Bitmap for Dense Integer ID Domains

If IDs are contiguous integers from 0 to 999,999, a bitmap needs only:

\[
\frac{1000000}{8}=125000\ \text{bytes}
\]

of **bit payload** (~122.1 KiB), excluding key/Redis object overhead. Example:

```bash
redis-cli SETBIT lab:spec:seen:bitmap 12 1
redis-cli SETBIT lab:spec:seen:bitmap 13 1
redis-cli GETBIT lab:spec:seen:bitmap 12
redis-cli BITCOUNT lab:spec:seen:bitmap
```

Bitmaps deliver **exact** membership at each offset with zero false positives. They are ideal when IDs map cleanly to a bounded max offset.

**Trap:** feeding a raw user ID like `900,000,000,000` directly as a bit offset forces Redis to allocate an enormous String or hit size limits. Bitmaps suit **bounded dense integer IDs**, never huge UUIDs or sparse unbounded IDs.

### 11.2. Exact String/Hash Counters

```redis
INCR lab:spec:visits:course-1
HINCRBY lab:spec:visits:per-course course-2 1
```

String/Hash increments are atomic per command and **exact relative to stored state** within supported integer limits. Choose them over CMS when exact per-entity counts matter.

Still, exact Redis counters alone do not solve network **event deduplication** or distributed transactions; replaying an event still increments twice. Maintain separate idempotency when events must count once.

### 11.3. Sorted Set for Exact Rankings

```redis
ZINCRBY lab:spec:exact:topcourses 1 course-1
ZINCRBY lab:spec:exact:topcourses 1 course-2
ZRANGE lab:spec:exact:topcourses 0 9 REV WITHSCORES
```

ZSet stores exact scores per member and returns exact top-10, though memory scales with member count. Distinguish **top-K by hits** from **top-K by quality score**: separate different score meanings into separate keys.

### 11.4. Streams/TimeSeries to Retain Source Data

To rebuild sketches after faults or support audits, retain raw sources appropriately:

- Streams preserve ordered events with IDs and consumer group processing.
- A suitable metrics/time-series engine stores timestamped observations.
- Databases hold sources of truth and business constraints.

Probabilistic sketches are **derived state**; they never replace source data when specific event inspection is required.

## 12. Selection Table by Query Type

| Business question | Structure to consider | Accuracy | Caveats |
|---|---|---|---|
| Unique visitors on dashboard | **HyperLogLog** | Approximate cardinality | 0.81% is standard error, not a hard bound |
| Unique user IDs for export/audit | **Set** or database | Exact | Memory grows with uniques |
| Does UID belong to dense integer range? | **Bitmap** | Exact | Max offset dictates RAM |
| Might item exist in DB? | **Bloom** first, DB confirms | Has false positives | Never use filter as permission authority |
| Membership needing deletions | **Cuckoo** + exact source | Has false positives | Never `CF.DEL` on unverified positive |
| Approximate frequency of query X | **Count-Min Sketch** | Usually overestimates | Error scales with total N |
| Exact frequency for user X | **String/Hash counter**, DB | Exact per state | Requires idempotency and durability |
| Trending "top 10 keywords" | **Top-K sketch** | Approx heavy hitters | Can misorder tight frequencies |
| Top 10 prize-winning accounts | **Sorted Set/database** | Exact per score | Needs tie-breaking and snapshot/transaction |
| p95/p99 latency | **t-digest** | Approx quantiles | Window, compression, sample size |
| Exact p99 for reconciliation | **Raw events** + exact calc | Exact over sample set | High storage/CPU; define sample rules |
| Task queue/ACK | **Streams/List** + ACKs | Not a statistic | Never substitute Top-K/CMS |
| Vector nearest neighbor | **Vector Search/Sets** | Exact/ANN per index | Distance/recall differ from errors here |

Decisions **never** rest solely on tolerable error. Weigh volume, cardinality, update/delete rates, timestamps, rebuildability, cache consistency, and per-request ACLs.

## 13. Capacity Sizing Example for a Real System

Suppose daily volume is:

- 1,000,000 distinct user IDs.
- 50,000,000 events.
- 100,000 distinct search keywords.
- 2,000,000 latency samples.

Goals: report unique users, spot popular keywords, and estimate p99.

### 13.1. Unique Users

**Exact Set:** must store 1 million member strings + overhead; memory scales with unique count. Just 16-byte IDs alone represent ~16 MB of string payload before Redis hash-table and metadata overhead.

**HLL:** caps around 12 KiB for a dense sketch, ~0.81% standard error, without storing IDs. The memory gap is huge; for **analytics dashboards** HLL fits well, whereas **per-user reconciliation** requires Set/database.

### 13.2. Bloom Prefilter

To check whether a user ID might lie in 1 million users, pick Bloom `p=1%`:

\[
m\approx 9.585\times1000000
=9{,}585{,}000\ \text{bits}
\approx1.20\ \text{MB}
\]

Out of 100,000 queries for genuinely absent IDs, **expected** false positives run ~1,000 extra DB lookups; the rest short-circuit quickly when the filter is synced and negatives are trusted.

Bloom **gives no unique count** and stores no ID list; never substitute it for HLL or Set on those tasks.

### 13.3. CMS for Search Frequencies

Picking `error=0.001`, `probability=0.01`, minimum counter payload computes near 54 KiB per Section 8's formula. At N=50,000,000 events, the theoretical per-item error bound is:

\[
\varepsilon N=0.001\times50000000=50000
\]

Additive error **can reach tens of thousands of hits** within the probabilistic bound for any item—far too coarse for exact counts on queries appearing dozens of times. To keep absolute error below 50, epsilon must drop drastically, sharply inflating width/memory.

This illustrates why **tiny memory does not mean an answer is good enough**. For 100,000 distinct queries needing exact counts, a Hash/ZSet can be far better if RAM permits and exactness matters.

### 13.4. Top-K and t-digest

Top-K keeps heavy-hitter keyword candidates without maintaining score entries for the entire long tail, fitting a "hot queries" dashboard. t-digest keeps a compressed latency distribution for p50/p95/p99. Benchmark both against **exact stats computed from retained sample events**.

If p99 drives SLOs, report sample count and window too. A p99 from 2 million daily events **cannot** represent the last 5 minutes' p99 unless keys are partitioned by time.

## 14. Decision Workflow Based on Business Contracts

Before picking a Redis structure, ask in order:

```mermaid
flowchart TD
    A["What needs answering?"] --> B{"Would one wrong answer break auth, money, inventory, audit?"}
    B -- "Yes" --> C["Exact source: DB / Set / Hash / ZSet"]
    B -- "No" --> D{"Query type?"}
    D -- "Unique count" --> E["HyperLogLog"]
    D -- "Membership check" --> F{"Frequent deletes needed?"}
    F -- "No" --> G["Bloom + exact source"]
    F -- "Yes" --> H["Cuckoo + exact source / rebuild"]
    D -- "Known item frequency" --> I["Count-Min Sketch"]
    D -- "Top popular items" --> J["Top-K sketch"]
    D -- "Latency/value quantiles" --> K["t-digest"]
    C --> L["Set memory, accuracy, latency, durability SLOs"]
    E --> L
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["Benchmark + failure testing + rebuild plan"]
```

### 14.1. Assessing the Consequence of a Wrong Answer

| Decision | Impact of false positive/bad estimate | Tolerance |
|---|---|---|
| Answering "already saw this recommendation" | Negligible skipped suggestion | Acceptable |
| Reporting "~1 million viewers" | Dashboard off by a few thousand | Acceptable if labeled approximate |
| Deducting user transaction quota | Wrongly denies valid privilege | Usually unacceptable |
| Granting access to confidential doc | Data leak | **Never** use approximate filters for authorization |
| Issuing a single-use voucher | Double-granting or skipping users | Needs idempotency/exact ledger |
| Alerting "high p99 latency" | Slightly early or late alert | Evaluate against SLO goals |
| Suggested trending keywords | Rare keyword sneaks into top | Usually acceptable with checks |

Error budgets must be negotiated with **concrete measurable criteria**, never waived off with "low probability."

### 14.2. Characterizing the Data Pattern

Before sizing:

- **N:** total updates/items added per window.
- **U:** distinct item count.
- **Read/write QPS:** commands per key; hot-key risk.
- **Growth:** does item count grow unbounded, and how often does it reset?
- **Deletes/updates:** need single-item deletion or increment-only?
- **Time window:** cumulative stats or sliding window?
- **Data ownership:** is Redis primary source or rebuildable derived index?
- **Cluster:** one large key sits on one shard; partition by tenant/time/bucket?
- **SLA:** memory/p95 latency budgets, freshness, and durability.

Without these metrics, picking `error_rate=0.01` or `capacity=1000000` is guesswork.

### 14.3. Clarify Whether Responses Are Exact or Statistical

An API should state explicitly:

```json
{
  "metric": "daily_unique_learners",
  "window": "2026-11-29",
  "value": 100850,
  "estimate": true,
  "algorithm": "hyperloglog",
  "standardErrorApprox": 0.0081
}
```

*`100850` here illustrates response shape only, not a real query.* Never make an API pretend to return exact counts while silently backed by HyperLogLog. Frontend/BI layers must distinguish estimated metrics from audited figures.

## 15. Java: Bloom Is an Auxiliary Filter, the Database Decides

A useful pattern is **cache penetration protection**: when a request asks for an ID almost certainly absent, Bloom can bypass a database lookup. When Bloom says "might exist," always query the database.

However, skipping the database on a negative is safe only when the system proves **the filter was fully backfilled and missed zero updates**. Otherwise, fall back to the database even on negatives.

### 15.1. Illustrative Java Interfaces

```java
import java.util.Optional;

interface BloomMembershipPort {
    // true means "might have been added";
    // false means "absent from filter in current state".
    boolean mightContain(String key, String id);
}

interface SourceOfTruthPort<T> {
    Optional<T> findById(String id);
}

interface FilterCoveragePort {
    // True only when built/reconciled completely for the queried domain/key.
    boolean canTrustNegatives(String key);
}
```

These interfaces are **application-defined** abstractions wrapping Redis Bloom + database; they are **not** standard Lettuce method names.

### 15.2. Service with Fallback When Filter Is Untrusted

```java
import java.util.Optional;

public final class BloomPrefilteredLookup<T> {
    private final BloomMembershipPort bloom;
    private final SourceOfTruthPort<T> source;
    private final FilterCoveragePort coverage;

    public BloomPrefilteredLookup(
            BloomMembershipPort bloom,
            SourceOfTruthPort<T> source,
            FilterCoveragePort coverage) {
        this.bloom = bloom;
        this.source = source;
        this.coverage = coverage;
    }

    public Optional<T> find(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid id");
        }
        String bloomKey = "bf:learners:version-3";

        if (!coverage.canTrustNegatives(bloomKey)) {
            // Filter not backfilled or sync state uncertain.
            return source.findById(id);
        }

        final boolean maybePresent;
        try {
            maybePresent = bloom.mightContain(bloomKey, id);
        } catch (RuntimeException redisUnavailable) {
            // Redis unavailable: never convert into NOT_FOUND.
            return source.findById(id);
        }

        if (!maybePresent) {
            return Optional.empty();
        }
        // Positive may be a false positive; verify at exact source.
        return source.findById(id);
    }
}
```

**Production additions needed:**

1. Authorization/tenant isolation must be enforced inside `SourceOfTruthPort`; Bloom positive grants no access.
2. `canTrustNegatives` carries **version/epoch-aware coverage semantics**, not a hardcoded boolean; data must catch up before enabling the negative shortcut.
3. Version Redis filter keys, backfill fully, and cut over namespace references atomically.
4. When the database inserts new IDs, define transaction and filter-update ordering. During any async lag after DB commit, **the negative shortcut is unsafe**.
5. Add circuit breakers, timeouts, rate limits, and metrics so Redis outages do not stampede the DB with fallbacks.
6. If lookups drive stateful actions (e.g., granting access), verify transactions/TOCTOU on the source side too.

Note: `String.isBlank()` requires Java 11+. For Java 8 projects, use equivalent trim checks.

### 15.3. Client-Independent Bloom Sizing in Java

```java
public final class BloomSizing {
    private BloomSizing() {}

    public record Plan(long bits, long bytes, int hashFunctions) {}

    public static Plan estimate(long capacity, double falsePositiveRate) {
        if (capacity <= 0 ||
                !Double.isFinite(falsePositiveRate) ||
                falsePositiveRate <= 0.0 ||
                falsePositiveRate >= 1.0) {
            throw new IllegalArgumentException("Invalid capacity or FPR");
        }
        double ln2 = Math.log(2.0);
        double bits = -capacity * Math.log(falsePositiveRate)
                / (ln2 * ln2);
        if (!Double.isFinite(bits) || bits > Long.MAX_VALUE - 8.0) {
            throw new IllegalArgumentException("Capacity too large");
        }
        long m = (long) Math.ceil(bits);
        int k = (int) Math.max(1,
                Math.ceil(((double) m / capacity) * ln2));
        long bytes = (m + 7L) / 8L;
        return new Plan(m, bytes, k);
    }

    public static void main(String[] args) {
        Plan plan = estimate(1_000_000L, 0.01);
        System.out.println(plan.bits());          // ~9.6 million bits
        System.out.println(plan.bytes());         // ~1.2 MB
        System.out.println(plan.hashFunctions()); // ~7
    }
}
```

Uses **Java record (Java 16+)** and computes theoretical estimates only, not exact Redis server memory. For Java 11, replace `record` with a regular data class. Verify actual `BF.RESERVE` client execution against your Lettuce/Jedis version.

### 15.4. Java Sketch Adapters

Pseudocode:

```java
// Methods below are project-defined interfaces, not standard Lettuce APIs.
sketchPort.addUniqueVisitor("hll:visitors:2026-11-29", userId);
long visitorsEstimate = sketchPort.uniqueEstimate("hll:visitors:2026-11-29");

sketchPort.recordSearchTerm("cms:queries:2026-11-29", query, 1);
long queryCountEstimate = sketchPort.frequencyEstimate("cms:queries:2026-11-29", query);

sketchPort.recordLatency("td:latency:api-a:5min", latencyMs);
double p99Estimate = sketchPort.quantile("td:latency:api-a:5min", 0.99);
```

Never lump `visitorsEstimate`, `queryCountEstimate`, and `p99Estimate` under one generic `estimatedCount`. They carry **completely different units, error characteristics, and semantics**. APIs/metrics must name algorithms and windows explicitly.

## 16. Benchmarking Error and Memory Properly

Never judge a structure from a three-ID toy example. Build datasets with realistic or production-like distributions:

```text
Dataset A: uniform IDs, low duplicates
Dataset B: Zipf / long-tail, a few super-popular items
Dataset C: variable-length IDs, heavy duplicates
Dataset D: inserts/deletes/retries/late events
Dataset E: latencies with outliers, bursts, day/night shifts
```

### 16.1. Benchmarking HyperLogLog

1. Build exact ground truth via Set or SQL `COUNT(DISTINCT id)` on the same sample.
2. Insert those IDs into HLL.
3. Compare `PFCOUNT` against exact count.
4. Repeat across multiple sample/hash distributions and cardinality scales.
5. Report mean/median relative error, spread, and worst-case deviations.
6. Measure `MEMORY USAGE`, update throughput, and query latency.

Never conclude "HLL is always exact" if `PFCOUNT` happens to match exact once.

### 16.2. Benchmarking Bloom/Cuckoo

Separate clearly:

- **Positive test:** IDs confirmed successfully inserted.
- **Negative test:** IDs guaranteed never inserted.
- **Observed FPR:** `falsePositives / testedNegatives`.
- **Observed FNR:** `falseNegatives / testedPositives`, which must be 0 for intact, properly ingested standard Bloom.

At a 1% Bloom target, 100 negative checks are too few to stabilize FPR: results randomly hit 0, 1, or several false positives. Use large sample sizes and confidence intervals.

For Cuckoo, also test:

- Duplicate adds and slot occupancy.
- Deleting existing items.
- Behavior when deleting absent items (in lab only).
- Fill ratio/capacity and subfilter expansion.
- FPR after multiple insert/delete cycles.

### 16.3. Benchmarking CMS and Top-K

Store exact counts in Hash/ZSet for the test dataset. Then:

```text
Each item:
  exact = number of input occurrences
  cms   = CMS.QUERY
  error = cms - exact

Metrics:
  max absolute error
  error distribution
  overestimate frequency
  heavy-hitter recall@K
  top-K Jaccard / overlap vs. exact top-K
  memory, p95 query/update latency
```

For CMS, record **total events N**, since error bounds scale as `\varepsilon N`. For Top-K, measure **top-K inclusion** separately from **count estimate error**.

### 16.4. Benchmarking t-digest

1. Collect timestamped raw latencies in ms, never mixing microseconds.
2. Compute exact quantiles using consistent percentile and sample definitions.
3. Feed into t-digest across different `COMPRESSION` values.
4. Compare error at p50/p90/p95/p99/p99.9 across multiple sample sizes.
5. Inspect tail outliers, shifts over time, and sparse windows separately.
6. Measure memory, ingest time, query latency, and stability under load.

If p99 rests on 20 samples, one outlier swings even exact percentiles wildly. **Sampling/low-volume variance** differs from **t-digest approximation error**; separate them in reports.

### 16.5. Operational Metrics Table

| Structure | Metrics to track |
|---|---|
| HLL | Exact vs. estimated uniques, relative error, memory, cardinality/window |
| Bloom | Observed FPR/FNR, fill/capacity, subfilter count, DB bypass rate |
| Cuckoo | FPR, delete/insert failures, load factor, duplicate operations |
| CMS | N, absolute error vs. exact, overflows, update/query QPS |
| Top-K | Recall@K, count deviation, heavy-hitter churn, memory |
| t-digest | p95/p99 error, sample count, compression, window age |
| All | p50/p95/p99 Redis latency, CPU, network, memory fragmentation, replication lag |

**Rule:** benchmark under **matching configuration, datasets, and workloads**, never relying solely on theoretical memory numbers from a README.

## 17. TTL, Sliding Windows, Replication, and Redis Cluster

### 17.1. TTL Applies to the Entire Sketch Key

```redis
EXPIRE hll:visitors:2026-11-29 86400
```

This expires the **whole HLL**, rather than deleting "one user" inside it. The same holds for Bloom/Cuckoo/CMS/Top-K/t-digest: key TTL does not expire individual entries on schedule.

To gather hourly statistics:

```text
hll:visitors:2026-11-29:08
cms:queries:2026-11-29:08
topk:keywords:2026-11-29:08
td:latency:api-a:2026-11-29:08
```

Key-per-window patterns simplify retention. However, **continuous sliding windows** are harder: not every sketch supports subtracting/removing old events from a merged sketch. You may need finer buckets merged on query or rebuilds from streams/time-series.

### 17.2. HyperLogLog Merge Is Not Subtraction

HLL provides `PFMERGE` to union distinct sets across keys, yet has no standard `PFUNMERGE` to subtract users who only visited on an earlier day. For a rolling 7-day dashboard, merge the 7 relevant daily HLLs into a temporary key and discard it as the window slides. In Redis Cluster, satisfy **same-slot** constraints on multi-key merges, avoiding putting all system keys under one tag that creates a hot shard.

### 17.3. CMS/Top-K/t-digest and Late-Arriving Data

If a 07:59 event arrives at 08:05, decide whether it writes to the **event-time** bucket or **processing-time** bucket. Both give different reports. Under at-least-once delivery, duplicate events skew frequencies/percentiles unless deduplicated beforehand.

With **retractions** ("an old event turned out invalid"), most probabilistic structures cannot arbitrarily delete/decrement one item. Maintain source logs and versioned rebuild/replay workflows.

### 17.4. One Key Lives on One Primary

In Redis Cluster, a sketch key maps to one hash slot/primary; its internal counters/bits do not span multiple primaries. A global sketch taking high write QPS becomes a **hot key** despite tiny memory.

Solutions:

- Partition sketches by tenant/region/bucket/time.
- Aggregate results at the reporting layer when algorithms support valid merges.
- Avoid overly broad hash tags forcing unrelated keys onto one slot.
- Remember multi-key merges require same-slot placement or application-side aggregation.
- Monitor primary CPU, latency, and replication lag—not only `MEMORY USAGE`.

### 17.5. Atomicity Is Not Durability

`PFADD`, `BF.ADD`, and `CMS.INCRBY` execute atomically on Redis, yet an acknowledged write does not automatically prove **fsync to disk or replication to standbys**. If failover drops recent updates, sketches undercount or filters miss items—severely breaking negative-shortcut assumptions.

For recomputable analytics, keep a durable event source to rebuild from. For state that cannot suffer loss, evaluate AOF/RDB, replication/failover, backups, idempotency, recovery, and primary data stores rather than hoping "small error probability" covers durability.

## 18. Common Implementation Pitfalls

| Symptom | Mistake | Fix |
|---|---|---|
| `BF.RESERVE` returns unknown command | Server lacks Bloom/ACL | Check version/module and command permissions |
| Unique reports off by a few percent | Used HLL expecting exactness | Label as estimate, measure error vs. ground truth |
| Issued voucher twice to same user | Used `PFADD` returning 1 as dedup | Use ledger/unique constraint |
| Denied legitimate user | Trusted Bloom negative before backfill | Fall back to DB until coverage PASSES |
| Treated Bloom positive as real existence | Ignored false positives | Query DB to verify |
| Cuckoo false negatives after delete | Deleted by fingerprint without item check | Delete only verified items; guard via exact source |
| Filter inserts slow after months | Undersized capacity, stacked subfilters | Size for `n`; version/migrate/rebuild |
| Rare items hugely wrong in CMS | Error scales with **total N**, not per-item | Shrink epsilon or use exact counters |
| CMS counts doubled | Event replay/duplicates | Deduplicate or adopt processing-attempt semantics |
| `TOPK.LIST` misses a true top item | Approximate heavy hitters | Compare exact; tune quality parameters |
| Dashboard p99 disagrees with logs | Approximate t-digest, mismatched sample/window | Align windows and exact baseline |
| t-digest reports year-long p99 | Single key without windowing | Partition keys by time, retention/merge |
| Memory higher than formula | Object/allocator/subfilter/index overhead | Inspect `MEMORY USAGE` and `INFO memory` |
| One primary hot | Global sketch updated on one key | Partition by shard/time/tenant |
| Metrics drop after failover | Unreplicated/unfsynced writes | Review durability/RPO; rebuild from logs |
| Broken access control | Used probabilistic filter for authorization | Enforce ACL/domain checks on exact source |

### 18.1. Preflight and Observability Commands

```bash
redis-cli COMMAND INFO PFADD
redis-cli COMMAND INFO BF.RESERVE
redis-cli COMMAND INFO CF.RESERVE
redis-cli COMMAND INFO CMS.INITBYPROB
redis-cli COMMAND INFO TOPK.RESERVE
redis-cli COMMAND INFO TDIGEST.CREATE

redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO replication
redis-cli SLOWLOG GET 10
```

Missing entries in `COMMAND INFO` indicate unsupported commands; never auto-create sketches when features are absent or ACL-blocked. Support across Redis 8/Open Source, the Redis Bloom module, or managed services depends on build and deployment config.

### 18.2. Direct Per-Key Memory

```bash
redis-cli MEMORY USAGE lab:spec:users
redis-cli MEMORY USAGE lab:spec:hll:today
redis-cli MEMORY USAGE lab:spec:bloom
redis-cli MEMORY USAGE lab:spec:cuckoo
redis-cli MEMORY USAGE lab:spec:cms:search
redis-cli MEMORY USAGE lab:spec:topk:queries
redis-cli MEMORY USAGE lab:spec:latency
```

On some builds/distributions, module memory reporting differs, so if `MEMORY USAGE` looks incomplete, inspect `BF.INFO`, `CF.INFO`, `CMS.INFO`, `TOPK.INFO`, `TDIGEST.INFO`, and overall allocator stats.

## 19. Practice Exercises with Guided Solutions

All exercises use namespace `lab:spec:` and run only on **learning Redis instances**. `PF*` works on core Redis with HyperLogLog; `BF.*`, `CF.*`, `CMS.*`, `TOPK.*`, and `TDIGEST.*` require servers with matching capabilities. Never run `FLUSHALL` or delete unassigned keys in production.

### Exercise 1 — Exact Set vs. HyperLogLog

```bash
redis-cli DEL lab:spec:ex1:set lab:spec:ex1:hll
redis-cli SADD lab:spec:ex1:set a b c a b
redis-cli PFADD lab:spec:ex1:hll a b c a b
redis-cli SCARD lab:spec:ex1:set
redis-cli PFCOUNT lab:spec:ex1:hll
redis-cli SISMEMBER lab:spec:ex1:set b
```

**Task:** choose the exact counting method, the estimated method, and explain why `PFCOUNT` cannot enumerate the three IDs or certify whether ID `b` is present.

**Answer:** Set has **exact** cardinality 3. HLL returns an estimate—often matching 3 on tiny datasets yet without exact guarantees across all datasets; no member enumeration or exact membership check exists. Use `SISMEMBER` or a database when exact decisions are needed.

### Exercise 2 — Sizing Bloom for One Million IDs

Given `n=1,000,000`, `p=0.01`. Compute approximate bits, bytes, and hash functions, then lower FPR to `p=0.001`.

```text
n = 1_000_000
p1 = 0.01
p2 = 0.001
m = -n * ln(p) / (ln(2)^2)
k = ceil(-ln(p) / ln(2))
```

**Answer:** `p1` needs ~9.585 million bits (~1.20 MB) and ~7 hash functions. `p2` needs ~14.378 million bits (~1.80 MB) and ~10 hash functions. Raw memory rises ~50%, **not** 10× when tightening FPR from 1% to 0.1%.

Test on server:

```redis
BF.RESERVE lab:spec:ex2:bf 0.001 1000000
BF.INFO lab:spec:ex2:bf
```

Compare `BF.INFO` figures against theory and explain overhead.

### Exercise 3 — False Positives Are Not False Negatives

```bash
redis-cli BF.RESERVE lab:spec:ex3:bf 0.01 1000
redis-cli BF.ADD lab:spec:ex3:bf alice
redis-cli BF.ADD lab:spec:ex3:bf bob
redis-cli BF.EXISTS lab:spec:ex3:bf alice
redis-cli BF.EXISTS lab:spec:ex3:bf never-added
```

**Task:** if `BF.EXISTS never-added` returns `1`, what does it mean? If it returns `0`, what can you conclude? If the database contains `carol` yet the event adding `carol` to Bloom never ran, does `BF.EXISTS carol=0` permit the API to return 404?

**Answer:** positive only means "might exist," so verify the exact source; negative means the item is not in a properly written filter. When DB/filter are out of sync, never return 404 from negative alone. Do not expect a few lab probes to reliably trigger a false positive.

### Exercise 4 — Cuckoo: Repeated Inserts and Deletion

```bash
redis-cli CF.RESERVE lab:spec:ex4:cf 100
redis-cli CF.ADD lab:spec:ex4:cf alice
redis-cli CF.ADD lab:spec:ex4:cf alice
redis-cli CF.COUNT lab:spec:ex4:cf alice
redis-cli CF.DEL lab:spec:ex4:cf alice
redis-cli CF.COUNT lab:spec:ex4:cf alice
```

**Task:** explain why repeated `CF.ADD` creates multiple fingerprint traces, and why you must not call `CF.DEL unknown` merely because `CF.EXISTS` returned `1`.

**Answer:** Cuckoo can store repeated insert traces and suffers collisions; `CF.COUNT` is probabilistic. Deleting an unverified fingerprint can accidentally affect another item. Check duplicates and exact-source deletion rules before using in production.

### Exercise 5 — CMS and Error Scaling with Total N

```bash
redis-cli CMS.INITBYPROB lab:spec:ex5:cms 0.001 0.01
redis-cli CMS.INCRBY lab:spec:ex5:cms redis 7 java 3 python 1
redis-cli CMS.QUERY lab:spec:ex5:cms redis java python unknown
redis-cli CMS.INFO lab:spec:ex5:cms
```

**Task:** if actual N grows to 10 million, roughly how large can additive error be at `epsilon=0.001`? Could an item with only 10 hits be estimated at 50 or 200 while staying within the probabilistic bound?

**Answer:** `epsilon*N = 10000`, so those deviations easily fall inside theoretical bounds depending on collisions. CMS suits popular-item stats rather than per-user billing ledgers. Small lab datasets rarely collide; never infer CMS is always exact from a tiny test.

### Exercise 6 — Top-K Sketch vs. Exact ZSet

```bash
redis-cli TOPK.RESERVE lab:spec:ex6:topk 3 100 5 0.9
redis-cli TOPK.ADD lab:spec:ex6:topk red blue red green red blue yellow red
redis-cli TOPK.LIST lab:spec:ex6:topk WITHCOUNT

redis-cli ZINCRBY lab:spec:ex6:exact 4 red
redis-cli ZINCRBY lab:spec:ex6:exact 2 blue
redis-cli ZINCRBY lab:spec:ex6:exact 1 green
redis-cli ZINCRBY lab:spec:ex6:exact 1 yellow
redis-cli ZRANGE lab:spec:ex6:exact 0 2 REV WITHSCORES
```

**Task:** compare top-3 membership, counts, and memory. When `green` and `yellow` tie in frequency, what determines "#3" in exact ZSet? Should `TOPK.LIST` ordering be treated as an audit result?

**Answer:** `red` has 4, `blue` has 2, `green`/`yellow` have 1 in exact data. ZSet breaks score ties lexicographically by member; Top-K sketch is approximate and never guaranteed to match exact ordering across arbitrary streams.

### Exercise 7 — t-digest and Quantiles

```bash
redis-cli TDIGEST.CREATE lab:spec:ex7:td COMPRESSION 100
redis-cli TDIGEST.ADD lab:spec:ex7:td 10 12 13 14 15 20 21 25 120 200
redis-cli TDIGEST.QUANTILE lab:spec:ex7:td 0.5 0.95 0.99
redis-cli TDIGEST.CDF lab:spec:ex7:td 20
redis-cli TDIGEST.INFO lab:spec:ex7:td
```

**Task:** distinguish p99 from max; explain why with 10 samples quantile estimates are very sensitive to 120/200, and why this result cannot serve as "last 5 minutes p99" if the key holds a full year.

**Answer:** p99 is a high quantile whereas max is the single largest value; they may sit close with tiny sample counts yet remain distinct concepts. `0.99` on t-digest estimates across all samples written to that key; windowing requires proper key splitting/retention.

### Exercise 8 — Designing Anti-Cache-Penetration

A product table holds 10 million IDs. Every second, many requests look up non-existent IDs. Business requirements:

- Must never falsely return 404 for an existing ID.
- Can tolerate a small fraction of absent requests hitting the DB.
- System has backfill and CDC synchronization pipelines.

**Task:** pick Set or Bloom, classify false positives, and propose a cutover workflow.

**Guided answer:** Bloom is a strong prefilter when false positives only cause extra DB lookups. Until backfill/CDC catches up, skip negative shortcutting and query the primary source. Once the filter has verified coverage and versioned cutover completes, negatives can bypass DB per contract; positives always verify. Keep a fallback path if Redis is unavailable or coverage is uncertain.

### Exercise 9 — Can Top 10 Award Cash Vouchers?

Product wants to award 500,000 VND vouchers to strictly the top 10 most active users. Events experience replays and several users sit right near the #10/#11 boundary.

**Task:** can a Top-K sketch decide the final winners? Which architecture is needed?

**Guided answer:** never use approximate Top-K as final authority. Use idempotent source events, exact counters/ZSet or a database, explicit tie-breaking rules, and a cutoff snapshot; Top-K can surface initial candidates, provided exact counts verify everyone near the cutoff boundary.

### Exercise 10 — Windowed Design and Cluster

A system ingests 50 million events/day across 20 tenants; dashboards need hourly unique visitors, 5-minute hot search terms, and 1-minute API p99 latency.

**Task:** design key naming, TTL, partitioning, rebuild source, and dashboard metadata.

**Guided answer:**

```text
hll:unique:{tenant-001}:2026-11-29:08
topk:query:{tenant-001}:2026-11-29:08:00
td:latency:{tenant-001}:api-a:2026-11-29:08:00
```

*Note:* shared hash tag `{tenant-001}` places a tenant's keys in one slot; use only when same-slot operations are genuinely required. For huge/hot tenants, pick finer partition tags or omit tags to spread across slots. Attach TTLs per retention, handle late events, rebuild from event sources, and expose window/sample count/error metadata.

## 20. Self-Check Questions

1. How does HLL cardinality error differ from Bloom false-positive rate?
2. Does HLL's 0.81% standard error guarantee every result stays within ±0.81%?
3. Why does `PFADD` returning `1` not prove an item is a brand-new ID?
4. Can an HLL list the exact users who visited?
5. How do `SCARD` and `PFCOUNT` differ?
6. Does Bloom returning `1` mean the item definitely exists in the database?
7. Why does standard Bloom not support deleting an item by resetting its bits?
8. At 1% FPR across one million **negative lookups**, roughly how many false positives are expected?
9. Why do `capacity` and `error_rate` directly govern Bloom memory?
10. If a Bloom filter is backfilled yet the CDC consumer fails, is the negative shortcut still safe?
11. What risks do repeated `CF.ADD` and `CF.DEL` carry compared to Redis Set?
12. Will CMS report the exact frequency of an item appearing 10 times in a 50-million-event stream?
13. Why does CMS usually overestimate rather than underestimate under non-negative increments?
14. What role does `probability` play in `CMS.INITBYPROB`?
15. Can `CMS.QUERY` discover unknown items belonging to the top 10?
16. How does `TOPK.LIST WITHCOUNT` differ from `ZREVRANGE` on an exact ZSet counter?
17. Why do two closely ranked items near the top-K boundary challenge sketches?
18. What is p99 latency and why does it differ from max latency?
19. Does t-digest `COMPRESSION` mean error equals `1/COMPRESSION`?
20. Why can't a single year-long t-digest answer a 5-minute SLO?
21. When can an exact Bitmap save more memory than a Set?
22. Why can arbitrarily large bit offsets bloat a Redis String?
23. Can every sketch delete a single old event to build an exact sliding window?
24. When must you maintain a source event log to rebuild sketches?
25. Why can a few-KB sketch still become a hot key in Redis Cluster?
26. Why separate "atomic Redis command" from "write durable across failover"?
27. Which error metrics would you compare across HLL, Bloom, CMS, Top-K, and t-digest?
28. What error level is unacceptable when authorizing access to private documents?

## 21. Implementation Checklist and Summary

| Item | What to confirm |
|---|---|
| **Data question** | Uniques? Membership? Frequency? Top-K? Quantiles? Or exact ledger? |
| **Error impact** | How much false positive/estimate drift is tolerable, and for how long? |
| **Structure** | Exact Set/Bitmap/Hash/ZSet or HLL/Bloom/Cuckoo/CMS/Top-K/t-digest? |
| **Version** | Does server support the exact commands/features and ACLs? |
| **Capacity** | N, U, FPR, epsilon, delta, compression, update/delete rate |
| **Source data** | Can you rebuild after data loss, param changes, or migrations? |
| **Windows** | Event-time vs. processing-time, retention, and late events? |
| **Memory** | Theoretical payload, `MEMORY USAGE`, allocator/index/subfilter overhead |
| **Latency** | p50/p95/p99 command & API latency, CPU, network, hot shards |
| **Cluster** | Key/slot placement, multi-key merges, hash tags, tenant/time sharding |
| **Consistency** | Complete ingest, CDC/backfill lag, replay/idempotency? |
| **Durability** | AOF/RDB, replication, failover, backup/RPO/RTO |
| **Security** | ACL/TLS, tenant boundaries, never using sketches for authorization |
| **Evaluation** | Exact ground truth, FPR/relative error/recall@K/quantile error |
| **Reporting** | Disclose approximate status, algorithm, window, sample count? |

### Quick Reference Table

| Structure | Answers best | Core drawback |
|---|---|---|
| Redis **Set** | Exact membership/uniques | Memory grows with member count |
| **Bitmap** | Exact membership for dense numeric IDs | High offsets trigger huge allocations |
| **HyperLogLog** | Approximate unique count | No member listing; ~0.81% standard error |
| **Bloom filter** | "Definitely unwritten or might be written?" | False positives; no standard item delete |
| **Cuckoo filter** | Approximate membership with delete support | Fingerprint collisions; complex sizing/insert/delete |
| **Count-Min Sketch** | Frequency of a known item | Overestimates; error scales with total N |
| **Top-K** | Frequently appearing items | May miss close heavy hitters or skew counts |
| **t-digest** | Numeric stream p50/p95/p99/CDF | Approximate quantiles; retains no raw events |
| **String/Hash counter** | Exact counts per key/field | Needs external idempotency on replays |
| **Sorted Set** | Exact Top-N by score | Memory grows with cardinality |

**Conclusion:** Choosing specialized Redis data types is not a contest to see "which structure uses the fewest bytes." The real questions are: **what happens on a wrong answer, which error mode applies, how much drift is allowed, over what window, and how do you recover?** When approximation serves dashboards or recommendations, probabilistic structures cut memory and cost dramatically. Whenever results govern permissions, money, inventory, or audits, maintain an **exact and durable** data source, using sketches strictly as auxiliary accelerators where appropriate.

### Official Redis Documentation

- [Probabilistic data types](https://redis.io/docs/latest/develop/data-types/probabilistic/) — family of approximate structures.
- [Redis HyperLogLog](https://redis.io/docs/latest/develop/data-types/probabilistic/hyperloglogs/) — cardinality, 12 KiB, standard error.
- [PFADD](https://redis.io/docs/latest/commands/pfadd/), [PFCOUNT](https://redis.io/docs/latest/commands/pfcount/), and [PFMERGE](https://redis.io/docs/latest/commands/pfmerge/) — HLL operations.
- [Bloom filter](https://redis.io/docs/latest/develop/data-types/probabilistic/bloom-filter/) and [BF.RESERVE](https://redis.io/docs/latest/commands/bf.reserve/) — FPR, capacity, memory, and scaling.
- [Cuckoo filter](https://redis.io/docs/latest/develop/data-types/probabilistic/cuckoo-filter/) and [CF.RESERVE](https://redis.io/docs/latest/commands/cf.reserve/) — approximate membership with deletion.
- [Count-Min Sketch](https://redis.io/docs/latest/develop/data-types/probabilistic/count-min-sketch/) and [CMS.INITBYPROB](https://redis.io/docs/latest/commands/cms.initbyprob/) — frequency estimation.
- [Top-K](https://redis.io/docs/latest/develop/data-types/probabilistic/top-k/) and [TOPK.RESERVE](https://redis.io/docs/latest/commands/topk.reserve/) — heavy hitters.
- [t-digest](https://redis.io/docs/latest/develop/data-types/probabilistic/t-digest/) and [TDIGEST.QUANTILE](https://redis.io/docs/latest/commands/tdigest.quantile/) — quantile estimation.
- [Redis Sets](https://redis.io/docs/latest/develop/data-types/sets/), [Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/), and [Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — exact alternatives for comparison.
