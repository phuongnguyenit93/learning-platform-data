# Identifying the Running Version, Product, and Storage Engine

## Why is accurate identification necessary before operating?

A system collecting server CPU, sensor temperatures, or device events might always write data using **InfluxDB Line Protocol**, yet how storage locations are created, query statements are written, backup strategies are designed, and operational limits apply varies by product. Concluding "we are using InfluxDB 3" is not enough to know what format the data resides in; concluding "the `influx` command is installed on this machine" also does not prove the **server** version.

Within the scope of the time-series database engine `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, determine **three independent pieces of information**:

1. **Server version**: the 1.x, 2.x, or 3.x line, along with the specific release, for example `2.10.1` or `3.12.3`.
2. **Product and deployment model**: OSS/Core, Enterprise, Cloud (TSM), Cloud Serverless, Cloud Dedicated, InfluxDB 3 Cloud, or InfluxDB Clustered; self-managed or managed service.
3. **Actual storage engine**: TSM in generations 1/2; Parquet in InfluxDB 3 Core; legacy Parquet or the upgraded `.pt` file engine in InfluxDB 3 Enterprise, depending on **cluster history**.

These three axes govern the choice between **InfluxQL, Flux, or SQL**, the use of **database/retention policy**, **bucket**, or **database/table**, as well as how to verify data durability, retention, and Telegraf compatibility.

> **Lesson objective:** gather evidence directly from the server or management interface, complete an identification record for an InfluxDB deployment, choose the right documentation family, and avoid applying commands from another generation by mistake.

## 1. Distinguishing "generation", "product", "engine", and "client"

| Concept | Question to answer | Example | What must not be inferred |
|---|---|---|---|
| **Server generation/version** | Which version of the code is running on the server? | `influxd` 1.x/2.x; `influxdb3` 3.x | The version number of a CLI installed on a laptop is not necessarily the server |
| **Product** | Which distribution is it, and who operates it? | InfluxDB 3 Core, 3 Enterprise, Cloud Serverless | Sharing "v3" does not mean sharing the same management endpoints |
| **Storage engine** | By what mechanism is data organized and durably persisted? | TSM; Parquet; Enterprise's upgraded `.pt` engine | Do not equate the engine with the SQL/InfluxQL query language |
| **Query engine/API** | Over which protocol and language are queries executed? | Flux, InfluxQL, SQL; HTTP, Arrow Flight | A compatibility API can be supported while using a different engine underneath |
| **Client/agent** | Which version does the program sending/querying data use? | `influx` CLI, SDK libraries, Telegraf | The Telegraf/CLI version is not the InfluxDB server version |

For example: Telegraf using `outputs.influxdb_v2` can send Line Protocol over a compatible endpoint to a service running the **InfluxDB 3 engine**. The "v2" plugin name reflects the *write interface*, not the underlying storage layer.

### Product line map

| Product/group | Form | Engine to identify | Appropriate query language |
|---|---|---|---|
| InfluxDB **1 OSS / 1 Enterprise** | Self-managed | **TSM**; may use TSI as the index | **InfluxQL**; Flux only on versions/configurations that support and have it enabled |
| InfluxDB **2 OSS** | Self-managed | **TSM**, with time-series index mechanism | **Flux**; InfluxQL via compatibility path and DBRP mapping |
| InfluxDB **Cloud (TSM)** | Managed, v2 platform | **TSM** | Flux and InfluxQL per the provided API |
| InfluxDB **3 Core** | Open source, single node | **Parquet** | **SQL**, InfluxQL |
| InfluxDB **3 Enterprise** | Self-managed, can be multi-node | **Parquet** on legacy unconverted clusters; **upgraded `.pt` engine** on new or upgraded clusters | **SQL**, InfluxQL |
| InfluxDB **3 Cloud** | Managed, single-tenant based on 3 Enterprise | v3 platform; physical storage configuration managed by the service | SQL, InfluxQL |
| InfluxDB **Cloud Serverless** | Managed, multi-tenant, v3 engine | v3 platform; do not infer a specific file format from the API | SQL, InfluxQL; do not rely on Flux for new applications |
| InfluxDB **Cloud Dedicated / Clustered** | Managed Dedicated / self-managed Kubernetes | v3 platform; confirm details per product and cluster | SQL, InfluxQL |

**Note on naming:** "InfluxDB Cloud" alone is usually not specific enough. **Cloud (TSM)** is the v2 platform branch, whereas **Cloud Serverless**, **Cloud Dedicated**, and **InfluxDB 3 Cloud** belong to v3 products with different deployment models and APIs. "InfluxDB 3" also does not mean every edition has the same Enterprise features.

## 2. Identification workflow starting from the strongest evidence

Prioritize in order: **direct response from the server actually serving traffic** → **version information on the server/container** → **admin page of the exact organization/cluster** → **URL/port characteristics, config files, clients**. All information must be tied to the **actual endpoint** used by applications and Telegraf.

```mermaid
flowchart TD
    A["InfluxDB endpoint in use"] --> B{"Self-managed binary?"}
    B -->|"Yes"| C["GET /ping; read x-influxdb-version and x-influxdb-build"]
    B -->|"No"| D["Check product name and 'powered by' in cloud console"]
    C --> E{"Major version"}
    E -->|"1.x or 2.x"| F["Check TSM; verify InfluxQL/Flux and data structure"]
    E -->|"3.x Core"| G["Parquet engine"]
    E -->|"3.x Enterprise"| H["Check cluster Parquet / upgraded .pt mode"]
    D --> I["Cross-check cloud type, host, API, and query capabilities"]
    F --> J["Record inventory with evidence source"]
    G --> J
    H --> J
    I --> J
```

### Step 1 — Inspect the HTTP response from the actual server

The following commands are **Bash** examples (Linux/macOS; on PowerShell use `curl.exe` to avoid the `curl` alias). Ports are only defaults; substitute the real URL/port, including HTTPS and proxies if present.

```bash
# For InfluxDB 1 or 2, default self-hosted port:
curl -sS -i http://127.0.0.1:8086/ping

# For InfluxDB 3 Core or Enterprise, default port:
curl -sS -i http://127.0.0.1:8181/ping
```

Look for **case-insensitive** HTTP headers:

```http
HTTP/1.1 200 OK
x-influxdb-version: 3.12.3
x-influxdb-build: Core
```

This is an **illustrative example**, not a response from a live system. The headers above identify **server v3, Core product**; for Core, official documentation specifies the storage engine as **Parquet**. If `x-influxdb-build: Enterprise`, you only know the product is Enterprise, **not yet for certain** whether the engine is Parquet or `.pt`.

| HTTP observation | Reliable conclusion | Needs further verification |
|---|---|---|
| `x-influxdb-version` starts with `1.` | 1.x server family | OSS or Enterprise; depends on build |
| `x-influxdb-version` starts with `2.`, build `OSS` | InfluxDB 2 OSS | Flux/InfluxQL configuration, buckets, and DBRP |
| `x-influxdb-version` starts with `3.`, build `Core` | InfluxDB 3 Core | Core limits and APIs |
| `x-influxdb-version` starts with `3.`, build `Enterprise` | InfluxDB 3 Enterprise | Cluster's **actual storage mode** |
| `401`/`403`, missing headers, proxy response | Insufficient to conclude | Access permissions, gateway, endpoint, product docs |

**InfluxDB 3 Enterprise** requires authentication when calling `GET /ping` by default. Use a token with appropriate permissions, passed in the header; do not put the token in the query string:

```bash
# Assuming INFLUXDB_TOKEN is securely loaded in the shell environment:
curl -sS -i \
  -H "Authorization: Bearer $INFLUXDB_TOKEN" \
  http://127.0.0.1:8181/ping
```

With InfluxDB 3, you must use **GET**; calling `HEAD /ping` may return `404` even though the service is running. With v1/v2, `/ping` typically provides information via headers and does not necessarily have a useful response body. When going through a reverse proxy, headers might be stripped or you may be hitting a different gateway; always verify against the application's actual network path.

### Step 2 — Run commands on the **machine actually running the server**

```bash
# On the host or inside the container running InfluxDB 1 / 2:
influxd version

# On the host or inside the container running InfluxDB 3 Core / Enterprise:
influxdb3 --version

# Specific to InfluxDB Clustered:
influxctl version
influxctl cluster list
```

`influxd version` confirms the 1/2 server branch; `influxdb3 --version` confirms the v3 binary **on the host executing the command**. If you only run a CLI on your personal workstation to connect to a remote server, the output may describe the *local client*. For containers/Kubernetes, check the binary version **inside the workload** and cross-check with `/ping` at the service the application calls. Docker image tags like `latest` are weak signals because they can be overwritten or the image may not be what is currently deployed.

Specifically for **InfluxDB 2 OSS**, you can retrieve the version from the health API:

```bash
curl -sS http://127.0.0.1:8086/health

# If jq is installed:
curl -sS http://127.0.0.1:8086/health | jq -r '.version'
```

The output contains the server's `version` field alongside its health status. Do not confuse a **healthy** service with one that is the **correct version for integration**: those are two separate checks.

### Step 3 — If using InfluxDB Cloud, verify the **product plan name**

On the organization/cluster home page, look for version information and the **“InfluxDB Cloud powered by”** label:

- **“TSM Storage Engine Version 2”**: the organization belongs to **InfluxDB Cloud (TSM)**.
- **“InfluxDB Cloud Serverless”** followed by a version number: the organization belongs to **Cloud Serverless**, using the v3 platform.
- **InfluxDB 3 Cloud**: single-tenant cloud version of Enterprise, managed through the product's console.
- **Cloud Dedicated** and **Clustered**: confirm from the cluster admin page/`influxctl`; do not treat them as Cloud Serverless.

Hostname is an **initial signal**, not sole proof: `*.enterprise.influxdb.io` suggests InfluxDB 3 Cloud; `*.a.influxdb.io` suggests Cloud Dedicated; some `*.cloud2.influxdata.com` hostnames can belong to either Cloud (TSM) or Cloud Serverless. On the shared `cloud2.influxdata.com` domain, always confirm using the **powered by** label. Managed cloud does not necessarily allow viewing the binary or physical storage files, so clearly record "provider-managed engine" when deeper evidence is unavailable.

## 3. Reading engine indicators: TSM, Parquet, and Enterprise's upgraded engine

### 3.1. TSM: InfluxDB 1 and 2 generations

**Time-Structured Merge Tree (TSM)** is the time-series storage format in InfluxDB 1 and 2 OSS. On write, data passes through the **WAL (write-ahead log)** and **in-memory cache**, is snapshotted into **`.tsm`** files, and **compaction** merges and optimizes the files. In v1, data is divided by **shard** and **retention policy**, each shard having its own WAL/TSM region. Reading data may require merging recent data still in cache with data durably persisted in TSM.

**TSI (Time Series Index)** is the time-series **index** mechanism that helps look up measurements, tags, and series at scale. TSI is not an alternate name for **TSM** files. On v1 deployments, the index mechanism can be in-memory or TSI depending on configuration; do not assume seeing "TSI" means TSM is not used.

Conceptual diagram:

```text
Line Protocol -> WAL + cache -> snapshot -> .tsm -> compaction
                       \          ^
                        \------ queries combine recent and historical data
         TSI/in-memory index assists series and tag lookup
```

In this generation, operational questions typically revolve around WAL size, shard duration, compaction, retention, tag cardinality, and series indexing. This is the documentation group to open when the response shows a 1.x/2.x server running TSM.

### 3.2. InfluxDB 3 Core: Parquet, Arrow, and DataFusion

**InfluxDB 3 Core** uses the **Apache Parquet** storage engine; data passes through a durable write/buffer mechanism and is persisted into Parquet files in the configured object store or filesystem. Query processing uses **Apache Arrow/DataFusion**; **Arrow** is the in-memory columnar data format, **DataFusion** is the query engine, and **Parquet** is the storage file format. These three names **are not interchangeable**.

In v3, the common structure is **database → table → time, tags, fields**, and queries primarily use **SQL** or **InfluxQL**. Core does not automatically switch to the `.pt` engine just because the binary has a newer version: product documentation specifies Core continues to use Parquet.

### 3.3. InfluxDB 3 Enterprise: cluster state must be checked

This is the easiest case to misjudge. Starting with **InfluxDB 3 Enterprise 3.11+**, **new clusters** default to the **upgraded storage engine** (`.pt` file format, often referred to by its **Pacha Tree** mechanism). However, **clusters created on 3.10 or earlier** continue using the Parquet engine after a binary upgrade, until the operator **explicitly runs storage conversion** with `--upgrade-pacha-tree`. The selected mode is **stored in the catalog**; looking solely at the `3.12.x` version number or current flags is insufficient to determine data state.

| Scenario | Active engine or state |
|---|---|
| Core 3.x, any current release | **Parquet** |
| Enterprise, new cluster created on 3.11+ | **Upgraded `.pt` engine** by default |
| Enterprise, cluster created at ≤3.10, binary upgraded only to 3.11/3.12 | **Parquet** until conversion is run |
| Enterprise, older cluster that has started `--upgrade-pacha-tree` | May be in **hybrid mode**, reading from Parquet and `.pt` during conversion |
| Enterprise, conversion complete | **Upgraded `.pt` engine** |

The upgraded engine organizes data by **column family**, series key, and timestamp; it brings improvements for selective series queries, wide tables, and sparse schemas. Long-term data is no longer uniformly Parquet files: the upgraded native format is **`.pt`**, although **exporting compacted data to Parquet** for external systems remains possible.

**How to verify in Enterprise** (read-only checks, without performing an upgrade):

1. Record the **server version** via `GET /ping` and `x-influxdb-build: Enterprise`.
2. Check **cluster creation history**, catalog state, and deployment configuration in the management system; do not infer from the version number alone.
3. With appropriate permissions, query the **system tables** provided by the upgraded engine, such as `system.pt_ingest_files` or `system.pt_ingest_wal`, to inspect files/ingest. When a conversion is in progress, query `system.upgrade_parquet_node` and `system.upgrade_parquet` to view per-node/per-file progress.
4. Cross-check startup logs and upgrade status; if you lack query permissions, record "specific engine unverified" rather than defaulting to Parquet or `.pt`.

**Read-only** verification example, strictly for InfluxDB 3 Enterprise with system read privileges and support for the corresponding tables:

```bash
# Sample file info from the upgraded engine:
influxdb3 query --database _internal \
  "SELECT * FROM system.pt_ingest_files LIMIT 5"

# Use only when the cluster is/has been migrating from Parquet:
influxdb3 query --database _internal \
  "SELECT * FROM system.upgrade_parquet_node"
```

Do not treat the presence of a table name, an empty table, or a `permission denied` error as absolute proof of the engine: version, permissions, and node role can affect the result. Do not run `--upgrade-pacha-tree` just to "test"; it is an **operation that modifies data and catalog state** and requires a dedicated upgrade procedure.

## 4. Differences show up directly in query statements

Suppose a CPU measurement point is sent using Line Protocol (example line):

```text
cpu,host=web-01,env=prod usage_user=63.1 1735689600000000000
```

Here **`cpu`** is the measurement/table; **`host`** and **`env`** are **tags** describing grouping dimensions; **`usage_user`** is a numeric **field**; the trailing integer is the Unix **timestamp** in nanoseconds (in this example: 2025-01-01T00:00:00Z). The same logical record can be queried differently depending on generation and product.

### InfluxDB 1.x: InfluxQL and database/retention policy

```sql
SELECT MEAN("usage_user")
FROM "cpu"
WHERE time > now() - 1h
GROUP BY time(5m), "host"
```

This query uses **InfluxQL**, running within the context of an appropriate **database/retention policy**. If using the v1 HTTP `/query` endpoint, the request requires the correct database (`db`), credentials, and the `q` statement.

### InfluxDB 2 OSS: Flux and bucket

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
      r._measurement == "cpu" and r._field == "usage_user")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Flux belongs to the `_measurement`, `_field`, `_value`, and **bucket** data model. InfluxDB 2 OSS can still accept InfluxQL via the compatibility API **once DBRP mappings** (database + retention policy ↔ bucket) are properly configured. InfluxQL support does not turn a v2 server into v1.

### InfluxDB 3: SQL on tables

```sql
SELECT time, host, usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 10;
```

Example calling the **v3 HTTP API** of **Core/Enterprise** with SQL, in a Bash environment:

```bash
curl --get "http://127.0.0.1:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT time, host, usage_user FROM cpu LIMIT 10"
```

Replace `metrics` and the token with actual values. SQL is the primary language in v3, and InfluxQL is also supported. **Flux is not officially supported on InfluxDB 3 products**: on Cloud Serverless, some Flux compatibility paths may still work, but should not be assumed for new designs. Conversely, Cloud Serverless **does not provide the same native v3 write API as Core/Enterprise**; during integration you must consult the documentation for the exact product, even though the server runs the v3 engine.

**Warning on identifying via queries:** the SQL query `SELECT version()` in InfluxDB 3 returns the **Apache DataFusion** version, **not** the InfluxDB product version number. Do not use it in place of `GET /ping` or administrative metadata.

## 5. Diagnostic practice across four scenarios

### Scenario A: Server monitoring on port 8086

You receive `x-influxdb-version: 2.10.1` and `x-influxdb-build: OSS` from `GET /ping`, and `/health` returns the matching `version`.

- **Conclusion:** InfluxDB 2 OSS server; **TSM** storage layer; uses **buckets**. Flux is the direct choice; DBRP mapping is required if querying with compatible InfluxQL.
- **Next steps:** check the `metrics` bucket name, retention, token, and Telegraf config; do not send v3 SQL to the v2 API.

### Scenario B: Enterprise running InfluxDB 3.12 Enterprise

The server returns `3.12.x` and build `Enterprise`. Logs indicate the cluster was created on v3.10 and only the binary was replaced.

- **Conclusion:** software version is 3.12, but **the engine may still be Parquet** because updating the binary does not automatically upgrade an older cluster's storage.
- **Next steps:** verify persisted storage mode/system tables and conversion records; record "`.pt`" only when backed by evidence. Deciding to upgrade the engine is a separate operational task.

### Scenario C: URL under `cloud2.influxdata.com`

The application address contains `cloud2.influxdata.com`, but the product plan is unknown.

- **Conclusion:** **insufficient information**. It could be Cloud (TSM) or Cloud Serverless depending on organization/region.
- **Next steps:** open the organization home page and read **powered by**. For "TSM Storage Engine Version 2", use Cloud (TSM) docs; for "Cloud Serverless", use Cloud Serverless docs, SQL/InfluxQL, and v1/v2-compatible write endpoints.

### Scenario D: Developer runs `influxdb3 --version` on a laptop

The command prints version 3.x, while the application points to `https://db.example.internal` behind a proxy.

- **Conclusion:** this only reveals the **local** CLI/binary version, not the server behind the proxy.
- **Next steps:** query the exact endpoint the application uses, inspect headers and live connectivity; do not rely on the client version to select SQL, Flux, or storage limits.

## 6. Inventory sheet for operations and handoff

For each environment (`dev`, `staging`, `prod`), create a record:

| Field | Illustrative example | Why it is needed |
|---|---|---|
| Endpoint and environment | `https://influx-prod.example.internal`, prod | Prevents confusing multiple instances |
| Exact product | `InfluxDB 3 Enterprise` | Determines features and documentation |
| Server version and check date | `3.12.3`, `2026-12-07` | Supports troubleshooting and upgrade planning |
| Evidence | `GET /ping`: version/build; console URL or screenshot | Enables re-verification |
| Actual storage | `upgraded .pt` / `Parquet` / `TSM` / **unverified** | Drives storage operations, backup, and migration |
| Language/API | `SQL /api/v3/query_sql` | Avoids calling the wrong endpoint |
| Data model | `database metrics, table cpu` | Correct naming and query scope |
| Ingest agent | `Telegraf → v2-compatible API` | Documents the exact write path in use |
| Retention and owner | e.g., 30 days; ops team | Controls cost and data expiration |

**Identification completion rule:** have evidence for **server version**, **product name**, **engine type consistent with product and cluster state**, and **tested API/language**. If cloud or Enterprise engine evidence is missing, mark status as "unverified" and explicitly note what is missing; never guess from hostname, port, or CLI version.

## 7. Misconceptions to avoid

1. **“All InfluxDB 3 deployments store Parquet.”** False: **Core** stores Parquet, while **Enterprise 3.11+** has an upgraded engine using `.pt`; older Enterprise clusters may still be on Parquet.
2. **“Upgrading Enterprise to 3.12 means the engine is converted.”** False: the state is stored in the catalog and conversion is a separate operation.
3. **“TSI is the storage engine for v1/v2.”** False: TSI is the **index**; TSM is the data format.
4. **“Using Flux proves it is v2.”** False: you must know the product and configuration; v1 can support Flux when enabled, Cloud (TSM) supports Flux; v3 does not officially support it.
5. **“Having a v2 API means it is a v2 engine.”** False: Cloud Serverless runs the v3 engine with v1/v2-compatible write endpoints.
6. **“Port 8181/8086 is conclusive proof.”** False: those are **self-hosted defaults** and can be remapped behind proxies, containers, or cloud endpoints.
7. **“The version of `influx`, Telegraf, or `SELECT version()` is the InfluxDB server version.”** False: those can be the client, agent, or DataFusion version.

## Official documentation to verify by version

The following pages belong to InfluxData Documentation; during operations, choose the exact **product** and **release** in use because engines and APIs continue to evolve:

1. [Identify your InfluxDB version](https://docs.influxdata.com/platform/identify-version/) — version/build headers, CLI, cloud URLs, and how to distinguish products.
2. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — comparing Core, Enterprise, Cloud, and Cloud Serverless API limits.
3. [InfluxDB OSS v2 storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) and [InfluxDB 1 TSM internals](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, TSM, shards, TSI.
4. [InfluxDB 3 Core storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/) — confirms Core always stores Parquet.
5. [InfluxDB 3 Enterprise storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — upgraded `.pt` engine, new cluster defaults, and legacy cluster conversion rules.
6. [Query system data in InfluxDB 3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — `system.pt_*` tables and conversion progress.
7. [Use the InfluxDB 3 HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — SQL/InfluxQL query examples over the v3 API.

**Remember:** properly identifying InfluxDB means identifying the **running instance**, the **product serving traffic**, and the **engine storing the data**, and only then selecting the API, query statements, and operational procedures for metrics, sensors, or events.
