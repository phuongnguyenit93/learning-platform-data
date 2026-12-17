# Creating Databases, Tables, and Inspecting Schemas in InfluxDB 3

## 1. Lab Objectives

In InfluxDB 3, a system tracking CPU, sensors, or events typically starts with a **database** to manage data, **tables** to group observation types, and a **schema** to describe the time column, tags, and fields. Operators need to know how to create resources, verify whether they exist, and inspect the live schema before connecting Telegraf, running SQL queries, or configuring alerts.

This lesson belongs to the **Resource Administration** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. Content focuses on **InfluxDB 3 Core** and calls out differences in **InfluxDB 3 Enterprise**, particularly around schema enforcement. The APIs and `influxdb3` commands below apply to the InfluxDB 3 family and do **not** apply verbatim to InfluxDB 1.x/2 OSS or every InfluxDB Cloud product.

After completing this lesson, you will be able to:

1. Choose appropriate databases, tables, and retention periods for metrics, sensor, and event workloads.
2. Create databases via **CLI or HTTP API**, list them, and verify their created configuration.
3. Create tables **automatically upon writing Line Protocol** or **manually with explicit tag/field definitions**.
4. Inspect tables/columns using **`SHOW TABLES`, `SHOW COLUMNS`, and `information_schema`**; distinguish tag, field, and timestamp columns.
5. Add columns in a controlled manner; know when **implicit** or **explicit** schema applies and how to troubleshoot common errors.

> **Lab Boundary:** assume an InfluxDB 3 Core/Enterprise instance is running at `http://127.0.0.1:8181` with an **admin token** available. Only use the `lab_metrics` database and the `cpu`, `environment`, and `device_event` lab tables. `create` and `write` commands modify resources on the target server; never run them against a production endpoint without confirming scope.

## 2. Resource Model in InfluxDB 3

```mermaid
flowchart TD
    S["InfluxDB 3 Core / Enterprise"] --> DB["Database: lab_metrics"]
    DB --> T1["Table: cpu"]
    DB --> T2["Table: environment"]
    DB --> T3["Table: device_event"]
    T1 --> K1["time | host | env | usage_pct | cores"]
    T2 --> K2["time | site | device_id | temperature_c | humidity_pct"]
    T3 --> K3["time | device_id | severity | code | active"]
    P["Line Protocol points"] --> T1
    P --> T2
    P --> T3
```

| Concept | Function | Example | Generation Notes |
|---|---|---|---|
| **Database** | Contains multiple tables, defines query/admin scope and default retention | `lab_metrics` | InfluxDB 3 does **not** use `bucket` as its primary resource like v2 |
| **Table** | Groups points sharing the same name and column schema | `cpu`, `environment` | Table name corresponds to **measurement** in Line Protocol |
| **Tag column** | Dimension for identification/filtering/grouping; string values | `host`, `site` | Tag set together with timestamp helps identify a point |
| **Field column** | Typed measurement value or state | `usage_pct` (float64), `cores` (int64), `active` (bool) | Field types must stay consistent |
| **`time`** | Timestamp column when the point was recorded | Nanosecond timestamp | Created **automatically**; do not manually declare with `--fields time:...` |
| **Schema mode** | Controls behavior when writing undeclared tables/columns | `implicit`, `explicit` | Core only supports `implicit`; Enterprise 3.12+ supports `explicit` |

A typical point:

```text
cpu,host=web-01,env=dev usage_pct=42.5,cores=8i
```

- `cpu` is the **table**; `host` and `env` are **tags**.
- `usage_pct` is a **float64** field; `cores=8i` is an **int64** field due to the `i` suffix.
- Omitting the trailing timestamp causes the **server to assign the current time**. In this lab, that ensures `WHERE time >= now() - INTERVAL '1 hour'` finds data immediately.
- All columns are scoped within **database `lab_metrics`**: two separate databases can both have a `cpu` table without sharing data.

**Important Warning:** SQL in InfluxDB 3 is primarily for **reading data and metadata**. Relational SQL commands such as `CREATE DATABASE`, `CREATE TABLE`, or `ALTER TABLE` **are not the documented administrative path for InfluxDB 3 Core**. Use **`influxdb3 create ...`** or **`/api/v3/configure/...`**. Distinguish **declaring a table** from writing the first points into a table.

## 3. Checking Server, Token, and Version Before Creating Resources

The examples below use **Bash** on Linux/macOS/WSL. On Windows PowerShell, call `curl.exe` and adapt environment variable syntax to PowerShell; do not copy `read`/`$VAR` syntax verbatim into PowerShell.

```bash
# Inspect the target URL only; modifies nothing.
curl -sS -i http://127.0.0.1:8181/ping

# If the influxdb3 CLI is installed on this host:
influxdb3 --version

# Enter token into shell; avoids printing token in command history.
read -r -s -p 'InfluxDB 3 admin token: ' INFLUXDB3_AUTH_TOKEN
printf '\n'
export INFLUXDB3_AUTH_TOKEN
export INFLUXDB3_HOST_URL='http://127.0.0.1:8181'
```

`GET /ping` checks server info; the `x-influxdb-version` and `x-influxdb-build` headers indicate whether the server is **Core** or **Enterprise**. `influxdb3 --version` checks the **local CLI binary**; the two can differ if the CLI is outside the running container/server. If `/ping` returns 401 or 403, provide the appropriate token per your auth configuration; do not assume the server is down.

An admin token is used for **creating databases/tables**, while data read/write rights can be issued via less privileged tokens depending on the product. Avoid long-term use of admin tokens in Telegraf/dashboards when least-privilege tokens are available. With containers, you can invoke the CLI **inside** the server via `docker exec`, ensuring token, host URL, and port inside the container are properly set.

### Checking Existing Databases Before Creation

```bash
# CLI uses the two environment variables above:
influxdb3 show databases

# HTTP API (GET only, modifies no resources):
curl -sS \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://127.0.0.1:8181/api/v3/configure/database'
```

Note that **database names are case-sensitive**; `lab_metrics` differs from `Lab_Metrics`. If the target database already exists, **do not recreate it to change retention or schema mode**. Inspect its configuration and pick a different lab database name if changes are needed. Listing databases does not tell you which tables hold data; inspecting tables and schemas comes later.

## 4. Creating a Database via CLI or HTTP API

### 4.1. Method A: CLI `influxdb3 create database`

Choose a sensible retention before creating. For example, retain lab data for **7 days**:

```bash
influxdb3 create database \
  --retention-period 7d \
  lab_metrics

influxdb3 show databases
```

Here the CLI reads `INFLUXDB3_HOST_URL` and `INFLUXDB3_AUTH_TOKEN` from the environment. The database name is the **final positional argument**, not `--bucket` or `--org` from InfluxDB 2. If no retention is specified, Core defaults to **no expiration** (`none`).

**InfluxDB 3 Core Retention Rule:** retention is set **when the database is created** and **cannot be directly changed afterward**. Changing 7 days to 30 days requires creating a new database with the desired retention and planning data/query migration. This is a major difference from Enterprise, which provides more flexible retention management and per-table retention overrides.

| Retention Value | Effect | Notes |
|---|---|---|
| `7d` | Retains points up to ~7 days based on timestamp | Sensible for short-lived lab metrics |
| `30d` | Retains ~30 days | Weigh storage/cost |
| `1h` | Practical minimum noted in documentation | Unsuitable for workloads needing backfill |
| `none` or omitting `--retention-period` | No age limit on data | Does not imply unlimited disk space |
| `0d` | Marks data as immediately expired | **Not** the infinite retention syntax from v1/v2 |

Retention evaluates **each point's timestamp**, not when the HTTP request arrived. For instance, a 2025-timestamped point is already expired in a 7-day database if you are practicing in December 2026; queries not returning it **do not mean the write API dropped the data**.

### 4.2. Method B: HTTP `POST /api/v3/configure/database`

**Equivalent** to the CLI command above; pick **one method** on a fresh database:

```bash
# Example creating a DIFFERENTLY named database to avoid colliding with the CLI one.
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/configure/database' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_events",
    "retention_period": "30d",
    "schema_mode": "implicit"
  }'
```

On success, the database creation API returns HTTP **200** with the database configuration. `schema_mode: "implicit"` is supported in Core; requesting `explicit` in Core is rejected. The API does not require a `CREATE DATABASE` SQL statement. When testing HTTP commands, read both the **HTTP status** and **response body**; do not rely solely on `curl` exiting 0 (network-level `curl` can exit 0 even when the server returns 4xx).

### 4.3. Database Naming Rules

Core documentation allows database names up to **511 ASCII characters** using letters, digits, `_`, and `-`, starting with a letter or digit and containing no spaces. A single `/` may be used for **DBRP naming** compatible with InfluxQL, such as `telegraf/autogen`. Names are case-sensitive and should not start with `_`.

| Name | Valid by Convention | Reason |
|---|---|---|
| `lab_metrics` | Yes | Clean in CLI/SQL |
| `prod-metrics` | Yes | Hyphen `-` is allowed in database names |
| `my database` | No | Contains whitespace |
| `metrics.prod` | No | Period `.` is not in the supported character set |
| `_internal` | Avoid / do not user-create | System prefix |
| `telegraf/autogen` | Used when DBRP mapping is needed | Single `/` for InfluxQL compatibility convention |

For new designs, prefer a simple database name like `lab_metrics`. The `telegraf/autogen` syntax is only needed for compatibility with legacy InfluxQL queries/apps tied to the database + retention policy model. InfluxDB 3 does not automatically create standalone retention-policy resources in the legacy sense.

## 5. Creating Tables Automatically: Writing Line Protocol

This is Core's default **implicit schema mode**. When a point arrives for a table that has not appeared before, InfluxDB 3 automatically creates the table and corresponding columns based on the **table name, tags, and fields** in the Line Protocol.

### 5.1. Writing a CPU Point to Auto-Create Table `cpu`

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'cpu,host=web-01,env=dev usage_pct=42.5,cores=8i'
```

Prerequisite: `lab_metrics` was created in Section 4. A successful write typically returns **204 No Content**; `accept_partial=false` rejects the **entire batch** if any line is invalid, which is helpful when validating schemas. With `accept_partial=true` (the default for the native v3 write API), valid lines may be stored even while HTTP returns errors for invalid lines.

Expected logical result:

| time | host *(tag)* | env *(tag)* | usage_pct *(float64 field)* | cores *(int64 field)* |
|---|---|---|---:|---:|
| Server receive time | web-01 | dev | 42.5 | 8 |

The system auto-creates **table `cpu`** with these columns. Sending `cores=8` **without the `i` suffix** parses it as a **float**, resulting in a different schema. Use `cores=8i` for integers. Tag ordering on the **first writes to a table** can affect column/tag ordering, so operators should identify frequent filter dimensions (such as `host`, `env`) before scaling up ingestion.

### 5.2. Creating a Sensor Table in the Same Database

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'environment,site=factory-a,device_id=sensor-07 temperature_c=27.4,humidity_pct=61.0,online=true'
```

One database now holds **two tables: `cpu` and `environment`**. In the second table, `site`/`device_id` are tags; `temperature_c`/`humidity_pct` are float fields; `online` is a bool field. Timestamps are auto-assigned on receipt so points appear in recent query windows.

**Key takeaway:** you do not have to pre-create tables before writing in Core **implicit** mode. However, if the first point contains a typo like `temprature_c`, InfluxDB will also create the **misspelled column**. Thus automatic schema creation does not replace schema contracts and validation in Telegraf or applications.

## 6. Creating Tables Manually to Control Schema Upfront

Core allows **manual** table creation even when the database uses `implicit` mode. This lets you declare tags, fields, and types **before writing data**. Do not confuse manual table creation with **explicit schema mode**: in Core, a table can be pre-declared, yet **new columns can still be added on write** because implicit schema allows it.

> **Important Note:** `influxdb3 create table` requires at least **one tag column** when creating a table manually; field columns are optional. However, in **Enterprise 3.12 with the upgraded engine**, a declared table with **zero fields** can trigger an HTTP 500 query error. Always declare at least one field when creating a table manually.

### 6.1. Creating Table `device_event` via CLI

```bash
influxdb3 create table \
  --database lab_metrics \
  --tags device_id,severity \
  --fields code:utf8,active:bool,battery_v:float64 \
  device_event
```

Syntax breakdown:

- `--database lab_metrics`: existing database.
- `--tags device_id,severity`: declares two **string** tag columns; order should prioritize frequent filter dimensions.
- `--fields code:utf8,active:bool,battery_v:float64`: declares string, bool, and float fields; type names follow **`create table` CLI** syntax.
- `device_event`: new table name. The command **automatically adds the `time` column**.

Supported field types in declarations are **`int64`, `uint64`, `float64`, `utf8`, `bool`**. Tag values are always strings; do not write `device_id:int64` because it is a tag. A table can contain many fields, but tag names and field names **cannot collide**.

Write a point to the new table:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_metrics&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'device_event,device_id=sensor-07,severity=warning code="LOW_BATTERY",active=true,battery_v=3.62'
```

Here `code="LOW_BATTERY"` is a quoted **UTF-8 string** field; `active=true` is Boolean; `battery_v=3.62` is float. Only run synthetic test data in a lab; never inject fake alert events into production just to verify syntax.

### 6.2. Equivalent Table Creation via HTTP API

Create **a differently named table**, such as `sensor_status`, so it does not collide with `device_event`:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/configure/table' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_metrics",
    "table": "sensor_status",
    "tags": ["site", "device_id"],
    "fields": [
      {"name": "battery_v", "type": "float64"},
      {"name": "online", "type": "bool"},
      {"name": "state", "type": "utf8"}
    ]
  }'
```

In the HTTP body, `tags` is an **array of strings**, and `fields` is an **array of `{"name","type"}` objects**, unlike the CLI's comma-separated string. `POST /api/v3/configure/table` declares a table; `POST /api/v3/write_lp` **writes points**. The two routes serve different purposes and both require appropriately scoped tokens.

### 6.3. When to Use Auto-Creation vs. Manual Declaration

| Scenario | Suitable Approach | Trade-off |
|---|---|---|
| Exploratory lab with test data | **Implicit + write to auto-create** | Fast, but typos can create unwanted columns |
| Production pipeline with an agreed schema | **Pre-declare tables** + validation | Types and tags are reviewed; Core implicit still does not block new columns |
| Must reject any undeclared table/column at the DB level | **Enterprise explicit schema** | Requires Enterprise 3.12+ and matching catalog feature level |
| Need per-table retention | **Enterprise** | Core applies retention at the database level |

Do not blindly apply schema rules from InfluxDB 1/2 to a v3 server without checking. For instance, `CREATE MEASUREMENT` is not a SQL DDL command to create tables in InfluxDB 3 Core.

## 7. Listing Databases, Tables, and Columns via CLI/SQL

After creating resources, inspect the **server's actual metadata**. Distinguish three questions: does the database exist; was the table created; and do the table's columns have the expected types and names?

### 7.1. Listing Databases

```bash
influxdb3 show databases

# Read list via HTTP admin endpoint:
curl -sS \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://127.0.0.1:8181/api/v3/configure/database'
```

Do not use legacy InfluxQL/SQL `SHOW DATABASES` in place of the v3-documented admin command. `influxdb3 show databases` is an **admin CLI command**, whereas `SHOW TABLES` and `SHOW COLUMNS` below are **SQL queries** executed against a selected database.

### 7.2. Listing Tables with `SHOW TABLES`

```bash
influxdb3 query \
  --database lab_metrics \
  "SHOW TABLES"

# Use HTTP if CLI is not installed:
curl -sS --get \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode 'q=SHOW TABLES' \
  --data-urlencode 'format=json'
```

In `SHOW TABLES` output, **`table_schema=iox`** contains data tables such as `cpu`, `environment`, `device_event`, and `sensor_status`. Rows in `system` or `information_schema` represent internal metadata/system views, not measurements you just wrote. If extra tables appear, another application may share the database; do not assume only four tables exist based on the example.

**Distinguishing InfluxQL:** in v3 you can run `SHOW MEASUREMENTS` using **InfluxQL** by choosing `--language influxql` and the right database/DBRP. `SHOW TABLES` is **SQL**—do not run it as an InfluxQL command.

### 7.3. Inspecting Columns and Types with `SHOW COLUMNS`

```bash
influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN cpu"

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN environment"

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN device_event"
```

Typical output from `cpu`:

| column_name | data_type (illustrative display) | is_nullable | Interpretation |
|---|---|---|---|
| `time` | `Timestamp(Nanosecond, None)` | `NO` | Point timestamp |
| `host` | `Dictionary(Int32, Utf8)` | `YES` | Tag column |
| `env` | `Dictionary(Int32, Utf8)` | `YES` | Tag column |
| `usage_pct` | `Float64` | `YES` | Floating-point field |
| `cores` | `Int64` | `YES` | Integer field |

**This is an illustrative example, not live output from a running server.** Tag columns may appear as Arrow/DataFusion type `Dictionary(Int32, Utf8)` in metadata; that does not turn tags into integers—tag values remain strings. Fields absent in a particular point generally show `null` in tabular output; `time` is always non-null.

### 7.4. Viewing Detailed Metadata via `information_schema`

```sql
-- Run in the context of database lab_metrics.
SELECT
  table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name IN ('cpu', 'environment', 'device_event', 'sensor_status')
ORDER BY table_name, column_name;
```

Example sending that SQL via HTTP:

```bash
curl -sS --get \
  'http://127.0.0.1:8181/api/v3/query_sql' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=lab_metrics' \
  --data-urlencode "q=SELECT table_name,column_name,data_type,is_nullable FROM information_schema.columns WHERE table_schema = 'iox' ORDER BY table_name,column_name" \
  --data-urlencode 'format=json'
```

`information_schema.columns` is a **SQL metadata view**, not a sensor data table. It is ideal for **automated checks** verifying that `temperature_c` stays `Float64`, `online` stays `Boolean`, or detecting accidental columns like `temprature_c`. `SHOW COLUMNS` is readable for manual checks; `information_schema.columns` integrates well into CI and schema-manifest verification.

### 7.5. Schema Existence Does Not Mean Points Exist

To distinguish **table created** from **data written**, query a few rows:

```sql
SELECT time, host, env, usage_pct, cores
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

Table `sensor_status`, pre-created via the admin API, **has a schema** but **no points yet**, so queries return empty. For `cpu` written in Section 5, the query returns rows if the write succeeded and has not passed retention. Do not treat `SHOW TABLES` as proof of data, or `SHOW COLUMNS` as proof that every row contains every field.

## 8. Evolving Schemas: Adding Columns and Keeping Types Stable

Suppose table `environment` already has tags `site,device_id` and fields `temperature_c,humidity_pct,online`, and you now want to record battery voltage `battery_v`. In InfluxDB 3, schemas can **grow**, but **renaming, dropping, or changing column types** is not supported as a simple in-place table update.

### 8.1. Declaring a New Column via CLI

```bash
influxdb3 update table \
  --database lab_metrics \
  --fields battery_v:float64 \
  environment

influxdb3 query \
  --database lab_metrics \
  "SHOW COLUMNS IN environment"
```

When using the **HTTP API**, the method to **add columns** is `PATCH /api/v3/configure/table`:

```bash
# Example matching the CLI; once added, re-declaring the same column
# with the same type is treated as a no-op.
curl -sS -i -X PATCH \
  'http://127.0.0.1:8181/api/v3/configure/table' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{
    "db": "lab_metrics",
    "table": "environment",
    "fields": [{"name": "battery_v", "type": "float64"}]
  }'
```

**Do not use `PUT` to add columns.** In InfluxDB 3 Enterprise, `PUT /api/v3/configure/table` pertains to table retention configuration and can return HTTP 200 while ignoring `fields`/`tags`. To add columns use **`PATCH`**; to create a table initially use **`POST`**.

After adding:

```text
environment,site=factory-a,device_id=sensor-07 temperature_c=27.8,battery_v=3.71
```

Older points do not gain `battery_v` retroactively, so queries can display **`null`** for historical rows. Do not interpret `null` as 0 V or lost data; it simply means **the field did not exist in earlier measurements**.

### 8.2. Why You Cannot Change Column Types by Writing Data

```text
# Column already created as float64:
environment,device_id=sensor-07 temperature_c=27.8

# Invalid type: same field as string:
environment,device_id=sensor-07 temperature_c="27.8"
```

These two lines cannot "promote" a column from float to string. InfluxDB 3 enforces column types and can reject the second write with an invalid column-type error. When a type change is truly needed, introduce a **new field** with a clear name (such as string `temperature_status`) or a new table with a migration plan; never drop and recreate a production table just to change one field.

**Current Core Limits** to consider when designing schemas:

- Maximum **5 databases**.
- Maximum **2,000 tables** across the entire Core instance.
- Maximum **500 columns per table**, including **one `time` column**, leaving at most **499 tag + field columns**.

These limits apply to **InfluxDB 3 Core per current release documentation**, and **do not automatically apply to Enterprise/Cloud**. If Telegraf generates dynamic per-device field names like `temp_sensor_001`, `temp_sensor_002`, ..., a table can quickly become too wide; instead, keep `temperature_c` as a fixed field and put `device_id` in a tag per your schema contract.

## 9. Enterprise 3.12+: Implicit vs. Explicit Schema

In **InfluxDB 3 Core**, databases always use **implicit schema mode**. **InfluxDB 3 Enterprise 3.12+** provides **explicit schema mode** to reject undeclared tables and columns. This is an **Enterprise-only** feature requiring the right binary and cluster **catalog feature level**. A multi-node upgraded cluster must confirm every node has reached the required version/catalog level before using it.

| Behavior | Core implicit | Enterprise implicit (default) | Enterprise explicit |
|---|---|---|---|
| Write to nonexistent table | Auto-creates table | Auto-creates table | **Rejected** |
| Write new field/tag | Can extend schema from data | Can extend schema from data | **Rejected** until declared |
| `influxdb3 create table` | Available | Available | **Required** before writing to new table |
| Add columns via `update table`/`PATCH` | Available | Available | Available via declaration |
| Change schema mode after DB creation | No | No | No |
| Per-table retention | No | Yes, depending on Enterprise version/config | Yes, depending on Enterprise version/config |

### Example Only for Enterprise 3.12+ with Explicit Schema

The snippet below is **a separate lab branch**—do not run it on Core. Use a new database `enterprise_explicit_lab`:

```bash
# Enterprise 3.12+ with catalog feature level ready:
influxdb3 create database \
  --schema-mode explicit \
  --retention-period 7d \
  enterprise_explicit_lab

influxdb3 create table \
  --database enterprise_explicit_lab \
  --tags host,region \
  --fields usage_pct:float64,online:bool \
  cpu
```

Writing matching the schema:

```bash
curl -sS -i -X POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=enterprise_explicit_lab&accept_partial=false' \
  -H "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  -H 'Content-Type: text/plain' \
  --data-binary 'cpu,host=web-01,region=ap-southeast-1 usage_pct=42.5,online=true'
```

If you write `cpu,host=web-01,rack=r1 usage_pct=42.5` when `rack` is **undeclared**, the server **rejects** it and reports the undefined column. To accept tag `rack`, **add the column first** via `influxdb3 update table --database enterprise_explicit_lab --tags rack cpu` (or HTTP PATCH) before producers send the new field/tag.

For multi-point batches with the native v3 API, the default `accept_partial=true` may **persist valid lines** while rejecting schema-violating lines; `accept_partial=false` rejects the **entire batch** on any error. Do not rely solely on HTTP 400 under default settings to assume **zero data was written**. In a multi-node Enterprise cluster, catalog updates may take a brief moment to propagate across nodes; when declaring a schema on node A and writing immediately to node B, implement appropriate retries if node B has not yet observed the new column.

**Cannot be switched in place:** once a database is created as `implicit`, you cannot directly convert it to `explicit` or vice versa. To change modes, create a new database, migrate data, and cut over producers/consumers with testing. Those are operational migration steps, **not needed in the Core lab**.

## 10. When Should You Create a New Database or Table?

| Need | Usually Reasonable Decision | Things to Check |
|---|---|---|
| Add a temperature field to existing `environment` table | Add column `temperature_c` if semantics/table fit | Type, unit, schema mode, wide table |
| CPU metrics vs. device events with different structures | Two tables: `cpu` and `device_event` | Timestamp patterns, tags, and fields |
| `dev` and `prod` environments needing separate access/retention | Separate databases if product limits allow | Core 5-DB limit, backups/permissions |
| Need different retention across data types | Enterprise can use table-level retention; Core needs separate databases | Core retention fixed at creation |
| Change a field from float to string | New field/table with a migration plan | `update table` cannot change types |
| Add a new device of the same kind | Write points with a new `device_id` tag | Never create a new table per device |

**Telegraf Note:** `inputs.cpu` typically emits a `cpu` measurement with plugin-configured tags/fields. If Telegraf writes to InfluxDB 3 via a v2-compatible endpoint, the **v2 bucket parameter maps to a v3 database**. That **does not turn a v3 database into a v2 bucket**. Table schemas still form from Line Protocol, so inspect the actual columns after ingestion. Directing multiple hosts into one `cpu` table via the `host` tag generally enables cleaner queries than creating a separate table per host.

## 11. Hands-On Exercise with Solution

**Requirement:** a system receives CPU metrics every 10 seconds, temperature every minute, and device events when state changes. You want to retain data for up to 7 days, run SQL queries by host/device, and inspect the schema before connecting dashboards.

Complete on **InfluxDB 3 Core lab**:

1. Verify product and version via `GET /ping`, and verify the admin token.
2. Create `lab_metrics` with `7d` retention; verify via `influxdb3 show databases`.
3. Write one `cpu` point so the table auto-creates; run `SHOW TABLES` and `SHOW COLUMNS IN cpu`.
4. Manually create table `device_event` with tags `device_id,severity` and fields `code:utf8,active:bool`; write one point.
5. Add `battery_v:float64` to `device_event` via `update table`; inspect the schema and write a new point containing this field.
6. Query the 10 most recent rows from both tables. Explain why a table with a schema might have no rows yet, why a new field can be `null` in older rows, and why you cannot change a column type with standard SQL `ALTER TABLE`.

**Reference SQL Answers** (executed against database `lab_metrics`):

```sql
-- 1. List tables (filter table_schema = 'iox' in results).
SHOW TABLES;

-- 2. List columns and types.
SHOW COLUMNS IN cpu;
SHOW COLUMNS IN device_event;

-- 3. Latest CPU data.
SELECT time, host, usage_pct, cores
FROM cpu
ORDER BY time DESC
LIMIT 10;

-- 4. Latest device events.
SELECT time, device_id, severity, code, active, battery_v
FROM device_event
ORDER BY time DESC
LIMIT 10;

-- 5. Schema metadata for programmatic verification.
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name IN ('cpu', 'device_event')
ORDER BY table_name, column_name;
```

**Self-grading:** the database exists with the chosen retention; tables `cpu` and `device_event` appear in schema `iox`; `SHOW COLUMNS` lists `time`, tag keys, and field keys with the expected types; the CPU query returns `42.5` and `8`, and the event query returns `LOW_BATTERY`; `battery_v` appears in the schema after updating and rows written prior to it can be `null`. Follow the lab sequence and avoid widening queries to non-lab data.

## 12. Common Errors and Diagnosis

| Symptom | Most Likely Cause | How to Check |
|---|---|---|
| `401`/`403` when creating DB/table | Wrong/underprivileged token or wrong gateway URL | Check token role, host, `GET /ping` |
| `404` on `/api/v3/configure/database` | Pointing at InfluxDB 1/2, another cloud product, or wrong proxy | Check server build, ensure v3 Core/Enterprise API |
| `database not found` | DB not created yet, typo, or case mismatch | `influxdb3 show databases` |
| `table not found` in SQL | Table undeclared / no points written yet, or wrong DB | `SHOW TABLES` in the right database |
| `SHOW TABLES` shows many system tables | Did not filter `table_schema` | Select `iox` for user tables |
| `SHOW COLUMNS` shows `Dictionary(Int32, Utf8)` | Arrow metadata representation of a tag | Tag is still a string; do not cast to int |
| Field `cores` is `Float64` when integer was wanted | Sent `cores=8` instead of `cores=8i` initially | Fix producer, use a new column/table if migration is needed |
| New field rejected in Enterprise | Database uses `explicit` mode and column is undeclared | `update table` or PATCH, wait for catalog sync |
| Write succeeded, but query sees no points | Time outside query/retention window, wrong DB, or timestamp precision | Check time/precision/retention and ingest source |
| Misspelled column `temprature_c` appeared | Implicit schema accepted a new field | Block typos at collector, migrate to the right column |
| Need to change Core retention after creation | Core retention is immutable | Create a new database and plan migration |
| Changing type/renaming via `PATCH` fails | Schema evolution is **add-only** | Introduce new field/table and coordinate consumers |
| Querying field-less table in Enterprise 3.12 upgraded engine returns 500 | Known documented limitation | Declare at least one field before querying |

### Pre-Handover Resource Checklist

| Item | Pass Condition |
|---|---|
| Server | Confirmed Core vs. Enterprise and actual release |
| Database | Correct name, retention, and schema mode; verified via CLI/API |
| Table | Assigned owner, list of tags/fields, units, and schema contract |
| Type | Numeric/string/bool types consistent between Telegraf and actual schema |
| Timestamp | Accurate event time, UTC, and write endpoint precision |
| Metadata | `SHOW TABLES` and `SHOW COLUMNS` match manifest |
| Data | Queried at least one real point, distinct from empty-table check |
| Permissions | Admin token used only for admin tasks; producers use least-privilege tokens |
| Changes | Tested consumers if adding columns; no breaking type/retention changes |

## Official Reference Documentation

InfluxData documentation varies by version; always open the docs matching the exact **Core** or **Enterprise** build verified on your server:

1. [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — CLI, configure API, immutable retention, and naming limits.
2. [InfluxDB 3 Core — Manage databases](https://docs.influxdata.com/influxdb3/core/admin/databases/) — listing, retention, and Core limits.
3. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) — auto-creation via Line Protocol or pre-declaration via CLI/HTTP.
4. [InfluxDB 3 Core — Explore schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/) — `SHOW TABLES` and `SHOW COLUMNS`.
5. [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/) — `information_schema.columns` and column metadata.
6. [InfluxDB 3 Core — Add columns](https://docs.influxdata.com/influxdb3/core/admin/tables/update/) — `influxdb3 update table` and `PATCH /api/v3/configure/table`.
7. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — implicit/explicit modes, schema enforcement, and Enterprise 3.12 requirements.
8. [InfluxDB 3 Enterprise — Create a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/create/) — per-table retention and note on field-less tables in the upgraded engine.
9. [InfluxDB 3 Core — Line Protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point, tag, field, and timestamp syntax.

**Key Takeaway:** administer InfluxDB 3 following the workflow **verify server/token → create database → create or write to form tables → inspect schema → test writes/reads → control changes**. Core offers convenience via implicit schemas and manual table creation; Enterprise adds explicit schemas for strict enforcement. A configuration is only considered verified once both metadata and actual points on the **target database** have been read back.
