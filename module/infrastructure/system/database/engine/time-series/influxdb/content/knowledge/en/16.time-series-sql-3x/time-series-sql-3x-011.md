# EXPLAIN, EXPLAIN ANALYZE, and Reading Supported Execution Plans

> **Chapter:** Time-Series SQL (3.x)  
> **Scope:** Using `EXPLAIN` to inspect how InfluxDB 3 plans to execute a query; using `EXPLAIN ANALYZE` to profile an actual query execution; reading logical plans, physical plans, scan nodes, filter pushdown, deduplication, aggregation, repartitioning, and runtime metrics. Distinguishing InfluxDB 3 SQL plans from InfluxQL `EXPLAIN`/`EXPLAIN ANALYZE`.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between logical plans, physical plans, and runtime metrics.
2. Choose between `EXPLAIN`, `EXPLAIN VERBOSE`, `EXPLAIN ANALYZE`, and `EXPLAIN ANALYZE VERBOSE`.
3. Understand that `EXPLAIN` does not execute the `SELECT` statement, whereas `EXPLAIN ANALYZE` runs the query to collect measurements.
4. Read tabular SQL plan outputs containing `plan_type` and `plan`.
5. Read a physical plan tree from leaf nodes up to the root node, following upward data flow.
6. Recognize `ParquetExec`, `RecordBatchesExec`, `DeduplicateExec`, `FilterExec`, `ProjectionExec`, `AggregateExec`, `RepartitionExec`, and `SortExec` nodes.
7. Use `output_rows`, `bytes_scanned`, `elapsed_compute`, pruning metrics, and scan timings to locate bottlenecks.
8. Distinguish SQL (DataFusion) plans from InfluxQL iterator/cursor plans.
9. Account for differences across InfluxDB 3 Core, Enterprise, and Cloud/Clustered services; never assume identical plan details across all editions.

## 2. Why Inspect Execution Plans?

A short SQL statement may still read many Parquet files, scan numerous row groups, deduplicate between persisted files and newly ingested data, shuffle rows across multiple partitions, and then aggregate or sort. Execution plans expose these operations.

For example, a dashboard fetching 15-minute average temperature per device:

~~~sql
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id
ORDER BY device_id;
~~~

The output may be only a few dozen rows. Yet if the engine reads many files, unnecessary columns, overlapping time spans, or sorts a large dataset before returning results, the query can still be slow.

Execution plans answer:

- Which data sources are read?
- Which columns are fetched from storage?
- Are time/tag predicates pushed down to the scan or filtered after reading?
- How many scan branches run in parallel?
- Is deduplication required between Parquet files and recently ingested data?
- Is aggregation split into partial and final stages?
- Are there expensive sort or repartition steps?
- How many rows are produced at each step and how long did it take?

Plans are diagnostic tools. They do not fix queries automatically, guarantee a particular plan is faster, or substitute for verifying business correctness.

## 3. Three Information Layers: Logical, Physical, and Runtime

| Layer | Question Answered | Typical Contents |
|---|---|---|
| Logical plan | Which logical operations is the SQL translated into? | `TableScan`, `Filter`, `Projection`, `Aggregate`, `Sort` |
| Physical plan | Which execution nodes implement those logical operations? | `ParquetExec`, `FilterExec`, `AggregateExec`, `RepartitionExec` |
| Runtime metrics | During execution, how much data did each step process and how long did it take? | `output_rows`, `bytes_scanned`, `elapsed_compute`, scan/open times |

Conceptual flow:

~~~mermaid
flowchart TD
    A["SQL statement"] --> B["Logical plan"]
    B --> C["Optimizer"]
    C --> D["Physical plan"]
    D --> E["Execute"]
    E --> F["Runtime metrics"]
    F --> G["Analyze scan, filter, aggregate, sort"]
~~~

The logical plan captures query intent after parsing and analysis. The physical plan shows which concrete nodes the engine intends to execute. Runtime metrics appear only when the query actually runs, such as with `EXPLAIN ANALYZE`.

Do not equate the logical plan with the physical plan. Two queries can share an identical logical plan while producing different physical plans depending on data, partitioning, ingest state, configuration, or engine version.

## 4. How Do EXPLAIN and EXPLAIN ANALYZE Differ?

### 4.1. EXPLAIN — Inspect the Plan Without Executing SELECT

In InfluxDB 3 SQL:

~~~sql
EXPLAIN
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id;
~~~

`EXPLAIN` returns the logical plan and physical plan. It does not execute the `SELECT`, so there are no actual runtime counters for that run. This is a low-cost first step to inspect how projection, filtering, scanning, aggregation, and sorting are planned.

### 4.2. EXPLAIN VERBOSE — Additional Plan Details

~~~sql
EXPLAIN VERBOSE
SELECT
    device_id,
    max(temperature_c) AS peak_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device_id;
~~~

`VERBOSE` requests expanded details. Output may include extra intermediate plan details and scanned file lists. Use it when standard plans are truncated or deeper investigation is needed. Verbose output can be lengthy and include internal file paths, so sanitize it before sharing externally.

### 4.3. EXPLAIN ANALYZE — Execute the Query and Measure Runtime

~~~sql
EXPLAIN ANALYZE
SELECT
    site,
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY site, device_id;
~~~

`EXPLAIN ANALYZE` executes the statement and returns the plan annotated with runtime metrics such as output row counts and processing times. This shows what the query actually did on current data.

### 4.4. EXPLAIN ANALYZE VERBOSE — Measure with Deep Details

~~~sql
EXPLAIN ANALYZE VERBOSE
SELECT
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY device_id
ORDER BY device_id;
~~~

This variant runs the query and returns runtime metrics, intermediate physical plans, and finer details such as scanned Parquet file paths. Use it to see which nodes the optimizer added or removed or to inspect file-level behavior.

### 4.5. Choosing the Right Command

| Purpose | Command | Executes SELECT? |
|---|---|---:|
| View logical and physical structure | `EXPLAIN` | No |
| View expanded plan details | `EXPLAIN VERBOSE` | No |
| Measure actual row counts and timings | `EXPLAIN ANALYZE` | Yes |
| Measure and inspect intermediate plans/file details | `EXPLAIN ANALYZE VERBOSE` | Yes |

**Operational warning:** `EXPLAIN ANALYZE` executes the query. Run it only on `SELECT` queries with bounded time ranges and controlled projections, especially against production data. Never treat it as a harmless "plan-only" check, and do not test heavy queries over deep history without estimating cost first.

## 5. Running EXPLAIN via CLI

With InfluxDB 3 Core, example using the CLI with a specified database:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "EXPLAIN
   SELECT device_id, avg(temperature_c)
   FROM factory_metrics
   WHERE time >= now() - INTERVAL '15 minutes'
   GROUP BY device_id"
~~~

Measuring runtime:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "EXPLAIN ANALYZE
   SELECT device_id, avg(temperature_c)
   FROM factory_metrics
   WHERE time >= now() - INTERVAL '15 minutes'
   GROUP BY device_id"
~~~

For InfluxDB 3 Enterprise, Core, and Cloud services, host, token, database, and API/query interfaces depend on the product. Use the exact endpoint/CLI/client documented for your deployment; do not copy Core's default host settings into Cloud.

When running InfluxQL on a CLI supporting a language flag, specify the dialect explicitly:

~~~bash
influxdb3 query \
  --database sensor_lab \
  --language influxql \
  'EXPLAIN SELECT MEAN("temperature_c") FROM "factory_metrics" WHERE time >= now() - 15m'
~~~

Do not mix SQL syntax like `INTERVAL '15 minutes'` into InfluxQL. InfluxQL uses duration literals like `15m` and produces a different plan format.

## 6. Reading an SQL EXPLAIN Report

SQL `EXPLAIN` output typically has two columns:

| plan_type | Meaning |
|---|---|
| `logical_plan` | Tree of logical operations |
| `physical_plan` | Tree of planned physical execution nodes |

Abbreviated example:

~~~text
plan_type       plan
logical_plan    Projection: device_id, AVG(temperature_c)
                  Aggregate: groupBy=[device_id]
                    TableScan: factory_metrics projection=[device_id, temperature_c]

physical_plan   ProjectionExec
                  AggregateExec: mode=FinalPartitioned
                    RepartitionExec: partitioning=Hash(device_id)
                      AggregateExec: mode=Partial
                        ParquetExec: projection=[device_id, temperature_c]
~~~

This illustrates the structure and is not a fixed output format across every release or dataset.

### 6.1. Reading the Tree Bottom-Up

Plans are typically printed as inverted trees:

- The deepest indented nodes are leaf nodes, where data reading starts.
- Data flows upward from leaves to parent nodes.
- The root node at the top represents the final step producing the output.

Do not read from the root downward as a sequential top-to-bottom list. To trace data flow, start at the scan nodes at the bottom and step upward node by node.

### 6.2. Logical Plan: Common Nodes

| Logical Node | Meaning | Questions to Ask |
|---|---|---|
| `TableScan` | Reads a table/measurement | Are time bounds and needed columns restricted? |
| `Filter` | Filters rows by predicates | Are time/tag predicates pushed near the scan? |
| `Projection` | Selects/computes output columns | Are unused columns being fetched? |
| `Aggregate` | `GROUP BY` and aggregate functions | Are the right dimensions grouped? |
| `Sort` | Sorts results | Is `ORDER BY` truly necessary? |

The logical plan shows how the engine interpreted your SQL. For instance, if the query aggregates `AVG` by `device_id`, look for `Aggregate` with the matching `groupBy`; if a `WHERE` filter is missing from the plan, recheck your SQL and predicate syntax.

## 7. Physical Plan: Data Reading and Processing Nodes

The physical plan shows how the engine intends to read storage and transform data batches.

### 7.1. ParquetExec — Reading Persisted Files

`ParquetExec` is the scan node reading data from Parquet files in object storage. This typically represents persisted historical data.

Key fields:

- `file_groups`: how files are grouped for processing; groups may be scanned in parallel.
- `projection`: list of columns the scan must read/emit.
- `predicate`: filter condition attached to the scan when supported by the planner.
- `pruning_predicate`: condition using file/row-group statistics to skip non-matching data.
- `output_ordering`: ordering that the scan can preserve.

If a query needs only `time`, `device_id`, and `temperature_c`, the projection should ask only for those columns. Running `SELECT *` on wide tables inflates column I/O and processing.

### 7.2. RecordBatchesExec — Recently Ingested Unpersisted Data

In plans containing this node, `RecordBatchesExec` reads newly ingested record batches not yet persisted to Parquet files. This is the near-real-time / leading-edge data path.

Seeing this node is not an error. A query often reads both simultaneously:

- Parquet files holding persisted data.
- Record batches holding recent data.

If the two sources span overlapping time ranges, the planner may insert a deduplication step before returning results.

### 7.3. DeduplicateExec — Handling Overlapping Time Ranges

`DeduplicateExec` removes duplicate records across scan sources that may overlap—such as Parquet files and unpersisted ingester data.

Do not conclude duplicate data was actually written merely because `DeduplicateExec` appears in the plan. It can be inserted when:

- Parquet files have overlapping time ranges.
- Newly ingested data overlaps time ranges in persisted files.
- The compactor has not yet merged multiple small/overlapping files.

If a plan contains many `DeduplicateExec` branches and runs slowly, inspect file overlap, compaction health, and compactor workload before blaming the SQL query.

### 7.4. FilterExec — Filtering Rows

`FilterExec` applies predicates to rows. Distinguish between:

- Filters shown inside the scan node: storage/scan can leverage predicates to limit data read.
- `FilterExec` sitting above the scan: a filtering step applied after the scan produced input rows.

A predicate can participate in scan pruning while also appearing in `FilterExec` to guarantee exact correctness. Thus, seeing `FilterExec` alone does not prove pushdown failed; also inspect `predicate`, `pruning_predicate`, and runtime metrics.

### 7.5. ProjectionExec — Selecting or Computing Columns

`ProjectionExec` produces the columns needed for the next stage. Compare the scan projection against your `SELECT` list:

- If the scan reads more columns than the output needs, check for `SELECT *`, expressions, or filter columns requiring them.
- Pushing projection down toward the scan reduces data passed through upstream nodes.
- Root-level projection usually builds the final output shape.

### 7.6. AggregateExec — Parallel Aggregation

`AggregateExec` commonly appears in multiple modes:

- `Partial`: each partition/stream computes partial aggregates.
- `FinalPartitioned`: merges partial results after rows are partitioned by group key.

The `Partial → Repartition → Final` pattern is normal parallel execution, not an error sign. When group counts or cardinality are very high, repartitioning and final aggregation costs can grow.

### 7.7. RepartitionExec — Redistributing Streams

`RepartitionExec` splits or redistributes data across partitions:

- `RoundRobinBatch`: distributes batches round-robin to increase parallelism.
- `Hash`: routes rows sharing the same group key to the same partition for keyed aggregation/joins.

Repartitioning enables parallel execution, though shuffling data consumes compute and bandwidth. If runtime metrics show high repartition/fetch times, inspect input row counts, group cardinality, and upstream steps.

### 7.8. SortExec and SortPreservingMergeExec

`SortExec` sorts data according to `ORDER BY`. `SortPreservingMergeExec` merges already-ordered streams into a globally ordered output.

Sorting large sets is expensive. Request `ORDER BY` only when consumers need sorted output; bound time ranges and projections before sorting. If storage already preserves a compatible sort order, the planner may preserve it instead of doing a full re-sort, though you must verify this in the actual plan.

### 7.9. UnionExec and EmptyExec

- `UnionExec` can combine parallel streams from multiple scan branches. It does not necessarily correspond to a user-written SQL `UNION`.
- `EmptyExec` can appear when no data matches the time range or predicates. This can be a valid empty result, not necessarily a query error.

## 8. Reading Runtime Metrics from EXPLAIN ANALYZE

SQL `EXPLAIN ANALYZE` attaches metrics to physical nodes. Metric names and availability can vary across versions, nodes, and products; not every plan shows every metric.

| Metric | Meaning | Diagnostic Use |
|---|---|---|
| `output_rows` | Rows emitted by the node | Spot steps producing excessive intermediate data |
| `elapsed_compute` | Compute time recorded for the node | Locate CPU-heavy nodes |
| `bytes_scanned` | Bytes scanned from storage | Estimate storage I/O volume |
| `row_groups_pruned_statistics` | Row groups skipped via statistics | Evaluate min/max metadata pruning |
| `row_groups_pruned_bloom_filter` | Row groups skipped via bloom filters | Check bloom pruning effectiveness when used |
| `page_index_rows_filtered` | Rows filtered via page index | Evaluate page-index filtering |
| `pushdown_rows_filtered` | Rows filtered by pushdown predicates | Inspect scan-level filtering |
| `time_elapsed_opening` | Time spent opening files/sources | Spot small-file overhead or object-store latency |
| `time_elapsed_processing` | Time spent processing | Separate processing from opening/scanning |
| `time_elapsed_scanning_total` | Recorded total scan time | Inspect data reading cost |
| `repart_time` | Repartitioning time | Spot redistribution overhead |
| `fetch_time` / `send_time` | Inter-stage data transfer times | Inspect cross-partition communication cost |
| `file_open_errors` / `file_scan_errors` | Errors opening or scanning files | Check storage health and file integrity |

### 8.1. Read Metrics Node by Node

Do not look solely at total query time. Check which node emits the most rows, reads the most bytes, spends the most time opening files, or spends heavily on repartition/sort.

For example:

- `ParquetExec` shows high `bytes_scanned`: the query reads lots of data; inspect time range, predicates, projection, and file/row-group pruning.
- `FilterExec` drops `output_rows` sharply relative to input: the filter is selective, yet if `bytes_scanned` remains high, investigate scan-level pruning.
- `AggregateExec` shrinks millions of input rows to a few hundred groups: aggregation reduces output size, though scan cost must still be evaluated separately.
- `SortExec` processes many output rows with high `elapsed_compute`: consider dropping `ORDER BY`, narrowing input, or trimming result width.
- `RepartitionExec` shows high `fetch_time`/`repart_time`: inspect input size, group keys, and parallelism.

### 8.2. Do Not Blindly Sum Node Timings

Nodes can execute in parallel or nested inside pipelines. Runtime metrics on parent and child nodes can reflect overlapping phases or distinct wait/read times. Never sum all `elapsed_compute` values to infer wall-clock latency unless metric documentation explicitly defines additivity.

Compare query-level elapsed time (if reported), individual nodes, row counts, and bytes scanned. Repeat benchmarks under consistent conditions before drawing conclusions.

### 8.3. File Lists May Be Truncated

`EXPLAIN` and `EXPLAIN ANALYZE` may truncate file lists when a query touches many files. Use `EXPLAIN ANALYZE VERBOSE` when full paths and intermediate plans are needed. Never treat a short printed file list as proof that the query read only a few files.

## 9. Walkthrough: Reading a Physical Plan

Suppose a query computing per-device averages produces this abbreviated plan:

~~~text
ProjectionExec
  AggregateExec: mode=FinalPartitioned, gby=[device_id]
    RepartitionExec: partitioning=Hash(device_id)
      AggregateExec: mode=Partial, gby=[device_id]
        FilterExec: site = 'hcm' AND time >= ...
          ParquetExec: projection=[device_id, site, time, temperature_c]
~~~

Reading bottom-up from leaf to root:

1. `ParquetExec` reads only the required columns from files.
2. `FilterExec` enforces the `site`/`time` condition if predicates were not fully satisfied at scan; also inspect `predicate`/`pruning_predicate` on `ParquetExec`.
3. `AggregateExec` `Partial` computes per-partition averages.
4. `RepartitionExec` hashes on `device_id` so rows for the same group meet in the same partition.
5. `AggregateExec` `FinalPartitioned` merges partial results.
6. `ProjectionExec` formats the final output columns.

If the plan instead shows multiple `ParquetExec` branches, `UnionExec`, and `DeduplicateExec`, the engine is combining persisted files with recent ingested data and resolving overlaps. Read each branch separately rather than assuming every node is a single-threaded sequential step.

## 10. Identifying Filter Pushdown and Data Pruning

A primary goal when reading plans is determining whether `WHERE` predicates let the scan skip unnecessary data or merely filter rows after reading them.

### 10.1. Projection Pruning

Projection pruning limits which columns are read:

~~~sql
SELECT time, device_id, temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm';
~~~

If the scan's `projection` lists only `time`, `device_id`, `temperature_c`, and `site`, the query avoids reading unrelated fields. If `projection` lists dozens or hundreds of columns, inspect your `SELECT` list, expressions, and predicates.

### 10.2. Predicate Pushdown and Pruning

In the physical plan, inspect `ParquetExec` properties:

- `predicate`: condition applied during scan.
- `pruning_predicate`: condition using metadata to skip unmatched files or row groups.
- `row_groups_pruned_statistics`: count of row groups skipped via statistics.
- `page_index_rows_filtered` and `pushdown_rows_filtered`: filtering counters when emitted by the engine.

For example, the logical plan may show full filters:

~~~text
TableScan: factory_metrics
  projection=[device_id, site, time, temperature_c]
  full_filters=[time >= ..., site = 'hcm']
~~~

This indicates the planner recognized the predicates. Still, to know how much data was actually skipped, check the physical plan and runtime metrics; logical filters alone do not prove low `bytes_scanned`.

### 10.3. FilterExec Does Not Automatically Mean Pushdown Failed

The engine may keep `FilterExec` to guarantee exact row-level compliance even after the scan used predicates/statistics to prune chunks. Inspect together:

1. `Filter` in the logical plan.
2. `predicate`/`pruning_predicate` on the scan node.
3. Number of pruned row groups.
4. `bytes_scanned` and `output_rows`.

If the scan lacks useful predicates/pruning and `FilterExec` receives large inputs, simplify predicates, tighten time ranges, and specify exact tags/fields; then re-run `EXPLAIN ANALYZE`.

## 11. Recognizing Common Bottlenecks

| Plan/Metric Symptom | Likely Cause | What to Check |
|---|---|---|
| Many `ParquetExec` / file groups | Wide time range, many small files, or many partitions | Narrow time range, inspect file layout and compaction |
| Many `RecordBatchesExec` | Query reading recent unpersisted ingester data | Often normal; correlate with latency and persist rate |
| Many `DeduplicateExec` | Files or ingester batches have overlapping time ranges | Check compaction, file overlap, and compactor workload |
| `projection` contains too many columns | `SELECT *` or query references many fields | Select only required columns |
| High `bytes_scanned`, low `output_rows` | Weakly selective filters or poor pruning | Check time predicates, tag predicates, projection, and pruning metrics |
| `SortExec` processes many rows | `ORDER BY` on large dataset | Drop sort if unneeded, filter data before sorting |
| `RepartitionExec` has high fetch/repart time | Large data shuffle or high group cardinality | Check group keys, input row count, and aggregation strategy |
| `AggregateExec` Final receives many groups | High cardinality or overly fine group dimensions | Verify whether all tag dimensions are truly needed in `GROUP BY` |
| `EmptyExec` | No data matches the query | Verify time range, table, tag values, and ingested data |
| Non-zero `file_open_errors`/`file_scan_errors` | File access or read failure | Check storage, permissions, file health, and logs |

Not every symptom stems from SQL. Small-file proliferation, lagging compaction, storage latency, or concurrent load may lie outside the query author's control.

### 11.1. DeduplicateExec Does Not Mean Duplicate Data Was Written

InfluxDB can read from multiple Parquet files with overlapping time ranges alongside unpersisted newly ingested data. `DeduplicateExec` resolves potential overlaps.

When you see this node:

- Check file counts and groups in `ParquetExec`.
- Check whether `RecordBatchesExec` participates.
- Inspect which branches sit beneath `DeduplicateExec`.
- Correlate with compaction status and ingest timing.

Never delete data or alter retention solely because `DeduplicateExec` appears in a plan.

### 11.2. Many Small Files Increase File-Opening Overhead

A query reading many small files can stall on opening files / object store requests even when total scanned bytes are modest. If `time_elapsed_opening` is high, check file counts, compaction, and data layout. In managed services, some compactor/cluster adjustments belong to the provider's operations.

### 11.3. Sort and Repartition Can Be Necessary Costs

Seeing `SortExec` or `RepartitionExec` does not automatically make a plan bad. `ORDER BY` demands sorted output; distributed aggregation must route matching group keys to the same partition. Compare input size, output size, and node timings before deciding whether optimization is worthwhile.

## 12. InfluxQL EXPLAIN and EXPLAIN ANALYZE Differ from SQL Plans

InfluxDB 3 supports both SQL and InfluxQL, yet the two dialects have distinct query engines and reporting formats. Do not interpret InfluxQL output using DataFusion physical-plan terminology.

### 12.1. InfluxQL EXPLAIN — Cost Summary

Example:

~~~sql
EXPLAIN
SELECT MEAN("usage_steal")
FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z';
~~~

InfluxQL `EXPLAIN` parses and plans, then prints an estimated cost summary. Reported items may include:

- Expressions evaluated.
- Auxiliary fields.
- Number of shards.
- Number of series.
- Cached values.
- Number of files.
- Number of blocks.
- Block sizes.

InfluxQL has no `JOIN`; thus InfluxQL query cost typically ties to total accessed series, iterators over TSM files, and TSM blocks scanned.

### 12.2. InfluxQL EXPLAIN ANALYZE — Runtime Tree

Example:

~~~sql
EXPLAIN ANALYZE
SELECT MEAN("usage_steal")
FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z';
~~~

InfluxQL `EXPLAIN ANALYZE` runs the `SELECT` and returns a performance/storage tree. Common fields include:

| Field | Meaning |
|---|---|
| `execution_time` | Query execution time, including reading data and iterator processing |
| `planning_time` | Query planning time |
| `total_time` | Reported sum of planning and execution times |
| `create_iterator` | Iterator creation/merging work on the local instance |
| `remote_iterator` | Iterators executed on remote nodes in InfluxDB Enterprise when applicable |
| `cursors_ref` | Reference cursors for `SELECT` with functions like `mean()`/`last()` |
| `cursors_aux` | Auxiliary cursors for simple projections |
| `cursors_cond` | Condition cursors for fields referenced in `WHERE` |
| `*_blocks_decoded` | Storage blocks decoded by data type |
| `*_blocks_size_bytes` | Byte size of decoded blocks |

InfluxQL `EXPLAIN ANALYZE` excludes result serialization into JSON/CSV. Thus `execution_time` in the report does not necessarily equal end-to-end client latency from request send to full response read.

### 12.3. Planning Time Can Also Be a Bottleneck

InfluxQL planning resolves time ranges and shards, selects series keys from indexes via tag predicates, groups series by `GROUP BY` dimensions, creates cursors/iterators, and merges them. Queries touching huge numbers of series keys can burn CPU and memory during planning even when scan time is modest.

If `planning_time` is high:

- Tighten tag predicates to reduce series keys.
- Check cardinality and `GROUP BY` dimensions.
- Avoid overly broad regex filters if unnecessary.
- Compare `planning_time` across queries with identical time ranges but varying tag filters.

### 12.4. Do Not Mix the Two Plan Formats

| Feature | SQL EXPLAIN in InfluxDB 3 | InfluxQL EXPLAIN in InfluxDB 3 |
|---|---|---|
| Query engine | SQL/DataFusion | Product's InfluxQL implementation |
| `EXPLAIN` output | Logical and physical plans | Cost summary: series, shards, files, blocks |
| `ANALYZE` output | Physical plan with node metrics | Runtime tree with iterators/cursors and decoded blocks |
| Node vocabulary | `ParquetExec`, `AggregateExec`, `SortExec`... | `create_iterator`, `cursor_ref`, `cursor_aux`... |
| Reading plans | Leaf nodes up to root node | Planning/execution breakdown and iterator/cursor tree |

InfluxQL in InfluxDB 3 is being refactored to work atop the v3 storage engine; feature-support docs note that some features remain under rollout. Check the feature matrix for your exact product/release rather than assuming every legacy InfluxQL query behaves identically.

## 13. Differences Across Products and Versions

Current InfluxData docs cover `EXPLAIN`/query-plan guidance across InfluxDB 3 Core, Enterprise, Cloud, Cloud Serverless, Cloud Dedicated, and Clustered. That does not mean every product shares identical APIs, limits, trace-logging permissions, or runtime metric granularity.

| Product | Notes |
|---|---|
| InfluxDB 3 Core | Supports SQL `EXPLAIN` and `EXPLAIN ANALYZE`; plans can show Parquet scans and recently ingested data |
| InfluxDB 3 Enterprise | Supports SQL plan analysis; multi-node deployments and object storage can yield plans differing from Core |
| InfluxDB 3 Cloud | Managed service built on Enterprise; follow Cloud-specific docs/APIs |
| Cloud Serverless | Includes analyze-query-plan guides; use service-specific API/query interface and database/bucket |
| Cloud Dedicated | Supports query plan analysis; customer access to trace logging may be restricted |
| Clustered | Supports query plan analysis; cluster and storage layout affect scan branches and parallelism |

Syntax pages do not state a single universal minimum version across all products. Record the exact product, server version, and client version; cross-check matching docs/release notes. When a metric field or node does not appear, never jump to the conclusion that the engine failed to optimize; that release may omit that metric or the query may not have triggered that node.

## 14. Workflow for Analyzing a Slow Query

### Step 1 — Record Baseline

Record the original query, database, product/version, time range, run timestamp, and client-observed latency.

### Step 2 — Run EXPLAIN

Inspect the logical plan and physical plan. Confirm table, projection, predicates, scan branches, aggregation, and sorting.

### Step 3 — Inspect Scan Nodes

Count `ParquetExec`/`RecordBatchesExec` nodes, file groups, projection, `predicate`, and `pruning_predicate`. Check for many small files or overlapping ranges.

### Step 4 — Run EXPLAIN ANALYZE with Controlled Scope

Measure `bytes_scanned`, `output_rows`, `elapsed_compute`, opening/scanning/processing times, repartitioning, and pruning metrics if available.

### Step 5 — Pinpoint High-Cost Nodes

Spot overly wide scans, post-scan filtering, deduplication, high-cardinality aggregation, or heavy sorting/repartitioning. Separate query cost from storage/compactor/cluster overhead.

### Step 6 — Change One Variable at a Time

For instance, add only a tag predicate, narrow only the time range, or remove only `ORDER BY`. Do not change multiple things simultaneously if you need to isolate what drove the improvement.

### Step 7 — Re-Measure and Compare

Hold the time range and dataset constant; execute multiple runs and compare median/P95. Cross-check output rows and values to confirm optimization did not alter business logic.

### Step 8 — Document Limitations

Record product/version, known cache state, concurrent load, unavailable metrics, and items requiring administrator/vendor investigation.

## 15. Practical Walkthrough: Optimizing a Metrics Query

### Initial Query

~~~sql
SELECT *
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 days'
ORDER BY time DESC;
~~~

Potential issues:

- Fetches all columns even when the dashboard needs only a few fields.
- Reads a long time range.
- Sorts the entire dataset.
- Applies no `site` or `device` filter.

### Narrowed Query

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

Next, run:

~~~sql
EXPLAIN
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

Once the plan looks reasonable, measure runtime:

~~~sql
EXPLAIN ANALYZE
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm'
  AND device_id = 's17'
ORDER BY time DESC;
~~~

Compare both runs:

- Did projection shrink to three columns?
- Does the Parquet scan touch fewer files/row groups?
- Do `predicate`/`pruning_predicate` include `time`/`site`/`device`?
- Did `bytes_scanned` drop?
- Is `SortExec` still needed, and how many rows does it process?
- Do the results retain the same meaning for the dashboard?

Never record fabricated latency numbers in documentation. Measurements must come from actual runs on your instance, dataset, and benchmark timestamp.

## 16. Self-Assessment Exercises

1. How does `EXPLAIN` differ from `EXPLAIN ANALYZE`?  
   **Answer:** `EXPLAIN` returns only the plan without executing the `SELECT`. `EXPLAIN ANALYZE` executes the query and captures runtime metrics.

2. Why read physical plans from leaves to root?  
   **Answer:** Data flow starts at leaf scan nodes and moves upward through processing nodes to the root emitting final output.

3. How do `ParquetExec` and `RecordBatchesExec` differ?  
   **Answer:** `ParquetExec` reads persisted data from Parquet files; `RecordBatchesExec` reads newly ingested unpersisted data when present in the plan.

4. Does seeing `DeduplicateExec` prove duplicate writes occurred?  
   **Answer:** No. It may be inserted when file/ingester ranges overlap and the engine must guarantee deduplicated output.

5. Why is `AggregateExec` `Partial` followed by `FinalPartitioned` normal?  
   **Answer:** The engine aggregates per partition first, repartitions by group key, and merges partial results for parallel execution.

6. Does the presence of `FilterExec` mean filter pushdown failed?  
   **Answer:** Not necessarily. Inspect `predicate`/`pruning_predicate` on scan nodes and runtime pruning metrics.

7. Why might `bytes_scanned` be low while elapsed time is high?  
   **Answer:** Opening many files, object-store latency, repartitioning, sorting, queueing, or compute overhead; inspect other metrics.

8. Does InfluxQL `EXPLAIN` return `logical_plan`/`physical_plan` like SQL?  
   **Answer:** No. InfluxQL `EXPLAIN` returns a cost summary; `EXPLAIN ANALYZE` returns an iterator/cursor runtime tree and block metrics.

9. Why shouldn't you sum every `elapsed_compute` to get total latency?  
   **Answer:** Nodes can run in parallel or overlap; summing node times does not necessarily equal wall-clock time.

## 17. Pre-Sign-Off Query Optimization Checklist

- [ ] Confirmed whether running SQL or InfluxQL.
- [ ] Recorded product and server version.
- [ ] Ran `EXPLAIN` first to inspect the plan without executing the query.
- [ ] Ran `EXPLAIN ANALYZE` only on `SELECT` queries with controlled time ranges and projections.
- [ ] Read logical plan and physical plan separately.
- [ ] Read the tree from leaf nodes upward to the root.
- [ ] Inspected scan nodes, file groups, projection, and predicates.
- [ ] Checked deduplication and overlap if present.
- [ ] Verified filtering/pruning and `bytes_scanned`.
- [ ] Checked `output_rows`, aggregation, repartition, and sort costs.
- [ ] Distinguished SQL/DataFusion metrics from InfluxQL iterator/cursor metrics.
- [ ] Verified business result equivalence before and after changes.
- [ ] Benchmarked across identical time ranges/datasets and documented conditions.
- [ ] Documented product/release limits and unavailable metrics.

## 18. Official References

1. [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
2. [InfluxDB 3 Enterprise — EXPLAIN command](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/explain/).
3. [InfluxDB 3 Cloud — EXPLAIN command](https://docs.influxdata.com/influxdb3/cloud/reference/sql/explain/).
4. [InfluxDB Cloud Serverless — Analyze a query plan](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/troubleshoot-and-optimize/analyze-query-plan/).
5. [InfluxDB Cloud Dedicated — Analyze a query plan](https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/analyze-query-plan/).
6. [InfluxDB Clustered — Analyze a query plan](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/analyze-query-plan/).
7. [InfluxDB 3 Core — InfluxQL EXPLAIN and EXPLAIN ANALYZE](https://docs.influxdata.com/influxdb3/core/reference/influxql/).
8. [InfluxDB 3 Enterprise — query data with SQL and InfluxQL](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/).
9. [Which InfluxDB 3 should I use? — supported products and query languages](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
10. [InfluxData — How to read InfluxDB 3 query plans](https://www.influxdata.com/blog/how-read-influxdb-3-query-plans/).

**Key Takeaway:** `EXPLAIN` shows how the engine plans to execute a query; `EXPLAIN ANALYZE` shows what execution actually did and what resources it consumed. Read scan nodes bottom-up, checking projection/predicates/pruning, overlap/deduplication, aggregation, repartitioning, and sorting. For InfluxQL, apply its own cost-summary and iterator/cursor interpretation rather than DataFusion SQL plan vocabulary. Always verify product/version and measure against your real workload before drawing conclusions.
