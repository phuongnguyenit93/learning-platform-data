# Checking Database, Bucket, Table, and Column Limits Before Scaling

> **Chapter:** Resource Administration  
> **Audience:** Engineers designing or operating InfluxDB for metrics, sensors, and time-series events.  
> **Scope:** Comparing resource inspection and capacity budgeting across InfluxDB 1.x, 2.x OSS / Cloud TSM, InfluxDB 3 Core, Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated, and Clustered. Limits are cross-checked against InfluxData documentation as of December 2026; always verify your **running product, version, actual engine, plan, and configuration** before applying numbers.

## 1. Scenario: Pipeline Scales Up and Writes Suddenly Fail

A monitoring platform covers 12 factories, each adding hundreds of sensors via Telegraf. The development team plans to:

- Add a new measurement per sensor type.
- Add roughly 60 new attributes for one device family.
- Create separate databases/buckets per environment and retention tier.
- Continue ingesting metrics and running dashboards/alerts as scale grows.

Testing succeeded with a handful of devices, but full rollout causes write requests to be rejected for **exceeding column limits**, **exceeding table limits**, or **hitting ingest quotas**. Meanwhile, on 1.x/2.x TSM deployments, even without hitting 3.x "table/column caps," **series cardinality** spikes rapidly because an `event_id` or `request_id` tag holds nearly unique values.

The key takeaway: **there is no single universal "InfluxDB database/bucket/table/column limit" across all products**. Each generation has distinct data organization, schema limits, service quotas, and inspection tools.

### Learning Objectives

You will be able to:

1. Identify the exact **limit scope**: instance-wide, cluster-wide, per database/bucket, or per table.
2. Distinguish **hard limits**, **configurable limits**, **performance guidelines**, and **plan quotas**.
3. Count existing databases/buckets, measurements/tables, and columns using version-appropriate tools.
4. Budget **column capacity** before adding tags/fields and **table capacity** before adding metric types.
5. Plan scaling with headroom, write-error monitoring, staging validation, and rollback paths.
6. Recognize when **raising a config limit has no effect**, especially in InfluxDB 3 Enterprise using the upgraded storage engine.

---

## 2. Getting the Scope Right: Database, Bucket, Table, Column, Series

### 2.1. Terminology Across Generations

| Operational Concept | InfluxDB 1.x | InfluxDB 2.x OSS / Cloud TSM | InfluxDB 3.x |
| --- | --- | --- | --- |
| Logical storage unit | **Database + retention policy** | **Organization + bucket** | **Database** (Cloud Serverless calls it bucket in UI/API) |
| Measurement group | **Measurement** | **Measurement** | **Table**, corresponding to measurement |
| Measured / identifying attributes | Fields and tags | Fields and tags | **Columns** for time, fields, and tags |
| Common schema query tool | **InfluxQL** | **Flux**, bucket admin API | **SQL** / `information_schema`; product-specific CLI/API |
| Other critical capacity metric | **Series cardinality**, values per tag | **Series cardinality**, active buckets | Database/table/column counts, ingest/query quotas, storage resources |

In InfluxDB 3, **a table is not a single row of data**. A table has a columnar schema: one `time` column, tag columns, and field columns. Each point may supply **a subset** of those columns, yet every distinct column ever declared/added counts toward the table's total schema.

Example:

```text
device_metrics,device_id=s01,site=hcm temperature_c=26.2,battery_pct=85i
device_metrics,device_id=s02,site=hcm temperature_c=27.0,humidity_pct=62.5
```

Table `device_metrics` contains these distinct columns:

```text
time
device_id          (tag)
site               (tag)
temperature_c      (field)
battery_pct        (field)
humidity_pct       (field)
-----------------------------
6 columns total
```

**Columns omitted from a particular line are not subtracted from the table's declared column count.** With a 500-column/table limit, total distinct column names cap at 500, and `time` takes one slot—leaving at most **499 tag + field columns**.

### 2.2. Distinguishing Four Types of Constraints

| Constraint Type | Example | Interpretation |
| --- | --- | --- |
| **Hard limit** | InfluxDB 3 Core: max 5 databases | Exceeding is rejected; adding RAM does not raise the cap |
| **Configurable limit** | Cloud Dedicated: database table/column limit | Must be modified via appropriate admin tools |
| **Performance guideline** | InfluxDB 2 OSS ~20 active buckets | Not always a hard cap; performance may degrade beyond it |
| **Plan / rate quota** | Cloud Serverless Free: 2 buckets; MB/5-min cap | Plan-dependent; can throttle writes even when schema has headroom |

**Live measurements** must always be compared against **the limit sharing the same scope**. Saying "database A still has 100 tables of headroom" does not mean InfluxDB 3 Core has 100 tables free instance-wide if other databases consumed the shared budget.

---

## 3. Product Limits Matrix

This is a **starting reference**, not a substitute for checking docs for your exact running version.

| Product | Databases / Buckets | Tables / Measurements | Columns per Table | Key Characteristics |
| --- | --- | --- | --- | --- |
| **InfluxDB 1.x OSS** | 3.x's 5/100 DB quota does not apply | 3.x's 2,000/10,000 table caps do not apply | No 3.x-style column counting model | Focus on series cardinality, hardware, and index config; see Section 4 |
| **InfluxDB 2.x OSS** | ~**20 concurrently written/queried buckets** recommended for performance (workload-dependent) | Measurements/series impact RAM, index, performance | No 3.x-style 200/500 column cap | Distinguish active buckets from total created buckets |
| **InfluxDB Cloud (TSM)** | Bucket quota per plan (Free typically **2**, Usage-Based differs) | Plan-dependent cardinality and ingest limits | TSM; no 3.x column cap | Check your exact plan/organization quota table |
| **InfluxDB 3 Core** | Max **5 databases** | Max **2,000 tables across all databases** | **500**, including `time` | Core schema limits; 2,000 is shared across DBs, not per DB |
| **InfluxDB 3 Enterprise — legacy Parquet engine** | Default **100 databases** | Default **10,000 tables across all databases** | Default **500**, including `time` | `num-*` thresholds configurable on legacy Parquet engine |
| **InfluxDB 3 Enterprise — upgraded engine** | Legacy `num-database-limit` does not apply | Legacy `num-table-limit` does not apply | New mechanism with **instance-wide** `--max-total-columns` | Verify exact engine and config; do not blindly apply "100 / 10,000 / 500" |
| **InfluxDB 3 Cloud** | Per Cloud docs: **100 databases** | **10,000 tables across all databases** | **500**, including `time` | Managed Enterprise; verify service quotas/edition |
| **InfluxDB Cloud Serverless** | Free plan: **2 buckets**; Usage-Based: separate bucket quota | **500 tables per namespace (org+bucket)** | **200** including `time` | Plan quotas and storage limits are separate layers |
| **InfluxDB Cloud Dedicated** | Databases created via cluster/management API | Default **500 tables/database**, raisable | Default **250**, configurable up to **1,000** | Raising DB column limit affects **newly created tables** only |
| **InfluxDB Clustered** | Databases created in cluster | Default **500 tables/database**, raisable | Default **250**, configurable up to **1,000** | Matches Dedicated; account for partition/compaction cost |

**Note on newer InfluxDB 3 Enterprise:** Current configuration docs distinguish the legacy cluster **Parquet engine** from the **upgraded storage engine** (default for new clusters). On the upgraded engine, `--num-database-limit`, `--num-table-limit`, and `--num-total-columns-per-table-limit` may be accepted on startup yet **have no effect**, emitting startup warnings. The new engine uses `--max-total-columns`, defaulting to **10,000,000 columns instance-wide**—which does not mean "10 million columns in one table." Identify your active engine before capacity planning; exact values may vary by release/licensing.

**Note on Cloud Serverless:** The **500 tables** cap applies per **namespace (organization + bucket)**; 200 columns counts `time` plus tags and fields. The Free plan's 2-bucket limit is a **plan quota**, not a universal engine limit across all accounts. Usage-Based has different quotas while still enforcing namespace storage limits.

**Note on 2.x OSS:** Current docs cite **around 20 active buckets** as a performance warning under concurrent read/write load, **not a hard `CREATE BUCKET` failure at bucket #21 in every setup**. Benchmark against your real workload.

---

## 4. InfluxDB 1.x: Inspecting Resources Instead of Applying Column Limits

InfluxDB 1.x OSS uses **TSM**: database → retention policy → measurement. Do not apply `information_schema.columns` or 3.x's 500-column table limit. In 1.x, primary scaling risks are **series count**, **distinct tag values**, indexes, shards, RAM, and disk.

### 4.1. Inventorying via InfluxQL (Read-Only)

In the **1.x** `influx` shell:

```sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "factory";
SHOW MEASUREMENTS ON "factory";
SHOW FIELD KEYS ON "factory" FROM "sensor";
SHOW TAG KEYS ON "factory" FROM "sensor";
SHOW SERIES CARDINALITY ON "factory";
```

Meaning:

- `SHOW DATABASES` counts existing databases.
- `SHOW RETENTION POLICIES` reveals each RP and its retention duration.
- `SHOW MEASUREMENTS` lists measurement names (not series count).
- `SHOW FIELD KEYS` shows field names/types; note types can historically vary across shards.
- `SHOW TAG KEYS` lists filter/grouping dimensions.
- `SHOW SERIES CARDINALITY` estimates series count in the database—critical for RAM and index sizing.

**Never run `SHOW SERIES EXACT CARDINALITY` on large production clusters casually just for an instant report.** Exact counting can consume heavy CPU/IO; prefer estimates and run exact checks only during low-traffic windows if needed.

### 4.2. Configurable Index Limits in 1.x

For the `inmem` index, InfluxDB 1.x configuration docs cite these defaults:

```toml
[data]
  # Illustrative defaults for the inmem-index in InfluxDB 1.x:
  max-series-per-database = 1000000
  max-values-per-tag = 100000
```

- `max-series-per-database` defaults to **1,000,000**: exceeding it rejects points creating new series.
- `max-values-per-tag` defaults to **100,000**: exceeding it rejects writes introducing new tag values.
- `0` in these settings means "no configured limit"—**it does not mean infinite physical resources**.
- These options apply to the `inmem` index and specific engine config; for `tsi1` or Enterprise, check matching documentation rather than copying numbers across deployments.

**Never propose raising limits to infinity to mask a broken schema.** For example, a `request_id` tag holding millions of UUIDs explodes cardinality. Keep bounded keys like `service`, `route`, and `host` as tags and put request IDs in logs or event payloads.

### 4.3. Illustrative Cardinality Calculation

Suppose measurement `http_requests` has tags:

```text
service: 5 values
region:  4 values
host:    200 values
route:   30 values
```

The **theoretical Cartesian ceiling** is:

```text
5 × 4 × 200 × 30 = 120,000 tag combinations
```

That is the **upper bound if every combination existed**, not necessarily observed series count. Adding `request_id` with 1 million unique values causes cardinality to explode. Always measure with `SHOW SERIES CARDINALITY` and real data before projecting RAM.

---

## 5. InfluxDB 2.x OSS and Cloud TSM: Buckets Are the Key Unit

InfluxDB 2.x uses **organization → bucket → measurement**. Each bucket typically carries one retention period; the number of **active** buckets impacts OSS instance performance.

### 5.1. Listing Buckets via the 2.x CLI

```bash
# Requires influx 2.x CLI configured with target host and token
influx bucket list --org factory
```

This displays buckets visible to your token. In Cloud, ensure the CLI points to the right **org/region/host**, rather than assuming another environment or missing buckets due to token scope.

You can also inspect via the v2 API:

```text
GET /api/v2/buckets?orgID=<ORG_ID>
Authorization: Token <READ_TOKEN>
```

With many results, handle API **pagination/limit/offset** before counting total buckets. Never count a single API page and treat it as the entire org.

### 5.2. Exploring Measurements and Field Keys with Flux

InfluxDB 2.x OSS / Cloud TSM provides the `influxdata/influxdb/schema` package:

```flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "metrics_raw")
```

And:

```flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
  bucket: "metrics_raw",
  measurement: "cpu"
)
```

Note: Flux schema functions typically **default to scanning the last 30 days**. Measurements containing only older data or expired beyond retention may not appear. These are **time-scoped** exploration tools, not always a permanent catalog of every historical name. For wider history, pass `start`/`stop` matching your version and retained data.

### 5.3. Budgeting Before Splitting into More Buckets

A new bucket makes sense when you need:

- **Different retention:** 7 days raw vs. 1 year aggregated.
- Separate read/write permissions per app or team.
- Independent backup, governance, or migration lifecycles.
- Workload partitioning by policy.

However, **one bucket per device** is usually difficult to administer. For 1,000 identical devices, one `sensor_raw` bucket with `device_id`/`site` tags works far better, provided cardinality stays controlled.

Cloud TSM enforces **plan-based quotas** on buckets, data-in, cardinality, retention, and queries. Do not take OSS's **~20 active buckets** guideline and assume Cloud Free allows 20 buckets.

---

## 6. InfluxDB 3 Core: 5 Databases, 2,000 Tables Instance-Wide, 500 Columns/Table

This is the easiest product to budget once units are clear:

| Documented Core Cap | Scope | Example |
| --- | --- | --- |
| **5 databases** | Entire Core server | 6th database exceeds limit |
| **2,000 tables** | **Sum across all** databases | DB A (1,600 tables) + DB B (450 tables) = 2,050 exceeds limit |
| **500 columns/table** | Per table, **including `time`** | 1 time + 160 tags + 340 fields = 501 exceeds limit |

A table with very few rows can still hit the **column** limit if its schema is too wide. Conversely, millions of **rows** do not increase column count; column count equals the **number of distinct declared tag keys and field keys** plus `time`.

### 6.1. Inspecting Databases via Core CLI

These commands are **read-only**, assuming `INFLUXDB3_HOST_URL` and `INFLUXDB3_AUTH_TOKEN` target your Core instance:

```bash
influxdb3 show databases
```

To inspect tables inside database `metrics_raw`:

```bash
influxdb3 query --database metrics_raw "SHOW TABLES"
```

**Do not count system metadata tables.** `SHOW TABLES` and `information_schema.tables` also list `system` and `information_schema` tables. User data tables typically reside under `table_schema='iox'`.

### 6.2. Counting Tables and Columns with SQL

Against database `metrics_raw`:

```sql
-- Total user tables in the queried database
SELECT COUNT(*) AS user_table_count
FROM information_schema.tables
WHERE table_schema = 'iox'
  AND table_type = 'BASE TABLE';
```

```sql
-- Column count per table (including time)
SELECT
  table_name,
  COUNT(*) AS column_count
FROM information_schema.columns
WHERE table_schema = 'iox'
GROUP BY table_name
ORDER BY column_count DESC, table_name;
```

```sql
-- Inspect column types for a specific table
SELECT
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'device_metrics'
ORDER BY column_name;
```

These `SELECT` queries **read metadata only** and alter no data. In Core, to obtain the **instance-wide table total**, run the count query against **every existing database** and sum `user_table_count`. Checking only one database cannot verify headroom against the **2,000 instance-wide** limit.

**Short commands for direct schema inspection:**

```sql
SHOW TABLES;
SHOW COLUMNS IN device_metrics;
```

`SHOW COLUMNS` and `information_schema.columns` apply to InfluxDB 3 SQL; **never** send these SQL metadata queries to InfluxDB OSS 2.x using Flux.

### 6.3. Running the Inventory Query via CLI

```bash
influxdb3 query --database metrics_raw \
  "SELECT table_name, COUNT(*) AS column_count
   FROM information_schema.columns
   WHERE table_schema = 'iox'
   GROUP BY table_name
   ORDER BY column_count DESC, table_name"
```

When native HTTP v3 API is enabled (Core), SQL can run over `/api/v3/query_sql?db=metrics_raw&q=...`. Never assume this HTTP route exists on Cloud Serverless/Dedicated/Clustered, where SQL typically uses **Flight+gRPC**.

### 6.4. Calculating Column Budget Before Expanding

Suppose table `device_metrics` currently has:

```text
time:                       1 column
tag keys:                  12 columns
field keys:               459 columns
-------------------------------
Total:                    472 columns
Core limit:               500 columns
Remaining:                 28 columns
```

The team plans to add **45 new field names**. Projection:

```text
472 + 45 = 517 > 500
```

This change is **invalid on Core**. Any write attempting to introduce a column past the cap is rejected, even if the point carries a recent timestamp and only a few fields. Adding RAM or shrinking batches cannot bypass it.

Options:

- Eliminate redundant fields or move attributes that are **not time-series metrics** to an appropriate metadata/event store.
- Split into **separate tables by data semantics** when field groups differ and queries/retention are independent; note each new table consumes **instance-wide table budget**.
- If the workload genuinely needs thousands of columns, evaluate another edition/engine, query cost, and benchmarks rather than squeezing into one Core table.
- Standardize field names so `temperature`, `temp`, and `temperature_c` do not consume three separate column slots.

---

## 7. InfluxDB 3 Enterprise and 3 Cloud: Watch the Storage Engine Version

### 7.1. Enterprise with Legacy Parquet Engine

InfluxDB 3 Enterprise admin docs specify these **defaults** when running the legacy Parquet engine:

| Limit | Default | Config Flag (if engine supports it) |
| --- | ---: | --- |
| Databases | 100 | `--num-database-limit` |
| Total tables across all DBs | 10,000 | `--num-table-limit` |
| Columns per table, including `time` | 500 | `--num-total-columns-per-table-limit` |

Corresponding environment variables use the `INFLUXDB3_` prefix, and older versions had aliases. Check `influxdb3 serve --help-all` or docs for your **exact running version**; never modify production flags blindly.

### 7.2. Enterprise with Upgraded Storage Engine

Newer Enterprise releases ship an **upgraded storage engine**, which is the default for newly created clusters. On this engine:

1. Legacy Parquet engine limits (`num-database-limit`, `num-table-limit`, `num-total-columns-per-table-limit`) **do not apply**.
2. Legacy flags if supplied may be **ignored** and log startup warnings.
3. A new option `--max-total-columns` defaults to **10,000,000 columns instance-wide**—not 10 million columns per table.
4. Practical capacity still matters: RAM/CPU, catalog size, ingest throughput, compaction, and query speed. "No equivalent DB/table cap" does not mean "create unlimited objects with zero resource cost."

**Action before scaling Enterprise:** record the exact version, confirm the active storage engine from logs/official config, and read release notes. Never assume an older "100 / 10,000 / 500" table still governs an upgraded-engine deployment.

### 7.3. InfluxDB 3 Cloud

**InfluxDB 3 Cloud** admin docs publish limits of **100 databases**, **10,000 tables across all databases**, and **500 columns/table**. This is a distinct managed offering and does not share the same quota table as **Cloud Serverless** or **Cloud Dedicated**. Always review **service quotas, agreements**, and account-specific admin tools when capacity planning.

---

## 8. Cloud Serverless: Two Independent Limit Layers to Calculate

In **InfluxDB Cloud Serverless**, you manage **buckets**; the underlying v3 engine represents measurements as tables and tags/fields/time as columns.

### 8.1. Namespace Storage Limits

| Unit | Published Limit |
| --- | --- |
| Tables/measurements per namespace (organization + bucket) | **500** |
| Columns per table, including `time` | **200** |
| Maximum tag + field columns in a 200-column table | Up to **199** after `time` |

Example: bucket `sensor_raw` has 475 measurements; adding 40 new measurements totals **515**, exceeding the 500 cap. A measurement with 185 columns adding 20 new field names reaches **205**, exceeding the 200 cap.

### 8.2. Plan Quotas and Rate Limits

Cloud Serverless documentation publishes:

| Plan | Buckets | Write Data-In | Typical Retention Limit |
| --- | --- | --- | --- |
| Free | **2 buckets** (excluding certain system buckets) | **5 MB / 5 minutes** | **30 days** |
| Usage-Based | Plan-based resource limits; can create more buckets | **300 MB / 5 minutes** | Per plan/bucket policy |

These are published figures at the time of writing and **do not guarantee identical terms for every custom contract or future release**. Beyond write quotas, there are also read/query limits, processed partition/file limits, and request limits. The API can return **429 Too Many Requests** when hitting rate quotas, even if tables have only a few columns.

**Do not confuse 429 errors with schema errors.** Splitting measurements or dropping columns will not resolve a rate limit; you must reduce ingest rate, batch efficiently, pre-aggregate, upgrade plans/quotas, or rebalance architecture.

### 8.3. Inspection Paths

- Cloud Serverless UI: view **Buckets**, Usage/billing/quotas, and displayed error logs.
- `influx bucket list` or `/api/v2/buckets` with proper permissions: count buckets in the organization.
- Use **Flight SQL** or compatible clients to query `information_schema.tables` and `information_schema.columns` in each bucket/database.
- In ingest logs, watch for messages such as `couldn't create columns in table ... limit is 200` or `couldn't create new table ... limit is 500`.

When approaching structural storage limits, contact InfluxData support if higher tiers are needed; adjustable plan quotas do not automatically raise engine table/column caps.

---

## 9. Cloud Dedicated and Clustered: Per-Database Table/Column Limits

Both offerings share these defaults:

| Limit | Default Value | Scope & Conditions |
| --- | --- | --- |
| Tables/measurements | **500** | **Per database**, raisable |
| Columns | **250** | **Per table**, including `time` |
| Highest documented configurable columns | **1,000** | Per database/product configuration |
| Tag + field columns at 250 default | **249** | Excluding `time` |

Contrast with **3 Core**: Core allows **2,000 tables instance-wide**, whereas Dedicated/Clustered default to **500 tables per database**, with separate administrative tuning.

### 9.1. Inspecting and Setting Limits via Admin Tools

Dedicated/Clustered use **`influxctl`**:

```bash
# List databases visible to your admin account
influxctl database list
```

Example specifying table/column limits when **creating a new database**:

```bash
influxctl database create \
  --retention-period 30d \
  --max-tables 500 \
  --max-columns 250 \
  sensor_raw
```

This command **illustrates resource modification**—run only in a lab or after approved change review. `--max-tables` and `--max-columns` belong to **Dedicated/Clustered admin tooling**; never use them on Core.

**Critical warning when raising column limits:** In Dedicated/Clustered, updating a **database's column limit** applies to **newly created tables**, and **does not automatically raise limits on existing tables**. If an existing table already sits at 249/250 columns, raising `--max-columns` on the database **does not guarantee** that table can accept additional columns. Check product docs and support options for modifying existing tables or migrating to new tables.

### 9.2. Why Raising Caps Alone May Not Help

- Many tables create more partitions, Parquet files, object-storage PUTs, metadata, and compactor load.
- Tables with hundreds of sparse/NULL columns degrade readability and increase query overhead.
- Creating one measurement per device turns 10,000 devices into 10,000 tables; grouping **devices of the same type** into one measurement with `device_id` as a tag is generally cleaner when cardinality and queries permit.
- Even when max columns is raised to 1,000, wide schemas often indicate a need to rethink **metric grouping**, sampling cadence, and alerting models.

---

## 10. Measuring Current State and Forecasting Growth

### 10.1. Build an Inventory Sheet per Deployment

| Metric Group | What to Measure | Why |
| --- | --- | --- |
| Identity | Product, edition, version, engine, plan | Pick the right limit reference |
| Database/bucket | Current count, projected count, monthly growth | Forecast namespace and retention needs |
| Table/measurement | Count per DB/bucket; sum globally if instance-wide limit | Avoid applying the wrong scope |
| Columns | Top 10 widest tables; planned new tag/field keys | Spot tables nearing caps |
| Series cardinality | Total series, tag-value distribution (TSM) | Detect RAM/index pressure |
| Write rate | Points/s, bytes/5 min, burst rate, retries | Avoid ingest quotas |
| Read rate | Query latency, time ranges, scanned partitions/files | Avoid query quotas and timeouts |
| Storage/retention | Raw, downsampled, purged volume | Storage planning |
| Errors | 4xx/429/5xx, partial writes, field conflicts, schema limits | Track before and after scaling |

Never forecast solely by counting "fields in application JSON" while forgetting attributes injected by **agents, processors, and firmware revisions**. For instance, Telegraf injecting `host` or `site` tags also adds columns in InfluxDB 3.

### 10.2. Basic Headroom Formulas

Within the matching limit scope:

```text
headroom = limit - current_usage
projected_usage = current_usage + additions - verified_removals
utilization_pct = 100 × projected_usage / limit
```

If **1,840 / 2,000 tables** are used **across a Core instance** and you plan to add 190 tables:

```text
current headroom = 2,000 - 1,840 = 160
projected_usage = 1,840 + 190 = 2,030  -> exceeds by 30 tables
```

Creating another database to hold the 190 tables will not help; **Core counts 2,000 tables server-wide**, so adding a database does not increase total table headroom.

### 10.3. Setting Internal Warning Thresholds Ahead of Hard Limits

Suggested operational guidelines (**not official InfluxDB limits**):

| Utilization | Recommended Action |
| --- | --- |
| 70% | Review growth rate and incoming schema changes |
| 80% | Require formal forecast before next release cycle |
| 90% | Freeze unreviewed schema expansions; plan workload split or tier upgrade |
| 100% | Writes introducing new schema elements may be rejected |

Thresholds must account for **bursts**, asynchronous firmware rollouts, and engineering lead time. If a single deploy adds 100 columns, a "90%" alert on a 500-column table is already too late.

---

## 11. Worked Capacity Planning Example from Device Numbers

An IoT deployment projected 6 months ahead:

- **8,000 devices** across 12 sites.
- **8 device families**, each emitting 12 measurement types.
- One shared measurement per metric type within each device family.
- Each measurement carries **5 tags** and **40 fields**.
- A firmware upgrade will add **25 fields** per measurement.
- Each device emits 1 point every 10 seconds.

### 11.1. Table and Column Budget

```text
Table count = 8 families × 12 measurements/family = 96 tables
Current columns per table = 1 time + 5 tags + 40 fields = 46
Projected columns per table = 1 + 5 + 40 + 25 = 71
```

96 tables and 71 columns/table sit comfortably below the schema caps listed above, **assuming no other tables share the scope**. If other tables exist in the same namespace/instance, add them inside the **exact limit scope**.

### 11.2. Point Rate and Storage Estimate

```text
8,000 devices × (86,400 / 10) = 69,120,000 points/day
30 days = 2,073,600,000 points (assuming 100% uptime)
```

**Never conclude** that just because 96 tables fit the schema cap, every product handles 69 million points/day effortlessly. Write throughput, disk space, batching, compression, shards/partitions, indexes, CPU, and RAM remain real physical constraints.

If all 8,000 devices write all 12 measurements every 10 seconds, multiply by **12**; the formula above assumed **one point total per device per cycle**. In capacity plans, specify cadence both **per point** and **per measurement** to avoid underestimating load by an order of magnitude.

### 11.3. Evaluating "One Table per Device"

If you instead create one table per device and metric type, table count becomes:

```text
8,000 devices × 12 measurements = 96,000 tables
```

This blows past **3 Core's** table cap and many default caps, while multiplying metadata and compaction overhead. Grouping **by measurement type** with `device_id` as a tag is generally preferable whenever query patterns and engine cardinality handle it.

---

## 12. Safe Scaling Workflow

```mermaid
flowchart TD
    A["Verify product + edition + engine + plan"] --> B["Count DBs/buckets, tables, columns & cardinality"]
    B --> C["Project growth in exact limit scope"]
    C --> D{"Enough headroom & performance?"}
    D -->|Yes| E["Test new schema in staging"]
    D -->|No| F["Redesign tags/fields/tables or upgrade config/edition"]
    F --> E
    E --> G["Benchmark ingest/query, check errors/quotas"]
    G --> H{"Meets criteria?"}
    H -->|Not yet| F
    H -->|Yes| I["Phased rollout, monitor, keep rollback"]
```

Operational steps:

1. **Identify exact system details.** Record version and engine mode (especially 3 Enterprise upgraded vs. Parquet).
2. **Inventory current usage.** List all namespaces and count tables/columns per namespace. On Core, sum tables across every database.
3. **Estimate worst-case.** Count **distinct** tag keys, field keys, and new measurements—not just sample rows.
4. **Review data model.** Choose tags/fields carefully; avoid generating columns/tags per arbitrary value or attribute variant.
5. **Test in staging with representative payloads.** Include optional fields, mixed firmware versions, high-cardinality tags, and realistic batches.
6. **Measure throughput + queries.** Check ingest rate, latency, Parquet/TSM size, memory/index usage, and quotas—never stop at `SHOW TABLES`.
7. **Roll out in phases.** Enable producers incrementally while watching 4xx/429/5xx logs, partial writes, and dashboards/alerts.
8. **Maintain a fallback.** Keep the old data contract alive during transitions and version fields/tables when needed. Never delete historical data just to "free columns" without formal planning and authorization.

### 12.1. Errors You May Encounter

| Symptom | Classification | Verification Step |
| --- | --- | --- |
| `limit is 200` adding a field in Cloud Serverless | **Column storage cap** | Count all columns in the table, including `time` |
| `couldn't create new table ... limit is 500` | **Namespace table cap** | Count measurements in the affected bucket |
| InfluxDB 3 Core rejects new database | **Database hard cap** | Run `influxdb3 show databases`, verify 5-DB cap |
| Core rejects column limit despite point having only 4 fields | **Cumulative schema columns** | Query `information_schema.columns` for all existing field keys |
| Cloud Serverless returns **429** | **Rate quota** | Check Usage/plan, `Retry-After`, and 5-minute data-in |
| InfluxDB 2 OSS slows as buckets grow | **Performance guideline** | Count active buckets, inspect resources, benchmark |
| InfluxDB 1.x logs `max series per database exceeded` | **Cardinality/index cap** | Check `SHOW SERIES CARDINALITY` and index config |
| Enterprise `--num-table-limit` has no effect | **Wrong engine/option** | Check upgraded engine and startup warnings |
| Dedicated raises DB max columns, yet old table still errors | **Existing table limit unchanged** | Check table creation time and admin config |

### 12.2. Distinguishing Raising Limits from Fixing Schema

Ask yourself:

- **What drives schema growth?** If each firmware emits `value_<sensor_serial>`, columns grow per device: that is a field-naming bug. Use tag `sensor_id` + field `value` to keep columns bounded, while checking cardinality for your engine.
- **Do more tables improve queries?** Separating genuinely distinct data types makes sense; creating one table per device complicates operations.
- **Should you raise column limits to 1,000?** Only after proving columns represent stable, meaningful attributes, measuring query impact, and checking product quotas.
- **Do omitted fields disappear?** Dropping a field from new payloads does not delete its column from an existing table. Never drop/recreate tables to dodge caps without protecting data.

---

## 13. Comprehension Check Exercises

### Exercise 1 — Counting Columns Accurately

A table in InfluxDB 3 Core has `time`, 18 tag keys, and 476 field keys. You want to add 7 new field keys.

**Answer:** Currently `1 + 18 + 476 = 495` columns. Adding 7 makes `495 + 7 = 502`, **exceeding the 500 cap**. Only 5 column slots remain. Sending only a few fields per point does not reduce the table's column count.

### Exercise 2 — Instance-Wide Table Budget

Core has 1,400 tables in DB A, 350 in DB B, and 200 in DB C. A team plans to create 90 tables in a new DB D.

**Answer:** Used tables = `1,950`; headroom = `2,000 - 1,950 = 50`. Adding 90 reaches **2,040**, exceeding by 40. Creating DB D fits within the 5-database cap, yet **cannot bypass** the instance-wide 2,000-table cap.

### Exercise 3 — Plan Quotas vs. Schema Caps

Cloud Serverless Free has one bucket with 20 tables of 30 columns each, yet ingestion returns 429 after a large burst.

**Answer:** This is not the 500-table or 200-column cap; it is almost certainly the **data-in rate quota** for the plan. Inspect Usage, 429 responses, and `Retry-After`, then tune batching/rate accordingly.

### Exercise 4 — Does Raising Column Limit Affect Old Tables?

In Cloud Dedicated, table `sensor` was created while the database had `--max-columns 250`. Later the admin raises the database setting to 500.

**Answer:** Per Dedicated documentation, updating a database's column limit **applies to new tables** and **does not automatically expand existing tables**. Check product docs for managing existing tables or plan migration to a new table.

### Exercise 5 — Enterprise Upgraded Storage Engine

An Enterprise upgraded-engine cluster has `--num-table-limit 10000` in its manifest, and startup logs warn the option is ignored.

**Answer:** That flag belongs to the **legacy Parquet engine**; the upgraded engine does not enforce the same table cap. Inspect storage engine config, monitor catalog size, and set resource-based empirical thresholds rather than flagging the cluster "out of compliance" solely for passing 10,000 tables.

### Exercise 6 — Measurement Design for 1,000 Sensors

You consider naming `measurement=sensor_<device_id>`, creating 1,000 measurements of 20 fields each, versus one `sensor` measurement with tag `device_id`. Which fits better?

**Answer:** Usually a shared `sensor` measurement with `device_id` as a tag is preferred if metric types, cadence, and queries align. It avoids table proliferation, though you must evaluate tag cardinality and device identity stability—especially on 1.x/2.x TSM. No rule forces unrelated data types into one measurement either.

---

## 14. Deployment Checklist

- [ ] Verified exact **product name**, version, edition, engine, and cloud plan.
- [ ] Verified **limit scope**: instance-wide, per database, per bucket/namespace, or per table.
- [ ] Distinguished **hard limits**, **configurable limits**, **performance guidelines**, and **rate quotas**.
- [ ] Counted existing databases/buckets; paginated API responses completely.
- [ ] Counted tables across **all databases** if the product limits instance-wide.
- [ ] Counted columns per table, **including `time` and all distinct tag/field keys**.
- [ ] On 1.x/2.x TSM, measured **series cardinality** and tag values instead of applying 3.x column caps.
- [ ] On Enterprise, confirmed **upgraded engine** vs. **legacy Parquet engine**.
- [ ] On Dedicated/Clustered, checked existing table limits before assuming database updates apply retroactively.
- [ ] Budgeted rollout headroom and estimated schema growth across firmware/Telegraf updates.
- [ ] Tested ingest/queries in staging with realistic payloads and optional fields.
- [ ] Configured monitoring for 400/413/429/5xx errors, partial writes, latency, and backlogs.
- [ ] Prepared phased rollout and rollback without losing historical data.

**Principle:** Scaling InfluxDB requires managing **schema, quotas, cardinality, and throughput** together. A nearly empty table can still exhaust its column budget; an instance with plenty of column headroom can still hit its table or write-rate quota; and a TSM deployment with no "500-column cap" can still fail from excessive series cardinality. Always measure the **exact unit of your real product** before scaling up.

## Official Reference Documentation

The documents below clarify engine and product distinctions. Re-verify before every version upgrade, as limits can evolve.

1. [InfluxDB 3 Core — Manage databases; database, table, column limits](https://docs.influxdata.com/influxdb3/core/admin/databases/) — 5 databases, 2,000 tables instance-wide, 500 columns/table.
2. [InfluxDB 3 Core — List databases](https://docs.influxdata.com/influxdb3/core/admin/databases/list/) — `influxdb3 show databases`.
3. [InfluxDB 3 Core — Explore your schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/) — `SHOW TABLES`, `SHOW COLUMNS`, and `information_schema`.
4. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/) — catalog thresholds in database docs.
5. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — **Parquet engine vs. upgraded engine**, deprecation warnings for `num-*` flags.
6. [InfluxDB 3 Enterprise — Storage engine config](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — `--max-total-columns` on upgraded engine.
7. [InfluxDB 3 Cloud — Manage databases](https://docs.influxdata.com/influxdb3/cloud/admin/databases/) — 100 databases, 10,000 tables, 500 columns/table per product.
8. [Cloud Serverless — Limits and quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/) — 500 tables/namespace, 200 columns/table, and Free/Usage-Based quotas.
9. [Cloud Dedicated — Manage databases](https://docs.influxdata.com/influxdb3/cloud-dedicated/admin/databases/) — 500 tables, 250 default columns, up to 1,000 columns; limit changes apply to new tables.
10. [Clustered — Manage databases](https://docs.influxdata.com/influxdb3/clustered/admin/databases/) — `influxctl`, database table/column configuration.
11. [InfluxDB 2 OSS — Create bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) — ~20 active buckets performance guideline.
12. [InfluxDB 2 OSS — Explore schema with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/) — `schema.measurements` and `schema.measurementFieldKeys`.
13. [InfluxDB Cloud (TSM) — Account limits](https://docs.influxdata.com/influxdb/cloud/account-management/limits/) — plan/bucket/cardinality/ingest quotas.
14. [InfluxDB 1 OSS — Explore schema](https://docs.influxdata.com/influxdb/v1/query_language/explore-schema/) — `SHOW DATABASES`, `SHOW MEASUREMENTS`, `SHOW SERIES CARDINALITY`.
15. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — `max-series-per-database`, `max-values-per-tag` for the `inmem` index.
