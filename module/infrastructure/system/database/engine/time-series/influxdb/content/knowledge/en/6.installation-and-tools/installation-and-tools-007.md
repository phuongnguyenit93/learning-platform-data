# Using the InfluxDB 2.x UI and InfluxDB 3 Explorer for the Right Product

> **Chapter:** Installation and Tools  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** InfluxDB OSS 2.x UI and InfluxDB 3 Explorer used with InfluxDB 3 Core/Enterprise. PowerShell and Docker examples represent a lab environment; verify actual versions and configurations before applying.

## 1. Why Must You Identify the UI Before Operating?

In systems collecting metrics, IoT sensors, and events, operators frequently use web UIs to test writes, build queries, inspect charts, create dashboards, or check permissions. Both **InfluxDB OSS 2.x UI** and **InfluxDB 3 Explorer** include an area called **Data Explorer**, yet they **are not the same application** and do not share every syntax, concept, or authentication mechanism.

- **InfluxDB OSS 2.x UI** is embedded **inside the `influxd` server**. By default it opens at `http://localhost:8086`. Data is organized as **organization → bucket → measurement**; Data Explorer runs **Flux** (Query Builder or Script Editor).
- **InfluxDB 3 Explorer** is a **web application communicating with InfluxDB 3 Core/Enterprise**. With **Core**, deploy Explorer separately via Docker. Starting in **Enterprise 3.11**, Explorer can be enabled **integrated** within the server; Docker Explorer remains an option. Data is organized as **database → table**; Data Explorer runs **SQL or InfluxQL**, and **does not run Flux on a v3 server**.
- Names like **Data Explorer**, the **Write Data** button, and chart types may look similar, so always confirm the exact product before copying instructions.

For example, someone opening `localhost:8086` on a 2.x server and looking for a SQL `time` column from InfluxDB 3 will clash with the Flux model; someone else running Explorer in Docker and entering `localhost:8181` from **inside the Explorer container** may fail to reach a Core server running on the host.

### Lesson Objectives

After this lesson, you will be able to: identify the running server and UI; pick the right bucket/database, URL, and token; ingest line protocol via the UI; run **Flux** accurately in the 2.x UI and **SQL/InfluxQL** in Explorer 3; save a dashboard cell; and recognize UI limitations in Telegraf pipelines, retention, and alerting.

## 2. Quick Product Routing Table

| Question | InfluxDB OSS 2.x | InfluxDB 3 Core | InfluxDB 3 Enterprise |
| --- | --- | --- | --- |
| Right interface | UI bundled with `influxd` | **InfluxDB 3 Explorer**, standalone Docker | Docker Explorer or integrated UI in **Enterprise 3.11+** if `webui` is enabled |
| Example web URL | `http://localhost:8086` | Docker Explorer `http://localhost:8888`; Core API typically on port `8181` | Integrated UI may be at `http://localhost:8181/` |
| Data target | **Organization + bucket** | **Database + table** | **Database + table** |
| Querying | **Flux** in Data Explorer; InfluxQL via compatibility when configured | **SQL and InfluxQL**; no Flux | **SQL and InfluxQL**; no Flux |
| Result structure | `_time`, `_measurement`, `_field`, `_value` | `time` column, table tag/field columns | Same as InfluxDB 3 |
| Permissions | 2.x UI login; API tokens for clients/collectors | InfluxDB 3 tokens; read or admin scope as needed | Tokens or user sign-in/roles if Enterprise 3.12+ enables user auth |
| Common Telegraf | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf 1.38+) | `outputs.influxdb_v3` and deployment-specific policies |
| Tasks / alerts | Checks, Notification Rules/Endpoints, Tasks native to 2.x UI/engine | Processing engine/plugins or external alerting depending on release | Depends on server capabilities and Enterprise integrations |

**Never guess the product from port numbers:** the URLs above are only lab configurations. Reverse proxies, TLS, Kubernetes, Docker, and port-forwarding can alter ports. A UI may connect to a server at a **different address** than the browser URL.

### 2.1. Checking InfluxDB 3 Before Choosing Explorer

For an InfluxDB 3 server assumed at `http://localhost:8181`, documentation recommends **HTTP GET `/ping`** (avoid HEAD since it may return 404). Header `x-influxdb-version` reports the version and `x-influxdb-build` indicates Core vs. Enterprise edition.

**PowerShell** example with token:

```powershell
$authToken = '<INFLUXDB3_TOKEN>'
$reply = Invoke-WebRequest -Method Get -Uri 'http://localhost:8181/ping' -Headers @{ Authorization = "Bearer $authToken" } -UseBasicParsing
$reply.Headers['x-influxdb-version']
$reply.Headers['x-influxdb-build']
```

If the server is configured **without authentication** in a lab, omit `-Headers`. If `x-influxdb-build` reports **Core**, pick Docker Explorer; if **Enterprise 3.11+**, the integrated Explorer exists only when the operator **has enabled** `webui`. If `/ping` is unreachable, verify the server, network, and token first; never conclude whether a server is 2.x or 3.x from a single error screen alone.

## 3. Shared Sample Data for Both Labs

To practice the UI without installing Telegraf yet, use **two line protocol points**:

```text
sensor_ui_demo,site=hn01,device_id=pump07 temperature_c=36.5,pressure_bar=2.1
sensor_ui_demo,site=hn01,device_id=pump08 temperature_c=39.2,pressure_bar=2.4
```

`sensor_ui_demo` is a measurement in 2.x or a table in 3.x; `site` and `device_id` are **tags**; `temperature_c` and `pressure_bar` are **float fields**. Both lines **omit timestamps**, so InfluxDB assigns ingestion time on write. Consequently, immediately afterward you can query **Last 1h** without computing Unix nanoseconds. If you reopen the lab the next day, querying the last 1 hour will no longer show the old points; widening the time range explains why.

The 2.x lab writes to **bucket `ui_lesson_v2`**, while the 3.x lab writes to **database `ui_lesson_v3`**. These are two storage targets **on independent products** that do not sync automatically. For real sensors, send measurement timestamps and verify time precision instead of relying on ingestion time by default.

## 4. Workflow A: InfluxDB OSS 2.x UI

**Prerequisites:** an **InfluxDB OSS 2.x** server is running, UI credentials can log in, and you have permissions to create/write/read buckets. This is an **OSS 2.x** lab, not the InfluxDB Cloud TSM UI or 1.x Chronograf.

### 4.1. Opening the Right Interface

1. Open `http://localhost:8086` or the InfluxDB 2.x address provided by your administrator, and sign in.
2. Locate common sections such as **Data Explorer**, **Buckets**, **API Tokens**, **Dashboards**, **Tasks**, and **Alerts**. Menu names like `Data`/`Load Data` may vary slightly across UI releases.
3. If the page fails to open, check the `influxd` process, host/port, HTTPS, and proxy first. **Do not install InfluxDB 3 Explorer** to fix a broken 2.x UI.

Per OSS 2.x docs, the UI is bundled with the server and supports both querying and dashboarding. Grafana is optional if you want dashboards in a separate ecosystem, not required to complete this lab.

### 4.2. Creating a Bucket

Go to **Load Data > Buckets** (or **Data > Buckets**), click **Create Bucket**, name it **`ui_lesson_v2`**, and select the organization and lab retention (e.g., 7 days). The bucket is the data space that Flux queries will read. Do not look for SQL `CREATE DATABASE` or InfluxDB 3 databases in this UI.

### 4.3. Entering Line Protocol via the UI

1. Under **Load Data > Buckets**, on bucket `ui_lesson_v2`, select **Add Data → Line Protocol**; or open **Load Data > Sources** to access the line protocol uploader.
2. Select bucket `ui_lesson_v2`, switch to **Enter Manually**, and paste the two lines from Section 3.
3. Because the demo lines omit timestamps, the **Precision** selector does not affect these two lines. When adding numeric timestamps manually, choose **Seconds/Milliseconds/Nanoseconds** matching the payload; many APIs default to nanoseconds.
4. Click **Write Data** and wait for confirmation. If rejected, verify syntax, bucket, and write permissions.

Each line has **two fields**. Because `pump07` and `pump08` have different `device_id` tags, they belong to separate series even if the server assigns very close timestamps.

### 4.4. Using 2.x **Data Explorer**

Select **Data Explorer** in the left navigation. With **Query Builder**:

1. Select bucket `ui_lesson_v2` and time range **Past 1h**.
2. Select measurement `sensor_ui_demo` and field `temperature_c`. Optionally filter tag `site=hn01`.
3. Click **Submit** to execute; choose a chart type and toggle **View Raw Data** to inspect `_time`, `_measurement`, `_field`, and `_value`.
4. Switch to **Script Editor** to view/edit **Flux**; after editing the script manually, switching back to Query Builder may not preserve every custom edit.

Flux equivalent of the builder steps:

```flux
from(bucket: "ui_lesson_v2")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_ui_demo")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hn01")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_temperature")
```

`from(bucket:)` selects the **2.x bucket**; `range(start: -1h)` reads only the past hour; filters select measurement and field; `aggregateWindow` computes per-minute averages. Different `device_id` values separate series by device. `createEmpty: false` avoids fabricating empty minute buckets as zero points.

Viewing the latest reading per device over one hour:

```flux
from(bucket: "ui_lesson_v2")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_ui_demo" and
    r._field == "temperature_c"
  )
  |> last()
  |> keep(columns: ["_time", "device_id", "_value"])
```

If the table is empty, check **time range first**, followed by bucket, measurement name, field, read permissions, and the original write response. An empty UI view alone is not proof that the server lost data.

### 4.5. Dashboards, Tokens, Tasks, and Alerts

Once the query returns expected results, in Data Explorer click **Save as → Dashboard Cell**, name it `Sensor Temperature`, and save to a new or existing dashboard. Open **Dashboards** to verify the time axis, unit `°C`, `device_id` series, time range, and refresh interval.

For collection via Telegraf/clients/APIs, open **Load Data/Data > API Tokens** and create a token with only **necessary permissions** for the bucket. API tokens differ from UI login passwords; store the token string in a secret manager. Connecting v2 Telegraf requires **URL, organization, bucket, and token**. OSS 2.x also includes **Tasks** and **Alerts → Checks / Notification Rules / Notification Endpoints** for processing/alerting; configure, test, and supply real notification endpoints before expecting alerts to fire.

**Do not copy 2.x UI assumptions directly to 3.x:** having Checks/Tasks in 2.x does not mean Core Explorer 3 provides the same Flux tasks or identical alert buttons.

## 5. Workflow B: InfluxDB 3 Explorer with InfluxDB 3 Core

**Prerequisites:** an **InfluxDB 3 Core** server running at `http://localhost:8181` (or equivalent URL), an **InfluxDB 3 token**, and Docker Desktop (Windows/macOS) or Docker Engine installed. **Explorer and Core are two separate services**: starting the Explorer container does not install or start InfluxDB 3 Core.

### 5.1. Running Explorer Locally via Docker

Official **InfluxDB 3 Explorer 1.12.0** docs describe standalone Docker deployment. In PowerShell, run:

```powershell
docker pull influxdata/influxdb3-ui:1.12.0
docker run --detach --name influxdb3-explorer --publish 127.0.0.1:8888:8080 influxdata/influxdb3-ui:1.12.0 --mode=admin
```

Open `http://localhost:8888` in a browser on the **machine running Docker**.

| Command Component | Meaning |
| --- | --- |
| `influxdata/influxdb3-ui:1.12.0` | **Explorer** image, not the InfluxDB 3 Core image |
| `127.0.0.1:8888:8080` | Exposes host port `8888` on loopback only, mapped to Explorer container port `8080` |
| `--mode=admin` | Enables admin/write capabilities in Explorer if allowed by the token and server |
| Default `--mode=query` | Mode primarily for **reading and querying**; do not choose if the lab needs UI admin/write features |

Docs may update Explorer image/tags past 1.12.0; the example **pins a version** so learners know which guide version matches. Minimal `docker run` is for **labs**: production requires persistence, session secrets, TLS, access control, and network design per deployment docs. A UI connection may hold an admin token to the server: **anyone able to open an unauthenticated UI can exercise that connection's permissions**. Do not publish `8888:8080` on all network interfaces by default.

If container `influxdb3-explorer` already exists, check `docker ps -a --filter "name=influxdb3-explorer"` and `docker logs influxdb3-explorer` before acting; do not blindly delete data or volumes just to reset the lab.

### 5.2. Connecting Explorer to the Core Server

In Explorer, go to **Configure > Servers → + Connect Your First Server** (or the add-server option). Enter:

| UI Field | Example Value | Notes |
| --- | --- | --- |
| Server name | `Core lab` | Friendly display name inside Explorer |
| Server URL | `http://host.docker.internal:8181` | Example when Core runs on the **Docker host** with port 8181 reachable from containers |
| Token | `<INFLUXDB3_CORE_TOKEN>` | **InfluxDB 3** server token; do not use OSS 2.x tokens unless a verified compatibility mechanism applies |

Click **Add Server**, verify connectivity, and select the added server. If Core runs **on the same Docker network**, use Core's container/service name and internal port. On **Docker Desktop**, `host.docker.internal` normally routes back to the Docker host; on Linux Docker Engine, you may need `--add-host=host.docker.internal:host-gateway`. Also verify the Core server listens on an interface reachable from the container.

**Three commonly confused addresses:**

1. `http://localhost:8888`: browser accessing **Explorer**.
2. `http://host.docker.internal:8181`: **containerized** Explorer calling the InfluxDB 3 API **on the host**.
3. `http://localhost:8181`: used from the **host** to call Core, generally wrong from **inside the Explorer container**.

Never pass port `8888` as `--host` to the `influxdb3` CLI: the CLI talks to the **Core API**, not the Explorer web UI server.

**Permissions:** a read-only token suffices for authorized queries. Creating databases, managing tokens, and importing through the UI require write/admin permissions, sometimes an **admin token**. Passing `--mode=admin` in Docker does not upgrade a read-only token into an admin token.

### 5.3. Writing Data via the Explorer UI

Quick approach per docs:

1. Go to **Write Data > Sample/Dev Data**.
2. Pick a provided sample dataset in the UI and click **Write Sample Data**.
3. Explorer creates the database and writes sample data when authorized; note the **actual database and table names** before querying.

Using the shared dataset from Section 3: go to **Write Data**, choose **Line Protocol**, create/select database **`ui_lesson_v3`**, and enter:

```text
sensor_ui_demo,site=hn01,device_id=pump07 temperature_c=36.5,pressure_bar=2.1
sensor_ui_demo,site=hn01,device_id=pump08 temperature_c=39.2,pressure_bar=2.4
```

Submit and confirm the write success message. In InfluxDB 3 Core, table `sensor_ui_demo` can be auto-created from valid line protocol (**schema-on-write**). Because timestamps are omitted, the server assigns ingestion time; this works for the lab, though it does not preserve original IoT device timestamps.

If the UI runs in **query mode**, or the token lacks write permissions, prepare data with the InfluxDB 3 CLI and return to Explorer:

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<INFLUXDB3_CORE_TOKEN>'

# Run once if the database does not exist yet.
influxdb3 create database ui_lesson_v3

# Example adding another device with server-assigned ingestion timestamp.
'sensor_ui_demo,site=hn01,device_id=pump09 temperature_c=37.1,pressure_bar=2.3' | influxdb3 write --database ui_lesson_v3
```

The CLI targets the local Core server by default when configured; for a remote host, pass `--host` with the **Core API** URL. Do not run `create database` again if the database already exists. CLI/tokens are illustrative; never store real tokens in source code, screenshots, or lesson files.

### 5.4. Reading Data via **Query Data > Data Explorer** in InfluxDB 3

1. Open **Query Data > Data Explorer**.
2. In the **Schema panel**, choose database `ui_lesson_v3`, expand table `sensor_ui_demo`, and inspect columns `time`, `site`, `device_id`, `temperature_c`, and `pressure_bar`.
3. Select **SQL** in the toolbar, click columns from the Schema panel to build a query, or type SQL directly.
4. Pick time range **Last 1h** and click **Run** or press `Ctrl+Enter`. Output defaults to a table; choose **Line**, **Bar**, or any supported visualization. If data renders, you can click **Save to Dashboard**.

SQL query displaying the ingested points:

```sql
SELECT time, site, device_id, temperature_c, pressure_bar
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn01'
ORDER BY time DESC;
```

If both lines from Section 3 were written within the past hour and not purged by retention, the table shows `pump07` and `pump08`; if you ran the extra CLI line, `pump09` appears too.

Aggregating temperature by device:

```sql
SELECT
  device_id,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS n_points
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn01'
GROUP BY device_id
ORDER BY device_id;
```

One-minute time-windowed query, ideal for charting:

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS minute_start,
  device_id,
  AVG(temperature_c) AS mean_temperature_c
FROM sensor_ui_demo
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, device_id
ORDER BY minute_start, device_id;
```

In v3 SQL, `time` and `temperature_c` are **columns**, rather than Flux's `_field` and `_value` pair. If the UI returns an error, check that the **SQL** tab is active and the right **database** is selected. To use **InfluxQL**, switch to InfluxQL mode and write InfluxQL syntax; **you cannot paste Flux statements verbatim**.

### 5.5. Saving and Viewing Dashboards

Once the SQL result looks right, pick a visualization and click **Save to Dashboard**. Alternatively, go to **Dashboards → Create New**, name the dashboard, click **Create cell** to open Data Explorer, run the query, and save. Configure unit `°C`, series grouping by `device_id`, time range, auto-refresh, and missing-data behavior.

In Explorer 1.12, **dashboards are scoped to the user/browser or matching server authentication**, so sending a URL to someone else does not automatically grant access to the same resources. When sharing/migrating, review Explorer's export/import options and server permissions. Never run dashboard queries using an admin token on a publicly accessible interface.

**Core limit:** InfluxDB 3 Core docs state a single-query range limit of roughly **72 hours**, including historical data. This is a **query limit**, not automatic deletion after 72 hours. Retention, downsampling, and edition selection must be planned if multi-month reporting is required.

### 5.6. Be Careful with the **Flux to SQL** Feature

Explorer 1.12 may show a **Flux to SQL** tab. When a user pastes Flux and clicks **Convert**, the app sends the query text to an InfluxData service at `console.influxdata.com` to generate SQL. This is a **syntax converter**, not proof that the InfluxDB 3 server has a Flux engine. Inspect the generated SQL before executing and consider whether sending sensitive table names, field names, or query logic to an external service is acceptable.

## 6. Enterprise 3.11+: How Does Integrated Explorer Differ from Docker Explorer?

Starting with **InfluxDB 3 Enterprise 3.11**, Explorer can be served directly by the server as a **WebAssembly** component; a separate Explorer container is optional. However, it is **not enabled automatically** simply by installing Enterprise: operators must add `webui` to `--mode` and set `--webui-session-secret` when starting the server.

**Illustrative syntax example** (not a complete Enterprise cluster command):

```text
influxdb3 serve --mode all,webui --webui-session-secret <SESSION_SECRET>
```

Enterprise deployments still require cluster, node, storage, auth, TLS, and network flags. When properly enabled, Explorer is typically served at the **server's HTTP root**, such as `http://localhost:8181/`, rather than Docker demo port `8888`. If `/ping` works yet Explorer does not load at root, verify the `webui` mode before assuming the server is broken.

In **Enterprise 3.12+**, user/role/SSO authentication can be enabled: Explorer requires **Sign in** using assigned accounts and permissions, differing from Core Explorer's manual token entry. When user auth is disabled, strict token management and network controls around Explorer remain critical. Do not copy Enterprise configs blindly to Core or vice versa.

## 7. Comparing the Same Measurement Across Both UIs

| Goal | OSS 2.x (Flux) | InfluxDB 3 Explorer (SQL) |
| --- | --- | --- |
| Select source | `from(bucket: "ui_lesson_v2")` | Select database `ui_lesson_v3` and `FROM sensor_ui_demo` |
| Time filter | `range(start: -1h)` | `WHERE time >= now() - INTERVAL '1 hour'` |
| Select measurement | `r._measurement == "sensor_ui_demo"` | `FROM sensor_ui_demo` |
| Select field | `r._field == "temperature_c"` | `SELECT temperature_c` |
| Filter entity | `r.device_id == "pump07"` | `WHERE device_id = 'pump07'` |
| Aggregate per minute | `aggregateWindow(every: 1m, fn: mean)` | `AVG(...)`, `DATE_BIN(...)`, and `GROUP BY` |
| Output format | `_time`, `_field`, `_value`, and tags | Selected SQL columns, with `time` as timestamp |

**Intentionally invalid — does not run on InfluxDB 3 Core:**

```flux
from(bucket: "ui_lesson_v3")
  |> range(start: -1h)
```

InfluxDB 3 offers **v1/v2-compatible write APIs**, yet write compatibility **does not** turn a v3 database into a Flux-queryable bucket.

## 8. Integrating the UI into Monitoring, IoT, and Event Workflows

UIs are ideal for interactive exploration, inspecting schema, and dashboards; **continuous ingestion** is normally handled by Telegraf, client libraries, or gateways. A reference pipeline:

```mermaid
flowchart LR
  A["Server metrics, IoT, app events"] --> B["Telegraf / gateway / application client"]
  B --> C["InfluxDB 2.x or 3.x"]
  C --> D["Product-specific UI"]
  C --> E["Queries / dashboards / alert evaluation"]
  E --> F["Notifications and incident response"]
```

### 8.1. Telegraf Must Send to the Right Product

For **InfluxDB OSS 2.x**, typical Telegraf output:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops-lab"
  bucket = "ui_lesson_v2"
```

For **InfluxDB 3 Core/Enterprise**, Telegraf **1.38+** includes native v3 output:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ui_lesson_v3"
```

These are **output snippets only**: a working setup still needs inputs like `[[inputs.cpu]]` or `[[inputs.mqtt_consumer]]` and an `INFLUX_TOKEN` env var valid for the target server. In these snippets, `localhost` works only when **Telegraf runs on the same host as the server**; if Telegraf runs in a separate container, use the appropriate network/hostname (same principle as Explorer).

Testing inputs before running continuously:

```powershell
$env:INFLUX_TOKEN = '<LAB_ONLY_TOKEN>'
telegraf --config .\telegraf.conf --test
```

`--test` prints parsed metrics; **do not expect it to stream data continuously**. Once inputs, measurement/table, field types, and tags look right, run the actual agent/service. Never expect the UI's **Write Data** button to collect CPU or sensor metrics continuously on its own.

### 8.2. Retention, Measurement Time, and Alerting

- In **InfluxDB 2.x**, retention belongs to the **bucket**. A dashboard cannot read points past retention merely by expanding the time picker. Flux tasks/Checks and Notification Rules can process or alert as configured.
- In **InfluxDB 3 Core**, retention belongs to the **database** policy (per version/edition), whereas the ~**72-hour** query limit is **separate** from automatic data deletion. Multi-month reporting requires evaluating rollups or an appropriate edition.
- In IoT, **missing new measurements** is not the same as **a zero measurement**. Silent-device alerting must inspect last-seen timestamps and agent health; charts do not turn missing signals into alerts automatically.
- For business events, clarify whether you are counting **received messages** or **unique events**. If upstream retries send duplicates, UI tables may show spikes, yet deduplication/idempotency must be designed at the source or pipeline.

**A chart in Explorer does not constitute an alerting system.** InfluxDB 3 does not replicate OSS 2.x Checks/Flux Tasks identically; choose processing plugins, Grafana, or an external alert evaluator matching your deployment and test actual notification delivery.

## 9. Troubleshooting UI Issues by Failure Layer

| Symptom | InfluxDB OSS 2.x | InfluxDB 3 Explorer |
| --- | --- | --- |
| Page fails to load | Are `influxd`/port `8086`/TLS/proxy running? | Is the Explorer container running and publishing `127.0.0.1:8888:8080`? For integrated Enterprise, is `webui` enabled? |
| Page opens, no data | Are bucket, org, measurement, field, time range, and read token right? | Did you select the right server, database, table, columns, time range, and token? |
| Docker Explorer cannot reach Core | Not applicable to UI built into `influxd` | `localhost:8181` from inside the container is usually wrong; use `host.docker.internal:8181` or Core container name on same network |
| `401`/`403` | v2 account/token lacks bucket or resource permission | v3 token lacks permission; `--mode=admin` does not grant token rights; Enterprise may require user sign-in |
| Query syntax error | Script Editor requires **Flux**; did you paste SQL/InfluxQL? | Pick **SQL or InfluxQL**; 2.x Flux does not run on v3 servers |
| Just wrote data, chart empty | `5m`/`1h` range excludes sample timestamp, wrong precision, or retention | Wrong database/table, time filter, aged data, or Core query exceeding ~72h |
| Create database/token menu missing | Insufficient UI privileges; 2.x uses **buckets** | Explorer started in **query mode** or token lacks admin; Enterprise also enforces roles/auth |
| Dashboard invisible to teammates | Check org, permissions, and 2.x UI dashboard sharing | Check user/browser/deployment scope and Explorer sharing/export-import |
| Chart exists, no alerts fire | Missing Check, Notification Rule, Endpoint, or failing task | Need a product-appropriate processing/alerting engine; a chart alone never sends alerts |

### Ordered Troubleshooting Workflow

1. **Confirm the product**: OSS 2.x, Core 3.x, or Enterprise 3.x; record version and edition.
2. **Separate the two URLs**: browser hits the **UI**; UI/collectors hit the **database API**. Test browser → Explorer and Explorer → server separately.
3. **Verify the data target**: **organization + bucket** in 2.x, **database + table** in 3.x. Object names must match exactly.
4. **Verify permissions**: UI account, read/write tokens, Explorer query/admin mode, and server policies. Avoid broad admin tokens for read-only workflows.
5. **Check language and time**: 2.x Flux vs. 3.x SQL/InfluxQL; inspect time range, precision, timezone, and retention.
6. **Inspect a table before charting**: run a minimal query with a few columns and a `LIMIT`; if zero rows return, switching chart types will not fix an ingest/query issue.

## 10. Hands-On Exercise and Self-Assessment Questions

**Scenario:** your operations team has two test servers: an OSS 2.x server and a Core 3.x server. Telegraf collects pump temperature and pressure, dashboards must display series by `device_id`, and silent devices must trigger detection.

Complete in order:

1. **Identify the environments:** record version, database API URL, UI URL, storage target names, and token types for **both**. Explain why `localhost` inside a container causes connection errors.
2. **On 2.x:** create bucket `ui_lesson_v2`, load two points via **Load Data → Line Protocol**, inspect the past hour in **Flux Data Explorer**, and save a dashboard cell.
3. **On 3 Core:** start **InfluxDB 3 Explorer** in Docker with the right mode, add the Core server using the appropriate URL/token, create or select database `ui_lesson_v3`, write points via UI or CLI, read with **SQL**, and save a chart.
4. Intentionally pick a time range **outside the data**, observe the empty chart, then restore the valid window. Distinguish “no points in query window” from “server never received any points.”
5. Compare **v2 bucket** vs. **v3 database**, **Flux** vs. **SQL**, and **v2 UI token** vs. **InfluxDB 3 token**. Explain why **Flux to SQL** is a syntax translator rather than a Flux engine inside v3.
6. Propose continuous collection using **Telegraf**, an appropriate retention policy, and a **NO_DATA** mechanism to alert on silent pumps; identify what components are needed beyond creating a chart.

**Completion criteria:** you can pick the right UI **from the server product**, ingest and query at least two points in the **matching language**, view tabular/chart results, and diagnose URL, token, storage, and time-range issues without guessing.

## 11. Official Documentation for Reference

Consult docs matching the exact **version and edition** you run. These links correspond to the operations in this lesson:

1. [InfluxDB OSS v2 — Visualize data with UI](https://docs.influxdata.com/influxdb/v2/visualize-data/): UI bundled with `influxd` and default `localhost:8086`.
2. [InfluxDB OSS v2 — Data Explorer](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/data-explorer/): Flux Query Builder, Script Editor, Submit, saving dashboard cells/tasks.
3. [InfluxDB OSS v2 — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/): ingesting line protocol via UI, buckets, and precision.
4. [InfluxDB OSS v2 — Create API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/create-token/) and [Monitoring/alerts](https://docs.influxdata.com/influxdb/v2/monitor-alert/): permissions and alerting in OSS 2.x.
5. [InfluxDB 3 Explorer — Install](https://docs.influxdata.com/influxdb3/explorer/install/) and [Docker installation](https://docs.influxdata.com/influxdb3/explorer/install/docker/): Core Docker, integrated Enterprise, versions/modes/ports.
6. [InfluxDB 3 Explorer — Get started](https://docs.influxdata.com/influxdb3/explorer/get-started/): adding servers, loading samples, Data Explorer.
7. [InfluxDB 3 Explorer — Query Data](https://docs.influxdata.com/influxdb3/explorer/data-explorer/) and [Dashboards](https://docs.influxdata.com/influxdb3/explorer/dashboards/): SQL/InfluxQL, charts, history, saving dashboards (Explorer 1.12+ guides).
8. [InfluxDB 3 Enterprise — Integrated Explorer](https://docs.influxdata.com/influxdb3/enterprise/admin/explorer-ui/): enabling `webui` and managing access in Enterprise 3.11+.
9. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, Core query range, Flux unsupported.
10. [InfluxDB 3 Explorer — Authentication](https://docs.influxdata.com/influxdb3/explorer/authentication/) and [Docker query/admin mode](https://docs.influxdata.com/influxdb3/explorer/install/docker/): accounts, tokens, and permissions.

**Remember:** For **InfluxDB OSS 2.x**, open the **server-bundled UI → organization/bucket → Flux**. For **InfluxDB 3 Core/Enterprise**, open **InfluxDB 3 Explorer → database/table → SQL/InfluxQL**. Whenever something fails, verify **server, edition, URL, token, Explorer mode, and time range** before altering the data pipeline.
