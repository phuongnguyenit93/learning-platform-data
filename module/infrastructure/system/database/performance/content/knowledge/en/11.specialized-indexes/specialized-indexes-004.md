# BRIN and Large Datasets Correlated with Physical Storage Location

For tables with hundreds of millions or billions of rows, a B-tree index can consume significant storage and add overhead to every write. If data is stored in an order closely correlated with a column—for example, new records are always appended chronologically—the database engine can use a much smaller index to skip most irrelevant data regions. In PostgreSQL, one option designed for this workload pattern is BRIN (Block Range INdex).

BRIN works well when a column's values correlate with the physical location of rows in the table. For instance, events inserted roughly in `occurred_at` order usually reside in nearby pages; a query searching for events within a time window can skip most older or newer page ranges. BRIN stores a summary per group of pages rather than storing one index entry per row.

Within **DATABASE_PERFORMANCE**, database performance optimization must rely on workload measurements, execution plans, statistics, and data access mechanics. This lesson explains how BRIN works, the role of physical correlation, how to choose the block range size, how summaries are maintained, and how to compare BRIN against B-tree or sequential scans using real metrics.

## 1. What Is BRIN and What Problem Does It Solve?

BRIN stands for Block Range INdex. A BRIN index stores summary information about contiguous groups of pages in a heap table. With the common `minmax` operator class, each range's summary contains the minimum and maximum column values within that range.

For example, an `events` table is loaded roughly in chronological order. Suppose every 128 data pages are grouped into one block range. BRIN might store:

| Page Range | Minimum `occurred_at` Value | Maximum `occurred_at` Value |
|---|---|---|
| 0–127 | 2026-01-01 00:00 | 2026-01-01 08:10 |
| 128–255 | 2026-01-01 08:10 | 2026-01-01 16:25 |
| 256–383 | 2026-01-01 16:25 | 2026-01-02 00:40 |
| 384–511 | 2026-01-02 00:40 | 2026-01-02 08:55 |

If a query looks for events during `2026-01-01`, BRIN can identify ranges guaranteed not to contain matching values and eliminate them. Ranges whose min/max interval overlaps the predicate are passed to the table access step to check actual rows.

BRIN does not store the exact location of every matching row. It identifies page ranges that potentially contain matching data. Therefore, results from BRIN are lossy at the block range level and require rechecking the predicate on the fetched rows.

### Which Tables Suit BRIN?

BRIN is generally useful when:

- The table is very large and spans many data pages.
- Column values have high correlation with the physical row order.
- Data is typically appended chronologically or by a monotonically increasing key.
- Queries filter by value ranges and need to read only a subset of data regions.
- Index storage and update overhead must stay low compared to a row-level index.

Typical examples include logs, events, telemetry, transaction history, sensor readings, or fact tables loaded in ordered batches.

BRIN is not the default choice for every large table. If values are scattered randomly across the entire table, each range's min/max summary may cover nearly the entire value domain. Very few ranges get eliminated and BRIN loses its advantage.

## 2. Correlation Between Values and Physical Location

The ability to prune block ranges depends on whether rows with nearby column values are stored close together. This property is called physical correlation.

### High Correlation

If a table is loaded in ascending `occurred_at` order, early pages generally hold older timestamps and later pages hold newer ones. Within each page range, the min/max span is relatively narrow. A query searching a specific day only needs to read a few neighboring ranges.

High correlation does not require ascending order. If data is stored in descending order, the correlation coefficient may be near -1 while the absolute correlation remains high. Both ascending and descending physical ordering allow BRIN to prune data ranges.

### Low Correlation

If data is written in random order, every block range may contain both very small and very large values. Min/max summaries across many ranges overlap over most of the value domain. A query for a narrow interval may still have to read many ranges.

For example, if each block range contains events from multiple years, its summary might span from 2020 to 2026. A query searching for events on a single day in 2024 cannot eliminate that range based on min/max alone.

### Inspecting Correlation Statistics in PostgreSQL

PostgreSQL provides a `correlation` field in the `pg_stats` view. You can inspect it as follows:

~~~sql
SELECT
    schemaname,
    tablename,
    attname,
    correlation
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'events'
  AND attname = 'occurred_at';
~~~

`correlation` describes the statistical correlation between the logical ordering of column values and the physical ordering of rows. Values near 1 or -1 indicate strong correlation; values near 0 indicate weak correlation.

This is a sampled statistic updated by `ANALYZE`. It is useful for initial assessment, but does not replace inspecting execution plans and actual pages read. A table can have good correlation in one region of data and poor correlation in another due to backfills, updates, or ingestion patterns.

## 3. Summary Structure and How BRIN Prunes Page Ranges

In PostgreSQL, BRIN manages summaries by block range. The index maintains a mapping structure to locate the summary corresponding to a page range and summary tuples describing the values within that range.

General query execution flow:

1. The optimizer determines that BRIN can support the filter predicate.
2. BRIN reads the summaries of relevant block ranges.
3. It compares the query predicate against each summary to identify ranges that might contain matching rows.
4. It eliminates ranges whose summary proves no match is possible.
5. It passes potentially matching ranges to a bitmap heap scan step.
6. The engine reads those data pages and rechecks the predicate on actual rows.

Conceptual diagram:

~~~text
Predicate: occurred_at within a time range
                    |
                    v
            Read BRIN summaries
                    |
          +---------+---------+
          |                   |
          v                   v
   Ranges proven        Potentially matching
   not to match                ranges
          |                   |
          v                   v
     Skip range        Bitmap Heap Scan
                              |
                              v
                      Recheck predicate
                              |
                              v
                     Return matching rows
~~~

### Why Can BRIN Be Much Smaller Than a B-tree?

A B-tree typically stores keys and row/page pointers at fine granularity. BRIN stores only a summary for a group of pages. If a table has hundreds of millions of rows and each summary represents many pages, the number of summaries is orders of magnitude smaller than the row count.

This gives BRIN a tiny footprint and low update cost. In exchange, however, BRIN cannot pinpoint individual rows directly from the index. Queries must still read potentially matching block ranges and recheck the condition.

### False Positives Are Normal

If a range's summary is `min = 10` and `max = 100`, a query searching for `value = 50` will select that range. Yet there might be zero rows in that range with value `50`. BRIN must still return the range because the summary lacks enough detail to prove no matching row exists.

This is a page-range-level false positive. It never produces wrong results because the predicate is rechecked against actual heap data. A high false positive rate increases the number of blocks read and CPU cost.

## 4. Minmax: Summaries by Minimum and Maximum Value

BRIN `minmax` stores min and max per block range. Given the predicate:

~~~sql
SELECT event_id, occurred_at, payload
FROM events
WHERE occurred_at >= TIMESTAMP '2026-04-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-04-02 00:00:00';
~~~

A block range whose `max` is less than the start of the interval or whose `min` is greater than the end of the interval can be eliminated. Remaining ranges are read for inspection.

`minmax` works well when values in each block range cluster within a narrow interval. That typically holds for data loaded chronologically, sequentially, or by an increasing key.

### When Minmax Loses Effectiveness

Suppose a block range covers 128 pages, but rows are loaded randomly from across the entire history. The summary might span from 2020 to 2026. A query searching a single day in 2024 still has to examine this range.

If most block ranges have min/max spanning the same broad domain, BRIN cannot eliminate many pages. The index stays small, but access efficiency is poor.

### Query Predicates Must Match the Operator Class

BRIN supports only operators provided by the data type's operator class. `minmax` typically supports comparisons such as equality, less-than, greater-than, and ranges for supported types.

To help the optimizer use the index, write predicates directly on the column using matching data types. For example, with timestamps:

~~~sql
WHERE occurred_at >= TIMESTAMP '2026-04-01'
  AND occurred_at <  TIMESTAMP '2026-04-02'
~~~

Using a half-open interval clearly defines day boundaries and avoids applying functions to every column value. An expression like `DATE(occurred_at) = ...` can make the index access path difficult to use without a matching expression index or specific support.

## 5. Minmax-Multi and Multi-Cluster Data

Some workloads have physical correlation, yet each block range holds several distinct clusters of values. For example, data is batch-loaded from multiple tenants or sensors; a page range may contain separated time intervals rather than one contiguous span.

`minmax-multi` stores multiple value ranges in the summary instead of just a single min and max. As a result, it can represent clustered data better and reduce false positives in certain cases.

Conceptual example:

| Block Range | Standard `minmax` | What `minmax-multi` Can Represent |
|---|---|---|
| A | 1–10,000 | 1–100, 4,900–5,100, 9,900–10,000 |
| B | 1–10,000 | 20–80, 6,000–6,100, 9,500–9,600 |

With standard `minmax`, a query looking for `5,000` must examine both range A and range B because min/max spans the full domain. With `minmax-multi`, the summary can eliminate range B because its stored sub-ranges do not intersect the query predicate.

The number of retained ranges is bounded; when there are too many clusters, the summary must still merge or widen intervals to control size. Thus `minmax-multi` can improve summary precision without eliminating false positives entirely.

Availability and operator class names depend on the PostgreSQL version and data type. Before using it, check available operator classes in your deployed version and measure on real data.

## 6. Creating a BRIN Index in PostgreSQL

Example creating a BRIN index on a timestamp column:

~~~sql
CREATE INDEX idx_events_occurred_at_brin
ON events
USING BRIN (occurred_at);
~~~

This statement uses the default operator class appropriate for the data type. PostgreSQL builds block range summaries as ranges are summarized.

You can configure `pages_per_range`:

~~~sql
CREATE INDEX idx_events_occurred_at_brin
ON events
USING BRIN (occurred_at)
WITH (pages_per_range = 64);
~~~

`pages_per_range` specifies how many heap pages are represented by one summary. Smaller values produce more summaries and usually describe data in finer detail, at the cost of a larger index. Larger values produce fewer summaries and a smaller index, at the cost of wider min/max intervals and potentially more false positives.

The default is typically 128 pages in PostgreSQL, though you should check your version and workload. Do not pick `pages_per_range` based solely on a fixed rule-of-thumb number.

### Considerations Before Creating

- Is the table large enough for the index size savings to matter?
- Does the column correlate with physical order?
- Do queries typically filter narrow ranges or read most of the table?
- Is data appended in order or frequently backfilled?
- Will update and delete rates quickly degrade summary selectivity?
- Does the block range size fit the row width and query pattern?

BRIN shows clear benefits when the table is large, data is ordered, and queries eliminate many block ranges. On small tables, a sequential scan may cost less.

## 7. Maintaining and Updating Summaries

Summaries must safely reflect the data within each block range. When new rows are written to new pages, a page range may not immediately have a summary until it is summarized. Unsummarized ranges must be scanned conservatively by the database engine, reducing range-pruning benefits.

### Automatic Summarization

BRIN supports the `autosummarize` option. It can be enabled when creating the index:

~~~sql
CREATE INDEX idx_events_occurred_at_brin
ON events
USING BRIN (occurred_at)
WITH (
    pages_per_range = 64,
    autosummarize = on
);
~~~

`autosummarize` requests the database engine to trigger summarization when a new block range fills up according to PostgreSQL's mechanism. Processing those requests depends on background workers (autovacuum) and configuration; do not assume a summary appears immediately after every `INSERT`.

### Manually Summarizing New Ranges

You can trigger summarization of new unsummarized ranges with:

~~~sql
SELECT brin_summarize_new_values(
    'idx_events_occurred_at_brin'
);
~~~

This function returns the number of block ranges summarized. It is useful after bulk data loads or when you want to ensure summaries are up to date before benchmarking a workload.

PostgreSQL also provides `brin_summarize_range` to summarize a specific range by block number. Specify the exact index and page range according to your version's documentation.

### When Old Data Is Updated or Loaded Out of Order

A `minmax` summary must cover all values in the range. If an old row is updated to a value far outside the current interval, the summary must expand so the row is never missed. This can make the range lose selectivity.

If the workload frequently inserts historical data into new physical locations, newer block ranges may contain scattered values. `minmax-multi` may help in some multi-cluster distributions, though improvement must be measured. When physical order is no longer preserved, revisit your ingestion strategy, partitioning, or table organization.

## 8. BRIN vs. B-tree: Choosing by Workload

BRIN and B-tree solve different access problems.

| Criterion | BRIN | B-tree |
|---|---|---|
| Structure | Summaries for block range groups | Keys and pointers at high granularity |
| Size | Very small on large tables | Larger, depending on row count and key width |
| Physical correlation | Critical for `minmax` | Usable even when data is not physically ordered by the key |
| Range queries | Good when the range maps to few block ranges | Good when the index range scan is selective |
| Single-key lookups | May have to read an entire block range and recheck | Usually better suited for point lookups |
| Result ordering | Does not provide key order like B-tree | Can return rows in key order |
| Write cost | Generally low | Generally higher due to maintaining per-key entries |
| False positives | Can be high due to range-level summaries | Locates matching rows much more precisely |
| Unique constraint | Cannot enforce uniqueness | Can support unique indexes |

### When BRIN Usually Fits

- Querying time ranges in log or event tables.
- Scanning a large slice while needing to eliminate many unrelated page segments.
- Append-only tables or data loaded roughly in key order.
- Reducing index storage footprint on very large tables.

### When B-tree Usually Fits

- Point lookup queries needing to fetch a few rows.
- Data lacking physical correlation with the filter column.
- Queries requiring `ORDER BY` on the key with a small `LIMIT`.
- Requiring a unique constraint.
- High-selectivity queries requiring exact row access.

You can use both BRIN and B-tree on the same table if a workload mixes query patterns. Evaluate storage, update, and maintenance costs across all indexes holistically.

## 9. Combining BRIN with Partitioning

On very large tables, partitioning and BRIN can complement each other.

For example, an `events` table is partitioned monthly by `occurred_at`. Partition pruning eliminates partitions that do not intersect the query's time range. Within each remaining partition, BRIN can further eliminate irrelevant block ranges.

~~~sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= TIMESTAMP '2026-04-01'
  AND occurred_at <  TIMESTAMP '2026-05-01';
~~~

The flow can be:

1. Partition pruning selects the April partition.
2. BRIN inside that partition identifies block ranges that may contain data.
3. Bitmap Heap Scan reads the selected pages.
4. The predicate is rechecked against actual rows.

Partitioning narrows the data scope at the partition level; BRIN narrows the scope at the block range level inside a partition. Both require compatible partition keys and query predicates to be effective.

Consider partition sizing carefully. Too many partitions increase management and planning overhead; oversized partitions may still benefit from indexes to prune internal data regions.

## 10. Reading Execution Plans to Verify BRIN

You cannot conclude BRIN is effective simply because index creation succeeded. Verify that the optimizer chooses it and that actual pages read decrease.

Example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= TIMESTAMP '2026-04-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-04-02 00:00:00';
~~~

A plan might look like:

~~~text
Bitmap Heap Scan on events
  Recheck Cond: (occurred_at >= ... AND occurred_at < ...)
  -> Bitmap Index Scan on idx_events_occurred_at_brin
       Index Cond: (occurred_at >= ... AND occurred_at < ...)
~~~

Fields to inspect:

- **Bitmap Index Scan:** confirms BRIN is used and shows how many rows/blocks are queued in the bitmap as reported by the plan.
- **Bitmap Heap Scan:** shows actual row counts, timing, and loops.
- **Recheck Cond:** the condition rechecked against heap tuples.
- **Rows Removed by Index Recheck:** number of rows read from heap pages that failed the condition on recheck.
- **Buffers:** buffer hits/reads and volume of pages accessed.
- **Planning Time and Execution Time:** separate planning cost from execution cost.

A BRIN scan can return many block ranges and have a large number of rows removed after recheck. That is not necessarily a correctness bug; it indicates the summary is not selective enough for that workload.

### Comparing Against Sequential Scan and B-tree

To evaluate properly, compare:

1. The plan using BRIN.
2. The plan using a B-tree if an appropriate access path exists.
3. A sequential scan when the fraction of data needed is large.

If you temporarily disable a scan type in a test session to inspect alternative plans, understand that changing planner settings does not reflect the system's default behavior. Never force planner knobs in production just to prove an index helps.

Measure with the same parameters, same dataset, same cache state, and comparable concurrency. A single faster run caused by warm cache is insufficient to conclude the new index is better.

## 11. Tuning `pages_per_range`

`pages_per_range` is one of the most important decisions when designing a BRIN index.

### Smaller Ranges

- More summaries are stored.
- Each summary covers fewer pages, so min/max intervals are usually narrower.
- Can eliminate more ranges when queries are selective.
- Larger index size and more summary maintenance work.

### Larger Ranges

- Fewer summaries are stored.
- The index is smaller.
- Summaries cover wider data intervals.
- Can produce more false positives and require reading more heap pages.

No single value fits every table. Test a few configurations on a data copy or staging environment, then compare:

- Index size.
- Number of block ranges selected.
- Number of heap blocks read.
- Rows Removed by Index Recheck.
- Buffers read/hit.
- Execution time and CPU.
- `INSERT` cost and summary update overhead.

If data is loaded in very strict order, a large range can still work well. If each region contains multiple value clusters, a smaller range or `minmax-multi` may improve pruning.

## 12. Large Event Table Design Example

A telemetry ingestion system has an `events` table with these columns:

~~~sql
CREATE TABLE events (
    event_id      bigint,
    occurred_at   timestamptz NOT NULL,
    source_id     bigint NOT NULL,
    event_type    text NOT NULL,
    payload       jsonb
);
~~~

Data is primarily written continuously in `occurred_at` order. Most queries fetch events over a time window, occasionally filtering further by `source_id` or `event_type`.

### Creating BRIN on Timestamp

~~~sql
CREATE INDEX idx_events_occurred_at_brin
ON events
USING BRIN (occurred_at)
WITH (
    pages_per_range = 64,
    autosummarize = on
);
~~~

After creating the index and gathering statistics:

~~~sql
ANALYZE events;
~~~

You can check `correlation` in `pg_stats`, then run representative queries with `EXPLAIN (ANALYZE, BUFFERS)`.

### When Queries Also Filter `source_id`

~~~sql
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-04-02 00:00:00+00'
  AND source_id = 9001;
~~~

BRIN on `occurred_at` can eliminate unrelated time ranges. Within the remaining ranges, the engine further checks `source_id`. If queries filtering by `source_id` are highly selective and frequent, a separate B-tree or composite index may be needed.

Do not assume BRIN on timestamp replaces indexes for all predicates. A query filtering only `source_id` without a time condition may have to inspect most of the table via BRIN because time summaries cannot prune block ranges.

### Backfill Data

If the application frequently appends old historical data to the end of the table, newer block ranges will contain very old timestamps mixed with current timestamps. `minmax` summaries widen and lose selectivity. Re-measure correlation and false positives after backfill jobs; you may need to change ingestion strategy, use time-based partitioning, or evaluate `minmax-multi`.

## 13. Common Mistakes

- **Creating BRIN just because a table is huge:** if the column does not correlate with physical order, summaries may fail to prune any meaningful regions.
- **Confusing high correlation with strictly ascending data:** strong correlation can be ascending or descending; what matters is whether values cluster by page range.
- **Setting `pages_per_range` too large without measuring:** smaller index, but potentially far more heap blocks read.
- **Setting `pages_per_range` too small for every table:** more summaries inflate index size and maintenance cost without necessarily reducing runtime.
- **Forgetting summarization:** unsummarized new ranges reduce BRIN's pruning benefit.
- **Assuming BRIN returns exact rows:** BRIN selects candidate ranges and requires heap rechecks.
- **Using BRIN for point lookups or top-N `ORDER BY`:** B-tree is usually better if exact row lookup or key-ordered output is required.
- **Ignoring backfills and random updates:** new or modified data can widen min/max summaries.
- **Raising `work_mem` to fix everything:** memory cannot compensate for low physical correlation or overly wide summaries.
- **Evaluating from a single run:** caching, concurrent load, and parameter skew can distort results.
- **Treating BRIN and partitioning as mutually exclusive:** they can work together at two distinct levels of data pruning.

## 14. Evaluating BRIN for a Real Workload

You can apply the following sequence:

1. **Identify query patterns:** record filter predicates, value ranges, frequency, p50/p95/p99, and percentage of rows returned.
2. **Measure table scale:** row count, page count, heap size, and current index size.
3. **Check physical correlation:** inspect `pg_stats.correlation` after `ANALYZE` and understand how data is loaded.
4. **Analyze data mutation patterns:** do append-only writes, backfills, updates, deletes, or batch loads mix values?
5. **Choose operator class:** `minmax` for data with contiguous intervals per block; evaluate `minmax-multi` when each range has multiple value clusters and the version supports it.
6. **Choose `pages_per_range`:** test reasonable values trading off selectivity against index size.
7. **Create and summarize the index:** ensure new block ranges are summarized per operational policy.
8. **Read execution plans:** inspect `Bitmap Index Scan`, `Bitmap Heap Scan`, rechecks, heap blocks, and buffers.
9. **Compare access paths:** BRIN, B-tree, and sequential scan under the same workload.
10. **Measure side effects:** write latency, index size, maintenance overhead, and performance of other queries.
11. **Monitor post-deployment:** track correlation, percentage of selected blocks, rechecks, and latency as data grows.
12. **Re-evaluate when data shifts:** re-assess after large backfills, ingestion changes, or substantial growth.

## 15. Pre-Production Checklist for BRIN

- Table is large enough for BRIN to deliver meaningful space savings and range pruning.
- Indexed column correlates well with physical row order.
- Actual queries use operators supported by the BRIN operator class.
- New data has an appropriate summarization mechanism.
- `pages_per_range` was selected based on measurements.
- Execution plans actually use BRIN for target queries.
- Heap blocks read and false positives are within acceptable bounds.
- Compared against B-tree and sequential scans.
- Both read and write workloads were measured.
- Impact of backfills, updates, and deletes was evaluated.
- Monitoring is in place for correlation or selectivity drift.
- Baseline was recorded for post-deployment comparison.

## Conclusion

BRIN is a compact index for large tables when a column's values correlate with physical row location. Rather than storing an entry per row, BRIN stores summaries for block ranges and eliminates regions guaranteed not to contain matching data. `minmax` fits when each range has a narrow interval; `minmax-multi` can represent multiple value clusters better in supported workloads.

BRIN effectiveness depends on correlation, block range size, summary quality, query predicates, and how data continues to be loaded or updated. Inspect statistics, maintain summarization, read execution plans, and compare against B-trees or sequential scans under identical load conditions. That is how you verify whether BRIN genuinely reduces I/O and data access costs for your workload.
