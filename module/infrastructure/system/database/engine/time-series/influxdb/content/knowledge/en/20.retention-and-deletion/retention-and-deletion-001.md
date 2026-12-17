# Choosing Retention Periods for Raw, Aggregated, and Audit Data

> **Chapter:** Retention and Deletion. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through designing time-series data retention periods by use case: high-resolution raw data, aggregated/downsampled data, and audit data. It also distinguishes automatic retention from explicit deletion operations, while highlighting differences across InfluxDB 1.x, 2.x, 3 Core, and 3 Enterprise.

No single retention period fits every measurement. Raw data needs to be kept long enough for incident investigation and aggregate recomputation; aggregated data typically needs to be retained longer for trend analysis; audit data needs to meet retention periods defined by internal policies and applicable legal obligations. If retention is set too short, operations teams lose evidence and cannot re-analyze data. If everything is retained indefinitely, storage, backup, recovery, and data governance costs continue to grow.

Good design starts by classifying data and determining how long it needs to be accessed, then selecting the retention structure suitable for the InfluxDB version in use. In particular, InfluxDB 3 Core and 3 Enterprise have significantly different semantics compared to TSM 1.x/2.x: how infinity is represented, when data expires, whether retention can be modified, and table-level retention support are not the same.

## 1. Learning Objectives

After this lesson, you can:

1. Classify data into raw telemetry, aggregate/downsampled data, and audit events.
2. Determine retention periods from investigation needs, trend analysis, capacity, and compliance policies.
3. Design different retention periods for data with different value and resolution.
4. Use retention policies (RP) in InfluxDB 1.x and bucket retention in InfluxDB 2.x.
5. Distinguish database retention in InfluxDB 3 Core from database/table retention in 3 Enterprise.
6. Understand that logical expiration time differs from physical data deletion time.
7. Distinguish automatic retention from DELETE, DROP SERIES, DROP MEASUREMENT, DROP RETENTION POLICY, and database/table deletion.
8. Build a workflow to downsample, verify aggregates, and expire raw data only after derived data is complete.
9. Plan capacity, test retention, and avoid accidentally deleting data that must be kept.

## 2. Retention Is a Data Lifecycle Policy

### 2.1. What Questions Does Retention Answer?

A retention period is the duration the system keeps data based on the point's timestamp. When data age exceeds the configured period, the data is considered expired according to the mechanism of the version in use.

Retention should be designed alongside these questions:

- Does this data serve real-time dashboards, incident investigation, monthly reporting, or auditing?
- How long must original resolution be kept?
- Which aggregates must be generated before raw data expires?
- Are there audit trail requirements, legal holds, or minimum retention periods under contracts/regulations?
- When must expired data disappear from queries, and when is physical storage reclaimed?
- Is there an independent backup or long-term archive?

Retention is not backup. Retention removes data by age; backup serves recovery when data is lost or corrupted. A bucket/database keeping 365 days still does not replace backup, because a DROP operation or operational error can wipe out all data before the retention period expires.

### 2.2. Distinguishing Three Data Tiers

| Data Type | Characteristics | Primary Purpose | Common Retention Approach |
| --- | --- | --- | --- |
| Raw telemetry | Original samples, high resolution, many points | Debugging, investigation, detailed analysis | Short to medium |
| Aggregate/downsampled | Values aggregated by minute/hour/day | Long-term dashboards, trends, capacity planning | Medium to long |
| Audit events | Events recording who did what, to which target, and with what outcome | Traceability, security, auditing, investigation | Per policy and applicable obligations |

A system might store CPU every 10 seconds for 30 days, store 5-minute mean/min/max for 13 months, and store audit events for 3 years. This is only an illustrative configuration; actual numbers must come from SLOs, analytical needs, cost, and storage policies.

### 2.3. Retention by Measurement or by Storage Container?

In InfluxDB, how retention periods are attached depends on the generation:

- InfluxDB 1.x: retention policies are attached to a database; the same database can have multiple RPs.
- InfluxDB 2.x: retention periods are attached to a bucket; each bucket has one retention period.
- InfluxDB 3 Core: retention periods are attached to a database; there is no separate per-table retention.
- InfluxDB 3 Enterprise: database retention is the default; table retention can override database retention for each table.

Therefore, decisions for raw/aggregate/audit data may require separating RPs, buckets, or databases/tables. Do not design a single shared container if different data types need different lifecycles and the current version does not support retention at the required granularity.

## 3. How to Determine Retention Periods

### 3.1. Start from Required Access Time

For each data type, determine:

1. **Detection window:** the time typically needed to detect an issue.
2. **Investigation window:** the time needed to query detailed data to find root cause.
3. **Reporting window:** reporting cycles requiring comparison, such as day, month, quarter, or year.
4. **Late-arrival window:** the time window during which data may arrive late and require backfill.
5. **Compliance/contract window:** the minimum required retention period if regulations or contracts apply.
6. **Recovery window:** the time required to recover after an incident.

Raw retention must cover the investigation window, late-arrival window, and sufficient time to generate and validate aggregates. Aggregates must cover the reporting window. Audit data must follow approved policy and may require independent archival storage longer than InfluxDB's online retention capability.

### 3.2. Initial Reference Matrix

| Data Type | Illustrative Period | Rationale |
| --- | --- | --- |
| Raw metrics/sensor | 14–30 days | Detailed investigation, detecting ingest errors, recomputing rollups |
| 1m/5m aggregate | 90–400 days | Monthly/yearly trend views, seasonal comparison |
| 1h/1d aggregate | 1–3 years | Capacity planning and long-term reporting |
| Audit/administrative events | Per policy; e.g., 1–7 years | Depends on legal obligations, contracts, and investigation capability |
| Temporary testing data | Hours to a few days | No long-term retention needed |

The ranges above are neither InfluxDB defaults nor legal advice. They are merely a starting point for discussions with system owners, security, compliance, and finance. Audit events may need to be retained longer than metrics; some metrics may need to be retained longer than audit data if used for safety or research.

### 3.3. Never Make Raw Retention Shorter Than the Aggregate Pipeline

Suppose raw data is retained for only 7 days, but the downsampling pipeline can experience a 10-day outage. When the pipeline recovers, the oldest three days of data have already expired and aggregates cannot be regenerated from raw data in InfluxDB.

A practical rule:

\[
T_{\text{raw}} \geq T_{\text{rollup lag}} + T_{\text{backfill}} + T_{\text{validation}} + T_{\text{safety margin}}
\]

For example:
- Rollup runs every 5 minutes.
- May lag up to 24 hours during maintenance.
- Needs 48 hours for backfill and verification.
- Plus 48 hours of safety margin.

Raw data needs to be kept for at least 5 days in this scenario; real operations typically choose a longer window to allow investigation time. Never set retention solely based on the time range displayed on a dashboard.

### 3.4. Choosing Aggregate Resolution by Question

| Source Data | Aggregate | Supported Questions |
| --- | --- | --- |
| CPU every 10 seconds | 1-minute mean/min/max | Average utilization and intraday spikes |
| CPU every 10 seconds | 1-hour mean/max | Weekly/monthly load trends |
| Temperature every 30 seconds | 5-minute min/max/mean | Monitoring fluctuations and thresholds |
| Request counter | 1-minute delta/sum | Throughput per minute |
| Audit event | Do not collapse into a single metric | Tracing actor, action, target, and outcome |

Aggregates must preserve enough information to answer future questions. Storing only the mean can hide spikes; storing only the max does not show baseline levels; storing only the count does not allow reconstructing event order. For distribution metrics, appropriate histograms or sketches may be required instead of averages.

### 3.5. Retain Audit Data by Purpose, Not by Metrics Volume

Audit records typically need:
- Event timestamp.
- Actor or service identity.
- Action and resource/target.
- Success/failure result.
- Source, tenant, or required scope.
- Correlation/request ID to link with related logs.
- Schema version and origin metadata.

Do not collapse audit events into a count row if you need to prove who performed a specific action. Do not use InfluxDB as the sole immutable audit store if audit requirements demand tamper/deletion resistance; store a copy in storage with retention lock/immutability and appropriate access controls.

## 4. Designing Raw Telemetry

### 4.1. Why Does Raw Telemetry Usually Have Shorter Retention?

Raw telemetry has high resolution and a high ingest rate. Retaining every sample at 10-second resolution for many years increases data, index, compaction, backup, and query costs. After the detailed investigation phase, most operational questions can be answered using aggregates.

However, raw data should not expire immediately once dashboards have rollups. Keep it long enough to:
- Investigate late-detected incidents.
- Detect and fix mapping/tag/field errors.
- Backfill aggregate data when tasks fail.
- Inspect short spikes lost during bucket aggregation.
- Reconcile actual samples against aggregate values.

### 4.2. Raw Fields to Preserve

Raw data should preserve original measurement, tags, fields, and timestamps. Do not overwrite raw data with interpolated or downsampled data. If the source has both event time and ingest time, consider keeping both to investigate late-arriving data.

When designing raw data, avoid creating unnecessary high-cardinality tags. Retention reduces point count over time, but it does not fix a schema with a unique tag value per request/session; cardinality still affects the index and operations while the data exists.

### 4.3. Raw Policy Example

Suppose:
- Host metrics every 10 seconds.
- Temperature sensors every 30 seconds.
- Raw retained for 30 days.
- 1-minute rollup verified before raw expires.

A 30-day configuration is an illustrative choice. If security investigations require viewing metrics from 90 days ago, increase raw retention or create a separate raw/archive storage tier; do not expect aggregates to replace lost detailed data.

## 5. Designing Aggregated and Downsampled Data

### 5.1. Aggregates Must Have a Data Contract

Before shortening raw retention, define:
- Bucket interval (1m, 5m, 1h, 1d).
- Aggregation functions (mean, min, max, count, sum, last).
- Tag dimensions to preserve.
- How to handle NULLs, missing samples, and counter resets.
- Representative timestamp rule for each bucket.
- Whether late data triggers bucket recomputation.
- Who is responsible for verifying rollup completion.

Do not store only the mean for every field. For CPU, min/max/mean may be useful; for request counters, deltas must be computed properly and sum/count stored; for temperature, min/max may matter more than mean when detecting threshold breaches.

### 5.2. Avoid Averaging Averages

If a larger bucket is aggregated from smaller buckets that have different sample counts, you cannot take a simple average of the means if you want an accurate result.

For example:
- Bucket A: mean 10, count 100.
- Bucket B: mean 20, count 10.

Exact mean of all samples:

\[
\frac{10 \times 100 + 20 \times 10}{100 + 10} \approx 10.91
\]

The mean of the two means is 15, which is significantly skewed. For multi-tier aggregation, keep sum and count (or an equivalent weighted aggregate), then compute sum(sum) / sum(count).

### 5.3. Keeping Multiple Aggregate Tiers

A design might include:
- Raw: 10 seconds, 30 days.
- Rollup: 1 minute, 400 days.
- Rollup: 1 hour, 3 years.

You do not necessarily need to create every tier. Only create a rollup if queries/dashboards/reports actually use it. The 1-hour tier can be computed from raw data or from the 1-minute rollup if the aggregates carry enough information and the algorithm can combine them accurately.

### 5.4. Verify Before Raw Data Expires

A safe workflow:
1. Record a watermark or timestamp up to which rollups have been processed.
2. Verify that tasks/continuous queries ran successfully.
3. Reconcile bucket counts and sample counts against raw data over a representative window.
4. Check for gaps, late arrivals, and rejected data.
5. Allow raw data to expire only after the rollup passes the validation window.
6. Monitor alerts when rollup lag approaches raw retention.

No check can recover raw data already deleted by retention. Therefore, verifying rollups is a prerequisite before letting raw data expire, not an optional step afterward.

## 6. Designing Audit Data

### 6.1. Audit Data Is Not Metrics

Metrics can usually be aggregated over time and dimensions. Audit events typically need to preserve individual events to reconstruct the sequence of actions. If original events are deleted and only `count_by_actor` is kept, the system may know there were 20 actions, but cannot prove what each action was.

Audit retention must follow:
- Internal security and governance policies.
- Contracts with customers/partners.
- Legal obligations applicable to the industry and region.
- Incident and dispute investigation timelines.
- Legal holds or deletion suspension orders.

There is no single number that fits every organization. Data owners and compliance teams must approve retention periods; InfluxDB merely enforces the configured storage settings.

### 6.2. Separate Audit Data from Raw Metrics

Do not place audit events in the same retention scope as raw metrics if their retention periods differ. If raw metrics are retained for 30 days while audit data needs 3 years, use the appropriate RP/bucket/database/table for your InfluxDB generation. This prevents lowering metrics retention from accidentally wiping out audit data.

If audit data requires tamper resistance or long-term evidence, store an independently controlled copy outside InfluxDB. Database retention does not by itself provide immutability, digital signatures, legal holds, or an integrity chain of custody.

### 6.3. Do Not Confuse Retention with Individual Deletion Requests

Retention automatically deletes data by age and policy. Explicit deletion requests require identifying the exact scope, legal/policy basis, and impact on derived copies/backups. For audit data, never delete early merely because a dashboard no longer needs the data; always follow established approval and retention procedures.

### 6.4. Audit Copies and Access Controls

If audit copies exist in object storage or a SIEM system:
- Define who can read, export, and delete them.
- Enable versioning/retention lock if required.
- Verify that retention periods of the copy and original do not conflict.
- Monitor administrative operations on buckets/databases.
- Ensure restore procedures do not overwrite current data with older copies missing events.

## 7. Estimating Capacity and Cost

### 7.1. Rough Formula

\[
\text{Storage} \approx \text{Measured daily growth} \times \text{Retention days}
\]

If physical data grows by 2 GB/day with 30-day retention, the corresponding data footprint is roughly 60 GB before adding headroom, backups, replicas, and index/metadata overhead not included in the daily growth measurement.

Use physical growth actually measured in a representative environment rather than taking raw line protocol size and assuming it equals disk usage. Compression ratios vary by data type, tag cardinality, timestamps, fields, and write patterns.

### 7.2. Calculate Each Tier Separately

| Tier | Daily Growth Rate | Retention | Rough Estimate |
| --- | ---: | ---: | ---: |
| Raw | 2 GB | 30 days | 60 GB |
| 1m rollup | 0.2 GB | 400 days | 80 GB |
| 1h rollup | 0.03 GB | 1,095 days | 32.85 GB |
| Audit | 0.05 GB | 1,095 days | 54.75 GB |
| **Total** | | | **227.6 GB** |

This is a calculation example based on assumed physical growth rates, excluding backups, overhead, replicas, temporary compaction space, and safety margins. Measure each tier after a sufficiently representative operating period and update the forecast.

### 7.3. Factor Growth into Retention Decisions

If ingest grows by 20% per month, projected storage does not grow linearly over the year. Use historical growth to forecast:
- Points/day and bytes/day.
- Series count/tag cardinality.
- Number of buckets/databases/tables.
- Backup size and restore time.
- Disk space needed during compaction or migration.

Shorter retention can reduce storage, but it also reduces investigation windows and backfill capability. Include both operational cost and the risk of losing analytical capability in the decision.

## 8. InfluxDB 1.x: Retention Policies and Shard Groups

### 8.1. Each Database Can Have Multiple RPs

In InfluxDB 1.x, retention policies belong to a database. A database can contain:
- `raw_30d`: raw metrics retained for 30 days.
- `rollup_400d`: aggregates retained for 400 days.
- `audit_3y`: audit events retained for 3 years.

An RP has a minimum duration of one hour; `INF` denotes infinity. If a duration shorter than one hour is chosen, InfluxDB 1.x rejects that configuration.

Example:

~~~sql
CREATE DATABASE "telemetry";

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

CREATE RETENTION POLICY "rollup_400d"
ON "telemetry"
DURATION 400d
REPLICATION 1
SHARD DURATION 7d;

CREATE RETENTION POLICY "audit_3y"
ON "telemetry"
DURATION 1095d
REPLICATION 1
SHARD DURATION 7d;
~~~

In InfluxDB OSS, `REPLICATION` does not create distributed replicas; OSS is single-node and the replication factor has no effect. The example uses `1` to reflect familiar InfluxQL syntax. Only InfluxDB Enterprise clusters use the replication factor across data nodes.

When creating a database, InfluxDB 1.x typically auto-creates an RP named `autogen` with infinite retention. Creating `raw_30d` with `DEFAULT` switches the default RP to `raw_30d`, but does not automatically delete `autogen`. Check `SHOW RETENTION POLICIES` and confirm no writers/queries still depend on the old RP before considering deleting it; an unused infinite RP can still consume space if it holds data.

### 8.2. Default RP and Data Paths

Because `raw_30d` is set as `DEFAULT`, writes/queries without an explicit RP use this policy within the database context. For aggregate or audit data, explicitly specify the target RP to avoid accidentally writing into raw:

~~~sql
SELECT MEAN("usage_user")
INTO "telemetry"."rollup_400d"."cpu_5m"
FROM "telemetry"."raw_30d"."cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

This example illustrates aggregating and writing into a target measurement in a long-term RP. When deploying continuous queries, design the `RESAMPLE` schedule, backfill window, grouping, and output verification according to your specific InfluxDB 1.x version.

### 8.3. Altering a Retention Policy

Use `ALTER RETENTION POLICY` to change duration, shard duration, or default status:

~~~sql
ALTER RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 21d
SHARD DURATION 1d;
~~~

Shortening the duration can cause older data to expire under the new policy. InfluxDB does not delete individual points to match exact timestamps; retention enforcement drops a shard group once the shard group's entire time range falls outside retention.

### 8.4. Retention Enforcement and Shard Groups

InfluxDB 1.x checks retention periodically; the default is 30 minutes and is configurable. Data is deleted by shard group, not point by point. Actual retention time can extend until the shard group containing the data has completely expired and the next retention check runs.

Default shard group duration depends on RP duration:
- RP under 2 days: 1-hour shard group.
- RP from 2 days to 6 months: 1-day shard group.
- RP over 6 months: 7-day shard group.

If you need expiration close to your target, account for both shard group duration and the enforcement interval. Do not treat `DURATION` as a guarantee that data disappears from disk at that exact second.

### 8.5. Dropping an RP Is a Destructive Operation

~~~sql
DROP RETENTION POLICY "rollup_400d" ON "telemetry";
~~~

This command deletes all measurements and data in that RP. It does not merely disable the policy or reset duration to 0. Before running it, check which queries, continuous queries, dashboards, and jobs still read the RP; back up or confirm data has been migrated if needed.

## 9. InfluxDB 2.x: Bucket Retention

### 9.1. Buckets Are the Unit of Retention

In InfluxDB 2.x, retention periods belong to buckets. If raw, rollup, and audit data need different retention periods, separate buckets are typically created:

~~~bash
influx bucket create --name "metrics-raw" --org "platform" --retention 30d
influx bucket create --name "metrics-5m" --org "platform" --retention 400d
influx bucket create --name "audit-events" --org "platform" --retention 1095d
~~~

Bucket retention can be infinite or a minimum of one hour. A value of `0` means infinite in InfluxDB 2.x. Check Cloud/TSM service limits if using a managed service instead of OSS.

### 9.2. Viewing and Updating Retention

List buckets:

~~~bash
influx bucket list --org "platform"
~~~

Bucket retention can be updated via the 2.x CLI/API. Before shortening it, check:
- Whether the bucket currently holds raw data needed for backfill.
- Whether tasks/Flux jobs are writing complete aggregates.
- Whether consumers query the bucket over longer time ranges.
- Whether backups are sufficient to recover if the policy change is wrong.

### 9.3. Retention Enforcement in 2.x

Minimum bucket retention is one hour. Default shard group duration is typically 1 hour when retention is under 2 days, 1 day when retention is from 2 days to 6 months, and 7 days when retention is longer than 6 months. A custom shard-group duration can be configured when creating or updating a bucket, but it must be shorter than the bucket retention.

In InfluxDB OSS 2.x, the retention enforcement service runs every 30 minutes by default. It drops shard groups, not individual points. A shard group is only deleted when the shard group's entire time range falls outside the bucket retention period.

For example, with 3-day retention and a 1-day shard group duration: data may remain queryable up to about 4 days old while waiting for the entire shard group interval to pass and the enforcement cycle to run. If you shorten bucket retention, do not assume old data disappears immediately.

### 9.4. Conditional Data Deletion via API

InfluxDB 2.x provides the `/api/v2/delete` endpoint to delete points by bucket, time range, and predicate:

~~~http
POST http://localhost:8086/api/v2/delete?org=platform&bucket=metrics-raw
Authorization: Token <API_TOKEN>
Content-Type: application/json

{
  "start": "2025-01-01T00:00:00Z",
  "stop": "2025-01-02T00:00:00Z",
  "predicate": "_measurement=\"temperature\" AND device_id=\"sensor-17\""
}
~~~

If the predicate is omitted, the API deletes all data in the bucket within the `start`/`stop` time range. Therefore, verify the bucket, `start`/`stop`, and predicate before sending the request. The API requires a token with appropriate permissions.

Automatic retention and `/api/v2/delete` serve different purposes: one expires data by age; the other explicitly deletes data matching conditions.

## 10. InfluxDB 3 Core and 3 Enterprise

### 10.1. InfluxDB 3 Core: Retention at the Database Level

InfluxDB 3 Core merges the old database and retention policy concepts into a database retention period. A database can contain multiple tables, but Core does not support per-table retention.

Example creating a raw database retaining 30 days:

~~~bash
influxdb3 create database --retention-period 30d telemetry_raw
~~~

Creating an aggregate database retaining 400 days:

~~~bash
influxdb3 create database --retention-period 400d telemetry_rollup
~~~

Creating an audit database retaining 3 years:

~~~bash
influxdb3 create database --retention-period 3y audit_events
~~~

If no retention period is specified, data does not expire. Use `none` to express infinite retention. The practical minimum retention period is one hour. Current InfluxDB 3 Core docs differ on listing minute units between the create-database page and the internals page; to avoid relying on doc/runtime discrepancies, examples here use hour units or larger, and syntax should be verified against your exact release.

### 10.2. Special Rules for InfluxDB 3 Core

- Retention period is set only when creating the database and cannot be updated afterward.
- To change retention, you must create a new database with the desired period and migrate data.
- `none` denotes no expiration.
- `0d` or `0h` marks data as expired immediately at query time; it does not mean infinite as in some older versions.
- Points beyond retention are no longer queryable, even though physical data may remain in storage until the retention enforcement service finishes cleaning up.

This directly affects raw/aggregate/audit design: if different retention periods are needed, create separate databases from the start. Do not create a single database expecting to adjust per-table retention like in 3 Enterprise.

### 10.3. InfluxDB 3 Enterprise: Database Retention and Table Override

InfluxDB 3 Enterprise supports retention at both the database and table levels:
- Database retention is the default for tables.
- Table retention overrides database retention for that table.
- Table retention can be shorter or longer than database retention.
- Database retention can be updated after creation.
- Table retention currently cannot be updated after the table is created; changing it requires redesigning/migrating the table per supported procedures.

Example with a 90-day database default, raw metrics table kept for 7 days, and audit table kept for 1 year:

~~~bash
influxdb3 create database --retention-period 90d operations

influxdb3 create table \
  --database operations \
  --tags host,device_id \
  --retention-period 7d \
  metrics_raw

influxdb3 create table \
  --database operations \
  --tags actor,resource_type \
  --retention-period 1y \
  audit_events
~~~

In the example, table `metrics_raw` expires after 7 days and `audit_events` after 1 year; tables without an explicit retention use the database's 90 days. Table retention overrides database retention, even when the table duration is longer than the database's.

### 10.4. When Data Expires in 3.x

InfluxDB 3 Core and Enterprise filter expired points at query time. This means points exceeding retention do not appear in query results even if the physical files have not been completely deleted yet.

The retention enforcement service cleans up files/compacts asynchronously:
- Core: expired data may remain in storage until the service finishes cleanup.
- Enterprise: the service deletes Parquet files containing only expired data; files mixing old and new data may be compacted and rewritten.

Do not use the continued existence of files on disk as evidence that data is still valid to query. Nor should you treat retention as an immediate physical deletion guarantee; if secure deletion by a specific deadline is required, verify operational docs and deletion mechanisms for your exact deployment.

## 11. Comparing Retention Across Generations

| Aspect | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- | --- |
| Retention unit | RP within database | Bucket | Database | Database and table |
| Different periods for raw/aggregate/audit | Multiple RPs | Multiple buckets | Multiple databases | Table override or separate databases |
| Infinity | `INF` | `0` | `none` | `none` |
| Zero-duration meaning | Not used as infinite config | Bucket retention `0` is infinite | `0d` expires immediately at query time | `0d` expires immediately at query time |
| Change retention after creation | `ALTER RETENTION POLICY` | Update bucket | Not supported; create new DB and migrate | Change database; table retention immutable after creation |
| Expiration execution | Drop shard group | Drop shard group | Query-time filter + physical cleanup | Query-time filter + physical cleanup |
| Granularity | RP | Bucket | Database | Table override |

Never copy retention values verbatim across generations without checking semantics. In particular, `INF`, `0`, `none`, and `0d` are not interchangeable.

## 12. Automatic Retention vs. Explicit Deletion

### 12.1. Three Distinct Operations

| Operation | Purpose | Scope |
| --- | --- | --- |
| Retention enforcement | Automatically expire data by age | RP, bucket, database/table retention |
| Delete by predicate/time | Delete a selected subset of data | Measurement/series/points within supported range or condition |
| Drop resource | Delete a measurement, RP, bucket, table, or database | Can delete all data and associated metadata |

Do not use `DROP` resources to simulate short-term retention. `DROP` usually deletes broadly and can cause data loss beyond the intended scope.

### 12.2. InfluxDB 1.x: DELETE, DROP SERIES, and DROP RETENTION POLICY

- `DELETE` deletes points but does not remove series from the index.
- `DROP SERIES` deletes points and removes series from the index.
- `DROP MEASUREMENT` deletes data and series of the measurement.
- `DROP RETENTION POLICY` deletes all measurements and data in the RP.
- `DROP DATABASE` deletes all data, measurements, series, continuous queries, and RPs of the database.

Example deleting data before a timestamp in a measurement:

~~~sql
DELETE FROM "cpu" WHERE time < '2025-01-01T00:00:00Z';
~~~

`DELETE` in InfluxQL 1.x does not support fields in `WHERE`. If deleting by RP, you must specify the exact RP in `FROM`. For `DROP` operations, verify the database/RP/measurement scope beforehand and treat them as destructive operations.

### 12.3. InfluxDB 2.x: Delete API and Bucket Deletion

`/api/v2/delete` deletes data in a bucket by time range and predicate. If the predicate is omitted, every point in the specified time range is deleted. Deleting a bucket is a broader operation and wipes out all data in the bucket; never use it as a substitute for conditional deletion.

### 12.4. InfluxDB 3: Soft Delete and Hard Delete

InfluxDB 3 Core has table/database deletion operations via CLI or HTTP API. Default deletion may be a soft delete, making the resource unqueryable and scheduling it for removal; immediate or scheduled hard deletion can be specified. Deleting a database/table is a destructive operation and data cannot be recovered after hard delete.

Example deleting a table with default (soft delete), or requesting immediate hard delete:

~~~bash
influxdb3 delete table --database operations --token <AUTH_TOKEN> metrics_raw
influxdb3 delete table --database operations --token <AUTH_TOKEN> --hard-delete now metrics_raw
~~~

The hard delete command skips the waiting period and deletes data unrecoverably. Use it only after verifying the database/table, backups, legal holds, and deletion approval.

Do not confuse resource soft delete with a retention period: one deletes/hides a selected resource; the other filters data by age within an active resource.

### 12.5. Safety Procedure Before Deletion

1. Identify the target: delete points, series, measurement, RP, bucket, table, or database.
2. Confirm the exact environment, tenant, resource ID/name, and time range.
3. Run an inventory or count query before deleting.
4. Check backup/restore capability and legal holds.
5. Inspect whether consumers, tasks, dashboards, and pipelines depend on the data.
6. If the API supports it, use the narrowest predicate possible.
7. Record the ticket, approver, deletion criteria, and outcome.
8. Verify post-deletion via queries and check enforcement status.

## 13. Lab: Choosing Retention for a Monitoring System

### 13.1. Requirements

A system has:
- CPU and memory metrics every 10 seconds.
- Temperature sensors every 30 seconds.
- 5-minute rollups used for yearly dashboards.
- Audit events recorded when admins change configuration.

Proposed trial policy:
- Raw telemetry: 30 days.
- 5-minute rollup: 400 days.
- 1-hour rollup: 3 years.
- Audit events: 3 years under the assumption of owner/compliance approval.

The audit and rollup figures are examples. Do not deploy this configuration to production without confirming organizational requirements.

### 13.2. Data Partitioning

| Tier | Measurement/table/bucket | Trial Retention |
| --- | --- | --- |
| Raw | `metrics_raw` | `30d` |
| 5m Rollup | `metrics_5m` | `400d` |
| 1h Rollup | `metrics_1h` | `3y` |
| Audit | `audit_events` | `3y` |

### 13.3. Implementation on InfluxDB 1.x

Create database `monitoring`, then create corresponding RPs:
- `raw_30d`
- `rollup_400d`
- `rollup_3y`
- `audit_3y`

Set raw as `DEFAULT` if most Telegraf writers do not specify an RP. Configure jobs/continuous queries to explicitly write aggregates to target RPs. Check `SHOW RETENTION POLICIES ON monitoring` and verify duration/shard duration.

### 13.4. Implementation on InfluxDB 2.x

Create four buckets in the corresponding organization. Grant Telegraf write tokens to the raw bucket, downsampling task write tokens to aggregate buckets, and appropriate read permissions for dashboards. Confirm retention with `influx bucket list` and test `/api/v2/delete` in a test environment to understand conditional deletion scope.

### 13.5. Implementation on InfluxDB 3 Core

Create a separate database for each retention:
- `monitoring_raw` with `30d`.
- `monitoring_5m` with `400d`.
- `monitoring_1h` with `3y`.
- `audit_events` with `3y`.

Retention cannot be changed after creating a database in Core. Verify policies immediately at provisioning; if chosen incorrectly, you must create a new database and migrate data to change it.

### 13.6. Implementation on InfluxDB 3 Enterprise

You can create database `monitoring` with a default retention of 3 years, then create table `metrics_raw` with 30 days, `metrics_5m` with 400 days, and `metrics_1h` with 3 years. The audit table can use 3 years or an approved duration. Since table retention cannot be updated after creation, finalize durations before creating tables.

### 13.7. Checks Before Letting Raw Data Expire

- [ ] 5m rollup has data for the entire required retention window.
- [ ] 1h rollup is computed from the right source and has sufficient count/sum for aggregation.
- [ ] Target bucket/database has longer retention than raw.
- [ ] Tasks/continuous queries have alerts if they stop running.
- [ ] Backfill and late-arrival windows have been tested.
- [ ] Audit events remain as individual records, not collapsed into counts.
- [ ] Backups and restores have been tested.
- [ ] Data expires accurately per the version's semantics.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Raw disappears before aggregation finishes | Raw retention shorter than rollup lag/backfill | Increase raw retention and monitor watermark |
| Data still queryable past retention in 1.x/2.x | Shard group time range not fully elapsed or retention check hasn't run | Check shard duration and enforcement interval |
| 2.x bucket doesn't delete data immediately after update | Enforcement runs periodically and drops whole shard groups | Wait for enforcement cycle; check shard-group duration |
| 3 Core data unqueryable but files remain on disk | Query-time retention filtered it; physical cleanup not finished | Check retention enforcement, don't infer from files |
| `0d` makes 3.x data vanish from queries | In 3.x, zero-duration means immediate expiry | Use `none` for infinite |
| Cannot change 3 Core database retention | Retention immutable after create | Create new database with desired period and migrate |
| Audit table doesn't outlive database in 3 Enterprise | Table lacks retention override | Create table with custom retention; table retention immutable after create |
| `DROP RETENTION POLICY` wipes too much data | Command drops all data in the RP | Verify target RP and back up before operation |
| Long-term aggregates are inaccurate | Stored only mean and took mean of means | Store sum/count or weighted aggregate |
| Audit lacks detail after downsampling | Collapsed events into count | Keep each audit event separate and archive immutably |
| Storage grows rapidly despite short retention | Ingest increased, high cardinality, or backups/replicas | Measure daily growth, inspect schema and capacity |
| Changed retention but old data still exists | Confused logical expiry with physical deletion | Review query-time and background deletion semantics by version |

## 15. Self-Check Exercises

### Exercise 1 — Data Classification

CPU every 10 seconds, CPU mean/max every 5 minutes, and admin configuration change events belong to which tiers?

**Answer:** 10-second CPU is raw; 5-minute mean/max is aggregate; admin events are audit events.

### Exercise 2 — Raw and Rollup

Raw is kept for 14 days, but the downsampling job can be interrupted for 20 days. What is the risk?

**Answer:** When the job resumes, the oldest raw data has already expired so full backfill is impossible. Raw retention must cover outage duration, backfill, validation, and safety margin.

### Exercise 3 — InfluxDB 1.x

A database needs 30-day raw and 400-day aggregates. Should one or two RPs be used?

**Answer:** Two RPs in the same database if two different lifecycles are needed; explicitly specify the RP when writing/querying.

### Exercise 4 — InfluxDB 2.x

A bucket holds raw and audit data, but audit needs to be kept longer than raw. Can a single bucket retention configuration satisfy this?

**Answer:** No. A bucket has one retention period; split into separate buckets or choose another storage design.

### Exercise 5 — InfluxDB 3 Core

A database is created with 30-day retention, and later needs to be changed to 90 days. Can it be updated directly?

**Answer:** Not in Core. Retention is only set at database creation; you must create a new database with 90 days and migrate data.

### Exercise 6 — InfluxDB 3 Enterprise

Database keeps 90 days, metrics table keeps 7 days, audit table keeps 1 year. Which retention applies to each table?

**Answer:** Metrics table keeps 7 days; audit keeps 1 year; tables without an override keep 90 days.

### Exercise 7 — Meaning of Zero

Do `0` in InfluxDB 2 bucket retention and `0d` in InfluxDB 3 Core mean the same thing?

**Answer:** No. Bucket retention `0` in InfluxDB 2.x means infinite; `0d` in InfluxDB 3 Core marks data as expired immediately at query time. Use `none` to express infinity in 3.x.

### Exercise 8 — Shard Group

A 2.x bucket has 3-day retention and a 1-day shard group duration. Why can some data remain queryable up to about 4 days old?

**Answer:** The retention service drops an entire shard group once its full time range falls outside retention. Data can persist up to retention period plus shard-group duration, waiting for the next check cycle.

### Exercise 9 — DROP RETENTION POLICY

Does running `DROP RETENTION POLICY raw_30d ON telemetry` delete only policy metadata?

**Answer:** No. The command deletes all measurements and data contained in that RP. It is a destructive operation.

### Exercise 10 — Audit Events

Audit events must be kept for 3 years while raw metrics only need 30 days. Should audit data be stored only as daily counts?

**Answer:** Not if individual action traceability is needed. Keep each event with actor, action, resource, result, and timestamp; if immutability is required, keep a copy in appropriate archive storage.

### Exercise 11 — Mean of Means

Two buckets have mean 10 with 100 samples and mean 20 with 10 samples. Is the overall mean 15?

**Answer:** No. The weighted mean is (10×100 + 20×10) / 110, approximately 10.91. Keep sum/count to aggregate accurately.

### Exercise 12 — Retention or DELETE?

Some erroneous points need immediate deletion in 2.x while the bucket still needs to keep 30 days. Should you change bucket retention or use a delete predicate?

**Answer:** Use `/api/v2/delete` with an accurate time range and predicate. Changing bucket retention affects all data in the bucket by age.

## 16. Key Takeaways

- Choose retention by purpose and required access window, not a single number across the whole system.
- Keep raw data long enough for incident investigation, late arrivals, backfill, and aggregate validation.
- Keep aggregates longer than raw if they serve dashboards, trends, and long-term reporting; preserve needed sum/count/min/max.
- Audit data needs individual events and durations approved by owners/compliance; retention in InfluxDB does not by itself create immutability.
- InfluxDB 1.x uses RPs inside a database; InfluxDB 2.x uses bucket retention periods.
- InfluxDB 3 Core uses database-level retention and disallows changes after creation; use separate databases if data types need different periods.
- InfluxDB 3 Enterprise supports table retention overriding database retention; table retention cannot be updated after creation.
- In 1.x/2.x, retention enforcement drops shard groups periodically; data may persist longer than nominal duration.
- In 3.x, expired points are filtered at query time, while physical deletion runs asynchronously.
- `INF`, `0`, `none`, and `0d` have different semantics across generations. Verify the exact version before configuring.
- Automatic retention differs from conditional `DELETE` and `DROP` resources. Check scope, backups, dependencies, and approvals before deleting.

## Official References

1. [InfluxDB 1 OSS — Manage your database using InfluxQL: retention policy, ALTER/DROP RP, DELETE, and DROP](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/)
2. [InfluxDB 1 OSS — Frequently asked questions: shard group duration and when retention deletes data](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
3. [InfluxDB 1 OSS — Configuration: retention enforcement interval](https://docs.influxdata.com/influxdb/v1/administration/config/)
4. [InfluxDB OSS v2 — Data retention: bucket retention, shard groups, and enforcement interval](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/)
5. [InfluxDB OSS v2 — Create a bucket: retention period and minimum one hour](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/)
6. [InfluxDB OSS v2 — Delete data: /api/v2/delete, start/stop, and predicate](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/)
7. [InfluxDB 3 Core — Data retention: query-time expiry and retention period](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)
8. [InfluxDB 3 Core — Create a database: retention syntax and immutable retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
9. [InfluxDB 3 Core — Delete a table: soft delete and hard delete](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/)
10. [InfluxDB 3 Enterprise — Data retention: database/table override and physical deletion](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/)

*This document compares the behavior of InfluxDB OSS 1.x, OSS 2.x, 3 Core, and 3 Enterprise. Retention periods in examples are illustrative assumptions, not default configurations or legal advice. Verify your version, edition, backups, and organizational storage policies before deployment. This article has not yet passed the STEP 6 NEW specialist Content QA review.*
