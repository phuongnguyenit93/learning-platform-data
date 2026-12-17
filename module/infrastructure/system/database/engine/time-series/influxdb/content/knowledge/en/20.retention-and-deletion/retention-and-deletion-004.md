# Database Retention in InfluxDB 3 and Configuration Change Limits

> **Chapter:** Retention and Deletion  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; practicing collection, retention, and operations.

## 1. What Is Database Retention?

A retention period determines the maximum age of data kept in a database. InfluxDB determines a point's age based on the point's timestamp relative to the current time, not on when Telegraf sent the data or when the server received the write.

For example, a database with 30-day retention:

- A point with a timestamp 10 days ago: still within retention.
- A point with a timestamp 31 days ago: expired.
- A point sent today carrying a timestamp from 45 days ago: already outside retention the moment it is written.

Retention is a data lifecycle policy at the database level (or table level in Enterprise). It differs from a `WHERE time >= ...` condition in a query:

- `WHERE` only limits which rows are returned in that specific query.
- Retention defines the cutoff beyond which data is no longer allowed to appear in queries, even when the query has no time filter.
- The retention enforcement service continues processing expired data to reclaim storage according to the product's mechanism.

```mermaid
flowchart TD
    A["Point written with timestamp"] --> B["Compare timestamp with now - retention_period"]
    B --> C{"Is point within retention?"}
    C -->|"Yes"| D["Queryable"]
    C -->|"No"| E["Filtered out of queries"]
    E --> F["Retention enforcement service"]
    F --> G["Delete expired files or rewrite mixed files"]
```

**Key point:** query-time expiration happens before physical deletion. Do not use the continued existence of an object in a bucket to conclude a point is still queryable; nor treat a point's disappearance from queries as proof that all bytes have been reclaimed.

## 2. Retention Across InfluxDB Generations

Naming and configuration scope change across generations:

| Generation | Configuration Unit | Interpretation |
| --- | --- | --- |
| InfluxDB 1.x | Retention Policy (RP) within database | RP describes retention duration, while also coupling shard-group duration and cluster replication factor |
| InfluxDB 2.x / Cloud TSM | Bucket retention | Each bucket has a retention duration; the bucket is also the data organization unit |
| InfluxDB 3 Core | Database retention period | A database holds multiple tables; retention is set at the database level |
| InfluxDB 3 Enterprise | Database and table retention | Database sets the default; tables can override with their own duration |
| InfluxDB 3 Cloud | Database and table retention | Database retention can be updated; table-specific retention overrides database |
| InfluxDB Cloud Serverless | Bucket retention | Continues using bucket API/CLI; bucket corresponds to database in the v3 model |

In InfluxDB 3, retention policy is no longer a component of the data model like in InfluxDB 1.x. When using InfluxQL compatibility, DBRP mapping may still appear to map databases/retention policies for compatible queries; that does not mean legacy retention policies become the physical retention mechanism of a v3 database. <sup>[1], [2], [3]</sup>

### 2.1. Dangerous Difference of the Value 0

Do not carry InfluxDB 1.x/2.x semantics into InfluxDB 3:

- InfluxDB 1.x/2.x: retention duration `0d` typically denotes infinite retention.
- InfluxDB 3 Core/Enterprise: `0d` or `0h` marks all data as expired immediately at query time; it is not how infinite retention is expressed.
- InfluxDB 3: use `none` to express infinite retention.

When migrating configuration from v1/v2, change `0d` to `none` if you want infinite retention. Leaving the literal `0d` can cause all data to stop appearing in queries. <sup>[1], [2]</sup>

## 3. Duration Format and Time Limits

In the dedicated retention documentation for InfluxDB 3 Core and Enterprise, supported units are:

| Unit | Meaning | Example |
| --- | --- | --- |
| `h` | Hour | `24h` |
| `d` | Day | `90d` |
| `w` | Week (7 days) | `4w` |
| `mo` | Month (30 days) | `1mo` |
| `y` | Year (365 days) | `1y` |
| `none` | Infinite | `none` |

Values can be combined, such as `30d12h` or `2w3d`. Durations cannot be negative and cannot contain whitespace. Months and years here are fixed 30-day and 365-day units, not civil calendar months/years.

### 3.1. Minimum and Zero-Duration

- Practical minimum retention period: `1h`.
- `0d`/`0h`: all points are considered expired at query time.
- `none`: data does not auto-expire by retention.
- `m` (minutes) and `s` (seconds) are not listed as retention units in current Core/Enterprise dedicated retention docs; do not extrapolate from generic API schema duration examples that every unit is supported.

Some API pages or database creation examples may show literals like `30m`. Whenever API examples and dedicated retention pages differ, verify behavior on the exact server version being deployed; for Core/Enterprise-compatible configs, use the units listed on the dedicated retention pages. <sup>[1], [2]</sup>

### 3.2. Timestamp-Based Retention

Suppose the current time is 2026-12-07 and retention is 30 days. The approximate cutoff is 2026-11-07:

| Point Timestamp | Status |
| --- | --- |
| 2026-12-01 | Within retention |
| 2026-11-20 | Within retention |
| 2026-11-06 | Expired |
| 2026-10-01 | Expired |

This is a day-level illustration; for exact evaluation, the server uses exact timestamps and current time rather than rounding to calendar days.

Because retention relies on timestamps, sender clocks and timestamp rules matter greatly. If Telegraf or an application writes the wrong epoch unit (seconds instead of nanoseconds), points can land at an unintended timestamp and get filtered out immediately. Always verify timestamp precision, timezone, and time synchronization before enabling short retention.

## 4. Configuration Limits in InfluxDB 3 Core

InfluxDB 3 Core supports only database-level retention. The retention period is set at database creation and **cannot be changed to another finite duration after the database already exists**. The `influxdb3 update database` command does not support updating the retention period in Core. <sup>[1], [4]</sup>

### 4.1. Creating a Database with Retention

Example creating a database retaining data for 30 days:

```bash
influxdb3 create database --retention-period 30d metrics
```

Creating a database without setting retention (data does not expire by default) or explicitly specifying infinite:

```bash
influxdb3 create database --retention-period none archive
```

It can also be set via the HTTP API when creating the database:

```bash
curl --request POST "http://localhost:8181/api/v3/configure/database" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "db": "metrics",
    "retention_period": "30d"
  }'
```

### 4.2. If Retention Must Change After Database Creation

In Core, the documented workflow is to create a new database with the desired retention and migrate data:

1. Determine the new retention and volume of data to migrate.
2. Create the target database with the new `--retention-period`.
3. Export/read data still queryable from the old database.
4. Write into the new database, preserving timestamps, tags, and field types.
5. Verify row counts, time range, and critical queries.
6. Switch applications/Telegraf to the new database.
7. Delete the old database only after verifying migration and backups.

Migration cannot recover data that has already expired and is no longer queryable in the source database. Check the source duration before planning.

### 4.3. A Limit to Verify per Core Release

Core retention documentation describes the period as immutable after creation; the database API docs also list the `DELETE /api/v3/configure/database/retention_period` endpoint to remove the period and set it to infinite. That is removing retention, not changing 30 days to 90 days. Because dedicated docs describe retention as immutable, verify that endpoint on your exact Core release before relying on it operationally; do not assume Core can update finite retention like Enterprise. <sup>[1], [5]</sup>

## 5. InfluxDB 3 Enterprise: Database Retention and Table Override

Enterprise supports:

- Database retention: the default value for tables in the database.
- Table retention: a custom value overriding database retention for that table.
- Updating database retention after the database is created.

Example:

```bash
# Database retains 90 days by default
influxdb3 create database --retention-period 90d telemetry

# Metrics table retains only 7 days
influxdb3 create table \
  --tags host,region \
  --retention-period 7d \
  --database telemetry \
  metrics
```

Table `metrics` expires after 7 days; other tables in `telemetry` use 90 days.

### 5.1. Table Retention Takes Precedence Over Database Retention

| Database retention | Table retention | Effective Period |
| --- | --- | --- |
| `90d` | Not set | `90d` |
| `90d` | `7d` | `7d` |
| `30d` | `1y` | `1y` |
| `none` | `14d` | `14d` |

Table retention overrides database retention for that specific table. Increasing database retention does not automatically extend a table that already has its own retention.

### 5.2. Updating Database Retention on Enterprise

Enterprise allows modifying database retention after creation:

```bash
# Increase database retention to 180 days
influxdb3 update database --retention-period 180d telemetry

# Remove database-level limit (infinite)
influxdb3 update database --retention-period none telemetry
```

The HTTP API uses `PATCH` on the specific database:

```bash
curl --request PATCH \
  "http://localhost:8181/api/v3/configure/database/telemetry" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"retention_period": "180d"}'
```

### 5.3. Table Retention Modification Limits

The dedicated Enterprise Data Retention page states that table retention is set only at table creation and does not support updating after creation. Meanwhile, the API reference includes endpoints to set/clear table retention; this capability may depend on release version or doc/API updates. For production systems, check your exact server version and accompanying API spec before designing workflows that alter table retention. For guaranteed behavior matching the retention guide, treat table retention as a setting to finalize at table creation. <sup>[2], [6]</sup>

### 5.4. Increasing Retention Does Not Recover Deleted Data

If a database is changed from 30 days to 90 days, 45-day-old data can reappear only if the points and files containing them are still retained in storage. Once data has been physically deleted by retention enforcement, increasing the period cannot recreate points. You must restore from backup or reload from an independent source if recovery is needed.

Conversely, when reducing from 90 days to 30 days, points older than the new cutoff are filtered out of queries immediately; physical file deletion follows later via retention enforcement and compaction. Thus, changing retention is a behavioral data change that can immediately affect dashboards, alerts, and reports.

## 6. InfluxDB 3 Cloud and Cloud Serverless

Do not lump all Cloud services under one set of limits:

| Product | Unit | Configurability |
| --- | --- | --- |
| InfluxDB 3 Cloud | Database | Database retention can be changed; table-specific retention can override database |
| InfluxDB Cloud Serverless | Bucket | Bucket retention can be updated via UI, CLI, or v2-compatible API |

### 6.1. Cloud Serverless Has Separate Physical File Retention

Cloud Serverless filters expired data from queries once past retention. Parquet files containing only expired data are deleted per service procedures; expired files are retained for at least **100 days** for disaster recovery before permanent deletion. This is a Cloud Serverless physical policy, not a reason to expect extended query retention, and does not apply by default to self-managed Core/Enterprise. <sup>[7]</sup>

Cloud Serverless currently disables the `/api/v2/delete` endpoint for organizations; row data cannot be deleted directly from a bucket via that endpoint. To stop querying old data, use retention or timestamp/tag filters; deleting a bucket deletes the entire bucket and its data. <sup>[8]</sup>

## 7. Retention Enforcement and Physical Deletion Timing

Retention has two phases:

1. **Query-time enforcement:** points past the cutoff are filtered from results even while files remain in object storage.
2. **Physical deletion:** the retention enforcement service and compaction process expired files to reclaim capacity.

In Enterprise, the retention enforcement service:

- Identifies data whose timestamps exceed retention.
- Permanently deletes Parquet files containing only expired data.
- For files containing both valid and expired data, may compact/rewrite to remove the expired portion.

Physical deletion timing depends on the retention enforcement schedule, compaction strategy, and proportion of expired data in files. There is no guarantee that at the exact cutoff moment all bytes are removed from object storage. <sup>[2]</sup>

### 7.1. Related Configuration Options

Core and Enterprise provide server options:

| Option | Default | Role |
| --- | --- | --- |
| `--retention-check-interval` | `30m` | Interval for checking/enforcing retention |
| `--delete-grace-period` | `24h` | Waiting period before permanent deletion |

These options control execution schedule and grace periods; they do not change the database's retention value. For instance, setting `--retention-check-interval 1h` does not mean the database retains data for 1 hour; it only changes check frequency. <sup>[9], [10]</sup>

The `--hard-delete-default-duration` option is currently marked deprecated/no effect in current configuration docs; do not use it to design new hard delete durations. <sup>[9], [10]</sup>

## 8. Retention Differs from Row Deletion, Table Deletion, and Database Deletion

Operations have different scopes and consequences:

| Mechanism | Scope | Impact |
| --- | --- | --- |
| Database retention | All tables using database default | Auto-expires by timestamp |
| Table retention | One table in Enterprise | Overrides database retention |
| Delete rows | A set of rows by time range/tag predicate; Enterprise upgraded engine | Selective deletion, asynchronous |
| Delete table | One table | Table and its data are deleted |
| Delete database | Entire database | Database and its data are deleted |

### 8.1. Row-Level Deletion Is an Enterprise-Only Feature

`influxdb3 delete rows` is an Enterprise feature requiring the upgraded storage engine, default on new clusters from 3.11+. Older clusters initialized on 3.10 or earlier must upgrade the storage engine first. The command requires a time range and can filter by tag equality combined with `AND`; predicates on fields, `OR`, `NOT`, or `IN` are not supported.

Row deletion is asynchronous: the delete request is recorded, then applied by the compactor when rewriting run sets. By default, deletion may wait up to 24 hours before being applied; data remains queryable while waiting. Therefore, do not use row deletion as a substitute for retention and do not expect rows to vanish immediately when the command returns. <sup>[11]</sup>

### 8.2. Core: Deleting a Table or Database

Core can delete tables or databases. Deletion defaults to soft delete: the object is scheduled for removal and becomes unqueryable. Hard-delete scheduling or immediate hard deletion can be used per supported API/CLI options. Deleting a database is destructive and unrecoverable without a backup. <sup>[5], [12]</sup>

Enterprise also provides a database delete API; parameters such as `data_only` can preserve schema and database resources while deleting data. Always read the API for the exact product before use because soft/hard delete behavior and supported options vary. <sup>[13]</sup>

## 9. Designing Retention by Data Type

A single database with one retention period may not suit all data types. Define goals before choosing configuration:

| Data | Illustrative Retention Example | Rationale |
| --- | --- | --- |
| Detailed infrastructure metrics | 7–30 days | High volume, useful for short-term investigation |
| Downsampled/rollup metrics | 90–365 days | Serves long-term trend analysis |
| Audit events | Per compliance policy, potentially longer | Requires traceability and evidence |
| Temporary debug/trace | 1–7 days | High volume, short-lived value |
| Device sensor data | Per business requirements and device lifecycle | May need long history for failure analysis |

The ranges above are design examples only, not legal recommendations or product defaults. Actual durations must rely on SLOs, audit requirements, personal data policies, cost, and recovery capability.

### 9.1. When Using Core

Because Core only has database-level retention, if detailed metrics need 30 days while audit needs 1 year, you can separate them into two databases with different retention periods. This clarifies ownership and policy, but requires managing write routing, cross-database queries, and migrations.

### 9.2. When Using Enterprise

Enterprise can share a database while setting custom table retention at table creation. For example:

- Database defaults to 90 days.
- Table `cpu_metrics` overrides to 30 days.
- Table `audit_events` overrides to 1 year.

This reduces database count when tables share access controls and lifecycles, but requires finalizing table retention during schema design.

## 10. Common Operational Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Old data unqueryable even though objects remain in bucket | Points exceeded retention and were filtered at query time | Check database/table retention and timestamp cutoff |
| Newly ingested points already expired | Point timestamps are too old or wrong precision | Check clock, timezone, epoch unit, and timestamp precision |
| Core cannot change `30d` to `90d` | Core retention is immutable after create | Create new database, migrate queryable data, switch writers |
| Table has different period than database | Table retention overrides database in Enterprise | Check table config and precedence |
| Increased database retention yet table still expires early | Table has a shorter override | Check table override; altering table retention depends on version/API |
| Storage doesn't shrink immediately when points expire | Physical deletion runs asynchronously via retention service/compaction | Monitor enforcement interval, grace period, and compaction |
| Used `0d` for infinite retention but data vanished | Confused v1/v2 semantics with v3 | Use `none` for infinite retention |
| Queries still see rows after `delete rows` | Enterprise row deletion is asynchronous, compactor hasn't applied yet | Monitor delete request and compaction; verify after application |
| Used row delete in Core | Row-level delete is an Enterprise upgraded-engine feature | Use retention or supported table/database delete operations |
| Backup lacks expired data | Retention cutoff already excluded data from query/backup path | Plan backups before cutoff; backups don't replace retention |

## 11. Safe Retention Change Procedure

1. Verify product (Core, Enterprise, Cloud, or Cloud Serverless), version, and database/bucket type.
2. Record current retention at database and table levels; identify table overrides.
3. Inspect timestamps of oldest and newest data, especially late-arriving data.
4. Estimate storage capacity, ingest rate, and cost/investigation impacts.
5. Verify backups and test restore; never treat retention as backup.
6. For Core, if a different finite period is needed, prepare a new database and migration plan.
7. For Enterprise/Cloud, update database retention via supported UI/CLI/API; verify impact on tables without overrides.
8. Monitor query results at the cutoff and storage reclamation progress.
9. Save a change record: operator, timestamp, old/new values, reason, and post-change verification.

## 12. Self-Check Exercises with Answers

**Question 1.** Does database retention depend on when the server receives the write or the point's timestamp?  
**Answer:** The point's timestamp, compared against the current time.

**Question 2.** Why might expired points still exist in object storage?  
**Answer:** Query-time enforcement filters points immediately; retention enforcement/compaction reclaims physical files later.

**Question 3.** Can InfluxDB 3 Core change database retention from `30d` to `90d` after creation?  
**Answer:** Not according to the documented workflow. Create a new database with the new retention and migrate queryable data.

**Question 4.** Can InfluxDB 3 Enterprise set different retention per table?  
**Answer:** Yes. Table retention overrides database retention for that table.

**Question 5.** In InfluxDB 3, does `0d` mean infinite retention?  
**Answer:** No. It marks all points as expired immediately at query time. Use `none` for infinite.

**Question 6.** What is the practical minimum retention period per Core/Enterprise docs?  
**Answer:** One hour (`1h`).

**Question 7.** Does `--retention-check-interval 1h` mean data is kept for only one hour?  
**Answer:** No. It changes how often retention is checked; data duration is governed by the database/table retention period.

**Question 8.** Can `influxdb3 delete rows` be used on Core?  
**Answer:** No. It is an Enterprise feature requiring the upgraded storage engine.

**Question 9.** Why shouldn't retention be used as a backup?  
**Answer:** Retention automatically removes data by age; it creates no independent recovery copy and can render expired data unqueryable.

**Question 10.** If Cloud Serverless keeps expired files for at least 100 days, does that mean queries still return data for 100 days?  
**Answer:** No. Expired data is filtered out of queries; the 100-day window is physical file retention for disaster recovery before permanent deletion.

## 13. Checklist Before Configuring Retention

- [ ] Verified exact product and version: Core, Enterprise, Cloud, or Cloud Serverless.
- [ ] Identified unit as database or bucket; in Enterprise/Cloud also checked table overrides.
- [ ] Calculated retention from point timestamp, not ingestion time.
- [ ] Used duration units supported by product docs; practical minimum `1h`.
- [ ] Used `none` for infinite; avoided `0d` from v1/v2 habits.
- [ ] Understood Core does not support changing finite retention after database creation.
- [ ] For Enterprise, verified database update and table retention precedence/update limits.
- [ ] Separated retention from retention-check interval and delete grace period.
- [ ] Distinguished query-time expiration from physical deletion.
- [ ] Avoided confusing retention with row delete, table delete, or database delete.
- [ ] Maintained backups and tested restore before changes that could remove data.
- [ ] Checked Telegraf/application timestamp precision and late-arriving data.
- [ ] Monitored enforcement and storage after making changes.

### Official References

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): database retention, duration format, zero/none, and immutability limits.
2. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/): database/table retention, precedence, updates, and physical deletion timing.
3. [InfluxDB 3 Cloud — Manage databases](https://docs.influxdata.com/influxdb3/cloud/admin/databases/): database retention and table-specific retention in Cloud.
4. [InfluxDB 3 Core — influxdb3 update database](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/update/database/): Core does not support updating database retention after creation.
5. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/): create/list/delete database and API to remove retention period.
6. [InfluxDB 3 Enterprise — Table API](https://docs.influxdata.com/influxdb3/enterprise/api/table/): API for managing tables and table retention.
7. [InfluxDB Cloud Serverless — Data retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/): query-time expiration and Parquet file retention for disaster recovery.
8. [InfluxDB Cloud Serverless — Delete data](https://docs.influxdata.com/influxdb3/cloud-serverless/write-data/delete-data/): row deletion limits via v2-compatible API.
9. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): retention-check interval, delete grace period, and deprecated options.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): enforcement and grace period settings.
11. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/): row-level deletion, upgraded engine requirement, predicates, and asynchronous compaction.
12. [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/): soft/hard database deletion and unrecoverable warning.
13. [InfluxDB 3 Enterprise — Database API](https://docs.influxdata.com/influxdb3/enterprise/api/database/): database retention and data-only/database deletion.

**Takeaway:** Retention determines which points remain queryable based on timestamp. Core sets finite retention only at database creation; Enterprise/Cloud can update database retention and Enterprise supports table overrides. Expired data is filtered out before physical files are deleted. In InfluxDB 3, use `none` for infinite; `0d` means immediate expiration. Always separate retention from row deletion, soft/hard delete, and backups.
