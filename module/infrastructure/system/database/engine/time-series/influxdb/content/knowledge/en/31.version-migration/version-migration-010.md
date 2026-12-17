# Reconciling Point Counts, Timestamps, Values, and Business Queries

> **Chapter:** Version Migration  
> **Scope:** Verifying data after migrating InfluxDB OSS/Enterprise v1 or v2/Cloud TSM to a target instance, including InfluxDB 3 Core, Enterprise, and Cloud. This lesson focuses on proving that data and query results preserve their business meaning. An HTTP-successful import does not prove that data is complete, accurately timestamped, or analytically equivalent.

## 1. Post-Migration Verification Objectives

After migrating, four things must be proven:

1. **Counts:** point counts, series counts, field value counts, and data distributions by measurement/table, tag set, and time window match the source under agreed counting rules.
2. **Time:** timestamps were not multiplied/divided by the wrong unit, timezone-shifted, rounded, or window-shifted; start/end bounds and late-arriving data are handled explicitly.
3. **Values:** tags, fields, data types, and measured values are preserved verbatim or converted according to approved mappings.
4. **Business queries:** real queries from dashboards, reports, alerts, and applications return the same dimensions, timestamps, and results within acceptable tolerances.

Verification should be conducted over the exact same locked time range, retention scope, filters, and watermark. Do not compare metrics across two systems at different moments while the source is still receiving new writes.

## 2. Points, Series, and Field Values Are Three Distinct Quantities

Before counting, agree on what is being counted.

| Quantity | Meaning | Example |
|---|---|---|
| Measurement / table | Data group sharing name and schema | `cpu`, `temperature` |
| Series | Measurement plus tag value set | `cpu,host=gw-01,region=apac` |
| Point / row | A combination of series and timestamp with at least one field | CPU of gw-01 at one instant |
| Field value | One value of one field within a point | `usage_user=12.5` |
| Tag value | String dimension value used to identify/filter series | `host=gw-01` |

A point can contain multiple fields. Example:

~~~text
cpu,host=gw-01,region=apac usage_user=12.5,usage_system=4.2,idle=83.3 1765000000000000000
~~~

This is one point with three field values. If a query counts `usage_user` alone, the result is one field value, not three points. If a field is sparse, counting that field may yield fewer than the point count.

In InfluxDB 1.x/2.x, series identity is formed by measurement and tag set. Timestamp distinguishes points within a series. InfluxDB 3 uses table instead of measurement; table, tag set, and timestamp determine point identity. The field set is the point's payload, not a series-defining dimension.

### 2.1. Do Not Confuse Series Cardinality with Point Count

Cardinality is the count of distinct series. A device can produce a single series while writing millions of points over time. Conversely, many devices can produce millions of series even if each series has only a few points.

Therefore, check separately:

- Number of measurements/tables.
- Number of series or tag set combinations.
- Number of points/rows in the time range.
- Number of field values per field.
- Number of tag values per tag key.

Comparing only cardinality can miss data loss over time. Comparing only total rows can miss one tag set losing points while another tag set over-writes.

## 3. Standardizing Mappings Across Generations

### 3.1. InfluxDB 1.x to InfluxDB 2.x

| v1 Source | v2 Target | What to verify |
|---|---|---|
| Database | Organization + bucket mapping | Select the right target organization and bucket |
| Retention policy (RP) | Bucket retention | DBRP mappings and retention durations must be configured separately |
| Measurement | Measurement in bucket | Name, casing, and schema |
| Tag | Tag | Keys/values and tag sets |
| Field | Field | Keys, types, and values |
| Timestamp | Timestamp | Unix precision and UTC instant |

A database with multiple retention policies may need multiple buckets or DBRP mappings. Do not merge data from different RPs into the same bucket if retentions or business purposes differ without an explicit decision.

### 3.2. InfluxDB 1.x/2.x to InfluxDB 3

| v1/v2 Source | v3 Target | What to verify |
|---|---|---|
| Database (v1) / bucket (v2) | Database | Target database name and mapping by organization |
| Measurement | Table | Table name, case sensitivity, and schema |
| Tag key/value | String column | Tag values and string type |
| Field key/value | Typed column | Field type, null/sparse behavior, and schema validation |
| Timestamp | `time` column | Precision, UTC instant, and event ordering |
| Retention policy/bucket retention | Database/target retention policy | Do not assume retention metadata travels inside line protocol |

InfluxDB 3 provides v1 `/write` and v2 `/api/v2/write` compatible write endpoints; both accept line protocol. InfluxDB 3 also provides the v1 HTTP query API `/query` for InfluxQL. API compatibility reduces client changes, but does not prove all queries, tasks, Flux functions, or semantics behave identically.

### 3.3. Query Language Differences

| Source | Common language | InfluxDB 3 Target |
|---|---|---|
| InfluxDB v1 | InfluxQL | InfluxQL via compatibility API or native SQL/InfluxQL |
| InfluxDB v2 | Flux or InfluxQL | SQL or InfluxQL |
| InfluxDB Cloud TSM | Flux, InfluxQL compatibility depending on workload | SQL or InfluxQL; Flux is not officially supported/optimized on v3 |

When migrating from v2 to v3, inventory and convert Flux queries, tasks, dashboards, and alert rules. A successful write through the v2 write API does not mean legacy Flux queries will run on the target.

## 4. Designing the Verification Suite Before Running Migration

### 4.1. Choosing Watermarks and Time Ranges

Pick a watermark `W` up to which the source has completed ingest, e.g., `2026-12-01T00:00:00Z`. Partition data into:

- **Historical range:** from `T0` up to (before) `W`, used to verify bulk import.
- **Catch-up range:** from `W` up to cutover time, used to verify data arriving during import.
- **Post-cutover range:** after cutover, used to monitor live write sources on target.

Use half-open intervals `[start, stop)`: start-inclusive and stop-exclusive. This avoids double-counting timestamps sitting directly on batch boundaries.

Do not pick watermarks solely from the migration host's wall clock. Use the pipeline's last-known-good/event watermark; if late-arriving data exists, define a grace period and re-run reconciliation once that lag window elapses.

### 4.2. Freezing the Comparison Scope

Record in the manifest:

- Product, edition, version, and build of source/target.
- Database, organization, bucket, retention policy, and table/measurement mappings.
- UTC time range, watermark, and timestamp precision.
- Measurement/table, field, and tag filters.
- Rules excluding retention-expired data or intentionally deleted data.
- Rules for handling duplicates/replays and data types.
- Query revision, client version, and execution timestamp.

Both sides must query identical scopes. For instance, source querying the default retention policy while target queries a different database/bucket produces false discrepancies.

### 4.3. Selecting Representative Data Samples

Do not inspect only the newest few rows. Pick samples covering:

- Start, middle, and end of the time range.
- Multiple tag sets/hosts/devices/regions.
- Measurements/tables with different schemas.
- Float, integer, unsigned integer, string, and boolean fields.
- Points with multiple fields and points with a single field.
- Timestamps in seconds, milliseconds, microseconds, or nanoseconds if the source actually uses those precisions.
- Late-arriving, out-of-order, duplicate data, and intervals with no data.
- Min/max extreme values, negatives, zeros, and fields near business alert thresholds.

## 5. Checking Schemas and Scopes Before Counting

### 5.1. InfluxDB v1 — InfluxQL

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "telemetry";
SHOW MEASUREMENTS ON "telemetry";
SHOW TAG KEYS ON "telemetry" FROM "cpu";
SHOW FIELD KEYS ON "telemetry" FROM "cpu";
SHOW SERIES CARDINALITY ON "telemetry";
~~~

Run inside the right database and retention policy. `SHOW SERIES CARDINALITY` reports series count, not point count. Exact cardinality commands can be resource-intensive; prefer estimated cardinality when only a baseline is needed.

### 5.2. InfluxDB v2 — Flux Schema Package

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "telemetry")
schema.tagKeys(bucket: "telemetry")
schema.fieldKeys(bucket: "telemetry")
schema.tagValues(
    bucket: "telemetry",
    tag: "host"
)
~~~

Cross-check organizations, buckets, and retention. If a bucket contains multiple measurements or schemas evolve over time, run inventory per bucket and save timestamped results.

### 5.3. InfluxDB 3 — SQL

~~~sql
SHOW DATABASES;
SHOW TABLES;
SHOW COLUMNS FROM cpu;
~~~

`SHOW COLUMNS` confirms `time`, tag, and field columns along with target data types. Check for colliding column names, casing shifts, and field type conflicts before comparing values.

### 5.4. Cross-Checking Schemas Against Mapping

Build a mapping table for each measurement/table:

| Attribute | Source | Target | Conclusion |
|---|---|---|---|
| Measurement/table name | `cpu` | `cpu` | Exact / mapped |
| Tag keys | `host`, `region` | `host`, `region` | Exact / missing / renamed |
| Field keys | `usage_user`, `idle` | `usage_user`, `idle` | Exact / missing / renamed |
| Field types | float, integer | double, int64 | Exact / conversion approved |
| Retention | `autogen`, 90 days | database retention 90 days | Equivalent / mismatch |
| Timestamp precision | ms | ns | Same instant after normalization |

Do not mark PASS solely because field names match. Data types and unit semantics must also be equivalent; for example, Celsius and Fahrenheit are both floats yet represent different business values.

## 6. Reconciling Point and Field Value Counts

### 6.1. Why COUNT Differs Across Languages

| Language | Counting behavior | Warning |
|---|---|---|
| InfluxQL v1/v3 | `COUNT(field)` counts non-null field values; `COUNT(*)` returns counts per field | Not a general point counter when a measurement has multiple fields |
| Flux v2 | `count()` counts records in each input table | Each field is typically a separate table; filter/group properly before counting |
| v3 SQL | `COUNT(*)` counts rows; `COUNT(column)` follows engine SQL semantics | Row count and non-null field count are two different metrics |

InfluxQL `COUNT(field)` counts non-null field values. Flux `count()` counts records in each input table, including records with null values. InfluxDB 3 SQL aggregate docs also state that `COUNT(expression)` includes nulls; to count non-null field values, filter `WHERE field IS NOT NULL` before counting. Always read the exact semantics of each query engine before comparing.

If point A has both `temp` and `humidity`, while point B only has `temp`, then:

- `COUNT(temp)` = 2.
- `COUNT(humidity)` = 1.
- Point identity count = 2.

Do not sum two `COUNT`s to get point count; that double-counts a point. To compare point counts in InfluxQL, pick a mandatory field always present on every point in the measurement, or use exported/canonical identities to count distinct point keys.

### 6.2. Counting Field Values in InfluxQL

Example counting `usage_user` per hour and host:

~~~sql
SELECT COUNT("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY time(1h), "host"
~~~

The result is the count of non-null `usage_user` values per host and one-hour window. Run with identical time bounds, tag grouping, and fill behavior on the target.

### 6.3. Counting Records in Flux

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host"])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: false
    )
~~~

This query counts records for `usage_user`, grouped by `host` and time window. To compare by full series, include all tag dimensions in the group key; grouping only by `host` merges different series on the same host.

### 6.4. Counting Rows in InfluxDB 3 SQL

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS bucket_start,
    host,
    COUNT(*) AS row_count
FROM cpu
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY bucket_start, host
ORDER BY bucket_start, host;
~~~

`COUNT(*)` counts table rows per time window and host. If the measurement has multiple tag dimensions, include the needed dimensions in `SELECT` and `GROUP BY`. Never put fields into the group key when counting points; grouping by fields can split one point across groups.

In InfluxDB 3 Core, current documentation limits query time ranges to around 72 hours for both recent and historical data. If your target is Core on a release with this limit, slice historical reconciliation into smaller windows; do not apply Core's limit to Enterprise or Cloud if those products have different capabilities.

### 6.5. Counting by Time Window and Series

A single grand total can mask localized errors. For instance, source may miss 100 points on host A while target has 100 extra points on host B; the totals still match.

Compare by key:

`(measurement/table, sorted tag set, time bucket)`

For each key, record:

- Point/row count.
- Field value count per field.
- Min/max timestamps.
- Distinct timestamp count where meaningful.
- Null/missing field count per convention.

Discrepancy table:

| Measurement | Host | Time bucket UTC | Source count | Target count | Delta |
|---|---|---|---:|---:|---:|
| cpu | gw-01 | 00:00–01:00 | 3,600 | 3,600 | 0 |
| cpu | gw-02 | 00:00–01:00 | 3,600 | 3,599 | -1 |
| cpu | gw-03 | 00:00–01:00 | 3,600 | 3,600 | 0 |

Any non-zero delta must be drilled down by timestamp and field before concluding data loss.

### 6.6. Comparing Series Cardinality Separately

For InfluxDB v1:

~~~sql
SHOW SERIES CARDINALITY ON "telemetry";
SHOW SERIES ON "telemetry" FROM "cpu";
~~~

For InfluxDB v2, use the schema package or schema/cardinality APIs appropriate for the version. For InfluxDB 3, query distinct tag combinations or export table metadata. Do not compare an estimated cardinality on source with an exact cardinality on target and treat the difference as data loss.

## 7. Reconciling Timestamps and Time Precision

### 7.1. Normalizing Timestamps to the Same Instant

All timestamps should be normalized to UTC and a single internal unit, typically Unix nanoseconds:

\[
t_{ns} =
\begin{cases}
t_s \times 10^9 & \text{if source is seconds}\\
t_{ms} \times 10^6 & \text{if source is milliseconds}\\
t_{us} \times 10^3 & \text{if source is microseconds}\\
t_{ns} & \text{if source is nanoseconds}
\end{cases}
\]

Compare normalized epoch values rather than formatted strings where one client returns `Z` and another returns `+07:00`. Two strings can represent the exact same instant.

### 7.2. Precision Pitfalls When Writing to InfluxDB 3

InfluxDB 3 offers three compatible write endpoints:

| Endpoint | Precision parameters | Default |
|---|---|---|
| `/write` (v1-compatible) | `s`, `ms`, `u`/`µ`, `ns`; v1 also supports `m`, `h` | ns |
| `/api/v2/write` (v2-compatible) | `s`, `ms`, `us`, `ns` | ns |
| `/api/v3/write_lp` | `second`, `millisecond`, `microsecond`, `nanosecond`, `auto` | auto |

The two compatibility endpoints do not auto-guess timestamp units. If an export file contains seconds yet is imported via `/api/v2/write` omitting precision, values may be read as nanoseconds and land in 1970. Conversely, declaring `ns` for already-nanosecond timestamps and then multiplying by 10^9 causes severe time distortion.

With `/api/v3/write_lp`, auto precision guesses based on timestamp magnitude; this is convenient, not a replacement for manifest control. For repeatable migrations, record each batch's precision and pass explicit precision.

### 7.3. Conversion Example

An event at `2026-11-01T00:00:00Z`:

| Precision | Unix value |
|---|---:|
| Seconds | `1793491200` |
| Milliseconds | `1793491200000` |
| Microseconds | `1793491200000000` |
| Nanoseconds | `1793491200000000000` |

These values must resolve to the same instant. Convert to `ns` or parse into UTC instants before comparing.

### 7.4. Missing or Server-Assigned Timestamps

Line protocol allows omitting timestamps, in which case the server assigns the host's current UTC time. During migration, never let an importer assign current wall-clock time to points missing timestamps if preserving history is the goal.

Check:

- Whether exported lines contain explicit timestamps.
- Whether clients send event time or receive time.
- Whether source/target hosts have NTP/clock skew.
- Whether timestamps were parsed as local timezone.
- Whether intermediate code rounds or truncates to seconds or milliseconds.

If source data lacks accurate timestamps, document this as a source limitation; do not fabricate timestamps and claim verbatim preservation.

### 7.5. Comparing Min/Max Timestamps and Gaps

For each series or host:

- Fetch min/max timestamps in the comparison window.
- Compare distinct timestamp counts.
- Compute intervals between consecutive timestamps.
- Detect gaps larger than expected sampling intervals.
- Check for out-of-range, future, or 1970-epoch timestamps.

A timestamp sequence with the same point count yet shifted +7 hours will still match on count. Therefore, counts must always be paired with actual timestamp comparisons.

## 8. Reconciling Values and Data Types

### 8.1. Checking Field Types Before Comparing Values

Common line protocol field types include float, signed integer, unsigned integer, string, and boolean. Compare accordingly:

| Data type | Comparison method |
|---|---|
| Integer / unsigned integer | Exact comparison, checking overflow and sign |
| Boolean | Compare true/false; never compare string `"true"` to boolean |
| String | Exact literal comparison after verifying encoding/normalization |
| Float | Use tolerance defined per business unit |
| Timestamp field (if present) | Distinguish fields holding epochs from the point's `time` column |

In InfluxDB 3, schemas are created on write and subsequent writes must conform to column types. If a source has the same field key with different types across shards or time periods, migration must resolve conflicts upfront; do not assume the target will implicitly cast like the source.

### 8.2. Comparing Floats Using Tolerance

Floating-point values may be serialized, parsed, or aggregated in different evaluation orders. Apply the condition:

\[
|a-b| \le \max(\epsilon_{abs}, \epsilon_{rel}\times\max(|a|,|b|))
\]

Where:

- `epsilon_abs` is absolute error per unit of measurement.
- `epsilon_rel` is relative error.

For example, temperature might use a Celsius-based tolerance; energy or financial values may need stricter rules. Never widen tolerances merely to pass tests. Tolerances must be approved by business owners and recorded in the test manifest.

### 8.3. Reconciling Units and Conversions

Two fields with identical names and float types can still carry different meanings:

- Celsius vs. Fahrenheit.
- Bytes vs. kilobytes.
- Milliseconds vs. seconds.
- Ratio 0–1 vs. percentage 0–100.
- Cumulative counter vs. per-second rate.

If migration includes unit conversions, document formulas in the mapping, create boundary test vectors, and compare post-conversion values. Do not mix "exact copy" results with "converted by design" results in the same report.

### 8.4. Null Values and Absent Fields

In line protocol, an absent field is not the same as a field whose value is zero. A point with `temp=0` is valid data; a point omitting `temp` has no value for that field.

When comparing:

- Count non-null field values separately per field.
- Distinguish zero, empty string, false, and missing.
- Never use `fill(0)` or `COALESCE(..., 0)` during raw completeness checks unless business rules mandate it.
- Verify sparse fields are not turned into synthetic zeros or false nulls.

## 9. Reconciling Business Queries

Matching point counts alone is insufficient. Applications depend on aggregations, time windows, tag grouping, and gap handling.

### 9.1. Building a Query Test Suite

Include at least these categories:

1. Last value/latest state per device.
2. 1-minute or 5-minute averages/mins/maxes.
3. Sums/counts per shift, day, or region.
4. Percentiles/quantiles for latency or response times.
5. Rates/derivatives for cumulative counters.
6. Event counts by status/severity.
7. Alert threshold queries.
8. Long historical queries and tag drill-down queries.

Each test case needs an ID, source query, target query, time range, tag filters, group keys, expected output, and tolerance.

### 9.2. Comparing Outputs by Business Key

Do not compare only returned row counts. Normalize outputs into a key:

`(window_start_utc, host, region, measurement, business_dimension)`

Then compare:

- Key sets present on both sides.
- Keys present only on source or only on target.
- Window timestamps.
- Aggregate values.
- Null/missing behavior.
- Record counts and ordering if applications depend on order.

### 9.3. Identical Time Windows and Boundaries

InfluxQL `GROUP BY time()` uses window timestamps aligned to interval boundaries; result timestamps mark the start of the window. Flux `aggregateWindow()` also produces a time column for windows. v3 SQL can use `DATE_BIN()`.

For instance, range `[00:07, 01:07)` with 15-minute windows can return buckets starting at `00:00`, `00:15`, `00:30`, `00:45`, and `01:00`. Do not compare output window timestamps as though they were raw point timestamps.

Align identically:

- UTC start/stop and inclusive/exclusive bounds.
- Window interval and offset.
- Timezone/business calendar.
- Group dimensions.
- Fill/create-empty behavior.

### 9.4. Fill and Empty-Window Differences

InfluxQL has `fill()`; Flux has `createEmpty` and fill steps; v3 SQL may return only groups that actually exist unless full calendar/time series generation is used. Consequently:

- A window with zero points may disappear in one query while appearing as null in another.
- Zero-filling can turn "no data" into "value is 0".
- Fill-previous can carry stale values across gaps.

Document each query's business rule explicitly. Compare window sets and missing-window status separately from numeric value comparisons.

### 9.5. Aggregate Function and Evaluation Order Differences

Mean, sum, percentile, derivative, integral, elapsed, moving average, and selector operations can differ in:

- Null and empty-window handling.
- First/last windows.
- Interpolation or fill rules.
- Time units and scaling.
- Float summation order and rounding.
- Group keys and tag dimensions.

When converting Flux to SQL/InfluxQL, rewrite from business intent and test outputs rather than translating functions mechanically and assuming semantic equivalence.

## 10. Example Cross-Generation Verification Query Suite

Suppose we want to verify `usage_user` by host and one-hour UTC window.

### 10.1. InfluxDB v1 — InfluxQL

~~~sql
SELECT COUNT("usage_user"), MEAN("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-11-02T00:00:00Z'
GROUP BY time(1h), "host"
~~~

### 10.2. InfluxDB v2 — Flux

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host"])
    |> aggregateWindow(
        every: 1h,
        fn: mean,
        createEmpty: false
    )
~~~

To count records instead of computing mean, change `fn: mean` to `fn: count` and note that Flux counts records per table. To count by `host` and additional tags, include those tags in the group key.

### 10.3. InfluxDB 3 — SQL

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS bucket_start,
    host,
    COUNT(*) AS point_rows,
    AVG(usage_user) AS mean_usage_user
FROM cpu
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY bucket_start, host
ORDER BY bucket_start, host;
~~~

This SQL query counts table rows and averages the field. The InfluxQL query counts non-null field values. If `usage_user` is present on every row, the two counts match; if sparse, counts will differ. When comparing means, agree upfront on null and empty-window rules.

### 10.4. Verifying Latest Values

InfluxQL:

~~~sql
SELECT LAST("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "device_id";
~~~

v3 SQL:

~~~sql
SELECT device_id, temperature, time
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY device_id, time DESC;
~~~

The SQL example returns rows ordered by time; to fetch strictly one latest row per device, use a window function/ranking supported by the SQL engine version and check tie behavior when two rows share a timestamp. Never take the first row of the whole table as the last value across all devices.

## 11. Duplicates, Replays, and Points with Identical Timestamps

This is one of the primary reasons point counts and values mismatch even when import files report zero errors.

### 11.1. Point Identity

In InfluxDB v1/v2, a point is identified by measurement, tag set, and timestamp. Writes sharing identity merge field sets; when a field collides, version-specific conflict behavior typically favors the later write.

In InfluxDB 3, point identity is table, tag set, and timestamp. Field sets from duplicate writes are merged; if two writes set the same field, the retained value is not guaranteed deterministic. Never rely on write order or brief delays to force the last write to win.

### 11.2. Impact When Replaying Line Protocol

Suppose the v2 source received:

~~~text
device_status,device_id=sensor01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor01 status="inactive",temperature=73.1 1700000000000000000
~~~

The source reflects the later write under TSM duplicate semantics. When replaying those two lines to InfluxDB 3, overwrites at the same timestamp/tag set can be non-deterministic; queries may observe either value. A successful import response does not guarantee final values match the source.

### 11.3. Handling Duplicates Before Migration

1. Identify duplicates by `measurement/table + sorted tag set + timestamp`.
2. Compare field sets across duplicate records.
3. Separate identical duplicates from duplicates with conflicting fields.
4. For conflicts, apply source-of-truth/event logs or business rules to pick the canonical value.
5. Produce a canonical dataset with only one record per point identity if the target requires deterministic output.
6. Log duplicate counts, conflict counts, and resolution decisions.

Do not add a `version` or `sequence` field to the same point identity expecting InfluxDB 3 to treat it as a new point; fields do not participate in identity. If every state transition must be kept, use unique event-time timestamps or add tags/event IDs suited to your data model and cardinality.

### 11.4. Idempotency and Event IDs

If pipelines can retry or replay, design an explicit idempotency key. For event streams, store event IDs as tags when querying by ID is needed, or fields when only payload inspection is needed; choose based on query workload and cardinality. If two distinct events share timestamp and tag set, they may be treated as the same point identity. Do not assume nanosecond timestamps are automatically unique if the source only has millisecond resolution.

## 12. Verification via Export and Checksums

### 12.1. Using Line Protocol as a Canonical Snapshot

Line protocol carries measurement/table, tag set, field set, and timestamp. It is well suited for comparing raw data across generations because points can be normalized to a common representation.

In InfluxDB v1, `influx_inspect export` can export shards/databases as line protocol; use `-lponly` to omit DDL/context metadata when comparing raw points. v1 documentation recommends exporting each database/retention-policy combination separately when migrating to v2.

In InfluxDB OSS v2, `influxd inspect export-lp` exports TSM bucket data to line protocol. It requires bucket ID and engine path; it can restrict start/end and measurement. This disk-level tool does not apply directly to Cloud TSM because users lack host engine file access.

For Cloud or environments without disk access, use service-supported API/query exports in supported scopes and formats. Document the export method for reproducibility.

### 12.2. Canonicalizing Before Hashing

Do not hash export files directly if line ordering, tag ordering, or float formatting varies. Before hashing, normalize each point:

1. Measurement/table name per mapping.
2. Tag keys sorted in byte/string order; preserve tag values and casing.
3. Timestamps converted to UTC epoch nanoseconds.
4. Field keys sorted; preserve types and values.
5. Normalize string escaping/encoding.
6. Split batches by measurement, series, and time window.

Canonical tuple:

`(table, sorted_tags, timestamp_ns, sorted_typed_fields)`

Sort canonical tuples within each partition, then compute SHA-256. Compare checksums per time bucket/series to pinpoint faulty partitions rather than computing one giant hash over billions of points.

### 12.3. Floats and Checksums

Exact checksums work when data is copied verbatim with stable serialization. When float tolerances are permitted, bitwise hashes will report differences even for values within tolerance. In that case:

- Use hashes for keys, timestamps, tags, and field types.
- Compare floats via absolute/relative tolerances.
- Record mismatch counts and maximum absolute/relative error.
- Never round source data before comparing if business rules demand full precision.

### 12.4. Do Not Compare File Sizes to Judge Data Completeness

Line protocol exports, TSM, and Parquet use different compression and encodings. A smaller target file does not mean data was lost; a larger file does not prove more points exist. Rely on counts, timestamps, values, and query semantics instead of file size.

## 13. Phased Verification Workflow

### 13.1. Phase A — Source Baseline

1. Record product/version, database/bucket/RP, schema, and retention.
2. Lock time range, watermark, and tag filters.
3. Run counts by measurement, field, and time window.
4. Capture min/max timestamps, distinct series/tag values, and large gaps.
5. Execute the business query suite and save outputs.
6. Export canonical samples or full line protocol within permitted scope.
7. Save source manifest, query texts, UTC timestamps, and checksums.

### 13.2. Phase B — Target Import

1. Apply mappings for database/bucket, measurement/table, tags/fields, and retention.
2. Write with accurate timestamp precision; pass explicit precision on compatibility write APIs.
3. Import in controllable, re-runnable time ranges/batches.
4. Record response codes, rejected lines, partial-write warnings, and batch checksums.
5. Do not execute live cutover while any import batches remain incomplete.

InfluxDB 3 offers partial writes on its native write API; by default it can persist valid lines in a batch even when some lines fail. When batch atomicity must be verified, choose reject-entire-batch behavior where supported by the endpoint/version, or parse responses and log accepted/rejected line counts. Never infer all lines succeeded solely from an HTTP success status.

### 13.3. Phase C — Count and Timestamp Comparison

1. Run identical query ranges on source and target.
2. Compare counts by measurement/table, field, series, and time window.
3. Compare min/max timestamps and timestamp gaps.
4. List keys existing only on source or only on target.
5. Drill down into any time bucket with non-zero delta.
6. Distinguish late data, retention expiry, duplicate merges, and write rejections.

### 13.4. Phase D — Value and Query Comparison

1. Compare exact values for integers, strings, and booleans.
2. Compare floats within approved tolerances.
3. Compare business query outputs per dimension/window key.
4. Compare missing/null/fill semantics.
5. Compare alert thresholds and decision outputs.
6. Document which queries were rewritten from Flux to SQL/InfluxQL and which tests prove equivalence.

### 13.5. Phase E — Cutover and Post-Cutover

1. Pick the final watermark once catch-up completes.
2. Pause or redirect writes per the cutover plan.
3. Run final count/value/query comparisons for the last delta window.
4. Switch clients to target and record cutover timestamp.
5. Monitor ingest rate, rejected writes, freshness, query latency, and business alerts.
6. Keep source in read-only/standby mode for the approved rollback window.
7. Close the rollback window only once owners sign off on data integrity and application behavior.

## 14. Example Discrepancy Report

Suppose one day of `cpu` data is compared by host and hour:

| Host | Bucket UTC | Source points | Target points | Delta | Next check |
|---|---|---:|---:|---:|---|
| gw-01 | 00:00 | 3,600 | 3,600 | 0 | Pass |
| gw-01 | 01:00 | 3,600 | 3,600 | 0 | Pass |
| gw-02 | 00:00 | 3,600 | 3,599 | -1 | Find missing timestamp |
| gw-02 | 01:00 | 3,600 | 3,600 | 0 | Pass |

Drill-down for `gw-02` at 00:00:

| Timestamp UTC | Source | Target | Conclusion |
|---|---|---|---|
| 00:12:10 | Has `usage_user=4.1` | Present | Pass |
| 00:12:20 | Has `usage_user=4.3` | Missing | Rejected batch or import gap |
| 00:12:30 | Has `usage_user=4.2` | Present | Pass |

After locating a batch with a single type-error line, fix the mapping/import and re-run only the missing time slice. Re-run counts and sample queries to confirm no unintended duplicates or overwrites occurred.

## 15. PASS/FAIL Criteria and Sign-Off Report

### 15.1. Criteria Matrix

| Item | PASS when | FAIL when |
|---|---|---|
| Schema | All measurements/tables, tag keys, field keys, and types match mapping | Missing keys, type conflicts, or unapproved semantic changes |
| Point count | Counts per series/time bucket match agreed rules | Unexplained deltas remain |
| Timestamp | Epoch ns and UTC instants match within source resolution | Precision shift, timezone shift, or unexplained gaps |
| Exact values | Integers/strings/booleans match | Unmapped mismatches |
| Float values | Errors fall within owner-approved tolerances | Exceeds tolerance or no tolerance defined |
| Duplicates | Duplicates/conflicts quantified and resolved per rule | Undetermined overwrite conflicts exist |
| Business queries | Output keys, windows, values, and missing behavior equivalent | Queries return differing business results |
| Alerting | Thresholds and alert states verified | False positives/negatives due to query semantics |
| Evidence | Manifests, queries, outputs, checksums, and operator records reproducible | Missing provenance or verification timestamps |

Do not set an arbitrary completeness percentage for all systems. Production-control, financial, or audit data may demand exact completeness; best-effort telemetry may have another threshold approved by the service owner, which must be documented explicitly.

### 15.2. Sign-Off Report Template

~~~text
Migration ID:
Source product/version:
Target product/version:
Source database/bucket/RP:
Target database:
Measurement/table mapping:
Time range UTC:
Watermark:
Timestamp precision source/target:
Schema comparison:
Source point/field counts:
Target point/field counts:
Count deltas by series/window:
Timestamp mismatch count:
Exact-value mismatch count:
Float tolerance and mismatch count:
Duplicate/conflict report:
Business query suite result:
Rejected/partial write batches:
Unresolved differences:
Owner decision:
Evidence/checksum location:
Validated by / UTC time:
Cutover approval:
~~~

## 16. Hands-On Exercise: Verifying a v2-to-v3 Migration

**Context:** Bucket `factory` on InfluxDB OSS 2.x contains measurement `temperature`. Target InfluxDB 3 has database `factory` and table `temperature`. Each point has tags `device_id`, `site` and fields `temp_c`, `status`.

### Step 1 — Select Time Range

Select `[2026-11-01T00:00:00Z, 2026-11-02T00:00:00Z)` and verify the bucket has not expired data within this span.

### Step 2 — Retrieve Source Schema

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "factory")
schema.tagKeys(bucket: "factory")
schema.fieldKeys(bucket: "factory")
~~~

Save outputs and inspect type/value profiles of `temp_c` and `status`.

### Step 3 — Count Source Records

~~~flux
from(bucket: "factory")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-11-02T00:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "temp_c"
    )
    |> group(columns: ["device_id", "site"])
    |> count()
~~~

Record counts per `device_id`/`site`. To count `status`, run a separate query since its sparsity may differ from `temp_c`.

### Step 4 — Import Line Protocol

Export line protocol from source using the tool suited to your deployment; preserve timestamps and record precision. When writing via the v2-compatible endpoint on InfluxDB 3, pass explicit precision. Do not include real tokens in scripts/tickets.

### Step 5 — Retrieve Target Schema

~~~sql
SHOW TABLES;
SHOW COLUMNS FROM temperature;
~~~

Confirm `device_id` and `site` are string tag columns, `temp_c` and `status` have the right types, and `time` is present.

### Step 6 — Count Target Rows

~~~sql
SELECT
    device_id,
    site,
    COUNT(*) AS point_rows,
    COUNT(temp_c) AS temp_values
FROM temperature
WHERE time >= TIMESTAMP '2026-11-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-11-02T00:00:00Z'
GROUP BY device_id, site
ORDER BY device_id, site;
~~~

If the SQL engine counts nulls per the function's semantics, add `temp_c IS NOT NULL` when counting non-null fields. Compare both `COUNT(*)` and field-specific counts rather than substituting one for the other.

### Step 7 — Compare Sample Timestamps and Values

Pick one device per site, retrieve start/middle/end rows and extreme values. Normalize timestamps to epoch `ns`; compare `temp_c` within approved tolerance and `status` exact.

### Step 8 — Run Business Queries

Compare 15-minute average temperature and threshold exceedance counts. Verify identical window boundaries, timezones, missing-window rules, and alert thresholds. Save source/target outputs and the mismatch report.

### Step 9 — Conclude

PASS only when counts per device/site/time window, timestamps, values, schemas, and business queries all satisfy criteria. If discrepancies exist, classify them as missing imports, duplicate conflicts, precision errors, type conversions, or query semantic differences before cutover.

## 17. Pre-Cutover Verification Checklist

- [ ] Source/target products, versions, editions, and engines recorded.
- [ ] Database/bucket/RP/table mappings approved.
- [ ] UTC time range and watermark agreed upon.
- [ ] Timestamp precision of every batch explicitly documented.
- [ ] Measurement/table, tag, field, and type schemas reconciled.
- [ ] Counts by measurement/table, series, field, and time window match.
- [ ] Min/max timestamps, gaps, and epoch outliers inspected.
- [ ] Exact values and float tolerances verified.
- [ ] Duplicate/replay conflicts resolved.
- [ ] Business queries, dashboards, and alert rules tested.
- [ ] Partial/rejected writes handled.
- [ ] Manifests, query outputs, checksums, and sign-off report reproducible.
- [ ] Service owners approved cutover and rollback window.

## 18. Self-Assessment Questions

1. Why does `COUNT(field)` in InfluxQL not always equal the point count?  
   **Answer:** It counts non-null field values; points can have multiple fields or omit specific fields.

2. Why compare counts by host/time bucket instead of only database totals?  
   **Answer:** Missing points in one series can be masked by extra data in another series, leaving overall totals equal.

3. Why do second-precision timestamps written via InfluxDB 3's v2-compatible endpoint need explicit precision?  
   **Answer:** The compatibility endpoint defaults to nanoseconds; omitting precision causes second values to be misinterpreted as `ns`.

4. What does Flux `count()` count?  
   **Answer:** The number of records in each input table; you must filter/group accurately to know which field or series is counted.

5. Why does a successful line protocol import not guarantee every duplicate value is preserved deterministically?  
   **Answer:** InfluxDB 3 does not guarantee deterministic overwrites when field conflicts share the same table, tag set, and timestamp.

6. Why normalize timestamps to UTC epoch `ns`?  
   **Answer:** To compare identical instants regardless of differing timezone strings or display precisions.

7. When is float tolerance needed?  
   **Answer:** When comparing floating-point values that may vary due to serialization/rounding; tolerances must be business-approved.

8. Why must business queries compare both window boundaries and fill behavior?  
   **Answer:** Two queries can compute identical values over observed points while emitting different empty windows or bucket timestamps.

9. Why is a watermark needed when the source is still receiving writes?  
   **Answer:** So source and target compare the exact same settled dataset, separating historical import from catch-up.

10. When is a migration considered ready for cutover?  
    **Answer:** When schemas, counts, timestamps, values, duplicate policies, and business queries all meet acceptance criteria with zero unexplained mismatches.

## 19. Official References

1. [Migrate from InfluxDB v1 or v2 to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/).
2. [InfluxDB 3 write APIs and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/).
3. [InfluxDB 3 line protocol and duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
4. [InfluxDB 3 SQL basic queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
5. [InfluxDB 3 SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
6. [InfluxDB 3 InfluxQL COUNT](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/).
7. [InfluxDB 3 query API](https://docs.influxdata.com/influxdb3/core/api/query-data/).
8. [InfluxDB v1 line protocol and duplicate points](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
9. [InfluxDB v1 COUNT function](https://docs.influxdata.com/influxdb/v1/query_language/functions/).
10. [InfluxDB v1 schema exploration](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/).
11. [InfluxDB v1 InfluxQL query specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
12. [InfluxDB v1 influx_inspect export](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/).
13. [InfluxDB v2 line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
14. [InfluxDB v2 influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/).
15. [Migrate InfluxDB v2 OSS data using line protocol](https://docs.influxdata.com/influxdb/v2/write-data/migrate-data/migrate-oss/).
16. [Flux count() function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/).
17. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).

**Closing Principle:** Certify a migration as compliant only when point/field value counts are semantically aligned, timestamps represent identical instants, values preserve types/units, duplicates are handled intentionally, and business queries yield equivalent results within approved tolerances. An HTTP success or matching grand `COUNT` alone is insufficient to prove data preservation.
