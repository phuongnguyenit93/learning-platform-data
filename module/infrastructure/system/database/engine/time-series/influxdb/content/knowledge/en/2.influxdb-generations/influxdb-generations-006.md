# Matrix of Query Languages, APIs, and Tools by Product

> **Chapter:** InfluxDB Generations  
> **Topic:** Matrix of Query Languages, APIs, and Tools by Product  
> **Audience:** Engineers deploying time-series databases for metrics, sensors, and events. This lesson distinguishes InfluxDB 1, 2, and 3 products from the perspective of querying, writing data, CLIs, SDKs, Telegraf, and dashboards. Tables are based on InfluxData documentation verified in December 2026; always confirm your exact running version and edition when applying them.

## 1. Why does it say "InfluxDB" yet the query fails?

A team operates three systems:

- **InfluxDB OSS 2.x** storing CPU, RAM, and disk utilization, previously queried with Flux.
- **InfluxDB Cloud Serverless** receiving temperature readings from IoT sensors.
- **InfluxDB 3 Core** used to develop a metrics application.

All three can accept *line protocol*, such as:

```text
sensor,site=factory_a,device_id=s01 temperature_c=29.5,humidity_pct=61.0
```

Yet the same Flux query `from(bucket: "sensors") |> range(start: -1h)` works on OSS 2.x, while on 3 Core it is **not supported**. Cloud Serverless ingests data via `/api/v2/write` yet **does not** support querying via `/api/v2/query`. Conversely, Core supports SQL over `/api/v3/query_sql`, whereas Cloud Serverless primarily uses **Flight+gRPC** for running SQL.

Therefore, before integrating, confirm four **independent** axes:

| Axis | Examples | What it determines |
| --- | --- | --- |
| **Engine generation** | TSM in InfluxDB 1/2; engine 3 built on Arrow/DataFusion and columnar storage | Data model, query capabilities |
| **Product/edition name** | 3 Core, 3 Enterprise, 3 Cloud, Cloud Serverless, Cloud Dedicated, Clustered | Which APIs exist, how administration works |
| **Query language** | InfluxQL, Flux, SQL | Syntax and data processing model |
| **Protocol and tools** | `/write`, `/api/v2/write`, `/api/v3/write_lp`, HTTP query, Flight, CLI | How clients connect and parse results |

**Learning objectives:** After this lesson you will be able to select the right read language, write/read endpoints, tokens, and tools; build a configuration matrix for a Telegraf → InfluxDB → dashboard/alerting pipeline; and diagnose cross-generation errors.

## 2. Product and query language matrix

### 2.1. Comprehensive matrix

| Product | Engine / deployment model | Data container | Query language |
| --- | --- | --- | --- |
| **InfluxDB 1 OSS** | TSM, self-managed | `database → retention policy → measurement` | **InfluxQL**, Flux **optional from 1.8 when enabled** |
| **InfluxDB 1 Enterprise** | TSM, commercial cluster | `database → retention policy → measurement` | **InfluxQL**, Flux optional from 1.8 when enabled |
| **InfluxDB 1 Cloud** | Managed, generation 1 | `database → retention policy → measurement` | InfluxQL, Flux per service capabilities |
| **InfluxDB OSS 2.x** | TSM, self-managed | `organization → bucket → measurement` | **Flux**; **InfluxQL** via DBRP mapping |
| **InfluxDB Cloud (TSM)** | TSM, managed generation 2 | `organization → bucket → measurement` | **Flux**, **InfluxQL** via DBRP |
| **InfluxDB 3 Core** | Engine 3, free, single node | `database → table` | **SQL**, **InfluxQL**; **no Flux** |
| **InfluxDB 3 Enterprise** | Engine 3, self-managed, HA-capable | `database → table` | **SQL**, **InfluxQL**; **no Flux** |
| **InfluxDB 3 Cloud** | Managed InfluxDB 3 Enterprise, single-tenant | `database → table` | **SQL**, **InfluxQL**; **no Flux** |
| **InfluxDB Cloud Serverless** | Engine 3, managed multi-tenant | Bucket in UI/API, table inside engine | **SQL**, **InfluxQL**; Flux **not officially supported** |
| **InfluxDB Cloud Dedicated** | Engine 3, managed single-tenant | `database → table` | **SQL**, **InfluxQL**; **no Flux** |
| **InfluxDB Clustered** | Engine 3, self-managed Kubernetes cluster | `database → table` | **SQL**, **InfluxQL**; **no Flux** |

**Do not use "Cloud" as a complete product name.** `InfluxDB Cloud (TSM)` belongs to generation 2; `Cloud Serverless`, `Cloud Dedicated`, and `InfluxDB 3 Cloud` all run engine 3 yet **do not expose identical API surfaces**. InfluxDB 3 Cloud is the managed version of Enterprise; it is not a new name for Cloud Serverless.

**Flux is currently in maintenance mode:** InfluxData continues supporting existing generation 1/2 Flux workloads, but is not bringing Flux into engine 3. If you have Flux queries when migrating to 3, rewrite them into SQL/InfluxQL or retain the old system during transition. Never pick Flux merely because the database is named "InfluxDB".

### 2.2. Three data models to distinguish

**InfluxDB 1.x** places data inside a `database` and `retention policy`. CPU metrics might live in `metrics.autogen.cpu`. InfluxQL syntax operates on measurements, tags, fields, and `time`.

**InfluxDB 2.x** organizes by `organization` and `bucket`; a bucket combines container and retention. Flux references measurements via `_measurement`, fields via `_field`, and field values via `_value`. To query using v1-compatible InfluxQL, you must configure a **DBRP mapping** (database + retention policy) to the bucket. DBRP mapping is a name mapping—it does not copy or replicate data.

**InfluxDB 3.x** uses databases/tables in SQL/InfluxQL. When using the v2-compatible write API on **3 Core/Enterprise/Dedicated/Clustered**, the `bucket` parameter points to a **v3 database**, not a generation-2 bucket. Cloud Serverless is a distinct case: the product interface still manages **buckets**. Thus, seeing the word `bucket` in a URL does not guarantee identical storage models.

### 2.3. Query decision tree

```mermaid
flowchart TD
    A["Know exact product & edition?"] -->|No| B["Verify host, edition, version, docs"]
    B --> A
    A -->|Yes| C{"Which generation?"}
    C -->|1| D["InfluxQL; Flux 1.8+ if enabled"]
    C -->|2| E["Flux; InfluxQL via DBRP"]
    C -->|3| F{"Which 3.x product group?"}
    F -->|Core / Enterprise / 3 Cloud| G["SQL/InfluxQL via HTTP v3 or Flight"]
    F -->|Serverless / Dedicated / Clustered| H["SQL/InfluxQL via Flight; InfluxQL via /query"]
```

**Edition limit:** InfluxDB 3 **Core** caps **a single query's** time span at roughly **72 hours**, even when querying historical data. This is not a 72-hour retention limit; data does not vanish just because a single query hits the scan limit. InfluxDB 3 **Enterprise** targets long historical queries, HA, and production workloads. Supporting SQL in both does not make the two editions equivalent in operational limits.

---

## 3. Write API matrix

Line protocol remains the universal write format:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Example:

```text
sensor,site=factory_a,device_id=s01 temperature_c=29.5,status="ok" 1704067200
```

This is a point for measurement/table `sensor`, with two tags and two fields. Timestamp `1704067200` is **Unix seconds**; to store the right time you must declare matching precision for the API. This number corresponds to `2024-01-01T00:00:00Z`. In labs where you want to inspect fresh points right away, you can omit the timestamp so the server stamps ingestion time.

### 3.1. Write endpoints by product

| Product | Primary / recommended write endpoint | Target parameters | Compatible endpoints |
| --- | --- | --- | --- |
| InfluxDB 1 OSS/Enterprise | `POST /write` | `db=DB`; optional `rp=RP` | Native v1 |
| InfluxDB 1 Cloud | `POST /write` as supported by service | `db=DB` | Check specific Cloud 1 config |
| InfluxDB OSS 2.x | `POST /api/v2/write` | `org=ORG&bucket=BUCKET` | V1 `/write` when compatibility configured |
| InfluxDB Cloud (TSM) | `POST /api/v2/write` | `org=ORG&bucket=BUCKET` | V1 `/write` via compatibility |
| InfluxDB 3 Core | **`POST /api/v3/write_lp`** | `db=DATABASE` | `/api/v2/write`, `/write` |
| InfluxDB 3 Enterprise | **`POST /api/v3/write_lp`** | `db=DATABASE` | `/api/v2/write`, `/write` |
| InfluxDB 3 Cloud | **`POST /api/v3/write_lp`** | `db=DATABASE` | V1/V2-compatible APIs |
| InfluxDB Cloud Serverless | **`POST /api/v2/write`** | `bucket=BUCKET` | `/write`; **no native v3** |
| InfluxDB Cloud Dedicated | **`POST /api/v2/write`** | `bucket=DATABASE` | `/write`; **no native v3** |
| InfluxDB Clustered | **`POST /api/v2/write`** | `bucket=DATABASE` | `/write`; **no native v3** |

*Note:* "v2-compatible API" only means the endpoint accepts v2-style write requests. **Do not infer** that the server supports Flux, `/api/v2/query`, the 2.x CLI, or OSS 2.x-style buckets.

### 3.2. Precision per protocol

| Write protocol | Passing seconds timestamps | Default if precision omitted | Notes |
| --- | --- | --- | --- |
| V1 `/write` | `precision=s` | Nanosecond | Some minute/hour precisions depending on v1 API |
| V2 `/api/v2/write` | `precision=s` | Nanosecond in Core/Enterprise compatibility APIs | Always pass explicitly rather than relying on defaults across products |
| Native v3 `/api/v3/write_lp` | `precision=second` | `auto`, inferred from magnitude | Native v3 accepts `second`, `millisecond`, `microsecond`, `nanosecond` |

**Common pitfall:** sending epoch seconds `1704067200` without declaring precision to the v2 API. The server may parse it as **nanoseconds**, landing the timestamp near 1970. `WHERE time >= now() - INTERVAL '1 hour'` returns empty even though the HTTP write returned 204. When migrating from v2 to native v3, remember to change **`precision=s` to `precision=second`** if supplied in the URL.

### 3.3. HTTP write call examples by generation

The examples below assume the database/bucket already exists and use **bash/zsh**. Replace tokens/hosts with values from your real environment; never commit tokens to a repository.

**InfluxDB 1 OSS — v1 API, database `factory`:**

```bash
curl --request POST \
  'http://localhost:8086/write?db=factory' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

On servers with authentication enabled, add credentials per 1.x policy; this short example assumes an unauthenticated local lab. There is no `bucket` or `org`.

**InfluxDB 2 OSS — v2 API, bucket `factory_raw`:**

```bash
export INFLUX_TOKEN="YOUR_WRITE_TOKEN"
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=factory_raw' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

**InfluxDB 3 Core — native v3, database `factory`:**

```bash
export INFLUXDB3_AUTH_TOKEN="YOUR_DATABASE_OR_ADMIN_TOKEN"
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=factory' \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

3 Enterprise and 3 Cloud also expose native v3, using the deployment's hostname, TLS, and appropriate token instead of `localhost`.

**Cloud Serverless — v2-compatible API, bucket `factory_raw`:**

```bash
export INFLUX_TOKEN="YOUR_WRITE_TOKEN"
curl --request POST \
  'https://YOUR_REGION_HOST/api/v2/write?bucket=factory_raw' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor,site=factory_a temperature_c=29.5'
```

**Cloud Dedicated/Clustered:** substitute the cluster host and `bucket=DATABASE_NAME`. The `org` parameter in these v2-compatible APIs is not used to identify the database (if passed, do not leave it empty); the database name goes in **`bucket`**. Do not arbitrarily switch the endpoint to v3.

**Write outcomes:** line protocol APIs typically return `204 No Content` on success. Read error responses instead of checking 2xx alone: native v3 has an `accept_partial=true` option allowing partial batch acceptance. `400` can indicate line protocol/precision errors, `401/403` authentication/authorization, `413` payload too large, and `422` schema limits depending on the product.

---

## 4. Read API matrix: a common mistake among v2 users

### 4.1. Query endpoints

| Product | Language | Correct query API / protocol |
| --- | --- | --- |
| InfluxDB 1 OSS/Enterprise | InfluxQL | **`/query`** (HTTP GET/POST depending on statement) |
| InfluxDB 1 with Flux enabled | Flux | 1.x Flux mechanism enabled/configured separately |
| InfluxDB OSS 2.x | Flux | **`POST /api/v2/query`** |
| InfluxDB Cloud (TSM) | Flux | **`POST /api/v2/query`** |
| 2 OSS / Cloud (TSM) | InfluxQL | **`/query`** via DBRP mapping |
| InfluxDB 3 Core | SQL | **`/api/v3/query_sql`** or **Flight+gRPC** |
| InfluxDB 3 Core | InfluxQL | **`/api/v3/query_influxql`**, **`/query`**, Flight |
| InfluxDB 3 Enterprise / 3 Cloud | SQL/InfluxQL | Native HTTP v3 query or Flight; `/query` for InfluxQL |
| Cloud Serverless | SQL/InfluxQL | **Flight+gRPC** (SQL and InfluxQL); **`/query`** (InfluxQL) |
| Cloud Dedicated | SQL/InfluxQL | **Flight+gRPC** (SQL and InfluxQL); **`/query`** (InfluxQL) |
| Clustered | SQL/InfluxQL | **Flight+gRPC** (SQL and InfluxQL); **`/query`** (InfluxQL) |

**Critical warning:** For **Cloud Serverless, Cloud Dedicated, and Clustered**, **`/api/v2/query` does not support** engine 3 SQL or Flux. Seeing "`POST /api/v2/write` returns 204 while `POST /api/v2/query` returns 404" is a **wrong query protocol** configuration, not proof that the write failed.

**Response formats also differ:** the v1 InfluxQL `/query` API returns JSON structured as `results/series`; the v2 Flux API can return annotated CSV; native v3 HTTP supports JSON/CSV/JSONL/Parquet depending on parameters; Flight+gRPC exchanges data as Apache Arrow. Reading clients must expect the matching format and schema.

### 4.2. One business requirement, three queries

Problem: average temperature per **5-minute window** for zone `factory_a` over the last hour. Assume measurement/table `sensor`, tag `site`, and field `temperature_c`.

**InfluxQL — InfluxDB 1.x, 2.x with DBRP, and 3.x products supporting InfluxQL:**

```sql
SELECT MEAN("temperature_c") AS "avg_temperature"
FROM "sensor"
WHERE "site" = 'factory_a'
  AND time >= now() - 1h
GROUP BY time(5m)
```

This is **InfluxQL**, not standard SQL. Specifically, InfluxQL support in 3.x covers the **query language**; do not assume legacy administrative commands like `CREATE RETENTION POLICY` are compatible across all 3.x products.

**Flux — InfluxDB 2 OSS/Cloud (TSM):**

```flux
from(bucket: "factory_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor" and
    r._field == "temperature_c" and
    r.site == "factory_a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "average_5m")
```

Flux uses `_measurement`, `_field`, `_value`, and `_time`; these are columns of the Flux result tables. Do not use `|>` pipeline syntax in v3 SQL.

**SQL — InfluxDB 3 engine (executed over each product's SQL path):**

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature,
  MAX(temperature_c) AS peak_temperature,
  COUNT(*) AS samples
FROM sensor
WHERE site = 'factory_a'
  AND time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY window_start;
```

`DATE_BIN` groups timestamps into windows, while `AVG`/`MAX`/`COUNT` compute temperature stats and sample counts. In v3 SQL, table fields appear directly as columns like `temperature_c` rather than `_field` and `_value`. When comparing results with Flux, note that `aggregateWindow` by default stamps the window **end**, whereas `DATE_BIN` returns the window **start**.

### 4.3. Query API call examples

**InfluxDB 1 OSS — v1 HTTP InfluxQL:**

```bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=factory' \
  --data-urlencode 'q=SELECT MEAN("temperature_c") FROM "sensor" WHERE time >= now() - 1h'
```

If calling `/query` against **InfluxDB 2 OSS**, supply an appropriate token and verify the DBRP mapping.

**InfluxDB 2 OSS — v2 HTTP Flux:**

```bash
export INFLUX_TOKEN="YOUR_READ_TOKEN"
curl --request POST \
  'http://localhost:8086/api/v2/query?org=factory' \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary 'from(bucket: "factory_raw") |> range(start: -1h) |> limit(n: 5)'
```

**InfluxDB 3 Core — v3 HTTP SQL:**

```bash
export INFLUXDB3_AUTH_TOKEN="YOUR_READ_TOKEN"
curl --get 'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --data-urlencode 'db=factory' \
  --data-urlencode "q=SELECT time, site, temperature_c FROM sensor WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 10"
```

For **Cloud Serverless/Dedicated/Clustered**, use **Flight+gRPC** via compatible SDKs/drivers/CLIs to run SQL. If limited to v1-compatible HTTP, use **`/query` with InfluxQL**. Do not take Core's `/api/v3/query_sql` example and simply swap the hostname for a Serverless host.

---

## 5. CLI and UI tools matrix

### 5.1. Programs easily conflated under "influx CLI"

| Tool | Common target editions | Capabilities | What to remember |
| --- | --- | --- | --- |
| **`influx` shell 1.x** | InfluxDB 1 OSS/Enterprise | InfluxQL, DB/RP, point entry | `influx -execute 'SHOW DATABASES'` |
| **`influx` CLI 2.x** | 2 OSS, Cloud (TSM) | Buckets, tokens, Flux queries; `influx v1 shell` for InfluxQL | `influx query ...` submits Flux |
| **`influx` CLI (supported subset for Cloud Serverless)** | Cloud Serverless | Bucket/token management, writes | **Do not** use `influx query` to run SQL |
| **`influxdb3`** | 3 Core, 3 Enterprise, 3 Cloud | `write`, `query`, `create database`, admin per permissions | Native v3 CLI; not the same as `influx3` |
| **`influxctl`** | Cloud Dedicated, Clustered | Cluster, DB, token management; product-supported ops | Not available for Cloud Serverless |
| **`influx3` data CLI** | Cloud Serverless, Dedicated, Clustered | Community CLI: HTTP writes, Flight queries | Distinct binary from `influxdb3` |

For **Cloud Dedicated/Clustered**, official documentation advises **against using the `influx` 2.x CLI** even if certain commands happen to run. For **InfluxDB 3 Cloud**, use `influxdb3` and only the subcommands supported by the managed service; do not run `influxdb3 serve` locally to replace the Cloud server.

### 5.2. SDKs, dashboards, and collectors by product

| Product | Read client / protocol | Suitable UI | Telegraf output for writing |
| --- | --- | --- | --- |
| 1 OSS/Enterprise | v1 client, InfluxQL HTTP | Chronograf, Grafana | **`outputs.influxdb`** |
| 2 OSS | v2 client + Flux HTTP, InfluxQL v1 compatibility | InfluxDB 2 UI, Grafana | **`outputs.influxdb_v2`** |
| Cloud (TSM) | v2 client + Flux HTTP, InfluxQL v1 compatibility | Cloud UI, Grafana | **`outputs.influxdb_v2`** |
| 3 Core | v3 client, Flight, HTTP v3 | **InfluxDB 3 Explorer**, Grafana | **`outputs.influxdb_v3`** |
| 3 Enterprise | v3 client, Flight, HTTP v3 | **InfluxDB 3 Explorer**, Grafana | **`outputs.influxdb_v3`** |
| 3 Cloud | v3 client, Flight, HTTP v3 | Managed UI | Native v3-compatible output |
| Cloud Serverless | v3 client/Flight; InfluxQL v1 HTTP | Cloud UI, Grafana Flight SQL | **`outputs.influxdb_v2`** |
| Cloud Dedicated | v3 client/Flight; InfluxQL v1 HTTP | Grafana Flight SQL, BI tools | **`outputs.influxdb_v2`** |
| Clustered | v3 client/Flight; InfluxQL v1 HTTP | Grafana Flight SQL, BI tools | **`outputs.influxdb_v2`** |

*Note:* **InfluxDB 3 Explorer** is a UI product for **Core and Enterprise**. In 3 Enterprise **3.11 and later**, Explorer can be bundled into the server when enabled; 3 Core can run Explorer via Docker. Do not assume all managed engine-3 products run the same Explorer UI.

**A v2 client may write without being able to read:** a v2 SDK calling `/api/v2/write` into engine 3 works via the compatibility API. However, the v2 SDK's query method targeting Flux `/api/v2/query` will not magically translate into SQL. You must switch the **read client separately** to a v3 SDK, Flight client, or v1 InfluxQL API.

### 5.3. Telegraf output: concise config per product

**1 OSS/Enterprise:**

```toml
[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "factory"
```

**2 OSS/Cloud (TSM):**

```toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "factory"
  bucket = "factory_raw"
```

**3 Core/Enterprise:**

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_AUTH_TOKEN}"
  database = "factory"
```

The `outputs.influxdb_v3` plugin requires **Telegraf 1.38.0 or later**. Older Telegraf versions targeting 3 Core/Enterprise can use v1/v2 plugins with compatible write endpoints.

**Cloud Serverless, Cloud Dedicated, Clustered via v2 compatibility:**

```toml
[[outputs.influxdb_v2]]
  urls = ["https://YOUR_PRODUCT_HOST"]
  token = "${INFLUX_TOKEN}"
  organization = ""
  bucket = "factory"
```

On Cloud Serverless, `bucket` must be the **bucket name**; on Dedicated/Clustered, `bucket` is the **database name**. On 2 OSS, do not leave `organization` empty when the API expects a real organization. For managed Cloud, substitute the sample URL and token per the product's documentation.

Run `telegraf --config telegraf.conf --test` to verify inputs produce metrics (test mode **does not verify delivery to outputs**); then run the live agent and query by time range to confirm data arrives.

---

## 6. DBRP mapping, compatibility APIs, and authentication

### 6.1. What is DBRP mapping in 2.x?

InfluxQL was built for 1.x `database / retention policy` pairs. InfluxDB 2.x stores data in buckets. To use `/query` on 2.x, a mapping is required, for example:

```text
InfluxQL: database="plant", retention_policy="autogen"
                       |
                       v
InfluxDB 2 bucket: "factory_raw"
```

This mapping **does not copy data**. If Flux queries on the bucket succeed while InfluxQL reports "database not found", check DBRP mappings. 2.x supports a subset of InfluxQL queries; 1.x administrative statements do not necessarily carry full legacy semantics.

Cloud Serverless also uses DBRP mappings for v1-compatible `/query` requests even though its underlying engine is generation 3. For Core/Enterprise, `/query` provides InfluxQL compatibility; check product docs to determine how database names are referenced.

### 6.2. Authentication and permissions

| Group | Common authentication | What to verify |
| --- | --- | --- |
| Self-managed 1.x | Username/password if HTTP authentication is enabled | Account, database, and privileges |
| 2.x OSS / Cloud (TSM) | API token, `Authorization: Token ...` header | Bucket read/write permissions |
| 3 Core/Enterprise/3 Cloud | Database/admin token per deployment; `Bearer` or `Token` header accepted by API | Host, properly scoped token, database |
| Cloud Serverless | Service API token per bucket/org | V2 writes, Flight queries, DBRP if using v1 |
| Cloud Dedicated/Clustered | Database token; separate management auth for `influxctl` | Data-plane permissions differ from management permissions |

In practice, prefer **read-only** tokens for dashboards and **write-only** tokens for collectors where supported. Never store tokens in committed Markdown/configs; use secret managers or environment variables. Do not assume an old 2.x token works on a new database without provisioning matching permissions.

### 6.3. Choosing response formats

- **InfluxQL `/query`**: typically returns JSON containing `results` and `series`; v1 clients expect this layout.
- **Flux `/api/v2/query`**: typically returns annotated CSV containing tables/fields/times per the Flux model.
- **Native v3 HTTP**: supports JSON, CSV, JSONL, Parquet, and other formats via API/`format`; choose per application needs.
- **Flight+gRPC**: columnar Arrow streams, well suited for SQL/BI/SDKs and high-volume queries.

A query returning HTTP 200 followed by a client parser crash may happen because **the client expected Flux CSV while the server returned JSON or Arrow**, not because the SQL query was invalid.

---

## 7. Quick diagnosis from URLs and errors

Consider a configuration you inspect:

```yaml
write_url: https://metrics.example.com/api/v2/write
query_url: https://metrics.example.com/query
token: "${DB_TOKEN}"
bucket: factory_raw
```

From this config alone you **cannot conclude the server is 2.x**. The pair `/api/v2/write` and `/query` appears on generation-3 products as well. You must know the **product**, read path, and client version.

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `/api/v2/write` returns 204, `/api/v2/query` returns 404 on Cloud Serverless | Query targets unsupported Flux endpoint | Use Flight SQL/InfluxQL or v1 `/query` InfluxQL |
| `/api/v3/write_lp` returns 404 on Cloud Dedicated | Product does not expose native v3 write | Use `/api/v2/write`, `bucket=database` |
| HTTP SQL via `/api/v3/query_sql` fails on Clustered | Confusing Core's native API with Clustered | Use Flight+gRPC or `/query` InfluxQL |
| Flux with `|>` errors on Core | Core does not support Flux | Rewrite in SQL/InfluxQL |
| 2 OSS `/query` says database not found while Flux reads fine | Missing/wrong DBRP mapping | Check `db/rp→bucket` mapping |
| `401/403` on write API | Wrong token or missing scope | Check header and database/bucket permissions |
| Write succeeds, "last 1 hour" query is empty | Wrong timestamp precision, timezone, retention, or table/column name | Inspect latest points and verify epoch precision |
| `influx query` fails on Cloud Dedicated | 2.x CLI unsupported | Use `influx3` data CLI/Flight SDK; `influxctl` for admin |
| Telegraf v3 plugin missing | Telegraf earlier than 1.38 | Upgrade Telegraf or use v2-compatible output |
| Query exceeds limit on 3 Core | Range spans more than ~72 hours | Split ranges or switch to an appropriate edition |
| Alerts stop firing after 2→3 move | Flux tasks/checks do not auto-migrate to 3 | Redesign Processor/triggers or external alerting |

Diagnostic order should be **product/edition → URL/endpoint → authentication → database/bucket → query language → timestamp/schema**. Avoid modifying tags/fields on valid data when the failure originates in the API layer.

### 7.1. When is 404 a normal configuration mismatch?

Distinguish clearly:

- `POST /api/v2/write` works on Cloud Serverless because it is a **compatible write** endpoint.
- `POST /api/v2/query` is unsupported on Cloud Serverless; that endpoint serves **Flux on 2.x**, not SQL on engine 3.
- SQL on Cloud Serverless/Dedicated/Clustered travels over **Flight+gRPC**; InfluxQL can also use `/query`.

Hence "the write API ends in v2" **does not imply** "the read API is also v2". Writes and reads are two separate contracts.

---

## 8. Migrating 1.x/2.x systems to 3.x

### 8.1. What stays and what changes?

| Existing component | On engine 3 | Scope of change |
| --- | --- | --- |
| Line protocol from sensors/Telegraf | Core format can be kept | Verify schema, precision, data types |
| V1 `/write` | Compatible endpoint exists on listed 3 products | Update tokens, target names, verify permissions |
| V2 `/api/v2/write` | Compatible endpoint exists | `bucket` may map to database, depending on product |
| InfluxQL SELECT | InfluxQL exists on 3 products | Verify individual operations; do not copy v1 DDL verbatim |
| Flux `from(bucket:) |> ...` | **No supported Flux in 3** | Rewrite in SQL or InfluxQL |
| 2.x Flux tasks/checks | Do not auto-migrate to 3 | Use Processing Engine if supported or external pipelines/alerts |
| V2 `/api/v2/query` | Not the SQL path in 3 | Switch to native v3 HTTP or Flight |
| 2.x Flux dashboards | Must change datasource/queries | Check grouping, windows, timezones, and nulls |
| `influx` 2.x CLI | Not the standard CLI for 3 Core | Use `influxdb3` or `influxctl`/`influx3` |
| Retention policy/bucket | 3.x schema and retention differ | Design target databases/retention policies |

### 8.2. Verifying query outputs after migration

Suppose legacy Flux used `aggregateWindow(every: 5m, fn: mean)` and the new SQL uses `DATE_BIN(INTERVAL '5 minutes', time)`. Both queries can be "correct" yet output different timestamps: Flux by default typically stamps the **window end**, whereas `DATE_BIN` returns the **window start**.

Before cutting over dashboards/alerts:

1. Fix identical **UTC start/end** bounds and endpoint inclusivity at both ends.
2. Compare the same **site/device**, field, and source point set; note Flux splits fields across `_field` while SQL puts fields in columns.
3. Reconcile **COUNT, AVG, MAX, MIN** per window; inspect how empty buckets/windows and null values are handled.
4. Check **precision**, late-arriving data, and duplicate-timestamp points; do not rely on engine 1/2 overwrite behavior when designing for 3.
5. Measure query range limits, token scopes, and dashboard rendering; an error-free query can still alter alert semantics.

---

## 9. Practice scenarios

**Scenario A — Server metrics on 2 OSS.** You want 10-second CPU collection via Telegraf and Flux charts.  
**Selection:** `outputs.influxdb_v2`, `POST /api/v2/write` into a bucket, `POST /api/v2/query` for Flux, `influx` 2.x CLI, or the appropriate UI/Grafana setup.

**Scenario B — IoT on Cloud Serverless.** An application already uses a v2 write client and wants p95 latency analysis in SQL.  
**Selection:** keep `/api/v2/write?bucket=...`, query with the InfluxDB 3 SDK/Flight SQL or a compatible BI tool. Do not use `influx query` or `/api/v2/query` to run SQL.

**Scenario C — Long-term production on 3 Enterprise.** Native writes, SQL reads, and an embedded data processing pipeline.  
**Selection:** `/api/v3/write_lp`, `/api/v3/query_sql` or Flight, `influxdb3` CLI, `outputs.influxdb_v3` on Telegraf ≥1.38, and evaluate Processing Engine plugins/triggers for your version. Do not apply 3 Core's query limits to describe Enterprise.

**Scenario D — Kubernetes running InfluxDB Clustered.** The team keeps running `influx query` and hitting errors.  
**Selection:** administer the cluster with `influxctl`, run SQL queries via `influx3` or a Flight SDK; ingest via `/api/v2/write`; use `/query` if InfluxQL is needed.

### Exercise: two configs differing only by product

```yaml
system_a:
  product: "InfluxDB Cloud (TSM)"
  writer: "/api/v2/write"
  reader: "/api/v2/query"
  query_language: "Flux"

system_b:
  product: "InfluxDB Cloud Serverless"
  writer: "/api/v2/write"
  reader: "/api/v2/query"
  query_language: "Flux"
```

**Which configuration is wrong?** **B**: `Cloud Serverless` supports v2 writes but does not support v2 Flux queries. Switch the reader to Flight+gRPC SQL/InfluxQL or `/query` InfluxQL. **A** is valid under Cloud (TSM) APIs, provided token, bucket, and organization are correct.

### CLI naming exercise

1. InfluxDB 1 OSS needing `SHOW DATABASES`: **`influx` 1.x shell**.
2. InfluxDB 2 OSS needing Flux queries: **`influx query`** from the 2.x CLI.
3. InfluxDB 3 Core needing SQL queries: **`influxdb3 query`**.
4. Cloud Dedicated needing database/token admin: **`influxctl`**.
5. Cloud Serverless wanting SQL queries from a terminal: **`influx3` data CLI** or a Flight SDK.

Answering vaguely "use the influx CLI" is insufficient because **three similar-looking command names target completely different APIs**.

---

## 10. Project checklist for metrics/sensor pipelines

Record these fields for each connection so dev and ops share one contract:

| Attribute | Example for 3 Core | What to confirm |
| --- | --- | --- |
| Product + edition + version | InfluxDB 3 Core, installed version | Matches expected API surface |
| Server URL | `http://127.0.0.1:8181` (local dev) | Host, HTTPS scheme, TLS |
| Container | Database `factory` | Do not confuse `db` and `bucket` |
| Write endpoint | `/api/v3/write_lp` | Native v3 or compatibility-only |
| Timestamp precision | `second` if sending epoch seconds | Do not mix in v2-style `s` |
| Query language | SQL | Do not send Flux |
| Query endpoint | `/api/v3/query_sql` | Do not use `/api/v2/query` |
| Result transport | JSON/CSV or Arrow/Flight | Client parses properly |
| CLI | `influxdb3` | Do not confuse with `influx3` |
| Collector | Telegraf `outputs.influxdb_v3`, ≥1.38 | Correct plugin and token |
| Auth | Appropriately scoped database token | Read/write scope, no leaked secrets |
| Retention and query range | Per database; Core ~72h/query | Fits long-term dashboards |
| Live verification | Write 1 point → query → compare timestamp | End-to-end before enabling alerts |

For alerting, do not validate only a single mean query. Specify minimum sample count per window, **no-data** behavior, trigger/resolve thresholds, timezone, and pipeline lag. These decisions are affected by the differences between 2.x Flux tasks/checks and 3.x processing options.

---

## 11. Official documentation by edition

1. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — distinguishing products, engines, and Flux/SQL.
2. [InfluxData platform introduction](https://docs.influxdata.com/platform/introduction/) — platform-wide comparison table.
3. [InfluxDB 1 OSS — influx shell](https://docs.influxdata.com/influxdb/v1/tools/shell/) — 1.x InfluxQL CLI.
4. [InfluxDB 2 OSS — InfluxQL query](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mapping, `/query` API.
5. [InfluxDB Cloud (TSM) — API quick start](https://docs.influxdata.com/influxdb/cloud/api/quick-start/) — v2 writes, Flux queries, InfluxQL compatibility.
6. [InfluxDB 3 Core — write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — native v3, v2/v1 compatibility, precision.
7. [InfluxDB 3 Core — query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, and the ~72-hour limit.
8. [InfluxDB 3 Enterprise — query data](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/) — SQL, InfluxQL, HTTP/Flight.
9. [InfluxDB 3 Cloud — query](https://docs.influxdata.com/influxdb3/cloud/get-started/query/) and [write API](https://docs.influxdata.com/influxdb3/cloud/api/write-data/) — managed Enterprise.
10. [Cloud Serverless — v2 compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/) — writes via `/api/v2/write` without v2 query.
11. [Cloud Serverless — execute queries](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/execute-queries/) — Flight SQL/InfluxQL, `/query`.
12. [Cloud Dedicated — API compatibility](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/api-compatibility/) — v2 write, Flight query.
13. [Clustered — API compatibility](https://docs.influxdata.com/influxdb3/clustered/api/data-api/api-compatibility/) — v1/v2 compatibility and Flight.
14. [Telegraf — output plugin directory](https://docs.influxdata.com/telegraf/v1/plugins/) — `influxdb`, `influxdb_v2`, `influxdb_v3`.
15. [InfluxDB 3 Explorer — about](https://docs.influxdata.com/influxdb3/explorer/about/) — UI applicable to Core/Enterprise.
16. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/) — Flux maintenance status.
