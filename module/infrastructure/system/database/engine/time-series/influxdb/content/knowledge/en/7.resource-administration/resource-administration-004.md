# Configuring Data Retention Periods According to Product Capabilities

> **Chapter:** Resource Administration. **Scope:** managing time-series data in InfluxDB for metrics, sensors, and events. This lesson focuses on **retention**: how long data remains queryable, when it expires, and how to configure it for the **specific generation/product**. Examples cover InfluxDB OSS **1.x**, **2.x**, **3 Core**, **3 Enterprise**, and selected Cloud services; each family has distinct CLIs/APIs, resource types, and limits.

An operations team needs to keep detailed CPU metrics for 7 days, 5-minute statistics for 180 days, and audit events for 1 year. Setting a single retention across all data usually causes one of two failures: **deleting data too early**, making incident investigation impossible, or **retaining too much**, driving up storage and cost. Before running configuration commands, you must know **which InfluxDB product you are running** and whether retention attaches to a **retention policy, bucket, database, or table**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what retention is and distinguish **queryable lifetime** from **physical deletion from storage**.
2. Identify where retention is configured: **retention policy (1.x)**, **bucket (OSS 2.x/Cloud TSM/Cloud Serverless)**, **database (3 Core/Cloud Dedicated/Clustered)**, or **database and table (3 Enterprise)**.
3. Recognize a critical trap: **`0`/`0d` does not mean the same thing across products**; choose the right syntax for infinite retention.
4. Practice creating, inspecting, and updating retention via **1.x InfluxQL**, **2.x `influx` CLI**, and **3.x `influxdb3` CLI**, distinguishing updatability after creation.
5. Design **raw → downsampled** retention schedules for sensors/metrics and account for late-arriving data, timestamp precision, cardinality, and alerting needs.
6. Plan retention changes with **impact verification**, avoiding the misconception that increasing retention restores already-deleted data.
7. Use checklists and targeted query tests to validate configurations instead of trusting UI confirmation alone.

## 2. What Does Retention Actually Mean?

**Retention period** is how long a system allows data with older timestamps to be retained and queried, typically measured relative to the **current clock**. A point with timestamp `t` and retention `R` is considered expired when `t` precedes the current time minus `R`, with exact enforcement depending on the product.

```text
                     timeline (UTC)
        expired data                     non-expired data
----- x ----- x ----- x ----- | ----- x ----- x ----- now()
                          now() - R
                     ^ retention boundary
```

Three concepts must not be conflated:

- **Event time / point timestamp:** when the measurement or event occurred; most queries and retention policies evaluate this timestamp.
- **Collection/write time:** when the agent read or the DB received the point; this can lag event time due to queues or network outages.
- **Deletion time:** when the engine actually cleans up expired shard groups, tombstones, or Parquet files; it does not coincide with the instant a point crosses the retention boundary.

**Example:** A sensor is offline for 10 days and then replays a point whose event timestamp is 10 days old into a store with a 7-day retention. Even though the request is sent **today**, the record is already past retention by its original timestamp. Depending on product and API, the point may be rejected, hidden from queries, or cleaned up afterward; never treat an HTTP success code as proof that a point will remain queryable long-term.

> **Remember:** retention is **not a backup**, not an immutable legal archive, and does not replace secret management, access control, backup/restore, audit logging, or external archival storage.

### 2.1 Logical Boundary vs. Physical Deletion Across Engines

| Product | When Retention Is Exceeded | Primary Cleanup Mechanism | Key Takeaway |
|---|---|---|---|
| **InfluxDB OSS 1.x / OSS 2.x (TSM)** | Eligible shard groups are deleted when retention enforcement runs | Drops **shard groups**, not individual points per second | In OSS 2.x, expired points **may still be queryable** until their shard group is dropped |
| **InfluxDB Cloud (TSM)** | Expired points are marked with **tombstones** and excluded from queries | Physical cleanup during subsequent compaction | Do not inspect remaining disk files to judge queryability |
| **InfluxDB 3 Core / Enterprise** | Retention is **enforced at query time**; expired points do not appear | Removes/rewrites Parquet files per enforcement/compaction schedule | Data may remain in storage briefly while no longer queryable |
| **Cloud Serverless / Dedicated / Clustered** | Expired data is **filtered out of queries** | Background Parquet/storage cleanup per service policy | Do not assume identical physical deletion lag across services |

This explains why you should not verify retention by "waiting exactly 7 days and checking if files remain." Verify **administrative configuration** and **query behavior**; disk byte reclamation follows a separate schedule and is not a per-second deletion SLA.

### 2.2 Do Not Confuse Query Range with Retention

OSS 2.x Flux example:

```flux
from(bucket: "sensor_raw_7d")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
```

`range(start: -1h)` only limits the **time window searched by this query**. It does not turn the bucket's retention into 1 hour. Conversely, expanding `range(start: -90d)` will not recover points already purged from a 7-day bucket.

## 3. Product Selection Matrix: Where Retention Lives and How Infinite Works

| Product | Retention Attachment Level | Infinite Retention Syntax | Updatable After Creation? | Typical Admin Mechanism |
|---|---|---|---|---|
| **InfluxDB OSS 1.x** | **Retention policy (RP)** within a database | `DURATION INF` in InfluxQL | **Yes**, `ALTER RETENTION POLICY` | InfluxQL `CREATE/ALTER RETENTION POLICY` |
| **InfluxDB OSS 2.x** | **Bucket** within an organization | `--retention 0` (or `0s`) | **Yes**, update bucket by **bucket ID** | `influx bucket create/list/update`, UI, v2 API |
| **InfluxDB Cloud (TSM)** | **Bucket** | "Never" / infinite retention if plan supports it | Yes, per capability/plan | UI, `influx` CLI / bucket API |
| **InfluxDB Cloud Serverless** | **Bucket** | `--retention 0d` = infinite per **Serverless** docs | **Yes**, update bucket | `influx bucket create/update`, UI/bucket API |
| **InfluxDB 3 Core** | **Database** | **`--retention-period none`** | **No**; retention is fixed when the database is created | `influxdb3 create database` or v3 API |
| **InfluxDB 3 Enterprise** | **Database**, optionally **overridden per table** | **`none`** | **Database: yes**; table: check deployed version and supported API | `influxdb3 create/update database`, `create table` |
| **InfluxDB Cloud Dedicated / Clustered** | **Database** | `0d` = infinite per **`influxctl` for these services** | **Yes**, via UI/management API/`influxctl` | `influxctl database ...`, Admin UI |
| **InfluxDB 3 Cloud** | **Database**; table capability depends on plan | "Retain Forever" in Admin UI; CLI/API per product | **Yes** for databases per service docs | InfluxDB 3 Cloud Admin UI / `influxdb3` |

**Most Dangerous Data-Loss Trap:**

- `0` or `0d` in **OSS 2.x / Cloud Serverless / Cloud Dedicated** means infinite retention in their **respective CLIs**.
- `0d` in **InfluxDB 3 Core / 3 Enterprise** means a **0-day** retention period, causing eligible data to expire **immediately at query time**; for infinite retention you must use **`none`**.
- For **InfluxDB 1.x**, explicit and readable InfluxQL uses **`DURATION INF`**—do not inject 3.x `none` syntax into InfluxQL commands.
- For **Cloud** services, sharing the "InfluxDB" name does not mean limits, CLIs, or duration meanings are identical. Always verify the exact **product name, version, plan/tier, and API**.

## 4. Designing Retention from Query Needs and Data Value

Suppose a plant has 120 sensors measuring temperature/humidity every 10 seconds plus Telegraf collecting host metrics:

| Need | Data to Retain | Example Retention | Query Source |
|---|---|---|---|
| Detect overheating within seconds | Raw / peak / near-real-time events | Raw **7 days** | Alerts, rapid troubleshooting |
| Investigate an incident from 10 days ago | Raw per sensor, original event time | If 10 days back is needed, pick **at least 14 days** | Appropriate raw bucket/database |
| 90-day trend dashboards | 5-minute windowed mean/max/count | Rollup **180 days** | Aggregated data |
| 1-year event auditing | Original traceable events | **365 days** or per regulation | Dedicated, governed event store |
| CPU/host metrics | Detailed per-host metrics | **7 days** | Telegraf/system dashboards |

These durations are **exercise assumptions**, not mandatory legal standards. Determine:

1. How far back users need to query history, and whether raw data or only trends are needed.
2. The **finest resolution** needed to catch spikes, protect equipment safety, and debug faults.
3. Which events require **original evidence** or immutable auditability that time-series rollups cannot replace.
4. Late-arrival rates, maximum network outage duration, downsampling job runtime, and RPO/RTO.
5. Storage capacity, write throughput, cardinality, concurrent queries, and projected storage cost.
6. Contractual or regulatory deletion deadlines, including data inside backups and downstream systems.

### 4.1 Quick Point-Volume Calculation

With 120 sensors sending 1 point (3 fields) every 10 seconds:

\[
N_{\mathrm{raw/day}}=120\times\frac{86\,400}{10}=1\,036\,800\ \mathrm{point/day}.
\]

Keeping **7 days** of raw data totals about **7,257,600 points**, excluding gaps or duplicate writes. If downsampled to one point per device every **5 minutes**:

\[
N_{\mathrm{rollup/day}}=120\times\frac{86\,400}{300}=34\,560,
\]
\[
N_{\mathrm{rollup/180d}}=34\,560\times180=6\,220\,800.
\]

Nominal point count in the rollup tier is **30 times lower** than raw over the same interval. Do not assume a 30:1 point ratio translates strictly to a 30:1 byte ratio on disk: indexes, field count per point, data types, compression, shard/Parquet layout, and metadata all create variance.

### 4.2 What Meaning Must Survive After Raw Data Expires?

Do not store only `mean` if alerts ask "did temperature ever exceed 45°C?": a window's mean can stay below 45°C even when a spike exceeded the threshold. You can store:

- `temperature_c_mean`: average trend.
- `temperature_c_max`: maximum value **among received samples**.
- `temperature_c_min`: minimum value.
- `temperature_c_count`: valid sample count, to evaluate coverage and weight further averages.
- `temperature_c_sum` (optional): to recompute exact overall means when rolling up further.
- `threshold_exceeded` events when a device detects a brief spike between polling intervals.

Each statistic answers a different question. **`mean(mean_5m)`** does not necessarily equal the true mean of all raw points when windows have unequal sample counts; use counts or sums for proper weighting. A written rollup record does not automatically update when late raw data arrives unless the task is designed to **recompute**.

## 5. InfluxDB OSS 1.x: Retention Policies Inside a Database

**For InfluxDB OSS 1.x / InfluxQL only.** In the 1.x model, each database holds **retention policies (RPs)**. An RP specifies `DURATION` (retention period), `SHARD DURATION` (shard group span), and engine attributes. Databases are typically created with a default `autogen` RP of infinite retention unless server config disables auto-creation.

Example on a **1.x lab**:

```sql
-- Create demo database if it does not exist.
CREATE DATABASE "metrics_lab";

-- Create a 7-day raw RP and set it as the database default.
CREATE RETENTION POLICY "raw_7d"
ON "metrics_lab"
DURATION 7d
REPLICATION 1
DEFAULT;

-- Create a second RP for aggregated data.
CREATE RETENTION POLICY "rollup_180d"
ON "metrics_lab"
DURATION 180d
REPLICATION 1;

-- Inspect policies.
SHOW RETENTION POLICIES ON "metrics_lab";
```

`REPLICATION 1` applies to **single-node OSS 1.x**. The replication factor does not create extra physical copies in OSS 1.x; InfluxDB Enterprise 1.x clusters use a separate model.

Modify an RP's duration via **InfluxQL**:

```sql
-- Run only after evaluating data impact.
ALTER RETENTION POLICY "raw_7d"
ON "metrics_lab"
DURATION 14d;

SHOW RETENTION POLICIES ON "metrics_lab";
```

**Infinite retention in 1.x:** use `DURATION INF`, not `--retention-period none` from the 3.x CLI:

```sql
CREATE RETENTION POLICY "raw_forever"
ON "metrics_lab"
DURATION INF
REPLICATION 1;
```

**Operational rules:**

- A database can have **multiple RPs**, and you can write/query targeting a specific RP. Do not assume existing data moves to a new RP just by changing the default RP.
- Moving data across RPs requires actively **rewriting/copying** it; changing `DEFAULT` does not relocate historical points.
- **Never run `DROP RETENTION POLICY`** to "clean up" without checking: it deletes the RP's data, not just metadata.
- In OSS 1.x, retention operates per shard; do not expect points to vanish at the exact second they reach expiration.

## 6. InfluxDB OSS 2.x: Retention Attached Directly to Buckets

**Core Practice Focus:** InfluxDB OSS **2.x** uses `organization`, `bucket`, and `API token`. Retention is set **at the bucket level**, not on measurements, tags, or fields. Each bucket has its own retention and can be updated after creation.

Assume an OSS 2.x server at `http://localhost:8086`, the `influx` 2.x CLI, and an initialized `plant-ops` organization. Commands below run in **Bash** with a token permitted to manage buckets:

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="REPLACE_WITH_VALID_ADMIN_TOKEN"
```

Never place real tokens in Git, shared command history, screenshots, or lesson files. The CLI needs an admin-capable token; Telegraf should generally use a **write** token scoped to the target bucket.

### 6.1 Creating Raw and Rollup Buckets with Two Retentions

```bash
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_raw_7d \
  --retention 7d

influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_5m_180d \
  --retention 180d

influx bucket list --org "$INFLUX_ORG"
```

**Expected:** two buckets in organization `plant-ops`, showing distinct retentions and **bucket IDs**. Run create commands only when the buckets do not yet exist; do not re-run them blindly with duplicate names on live systems.

`influx bucket create --retention 0` creates an **infinite** bucket in OSS 2.x:

```bash
# Use only in labs or when an explicit infinite-retention policy exists.
influx bucket create \
  --org "$INFLUX_ORG" \
  --name sensor_lab_forever \
  --retention 0
```

**Minimum:** finite retention in OSS 2.x is **1 hour**. `0` is a special case meaning retain forever; do not interpret it as "expire immediately" as in InfluxDB 3 Core/Enterprise.

### 6.2 Updating Retention by Bucket ID

`influx bucket update` requires the **bucket ID**, not just its name; get the real ID from `influx bucket list` and replace the placeholder:

```bash
# Read list to find the real ID of sensor_raw_7d.
influx bucket list --org "$INFLUX_ORG"

# Example change from 7 days to 14 days:
influx bucket update \
  --id ID_SENSOR_RAW_7D \
  --retention 14d

# Verify result.
influx bucket list --org "$INFLUX_ORG"
```

**This example modifies data retention.** Before running in production, obtain retention-policy approval, project costs, and verify whether older points have already been purged. **Increasing** retention to 14 days will not resurrect 8–14-day-old points already deleted when retention was 7 days. **Decreasing** retention can make multiple shards eligible for deletion during upcoming enforcement passes.

### 6.3 Physical Deletion Is Not Instantaneous in OSS 2.x

InfluxDB OSS 2.x runs a **retention enforcement service**: by default every **30 minutes** (configurable via `storage-retention-check-interval`). The TSM engine drops a **shard group once the entire shard group's time range exceeds retention**, rather than deleting individual points at the exact millisecond they expire.

Consequently, a 7-day bucket may still return points **older than 7 days** if their shard group is not yet eligible or the service has not run yet. This differs from InfluxDB 3, where queries filter out expired points immediately even while physical files remain.

> **Do not use retention as an "exact 7×24-hour purge" for point-in-time legal deadlines.** When strict, irrecoverable deletion commitments apply, account for backups, snapshots, object storage, retention rules, and product-supported deletion mechanisms.

### 6.4 Verifying via Flux and Metadata

Flux example **for InfluxDB 2.x only**:

```flux
from(bucket: "sensor_raw_7d")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> count()
```

This script returns sample counts of `temperature_c` over the last 24 hours, grouped by group keys. **Low counts** could mean a sensor stopped sending or the query filter is wrong; you cannot conclude retention deleted data from `count()` alone.

To verify configured retention, rely primarily on **`influx bucket list`/UI/API metadata**. Then test controlled-timestamp points in a **lab bucket**, check HTTP responses, and query back by `_time`. Never test expired timestamps against a production bucket casually.

## 7. InfluxDB Cloud (TSM) and Cloud Serverless: Both Have Buckets, Different Cleanup

### 7.1 InfluxDB Cloud (TSM)

**InfluxDB Cloud (TSM)** uses buckets and retention similar to the 2.x model, but the managed service handles enforcement: documentation describes an **hourly cycle** that marks expired points (tombstones), excludes them from queries, and reclaims bytes during compaction. Do not use **OSS 2.x** shard-deletion mechanics to describe Cloud TSM verbatim.

Administration typically uses the **UI, `influx bucket list/create/update`, or bucket API** per account permissions. Infinite retention and maximum retention limits depend on your **service plan**; verify directly against your organization/plan.

### 7.2 InfluxDB Cloud Serverless

**Cloud Serverless** uses buckets and the `influx` API/CLI, yet its storage engine uses **Parquet**; retention is enforced **at query time**. Expired points become unqueryable, though expired Parquet files may persist briefly for service cleanup and recovery mechanisms.

Example command creating a **Cloud Serverless** bucket with the CLI configured to the tenant's endpoint and token:

```bash
influx bucket create \
  --org ORG_NAME \
  --name cloud_sensor_30d \
  --retention 30d

influx bucket list --org ORG_NAME
```

**Infinite retention per Cloud Serverless documentation** is `--retention 0d`, differing from **InfluxDB 3 Core/Enterprise**. Even though this product carries "Serverless" and uses the v3 engine, bucket management follows its own CLI/bucket semantics. Do not change `0d` to `none` in `influx bucket create` just because you read a 3 Core guide.

Some services enforce plan-based limits on table/column counts, resources, quotas, and features; those limits **are not the same** as retention policies. Check both bucket configuration **and** plan quotas when planning long retention.

## 8. InfluxDB 3 Core: Database-Level Retention Locked at Creation

**Do not use the `influx` CLI or 2.x Flux queries in this section.** InfluxDB **3 Core** is administered via `influxdb3` and uses **databases** containing tables; **database-level** retention is set **at creation** and **cannot be modified afterward** in Core per product documentation.

Assume a 3 Core server at `http://127.0.0.1:8181` with an admin token. Use placeholders here; pass tokens via secret stores in production:

```bash
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period 7d \
  sensor_raw_7d

influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period 180d \
  sensor_rollup_180d

influxdb3 show databases \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN
```

To retain data **indefinitely**, use **`none`**:

```bash
influxdb3 create database \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --retention-period none \
  audit_forever
```

Creating a database without specifying retention also defaults to **no expiration** in Core per docs, though specifying `none` explicitly makes policies auditable.

**Never pass `--retention-period 0d` in InfluxDB 3 Core to mean "infinite":** documentation states `0d` sets a zero duration, expiring all points **immediately on query**. Supported CLI 3.x units commonly include `h`, `d`, `w`, `mo`, `y`; practical minimum is **1h**, and months follow the product's fixed duration definition rather than calendar months.

### 8.1 What If Core Needs a Retention Change?

Because Core **does not alter retention on an existing database**, a practical change plan must:

1. Create a **new database** with the desired retention.
2. Assess how much data is still actually queryable; export/migrate needed data using compatible tooling and processes.
3. Update clients/Telegraf/dashboards to write/read the new database, verifying completeness and timestamps.
4. Run in parallel, cutting over only after validation passes; maintain rollback per policy.
5. Only after confirming backups and approvals, decide the lifecycle of the old database.

**There is no simple "`ALTER DATABASE RETENTION`" command in Core like in 2.x.** Nor can creating a new database recover points already expired in the old database.

### 8.2 Verifying Effective Retention

Alongside `show databases`, the 3 Core CLI provides a command to inspect effective retention:

```bash
influxdb3 show retention \
  --host http://127.0.0.1:8181 \
  --token YOUR_ADMIN_TOKEN \
  --database sensor_raw_7d
```

This command displays retention durations and **configuration sources** for tables (such as database). When querying expired points, the engine **filters them out at query time** even if underlying Parquet files have not yet been physically removed. Do not assume disk usage drops immediately upon expiration.

## 9. InfluxDB 3 Enterprise: Database Retention and Table Overrides

Unlike Core, InfluxDB **3 Enterprise** allows:

- Setting a **database default retention** on creation.
- **Updating database retention** after creation.
- Setting **table-level retention** to override the database default for a specific table.

Suppose you have a shared metrics database where detailed sensor metrics need only 7 days while audit events need 1 year:

```bash
# Enterprise: database default retains 90 days.
influxdb3 create database \
  --retention-period 90d \
  --token YOUR_ADMIN_TOKEN \
  plant_metrics

# Enterprise: raw table retains only 7 days, overriding database 90 days.
influxdb3 create table \
  --database plant_metrics \
  --tags device_id,site \
  --retention-period 7d \
  --token YOUR_ADMIN_TOKEN \
  sensor_raw

# Enterprise: audit table retains longer than database default.
influxdb3 create table \
  --database plant_metrics \
  --tags device_id,event_type \
  --retention-period 1y \
  --token YOUR_ADMIN_TOKEN \
  audit_event
```

**These commands are examples for an authenticated Enterprise instance**, not for Core. Verify `influxdb3 --version`, permissions, and table/database names before running.

Expected effective behavior:

| Resource | Effective Retention |
|---|---|
| `plant_metrics` (default) | 90 days |
| `sensor_raw` with table override | **7 days**, overriding 90 days |
| `audit_event` with table override | **1 year**, overriding 90 days |
| Other tables without override | Inherit **90 days** |

Changing the database default to 180 days in Enterprise:

```bash
influxdb3 update database \
  --retention-period 180d \
  --token YOUR_ADMIN_TOKEN \
  plant_metrics
```

When updating the database, tables with **explicit** retention keep their override, while tables without overrides adopt the new 180-day default. Use `influxdb3 show retention` to verify **effective retention** rather than checking only the database default.

> **Compatibility Note:** support for **editing an existing table's retention** and the corresponding update endpoint can vary across Enterprise API versions. This lesson only demonstrates **setting a table override during table creation**. Before modifying populated tables, check docs for your **exact patch/edition** and test in staging; do not assume `update database` implies tables update with the same command.

## 10. Cloud Dedicated, Clustered, and InfluxDB 3 Cloud

Although built on v3 technology, **Cloud services** expose distinct admin tools and retention conventions:

### 10.1 Cloud Dedicated / Clustered Using `influxctl`

In **Cloud Dedicated** and **Clustered**, retention typically attaches to the **database**, managed via the **Admin UI, `influxctl` CLI, or Management API**. In **`influxctl` for these services**, `--retention-period 0d` means **infinite** (unlike Core/Enterprise `influxdb3`).

**Cloud Dedicated** example with connection and admin rights configured:

```bash
influxctl database list

# Example updating an existing database to 30-day retention:
influxctl database update \
  --retention-period 30d \
  sensor_metrics
```

Do not use Cloud Dedicated's `influxctl` to manage a local **3 Core** node unless supported. Check service docs, cluster endpoints, tenant, permissions, and Clustered-specific syntax before executing.

### 10.2 Newer InfluxDB 3 Cloud

In **InfluxDB 3 Cloud**, the Admin UI lets you adjust database retention, including a **Retain Forever** option. Detailed database/table capabilities and admin features depend on product/plan; do not apply Core pricing or limits to a newer Cloud service solely because they share engine lineage.

### 10.3 Never Swap the Meaning of "0" Across CLIs

| Specific Tool | `0` / `0d` | Infinite Value to Use |
|---|---|---|
| `influx bucket ...` on **OSS 2.x** | **Infinite** | `--retention 0` |
| `influx bucket ...` on **Cloud Serverless** | **Infinite** | `--retention 0d` |
| `influxctl ...` on **Cloud Dedicated/Clustered** | **Infinite** per service syntax | `--retention-period 0d` |
| `influxdb3 ...` on **3 Core / 3 Enterprise** | **0 days**, data expires immediately | `--retention-period none` |
| InfluxQL **OSS 1.x** | Use `INF` syntax rather than guessing 0 | `DURATION INF` |

This is why **CLI name, product type, and version** must always accompany retention values in runbooks. A ticket saying "set retention to 0" without specifying the engine and tool is **unsafe to execute**.

## 11. Retention, Timestamps, and Late-Arriving Data

Retention evaluates **the point's timestamp**, not just HTTP arrival time. A sensor reading taken at 00:00, buffered during an outage, and sent at 10:00 arrives already 10 hours old. If the bucket retains only 6 hours, the point is expired upon arrival.

### 11.1 Cases to Check

| Situation | Observation | Handling |
|---|---|---|
| Offline sensor replays expired points | Points rejected/hidden/purged depending on engine | Size retention for expected lag or create a dedicated backfill workflow |
| Epoch-seconds timestamp parsed as nanoseconds in v2 API | Points land near 1970; `-1h` query returns empty | Pass `precision=s` or send true nanosecond timestamps |
| Sensor clock runs 2 hours fast | Points land in the future; recent queries miss them | Sync clocks, check UTC/offsets |
| Flux task already rolled up before late raw arrives | Written rollup **does not self-update** | Design lookback/recomputation while avoiding duplicates |
| Data past 2.x retention still queryable | Shard group not fully expired or service not yet run | Check shard duration/enforcement; do not assume retention is broken |
| Data past 3.x retention unqueryable while object bytes remain | Query-time enforcement precedes physical cleanup | Monitor compaction/retention schedule and service policy |

### 11.2 Controlled Timestamp Test

Use a **separate test bucket/database** with sufficient retention—do not inject old historical timestamps into production buckets. In InfluxDB OSS 2.x, line protocol with trailing Unix seconds must declare `precision=s`:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=plant-ops&bucket=sensor_raw_7d&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'env_sensor,device_id=s-01 temperature_c=28.4 1704067200'
```

**This snippet only illustrates structure and should not be run verbatim against a 7-day bucket** because timestamp `2024-01-01T00:00:00Z` is already expired in later test runs. To verify in a real environment, substitute the **current epoch**, or create an infinite-retention 2.x lab bucket and query an absolute time window:

```flux
from(bucket: "sensor_lab_forever")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

`range` does not alter retention. If retention has excluded data from queries, widening `range` will not bring it back.

## 12. Downsampling: Reducing Resolution Over Longer Lifetimes

A common pattern for metrics/sensors is **short-lived raw → long-lived rollup**. Example in **InfluxDB OSS 2.x**:

```mermaid
flowchart LR
    S["Sensor / Telegraf\n1 point every 10s"] --> R["Raw bucket\n7-day retention"]
    R -->|"Flux task: mean / max / count, every 5m"| G["Rollup bucket\n180-day retention"]
    R --> A["Alerts & detailed troubleshooting"]
    G --> D["90-day trend dashboards"]
```

Reading raw in 2.x Flux and inspecting mean/max **before writing to rollup**:

```flux
raw = from(bucket: "sensor_raw_7d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )

raw
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_mean_5m")

raw
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
  |> yield(name: "temperature_max_5m")

raw
  |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
  |> yield(name: "sample_count_5m")
```

The three outputs serve different purposes. `mean` over present samples is not automatically a **continuous time-weighted mean**; `max` captures only **sampled** peaks; `count` reveals windows with missing data.

**Producing actual rollup data** requires a task/job writing to the target bucket with an identity holding **read raw + write rollup** permissions, scheduled intervals/offsets, late-arrival handling, and window-update controls. In 2.x you can use a Flux task and `to(bucket: "...", org: "...")` after mapping the statistical measurement/field names. **InfluxDB 3 Core** cannot run Flux tasks verbatim; you must redesign using SQL/processing tools and pipelines suited to that version.

### 12.1 Operational Ordering Rules

1. Provision the **rollup** bucket/database with longer retention in the target product.
2. Create and test the aggregation job, tracking success rate and lag.
3. Prove rollup data is landing **before** raw data crosses its retention boundary.
4. Maintain a recomputation lookback window for late arrivals; ensure idempotent writes or consistent overwrite keys.
5. Verify dashboards and long-term reports have switched to the rollup source.
6. Only then **shorten raw retention** if policy permits; never shorten raw first hoping old data remains usable.

## 13. Changing Retention Is a Data-Impacting Operation

### 13.1 Increasing Retention

From 7 days to 14 days:

- **Physically deleted or unqueryable data does not regenerate.**
- Projected storage/cost grows as newer points are retained longer.
- Dashboards may need updated sources or query windows if previously capped at 7 days.
- In **OSS 2.x**, use `influx bucket update`; in **3 Core**, create a new database and migrate; in **3 Enterprise**, database retention can be updated.

### 13.2 Decreasing Retention

From 90 days down to 7 days:

- A large volume of data can **immediately become unqueryable** in 3.x engines before disk shrinks.
- In OSS 2.x TSM, shard groups past the boundary become eligible for cleanup in subsequent enforcement runs, with lag and shard-level granularity.
- Any 90-day report reading that source loses historical visibility once data is excluded/dropped.
- **Rolling back by increasing retention does not restore deleted points.** You need backups or replayable source systems.

**Change review checklist:** check version and command, affected buckets/databases/tables, required history, tasks/downsampling, backup/restore verification, legal requirements, cost impact, alerts, and rollback plan. Record before/after metadata values, and test in staging first whenever possible.

### 13.3 Retention and Backups

Retention governs data lifecycle inside the **managed store**. **Backups, snapshots, exports, object-store replicas, message queues, and downstream analytics** can have independent lifecycles. If a contract mandates deletion, design **backup expiration** and data lineage controls too—never claim "completely erased" based solely on a database retention setting.

## 14. Testing and Monitoring Retention After Configuration

Every change requires at least two forms of verification:

**A. Administrative configuration:** confirm **effective retention** on the exact resource. Examples:

```text
OSS 1.x:  SHOW RETENTION POLICIES ON "metrics_lab"
OSS 2.x:  influx bucket list --org plant-ops
3 Core:    influxdb3 show retention --database sensor_raw_7d
3 Enterprise: influxdb3 show retention --database plant_metrics
Cloud Dedicated: influxctl database list
Cloud Serverless: influx bucket list --org ORG_NAME
```

**B. Query behavior and data flow:** in a test environment, use points with controlled timestamps (valid, near-boundary, expired) and verify according to **your engine's exact mechanics**. For OSS 2.x, do not expect expired points to vanish before their shard group is dropped; for 3 Core/Enterprise, verify query-time filtering. Never use production data to "test deletion" without approval.

Observability metrics to track:

- Size and ingestion volume per bucket/database; growth rate.
- Age of latest record; expected vs. received points; signal dropouts.
- Rollup task success counts, missed windows, lag, and late-arriving counts.
- Storage pressure, compaction rate, retention enforcement errors, and system resources.
- Reporting queries still reading the promised historical range; rollups still preserving mean/max/count as designed.
- Whether retention changes trigger write/backfill errors or unexpected cost shifts.

## 15. Common Errors Table

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| Created **3 Core** DB with `0d` and queries return nothing | Mistook `0d` for infinite | In Core, use `none` and create a new database with the proper retention |
| `influx bucket update` reports missing ID | Passed name instead of `--id` | Fetch bucket ID via `influx bucket list` |
| OSS 2.x bucket retains points older than retention | Shard group not yet eligible or service has not run | Check shard group duration/enforcement; do not assume policy is ignored |
| 3 Enterprise DB retention is 90d, but a table retains only 7d | Table has a shorter override | Run `influxdb3 show retention`, inspect `Source` and table policy |
| `influxdb3 create database` fails on Cloud Serverless | Wrong CLI/API for the product | Use UI / `influx bucket` / Cloud Serverless API |
| Increased retention to 90d, still missing data from 30 days ago | Old data was already deleted | Check backups, exports, or replay from retained sources |
| Decreased retention, but disk has not shrunk | Enforcement, shard/compaction, or physical cleanup lag | Inspect metadata, query behavior, cleanup cycles, and disk state |
| Backfilling 10 days into 7d raw fails to appear | Event timestamps are already past retention | Provision backfill target or sufficient retention before sending |
| `range(-90d)` query is empty | Bucket retains only 7 days, or wrong filter/timestamp | Check retention metadata, `_time`, and query filters |
| Historical reports have only mean, missing peaks | Rollup omitted max or threshold-exceeded events | Redefine statistics before raw expires |
| Timezone-shifted points treated as expired | Wrong epoch precision or offset | Standardize on UTC and verify `precision` on ingest |
| Changed retention to satisfy deletion rule, but backups still hold data | Backup policy differs from DB retention | Schedule backup expiration and verify full erasure workflow |

## 16. Applied Exercises with Suggested Solutions

### Exercise A — Choosing Retention for Three Sources

A system collects: detailed CPU metrics needing 7 days, 5-minute temperature charts needing 180 days, and audit events needing 1 year.

**Task:** Design retention levels in **OSS 2.x** and **3 Enterprise**.

**Hint:** OSS 2.x uses three buckets with retentions 7d, 180d, and 365d; 3 Enterprise can choose separate databases **or** one database with table overrides when permissions and query patterns align. Verify access control, backfill, and raw → rollup flows. Critical audit data may require dedicated immutable storage/backups.

### Exercise B — Explaining the Meaning of `0`

Evaluate four configurations:

1. OSS 2.x: `influx bucket create --retention 0 ...`.
2. Cloud Serverless: `influx bucket create --retention 0d ...`.
3. InfluxDB 3 Core: `influxdb3 create database --retention-period 0d ...`.
4. InfluxDB 3 Enterprise: `influxdb3 create database --retention-period none ...`.

**Answer:** (1), (2), and (4) retain forever per their respective products; (3) sets a 0-day duration, causing points to expire immediately on query. Never swap syntax across products.

### Exercise C — Changing Retention After Creation

An OSS 2.x bucket with 7-day retention must be extended to 14 days. A 3 Core database also has 7-day retention and needs the same extension.

**Answer:** In OSS 2.x, fetch the ID via `influx bucket list` and run `influx bucket update --id ... --retention 14d`. In 3 Core, you must create a **new database** with 14-day retention and execute a migration/cutover plan; in-place retention updates are not supported per Core documentation.

### Exercise D — Retention and Queries

An OSS 2.x bucket has 7-day retention, yet Flux returns some points 7 days and 8 hours old. Is the configuration broken?

**Answer:** **Insufficient evidence.** OSS 2.x deletes by shard group and retention-service cycle; check shard group duration, whether points remain inside the active group, and bucket metadata. 3 Core's query-time filtering behaves differently.

### Exercise E — Capacity Estimation

120 sensors, 1 point every 10 seconds, raw kept 7 days, 5-minute rollup kept 180 days. Compute nominal point counts for each tier.

**Answer:** raw is roughly **7,257,600 points**, rollup is roughly **6,220,800 points**; byte size still depends on field counts, tags, compression, and engine. Never assume 180 days of rollup is always smaller on disk than 7 days of raw if you store many statistics and schema/cardinality differs.

### Exercise F — Late-Arriving Data

A gateway backfills 20 days of buffered data into a 7-day raw bucket, and dashboards need to show last month. Can you simply widen `range()` to view it?

**Answer:** **No.** Retention evaluates point timestamps; points past the limit may be rejected, filtered, or purged depending on engine. Provision a backfill area or adequate retention beforehand and verify recomputation.

## 17. Final Decision and Verification Workflow

1. **Identify exact product, version, CLI, and API** before touching config.
2. **Write down the query horizon** needed for raw, rollup, audit, and alerting.
3. **Select the retention-bearing resource** (RP, bucket, database, or table).
4. **Pick exact durations**, paying attention to `0`, `none`, `INF`, and minimum values.
5. **Design downsampling** and late-arrival handling before shrinking raw retention.
6. **Verify permissions** for operators, Telegraf, tasks, and dashboards; scope tokens to needs.
7. **Estimate cost/storage**, monitor cardinality and point counts, including backups and compaction.
8. **Test in staging**: metadata, controlled timestamps, and valid/expired queries per engine.
9. **Log the change**, verify post-deployment, and keep rollback via backup/migration ready.
10. **Continuously monitor** data completeness, sample age, retention enforcement, and historical reports.

A solid retention configuration answers both questions: **"Until when can users query the data they need?"** and **"Once data is no longer needed, what mechanism cleans it up safely and verifiably?"**. Both questions can only be answered accurately when you know the **exact InfluxDB product** running.

### Official Product Documentation

- [InfluxDB OSS 1.x — CREATE/ALTER RETENTION POLICY in InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB OSS 2.x — Create a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/), [update a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/update-bucket/), [retention and shard deletion](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB Cloud (TSM) — retention/tombstone](https://docs.influxdata.com/influxdb/cloud/reference/internals/data-retention/).
- [InfluxDB Cloud Serverless — Create a bucket and `0d`](https://docs.influxdata.com/influxdb3/cloud-serverless/organizations/buckets/create-bucket/), [data retention](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/internals/data-retention/).
- [InfluxDB 3 Core — `none`/`0d` and immutability](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/), [show retention](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/retention/).
- [InfluxDB 3 Enterprise — database/table retention and precedence](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/), [CLI create table](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/create/table/).
- [InfluxDB Cloud Dedicated — managing retention with influxctl](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/databases/update/), [Cloud Clustered](https://docs.influxdata.com/influxdb3/clustered/reference/internals/data-retention/).
- [InfluxDB 3 Cloud — manage database retention](https://docs.influxdata.com/influxdb3/cloud/admin/databases/).
- [InfluxDB OSS 2.x — Query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) and [Flux `aggregateWindow()`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
