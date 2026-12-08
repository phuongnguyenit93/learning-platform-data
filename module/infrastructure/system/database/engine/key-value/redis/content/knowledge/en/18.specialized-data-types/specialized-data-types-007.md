# Count-Min Sketch: Estimating Occurrence Frequencies in Redis

## 1. The Problem: Counting Millions of Event Types Without Storing Millions of Counters

In Redis systems backing Java applications, many tasks need to know **how many times a value appeared**, such as:

- How many times was product SKU `sku:42` viewed?
- How often did a search keyword appear in an hour?
- How frequent is a given URL, error type, or device code?
- Which values **might** be high-traffic sources worth further inspection?

If the set of distinct values is small, you can use a Hash storing one exact counter per item:

```redis
HINCRBY lab:exact:views sku:42 1
HINCRBY lab:exact:views sku:77 1
HGET lab:exact:views sku:42
```

However, with millions of distinct URLs or search queries, a Redis Hash must store **every item's name and counter**; item count and memory can grow continuously.

**Count-Min Sketch (CMS)** is a probabilistic data structure that estimates the **frequency of an item** using memory governed primarily by the counter table size selected at creation, rather than storing every item explicitly. CMS trades absolute accuracy for bounded memory and predictable operation cost.

In Redis, common commands use the `CMS.` prefix, such as `CMS.INITBYPROB`, `CMS.INCRBY`, `CMS.QUERY`, `CMS.MERGE`, and `CMS.INFO`. They exist only on deployments supporting **Count-Min Sketch** (RedisBloom or matching probabilistic data capabilities, depending on Redis build). A traditional Redis server with only String, Hash, List, Set, and Sorted Set **does not include** `CMS.*` commands.

**Learning Objectives**

1. Explain the multi-row counter table principle and hash collisions.
2. Distinguish **occurrence frequency**, **distinct element count**, and **element presence**.
3. Understand `width`, `depth`, `error`, `probability`, and their relation to memory, CPU, and error bounds.
4. Use `CMS.INITBYDIM`, `CMS.INITBYPROB`, `CMS.INCRBY`, `CMS.QUERY`, `CMS.MERGE`, and `CMS.INFO` properly.
5. Recognize limitations: returned estimates can overestimate, cannot list all items, and do not automatically build a Top-K table.
6. Design daily/tenant-scoped keys, TTL, Redis Cluster placement, and Java client integration.

## 2. How Does CMS Differ from a Counter and HyperLogLog?

Suppose the event stream is:

```text
sku:42, sku:77, sku:42, sku:91, sku:42, sku:77
```

Three different statistics arise from that stream:

| Question | Exact answer in example | Redis structure to consider |
| --- | --- | --- |
| **How many events** total? | 6 | `INCR` on numeric String. |
| **How many distinct items**? | 3 | `SCARD` on Set (exact) or HyperLogLog `PFCOUNT` (approximate). |
| **How many times** did `sku:42` appear? | 3 | `HINCRBY` (exact) or `CMS.QUERY` (approximate). |
| Which item has the **highest frequency**? | `sku:42` | Exact counter table/Sorted Set, or dedicated Top-K with verification. |

CMS answers **frequency for a known item**. It does not replace HyperLogLog for cardinality estimation, nor Bloom filter for probabilistic presence checks.

**Important:** `CMS.QUERY sketch "sku:42"` returns an **estimated** frequency for `sku:42`. It does not return a list of all items seen, because a sketch does not store that list.

## 3. How It Works: Width, Depth, and Min

A standard CMS has **`depth` rows**, each containing **`width` counter cells**. Each item maps via a dedicated hash function to one cell in **each row**.

```text
                   Count-Min Sketch

                       width = 6
             ┌────┬────┬────┬────┬────┬────┐
 hash_1(x) ->│  2 │  7 │  1 │  0 │  5 │  3 │  Row 1
             ├────┼────┼────┼────┼────┼────┤
 hash_2(x) ->│  0 │  3 │  6 │  4 │  1 │  2 │  Row 2
             ├────┼────┼────┼────┼────┼────┤
 hash_3(x) ->│  4 │  0 │  2 │  5 │  3 │  1 │  Row 3
             └────┴────┴────┴────┴────┴────┘

                       depth = 3
```

Numbers in the diagram illustrate structure only; real positions depend on hash functions and item content.

Conceptually, when receiving a new event with item `x` and non-negative weight `c`, CMS:

1. Computes column index of `x` in each row.
2. Increments the corresponding cell in every row by `c`.
3. On query for `x`, reads those cells and returns the **minimum value**.

```text
estimate(x) = min(counter[0][h0(x)],
                  counter[1][h1(x)],
                  ...,
                  counter[depth-1][h(x)])
```

### Why Take the Minimum?

Different items can experience **hash collisions** into the same cell. That cell then aggregates multiple items and can exceed `x`'s true frequency.

Suppose an item actually appeared 20 times, while its cells across three rows hold:

```text
Row 1: 26   (20 from x and 6 from collisions)
Row 2: 21   (20 from x and 1 from collisions)
Row 3: 24   (20 from x and 4 from collisions)
estimate(x) = min(26, 21, 24) = 21
```

The query estimates **21** when the true count is **20**. Taking `min` reduces collision inflation compared to averaging or summing the cells.

On streams with **non-negative** updates only and no counter overflow, standard CMS guarantees:

```text
trueFrequency(x) <= estimate(x)
```

It tends to **overestimate** due to collisions rather than having two-sided random error like many other algorithms. Keep this property in mind when using CMS to spot high-frequency candidates.

If a deployment permits **decrementing counters via negative increments**, or if counters overflow/saturate, the one-sided guarantee of the increment-only model **no longer applies mechanically**.

## 4. Error Bounds: Width Controls Drift Magnitude, Depth Controls Probability

In the standard CMS model with suitable hashes and non-negative updates, a common bound is:

```text
f(x) <= f_hat(x) <= f(x) + ε × T
                         with probability at least 1 - δ
```

Where:

- `f(x)`: true frequency of item `x`.
- `f_hat(x)`: estimated frequency from the sketch.
- `T`: **total updated event weight**, not distinct item count.
- `ε` (*error*): error factor governed by `width`.
- `δ` (*probability*): probability of exceeding the error bound, tied to `depth`.

Example:

```text
T = 1,000,000 events
ε = 0.001  (0.1% of total events)
δ = 0.01   (1% probability of failing the error bound above)

Additive error threshold: ε × T = 1,000 events
```

For an item with 20,000 real events, the statistical bound guarantees its estimate does not exceed 21,000 with at least 99% probability under those assumptions. It does **not** mean "every item is accurate within ±0.1% of that item's own count."

### Impact on Rare Items

If `T = 10,000,000` and `ε = 0.001`, additive drift can reach **10,000** within the stated bound. An item appearing 5 times can get an estimate far too inflated for decisions needing unit-level accuracy.

To distinguish items appearing dozens of times, pick a much smaller error, partition the domain, or keep exact counters for critical items.

### How Do Changing Width and Depth Affect Behavior?

- **Increasing width:** fewer collisions per row, shrinking error magnitude; uses more memory.
- **Increasing depth:** greater chance at least one row avoids heavy collision, reducing probability of large error; increases memory and hash/counter work per op.
- **Lowering error:** Redis typically allocates a larger width.
- **Lowering probability (δ):** Redis typically allocates a larger depth, aiming for a smaller failure chance.

`probability = 0.01` **does not mean CMS gets 1% of counts wrong**. It governs the chance of exceeding the requested error bound. Likewise, `error = 0.001` **does not guarantee** every item's estimate stays within 0.1% of its individual count.

## 5. Sizing via CMS.INITBYDIM and CMS.INITBYPROB

Redis offers two basic initialization commands.

### Option A — Specifying Explicit Dimensions

```redis
CMS.INITBYDIM lab:cms:dim 2000 5
CMS.INFO lab:cms:dim
```

Syntax:

```redis
CMS.INITBYDIM key width depth
```

Here, `width=2000` is counter cells per row and `depth=5` is row count. Choose this when you already have benchmarked dimensions, a strict memory budget, or need sketches with **identical dimensions for merging**.

### Option B — Specifying Target Error and Probability

```redis
CMS.INITBYPROB lab:cms:prob 0.001 0.01
CMS.INFO lab:cms:prob
```

Syntax:

```redis
CMS.INITBYPROB key error probability
```

Here, `error=0.001` corresponds to 0.1% of total update weight, and `probability=0.01` is the exceedance probability. Redis chooses internal dimensions from both thresholds. Do not assume resulting width/depth equal `2000 × 5` from the manual example; inspect `CMS.INFO`.

**Both initialization commands** return `OK` on success and error if the target key already exists. Never call `CMS.INITBYPROB` on every web request just to "ensure the sketch exists"; initialize during key/namespace provisioning with race handling.

### Estimating Counter RAM from Cell Count

In CMS implementations using **4-byte counters**, raw counter payload is roughly:

```text
memoryCounters = width × depth × 4 bytes
               = 2,000 × 5 × 4
               = 40,000 bytes (about 39.1 KiB)
```

This excludes key overhead, sketch metadata, and Redis allocator overhead. Newer Redis releases may support **configurable counter sizes** (such as 1/2/4/8 bytes starting in Redis 8.12 on supported builds), so never hardcode the 4-byte formula across every environment. Cell size affects max count limits and overflow behavior; check server version, creation options, and `CMS.INFO`.

If an application maintains 10,000 CMS keys, even 40 KB of raw counters per key totals ~**400 MB of raw counters** before metadata, TTL, and server overhead. Never call CMS "negligible memory" when creating sketches per millions of tenants/items.

## 6. Checking Redis CMS Support Before Running

`CMS.*` commands belong to probabilistic data capabilities. Depending on deployment, they come from RedisBloom, Redis Stack, or Redis with built-in support.

On test Redis:

```redis
INFO server
COMMAND INFO CMS.INITBYDIM CMS.INITBYPROB CMS.INCRBY CMS.QUERY CMS.MERGE CMS.INFO
```

If permitted, you can also inspect:

```redis
MODULE LIST
```

If `COMMAND INFO` shows CMS commands are absent, the connected server may lack support, or the distribution/version differs from expectations. Never swap `CMS.QUERY` for `GET` expecting plain Redis Strings to track frequencies. `MODULE LIST` is also not conclusive evidence on builds with integrated features.

Distinguish errors:

- **Unknown command:** server has not registered the required command.
- **NOPERM:** account ACL does not permit the command or key.
- **Missing key:** sketch has not been initialized yet.
- **Wrong type:** key holds another type; namespace collision or misuse.
- **Invalid parameter:** width, depth, error, probability, or increment invalid for the version.

Never escalate application privileges just to run `MODULE LIST` on a managed system. Use a diagnostic account with least privilege when checking.

## 7. CMS.INCRBY: Recording Item Frequencies

Syntax:

```redis
CMS.INCRBY key item increment [item increment ...]
```

The sketch **must be initialized beforehand**. One command can increment multiple items by corresponding integers. It returns a **list of estimated counts after update** matching input item order—not `OK` and not new-item count.

Example on a new key:

```redis
CMS.INITBYPROB lab:cms:views 0.001 0.01
CMS.INCRBY lab:cms:views sku:42 3
CMS.INCRBY lab:cms:views sku:77 2 sku:91 1
CMS.INCRBY lab:cms:views sku:42 4
CMS.QUERY lab:cms:views sku:42 sku:77 sku:91
```

In an ideal low-collision scenario, estimates are close to `7`, `2`, `1`. The number returned by `CMS.INCRBY ... sku:42 4` is the **current estimate after adding 4**, not necessarily `4`.

### When to Use Increments Greater Than 1?

If a stats batch reports `sku:42` had 1,000 views, you can send:

```redis
CMS.INCRBY lab:cms:views sku:42 1000
```

This applies weight 1,000 instead of 1,000 separate commands. Still, the batch must be aggregated **correctly per domain rules**; retrying the same batch increments frequencies again. CMS **does not deduplicate events or batches**.

### Negative Increments and Version Differences

The basic CMS model is **insert-only with non-negative increments**. Some newer Redis/CMS versions support negative increments or varied cell sizes; older versions reject negative increments. Thus:

1. **Do not assume** `CMS.INCRBY key item -1` works in every environment.
2. If decrementing/removing counts is needed, verify version/counter/underflow behavior in a test environment.
3. When decrements are used, **do not blindly apply** the "estimate never undercounts" guarantee of increment-only CMS.
4. If the business needs exact transaction edits/cancellations, prefer exact counters or rebuild the sketch from reliable event data.

For important data, check for **overflow/underflow** errors and avoid reporting an estimate as valid after an update fails.

## 8. CMS.QUERY: Reading Estimated Frequencies

Syntax:

```redis
CMS.QUERY key item [item ...]
```

Example:

```redis
CMS.QUERY lab:cms:views sku:42
CMS.QUERY lab:cms:views sku:42 sku:77 sku:91 sku:missing
```

The result is an array of integers in the exact order of queried items. On tiny datasets with negligible collisions, an unseen item may return `0`. **However, there is no guarantee unseen items always return `0`**: an unseen item can collide with updated items across every row and yield a positive estimate.

Thus:

- `CMS.QUERY > 0` **does not prove the item ever appeared**.
- `CMS.QUERY = 0` in an increment-only, non-overflowed model usually indicates no positive updates were recorded for that item, yet never replaces audit sources or security checks.
- Large numbers should be treated strictly as **estimates** before making costly business decisions.

There is no `CMS.GETALL` command to list items. To inspect top SKUs among candidates, the application must obtain candidate lists from a catalog, Set/Top-K, database table, or another event stream.

## 9. CMS.INFO: Inspecting Dimensions and Total Weight

```redis
CMS.INFO lab:cms:views
```

Core sketch metadata includes:

| Field | Meaning | Misconception to avoid |
| --- | --- | --- |
| `width` | Counter cells per row. | Not the number of stored items. |
| `depth` | Number of rows/hashes in the sketch. | Not query count. |
| `count` | Total update weight recorded in the sketch per implementation semantics. | **Not** distinct item count and not any single item's frequency. |

When using `CMS.INITBYPROB`, read `CMS.INFO` to see the **actual** width/depth chosen, then compute error bounds from total weight and estimate RAM usage. Versions supporting variable counter cell sizes may report corresponding fields as well.

Also inspect memory cost:

```redis
MEMORY USAGE lab:cms:views
INFO memory
INFO commandstats
```

`MEMORY USAGE` reflects Redis allocation for the sketch key; `INFO memory` reflects server-wide memory. Do not equate total RSS with `width × depth × 4` or treat `CMS.INFO count` as unique user count.

**Useful monitoring metrics:** width/depth, total weight, key memory, update error count, retry rate, p95/p99 latency, sketch count by tenant/period, TTL, and empirical error against a sampled exact counter.

## 10. CMS.MERGE: Combining Frequencies Across Multiple Sources

Syntax:

```redis
CMS.MERGE destination numKeys source [source ...] [WEIGHTS weight ...]
```

`CMS.MERGE` combines counter tables across multiple sketches; it returns `OK` on success, **not** frequencies or item lists.

**Critical precondition:** all source sketches **and the destination sketch must already exist and share identical `width`/`depth`** per standard command semantics. Never skip initializing the destination assuming Redis creates it on merge. Standardize configuration across sketches meant to be merged.

Example:

```redis
CMS.INITBYDIM lab:cms:day1 2000 5
CMS.INITBYDIM lab:cms:day2 2000 5
CMS.INITBYDIM lab:cms:both 2000 5

CMS.INCRBY lab:cms:day1 sku:42 10 sku:77 4
CMS.INCRBY lab:cms:day2 sku:42 6 sku:91 2

CMS.MERGE lab:cms:both 2 lab:cms:day1 lab:cms:day2
CMS.QUERY lab:cms:both sku:42 sku:77 sku:91
CMS.INFO lab:cms:both
```

With negligible collisions, results approximate `sku:42 = 16`, `sku:77 = 4`, `sku:91 = 2`. That represents **total event counts per item** across two days, not distinct users over two days.

### WEIGHTS: Multiplying Source Weights

```redis
CMS.INITBYDIM lab:cms:weighted 2000 5
CMS.MERGE lab:cms:weighted 2 lab:cms:day1 lab:cms:day2 WEIGHTS 1 3
CMS.QUERY lab:cms:weighted sku:42
```

Here, day 2's weight is multiplied by 3 when combining counters. Without collisions, `sku:42` approximates `10 + 3 × 6 = 28`. This is a **weighted statistic**, no longer raw unweighted hit totals; use weights only when domain logic calls for them.

**Merge warnings:**

- `numKeys` must match source sketch count; `WEIGHTS` count must match source count.
- Dimension mismatches are rejected; `INITBYPROB` with identical arguments usually matches, though you should verify via `CMS.INFO`.
- If a destination sketch already contains data, check your version's exact overwrite/add semantics before generating multi-period reports. The cleanest pattern is a **freshly initialized, empty destination key** per rollup period.
- Never merge sources with overlapping time intervals without deduplication rules.
- Never expect to **subtract an old sketch from a total sketch** to get an exact sliding window.

In Redis Cluster, multi-key commands require compatible slot placement; see the Cluster section below.

## 11. CMS Does Not Automatically Discover Top-K or Heavy Hitters

Distinguish clearly:

```text
CMS.QUERY(key, "sku:42")       -> Frequency estimate for a known item
TOPK.LIST(key)                -> Candidate list of top items, on TopK-capable servers
ZREVRANGE(key, 0, 9, ...)     -> Top items from exact data in a Sorted Set
```

CMS does not maintain an individual item → counter map like Hash. It holds only shared counter tables across hashed items. Therefore, Redis has no direct way to dump all item names from a CMS.

### Identifying Candidates Above a Threshold

Suppose you want alerts on SKUs exceeding 10,000 daily views:

1. Obtain a **candidate SKU list** from a catalog, event stream, or separate Top-K tracker.
2. Run `CMS.QUERY` for those candidate SKUs.
3. If the estimate exceeds the threshold, flag as a **candidate needing verification**.
4. For decisions involving money or customer impact, verify against exact counters or source event data.

In an increment-only CMS, estimates can exceed reality due to collisions; thresholding on estimates alone can cause **false positives**. Conversely, if an estimate is genuinely below the threshold, the item cannot have a true frequency higher than that estimate under standard assumptions.

The **Top-K module** is purpose-built for tracking high-frequency candidates. **Sorted Sets** suit exact scoring via `ZINCRBY`, though member count and memory grow with distinct items. Choose structures per business requirements instead of forcing CMS onto all three tasks.

## 12. Key Design, TTL, and Time Windows

CMS has no built-in notion of "today," "this week," or "last 30 minutes." Each sketch simply summarizes updates sent to its **key**. To track statistics over time, structure key names and lifecycles accordingly.

Example:

```text
metrics:cms:views:tenant42:2026-11-28
metrics:cms:views:tenant42:2026-11-29
metrics:cms:views:tenant42:week-48
```

In a **1 key per day** design, the application:

- Picks the day using consistent business definitions and time zones.
- Initializes sketches with identical width/depth across days to allow merging.
- Sends `CMS.INCRBY` on events or idempotent pre-aggregated batches.
- Attaches TTL to **the entire sketch key**, not per item.
- Calls `CMS.MERGE` into a dedicated destination sketch for multi-day reports.

TTL example:

```redis
CMS.INITBYDIM lab:cms:ttl 2000 5
CMS.INCRBY lab:cms:ttl sku:42 1
EXPIRE lab:cms:ttl 172800
TTL lab:cms:ttl
```

Here 172,800 seconds equals **48 hours**. `EXPIRE` applies to **the entire sketch**; you cannot give `sku:42` and `sku:77` different TTLs inside one key. Do not expect `CMS.INCRBY` to auto-refresh TTL; set an explicit policy.

### Sliding Windows

A single cumulative "last 30 days" CMS key cannot drop a day once it leaves the window. Semantically safer options are **daily/hourly sketches** merged on demand for requested windows, or an exact/event store when continuous sliding windows with exact expiry are required.

With 30 keys per tenant, budget **total sketch count** and RAM. For very low-traffic tenants, a large per-day CMS can waste far more RAM than a small exact counter.

### Late-Arriving Events and Retries

If yesterday's event arrives today, standardize whether keys follow **event time** or **processing time**. If yesterday's sketch already expired, late writes may fail or require controlled re-initialization. If a batch retries after timeout, CMS can **double-count**. Plan event/batch-ID deduplication or keep rebuildable sources to preserve statistical quality.

## 13. Redis Cluster, Replication, and Durability

### Cluster Routes by Key

One CMS is **one Redis key**. Redis Cluster distributes keys by hash slot; cells inside a single sketch do not spread per item across multiple primaries. One key receiving hundreds of thousands of updates/sec can become a **hot key** regardless of cluster size.

If `CMS.MERGE` operates across multiple keys in Cluster, sources and destination must satisfy the command's multi-key slot constraints. You can use targeted hash tags:

```text
metrics:{tenant42}:cms:2026-11-28
metrics:{tenant42}:cms:2026-11-29
metrics:{tenant42}:cms:week-48
```

Keys sharing `{tenant42}` route to the same slot, allowing in-group merges. **Trade-off:** putting every day/window of a huge tenant into one slot concentrates load. Never put all tenants under one shared hash tag just to avoid `CROSSSLOT`.

If sketches are sharded across different slots by tenant or source, you cannot always simply add `CMS.QUERY` outputs from each shard and equate that with a merged sketch. Define proper aggregation because collision drift and weights vary per sketch.

### Replication and Persistence

CMS lives inside Redis; recovery characteristics depend on deployment, RDB/AOF settings, replication, and module/feature compatibility. Never treat CMS as an immutable audit store if running volatile cache configs. If a sketch is lost on failover or expiration, maintain a pipeline capable of **replaying/rebuilding** from a reliable event source.

Schedule backups/snapshots per analytics RPO/RTO and verify all nodes share compatible CMS reading support.

## 14. Java Integration: Prefer Client APIs with CMS Support

The Java ecosystem offers several Redis clients. **Never assume** every Lettuce or Jedis `RedisCommands` interface across all versions includes identical CMS methods. Redis CMS commands are specialized; use a client/module version with native support or a custom command API with explicit error handling.

Example with **Jedis** in versions supporting `cmsInitByProb`, `cmsIncrBy`, `cmsQuery`, and `cmsInfo`:

```java
import redis.clients.jedis.Jedis;
import java.util.List;
import java.util.Map;

public class RedisCountMinSketchExample {
    public static void main(String[] args) {
        // Run only against a test Redis with Count-Min Sketch.
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String key = "lab:cms:java-demo";

            // A new key must be initialized only once.
            jedis.cmsInitByProb(key, 0.001d, 0.01d);

            long afterSku42 = jedis.cmsIncrBy(key, "sku:42", 10L);
            jedis.cmsIncrBy(key, "sku:77", 4L);
            jedis.cmsIncrBy(key, "sku:42", 3L);

            List<Long> estimates = jedis.cmsQuery(key, "sku:42", "sku:77");
            Map<String, Object> info = jedis.cmsInfo(key);

            System.out.println("sku:42 after first batch ~ " + afterSku42);
            System.out.println("sku:42 estimate ~ " + estimates.get(0));
            System.out.println("sku:77 estimate ~ " + estimates.get(1));
            System.out.println("width=" + info.get("width"));
            System.out.println("depth=" + info.get("depth"));
            System.out.println("total count=" + info.get("count"));
        }
    }
}
```

**Analysis:**

- `afterSku42` is an **estimated count after update**, not proof that the transaction ran once.
- `cmsQuery` returns a list in the exact order of queried items.
- `cmsInfo` returns width/depth/count of the sketch, not item names.
- Re-running `main` on the same key makes `cmsInitByProb` error because the key already exists; the example targets a **fresh test key**.

In production, place **key initialization** in provisioning or race-safe orchestration; normal request handlers only send increments/queries after keys are ready.

### Essential Practices in a Real Java Service

1. **Canonicalize IDs:** `sku:42` differs from `SKU:42`, `42`, and reformatted codes. Use immutable identifiers and tenant namespaces.
2. **Define events:** should retried requests be counted again? Deduplicate by `eventId`, or are approximate hit stats acceptable?
3. **Validate inputs:** item length, batch size, increment bounds, tenant access, and API rate limits.
4. **Handle errors:** distinguish uninitialized keys, ACL denials, overflows, timeouts, and Redis Cluster redirects.
5. **Manage clients:** configure TLS, auth/ACL, connection pooling, and timeouts; never open a new client per HTTP request.
6. **Observe:** meter submitted events, batch retries, `CMS.INFO`, Redis memory, and exact samples to quantify true error.

CMS provides probabilistic statistics; **never** use it alone to enforce hard quotas, calculate bills, deduct inventory, or block user access.

## 15. Operations: Complexity, Memory, and Reliability

| Command | Typical cost | Notes |
| --- | --- | --- |
| `CMS.INITBYDIM` | Allocates sketch by width/depth. | Initialization op; never run per request. |
| `CMS.INITBYPROB` | Computes dimensions from thresholds then allocates. | Verify configuration and RAM cost. |
| `CMS.INCRBY` | Processes `M` items, updating `depth` cells each. | Batching cuts round trips, but huge increments can overflow. |
| `CMS.QUERY` | Processes `M` items, reading `depth` cells each. | Queries only known item lists. |
| `CMS.MERGE` | Combines equal-dimension source sketches. | Cost scales with source count and sketch size; adds target I/O and RAM. |
| `CMS.INFO` | Returns sketch metadata. | `count` is not distinct count. |

Redis documentation typically describes single-item CMS operations as near constant time for fixed sketch dimensions, though increasing depth touches more rows per item. For `CMS.MERGE`, many sources or wide/deep sketches still incur CPU/memory load. "O(1)" in distinct item count does not mean every CMS configuration has identical runtime.

### Checking Data and Latency

```redis
CMS.INFO lab:cms:views
MEMORY USAGE lab:cms:views
TTL lab:cms:views
INFO memory
INFO commandstats
```

Track **empirical error** by maintaining exact counters (Hash/SQL/event log) for a small sample of items and comparing `CMS.QUERY` across frequency tiers. Test rare and popular items, heavily *skewed* distributions, peak hours, and update/error scenarios.

Never use `CMS.INFO count` to dynamically resize an **already-populated sketch** without creating a new key: core structural parameters are locked at initialization. When lower error is needed, create a new sketch with larger dimensions and **replay from the event source**; you cannot simply expand a small sketch into a larger one and recover information already lost to collisions.

## 16. Common Errors and Troubleshooting

| Symptom | Cause or misconception | Resolution |
| --- | --- | --- |
| `CMS.INCRBY` reports missing key. | CMS does not auto-create like some String/Hash commands. | Initialize via `CMS.INITBYDIM` or `CMS.INITBYPROB`. |
| `CMS.INITBYPROB` fails on rerun. | Key already exists. | Initialize once; use fresh keys for tests; never delete prod data casually. |
| `CMS.QUERY` exceeds exact Hash. | Counter collisions cause overestimation. | Bound error by `ε × T`, raise width on new sketches. |
| `CMS.QUERY` returns positive for unseen item. | Item collided with other items in every row. | Never use CMS to certify membership. |
| `CMS.INFO count` read as unique users. | It is total update weight, not cardinality. | Use HyperLogLog or Set per use case. |
| Merge fails with unequal width/depth. | Sketches created with different dimensions. | Check `CMS.INFO`; create sources and dest with matching config. |
| `CMS.MERGE` reports missing key. | Source or destination uninitialized. | Initialize destination and all sources before merging. |
| `CMS.INCRBY` with negative value rejected. | Redis/CMS version unsupported or counter constraint. | Check compatibility; use exact model for exact decrements. |
| `CMS.INCRBY` reports overflow. | Counter cell hit version/cell-size limit. | Cap increments, choose larger cells/segmentation, plan rebuilds. |
| Lowering probability increases RAM. | Requires greater depth to lower failure probability. | Pick error/probability from stats SLO and RAM budget. |
| Hundreds of thousands of CMS keys fill RAM. | Each sketch allocates its own counter table/metadata. | Estimate `keys × bytes`, apply sensible retention. |
| Redis returns `unknown command CMS.QUERY`. | Server lacks Count-Min Sketch capability. | Check `COMMAND INFO`, Redis version/edition/module. |
| Last month's data still skews 30-day stats. | Total sketch never drops old contributions automatically. | Partition keys by period and re-merge exact windows. |
| Batch retries inflate counts. | CMS has no event deduplication. | Deduplicate in pipeline/event store; idempotent retries. |
| Cluster returns `CROSSSLOT` on merge. | Multi-key sketches sit in different slots. | Use intentional hash tags or alternative aggregation architecture. |
| Need top 10 URLs but CMS cannot list them. | CMS only queries known items. | Use Top-K tracker or candidate list plus verification. |

## 17. Lab Practice on Test Redis

Practice only with new keys prefixed `lab:`. Never delete or overwrite other keys that might belong to other users/workers.

### Exercise A — Initialize, Update, and Query

```redis
CMS.INITBYPROB lab:exercise:cms:a 0.001 0.01
CMS.INCRBY lab:exercise:cms:a page:home 100 page:course 20 page:search 5
CMS.INCRBY lab:exercise:cms:a page:home 50
CMS.QUERY lab:exercise:cms:a page:home page:course page:search page:missing
CMS.INFO lab:exercise:cms:a
```

Record `width`, `depth`, and `count`. Predict why `page:home` is usually close to 150 while avoiding claiming estimates are exact for every input. If `page:missing` returns positive, explain the collision cause.

### Exercise B — Varying Width and Depth

```redis
CMS.INITBYDIM lab:exercise:cms:small 20 2
CMS.INITBYDIM lab:exercise:cms:large 2000 5
CMS.INFO lab:exercise:cms:small
CMS.INFO lab:exercise:cms:large
MEMORY USAGE lab:exercise:cms:small
MEMORY USAGE lab:exercise:cms:large
```

Feed **the exact same set of items and weights** into both sketches using `CMS.INCRBY` or a test Java program. Compare `CMS.QUERY` against exact counters: the smaller sketch tends to collide more often. Because hashes and specific data dictate outcomes, do not expect every single item to show a large error.

### Exercise C — Merging Statistics Across Two Days

```redis
CMS.INITBYDIM lab:exercise:cms:day1 2000 5
CMS.INITBYDIM lab:exercise:cms:day2 2000 5
CMS.INITBYDIM lab:exercise:cms:merged 2000 5
CMS.INCRBY lab:exercise:cms:day1 x 30 y 10
CMS.INCRBY lab:exercise:cms:day2 x 20 z 5
CMS.MERGE lab:exercise:cms:merged 2 lab:exercise:cms:day1 lab:exercise:cms:day2
CMS.QUERY lab:exercise:cms:merged x y z
```

Expected under low collisions: `x ≈ 50`, `y ≈ 10`, `z ≈ 5`. Why does merging require identical width/depth? Why is this **summing event frequencies** rather than a cardinality union like HyperLogLog?

### Exercise D — Estimating Error Under Expected Load

A website serves 50 million page views/day and wants to find URLs with over 100,000 views. Choosing `error=0.001`, the error bound from total views is:

```text
ε × T = 0.001 × 50,000,000 = 50,000 views
```

Evaluate: could a URL with 60,000 real views be overestimated above 100,000 under heavy collision? For automated alerts or throttling, why must you verify with exact counts? Try a smaller error and compute the expected impact on width/RAM.

### Exercise E — Designing a TTL-Bounded Java Service

Design `GET /analytics/products/{sku}/frequency?day=...` and its view-ingestion pipeline. Specify:

- Key pattern isolating tenant/day.
- Sketch provisioning, TTL, and late-arriving event handling.
- SKU canonicalization and protecting batches from double-counting retries.
- Error/probability policy based on total traffic and detection thresholds.
- Redis Cluster compatibility and multi-day merging.
- When exact counters must be kept instead of trusting `CMS.QUERY` directly.

### Self-Check Questions

1. How does CMS differ from HyperLogLog `PFCOUNT` in the business question answered?
2. Why does `estimate(x)` take the **minimum value** across rows?
3. With increment-only updates, do collisions typically bias estimates higher or lower than true counts?
4. In `CMS.INITBYPROB`, what do `error` and `probability` represent?
5. If total weight increases 10× while `error` stays fixed, how does the theoretical additive error bound change?
6. Is `CMS.INFO count` the number of distinct items?
7. Can an item that never appeared return `CMS.QUERY > 0`?
8. Does `CMS.INCRBY key x 10` return the increment or the new estimate?
9. Why does `CMS.MERGE` require matching width/depth and a pre-created destination?
10. Can CMS list the top 10 items without an external candidate source?
11. When do negative increments invalidate standard theoretical guarantees?
12. Why is a sketch key's TTL not equivalent to a per-item TTL?
13. Does Redis Cluster automatically distribute cells of one CMS key across multiple primaries?
14. For access restriction or billing decisions, why should CMS never be used alone?

## 18. Key Takeaways

**Count-Min Sketch estimates the frequency of a known item** using a multi-row counter table and taking the **min** across rows to mitigate collisions. `width` controls error magnitude, `depth` controls exceedance probability, and theoretical error bounds depend on **total update weight** rather than just an item's individual frequency.

In Redis, **initialize** via `CMS.INITBYDIM` or `CMS.INITBYPROB`, **update** via `CMS.INCRBY`, **query** via `CMS.QUERY`, inspect config with `CMS.INFO`, and **combine** equal-sized sketches via `CMS.MERGE`. CMS does not list items, does not find top-K automatically, does not deduplicate events, and has no per-item TTL. Java integrations must verify server/client CMS support, handle retries, budget RAM, and benchmark error against exact data before driving critical decisions.

### References

- Redis Docs — [Count-min sketch](https://redis.io/docs/latest/develop/data-types/probabilistic/count-min-sketch/).
- Redis command reference — [CMS.INITBYDIM](https://redis.io/docs/latest/commands/cms.initbydim/), [CMS.INITBYPROB](https://redis.io/docs/latest/commands/cms.initbyprob/), [CMS.INCRBY](https://redis.io/docs/latest/commands/cms.incrby/), [CMS.QUERY](https://redis.io/docs/latest/commands/cms.query/), [CMS.MERGE](https://redis.io/docs/latest/commands/cms.merge/), [CMS.INFO](https://redis.io/docs/latest/commands/cms.info/).
- Redis Docs — [Java/Jedis probabilistic data types](https://redis.io/docs/latest/develop/clients/jedis/prob/) to check API versions and counter size changes.
