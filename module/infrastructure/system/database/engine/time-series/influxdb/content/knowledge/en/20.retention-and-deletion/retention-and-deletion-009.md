# Pre- and Post-Deletion Verification and Impact on Aggregated Data

> **Chapter:** Retention and Deletion. **Scope:** inventorying the exact data scope before deletion, selecting the appropriate operation for InfluxDB 1.x, 2.x, or 3 Core/Enterprise, verifying data after deletion, and handling affected aggregates. Examples use measurement/table **env_sensor**, tags **site**/**device_id**, field **temperature_c**, and rollup **env_sensor_5m**.

A successful delete command indicates only that the server accepted or processed the request per version mechanics. It does not prove target data has vanished completely, and even less does it prove derived aggregates have been corrected. For controlled deletion, record the scope and baseline metrics beforehand, execute using the exact version's syntax, and then re-run verification queries with the same time bounds and tag conditions.

The easiest detail to miss is that aggregated data is typically written to another measurement, bucket, table, or database. Deleting points from the source does not automatically delete or recompute previously written rollups. Whenever raw data is deleted due to erroneous values, compliance mandates, or retention policy changes, explicitly identify which derived copies must also be updated.

## 1. Learning Objectives

After this lesson, you can:

1. Identify the exact database/bucket, measurement/table, tags, fields, and time range before deleting.
2. Record sample counts, min/max timestamps, and verification values prior to deletion.
3. Use read queries to simulate deletion scope before executing destructive commands.
4. Distinguish **DELETE**, **DROP SERIES**, **DROP MEASUREMENT**, and retention policies in InfluxDB 1.x.
5. Use the CLI or **/api/v2/delete** in InfluxDB 2.x, understanding predicates and field limitations.
6. Distinguish table/database deletion in InfluxDB 3 Core from Enterprise row-level deletion.
7. Understand soft delete, hard delete, data-only deletion preserving schemas, and row-level deletion.
8. Understand why deletion can be asynchronous or why data still occupies disk space after becoming unqueryable.
9. Verify post-deletion using the exact same time range, tag predicate, and field used beforehand.
10. Assess impact on continuous queries, Flux Tasks, downsampling, rollups, caches, and dashboards.
11. Recompute aggregates from remaining source data, avoiding stale metrics.
12. Design an auditable and traceable checklist for production deletion operations.

## 2. Data Deletion and Retention Expiration Are Two Different Things

**Explicit deletion** starts from a specific request: removing points for a measurement, a tag group, or a time window. **Retention** is an automatic policy expiring data by timestamp age.

| Criterion | Explicit Deletion | Retention |
|---|---|---|
| Initiated by | Operator or administrative application | Database/bucket/retention policy configuration |
| Scope | Measurement, tag, time range, row, or table depending on version | All data exceeding retention age |
| Timing | When command is sent or request is processed by system | Per engine enforcement schedule |
| Verification | Before/after comparison using selected predicate | Checking expired data and retention cycle |
| Common goal | Fix bad data, remove a device, purge a time window | Control data growth per policy |

Never use manual delete commands in place of retention if the goal is long-term lifecycle management. Conversely, shortening retention is not an appropriate way to remove one tag or a few bad points while keeping other valid data.

## 3. Pre- and Post-Deletion Verification Workflow

Apply the same workflow across all generations:

```text
1. Identify exact instance and version
2. Identify database/bucket and measurement/table
3. Finalize time range, timezone, and tag predicate
4. Run preview query; save count/min/max and representative samples
5. Check backups/snapshots and dependent rollups
6. Execute deletion operation matching the version
7. Wait for operation completion per engine mechanics
8. Re-run verification query with the same conditions
9. Inspect rollups, caches, and dashboards
10. Record outcome, operator, and timestamp
```

### 3.1 Defining Exact Scope

Before running commands, record at minimum:

| Attribute | Example |
|---|---|
| Instance/edition | InfluxDB OSS 2.10 |
| Database/bucket | `telemetry` |
| Measurement/table | `env_sensor` |
| Tag predicate | `site = hcm`, `device_id = s-01` |
| Field to inspect | `temperature_c` |
| Start | `2026-12-07T10:00:00Z` |
| Stop | `2026-12-07T11:00:00Z` |
| Time convention | UTC, start inclusive, stop exclusive |
| Dependent rollup | `env_sensor_5m` |
| Reason for deletion | Remove erroneous test data |

Never use local timestamps without a timezone. Convert bounds to UTC and state explicitly whether the upper bound is inclusive or exclusive. For InfluxDB 2.x API and InfluxDB 3 Enterprise row deletion, ranges are defined with `start`/`min-time` inclusive and `stop`/`max-time` exclusive.

### 3.2 Saving a Pre-Delete Baseline

A baseline provides metrics to compare post-operation. Depending on the question, save:

- Count of values for a representative field.
- Minimum/maximum timestamps within scope.
- Affected tag groups.
- Representative rows confirming the right device/time window.
- Corresponding rollup metrics.
- Query timestamp and system version.

If a point has multiple fields, **COUNT(temperature_c)** counts non-NULL temperature values, not necessarily the total number of points. Use the same stable field for both checks; if verifying multiple fields, record separate baselines for each field.

### 3.3 Previewing with Read Queries

The preview query must use the exact database, measurement/table, tag predicate, and time range planned for deletion. Never run a broad overview query and infer deletion scope from it.

For critical data, export or snapshot a copy per your active backup procedure and verify restore capability. An untested backup does not prove recoverability after an accidental deletion.

## 4. Pre-Delete Checks in InfluxDB 1.x

InfluxDB 1.x uses InfluxQL. Example inspecting temperature for a device at site `hcm` over one hour:

```sql
SELECT
  COUNT("temperature_c") AS sample_count,
  MIN("temperature_c") AS min_temperature_c,
  MAX("temperature_c") AS max_temperature_c
FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z';
```

Read sample points to verify tags and timestamps:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z'
ORDER BY time
LIMIT 20;
```

Save results before deleting. InfluxQL `DELETE` returns an empty result on success without listing deleted points; baseline queries and post-delete checks are therefore essential.

## 5. Pre-Delete Checks in InfluxDB 2.x

InfluxDB OSS 2.x uses buckets, organizations, and Flux. Example counting temperature samples:

```flux
from(bucket: "telemetry")
  |> range(
    start: 2026-12-07T10:00:00Z,
    stop: 2026-12-07T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm" and
    r.device_id == "s-01"
  )
  |> count()
```

In Flux, **range()** uses an inclusive `start` and exclusive `stop`. Filtering by **_field** ensures the baseline counts the exact field used for verification.

Read representative rows:

```flux
from(bucket: "telemetry")
  |> range(
    start: 2026-12-07T10:00:00Z,
    stop: 2026-12-07T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm" and
    r.device_id == "s-01"
  )
  |> sort(columns: ["_time"])
  |> limit(n: 20)
```

If queries use a different field, adjust **_field** accordingly and record separate baselines. Do not sum counts across multiple fields and call that the point count if a point can hold multiple fields.

## 6. Pre-Delete Checks in InfluxDB 3 SQL

InfluxDB 3 uses databases and tables; SQL queries can group by tags:

```sql
SELECT
  site,
  device_id,
  COUNT(temperature_c) AS sample_count,
  MIN(time) AS first_sample,
  MAX(time) AS last_sample,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
  AND site = 'hcm'
  AND device_id = 's-01'
GROUP BY site, device_id;
```

To inspect samples:

```sql
SELECT time, site, device_id, temperature_c, humidity_pct
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
  AND site = 'hcm'
  AND device_id = 's-01'
ORDER BY time
LIMIT 20;
```

Select the exact database via **--database** in the CLI or **db** in the HTTP Query API. In InfluxDB 3, table names correspond to measurements; do not confuse databases with tables. When using SQL on Enterprise, read permission and delete permission are separate privileges.

## 7. InfluxDB 1.x: DELETE, DROP SERIES, and DROP MEASUREMENT

Three commands have distinct scopes:

| Command | Effect | Key Note |
|---|---|---|
| **DELETE** | Deletes points by measurement and/or tag/time conditions | Does not remove series from index |
| **DROP SERIES** | Deletes points belonging to series and removes series from index | Scoped by measurement/tag series |
| **DROP MEASUREMENT** | Deletes all data and series of a measurement | Broad scope, not limited to a time range |

### 7.1 DELETE by Tag and Time

Example deleting one device's data over a one-hour span:

```sql
DELETE FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z';
```

InfluxQL **DELETE** does not support fields in **WHERE**. You cannot use **temperature_c > 30** directly as a deletion condition. To remove points based on field values, identify matching timestamps/tags via a read query first and design deletion around supported conditions; never replace a field condition with a broader predicate without previewing.

### 7.2 DELETE vs. DROP SERIES

```sql
DELETE FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01';
```

This command deletes points of matching series without removing series from the index. **DROP SERIES** deletes points and removes series from the index. If the goal is simply removing points within a time span, prefer `DELETE` with an explicit time predicate.

### 7.3 DROP MEASUREMENT and DROP DATABASE

```sql
DROP MEASUREMENT "env_sensor";
```

This deletes all data and series of the measurement. **DROP DATABASE** deletes data, measurements, series, continuous queries, and retention policies of the database. Neither is the way to delete a small window of data.

A `DROP` operation may return an empty result even when the object name does not exist in certain cases. Therefore, verify the object and baseline beforehand, then inspect the catalog/measurements afterward.

## 8. InfluxDB 2.x: Deleting via CLI and HTTP API

### 8.1 Using influx delete

InfluxDB 2.x supports deleting within a bucket by time range and predicate over measurement/tags:

```bash
influx delete \
  --bucket telemetry \
  --start '2026-12-07T10:00:00Z' \
  --stop '2026-12-07T11:00:00Z' \
  --predicate '_measurement="env_sensor" AND site="hcm" AND device_id="s-01"'
```

If **--predicate** is omitted, the command deletes all data in the bucket within the time range. Never run without it when targeting only one measurement or device.

### 8.2 Using /api/v2/delete

HTTP API example:

```bash
curl --request POST 'http://localhost:8086/api/v2/delete?org=example-org&bucket=telemetry' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
    "start": "2026-12-07T10:00:00Z",
    "stop": "2026-12-07T11:00:00Z",
    "predicate": "_measurement=\"env_sensor\" AND site=\"hcm\" AND device_id=\"s-01\""
  }'
```

**start** is inclusive, **stop** is exclusive. The API allows filtering by measurement and tags; InfluxDB 2.10 does not support deletion by field. The token requires appropriate write/delete permission on the bucket.

### 8.3 When the Command Succeeds Yet Disk Usage Does Not Drop

In InfluxDB OSS 2.x, after a delete request finishes, data is no longer queryable, yet files on disk can remain until compaction processes them. In InfluxDB Cloud (TSM), requests are queued and handled asynchronously; a `2xx` response confirms acceptance/queuing, not immediate disappearance from all queries.

Thus, separate two questions:

- **Logical verification:** does data still appear in queries?
- **Physical reclamation:** has compaction reclaimed disk space?

Never rely on disk usage as the sole verification check for deletion results.

## 9. InfluxDB 3 Core: Deleting a Table or Database

InfluxDB 3 Core currently supports deletion at the table/database level; there is no selective row-level delete like Enterprise. If you only need to remove a set of points by tag and time, never assume InfluxQL `DELETE` or **/api/v2/delete** from TSM provides identical behavior across all Core builds. Pick the right API and edition in use.

### 9.1 Soft Deleting a Table

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  env_sensor
```

By default, Core soft-deletes tables: the table is scheduled for deletion and becomes unqueryable. Hard deletion can be scheduled with a timestamp or executed immediately via **--hard-delete now**.

Do not use a single **SHOW TABLES** result to conclude hard deletion finished. For databases, the list API supports a **show_deleted** parameter to include soft-deleted databases; verify lifecycle and hard-delete timing per your exact release's API/CLI.

### 9.2 Hard Deleting a Table

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  --hard-delete now \
  env_sensor
```

**--hard-delete now** requests immediate permanent deletion. Hard deletion can also be scheduled with an ISO 8601 timestamp. Deleting a table is irreversible; run only after verifying scope and backups.

### 9.3 Deleting a Database

The database API supports soft deletion and scheduled hard deletion. The API also offers the **data_only** parameter to delete data inside the database while preserving schemas and resources; **remove_tables** combined with **data_only=true** can remove table resources while preserving database-level resources. Check API docs and your running version before using these options.

Soft delete makes the database unqueryable. Hard delete permanently wipes data and cannot be recovered with a standard query.

## 10. InfluxDB 3 Enterprise: Row-Level Deletion

Row-level deletion is an Enterprise feature requiring the upgraded storage engine. On new clusters from Enterprise 3.11+, the upgraded engine is default; clusters started on 3.10 or earlier must run the storage engine upgrade procedure before use.

### 10.1 Time Range and Tag Predicate Scope

A row-delete request requires a mandatory time scope:

- **--min-time**: inclusive lower bound.
- **--max-time**: exclusive upper bound.
- **--all-time**: all time.

Tag predicates support only tag equality comparisons combined with **AND**. **OR**, **NOT**, **IN**, and field conditions are unsupported.

Logical scope example to delete:

```text
database = telemetry
table = env_sensor
time in [2026-12-07T10:00:00Z, 2026-12-07T11:00:00Z)
site = "hcm"
device_id = "s-01"
```

Required permission is **db:<DATABASE_NAME>:delete**; deleting in the **_internal** database requires an admin token.

### 10.2 Asynchronous Deletion

When running **influxdb3 delete rows**, the server records the delete request and persists it to object storage. The compactor applies the request when rewriting affected run sets. By default, deletes may wait up to 24 hours before application; **--row-delete-min-age** adjusts this delay.

Therefore, the command returning success does not mean immediate subsequent queries must return zero rows. Track status via:

```sql
SELECT *
FROM system.row_deletes;
```

You can use API **GET /api/v3/row_delete_requests** to view requests. Enterprise limits clusters to at most 1,000 pending requests. Pending requests can be canceled with **influxdb3 cancel row-delete** before the compactor applies them.

### 10.3 Known Limitations to Know

Current docs note several issues to check post-delete:

- Rows in an un-compacted ingest tail may still appear even if the request reports **completed**.
- If rows that should have been deleted remain visible, wait for affected data to compact, re-submit the delete request, and verify counts.
- Querying **system.row_deletes** after an **--all-time** command without a tag predicate may return HTTP `500`; use **GET /api/v3/row_delete_requests** to monitor in that case.

Never mark a deletion complete solely from request status; always run a verification query on data.

## 11. Retention in InfluxDB 1.x and 2.x

### 11.1 InfluxDB 1.x Retention Policy

InfluxDB 1.x enforces retention policies by shard group. By default, retention enforcement checks roughly every 30 minutes and drops an entire shard group once the group's time region expires. It does not split a shard group into individual points.

For instance, a retention policy with **DURATION 3d** and shard group duration **1d** can keep some data longer than exactly three days, because the shard group is dropped only once its full time span exceeds retention. Changing **DURATION** shorter than the current shard group duration also does not split active open shards.

### 11.2 InfluxDB 2.x Bucket Retention

InfluxDB 2.x uses bucket retention periods. OSS runs retention enforcement every 30 minutes by default and drops shard groups, not individual points. Only cold shards are deleted; data backfilled into expired shards can remain on disk until the shard returns to cold and the retention service processes it.

Actual time before data disappears can fall within retention period plus shard group duration and enforcement cycle. In OSS 2.x, points remain queryable until the retention service drops the shard group; in Cloud TSM, expired points may be tombstoned and filtered from queries before compaction reclaims space.

### 11.3 Do Not Confuse Zero Retention Across Generations

In InfluxDB 1.x/2.x, infinite retention is expressed as **INF** or bucket retention **0** depending on API. In InfluxDB 3, use **none** for infinite retention. Specifically in InfluxDB 3, **0d**/**0h** means data expires immediately at query time, rather than infinite as in legacy TSM generations.

## 12. Retention in InfluxDB 3 Core and Enterprise

### 12.1 InfluxDB 3 Core

Core supports database-level retention only. Retention is set at database creation and cannot be changed afterward; changing it requires creating a new database and migrating data. Core does not support table-level retention.

Crucially, Core enforces retention at query time: expired points are filtered from query results even while physical data remains in storage until the retention enforcement service deletes it completely. Thus, queries showing no data does not guarantee space has been reclaimed.

### 12.2 InfluxDB 3 Enterprise

Enterprise supports database-level and table-level retention:

- Database retention is the default for tables.
- Table retention overrides database retention for that table.
- Database retention can be updated after creation.
- Table retention is set only at table creation; updating after creation is currently unsupported.

Retention enforcement filters expired points at query time, then deletes files containing only expired data or compacts/rewrites mixed files to strip expired portions. Physical reclamation timing depends on the retention service schedule and compaction.

### 12.3 Pre-Checks Before Changing Retention

Before reducing retention:

1. List databases/buckets and current retention settings.
2. Check shard group duration in InfluxDB 1.x/2.x.
3. Identify any raw data still needed for rollup recomputation.
4. Check whether rollups have separate retention and must outlive raw data.
5. Identify the time range of data that will expire once the new config takes effect.
6. Run baseline queries on the region about to expire.
7. Record the change timestamp and post-enforcement verification results.

Do not reduce raw data retention before confirming no downsampling/backfill jobs still need to read that interval.

## 13. Why Deleting Raw Data Does Not Automatically Fix Aggregates

Downsampled/rollup data is stored separately. Continuous Queries in InfluxDB 1.x, Flux Tasks in InfluxDB 2.x, or downsampling jobs in InfluxDB 3 can write results into another measurement, bucket, or table. Deleting raw points does not automatically trigger a cascade delete on those targets.

Suppose the 5-minute window for **hcm/s-01** has six samples:

| Temperature Value | Role |
|---|---|
| `28.0` | Valid sample |
| `28.2` | Valid sample |
| `28.4` | Valid sample |
| `28.6` | Valid sample |
| `29.3` | Valid sample |
| `31.0` | Sample identified as erroneous test data |

Before deletion, the sum is 173.5, count is 6, and mean is 28.9167°C. Removing the 31.0 sample leaves source data with:

```text
new_sum   = 173.5 - 31.0 = 142.5
new_count = 6 - 1 = 5
new_mean  = 142.5 / 5 = 28.5 °C
```

If rollup **env_sensor_5m** still holds mean 28.9167°C, dashboards reading the rollup continue displaying stale numbers even though raw data is fixed. Aggregates must be addressed too.

## 14. Workflow to Fix Rollups After Deleting Raw Data

### 14.1 Identify All Derived Targets

List components reading or storing data from the raw source:

- 1-minute, 5-minute, 1-hour rollup measurements/tables.
- Dedicated aggregated buckets/databases.
- Continuous Queries or Flux Tasks.
- Downsamplers/Processing Engine triggers.
- Last Value Caches, Distinct Value Caches, or application caches.
- Dashboards, alerts, APIs, and exported files caching results.

Do not assume only a single aggregate table exists. One raw source can feed multiple rollup tiers and downstream systems.

### 14.2 Delete or Mark Stale Aggregates in the Exact Scope

Rollup intervals typically use the window's start timestamp, not the raw point's timestamp. For example, raw points fall in **[10:00, 10:05)**, while the rollup row is stamped at **10:00**. When deleting/updating rollups, use the time range matching the rollup bucket timestamp and preserve exact tag dimensions.

If recomputation produces no new row because the window no longer has samples, explicitly delete the stale rollup row; simply re-running aggregation may write nothing and leave the old row intact.

### 14.3 Recompute from Remaining Raw Data

Re-read all remaining valid raw points in the affected bucket using the exact same:

- Window interval and origin.
- Tag dimensions.
- Fields and aggregate functions.
- Null policy and filter conditions.
- Representative bucket timestamp.

For multi-tier rollups, retain **sum** and **count** to compute weighted averages. Never take AVG of AVG when group sample counts differ.

### 14.4 Write Back and Verify Downstream

After writing new aggregates:

1. Query the rollup table/bucket directly.
2. Compare `count`, `sum`, `min`, `max`, and `avg` against raw data.
3. Verify dashboards and alerts read the right destination.
4. Refresh or invalidate caches if applications maintain separate caches.
5. Record formula version and recomputation timestamp.

Do not treat a correct raw query as proof that dashboards are right; dashboards may read rollups or another cache.

## 15. Impact on Aggregates by Generation

| Generation | Raw Deletion | How to Handle Rollups |
|---|---|---|
| InfluxDB 1.x | InfluxQL `DELETE` or retention policy | Delete corresponding rollup buckets with `DELETE`, then recompute and rewrite from remaining raw |
| InfluxDB 2.x OSS | **/api/v2/delete** or bucket retention | Delete outputs in rollup bucket via delete API, re-run Flux Task over affected range |
| InfluxDB 3 Core | Delete table/database; no selective row-level delete | To fix a subset, build/rebuild rollup table and switch consumers; if wiping whole table, delete target table |
| InfluxDB 3 Enterprise | Row-level delete or retention | Submit deletes to raw and derived tables per separate scopes, wait for compactor, then recompute aggregates |

In InfluxDB 1.x/2.x, writing the same point key can overwrite corresponding fields, yet if recomputation produces no row, the stale row remains. Therefore, explicitly deleting stale rollup rows in the affected window before rewriting is easier to control.

In InfluxDB 3 Core, Enterprise's row-delete command is unavailable. If only a few rollup buckets need fixing, consider building a new target table, recomputing all needed buckets, verifying, and cutting dashboards/APIs over to the new table. This avoids dropping an active production rollup table mid-flight.

In Enterprise, deletes on raw and deletes on rollup are two separate requests. Wait for each request to complete and verify independently; the compactor does not infer that another table's aggregates must also change.

## 16. End-to-End Practical Example

**Context:** database/bucket **telemetry**, raw **env_sensor**, rollup **env_sensor_5m**. Need to remove one faulty test temperature sample for device **s-01** at site **hcm** in the 10:00–10:05 UTC window.

### Step 1 — Preview Raw Source

InfluxDB 3 SQL:

```sql
SELECT
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS sum_temperature_c,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

Save results and inspect representative rows to confirm the 31.0°C point sits in the intended scope.

### Step 2 — Preview Rollup

```sql
SELECT
  time,
  site,
  device_id,
  avg_temperature_c,
  sample_count
FROM env_sensor_5m
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

Confirm the rollup holds the matching bucket and save current values. Do not assume rollup timestamps always match point event time; verify how the downsampling job stamps bucket timestamps.

### Step 3 — Delete Raw with Edition-Appropriate Tool

- InfluxDB 1.x: use InfluxQL **DELETE FROM** with tag and time predicates.
- InfluxDB 2.x: use **influx delete** or **POST /api/v2/delete** with **_measurement** and tag predicates.
- InfluxDB 3 Enterprise: use **influxdb3 delete rows** with database, table, min/max time, and tag predicate; wait for compactor.
- InfluxDB 3 Core: cannot delete a single individual row; re-evaluate scope and select an appropriate table/database approach.

Do not run one version's command example on another version simply because both expose v1/v2 compatibility APIs.

### Step 4 — Verify Raw Post-Deletion

Re-run the exact baseline query from Step 1. In InfluxDB 3 Enterprise, check row-delete request status and wait for the compactor; if the request is **completed** yet rows linger in the ingest tail, wait for data compaction, re-verify, and handle per your version's known issues.

### Step 5 — Fix Rollup

Delete the stale rollup row for bucket 10:00–10:05 and **hcm/s-01** using your version's mechanism. Recompute from remaining raw data. In the example above, the new result should have 5 samples and a mean of 28.5°C.

### Step 6 — Verify Dashboards

Query **env_sensor_5m** directly, then open the dashboard or run the equivalent query the dashboard uses. If raw and rollup match yet the dashboard is wrong, inspect caches, query time range, timezone, and the panel's data source.

## 17. Common Verification Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `DELETE` returns success yet queries still return points | Wrong time bounds/tags, or asynchronous delete mechanism | Re-run preview, check delete/retention status |
| Post-delete count is not 0 | Deleted only one field/tag group, or wrong measurement | Check exact predicate and field baseline |
| Disk space does not drop | Tombstones, retention enforcement, or compaction unfinished | Separate query visibility from physical reclamation |
| InfluxDB 1.x still shows series after `DELETE` | `DELETE` does not remove series from index | Use `DROP SERIES` if index removal is genuinely needed |
| InfluxDB 2.x predicate fails to delete by temperature | Delete API lacks field predicate support | Select by time/measurement/tag; derive scope from read query |
| InfluxDB 3 Core lacks row delete command | Row-level delete is an Enterprise feature | Use table/database lifecycle or choose Enterprise |
| Enterprise reports `completed` yet rows remain | Un-compacted ingest tail or ghost-row issue | Wait for compaction, re-run delete if needed, verify counts |
| Raw deleted yet dashboard shows old numbers | Rollups/caches are separate data | Delete or recompute every derived target |
| Rollup still has row though raw has zero samples | Recomputation job emits no row for empty bucket | Explicitly delete stale rollup row |
| Retention lowered yet data hasn't vanished from disk | Shard group/compaction or retention service hasn't run | Check shard duration and enforcement schedule |
| Core retention cannot be updated | Retention immutable after database creation | Create new database and migrate per Core docs |
| **SHOW TABLES** lists strange table name after Core soft delete | Renamed entry awaiting hard delete | Check deleted timestamp suffix and hard-delete schedule |

## 18. Self-Check Exercises

### Exercise A — Pre-Delete Preview

Requirement: count **temperature_c** values for **hcm/s-01** in **[10:00, 10:05)** in InfluxDB 3.

**Answer:**

```sql
SELECT COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

### Exercise B — InfluxQL DELETE

An operator wants to delete **env_sensor** points for site `hcm` over one hour. Can **temperature_c > 30** be used directly in the `DELETE` condition?

**Answer:** No. InfluxQL `DELETE` does not support fields in `WHERE`. Determine scope via read queries and use supported tag/time conditions.

### Exercise C — InfluxDB 2.x Delete API

If **predicate** is omitted in **/api/v2/delete**, what is the deletion scope?

**Answer:** All data in the bucket within the `start`/`stop` time range. Always include a predicate when targeting only one measurement or tag group.

### Exercise D — InfluxDB 3 Core

Can Core delete a single row by tag and time like Enterprise?

**Answer:** No. Core supports deleting tables/databases; row-level deletion is an Enterprise feature with the upgraded storage engine.

### Exercise E — Enterprise Row-Delete

An Enterprise request returned success, yet queries still show rows. Can you conclude the command failed?

**Answer:** Not yet. Row deletion is asynchronous and applied by the compactor only when rewriting run sets. Check request status, wait for compaction, then re-query; handle ghost rows per version guidance.

### Exercise F — Rollup Still Holds Old Numbers

Raw count dropped from 6 to 5 yet the rollup still keeps the old mean. Why?

**Answer:** Rollups are stored separately; deleting raw does not cascade to rollups. You must delete or recompute the rollup bucket from remaining raw data.

### Exercise G — 3 Core Retention

In InfluxDB 3 Core, how do you change an existing database's retention from 30 days to 7 days?

**Answer:** Core does not allow changing retention after database creation. Create a new database with the desired retention and migrate data.

## 19. Checklist Before Closing a Deletion Request

- [ ] Confirmed exact InfluxDB edition and version.
- [ ] Recorded database/bucket, measurement/table, and tag predicate.
- [ ] Normalized `start`/`stop` to UTC and verified inclusive/exclusive bounds.
- [ ] Previewed with read queries matching planned deletion scope.
- [ ] Saved count, min/max timestamps, tag groups, and representative samples.
- [ ] Verified backups/snapshots and recoverability.
- [ ] Checked retention policy, shard group duration, and enforcement schedule.
- [ ] Identified dependent rollups, tasks, continuous queries, caches, and downstream systems.
- [ ] Used the exact `DELETE`/`DROP`/API mechanism for the generation.
- [ ] Avoided field predicates in InfluxQL `DELETE` or InfluxDB 2.x delete API.
- [ ] Avoided Enterprise row-delete on Core.
- [ ] For Enterprise, verified upgraded storage engine and delete permissions.
- [ ] Waited for asynchronous processing/compaction if required by version.
- [ ] Re-ran exact baseline queries post-deletion.
- [ ] Checked rollups and recomputed or deleted stale aggregate rows.
- [ ] Verified dashboards/APIs/caches and recorded final results.

## 20. Conclusion

Pre- and post-deletion verification is part of the deletion operation itself, not an optional afterthought. Before deleting, lock in the exact database, measurement/table, tags, and time range; save counts, timestamps, and representative samples. After deleting, re-run the exact same queries and wait for retention, compaction, or row-delete processing to complete per your version.

InfluxDB 1.x uses InfluxQL `DELETE`/`DROP` and shard-group retention; InfluxDB 2.x uses **/api/v2/delete** with time ranges and measurement/tag predicates; InfluxDB 3 Core deletes tables/databases and enforces database retention at query time; InfluxDB 3 Enterprise adds asynchronous row-level deletion and table-level retention. Each generation has distinct limits on field predicates, deletion scope, and physical reclamation timing.

Finally, raw data and aggregates are two independent data layers. Deleting raw data does not automatically fix rollups, continuous query outputs, Flux Task outputs, or caches. To ensure dashboards reflect the true post-deletion state, identify all derived targets, delete or recompute the exact aggregate buckets, and reconcile results against remaining source data.

### Official Documentation

- [InfluxDB 1.x — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB 1.x — Frequently asked questions: retention and shard groups](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently_encountered_issues/).
- [InfluxDB 2.x — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/).
- [InfluxDB 2.x — Delete API](https://docs.influxdata.com/influxdb/v2/api/delete/).
- [InfluxDB 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/).
- [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/).
- [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
