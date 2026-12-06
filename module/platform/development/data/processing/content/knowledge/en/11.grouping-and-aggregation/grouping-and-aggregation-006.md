# Multi-Level Aggregation and Nested Grouping

A sales pipeline may need to report revenue by **region → city → category**, while also providing city totals, region totals, and a system-wide grand total. Using a single `groupBy` call only creates the leaf groups; accidentally summing detail rows together with subtotal rows double-counts the total. In streaming and distributed processing, this problem also touches result merge order, per-key state counts, time windows, late records, and failure recovery.

This lesson belongs to the **Grouping and Aggregation** chapter of the **DATA_PROCESSING** module. We will design multi-level aggregation with clear contracts, implement it using Java Collections and the Stream API, and connect it to normalization, filtering, transformation, deduplication, joining, batch/streaming/distributed processing, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **grouping key**, **leaf group**, **parent group**, **subtotal**, and **grand total**.
2. Design nested group structures and multi-level aggregation using Java Collections and the Stream API.
3. Distinguish **multi-field grouping** from **multi-level reporting** and `ROLLUP`, `GROUPING SETS`, and `CUBE`.
4. Determine which measures can be summed directly and which require intermediate state or special handling.
5. Choose partial aggregation approaches in batch and distributed systems to curb shuffles, hot keys, and memory usage.
6. Organize per-key/window state in streaming, handling late events, retries, and checkpoints.
7. Verify subtotals, grand totals, grouping key uniqueness, and result reproducibility.

## 2. Running Example: Region → City → Category

Suppose the system has **six valid sales events**, each counted once, with amounts stored in the smallest unit (`amountCents`):

| `orderId` | Region | City | Category | `amountCents` |
|---|---|---|---|---:|
| O-01 | BAC | HA_NOI | PHONE | 1,000 |
| O-02 | BAC | HA_NOI | LAPTOP | 3,000 |
| O-03 | BAC | HAI_PHONG | PHONE | 500 |
| O-04 | NAM | TP_HCM | PHONE | 2,000 |
| O-05 | NAM | TP_HCM | LAPTOP | 4,000 |
| O-06 | NAM | CAN_THO | PHONE | 1,500 |
| **Total** | | | | **12,000** |

If the report only needs one row per `(region, city, category)` tuple, there are **six leaf groups**. When presenting hierarchically, we compute the upper levels as well:

```text
System grand total: 12,000 (6 orders)
├── BAC: 4,500 (3 orders)
│   ├── HA_NOI: 4,000 (2 orders)
│   │   ├── PHONE: 1,000 (1 order)
│   │   └── LAPTOP: 3,000 (1 order)
│   └── HAI_PHONG: 500 (1 order)
│       └── PHONE: 500 (1 order)
└── NAM: 7,500 (3 orders)
    ├── TP_HCM: 6,000 (2 orders)
    │   ├── PHONE: 2,000 (1 order)
    │   └── LAPTOP: 4,000 (1 order)
    └── CAN_THO: 1,500 (1 order)
        └── PHONE: 1,500 (1 order)
```

Here:

- **Leaf group:** the full key `(region, city, category)`.
- **City-level subtotal:** combines all categories within `(region, city)`.
- **Region-level subtotal:** combines all cities within `region`.
- **Grand total:** combines all regions in the report scope.

A critical requirement is that **each source row belongs to exactly one leaf group** per the data contract. An order may be split into multiple valid detail lines if the data model is order-line grain; in that case, clarify whether the count measures **line count** or **distinct order count**. Those two numbers can differ.

## 3. Multi-Field Grouping vs. Multi-Level Aggregation

Consider three expressions:

```text
GROUP BY (region, city, category)  -> full three-dimensional leaf groups
GROUP BY (region, city)            -> city subtotals within each region
GROUP BY region                    -> region subtotals
```

Each expression generates a **different** set of groups. Calling `groupingBy(region, groupingBy(city, groupingBy(category)))` in Java builds a nested structure representing only the leaf groups; subtotals **do not automatically appear** as precomputed values. You must either walk the group tree to compute subtotals or run aggregations across multiple key sets.

### Hierarchies and Reporting Dimensions

In the example, `region → city → category` was chosen for convenient report presentation. However, **category is not semantically a child of city**: the same category exists across many cities. This is a **reporting grouping order**, not a parent–child relationship between business entities.

Changing the level order to `category → region → city` produces a different presentation. If the business needs **nationwide totals by category**, `region → city → category` and its prefix subtotals **do not generate** nationwide per-category totals; you must add the `(category)` grouping set.

### Nested Structures vs. Flat Keys

There are two representations:

| Representation | Key example | Best suited for |
|---|---|---|
| Tree `Map<region, Map<city, Map<category, Summary>>>` | `BAC → HA_NOI → PHONE` | Hierarchical navigation, tree display, branch-wise subtotaling |
| `Map<GroupKey, Summary>` with `record GroupKey(region, city, category)` | `(BAC, HA_NOI, PHONE)` | Partitioning, joining, state storage, writing flat output tables |

The two can be converted back and forth provided all key fields are preserved. Never build composite keys by string concatenation like `region + "|" + city` without strict escaping rules; using a `record` or structured type prevents key collisions.

## 4. Formally Defining the Aggregation

For the records belonging to a group `G`, two basic measures:

```text
count(G) = count of eligible records in G
sum(G)   = sum of amountCents of records in G
```

In the example:

```text
sum(BAC, HA_NOI, *) = 1,000 + 3,000 = 4,000
sum(BAC, *, *)      = 4,000 + 500 = 4,500
sum(*, *, *)        = 4,500 + 7,500 = 12,000
```

The `*` in the expressions above is **illustrative notation for “all values at this level”**, not a literal category code inserted into data. If real data contains the literal string `"*"`, distinguish it from subtotal rows using a **level/grouping flag field** rather than an ambiguous wildcard character.

### How Can Measures Be Rolled Up?

| Measure | Can roll up directly from child groups? | State needed to roll up accurately |
|---|---|---|
| `COUNT(*)` | Yes | `count`; sum child counts |
| `SUM(amount)` | Yes | `sum`; sum child sums |
| `MIN` / `MAX` | Yes | `min` / `max`; take min/max of child groups |
| `AVG(amount)` | **No** via unweighted mean of child AVGs | `sum` and `count` |
| Success rate | **No** via unweighted mean of child rates | `successCount` and `totalCount` |
| `COUNT(DISTINCT customerId)` | Not via sum of child distincts if a customer spans multiple groups | Key set, distributed distinct algorithm, or mergeable sketch |
| Exact median, percentiles | Cannot be derived from child medians | Sufficient data for recomputation or suitable summary structure |
| Top-k products | Cannot sum top-k lists as numbers | Candidates/ranks and counters mergeable per contract |

For example, in region BAC, HA_NOI has an average of `4,000/2 = 2,000` cents/order; HAI_PHONG has `500/1 = 500` cents/order. Averaging those two gives `1,250`, which is **wrong** for the region-wide average per order. The right calculation is:

```text
AVG(BAC) = (sum(HA_NOI) + sum(HAI_PHONG))
           / (count(HA_NOI) + count(HAI_PHONG))
         = (4,000 + 500) / (2 + 1)
         = 1,500 cents / order
```

Similarly, if customer X buys in both HA_NOI and HAI_PHONG, adding the two `COUNT(DISTINCT customerId)` values counts X twice. Non-additive measures require dedicated intermediate state contracts.

## 5. Java 17: Implementing Nested Grouping and Subtotals

The snippet below:

1. Defines an immutable `record Order` for normalized events.
2. Groups by **region → city → category** using nested `groupingBy` collectors.
3. Uses `Summary(count, amountCents)` to aggregate counts and amounts, with `Math.addExact` to catch overflow.
4. Traverses the leaf group tree to compute city subtotals, region subtotals, and the grand total **counting each level exactly once**.
5. Uses `TreeMap` so the example prints keys in deterministic order.

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class NestedGroupingDemo {
    record Order(
            String orderId,
            String region,
            String city,
            String category,
            long amountCents
    ) {}

    record Summary(long count, long amountCents) {
        static final Summary ZERO = new Summary(0L, 0L);

        Summary plus(Summary other) {
            return new Summary(
                    Math.addExact(count, other.count()),
                    Math.addExact(amountCents, other.amountCents())
            );
        }
    }

    static Summary contribution(Order order) {
        return new Summary(1L, order.amountCents());
    }

    static Map<String, Map<String, Map<String, Summary>>> groupLeaves(
            List<Order> orders
    ) {
        return orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.groupingBy(
                                Order::city,
                                TreeMap::new,
                                Collectors.groupingBy(
                                        Order::category,
                                        TreeMap::new,
                                        Collectors.reducing(
                                                Summary.ZERO,
                                                NestedGroupingDemo::contribution,
                                                Summary::plus
                                        )
                                )
                        )
                )
        );
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O-01", "BAC", "HA_NOI", "PHONE", 1000),
                new Order("O-02", "BAC", "HA_NOI", "LAPTOP", 3000),
                new Order("O-03", "BAC", "HAI_PHONG", "PHONE", 500),
                new Order("O-04", "NAM", "TP_HCM", "PHONE", 2000),
                new Order("O-05", "NAM", "TP_HCM", "LAPTOP", 4000),
                new Order("O-06", "NAM", "CAN_THO", "PHONE", 1500)
        );

        Map<String, Map<String, Map<String, Summary>>> leaves =
                groupLeaves(orders);

        Map<String, Map<String, Summary>> byRegionAndCity =
                new TreeMap<>();
        Map<String, Summary> byRegion = new TreeMap<>();
        Summary grandTotal = Summary.ZERO;

        for (var regionEntry : leaves.entrySet()) {
            Map<String, Summary> cityTotals = new TreeMap<>();
            Summary regionTotal = Summary.ZERO;

            for (var cityEntry : regionEntry.getValue().entrySet()) {
                Summary cityTotal = Summary.ZERO;
                for (Summary leaf : cityEntry.getValue().values()) {
                    cityTotal = cityTotal.plus(leaf);
                }

                cityTotals.put(cityEntry.getKey(), cityTotal);
                regionTotal = regionTotal.plus(cityTotal);
            }

            byRegionAndCity.put(regionEntry.getKey(), cityTotals);
            byRegion.put(regionEntry.getKey(), regionTotal);
            grandTotal = grandTotal.plus(regionTotal);
        }

        System.out.println("Details by city:");
        System.out.println(byRegionAndCity);
        System.out.println("Totals by region:");
        System.out.println(byRegion);
        System.out.println("Grand total:");
        System.out.println(grandTotal);
    }
}
```

Key output:

```text
Details by city:
{BAC={HAI_PHONG=Summary[count=1, amountCents=500],
      HA_NOI=Summary[count=2, amountCents=4000]},
 NAM={CAN_THO=Summary[count=1, amountCents=1500],
      TP_HCM=Summary[count=2, amountCents=6000]}}

Totals by region:
{BAC=Summary[count=3, amountCents=4500],
 NAM=Summary[count=3, amountCents=7500]}

Grand total:
Summary[count=6, amountCents=12000]
```

The output above is wrapped across lines for readability; `Map.toString()` prints on a single line. The invariants hold clearly: `4,500 + 7,500 = 12,000` and `3 + 3 = 6`.

### Why Keep Both `count` and `sum`?

`Summary` is a **mergeable accumulator**. From `(count, sum)` you can compute the average when `count > 0`. Rolling up from city to region only requires adding the two components. Storing only `average` at leaf groups makes rolling up across unequal group sizes impossible.

In the demo, `TreeMap` incurs `O(log G)` lookup/update cost for `G` groups in the relevant branch. If only lookup speed matters and key ordering is unnecessary, `HashMap` is usually preferable. Avoid collecting all records into a `List` per group when only `count`/`sum` are needed: `groupingBy(key, toList())` retains every input element, growing memory with `N` rather than primarily with group count.

### Flat Keys Instead of Nested Maps

When sending data over the network or storing keyed state, you can define:

```java
record GroupKey(String region, String city, String category) {}

Map<GroupKey, Long> amounts = orders.stream().collect(
        Collectors.groupingBy(
                order -> new GroupKey(
                        order.region(), order.city(), order.category()),
                Collectors.summingLong(Order::amountCents)
        )
);
```

This snippet lives in the same class scope with `Order` above. The flat structure matches the leaf-group level and **does not generate subtotals**. In production code, ensure key fields are non-null or apply missing-value policies before calling `groupingBy`, as this collector rejects `null` grouping keys.

## 6. Alternative Multi-Level Aggregation: `ROLLUP` and `GROUPING SETS` in SQL

Many SQL databases natively generate subtotal rows:

```sql
-- Example in PostgreSQL syntax.
SELECT
    region,
    city,
    category,
    COUNT(*) AS order_count,
    SUM(amount_cents) AS total_cents,
    GROUPING(region) AS region_aggregated,
    GROUPING(city) AS city_aggregated,
    GROUPING(category) AS category_aggregated
FROM orders
WHERE status = 'PAID'
GROUP BY ROLLUP (region, city, category)
ORDER BY
    GROUPING(region), region,
    GROUPING(city), city,
    GROUPING(category), category;
```

`ROLLUP(region, city, category)` produces four prefix-based grouping levels:

```text
(region, city, category)  -- leaf group
(region, city)            -- city subtotal
(region)                  -- region subtotal
()                        -- grand total
```

In subtotal rows, SQL typically outputs `NULL` for aggregated columns. However, `NULL` can also be a **real value in source data**. Therefore, use `GROUPING(column)` (or engine-specific equivalents) to distinguish “rolled up to a higher level” from “missing source data”. Never rely solely on `NULL` checks to identify subtotals.

**Warning when summing report outputs:** `ROLLUP` output contains **both detail rows and subtotals**. You cannot run `SUM(total_cents)` over all returned rows to get the system total, because each event appears at multiple levels. Filter to a single level, such as the grand total row or leaf rows only.

### Nationwide Category Totals Need Different Grouping Sets

`ROLLUP(region, city, category)` **does not** emit a nationwide `(category)` row. If you need totals per category across all regions and cities, declare the grouping sets explicitly:

```sql
SELECT
    region,
    city,
    category,
    COUNT(*) AS order_count,
    SUM(amount_cents) AS total_cents,
    GROUPING(region) AS region_aggregated,
    GROUPING(city) AS city_aggregated,
    GROUPING(category) AS category_aggregated
FROM orders
WHERE status = 'PAID'
GROUP BY GROUPING SETS (
    (region, city, category),
    (region, city),
    (region),
    (category),
    ()
);
```

On the sample dataset, the nationwide `(category = PHONE)` row has `5,000` cents from four orders; `(category = LAPTOP)` has `7,000` cents from two orders. This is **an alternative slice of the exact same data**, not additional money.

`CUBE` generates every subset of the grouping dimensions, which suits some multidimensional analytics yet explodes the number of grouping sets as dimensions grow. Avoid `CUBE` by default when reports need only a few specific levels; compute cost and output row counts can increase dramatically.

## 7. Avoiding Double Counting and Defining Data Grain

A subtle bug is **adding leaf groups together with parent groups**. For example:

```text
BAC / HA_NOI / PHONE = 1,000
BAC / HA_NOI / LAPTOP = 3,000
BAC / HA_NOI / ALL_CATEGORIES = 4,000
```

Summing all three produces `8,000` instead of `4,000`. The `ALL_CATEGORIES` row is a subtotal, not an independent transaction.

Include explicit fields in the output schema:

- `groupingLevel` or `GROUPING` flags to identify the aggregation level.
- Key fields for each level, keeping `null` for missing source data per contract.
- `metricCount`, `sumAmountCents`, and mergeable intermediate state.
- `windowStart`/`windowEnd` if aggregated by time window.
- `aggregationVersion` or rule version for reconciliation.

Using a subtotal label like `"ALL"` inside a key column causes collisions if real source data happens to have a category named `"ALL"`. Level flags avoid ambiguity and are safer for downstream consumers.

### Watch Out for Joins Before Aggregation

Suppose order `O-01` matches two category reference rows due to duplicate mappings. A one-to-many join turns one order into two rows, doubling `COUNT` and `SUM` at the leaf level and poisoning every subtotal above it. Check **join cardinality** and lookup uniqueness constraints before blaming the grouping logic.

Similarly, when a source replays the same `eventId`, the pipeline must deduplicate **before computing metrics** if the business requires each event to contribute once. Counting `order line`s by category also differs from counting distinct `orderId`s; define the measurement unit explicitly.

## 8. Partial Aggregation: Merging Distributed Results

For `COUNT` and `SUM`, state merging takes the form:

```text
Summary(count1, sum1) ⊕ Summary(count2, sum2)
  = Summary(count1 + count2, sum1 + sum2)
```

This addition is associative over safely representable ranges, with `Summary(0, 0)` as the identity element. Consequently, workers can aggregate **locally** and ship only intermediate states to be merged:

```mermaid
flowchart LR
    A[Files / events] --> B[Normalize, filter, and dedup]
    B --> C[Worker A: leaf partial]
    B --> D[Worker B: leaf partial]
    B --> E[Worker C: leaf partial]
    C --> F[Merge by leaf group key]
    D --> F
    E --> F
    F --> G[City totals]
    G --> H[Region totals]
    H --> I[Grand total]
    F --> J[Detail table]
    G --> J
    H --> J
    I --> J
```

**Example:** two workers hold subsets of `BAC/HA_NOI/PHONE` sales. Worker A has `Summary(2, 1,500)` and Worker B has `Summary(3, 3,000)`; the merger outputs `Summary(5, 4,500)`. There is no need to send all five orders over the network when only counts and sums are required.

Notably, **merging leaf groups first and rolling up afterward** keeps results easy to verify. If a worker emits both subtotals and leaf groups, the downstream merger must distinguish group levels to avoid double-adding. When optimizing further, you can compute multiple levels in one pass, provided every level is tagged and each input contributes once **per requested level**.

### Cost and Key Skew

Let `N` be record count and `G` be distinct leaf groups.

- With hash aggregation, expected state-update time is near `O(N)` and memory is near `O(G)`, excluding map overhead and auxiliary state.
- With a `TreeMap` hierarchy, per-key access/update is logarithmic and output follows key order, though not revenue order.
- With `groupingBy(key, toList())`, every record stays in group lists, potentially requiring `O(N)` memory.
- In distributed systems, shuffling all records by key can cost far more than transmitting **partial aggregates**. Still, a very hot key or huge parent group can bottleneck the merge or reporting step.

If one region accounts for most orders, the worker handling that region can overload. Splitting intermediate groups by `(region, shard)`, computing partial sums/counts, and merging by `region` is valid for additive metrics. For `COUNT(DISTINCT)` or order-sensitive aggregations, splitting and merging require specialized designs; never apply sum/count recipes mechanically.

## 9. Streaming: Multi-Level Grouping Over Time Windows

Batch jobs have a finite end; an unbounded stream **has no final grand total** unless a scope is defined. Typically, you aggregate **by window**, such as 5-minute or session windows, with state keys like:

```text
(windowStart, region, city, category) -> Summary(count, sum)
```

To produce subtotals, maintain level-specific keys:

```text
(windowStart, region, city) -> city subtotal
(windowStart, region)       -> region subtotal
(windowStart)               -> window total
```

If one state table stores multiple levels, include an explicit `groupingLevel` field. An incoming event updates its leaf group and can update subtotals directly, provided partial failures cannot leave some levels updated while others are missed.

### Event Time, Watermarks, and Allowed Lateness

Consider a tumbling window `[10:00, 10:05)` using **event time**. An event occurring at 10:04 but processed at 10:08 still belongs to the 10:00–10:05 window under the event-time contract, despite arriving late.

Streaming engines use watermarks and allowed-lateness policies to decide when to finalize or clean up window state. An accepted late event can:

1. Update the affected leaf group.
2. Update the corresponding city, region, and window subtotals.
3. Emit **updates/upserts/retractions** for previously published provisional results, depending on sink capabilities.

Do not update only the leaf group while leaving published subtotals stale. Once a window expires, apply a clear policy for too-late records: drop with logging, store for reconciliation, or run corrective backfills. A watermark is a progress heuristic, not an absolute guarantee that no late events remain.

### State Bounds and Backpressure

State entry count depends on **active keys across all levels** multiplied by open windows. A region with numerous cities/categories, or a catch-all `UNKNOWN` key for missing data, can severely skew state and load. Monitor:

- Leaf and subtotal group counts per window; state size and open window count.
- Throughput, consumer lag, downstream wait times, and checkpoint latency.
- Hot-group update rates and per-worker state sizes.
- Late event counts and result re-emission counts.

When downstream slows down, apply backpressure or bound in-flight records. Do not retain all raw records indefinitely just to compute subtotals that merge cleanly from compact state. When business needs exact historical re-emission, weigh durable state, retention periods, and window closing policies.

## 10. Combining Java Stream API with Multi-Stage Pipelines

Before grouping, pipelines typically pass through:

```text
Data source
  -> read / decode
  -> normalize region, city, category, amount
  -> validate schema
  -> filter by business conditions
  -> deduplicate by event key (if needed)
  -> join verified reference data
  -> leaf grouping and aggregation
  -> generate subtotals / additional grouping sets
  -> sort output and write report
```

Stage order can alter results. For example:

- **Normalize before `groupBy`:** `"Hà Nội"` and `" HA_NOI "` do not split into two groups once canonicalized.
- **Filter before aggregation:** when reporting paid orders only, keep cancelled orders out of state.
- **Deduplicate before count/sum:** prevent redeliveries from inflating revenue.
- **Join with verified cardinality:** prevent row multiplication from non-unique mapping tables.
- **Sort after aggregation:** rank regions by revenue descending; `TreeMap` sorted by region code does not rank by revenue.

### Parallel Execution Notes with Stream API

`Collectors.reducing` in the example uses an immutable `Summary`, avoiding shared-accumulator mutations. Even so, `parallelStream()` is not a distributed stream processor with state, watermarks, checkpoints, and backpressure. Benchmark parallel gains with real data; many small groups, encounter-order requirements, collector memory, and map-combining overhead can negate benefits.

Never share a mutable `HashMap` across a parallel `forEach` calling `merge` without proper synchronization. If using concurrent collectors, check ordering constraints, collector characteristics, and accumulator types rather than merely swapping in `ConcurrentHashMap`.

## 11. Designing Outputs for APIs or Reports

A flat table is often easier to transmit via APIs or store in analytical warehouses than nested `Map` trees. You can represent it as:

| `level` | `region` | `city` | `category` | `count` | `amountCents` |
|---|---|---|---|---:|---:|
| LEAF | BAC | HA_NOI | PHONE | 1 | 1,000 |
| LEAF | BAC | HA_NOI | LAPTOP | 1 | 3,000 |
| CITY | BAC | HA_NOI | *(all)* | 2 | 4,000 |
| REGION | BAC | *(all)* | *(all)* | 3 | 4,500 |
| REGION | NAM | *(all)* | *(all)* | 3 | 7,500 |
| GRAND | *(all)* | *(all)* | *(all)* | 6 | 12,000 |

In this table, *(all)* is purely visual notation for aggregated columns; in implementation, rely on `level` or grouping flags, distinguishing them from real `null`/`UNKNOWN` values. The rows above are **an excerpt of the report**, not every leaf and subtotal.

An API can return a nested tree with subtotal fields on parent nodes, provided documentation clearly notes that parent subtotals **include** child nodes. If a UI sums values across all levels, it will still double-count; schemas and contracts should steer consumers away from that mistake.

### Report Ordering

If the highest-revenue region should appear first, sort **`REGION`-level rows by amount descending**, breaking ties by region code. To rank categories within each city, sort within **each city branch**. `TreeMap` key ordering orders by key string, not by monetary rank.

## 12. Verifying Correctness

### Invariants on the Example Data

For six valid, non-duplicate orders:

```text
sumAmount(source) = 12,000

sum(leaf.amount) = 12,000
sum(CITY subtotal.amount) = 12,000
sum(REGION subtotal.amount) = 12,000
GRAND.amount = 12,000

sum(leaf.count) = 6
sum(CITY subtotal.count) = 6
sum(REGION subtotal.count) = 6
GRAND.count = 6
```

These totals match **when evaluated per level** forming a complete, non-overlapping partition of the same input set. Never sum totals **across levels**. When inputs are filtered, deduplicated, or multiplied by many-to-many joins, denominators and invariants must adjust to the exact contributing record set.

### Implementation Test Cases

| Test case | Expected behavior |
|---|---|
| No valid records | Grand total is zero if required by contract; empty leaf group list |
| Single record | One leaf, subtotals, and grand total equal that record's contribution |
| Multiple records with identical three keys | Leaf aggregates count/sum properly; no extra leaf created |
| City with multiple categories | City subtotal equals sum of categories in that city |
| Region with multiple cities | Region subtotal equals sum of city subtotals |
| Same city name in two regions | Distinguished by `(region, city)` composite key |
| Missing region/city/category code | Apply invalid/`UNKNOWN` policy cleanly; never merge by mistake |
| Amounts near `Long.MAX_VALUE` | `Math.addExact` detects overflow instead of returning wrong sums |
| Customer buying in two cities | Region-level `COUNT(DISTINCT customerId)` does not equal sum of city distincts |
| Duplicate join mapping | Detect abnormal row growth prior to aggregation |
| Partial aggregations from multiple workers | Merging by key matches single-worker output |
| Accepted late event | Updates leaf and **all affected subtotals**; sink stays consistent |
| Restart after failure/checkpoint | Does not double-add contributions or drop records |

### Cross-Checking Two Computation Paths

A practical verification technique computes the grand total **directly from the filtered/deduplicated source** and compares it against the grand total **rolled up from leaf groups**. On mismatch, check:

1. Were any records dropped or duplicated during joins?
2. Were all key aliases normalized consistently?
3. Was any group level double-counted or skipped during rollup?
4. Are there missing values, nulls, negative refunds, or overflows?
5. Did any worker or window apply a different mapping version, receive late events, or replay data?

For averages, compare `totalSum / totalCount` against the higher-level average derived from accumulators—**never** against the unweighted mean of child averages.

## 13. Common Mistakes

1. **Assuming nested `groupingBy` automatically computes subtotals.** It only builds the group structure; upper-level aggregation is a separate step.
2. **Summing leaf rows together with subtotals and grand totals.** Orders get counted multiple times.
3. **Rolling up averages by averaging child averages.** Fails when child group sizes differ.
4. **Summing child `COUNT(DISTINCT)` values.** Customers appearing in multiple groups get counted repeatedly.
5. **Using `"ALL"` or `null` to mark subtotals without level flags.** Collides with real source values.
6. **Confusing presentation hierarchy with all analytical dimensions.** `ROLLUP(region, city, category)` does not produce nationwide `category` totals.
7. **Using `groupingBy(toList())` when only sums/counts are needed.** Unnecessarily buffers all records.
8. **Ignoring key skew.** One hot region or category can bottleneck a worker or bloat state.
9. **Updating leaves on late events while forgetting subtotals.** Levels contradict one another.
10. **Updating state on retries without checkpoint/offset coordination.** Outputs get double-added.
11. **Assuming `TreeMap` sorts by total revenue.** It sorts by key, not by metric value.
12. **Skipping join cardinality checks or deduplication contracts.** Upstream bugs propagate up through every aggregation level.

## 14. Questions and Practice Exercises

**Exercise 1 — Computing subtotals.** From the six orders in Section 2, build the table for `(region, city, category)`, subtotals by `(region, city)`, by `region`, and grand total. Explain why summing every row of that combined table gives the wrong answer.

**Exercise 2 — Weighted average.** Region BAC has HA_NOI (2 orders, 4,000 cents) and HAI_PHONG (1 order, 500 cents). Compute the regional average per order in two ways and explain which is right.

**Exercise 3 — Non-additive distincts.** Customer X buys in HA_NOI and HAI_PHONG; customer Y buys only in HA_NOI. Compute distinct customers per city and per region, and explain why city distinct counts cannot be summed for the region.

**Exercise 4 — Choosing `GROUPING SETS`.** A report needs detail by `(region, city, category)`, region totals, and nationwide category totals, without city subtotals. Write the required grouping sets. Why is `ROLLUP(region, city, category)` alone insufficient?

**Exercise 5 — Java.** Modify `NestedGroupingDemo` to also compute `MIN(amountCents)` and `MAX(amountCents)` per group without storing the full list of orders. Describe the required accumulator and merge changes.

**Exercise 6 — Distributed.** Two workers each process half the data and emit partial `Summary` objects for `(BAC, HA_NOI, PHONE)`. Explain the merge, invariants to verify, and behavior if a partial is redelivered on retry.

**Exercise 7 — Streaming.** An event for window 10:00–10:05 arrives after provisional results have been emitted. List the state keys and output levels requiring updates, plus sink requirements to prevent stale subtotals from showing.

**Exercise 8 — Data quality.** A mapping table turns one source category into two rows due to a duplicate lookup key. Describe how leaf row counts, leaf sums, and subtotals are impacted, and propose a pre-grouping check.

## 15. Remember

**Multi-level aggregation** computes the same measures across **multiple key sets and scopes**. **Nested grouping** is one way to organize groups hierarchically for manipulation and presentation. The two are related yet distinct: building a tree of leaf groups does not automatically produce subtotals. In DATA_PROCESSING, explicitly define data grain, grouping keys, aggregation levels, valid merge operations, and time contracts; then apply `Map`/`groupingBy`, `ROLLUP`, or `GROUPING SETS` as needed.

For `SUM` and `COUNT`, mergeable intermediate states power subtotals, grand totals, and distributed partial aggregates efficiently. For `AVG`, distinct counts, medians, or top-k, retain sufficient state for accurate merging. Finally, verify each level **independently** against the same input set, monitor state/windows in streaming, and prevent retries, many-to-many joins, or hot keys from corrupting business results.
