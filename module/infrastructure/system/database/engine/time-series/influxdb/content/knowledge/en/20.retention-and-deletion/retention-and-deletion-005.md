# Logical Expiration Time vs. Physical Storage Reclamation Time

> **Chapter:** Retention and Deletion. **Scope:** Distinguishing when a point exceeds its retention period, when the point is no longer returned by queries, and when data is actually deleted from storage. This lesson compares InfluxDB 1.x (retention policies and shard groups), InfluxDB 2.x OSS (bucket retention and shard groups), InfluxDB 3 Core (query-time retention filtering), and InfluxDB 3 Enterprise (database/table retention with file deletion mechanisms). The focus is retention scheduling, backfilling, predicting deletion lag, and verifying reclaimed capacity.

## 1. Expiration Does Not Mean Storage Is Immediately Freed

A time-series point has a timestamp of 10:00 and is stored in a system with 30-day retention. Once the current time passes 30 days after that timestamp, the point has **expired per policy**. However, there are two different questions:

1. Can queries still see the point?
2. Have the bytes containing the point been removed from files/volumes/object storage?

These two timestamps do not necessarily coincide. InfluxDB can stop returning expired data before the files containing it are deleted or rewritten. This is especially clear in InfluxDB 3, where retention is enforced at query time, and in TSM 1.x/2.x, where the retention service deletes by shard group.

This lesson uses three terms:

| Concept | Meaning | How to Verify |
|---|---|---|
| **Logical expiry** | Point timestamp has passed the retention threshold | Calculate cutoff from current time and retention period |
| **Query invisibility** | Queries no longer return that point | Run a verification query across the time range |
| **Physical reclamation** | Files/segments containing data have been deleted or rewritten and storage frees capacity | Measure filesystem, volume, or object storage usage after the service finishes |

A successful retention change operation does not mean capacity is reclaimed within the same request. When planning capacity, account for enforcement lag, shard/partition boundaries, compaction, and storage metric update intervals.

### Learning Objectives

After this lesson, you can:

- Calculate the time cutoff from timestamps and retention periods.
- Explain why InfluxDB 1.x/2.x can keep expired data longer than the retention period.
- Estimate deletion delay from shard group duration and enforcement interval.
- Distinguish TSM 1.x/2.x retention semantics from InfluxDB 3 Core/Enterprise.
- Understand the impact of backfilling and writing into older shards.
- Forecast when queries stop returning data and when storage drops.
- Properly verify retention policies/buckets/databases, query results, and storage usage.

## 2. Formula for Determining Logical Expiration Time

### 2.1. Cutoff Is Calculated from the Point's Timestamp

Retention is determined by the point's timestamp, not when the application sent the request or when the server received the write.

\[
\text{cutoff} = \text{now} - \text{retention period}
\]

A point with a timestamp earlier than the cutoff has exceeded retention age. A point with a timestamp equal to or greater than the cutoff remains within the retention window under standard interpretation.

Example:

- Retention period: 30 days.
- Current time: 2026-12-07 12:00:00 UTC.
- Cutoff: 2026-11-07 12:00:00 UTC.

A point with timestamp 2026-11-07 11:59:59 UTC has expired; a point with timestamp 2026-11-07 12:00:00 UTC sits right on the boundary; points after that have not expired.

When reconciling data, always normalize timezones to UTC. Do not substitute the local clock on a Telegraf host or browser for the actual timestamp stored by InfluxDB.

### 2.2. Ingest Time and Event Time Can Differ

A sensor might lose network connectivity for 8 hours and later flush locally buffered points. Example:

| Event | Time |
|---|---|
| Sensor measures and stamps timestamp | 2026-10-01 08:00 UTC |
| Telegraf backfills after network recovery | 2026-11-15 08:00 UTC |
| Bucket/database retention | 30 days |

Upon write receipt, the point is already roughly 45 days old. It may already exceed retention at the moment it is ingested. Never assume "it was just written today, so it will be kept for a full 30 days starting today."

In InfluxDB 2.x, backfilling can create or write into shards covering historical intervals; those shards can become hot from writes and remain undeleted by the retention service until they turn cold again. In InfluxDB 3, query-time retention filtering relies on timestamps, so old data may not appear in queries even right after being written.

### 2.3. Retention Is Not a Sliding Window from Ingest Time

30-day retention means data is retained based on point timestamp age. It does not mean:

- 30 days from when the write was received.
- 30 days from the most recent query.
- 30 days from when the database was created.
- A deletion schedule running at the exact second a point's timestamp turns 30 days old.

If you need to retain data for 30 days from ingestion time, the application must record a separate ingest timestamp and design retention logic around ingest time. Default InfluxDB retention is based on the point's timestamp.

## 3. InfluxDB 1.x: Retention Policies and Shard Groups

### 3.1. Retention Policy Controls Retention Duration

In InfluxDB 1.x, a retention policy (RP) belongs to a database and specifies:

- `DURATION`: how long points are kept.
- `REPLICATION`: number of replicas in an InfluxDB Enterprise cluster; for single-node OSS, `1` is typically used.
- `SHARD DURATION`: time span covered by each shard group.
- `DEFAULT`: default RP used when writes/queries omit an RP.

New databases often have an RP named `autogen` with infinite retention. Inspect the active RP before assuming data will auto-expire.

Example creating a 30-day RP:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT
```

Inspect RPs:

```sql
SHOW RETENTION POLICIES ON "telemetry"
```

In InfluxQL 1.x, `INF` denotes infinite retention. Do not confuse an infinite retention policy with an RP having a short `DURATION` where enforcement has been disabled.

### 3.2. Retention Service Drops Shard Groups, Not Individual Points

InfluxDB 1.x organizes data in shard groups by time interval. When enforcement runs, the engine drops shard groups past the RP duration; it does not trim individual old points out of a shard group that still holds newer data.

Example with a 30-day RP and a 7-day shard group duration:

- The first point in the shard group crosses 30 days early.
- The shard group must still be kept if the end of the group's interval has not passed the cutoff.
- Only when the entire time range of the shard group falls outside retention does the group become eligible for deletion.
- The retention service checks periodically, so deletion waits for the next check run.

This explains why 30-day data can persist longer than 30 days. Maximum lag depends on shard group duration, when the group crosses the cutoff, and the retention check interval.

### 3.3. Enforcement Interval in InfluxDB 1.x

In InfluxDB OSS 1.x configuration:

- Configuration section: `[retention]`.
- `enabled` default: `true`.
- `check-interval` default: `30m0s`.
- Corresponding environment variable: `INFLUXDB_RETENTION_CHECK_INTERVAL`.

With a 30-minute check interval, a shard group becoming eligible right after a check may wait nearly 30 minutes for the next cycle. If enforcement is disabled, data can persist indefinitely despite being expired.

To diagnose, check the running process's effective configuration; do not read only sample config files. Environment variables can override config files.

### 3.4. Shard Group Duration Determines Reclamation Granularity

Unless configured explicitly, default shard group duration depends on the RP's `DURATION`:

| Retention policy duration | Default shard group duration |
|---|---|
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

You can set `SHARD DURATION` when creating or altering an RP. Short shard groups delete old data closer to the retention boundary, but create more shard groups and raise management overhead. Long shard groups consolidate data, but points near the start of a group wait longer before the whole group becomes eligible for deletion.

When altering `DURATION` or `SHARD DURATION`, previously created shard groups are not automatically split to match the new interval. Thus, changing an RP today does not make all historical shards immediately adopt the new shard duration.

## 4. InfluxDB 2.x OSS: Bucket Retention and Cold Shard Groups

### 4.1. Buckets Replace Retention Policies in the v2 Model

InfluxDB 2.x uses buckets as the unit for data storage and retention configuration. A bucket has either a finite or infinite retention period. Retention can be created or updated via UI, CLI, or HTTP API.

Example creating a 30-day bucket:

```bash
influx bucket create \
  --name telemetry \
  --retention 30d
```

Example updating an existing bucket:

```bash
influx bucket update \
  --id BUCKET_ID \
  --retention 7d
```

Replace `BUCKET_ID` with the real bucket ID. List buckets to inspect retention and shard group duration:

```bash
influx bucket list
```

In the v2 API, retention is expressed via `retentionRules`, where `everySeconds` sets retention length. A value of `0` denotes infinite retention. In the CLI, infinite retention is also represented by duration `0`, e.g., `0s`. In InfluxDB 1.x, `INF` is used for infinite `DURATION`. These semantics differ from InfluxDB 3 when configuring `0d`.

### 4.2. Retention Enforcement Service Runs Periodically

In InfluxDB OSS 2.x, the retention enforcement service runs every 30 minutes by default. It can be adjusted via `storage-retention-check-interval`.

The service does not delete individual points. It drops a shard group once the group's entire time range exceeds the bucket retention period. Consequently, points older than retention remain queryable until the shard group containing them is deleted.

### 4.3. Only Cold Shard Groups Are Deleted

InfluxDB 2.x deletes only cold shards. A shard receiving writes is considered hot; once writes stop, the engine compacts the shard and transitions it to cold. Backfilling data into a historical shard can reactivate the old shard:

1. A writer sends data with timestamps belonging to a historical shard.
2. InfluxDB opens/writes to the old shard; the shard becomes hot.
3. The retention service does not delete the shard while it is hot.
4. Once backfilling finishes and the shard returns to cold, the retention service can drop the shard group if its entire time span has expired.

Thus, backfills can delay physical reclamation even if bucket retention was already exceeded beforehand.

### 4.4. Calculating How Long Data Can Persist

InfluxDB 2.x documentation describes the range of time data can persist:

- Minimum: retention period.
- Maximum per shard group boundary: retention period + shard group duration.

Additionally, enforcement runs periodically; with the 30-minute default, it may wait for the next check cycle. If a shard stays hot due to backfilling, the delay extends until the shard becomes cold.

Example:

- Bucket retention: 3 days.
- Shard group duration: 1 day.
- Retention check interval: 30 minutes.

A point near the beginning of a shard group can persist nearly 4 days before the group fully crosses the cutoff, plus wait time until the next enforcement cycle. Never interpret 3 days as the exact timestamp bytes must disappear.

### 4.5. Default Shard Group Duration in v2 OSS

| Bucket retention | Default shard group duration |
|---|---|
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

In OSS, you can set a custom shard group duration when creating/updating a bucket. Shard group duration must be shorter than the retention period. InfluxDB Cloud TSM does not use the same shard group duration option as OSS.

## 5. InfluxDB 3 Core: Query-Time Logical Expiration

### 5.1. Core Difference

InfluxDB 3 Core enforces database retention periods at query time. When a point's timestamp exceeds the retention period relative to `now`, the point is filtered out of query results even if the data still resides in storage.

Thus, two states can coexist:

- Queries no longer see the point.
- Storage files have not yet been completely deleted by the retention enforcement service.

This differs from InfluxDB 1.x/2.x OSS, where expired data can still be queried until the retention service drops the shard group.

### 5.2. Retention Period Belongs to the Database

In InfluxDB 3 Core, a database can have a retention period. If omitted, data does not expire by retention.

Example creating a 30-day database:

```bash
influxdb3 create database \
  --retention-period 30d \
  telemetry
```

Setting infinite retention:

```bash
influxdb3 create database \
  --retention-period none \
  telemetry_archive
```

Core currently requires a practical minimum retention of 1 hour. Retention docs list units `h`, `d`, `w`, `mo`, and `y`; do not use minute/second units for retention periods per those docs.

### 5.3. Zero Value Differs from 1.x/2.x

In InfluxDB 3 Core, retention periods like `0d` or `0h` mark all data for immediate exclusion from queries. For infinite retention, use `none`.

In InfluxDB 1.x/2.x, duration `0` or API `everySeconds = 0` denotes infinite retention. Copying a `0` config from v2 into v3 can accidentally make all data logically expired.

### 5.4. Core Disallows Changing Retention After Database Creation

In InfluxDB 3 Core, the retention period is set only when creating the database and cannot be updated afterward. If a different retention is needed, you must create a new database with the desired duration and migrate data.

Do not assume Enterprise's `update database` command works on Core. Verify your edition and CLI version before planning retention changes.

### 5.5. Physical Deletion in Core

Core documentation confirms that expired points are no longer queryable but may still exist in storage until the retention enforcement service removes them completely. Core pages do not promise a fixed physical deletion SLA across all deployments.

Therefore:

- Query-time filtering is the guarantee on data visibility.
- Capacity shrinks only after the retention enforcement service processes storage.
- Do not assume a fixed wait window if the documentation for your running build does not publish one.
- Verify using storage metrics after the service completes; do not treat query results as proof that disk space has decreased.

## 6. InfluxDB 3 Enterprise: Database and Table Retention

### 6.1. Database Retention and Table Retention

InfluxDB 3 Enterprise supports retention at two levels:

- Database retention: default retention for all tables in the database.
- Table retention: custom duration for a specific table, overriding database retention for that table.

Example where the database retains 90 days, while table `metrics` retains only 7 days:

```bash
influxdb3 create database \
  --retention-period 90d \
  telemetry

influxdb3 create table \
  --tags sensor_id,location \
  --retention-period 7d \
  --database telemetry \
  metrics
```

Data in `metrics` expires after 7 days; other tables in `telemetry` use the 90-day default unless they have their own table retention.

### 6.2. Database Retention Can Be Updated

Enterprise allows changing database retention after creation:

```bash
influxdb3 update database \
  --retention-period 60d \
  telemetry
```

You can clear database retention back to infinite:

```bash
influxdb3 update database \
  --retention-period none \
  telemetry
```

Per current Enterprise docs, table retention is set only at table creation; updating table retention after creation is not yet supported. When both database and table retention exist, table retention takes precedence for that table.

### 6.3. Enterprise Physical Deletion

The retention enforcement service runs periodically and performs:

1. Identifies data past retention.
2. Permanently deletes Parquet files containing only expired data.
3. For files containing both expired and valid data, the system can compact and rewrite the file to remove the expired portion.

Physical reclamation timing depends on:

- Retention enforcement service schedule.
- Compaction strategy of the deployment.
- Ratio of expired to valid data inside Parquet files.

Even after query-time filtering removes points from results, files holding those points may persist temporarily. When a file mixes old and new data, the valid portion must be rewritten before the expired portion can be purged from storage.

## 7. Comparing When Queries Stop Seeing Data vs. When Storage Is Reclaimed

| Version | Retention Mechanism | When Do Expired Points Become Unqueryable? | Physical Deletion Unit | Factors Delaying Reclamation |
|---|---|---|---|---|
| InfluxDB 1.x OSS | Retention policy | After retention service drops shard group containing points | Shard group | Check interval, shard group duration, enforcement config |
| InfluxDB 2.x OSS | Bucket retention | After retention service drops shard group containing points | Cold shard group | Check interval, shard group duration, backfills keeping shard hot |
| InfluxDB 3 Core | Database retention | Immediately at query time once timestamp passes cutoff | Retention enforcement service deletes storage data | Physical processing schedule; Core docs specify no fixed SLA |
| InfluxDB 3 Enterprise | Database/table retention | Immediately at query time once timestamp passes applicable retention | Parquet files; mixed files may need compaction/rewrite | Enforcement schedule, compaction strategy, expired/mixed file ratio |

**Do not directly compare v3's logical expiration timing with v2's shard deletion timing.** In v2, expired points may remain queryable until the entire shard group is dropped; in v3, points are filtered immediately at query time.

## 8. Examples Calculating Storage Reclamation Lag

### 8.1. InfluxDB 2.x with 3-Day Retention

Suppose:

- Retention period: 3 days.
- Shard group duration: 1 day.
- Retention check interval: 30 minutes.
- Point sits near the start of the shard group.

When the point turns 3 days old, the cutoff has just passed the point's timestamp. However, the shard group still covers timestamps through the end of that day. The engine deletes only once the shard group's entire time span lies outside the cutoff. Thus the point can stay in the group for nearly 1 more day, plus wait for the next retention service cycle.

Expected boundary-case delay:

\[
\text{age before group qualifies} \approx 3d + 1d
\]

Then add waiting time until the next check, up to nearly 30 minutes under default configuration, assuming the shard is already cold.

### 8.2. InfluxDB 1.x with 30-Day Retention

Suppose a 30-day RP, 7-day shard group duration, and 30-minute check interval. A point at the start of a group may wait nearly 7 days after turning 30 days old for the whole group to pass the cutoff, then wait for the retention check. This is why choosing shard group duration affects both performance and reclamation lag.

If you lower the RP to 2 days while existing shard groups were created with a 7-day duration, the old groups do not automatically split into 1-hour or 1-day groups. Inspect existing shard groups rather than looking solely at the new RP value.

### 8.3. InfluxDB 3 Core

With 7-day retention, a point whose timestamp is older than the cutoff is not returned by queries right after crossing the boundary. However, the size of files holding that point does not necessarily drop at that exact moment. Core docs do not give a `retention + shard group duration` formula for physical deletion; do not apply TSM 1.x/2.x formulas to v3.

### 8.4. InfluxDB 3 Enterprise with Mixed Files

A Parquet file may contain data from multiple time intervals. If part of it has expired while another part remains valid:

- Queries skip the expired portion.
- The retention service cannot delete the whole file while it still holds valid data.
- Compaction/rewriting may need to produce a new file containing only the valid portion.
- Only once the old file is no longer referenced does storage reclaim the corresponding space.

The proportion of expired data in a file and the compaction strategy influence both the timing and amount of reclaimed space.

## 9. Situations Where Expired Data Remains on Storage

### 9.1. Enforcement Interval Has Not Triggered Yet

If the retention service runs every 30 minutes, data that becomes eligible right after a check can wait nearly 30 minutes. This is a schedule delay, not a data bug.

### 9.2. Shard Group Still Holds Unexpired Data

In TSM 1.x/2.x, retention drops by group. If only part of a group has passed the cutoff, the entire group must remain.

### 9.3. Shard Is Hot Due to Backfill

In InfluxDB 2.x, the retention service deletes only cold shard groups. A backfill into older timestamps can reactivate a shard; you must wait for the shard to turn cold before the retention service drops the group.

### 9.4. Storage Files Contain Both Old and New Data

In InfluxDB 3 Enterprise, a file is deleted intact only if all data inside it has expired. Mixed files may require compaction/rewriting.

### 9.5. Retention Enforcement Is Disabled or Misconfigured

In InfluxDB 1.x, `[retention].enabled` defaults to `true` but can be set to `false`. In 1.x/2.x, an overly long check interval delays enforcement. Inspect effective runtime configuration and logs rather than assuming desired settings are active.

### 9.6. Measuring the Wrong Storage Location

Query results, data directory size, WAL, caches, logs, backups, snapshots, and object storage are distinct metrics. An expired database does not mean the entire volume must shrink immediately; the volume may still hold other databases or temporary files during rewrites.

## 10. Changing Retention Periods and Impact on Existing Data

### 10.1. Shortening Retention

When shortening retention:

- InfluxDB 1.x/2.x: older shard groups may qualify on the next enforcement run, though group duration and hot/cold status still govern deletion timing.
- InfluxDB 3 Core: query-time cutoff changes only if configuration changes are allowed; Core forbids updating retention after database creation.
- InfluxDB 3 Enterprise: updating database retention changes the query-time cutoff; physical files are cleaned up later by the retention service.

Do not treat configuration changes as recovery or backup operations. Shortening retention can render data inaccessible and subsequently delete it physically.

### 10.2. Extending Retention

Extending retention cannot restore data already physically deleted:

- In TSM 1.x/2.x, dropped shard groups do not reappear.
- In InfluxDB 3, data removed from storage by the retention service cannot be queried again without a backup or another copy.
- Data that is expired but not yet physically deleted may still sit in storage; do not rely on this transient state as a fallback storage mechanism.

### 10.3. Modifiability by Version

| Version | Can Retention Change After Creation? | Notes |
|---|---|---|
| InfluxDB 1.x | Yes, via `ALTER RETENTION POLICY` | Existing shard groups keep their creation duration |
| InfluxDB 2.x OSS | Yes, via bucket update | Retention enforcement and shard group duration still apply |
| InfluxDB 3 Core | No | Set only at database creation; changing requires new DB and migration |
| InfluxDB 3 Enterprise | Database retention can be updated | Table retention currently set only at table creation |

## 11. Procedure to Verify Expiration and Physical Reclamation

### Step 1 — Identify Exact Version and Storage Unit

Record clearly:

- InfluxDB 1.x: database, retention policy, shard group duration.
- InfluxDB 2.x OSS: bucket, retention period, shard group duration.
- InfluxDB 3 Core: database retention period.
- InfluxDB 3 Enterprise: database retention and table retention if set.

Do not use v2's "bucket" terminology to describe v1 RP configuration, nor apply v1/v2 semantics to v3 database retention.

### Step 2 — Calculate Cutoff

Record current UTC time, retention period, and cutoff. For backfilled data, use the timestamp inside points, not ingest time.

### Step 3 — Verify Query Visibility

Run a query over the time range containing expired points. In v1/v2, results may still include data until the retention service drops the shard group; in v3, points past the cutoff must be filtered at query time.

### Step 4 — Check Enforcement Schedule

- InfluxDB 1.x: check `[retention].enabled` and `[retention].check-interval`.
- InfluxDB 2.x OSS: check `storage-retention-check-interval` and shard hot/cold state.
- InfluxDB 3 Core/Enterprise: consult the retention enforcement service of your exact edition/build; do not blindly assume v2's 30-minute cycle.

### Step 5 — Wait for Physical Deletion/Compaction

For 1.x/2.x, monitor shard group deletion. For Enterprise v3, monitor the retention service and Parquet compaction/rewriting. For Core, verify after the retention service completes per your running build's behavior.

### Step 6 — Verify Storage Metrics

Compare:

- Filesystem/volume usage before and after.
- Storage file count/size if operational tools expose them.
- Object storage usage if the deployment uses object storage.
- WAL/cache/compaction temporary files.
- Usage of other databases/tables sharing the same volume.

Report "storage reclaimed" only when actual storage metrics confirm it. Queries returning no data verify only logical/query expiry.

## 12. Lab: Forecasting Retention in InfluxDB 2.x OSS

This lab simulates calculating when a group becomes eligible; it does not require waiting for real data to expire.

### 12.1. Assumed Configuration

Create a test bucket with:

- Retention: 3 days.
- Shard group duration: 1 day.

OSS CLI example:

```bash
influx bucket create \
  --name retention-lab \
  --retention 3d \
  --shard-group-duration 1d
```

Inspect:

```bash
influx bucket list
```

If using Cloud or a build that does not support configuring shard group duration, omit that flag and use the service-managed duration.

### 12.2. Calculating Point Expiry vs. Group Eligibility

Suppose a shard group covers:

- Start: 2026-12-01 00:00 UTC.
- End: 2026-12-02 00:00 UTC.
- Retention: 3 days.

Points at the start of the group reach 3 days of age on 2026-12-04 00:00 UTC. However, the entire group falls outside the cutoff only when the cutoff reaches the end of the group's interval, around 2026-12-05 00:00 UTC. Afterward, the retention service still must execute its next check; by default this may wait up to nearly 30 minutes if the shard is already cold.

### 12.3. Backfill and Hot State

Suppose another point with timestamp 2026-12-01 12:00 UTC is written into the old shard group after the retention cutoff has already passed. In InfluxDB 2.x, backfilling can turn the old shard hot. The retention service deletes only cold shard groups, so you must wait for the shard to return to cold before the group is dropped.

### 12.4. Lab Conclusion

No single timestamp applies to all three events:

1. Point passes retention.
2. Queries stop returning the point.
3. Shard group/files are deleted and storage is reclaimed.

In InfluxDB 2.x, the latter two milestones depend on group boundaries, cold state, and retention checks. Factor these into storage SLAs.

## 13. Lab: Distinguishing Query Expiry and Physical Deletion in InfluxDB 3 Core

This lab demonstrates query-time filtering. Use a separate database; do not modify production databases.

### 13.1. Create a Database with One-Hour Retention

```bash
influxdb3 create database \
  --retention-period 1h \
  retention_lab_v3
```

Core forbids updating retention period after database creation. Choose the right duration up front.

### 13.2. Write a Point with Timestamp Older Than Cutoff

Write a point into a test table with a timestamp older than one hour via line protocol or the write API. For example, a point with an event timestamp 2 hours ago. Because the timestamp already exceeds retention, queries should not return that point even though the write request was just sent.

### 13.3. Cross-Check Query

Run a query covering the time range including the old timestamp. If the point does not appear, this proves the query-time retention filter was applied. It does not prove physical files were deleted from storage at that instant.

### 13.4. Monitor Physical Reclamation

Monitor the retention enforcement service and storage usage through your instance's operational tools. There is no guarantee that disk usage drops at the exact moment queries start filtering the point. Never manually delete internal files to fabricate lab results.

## 14. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Data older than retention still queryable in v2 | Retention service hasn't run or shard group hasn't fully expired | Check check interval, group duration, and shard cold state |
| Expired data persists longer than expected | Long shard group duration | Recalculate retention + group duration + enforcement delay |
| Old backfill not getting deleted | Old shard is hot | Wait for shard to cool and check enforcement |
| v3 query returns no points yet disk doesn't shrink | Query-time filter applied, physical cleanup unfinished | Monitor retention service and storage metrics |
| InfluxDB 3 Core refuses to change retention | Core retention is immutable after database creation | Create new database and migrate per workflow |
| `0d` accidentally makes all data vanish from queries in v3 | Used v1/v2 `0` semantics | Use `none` for infinite retention in v3 |
| v3 Enterprise table has different period than database | Table retention overrides database retention | Check table-level retention |
| Disk doesn't shrink even though files were deleted | Checking a volume with other data, temp files, or unrefreshed metrics | Verify exact data path/volume/object storage |
| Altered RP yet old shards still have large group duration | Old groups are not split retroactively | Inspect existing shard groups and plan around older data |

## 15. Reinforcement Exercises

### Exercise 1 — Calculating Cutoff

Current time is 2026-12-07 12:00 UTC, retention is 7 days. When is the cutoff?

**Answer:** 2026-11-30 12:00 UTC. Points with timestamps before the cutoff have exceeded retention age.

### Exercise 2 — 3-Day Retention and 1-Day Shard Group

Why might a point at the beginning of a shard group remain on disk for nearly 4 days instead of exactly 3 days?

**Answer:** The retention service drops entire shard groups. It must wait until the group's full interval passes the cutoff; the group duration can add nearly one day, plus waiting for the enforcement cycle.

### Exercise 3 — Backfill on InfluxDB 2.x

A point older than retention was just written into a historical shard. Why might the retention service not have dropped the group yet?

**Answer:** Backfilling can turn the shard hot again. InfluxDB 2.x deletes only cold shard groups.

### Exercise 4 — Query Expiry in v3

In InfluxDB 3 Core, expired points do not appear in queries yet storage files remain. Is this a retention bug?

**Answer:** Not necessarily. Core filters data immediately at query time; physical deletion is performed afterward by the retention enforcement service.

### Exercise 5 — The Value 0

A config uses `0d` for infinite retention in v2. Can it be copied to v3 Core?

**Answer:** No. In v3, `0d` marks all data as logically expired; use `none` for infinite retention.

### Exercise 6 — Changing Retention in Core

You need to change a Core database from 30 days to 90 days. Can you call `update database`?

**Answer:** No. Core only permits setting retention at database creation. You must create a new database and migrate data.

### Exercise 7 — Table-Level Retention in Enterprise

A database has 90-day retention, and table `metrics` has 7-day retention. After how long does `metrics` expire?

**Answer:** 7 days because table retention overrides database retention for that table.

### Exercise 8 — Query Invisibility Means Freed Disk?

A dashboard no longer sees old data. Can you conclude physical capacity has been reclaimed?

**Answer:** No. Check the retention service/compaction and measure actual storage.

## 16. Retention Design and Operations Checklist

- [ ] Identified exact version and edition.
- [ ] Identified storage unit: RP/database, bucket, database, or table.
- [ ] Calculated retention from point timestamp, not ingest time.
- [ ] Calculated cutoffs in UTC.
- [ ] For InfluxDB 1.x/2.x, verified shard group duration.
- [ ] For InfluxDB 1.x, verified retention enabled and check interval.
- [ ] For InfluxDB 2.x, verified retention check interval and hot/cold state during backfills.
- [ ] For InfluxDB 3 Core, used `none` for infinite retention and accounted for immutable retention.
- [ ] For InfluxDB 3 Enterprise, verified whether table retention overrides database retention.
- [ ] Separated logical expiry, query invisibility, and physical reclamation in SLAs.
- [ ] Accounted for enforcement/compaction waiting time matching the version.
- [ ] Verified query results past the cutoff.
- [ ] Checked filesystem/object storage metrics before concluding disk space decreased.
- [ ] Reserved headroom capacity during compaction/rewriting.
- [ ] Never manually deleted TSM, Parquet, WAL, or internal files.

## 17. Key Takeaways and Official References

- Retention is evaluated by point timestamp. Late ingest time does not make historical points fresh data.
- InfluxDB 1.x/2.x OSS delete by shard group, not point by point. Expired data can remain queryable until the retention service drops the group.
- In InfluxDB 2.x, a shard group must lie completely past the cutoff and be cold before deletion. Backfills can delay this process.
- InfluxDB 3 Core/Enterprise filter expired data immediately at query time; physical deletion occurs later.
- InfluxDB 3 Enterprise deletes fully expired Parquet files and can compact/rewrite mixed files.
- In v2, delay can approach retention + shard group duration + enforcement wait time. In v3, this shard group formula does not apply.
- InfluxDB 1.x uses `INF` for infinite retention; InfluxDB 2.x uses `0`/`0s`; InfluxDB 3 uses `none`. In InfluxDB 3, `0d`/`0h` marks data as expired immediately.
- Queries returning no data do not prove storage reclaimed capacity. Confirm physical reclamation solely via filesystem/volume/object storage metrics.

Official documentation:

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — retention enforcement, enabled, and check interval.
2. [InfluxDB 1 OSS — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — shard group duration and performance vs. deletion granularity trade-offs.
3. [InfluxDB 1 OSS — Database management](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — creating and altering retention policies.
4. [InfluxDB 2 OSS — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, enforcement interval, shard groups, and deletion timing.
5. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — hot/cold shards, backfilling, compaction, and shard deletion.
6. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — query-time expiry, duration, zero/infinite retention, and Core limits.
7. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence, Parquet deletion, and rewriting.
