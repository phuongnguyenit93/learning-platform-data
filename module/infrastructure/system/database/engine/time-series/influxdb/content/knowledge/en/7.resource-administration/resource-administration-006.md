# Mapping Database–Retention Policy to Buckets Using DBRP in InfluxDB 2.x

> **Chapter: Resource Administration.** This lesson belongs to module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`: learn how to organize and query time-series data for metrics, sensors, and events; distinguish tags, fields, timestamps, and InfluxDB generations; operate Telegraf, retention, and alerting. The focus of this lesson is **DBRP mapping (Database and Retention Policy mapping)** in **InfluxDB OSS 2.x**—the mapping layer that allows clients and dashboards using InfluxDB 1.x `database[/retention policy]` conventions to work with 2.x **buckets**. Content follows InfluxDB OSS 2.x APIs, CLI, and docs; certain automatic behaviors are explicitly documented for **InfluxDB OSS 2.10**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **database** and **retention policy (RP)** in 1.x, **organization** and **bucket** in 2.x, and why DBRP mapping is needed during upgrades.
2. Distinguish **RP names used for routing** from **actual retention periods**; understand that DBRP mapping neither copies data nor creates new retention policies.
3. Recognize **virtual DBRP mappings** inferred from bucket names versus **explicit DBRP mappings** created by administrators.
4. Use `influx v1 dbrp create/list/update/delete` and `/api/v2/dbrps` to manage mappings, understanding the effect of `--default`.
5. Test both **v1-compatible** `/write`, `/query` paths and compare them against **native v2** `/api/v2/write`, `/api/v2/query`.
6. Configure Telegraf/Grafana to use InfluxQL via DBRP when required, and diagnose mapping errors, authentication, bucket permissions, precision, and data timestamps.
7. Plan safe migrations and rollbacks when modifying DBRPs so clients do not write to the wrong bucket or dashboards read the wrong source.

## 2. Why Does DBRP Mapping Exist?

### 2.1. Two Different Resource Management Models

**InfluxDB 1.x OSS:**

- A **database** can have multiple **retention policies**.
- For example, database `telemetry` has RP `raw` holding raw measurements and RP `hourly` holding aggregated data.
- Clients write via `POST /write?db=telemetry&rp=raw` and query with InfluxQL via `GET /query?db=telemetry&rp=raw&q=...`.
- One RP can be marked **default**; if a request omits `rp`, the server selects the database's default RP.

**InfluxDB 2.x OSS:**

- The primary governance hierarchy is **organization → bucket**.
- A bucket holds time-series data and has its own **retention period** (e.g., 30 days, 365 days, or infinite depending on config).
- Native v2 clients write via `POST /api/v2/write?org=factory-org&bucket=telemetry_raw_30d` and query Flux using `from(bucket: "telemetry_raw_30d")`.
- There are no physical database and RP objects matching the 1.x model.

**DBRP mapping** bridges the two:

```mermaid
flowchart LR
    A["v1 Client / Telegraf v1 / Grafana InfluxQL"]
    E["/write or /query + db=telemetry, rp=raw"]
    M["DBRP mapping service"]
    B[("Bucket telemetry_raw_30d<br/>InfluxDB OSS 2.x")]
    A --> E --> M
    M -->|"bucket ID"| B
    C["v2 Client / Flux"]
    C -->|"/api/v2/write or from(bucket: ...)"| B
```

v1-compatible paths undergo **DBRP resolution** before reaching the target bucket. Native v2 paths specify the bucket directly and **do not use DBRP mapping**.

### 2.2. End-to-End Sample Configuration

Suppose a system collects sensor temperatures, host CPU, and HTTP metrics:

| Component | Name / Value |
|---|---|
| Target InfluxDB | InfluxDB **OSS 2.x**, URL `http://localhost:8086` |
| Organization | `factory-org` |
| Database per v1 clients | `telemetry` |
| v1 RP for raw data | `raw` — **default** |
| Corresponding v2 bucket | `telemetry_raw_30d`, retention **30 days** |
| v1 RP for hourly rollup | `hourly` — non-default |
| Corresponding v2 bucket | `telemetry_hourly_365d`, retention **365 days** |
| Example measurement | `sensor_temperature`, tags `site,device_id`, field `value_c` |

Intended administrative mapping table:

| v1 DB | v1 RP | Default? | v2 Bucket (display name) | Actual Bucket Retention |
|---|---|---|---|---|
| `telemetry` | `raw` | Yes | `telemetry_raw_30d` | 30 days |
| `telemetry` | `hourly` | No | `telemetry_hourly_365d` | 365 days |

**Always record the bucket ID**, not just the bucket name. The DBRP API/CLI binds mappings to a **bucket ID**. Bucket names are human-readable labels; if you delete and recreate a bucket with the same name, its ID changes, and old mappings will not automatically point to the new bucket.

## 3. DBRP Mapping Is Routing, Not a Physical Retention Policy

This is the most critical point for avoiding operational mistakes.

- The pair `(database, rp)` is a **logical v1 key** used by clients.
- A DBRP mapping routes that key to **one bucket ID** inside an InfluxDB 2.x organization.
- **Bucket retention** determines how long data is kept, not the RP name string.
- RP names like `raw`, `autogen`, or `thirty_days` are purely **labels** in the compatibility mapping; they do not enforce "retain forever" or "retain exactly 30 days."
- Creating a DBRP mapping **does not move data** between buckets. If you point a mapping to an empty bucket, v1 dashboards will appear empty even though the old bucket still holds data.
- A specific **DB + RP combination** maps to **only one bucket** at a time. Creating another explicit mapping for the same combination can **overwrite the previous route**.

**Example:** `(telemetry, raw)` currently points to bucket `telemetry_raw_30d`. If an administrator changes that bucket's retention to 7 days (using the v2 workflow), older points expire under the new policy even though the RP name stays `raw`. Conversely, renaming the RP from `raw` to `raw_7d` in the mapping **does not change the bucket's retention**.

### 3.1. Default RP Selection Behavior

A logical database can have multiple RP mappings. When a v1 request **omits `rp`**, InfluxDB selects the logical database's **default RP**:

```text
/write?db=telemetry                    --> (telemetry, default=raw) --> bucket RAW
/write?db=telemetry&rp=raw             --> (telemetry, raw)         --> bucket RAW
/write?db=telemetry&rp=hourly          --> (telemetry, hourly)      --> bucket HOURLY

/query?db=telemetry&q=SELECT...        --> (telemetry, default=raw) --> bucket RAW
/query?db=telemetry&rp=hourly&q=...    --> (telemetry, hourly)      --> bucket HOURLY
```

The `--default` flag on `influx v1 dbrp create` designates that RP as the database's default. Changing default can cause **all clients omitting `rp` to switch targets simultaneously**. Before changing it, inventory agents/dashboards and test requests both with and without `rp`.

### 3.2. What Does DBRP Not Solve?

DBRP **does not**:

- Provide full v1 administrative InfluxQL syntax such as `CREATE DATABASE`, `CREATE RETENTION POLICY`, or `CREATE CONTINUOUS QUERY` in InfluxDB 2.x.
- Turn a bucket into a `<database>/<rp>` directory for manual file copying.
- Translate Flux into InfluxQL or vice versa; the two languages keep distinct APIs and capabilities.
- Migrate historical data, perform downsampling, enforce schemas, or deduplicate points for applications.
- Replace authentication and authorization: tokens or v1-compatible credentials must still hold **read/write permissions** on the target bucket.

Specifically, InfluxQL on 2.x's v1-compatible endpoint has documented limitations. InfluxData states `SELECT ... INTO` is **not supported**; database administration commands via InfluxQL are likewise unsupported, except certain permitted `DELETE` and `DROP MEASUREMENT` statements. Move bucket/retention management to the v2 CLI/API and downsampling jobs to Flux tasks or external pipelines.

## 4. Virtual DBRP Mappings vs. Explicit DBRP Mappings

### 4.1. Virtual DBRP Mappings: Inferred from Bucket Names

In InfluxDB 2.x OSS releases supporting this feature (explicitly documented in **2.10**), when a bucket has no explicit mapping, the service exposes a **virtual DBRP mapping** derived from its name:

| Bucket Name (v2) | Inferred v1 DB | Inferred v1 RP |
|---|---|---|
| `telegraf` | `telegraf` | `autogen` |
| `factory/raw` | `factory` | `raw` |
| `factory/hourly` | `factory` | `hourly` |
| `telemetry_raw_30d` | `telemetry_raw_30d` | `autogen` |

If the bucket name **contains a `/`**, the prefix before the slash is the database and the suffix is the RP. If **there is no slash**, the DB equals the bucket name and the RP is `autogen`. If the database lacks a default RP, the inferred mapping may be chosen as default.

**Important:** in 2.10, virtual mappings are **read-only**: you cannot edit or delete them directly. To change routing, create an **explicit mapping** via CLI/API. Across different 2.x versions, check your actual version/docs; never assume every 2.x system shares identical auto-mapping behavior.

### 4.2. Explicit DBRP Mappings: Preserving Legacy DB/RP Names Deliberately

If the bucket is `telemetry_raw_30d` while v1 clients send `db=telemetry&rp=raw`, the bucket name **does not automatically produce that pair**. You need explicit mappings:

```text
(telemetry, raw)    ----> bucket ID A (telemetry_raw_30d)
(telemetry, hourly) ----> bucket ID B (telemetry_hourly_365d)
```

Use virtual mappings only when bucket naming fits legacy API conventions. When an organization needs distinct legacy names, independent bucket names, or controlled default selection, explicit mappings give predictable governance.

### 4.3. Misconception About `autogen`

In InfluxDB 1.x, `autogen` is commonly the default RP. In 2.x, virtual mapping may label a slash-less bucket with RP `autogen`, **yet that bucket still enforces its configured 2.x retention**. Never assume "`autogen` = keep forever" when dealing with 2.x DBRP.

## 5. Hands-On: Creating DBRPs with the InfluxDB OSS 2.x CLI

**Assumptions:** running InfluxDB OSS 2.x at `http://localhost:8086`, organization `factory-org`, and `influx` CLI authenticated with a token permitted to manage buckets and DBRPs. Shell examples use Bash; in PowerShell, adjust environment variable syntax and line continuations while keeping flag names identical.

### 5.1. Step 1 — Create Real Buckets and Set Retention

```bash
# InfluxDB 2.x OSS: create two buckets. Requires CLI connected to target host/org/token.
influx bucket create --org factory-org --name telemetry_raw_30d --retention 720h
influx bucket create --org factory-org --name telemetry_hourly_365d --retention 8760h

# Inspect details, especially bucket ID, organization, and retention.
influx bucket list --org factory-org
```

**Note:** `720h` is **30 × 24 hours**, and `8760h` is **365 × 24 hours**, used for this example. Actual retention is determined by **bucket** retention. When handling late-arriving data, pick a retention long enough for replay/backfill and operational policy.

Record the two real IDs from `influx bucket list`:

```text
BUCKET_RAW_ID    = <bucket ID of telemetry_raw_30d>
BUCKET_HOURLY_ID = <bucket ID of telemetry_hourly_365d>
```

Never hardcode a fake example ID and run it directly in production. **Never pass a bucket name to `--bucket-id`**.

### 5.2. Step 2 — Inspect Existing Mappings Before Creating

```bash
# Read first to avoid overwriting legacy client routes.
influx v1 dbrp list --org factory-org
influx v1 dbrp list --org factory-org --db telemetry
```

Check whether `(telemetry,raw)` or `(telemetry,hourly)` already exists; record bucket IDs, default flags, and mapping types. If a mapping already points to another bucket, assess impact before modifying it.

### 5.3. Step 3 — Create Explicit Mappings

```bash
# In Bash, assign real IDs to variables; never store tokens in scripts.
BUCKET_RAW_ID="REPLACE_WITH_REAL_RAW_BUCKET_ID"
BUCKET_HOURLY_ID="REPLACE_WITH_REAL_HOURLY_BUCKET_ID"

# telemetry + raw -> raw bucket; mark raw as default RP.
influx v1 dbrp create \
  --org factory-org \
  --db telemetry \
  --rp raw \
  --bucket-id "$BUCKET_RAW_ID" \
  --default

# telemetry + hourly -> rollup bucket; omit --default.
influx v1 dbrp create \
  --org factory-org \
  --db telemetry \
  --rp hourly \
  --bucket-id "$BUCKET_HOURLY_ID"
```

`--default` should be placed only on the designated default RP. Each logical database should have **one clear default RP**; changing default redirects every client omitting `rp`.

### 5.4. Step 4 — Verify Routing via Mapping List

```bash
influx v1 dbrp list --org factory-org --db telemetry
influx v1 dbrp list --org factory-org --db telemetry --default
```

**PASS Criteria:** both `(telemetry,raw)` and `(telemetry,hourly)` appear with matching bucket IDs, and only `raw` is marked default. If the CLI returns "not found", "conflict", or permission errors, setup is not complete.

**Never use `SHOW RETENTION POLICIES` instead of `influx v1 dbrp list`** to administer mappings. In 2.x, the v2 CLI/API is the authoritative source of truth.

## 6. Creating, Reading, Updating, and Deleting DBRPs via HTTP API v2

InfluxDB OSS 2.x provides a **DBRP API**:

| Operation | HTTP | API |
|---|---|---|
| Create explicit mapping | `POST` | `/api/v2/dbrps` |
| List mappings | `GET` | `/api/v2/dbrps?orgID=...` |
| Update explicit mapping | `PATCH` | `/api/v2/dbrps/{dbrpID}?orgID=...` |
| Delete explicit mapping | `DELETE` | `/api/v2/dbrps/{dbrpID}?orgID=...` |

The API requires `Authorization: Token <token>` with appropriate permissions. Never put real tokens in repositories, public command logs, or URL query strings.

### 6.1. Creating a Mapping with POST

JSON body matching the API schema uses keys **`bucketID`**, **`database`**, **`retention_policy`**, **`orgID`** (or `org`), and **`default`**:

```json
{
  "bucketID": "REAL_RAW_BUCKET_ID",
  "database": "telemetry",
  "retention_policy": "raw",
  "orgID": "REAL_ORG_ID",
  "default": true
}
```

Bash example using previously looked-up real IDs:

```bash
# Run only in authorized admin environments when the mapping is not colliding.
# INFLUX_TOKEN, ORG_ID, and BUCKET_RAW_ID must be valid values.
curl --request POST "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: application/json" \
  --data "{
    \"bucketID\": \"${BUCKET_RAW_ID}\",
    \"database\": \"telemetry\",
    \"retention_policy\": \"raw\",
    \"orgID\": \"${ORG_ID}\",
    \"default\": true
  }"
```

Creating via CLI **or** API achieves the same goal; in the same lab you do not need to create the same pair twice, since the second call can overwrite the earlier mapping.

### 6.2. Reading Mappings with GET

```bash
curl --get "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "orgID=${ORG_ID}" \
  --data-urlencode "database=telemetry"
```

The response provides the mapping ID, database/RP, bucket ID, and default/virtual flags depending on version. **Do not confuse the mapping ID with the bucket ID**: they are two distinct resources.

### 6.3. Update/Delete: Operations Affecting Live Systems

```bash
# Syntax reference only: replace DBRP_ID/ORG_ID with real values.
# Updates an explicit mapping by ID; never use on virtual mappings.
influx v1 dbrp update \
  --org factory-org \
  --id "$DBRP_ID" \
  --rp raw \
  --default

# Deletes an explicit mapping by ID (check active clients first).
influx v1 dbrp delete \
  --org factory-org \
  --id "$DBRP_ID"
```

- **Virtual mappings are read-only**; never run `update/delete` directly on them. Create an explicit mapping to override when needed.
- Changing default can immediately redirect clients omitting `rp` to a different bucket.
- Deleting a mapping **does not delete the bucket or its data**, yet legacy clients may fail to route or fall back to a different virtual mapping.
- Changing a DBRP's target bucket can overwrite the existing mapping. **Historical data is not automatically moved from the old bucket to the new bucket.**
- Maintain backups/snapshots, record pre-change mapping state, and read back state after every modification.

For HTTP `PATCH/DELETE`, check docs for your exact version before automating; the API requires `orgID` as a query parameter and takes the mapping ID, not the bucket ID.

## 7. Testing Writes via the v1-Compatible API in InfluxDB 2.x

After creating mappings, verify the **actual end-to-end path**. A mapping appearing in the list does not prove Telegraf has write permissions or that points land in the right bucket.

### 7.1. Writing a Point to the `raw` RP

Using line protocol—measurement `sensor_temperature`, tags `site=hcm,device_id=s01`, float field `value_c=28.4`, and Unix seconds timestamp:

```text
sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200
```

That timestamp corresponds to **2026-12-01T10:00:00Z**. In InfluxDB OSS 2.x, pass `precision=s` when sending seconds; without precision, the default is typically nanoseconds.

```bash
# InfluxDB OSS 2.x, v1-compatible write; mapping (telemetry,raw) already exists.
curl -i --request POST \
  "http://localhost:8086/write?db=telemetry&rp=raw&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s01 value_c=28.4 1796119200'
```

`/write` accepts **db + rp**, and the DBRP service resolves `(telemetry,raw)` to a bucket ID. A successful request typically returns `204 No Content`. Next, you must **query back** and verify bucket, time, tags, and field. An HTTP 204 alone never proves routing, timestamp precision, or retention.

### 7.2. Writing Without `rp`: Verifying Default

```bash
curl -i --request POST \
  "http://localhost:8086/write?db=telemetry&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s02 value_c=28.9 1796119210'
```

This path must route to the **default RP `raw`** if mapped as in Section 5. If the point lands in a different bucket, default may differ from expectations, a virtual mapping may be interfering, or the client passed the wrong database.

### 7.3. Writing via Native v2 API for Comparison

```bash
# Native v2 client writes directly to the bucket without DBRP.
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=factory-org&bucket=telemetry_raw_30d&precision=s" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-binary 'sensor_temperature,site=hcm,device_id=s03 value_c=29.2 1796119220'
```

Here the client specifies the **bucket directly**. If native v2 writes/reads succeed while v1 `/write` fails, check **DBRP** and v1-compatible auth rather than suspecting the write engine.

> **Historical Data Note:** `2026-12-01` is a fixed example; a `now() - 15m` query on another day will not return it. If bucket retention is 30 days and the current date is more than 30 days after event time, data will be expired and readback will fail due to retention, not mapping.

## 8. Testing Queries via InfluxQL and Flux

### 8.1. Reading with InfluxQL `/query` Through DBRP

```bash
# Uses InfluxQL on the v1-compatible endpoint of InfluxDB OSS 2.x.
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "rp=raw" \
  --data-urlencode "q=SELECT \"value_c\" FROM \"sensor_temperature\" WHERE time >= '2026-12-01T09:59:00Z' AND time < '2026-12-01T10:02:00Z' ORDER BY time ASC"
```

Expected output includes points s01/s02/s03 if all three writes in Section 7 succeeded, targeted the same bucket, and remain within retention. The query returns JSON series containing `time` and `value_c`.

Querying v1 without passing `rp`:

```bash
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT COUNT(\"value_c\") FROM \"sensor_temperature\" WHERE time >= '2026-12-01T09:59:00Z' AND time < '2026-12-01T10:02:00Z'"
```

If the default RP is `raw`, this queries the raw bucket. To inspect RP `hourly`, pass `rp=hourly` and query a **measurement actually written to the hourly bucket**, such as `sensor_temperature_1h`. DBRP does not generate rollup data by itself.

### 8.2. Reading Directly with Flux on InfluxDB 2.x OSS

```flux
// Flux uses bucket names directly; no DBRP mapping needed.
from(bucket: "telemetry_raw_30d")
  |> range(
    start: 2026-12-01T09:59:00Z,
    stop: 2026-12-01T10:02:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "sensor_temperature" and
    r._field == "value_c"
  )
  |> keep(columns: ["_time", "site", "device_id", "_value"])
```

Run the pipeline in the Flux UI or via `POST /api/v2/query?org=factory-org` with a bucket-read token. A valuable diagnostic comparison is:

```text
InfluxQL via /query: db=telemetry, rp=raw  --> mapping --> bucket telemetry_raw_30d
Flux via /api/v2/query: from(bucket: "telemetry_raw_30d") --> direct bucket
```

If Flux finds the points while InfluxQL does not, check mapping/routing, default RP, permissions, and InfluxQL syntax. If neither finds them, inspect write results, timestamps, retention, measurement/field names, and ingestion errors.

### 8.3. Notes on Response Formats and Query Engines

- InfluxQL typically returns JSON structured by **series/tags/time**; Flux returns tables with `_measurement`, `_field`, `_time`, `_value`.
- Dashboards require the matching datasource/plugin; do not assume both query APIs emit the same JSON schema.
- `GROUP BY time(5m), "device_id"` in InfluxQL groups series by tags; Flux uses `aggregateWindow()` with its own group keys.
- DBRP is a **routing** tool—it does not rewrite InfluxQL into Flux; meanwhile, InfluxDB **3 Core** provides SQL/InfluxQL with a different resource model and **does not use 2.x OSS DBRP** as its primary resource abstraction.

## 9. Using DBRP with Telegraf and Grafana

### 9.1. Telegraf Output v1: Requires DBRP and Compatible Auth

When you cannot yet upgrade Telegraf configs, the `outputs.influxdb` (v1) plugin can write to InfluxDB OSS 2.x via `/write`. Example:

```toml
# Telegraf v1 output targeting InfluxDB OSS 2.x
# DBRP (telemetry,raw) and bucket permissions already created.
[[outputs.influxdb]]
  urls = ["http://influxdb2:8086"]
  database = "telemetry"
  retention_policy = "raw"
  skip_database_creation = true
  username = "telegraf-v1"
  password = "${INFLUX_V1_PASSWORD}"
```

**Explanation:**

- `database` and `retention_policy` pass the v1 client's DBRP key.
- `skip_database_creation = true` prevents the agent from attempting v1 database creation statements, which are not how buckets are created in 2.x.
- `username/password` here are **v1-compatible authorization** credentials created in InfluxDB 2.x OSS, not the 2.x Web UI login username/password.
- If a client supports token authentication instead of password, you may use a token per documented compatibility methods, while still checking bucket permissions and actual auth behavior.
- URL `http://influxdb2:8086` applies when Telegraf runs on the same Docker Compose network; running on the host requires the published host URL.

Creating v1-compatible auth via CLI (illustrating scope):

```bash
influx v1 auth create \
  --org factory-org \
  --username telegraf-v1 \
  --write-bucket "$BUCKET_RAW_ID"
```

The CLI prompts/sets the password per its interactive flow. Grant only **write-bucket** to an agent if it does not need to read—never grant org-wide privileges to every collector.

### 9.2. Telegraf Output v2: No DBRP Needed

When upgrading Telegraf to native v2:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://influxdb2:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory-org"
  bucket = "telemetry_raw_30d"
```

v2 clients write directly to the bucket; changing default DBRP **has no effect on routing** for v2 outputs. Still verify retention, tags/fields, timestamp precision, lag, retries, and token permissions.

**Transition strategy:** keep v1-compatible paths for unmigrated agents while onboarding new agents with native v2; only consider deleting mappings once zero v1 clients depend on them.

### 9.3. Grafana Using InfluxQL

In a Grafana InfluxDB **InfluxQL** datasource, Database, User/Password or Token, and HTTP URL fields must reflect the logical DBRP, for example:

| Datasource Field | Illustrative Value |
|---|---|
| Query language | **InfluxQL** |
| URL | `http://influxdb2:8086` |
| Database | `telemetry` |
| Retention policy | `raw` (or rely on configured default) |
| Authentication | Bucket-read token or v1-compatible credentials |

Grafana queries using InfluxQL via `/query`; DBRP resolves the bucket. For a Grafana **Flux** datasource, configure native v2 organization/bucket/token and omit DBRP. Grafana fields vary slightly by plugin version, so always validate with an actual panel query rather than just saving the datasource successfully.

## 10. Common Errors and Diagnosis

| Symptom | Possible Cause | Diagnostic Check |
|---|---|---|
| `database not found` or RP fails to resolve | Missing DBRP, typo in DB/RP, or wrong default RP | Run `influx v1 dbrp list --db telemetry`, check exact case |
| v1 `/write` fails while native `/api/v2/write` succeeds | Mapping or v1-compatible auth misconfigured | Compare `db/rp` with mappings; check token/v1 auth |
| InfluxQL dashboard blank while Flux sees data | InfluxQL points to a different bucket | Call `/query` with explicit `rp` and verify bucket ID |
| Omitting `rp` sends data to "another store" | Default RP changed | Inspect `--default` and all clients omitting RP |
| Dashboard shows stale data after changing mapping | Historical data does not migrate automatically | Query old and new buckets with Flux; plan backfill |
| `401/403` | Expired/lacking token or used 2.x UI password | Verify auth mechanism, bucket permissions, and v1 auth |
| `400` on write | Bad line protocol, field type conflict, or timestamp precision | Read error body; check `precision=s/ms/ns` |
| `now() - 15m` query empty | Historical timestamps or past bucket retention | Query fixed time range and check bucket retention |
| `CREATE DATABASE` from v1 client errors | InfluxQL admin commands unsupported as in 1.x | Use `influx bucket create` and `influx v1 dbrp create` |
| Virtual mapping cannot be updated/deleted | Virtual mappings are read-only | Create an explicit mapping to override |
| Deleting mapping breaks v1 clients | Clients lost DBRP route | Restore explicit mapping from saved config; confirm bucket still exists |
| Grafana `SELECT ... INTO` fails | 2.x InfluxQL compatibility omits `INTO` | Use Flux tasks/jobs to downsample into rollup bucket |

### 10.1. 5-Minute Investigation Runbook

When a v1 path breaks, trace from **request identity to storage**:

1. Record whether the call hits `/query` or `/write`, plus host, DB, RP, precision, and query range—without logging tokens.
2. Run `influx v1 dbrp list --db ...` to locate the mapping; check default RP if `rp` was omitted.
3. Cross-check the mapping's bucket ID against real buckets via `influx bucket list`.
4. Send a native v2 request to the real bucket with the same token to isolate engine/permission issues from mapping issues.
5. Query the bucket directly with Flux over the same time window and compare against equivalent InfluxQL.
6. Check retention and timestamp precision; late data may be filtered by retention.
7. Before editing a mapping, snapshot before/after state and re-test both clients specifying `rp` and clients omitting `rp`.

## 11. Migrating from InfluxDB 1.x to 2.x with Multiple Retention Policies

### 11.1. Real-World Scenario

An organization currently runs InfluxDB 1.x:

- `db=telemetry, rp=raw`: raw sensor data every 10 seconds.
- `db=telemetry, rp=hourly`: hourly aggregated data.
- v1 Telegraf writes raw; Grafana runs InfluxQL dashboards reading both RPs.
- A 1.x Continuous Query rolls up raw into hourly.
- Requirement: upgrade to InfluxDB 2.x while keeping existing agents and dashboards working during transition.

Controlled approach:

```mermaid
flowchart TD
    A["1.x: inventory DBs, RPs, CQs, clients"] --> B["2.x: create org and buckets with proper retention"]
    B --> C["Import history via migration workflow"]
    C --> D["Create explicit DBRPs by bucket IDs"]
    D --> E["Issue proper tokens / v1 auth"]
    E --> F["Verify writes, queries, Grafana/Telegraf"]
    F --> G["Convert CQs to Flux tasks/pipelines"]
    G --> H["Cutover and monitor data drift"]
```

**Step 1 — Inventory the source:** database list, RP names, retention periods, default RP, CQs, measurements, tags/fields, client credentials, dashboard queries, and Telegraf flows.

**Step 2 — Provision the target:** 2.x org/buckets; build a mapping table of DBRPs and exact IDs; bucket retentions must reflect operational policy and **never be inferred from RP labels**.

**Step 3 — Migrate actual data:** use upgrade/export-import tools or documented pipelines. **Creating a mapping alone moves zero points from 1.x.** After import, validate timestamps/precision and point counts/aggregates over sample ranges.

**Step 4 — Configure compatibility:** create explicit mappings, set defaults, configure auth/permissions, and test writes/reads using the commands in this lesson.

**Step 5 — Handle incompatible features:** CQs and InfluxQL `SELECT INTO` do not run as in v1; create Flux tasks or equivalent processors, and redesign rollup schemas and late-arrival handling.

**Step 6 — Controlled cutover:** switch Telegraf/Grafana groups incrementally, watching write/query errors and freshness. Keep rollback configurations for clients, mappings, and backups ready.

### 11.2. Mapping Each Legacy RP to Its Own Bucket When Retention Differs

Example with two RPs having distinct retentions:

```text
InfluxDB 1.x
  telemetry
    raw (30d)
    hourly (365d)

InfluxDB OSS 2.x
  factory-org
    telemetry_raw_30d      -> 30d bucket retention
    telemetry_hourly_365d   -> 365d bucket retention

DBRP mappings
  telemetry/raw    -> telemetry_raw_30d (default)
  telemetry/hourly -> telemetry_hourly_365d
```

Combining both raw and hourly in one bucket makes it hard to maintain **two independent retention lifecycles** per RP, and v1 queries may no longer see expected datasets. Giving each DB/RP pair with a distinct retention its own bucket keeps governance clear; InfluxDB 1.x-to-2.x upgrade documentation also notes naming conventions like `telegraf/autogen` for natural compatibility.

## 12. Changing Mappings in Production and Safe Rollback

**Scenario:** you need to repoint `(telemetry,raw)` from bucket A to bucket B while v1 agents continue sending data.

Expected impact:

- Clients with `rp=raw` **begin writing to B** the moment routing switches.
- Clients omitting `rp` also go to B if `raw` is default.
- Matching InfluxQL queries begin **reading B**, no longer seeing points stored only in A.
- Native v2 `bucket=A` continues accessing A directly; DBRP does not alter native v2 paths.
- Changing routing **does not migrate data**; if B is empty, dashboards appear blank or show only post-cutover data.

Safe procedure:

1. Snapshot current mapping config (database, RP, mapping ID, bucket ID, default) plus version/organization.
2. Prepare bucket B and any required history; run Flux queries comparing A vs. B over reference ranges.
3. Verify bucket retention, token/v1 auth permissions, and rollup pipelines on B.
4. Apply the change during a controlled window; pause or isolate writers if business rules require an exact cutover boundary.
5. Write a test point via v1 `/write?db=telemetry&rp=raw`, then read back via both InfluxQL and Flux against bucket B.
6. Monitor point-count deltas, latency, dashboards, and error alerts; log the cutover result.
7. If rollback is needed, restore the mapping to **bucket ID A**, verify default and permissions, and decide how to handle points written to B during the window. **Rolling back routing does not copy B's data back to A.**

When dashboards drive business metrics, reconcile against an authoritative source. DBRP is a TSDB compatibility layer—it **does not** replace business transactions or exactly-once guarantees.

## 13. Security, Permissions, and Governance of DBRP Configuration

- **Right product:** these commands target **InfluxDB OSS 2.x**. InfluxDB 1.x manages databases/RPs directly; InfluxDB 3 Core uses its own database, retention, and token model despite having v1/v2 write compatibility endpoints.
- **Least privilege:** mapping-admin tokens belong strictly to deployment workflows; Telegraf needs only bucket write; Grafana needs only read. Never distribute all-access tokens to every agent.
- **Never use the 2.x UI password for `/write` or `/query` compatibility calls:** use API tokens or v1-compatible credentials over HTTPS/TLS.
- **Never place tokens in URLs:** use `Authorization: Token ...` headers with environment variables or secret stores; query parameters like `p=` leak into logs, proxies, and history.
- **Track configuration as code:** store **secret-free mapping tables**, environment-specific real bucket IDs, defaults, and owners in IaC; diff live state against desired state.
- **Never blindly modify or delete mappings by name heuristics:** mappings bind to bucket IDs; repeating create for the same pair can silently overwrite the target.
- **Check late-arriving data:** retention evaluates point timestamps, not import time. Backfills older than retention may be unqueryable.
- **Monitor:** HTTP write errors, query errors, auth failures, bucket size, point counts and freshness, downsampling tasks, and stale/no-data dashboards.

## 14. Practice Exercises with Answers

### Exercise 1 — Is Virtual Mapping Sufficient?

In InfluxDB OSS 2.10, you create a bucket named `production/metrics`. Legacy Grafana queries `db=production&rp=metrics`.

**Question:** Do you strictly need to create an explicit DBRP?

**Answer:** If the bucket lacks an explicit mapping and the server provides the matching **virtual DBRP**, `(production,metrics)` can work immediately. Still verify via `influx v1 dbrp list` and an actual query, and grant permissions on the bucket. Virtual mappings cannot be edited directly; create an explicit mapping if you need to customize routing or defaults.

### Exercise 2 — Does the RP Label Override Retention?

Bucket `metrics_raw` has **7-day** retention, and DBRP `(telemetry,thirty_days)` points to it.

**Question:** Will a reading from 20 days ago be retained for 30 days?

**Answer:** **Not guaranteed.** Actual retention is **7 days on the bucket**; the label `thirty_days` does not alter policy. Inspect bucket retention and timestamp/lag behavior rather than trusting RP names.

### Exercise 3 — Tracing Write Paths

Given two mappings:

```text
telemetry/raw    (default) -> bucket A
telemetry/hourly           -> bucket B
```

**Question:** Where do these three requests land?

1. `POST /write?db=telemetry` → **A**, because `raw` is default.
2. `POST /write?db=telemetry&rp=hourly` → **B**.
3. `POST /api/v2/write?org=factory-org&bucket=telemetry_hourly_365d` → directly into the **specified bucket**; DBRP is not involved.

### Exercise 4 — Blank Grafana After Changing Mapping

Grafana InfluxQL queries `db=telemetry&rp=raw`. Previously the mapping pointed to bucket A holding 30 days of data. An admin created a new mapping with the same DBRP pointing to empty bucket B.

**Explanation:** One DBRP pair maps to only one bucket. The new mapping **overwrote the route**. Grafana now reads B and sees none of the older points in A. Fix by restoring routing to A or **physically migrating data** A → B per plan; updating the mapping does not copy data. Also verify the read token.

### Exercise 5 — Debugging Telegraf Output v1

Telegraf has:

```toml
[[outputs.influxdb]]
  urls = ["http://influxdb2:8086"]
  database = "telemetry"
  retention_policy = "raw"
  skip_database_creation = false
```

The server is InfluxDB OSS 2.x with the matching DBRP already configured. Why can this still fail?

**Answer:** The v1 plugin attempts to run an InfluxQL database-creation command before writing, which 2.x does not support like v1. Set `skip_database_creation = true`, supply valid v1-compatible credentials or token, verify bucket permissions, and test with a readback check.

### Exercise 6 — Planning a Two-Tier Retention Architecture

A system produces CPU metrics every 10 seconds, needing 14 days of raw data and 365 days of 1-hour rollups, while legacy clients query `db=infra&rp=raw` or `rp=hourly`.

**Suggested Solution:**

1. Create v2 buckets `infra_raw_14d` (336h retention) and `infra_hourly_365d` (8760h retention).
2. Create explicit DBRPs `(infra,raw)` → raw (default) and `(infra,hourly)` → hourly.
3. Build a task/pipeline aggregating raw → hourly plus late-arrival recomputation; **DBRP does not aggregate automatically**.
4. Have collectors write to `raw` and dashboards query the right RP; reconcile sample counts and averages over reference windows.
5. Issue least-privilege read/write permissions and snapshot mappings for rollback.

## 15. DBRP Deployment Checklist

- [ ] Confirmed server is **InfluxDB OSS 2.x**, along with compatible version and CLI.
- [ ] Inventoried legacy DBs/RPs, default RPs, v1 clients, and InfluxQL dashboards.
- [ ] Created buckets **first** with proper retention, recording real bucket IDs and organization.
- [ ] Checked existing **virtual mappings**; decided whether explicit mappings are required.
- [ ] Created DBRPs via `influx v1 dbrp create` or `POST /api/v2/dbrps` with exact DB, RP, bucket ID, and default flag.
- [ ] Verified every pair, bucket ID, and default via `influx v1 dbrp list`.
- [ ] Provisioned auth/tokens scoped to the right buckets; never reused 2.x UI passwords as tokens.
- [ ] Tested `/write?db=...&rp=...` and omitting RP; verified timestamp precision.
- [ ] Tested `/query?db=...&rp=...` and cross-checked with Flux `from(bucket: ...)`.
- [ ] Verified real Telegraf/Grafana behavior and no-data/alerts rather than HTTP codes alone.
- [ ] Preserved historical data via separate migration/backfill, replacing CQs/`SELECT INTO` where needed.
- [ ] Before updating/deleting mappings, captured config snapshots and planned rollback for newly written data.
- [ ] Monitored retention, late arrivals, token permissions, and remaining clients not yet on v2 APIs.

## 16. Conclusion

DBRP mapping provides a **limited yet highly practical compatibility layer**: it lets InfluxDB 1.x `database + retention policy` conventions and InfluxQL clients continue routing to **buckets** in **InfluxDB OSS 2.x**. It bridges two resource models, while **never altering actual bucket retention, generating rollup data, copying historical points, or bringing all 1.x admin commands into 2.x**.

Whenever configuring it, always ask **which DB/RP points to which bucket ID, what is the default RP, what is the bucket's real retention, and which clients still use the v1 path**. Verify writes and readbacks with both InfluxQL and Flux to prove routing works, and treat mapping edits as production changes that immediately impact Telegraf, dashboards, and alerts.

## Official InfluxData References

1. InfluxDB OSS 2.x — *Database and retention policy mapping*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/dbrp/
2. InfluxDB OSS 2.x — *Manage DBRP mappings*, virtual/explicit, API and CLI: https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/
3. InfluxDB OSS 2.x — *InfluxDB 1.x compatibility API*, auth and InfluxQL limitations: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/
4. InfluxDB OSS 2.x — *`/write` compatibility endpoint*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/write/
5. InfluxDB OSS 2.x — *`/query` compatibility endpoint*: https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/query/
6. InfluxDB OSS 2.x — *`influx v1 dbrp create`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/create/
7. InfluxDB OSS 2.x — *`influx v1 dbrp list`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/list/
8. InfluxDB OSS 2.x — *`influx v1 dbrp update`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/update/
9. InfluxDB OSS 2.x — *`influx v1 dbrp delete`*: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/v1/dbrp/delete/
10. InfluxDB OSS 2.x — *Manage v1-compatible authentication*: https://docs.influxdata.com/influxdb/v2/admin/security/v1-auth/
11. InfluxDB OSS 2.x — *Manually upgrade from 1.x*, create buckets and DBRP: https://docs.influxdata.com/influxdb/v2/upgrade/v1-to-v2/manual-upgrade/
12. InfluxDB OSS 2.x — *Use Grafana with InfluxDB OSS*: https://docs.influxdata.com/influxdb/v2/tools/grafana/
