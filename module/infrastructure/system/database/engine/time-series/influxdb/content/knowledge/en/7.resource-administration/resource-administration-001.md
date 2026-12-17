# Creating and Inspecting Databases and Retention Policies in InfluxDB 1.x

> **Chapter:** Resource Administration  
> **Applicable Version:** **InfluxDB 1.x OSS** with InfluxQL and HTTP API v1. Database and retention policy commands also exist in **InfluxDB Enterprise 1.x**, though Enterprise replication has its own semantics. This lesson does **not** use InfluxDB 2.x bucket syntax or the InfluxDB 3.x database API.
>
> **Context:** Data streams continuously from host metrics, sensors, and timestamped events; operators need to know where data resides, how long it is retained, how to set a default retention policy, and how to verify configuration, writes, and reads before exposing it to dashboards or Telegraf.

## 1. Why Is Creating a Database Alone Not Enough?

Suppose a system collects temperature from 500 sensors, each sending one point every 10 seconds:

```text
500 sensors × (86,400 seconds/day ÷ 10 seconds) = 4,320,000 points/day
30 days = 129,600,000 points (assuming no gaps or duplicate sends)
```

Raw 10-second data is useful for troubleshooting sensor faults over the last few days. However, if only yearly trends are needed, the operations team can retain **aggregated data** at 5-minute or 1-hour intervals for longer. The problem is controlling the **data lifecycle**: raw data is kept for 30 days, aggregated data can be kept for 1 year, and old data must not accumulate indefinitely.

In InfluxDB 1.x, a **retention policy (RP)** defines how long data belonging to that RP is stored. Each database can contain multiple RPs; each RP contains the measurements and data points within its scope.

```mermaid
flowchart TB
    DB["Database: factory_lab"] --> RP1["RP: raw_30d (default)"]
    DB --> RP2["RP: hourly_365d"]
    DB --> RPA["RP: autogen (if auto-created)"]
    RP1 --> M1["Measurement: sensor"]
    RP1 --> M2["Measurement: cpu"]
    RP2 --> M3["Measurement: sensor_5m"]
    M1 --> P["Points: tags + fields + timestamp"]
```

**Concepts to distinguish:**

| Term | Meaning in InfluxDB 1.x | Example |
| --- | --- | --- |
| **Database** | Logical namespace for data and RPs | `factory_lab` |
| **Retention policy** | Policy for retaining and expiring data over time, along with shard group configuration | `raw_30d` |
| **Measurement** | Group of observations of the same type within an RP | `sensor`, `cpu` |
| **Point** | Measurement + tags + timestamp with one or more fields | Temperature of `device_id=s01` at time T |
| **Default RP** | RP used when a write/query command does not explicitly specify an RP | `raw_30d` |
| **Shard group** | Group of shards managing points belonging to a time interval within an RP | A shard group spanning 1 day |

**Objectives:** After this lesson, you will be able to create a database and RP using valid 1.x syntax, inspect the active configuration, write/read a point with an explicit RP, explain `autogen` and `DEFAULT`, interpret `SHOW SHARDS` output, and identify common retention errors.

---

## 2. Scope and Prerequisites Before Practicing

The examples assume:

- InfluxDB **1.x OSS** is running on the lab machine at `http://127.0.0.1:8086`.
- The `influx` CLI **from InfluxDB 1.x** (InfluxQL shell) or an HTTP client targeting the v1 API is available.
- You have permissions to create/modify databases and RPs. If authentication is enabled on the server, an **admin user** is typically required for administrative commands.
- The test database named **`factory_lab`** does not exist yet. Only run schema-modifying commands on an **authorized lab environment/instance**.

The commands in this lesson are **examples for learners to run against InfluxDB**, not operations already executed on a real server. If operating in production, verify the database name and backup policy before running them.

### 2.1. Confirming That This Is Actually InfluxDB 1.x

On a machine with the CLI installed, run:

```bash
influx -version
```

This command reports the **CLI version**; it does not by itself prove that the server the CLI connects to is running the same version. Open the shell:

```bash
influx -host localhost -port 8086 -precision rfc3339
```

The connection banner typically displays both the **server version** and **shell version**. To verify via HTTP:

```bash
curl -i 'http://127.0.0.1:8086/ping'
```

When the endpoint is reachable, a successful response is typically **HTTP 204**, with the `X-Influxdb-Version` header indicating the server version. For servers requiring TLS, use an `https://...` URL and the appropriate authentication/CA configuration.

**Distinguish before continuing:**

| Generation / Product | Retention Object | Tool / Workflow |
| --- | --- | --- |
| **InfluxDB 1.x** | Database + retention policy | `CREATE DATABASE`, `CREATE RETENTION POLICY`, `SHOW RETENTION POLICIES` via **InfluxQL** |
| **InfluxDB 2.x OSS** | Organization + bucket (with attached retention) | `influx bucket create/list`, v2 API |
| **InfluxDB 3 Core/Enterprise** | Database/table with edition-specific retention mechanism | `influxdb3`, v3 API; **no** 1.x TSM RP semantics |

In InfluxDB 1.x, use **InfluxQL**; by default the `influx` CLI is the 1.x shell. Do not bring `influx bucket ...` commands from 2.x or `influxdb3 create database ...` from 3.x into this lab.

---

## 3. Creating a Basic Database and Inspecting `autogen`

### 3.1. Creating a Database with InfluxQL

In the 1.x shell (the `>` symbol below is only the prompt, do not type it into the command):

```sql
CREATE DATABASE "factory_lab";
```

Then:

```sql
SHOW DATABASES;
```

The expected output includes `factory_lab`, alongside any other databases already on the instance. `SHOW DATABASES` is a **metadata inspection** command; a successful database creation typically returns an empty result (no data table).

**Immediately inspect the retention policies:**

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

With the default 1.x configuration (`[meta].retention-autocreate = true`), when `CREATE DATABASE` is run without an RP configuration, InfluxDB automatically creates an RP named **`autogen`**:

| name | duration | shardGroupDuration | replicaN | default |
| --- | --- | --- | ---: | --- |
| `autogen` | `0s` (represents **INF**) | `168h0m0s` (7 days) | 1 | `true` |

`autogen` typically has **infinite retention**. Do not misread `duration=0s` in the metadata table as "delete immediately": in this output, `0s` is how **unlimited retention duration** is displayed.

**Exception:** Automatic RP creation can be disabled via `[meta] retention-autocreate=false`. In that case, the database may not have a default RP yet; you must create and assign an RP before writing. Therefore, **always rely on `SHOW RETENTION POLICIES` output**, and never assume a new database definitely has `autogen`.

### 3.2. Shortcut: Creating a Database with a Finite RP Upfront

If you want a **new database to be configured with a 30-day retention upon creation**, use this InfluxQL syntax:

```sql
CREATE DATABASE "factory_one_step_lab"
WITH DURATION 30d REPLICATION 1 SHARD DURATION 1d NAME "raw_30d";
```

Verify:

```sql
SHOW RETENTION POLICIES ON "factory_one_step_lab";
```

The `WITH` clause defines the RP **`raw_30d`** and sets it as the **DEFAULT** for the new database. This is an **alternative** to creating the DB first and adding the RP in Section 4. The two approaches use **two different database names** to avoid a `database already exists` error; there is no need to run both to set up the same lab.

**Note on idempotency:** If the database already exists, `CREATE DATABASE` in 1.x typically does not return an error and does not automatically modify the RP configuration as you might expect. Always run `SHOW RETENTION POLICIES` afterward to verify the actual state.

---

## 4. Creating a 30-Day Retention Policy and Setting It as Default

The following section uses the **`factory_lab`** database created in Section 3.1.

### 4.1. `CREATE RETENTION POLICY` Syntax

```sql
CREATE RETENTION POLICY "<rp_name>"
ON "<database_name>"
DURATION <duration>
REPLICATION <n>
[SHARD DURATION <duration>]
[DEFAULT];
```

Square brackets `[...]` indicate **optional parts in the syntax specification**; do not type them when running commands. Some newer 1.x releases add `PAST LIMIT` and `FUTURE LIMIT`, which are omitted from the core examples because support depends on the minor version.

| Parameter | Meaning | Key Rules |
| --- | --- | --- |
| `DURATION` | How long data belonging to the RP is retained | Can use `1h`, `7d`, `4w`, `INF`; minimum **1 hour** |
| `REPLICATION` | Replication factor in an Enterprise cluster | Single-node OSS **does not perform replication**, choose `1` |
| `SHARD DURATION` | Time span of a single shard group | Defaults based on RP length; effective minimum is typically **1 hour** |
| `DEFAULT` | Sets the RP as the database's default write/read target | Should only have **one default RP** at a time |

An InfluxDB OSS 1.x instance does not gain automatic clustering simply by specifying `REPLICATION 2`; actual replication belongs to the Enterprise cluster product, which requires the appropriate number of data nodes and configuration. **For OSS, use `REPLICATION 1`** in this lesson.

### 4.2. Specific Command for Raw Sensor Data

```sql
CREATE RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;
```

Meaning:

- Retains data in RP `raw_30d` according to a **30-day** policy.
- Each shard group is designed for a **1-day** time span.
- Data written to database `factory_lab` **without specifying `rp`** will use `raw_30d`.
- The existing `autogen` RP is **not automatically deleted** and **does not automatically move data** to `raw_30d`.

**Read back the state:**

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Example output looks like:

```text
name      duration    shardGroupDuration  replicaN  default
----      --------    ------------------  --------  -------
autogen   0s          168h0m0s           1         false
raw_30d   720h0m0s    24h0m0s            1         true
```

This is an **example output**, not directly executed output. 30 days equals 720 hours; 1 day equals 24 hours. If the default RP is not `raw_30d`, check that you ran the command on the right database and that it completed without error.

### 4.3. Why Use a Finite Default RP?

If `autogen` remains the default RP, Telegraf or SDKs that only specify the database can accidentally write into the **infinite** RP. With continuous workloads of millions of points per day, this increases storage usage and operational overhead.

However, setting a new RP as default **does not modify points already stored in the old RP**. Moving historical data from `autogen` to `raw_30d` requires a controlled read/rewrite plan; such migration is not handled by `ALTER ... DEFAULT`.

### 4.4. Creating an Additional RP for Aggregated Data

For example, keeping 5-minute summary metrics for **365 days**:

```sql
CREATE RETENTION POLICY "summary_365d"
ON "factory_lab"
DURATION 365d
REPLICATION 1
SHARD DURATION 7d;
```

**Omit `DEFAULT`** so `raw_30d` stays the default RP. Check again:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

A single database now has at least two RPs serving two resolutions:

| RP | Intended Data | Retention | DEFAULT |
| --- | --- | --- | --- |
| `raw_30d` | Raw readings every 10 seconds | 30 days | true |
| `summary_365d` | Mean, max, count every 5 minutes | 365 days | false |
| `autogen` (if present) | Only data written by mistake / needing separate management | INF | false |

**Important:** Creating `summary_365d` **does not automatically generate** aggregated data. You must use a continuous query, external job, or computation pipeline and explicitly write to the target RP. Retention only controls **how long data is kept**, not data downsampling.

---

## 5. Writing a Point and Verifying It Lands in the Right Retention Policy

### 5.1. Writing Line Protocol for New Data

A data point with measurement `sensor`, tags `device_id`/`site`, and fields for temperature and battery percentage:

```text
sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i
```

This line **has no timestamp**, so the server assigns the write time. This is convenient for the **current lab** because a `now() - 1h` query will find the data immediately. In a production sensor system, you should send the observation timestamp so offline gateway replays do not distort the event time.

**Write via HTTP API v1, explicitly specifying both database and RP:**

```bash
curl --request POST \
  'http://127.0.0.1:8086/write?db=factory_lab&rp=raw_30d' \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i'
```

In InfluxDB 1.x, the write endpoint is **`POST /write`**; `db` is required, and `rp` is optional. A successful write typically returns **HTTP 204 No Content**. The lab example assumes auth is disabled on the server; if enabled, include the proper authentication credentials and use TLS in real environments.

**Writing the same point to another RP stores it in a different scope**; InfluxDB does not automatically copy points across RPs:

```text
POST /write?db=factory_lab&rp=raw_30d     -> data in RP raw_30d
POST /write?db=factory_lab&rp=autogen     -> data in RP autogen
POST /write?db=factory_lab               -> data in current DEFAULT RP
```

Specifying the RP name in the URL is especially important when multiple collectors have different configurations.

### 5.2. Verifying via InfluxQL Query

In the `influx` shell:

```sql
USE "factory_lab";
```

Query the exact RP:

```sql
SELECT "temperature_c", "battery_pct"
FROM "raw_30d"."sensor"
WHERE "device_id" = 's01'
  AND time >= now() - 1h
ORDER BY time DESC
LIMIT 10;
```

You should expect to see at least one observation with `temperature_c = 27.5` and `battery_pct = 80` if the write succeeded, retention has not expired, and no other task altered the data. You can pass `-precision rfc3339` when starting the shell for human-readable timestamps.

**A query without an explicit RP** searches the default RP:

```sql
SELECT "temperature_c"
FROM "sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

If this query is empty while `FROM "raw_30d"."sensor"` returns data, check the default RP in `SHOW RETENTION POLICIES`. Conversely, if the point was written before changing DEFAULT, the data may reside in `autogen`:

```sql
SELECT "temperature_c"
FROM "autogen"."sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

**You can write the fully qualified identifier** to avoid relying on `USE`:

```sql
SELECT "temperature_c"
FROM "factory_lab"."raw_30d"."sensor"
WHERE time >= now() - 1h
LIMIT 10;
```

That follows the **database.retention_policy.measurement** order in InfluxQL 1.x. Do not confuse RP with a field or bucket name.

### 5.3. Writing via the 1.x CLI Instead of curl

After running `USE "factory_lab"`:

```text
> INSERT sensor,device_id=s02,site=hcm temperature_c=28.1,battery_pct=78i
> SELECT * FROM "raw_30d"."sensor" WHERE time >= now() - 1h LIMIT 10
```

`INSERT` writes to the **default RP** when no RP is specified. The syntax here is an interactive **1.x shell** command, not the `influx write` command from the 2.x CLI. Writes from HTTP or collection tools should always explicitly specify database, RP, and timestamp precision.

### 5.4. Inspecting via the HTTP Query API

If the CLI is not installed on the script host, use `GET /query` (for reading data):

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=factory_lab' \
  --data-urlencode 'q=SHOW RETENTION POLICIES ON "factory_lab"'
```

Querying points:

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'db=factory_lab' \
  --data-urlencode 'q=SELECT "temperature_c" FROM "raw_30d"."sensor" WHERE time >= now() - 1h LIMIT 5'
```

The API returns JSON containing `results` and typically `series`/`columns`/`values` when data is present. For `CREATE`/`ALTER` statements, use **POST /query** with the `q` parameter in the request, valid admin permissions, and inspect the JSON for errors carefully. Always check the query results rather than relying solely on an HTTP 200 status.

---

## 6. Modifying a Retention Policy with `ALTER` and Reading Back the Result

Retention settings can change due to storage costs or analytics needs. For example, keeping raw data for only **14 days** instead of 30 days:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 14d;
```

Then:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
```

Expect RP `raw_30d` to have a `duration` equivalent to **336 hours**. `ALTER` **does not rename the RP**, **does not move data between RPs**, and **does not aggregate data**.

**This change has data consequences:** lowering retention from 30d to 14d makes older shard groups eligible for deletion once expired. Before running this in production, confirm the storage policy, verify backups, and check how much history dashboards require. Once data is removed by retention, increasing `DURATION` back will not recover that data.

### 6.1. Changing Only the Default RP

An existing RP can be set as default:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
DEFAULT;
```

Immediately verify the `default` column. Changing DEFAULT affects **future writes/queries that omit an RP**, without automatically relocating old points.

### 6.2. Adjusting `SHARD DURATION` Only When Truly Necessary

For example:

```sql
ALTER RETENTION POLICY "raw_30d"
ON "factory_lab"
SHARD DURATION 1d;
```

This parameter determines the time span of shard groups **created under the new configuration**; it is not a command to immediately split or reorganize all existing shard groups. Do not repeatedly change `SHARD DURATION` to experiment in production: you must evaluate shard count, query patterns, metadata overhead, and retention effectiveness.

### 6.3. Deletion Commands Only with Approval and Backups

The 1.x documentation includes:

```sql
-- SYNTAX ILLUSTRATION ONLY; DO NOT RUN ON DATA YOU NEED TO KEEP
DROP RETENTION POLICY "raw_30d" ON "factory_lab";
DROP DATABASE "factory_lab";
```

`DROP RETENTION POLICY` deletes the data and measurements inside that RP. `DROP DATABASE` deletes the database along with its RPs, measurements, series, and associated data. **Both are destructive**; in this lesson you only need to understand their syntax and risk—**do not run them** after creating demo data to avoid accidental deletion.

Do not mistake `ALTER ... DEFAULT` for deleting the old RP: the old RP continues to exist until explicitly managed/dropped.

---

## 7. Retention Is Enforced by Shard Group, Not Per Point Immediately

A common misconception: "`DURATION 30d` means that at the exact moment a point turns 30 days old, InfluxDB immediately deletes that point." InfluxDB 1.x TSM enforces **retention at the shard group level**.

### 7.1. What Is a Shard Group?

Each retention policy contains **shard groups**. Each shard group covers a contiguous time interval; points whose timestamps fall in that range belong to the corresponding shard. During expiration checks, InfluxDB can drop an **entire shard group** once its time interval has expired under the RP.

```mermaid
flowchart LR
  A["RP: 30 days"] --> B["SG1: Day 01"]
  A --> C["SG2: Day 02"]
  A --> D["SG3: Day 03"]
  B --> E["Drop entire shard group when eligible"]
  C --> F["Retain until the entire interval expires"]
  D --> F
```

Therefore, a point can remain **beyond the nominal DURATION threshold** by an offset tied to shard group boundaries. This is why you should not expect `SELECT ...` results and disk bytes to change instantaneously after modifying retention.

### 7.2. Default Shard Group Duration by RP

If `SHARD DURATION` is omitted when creating an RP, InfluxDB 1.x chooses based on `DURATION`:

| Retention `DURATION` | Default Shard Group Duration |
| --- | --- |
| Less than **2 days** | **1 hour** |
| From **2 days** to **6 months** | **1 day** |
| Greater than **6 months**, including infinite RP | **7 days** |

For example: `raw_30d` defaults to a 1-day shard group even without `SHARD DURATION 1d`. `summary_365d` defaults to 7 days. This table reflects **InfluxDB 1.x default rules**, not an optimal benchmark for every workload.

### 7.3. Retention Enforcement Does Not Run Every Millisecond

In standard 1.x OSS configuration:

```toml
[retention]
  enabled = true
  check-interval = "30m"
```

The retention check service runs periodically (typically every **30 minutes** by default). If `enabled=false` or the scheduler has not reached its next cycle, old data may still appear. Additionally, a shard group is only removed once the **entire shard interval** has expired, so "exact-to-the-second deletion" is not guaranteed.

If an organization must delete data by a strict legal deadline or tight SLA, you must measure actual lag, configure appropriately, and add controlled governance procedures. An RP is an **automated TSDB retention mechanism**, not a complete substitute for an overall data management policy.

### 7.4. Viewing Actual Shard Groups

In the 1.x shell:

```sql
SHOW SHARDS;
```

Output typically includes columns such as `id`, `database`, `retention_policy`, `shard_group`, `start_time`, `end_time`, `expiry_time`, and `owners` (columns may vary by version). Inspect the rows for `database=factory_lab`, `retention_policy=raw_30d` to see which shard holds data for which time range.

**Note:** After creating a database/RP **before writing any points**, no shards may appear yet for that RP. `SHOW RETENTION POLICIES` inspects **RP configuration**; `SHOW SHARDS` inspects **created shard groups**. The two commands answer different questions.

### 7.5. Trade-offs in Shard Group Duration

| Short Shard Group | Long Shard Group |
| --- | --- |
| Frees old data at finer time granularity | Reduces the number of shard groups to manage |
| Increases shard group/metadata count if too small | Less granular when expiring data by retention |
| Useful for short-lived data or short metadata queries | Useful for long-term datasets and high point volumes |
| Can add overhead when querying across many shards | Can increase the amount of data retained past the retention boundary |

**Do not choose shard duration based solely on retention length.** Consider write volume, series count, shard size, common query patterns, backups, and expiration speed. 1.x defaults are usually sufficient for a lab; custom tuning requires benchmarking on the specific system.

---

## 8. Mechanism for Long-Term Storage of Aggregated Data

### 8.1. Retention Does Not Automatically Downsample

Suppose:

```text
Sensor source every 10s
    -> "raw_30d"."sensor"     : keeps 10s detail for 30 days
    -> 5-minute aggregation
    -> "summary_365d"."sensor_5m": keeps statistics for 365 days
```

Creating RP `summary_365d` **does not make** the measurement `sensor_5m` appear automatically. An active job is required to read, aggregate, and write it.

Example **aggregation query** (read-only display):

```sql
SELECT
  MEAN("temperature_c") AS "mean_temperature_c",
  MAX("temperature_c") AS "max_temperature_c",
  COUNT("temperature_c") AS "samples"
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id", "site";
```

When a query has no points in a window, InfluxQL may return rows with null values depending on syntax and query; do not treat null as 0.

### 8.2. Illustrating `SELECT INTO` for Aggregated Data

Within `factory_lab`, you can write a command that copies results from a chosen time range into a measurement in another RP:

```sql
SELECT
  MEAN("temperature_c") AS "mean_temperature_c",
  MAX("temperature_c") AS "max_temperature_c"
INTO "summary_365d"."sensor_5m"
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "device_id", "site";
```

This is a **data-writing command** (unlike the `SELECT` in Section 8.1); run it only when you intend to generate actual aggregated data. Then verify:

```sql
SELECT *
FROM "summary_365d"."sensor_5m"
WHERE time >= now() - 1h
LIMIT 20;
```

This example only aggregates **a 1-hour window**; it **does not create a recurring schedule**. For recurring execution, InfluxDB 1.x supports **continuous queries** or external schedulers. You must configure and monitor these separately, as late-arriving data, re-running the same window, and tag grouping can affect result accuracy.

### 8.3. Why Not Keep Only the Mean?

For temperature sensors, a 5-minute average can hide a 20-second overheating spike. Consider storing **mean + max + min + count** per window depending on business requirements. For counter metrics, aggregation may require `SUM`/`DIFFERENCE` or an appropriate rate instead of a direct mean.

No RP configuration replaces deciding on the right **resolution** and **statistics** for dashboards and alerting.

---

## 9. Access Control and Safe Operations

### 9.1. Permissions for Administrative Commands

When authentication is enabled in InfluxDB 1.x, an **admin user** has privileges for operations such as `CREATE DATABASE`, `ALTER/DROP RETENTION POLICY`, and key administrative commands. Collector accounts should typically only have **WRITE** permission on the required database; dashboard accounts should only have **READ** permission.

This separation prevents a Telegraf or application configuration from accidentally having privileges to drop or alter databases. Permissions and authentication models differ between OSS and Enterprise; consult the auth documentation for your exact version.

### 9.2. Calling Administrative APIs via HTTP

Syntax example of **POST /query** with URL-encoded form data for a test database:

```bash
curl --request POST \
  'http://127.0.0.1:8086/query' \
  --data-urlencode 'q=CREATE DATABASE "factory_api_lab"'
```

Verify with GET:

```bash
curl --get 'http://127.0.0.1:8086/query' \
  --data-urlencode 'q=SHOW DATABASES'
```

This is the **InfluxDB 1.x `/query`** endpoint. When auth is enabled, supply valid credentials; in production use HTTPS, and do not put passwords in URLs, shell history, or public source files. An HTTP 200 status is not enough to conclude every query succeeded; inspect the `error` field in the `results` JSON if present.

### 9.3. Backups Do Not Replace Retention, and Retention Does Not Replace Backups

- An RP removes old data over time; it **does not guarantee** that data needing recovery has been backed up.
- Backups capture data at a point in time and have their own lifecycle; an older backup may contain data that the current RP has already purged. Backup policies must comply with your organization's retention and privacy rules.
- Before reducing `DURATION`, dropping an RP/DB, or making major shard duration changes, verify you have a **restorable** backup, an assigned owner, and a tested restore procedure.
- Do not arbitrarily copy a live running filesystem in place of a supported 1.x backup procedure.

### 9.4. Operational Signals to Monitor After Configuring RPs

| Signal | What to Check |
| --- | --- |
| Disk usage growing continuously | Whether collectors are mistakenly writing to infinite `autogen`; point counts, tags, actual retention |
| Data disappearing too early | Whether `DURATION` is correct; point timestamps; DB/RP and timezone |
| Old data still visible after reducing retention | Enforcement interval and shard group boundaries; whether writes go to another RP |
| Write returns 204 but query sees nothing | Querying wrong DB/RP, time range, precision, or default RP |
| Many small shard groups | `SHARD DURATION` too short, ingestion/query pattern, RP configuration |
| Rising memory / slow queries | High tag cardinality, queries missing time ranges, or querying too many series |
| Telegraf write errors | `/write` URL, `db`, `rp`, auth, line protocol, field type, and logs |
| Empty aggregation queries | Source measurement has no data, non-overlapping time range, `SELECT INTO` did not run |

---

## 10. Common Errors and Ordered Troubleshooting

### 10.1. `SHOW RETENTION POLICIES` Has Both `autogen` and `raw_30d`, but Query Is Empty

**Likely cause:** Writes went to `raw_30d` while the default query reads `autogen`, or vice versa. Run:

```sql
SHOW RETENTION POLICIES ON "factory_lab";

SELECT * FROM "raw_30d"."sensor"
WHERE time >= now() - 1h LIMIT 5;

SELECT * FROM "autogen"."sensor"
WHERE time >= now() - 1h LIMIT 5;
```

Then check which `rp` the collector configuration uses. **Changing DEFAULT** can leave pre-cutover points in the previous RP while post-cutover points land in the new RP.

### 10.2. Expired Data Is Still Visible

**Likely cause:** Retention enforcement has not run yet, the shard group is not yet eligible for deletion, an infinite RP still holds the points, or the RP has a longer `DURATION` than expected. Check:

```sql
SHOW RETENTION POLICIES ON "factory_lab";
SHOW SHARDS;
```

Read the `end_time`/`expiry_time` columns and the instance's `[retention]` settings. Do not manually delete shards as a first reaction to retention lag; that can destroy an entire time slice of data.

### 10.3. Database Already Exists, but Configuration Did Not Change

Running `CREATE DATABASE "factory_lab" WITH DURATION ...` when the database already exists is **not** an RP modification operation. If the database exists, run `SHOW RETENTION POLICIES` and then use **`CREATE/ALTER RETENTION POLICY`** as needed. Do not repeat `CREATE DATABASE` and assume retention was updated.

### 10.4. `database not found` or `retention policy not found` Error

Check the **exact name**, quotes, instance/host, and whether the RP exists in that database. InfluxQL identifiers are case-sensitive when quoted according to your convention. In HTTP writes, `db=...` is the database; `rp=...` is the RP **in that same database**. Do not use `bucket` (InfluxDB 2.x) as a parameter for the v1 endpoint.

### 10.5. Write Succeeds, but `now()` Query Returns Empty

Data was sent with historical timestamps or the wrong precision. The v1 API supports `precision=s` for Unix seconds, `precision=ms` for milliseconds, `precision=u` for microseconds, and `precision=n` for nanoseconds (default). If you send `1704067200` (seconds, 2024-01-01T00:00:00Z) while the server interprets nanoseconds, the point lands near 1970, outside recent queries and retention. **The query time range must match the source timestamps**.

### 10.6. `REPLICATION 2` on a Single Node Does Not Create a Second Copy

InfluxDB **OSS 1.x** only has one data node, so the replication factor does not create a cluster. In **Enterprise 1.x**, the replication factor depends on the number of data nodes and topology; consult the Enterprise documentation separately. Do not use `replicaN` on OSS to claim you have two redundant backups.

### 10.7. `summary_365d` Was Created, but Contains No Data

An RP is a **storage scope** and expiration policy, not an aggregation engine. You need a `SELECT INTO`, continuous query, or appropriate pipeline to populate the summary measurement. Likewise, writes to RP `raw_30d` do not automatically flow into `summary_365d`.

---

## 11. Complete Hands-On Lab: Create → Write → Read → Verify

Execute sequentially on **a fresh InfluxDB 1.x OSS lab** where `factory_lab` does not yet exist:

### Step 1 — Verify Connection

```bash
influx -host localhost -port 8086 -precision rfc3339
```

Check the server version in the banner to confirm you did not accidentally connect to a 2.x/3.x server.

### Step 2 — Create Database and Inspect Default RP

```sql
CREATE DATABASE "factory_lab";
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory_lab";
```

Expect `factory_lab` to appear; with default `retention-autocreate`, RP `autogen` exists with `default=true`.

### Step 3 — Create 30-Day Raw RP and Set as DEFAULT

```sql
CREATE RETENTION POLICY "raw_30d"
ON "factory_lab"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d
DEFAULT;

SHOW RETENTION POLICIES ON "factory_lab";
```

**PASS Criteria:** `raw_30d` has duration ~720h, shard duration ~24h, `replicaN=1`, and `default=true`; `autogen` (if present) has `default=false`.

### Step 4 — Create RP for Aggregated Data

```sql
CREATE RETENTION POLICY "summary_365d"
ON "factory_lab"
DURATION 365d
REPLICATION 1
SHARD DURATION 7d;

SHOW RETENTION POLICIES ON "factory_lab";
```

**PASS Criteria:** `summary_365d` has a 365-day duration, `default=false`, and `raw_30d` remains default.

### Step 5 — Write a Current Test Point

Run from a bash/zsh terminal outside the InfluxQL shell:

```bash
curl --request POST \
  'http://127.0.0.1:8086/write?db=factory_lab&rp=raw_30d' \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=27.5,battery_pct=80i'
```

**PASS Criteria:** The server returns HTTP 204 (verify with `curl -i`). If an error is returned, check the response body, write permissions, field types, and RP name.

### Step 6 — Read the Point and Inspect Shard Groups

Return to the InfluxQL shell:

```sql
USE "factory_lab";

SELECT *
FROM "raw_30d"."sensor"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 10;

SHOW SHARDS;
```

**PASS Criteria:** Point `s01` appears in RP `raw_30d` with temperature 27.5 and battery 80; `SHOW SHARDS` shows a shard group covering the interval containing the point's timestamp. Note that querying all data without a time range can be very resource-intensive.

### Step 7 — Verify the Default RP

```sql
SELECT *
FROM "sensor"
WHERE time >= now() - 1h
LIMIT 10;

SHOW RETENTION POLICIES ON "factory_lab";
```

If DEFAULT RP is `raw_30d`, querying `FROM "sensor"` returns the points just written. If not, fix it with `ALTER ... DEFAULT` or explicitly specify the RP in every collector/query per your team's policy.

### Step 8 — Record the Verification Log

| Check | Expected | PASS/FAIL (learner fills in) |
| --- | --- | --- |
| Server version | InfluxDB 1.x | |
| `SHOW DATABASES` | Contains `factory_lab` | |
| `raw_30d` | 30 days, 1-day shard, DEFAULT | |
| `summary_365d` | 365 days, not DEFAULT | |
| HTTP write | 204 No Content | |
| InfluxQL query | Returns new `s01` point | |
| `SHOW SHARDS` | Corresponding shard exists after write | |
| Retention semantics | Understands shard-group/periodic deletion | |

**There is no need to run `DROP` to finish the lab.** If the lab needs to be cleaned up, an administrator decides after confirming the test data is no longer needed, with proper deletion approval and required backups.

---

## 12. Comprehension Check Questions

**Q1.** You run `CREATE DATABASE "metrics"` without `WITH`. Which RP usually appears?  
**Answer:** The default `autogen` RP with **infinite retention**, if `retention-autocreate=true`. You must verify with `SHOW RETENTION POLICIES` because auto-creation can be disabled in config.

**Q2.** Does `CREATE RETENTION POLICY "short_7d" ON "metrics" DURATION 7d REPLICATION 1` change the default RP?  
**Answer:** **No**, because `DEFAULT` is omitted. You must specify `DEFAULT` at creation time or run `ALTER RETENTION POLICY "short_7d" ON "metrics" DEFAULT`.

**Q3.** Does setting `raw_30d` as DEFAULT move data from `autogen` into it?  
**Answer:** **No**. It only changes which RP future writes/queries **without an explicit RP** will target.

**Q4.** Does `DURATION 30d` with `SHARD DURATION 1d` mean data exactly 30 days old is deleted at the exact 30-day mark?  
**Answer:** **No**. Retention runs periodically and drops **entire shard groups** when eligible; data may be kept beyond the nominal threshold depending on shard boundaries.

**Q5.** Is an empty `SHOW SHARDS` result for a newly created database necessarily an error?  
**Answer:** Not necessarily. Creating a database/RP only creates metadata; shard groups may not be created until points are written.

**Q6.** If `summary_365d` exists, will InfluxDB automatically compress every 10-second point into a 5-minute average?  
**Answer:** **No**. You need an aggregation job writing into that RP, such as `SELECT INTO` or a properly designed continuous query.

**Q7.** Why should you not use `REPLICATION 2` for HA on InfluxDB OSS 1.x?  
**Answer:** OSS 1.x has no multi-data-node replication; `REPLICATION` does not add nodes or copies. Real HA/redundancy must be designed with an appropriate solution, such as an Enterprise cluster or proper backup/recovery strategy.

**Q8.** A query `SELECT * FROM "sensor" WHERE time >= now() - 1h` returns empty even though `?rp=summary_365d` writes succeeded. Why?  
**Answer:** A query without an explicit RP uses the **DEFAULT** RP, which may be `raw_30d`. Query `FROM "summary_365d"."sensor"` or update the query/API target rather than arbitrarily altering raw data.

---

## 13. Production Operations Checklist

- [ ] Confirmed whether the **server is InfluxDB 1.x OSS or Enterprise**, and not mistakenly using v2/v3 APIs or CLIs?
- [ ] Have appropriate admin privileges for `CREATE/ALTER`, and write tokens/accounts follow least privilege?
- [ ] Named the database meaningfully and avoided colliding with production databases during practice?
- [ ] `SHOW DATABASES` shows the database on the right host/instance?
- [ ] `SHOW RETENTION POLICIES` confirms RP name, `duration`, `shardGroupDuration`, `replicaN`, and `default`?
- [ ] Default RP has the required finite retention, rather than accidentally using infinite `autogen`?
- [ ] Collectors/Telegraf are configured with the right `database` and `retention_policy` or HTTP `db/rp`?
- [ ] Wrote a point and read it back via InfluxQL with PASS, verifying timestamp and precision?
- [ ] Inspected `SHOW SHARDS` to understand actual shard layout?
- [ ] Understood that retention deletes by **shard group** on a check interval rather than deleting individual points immediately?
- [ ] If retaining aggregated data longer, designed an **aggregation job** (a separate RP does not populate itself)?
- [ ] Before reducing retention or dropping an RP/DB, evaluated historical data needs and backup/restore readiness?

**Takeaway:** In InfluxDB 1.x, the database provides the logical scope, the **retention policy** governs retention duration and shard organization, and measurements hold the written time series. Creating an RP is only the first step; verifying `SHOW RETENTION POLICIES`, writing/reading against the right RP, and understanding shard-group expiration make the configuration reliable for metrics, sensor, and event workloads.

## Official Reference Documentation

The following sources cover **InfluxDB 1.x** and were used to verify syntax and semantics. Always check the exact minor version and OSS/Enterprise model of your server before applying changes in production.

1. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — `CREATE DATABASE`, `CREATE/ALTER/DROP RETENTION POLICY`, and the effect of `DEFAULT`.
2. [InfluxDB 1 OSS — Explore your schema using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW DATABASES`, `SHOW RETENTION POLICIES`, and `SHOW SHARDS`.
3. [InfluxDB 1 OSS — Schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/) — series/shard group model and shard duration selection.
4. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — shard retention/deletion mechanics and effects of modifying retention.
5. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — `retention-autocreate`, `retention.enabled`, `check-interval`.
6. [InfluxDB 1 OSS — Using the influx CLI](https://docs.influxdata.com/influxdb/v1/tools/shell/) — `-execute`, `USE`, `INSERT`, `-precision`.
7. [InfluxDB 1 OSS — HTTP write endpoint](https://docs.influxdata.com/influxdb/v1/api/write/) — `POST /write`, `db`, `rp`, `precision`.
8. [InfluxDB 1 OSS — Query data with InfluxQL via HTTP](https://docs.influxdata.com/influxdb/v1/guides/querying_data/) — `GET/POST /query`.
9. [InfluxDB 1 OSS — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/query_language/authentication_and_authorization/) — admin privileges and read/write permissions.
10. [InfluxDB 1 Enterprise — Manage database using InfluxQL](https://docs.influxdata.com/enterprise_influxdb/v1/query_language/manage-database/) — replication differences between OSS and Enterprise.
