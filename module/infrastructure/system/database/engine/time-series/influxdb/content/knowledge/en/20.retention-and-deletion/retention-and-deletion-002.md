# Retention Policies in InfluxDB 1.x

> **Chapter:** Retention and Deletion  
> **Scope:** Managing data retention periods in InfluxDB 1.x using InfluxQL Retention Policies (RP): database/RP model, retention duration, default policy, shard group duration, enforcement mechanism, create/alter/drop commands, and behavioral differences between OSS and Enterprise. Commands and defaults are verified against current InfluxDB 1 OSS documentation; verify your exact installed release before applying.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a Retention Policy (RP) is and that RPs exist at the database level in InfluxDB 1.x.
2. Distinguish `DURATION`, `SHARD DURATION`, `REPLICATION`, and the `DEFAULT` flag.
3. Inspect existing RPs with `SHOW RETENTION POLICIES`.
4. Create, modify, and select a default RP using InfluxQL.
5. Understand why data is not deleted at the exact moment `DURATION` expires.
6. Explain that shard groups are the unit deleted by retention enforcement.
7. Choose a shard group duration suited to the retention window, query range, and throughput.
8. Distinguish the effect of replication factor in OSS versus Enterprise.
9. Design short-term and long-term RPs for raw metrics and aggregated data.
10. Avoid unintentional data loss when changing the default RP or running `DROP RETENTION POLICY`.

## 2. What Is a Retention Policy?

A Retention Policy (RP) is a **database**-level configuration describing how long InfluxDB retains data and how data is partitioned into shard groups. In InfluxDB Enterprise, the RP also defines the replication factor—the number of data copies across the cluster.

A database can have multiple RPs. Each RP has a unique name within that database and applies to every measurement belonging to that RP. Therefore, an RP is not a per-measurement configuration.

For example, the `factory` database might have:

| Retention Policy | Data | Retention Period |
|---|---|---:|
| `raw_7d` | High-resolution raw metrics | 7 days |
| `rollup_52w` | Time-interval aggregated data | 52 weeks |
| `autogen` | Default data auto-created with the database | Infinite if unchanged |

Each RP has key attributes:

| Attribute | Meaning |
|---|---|
| `DURATION` | Age of data to retain |
| `SHARD DURATION` | Time span covered by each shard group |
| `REPLICATION` | Number of data copies in an InfluxDB Enterprise cluster; no effect in OSS |
| `DEFAULT` | Designates the RP used when queries/writes omit a specific RP |
| `PAST LIMIT` | Limit on past timestamps allowed to be written to the RP, if configured |
| `FUTURE LIMIT` | Limit on future timestamps allowed to be written to the RP, if configured |

**An RP is not a backup.** An RP can automatically delete data by age; a backup is an independent recovery copy. Never substitute retention for a backup and restore-testing procedure.

## 3. DURATION: How Long Data Is Retained

`DURATION` determines how long InfluxDB keeps points, calculated relative to the server's current time and each point's timestamp. Once points are old enough per policy, they become candidates for deletion by retention enforcement along with the shard group containing them.

Common values:

| DURATION | Meaning |
|---|---|
| `1h` | 1 hour |
| `24h` | 24 hours |
| `7d` | 7 days |
| `30d` | 30 days |
| `52w` | 52 weeks |
| `INF` | Infinite; does not auto-expire by age |

In InfluxDB 1.x, the minimum `DURATION` of an RP is **1 hour** and the maximum is `INF`. Common duration units include nanoseconds (`ns`), microseconds (`u`/`µs`), milliseconds (`ms`), seconds (`s`), minutes (`m`), hours (`h`), days (`d`), and weeks (`w`). Calendar months/years are not used as fixed durations; if you need 52 weeks, use `52w`.

### 3.1. INF and the autogen RP

When creating a database, InfluxDB 1 OSS by default automatically creates an RP named `autogen` with infinite `DURATION` and sets it as default. This mechanism is controlled by the `retention-autocreate` setting, which defaults to `true`.

This means: if you create a new database and write data without creating an RP with a finite duration, data can continue to be kept indefinitely in `autogen`.

Example:

~~~sql
CREATE DATABASE "factory";
SHOW RETENTION POLICIES ON "factory";
~~~

Typical output when `autogen` is auto-created:

~~~text
name      duration   shardGroupDuration   replicaN   default
----      --------   ------------------   --------   -------
autogen   0s         168h0m0s              1          true
~~~

`0s` in the duration column of this output represents infinite retention; a shard group duration of 168 hours equals 7 days.

### 3.2. DURATION Is Not an Exact Deletion Timestamp

Do not interpret `DURATION 7d` as meaning each point will be deleted at the exact second it reaches 7 days after ingestion. InfluxDB stores points in shard groups and retention enforcement deletes **entire shard groups**, not individual points independently. Consequently, data may remain queryable past `DURATION` until the entire shard group becomes eligible for deletion and the service runs its next check.

This detail is critical when setting storage policy compliance expectations or estimating disk space.

## 4. Default RP: Where Writes and Queries Go When Policy Is Omitted

Each database can have one RP marked `DEFAULT`. When a write or query does not specify an RP, InfluxDB uses the database's default policy.

For example:

- `SELECT * FROM "temperature"` reads the measurement in the default RP.
- `SELECT * FROM "raw_7d"."temperature"` reads the `temperature` measurement in the `raw_7d` RP.
- Writing data without specifying an RP routes into the default RP.

The default RP frees clients from repeating the policy name on every request, but it also introduces an operational risk: changing the default can cause unqualified writes to start landing in a different policy.

**Changing the default does not migrate old data.** Running `ALTER RETENTION POLICY ... DEFAULT` only changes the policy chosen by default for operations that omit an RP; existing data remains in the old RP.

## 5. Shard Groups and Their Relationship to Retention

InfluxDB 1.x organizes data into shards and shard groups:

- **Shard:** a data storage unit for a set of series over a time interval.
- **Shard group:** a group of one or more shards belonging to the same database/RP and covering a time interval.
- **Shard group duration:** the length of the time interval covered by a shard group.

Each point is placed into a shard group according to its timestamp. The RP determines which policy owns the shard group and when the entire group is old enough to be dropped.

### 5.1. Default Shard Group Duration

If `SHARD DURATION` is omitted, InfluxDB determines the value based on the RP's `DURATION` at policy creation time:

| RP DURATION | Default SHARD GROUP DURATION |
|---|---:|
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

The infinite `autogen` RP defaults to a 7-day shard group duration.

`SHARD DURATION` must be a finite duration; do not use `INF` for shard group duration. The minimum accepted value is `1h`. If configured smaller than 1 hour but greater than 0, InfluxDB automatically raises it to 1 hour; if set to `0s`, the server uses the default derived from RP duration.

### 5.2. Retention Drops Whole Shard Groups

Retention enforcement only drops a shard group when **the group's entire time span** lies outside the retention window. InfluxDB does not split a shard group into a still-valid portion and an expired portion.

For example:

- RP has `DURATION 1d`.
- Shard group covers 10:00–11:00.
- 24 hours after 10:00, data at the beginning of the group may already be older than 1 day.
- However, the group is only dropped once the 11:00 end time is also older than `DURATION` and the retention service executes its next check.

Therefore, the oldest data can persist for nearly one extra shard group duration, plus the enforcement schedule delay. This is by design, not a retention bug.

### 5.3. Default Enforcement Timing

In InfluxDB 1 OSS, the retention service:

- Is enabled by default (`retention.enabled = true`).
- Checks enforcement on a default interval of `30m0s`.
- Can have its interval adjusted via `retention.check-interval`.

Configuration example:

~~~toml
[retention]
  enabled = true
  check-interval = "30m0s"
~~~

Corresponding environment variables:

~~~text
INFLUXDB_RETENTION_ENABLED=true
INFLUXDB_RETENTION_CHECK_INTERVAL=30m0s
~~~

When estimating when data truly disappears, factor in `DURATION`, shard group duration, and the check schedule. You can use `DURATION + SHARD GROUP DURATION + one check cycle` as a conservative estimate for when the oldest data disappears under normal conditions; this is not a strict SLA across all shard states or workloads.

## 6. Choosing a Shard Group Duration

Shard group duration is a trade-off between read/write performance and batch data deletion granularity.

### 6.1. Long Shard Groups

Pros:

- Fewer shard groups within the same retention window.
- Lower fixed overhead when queries must open multiple shards.
- Can improve compression and performance on high-throughput workloads.

Trade-offs:

- Expired data must wait for the entire group to age out.
- Less granular time-based data deletion and incremental backups.
- A single shard group can hold more data.

### 6.2. Short Shard Groups

Pros:

- Deletes old data in smaller batches.
- Incremental backups over smaller time windows.
- Suited to short retention periods needing tighter control over data age.

Trade-offs:

- More shard groups, increasing metadata and iterator overhead.
- May reduce compression efficiency.
- High-throughput workloads may incur extra cost managing many shards.

### 6.3. Reference Recommendations for Large Workloads

InfluxData documentation offers longer shard group duration guidelines for high-throughput workloads:

| RP DURATION | Recommended SHARD GROUP DURATION |
|---|---:|
| 1 day or less | 6 hours |
| Over 1 day to 7 days | 1 day |
| Over 7 days to 3 months | 7 days |
| Over 3 months | 30 days |
| Infinite | 52 weeks or longer |

These are tuning recommendations, not replacements for the default table or real benchmarks. Other factors to weigh:

- A shard group should be roughly twice the time range of your most frequent queries.
- Each shard group should contain over 100,000 points.
- Each series should contain over 1,000 points within a shard group.
- Historical backfill workloads must avoid creating hundreds or thousands of shards simultaneously.

### 6.4. Backfilling Historical Data

Bulk inserting old data spanning a long time range can create many shard groups simultaneously, causing write and memory overhead. InfluxData documentation recommends temporarily using a longer shard group duration during backfill; `52w` is commonly used to reduce the number of shard groups created.

After backfilling, re-evaluate the policy and shard layout for normal operational workloads. Do not leave a temporary backfill value as a permanent configuration if it does not match your retention/query patterns.

## 7. Creating Retention Policies with InfluxQL

### 7.1. Syntax

~~~sql
CREATE RETENTION POLICY <rp_name>
ON <database_name>
DURATION <duration>
REPLICATION <n>
[SHARD DURATION <duration>]
[FUTURE LIMIT <duration>]
[PAST LIMIT <duration>]
[DEFAULT];
~~~

`REPLICATION` appears in the RP management syntax. For single-node InfluxDB OSS, set `REPLICATION 1` or omit this clause; the replication factor creates no extra copies in OSS. For Enterprise, the replication factor distributes replicas across data nodes.

### 7.2. Creating a 7-Day Raw RP and Setting It as Default

~~~sql
CREATE RETENTION POLICY "raw_7d"
ON "factory"
DURATION 7d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
~~~

This command:

- Creates RP `raw_7d` in database `factory`.
- Retains data for 7 days based on timestamp age.
- Selects a 1-day shard group duration.
- Sets the RP as default for the database.

### 7.3. Creating a 52-Week Rollup RP

~~~sql
CREATE RETENTION POLICY "rollup_52w"
ON "factory"
DURATION 52w
REPLICATION 1
SHARD DURATION 30d;
~~~

This policy omits `DEFAULT`, so `raw_7d` remains the default. Aggregated data can be written explicitly to `rollup_52w` by continuous queries or clients.

### 7.4. Creating an RP While Creating the Database

You can create a database along with its default RP in one statement:

~~~sql
CREATE DATABASE "factory"
WITH
  DURATION 7d
  REPLICATION 1
  SHARD DURATION 1d
  NAME "raw_7d";
~~~

If `retention-autocreate` is enabled, keep in mind that new databases can auto-create `autogen`; when creating a database with a custom RP, verify the result with `SHOW RETENTION POLICIES`.

## 8. Inspecting RPs with SHOW RETENTION POLICIES

To view all RPs in a database:

~~~sql
SHOW RETENTION POLICIES ON "factory";
~~~

Or select the database first:

~~~sql
USE "factory";
SHOW RETENTION POLICIES;
~~~

Result columns:

| Column | Meaning |
|---|---|
| `name` | Retention policy name |
| `duration` | Retention period |
| `shardGroupDuration` | Shard group length |
| `replicaN` | Replication factor |
| `default` | `true` if this is the default RP |

Example:

~~~text
name        duration   shardGroupDuration   replicaN   default
----        --------   ------------------   --------   -------
autogen     0s         168h0m0s              1          false
raw_7d      168h       24h0m0s               1          true
rollup_52w  8736h      720h0m0s              1          false
~~~

To inspect existing shard groups, run:

~~~sql
SHOW SHARDS;
~~~

Check the database, RP, start/end times, and shard status rather than looking only at `DURATION` in metadata.

## 9. Modifying Retention Policies with ALTER

### 9.1. Syntax

~~~sql
ALTER RETENTION POLICY <rp_name>
ON <database_name>
[DURATION <duration>]
[REPLICATION <n>]
[SHARD DURATION <duration>]
[FUTURE LIMIT <duration>]
[PAST LIMIT <duration>]
[DEFAULT];
~~~

At least one attribute to modify must be specified.

Example extending raw retention from 7 days to 14 days:

~~~sql
ALTER RETENTION POLICY "raw_7d"
ON "factory"
DURATION 14d;
~~~

Example changing the default RP:

~~~sql
ALTER RETENTION POLICY "rollup_52w"
ON "factory"
DEFAULT;
~~~

Example changing both duration and shard group duration:

~~~sql
ALTER RETENTION POLICY "raw_7d"
ON "factory"
DURATION 14d
SHARD DURATION 1d;
~~~

After running `ALTER`, verify again:

~~~sql
SHOW RETENTION POLICIES ON "factory";
SHOW SHARDS;
~~~

### 9.2. Risks When Shortening DURATION

Suppose:

- The RP originally had `DURATION 30d`.
- The old shard group duration was `7d`.
- `DURATION` is then reduced to `1d`.

If InfluxDB is actively writing to an existing 7-day shard group, it cannot split that group to delete only the portion older than 1 day. The active group must still be kept until the group's entire time span falls outside the retention window. Only afterward does the server use shard groups with the shorter configuration for new intervals.

Therefore, after shortening retention, data may remain longer than expected. Before changing `DURATION`, check the current `SHARD DURATION`, open shard groups, and the oldest timestamp cutoff that needs removal.

### 9.3. Increasing DURATION

Increasing `DURATION` prevents newer shard groups from becoming eligible for deletion under the new threshold, but it cannot recover groups already dropped by retention enforcement. If data must be retained longer, make the change before it gets dropped.

## 10. FUTURE LIMIT and PAST LIMIT Are Not Retention Durations

These two attributes are often confused with `DURATION`:

- `FUTURE LIMIT`: rejects points whose timestamps exceed the future limit relative to `now()`.
- `PAST LIMIT`: rejects points whose timestamps are older than the past limit relative to `now()`.

Example:

~~~sql
CREATE RETENTION POLICY "ingest_window"
ON "factory"
DURATION 30d
REPLICATION 1
FUTURE LIMIT 6h
PAST LIMIT 7d;
~~~

In this example, data is retained per `DURATION 30d`, but writes are accepted only if timestamps fall within the ingest window from 7 days in the past to 6 hours in the future relative to current time. Points outside the window are rejected and the write request may return a partial write error.

`PAST LIMIT` does not replace retention; it restricts which data is permitted on write. `FUTURE LIMIT` does not prevent queries from reading future-dated data that already exists.

## 11. Selecting an RP When Querying and Writing Data

In InfluxQL, you can qualify a measurement with the RP name:

~~~sql
SELECT
    mean("temperature_c")
FROM "raw_7d"."temperature"
WHERE time >= now() - 1h
GROUP BY time(5m), "site", "device";
~~~

If the RP is omitted from `FROM`, InfluxDB uses the database's default RP:

~~~sql
SELECT * FROM "temperature" WHERE time >= now() - 1h;
~~~

This also means a change to the default RP can switch unqualified queries to reading a different RP. In critical dashboards and reports, specify the RP explicitly to avoid depending on a mutable default.

## 12. Designing Raw Retention and Rollup Retention

A common pattern is keeping raw data for a short window while keeping aggregated data longer:

| Tier | Resolution | RP | Example Retention |
|---|---|---|---|
| Raw | 1 second / 10 seconds | `raw_7d` | 7 days |
| Rollup | 5 minutes / 30 minutes | `rollup_52w` | 52 weeks |

Benefits:

- Raw data supports investigating recent incidents.
- Rollups reduce points stored and queried for long-term reporting.
- Retention for the two tiers can be tuned independently.

A Continuous Query (CQ) in InfluxDB 1.x can write aggregated data into another RP. Example:

~~~sql
CREATE CONTINUOUS QUERY "cq_temperature_5m"
ON "factory"
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_52w"."temperature_5m"
  FROM "raw_7d"."temperature"
  GROUP BY time(5m), "site", "device"
END;
~~~

In the `INTO` clause, qualify `"retention_policy"."measurement"` if the target is not the default RP. CQs run periodically over recent time intervals; if historical data must be backfilled, a separate procedure is required. Do not assume creating a CQ today will automatically aggregate all old data.

## 13. REPLICATION: Differences Between OSS and Enterprise

`REPLICATION` is an RP attribute:

- **InfluxDB OSS 1.x:** runs single-node; the replication factor has no effect because only one data copy exists. Use `REPLICATION 1` in OSS examples.
- **InfluxDB Enterprise 1.x:** the replication factor determines the number of independent copies across data nodes. Choose a value matching the number of data nodes and availability requirements.

The replication factor does not replace backup. Replication protects availability when some data nodes fail; it does not protect against `DROP RETENTION POLICY`, accidental database deletion, or bad logic written to all replicas.

When using Enterprise, read the documentation for your exact minor version to choose replication factor and topology; do not extrapolate cluster behavior from OSS examples.

## 14. Deleting a Retention Policy with DROP

### 14.1. Syntax

~~~sql
DROP RETENTION POLICY <rp_name> ON <database_name>;
~~~

Example:

~~~sql
DROP RETENTION POLICY "raw_7d" ON "factory";
~~~

**This command permanently deletes every measurement and all data within that RP.** It does not merely delete policy metadata or just stop writes. If the RP contains data that must be kept, back up/export or move data to another RP before dropping.

Before running:

1. Run `SHOW RETENTION POLICIES ON "factory"` to confirm the exact RP name.
2. Check if the RP is default; if so, switch default to another policy first.
3. Verify whether CQs, dashboards, clients, and write paths reference that RP.
4. Verify backups and restore capability.
5. Run `DROP` only after confirming all data in the RP can be deleted.

InfluxDB returns an empty result when `DROP` succeeds; if the RP does not exist, the server may not return an error. Therefore, run `SHOW RETENTION POLICIES` afterward to confirm state.

### 14.2. Do Not Confuse DROP RETENTION POLICY with DELETE

| Command | Scope |
|---|---|
| `DROP RETENTION POLICY` | Deletes all measurements and data inside an RP |
| `DELETE` | Deletes points by measurement/time/tag within supported scope; does not delete the RP |
| `DROP MEASUREMENT` | Deletes all data/series of a measurement |
| `DROP DATABASE` | Deletes the database along with all data, RPs, and continuous queries |

Choose the command with the narrowest scope meeting your requirement. `DROP RETENTION POLICY` is a policy-level destructive operation.

## 15. Configuring Retention Enforcement in InfluxDB OSS 1.x

Settings in `influxdb.conf`:

~~~toml
[meta]
  retention-autocreate = true

[retention]
  enabled = true
  check-interval = "30m0s"
~~~

Meaning:

| Setting | Default | Role |
|---|---:|---|
| `meta.retention-autocreate` | `true` | Auto-creates an infinite `autogen` RP and sets it as default on database creation |
| `retention.enabled` | `true` | Enables/disables retention enforcement |
| `retention.check-interval` | `30m0s` | Interval for checking RPs to evict expired data |

Environment variables:

~~~text
INFLUXDB_META_RETENTION_AUTOCREATE=true
INFLUXDB_RETENTION_ENABLED=true
INFLUXDB_RETENTION_CHECK_INTERVAL=30m0s
~~~

If `retention.enabled=false`, the RP still exists in metadata, but the service does not evict expired data. If the goal is automatic removal of expired data, ensure enforcement is enabled.

The defaults above are verified against current InfluxDB OSS v1 documentation. Check your actual configuration and `influxd config` on the installed binary before making changes.

## 16. Diagnosing When Data Has Not Been Deleted

If queries still return data older than `DURATION`, check in order:

1. **Right database/RP?** Run `SHOW RETENTION POLICIES ON "<db>"`; check whether the query qualifies another RP.
2. **Is DURATION actually finite?** `autogen` defaults to `INF`.
3. **Is retention enforcement enabled?** Check `retention.enabled`.
4. **What is the check interval?** Default is 30 minutes; the next check may not have occurred yet.
5. **What is the shard group duration?** The entire group must expire before deletion.
6. **Is data still written to an older longer shard group?** After shortening `DURATION`, the existing active group can persist until its full interval expires.
7. **Are you looking at backfilled data?** Data written with old timestamps may land in historical shard groups; inspect group status and retention checks.
8. **Is server time misconfigured?** `DURATION` is evaluated relative to the server's current time; clock skew can distort data age calculation.

Do not use `DROP SHARD` to force retention deletion. `DROP SHARD` drops shards directly and can destroy data outside the intended RP scope.

## 17. Lab: 7-Day Raw, 52-Week Rollup

### Step 1 — Create Database and RPs

~~~sql
CREATE DATABASE "factory_lab";

CREATE RETENTION POLICY "raw_7d"
ON "factory_lab"
DURATION 7d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

CREATE RETENTION POLICY "rollup_52w"
ON "factory_lab"
DURATION 52w
REPLICATION 1
SHARD DURATION 30d;
~~~

### Step 2 — Verify Metadata

~~~sql
SHOW RETENTION POLICIES ON "factory_lab";
~~~

Expected:

- `raw_7d` has 7-day duration and `default = true`.
- `rollup_52w` has 52-week duration and `default = false`.
- Both policies have the configured shard group durations.

### Step 3 — Write Raw Data and Query with Explicit RP

After writing line protocol to database `factory_lab` and RP `raw_7d`, verify:

~~~sql
SELECT *
FROM "raw_7d"."temperature"
WHERE time >= now() - 1h
LIMIT 10;
~~~

### Step 4 — Create CQ for Rollup

~~~sql
CREATE CONTINUOUS QUERY "cq_temperature_5m"
ON "factory_lab"
BEGIN
  SELECT mean("temperature_c") AS "mean_temperature_c"
  INTO "rollup_52w"."temperature_5m"
  FROM "raw_7d"."temperature"
  GROUP BY time(5m), "site", "device"
END;
~~~

### Step 5 — Verify Both Tiers

~~~sql
SHOW RETENTION POLICIES ON "factory_lab";
SHOW CONTINUOUS QUERIES;
~~~

After the CQ runs and writes rollups:

~~~sql
SELECT *
FROM "rollup_52w"."temperature_5m"
WHERE time >= now() - 1d
LIMIT 20;
~~~

### Step 6 — Analyze Expiry Without Dropping Data

- Record `DURATION` and `SHARD DURATION` for each RP.
- Observe shard group start/end times via `SHOW SHARDS`.
- Calculate when the entire shard group falls outside the retention window.
- Add enforcement delay per the check interval.
- Never shorten `DURATION` or run `DROP` in an environment with real data just to test the lesson.

## 18. Self-Assessment Questions

1. At what level do RPs exist in InfluxDB 1.x?  
   **Answer:** Database level; one database can have multiple RPs.

2. Does `DURATION 7d` delete each point at the exact moment it reaches 7 days?  
   **Answer:** No. Retention enforcement drops entire shard groups once the group's full time span has expired.

3. Why can `autogen` cause a database to retain data indefinitely?  
   **Answer:** `autogen` is auto-created with `DURATION INF` and serves as the database's default policy if unchanged.

4. What does `SHARD DURATION` affect?  
   **Answer:** Defines the time span of each shard group; affects performance, group count, and batch deletion granularity.

5. What is the default retention check interval in OSS v1?  
   **Answer:** 30 minutes (`30m0s`).

6. What does `REPLICATION 1` mean in OSS?  
   **Answer:** OSS runs on a single node so replication factor creates no extra copies; `1` is set to match OSS syntax examples.

7. Does changing the default RP move old data to the new RP?  
   **Answer:** No. It only changes which policy is used for operations that omit an RP.

8. Does `PAST LIMIT 7d` mean retaining data for 7 days?  
   **Answer:** No. It rejects writes with timestamps older than the 7-day limit; `DURATION` determines retention length.

9. Does `DROP RETENTION POLICY` delete data?  
   **Answer:** Yes. It permanently deletes all measurements and data inside the RP.

10. Why does data older than one day remain after shortening `DURATION` to 1 day?  
    **Answer:** An existing shard group may be longer than one day and is dropped only after its full interval expires and the retention service runs its check.

## 19. Operational Checklist

- [ ] Inspected all RPs with `SHOW RETENTION POLICIES`.
- [ ] Prevented infinite `autogen` from remaining default unintentionally.
- [ ] Selected `DURATION` per business/compliance requirements.
- [ ] Selected `SHARD DURATION` matching retention and query ranges.
- [ ] Understood that retention drops shard groups, not individual points.
- [ ] Checked that retention enforcement is enabled and verified check interval.
- [ ] Distinguished default RP from explicitly qualified RPs in queries/writes.
- [ ] Understood `PAST LIMIT`/`FUTURE LIMIT` are write acceptance limits.
- [ ] Determined replication factor according to OSS vs. Enterprise.
- [ ] Checked CQs and consumers depending on an RP before modifying it.
- [ ] Established a backup/restore plan before destructive operations.
- [ ] Verified actual shard groups with `SHOW SHARDS`.
- [ ] Never used `DROP SHARD` as a substitute for retention enforcement.

## 20. Official References

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
2. [InfluxDB 1 OSS — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
3. [InfluxDB 1 OSS — Configure InfluxDB and retention settings](https://docs.influxdata.com/influxdb/v1/administration/config/).
4. [InfluxDB 1 OSS — Glossary: retention policy, duration and replication factor](https://docs.influxdata.com/influxdb/v1/concepts/glossary/).
5. [InfluxDB 1 OSS — Frequently asked questions about retention enforcement](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
6. [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/).
7. [InfluxDB Enterprise 1 — Retention policy management](https://docs.influxdata.com/enterprise_influxdb/v1/query_language/manage-database/).
8. [InfluxDB 1 OSS — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/).

**Key takeaway:** In InfluxDB 1.x, RPs belong to a database and determine data retention time; shard group duration determines batch deletion granularity. `DURATION` is not an exact deletion timestamp, because the retention service only drops whole shard groups after the entire group expires. Always inspect the default RP, shard duration, enforcement interval, and data scope before modifying or dropping a policy.
