# Retention, Query Scope, and Resource Limits in InfluxDB 3 Core

> **Chapter:** InfluxDB 3 Engine  
> **Scope:** Three operational limit categories in InfluxDB 3 Core: database-level retention period, single-query time scope, and resource/structural budgets enforced by Core. This lesson explains the mechanism behind the ~72-hour query limit, how to split historical queries, how to plan retention, and how to monitor CPU, RAM, caches, query concurrency, and database/table/column limits.
>
> **Target outcomes:** Distinguish retained data from data readable in a single query; configure retention properly at database creation; avoid mistaking 72 hours for a write limit or retention limit; handle `query-file-limit` errors; and tune resources based on empirical measurements.

## 1. Three Types of Limits Not to Confuse

When operating InfluxDB 3 Core, the question "how long is data stored?" is not the same as "how far back can a single query read?" or "how many queries can the server handle?"

| Concept | What does it limit? | Primary mechanism in Core |
| --- | --- | --- |
| **Retention period** | Maximum age of points allowed to be queried in a database | Configured at database creation; checked against point timestamps |
| **Query time range** | Amount of historical data a single query can scan | Number of Parquet files the query plan is permitted to read |
| **Resource limits** | Concurrent work, memory, CPU, cache, and catalog size | `influxdb3 serve` flags alongside database/table/column caps |
| **Physical cleanup** | When expired files are deleted from storage | Retention enforcement and delete grace period |

For example, a database with 30-day retention still holds 30 days of data, yet a single query in Core can only scan roughly 72 hours by default. To analyze a full 30 days, applications must split into smaller time-range queries or use a platform suited to long-range historical queries.

~~~mermaid
flowchart TD
    A["Point written with timestamp"] --> B{"Timestamp within retention?"}
    B -->|"No"| C["No longer queryable"]
    B -->|"Yes"| D["Enters queryable data scope"]
    D --> E{"Query exceeds query-file-limit?"}
    E -->|"Yes"| F["Query errors / must narrow scope"]
    E -->|"No"| G["DataFusion executes query"]
    G --> H["Requires sufficient CPU, RAM, cache, and concurrency slots"]
~~~

In InfluxDB 3 Core, retention is applied at the database level. The `query-file-limit` depends on how many Parquet files a query must access. These two limits are independent.

---

## 2. Retention Period in InfluxDB 3 Core

### 2.1. Default Is Infinite (No Expiration)

If a database is created without specifying a retention period, data does not expire automatically. Retention can be set at database creation via CLI:

~~~bash
influxdb3 create database --retention-period 30d telemetry_hot
~~~

Or create a non-expiring database:

~~~bash
influxdb3 create database --retention-period none telemetry_archive
~~~

With the HTTP API, send a POST to `/api/v3/configure/database`:

~~~http
POST http://localhost:8181/api/v3/configure/database
Authorization: Bearer <ADMIN_TOKEN>
Content-Type: application/json

{
  "db": "telemetry_hot",
  "retention_period": "30d"
}
~~~

If `retention_period` is omitted, the database does not expire. The example above sets a 30-day retention period computed against each point's timestamp.

### 2.2. Retention Units and Meanings

| Value | Meaning |
| --- | --- |
| `1h` | 1 hour; practical documented minimum |
| `24h` | 24 hours |
| `7d` | 7 days |
| `4w` | 28 days |
| `1mo` | 30 days |
| `90d` | 90 days |
| `1y` | 365 days |
| `none` | Never expires |

`mo` and `y` are fixed-conversion units in retention: one month equals 30 days and one year equals 365 days. Do not treat them as calendar months or leap years.

Detailed retention docs list units `h`, `d`, `w`, `mo`, `y`, and note that minutes and seconds are unsupported; the database creation guide includes a passage listing `m`. For consistent behavior across releases, stick to units of one hour or greater and check your deployed binary's help output if minute granularity is needed.

### 2.3. A Value of `0` Does Not Mean Infinite

This is a critical difference between Core and expectations carried over from InfluxDB 1.x/2.x:

- In InfluxDB 3 Core, `0d` or `0h` means data expires immediately at query evaluation time.
- Use `none` for infinite retention.
- Do not migrate a `0d` setting from a legacy TSM system to Core without checking its meaning.

A database created with a `0` retention can render every point unqueryable. Never use `0` as a way to disable retention.

### 2.4. Retention Is Immutable After Database Creation

In InfluxDB 3 Core, the retention period is set only when creating a database. An existing database's retention cannot be updated afterward.

If database `telemetry_hot` has 30-day retention and business needs require 90 days, the procedure is:

1. Create a new database with 90-day retention.
2. Migrate or backfill the data to retain into the new database.
3. Verify point counts, time ranges, tags, and fields.
4. Cut writers/queries over to the new database per plan.
5. Delete the old database only after confirming data and applications work properly.

Example creating the target database:

~~~bash
influxdb3 create database --retention-period 90d telemetry_90d
~~~

Core has no `alter database` command to change retention after creation. InfluxDB 3 Enterprise supports updating retention and table-level retention; do not assume those capabilities exist in Core.

### 2.5. Retention Applies to the Point's Timestamp

Data age is calculated from the timestamp attached to each point, not when the client sends the request.

Example for a database with 30-day retention:

- Point timestamped 20 days ago: still within retention.
- Point timestamped 45 days ago: already outside retention.
- Re-sending a batch from 45 days ago does not make that data recent simply because the request just reached the server.

This matters especially for buffered gateways, disconnected devices, or backfill jobs. Points older than retention can be rejected on write; the write response may return `400 Bad Request` describing rejected points.

### 2.6. Query Expiration and Physical Deletion Happen at Different Times

Core filters expired points out of query results immediately per the retention period. However, files containing expired points may remain in storage for some time before being deleted or fully rewritten.

Documented default lifecycle parameters:

| Parameter | Default | Role |
| --- | --- | --- |
| `--retention-check-interval` | `30m` | Interval for checking and enforcing retention |
| `--delete-grace-period` | `24h` | Waiting period before permanently deleting data |

Thus, do not assume disk or object storage usage drops the instant points expire. If the goal is reclaiming space, watch cleanup and compaction; if the goal is compliance erasure, verify both query visibility and physical deletion per data governance procedures.

---

## 3. The ~72-Hour Query Range Limit

### 3.1. Core Is Optimized for Recent-Data Queries

Current InfluxDB 3 Core docs state that a single query's time range is limited to roughly 72 hours, applying to both recent and historical data. Core supports SQL and InfluxQL; InfluxDB 2.x's Flux is unsupported in Core.

Importantly, the 72-hour limit:

- Is not a retention period.
- Does not mean writes are restricted to the last 72 hours.
- Does not mean historical timestamps older than 72 hours are rejected.
- Is the range a single query can read efficiently under default file configuration.

InfluxData has explicitly noted that Core permits writing data with historical timestamps, while single-query time ranges remain hour-bounded due to how Parquet files are organized and accessed.

### 3.2. Why Does `query-file-limit` Produce a ~72-Hour Limit?

Core partitions data into time blocks and persists snapshotted data as Parquet files. Under default settings:

- `gen1-duration` is `10m`.
- Generation-1 files are organized by table and time block.
- `query-file-limit` defaults to `432` Parquet files per query.
- 432 blocks × 10 minutes equals 4,320 minutes, or 72 hours.

~~~mermaid
flowchart LR
    A["Data by timestamp"] --> B["10-minute blocks"]
    B --> C["Parquet files per table / block"]
    C --> D["Query plan selects files to read"]
    D --> E{"File count <= 432?"}
    E -->|"Yes"| F["Execute"]
    E -->|"No"| G["Return query-file-limit exceeded error"]
~~~

72 hours is an approximate conversion from those two defaults, not a guarantee every query succeeds up to 72 hours. A query can hit the limit earlier depending on how many tables/files it touches, how data was ingested, and actual file counts in time blocks.

### 3.3. `query-file-limit` Is a File Limit, Not a Hard Hour Cap

Parameters:

- CLI: `--query-file-limit`
- Environment variable: `INFLUXDB3_QUERY_FILE_LIMIT`
- Default: `432`

If a query needs to read more Parquet files than the limit, Core returns an error instead of scanning unboundedly.

There is also `gen1-duration`:

- CLI: `--gen1-duration`
- Environment variable: `INFLUXDB3_GEN1_DURATION`
- Default: `10m`
- Supported values: `1m`, `5m`, `10m`

Do not change `gen1-duration` lightly just trying to stretch query ranges. Shorter blocks produce more files over the same time span; real impact must be measured against workload and table counts.

### 3.4. Why Does Reading Many Files Slow Queries and Consume RAM?

During query planning and execution, DataFusion must read metadata and row groups from relevant Parquet files. If files are not cached, Core must also call object storage to fetch metadata and data.

Rising file counts can cause:

- More metadata and row groups to process.
- Higher RAM usage during query execution.
- More GET requests to object storage; config docs warn up to two GETs per file can occur.
- Longer planning and execution times.
- Higher risk of exhausting the memory pool or the OS killing the process via OOM.

Thus, `query-file-limit` serves both as a deployment boundary and a resource-protection safeguard.

### 3.5. Can `query-file-limit` Be Increased?

A higher value can be configured at server startup. However, Core docs recommend keeping the default and narrowing time ranges first.

Consider raising the limit only after:

1. Confirming a query must read more files for a valid business reason.
2. Measuring RAM, CPU, query duration, and object storage latency.
3. Testing with production-like data and load.
4. Ensuring sufficient headroom for metadata, row groups, and cache.
5. Having OOM monitoring and a rollback plan to revert configuration.

Never raise the limit just to make one dashboard or report pass without evaluating memory and object storage costs. Enterprise includes a compactor to merge and reorganize Parquet files and support longer historical queries; that is a key architectural distinction between the two editions.

---

## 4. How to Query Longer History in Core

### 4.1. Always Bound Time Ranges Explicitly

In SQL, use `WHERE time` to bound intervals:

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
ORDER BY time;
~~~

In InfluxQL, duration syntax differs from SQL:

~~~sql
SELECT MEAN("cpu_usage")
FROM "cpu"
WHERE time >= now() - 24h
GROUP BY time(5m);
~~~

Core supports SQL and InfluxQL. Do not feed Flux queries to InfluxDB 3 Core because Flux is not supported in this product.

### 4.2. Split History into Contiguous Chunks

To analyze 30 days, do not send a single 30-day query. Split it into short chunks—such as 24 hours, or smaller if queries touch many files.

Example of two consecutive chunks:

~~~sql
-- Chunk 1
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= TIMESTAMP '2026-11-01T00:00:00Z'
    AND time < TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY window_start, host;

-- Chunk 2
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    host,
    AVG(cpu_usage) AS avg_cpu
FROM cpu
WHERE
    time >= TIMESTAMP '2026-11-02T00:00:00Z'
    AND time < TIMESTAMP '2026-11-03T00:00:00Z'
GROUP BY window_start, host;
~~~

Use half-open intervals `[start, stop)`:

- `start` is inclusive.
- `stop` is exclusive.
- A point at midnight on day 2 belongs only to chunk 2.
- Adjacent chunks do not double-count boundary points.

Start with 24-hour chunks rather than pushing right up to 72 hours. 72 hours is an approximation based on defaults; actual file counts can cause queries to hit the limit sooner.

### 4.3. Merge Chunk Results Correctly by Aggregation Type

When splitting queries, not every aggregate can be combined by simply summing or averaging chunk results.

| Per-chunk result | How to combine |
| --- | --- |
| `SUM` | Add sums from non-overlapping chunks |
| `COUNT` | Add counts if every point falls in exactly one chunk |
| `MIN` / `MAX` | Take min/max across chunk results |
| `AVG` | Keep `SUM` and `COUNT`, then compute total sum / total count |
| `COUNT DISTINCT` | Do not sum per-chunk distinct counts; merge identifier sets or compute distinct across the reporting scope |
| Percentile/quantile | Do not average per-chunk percentiles; recompute from appropriate data or use an intentional approximation method |

For instance, chunk A has 100 samples averaging 20 and chunk B has 10 samples averaging 80. The overall average is `(100×20 + 10×80) / 110 = 25.45`, not `(20+80)/2 = 50`.

For monotonic counter snapshots, do not sum snapshots. Convert to per-series deltas, handle resets/rollovers, and establish chunk-boundary baselines before summing increments.

### 4.4. Watch Aggregation Windows at Chunk Boundaries

If a 5-minute bin straddles the boundary between two query chunks, computing each chunk independently splits one bin into two halves. Two approaches exist:

- Align chunk boundaries to bin boundaries.
- Fetch extra boundary overlap, recompute the split bin, and keep only one final result for that bin.

For tumbling windows, align chunk bounds to multiples of the aggregation interval. For sliding windows, overlap intentionally and avoid double-counting overlapping results.

### 4.5. Query File Limit Error: Resolution Order

When a query errors due to too many Parquet files:

1. Narrow the time range.
2. Query only needed tables/fields.
3. Drop `SELECT *` if all columns are not required.
4. Split historical reports into smaller chunks.
5. Check table counts and `gen1-duration` length.
6. Measure RAM and object storage requests before considering raising `query-file-limit`.

Do not retry the same overly broad query repeatedly hoping it succeeds on its own. If the query plan still touches the same number of files, the limit remains.

---

## 5. Database, Table, and Column Limits

Beyond `query-file-limit`, Core documents structural catalog limits:

| Resource | Limit in Core | Scope |
| --- | ---: | --- |
| Database | 5 | Entire instance |
| Table | 2,000 | Total tables across all databases |
| Column | 500 | Per table, including the `time` column |

Each table has one `time` column, leaving at most 499 columns combined across tags and fields.

### 5.1. Implications for Splitting Databases

Because Core caps instances at 5 databases, do not create a new database per device, host, or small tenant. A database is a storage and retention unit; a table is the schema/measurement unit inside a database.

When distinct retention periods are required, separating databases by data lifecycle makes sense, but account for the 5-database cap and operational/migration overhead.

### 5.2. Implications for Creating Many Tables

The table limit is instance-wide, not 2,000 tables per database.

Focused tables with targeted tag/field sets can help queries narrow down relevant files. However, on cloud object storage, having many tables can increase PUT operations when persisting data to Parquet, raising object storage cost and load.

Do not create a separate table per tag value. For instance, do not create `cpu_edge_01`, `cpu_edge_02`, `cpu_edge_03` if hosts share a schema; keep one `cpu` table and use a `host` tag.

### 5.3. Implications of the 500-Column Limit

If a table accumulates too many tag keys and field keys, writes may be rejected once 500 columns are exceeded.

A wide schema also inflates metadata costs and can hurt performance. Do not turn every dynamic event attribute into a new field key if a cleaner data model exists.

Before adding columns at scale, check the current schema, columns already used, and whatever generates dynamic field/tag names.

---

## 6. CPU, RAM, and Query Concurrency Budgets

### 6.1. Query Execution Memory Pool

Parameters:

- Name from InfluxDB 3.11 onward: `--exec-mem-pool-size`
- Legacy name before 3.11: `--exec-mem-pool-bytes`
- Default: `20%` of available RAM

This memory pool is used for query processing and internal data management operations. Values can be given as a percentage or a sized unit such as `8gb`.

Do not assume all remaining RAM is free for the OS. Core also runs caches, WAL, runtime threads, buffers, and co-located host processes.

### 6.2. Data File Cache

Parameters:

- New name from 3.11: `--file-cache-size`
- Legacy name: `--parquet-mem-cache-size`
- Default: `20%` of available RAM
- `--file-cache-recency` default: `5h`

The file cache keeps frequently accessed data files in memory. `file-cache-recency` sets how recent data must be to enter the cache when queried; data older than this window may not be cached.

The memory pool and file cache are two separate budgets. Do not mechanically add them together and conclude the process uses only 40% RAM; monitor total RSS, memory pressure, and actual cache usage.

### 6.3. Thread Allocation

DataFusion handles:

- Query execution.
- Aggregations and transformations.
- Snapshots, sorting/deduplication.
- Generating Parquet files.

By default, `--num-datafusion-threads` uses all available CPU cores. The IO runtime also defaults to available parallelism for handling HTTP requests and parsing Line Protocol.

Reduce thread counts only when Core shares a machine with other workloads or CPU telemetry shows contention requires limits. Do not lower thread counts arbitrarily, as that can throttle write throughput as well as query/snapshot speed.

### 6.4. Concurrent Query Limits from InfluxDB 3.12+

`--max-concurrent-queries` caps simultaneously running queries. Queries above the limit queue for a slot.

Per current configuration, the default is:

`max(50, 4 × P)`

where `P` is effective query parallelism, equal to the lesser of CPU core count and `--num-datafusion-threads`.

Starting in InfluxDB 3.12+, this default is finite and includes queuing. Earlier releases behaved differently; do not apply the current formula to older releases without checking actual configuration.

If an explicit limit lower than `max(16, P)` is set, the server logs a warning on startup. Too low a limit can serialize most queries and suits testing only.

### 6.5. Backpressure When the WAL Buffer Is Full in 3.12+

InfluxDB 3.12+ enforces the WAL buffer limit. When the buffer hits the threshold, new writes can receive HTTP `429 Too Many Requests` with a buffer-full message instructing clients to retry after flushes clear space.

Write clients should:

- Treat 429 as a temporary backpressure signal.
- Follow server retry guidance.
- Use bounded retries with backoff.
- Avoid tight retry loops that amplify load.
- Monitor write rate, flush latency, and queued data.

This is an ingest resource-protection mechanism, distinct from `query-file-limit` errors on reads.

---

## 7. Reading Overload Signals and Choosing Remedies

| Symptom | Potentially involved limit | First action |
| --- | --- | --- |
| Query fails due to too many Parquet files | `query-file-limit` | Narrow time range, reduce tables/fields |
| Query slow when reading older data | File cache misses old data; many object-store reads | Split query, check cache and storage latency |
| OOM or memory pool exhausted | Overly wide query, many row groups, pool/cache contention | Narrow scope, reduce concurrency, measure memory |
| Queries queuing | `max-concurrent-queries` | Check concurrent query count and slot hold duration |
| CPU saturated | Thread allocation or heavy queries | Inspect per-core/thread CPU and optimize queries |
| Writes return 429 | WAL buffer hit limit | Backoff/retry, inspect flushes and ingest bursts |
| Writes rejected for schema | Over 500 columns/table or incompatible field type | Inspect schema and incoming payload |
| Cannot create database | Hit 5-database limit | Review catalog and database layout |
| Query misses older data | Retention expired | Check retention and point timestamps |

### 7.1. Do Not Immediately Increase Memory Pool on OOM

OOMs can stem from overly wide queries, too many Parquet files, cache, compaction/snapshots, or concurrent write workloads. Increasing the memory pool while caches and other operations also claim RAM can worsen memory pressure.

Investigation sequence:

1. Identify which query caused the failure and its time range.
2. Check how many tables, fields, and files it accesses.
3. Narrow the query and re-measure.
4. Check process-wide RAM, swapping, and OOM logs.
5. Check query concurrency and how long queries hold slots.
6. Tune pools/caches/threads only after locating the bottleneck.

### 7.2. Monitoring CPU, RAM, I/O, and Object Storage

InfluxData's performance guide recommends establishing a baseline before tuning:

- Per-core CPU usage; watch for one core pegged at 100% while others sit idle.
- Memory consumption and query execution pool utilization.
- OOMs, swapping, and garbage collection.
- Write throughput and query response times.
- Disk I/O wait or object storage latency.
- GET/PUT request counts and object storage costs in cloud deployments.

Change one parameter at a time and re-run a production-like workload. Record settings, outcomes, and limits before/after so changes can be reverted.

---

## 8. Version Rules When Configuring Core

Several configuration names changed in InfluxDB 3 Core 3.11.0. Legacy names remain supported as deprecated aliases in newer releases, though the server logs warnings when used.

| Current name from 3.11 | Name before 3.11 |
| --- | --- |
| `--exec-mem-pool-size` | `--exec-mem-pool-bytes` |
| `--file-cache-size` | `--parquet-mem-cache-size` |
| `--file-cache-recency` | `--parquet-mem-cache-query-path-duration` |
| `--force-snapshot-mem-size` | `--force-snapshot-mem-threshold` |
| `--wal-max-buffered-writes` | `--wal-max-write-buffer-size` |

Do not pass new names into servers older than 3.11: older CLIs may reject unrecognized options, and unrecognized environment variables may be ignored.

Notable changes:

| Version | Behavior to remember |
| --- | --- |
| Pre-3.11 | Uses old configuration names for memory pool/cache and renamed options |
| 3.11+ | New configuration names; old aliases still accepted but deprecated |
| 3.12+ | `max-concurrent-queries` has a finite default and excess queries queue; WAL buffer limit enforced |

Before deploying, check `influxdb3 serve --help-all` and startup logs of the exact binary instead of copying configurations from a machine running another release.

---

## 9. How Do Core and Enterprise Differ?

| Capability | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- |
| Retention | Database-level, set at creation, immutable afterward | Has database/table-level retention and update support |
| Long historical queries | Single query bounded around 72 hours by default file limit | Compactor merges and reorganizes Parquet files to support longer queries |
| Historical compaction | Lacks Enterprise's compactor for merging Gen1 files | Has compactor and higher file generations |
| Typical target | Recent data, ingest, monitoring, alerting, real-time processing | Long-term historical analytics, production workloads, advanced governance |

If workloads require continuous multi-week/month reports in a single query, table-level retention, or historical compaction, evaluate Enterprise. If staying on Core, design pipelines to split queries, downsample, and store aggregates as needed.

---

## 10. Practice: Planning Retention and Queries for a Telemetry System

Suppose a system handles three data categories:

- CPU and memory metrics: require real-time queries, kept 30 days.
- Environmental sensors: kept 90 days.
- Audit event logs: kept long-term per separate policy.

### Step 1 — Determine Retention by Need

| Data group | Target retention | Reason |
| --- | --- | --- |
| `telemetry_hot` | `30d` | Dashboards and recent operational investigations |
| `sensor_archive` | `90d` | Sensor trend analysis |
| `audit_events` | `none` | Retained indefinitely if policy requires |

Core permits at most 5 databases instance-wide. Account for database count before splitting by retention. Retention in Core is database-level, not individually per table.

### Step 2 — Create Databases

~~~bash
influxdb3 create database --retention-period 30d telemetry_hot
influxdb3 create database --retention-period 90d sensor_archive
influxdb3 create database --retention-period none audit_events
~~~

These commands illustrate creation-time settings. If retention must change later, create a new database and migrate.

### Step 3 — Query 24 Hours of Hot Data

~~~sql
SELECT
    time,
    host,
    cpu_usage
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
ORDER BY time;
~~~

This query covers well under the ~72-hour default, making it better suited for near-real-time dashboards.

### Step 4 — Split a 30-Day Report into 24-Hour Queries

Generate 30 consecutive UTC start/stop pairs. Each pair uses `[start, stop)` and queries one chunk independently. Combine results per the exact aggregation rules:

- Sum request counts across non-overlapping chunks.
- For averages, keep sum and sample count.
- For distinct counts, merge identifiers before counting.
- For counters, compute deltas properly across boundaries and resets.

Do not assume a 72-hour query always succeeds merely because 432 × 10 minutes equals 72 hours.

### Step 5 — Simulating a `query-file-limit` Error

If a 60-hour query is rejected:

1. Re-run over 24-hour chunks.
2. If it still errors, shrink to 12 hours or 6 hours.
3. Check whether the query touches multiple tables.
4. Check file counts and object-store latency.
5. Only afterward evaluate raising `--query-file-limit`.

### Step 6 — Check Resources

Record before and after every change:

- Per-core CPU.
- Process RAM and query memory pool.
- File cache hits/misses if corresponding metrics exist.
- Query latency and queued query count.
- Write throughput, WAL flushes, and 429 response counts.
- Object storage GET/PUT counts and latency.

Do not pick RAM/CPU settings based solely on numbers from another machine; benchmark against your actual schema, cardinality, table counts, and query patterns.

### Completion Criteria

- [ ] Distinguished retention period from query time range.
- [ ] Know default retention, units, and meanings of `none`/`0d`.
- [ ] Understand Core retention cannot be changed after database creation.
- [ ] Can explain why default query range is roughly 72 hours.
- [ ] Know `query-file-limit` and `gen1-duration` affect query scope.
- [ ] Can split historical queries into non-overlapping chunks.
- [ ] Know how to combine `SUM`, `COUNT`, `AVG`, and distinct counts properly.
- [ ] Know the limits of 5 databases, 2,000 tables, and 500 columns/table.
- [ ] Understand memory pool, file cache, DataFusion threads, and query concurrency.
- [ ] Distinguished configuration changes in 3.11+ and 3.12+.

---

## 11. Production Operations Checklist

### Retention

- [ ] Choose retention per business, legal, and storage-cost requirements.
- [ ] Document that retention is database-level in Core.
- [ ] Never use `0d` expecting infinite retention.
- [ ] Use `none` when data does not expire.
- [ ] Plan migrations if retention must change.
- [ ] Distinguish when queries hide expired data from when files are physically deleted.
- [ ] Check late-arriving points with timestamps outside retention.

### Query Scope

- [ ] Include explicit time predicates.
- [ ] Keep each query within the file limit.
- [ ] Prefer 24-hour or smaller chunks for long history.
- [ ] Use `[start, stop)` so chunks do not double-count boundaries.
- [ ] Never sum sliding-window outputs.
- [ ] Never average averages while ignoring sample counts.
- [ ] Do not use Flux in InfluxDB 3 Core.

### Resources

- [ ] Check `query-file-limit` and `gen1-duration`.
- [ ] Monitor RAM, cache, CPU, and object storage.
- [ ] Monitor query queues when running Core 3.12+.
- [ ] Handle HTTP 429 from full WAL buffers with backoff/retry.
- [ ] Keep catalog within database/table/column limits.
- [ ] Change only one parameter at a time and benchmark before/after.
- [ ] Verify configuration names match release 3.11/3.12+.

**Remember:** Retention decides whether points remain queryable by age; `query-file-limit` decides how many Parquet files a single query can read; RAM, CPU, cache, and concurrency decide whether that workload runs reliably. In Core, retention is set at database creation and long historical queries should be split into smaller chunks. Do not mistake the ~72-hour limit for a storage-duration limit, nor raise file limits before understanding RAM and object storage costs.

## Official Reference Documentation

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — default retention, units, minimum duration, `0d`, `none`, and immutability.
2. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — configuring retention via CLI/API and schema mode differences.
3. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, no Flux support, and ~72-hour query time range limit.
4. [InfluxData — Update on InfluxDB 3 Core’s 72-hour limitation](https://www.influxdata.com/blog/influxdb3-open-source-public-alpha-jan-27/) — why `query-file-limit` exists, 10-minute blocks, Parquet, and object storage impact.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `query-file-limit`, `gen1-duration`, memory, cache, concurrency, threads, and lifecycle defaults.
6. [InfluxDB 3 Core — Manage databases and resource limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) — maximum 5 databases, 2,000 tables, and 500 columns per table.
7. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — CPU, RAM, I/O, cache, query, and write tuning.
8. [InfluxDB 3 Core — Troubleshoot write issues](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — write responses, rejected points, retention, and write performance.
9. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — differences in table-level retention and retention updates.
10. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — cross-checking changes and features per release.
