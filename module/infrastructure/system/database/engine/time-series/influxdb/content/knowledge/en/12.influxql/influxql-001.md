# InfluxQL Support Scope and Generational Differences

> **Chapter:** InfluxQL. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains to what extent an InfluxQL query can run on InfluxDB 1.x, 2.x, and 3.x, through which endpoint, on which data model, and with what limitations. The focus is on **support scope and generational compatibility**, not on re-teaching the entire InfluxQL syntax or diving deep into Flux/SQL.

## 1. Why Can the Same InfluxQL Statement Run in One Place and Fail in Another?

A legacy dashboard sends:

```sql
SELECT MEAN("temperature_c")
FROM "sensors"."autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

On InfluxDB OSS 1.x, this is a native InfluxQL query: the database is `sensors`, the retention policy is `autogen`, and the measurement is `room_temp`. When moving to InfluxDB OSS 2.x, data resides in a **bucket**; the query can still run through the v1 compatibility API if the database/retention policy in the query is mapped to a bucket using a **DBRP mapping**. However, administrative statements such as `CREATE DATABASE`, `GRANT`, or `SELECT INTO` are not fully supported in that compatibility layer.

On InfluxDB 3 Core, InfluxQL continues to exist to support legacy workloads, but databases and tables are organized differently; some metaqueries/series syntax are not yet implemented, and Core's query time range limit is also different. InfluxDB 3 has SQL as its primary query language; Flux is no longer officially supported.

Therefore, **"having InfluxQL" does not mean "every InfluxQL 1.x statement works the same way as before"**. You must simultaneously identify the version, edition/service, data model, endpoint, and feature support list.

### Learning Objectives

After this lesson, you will be able to:

- Explain that InfluxQL is a time-series query language, distinct from general-purpose relational SQL.
- Identify native InfluxQL in InfluxDB 1.x and the optional role of Flux starting in 1.8.
- Describe InfluxDB 2.x's InfluxQL compatibility layer, DBRP mappings, and restricted statements.
- Differentiate InfluxDB 3 Core, Enterprise, and Cloud in terms of APIs/query languages; understand Core-specific limitations.
- Choose the appropriate endpoint, client, and language for metrics, sensors, events, and dashboards.
- Plan testing/migration so you do not confuse syntax errors with DBRP, permission, or unsupported-feature errors.

## 2. What Is InfluxQL and What Model Was It Designed For?

InfluxQL (Influx Query Language) is a SQL-like query language designed specifically for time-series data in InfluxDB. It includes concepts such as measurement, field, tag, timestamp, time range, windowed aggregation, and metadata queries. Its SQL-like appearance helps users familiar with SELECT, WHERE, and GROUP BY, but InfluxQL **is not general-purpose SQL** and should not be assumed to have all the capabilities of a relational database management system.

Example querying one hour of sensor data:

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Meaning:

- `FROM` selects the measurement (on 3.x, the corresponding table).
- `WHERE` limits the time range and data dimensions.
- `MEAN()` computes the average of the field within each group.
- `GROUP BY time(5m)` buckets points into 5-minute windows.
- Tag `site` splits the results by location.

The core difference between generations does not lie in uppercase `SELECT` or function names. It lies in the **data model and execution surface**:

| Component | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| High-level storage unit | Database + retention policy (RP) | Bucket (combines database and RP) | Database |
| Measurement | Measurement | Measurement in a bucket | Table |
| Primary query language | InfluxQL | Flux in the v2 API/query experience; InfluxQL via compatibility | SQL; InfluxQL for time-series/legacy workloads |
| Familiar InfluxQL API | `/query` | `/query` v1 compatibility | `/query` compatibility and native `/api/v3/query_influxql` |
| Administrative capability via InfluxQL | Broad under the 1.x model | Very limited | Implementation-dependent; do not treat as a 1.x admin language |

## 3. InfluxDB 1.x: InfluxQL as the Native Language

### 3.1. Native Scope

In InfluxDB OSS/Enterprise 1.x, InfluxQL is the native query language. The `influx` CLI opens the InfluxQL shell; the HTTP query API `/query` accepts the query via the `q` parameter and the database via `db`. Operators use InfluxQL to:

- Read data points: `SELECT`, filtering by field/tag/time, aggregates, selectors, `GROUP BY time()`.
- Explore schema: `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW FIELD KEYS`, `SHOW SERIES`.
- Manage data according to the deployment's capabilities and permissions: `CREATE DATABASE`, `CREATE RETENTION POLICY`, `DROP`, `DELETE`.
- Transfer/write query results within the same InfluxDB instance using `SELECT ... INTO` where appropriate.
- Declare continuous queries (CQs) to downsample/roll up data on a schedule.
- Manage users/permissions with the corresponding statements if authentication is enabled and the identity has privileges.

Administrative/deletion commands have data impact; do not run them in a production shell just to "test syntax." User permissions and server configuration may restrict actual commands.

### 3.2. Endpoints and CLI

Example querying via CLI:

```bash
influx -host localhost -port 8086
```

In the shell:

```sql
USE "sensors"
SELECT MEAN("temperature_c")
FROM "autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Example calling the v1 HTTP API:

```bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "autogen"."room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

If authentication is enabled, requests must provide credentials according to the server configuration. Do not put real passwords into shell history or logs.

### 3.3. Flux Appearing in 1.x Does Not Make InfluxQL Disappear

Starting in **InfluxDB 1.8+**, Flux is packaged with the server but **disabled by default**; it can be enabled with `flux-enabled = true` under `[http]` in `influxdb.conf`. Flux in 1.8+ is an additional query option, with a read-only implementation that does not write data back to InfluxDB. InfluxQL remains the native language and continues to be widely used.

You should not conclude "InfluxDB 1.x only has InfluxQL" if working with 1.8+; nor should you conclude "Flux is always ready" if the endpoint is not enabled. Check the actual version and configuration before choosing a client/query language.

## 4. InfluxDB 2.x: InfluxQL as a Compatibility Layer Over the Bucket Model

### 4.1. Why Is DBRP Mapping Needed?

InfluxQL was designed for the 1.x data model:

```text
database + retention policy + measurement
```

InfluxDB 2.x uses buckets instead of databases and RPs. To keep using InfluxQL, the system creates a mapping:

```text
DBRP (database + retention policy)  ─────►  bucket
```

Example:

| InfluxQL name | Actual bucket |
|---|---|
| `sensors.autogen` | `bucket-sensors-prod` |
| `sensors.archive` | `bucket-sensors-archive` |

Legacy queries still write `sensors.autogen.room_temp`, but the server uses the mapping to locate the corresponding bucket. If the mapping is missing or wrong, the error can look as if the measurement does not exist even though the data is in the bucket.

### 4.2. Checking and Creating DBRP Mappings

With InfluxDB OSS 2.10, use the `influx` CLI:

```bash
influx v1 dbrp list
```

Create a mapping for an unmapped bucket:

```bash
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id BUCKET_ID \
  --default
```

`BUCKET_ID` must be replaced with the actual bucket ID; the CLI requires an organization and a token with mapping administration permissions. A single DBRP combination maps to only one bucket. Do not use example names as real IDs.

In some cases, InfluxDB 2.10 creates mappings automatically:

- Writing through the v1-compatible `/write` endpoint.
- Upgrading from InfluxDB 1.x to 2.10 following the supported procedure.
- Creating a bucket with a virtual DBRP mapping.

Virtual DBRP mappings are read-only; if you need to change a mapping, create an explicit mapping. Even when the system auto-creates mappings, you should still run `influx v1 dbrp list` to confirm the exact database/RP/bucket rather than guessing by name.

### 4.3. V1-Compatible InfluxQL API

In InfluxDB 2.x, InfluxQL queries go through the **`/query` compatibility endpoint**, not the Flux `/api/v2/query` endpoint.

```bash
curl --get 'http://localhost:8086/query' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'rp=autogen' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

`db` and `rp` identify the DBRP mapping; `q` is the URL-encoded InfluxQL query. The endpoint returns JSON by default; you can request CSV with the `Accept: application/csv` header. The token must have read permission on the target bucket.

InfluxDB 2.x also provides a compatible InfluxQL shell:

```bash
influx v1 shell
```

Key point to remember: **`/api/v2/query` is the Flux query API**, whereas **`/query` is the InfluxQL compatibility API**. Sending InfluxQL to the Flux endpoint or sending a Flux script to `/query` is a protocol mismatch, not a query syntax bug.

### 4.4. Supported InfluxQL Statement Set in OSS 2.x

According to the current InfluxDB OSS 2.x support matrix, the statement set includes:

| Statement | Status | Practical meaning |
|---|---|---|
| `SELECT` | Supported, **read-only** | Query data from a bucket that has a DBRP mapping |
| `SHOW DATABASES` | Supported | List compatible database names |
| `SHOW SERIES` | Supported | Explore series |
| `SHOW MEASUREMENTS` | Supported | List measurements |
| `SHOW TAG KEYS` / `SHOW FIELD KEYS` | Supported | Explore tag/field keys |
| `SHOW SERIES EXACT CARDINALITY` | Supported | Query exact cardinality as supported by the version |
| `SHOW TAG KEY CARDINALITY` / `SHOW FIELD KEY CARDINALITY` | Supported | Key cardinality statistics |
| `EXPLAIN ANALYZE` | Supported | Analyze query plan/execution |
| `DELETE` | Supported, **deletes data** | Do not treat as a normal read query |
| `DROP MEASUREMENT` | Supported, **deletes data** | Destructive operation |
| `SELECT INTO` | Not supported | Cannot use InfluxQL to write query results to another measurement |
| `CREATE`, `ALTER` | Not supported | Manage buckets/resources via v2 API/UI/CLI |
| `GRANT`, `REVOKE`, `KILL` | Not supported | Use v2 authorization/API and administrative tools |
| `SHOW SERIES CARDINALITY` | Not supported | Use supported metaqueries or appropriate tools |
| Other `DROP` statements | Limited support | Do not assume every 1.x `DROP` variant runs |

Two important exceptions: `DELETE` and `DROP MEASUREMENT` can still delete data, while `SELECT` is read-only. Therefore, calling the compatibility API "completely read-only" is inaccurate.

### 4.5. Flux Remains the Primary Choice in 2.x

InfluxDB OSS 2.x uses Flux as the primary query language in `/api/v2/query`, Data Explorer, and many tasks/processing workflows. InfluxQL serves as a bridge for legacy dashboards, clients, and applications. The two languages do not share the same endpoint and do not have the same feature set.

If a new application needs multi-table/multi-source joins, complex data transformations, or Flux workflows, design it around the 2.x Flux API instead of forcing the query into InfluxQL. If you are maintaining an InfluxDB 1.x system and want an incremental upgrade, the compatibility endpoint helps preserve part of your legacy queries during the transition.

## 5. InfluxDB 3.x: InfluxQL Remains Available, but SQL Is the Primary Language

### 5.1. 3.x Product Scope

InfluxDB 3 products currently support **SQL and InfluxQL**. Flux is not officially supported on 3.x products. The API surface varies by product:

| Product | Query languages | API/compatibility notes |
|---|---|---|
| InfluxDB 3 Core | SQL and InfluxQL | Has native v3 query APIs and v1 compatibility endpoints |
| InfluxDB 3 Enterprise | SQL and InfluxQL | Native v3 APIs; targets multi-node/HA production deployments |
| InfluxDB 3 Cloud | SQL and InfluxQL | Managed, built on Enterprise; has native v3 APIs |
| InfluxDB Cloud Serverless | SQL and InfluxQL | Uses v1/v2 compatibility endpoints; no native v3 write API |
| InfluxDB Cloud Dedicated / Clustered | SQL and InfluxQL | Check the API surface and feature matrix of the specific service/version |

Do not assume that every product named "InfluxDB 3" shares the exact same endpoints, query limits, administrative features, or operational model. Check the specific product before selecting a client.

### 5.2. How Is the 1.x Data Model Mapped?

InfluxQL 1.x uses three components:

```text
database + retention policy + measurement
```

In InfluxDB 3 Core, the mapping to the data model is:

```text
database 1.x + retention policy 1.x  ─►  database 3
measurement 1.x                       ─►  table 3
```

Therefore, when querying InfluxQL on 3.x:

- `FROM` still points to the legacy measurement name, but the corresponding physical object is a table.
- There is no separate RP per the 1.x model in the query target; legacy DBRPs are consolidated into databases.
- Database and table names must be determined according to the 3.x migration/ingest process, rather than blindly concatenating `db.rp.measurement` as if the engine were still 1.x.

Example query on InfluxDB 3 Core:

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Select the database via CLI/API instead of relying on 1.x RP qualifiers:

```bash
influxdb3 query \
  --database sensors \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

### 5.3. InfluxDB 3 Query APIs

InfluxDB 3 provides native endpoints:

- `GET`/`POST /api/v3/query_influxql` to run InfluxQL.
- `GET`/`POST /api/v3/query_sql` to run SQL.

Requests specify the database (`db`) and query (`q`). Example:

```bash
curl --get 'http://localhost:8181/api/v3/query_influxql' \
  --header 'Authorization: Bearer DATABASE_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h'
```

The v1-compatible `/query` endpoint is still available in Core to support legacy clients/integrations. For the compatibility endpoint, InfluxDB 3 requires a token; you can use `Authorization: Bearer` or `Authorization: Token`. If an older client only supports Basic auth, InfluxDB 3 checks the password portion as the token and ignores the username. Do not confuse a 1.x user password with a real account password in 3.x.

### 5.4. InfluxQL Limitations in InfluxDB 3 Core

InfluxQL is being re-architected to run on the 3 storage engine; this work is ongoing. You must not treat the full InfluxDB 1.x feature set as available in Core.

According to the current InfluxDB 3 Core feature support documentation:

- `SLIMIT` and `SOFFSET` are not yet supported.
- Metaqueries such as `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW SERIES`, `SHOW TAG KEYS`, `SHOW TAG VALUES`, `SHOW FIELD KEYS`, and cardinality metaqueries are listed as unsupported.
- Some functions and query variants are still under implementation; check the feature support table instead of assuming a function name appearing in a reference means the running release supports every combination.
- The query time range of **Core** is currently limited to approximately 72 hours (for both recent and historical data) per current Core documentation. This is a Core product limit, not a universal rule across all InfluxDB 3 products; Enterprise supports longer historical queries with compaction.

Therefore, a 1.x dashboard that relies on `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SLIMIT`, or multi-day queries must be verified before migrating to Core. Do not test a single simple `SELECT` statement and conclude full compatibility.

### 5.5. Why Is SQL the Primary Choice in 3.x?

SQL in InfluxDB 3 is built on Apache DataFusion and provides broader relational query capabilities than InfluxQL, including joins, unions, and window functions. InfluxQL remains useful for legacy time-series workloads and clients that need familiar syntax, but it does not provide SQL's full query capabilities.

Example of the same windowed average goal:

**InfluxQL:**

```sql
SELECT MEAN("temperature_c")
FROM "room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

**SQL:**

```sql
SELECT
  date_bin(INTERVAL '5 minutes', time) AS window_start,
  site,
  avg(temperature_c) AS avg_temperature
FROM room_temp
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY 1, site
```

These are two representations of one problem, not two character-for-character interchangeable languages. SQL uses the SQL engine's function names, time expressions, grouping rules, and aliases; results and accuracy must be tested when migrating queries.

## 6. Generational Differences Matrix

| Capability | InfluxDB 1.x | InfluxDB 2.x OSS/Cloud TSM | InfluxDB 3.x |
|---|---|---|---|
| Native InfluxQL | Yes, it is the native language | Not the native query engine/data model; runs via v1 compatibility | Yes, alongside SQL |
| Flux | Can be enabled in 1.8+; disabled by default; read-only | Primary language in v2 | Not officially supported |
| SQL | Not the primary query language | Not the primary query language | Primary query language |
| Query endpoint | `/query` | `/query` v1 compatibility | `/api/v3/query_influxql` and `/query` compatibility |
| Data model | Database + RP + measurement | Bucket, requires DBRP mapping for InfluxQL | Database + table |
| `SELECT` | Reads data; can combine with `INTO` in 1.x | Read-only `SELECT` | Available, though feature/function coverage is still maturing |
| `SELECT INTO` | Available in native 1.x | Not supported via InfluxQL compatibility | Do not treat as a 1.x compatibility feature; use appropriate API/SQL/workflow |
| `CREATE DATABASE` / `CREATE RETENTION POLICY` | Available in native 1.x per permissions | Not supported via InfluxQL compatibility; use bucket API/CLI | Use database admin API/CLI; do not assume 1.x DDL statements |
| `GRANT` / `REVOKE` via InfluxQL | Available in native 1.x per auth model | Not supported via InfluxQL compatibility | Permissions depend on product/edition and API auth; do not use 1.x InfluxQL for administration |
| `SHOW ...` metaqueries | Many groups supported | Only a published subset | Core currently has major limitations on metaqueries |
| Legacy v1 clients | Native, same API model | Can use compatibility endpoint if queries/operations are within the supported set | Can use v1 compatibility API, but must check model/auth/features |
| Historical query limits | Per 1.x engine/settings | Per bucket, workload, and v2 query engine | Core has an approximately 72-hour window; check edition/service for Enterprise/Cloud |

**Do not treat the "InfluxQL supported" column as the sole answer.** A system can run `SELECT` yet fail on `CREATE`, `SHOW`, `SELECT INTO`, metadata queries, or authentication.

## 7. Choosing a Language and Endpoint per Workload

| Need | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Keep existing InfluxQL dashboards | Use native InfluxQL | Use `/query` + DBRP mapping; check which statements are supported | Use `/query` compatibility or `/api/v3/query_influxql`; audit feature support |
| Query metrics/sensors by time window | InfluxQL is suitable | Flux is the native choice; InfluxQL is for compatibility | SQL for broad query capabilities; InfluxQL for legacy time-series queries |
| Join data from multiple sources/tables | Not InfluxQL's strength | Flux supports composition/joins within Flux's capabilities | SQL/DataFusion is more suitable |
| Rollup/downsampling | CQ or external pipeline | Flux tasks or pipeline; do not rely on InfluxQL `SELECT INTO` | SQL/Processing Engine/workflow appropriate to the edition |
| Database, retention, and user administration | Native 1.x API/InfluxQL | v2 UI/API/CLI | 3.x product-specific API/CLI |
| Migrating from 1.x | Not applicable | DBRP mapping + compatibility audit | DB/table model migration and query conversion |

Selection rules:

1. **Stable 1.x systems:** keep InfluxQL if queries, CQs, Kapacitor, and clients depend on it; there is no need to migrate just because a newer version exists.
2. **Using 2.x:** use Flux for native 2.x capabilities; use InfluxQL compatibility to preserve legacy dashboards/clients within the supported scope, with verified DBRP mappings.
3. **Using 3.x:** prefer SQL for new applications and complex queries; keep InfluxQL when it satisfies legacy workloads and the specific edition's feature set.
4. **Have Flux queries when moving to 3.x:** plan to convert them to SQL or InfluxQL; Flux is not officially supported on 3.x.

## 8. Pre-Upgrade Compatibility Assessment Process

### 8.1. Build a Query Inventory

Collect queries from dashboards, applications, alerts, cron jobs, scripts, CLIs, and client libraries:

- `SELECT` statements and functions currently in use.
- `GROUP BY time()`, `fill()`, `SLIMIT`, `SOFFSET`, regular expressions, and subqueries.
- `SHOW ...` metaqueries.
- Write/administrative commands such as `SELECT INTO`, CQs, `CREATE`, `DROP`, `DELETE`, `GRANT`, `REVOKE`.
- Endpoints, authentication schemes, database/RP or buckets.
- Maximum query time span and historical backfill requirements.

Do not only grep source code. Dashboards/alerts often contain InfluxQL inside JSON exports, template variables, or external system configurations outside the repository.

### 8.2. Categorize by Risk

| Category | Question | How to handle |
|---|---|---|
| Basic read queries | Are `SELECT`, `WHERE`, `GROUP BY time()` supported? | Run on target version; compare row counts and values |
| Functions | Are the functions and combinations in the feature matrix? | Test each function with representative data |
| Metadata | Do `SHOW MEASUREMENTS`, `SHOW TAG KEYS` work? | Replace with metadata API/SQL if needed |
| Write/DDL | Are `SELECT INTO`, CQs, `CREATE`, `GRANT` compatible? | Migrate to target API/CLI/workflow |
| DBRP | Do legacy database/RP pairs map to the right bucket? | Check DBRP list and default RP |
| Clients | Do legacy clients call the right endpoint/auth? | Test library version and HTTP traces |
| Time range | Do historical queries exceed Core/service limits? | Choose an appropriate edition or design downsampling/partitioning |

### 8.3. Compare Results, Not Just HTTP Status

Against the same test dataset, run the query on source and target, then compare:

- Number of series/measurements/tables and returned row count.
- Start/end timestamps, timezone, and precision.
- Windowed aggregates, bucket boundary rules, and `fill`.
- NULL/missing values, field types, and aliases.
- Results with late-arriving data or empty intervals.
- Access control and errors when querying an unauthorized database.

A query returning HTTP 200 does not guarantee the result semantics match the old version. The query might run while mapping to the wrong bucket, using a different time range, or interpreting a function differently.

## 9. Lab: One Query Across Three Generations

**Purpose:** Compare query paths and compatibility boundaries; it does not require installing all three servers on the same machine. Only run commands when you have the corresponding lab instance and a credential with read permission. Database names, bucket IDs, and tokens in the examples must be replaced with real values from your lab environment.

### 9.1. InfluxDB OSS 1.x

Assume database `sensors`, RP `autogen`, and measurement `room_temp` already have data:

```bash
influx -host localhost -port 8086
```

```sql
USE "sensors"
SELECT MEAN("temperature_c")
FROM "autogen"."room_temp"
WHERE time >= now() - 1h
GROUP BY time(5m), "site"
```

Or call HTTP `/query` with `db=sensors`. This is the native model and needs no DBRP mapping.

### 9.2. InfluxDB OSS 2.x

Assume bucket `bucket-sensors` contains the same measurement. Verify the mapping:

```bash
influx v1 dbrp list --db sensors
```

If no mapping exists yet, create a DBRP with the real bucket ID:

```bash
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id YOUR_BUCKET_ID \
  --default
```

Then query via `/query`:

```bash
curl --get 'http://localhost:8086/query' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --data-urlencode 'db=sensors' \
  --data-urlencode 'rp=autogen' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

If the mapping is correct but the query still fails, check token permissions, bucket, endpoint, whether the statement is in the supported subset, and the response body. Do not send `SELECT INTO` or `CREATE DATABASE` to the compatibility API and expect 1.x semantics.

### 9.3. InfluxDB 3 Core

Assume the 3.x database is `sensors` and the table is `room_temp`. Use the CLI:

```bash
influxdb3 query \
  --database sensors \
  --language influxql \
  'SELECT MEAN("temperature_c") FROM "room_temp" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
```

Or use the native `/api/v3/query_influxql` endpoint with `db=sensors`, `q=...`, and a token. If an old client only knows `/query`, test the v1 compatibility endpoint, but make sure to verify token/auth and feature support.

Also try a metaquery that a 1.x dashboard might be using:

```sql
SHOW MEASUREMENTS
```

On InfluxDB 1.x, this command is supported. On current InfluxDB 3 Core, this metaquery is not yet supported per the feature matrix; use SQL `SHOW TABLES` or an appropriate metadata mechanism instead. Do not treat a successful `SELECT` as proof that all of InfluxQL is compatible.

## 10. Common Errors During Generational Migration

| Symptom | Possible cause | How to check/fix |
|---|---|---|
| Query reports measurement/database not found on 2.x | Missing/wrong DBRP mapping or different default RP | `influx v1 dbrp list`; verify bucket ID, db, rp, and default |
| `SELECT` works but `SELECT INTO` fails on 2.x | InfluxQL compatibility does not support `SELECT INTO` | Use Flux/tasks or an appropriate v2 pipeline |
| `CREATE DATABASE`/`GRANT` fails on 2.x | These are 1.x admin statements not supported by the compatibility API | Use v2 UI/API/CLI for buckets and authorization |
| Dashboard calls `/api/v2/query` but sends InfluxQL | Wrong query language/endpoint sent | InfluxQL goes to `/query`; Flux goes to `/api/v2/query` |
| 1.x client connects to 3.x and auth fails | Client uses Basic auth with a legacy user password | 3.x v1 compatibility requires a token in the password field or Bearer/Token header |
| `SHOW MEASUREMENTS` runs on 1.x but fails on Core | Metaquery not supported in InfluxDB 3 Core | Use SQL metadata (`SHOW TABLES`) or an appropriate API |
| `SLIMIT`/`SOFFSET` fails on Core | Feature not yet implemented | Rewrite query/switch to SQL; check the current release's feature matrix |
| Multi-day historical query errors/truncates on Core | ~72h query time range limit | Check edition/service; Core does not replace Enterprise for all long-history workloads |
| Flux query does not run on 3.x | Flux is not officially supported | Convert Flux to SQL or InfluxQL; do not just change the endpoint URL |
| Query returns results but numbers differ | Wrong mapping, different time range/precision/fill/grouping | Compare DB/RP/bucket, timestamps, group windows, and sample values |
| Some functions work on 1.x but fail on Core | InfluxQL 3 is being re-implemented; coverage is incomplete | Check function support for the exact release and switch to SQL when needed |

## 11. Practice Exercises

### Exercise 1 — Choosing the Endpoint

An application using InfluxDB OSS 2.x sends `SELECT MEAN(value) FROM cpu` to `/api/v2/query` and receives a parse error. Why?

**Answer:** `/api/v2/query` is the Flux query API. InfluxQL compatibility queries use `/query` with a DBRP mapping and the `db` and `q` parameters. Fixing the endpoint alone is not enough if the DBRP mapping or bucket permissions are still missing.

### Exercise 2 — Why Doesn't `SELECT INTO` Run on 2.x?

A 1.x script uses `SELECT ... INTO` to downsample data. After moving to 2.x, the query is rejected. Explain why and state the alternative.

**Answer:** OSS 2.x InfluxQL compatibility does not support `SELECT INTO`; `SELECT` is read-only. Use a Flux task or an appropriate pipeline/API to compute and write aggregated data. Do not confuse `SELECT` being queryable with InfluxQL supporting all write operations.

### Exercise 3 — DBRP Mapping

Bucket `prod_metrics` has ID `abc123`. A legacy application queries `metrics.autogen.cpu`. What mapping is needed?

**Answer:** DBRP `database=metrics`, `retention_policy=autogen`, `bucketID=abc123`; mark it as default if this is the default RP of the `metrics` database. Verify with `influx v1 dbrp list`.

### Exercise 4 — InfluxDB 3 Core

A dashboard needs `SHOW MEASUREMENTS`, `SLIMIT 10`, and 14-day data queries. Can you conclude Core is compatible with the dashboard just because a short `SELECT` query runs?

**Answer:** No. Core currently does not support `SHOW MEASUREMENTS` and `SLIMIT`, and its query range is around 72 hours. Metadata queries must be replaced with SQL/APIs, series limiting logic adjusted, and Enterprise/an appropriate service evaluated for 14-day history. Re-check the per-release feature matrix before deployment.

### Exercise 5 — Choosing a Language

A new project uses InfluxDB 3 and needs to join metrics with a device reference table and create time windows. Should you prefer InfluxQL or SQL?

**Answer:** Prefer SQL because the SQL/DataFusion engine supports joins, unions, window functions, and broader relational queries. InfluxQL fits when you want to keep legacy time-series queries and its feature set is sufficient.

### Exercise 6 — Flux When Moving from 2.x to 3.x

A team is using Flux on InfluxDB OSS 2.x and plans to migrate to InfluxDB 3 Core. Can they keep the Flux scripts unchanged and just change the host?

**Answer:** No. Flux is not officially supported in InfluxDB 3. You must inventory each script and convert it to SQL or InfluxQL; test results, time windows, joins, aggregates, and alerts before cutover.

## 12. Checklist Before Choosing InfluxQL

- [ ] Identified the exact version and edition/service: 1.x, 2.x OSS/Cloud TSM, or a 3.x product.
- [ ] Selected the right query endpoint: `/query`, `/api/v2/query`, `/api/v3/query_influxql`, or `/api/v3/query_sql`.
- [ ] For 2.x, confirmed the DBRP mapping exists with the right database/RP/bucket and default flag.
- [ ] Checked statements against the supported/unsupported list, especially `SELECT INTO`, DDL, `SHOW`, `SLIMIT`, and `SOFFSET`.
- [ ] Verified function coverage, query time range, and semantics of `GROUP BY time()`, `fill`, and timestamps.
- [ ] Verified clients/integrations use the right authentication scheme and have permissions on the database/bucket.
- [ ] Tested readback on representative data and compared results with the legacy system.
- [ ] Planned Flux-to-SQL/InfluxQL conversion if targeting InfluxDB 3.
- [ ] Recorded edition/service limits and planned to re-verify on version upgrades.

## 13. Key Takeaways and References

- **InfluxDB 1.x:** InfluxQL is the native language. Flux was added in 1.8+, disabled by default and read-only.
- **InfluxDB 2.x:** data resides in buckets; InfluxQL works via the v1 compatibility API and DBRP mappings. This is a restricted command set, not full InfluxQL 1.x.
- **InfluxDB 3.x:** SQL is the primary language, while InfluxQL is supported for time-series/legacy workloads; Flux is not officially supported. Core has its own query and feature support limits.
- **Compatibility is multi-layered:** parser, statement support, data model, endpoint, authentication, and query limits must all align.
- Before migration, inventory queries, functions, metadata, DDL/DML, DBRP, clients, and time ranges; after migration, compare actual results rather than just checking HTTP 200.

Official documentation:

1. [InfluxDB 1 OSS — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — native InfluxQL specification and statements.
2. [InfluxDB 1 OSS — Enable Flux](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux in 1.8+, disabled by default, and how to enable it.
3. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — compatibility API, supported/unsupported statements.
4. [InfluxDB OSS 2.x — Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — creating, listing, virtual, and automatic DBRP mappings.
5. [InfluxDB OSS 2.x — InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — `/query`, `/write`, and caveats.
6. [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — differences across Core, Enterprise, Cloud, Serverless, and query languages.
7. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL, CLI/API, and Core's time range limit.
8. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — `SLIMIT`, `SOFFSET`, metaqueries, and function support.
9. [InfluxDB 3 Core — Query with the v1 HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — `/query` endpoint and v1-compatible authentication.
10. [InfluxDB 3 Core — Query API](https://docs.influxdata.com/influxdb3/core/api/query-data/) — `/api/v3/query_influxql`, `/api/v3/query_sql`, and result formats.
