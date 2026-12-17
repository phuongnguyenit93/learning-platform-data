# Data Disappearing Due to Retention, Deletions, or Misdirected Tasks

## 1. Identify the Exact Failure Pattern

When a dashboard suddenly stops showing data, do not immediately assume the data was deleted. Three common groups of causes exist:

1. **Retention expired:** points are older than the retention policy, bucket, or database retention period. TSM typically deletes by shard group; InfluxDB 3 also filters expired points at query time.
2. **Deletion occurred:** an operator, script, API call, task, or automation deleted data, measurements, tables, retention policies, or databases.
3. **Task writing to the wrong destination:** a task still finishes successfully, yet reads from one bucket/database and writes to another. Dashboards continue reading the old source, making data appear missing.

Empty query results can also stem from picking the wrong organization, bucket/database, measurement/table, time range, timezone, or tag filter. The proper workflow scopes the issue first, then inspects retention, deletion history, and task routing. Never alter retention or run additional deletes before gathering evidence.

## 2. Triage: Confirm Where Data Is Missing

### 2.1. Record the Exact Scope

Before changing configuration, document:

- Version and edition: InfluxDB 1.x, OSS/Cloud 2.x, InfluxDB 3 Core, or Enterprise.
- Organization, database/bucket, retention policy, measurement/table.
- Searched time range, display timezone, and actual timestamps.
- Key tags such as `host`, `device_id`, `site`, `region`.
- Last timestamp when data appeared and first timestamp when dashboards went blank.
- Affected dashboards/queries; whether direct queries against InfluxDB show the same gap.

Do not record bucket names alone. In InfluxDB 2, two organizations can own buckets with identical names. Verify both organization and bucket ID or organization ID when inspecting APIs, tokens, and tasks.

### 2.2. Separate Query Errors from Storage Loss

Run a direct query with a slightly wider time range and fewer tag filters. For InfluxDB 2.x, Flux example:

```flux
from(bucket: "raw-telemetry")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-08T00:00:00Z)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> limit(n: 20)
```

If direct queries still find data while dashboards do not, check dashboard time variables, timezone, organization, bucket, measurement, and tag filters. If direct queries also return empty, proceed to inspect retention and deletions.

For InfluxDB 3, verify queries hit the right database and table. SQL example checking recent data:

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_reading
WHERE time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 20;
```

The time column may be named `time` or `_time` depending on the SQL/compatibility interface and schema in use. Check actual schemas before substituting column names from examples. If direct queries return data, the fault lies in the query/dashboard layer or application target configuration.

### 2.3. Use Timestamps to Narrow the Investigation

| Observation | Priority investigation path |
|---|---|
| Only older data is missing; new data still arrives | Retention, default retention policy, shard group duration |
| An entire measurement/table disappeared | Drop measurement/table command, rename, or task writing under another name |
| Multiple measurements in one bucket/database vanished together | Deleted bucket/database, dropped retention policy, or overly short retention |
| Only one site/device is missing | Delete predicate by tag, dashboard filter, task filter |
| Source has data, aggregated bucket is empty | Task, `to()` targeting wrong bucket/org, or task producing no output |
| Queries return empty immediately after changing retention in InfluxDB 3 | Query-time retention filter, even before physical files are cleaned |
| Delete reports complete yet data remains visible in InfluxDB 3 Enterprise | Async delete, compaction not yet applied, or known issue ghost rows |

## 3. Inspect Retention Across InfluxDB Generations

Retention operates on the point's timestamp, not when the client sent the point. A backfill job writing historical data into a short-retention bucket/database can cause newly ingested points to fall immediately outside the retention window.

### 3.1. InfluxDB 1.x: Retention Policies and Shard Groups

InfluxDB 1.x attaches retention policies (RP) to databases. Each RP has a duration, shard group duration, and optional default flag. First inspect RPs and shards:

```sql
SHOW RETENTION POLICIES ON "telemetry";
SHOW SHARDS;
```

Verify the following:

- Does the RP used by queries or writes match the expected RP?
- Was the default RP recently switched to a shorter policy?
- Is `DURATION` shorter than the agreed retention policy?
- Is `SHARD DURATION` longer than the new retention?
- Is retention enforcement disabled in configuration?

In InfluxDB OSS 1.x, retention enforcement is enabled by default and checks every 30 minutes. It can be configured via `[retention] enabled` and `check-interval` (`INFLUXDB_RETENTION_ENABLED`, `INFLUXDB_RETENTION_CHECK_INTERVAL`). If `enabled = false`, RPs still exist, yet shard pruning for retention never executes.

InfluxDB 1.x drops an entire shard group once the group's entire time span lies outside retention; it does not trim individual points at boundaries. Default shard group durations are typically 1 hour for RPs under 2 days, 1 day for RPs from 2 days to 6 months, and 7 days for RPs longer than 6 months. Consequently, after shortening an RP duration, data may remain in an older shard group until the entire group expires and the next enforcement cycle runs.

**Destructive command warning:** `DROP RETENTION POLICY` permanently deletes all measurements and data inside that RP. Never run it to “refresh” or adjust duration. To modify retention, use `ALTER RETENTION POLICY` after verifying database, RP, and shard groups:

```sql
ALTER RETENTION POLICY "metrics_30d"
ON "telemetry"
DURATION 30d
SHARD DURATION 1d;
```

This is a configuration change example, not a command to recover deleted data. Never change both `DURATION` and `SHARD DURATION` in production without assessing impact on existing shard groups. If an RP was dropped or data deleted, restoring from backup is the reliable recovery path.

### 3.2. InfluxDB 2.x: Bucket Retention and Shard Deletion Timing

In InfluxDB 2.x, retention is configured per bucket. List buckets in the right organization to check retention and shard group duration:

```bash
influx bucket list --org "$ORG"
```

Check both the bucket read by queries and the bucket written by apps/tasks. Retention enforcement runs every 30 minutes by default (`storage-retention-check-interval`). The service deletes whole shard groups, not individual points; a group is deleted only once its entire span exceeds retention.

For example, a bucket with 3-day retention and 1-day shard group duration: data older than 3 days may remain queryable until its shard group falls completely outside retention and the next enforcement run executes. Effective queryable lifespan can stretch up to retention plus shard group duration plus enforcement interval lag. That explains why old data does not vanish at an exact cutoff instant.

In InfluxDB 1.x/2.x, retention duration `0` (`0d`) denotes infinite retention. Do not apply that rule to InfluxDB 3; the semantics changed.

If bucket retention was accidentally set too short, verify the right bucket and organization first, then update retention per environment governance. Extending retention does not resurrect shard groups already deleted by the retention service. Backups are needed to restore lost data.

### 3.3. InfluxDB 3 Core: Database Retention Filters Data at Query Time

InfluxDB 3 Core sets retention at the database level. By default databases have no expiration; retention can be set at database creation. Unlike TSM, points whose timestamps fall outside retention are filtered from query results immediately even while data files still reside in object storage awaiting cleanup by the retention enforcement service.

Valid retention values include `1h`, `7d`, `4w`, `1mo`, `90d`, `1y`, and `none` (infinite). Supported units are hours, days, weeks, 30-day months, and 365-day years; minutes and seconds are unsupported. Minimum effective retention is `1h`.

The easiest trap causing apparent data loss when migrating from TSM to InfluxDB 3 is `0d`:

| Setting | InfluxDB 1.x/2.x | InfluxDB 3 Core/Enterprise |
|---|---|---|
| `0d` | Infinite retention | Marks all data expired immediately at query time |
| `none` | Not a standard TSM RP/bucket representation | Infinite retention |
| Unconfigured | Depends on RP/bucket | Database never expires by default |

In Core, the retention period is immutable after database creation. If a database was created with too short a duration, it cannot be modified in place; create a new database with the proper retention, migrate still-accessible data, and cut applications over to the new database. Changing retention will not bring back points filtered at query time if they were physically purged.

### 3.4. InfluxDB 3 Enterprise: Database and Table Retention

Enterprise supports retention on both databases and tables:

- Database retention acts as the default for tables without explicit retention.
- Table retention overrides database retention for that table.
- Database retention can be updated after database creation.
- Table retention can currently only be set at table creation; it cannot be altered after the table exists.

Example database keeping 90 days while table `metrics` keeps 7 days:

```bash
influxdb3 create database \
  --retention-period 90d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry

influxdb3 create table \
  --database telemetry \
  --retention-period 7d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --tags site,device_id \
  --fields temperature_c:float64 \
  metrics
```

In this example, data in `metrics` expires after 7 days; other tables without explicit retention follow 90 days. When investigating data missing from a single table, check table retention before assuming database retention is wrong.

In Core and Enterprise, retention filters at query time; the retention enforcement service and compactor clean up physical files on schedule. Hence “not visible in queries” and “files removed from storage” are separate states. Never assume data is recoverable merely because physical files have not been compacted away yet.

## 4. Determine Manual vs Automated Deletion

### 4.1. InfluxDB 1.x

Audit configuration change history, automation, and admin commands that may have executed:

- `DROP RETENTION POLICY` deletes all data in the RP.
- `DROP MEASUREMENT` deletes the measurement.
- `DROP DATABASE` deletes the database and data.
- `DELETE` or `DROP SERIES` can remove specific series/points.

Correlate when dashboards went blank against audit logs, shell history, deployment scripts, and server logs. InfluxDB 1.x lacks the Task API of InfluxDB 2.x; if data is being moved or regenerated periodically, check Continuous Queries (`SHOW CONTINUOUS QUERIES`) and Kapacitor tasks separately.

### 4.2. InfluxDB 2.x: Delete API/CLI

InfluxDB 2.10 supports deleting by time range, measurement (`_measurement`), and tags. Deleting by field is unsupported. The `influx delete` CLI requires bucket, RFC3339 start/stop timestamps, and optional predicate filtering measurement/tags:

```bash
influx delete \
  --bucket "raw-telemetry" \
  --start "2025-01-01T00:00:00Z" \
  --stop "2025-01-02T00:00:00Z" \
  --predicate '_measurement="temperature" AND site="plant-a"'
```

This is a command example for recognition in audits and runbooks; do not run it experimentally on production data. Omitting `--predicate` deletes every point in the selected bucket and time span. Predicates filter only measurements and tags, not fields. Verify both bucket and organization in CLI config before concluding a command targeted the right or wrong destination.

The `POST /api/v2/delete` API accepts `org` or `orgID`, `bucket` or `bucketID`, `start`, `stop`, and optional `predicate`. A successful delete request makes data unqueryable; physical data may linger on disk until compaction runs. Never treat files remaining on disk as a supported recovery mechanism.

To investigate:

1. Check audit/proxy logs, shell history, and automation pipelines around the data-loss window.
2. Look for `POST /api/v2/delete` requests; verify organization, bucket, start/stop, and predicate.
3. Check whether tasks invoke the delete API or scheduled cleanup scripts ran.
4. If accidental deletion is confirmed, halt the deleting job and restore from backup into a separate bucket for validation first.

### 4.3. InfluxDB 3 Core and Enterprise: Distinguish Row Deletion from Table/Database Deletion

Never assume relational-style SQL `DELETE` statements can arbitrarily delete rows across all editions.

- **Core:** lacks Enterprise's predicate-based row-level deletion. Core supports deleting tables/databases (soft delete or hard delete by option); these are coarse operations rendering the entire table/database unqueryable. Never drop a table just to remove a small data range.
- **Enterprise:** row-level deletion is available in the upgraded storage engine, default for new clusters from Enterprise 3.11+. Clusters started on 3.10 or earlier must upgrade their storage engine before using it.

In Enterprise, `influxdb3 delete rows` requires a time scope: `--min-time` (inclusive), `--max-time` (exclusive), or `--all-time`. Predicates only support tag equality against string literals joined by `AND`; `OR`, `NOT`, `IN`, and field conditions are unsupported. Required permission is `db:<DATABASE_NAME>:delete`.

Row deletion is asynchronous. Requests are written to object storage; the compactor applies them when rewriting run sets. By default operations may wait up to 24 hours before taking effect, controlled by `--row-delete-min-age`. While waiting for compaction, rows remain queryable. Monitor status via:

```sql
SELECT * FROM system.row_deletes;
```

If `system.row_deletes` reports completed yet rows remain in the uncompacted ingest tail, current documentation notes a known issue with ghost rows. Once affected data has compacted, re-submitting the delete request and re-checking row counts may be needed. For `--all-time` deletes without a tag predicate, if `system.row_deletes` returns HTTP 500, use `GET /api/v3/row_delete_requests` to check status.

Before running deletes in any generation, have a verified backup, exact time range, narrowest possible predicate, and a pre-operation query count. Never test delete commands on live databases.

## 5. Tasks Writing to the Wrong Destination in InfluxDB 2.x

A Flux task typically has three sections: task options, read source, and write destination. `from(bucket: ...)` picks the source bucket; `to(bucket: ..., org: ...)` picks the destination bucket and organization. A task can complete with status `success` even while the operator inspects the wrong destination bucket.

Downsampling task example:

```flux
option task = {
    name: "downsample_5m",
    every: 1h
}

from(bucket: "raw-telemetry")
    |> range(start: -task.every)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> aggregateWindow(every: 5m, fn: mean)
    |> to(bucket: "telemetry-5m", org: "operations")
```

When aggregated data fails to appear, check sequentially:

1. **Source:** does `from(bucket:)` target the right bucket, organization, and measurement containing raw data?
2. **Time range:** does `range(start:)` cover the needed window? Reading only `-task.every` processes only that window and does not automatically backfill prior history.
3. **Filters/grouping:** do measurement/tag conditions and `aggregateWindow()` unintentionally filter out all data?
4. **Destination:** do `to(bucket:, org:)` name the exact bucket and organization? The destination bucket might sit in a different organization or have shorter retention than the source bucket.
5. **Permissions:** does the task's token have read permission on source and write permission on destination?
6. **Output schema:** `to()` requires `_time`, `_measurement`, `_field`, and `_value` columns. If the script drops required columns, data will not write as expected.

### 5.1. Inspect Task Run History and Logs

In the InfluxDB 2.x UI, go to **Tasks**, open the task's menu, choose **View Task Runs**, and select **View Logs** per run. Via CLI:

```bash
influx task list
influx task run list --task-id "<TASK_ID>"
```

The CLI lists run history but omits full detailed logs. You can use the API:

```text
GET /api/v2/tasks/{taskID}/runs
GET /api/v2/tasks/{taskID}/runs/{runID}/logs
GET /api/v2/tasks/{taskID}/logs
```

Logs include status plus `scheduledFor`, `startedAt`, and `finishedAt`. InfluxDB does not guarantee tasks always execute at the exact scheduled second; under load, runs may sit in a queue. However, tasks still query the time range as if executed on schedule, rather than shifting the range to execution time. Hence, if `range()` is too narrow or gaps occur while a task was disabled, a separate backfill is required instead of merely waiting for future runs.

### 5.2. Distinguish Task Success from Data Landing in the Right Place

A `success` run status only means the script finished under the task runner; it does not prove the dashboard queries the right bucket. Query both source and destination directly:

```flux
from(bucket: "raw-telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> count()
```

```flux
from(bucket: "telemetry-5m")
    |> range(start: -24h)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> count()
```

If the source has data while destination does not, inspect the task script, run logs, write permissions, `to()`, and destination bucket retention. If data shows up in a different bucket, record that actual destination before repointing dashboards or running backfills to avoid creating duplicates.

### 5.3. Distinguish Mechanisms by Version

`influx task` and the Flux Task API belong to InfluxDB 2.x/Cloud TSM. InfluxDB 1.x typically uses Continuous Queries and Kapacitor; InfluxDB 3 uses Processing Engine triggers/plugins. When following runbooks, never mix command names or APIs across generations.

## 6. End-to-End Troubleshooting Workflow

### Step 1 — Contain Blast Radius

If a task is writing to the wrong destination, save the script and run logs, then pause the task via UI/admin workflow. If automation is performing accidental deletes, pause the automation after saving its config and logs. Never delete the task or bucket immediately, as doing so can destroy evidence.

### Step 2 — Verify Where Data Still Exists

Query source, destination, and related buckets/databases in the same organization directly. Use explicit time bounds, strip tag filters, and record counts along with min/max timestamps. Check retention policies, bucket retention, database retention, and table retention per generation.

### Step 3 — Audit Retention

Compare missing point timestamps against the retention cutoff. On TSM, inspect shard group duration and enforcement intervals. On InfluxDB 3, check database/table retention and remember query-time filtering hides points before physical files are purged.

### Step 4 — Audit Deletion History

Search for drop/delete commands, API calls, cleanup jobs, and automation. Determine actual scope: time range, tag predicates, measurement/table, RP, bucket, or database. Correlate with the last time data was visible.

### Step 5 — Controlled Recovery

- If only the destination was wrong: fix the task/config, test on a small window into a test destination bucket, verify counts, and then backfill.
- If retention was shortened while physical data has not been purged: evaluate query-time state and version-specific recovery options; never promise that extending retention automatically makes purged data reappear.
- If data was deleted or shards/files were purged: restore from backup into a new database/bucket, reconcile first, then cut consumers over.
- For pending Enterprise row deletes, check status and consider `influxdb3 cancel row-delete` before the compactor applies them. Once applied, restore from backup.

Never restore over live active data. Keep originals for reconciliation and avoid wiping newer data written after the backup timestamp.

### Step 6 — Verify Restoration

Compare counts per time slice, min/max timestamps, measurement/table counts, device/site counts, and key tags. Rerun dashboard queries and an independent verification query. Document which intervals came from backups, which came from backfills, and any unrecoverable gaps.

## 7. Lab: Investigating Missing Aggregated Data

### Context

The environment has two InfluxDB 2.x buckets:

- `raw-telemetry`: raw sensor data, 90-day retention.
- `telemetry-5m`: 5-minute averages, 7-day retention.

The aggregated dashboard shows no data for the past 24 hours, while the raw data dashboard works normally.

### Practice Steps

1. Query `raw-telemetry` directly over 24 hours and confirm measurement `temperature` has points.
2. Query `telemetry-5m` directly; confirm output is empty.
3. Open task `downsample_5m`; read `from(bucket:)`, `range()`, filters, and `to(bucket:, org:)`.
4. Open task run history, inspect the latest run and logs; compare `scheduledFor` vs `startedAt`.
5. Discover the task is writing to `telemetry-5m-old` in organization `archive`, while the dashboard reads `telemetry-5m` in organization `operations`.
6. Fix the destination in a test environment, trigger the task manually for a small window, query the target bucket, and verify point counts.
7. Only after verifying right organization/bucket and retention, backfill missing history.

### Completion Criteria

- Confirmed source data still exists.
- Pinpointed exact destination organization/bucket the task wrote to.
- Obtained run logs and query evidence showing data landing in the right destination.
- Did not delete the old bucket before reconciliation.
- Dashboard reads the right bucket and time range.

## 8. Preventing Recurrence

### 8.1. Treat Retention as a Data Contract

Maintain a retention matrix per data tier: raw, downsampled, event/audit, and operational data. Record InfluxDB generation, database/bucket, RP/table, retention duration, shard group duration, and owner. Before shortening retention, compute which time spans will expire and notify affected dashboard/consumer owners.

Never copy `0d` directly from TSM configs to InfluxDB 3. Use `none` for infinite retention in InfluxDB 3. On Enterprise, remember table retention overrides database retention and cannot be updated after table creation.

### 8.2. Safeguard Delete Operations

- Separate read/write/delete permissions; grant delete only to accounts that truly require it.
- Require narrow time bounds and predicates; prohibit predicate-free deletes on large buckets.
- Retain audit logs for CLI, API, pipelines, and automation.
- Back up before changing retention or executing broad deletes; test restores periodically.
- Test delete operations on staging buckets/databases before running in production.

### 8.3. Validate Tasks Before Deployment

- Verify source/destination pairs (`from` and `to`) and organizations.
- Use clear, unambiguous bucket names; avoid near-identical names across organizations.
- Add post-run query count checks against the destination bucket.
- Monitor task run failures, queue delays, and logs.
- Define `range()` windows and backfill plans explicitly for when tasks are disabled or miss runs.
- Verify destination bucket retention; a task may write cleanly while aggregated data expires faster than raw data.

## 9. Checklist When Data Disappears

- [ ] Confirmed exact InfluxDB version and edition.
- [ ] Confirmed organization, bucket/database, RP/table, measurement, and time range.
- [ ] Queried source directly with stripped filters to rule out dashboard bugs.
- [ ] Checked timestamps, timezone, and historical data backfills.
- [ ] Checked retention duration, enforcement interval, and shard group duration on TSM.
- [ ] Checked database/table retention and `0d`/`none` rules on InfluxDB 3.
- [ ] Audited delete commands/APIs, drop RP, drop measurement/table/database, and automation.
- [ ] Inspected Flux task script, source bucket, destination bucket, organization, and token permissions.
- [ ] Inspected task run history/logs and compared `scheduledFor` vs `startedAt`.
- [ ] Checked destination bucket/database retention.
- [ ] Preserved backups and evidence before running modifications/deletes.
- [ ] Restored or backfilled into a separate target and reconciled before cutting dashboards over.

## 10. Takeaways

- Retention evaluates point timestamps; backfilling old data can cause points to expire immediately after ingest.
- InfluxDB 1.x/2.x deletes by shard group, so actual deletion times need not align strictly with the cutoff instant.
- InfluxDB 3 filters expired data at query time; files may linger until the retention service/compactor cleans them.
- `DROP RETENTION POLICY` in InfluxDB 1.x wipes all data in the RP; the v2 delete API supports time ranges, measurements, and tags, not fields.
- In InfluxDB 2.x, inspect both `from(bucket:)` and `to(bucket:, org:)`; task success does not guarantee data landed in the bucket the dashboard reads.
- InfluxDB 3 Core lacks Enterprise's row-level delete. Enterprise row deletes require the upgraded storage engine and apply asynchronously via compaction.
- Always verify with direct queries and reconcile before concluding data is lost or starting recovery.

## 11. Official Documentation References

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — creating, altering, and dropping retention policies; impact of `DROP RETENTION POLICY`.
2. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — retention enforcement, shard group duration, and when data is dropped.
3. [InfluxDB 1 OSS — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/) — enabling/disabling retention enforcement and `check-interval`.
4. [InfluxDB OSS 2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, shard groups, and deletion timing.
5. [InfluxDB OSS 2 — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/) — CLI/API delete, predicates, and inability to delete by field.
6. [InfluxDB OSS 2 — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/) — Flux task source, transform, and destination via `to()`.
7. [InfluxDB OSS 2 — View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/) — run history, logs, queue delay, and execution timing.
8. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — database retention, `0d`, `none`, and retention immutability.
9. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/) — viewing, creating, and deleting databases; soft delete/hard delete.
10. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence, and compaction.
11. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/) — row deletes, storage engine prerequisites, predicates, status, and known issues.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — version changes and notes on Enterprise row-delete/compactor behavior.
