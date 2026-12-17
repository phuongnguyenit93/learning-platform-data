# Distinguishing Write API Compatibility from Query and Administration Compatibility

> **Chapter: InfluxDB Generations.** In the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, learners need to structure and query time-series data for metrics, sensors, and events; understand tags, fields, and timestamps; use InfluxQL, Flux, or SQL properly; and operate Telegraf, retention, and alerting. This lesson focuses on an error that frequently triggers upgrade outages: **the fact that a client writes data successfully to a new InfluxDB version does not mean existing queries, dashboards, tokens, buckets, tasks, and administrative workflows remain compatible**.

## 1. Learning outcomes

After studying this lesson, you will be able to:

1. Separate **write API compatibility**, **query compatibility**, and **administration compatibility** into three independent contracts and verify each with concrete tests.
2. Distinguish InfluxDB 1.x (especially 1.8+), 2.x OSS, and **InfluxDB 3 Core** by HTTP endpoints, write target identifiers, authentication mechanisms, query languages, and administrative resources.
3. Construct accurate `curl` requests for `/write`, `/api/v2/write`, `/api/v3/write_lp`, `/query`, `/api/v2/query`, and `/api/v3/query_sql` on the corresponding product.
4. Spot migration risks such as wrong database/bucket targets, mismatched timestamp precision, altered batch acceptance behavior, non-working Flux queries, and admin scripts hitting obsolete APIs.
5. Design a migration plan for Telegraf, dashboards, retention, and alerts with explicit verification gates.

## 2. Three compatibility dimensions cannot be inferred from one another

A time-series data collection system typically involves three flows:

```mermaid
flowchart LR
    S["Sensors / Apps / Telegraf"]
    W["HTTP write API"]
    DB[("InfluxDB")]
    Q["Query API / language"]
    D["Dashboards / alerts / analytics"]
    A["CLI / Admin API / automation"]
    S --> W --> DB
    DB --> Q --> D
    A -->|"Create DB, tokens, retention, tasks..."| DB
```

- **Write API compatibility:** legacy clients can send line protocol to an endpoint accepted by the new server with valid parameters and credentials. This answers: *Can points be written, and do they land in the right place?*
- **Query compatibility:** the server accepts the dashboard's endpoint, language, syntax, and functions and returns semantically equivalent results. This answers: *Can data be read with existing queries in the right structure, time semantics, and data types?*
- **Administration compatibility:** organizations, databases, buckets, retention policies, tokens, permissions, tasks, backups, and management commands/APIs remain supported under the same workflows. This answers: *Can the system still be operated and automated as before?*

**Counterexample:** Telegraf running `outputs.influxdb_v2` can write into InfluxDB 3 Core via its v2-compatible endpoint. Yet a Grafana dashboard using **Flux** and a script calling `/api/v2/buckets` will not work automatically on Core. You can end up with **write = PASS, query = FAIL, admin = FAIL** in the same migration.

### 2.1. Overview matrix by version

| Aspect | InfluxDB 1.x OSS (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 **Core** (IOx) |
|---|---|---|---|
| Primary write target concept | Database + retention policy (RP) | Organization + bucket | Database; line protocol creates tables/columns per supported schema |
| Common write | `POST /write?db=...&rp=...` | `POST /api/v2/write?org=...&bucket=...` | Native `POST /api/v3/write_lp?db=...`; **also** compatible v1 `/write` and v2 `/api/v2/write` |
| Cross-version write API | Since 1.8+, exposes v2-compatible write endpoint with different mapping | Exposes v1-compatible `/write` endpoint using DBRP mapping | Preserves two legacy endpoints to *accept line protocol*; does not implement full v1/v2 APIs |
| Typical query | InfluxQL via `/query` | Flux via `/api/v2/query`; InfluxQL via `/query` with mapping | SQL via `/api/v3/query_sql`; InfluxQL via `/query` or `/api/v3/query_influxql`; **no Flux support** |
| Administration | InfluxQL statements managing databases/RPs/users via `/query`, CLI, and config files | Org/bucket/token/task resources, `influx` CLI, `/api/v2/...` | `influxdb3` CLI and `/api/v3/configure/...` APIs; tokens/permissions and retention follow Core model |
| Conclusion | Endpoints/queries/admin follow v1 model | Many v1 compatibility paths, yet admin model changed | **Write compatibility does not guarantee query/admin parity** |

**Version scope:** InfluxDB 3 Core, Enterprise, Cloud, and Cloud Serverless differ in configuration, limits, and endpoint sets. The v3 examples below apply to **Core**; do not infer that every service labeled "InfluxDB 3" provides `/api/v3/write_lp`. For instance, Cloud Serverless uses v1/v2-compatible write endpoints and does not provide the native v3 write API.

## 3. Write compatibility: same line protocol, different HTTP contract

Suppose an operations team needs to write measurements:

```text
machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0
```

Here:

- `machine_metrics` is a **measurement** in 1.x/2.x, corresponding to a **table** in InfluxDB 3 Core.
- `site` and `device` are **tags**; `temperature_c` and `humidity_pct` are float **fields**.
- No timestamp is given, so the server assigns receipt time; in production systems, decide between measurement time vs. arrival time, synchronize clocks, and declare precision if sending timestamps.

### 3.1. InfluxDB 1.x: writing by database and RP

Assume database `plant` already exists with a default RP configured; example on a dev environment configured to accept requests:

```bash
# InfluxDB 1.x OSS: database plant must already exist.
curl -i -X POST "http://localhost:8086/write?db=plant" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

If not writing to the default RP, append `rp=<rp_name>`. Server version and authentication settings determine whether username/password are required. Do not copy this unauthenticated command into production services.

**Subtlety in 1.8+:** InfluxDB 1.8+ includes `/api/v2/write` to support certain v2 clients, yet `bucket` is interpreted as a 1.x **database/retention-policy** pair (e.g., `plant/autogen`), and `org` does not represent a full 2.x organization. Do not assume 1.x has become the 2.x management platform.

### 3.2. InfluxDB 2.x OSS: writing by org + bucket

Assume organization `factory-org`, bucket `plant_metrics`, and a write-scoped token already exist:

```bash
# InfluxDB 2.x OSS; real tokens must be provisioned from a secure environment.
curl -i -X POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=plant_metrics" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

The write target is a **bucket**, not merely renaming `db` to `bucket` operationally. A bucket has a retention period and belongs to an organization; tokens carry scoped permissions. The write API returns HTTP `204 No Content` on success, but you must **read data back to confirm the exact data/target**, rather than relying solely on the HTTP status code.

### 3.3. InfluxDB 3 Core: keeping legacy write endpoints, targeting a Core database

InfluxDB 3 Core accepts both v1 and v2 endpoints; all examples below write to **Core database `plant_metrics`**:

```bash
# A. v1-compatible client -> InfluxDB 3 Core
curl -i -X POST "http://localhost:8181/write?db=plant_metrics" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'

# B. v2-compatible client -> InfluxDB 3 Core
# bucket= is the Core database name; 2.x org is no longer an administrative object.
curl -i -X POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'

# C. Native v3 -> InfluxDB 3 Core
curl -i -X POST \
  "http://localhost:8181/api/v3/write_lp?db=plant_metrics" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'machine_metrics,site=hcm,device=s01 temperature_c=29.2,humidity_pct=65.0'
```

When calling the v2-compatible API on Core, **`bucket` is the Core database name**, not a 2.x bucket with an organization and bucket retention. When calling the v1-compatible API, `db` is the Core database; the `rp` parameter undergoes specific compatibility handling and cannot be assumed to replicate full 1.x retention policies. These v1/v2 APIs only provide *a subset of write-compatible behavior*, not a revival of the 1.x/2.x resource model.

On Core, write requests must still **authenticate with an authorized token** even when calling v1-style `/write`. Under v1 username/password Basic auth, the username is only for compatibility; **the password must be the token**. Scripts using InfluxDB 1.x user passwords cannot authenticate to Core directly.

### 3.4. Precision trap: same parameter name does not mean same rules

To prevent timestamps like `1700000000` (seconds) from being parsed as nanoseconds, specify precision per endpoint:

| Endpoint on InfluxDB 3 Core | Sending timestamps in seconds | Auto-inference from magnitude |
|---|---|---|
| v1-compatible `/write` | `precision=s` | Does not rely on auto-detection; follows v1 contract default |
| v2-compatible `/api/v2/write` | `precision=s` | Does not rely on auto-detection; follows v2 contract default |
| Native `/api/v3/write_lp` | `precision=second` | Has `precision=auto` (default); declare explicitly for strict reproducibility |

Example illustrating the same point with a seconds timestamp:

```bash
# v2-compatible on Core
curl -X POST "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=s" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'machine_metrics,site=hcm,device=s02 temperature_c=30.1 1700000000'

# Native v3 on Core: precision name is second, not s.
curl -X POST "http://localhost:8181/api/v3/write_lp?db=plant_metrics&precision=second" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-binary 'machine_metrics,site=hcm,device=s02 temperature_c=30.1 1700000000'
```

The number `1700000000` only illustrates precision and corresponds to a timestamp in **2023**. A "last 15 minutes" query will not return that point in another year; use the appropriate time range when verifying. Data older than retention may also be unreadable.

### 3.5. Same write API, potentially different batch acceptance semantics

This difference **can cause migration tests to report misleading results**:

- On **InfluxDB 3 Core**, `/write` and `/api/v2/write` are **all-or-nothing**: a single invalid line causes the entire batch to be rejected.
- Native `/api/v3/write_lp` defaults to `accept_partial=true`: valid lines can be persisted while invalid lines are rejected; the request returns an error (such as `400`) even though part of the data was written.
- You can pass `accept_partial=false` on the v3 API if batches must succeed atomically. Passing this parameter to the two compatibility endpoints **does not alter** their behavior.
- The v3 API also has `no_sync`, affecting acknowledgment timing relative to durable storage persistence; never assume every HTTP success carries identical durability guarantees when switching endpoints.

**Scenario:** a batch contains `temperature_c=29.1` and `temperature_c="bad"` (same table, field type conflict). Under default native v3, one point may already be saved despite the HTTP error response. If a client retries *the whole batch*, it must account for duplicate writes and partial outcomes. Inspect written point counts and per-line errors, and design idempotent/safe retries; do not equate "same line protocol" with "same batch semantics".

The schema model also differs: InfluxDB 3 Core enforces per-table column/tag typing, forbids using the same name as both a tag and a field in the same table, and does not allow tag roles in schema to drift arbitrarily across writes. During migration, verify **data types**, **series/tags**, **units**, and **precision**.

## 4. Query compatibility is a separate contract

A successful write only proves a line protocol ingestion path works. Dashboards also depend on:

- Query HTTP endpoint and method.
- Language and functions (InfluxQL, Flux, SQL).
- How database/bucket, time range, grouping, and timestamps are selected.
- Response format (InfluxQL JSON series, Flux annotated CSV, or JSON/CSV/Arrow from the relevant API).
- Token query permissions, query engine limits, post-retention visibility, and backfill.

### 4.1. InfluxDB 1.x: InfluxQL via `/query`

```bash
# InfluxDB 1.x: query inside database plant.
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=plant" \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "machine_metrics" WHERE time >= now() - 15m GROUP BY time(1m), "device"'
```

InfluxQL has SQL-like syntax but is not full relational SQL. `MEAN`, `GROUP BY time()`, tag filters, and field operations suit metrics well. In InfluxDB 1.x, `/query` can also execute **InfluxQL administrative commands** such as creating databases or retention policies—behavior that must be checked separately during upgrades.

### 4.2. InfluxDB 2.x OSS: Flux and InfluxQL compatibility path

Flux queries are sent to `/api/v2/query` with the appropriate organization and token:

```bash
# InfluxDB 2.x OSS: Flux query, note Content-Type.
curl -X POST "http://localhost:8086/api/v2/query?org=factory-org" \
  -H "Authorization: Token ${INFLUX_TOKEN}" \
  -H "Content-Type: application/vnd.flux" \
  --data-binary '
from(bucket: "plant_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) =>
      r._measurement == "machine_metrics" and
      r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
'
```

InfluxDB 2.x OSS **also** provides `/query` for 1.x-compatible InfluxQL. However, this endpoint requires **DBRP mapping** (database + retention policy → 2.x bucket); the legacy query's `db` name does not automatically resolve to the new bucket without a valid mapping. When testing v1 queries after migrating to v2, check mappings and token permissions, not just InfluxQL syntax.

For example: define a logical mapping `(plant, autogen) → bucket plant_metrics` in v2; afterward `GET /query?db=plant&q=...` can read the target bucket. This is a compatibility layer, **not** proof that v2 manages databases/RPs identically to v1.

### 4.3. InfluxDB 3 Core: SQL and InfluxQL, no Flux

InfluxDB 3 Core supports:

- **SQL** via `/api/v3/query_sql` and Flight/gRPC clients.
- **InfluxQL** via v1-compatible `/query` or `/api/v3/query_influxql`.
- **No Flux support**. A dashboard sending `POST /api/v2/query` with an InfluxDB 2.x Flux pipeline must be rewritten and retested.

SQL example (on Core database `plant_metrics`):

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT time, device, temperature_c FROM machine_metrics WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 100"
```

InfluxQL example via **Core's** v1-compatible endpoint:

```bash
curl --get "http://localhost:8181/query" \
  -H "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "machine_metrics" WHERE time >= now() - 15m GROUP BY time(1m)'
```

**Do not automatically assume "100% of 1.x InfluxQL runs on Core".** InfluxQL was reimplemented on the v3 engine and some features differ or remain unsupported. Verify `SHOW` commands, special functions, expressions, downsampling, legacy continuous queries, and response formats before marking a query compatible.

**Read limit:** InfluxDB 3 Core has a practical limit of roughly 72 hours of data per query under the default Parquet file limit setting; this limit is distinct from retention and can affect long-history analytical dashboards. Check the running version/config and plan queries and data retention accordingly.

### 4.4. Matrix of "what runs where?"

| Query / access path | 1.x OSS | 2.x OSS | 3 Core |
|---|---|---|---|
| `GET /query` + InfluxQL | Primary | Available via compatibility + DBRP | Available via v1-compatible; verify feature support |
| `POST /api/v2/query` + Flux | Not the default 1.x API surface (depends on Flux setup) | Primary | **No** |
| `GET /api/v3/query_sql` + SQL | No | No (per Core API) | **Yes** |
| `POST /api/v3/query_influxql` + InfluxQL | No | No (per Core API) | **Yes** |
| SQL JOIN across tables on time | Not via 1.x InfluxQL | Possible via Flux joins | Available in v3 SQL; still requires proper keys and time bounds |

**Another trap:** numerically equivalent query outputs do not imply identical response schemas. A dashboard plugin expecting InfluxQL's `results[].series[]` JSON may fail to parse v3 SQL output unless switched to the right datasource/client. Run **end-to-end integration tests from dashboard to database**, rather than testing queries only in the CLI.

## 5. Administration compatibility: what breaks after writes are working

Operations commonly mistaken for "already compatible" include creating/deleting databases, setting retention, managing tokens, scheduling data-check tasks, backups, RBAC, and metric/alert exports.

### 5.1. InfluxDB 1.x: administration tied to database/RP and InfluxQL

Example on an InfluxDB 1.x environment with admin permissions enabled requiring an appropriate account:

```sql
-- InfluxQL administration on InfluxDB 1.x; NOT InfluxDB 3 SQL.
CREATE DATABASE "plant"
CREATE RETENTION POLICY "thirty_days" ON "plant" DURATION 30d REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "plant"
```

Legacy scripts may send these statements to `/query`. That **does not** prove the same commands create databases or buckets in 2.x or 3 Core. In InfluxDB 2.x, the v1 compatibility API primarily handles reads/writes; most InfluxQL database management statements **are not supported**, though `DELETE` and `DROP MEASUREMENT` are documented exceptions.

### 5.2. InfluxDB 2.x OSS: managing orgs, buckets, tokens, tasks

Write targets belong to organizations/buckets, and retention is configured on the bucket. Administration typically uses the UI, `influx` CLI, and corresponding v2 APIs:

```bash
# Example commands for InfluxDB 2.x OSS; assumes CLI host/token configured.
influx bucket create --org factory-org --name plant_metrics --retention 720h

# Bucket/token/task operations have dedicated resources and APIs.
# DO NOT send the CREATE DATABASE statements above to /query to create buckets.
```

In v2, letting v1 clients read/write a bucket requires configuring **DBRP mappings** and suitable auth. Distinguish three entities: the `database/RP` sent by the v1 client, the **mapping**, and the actual 2.x **bucket**. If a bucket is recreated or a mapping changes, legacy queries can point to different data even while returning HTTP success.

### 5.3. InfluxDB 3 Core: dedicated resources, CLI, and admin APIs

InfluxDB 3 Core uses the `influxdb3` CLI and `/api/v3/configure/...` endpoints. The following examples require an appropriate **admin token**:

```bash
# Create a Core database with 30-day retention.
influxdb3 create database \
  --host http://localhost:8181 \
  --token "${INFLUX_ADMIN_TOKEN}" \
  --retention-period 30d plant_metrics

# Equivalent HTTP API form (Core):
curl -X POST "http://localhost:8181/api/v3/configure/database" \
  -H "Authorization: Bearer ${INFLUX_ADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  --data '{"db":"plant_metrics","retention_period":"30d"}'
```

**Important retention difference:** in **InfluxDB 3 Core**, the retention period is fixed when creating the database and **cannot be modified directly later**. If a different duration is needed, create a new database with the target setting and migrate data. More flexible retention features exist in other products, such as Enterprise. Do not copy v2 scripts that "update an existing bucket's retention" to Core.

Core also has product-specific limits (such as database/table counts), admin/database token issuance, and different access controls from v2. From the fact that **Core accepts `POST /api/v2/write`**, you cannot deduce that it exposes `GET /api/v2/buckets`, `/api/v2/orgs`, or `/api/v2/tasks`. Use the management APIs **published for Core** and verify limits against your running release.

### 5.4. Old tokens do not automatically become new tokens

| Attribute | 1.x | 2.x OSS | 3 Core |
|---|---|---|---|
| Typical auth model | Username/password; optional auth toggle | API tokens scoped to org/buckets | Tokens for Core admin or resources/databases |
| Using v1 `/write` | Username/password per deployment | v1-compatible auth via supported token/mode | Core token; under Basic auth, the password value is the token |
| Write/read permissions | 1.x users/privileges | Bucket/token permissions | Core token permissions, not inherited from v2 tokens |
| Credential migration | Do not copy raw passwords expecting v2/v3 token APIs to accept them | Do not reuse v2 tokens when targeting a new Core instance | Provision/distribute Core tokens, apply least privilege, manage lifecycle |

Protect tokens with secret stores/environment variables, test **write**, **query**, and **admin** permissions separately, and avoid handing admin tokens to every agent just to silence `401/403` errors.

## 6. Telegraf case: one agent, multiple output contracts

This is the single most practical scenario for metrics/sensor operations: Telegraf collects data using input plugins and the **output plugin** dictates the target write API. Input configurations for CPU/MQTT/Prometheus can stay intact, while target, credentials, and dashboard queries must all be verified.

### 6.1. Sending to InfluxDB 2.x OSS

```toml
# Illustrative config, deployed separately from the configs below.
[agent]
  interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "plant_metrics"
```

### 6.2. Keeping the v2 output to write to InfluxDB 3 Core

```toml
# Writes via v2-compatible /api/v2/write on Core.
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  organization = ""
  bucket = "plant_metrics"
```

For **Core**, `organization=""` and `bucket="plant_metrics"` designate the Core database, **not an automatic migration of 2.x organizations and buckets into Core**. The token must be issued by the Core instance. This reduces changes on the **write** path, while queries, dashboards, and tasks still must be updated independently.

### 6.3. Using Telegraf's native v3 output

```toml
# Telegraf >= 1.38; sends to /api/v3/write_lp.
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "plant_metrics"
```

The native v3 output is the natural choice for new workloads once ready to update config. On older Telegraf releases, you can keep `outputs.influxdb` (v1) or `outputs.influxdb_v2` (v2) with compatible APIs; never mistake a compatible write endpoint for compatible CLI/administration.

**Note for v1 output targeting Core:** InfluxData docs instruct setting `skip_database_creation = true` because Core **does not support creating databases via the v1 API**. If the agent attempts a v1 database creation call before writing, errors can occur even though `POST /write` itself is valid. This clearly shows how *administration incompatibility* can indirectly break a write path.

### 6.4. Prometheus, MQTT inputs, and schema shifts

Even when requests use a compatible endpoint, ingesting metrics into InfluxDB 3 Core still requires reviewing mappings:

- Tags should describe entities useful for filtering/grouping, like `device`, `site`; fields hold measurements, like `temperature_c`, `usage_percent`.
- For Telegraf `inputs.prometheus` into Core, InfluxData recommends `metric_version = 1` to avoid creating overly wide, sparse tables caused by metric version 2 formatting. Prometheus listeners likewise require checking the version option.
- Do not change units or field types between old and new clients without checking; float and string `temperature_c` values in the same table cause schema conflicts.
- Keep timestamp precision accurate, monitor write error rates, queues/buffers, lag, and reconciled point counts; do not treat "requests sent" metrics as proof of "points persisted and queryable".

## 7. Migration case study: why "green Telegraf" can still hide a broken alert

**Context:** a factory temperature monitoring system runs InfluxDB 2.x OSS:

- Telegraf `outputs.influxdb_v2` → bucket `plant_metrics` (org `factory-org`).
- Dashboards query using Flux `from(bucket: "plant_metrics") |> range(...)`.
- A Flux task computes hourly averages into bucket `plant_hourly`.
- Automation calls `/api/v2/buckets` to manage retention and create new buckets.
- Alerts trigger when temperature exceeds 38°C for 5 minutes; the app's ingest check only verifies HTTP `204`.

**Pointing Telegraf's host to InfluxDB 3 Core** with a Core token makes fresh data show up. However:

1. Flux dashboards fail because Core **does not support Flux**.
2. Flux tasks and `/api/v2/tasks` are not Core admin resources; they must be redesigned with an alert/processing/scheduler mechanism supported by the target product.
3. v2 retention scripts no longer fit the model: Core sets retention at database creation, rather than mutating it in-place like a 2.x bucket.
4. If the old `bucket` was `plant_metrics` while the team created Core database `plant_metrics_new`, requests can write to the wrong target or fail/misroute depending on permissions and endpoints; "HTTP 204" does not prove the migration is right.
5. Dashboards rewritten in SQL still require checking query intervals, Core limits, timezone interpretation, and alert thresholds; do not simply swap `from()` for `SELECT`.
6. Historical data **does not copy itself** just because the write API is compatible. If dashboards need pre/post-upgrade comparisons, plan export/import/backfill and period-over-period reconciliation.

**Improved design:** create the Core database/retention first; issue a database token for Telegraf; choose between v2-compatible or native v3 output; migrate queries/alerts and tasks intentionally; run dual-write or a canary slice if feasible; reconcile data quality; then switch dashboards and primary write traffic.

## 8. Contract test suite before switching versions

Treat migration as **three separate test gates**. "PASS" must rest on observed evidence, not assumptions based on endpoint names.

| Test | How to execute | PASS criteria |
|---|---|---|
| **Write-1: auth/write target** | Send a test point tagged `migration_check=yes` to the designated database using a least-privilege token. | HTTP succeeds and reading back finds it in the **exact database/table**, with tags/fields intact. |
| **Write-2: timestamp/precision** | Write a point with a known timestamp using `precision=s` (v1/v2) or `precision=second` (v3). | Timestamp reads back in accurate UTC, not shifted by decades. |
| **Write-3: faulty batch** | Send two lines, one valid and one with a field type conflict, into an isolated test table. | All-or-nothing or partial behavior matches the chosen endpoint; client handles errors cleanly. |
| **Query-1: query language** | Call the exact endpoint and language actually used by dashboards. | No unsupported syntax/endpoint errors; results and time groupings are valid. |
| **Query-2: data reconciliation** | Compare point counts and AVG/MIN/MAX by site/device over a fixed window against the legacy source. | Differences within agreed tolerances, with nulls/late arrivals/retention accounted for. |
| **Query-3: dashboard/alert** | Open dashboards and trigger a test threshold to verify notifications/processing paths. | Panels render accurately; alerts fire and resolve per rules. |
| **Admin-1: resources/permissions** | Use the **target's** CLI/API to create DBs/test tokens and verify read-only/write-only enforcement. | Resources are managed through the target version's API and permissions hold. |
| **Admin-2: retention/backup** | Verify retention enforcement and test a restore procedure per the product's model. | Data lifecycle and restore capability meet requirements. |
| **Admin-3: automation** | Re-run provisioning, task/downsampling, error-reporting, and monitoring jobs. | No remaining references to unsupported legacy endpoints or admin behaviors. |

### 8.1. Symptom-based troubleshooting

| Symptom | Possible cause | Next check |
|---|---|---|
| `204` on write yet dashboard is blank | Wrong database/bucket, wrong time range, Flux query on Core, query token lacks permission | Use the target's native query to read the exact table/tag/timestamp just sent. |
| `401`/`403` on Core `/write` | Still passing v1 password or v2 token, wrong token scope | Issue Core token; check Bearer/Token header format per endpoint. |
| `400` writing to Core | Wrong precision, field type conflict, bad line in batch, invalid tag/field schema | Inspect error body, line number, and endpoint partial-write rules. |
| `404`/unsupported at `/api/v2/query` | Sending a 2.x Flux query to Core | Rewrite in SQL or InfluxQL verified on Core. |
| `CREATE DATABASE` sent to `/query` errors | Applying 1.x admin model on 2.x/3 Core | Create buckets via v2 API or databases via v3 Core CLI/API. |
| `SHOW RETENTION POLICIES` behaves differently | Applying 1.x database/RP mental model to 2.x buckets / Core DBs | Inspect retention directly on the target version's resource model. |
| Fewer points stored than sent despite partial HTTP error | Native v3 `accept_partial=true` persisted valid lines | Reconcile actually stored data, fix offending lines, and retry carefully. |

### 8.2. Pre-cutover checklist

1. **Identify exact target:** InfluxDB 1.x, 2.x OSS, 3 Core, or another v3 product; record version, edition, endpoints, and token type.
2. **Map resources:** 1.x database/RP → 2.x bucket/org → 3 Core database; specify actual data migration rather than relying on name matching.
3. **Freeze telemetry schema:** measurements/tables, tags, fields, field types, units, and timestamp precision.
4. **Test writes:** canonical point, schema errors, partial batch behavior, retries, and authentication.
5. **Test reads:** all dashboard Flux/InfluxQL/SQL queries, response formats, time ranges, backfill, and timezones.
6. **Test administration:** tokens, database/bucket creation, retention, backup/restore, tasks, alerts, permissions.
7. **Monitor cutover:** write error rates, ingest lag, query latency, blank panels, missed alerts; keep a documented fallback to the old system per ops runbook.

## 9. Worked scenario exercises

### Exercise 1 – "Is changing the URL enough?"

A team uses InfluxDB 2.x OSS and Telegraf v2 output. They change the URL to Core, set `bucket="telemetry"`, `organization=""`, and use a Core token; `POST /api/v2/write` succeeds. Dashboards still send Flux to `/api/v2/query` and fail.

**Question:** Is the system compatible?

**Solution:** **Write-path compatible only.** Add read verification on Core via SQL or InfluxQL, rewrite dashboard queries and alert rules to a supported language/API, and review automation and retention. Evaluate migration across all three dimensions rather than concluding from HTTP `204` alone.

### Exercise 2 – Choose the right endpoint

Fill in the endpoint, target parameter, and language:

| Requirement | Answer |
|---|---|
| Write from a v1 client to InfluxDB 3 Core | `POST /write?db=telemetry` with Core token, line protocol |
| Write from a v2 client to InfluxDB 3 Core | `POST /api/v2/write?bucket=telemetry`; `bucket` is the Core database |
| Build a new native client for InfluxDB 3 Core | `POST /api/v3/write_lp?db=telemetry` |
| Query Flux on 2.x OSS | `POST /api/v2/query?org=...` + Flux |
| Query SQL on 3 Core | `GET/POST /api/v3/query_sql` + SQL |
| Query legacy InfluxQL on 3 Core | `GET/POST /query` + InfluxQL, verifying supported features |
| Change retention of an existing Core database | No in-place equivalent to a v2 bucket update; create a new Core database and migrate if a different duration is required |

### Exercise 3 – Designing batch error handling

Using Core's native `/api/v3/write_lp`, you send 100 lines where line 42 has a field type mismatch. The server returns an HTTP error, yet 99 lines may have been written.

**Suggested solution:** inspect the error response, log the rejected lines, deduplicate/retry selectively; **never** assume "all 100 lines failed" solely from HTTP `400`. If atomic batches are required, pass `accept_partial=false` and verify retry policy. Note that Core's v1/v2-compatible endpoints behave differently by default: all-or-nothing.

### Exercise 4 – Classifying a compatibility failure

An `influx bucket update` script on 2.x changes bucket retention. After moving to 3 Core, the script stops working. Is this a **write, query, or administration** compatibility failure?

**Answer:** **Administration**. Switch to Core's database/retention model and account for the constraint that retention is set only at database creation, rather than calling v2 bucket APIs.

## 10. Takeaways when working across InfluxDB generations

| When you see the statement… | Always check… |
|---|---|
| “Compatible with InfluxDB v1/v2” | Does it mean **write endpoints**, InfluxQL read endpoints, or any resource management APIs? |
| “Supports line protocol” | Are database/bucket targets, authentication, precision, and batch semantics the same? |
| “Supports InfluxQL” | Are functions, HTTP query routes, DBRP, admin statements, and response formats compatible? |
| “Supports SQL” | This is v3 SQL for time-series analytics; not Flux and not full OLTP SQL behavior. |
| “Telegraf is writing cleanly” | Have dashboards, alerts, tasks, retention, backups, tokens, and backfills been tested independently? |

**Conclusion:** Different InfluxDB generations may share **line protocol** and certain **HTTP write endpoints**, yet **write protocols, query languages, and administrative tools form three distinct contracts**. A successful migration must verify each layer against real data, permissions, and operational tasks. This is the foundation for operating InfluxDB responsibly for metrics, sensors, events, and alerting over the long term.

## Official documentation for version verification

1. InfluxDB 1.x – HTTP API and v2 write compatibility: https://docs.influxdata.com/influxdb/v1/api/
2. InfluxDB 2.x OSS – Quick start write/query (Flux and InfluxQL): https://docs.influxdata.com/influxdb/v2/api/quick-start/
3. InfluxDB 2.x OSS – InfluxDB 1.x compatibility API and DBRP mapping: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/
4. InfluxDB 3 Core – Compatibility write APIs `/write`, `/api/v2/write`: https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/
5. InfluxDB 3 Core – Native `/api/v3/write_lp`, precision, and partial writes: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
6. InfluxDB 3 Core – SQL, InfluxQL, and no Flux support: https://docs.influxdata.com/influxdb3/core/get-started/query/
7. InfluxDB 3 Core – Query HTTP endpoints: https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/
8. InfluxDB 3 Core – Creating databases/retention: https://docs.influxdata.com/influxdb3/core/admin/databases/create/
9. InfluxDB 3 Core – Telegraf `influxdb_v3`, v1/v2 compatibility: https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/
10. InfluxDB 3 – Choosing the right product and supported APIs: https://docs.influxdata.com/influxdb3/which-influxdb-3/
