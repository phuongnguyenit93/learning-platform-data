# Bucket Retention in InfluxDB 2.x

> **Chapter:** Retention and Deletion  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Configuring and operating bucket-level data retention in InfluxDB OSS 2.x. This lesson explains retention period, shard group duration, retention enforcement cycles, creating/updating/inspecting buckets via CLI and HTTP API, and scenarios where data is not deleted immediately after expiration.

## 1. What Problem Does Bucket Retention Solve?

Metrics, sensor readings, and events are often written continuously. Over time, data grows in both storage footprint and query cost. Not all data needs to be kept for the same duration:

- CPU, RAM, and network metrics may only need detailed data for 14–30 days.
- Environmental sensor data may need to be kept for several months for seasonal analysis.
- Business or audit events may have longer retention requirements under separate policies.
- Data aggregated hourly or daily can be much smaller and kept longer than raw samples.

In InfluxDB OSS 2.x, the **bucket retention period** defines how long a bucket retains data. When a point's timestamp is older than the bucket's cutoff, the data becomes eligible for removal by the retention enforcement service. Operators do not need to run a daily manual delete query to maintain standard expiration policies.

However, retention is not a per-point countdown timer, nor does it delete individual points at the exact second they expire. InfluxDB OSS 2.x organizes data on disk into shard groups. The retention enforcement service drops an entire shard group once the group's full time range falls outside the retention window.

This lesson focuses on **InfluxDB OSS 2.x**. InfluxDB 1.x uses retention policies attached to databases; InfluxDB 2.x uses buckets with their own retention periods. InfluxQL compatibility/DBRP mapping in some 2.x releases does not turn buckets into 1.x retention policies administratively: actual retention duration is still configured on the bucket.

After this lesson, learners can:

- Explain bucket retention and how the cutoff is calculated from timestamps.
- Distinguish retention period from shard group duration.
- Choose retention periods based on analytical goals and storage cost.
- Create buckets with finite or infinite retention.
- Update retention periods using the CLI or HTTP API.
- Inspect current retention and shard group duration.
- Predict why data past the cutoff may still be queryable.
- Understand shard-group deletion boundaries and cold shard requirements.
- Design raw buckets and downsampled buckets with different retention periods.
- Diagnose slow retention enforcement or misconfigurations.

## 2. Bucket Model and Retention Period

### 2.1. Buckets Are the Storage and Policy Boundary

In InfluxDB 2.x, a bucket is a named storage location belonging to an organization. A bucket holds time-series data and has a configurable retention period.

Retention is set at the bucket level, not separately per:
- Measurement.
- Field.
- Tag.
- Specific device.
- Dashboard or Flux task.

If CPU data needs to be kept for 30 days while audit data needs to be kept for one year, design two buckets with separate policies instead of expecting one bucket to apply two different retention periods per measurement.

Example:

| Bucket | Data | Suggested Retention |
| --- | --- | --- |
| `infra-raw` | CPU, RAM, disk, network samples | 30 days |
| `sensor-raw` | Detailed sensor samples | 90 days |
| `sensor-hourly` | Hourly mean/min/max | 2 years |
| `api-events` | Operational events | Per product requirements |
| `audit-events` | Audit events | Per compliance policy |

Durations in the table are design examples only. Actual periods must derive from query needs, capacity, cost, business requirements, and organizational retention regulations.

### 2.2. Retention Period Is Measured Backward from Now

Suppose a bucket has `30d` retention. At the current time $T$, the logical cutoff is:

\[
cutoff = T - 30\text{ days}
\]

Points with timestamps older than the cutoff are eligible to expire. Points newer than the cutoff remain within the retention window.

Retention is based on the **point's timestamp**, not on when the client sent the request or when the server received the data. Therefore, a backfill batch written today carrying timestamps from six months ago may already be outside the retention window the moment it is written.

This is critical when importing historical data: a fresh ingest time does not make old timestamps new data.

### 2.3. Finite, Minimum, and Infinite Values

In InfluxDB OSS 2.x:

- The shortest finite retention period is **1 hour**.
- `0` denotes **infinite retention** (keep indefinitely).
- Supported duration units include `ns`, `us`/`µs`, `ms`, `s`, `m`, `h`, `d`, and `w`.

Example:

| Setting | Meaning |
| --- | --- |
| `1h` | Shortest finite retention |
| `7d` | Retain data for 7 days |
| `30d` | Retain data for 30 days |
| `52w` | Retain approximately 52 weeks |
| `0s` | Does not auto-expire by bucket retention |

Infinite retention does not mean data is permanently protected against every failure or deletion operation. It only means retention enforcement does not delete data based on point age. Backups, disaster recovery, access controls, and delete operations remain separate concerns.

## 3. Retention Period and Shard Group Duration

### 3.1. Shard Groups Are Time Units on Disk

InfluxDB OSS 2.x organizes data on disk into shards. A shard group belongs to a bucket and covers a defined time interval. In OSS, a shard group typically contains one shard; the shard stores that time interval's time-series data in TSM files.

Example of a bucket with 4-day retention and a 1-day shard group duration:

~~~text
Older time                                        Present
     |--------------|--------------|--------------|--------------|
     |  Shard group |  Shard group |  Shard group |  Shard group |
     |      1       |      2       |      3       |      4       |
     |--------------|--------------|--------------|--------------|
             Each shard group covers 1 day
             Retention window covers the latest 4 days
~~~

Retention period answers: **how long does the bucket retain data?**

Shard group duration answers: **how long a time span does each shard group cover?**

The two values are related but not identical.

### 3.2. Default Duration Selected by Retention

InfluxDB OSS 2.x automatically selects a shard group duration based on the bucket's retention period. Default table in OSS 2.x documentation:

| Bucket retention period | Default shard group duration |
| --- | --- |
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

Custom shard group durations are supported only in InfluxDB OSS. Any custom value must be shorter than the bucket retention period.

For example, a bucket with `30d` retention can specify a `1d` shard group duration:

~~~bash
influx bucket create \
  --name infra-raw \
  --retention 30d \
  --shard-group-duration 1d
~~~

Do not set shard group duration equal to or greater than the retention period. Unless there is a specific operational reason, let InfluxDB select the default duration.

### 3.3. Why Does Shard Group Duration Affect Deletion Timing?

Retention enforcement does not delete individual points. It drops a shard group only once the group's entire time range has passed the cutoff.

For example:
- Retention period: `3d`.
- Shard group duration: `1d`.
- A shard group contains points with timestamps from 3 to 4 days prior to now.

The earliest point in the group may already be older than 3 days, but the group still covers a portion of time that has not fully crossed the cutoff. InfluxDB must wait for the entire group to expire before dropping the group.

InfluxDB OSS 2.x documentation notes that points can persist for a duration between the retention period and the retention period plus the shard group duration. The next enforcement cycle also governs when the deletion task executes.

Therefore, longer shard group durations produce coarser deletion boundaries. Never treat `30d` retention as a guarantee that every point vanishes at the exact 30-day mark.

## 4. How the Retention Enforcement Service Deletes Data

### 4.1. Default Check Interval

InfluxDB OSS 2.x runs a retention enforcement service to find expired shard groups. The default interval is **30 minutes**.

The check interval can be configured via:

~~~toml
[storage]
  retention-check-interval = "30m"
~~~

The configuration option name is `storage-retention-check-interval`. The default `30m` does not mean data is deleted every 30 minutes from the moment a point expires; the service runs periodically and must also respect shard group boundaries.

### 4.2. Dropping Whole Shard Groups, Not Individual Points

Logical flow:

~~~mermaid
flowchart TD
    A["Bucket with retention period"] --> B["Calculate cutoff from current time"]
    B --> C["Retention service checks shard groups"]
    C --> D{"Entire group time range older than cutoff?"}
    D -->|No| E["Keep shard group"]
    D -->|Yes| F{"Is shard cold?"}
    F -->|No| E
    F -->|Yes| G["Delete shard group and associated shard/TSM files"]
    G --> H["Data no longer queryable"]
~~~

Key conditions:
- The shard group's entire time interval must lie outside the retention window.
- The shard must be in a cold state (no longer receiving active writes).
- The retention enforcement service must reach its corresponding check run.

When a group is dropped, associated shards and TSM files are removed. Because this is a group-level operation, data can persist longer than the logical cutoff.

### 4.3. Data Remains Queryable Until Deleted

Points with timestamps older than the retention cutoff can still appear in query results if the shard group containing them has not yet been dropped by the retention service.

This does not mean retention is disabled. It is a consequence of shard-group deletion and the enforcement cycle.

For example, in a bucket with `3d` retention and a `1d` shard group duration:
- A point that just crossed the 3-day mark may still be queryable.
- Once the entire shard group crosses the cutoff and the shard is cold, the group becomes eligible for deletion.
- After the corresponding enforcement run, data in that group is no longer queryable.

If a contract requires data to become inaccessible after a precise timestamp, do not rely solely on bucket retention as a per-point deletion timer. Design appropriate buffers and verification workflows to meet that requirement.

### 4.4. Historical Data Backfill Case

InfluxDB OSS 2.x only deletes cold shards. When backfilling points whose timestamps already fall outside the retention period, data may be written to a historical shard, turning that shard hot during the write.

That backfilled data is deleted only after:
1. The shard returns to the cold state.
2. The retention enforcement service checks and drops the expired shard group.

Thus, ingesting old data does not ensure immediate removal after the write completes. Account for backfill schedules, shard state, and the retention service when planning historical data imports.

## 5. Creating a Bucket with Retention via CLI

### 5.1. Basic Syntax

Use the `influx bucket create` command:

~~~bash
influx bucket create \
  --name infra-raw \
  --retention 30d
~~~

This example creates bucket `infra-raw` retaining data for 30 days. The command assumes the CLI already has host, organization, and token configured; otherwise, pass `--host`, `--org` or `--org-id`, and `--token`.

### 5.2. Creating an Infinite-Retention Bucket

~~~bash
influx bucket create \
  --name audit-archive \
  --retention 0s
~~~

`0s` denotes infinite retention. Use it only with a clear rationale and an established capacity/backup plan; the bucket will not automatically free data by age.

### 5.3. Creating a Bucket with Finite Retention and Custom Shard Group

~~~bash
influx bucket create \
  --name sensor-raw \
  --retention 90d \
  --shard-group-duration 1d
~~~

`--shard-group-duration` applies only to OSS. The duration must be shorter than the retention period. For a `90d` bucket, `1d` is a valid choice; weigh workload, data volume, and desired deletion granularity.

### 5.4. Do Not Rely on Defaults

OSS 2.x CLI docs list the default `--retention` as `0` (infinite). The Buckets API docs describe the default `everySeconds` as 2,592,000 seconds (30 days). Because bucket creation paths can differ, specify retention explicitly in automation, deployment scripts, and API requests.

This prevents a bucket from accidentally retaining indefinitely or keeping only 30 days because a client omitted the retention property.

## 6. Creating a Bucket via HTTP API

InfluxDB OSS 2.x provides the bucket creation endpoint:

~~~http
POST /api/v2/buckets
Authorization: Token <API_TOKEN>
Content-Type: application/json
~~~

Example body creating a 30-day retention bucket:

~~~json
{
  "orgID": "<ORG_ID>",
  "name": "infra-raw",
  "description": "Raw infrastructure metrics",
  "retentionRules": [
    {
      "type": "expire",
      "everySeconds": 2592000
    }
  ]
}
~~~

Where:
- `orgID` is the organization owning the bucket.
- `name` is the bucket name.
- `retentionRules` is the list of retention rules.
- `type: "expire"` indicates an expiration rule.
- `everySeconds` is the retention duration in seconds; `2592000` equals 30 days.
- `everySeconds: 0` denotes infinite retention.

The minimum finite retention period is 3,600 seconds (1 hour). Do not send values below the minimum.

When using the API, explicitly include `retentionRules` instead of relying on defaults. The API token must have bucket management permissions appropriate for creation.

## 7. Updating the Retention Period

### 7.1. Updating via CLI

First retrieve the bucket ID:

~~~bash
influx bucket list
~~~

Then update retention:

~~~bash
influx bucket update \
  --id <BUCKET_ID> \
  --retention 7d
~~~

Set to infinite:

~~~bash
influx bucket update \
  --id <BUCKET_ID> \
  --retention 0s
~~~

The update command requires the bucket ID. Do not confuse the ID with the bucket name.

### 7.2. Updating in the UI

In the InfluxDB OSS 2.x UI:

1. Open **Data (Load Data) > Buckets**.
2. Select **Settings** on the bucket to modify.
3. Adjust the bucket retention period.
4. Select **Save Changes**.

Navigation labels may vary slightly across UI versions, but the workflow remains opening bucket settings and editing retention.

### 7.3. Updating via API

Use the bucket update endpoint by ID:

~~~http
PATCH /api/v2/buckets/<BUCKET_ID>
Authorization: Token <API_TOKEN>
Content-Type: application/json
~~~

Retention update body:

~~~json
{
  "retentionRules": [
    {
      "type": "expire",
      "everySeconds": 604800
    }
  ]
}
~~~

`604800` seconds equals 7 days. When updating, pass the exact bucket ID and verify the bucket belongs to the intended organization. Before reducing retention, evaluate impacts on dashboards, Flux tasks, applications, and historical queries.

### 7.4. Changing Retention Does Not Immediately Delete History

When reducing retention from 90 days to 7 days:
- The new logical cutoff is calculated at 7 days.
- Existing shard groups may not yet have their entire time range outside the cutoff.
- The retention service runs periodically, every 30 minutes by default.
- Shards still hot from backfills may not be deleted until they return to cold.

Thus, a successful configuration update does not mean disk usage drops immediately. Never delete TSM files manually to force the process.

When increasing retention, data already deleted by the retention service does not reappear. Increasing the duration affects only data that still exists and data written afterward.

## 8. Inspecting Retention and Shard Group Duration

### 8.1. Using the CLI to View Buckets

~~~bash
influx bucket list
~~~

Verify:
- Bucket name and bucket ID.
- Organization.
- Retention period.
- Shard group duration.
- Whether the bucket matches the intended environment and purpose.

In operational scripts, JSON output can be used for automated checks:

~~~bash
influx bucket list --json
~~~

Do not check only the bucket name. Two buckets with similar names may belong to different organizations or have different retention periods.

### 8.2. Checking Data with Flux

The query below only checks data from the last 7 days:

~~~flux
from(bucket: "infra-raw")
    |> range(start: -7d)
    |> limit(n: 20)
~~~

Query range and bucket retention are two distinct boundaries:
- Retention determines whether old data is still kept in the bucket.
- `range()` determines which time span the current query reads.

A query with `range(start: -7d)` neither configures retention nor deletes older data.

### 8.3. Checking After Shortening Retention

After changing retention:
1. Confirm the bucket shows the new retention via `influx bucket list`.
2. Note the active shard group duration.
3. Calculate the cutoff from current time.
4. Wait for the retention enforcement cycle and shard group conditions.
5. Re-run a query covering older time ranges to check whether data remains accessible.
6. Inspect logs/metrics and disk usage if verifying physical progress.

A query returning no old data could be due to an incorrect query range, filter, organization, or bucket; verify the bucket configuration before concluding retention has deleted it.

## 9. Designing Retention for Raw Data and Downsampled Data

### 9.1. Separating Data by Storage Goal

A common design:

~~~text
Telegraf / application writers
            |
            v
      infra-raw (30d)
            |
            | Flux task: hourly aggregate
            v
      infra-hourly (2y)
            |
            v
      Dashboards / reports
~~~

The raw bucket holds detailed samples for a short duration. A Flux task aggregates data hourly and writes it into a bucket with a longer retention period.

Example:
- `infra-raw`: retain 30 days.
- `infra-hourly`: retain 2 years.
- `infra-daily`: retain 5 years if long-term reporting requires it.

Numbers are illustrative. Before shortening raw bucket retention, verify that downsampling tasks run reliably, miss no intervals, and write aggregated data to the target bucket.

### 9.2. Downsampling Must Complete Before Raw Data Expires

If an aggregation task runs only once per day while raw retention is too short, the task may fail to process data before the shard group is dropped.

Design must account for:
- Task schedule.
- Ingest latency.
- Backfill/retry window.
- Lookback window the task reads to catch late data.
- Shard group duration and enforcement timing.
- Capacity of both raw and rollup buckets.

Leave a buffer between when the task needs to read raw data and when raw data can be deleted. Never set raw retention tight against the task schedule.

### 9.3. Do Not Share One Bucket for Data with Different Lifecycles

If raw metrics, hourly aggregates, and audit events share one bucket, they are forced onto the same retention period. This can:
- Retain raw data too long, inflating storage.
- Delete aggregates too early, losing analytical history.
- Fail to meet separate audit data retention periods.

Separating buckets by data lifecycle keeps policy configuration and verification clear. Balance bucket count, access permissions, and ingest workflows to avoid unnecessary administrative fragmentation.

## 10. Retention, Delete API, and Backup Are Three Different Things

### 10.1. Automatic Retention by Point Age

Bucket retention applies an automatic rule based on timestamp. InfluxDB OSS 2.x checks shard groups and deletes expired groups per the conditions described above.

This fits standard lifecycle policies: keeping 7 days, 30 days, 90 days, or indefinitely.

### 10.2. Delete API Serves Selective Deletion

The Delete API is a separate mechanism to remove data by time range and predicate within a bucket. It fits intentional conditional deletion, such as a specific measurement or tag set, subject to API predicate capabilities.

The Delete API does not replace bucket retention:
- Retention is an automatic expiration policy.
- Delete API is an on-demand deletion operation.
- Both require permission controls and scope verification before execution.

Never send broad predicates or incorrect time ranges when deleting production data. Verify the bucket, `start`/`stop`, and conditions prior to execution.

### 10.3. Retention Is Not Backup

Retention deletes old data per policy; backup protects the ability to recover data after an incident. A bucket with infinite retention can still lose data to disk failure, accidental deletion, operational error, or disaster.

Distinguish clearly:
- Retention: how long data is allowed to remain in an active bucket.
- Backup: a recoverable copy.
- Restore: the procedure to bring data back.
- Delete: removing data on demand.
- Downsampling: transforming detailed data into aggregated data.

Never treat infinite retention as a substitute for backup.

## 11. Impact of Retention on Capacity and Performance

### 11.1. Rough Capacity Estimation

An initial estimate:

\[
Storage \approx write\ rate \times retention\ duration \times average\ size/point
\]

Assumed example:
- 2,000 points/second.
- Average 100 bytes/point per the estimation model.
- 30-day retention.

Point count:

\[
2000 \times 86400 \times 30 = 5,184,000,000
\]

Assumed raw volume:

\[
5,184,000,000 \times 100 = 518,400,000,000\text{ bytes}
\]

This equals roughly 518.4 GB in decimal units, before accounting for compression, index, WAL, compaction, metadata, replication, or filesystem overhead.

This is only an estimate. TSM compression depends on tag cardinality, field types, timestamp spacing, shard count, and data patterns. Measure on real workloads before sizing disk capacity.

### 11.2. Long Retention Increases More Than Storage

Keeping old data longer can increase:
- TSM file volume.
- Backup and restore duration.
- Compaction work.
- Storage and governance costs.
- Scope of data requiring protection.

Conversely, overly short retention can destroy data needed for incident investigation, seasonal comparisons, or trend reports.

### 11.3. Choosing Retention by Questions to Answer

| Question | Data to Retain |
| --- | --- |
| Investigate API errors this week | Raw latency and request metrics for several weeks |
| Compare monthly performance | Hourly/daily aggregates for many months |
| Analyze sensor seasonality | Long-term aggregates plus enough raw data for validation |
| Inspect recent incidents | Raw points at high resolution |
| Policy-mandated audit | Separate bucket with approved duration |

Do not choose retention solely from current disk capacity. Identify who uses the data, what resolution they need, and how far back they must query history.

## 12. Troubleshooting Retention

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Expired data still queryable | Retention service hasn't run yet; shard group not fully past cutoff | Check retention period, shard group duration, and enforcement interval |
| Reduced retention but disk hasn't shrunk | Old shard group partly inside retention window or shard still hot | Check group time range, backfills, and shard state |
| Bucket keeps data indefinitely | Retention is set to `0` | Check `influx bucket list` and API configuration |
| New bucket has unexpected retention | CLI/API use different defaults or script omitted retention | Explicitly pass `--retention`/`everySeconds` |
| Update command fails | Wrong bucket ID, organization, or token permission | Verify ID, organization, and permissions |
| Retention shorter than 1 hour rejected | Below OSS 2.x minimum | Choose at least `1h` |
| Invalid shard group duration | Custom duration equal to or greater than retention | Choose duration shorter than retention |
| Old backfill remains on disk | Shard is hot or hasn't passed retention check | Wait for shard to turn cold and enforcement |
| Raw data lost before downsampling | Retention too short relative to task/backfill schedule | Increase raw retention and verify tasks |
| Query finds no old data | Could be wrong filter/range/bucket, not necessarily deleted | Check query and bucket before concluding |

### 12.1. Step-by-Step Investigation Procedure

1. Confirm version with `influxd version`.
2. List buckets with `influx bucket list`.
3. Check retention period and shard group duration.
4. Calculate cutoff from current time.
5. Identify the shard group containing the points under inspection.
6. Check the `storage-retention-check-interval` setting.
7. Check whether the shard is still receiving backfills/writes.
8. Re-query the exact bucket and time range.
9. Inspect logs, disk usage, and compaction progress as needed.
10. Document findings before changing retention or running deletes.

Never manually delete TSM files or shard directories to force retention to run faster. Direct manipulation of storage files can corrupt metadata and database consistency.

## 13. Practice Exercises with Answers

**Exercise 1 — Create a 30-day bucket.** Write a CLI command to create bucket `infra-raw` with 30-day retention.

**Answer:**

~~~bash
influx bucket create --name infra-raw --retention 30d
~~~

**Exercise 2 — Infinite retention.** Which value indicates that a bucket retains data indefinitely?

**Answer:** `0` or duration `0s` in the CLI; the API uses `everySeconds: 0`.

**Exercise 3 — Minimum retention.** Can a finite retention of 15 minutes be set?

**Answer:** No. InfluxDB OSS 2.x requires a finite retention period of at least one hour.

**Exercise 4 — Shard group selection.** What is the default shard group duration for a 30-day retention bucket?

**Answer:** 1 day, because retention falls between 2 days and 6 months.

**Exercise 5 — Deletion timing.** Retention is 3 days, shard group duration is 1 day. Will a point that just crossed 3 days old definitely be deleted immediately?

**Answer:** No. InfluxDB drops a shard group only once the group's entire time range has passed the cutoff and the shard is cold; the retention service also runs periodically.

**Exercise 6 — Reducing retention.** You just reduced a bucket from 90 days to 7 days, yet 20-day-old data is still queryable. Did the configuration fail?

**Answer:** Cannot conclude that yet. Check shard group duration, next enforcement time, and whether the shard is still hot from writes/backfills.

**Exercise 7 — API duration.** How many seconds correspond to 7 days in `everySeconds`?

**Answer:** 7 × 24 × 60 × 60 = 604,800 seconds.

**Exercise 8 — Historical backfill.** Why can backfilled data with timestamps older than retention still exist after being written?

**Answer:** The historical shard being written to is hot; the retention service only deletes cold shards once the shard returns to cold and the shard group qualifies.

**Exercise 9 — Raw and rollup.** Raw samples need 30 days, hourly aggregates need 2 years. How should this be designed?

**Answer:** Use two buckets with separate retention periods; a downsampling task writes hourly aggregates to the second bucket before raw data expires.

**Exercise 10 — Retention or backup.** Can a bucket with `0s` be considered backed up?

**Answer:** No. `0s` only disables automatic expiration by point age; backup and restore are independent processes.

## 14. Bucket Retention Operational Checklist

| Item | Verification Question | Pass Criterion |
| --- | --- | --- |
| Bucket | Right organization and bucket? | Not applied to wrong environment |
| Retention | Finite or infinite? | Duration explicitly documented |
| Minimum | Is finite retention at least 1 hour? | Valid value |
| Timestamp | Do producers send historical timestamps? | Backfills accounted for in retention |
| Shard group | Does duration suit retention? | Duration shorter than retention |
| Enforcement | Is check interval suitable? | `storage-retention-check-interval` known |
| Cold shard | Any backfills or writes to old shards? | No expectation of instant deletion |
| Downsampling | Did rollups run before raw expired? | No loss of required history |
| Query | Do dashboards need data older than retention? | No unexpected data truncation |
| API/CLI | Was retention explicitly set? | Not relying on defaults |
| Verification | Checked via `influx bucket list`? | Retention and shard duration accurate |
| Backup | Independent backup/restore procedure in place? | Recoverable after incidents |
| Audit | Who changed retention and when? | Logs/change record retained |

## 15. Version Scope and Things Not to Confuse

This lesson describes **InfluxDB OSS 2.x**:

- Retention is configured at the bucket level.
- Minimum finite retention is one hour; `0` is infinite retention.
- Default retention enforcement runs every 30 minutes.
- OSS drops shard groups once the group's entire time range passes the cutoff; it does not delete individual points at exact expiration times.
- OSS only deletes cold shards.
- Default shard group duration depends on bucket retention period; custom duration is supported only in OSS and must be shorter than retention.

Distinguishing across other generations:

| Product | Retention Mechanism |
| --- | --- |
| InfluxDB OSS 1.x | Retention policy attached to database; shard group duration depends on RP duration |
| InfluxDB OSS 2.x | Bucket has its own retention period; retention enforcement drops shard groups |
| InfluxDB Cloud (TSM) | Also has bucket retention, but enforcement/tombstone and compaction workflows differ from OSS; the OSS 30-minute cycle does not apply verbatim |
| InfluxDB 3 Core | Storage and management architecture differs from TSM 2.x; OSS 2.x bucket retention settings do not apply |

In InfluxDB 2.10, the InfluxQL compatibility API can map databases/retention policies to buckets via DBRP mapping. That mapping serves query/write compatibility; actual retention still belongs to the bucket.

## 16. Official Reference Documentation

1. [InfluxDB OSS 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention, retention enforcement, shard groups, and deletion timing.
2. [InfluxDB OSS 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard group duration, cold shards, and shard deletion.
3. [InfluxDB OSS 2.x — Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — creating buckets and retention periods.
4. [InfluxDB OSS 2.x — influx bucket create](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/bucket/create/) — CLI flags, defaults, and valid durations.
5. [InfluxDB OSS 2.x — Update a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/update-bucket/) — updating retention via UI/CLI.
6. [InfluxDB OSS 2.x — Buckets API](https://docs.influxdata.com/influxdb/v2/api/buckets/) — `retentionRules`, `everySeconds`, and `shardGroupDurationSeconds`.
7. [InfluxDB OSS 2.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v2/reference/faq/) — default shard group durations and why data is not deleted right after changing retention.

> **Operational rule:** bucket retention determines what data age may be kept; shard group duration determines deletion granularity; retention enforcement runs periodically and drops expired shard groups only when shards are cold. Set retention explicitly, verify via CLI/API, reserve buffers for downsampling/backfills, and maintain independent backups.
