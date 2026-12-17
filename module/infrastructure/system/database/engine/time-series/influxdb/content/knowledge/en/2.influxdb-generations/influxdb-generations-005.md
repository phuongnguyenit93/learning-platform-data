# Distinguishing InfluxDB OSS, Core, Enterprise, and Cloud Services

> **Chapter:** InfluxDB Generations  
> **Scope:** InfluxDB for infrastructure metrics, sensor data, events, and time-series applications.  
> **Reference baseline:** Product names and capabilities below were verified against InfluxData documentation as of December 2026; versions, limits, licensing, and Cloud plans must be re-verified before deployment.

## 1. Objectives and classification principles

When you hear "InfluxDB OSS", "Core", "Enterprise", or "InfluxDB Cloud", you cannot yet conclude which engine the system uses, whether SQL is available, or whether Flux can run. These four names lie along **different classification axes**:

1. **Engine generation:** InfluxDB 1.x and 2.x use TSM (*Time-Structured Merge Tree*); InfluxDB 3 uses a new engine built on Apache Arrow, DataFusion, Parquet, and object storage.
2. **Distribution:** open source (OSS/Core) or commercial (Enterprise/Clustered).
3. **Operating model:** self-managed servers/clusters or InfluxData-managed services.
4. **Service agreement:** free, usage-based, dedicated resources, or commercial license; this does not by itself determine the query language.

After this lesson, learners will be able to:

- Read an InfluxDB product name accurately and identify its engine generation, storage model, deployment model, and appropriate query language.
- Distinguish **InfluxDB OSS v1/v2** from **InfluxDB 3 Core**, and **InfluxDB 1 Enterprise** from **InfluxDB 3 Enterprise**.
- Choose among **InfluxDB 3 Cloud**, **Cloud Serverless**, **Cloud Dedicated**, **Cloud (TSM)**, and self-managed deployments.
- Practice writing and querying data on InfluxDB 3 Core, while knowing how to update Telegraf configurations and plan migrations when changing generations.

**Rule to remember:** Always write the full name with generation, such as "InfluxDB OSS 2.x", "InfluxDB 3 Core", "InfluxDB 3 Enterprise", or "InfluxDB Cloud Serverless (v3)". Writing just "InfluxDB Cloud" or "Enterprise" in architecture documents is insufficient.

## 2. Generation map: v1, v2, and v3

| Aspect | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 |
|---|---|---|---|
| Storage engine | TSM | TSM | Columnar engine, Arrow/DataFusion, Parquet, and object storage |
| Primary data unit | `database` + `retention policy` + `measurement` | `organization` + `bucket` + `measurement` | `database` + `table` (line protocol measurements become tables) |
| Primary query language | InfluxQL | Flux; InfluxQL via v1 compatibility API and DBRP mapping | SQL and InfluxQL; **no official Flux support** |
| Common APIs/paths | `/write`, `/query` on default port `8086` | `/api/v2/write`, `/api/v2/query` on default port `8086` | Core/Enterprise expose v3 APIs on default port `8181`; also v1/v2-compatible write APIs |
| Typical deployments | 1 OSS, 1 Enterprise, 1 Cloud | OSS v2, Cloud (TSM) | 3 Core, 3 Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated, Clustered |
| Tooling ecosystem | TICK: Telegraf, InfluxDB, Chronograf, Kapacitor | Telegraf, tasks/Flux, checks, and notification rules | Telegraf, SQL/InfluxQL, Processing Engine on supported products, app/Grafana alerting |

### 2.1. InfluxDB 1: databases and retention policies

InfluxDB 1 introduced InfluxQL, the v1 API, and the `database → retention policy → measurement → point` model. **InfluxDB 1 OSS** is typically a single self-managed node; **InfluxDB 1 Enterprise** is a commercial product adding clustering and high availability via data/meta node roles; **InfluxDB 1 Cloud** is a managed service built on InfluxDB 1 Enterprise. The v1 line can remain a valid choice for existing systems built on InfluxQL/Kapacitor; there is no mandatory requirement to upgrade simply because InfluxDB 3 exists.

InfluxDB 1.8+ can run Flux when explicitly configured and enabled; do not interpret this as "all v1 versions use Flux by default". Example InfluxQL for v1:

~~~sql
-- Run in InfluxDB 1.x, in a database containing the factory_sensor measurement
SELECT MEAN("temperature") AS "avg_temp"
FROM "factory_sensor"
WHERE time >= now() - 1h AND "site" = 'hcm'
GROUP BY time(5m), "device"
~~~

In v1, retention policies are generally defined per database; replication factor concerns storing multiple copies in an Enterprise cluster and is not a substitute for backups.

### 2.2. InfluxDB 2: buckets and Flux

InfluxDB OSS 2.x unifies the admin UI, tokens, tasks, and alerting into a single platform. A **Bucket** is a data container with retention; an organization can hold multiple buckets. Flux uses pipelines to filter, group, and aggregate data. Flux examples apply **only to v2 or v1 deployments with Flux enabled**, not to InfluxDB 3:

~~~flux
from(bucket: "ops_30d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

InfluxQL can still query v2 buckets **via the v1 compatibility endpoint** once `database/retention policy → bucket` mappings (DBRP mapping) are configured; this does not change the fact that Flux is the primary language of the v2 query API. **InfluxDB Cloud (TSM)** is the managed v2 service, now considered legacy and closed to new sign-ups according to InfluxData documentation; existing customers still need to review their access and migration roadmaps separately.

### 2.3. InfluxDB 3: new engine, SQL, and InfluxQL

InfluxDB 3 rewrites the engine around columnar storage, Parquet, and object-storage orientation. Parsing tags and fields still starts from **line protocol**, but the SQL interface exposes a measurement as a **table** with a `time` column, tag columns, and field columns. InfluxDB 3 supports SQL and InfluxQL; Flux is in maintenance mode for legacy systems and **is not an officially supported query API on InfluxDB 3**.

Example SQL for InfluxDB 3 on table `factory_sensor`:

~~~sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  device,
  AVG(temperature) AS avg_temp
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
GROUP BY 1, device
ORDER BY 1, device;
~~~

**Key distinction:** `/api/v2/write` compatibility lets v2 clients continue **writing data**, but it does not mean InfluxDB 3 supports `/api/v2/query` with Flux. When migrating from v2 to v3, you must inventory Flux queries, tasks, and checks/alerts and rewrite the corresponding logic.

## 3. Product matrix: OSS, Core, Enterprise, Cloud

| Product | Engine | License / deployment cost | Operating model | Primary query | Selection notes |
|---|---|---|---|---|---|
| **InfluxDB 1 OSS** | v1 TSM | Open source | Self-managed, single node | InfluxQL; Flux if v1.8+ enabled | Fits existing v1 systems, TICK stack |
| **InfluxDB 1 Enterprise** | v1 TSM | Commercial | Self-managed cluster | InfluxQL; Flux if supported by config/version | Clustering/HA for the **v1 line**, distinct from 3 Enterprise |
| **InfluxDB 1 Cloud** | v1 TSM | Commercial | InfluxData-managed | InfluxQL; Flux per plan/capabilities | v1 service, not equivalent to Cloud Serverless |
| **InfluxDB OSS 2.x** | v2 TSM | Open source | Self-managed, single node | Flux; InfluxQL via compatibility API | Buckets, tokens, tasks, checks/notification rules |
| **InfluxDB Cloud (TSM)** | v2 TSM | Legacy Cloud service | InfluxData-managed | Flux; InfluxQL via compatibility API | v2 service; closed to new sign-ups per product docs |
| **InfluxDB 3 Core** | v3 | Open source, free | Self-managed, single node | SQL, InfluxQL | Optimized for short queries; default Parquet files/query limit roughly ~72 hours |
| **InfluxDB 3 Enterprise** | v3 | Commercial license; Trial/At-Home available with conditions | Self-managed single node or cluster | SQL, InfluxQL | Historical queries, compaction/indexing, scaling/HA |
| **InfluxDB Clustered** | v3 | Commercial | Self-managed Kubernetes cluster | SQL, InfluxQL | Self-operated v3 cluster product with its own deployment lifecycle |
| **InfluxDB 3 Cloud** | v3 | Commercial service | Managed, single-tenant | SQL, InfluxQL | InfluxDB 3 Enterprise operated by InfluxData; has native v3 API |
| **InfluxDB Cloud Serverless** | v3 | Free and usage-based plans, subject to limits | Managed, multi-tenant | SQL, InfluxQL | Self-service, shared infrastructure; uses v1/v2-compatible write APIs, **no native v3 write API** |
| **InfluxDB Cloud Dedicated** | v3 | Paid service | Managed, single-tenant | SQL, InfluxQL | Dedicated cluster/resources; API and operational behavior differ from 3 Cloud |

*How to read the table:* "v3" only indicates the **engine**; do not infer that all v3 products share identical admin APIs, Processing Engine, quotas, or token issuance flows. Cloud services are also governed by region, plan, quota, and account-specific features. InfluxDB 3 Cloud, Cloud Serverless, and Cloud Dedicated are **three distinct offerings**, even though all run the generation-3 engine.

### 3.1. How do OSS v1/v2 differ from Core?

- "OSS" does not tell you whether it is version 1 or 2: both use TSM, yet **v1 centers on InfluxQL/database/retention policy**, while **v2 centers on Flux/bucket/token**.
- "Core" in the current lineup refers to **InfluxDB 3 Core**, not a new name for the InfluxDB OSS v2 binary. Core provides SQL, InfluxQL, and Parquet-based storage.
- **InfluxDB 3 Core** runs on a single node, suited for edge, labs, and systems reading short time spans; **InfluxDB 3 Enterprise** adds historical data processing paths and clustering/HA. Do not assume Core provides Enterprise-grade SLA/HA simply because they share the engine.

### 3.2. How does v1 Enterprise differ from v3 Enterprise?

**InfluxDB 1 Enterprise** evolved from InfluxDB 1 OSS: it uses TSM, InfluxQL, and meta/data node clusters. **InfluxDB 3 Enterprise** evolved from InfluxDB 3 Core: it uses Arrow/Parquet, SQL/InfluxQL, integrates object storage with compaction/indexing for long queries, and separates node roles for ingest/query capacity. Infrastructure plans, licensing, backup/restore procedures, and migration tools between the two lines **cannot be assumed to be alike**.

InfluxDB 3 Enterprise offers **Trial (30-day)**, **At-Home** for non-commercial personal use with specific limits, and **Commercial** licenses. The At-Home license is not a free license for commercial production; multi-node capability also depends on license type.

### 3.3. Cloud Serverless, Dedicated, and 3 Cloud

| Question | Cloud Serverless | Cloud Dedicated | InfluxDB 3 Cloud |
|---|---|---|---|
| Tenant isolation? | Multi-tenant | Single-tenant | Single-tenant |
| Who operates infrastructure? | InfluxData | InfluxData | InfluxData |
| Use case fit | Quick start, variable load, usage-based billing | Dedicated cluster/resources, isolation and throughput control | Managed InfluxDB 3 Enterprise capabilities |
| How data is written | V1/V2-compatible write; no native `/api/v3/write_lp` | V1/V2-compatible write, product-appropriate client SDKs | Native v3 write API and compatibility APIs per documentation |
| SQL/InfluxQL | Yes | Yes | Yes |
| Flux | Not officially supported | Not supported | Not supported |
| Processing Engine like 3 Enterprise | Not available | Do not assume available | Available per InfluxDB 3 Cloud/plan capabilities |

**Note on naming history:** "InfluxDB Cloud" in older dashboards or tutorials may refer to **Cloud (TSM)/v2**. Check the engine name shown in the Cloud organization, the API host, and the **exact product** documentation, avoiding applying a Cloud Serverless command directly to 3 Enterprise or vice versa.

## 4. The most common misconception: "InfluxDB 3 Core only keeps 72 hours?"

**No.** Those are two different limits:

1. **Retention (data lifespan):** Core allows configuring retention per database, such as 30 days; if unconfigured, data does not expire automatically by default. Once past retention, data is excluded from queries before physical deletion finishes.
2. **Time range and resources per query:** Core defaults to **432 Parquet files/query**. With default 10-minute data blocks, this typically corresponds to **approximately 72 hours of data per query**, though it can be less or more depending on file counts and fragmentation. A query spanning an entire month risks hitting the limit; this is not a rule saying "only the last 72 hours of data exist".

Core can **write older timestamps** and query a short slice from the past, provided the data has not expired retention and the query stays within resource limits. For example, querying 1 hour from last month is far more feasible than querying all 30 days at once. Raising `--query-file-limit` increases RAM usage, latency, and OOM risk; do not treat it as a substitute for Enterprise architecture.

**InfluxDB 3 Enterprise** includes compaction and indexing to serve long historical queries efficiently. If the business routinely needs "365-day per-device reports", design around Enterprise/Dedicated/an appropriate historical query solution rather than picking Core just because you set 365-day retention.

**Retention management difference:** in **Core**, the retention period must be chosen when creating the database and cannot be updated directly on that database; changing it requires creating a new database and migrating data. **Enterprise** supports database/table retention and updates depending on version capabilities. On Cloud, retention policies and limits depend on the service plan.

## 5. How does the same time series look across generations?

Suppose a factory in Ho Chi Minh City has sensors measuring temperature/humidity and emitting events. Data is written using InfluxDB line protocol:

~~~text
factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true 1735689600000000000
factory_event,site=hcm,device=s17 event_type="overheat",severity=2i 1735689600000000000
~~~

A line has the form:

~~~text
measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
~~~

| Component | In the example | Role |
|---|---|---|
| Measurement/table | `factory_sensor` | Dataset with shared semantics; corresponds to a table in v3 SQL queries |
| Tag | `site=hcm`, `device=s17` | Grouping/filtering attributes; tag values are strings |
| Field | `temperature=28.6`, `online=true`, `severity=2i` | Measured values/events; `2i` is an integer in line protocol |
| Timestamp | `1735689600000000000` | Unix epoch **nanoseconds** in the example; identifies measurement time |

If the trailing **timestamp is omitted**, the server assigns receipt time at the configured precision. For production data, proactively synchronize NTP, know when the device took the reading, and align `s/ms/us/ns` units across clients, APIs, and libraries.

Tags are helpful when filtering by `site` and `device`; fields hold measured quantities. On v1/v2, excessive tag cardinality (such as creating a new tag per request ID) increases index pressure. The v3 engine improves cardinality handling, yet **does not eliminate** the need to control table counts, column counts, storage size, and service read/write costs.

**What stays consistent:** line protocol carries the same measurement–tags–fields–time idea across generations. **What changes:** the container hierarchy and query layer:

~~~text
v1: database ─ retention policy ─ measurement ─ points
v2: organization ─ bucket(retention) ─ measurement ─ points
v3: database(retention) ─ table ─ time/tags/fields (columns)
~~~

Do not pass `bucket` terminology to `influxdb3 create database` simply because v2 called it a bucket; in v3 Core/Enterprise, the real administrative object is **database**. Conversely, on v3's v2-compatible write endpoint, the `bucket` parameter usually maps to the database name.

## 6. Reproducible practice: InfluxDB 3 Core

This experiment runs **InfluxDB 3 Core**, using the `influxdb3` CLI and port `8181`. These commands are not for OSS 2 or Cloud Serverless. Examples use Bash on Linux/macOS; PowerShell uses the corresponding syntax for environment variables.

### Step 1 — Start the server on the lab machine

After installing InfluxDB 3 Core, open a first terminal:

~~~bash
influxdb3 serve \
  --node-id lab01 \
  --object-store file \
  --data-dir ./influxdb3-data \
  --http-bind 127.0.0.1:8181
~~~

`--object-store file` fits single-node practice, storing data on local disk. Production requires designing durability, backups, and recovery; do not equate "uses object storage" with "already has HA".

### Step 2 — Create and store an admin token

In a second terminal, on initial setup:

~~~bash
influxdb3 create token --admin
~~~

The command displays the operator token once. Save this secret in a secret manager or environment variable (do not commit to Git, and do not paste real tokens into shared config files):

~~~bash
export INFLUXDB3_AUTH_TOKEN='PASTE_NEWLY_CREATED_TOKEN'
~~~

In PowerShell, replace the `export` line with:

~~~powershell
$env:INFLUXDB3_AUTH_TOKEN = 'PASTE_NEWLY_CREATED_TOKEN'
~~~

In Core, the admin token grants very broad administrative permissions; do not assume Core shares the same database-scoped authorization model as Enterprise/Cloud.

### Step 3 — Create a database and write "current" data

~~~bash
influxdb3 create database --retention-period 30d ops_lab

# Omit timestamp: data receives the server's current timestamp.
influxdb3 write --database ops_lab \
  'factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true'

influxdb3 write --database ops_lab \
  'factory_sensor,site=hcm,device=s18 temperature=30.2,humidity=59.8,online=true'
~~~

Both records share the same measurement, so they appear in table `factory_sensor`. The database has 30-day retention, yet **this does not relax the default span of data a single Core query can process**.

### Step 4 — Query with SQL and InfluxQL

~~~bash
# SQL: default language of the InfluxDB 3 CLI
influxdb3 query --database ops_lab \
  "SELECT time, site, device, temperature, humidity
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC"

# InfluxQL: select language via the --language flag
influxdb3 query --database ops_lab --language influxql \
  "SELECT MEAN(temperature) FROM factory_sensor
   WHERE time >= now() - 1h GROUP BY device"
~~~

**Expected output:** SQL returns two sensor rows (when just written, assuming no extra writes); InfluxQL groups temperature values by `device`. If zero rows appear, verify database, token, server clock, and the `now() - 1h` filter.

### Step 5 — Distinguish commands when switching targets

| Target | Right tool/path | Examples of what must change |
|---|---|---|
| InfluxDB 1 OSS/Enterprise | `influx` v1 CLI, `/write?db=...`, `/query?db=...` | Database + retention policy, v1 authentication |
| InfluxDB OSS 2/Cloud (TSM) | `influx` v2 CLI, `/api/v2/write?org=...&bucket=...` | Organization, bucket, API token, Flux |
| InfluxDB 3 Core/Enterprise | `influxdb3` CLI, `/api/v3/write_lp`; v1/v2 write compatibility | Database, v3 token, SQL or InfluxQL |
| Cloud Serverless | v1/v2-compatible write APIs; client tools per Cloud Serverless docs | Service org/bucket/host/token; **do not** use `/api/v3/write_lp` |
| Cloud Dedicated | Cloud Dedicated API/clients | Dedicated host/credentials, do not mix with Serverless hosts |
| InfluxDB 3 Cloud | Native v3 API and service auth tools | Cloud host, scoped tokens, and `influxdb3` CLI per Cloud docs |

## 7. Same Telegraf, different output plugins

Telegraf reads CPU, disk, HTTP, MQTT, Kafka, sensors, etc., via **input plugins** and ships to storage via **output plugins**. When changing InfluxDB generations, the first step is identifying the right output plugin and API.

### 7.1. Sending CPU metrics to InfluxDB 3 Core or 3 Enterprise

Minimal `telegraf.conf` example, requiring **Telegraf 1.38+** for the `influxdb_v3` output:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "REPLACE_WITH_VALID_TOKEN"
  database = "ops_lab"
~~~

The `outputs.influxdb_v3` plugin writes through native `/api/v3/write_lp`. When Telegraf and InfluxDB run in separate containers/hosts, `127.0.0.1` points to **the container/host running Telegraf itself**; replace it with the appropriate target hostname. Use Telegraf environment variables or secret stores so tokens are not hardcoded in deployed config files.

Once data arrives, run on Core:

~~~bash
influxdb3 query --database ops_lab \
  "SELECT time, cpu, usage_idle FROM cpu ORDER BY time DESC LIMIT 5"
~~~

### 7.2. When the target is OSS 2, Cloud (TSM), or a v2-compatible API

For **InfluxDB OSS 2.x / Cloud (TSM)**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "V2_API_TOKEN"
  organization = "plant-team"
  bucket = "ops_30d"
~~~

For **InfluxDB 3 Core/Enterprise via v2 compatibility**, when not yet on Telegraf 1.38+ or keeping legacy configs:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "V3_TOKEN"
  organization = ""
  bucket = "ops_lab"
~~~

In the **Core/Enterprise** v2 compatibility example, `bucket` is the **v3 database name**, and `organization` is left as an empty string per documentation; do not apply this exact convention blindly to every Cloud API. The `outputs.influxdb` plugin (without suffix) is the v1-style output for v1-compatible systems; it can also write to supported v1 endpoints, provided authentication and target config are verified.

**Do not infer from version name alone:** if the target is **Cloud Serverless**, follow *Cloud Serverless* write API docs rather than picking `outputs.influxdb_v3` just because the backend engine is generation 3.

## 8. How do retention, queries, alerting, and operations differ?

| Concern | V1 TSM | V2 TSM | V3 Core/Enterprise/Cloud |
|---|---|---|---|
| Retention | Retention policy inside database | Retention attached to bucket | Database retention; v3 Enterprise adds table-level and updates per version capabilities |
| Periodic aggregation | Continuous Queries/Kapacitor depending on design | Flux tasks | Processing Engine/Python triggers where supported, or external jobs/stream processing |
| Alerting | Kapacitor, external monitoring tools | Checks + notification rules/endpoints, Grafana | Processing Engine on Core/Enterprise, Grafana Alerting, or external monitoring; do not assume every Cloud has Processing Engine |
| Long queries on older data | Depends on TSM resources, series/RP design | Depends on TSM resources and Flux plan | Core targets short queries; Enterprise and managed tiers suit long history, verify quotas |
| High availability | Enterprise cluster | Single-node OSS 2; Cloud managed by provider | Single-node Core; Enterprise/Clustered/Cloud depend on topology and contract |

### Practical operational items to establish

1. **Data schema:** define measurements/tables, tags/fields, data types, and timestamp precision before connecting devices. In v3, schemas are inferred on write; writing a field with the wrong type once can cause later rejections.
2. **Retention and cost:** size expiration around incident investigation, dashboards, and compliance; estimate total storage, ingest throughput, and backfill needs. Keeping 1-year retention does not make querying an entire year fast.
3. **Time synchronization:** when was the sample measured, what is transit lag to the DB, and what timezone is used? Store timestamps in UTC and convert timezones at the display layer.
4. **Preventing data loss:** size Telegraf buffers/retries appropriately; monitor dropped points, write errors, expiring tokens, storage/backup health, and test restores periodically.
5. **Security:** TLS, least privilege where supported, token rotation, restricted admin access, and never exposing lab port `8181` publicly.
6. **Query performance:** always filter on `time` and meaningful tags, limit projected columns/tables, and avoid unbounded dashboard scans; on Core, monitor file limits and memory.
7. **Alerting:** explicitly define who evaluates thresholds, who sends notifications, anti-flapping/cooldowns, missing-data handling, and notification history. v2 alerting pipelines do not auto-migrate to v3.
8. **Cloud contracts:** monitor usage, quotas, plan retention, schema limits, region, export, and recovery; **pricing/limits can change**, so check current pricing and docs.

## 9. Product selection through scenarios

| Scenario | Priority candidate | Rationale and conditions |
|---|---|---|
| IoT lab or edge gateway, inspecting last few hours, free self-hosting | **InfluxDB 3 Core** | Open source, easy single-node setup, SQL/InfluxQL; evaluate query file limits and backup plan |
| Legacy system running Flux tasks + v2 dashboards, currently stable | **Keep existing OSS 2 or Cloud (TSM) short-term** | Do not move to v3 just for a newer name; plan Flux rewrites before migrating |
| v1 system using InfluxQL/Kapacitor already meeting SLAs | **Continue v1 or evaluate 1 Enterprise** | v1 remains usable; changing engines is a real migration project |
| Large production metrics, 6–12 month history analytics, HA and self-managed infra | **InfluxDB 3 Enterprise** (or **Clustered** if Kubernetes fits) | Historical capability, indexing/compaction, multi-node, and licensing |
| Small team needing Cloud fast, spiky traffic, multi-tenant acceptable | **Cloud Serverless** | Self-service and usage-based; check quotas, v1/v2-compatible APIs, and plan limits |
| Need single-tenant DBaaS with dedicated throughput and resources | **Cloud Dedicated** | InfluxData operates a dedicated cluster; verify API, security, and contract terms |
| Want managed v3 Enterprise experience and native v3 API | **InfluxDB 3 Cloud** | Single-tenant managed counterpart to 3 Enterprise; verify regional availability and plans |

**There is no rule that "v3 is always better than v2" for every project.** Query requirements, existing Flux code, budget constraints, operational ownership, and migration effort govern the choice. Evaluate workloads with real data/traffic, especially when weighing multi-tenant against single-tenant.

### Quick decision flowchart

~~~mermaid
flowchart TD
    A["Choosing storage for metrics / sensors / events"] --> B{"Dependent on Flux tasks or v1 InfluxQL?"}
    B -->|Yes| C["Inventory APIs, queries, alerts before picking a migration path"]
    B -->|No or ready to migrate| D{"Self-operated?"}
    D -->|Yes| E{"Need long historical queries or HA?"}
    E -->|Yes| F["InfluxDB 3 Enterprise / Clustered"]
    E -->|No| G["InfluxDB 3 Core"]
    D -->|No| H{"Want multi-tenant usage-based?"}
    H -->|Yes| I["Cloud Serverless"]
    H -->|No| J["Cloud Dedicated or InfluxDB 3 Cloud"]
~~~

## 10. Checklist when migrating from v1/v2 to v3

**Phase A — Pre-decision inventory**

- Record exact **product name**, server/CLI versions, endpoints, hosting location, data to retain, retention, peak points/sec, and series counts.
- Catalog **InfluxQL/Flux queries**, Flux tasks, checks, notifications, Kapacitor jobs, dashboards, client libraries, Telegraf output plugins, and token permissions.
- Sample live data to inspect measurements, tags, fields, timestamp precision, duplicate key/timestamp overwrites, and field types.

**Phase B — Target design**

- Select the target based on query window width, historical depth, HA/SLA, Cloud model, quotas, and access controls.
- Map `database + retention policy` (v1) or `organization + bucket` (v2) to `database/table` (v3) according to the **target product's** API.
- Rewrite Flux into SQL/InfluxQL. Verify Flux-specific functions, joins, windowing, gap filling, and task scheduling; never treat syntax translation as automatic behavioral equivalence.

**Phase C — Verified cutover**

1. Provision the target environment and scoped tokens; verify connectivity from agents/apps.
2. Test writing a small measurement; check field types, timestamps, series, and query outputs.
3. Backfill historical data in batches with correct precision; avoid unit mix-ups pushing timestamps into the distant past or future.
4. If feasible, run dual-write/reconciliation over a validation window: point counts, aggregated metrics, dashboard latency, missing-data alerts.
5. Cut over clients and dashboards with a rollback plan; only afterward stop legacy write paths and schedule token expiration/revocation.

*Reconciliation example:* over the exact same UTC window and `site/device` set, compare `COUNT`, `MIN`, `MAX`, and `AVG` of temperature, then inspect duplicate/missed events and late-arriving timestamps. Queries on two engines can return different payload shapes, so reconcile business values rather than comparing JSON/CSV strings byte-for-byte.

## 11. Common misconceptions and self-check questions

| Statement | Verdict | Explanation |
|---|---|---|
| “InfluxDB OSS 2 and InfluxDB 3 Core are both open source so they share the same syntax” | **False** | v2 is TSM/Flux/bucket; v3 Core is Arrow/Parquet/SQL/InfluxQL/database |
| “Setting 365-day retention on Core lets one query read all 365 days” | **False** | Retention does not alter Core's default per-query resource/file limit |
| “InfluxDB 3 supports writes via the v2 API, so legacy Flux queries still work” | **False** | Write API compatibility is separate from query language support |
| “Cloud Serverless and 3 Cloud share the same API and tenant model” | **False** | Serverless is multi-tenant via compatibility APIs; 3 Cloud is single-tenant with native v3 APIs |
| “InfluxDB 1 Enterprise and 3 Enterprise are basically the same commercial cluster” | **False** | Different engines, topologies, administration, and query capabilities |
| “InfluxQL can be used on InfluxDB 3” | **True** | Both SQL and InfluxQL are supported; verify InfluxQL feature support on the target edition |

**Exercise 1.** A team runs OSS v2 with 20 Flux tasks and 15 dashboards. They want to migrate to Core in one day because Core is free. What must be clarified?  
**Suggested answer:** catalog all Flux queries and alerting tasks requiring rewrites, measure query span lengths, check Core limits, test with real data/apps, prepare a rollback plan, and allow realistic migration time. Core does not run Flux natively.

**Exercise 2.** An IoT gateway needs to process the last 30 minutes of data, buffer locally during network outages, and sync to central storage. Which product should be tested at the gateway?  
**Suggested answer:** 3 Core for single-node edge, paired with Telegraf buffering/agent and a forwarding pipeline to central storage; verify durability and sync mechanisms rather than expecting Core to provide HA by itself.

**Exercise 3.** An enterprise wants Cloud, SQL queries over one year of data, and isolated resources. Serverless or Dedicated/3 Cloud?  
**Suggested answer:** prioritize evaluating Dedicated or 3 Cloud for their single-tenant model; verify historical depth, required APIs, quotas, throughput, SLAs, and contract terms. Never assume services are identical just because both are "v3".

## 12. Official references

The links below are primary sources to verify product names, APIs, limits, and version behavior before operating:

1. [InfluxData Platform — overview of generations and products](https://docs.influxdata.com/platform/introduction/) and [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/).
2. [Which InfluxDB 3 should I use? — Core/Enterprise/Cloud and API differences](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
3. [InfluxDB 3 Core — SQL/InfluxQL queries and query limits](https://docs.influxdata.com/influxdb3/core/get-started/query/).
4. [InfluxDB 3 Core — `query-file-limit`, Parquet files, and configuration](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
5. [InfluxDB 3 Core — database creation and immutable retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/); [InfluxDB 3 Enterprise — data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
6. [InfluxDB 3 Core — setup/tokens](https://docs.influxdata.com/influxdb3/core/get-started/setup/), [writing data](https://docs.influxdata.com/influxdb3/core/get-started/write/), and [Processing Engine](https://docs.influxdata.com/influxdb3/core/plugins/).
7. [Telegraf → InfluxDB 3 Core: native `influxdb_v3` and `influxdb_v2` compatibility](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/); [output plugins directory](https://docs.influxdata.com/telegraf/v1/output-plugins/).
8. [InfluxDB Cloud Serverless — v3 product and Flux notes](https://docs.influxdata.com/influxdb3/cloud-serverless/) and [Cloud Serverless limits/quotas](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
9. [InfluxDB OSS v2 — checks, notification rules, alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/).
10. [The future of Flux — maintenance mode and migration direction](https://docs.influxdata.com/flux/v0/future-of-flux/).

**Bottom line:** Choose InfluxDB based on **engine generation + API + query language + operational requirements**. Confirm those four attributes before reading commands, picking a client, configuring Telegraf, or signing a Cloud contract.
