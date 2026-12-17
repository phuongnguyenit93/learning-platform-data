# Reconciling Point Counts, Time Ranges, and Queries After Recovery

> **Chapter:** Backup and Recovery. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson presents the post-restore data verification workflow for InfluxDB: checking metadata/schemas, counting points with consistent definitions, reconciling time ranges, finding gaps, comparing counts across time windows, and rerunning business queries. The objective is proving that the recovery meets RPO, data scope, and queryability rather than relying solely on restore command completion messages.

A restore command exiting successfully only proves the tool completed its steps. It does not prove all measurements, tags, fields, timestamps, or newest writes were restored. Acceptance requires baseline and post-restore figures computed with identical filters and formulas, followed by running the queries applications actually depend on.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Build post-restore data acceptance criteria.
2. Distinguish points, field values, series, rows, and write requests when counting data.
3. Choose a representative field for counting points in InfluxDB 1.x/2.x TSM.
4. Use InfluxQL, Flux, and SQL to count data across time windows.
5. Determine first/last timestamps and verify time coverage.
6. Detect missing data by hour/day or by critical tag groups.
7. Compare schemas, retention policies, buckets, measurements/tables, tags, and fields.
8. Verify aggregate values, sample records, and application queries after recovery.
9. Understand how backup/restore differences affect verification across InfluxDB 1.x, 2.x, and 3 Core/Enterprise.
10. Produce an acceptance sign-off report with counts, variances, root causes, and acceptance decisions.

## 2. Acceptance Workflow and Comparison Baseline

### 2.1. Do Not Start with a Single Aggregate Total

A single total like "8 billion points" does not reveal:
- Which measurements are missing.
- Which sensors/hosts/regions are missing.
- Whether data is missing at the start, end, or middle of the window.
- Whether schemas exist without data.
- Whether points exist while critical fields are missing.
- Whether application queries work against the new bucket/database.

Divide acceptance into layers:

| Layer | What to Verify | Evidence |
| --- | --- | --- |
| Metadata | Databases/buckets, retention, measurements/tables, schemas | Pre/post metadata listings |
| Counts | Points or rows, field values, critical series/tag-set counts | Counts by measurement and time window |
| Time bounds | Min/max timestamps, start/end windows | First/last and time coverage |
| Continuity | Missing time buckets or sudden drops | Hourly/daily counts and gap report |
| Values | Min/max/mean/sum and sample records | Aggregates and sample queries |
| Queries | Filters, grouping, time ranges, API/auth | Query smoke tests |
| Operations | Retention, dashboards/tasks/consumers/Telegraf pointing to right target | Post-cutover checks |

### 2.2. Record a Manifest Before Restoring

Whenever possible, capture a verification manifest on the source prior to backup or incident. For each measurement/table, record:

- Database/bucket and retention policy/retention duration.
- Measurement/table name.
- Critical fields and which field is present on every point.
- Tag keys to check, e.g., `site`, `host`, `sensor_id`, `region`.
- Start/end time windows in UTC.
- Point counts per hour/day and per critical tag group.
- First/last timestamps.
- Selected aggregate metrics such as min, max, mean, or sum.
- Sample records selected by timestamp and tag set.
- Backup timestamp, backup ID, backup type, and source version.

Store the manifest outside the protected database alongside version numbers and backup file checksums if supported by your storage workflow. Never store baseline summary data solely inside the InfluxDB instance being backed up.

### 2.3. Locking Comparison Scope and Cutoff Times

Before comparing, agree on:
- `T_start`: start timestamp of the recovery window.
- `T_stop`: end timestamp; use consistent boundary conventions.
- `T_cut`: actual timestamp of protected data, not necessarily when the backup command started.
- `T_restore`: timestamp when restore completed.
- Time zone: UTC.
- Measurements/tables, tag filters, fields, and retention to compare.

In query examples, use a half-open interval:

\[
[T_{start}, T_{stop})
\]

This means `T_start`-inclusive and `T_stop`-exclusive, allowing adjacent windows to combine without double-counting boundary timestamps. In InfluxQL, write `time >= start AND time < stop`; in Flux, `range(start: ..., stop: ...)` is likewise stop-exclusive. In SQL, use the same comparison operators.

### 2.4. When Must Writes Pause to Capture a Baseline?

If the source keeps receiving writes during backup, counts taken at two times will diverge due to new writes rather than missing restore data. Three approaches:

1. Pause producers/ingest while capturing the snapshot and record the exact stop time.
2. Write a queryable watermark/cutoff marker, then compare data only up to that watermark.
3. If writes cannot stop, save manifests over closed windows and exclude post-cutoff data from comparisons.

Never compare total current source counts against a restore from an older snapshot without adjusting the cutoff.

## 3. Getting Counting Units Right: Points, Field Values, and Rows

### 3.1. One Point Can Have Multiple Fields

Line protocol example:

~~~text
temperature,site=plant-01,sensor_id=s-0001 value=24.7,quality=0.98,battery=3.7 1735689600000000000
~~~

This is one logical point with three field values. Therefore:
- Counting a field value counts entries of that field.
- Summing all three counts can count the same point three times.
- Counting points requires a stable convention; never sum counts across all fields.

In InfluxDB 1.x/2.x TSM, counts usually operate on field values. Pick a representative field always present on every point—such as `value`, `sample_count`, or `event_type_code`—and use that same field before and after restore.

### 3.2. Representative Fields Must Truly Exist on Every Point

If a measurement has points missing the `value` field, `COUNT(value)` will be lower than the logical point count. Before relying on it as a representative field, confirm the invariant:

- Every valid point carries the representative field.
- The field type never changes across producers.
- The exact same field is used in manifests and acceptance queries.
- No device subgroup or sub-schema omits this field.

If no single field appears on every point, count each critical field individually and label it explicitly as `field-value count`. Never call that figure a point count. A stable marker field can be added in new telemetry schemas, though never retroactively mutate historical data solely for counting.

### 3.3. Duplicate Writes Do Not Necessarily Increase Point Counts

In InfluxDB, a point is uniquely identified by measurement, tag set, and timestamp. Re-writing the same point key merges/overwrites matching fields; retries do not necessarily add a new point. Consequently:
- Write request count does not equal stored point count.
- Total line protocol lines sent do not necessarily equal unique stored points after ingest.
- Retries sharing timestamp and tag set may leave point counts unchanged.
- Retries generating fresh timestamps per retry can turn logical duplicates into multiple points.

If the source retries writes, apply the same point-key definition when comparing pre- and post-restore counts.

### 3.4. InfluxDB 3 and Row Counts

In InfluxDB 3, data is queried as tables/rows and columns. SQL `COUNT(*)` counts rows in the table within the filter scope; this corresponds more closely to a table's point count than counting individual TSM fields. Still, align source/target schemas, tables, and data keys. Never compare one table's row count against the sum of field values across multiple TSM measurements.

## 4. Checking Metadata and Schemas Before Counting

### 4.1. InfluxDB 1.x: Databases, Retention Policies, and Measurements

Run InfluxQL commands:

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telemetry";

SHOW MEASUREMENTS ON "telemetry";

SHOW FIELD KEYS ON "telemetry" FROM "temperature";

SHOW TAG KEYS ON "telemetry" FROM "temperature";

SHOW SHARDS;
~~~

Verify:
- Database exists with the exact name.
- Retention policies have exact names, durations, shard durations, and replication factors.
- Critical measurements are present.
- Field keys and types match.
- Critical tag keys are present.
- Shard coverage spans the required recovery interval.

If restored into a new database via `-newdb`, point queries to that new database. Never accidentally query the old database and conclude data was recovered.

### 4.2. InfluxDB 2.x: Organizations, Buckets, and Retention

List metadata via CLI:

~~~bash
influx org list

influx bucket list --org ops
~~~

Inspect buckets:
- Bucket ID/name and organization.
- Retention duration.
- Whether the bucket restored to its original name or was renamed via `--new-bucket`.
- Read token permissions for the bucket.
- Dashboards, tasks, and clients pointing to the right bucket after cutover.

Restoring into a new bucket preserves data while changing bucket name/ID. Old queries may still execute cleanly while returning empty results from the old bucket; verify both datasource configurations and actual queries.

### 4.3. InfluxDB 3 Core: Databases, Tables, and Columns

Inspect schemas via SQL:

~~~sql
SHOW DATABASES;

SHOW TABLES;

SHOW COLUMNS IN temperature;
~~~

Verify:
- Database has the exact name.
- Required tables appear.
- Tag/field columns exist with accurate types.
- Critical tables are not missing due to faulty catalog restoration.
- Queries can read all columns used by applications.

InfluxDB 3 Core supports SQL and InfluxQL; Flux is not a query language in InfluxDB 3 Core. When running validation on Core, use SQL or InfluxQL matching your client and APIs.

## 5. Counting Field Values/Points in InfluxDB 1.x with InfluxQL

### 5.1. Counting Representative Field Across Full Scope

Example for measurement `temperature`, representative field `value`, from 00:00 UTC Jan 1 to before 00:00 UTC Jan 8:

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

InfluxQL returns `value` counts per series/result group. If a query returns multiple series due to tag sets, export and sum results properly or group by the tag dimension under comparison. Record filter conditions and the summed total; never glance only at the first row.

### 5.2. Counting by Hour and Site

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY time(1h), "site" fill(0);
~~~

Results reveal missing sites or hours. To inspect individual sensors, add the `sensor_id` tag to the group:

~~~sql
SELECT COUNT("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(1h), "sensor_id" fill(0);
~~~

This is a field-value count; label it a point count only when `value` always exists on every point. Otherwise, report it explicitly as `value_count`.

### 5.3. Checking First/Last Timestamps

~~~sql
SELECT FIRST("value"), LAST("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

`FIRST()` and `LAST()` return the selected values alongside their timestamps. Check per `site` or `sensor_id` if groups emit on different schedules. Accurate first/last timestamps do not prove there are no mid-range gaps; verify windowed counts too.

### 5.4. Comparing Aggregate Values

~~~sql
SELECT COUNT("value"), MIN("value"), MAX("value"), MEAN("value")
FROM "temperature"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

Compare count, min, max, and mean between the source manifest and restored database. For floating-point fields, allow defined rounding tolerances; do not demand bitwise equality if pipelines converted types or altered encodings. For integer counters, `SUM()` can expose missing data, yet only makes sense when the field represents deltas rather than cumulative counters.

## 6. Counting and Windowing with Flux in InfluxDB 2.x

### 6.1. Counting Representative Field Across a Bucket

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-08T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: [])
    |> count()
~~~

`range()` filters by time, `filter()` picks the measurement/field, `group(columns: [])` merges all series into one table, and `count()` counts remaining rows/field values. Under the invariant of one `value` per point, this equals the measurement's point count over that range.

Do not omit `group(columns: [])` when a single total across the whole measurement is wanted. Flux preserves group keys by default, causing `count()` to return separate counts per series instead of one combined total.

### 6.2. Counting Hourly Across the Measurement

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-08T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: [])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: true,
    )
~~~

This generates counts per one-hour window. Empty windows expose intervals lacking samples, though they are meaningful only when sources emit regularly and queries group/window appropriately. If devices emit only on events, an empty window is not necessarily an error.

### 6.3. Counting by Site or Sensor

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-02T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value"
    )
    |> group(columns: ["site", "sensor_id"])
    |> aggregateWindow(
        every: 1h,
        fn: count,
        createEmpty: true,
    )
~~~

Include only tags needed for comparison in group keys. Adding too many high-cardinality tags explodes Flux table counts and consumes excessive resources. Start at the `site` level, then drill down to suspect sensors.

### 6.4. Reconciling Multiple Fields

If a measurement contains `value`, `quality`, and `battery`, count each field separately:

~~~flux
from(bucket: "telemetry")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-08T00:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        (r._field == "value" or r._field == "quality" or r._field == "battery")
    )
    |> group(columns: ["_field"])
    |> count()
~~~

The three outputs are three field-value counts. If `value` has 1,008,000 entries while `quality` has 1,007,500, then 500 points lack `quality`; never add all three numbers to report total points.

### 6.5. Getting First/Last Timestamps with Flux

~~~flux
base =
    from(bucket: "telemetry")
        |> range(start: 1970-01-01T00:00:00Z)
        |> filter(fn: (r) =>
            r._measurement == "temperature" and
            r._field == "value"
        )
        |> group(columns: [])

firstPoint = base |> sort(columns: ["_time"]) |> first()
lastPoint = base |> sort(columns: ["_time"]) |> last()

union(tables: [firstPoint, lastPoint])
~~~

This query finds first/last across the entire measurement after ungrouping series. To check per site or sensor, group by those tags instead of `group(columns: [])`. The `range` must span retained data; do not assume epoch start can query all historical data if retention already purged older records.

## 7. Counting Rows and Checking Time Ranges in InfluxDB 3 Core with SQL

### 7.1. Total Rows and First/Last Timestamps

In InfluxDB 3 Core, a table corresponds to a measurement and each row represents a point in that table. Example:

~~~sql
SELECT
    COUNT(*) AS row_count,
    MIN(time) AS first_time,
    MAX(time) AS last_time
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z';
~~~

`COUNT(*)` counts rows in the table, while `MIN(time)`/`MAX(time)` determine time bounds. Compare identical tables, filters, and time bounds across source and target. If a table holds multiple point types or classifying tags, add matching filter predicates.

### 7.2. Counting by Hourly Windows

InfluxDB 3 SQL supports `DATE_BIN()` to bucket data into windows:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time, '2025-01-01T00:00:00Z'::TIMESTAMP) AS hour,
    COUNT(*) AS row_count
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY 1
ORDER BY 1;
~~~

Grouping by site as well:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time, '2025-01-01T00:00:00Z'::TIMESTAMP) AS hour,
    site,
    COUNT(*) AS row_count
FROM temperature
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-08T00:00:00Z'
GROUP BY 1, site
ORDER BY site, hour;
~~~

InfluxDB 3 Core limits query time ranges to roughly 72 hours in current versions/documentation. When verifying multiple weeks or months, split the range into smaller slices within the limit, save per-slice counts, and sum them in the reconciliation tool. Never omit time predicates to fetch everything in one query, as results may be massive or rejected by limits.

### 7.3. Sampling Data

~~~sql
SELECT time, site, sensor_id, value, quality
FROM temperature
WHERE time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
  AND site = 'plant-01'
ORDER BY time
LIMIT 20;
~~~

Run against the restored database and compare against saved source samples. `LIMIT 20` is for sampling only—never infer total row counts from it.

## 8. Checking Time Coverage and Gaps

### 8.1. First/Last Alone Does Not Prove Coverage

Suppose data should span Jan 1 to Jan 8. The restore has the right first timestamp on Jan 1 and last timestamp on Jan 8, yet misses all of Jan 4. First/last checks would still pass.

Therefore, verify at least three things:
1. Minimum and maximum timestamps.
2. Counts across hourly/daily buckets.
3. Counts across critical device groups or sites.

### 8.2. Computing Expected Sample Counts

If each sensor emits one sample every 60 seconds continuously for 7 days:

\[
SamplesPerSensor = \frac{7 \times 24 \times 60 \times 60}{60} = 10{,}080
\]

Across 100 sensors:

\[
ExpectedPoints = 100 \times 10{,}080 = 1{,}008{,}000
\]

This represents expected counts only if all sensors ran uninterrupted, had no maintenance windows, and had no sampling jitter altering write behavior. If devices follow sleep schedules, event-driven reporting, or planned downtime, derive expected counts from actual operating schedules rather than a uniform formula.

### 8.3. Finding Missing Buckets

In Flux, use `aggregateWindow(..., createEmpty: true)` to spot sample-free windows. In InfluxQL, `GROUP BY time()` with `fill(0)` exposes empty buckets within the query span. In InfluxDB 3 SQL, `DATE_BIN()` groups rows hourly; compare against an expected bucket schedule client-side or use version-appropriate gap-filling.

Never treat a 0 count automatically as a failure:
- Sensors may have scheduled shutdowns.
- Absence of events may be valid behavior.
- A tag group may have been created mid-period, absent from earlier buckets.
- Data may arrive late after query execution.
- Retention may have purged the beginning of the period.

### 8.4. Checking Freshness and Late Arrival

If producers emit events carrying source timestamps, compare source time against ingest/queryable time. A late-arriving record still carries an older timestamp; checking only the latest timestamp can trick teams into thinking data is complete. Record:
- Source event time.
- Ingest time or system receipt timestamp if available.
- The watermark guaranteed complete by the pipeline.
- Late-arrival allowance.

Sign off on counts only once the window has passed the watermark or waited out maximum late-arrival latency per ingest SLA.

## 9. Comparing Before/After Restore Fairly

### 9.1. Comparing by Identical Measurement and Tag Filter

Create a reconciliation table:

| Measurement | UTC Time Window | Representative Field | Source Count | Restored Count | Variance | Result |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `temperature` | 01–08 Jan | `value` | 1,008,000 | 1,008,000 | 0 | PASS |
| `pressure` | 01–08 Jan | `value` | 336,000 | 335,760 | -240 | Investigate |
| `machine_state` | 01–08 Jan | `state_code` | 1,008,000 | 1,008,000 | 0 | PASS |

These figures are illustrative. Never apply a single universal tolerance threshold across every dataset. Financial or audit data may require exact matches; telemetry with late arrivals requires approved cutoffs and tolerances.

### 9.2. Variance Formulas

\[
Difference = RestoredCount - SourceCount
\]

\[
DifferencePercent =
\frac{RestoredCount - SourceCount}{SourceCount} \times 100\%
\]

If source count is 0, never divide by zero; report separately as "no baseline" and inspect schema/time windows.

### 9.3. Checking Distribution, Not Just Totals

Matching total counts can mask missing data at one site offset by extra data at another. Compare:
- Counts by site/region.
- Counts by critical sensor/host.
- Counts by hour/day.
- Counts by measurement and field.
- First/last timestamps per group.
- Aggregate values per group.

For very high-cardinality workloads, pick priority groups by criticality and sampling; never fire an overly expensive exact query just to produce one grand total report.

### 9.4. Comparing Aggregates and Sample Records

For numeric fields, compare:
- `COUNT`, `MIN`, `MAX`, `MEAN`.
- `SUM` if the field is an addable delta/count.
- Selected sample timestamps at start, middle, and end.
- Representative tag sets and records at chosen timestamps.

Matching aggregates do not prove individual records are identical. Two datasets sharing count/min/max/mean can still differ point by point. For strict audit requirements, export deterministically ordered by measurement/tag/time and compare batch checksums outside InfluxDB; never pull massive datasets into a single query.

## 10. Post-Restore Smoke Test Queries

### 10.1. Verifying Application Queries

Pick 5–10 real queries:
- Single-sensor query over 15 minutes.
- Site-level aggregation over 24 hours.
- Long-range reporting query.
- Tag-filtered query by region/host.
- Dashboard query using `GROUP BY time()` or `aggregateWindow`.
- Alert/check query if used by the workload.
- API query authenticated with the application token/service account.

InfluxQL example:

~~~sql
SELECT MEAN("value"), MIN("value"), MAX("value")
FROM "temperature"
WHERE "site" = 'plant-01'
  AND time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
GROUP BY time(5m) fill(null);
~~~

Flux example:

~~~flux
from(bucket: "telemetry")
    |> range(start: 2025-01-03T00:00:00Z, stop: 2025-01-03T01:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r._field == "value" and
        r.site == "plant-01"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

SQL example for InfluxDB 3:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window,
    AVG(value) AS mean_value,
    MIN(value) AS min_value,
    MAX(value) AS max_value
FROM temperature
WHERE site = 'plant-01'
  AND time >= '2025-01-03T00:00:00Z'
  AND time <  '2025-01-03T01:00:00Z'
GROUP BY 1
ORDER BY 1;
~~~

Queries must return meaningful payloads, not merely HTTP 200 or query status success. Compare row counts, timestamps, aggregates, and tag distributions against source results.

### 10.2. Checking API and Access Permissions

Verify:
- Endpoint uses exact host/port/TLS.
- Database/bucket/organization is correct.
- Token/service account has read permission.
- Query API or client driver uses the exact dialect.
- Dashboards, alert tasks, Telegraf outputs, and applications target the right destination after cutover.

A restore may recover data while failing to restore the expected tokens, dashboards, tasks, or client configurations. Verify the data plane and control plane separately.

## 11. InfluxDB 1.x Backup/Restore Caveats Affecting Reconciliation

### 11.1. Time-Range Backups Capture Whole Shards

In InfluxDB 1.x, `influxd backup` with `-start` or `-stop` selects shards whose data overlaps the time window; it does not clip individual points. Thus post-restore queries may show data outside the requested boundaries. Out-of-bounds data does not automatically indicate a broken backup; compare counts strictly within the requested window and inspect shard intervals. https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/

Portable backup example:

~~~bash
influxd backup -portable \
  -start 2025-01-01T00:00:00Z \
  -stop 2025-01-08T00:00:00Z \
  /backup/telemetry
~~~

During acceptance, record separately:
- Requested window: the interval intended for protection.
- Restored shard coverage: the span of shards actually restored.
- Query window: the interval used for counting and comparison.

### 11.2. WAL and Cache

InfluxDB 1 OSS documentation states `influxd backup` skips WAL files and in-memory cached data. Consequently, newest writes not yet flushed into shard snapshots may not appear in backups. Determine actual RPO by the protected data boundary, never mechanically using backup command start time as cutoff. https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/

### 11.3. Versions and Target Databases

- Portable format is supported across 1.x versions per the documented compatibility matrix.
- Source and target should share the same version or differ within release-supported minor versions.
- Restoring into an existing database may be rejected; use `-newdb` to restore under a new name when preserving the old database.
- Offline legacy restore can overwrite target data; understand scope thoroughly before running.

Example restoring into a validation database:

~~~bash
influxd restore -portable \
  -db telemetry \
  -newdb telemetry_restore_check \
  /backup/telemetry
~~~

Then query `telemetry_restore_check`, ensuring you do not accidentally query the source database.

## 12. InfluxDB 2.x Caveats

### 12.1. CLI Backup and Restore

InfluxDB OSS 2.x uses `influx backup` to save data and metadata into a backup directory:

~~~bash
influx backup /backup/influxdb-2025-01-08 -t ROOT_TOKEN
~~~

Restore all time-series data:

~~~bash
influx restore /backup/influxdb-2025-01-08
~~~

Restore one bucket into a new bucket for verification without touching existing buckets:

~~~bash
influx restore \
  /backup/influxdb-2025-01-08 \
  --bucket telemetry \
  --new-bucket telemetry_restore_check
~~~

`influx restore` cannot restore directly into an existing bucket. To restore all metadata and data, pass `--full`; on a fresh server, prepare the right operator token per restore instructions. https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/

### 12.2. Token Hashing Since InfluxDB OSS 2.9

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. Backups may omit plaintext operator tokens; full restore requires supplying the operator token via `--operator-token` using a supported CLI version. Store recovery tokens in a secret manager per organizational policy; never assume plaintext tokens can be extracted from hashed backups. https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/

### 12.3. Post-Restore Checks

- List organizations and buckets.
- Check retention durations.
- Run Flux queries against restored buckets.
- Check `_measurement`, `_field`, critical tag keys, and tag values.
- Verify tasks, dashboards, notification endpoints, and tokens/service accounts within backup scope.
- When restoring to a new bucket, point smoke-test queries to the new bucket.

A data restore can succeed while queries referencing the old bucket ID return empty. Always confirm query targets via metadata rather than relying on dashboard display names.

## 13. InfluxDB 3 Core and Enterprise Caveats

### 13.1. InfluxDB 3 Core: Manual Object Storage Backup

InfluxDB 3 Core currently has no built-in backup/restore commands. Data and metadata reside in object storage. The manual backup workflow must copy in exact order:
1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

During restore, the order is:
1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Preserve the node ID / object-storage structure and follow instructions for stopping the service, file permissions, and volume mounts. Restore overwrites destination data. https://docs.influxdata.com/influxdb3/core/admin/backup-restore/

### 13.2. InfluxDB 3 Core Recovery Point

Recovery brings the system to a consistent state at the newest snapshot in the backup. Writes after that snapshot may not appear if their WAL was purged afterward; Parquet files without snapshot references are ignored. Therefore:
- Never assume the last restored timestamp equals the last timestamp before the incident.
- Record snapshots and WAL included in the backup.
- Compare the last timestamp against approved RPO.
- When verifying multiple months, split SQL queries into smaller time slices; Core restricts query ranges to roughly 72 hours per current documentation. https://docs.influxdata.com/influxdb3/core/admin/backup-restore/ https://docs.influxdata.com/influxdb3/core/get-started/query/

### 13.3. InfluxDB 3 Enterprise: Storage Engine Determines Workflow

InfluxDB 3 Enterprise has two cases:
- Cluster upgraded to the new storage engine: use `influxdb3 create backup`, `influxdb3 status backup`, `influxdb3 create restore`, and `influxdb3 status restore`.
- Cluster still running the legacy Parquet engine: use the separate manual object-storage copy procedure.

Example on the upgraded storage engine:

~~~bash
influxdb3 create backup --name base
influxdb3 status backup --name base

influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

influxdb3 create restore --backup base
influxdb3 status restore
~~~

Backups run asynchronously; confirm `completed` status before creating child incremental backups. Restore is a point-in-time rollback, not an additive merge; restore runs asynchronously on a live cluster and only one restore can run at a time. Built-in backup/restore commands are available only on clusters with the upgraded storage engine and must target a node with the proper compaction role. https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/

### 13.4. Query Dialects in InfluxDB 3

InfluxDB 3 Core supports SQL and InfluxQL; InfluxDB 2.x Flux is not supported in Core. Validation queries must match the application's dialect. SQL suits `COUNT(*)`, `MIN`/`MAX`, `DATE_BIN()`, and table-level reconciliation. https://docs.influxdata.com/influxdb3/core/query-data/sql/

## 14. Acceptance Example: 100 Sensors Over 7 Days

### 14.1. Expected Data

Suppose:
- 100 continuously operating sensors.
- Each sensor writes one point per minute.
- Measurement `temperature` has representative field `value`.
- Verification window runs from 2025-01-01 00:00 UTC to before 2025-01-08 00:00 UTC.

Expected samples per sensor:

\[
7 \times 24 \times 60 = 10{,}080
\]

Total:

\[
100 \times 10{,}080 = 1{,}008{,}000\ points
\]

### 14.2. Restore Outcome

Suppose queries return:
- Source manifest: 1,008,000 `value` samples.
- Restore: 1,007,400 `value` samples.

Variance:

\[
1{,}007{,}400 - 1{,}008{,}000 = -600
\]

Variance percentage:

\[
\frac{-600}{1{,}008{,}000} \times 100 \approx -0.0595\%
\]

Count-based coverage rate:

\[
\frac{1{,}007{,}400}{1{,}008{,}000} \times 100 \approx 99.9405\%
\]

Do not hastily conclude "600 random missing points." Group by `sensor_id` and `time(1h)` to pinpoint where gaps sit. For instance, sensor A missed 6 hours (360 samples) and sensor B missed 4 hours (240 samples); total variance equals exactly 600 and isolates the affected scope.

### 14.3. Acceptance Decision

- If backup cutoff preceded 00:00 on Jan 8 and RPO allows losing post-cutoff data, compare only up to actual cutoff.
- If the 600 points fell inside the confirmed protected window, investigate shards/WAL, tag filters, field invariants, or queries.
- If counts match yet `quality` is short 500 values, point counts may pass while quality data is incomplete.
- If counts and time coverage match while aggregates diverge, compare sample records and check overwrites/field types.

Mark PASS only when variances sit within approved tolerances and business queries all work.

## 15. Common Errors During Post-Restore Verification

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Total count lower than source | Different cutoff, WAL/cache excluded from backup, representative field missing | Establish RPO/cutoff, verify field invariant, and compare per time slice |
| Count higher than source | Wider query range, shard backup included out-of-range data, retries created new timestamps | Compare identical UTC bounds and tag filters |
| First/last match yet dashboards have gaps | Mid-period data loss | Count per hour/day and per sensor |
| Point count matches yet field count is low | A field is absent on some points or fields were lost | Reconcile each field key individually |
| Queries return empty after restore | Querying wrong database/bucket/organization/table | List metadata and confirm query target |
| SQL/Flux query fails to execute | Wrong dialect or version | InfluxDB 1.x InfluxQL, 2.x Flux/InfluxQL per API, 3 Core SQL/InfluxQL |
| Restored to new bucket/database yet app sees no data | Client still pointing to old destination | Update datasource and run smoke tests with real tokens |
| Out-of-range data appears | InfluxDB 1.x backups select whole shards | Reconcile strictly inside requested window, note shard coverage |
| Last timestamp earlier than source | RPO, snapshot, or WAL boundary | Identify actual recovery point and compare against RPO |
| Count doubled | Counted multiple fields or summed duplicate series | Use one representative field, group by tags, never sum field counts |
| Aggregates differ despite equal count | Overwritten values, changed data type, or wrong tag mapping | Compare sample records, min/max/mean, and tag distributions |
| Long queries time out/truncate on Core | Large time range or overly wide result set | Split into small slices, use `COUNT`/`DATE_BIN`, select only needed columns |

## 16. Post-Restore Acceptance Checklist

### Scope and Manifest

- [ ] Verified exact backup ID, source/target versions, and storage engine.
- [ ] Recorded backup time, snapshot, WAL watermark, and actual RPO.
- [ ] Locked `T_start`, `T_stop`, `T_cut` in UTC.
- [ ] Verified exact database/bucket/organization/retention.

### Metadata and Schema

- [ ] Required databases/buckets/tables/measurements exist.
- [ ] Retention policy/duration matches.
- [ ] Critical field keys and types are accurate.
- [ ] Critical tag keys and tag groups are complete.
- [ ] Queries point to the exact post-restore database/bucket/table.

### Counts and Time Bounds

- [ ] Clearly defined point count vs. field-value count.
- [ ] Representative field exists on every point if used for point counting.
- [ ] Source and restore counts use identical time windows, tag filters, and fields.
- [ ] Hourly/daily counts show no unexpected gaps.
- [ ] First/last timestamps match RPO and retention.
- [ ] Verified across critical sites/sensors/hosts.

### Values and Queries

- [ ] Min/max/mean/sum match expectations for field types.
- [ ] Start/middle/end sample records match.
- [ ] Real dashboard/API queries execute cleanly.
- [ ] Tokens, read permissions, tasks, datasources, and client connections verified.
- [ ] Tested both long-range queries and drill-down queries.

### Sign-Off

- [ ] Variances quantified and either root-caused or accepted per policy.
- [ ] Did not confuse extra out-of-shard-window data with missing data.
- [ ] Did not confuse field counts with point counts.
- [ ] Query evidence and counts stored outside the newly restored instance.
- [ ] Data owner signed off PASS / CONDITIONAL PASS / FAIL.

## 17. Self-Check Exercises

### Exercise 1 — Points and Field Values

A point has 4 fields. If `COUNT(value)` returns 1,000,000, can we conclude there are 4,000,000 points?

**Answer:** No. That represents one million field values of `value`. One point has multiple fields; never sum field counts to derive point counts.

### Exercise 2 — Representative Field

Why must you pick a field always present on every point?

**Answer:** `COUNT(field)` counts only non-null values. If the field is absent on some points, the count falls short of actual point counts.

### Exercise 3 — Time Ranges

Why use start-inclusive and stop-exclusive bounds?

**Answer:** Adjacent windows avoid double-counting timestamps right on the boundary.

### Exercise 4 — v1 Time-Based Backups

Why can an InfluxDB 1.x restore contain data outside `-start`/`-stop`?

**Answer:** Backups select entire shards intersecting the time range rather than clipping individual points.

### Exercise 5 — WAL/Cache

Do InfluxDB 1 OSS backups include the WAL and in-memory cache?

**Answer:** No per `influxd backup` documentation; determine actual cutoff/RPO accordingly.

### Exercise 6 — Flux Grouping

To get one total count across an entire measurement over all series, why use `group(columns: [])`?

**Answer:** To merge series/tables under an empty group key prior to counting, rather than returning separate counts per series.

### Exercise 7 — Time Coverage

Can data still be missing even if first and last timestamps match?

**Answer:** Yes. An entire hour or day in the middle could be missing; count across time windows.

### Exercise 8 — InfluxDB 2 Buckets

Why might old queries return empty after restoring a bucket into a new bucket?

**Answer:** Old queries may still target the old bucket ID/name; update query targets.

### Exercise 9 — InfluxDB 3 Core

Does InfluxDB 3 Core have built-in backup/restore commands?

**Answer:** No per current Core documentation; use the manual object-storage procedure in prescribed order.

### Exercise 10 — Core Recovery Point

Why might the newest pre-incident data be missing after a Core restore?

**Answer:** Recovery returns to the newest snapshot in the backup; post-snapshot writes can be absent if the corresponding WAL is no longer in the backup.

### Exercise 11 — Equal Counts, Wrong Aggregates

If counts match yet means differ, what should be checked?

**Answer:** Sample values, tag mappings, field types, overwrites, and sum/min/max; equal counts do not prove point contents match.

### Exercise 12 — Query Dialects

Which query languages fit InfluxDB 3 Core?

**Answer:** SQL or InfluxQL. InfluxDB 2.x Flux is not supported in InfluxDB 3 Core.

## 18. Key Takeaways

- A successful restore command does not replace data acceptance testing.
- Point counts, field-value counts, series counts, and request counts are distinct metrics.
- In TSM, `COUNT(field)` counts non-null field values; it equals point count only when that field appears on every point.
- Always compare identical measurements, fields, tag filters, and UTC time windows.
- Use hourly/daily and tag-grouped counts to uncover mid-range gaps.
- Accurate first/last timestamps alone are insufficient; verify continuity and freshness.
- InfluxDB 1.x time-based backups take whole shards and skip WAL/cache; out-of-range data or missing un-protected writes may occur.
- InfluxDB 2.x existing-bucket restores require bucket mapping; full restores also involve metadata/tokens.
- InfluxDB 3 Core uses manual object-storage backup/restore; Enterprise provides built-in CLI on the upgraded storage engine and manual workflows on the legacy Parquet engine.
- InfluxDB 3 Core uses SQL/InfluxQL, not Flux; split long queries into slices matching time-range limits.
- Sign off acceptance only when counts, time bounds, schemas, aggregates, and business queries all have supporting evidence.

## Official Reference Documentation

1. [InfluxDB 1 OSS — Back up and restore data: backup format, shard-based time ranges, WAL/cache and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
2. [InfluxDB 1 OSS — influxd restore command and flags](https://docs.influxdata.com/influxdb/v1/tools/influxd/restore/)
3. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
4. [InfluxDB OSS v2 — Back up data with influx backup](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/)
5. [InfluxDB OSS v2 — Restore data, bucket mapping, full restore and token hashing](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/)
6. [InfluxDB OSS v2 — Flux query guide: filter, group and aggregateWindow](https://docs.influxdata.com/influxdb/v2/query-data/flux/)
7. [InfluxDB OSS v2 — aggregateWindow() reference](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/)
8. [InfluxDB 3 Core — Back up and restore data: object storage order and recovery expectations](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/)
9. [InfluxDB 3 Enterprise — Back up and restore: upgraded engine vs Parquet engine](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/)
10. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
11. [InfluxDB 3 Core — SQL aggregate and selector functions](https://docs.influxdata.com/influxdb3/core/reference/sql/)
12. [InfluxDB 3 Core — Query data and time-range limits](https://docs.influxdata.com/influxdb3/core/get-started/query/)

*Commands and limits in this lesson correspond to their respective versions/engines. InfluxDB 1.x and 2.x TSM use InfluxQL/Flux depending on version; InfluxDB 3 Core supports SQL/InfluxQL and does not support Flux. InfluxDB 3 Enterprise backup/restore depends on whether the cluster uses the upgraded storage engine or legacy Parquet engine. This article has not yet passed the STEP 6 NEW technical Content QA review.*
