# Inventorying Existing Schemas, APIs, SDKs, Queries, Tasks, and Dashboards

## Objectives and Scope

Before migrating InfluxDB versions, you need to build an inventory that can be cross-checked against the running system. The inventory answers six questions:

1. How is data organized: databases, retention policies, buckets, measurements/tables, tags, fields, and timestamps?
2. Which APIs are applications calling, and with what authentication methods and permissions?
3. Which SDKs, drivers, Telegraf plugins, and library versions is the codebase using?
4. Which queries are running, what languages are they written in, and where are they called from?
5. Which scheduled tasks, alerting rules, and data processing pipelines are active?
6. Which dashboards do users or operational systems depend on?

The output of this lesson is a **pre-migration baseline**: a list of assets, dependencies, sources of evidence, owners, and expected compatibility levels. This is a discovery step; no data has been migrated or production configurations changed yet.

Do not write generically "InfluxDB 2" or "InfluxDB 3". Record the exact product, version, edition, and deployment mode. InfluxDB OSS v2, InfluxDB Cloud (TSM), InfluxDB 3 Core, InfluxDB 3 Enterprise, and InfluxDB Cloud Serverless have different API surfaces and capabilities. InfluxData documentation also distinguishes InfluxDB 3 products by deployment model and provided capabilities ([choosing an InfluxDB 3 product](https://docs.influxdata.com/influxdb3/which-influxdb-3/)).

## 1. Capturing the Current State Before Inventorying

Start with an environment identification sheet for each instance or cluster:

| Field | Value to record |
|---|---|
| Product | InfluxDB OSS, Enterprise, or Cloud; if v3, specify Core, Enterprise, Cloud, Cloud Serverless, Clustered, or Cloud Dedicated |
| Version | Full version number, build/release if available |
| Deployment | Single-node, cluster, container, package, VM, Kubernetes, or managed service |
| Address | Host/API URL, port, TLS, proxy, or load balancer |
| Administrative scope | Corresponding organization, database, bucket, cluster, region, or tenant |
| Storage and retention | Engine, data storage location, retention period, deletion rules, and backups |
| Integrations | Telegraf, Grafana, Chronograf, Kapacitor, applications, exporters, agents, and intermediary services |
| Environment | Production, staging, development; technical owner and data owner |
| Capture timestamp | UTC time, operator, tools, and permissions used |

Collect version information from commands/APIs supported by the exact installation. Store the inventory results in a comparable format (CSV, JSON, or version-controlled tables). Do not store secret values of tokens, passwords, private keys, or connection strings containing credentials. Only record credential names/IDs, permission scopes, where they are issued, and where they are used.

If there are multiple nodes, record the version and role of each node. A cluster mid-upgrade may contain multiple versions at the same time; do not take one node's version as representative of the entire cluster.

## 2. Inventorying Schemas and Data

### 2.1. Distinguishing Data Models by Generation

| Concept | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Data container scope | Database | Organization and bucket | Database |
| Retention policy | Retention policy (RP) belonging to a database | Bucket retention period | Database retention period; RP is no longer part of the data model |
| Data unit equivalent to measurement | Measurement | Measurement | Table |
| Data point structure | Measurement, tag set, field set, timestamp | Measurement, tag set, field set, timestamp | Table with time, tag, and field columns |
| Primary query language | InfluxQL | Flux; with InfluxQL compatibility | SQL and InfluxQL; Flux is not officially supported |
| v1 compatibility | Native | v1 compatibility API and DBRP mapping | v1 compatibility API; InfluxQL via compatibility query API |
| Common write API | `/write` | `/api/v2/write` | Native `/api/v3/write_lp`; compatible `/write` and `/api/v2/write` available |

In InfluxDB 1.x, a database can contain multiple retention policies. An RP describes how long data is retained and, depending on edition/cluster configuration, properties such as replication factor and shard-group duration. Measurement, tag set, and RP together affect series identity. The v1 schema consists of database, RP, series, measurement, tag key/value, and field key ([v1 schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/), [v1 glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/)).

In InfluxDB 2.x, an organization is the management scope; a bucket replaces the database/RP pair of the v1 model and has its own retention. When continuing to run InfluxQL queries using the v1 model, a DBRP mapping maps a database-retention policy pair to a bucket. Therefore, you must inventory both buckets and DBRP mappings, not just bucket names ([DBRP mapping](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)).

In InfluxDB 3, a database contains tables; a table is equivalent to a measurement. Columns represent timestamp, tags, and fields. When migrating from v2, a database corresponds to a bucket; when migrating from v1, you must determine how to map a database together with its RP to a target database. RP is no longer part of the v3 data model ([v3 Core manage databases](https://docs.influxdata.com/influxdb3/core/admin/databases/), [v3 schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)).

### 2.2. Attributes to Record for Each Database/Bucket and Measurement/Table

For each database, bucket, or database/RP pair, record:

- Name and ID; owning organization/tenant; environment and owner.
- Current retention, time unit, expired data behavior, shard/replication rules if supported by the version.
- Storage size, write rate, point count over time, oldest/newest timestamp range.
- Write sources: Telegraf input, applications, devices, batch imports, APIs, or other systems.
- Criticality, RPO/RTO requirements, business retention duration, and regulatory requirements.

For each measurement/table, record:

- Name, containing database/bucket, business description, and owner.
- Tag keys, e.g., `host`, `region`, `sensor_id`; value types and observed value ranges.
- Field keys, actual data types, measurement units, meaning, and null/missing behavior.
- Timestamp resolution, timezone convention, write frequency, and time range with data.
- Estimated cardinality/series, tags with high variability, point size, and line protocol samples.
- Queries, tasks, API consumers, and dashboards depending on that measurement/table.

Do not record only the "expected" schema from design documents. Cross-check the actual schema using metadata queries and data samples. A field may have been written with multiple data types at different times; a tag may contain anomalous values; a measurement name in code may differ from the name existing in production.

### 2.3. Checking Schema Changes That Can Cause Migration Failures

InfluxDB 3 has constraints that must be included in the risk register:

- Tag columns of a table are immutable once established; tag order at table creation affects the primary key and storage ordering.
- You cannot use the same name for a tag and a field in the same table when writing through the compatibility API.
- When migrating legacy schemas, audit for tag/field name conflicts, inconsistent data types, table names, special characters, and high-cardinality tags.
- Record the schema mode of the target database if the product supports it. In InfluxDB 3 Core, the default mode is implicit; explicit mode is an Enterprise feature. Do not assume all editions have the same schema declaration capabilities.

These points are described in [v3 compatibility write APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/), [v3 data model](https://docs.influxdata.com/influxdb3/core/get-started/), and [v3 create tables](https://docs.influxdata.com/influxdb3/core/admin/tables/create/).

Retention must be checked separately. In InfluxDB 3 Core, the retention period is set at the database level; by default, data does not expire. Current Core documentation states that `none` is infinite and a value of `0d` makes data no longer queryable, unlike InfluxDB 1.x/2.x where `0d` indicates infinite retention. Core also specifies a practical minimum of `1h`. Do not copy retention values verbatim from older versions without checking the target semantics ([v3 Core data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/)).

### 2.4. Metadata Collection Examples

For InfluxDB 1.x, you can use InfluxQL to list databases, RPs, measurements, tag keys, field keys, and continuous queries. Run the commands using an account with metadata read permissions:

```bash
influx -execute 'SHOW DATABASES'
influx -execute 'SHOW RETENTION POLICIES ON "telegraf"'
influx -execute 'SHOW MEASUREMENTS ON "telegraf"'
influx -execute 'SHOW CONTINUOUS QUERIES'
influx -database 'telegraf' -execute 'SHOW TAG KEYS FROM "cpu"'
influx -database 'telegraf' -execute 'SHOW FIELD KEYS FROM "cpu"'
```

You must run queries for every database and measurement to be inventoried. Do not infer the entire schema from a single sample measurement.

For InfluxDB 2.x, collect organizations, buckets, authorizations, tasks, and dashboards via UI, CLI, or API. For example:

```bash
influx org list
influx bucket list --org "<ORG_NAME>"
influx auth list
influx task list
influx dashboards
```

Use the `GET /api/v2/tasks` API to retrieve the task list; export tasks and dashboards from the UI to JSON to preserve their contents. Dashboards in v2 have a template JSON export feature ([v2 tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/), [v2 export dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/export-dashboard/), [v2 export task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/export-task/)).

For InfluxDB 3 Core, list tables and columns using SQL:

```bash
influxdb3 query --database "<DATABASE_NAME>" --token "<AUTH_TOKEN>" "SHOW TABLES"
influxdb3 query --database "<DATABASE_NAME>" --token "<AUTH_TOKEN>" "SHOW COLUMNS IN <TABLE_NAME>"
```

You can query `information_schema.tables` and `information_schema.columns` via SQL to retrieve metadata. Tables in the `iox` schema are user-created tables; the `system` and `information_schema` schemas contain system metadata. Do not put real tokens into inventory files or shared shell history ([v3 Core list tables](https://docs.influxdata.com/influxdb3/core/admin/tables/list/), [v3 Core query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/)).

## 3. Inventorying APIs and Authentication Mechanisms

Each integration must have its own row, even when multiple applications call the same endpoint.

| Attribute | Information to record |
|---|---|
| Consumer | Name of the service, job, agent, dashboard, or device calling the API |
| Endpoint | Host, port, path, HTTP method, and API version |
| Purpose | Write, read, delete, database/bucket administration, task management, or metadata |
| Payload | Line protocol, Flux, InfluxQL, SQL, JSON, or another format |
| Query parameters | Org, bucket/database, RP, precision, time range, and required parameters |
| Authentication | Basic, token, Bearer, API key, mTLS, or cloud mechanism |
| Permission | Read/write/admin and database, bucket, or organization scope |
| Behavior | Batch size, retry, timeout, response codes, partial write, ordering |
| Frequency and load | Requests/second, points/batch, peak hours, response size |
| Evidence | Logs, traces, source code, deployment configs, or API gateway |

Common endpoints and important differences:

| Generation | Write data | Query data | Notes |
|---|---|---|---|
| v1 | `POST /write` | `GET/POST /query` with InfluxQL | v1 API uses database and precision; `/query` also accepts InfluxQL admin commands |
| v2 | `POST /api/v2/write` | `POST /api/v2/query` with Flux | Writes by org/bucket and token; has v1 compatibility API |
| v3 Core | Native `POST /api/v3/write_lp` | Native SQL `/api/v3/query_sql`; v1-compatible InfluxQL `/query` | Has v1 and v2 compatible write endpoints; do not assume all v2 APIs are supported |

References: [v1 HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/), [v2 API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/), [migrating v1/v2 workloads to v3 Core](https://docs.influxdata.com/influxdb3/core/get-started/migrate-from-influxdb-v1-v2/), [v3 Core API](https://docs.influxdata.com/influxdb3/core/api/).

### 3.1. Distinguishing Native APIs from Compatibility APIs

InfluxDB 2 has v1 compatibility endpoints such as `/write` and `/query`. InfluxQL on v2 requires DBRP mappings to map v1 database/RP to a bucket. The compatibility API on v2 has limitations: InfluxQL `INTO` is not supported and InfluxQL database administration commands are not supported (exceptions noted in documentation include `DELETE` and `DROP MEASUREMENT`). Therefore, an application that "can still connect" does not prove all of its operations are compatible ([v1 compatibility API on v2](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)).

InfluxDB 3 Core has v1 `/write` and v2 `/api/v2/write` compatibility write endpoints; both accept line protocol. The v1 compatibility query API `/query` uses InfluxQL. For new workloads, documentation recommends using the native write API `/api/v3/write_lp`. Compatibility writes on Core have differences that must be tested: a batch is rejected entirely if a single line is invalid; `accept_partial` does not change this behavior; tag columns in a table are immutable and tags/fields cannot share the same name. Therefore, do not label an API as "compatible" while ignoring the semantics of each endpoint ([v3 Core compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)).

For each API, explicitly document whether the client uses only compatible behavior or depends on a legacy administrative feature. For example, code that only writes line protocol can continue running through the compatibility endpoint, whereas code that creates databases, alters retention policies, or queries with Flux may need changes.

### 3.2. Inventorying Tokens and Permissions

List every token or credential using safe metadata:

- ID/name/description, owning person or service, creation date, and where it was issued.
- Read/write/admin permissions; organization, bucket, or database scope.
- Applications and secret stores referencing that credential.
- Rotation/revocation procedures and dependencies when the credential expires.
- Whether it uses Basic auth, v1 username/password, v2 token, or v3 Bearer token.

Do not copy secrets into the inventory table. In InfluxDB OSS v2 starting from 2.9.0, token hashing is enabled by default; once tokens are hashed, the original token string cannot be recovered from data on disk. If active tokens must be preserved across an upgrade, identify and securely store any plaintext values still needed before upgrading ([v2 API and token hashing](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)).

## 4. Inventorying SDKs, Drivers, and Agents

Find all client libraries in source code and dependency manifests: Go modules, npm packages, Python requirements/lockfiles, Maven/Gradle, .NET packages, container images, and deployed binaries. Record both the declared version and the actual resolved dependency version.

| Group | What to verify |
|---|---|
| InfluxDB v1 client | Library version, v1 endpoints called, how username/password/token is passed, batch and precision support |
| InfluxDB v2 client | Library version, which `/api/v2` operations are used, org/bucket, token, and query language |
| InfluxDB 3 client | Client version, HTTP API used for writes, and Flight client/Arrow Flight RPC used for queries |
| Telegraf | Agent version, inputs/processors/aggregators, output plugins, serializer, interval, buffer, and retry |
| Drivers/BI | Flight SQL, Grafana datasource, Chronograf, Superset, Power BI, or custom connectors |
| Admin tools | CLI, migration/import tools, backup scripts, deploy scripts, and automation |

InfluxData documentation clearly distinguishes clients: v1 client libraries use the v1.7 API and are fully compatible with InfluxDB 1.5+; v2 client libraries use `/api/v2` endpoints; v3 client libraries use HTTP APIs for writes and Flight clients to run SQL/InfluxQL. These are distinct paths, so read, write, and administration functions of each library must be tested separately ([v3 Core client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/)).

For Telegraf, record the exact output plugin name:

- `outputs.influxdb`: InfluxDB v1.x target.
- `outputs.influxdb_v2`: InfluxDB v2.x target.
- `outputs.influxdb_v3`: InfluxDB v3.x Core/Enterprise target; this plugin requires Telegraf 1.38.0 or later.

When writing to InfluxDB 3 with legacy configurations, v1/v2 plugins can use the compatibility API; new workloads should evaluate the v3 plugin. Record the sanitized configuration, Telegraf and plugin versions, source inputs, data-transforming processors, target outputs, serializer, batch settings, flush interval, retry, and secret store ([Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/), [configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)).

An SDK listed as "supports v3" still needs verification of which operations the application actually invokes. For example, an application might use a v1 client to write but use a separate query API to read; a successful write does not prove querying, deleting data, or managing buckets or tokens also works.

## 5. Inventorying Queries

Every query should be identified and linked to where it is used. Sources can be repositories, stored tasks, dashboard cells, notebooks, scripts, backend applications, alerts, or queries run manually in the UI.

Fields to store:

| Field | Meaning |
|---|---|
| Query ID/name | Stable ID or team-assigned name |
| Content | Sanitized query, or path to source file |
| Language | InfluxQL, Flux, SQL, Flight SQL, or BI tool language |
| Source | API, SDK, dashboard, task, notebook, CLI, or user |
| Input | Database/bucket/table, tag filters, parameters, and time range |
| Output | Fields, aliases, group keys, timestamp, and result format |
| Frequency | Ad hoc, every dashboard refresh, per minute, per hour, or batch |
| Cost | Execution time, points read/returned, timeout, load, and concurrency |
| Dependencies | SDK, token, dashboard cell, task, service, or downstream consumer |
| Owner | Responsible team and criticality level |
| Conclusion | Keep as-is, compatibility, rewrite, replace, or retire |

### 5.1. Recording Language and Conversion Feasibility

- **InfluxDB 1.x:** InfluxQL is the primary query language. Inventory read statements, administrative statements, and `SELECT ... INTO` statements; do not save only the SELECT statements displayed on dashboards.
- **InfluxDB 2.x:** Flux is the common data processing language via `/api/v2/query`. InfluxQL can still be used via the compatibility API if DBRP mappings are correct. InfluxDB OSS/Enterprise v1.8+ can also support Flux when enabled; therefore confirm the exact version and configuration rather than relying only on a "v1" label.
- **InfluxDB 3.x:** SQL and InfluxQL are supported; Flux is not officially supported on InfluxDB 3 products. If a v2 workload depends on Flux, build a conversion list to SQL or InfluxQL. InfluxDB 2 OSS remains supported for workloads that require Flux. For InfluxDB 3 Core, current documentation notes a query range limit of roughly 72 hours; check limits according to the exact target product and version, and do not apply Core numbers to Enterprise or other services.

Sources: [choosing product and v1/v2/v3 differences](https://docs.influxdata.com/influxdb3/which-influxdb-3/), [querying InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/), [InfluxQL on v2](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).

### 5.2. Easily Overlooked Query Details

When converting queries to another language, explicitly record:

- Time window rules: `GROUP BY time()`, `range()`, window, offset, timezone, and inclusive/exclusive bounds.
- How tag grouping, data pivoting/reshaping, joins, unions, fill/interpolation, nulls, and missing fields work.
- Aggregate functions, selectors, derivative/rate, moving average, downsampling, and counter reset handling.
- Sort order, row limits, pagination, aliases, data types, and timestamp precision.
- Dynamic parameters, dashboard variables, datasource macros, and identifier escaping.
- Queries with side effects or writing results to another measurement/bucket.
- Result differences when there is no data, late-arriving data, duplicate timestamps, or queries spanning multiple shards.

For critical queries, save a test dataset and baseline results: the same time range, precision, timezone, and rounding rules. During conversion, compare row counts, timestamps, values, grouping, and acceptable error tolerances. A query that runs without error can still return different results due to time window semantics or data types.

## 6. Inventorying Tasks, Schedules, and Alerts

The word "task" can refer to different mechanisms. Record the actual type, because InfluxDB generations do not share the same scheduler.

### 6.1. InfluxDB 1.x: Continuous Queries and Kapacitor

A Continuous Query (CQ) is an InfluxQL query executed periodically by InfluxDB on real-time data that writes results into a target measurement. For each CQ, record the name, database, query statement, aggregate functions, source/target measurements, `GROUP BY time()`, interval/resample, execution time, retention policy, and operational history ([InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)).

Kapacitor is a separate component for stream processing, alerting, and TICKscript-based workflows. Inventory each TICKscript task individually: nodes, window, group-by, database/RP, output, handler, alert endpoints, schedule, and retry configuration. Do not lump Kapacitor tasks into CQs just because they produce similar results. Kapacitor documentation notes that CQs and TICKscripts may choose different timestamp boundaries (InfluxDB uses tMin, Kapacitor uses tMax), so post-conversion result testing is mandatory ([Kapacitor and Continuous Queries](https://docs.influxdata.com/kapacitor/v1/guides/continuous_queries/)).

### 6.2. InfluxDB 2.x: Flux Tasks and Monitor/Alert

A v2 task is a Flux program scheduled to process or transform data periodically. For each task, record ID, name, active/inactive state, owner, organization, Flux source, interval/cron schedule, offset, read/write buckets, token and permissions, run history, error logs, and side effects. You can retrieve the list via `GET /api/v2/tasks`, CLI, or UI; export each task to JSON to preserve the original source prior to migration ([v2 tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/), [v2 manage tasks](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/)).

Separately record checks, notification rules, endpoints, and handlers from Monitor & Alert. They may depend on tasks, buckets, tokens, or notification delivery services. Do not treat every check as a standalone Flux task, and do not omit alert delivery configurations simply because tasks have been exported.

### 6.3. InfluxDB 3.x: Identifying the Right Target Mechanism

There is no official Flux support in InfluxDB 3; therefore, v2 Flux tasks must be evaluated for rewriting. InfluxDB 3 Enterprise has a Processing Engine with Python plugins triggered on data writes, scheduled intervals, or HTTP requests. This is a different execution model from Flux tasks; source code, triggers, permissions, Python dependencies, caches, error handling, and operations must be redesigned ([v3 Enterprise Processing Engine](https://docs.influxdata.com/influxdb3/enterprise/plugins/), [Processing Engine API](https://docs.influxdata.com/influxdb3/enterprise/api/processing-engine/)).

Do not assume every v3 edition has the Processing Engine. For example, product documentation notes that Cloud Serverless does not have the Processing Engine. For Core, Cloud, Clustered, or Cloud Dedicated, verify features in the documentation for the exact deployed edition and version. If there is no equivalent scheduler/task engine, record an alternative such as an external scheduler, worker service, or separate automation system; do not mark a task as migrated just because its query has been rewritten.

## 7. Inventorying Dashboards and the Visualization Layer

Dashboards often simultaneously depend on queries, datasources, credentials, variables, time ranges, refresh intervals, and access permissions. Inventory by each dashboard and each cell/panel.

Fields to record:

- Dashboarding product: Grafana, Chronograf, InfluxDB 2 UI, InfluxDB 3 Explorer, or another BI tool.
- ID, name, URL, folder, owner, viewer groups, sharing permissions, and environment.
- Export/template JSON files, tool version, export date, and checksum if needed.
- List of cells/panels; queries and languages; datasources; databases/buckets/tables.
- Variables, dashboard parameters, template variables, annotations, thresholds, units, legends, and transforms.
- Default time range, refresh interval, timezone, auto-refresh, and cell-specific time ranges.
- Alert rules, notification channels, runbook links, and on-call operators.
- Usage count, critical dashboards, duplicate dashboards, or obsolete dashboards.

By generation:

- **v1:** Dashboards typically live in Chronograf or Grafana. Record datasources, InfluxQL queries, template variables, Kapacitor alerts, and authentication methods.
- **v2:** Dashboards exist in the InfluxDB UI. Export dashboards as template JSON before changing environments. Record Flux/InfluxQL queries and the buckets/tokens used by dashboards.
- **v3:** InfluxDB 3 Explorer has a cell-grid dashboard; each cell runs a query and displays a chart or table. Explorer supports dashboard import/export and Grafana dashboard JSON. InfluxDB 3 Core can also use external tools like Grafana, Superset, or Chronograf; therefore explicitly record whether a dashboard belongs to Explorer or an external product ([Explorer dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/), [visualization in Core](https://docs.influxdata.com/influxdb3/core/visualize-data/)).

Do not conclude a v2 dashboard will import cleanly into Explorer simply because both use JSON format. Test importing in a staging environment and verify query language, datasource mapping, variables, panel types, thresholds, annotations, permissions, and links. A dashboard that imports successfully but whose cells fail because they use Flux is still an incomplete migration.

## 8. Building the Asset Registry and Dependency Graph

Split the catalog into tables with stable IDs, then link by ID rather than matching by name alone.

### 8.1. Environment and Schema Table

| asset_id | source_version | database/bucket | RP | measurement/table | owner | retention | evidence |
|---|---|---|---|---|---|---|---|
| DATA-001 | v1.x | telegraf | autogen | cpu | platform | 30d | SHOW MEASUREMENTS, schema export |
| DATA-002 | v2.x | telemetry | — | device_status | IoT | 90d | bucket metadata, line protocol sample |

The examples only illustrate column structure. During real inventorying, replace with values read from the system; do not guess owners, retentions, or asset names.

### 8.2. API and SDK Table

| asset_id | consumer | endpoint/API | client + version | auth scope | operation | target assessment |
|---|---|---|---|---|---|---|
| API-001 | metrics-writer | POST /write | v1 client x.y | write database | batch write | compatibility test |
| SDK-001 | telemetry-api | v2 client x.y | token read/write bucket | write + query | verify each operation |

### 8.3. Query, Task, and Dashboard Table

| asset_id | type | source/language | schedule or trigger | dependencies | owner | conclusion |
|---|---|---|---|---|---|---|
| QRY-001 | Query | Flux | dashboard refresh | bucket telemetry | observability | rewrite SQL/InfluxQL |
| TASK-001 | Task | Flux task | every 5m | QRY-001, bucket raw/rollup | data platform | redesign trigger |
| DASH-001 | Dashboard | Explorer/Grafana | refresh 1m | QRY-001, datasource | SRE | import and test panels |

### 8.4. Dependency Diagram

Represent relationships along the flow from source to consumer:

```mermaid
flowchart TD
    A[Telegraf / applications / sensors] --> B[Write APIs and SDKs]
    B --> C[Database / bucket]
    C --> D[Measurement / table and schema]
    D --> E[Queries]
    E --> F[Tasks / scheduled processing]
    E --> G[Dashboards / panels]
    F --> H[Result measurements / tables]
    H --> G
    F --> I[Alerts / notifications]
    G --> J[Operators / applications]
    I --> J
```

For each edge, store evidence: configurations, query source, logs, traces, dashboard exports, task JSON, or runtime observations. The diagram is only a summary; the ID-indexed catalog is the primary source of truth.

## 9. Classifying Compatibility and Risk Levels

After inventorying, assign a conclusion to each asset:

| Label | Meaning | Example |
|---|---|---|
| DIRECT | Can be reused according to target version documentation; smoke test still required | A line protocol write configuration using a supported endpoint |
| COMPAT | Uses a compatibility endpoint or adapter | v1 client writing via `/write` on InfluxDB 3 |
| REWRITE | Must change query, code, or schema | Flux query/task converted to SQL or InfluxQL |
| REPLACE | Must use a different component | Kapacitor/TICKscript moved to an appropriate scheduler or Processing Engine |
| RETIRE | No remaining consumers or confirmed deprecated by owner | Legacy dashboard with no users |
| UNKNOWN | Missing evidence or unclear owner | Endpoint appearing only in old logs |

Assess risk across at least the following dimensions:

- **Schema:** tag/field conflicts, data types, tag cardinality, tag ordering, database/table renaming, and retention.
- **API:** non-existent endpoints, different query languages, auth schemes, permissions, response formats, partial writes, and retries.
- **SDK:** legacy clients, drivers lacking API/Flight support, serialization or timestamp precision changes.
- **Query:** different semantics, non-equivalent functions, time boundaries, timezones, nulls, grouping, joins, and performance.
- **Task:** execution schedules, latency, execution order, idempotency, backfill, side effects, retries, and alerts.
- **Dashboard:** non-running panels/queries, variable mappings, datasources, permissions, refresh, and annotations.
- **Operations:** backup/restore, rollback, monitoring, logs, quotas, retention, and runbooks.

Prioritize by business impact and recovery difficulty, not just asset count. A small task writing aggregated data for financial reporting may be more critical than many rarely viewed dashboards.

## 10. A Repeatable Inventory Process

1. **Lock scope:** identify instance, cluster, edition, version, environment, snapshot timestamp, and responsible owner.
2. **Collect runtime metadata:** list databases/buckets, RPs/retentions, measurements/tables, tags/fields, tasks, token metadata, and dashboard IDs.
3. **Collect configurations and source:** read Telegraf configs, application settings, dependency manifests, query files, task sources, dashboard exports, and datasource definitions.
4. **Two-way reconciliation:** compare what exists at runtime against repository configurations. Record assets only in runtime and assets declared in code that are no longer running.
5. **Map relationships:** connect schemas to writers, queries, tasks, dashboards, alerts, and consumers. Identify shared assets.
6. **Classify compatibility:** assign DIRECT, COMPAT, REWRITE, REPLACE, RETIRE, or UNKNOWN; record rationale and documentation references.
7. **Estimate testing:** select representative queries, sample data, critical tasks, and critical dashboards to build a comparison baseline.
8. **Review with owners:** confirm purpose, retention, SLA, access permissions, schedules, and assets planned for retirement.
9. **Freeze the inventory:** store the snapshot, capture date, tools, operator, and required checksums/exports. Any changes after the snapshot must be logged.

An inventory run should not rely solely on manual UI clicks. Prefer repeatable API/CLI commands, store timestamped outputs, and preserve export files. However, still review the UI for dashboards, tasks, or configurations not completely listed by a single API.

## 11. Example: Assessing a Workload Before Migrating from v2 to v3

Suppose a system has a `telemetry` bucket, a `temperature` measurement, a Flux task computing 5-minute averages, and a dashboard displaying temperature by plant.

**Source inventory:**

- Schema: `telemetry` bucket, 90-day retention; `temperature` measurement; tags `plant`, `sensor_id`; float field `value`; nanosecond timestamp.
- Writer: Telegraf `outputs.influxdb_v2`, writing line protocol every 10 seconds.
- API: `POST /api/v2/write`, token with bucket write permission.
- Query: Flux filtering by `plant`, `range()`, aggregating mean over 5-minute windows.
- Task: Flux task running every 5 minutes, writing results to an aggregated bucket/measurement.
- Dashboard: v2 dashboard with three panels using Flux queries, `plant` variable, refreshing every minute.
- Owner: IoT team owns the writer; operations team owns the dashboard.

**Assessment if target is InfluxDB 3 Enterprise:**

1. The source bucket maps to a target database; the `temperature` measurement becomes a table. Confirm tags/fields, data types, tag ordering, and retention period before writing.
2. Telegraf can temporarily use the v2 compatibility output if configuration and plugin version match; afterwards evaluate switching to `outputs.influxdb_v3` and the native write API.
3. Flux queries must be converted to SQL or InfluxQL. Compare 5-minute average results, window timestamps, late-arriving point handling, and missing-data cases.
4. Flux tasks do not automatically become Processing Engine plugins. If choosing the Processing Engine, rewrite in Python, configure a scheduled trigger, install dependencies, and verify read/write permissions. If choosing an external scheduler, document where it runs, its schedule, retries, and monitoring.
5. Dashboards must be exported first, then imported into Explorer or rebuilt on the chosen tool; map databases, queries, variables, and panels. Verify every panel using the new queries.
6. Test writers, queries, tasks, and dashboards against the same time range of data; cross-check row counts, timestamps, values, latency, alerts, and performance.

This example illustrates why the inventory must cover all six groups. Migrating only the schema while leaving out tasks or dashboards breaks part of the workload's functionality.

## 12. Inventory Completion Criteria

An inventory is ready for handoff when:

- Version, edition, and deployment of every source/target have been accurately identified.
- Every critical database, bucket, RP, and measurement/table has an owner and metadata.
- Writers, API endpoints, SDKs/drivers, Telegraf plugins, and authentication mechanisms have been listed.
- Every critical query has its content or source location, language, consumers, and baseline.
- Every CQ, Kapacitor task, Flux task, check, notification rule, and trigger has a dedicated record.
- Critical dashboards have IDs, owners, export files, queries/datasources, and sharing permissions.
- A dependency diagram, compatibility conclusions, and an UNKNOWN list with assigned owners exist.
- No plaintext secrets appear in inventory artifacts.
- Snapshots are timestamped and reproducible/auditable.

If the owner of an endpoint, query, task, or dashboard is unknown, keep it as UNKNOWN and track down the owner. Do not unilaterally mark it RETIRE just because no activity appeared in a short log window. Only the owner or strong operational evidence can confirm an asset is no longer needed.

## Official References

- [InfluxDB 1.x: schema and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/)
- [InfluxDB 1.x: HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/)
- [InfluxDB 1.x: InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/)
- [Kapacitor: Continuous Query engine and TICKscript](https://docs.influxdata.com/kapacitor/v1/guides/continuous_queries/)
- [InfluxDB 2.x: API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/)
- [InfluxDB 2.x: DBRP mapping](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)
- [InfluxDB 2.x: Tasks API](https://docs.influxdata.com/influxdb/v2/api/tasks/)
- [InfluxDB 2.x: export dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/export-dashboard/)
- [InfluxDB 2.x: export task](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/export-task/)
- [InfluxDB 3: choosing edition and version differences](https://docs.influxdata.com/influxdb3/which-influxdb-3/)
- [InfluxDB 3 Core: data model and schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
- [InfluxDB 3 Core: compatibility write APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
- [InfluxDB 3 Core: client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/)
- [InfluxDB 3 Core: query data](https://docs.influxdata.com/influxdb3/core/get-started/query/)
- [InfluxDB 3 Enterprise: Processing Engine](https://docs.influxdata.com/influxdb3/enterprise/plugins/)
- [InfluxDB 3 Explorer: dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/)
- [Telegraf: output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/)
