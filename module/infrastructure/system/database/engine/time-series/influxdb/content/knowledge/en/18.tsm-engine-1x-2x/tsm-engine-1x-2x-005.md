# Shards, Shard Groups, and Relationships with Retention Policies or Buckets

> **Chapter: TSM Engine (1.x/2.x).** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, helping learners understand how time-series data is organized and queried in InfluxDB for metrics, sensors, and events. This article focuses on how InfluxDB OSS 1.x and 2.x partition data on disk using **shards** and **shard groups**, and explains how shard groups relate to **retention policies (RPs)** in 1.x or **buckets** in 2.x. The focus is on understanding a point's path by timestamp, when data expires, how to inspect shard structure, and how to choose an appropriate shard group duration.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish databases, retention policies, buckets, shard groups, and shards.
2. Explain why shard groups are partitioned by time range and belong to a specific RP/bucket.
3. Describe how a point's timestamp determines which shard group receives the data.
4. Distinguish shard group duration from retention duration and application sampling intervals.
5. Understand that a shard contains series and TSM files, while a shard group is an organizational layer for one or more shards sharing the same time interval.
6. Explain the relationship between an RP in InfluxDB 1.x and a bucket in InfluxDB 2.x.
7. Know the default shard group durations by retention period and how to configure custom durations on supported versions.
8. Use InfluxQL or the CLI to inspect RPs, shards, shard groups, and buckets.
9. Predict why data may still be queryable after the retention boundary has passed.
10. Evaluate trade-offs between short and long shard groups when designing retention, queries, and backfills.

## 2. The Big Picture: Data Is Partitioned by Time

InfluxDB OSS 1.x/2.x uses the TSM engine to store time-series data. When writing a point, InfluxDB identifies the target database/retention policy or bucket, then uses the timestamp to route the point into the shard group covering that time interval. A shard group contains shards; shards store data for series within the corresponding interval as TSM files.

Conceptual model:

```mermaid
flowchart TD
    D["Database (InfluxDB 1.x)"] --> RP["Retention policy"]
    B["Bucket (InfluxDB 2.x)"] --> SG
    RP --> SG["Shard group<br/>a time interval"]
    SG --> S1["Shard 1"]
    SG --> S2["Shard 2<br/>(Enterprise cluster may have multiple shards)"]
    S1 --> F1["TSM files"]
    S2 --> F2["TSM files"]
    F1 --> P["Series and points<br/>with timestamps in group's interval"]
    F2 --> P
```

You can remember the hierarchy in order:

- **Retention policy or bucket:** defines data scope and retention policy.
- **Shard group:** divides that data scope into time intervals.
- **Shard:** storage area for data of series belonging to a shard group.
- **TSM files:** encoded/compressed data files inside a shard.

Do not confuse a shard group with a measurement, a series, or a sampling interval. A shard group is a time-based storage partitioning unit; it does not dictate whether a sensor sends data every second or every minute.

## 3. Precise Definitions of Each Component

### 3.1. Databases and Retention Policies in InfluxDB 1.x

In InfluxDB 1.x, a database contains retention policies. Each RP describes:

- `DURATION`: how long data is retained.
- `REPLICATION`: number of independent copies in an Enterprise cluster.
- `SHARD DURATION`: length of the time interval covered by each shard group.

A database can have multiple RPs, for example:

| Database | Retention policy | Retention duration | Purpose |
|---|---|---:|---|
| observability | `realtime` | 7 days | Detailed metrics for near-real-time investigation |
| observability | `longterm` | 365 days | Long-term data for trend analysis |
| observability | `autogen` | Infinite | Default RP automatically created in the default configuration |

A measurement can be written to different RPs in the same database. Thus, the fully qualified name when querying in InfluxQL can be:

```sql
SELECT mean("usage_idle")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 1h
```

If no RP is specified in a write or query statement, InfluxDB uses the database's default RP. Consequently, changing the default RP can route new data to a different location even when measurement and tag set remain unchanged.

### 3.2. Buckets in InfluxDB 2.x

InfluxDB 2.x replaces the database + RP model with a **bucket** as the data storage unit belonging to an organization. A bucket has:

- Name and owning organization.
- Retention period, which can be finite or infinite.
- Shard group duration automatically chosen by InfluxDB from the retention period; InfluxDB OSS supports configuring a custom duration.

A bucket can contain multiple measurements and series. The bucket acts as both the data scope for reads/writes and the place where retention policy is attached.

| InfluxDB 1.x Model | InfluxDB 2.x Model |
|---|---|
| Database | No longer a corresponding native data container in the bucket model |
| Retention policy | Retention period configured on a bucket |
| Database + RP | Bucket |
| Measurement | Measurement inside a bucket |
| Shard group belongs to RP | Shard group belongs to bucket |

A bucket is not a single shard. A bucket can contain many shard groups over time; each shard group contains shards corresponding to its time interval.

### 3.3. Shard Group

A shard group is a logical container for shards holding data within the same time interval and the same RP/bucket.

Key characteristics:

- Each shard group has a start time and an end time.
- A point is routed into the group whose time interval covers the point's timestamp.
- Each RP/bucket can have many consecutive shard groups over time.
- A shard group belongs to only one RP/bucket.
- Shard group duration governs interval length and how frequently new groups are formed.

For example, an RP retains 30 days with a 1-day shard group duration. Within the active retention span, there can be roughly 30 shard groups for the respective days, plus an active group or groups awaiting the next retention enforcement cycle.

### 3.4. Shard

A shard is the data storage unit for a set of series within a shard group. A shard:

- Belongs to only one shard group.
- Holds series whose point timestamps fall within the group's interval.
- Contains one or more TSM files on disk.
- Can be written, compacted, and dropped according to the shard group lifecycle.

In InfluxDB OSS, a shard group typically contains only one shard. In an InfluxDB Enterprise 1.x cluster, a shard group can contain multiple shards distributed across data nodes. This is an important architectural distinction: do not use Enterprise cluster shard distribution to assume a single-node OSS instance has multiple shard replicas.

## 4. Shard Group Duration Differs from Retention Duration

Two settings frequently confused:

| Property | Question It Answers | Example |
|---|---|---|
| Retention duration | How long is data kept? | 30 days |
| Shard group duration | How long a time span does each group cover? | 1 day |

Retention duration is a data lifecycle policy. Shard group duration is logical/physical partitioning by time.

Example:

- Bucket/RP retains data for 30 days.
- Shard group duration is 1 day.
- Each group contains points with timestamps falling on a corresponding day.
- When data expires, InfluxDB considers dropping the entire group once the group's entire interval lies outside the retention period.

Shard group duration does **not** mean data is deleted after one day. Nor is it Telegraf's metric collection interval.

## 5. Default Shard Group Duration

If not configured explicitly, InfluxDB selects shard group duration from the retention period. The table below applies to InfluxDB OSS 1.x and OSS 2.x per official documentation:

| Retention duration | Default shard group duration |
|---|---:|
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

Notable points:

- The default `autogen` RP in InfluxDB 1.x has infinite retention and a 7-day shard group duration.
- If the retention period is 30 days, the default duration is 1 day.
- If the retention period is 12 hours, the default duration is 1 hour.
- If the retention period is greater than 6 months or infinite, the default duration is 7 days.
- These are default values; InfluxDB OSS 1.x allows configuring `SHARD DURATION` on an RP, and InfluxDB OSS 2.x allows configuring a bucket's shard group duration via CLI/API.

In InfluxDB 1.x, shard group duration is derived from retention duration at RP creation time if no custom value is passed. In InfluxDB 2.x, duration is determined by the bucket's retention period, or takes the custom value configured on OSS.

## 6. How Is a Point Routed to a Shard Group?

Suppose database `observability` has RP `realtime` with a 1-day shard group duration. Points of measurement `cpu` have timestamps:

| Point | UTC Timestamp | Shard group |
|---|---|---|
| A | 2026-12-06 23:59:59 | Group covering Dec 06 |
| B | 2026-12-07 00:00:00 | Group covering Dec 07 |
| C | 2026-12-07 12:30:00 | Group covering Dec 07 |
| D | 2026-12-08 00:00:00 | Group covering Dec 08 |

Two points with different tag sets whose timestamps fall into the same group still reside in the shard group for that interval. Conversely, points with the same measurement and tag set whose timestamps fall into two different intervals are stored in different shard groups.

Important point: InfluxDB partitions based on the **point's timestamp**, not solely on when the HTTP write request arrives at the server. Therefore, backfilling historical data can create or reopen shards for older time intervals.

### 6.1. One Shard Group Contains Many Series

Suppose measurement `cpu` has series:

- `cpu,host=web-01,cpu=cpu-total`
- `cpu,host=web-02,cpu=cpu-total`
- `cpu,host=api-01,cpu=cpu-total`

If points have timestamps falling into the same shard group, data for these series is stored in that group's corresponding shard. A shard group is not a separate shard per measurement or per host.

### 6.2. Why Are Time-Bounded Queries Helpful?

When a query has an explicit time predicate, InfluxDB can identify shard groups whose time intervals overlap the query window and skip groups outside it.

Example:

```sql
SELECT mean("usage_user")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 6h
  AND time < now()
GROUP BY time(5m)
```

The time predicate helps the engine limit the scope of data to read. A multi-year historical query must examine far more shard groups than a query reading only the last hour.

## 7. Retention Enforcement Drops Shard Groups, Not Individual Points

InfluxDB OSS 1.x/2.x enforces retention by dropping **entire expired shard groups**, rather than scanning point by point to delete records individually by point age.

A shard group becomes eligible for deletion only when the entire time interval it covers lies outside the retention period. Therefore, a point whose timestamp is older than the retention boundary may still be queryable if the shard group containing it still has part of its interval inside the retention window.

### 7.1. Example of 3-Day Retention and 1-Day Shard Group

Suppose:

- Retention period: 3 days.
- Shard group duration: 1 day.
- Retention enforcement service checks periodically.

When a shard group holding data from the third day has just crossed the retention boundary, the group may not be deleted immediately. The engine must wait until the group's entire interval lies outside retention. Then the service performs the deletion on the next check cycle.

Consequently, the actual duration data remains queryable can be longer than the retention duration. InfluxDB 2.x documentation describes the typical bounds as:

- Minimum: retention period.
- Maximum: retention period + shard group duration, plus delay until the next enforcement cycle.

In the default configuration, the OSS 2.x retention enforcement service checks every 30 minutes. InfluxDB 1.x also has a default 30-minute retention check interval; the configuration can be changed.

### 7.2. Consequences of Shortening Retention

Suppose a bucket initially has:

- Retention: 90 days.
- Shard group duration: 7 days.

Later the operator reduces retention to 14 days. Do not expect all old data to vanish immediately:

1. Old shard groups still keep the 7-day interval assigned when they were created.
2. Retention enforcement only deletes when an entire group lies outside the new retention window.
3. If an existing group still covers time inside the retention window, it remains.
4. Shard groups created after the change can use a new duration if the corresponding setting was updated.

Therefore, distinguish "retention policy was changed" from "all data outside retention was immediately deleted."

### 7.3. Infinite Retention

If an RP/bucket retains data infinitely:

- There is no automatic expiration time based on retention duration.
- Shard groups are still created according to shard group duration.
- Data still requires capacity planning, backups, compaction, and storage lifecycle management.

Infinite retention does not mean an infinite shard group; each group still covers a specific time interval.

## 8. Shard Lifecycle: Precreate, Hot, Compaction, and Cold

In InfluxDB OSS 2.x, shards have an operational lifecycle tied to shard groups:

1. **Precreation:** the service can pre-create shards for upcoming time intervals to prepare for data writes.
2. **Hot shard:** a shard currently receiving data or not yet finished compacting.
3. **Compaction:** TSM files are merged and recompressed to reduce disk usage and optimize reads.
4. **Cold shard:** a shard no longer frequently written to and past its corresponding compaction phase.
5. **Retention deletion:** expired shard groups are dropped by the retention enforcement service along with their shards and TSM files.

Historical backfill can force InfluxDB to create shards for past intervals as needed. Writing concurrently into many historical shards can temporarily reduce write throughput compared to the live data stream.

Never delete TSM files or shard directories directly from the filesystem while InfluxDB is running. Shard management must use supported APIs/CLIs/queries for the specific version; manual filesystem operations can cause metadata and data inconsistencies.

## 9. InfluxDB 1.x: Retention Policies Govern Shard Groups

### 9.1. Creating a Retention Policy with a Custom Shard Group Duration

Example creating a database and RP:

```sql
CREATE DATABASE "observability";

CREATE RETENTION POLICY "realtime"
ON "observability"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
```

Meaning:

- Database: `observability`.
- RP: `realtime`.
- Retention: 30 days.
- Shard group duration: 1 day.
- `REPLICATION 1`: appropriate for single-node InfluxDB OSS; replication factor does not create extra copies on OSS.

In InfluxDB OSS 1.13, replication is meaningful only in an InfluxDB Enterprise cluster with multiple data nodes. Do not use `REPLICATION 3` on single-node OSS expecting three copies.

### 9.2. Inspecting Retention Policies

```sql
SHOW RETENTION POLICIES ON "observability";
```

The output provides properties such as:

- `name`: RP name.
- `duration`: retention duration.
- `shardGroupDuration`: shard group length.
- `replicaN`: replication factor.
- `default`: whether it is the database's default RP.

This is the way to verify actual configuration rather than inferring from the RP name.

### 9.3. Modifying Retention or Shard Duration

```sql
ALTER RETENTION POLICY "realtime"
ON "observability"
DURATION 14d
SHARD DURATION 12h
DEFAULT;
```

In InfluxDB OSS 1.x, the minimum shard group duration is 1 hour. If you set a value greater than 0 but less than 1 hour, InfluxDB automatically adjusts it to 1 hour.

After making changes, verify again with `SHOW RETENTION POLICIES` and monitor existing shard groups. Do not assume existing groups are immediately split into the new duration.

### 9.4. Inspecting Shards and Shard Groups

InfluxQL provides administrative commands:

```sql
SHOW SHARD GROUPS;
SHOW SHARDS;
```

`SHOW SHARDS` can return columns including:

| Column | Meaning |
|---|---|
| `id` | Shard ID |
| `database` | Database containing the shard |
| `retention_policy` | RP owning the shard |
| `shard_group` | Shard group ID |
| `start_time` | Start of the group's time interval |
| `end_time` | End of the group's time interval |
| `expiry_time` | Timestamp when the group expires per retention |
| `owners` | Data nodes owning the shard in an Enterprise cluster |

In single-node OSS, owners information does not represent multi-node replica distribution. In an Enterprise cluster, a shard can be owned by multiple data nodes according to the replication factor.

### 9.5. Choosing RP on Writes and Queries

You can specify the RP in the HTTP write API via the `rp` parameter. If no RP is passed, the server uses the default RP. In InfluxQL, a fully qualified measurement name can specify both database and RP:

```sql
SELECT last("usage_user")
FROM "observability"."realtime"."cpu"
WHERE time >= now() - 1h;
```

If the query omits the RP, data from the default RP is used. When multiple RPs contain the same measurement, verify the exact RP to avoid reading the wrong raw or downsampled copy.

## 10. InfluxDB 2.x: Buckets Govern Shard Groups

### 10.1. Creating a Bucket with Retention

Example creating a 30-day bucket on InfluxDB OSS 2.x:

```bash
influx bucket create \
  --name metrics-30d \
  --retention 30d
```

InfluxDB automatically determines the default shard group duration from the retention period. For 30 days, the default is 1 day.

To configure a custom duration on OSS:

```bash
influx bucket create \
  --name metrics-30d \
  --retention 30d \
  --shard-group-duration 2d
```

Shard group duration must be shorter than retention period. The `--shard-group-duration` flag is supported on InfluxDB OSS; do not assume this flag takes effect on InfluxDB Cloud (TSM).

### 10.2. Inspecting Buckets

```bash
influx bucket list
```

This command helps inspect:

- Bucket ID and name.
- Organization.
- Retention period.
- Shard group duration.

When retention needs to be changed:

```bash
influx bucket update \
  --id <bucket-id> \
  --retention 14d
```

When shard group duration needs to be changed on OSS:

```bash
influx bucket update \
  --id <bucket-id> \
  --shard-group-duration 1d
```

Replace `<bucket-id>` with the actual bucket ID from `influx bucket list`. Do not pass the bucket name in place of ID if the CLI requires an ID.

### 10.3. Infinite-Retention Buckets

A retention period of 0 represents infinite data retention:

```bash
influx bucket create \
  --name archive \
  --retention 0s
```

An infinite bucket still has a finite shard group duration. Data does not expire automatically over time; capacity planning, backups, and long-term storage strategies are required.

### 10.4. InfluxQL Compatibility and DBRP Mapping

InfluxDB 2.x uses buckets as its native model, whereas InfluxQL is designed around databases and retention policies. When using the InfluxQL compatibility endpoint, you must map a DBRP (database/retention policy) pair to a bucket.

Example creating a mapping via CLI:

```bash
influx v1 dbrp create \
  --db observability \
  --rp realtime \
  --bucket-id <bucket-id> \
  --default
```

This mapping serves InfluxQL compatibility; it does not turn a bucket into a real 1.x database or create a separate retention policy layer. The bucket remains the native storage and retention resource.

In InfluxDB 2.10, creating a bucket can automatically create a virtual DBRP mapping. If the bucket name contains `/`, the part before the separator is used as the database and the part after as the RP; if there is no `/`, the bucket name is used as the database and `autogen` as the RP in the compatibility mapping. This behavior belongs to the 2.10 compatibility mechanism; do not generalize it to all older 2.x releases.

## 11. Comparison Between InfluxDB 1.x and 2.x

| Item | InfluxDB OSS 1.x | InfluxDB OSS 2.x |
|---|---|---|
| High-level data container | Database + RP | Bucket |
| Where retention is configured | RP | Bucket |
| Where shard group duration is configured | `SHARD DURATION` on RP | `--shard-group-duration` when creating/updating bucket |
| Default duration | Based on RP duration | Based on bucket retention period |
| Inspecting configuration | `SHOW RETENTION POLICIES`, `SHOW SHARDS` | `influx bucket list` |
| Common native query language | InfluxQL | Flux |
| InfluxQL compatibility | Native database/RP | Requires DBRP mapping; 2.10 has virtual mapping |
| Replication factor | Single-node OSS: no effect; Enterprise cluster: meaningful | Buckets have no replication factor parameter in retention rules |
| Shard groups in OSS | Typically one shard/group | Typically one shard/group |

Both OSS 1.x/2.x generations use the TSM engine and shard groups to partition data by time. The primary difference lies in the high-level resource managing retention: RP in 1.x and bucket in 2.x.

## 12. Choosing Shard Group Duration: Operational Trade-Offs

There is no single optimal duration for all workloads. The choice depends on retention, point volume, cardinality, query range, and backfill schedule.

### 12.1. Short Shard Groups

Pros:

- Can drop expired data with finer granularity because groups cover shorter time spans.
- Short-time-range queries only inspect a narrow set of groups.
- Historical and recent data are separated into many small groups.

Cons:

- Creates more shard groups and shards.
- Increases metadata, file counts, and management work.
- Workloads with few points can create many sparse groups, adding overhead.
- Backfills spanning months/years can create very many historical shards.

### 12.2. Long Shard Groups

Pros:

- Fewer shard groups within the same retention period.
- Can reduce fixed overhead for multi-year workloads.
- Can improve compression and write throughput for some high-point-density workloads.
- Helpful when backfilling long-term historical data to avoid creating excessive shards.

Cons:

- Retention enforcement must wait for the entire group to exit the retention window, so data can remain longer.
- A group covers more time, potentially increasing the scope of data requiring management/compaction.
- Updating or deleting data in large shards can incur higher recompaction costs.
- Very short queries operate on larger storage units, though the engine still uses time predicates to filter.

### 12.3. Sizing Guidelines from InfluxDB 1.x Documentation

The 1.x schema design docs provide guidelines to consider for large workloads:

- Shard group duration roughly twice the longest time range of common queries.
- Each shard group should contain more than 100,000 points.
- Each series in a shard group should contain more than 1,000 points.

These are empirical guidelines, not hard engine requirements or rigid thresholds. Measure on real data, especially when series count is large, write frequency is uneven, or query workloads span diverse time ranges.

### 12.4. Backfilling Historical Data

When backfilling months or years of data:

- InfluxDB must create shard groups for past intervals if they do not yet exist.
- Opening very many shards concurrently can reduce write throughput and raise memory pressure.
- Consider a longer shard group duration during backfill if retention and workload allow.
- After backfill, re-verify configuration, data, and performance; do not change duration arbitrarily in the middle of a running write stream.

For sparse data spanning decades, default short durations can create excessive groups. Evaluate point density, query range, and retention needs before choosing a longer duration.

## 13. Sample Design Scenarios

### 13.1. Operational Metrics Retained for 30 Days

Requirements:

- Collect CPU, memory, and disk every 10 seconds.
- Dashboards primarily view 1 hour, 6 hours, and 24 hours.
- Detailed data only needs 30-day retention.

A reasonable starting configuration:

| Property | Value |
|---|---|
| Bucket/RP | `metrics_30d` |
| Retention | 30 days |
| Shard group duration | 1 day (default) |
| Common queries | 1h, 6h, 24h |
| Evaluation | Monitor group count, write rate, compaction, and query latency |

Do not set shard group duration to 10 seconds just because Telegraf collects every 10 seconds. Sampling interval and partitioning duration are two different parameters.

### 13.2. Event Data Needed for 7 Days

Requirements:

- Events arrive irregularly, sometimes in bursts.
- Only needed to investigate incidents within the last week.
- Short retention.

With 7-day retention, the default duration is 1 day. Shorter durations can be evaluated if tight expiry is required and the workload has enough points, but account for the overhead of many groups. Never set shard group duration to a few seconds based on event rate.

### 13.3. Historical Data Retained for 2 Years

Requirements:

- Store long-term aggregated metrics.
- Queries typically span weeks/months.
- Detailed data has been downsampled prior to writing.

A 2-year retention exceeds 6 months, so the default duration is 7 days. Longer durations can be considered if data is very sparse and queries routinely span multiple weeks/months. Before changing, check how much longer actual retention may extend due to shard group duration.

### 13.4. Separating Raw and Downsampled Data

A common design stores raw and aggregated data in separate RPs/buckets:

| Data | Retention | Goal |
|---|---:|---|
| Raw metrics | 7 days | Detailed investigation, high resolution |
| 5-minute aggregate | 180 days | Dashboards and trend comparison |
| Daily aggregate | 3 years | Long-term reporting |

In InfluxDB 1.x, each tier can be an RP in the same database or RPs in separate databases depending on architecture. In InfluxDB 2.x, separate buckets with corresponding retentions can be used. Downsampling must be performed by tasks/continuous queries or appropriate pipelines; shard groups do not aggregate data automatically.

## 14. Verification Procedure When Data Does Not Expire as Expected

When old data remains queryable, check in sequence:

1. Confirm you are reading the right database/RP or bucket.
2. Check actual retention duration, not just the RP/bucket name.
3. Check actual shard group duration.
4. Inspect start/end times of old shard groups.
5. Confirm whether the entire group interval lies outside the retention boundary.
6. Check the retention enforcement interval and server logs.
7. Check whether backfill data recently wrote to historical shards.
8. Check whether the query time predicate is inadvertently pulling older time ranges.

In 1.x:

```sql
SHOW RETENTION POLICIES ON "observability";
SHOW SHARDS;
SHOW SHARD GROUPS;
```

In 2.x:

```bash
influx bucket list
```

Cross-check retention and shard group duration before concluding the retention service is broken.

## 15. Common Design and Operational Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Confusing shard with shard group | Misunderstanding storage unit counts and distribution | A shard is a data area; a shard group is a grouping by time interval |
| Confusing retention duration with shard group duration | Expecting data to be deleted after every shard group duration | Retention governs how long data is kept; shard duration governs partitioning |
| Setting duration equal to Telegraf interval | Creates excessive shard groups | Choose duration based on retention, query range, and data density |
| Using very long duration while needing tight expiration | Data persists long past retention | Reduce duration if expiry granularity matters |
| Shortening retention and expecting instant deletion | Old shard groups may still overlap the retention window | Wait for the entire group to expire and enforcement to run |
| Confusing 2.x buckets with 1.x RPs | Using wrong admin commands or namespace model | Use native buckets in 2.x; DBRP is only for InfluxQL compatibility |
| Thinking replication factor 3 creates replicas in OSS | No extra copies on single-node instances | Replication only applies to 1.x Enterprise clusters |
| Queries without time predicates | May inspect many unnecessary shard groups | Always specify an appropriate time range |
| Multi-year backfill with overly short groups | Creates very many historical shards, hurting throughput | Evaluate a longer duration in the backfill plan |
| Deleting TSM files manually | Metadata and data may become inconsistent | Use supported administrative tools |
| Using DROP RP to "clean up" a little data | Deletes all data in the RP | Verify scope and backups; do not substitute for conditional deletion |
| Assuming OSS shard groups always have multiple shards | Confusing single-node architecture with Enterprise clusters | OSS typically has one shard/group; Enterprise can have multiple shards/group |

## 16. Practice Exercises with Solutions

### Exercise 1 — Choosing Default Shard Group Duration

An RP has a 12-hour retention. What is the default duration?

**Answer:** 1 hour, because retention is less than 2 days.

### Exercise 2 — 90-Day Retention

A bucket retains data for 90 days. What is the default duration?

**Answer:** 1 day, because 90 days falls between 2 days and 6 months.

### Exercise 3 — 2-Year Retention

An RP retains data for 2 years. What is the default duration?

**Answer:** 7 days, because retention is greater than 6 months.

### Exercise 4 — How Is a Point Routed?

A bucket has a 1-day shard group duration. Where is a point with a timestamp on Dec 07 written?

**Answer:** Into the bucket's shard group whose time interval covers the Dec 07 timestamp. Request arrival time at the server does not determine the group; the point's timestamp does.

### Exercise 5 — Why Is 31-Day-Old Data Still Queryable?

Bucket retention is 30 days, shard group duration is 1 day. Why can data over 30 days old still be queryable?

**Answer:** The retention service drops whole shard groups, not individual points. The group holding the data must have its entire interval outside the retention boundary and await the next enforcement cycle.

### Exercise 6 — Does OSS Have Replication Factor 3?

Someone configures `REPLICATION 3` on single-node InfluxDB OSS 1.13 expecting three data replicas.

**Answer:** No. Single-node InfluxDB OSS 1.13 does not support clustering; replication factor creates no extra replicas. Replication is meaningful in an Enterprise cluster with multiple data nodes.

### Exercise 7 — Is a Bucket a Shard?

A bucket holds one year of data. How many shard groups can that bucket contain?

**Answer:** Many shard groups, depending on retention and shard group duration. A bucket is a high-level resource; shard groups divide data into time intervals.

### Exercise 8 — Changing Retention from 90 Days to 14 Days

Can you expect all old data to be deleted immediately after updating the bucket?

**Answer:** No. Retention enforcement runs periodically and only drops a shard group when its entire interval is outside retention. Older groups with long durations can keep data around longer.

### Exercise 9 — Why Is a Historical Query Slow?

A query reads 5 years of data in an RP with a 1-hour shard group duration. Name one potential cause of increased overhead.

**Answer:** A very large number of shard groups may exist due to the short duration. Inspect group count, cardinality, TSM files, query plan, and workload before deciding to increase duration.

### Exercise 10 — When Is DBRP Mapping Used?

InfluxDB 2.x stores data in buckets, but legacy applications send InfluxQL with database/RP. Which component is needed?

**Answer:** DBRP mapping to map the compatible database/retention policy pair to a bucket. The mapping does not alter the native bucket model.

## 17. Design and Operations Checklist

- [ ] Identified whether the running version is InfluxDB 1.x or 2.x OSS/Cloud.
- [ ] Distinguished database/RP from bucket.
- [ ] Defined retention duration based on business requirements.
- [ ] Verified default or custom shard group duration.
- [ ] Understood that a shard group is a time interval, not a sampling period.
- [ ] Identified which group a point's timestamp routes to.
- [ ] Accounted for retention enforcement dropping entire groups.
- [ ] Accounted for enforcement cycle latency past the retention boundary.
- [ ] Checked RP/bucket and shard group duration using version-appropriate commands.
- [ ] Understood replication limitations of single-node InfluxDB OSS.
- [ ] Considered group counts, series, and TSM files.
- [ ] Reviewed common query time ranges before picking duration.
- [ ] Prepared a backfill plan for historical data.
- [ ] Never manually delete shard/TSM files directly on the filesystem.
- [ ] Have backups before retention changes or data deletion operations.
- [ ] Verified DBRP mappings if using InfluxQL compatibility on 2.x.
- [ ] Do not apply 1.x/2.x TSM shard semantics verbatim to InfluxDB 3 Core.

## 18. Version Scope

This article describes the shard/shard group model of **InfluxDB OSS 1.x and OSS 2.x using the TSM engine**. Key takeaways:

- InfluxDB OSS 1.x manages retention via RPs inside databases.
- InfluxDB OSS 2.x manages retention via buckets.
- Both use shard group duration to partition data by time.
- InfluxDB OSS typically has one shard per shard group; Enterprise 1.x clusters can have multiple shards distributed across data nodes.
- InfluxDB 2.x Cloud (TSM) has different configuration constraints than OSS; do not treat the OSS shard group duration flag as a Cloud option.
- InfluxDB 3 Core uses a different storage/query engine architecture; do not apply TSM shard management guidance in this article to Core.

When switching versions, check documentation for the exact product and release deployed rather than assuming every 1.x setting has a direct counterpart in 2.x or 3.x.

## 19. Conclusion

Shard groups divide time-series data into time intervals; shards hold data for series within one such interval. InfluxDB 1.x retention policies or InfluxDB 2.x buckets own shard groups and define how long data is kept. A point's timestamp decides which group receives the data, while retention enforcement deletes entire groups once a group's full time span has expired.

Good design balances three factors: **retention duration**, **shard group duration**, and **query range**. Short groups allow tighter expiration and smaller partitions at the cost of more groups; long groups reduce overhead for long-term data but can keep data past the retention boundary longer. Verify actual configuration using InfluxQL or the CLI, measure your workload, and test impact before changing storage policies.

## Official InfluxData References

1. InfluxDB OSS 1.x — *Schema design and data layout*, shard group duration and trade-offs: https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/
2. InfluxDB OSS 1.x — *Manage your database using InfluxQL*, CREATE/ALTER RETENTION POLICY and shard duration: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
3. InfluxDB OSS 1.x — *Glossary*, shard, shard group, retention policy, and TSM files: https://docs.influxdata.com/influxdb/v1/concepts/glossary/
4. InfluxDB OSS 1.x — *InfluxQL reference*, SHOW SHARDS and SHOW SHARD GROUPS: https://docs.influxdata.com/influxdb/v1/query_language/spec/
5. InfluxDB OSS 1.x — *Frequently asked questions*, retention enforcement and shard group expiration: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
6. InfluxDB OSS 2.x — *Shards and shard groups*, shard lifecycle, precreation, compaction, and shard group duration: https://docs.influxdata.com/influxdb/v2/reference/internals/shards/
7. InfluxDB OSS 2.x — *Data retention*, bucket retention, shard group duration, and data deletion timing: https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/
8. InfluxDB OSS 2.x — *Create a bucket*, retention and custom shard group duration: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/
9. InfluxDB OSS 2.x — *Update a bucket*, changing retention and shard group duration: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/update/
10. InfluxDB OSS 2.x — *Database and retention policy mapping*, DBRP compatibility for InfluxQL: https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/