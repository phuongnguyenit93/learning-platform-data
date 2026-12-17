# Limiting Scanned Data and Checking Engine Pushdown

> **Chapter:** Advanced Flux (2.x)  
> **Scope:** Reduce the amount of data InfluxDB must read, keep pushdown-eligible operations at the front of the Flux pipeline, identify where storage execution transitions to in-memory processing, and measure to verify optimizations on your exact InfluxDB 2.x version.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish data scanned, data transferred to the query engine, intermediate data, and data returned to the client.
2. Explain what pushdown is and why operator ordering in Flux affects the volume of data read from storage.
3. Narrow data early using bucket, time range, measurement, field, and tag filters.
4. Write predicates with static values to preserve pushdown opportunities; avoid inline calculations or string concatenation that disable filter pushdown.
5. Recognize that heavy functions like `map()`, `reduce()`, `join()`, `union()`, and `pivot()` should run after data has been narrowed or aggregated.
6. Choose pushdown patterns appropriate for the specific InfluxDB/Cloud TSM version rather than applying one generic function list to all releases.
7. Use the Flux profiler when supported, query logs, and controlled benchmarks to compare queries before and after optimization.
8. Distinguish a query returning few rows from a query actually scanning little data.

## 2. Why Limit Scanned Data?

A query can return only 100 rows yet still read millions of points before filtering, pivoting, or selecting the top 100. Final row count does not represent total execution cost.

For example, bucket `sensor_lab` stores one point per second for 2,000 sensors over 90 days. If a query scans the entire time span before filtering to one device, the system must read vastly more data than needed for a dashboard showing only the last 15 minutes.

Distinguish four metrics:

| Metric | Meaning | What to Optimize |
|---|---|---|
| Series/cardinality touched | Number of series or index entries involved in the query | Scope measurement and tag dimensions appropriately |
| Values/bytes scanned | Actual volume of data storage must read | Bound time range, fields, and series right at the source |
| Intermediate data | Rows/tables Flux holds and transforms in the query engine | Push down aggregates/filters; avoid heavy functions on large sets |
| Rows/bytes returned | Output sent to the client | Pick appropriate columns, resolution, and result limits |

These metrics are related but not interchangeable. For instance, `limit(n: 100)` makes the returned output small, yet placing it after a `map()` that forced the query to read and process millions of rows leaves scan costs high.

## 3. What Is Pushdown?

Pushdown is the ability to move a filter or transformation down to the data source/storage tier so it executes close to where data is stored. When an operation is pushed down, storage can prune series, blocks, or values before passing only the needed results up to the Flux query engine.

When a pipeline hits a function that cannot be pushed down, Flux may have to pull data from storage into memory to execute that function. Subsequent steps generally run on in-memory data rather than returning to storage-tier execution.

~~~mermaid
flowchart TD
    A["from(bucket)"] --> B["range + static filter"]
    B --> C["Storage filters/reads matching data"]
    C --> D["Passes needed data up to Flux"]
    D --> E{"Hits non-pushdown operator?"}
    E -->|No| F["Continue pushdown-eligible pipeline"]
    E -->|Yes| G["Flux processes in memory"]
    G --> H["map / reduce / join / pivot / custom logic"]
    F --> I["Result"]
    H --> I
~~~

Pushdown is not a toggleable keyword. It is a query planner decision based on the function, function combination, predicate, data source, and deployment version.

### 3.1. Pushdown does not mean every operation runs in storage

- Some functions can be pushed down independently.
- Some functions push down only within a specific combination.
- A function may push down in one release but not another.
- A `filter()` predicate may push down when its condition values are static, yet lose pushdown when the predicate performs inline calculations.
- Once data has been materialized into Flux memory, later functions do not automatically push back down to storage.

Therefore, treat pushdown as a property to verify on actual queries and exact versions—never something inferred solely from function names.

## 4. Basic Ordering to Reduce Data at the Source

In InfluxDB 2.x, a pipeline should generally begin with:

1. `from()` selecting the right bucket.
2. `range()` bounding the time span as early as possible.
3. `filter()` narrowing measurement, field, and required tags.
4. `group()` if series grouping must change and that combination supports pushdown.
5. An aggregate/selector with an eligible pushdown pattern.
6. Only afterward, transformations requiring in-memory Flux execution.

Example of a well-scoped query:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm" and
        r.device == "s17"
    )
~~~

The query narrows:

- Bucket to just the target sensor environment.
- Time range to 15 minutes.
- Measurement to `factory_sensor`.
- Field to `temperature_c`.
- Tags `site` to `hcm` and `device` to `s17`.

If a dashboard truly needs only the last 15 minutes, never use `range(start: -90d)` and rely on `limit()` to trim the end.

### 4.1. Bound time before any transformation

`range()` adds `_start` and `_stop` to the group key and defines the time span storage must query. The wider the time range, the more shards/blocks/points may be examined.

| Need | Example Time Range | Notes |
|---|---|---|
| Live operational status | `-5m`, `-15m` | Pick based on emission cadence and latency |
| Shift dashboard | Specific shift window | Use absolute start/stop for reproducible results |
| Daily report | One business day | Define timezone and day boundaries explicitly |
| Incident investigation | Span before/after incident | Widen only when comparison requires it |
| Long-term analysis | Weeks/months | Consider downsampling or rollup buckets |

A narrow time range alone will not make a query cheap if it still touches thousands of unnecessary series. Combine time range with measurement, field, and tag filters.

### 4.2. Select measurement, field, and tags intentionally

| Condition | Example | Desired Effect |
|---|---|---|
| Measurement | `r._measurement == "factory_sensor"` | Exclude unrelated measurements |
| Field key | `r._field == "temperature_c"` | Read only the required measurement metric |
| Tag `site` | `r.site == "hcm"` | Narrow series by site |
| Tag `device` | `r.device == "s17"` | Narrow down to the target device |

Tag values are usually helpful for selecting series via the index. However, an overly high-cardinality tag still enlarges the index and increases series management overhead. Pick tags along dimensions actually queried, such as `site`, `device_class`, `host`, or `interface`.

Conditions on `_value` differ from conditions on tags: `_value` is a measured field value, not a series identifier. A threshold like `r._value > 80.0` may have to be evaluated against read values; never assume it prunes series via the index. Measure with your running version's profiler and benchmarks.

## 5. Static Filter Values vs. Inline Calculations in Filters

InfluxData documentation notes that `filter()` preserves pushdown eligibility only when predicate parameter values are static in a way the planner supports. Inline string concatenation or arithmetic inside the predicate can prevent filter pushdown.

### 5.1. Example predicate with inline calculation

~~~flux
regionPrefix = "h"
regionSuffix = "cm"

from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r.site == regionPrefix + regionSuffix
    )
~~~

The string concatenation sits inside the predicate. This can block `filter()` pushdown, forcing post-`range()` data into Flux memory before filtering on `site`.

### 5.2. Evaluate the value before the predicate

~~~flux
region = "h" + "cm"

from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r.site == region
    )
~~~

Here string concatenation is computed beforehand; the predicate merely compares the tag against a precomputed value. This is the form recommended by Flux optimization docs to preserve pushdown eligibility.

### 5.3. Static predicates are not an absolute guarantee

Even when condition values are static, not every expression is pushed down in every release. Factors to verify:

- Column type filtered: measurement, field key, tag, or field value.
- Comparison operator: equality, inequality, regex, or AND/OR combinations.
- Whether the target value is a literal/static variable or computed inside the predicate.
- InfluxDB/Cloud TSM version and surrounding function combinations.
- Whether the actual query planner pushes the filter down to storage.

Prefer simple equality comparisons against tags, measurements, and field keys. When using regexes, `contains()`, custom functions, or multi-branch logic, re-check with the profiler rather than assuming parity with static filters.

## 6. Keeping Pushdown Patterns at the Front of the Pipeline

InfluxDB OSS v2 optimization docs list pushdown-eligible functions and combinations and recommend placing them at the beginning of the query. Example:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
    |> filter(fn: (r) => r._value > 80.0)
    |> top(n: 10)
~~~

Intent:

- Source, time range, filter, and group operations come first.
- `aggregateWindow()` reduces point count to one result per window/series.
- Threshold filtering and `top()` run on the aggregated dataset, which is far smaller than raw data.

The `from() |> range() |> filter() |> group() |> aggregateWindow()` pattern is noted by InfluxData as a pushdown pattern on supported deployments. Still, the specific aggregate function, `createEmpty`, group key, and release can affect planner decisions. Never treat this snippet as a guarantee that every operator runs in storage; verify empirically.

### 6.1. Why not put map() before filter()?

Inefficient example:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> map(fn: (r) => ({r with selected_site: r.site == "hcm"}))
    |> filter(fn: (r) => r.selected_site)
    |> aggregateWindow(every: 1h, fn: mean)
~~~

`map()` must read and construct new records for rows before `filter()` can eliminate unwanted sites. `map()` is a heavy function and not part of common pushdown patterns.

Rewritten:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) => r.site == "hcm")
    |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
    |> map(fn: (r) => ({r with quality_band: "hourly"}))
~~~

Filtering happens early; `map()` processes only downsampled outputs. If you only need to assign a constant column value, consider `set()` instead of `map()`.

## 7. Choosing set(), map(), and reduce() Based on Data Volume

### 7.1. set() for constant values

When assigning a static value to all rows, `set()` is generally more efficient than `map()`:

~~~flux
data
    |> set(key: "environment", value: "production")
~~~

Instead of:

~~~flux
data
    |> map(fn: (r) => ({r with environment: "production"}))
~~~

`set()` clearly expresses a fixed value. `map()` is appropriate when the new value is derived from row data, such as unit conversion or computing a column from existing fields.

### 7.2. map() only after narrowing

`map()` allocates a new output record for each row. With millions of input points, this can consume heavy CPU and memory. Place it after:

- A sufficiently narrow `range()`.
- Measurement/tag/field `filter()` calls.
- Appropriate aggregates or selectors.
- Group/table reductions if business logic allows.

### 7.3. reduce() only for genuinely custom logic

`reduce()` runs an accumulator across rows in each table. It is useful for custom aggregations, but usually more expensive than built-in aggregates such as `mean()`, `sum()`, `min()`, or `max()`.

If you need mean, sum, or count, use the built-in functions. Use `reduce()` only when requirements cannot be expressed with built-in aggregates/selectors and after benchmarking on near-production data.

## 8. Join, Union, and Pivot: Process Only After Shrinking Data

The following transformations typically require substantial memory/CPU:

| Function | Potential Cost | How to Reduce Input Data |
|---|---|---|
| `join()` | Pairs multiple streams by key; buffers and matches both sides | Filter each branch and aggregate before joining |
| `union()` | Combines multiple streams/tables | Union only the required subsets |
| `pivot()` | Turns rows into columns; can increase column count and memory | Filter fields/tags/time before pivoting |
| `map()` | Builds a new record per row | Use `set()` for static values; `map` after aggregating |
| `reduce()` | Iterates rows maintaining an accumulator | Prefer built-in aggregates |

Two-branch join example:

~~~flux
temperature =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "temperature_c" and
            r.site == "hcm"
        )
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

humidity =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "humidity_pct" and
            r.site == "hcm"
        )
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

join(
    tables: {temperature: temperature, humidity: humidity},
    on: ["_time", "site", "device"],
    method: "inner",
)
~~~

Both branches are filtered and downsampled before joining, feeding far fewer rows into the join than joining raw data. Ensure group keys, timestamps, and join columns are compatible; if window boundaries differ between branches, the join may fail to pair expected points.

## 9. aggregateWindow() and createEmpty

When downsampling over time, `aggregateWindow()` can dramatically shrink row counts passed to later stages. For dashboards/tasks needing only populated windows, set `createEmpty: false` to avoid generating unnecessary empty windows.

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
    )
~~~

Choose `every` based on the use case. Too small a window produces excessive outputs and window groups; too large a window hides short-term fluctuations. If business requirements demand displaying data-loss intervals, preserve missing-data semantics intentionally—never flip `createEmpty` merely because a benchmark ran faster.

## 10. Group Keys and Cardinality

The group key governs how many tables data splits into and which dimensions aggregates separate by. Retaining too many tags in the group key spawns many small tables; dropping required tags merges unrelated devices into a semantically wrong aggregate.

Example:

~~~flux
// One result per device
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

~~~flux
// One combined result per site
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Both queries may read the exact same time span yet produce different group counts and output row counts. When optimizing:

- Retain dimensions required for reporting.
- Drop unneeded tags from the group key after confirming semantics.
- Avoid tags with nearly unique per-event values unless querying by that dimension.
- Never confuse reducing group count with reducing scanned bytes; verify both with the profiler.

## 11. Window Length and Output Resolution

Excessively short window durations inflate window counts and boundary calculations. Over wide time ranges, this produces many tables/output rows even when each window holds only a few points.

| Time Range | Window | Approximate Intervals |
|---|---|---:|
| 24 hours | 1 minute | 1,440 |
| 24 hours | 5 minutes | 288 |
| 24 hours | 1 hour | 24 |
| 30 days | 1 minute | 43,200 |
| 30 days | 15 minutes | 2,880 |
| 30 days | 1 hour | 720 |

These are interval counts per group, not actual row counts. Total output size also depends on the number of series/groups and populated windows.

Pick window granularity matching consumer needs. Overview dashboards rarely need 1-second resolution; monthly reports should not pull raw 1-second points if suitably downsampled data exists.

## 12. Version-Dependent Pushdown Matrix

Current InfluxDB OSS v2 documentation lists pushdown-capable functions and combinations, such as `range()`, `filter()`, `group()`, `first()`, `last()`, `mean()`, `sum()`, `min()`, `max()`, `count()`, `window()`, and specific combinations among them. The docs also note that support differs between InfluxDB 2.10 and InfluxDB Cloud TSM; some combinations exist only in particular products or releases.

Documented combination examples include:

- `group() |> count()`
- `group() |> first()`
- `group() |> last()`
- `group() |> max()`
- `group() |> min()`
- `group() |> sum()`
- `sort() |> limit()`
- `window() |> count()`
- `window() |> first()`
- `window() |> last()`
- `window() |> max()`
- `window() |> min()`
- `window() |> sum()`

This list reflects documentation examples, not a guarantee that every combination executes storage-side across all versions. Specifically:

1. Check the exact InfluxDB OSS/Cloud version running.
2. Check the Flux version bundled with that release.
3. Consult the product's latest pushdown matrix.
4. Run profiler/benchmarks against real queries.
5. Save baseline measurements to detect regressions after upgrades.

### 12.1. Notes on aggregateWindow()

InfluxData added pushdown patterns for `aggregateWindow()`, including cases where `group()` precedes `aggregateWindow()` on supported deployments. Certain aggregates also execute using native implementations to lower Flux processing overhead.

However, support depends on release, aggregate function, group key, and options. `createEmpty: false` is usually efficient when empty windows are not needed. Never conclude from an old blog post or legacy benchmark that every `aggregateWindow()` call pushes down on your live server.

## 13. Measuring Performance: Profiler and Metrics to Inspect

The best way to verify whether a query reduces scans is to measure. When your deployment/version supports the Flux profiler, enable the query and operator profilers:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

The profiler appends profiling tables to query output. Fields you may observe:

| Profiler | Field | Meaning |
|---|---|---|
| Query | `TotalDuration` | Total execution duration |
| Query | `CompileDuration` | Flux compilation duration |
| Query | `QueueDuration` | Time spent waiting in queue |
| Query | `PlanDuration` | Query planning duration |
| Query | `ExecuteDuration` | Execution duration |
| Query | `MaxAllocated` | Peak allocated memory |
| Query | `TotalAllocated` | Total bytes allocated during the query |
| Query | `influxdb/scanned-values` | Number of values scanned from storage |
| Query | `influxdb/scanned-bytes` | Number of bytes scanned from storage |
| Query | `flux/query-plan` | Query plan details when available |
| Operator | `Type`, `Label` | Operation type and label |
| Operator | `Count` | Execution count of the operation |
| Operator | `MinDuration`, `MaxDuration` | Minimum/maximum duration |
| Operator | `DurationSum`, `MeanDuration` | Total and average duration |

Operations executed in the storage tier may appear consolidated as a single storage operation in the operator profile. This helps distinguish storage execution from in-memory Flux operators, though not every release exposes identical fields.

### 13.1. Verify profiler availability

OSS v2 Flux optimization docs show using `profiler`, while the `profiler` reference page maintains its own product/version support table. Do not assume `import "profiler"` is available in every v2 release or Cloud offering.

- Test on an environment matching your target version first.
- If importing fails as unsupported, do not label the query as a pushdown failure; use alternative benchmarks and metrics.
- Never confuse the query AST with the runtime execution plan. The AST describes script syntax/semantics, not which operators storage actually executed.
- Record server and Flux versions alongside saved profiling results.

## 14. Before-and-After Optimization Benchmarks

A useful benchmark preserves business output equivalence and alters one factor at a time to isolate impact.

### 14.1. Process

1. Select a fixed time range and representative set of series.
2. Save the baseline query, outputs, and execution time.
3. Record returned rows/bytes and, if available, scanned values/bytes.
4. Change one factor at a time: time range, static filter, operator order, grouping, or aggregation.
5. Re-run against the same dataset and server.
6. Repeat multiple times; compare median and p95 rather than cherry-picking the fastest run.
7. Compare output rows, scanned bytes, memory allocation, and latency together.
8. Verify both queries yield equivalent business results.

### 14.2. Example benchmark table

| Query Version | Scanned Bytes | Rows Returned | Max Memory | Median Latency | Notes |
|---|---:|---:|---:|---:|---|
| Baseline query | Record actual measurement | Record actual measurement | Record actual measurement | Record actual measurement | Baseline |
| Add narrow range | Record actual measurement | Record actual measurement | Record actual measurement | Record actual measurement | Check time-based scan reduction |
| Add static tag/field filter | Record actual measurement | Record actual measurement | Record actual measurement | Record actual measurement | Check series/field pruning |
| Move aggregate before map/join | Record actual measurement | Record actual measurement | Record actual measurement | Record actual measurement | Check intermediate data reduction |

Never fill in illustrative numbers as though they were experimental results. Record exact measurements from the environment, version, and dataset actually executed.

### 14.3. Controlling confounding variables

- Warm vs. cold caches can shift latency significantly.
- Query queues and concurrency affect queue wait times.
- Background compaction, ingest, and retention runs can vary measurements.
- Large returned payloads can make network/client serialization dominate even if scans are fast.
- Queries may compile/plan differently on first vs. subsequent runs.

Where possible, benchmark in a stable environment and note cache/load state. Never compare two queries run on different servers or time ranges and attribute improvements to pushdown.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| Using `limit(n: 10)` scans at most 10 points | `limit` may trim output only after large volumes were already read/processed |
| `filter()` always pushes down | Predicates and condition values must match planner and version support |
| Having `range()` means the query is optimized | Time range may still be too wide or touch excessive series |
| Filtering `_value` equals filtering tags | `_value` is a measured value; it does not inherently prune series from the index |
| `map()` before `filter()` makes no difference | `map()` can force data into memory before filtering runs |
| Every function on the pushdown list works on all v2 releases | Support matrices vary by release and data source |
| A query returning 20 rows only read 20 rows | It may have scanned millions of values before aggregating/limiting |
| The query profiler exists on every deployment | Availability must be checked per version/product |
| AST is the physical execution plan | AST represents script structure, not proof of runtime pushdown |

## 16. Practice Exercises

### Exercise 1 — Narrowing the time range

A dashboard query uses `range(start: -90d)` even though the chart displays only 30 minutes. Rewrite the query to read only the required span.

**Answer:** Use `range(start: -30m)` if the chart genuinely needs only the last 30 minutes; account for refresh intervals and ingest lag so sufficient data is included.

### Exercise 2 — Fixing an inline filter

Current predicate:

~~~flux
|> filter(fn: (r) => r.site == v.regionPrefix + v.regionSuffix)
~~~

Fix it to preserve pushdown eligibility.

**Answer:**

~~~flux
region = v.regionPrefix + v.regionSuffix

from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == region)
~~~

### Exercise 3 — Placing map in the right position

A query calls `map()` to tag all raw points before filtering by `site`. How should you reorder it?

**Answer:** Move measurement/tag/time filters upfront; aggregate if business logic allows; run `map` only on the narrowed results. If assigning only a static value, consider `set()`.

### Exercise 4 — Evaluating limit

A query returns 10 rows after `pivot()` and `top()`. Does that prove the query scanned only 10 points?

**Answer:** No. `pivot()` and `top()` may have processed a huge dataset. Measure scanned values/bytes and place source filters/aggregates early.

### Exercise 5 — Choosing group and aggregate

A dashboard needs 5-minute averages by `site` and `device`. Which query pattern can you use?

**Answer:** `from() |> range() |> filter() |> group(columns: ["site", "device"]) |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)`, then verify pushdown support on your running version.

### Exercise 6 — Reading the profiler

After optimization, returned rows are unchanged, while scanned bytes, `MaxAllocated`, and median latency all dropped sharply. What is a sound conclusion?

**Answer:** The query reduced the data storage had to read and reduced query engine processing cost while preserving identical business output. Still verify on the same dataset/time range across multiple benchmark runs.

### Exercise 7 — Profiler fails to import

`import "profiler"` reports the package is unsupported on a deployment. Should you conclude the query has no pushdown?

**Answer:** No. Profiler availability is a separate matter. Use controlled benchmarks, available query logs/metrics, and test on a profiler-capable release if needed; never infer lack of pushdown solely because the package cannot be imported.

## 17. Deployment Checklist

- [ ] Bucket and time range match actual business needs.
- [ ] Measurement, field key, and tag filters appear early.
- [ ] Predicates avoid inline string concatenation/operators whenever values can be precomputed.
- [ ] `_value` filters are distinguished from index-based series tag filters.
- [ ] Pushdown candidates precede `map`, `reduce`, `join`, `union`, `pivot`, and custom functions.
- [ ] `group()` keeps required business dimensions and the pattern is supported on the current version.
- [ ] Aggregate/window resolution is not unnecessarily fine-grained.
- [ ] `createEmpty` aligns with missing-data semantics.
- [ ] Pushdown matrix verified against exact InfluxDB product/version.
- [ ] Scanned values/bytes measured where profiler is supported.
- [ ] Memory, execution time, output size, and business correctness compared.
- [ ] Baseline saved for regression checks after upgrades or schema changes.

## 18. Official References

1. [Optimize Flux queries — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
2. [Flux profiler package and query/operator statistics](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/profiler/).
3. [Flux filter() function](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
4. [Flux query basics: source, range, filters and transformations](https://docs.influxdata.com/flux/v0/get-started/query-basics/).
5. [Flux aggregateWindow() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/).
6. [InfluxDB API v2 — query and query AST endpoints](https://docs.influxdata.com/influxdb/v2/api/query/).
7. [InfluxData — Optimizations to aggregateWindow()](https://www.influxdata.com/blog/tldr-influxdb-tech-tips-optimizations-to-aggregatewindow/).
8. [InfluxData — How InfluxDB Cloud and Flux optimize storage-side aggregations](https://www.influxdata.com/blog/how-we-made-influxdb-cloud-and-flux-faster/).
9. [Flux function types and categories](https://docs.influxdata.com/flux/v0/function-types/).

**Key Takeaway:** Reduce scans by bounding source and time range first, filtering measurement/field/tags with suitable predicates, and applying supported pushdown patterns to aggregate before running heavy logic. Verify with scanned values/bytes, memory, and execution time on your exact version; a small final row count alone does not prove a query read little data.